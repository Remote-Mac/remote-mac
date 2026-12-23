import json
import asyncio
import hashlib
import logging
import secrets
import contextlib
from uuid import uuid4
from typing import TYPE_CHECKING, Any, Literal, Annotated
from dataclasses import field, dataclass
from collections.abc import Callable, Awaitable

from fastapi import WebSocket, WebSocketException, status
from pydantic import (
    Field,
    BaseModel,
    TypeAdapter,
    AwareDatetime,
    ValidationError,
)
from starlette.websockets import WebSocketDisconnect, WebSocketDisconnected

from remote_mac_server.models import MachineStatus

if TYPE_CHECKING:
    from datetime import datetime

    from remote_mac_server.config import ConnectionManagerConfig
    from remote_mac_server.database import Database


logger = logging.getLogger(__name__)


WS_4001_REPLACED = 4001
WS_4002_REVOKED = 4002
WS_4003_HEARTBEAT_TIMEOUT = 4003


type ConnectionID = str


class SetReservationPayload(BaseModel):
    """Arguments of `set-reservation` command."""

    id: str | None
    start: AwareDatetime | None
    end: AwareDatetime | None
    password: str | None


class ClientUnavailableError(Exception):
    """Client is offline, disconnected, or did not ACK in time."""


class CommandRejectedError(Exception):
    """Client acknowledged the command with an error."""


class AckPayload(BaseModel):
    ok: bool
    error: str | None = None


class AckMessage(BaseModel):
    type: Literal["ack"]
    id: str
    payload: AckPayload


class LogEntry(BaseModel):
    seq: int
    line: str


class StatusPayload(BaseModel):
    boot_id: str = Field(alias="bootID")
    remote_id: str | None = Field(default=None, alias="remoteID")
    logs: list[LogEntry] = []


class StatusMessage(BaseModel):
    type: Literal["status"]
    id: str
    payload: StatusPayload


type StatusCallback = Callable[[ConnectionID, StatusPayload], Awaitable[None]]
type OnConnectCallback = Callable[
    [ConnectionID, MachineStatus],
    Awaitable[None],
]
type OnDisconnectCallback = Callable[
    [ConnectionID, MachineStatus],
    Awaitable[None],
]


CLIENT_MESSAGE = TypeAdapter(
    Annotated[AckMessage | StatusMessage, Field(discriminator="type")],
)


def authenticate(
    ws: WebSocket,
    *,
    database: Database,
) -> ConnectionID:
    """Return the machine id for the bearer token in `ws`'s headers.
    On authentication failure raise `WebSocketException`.
    """
    token = ws.headers.get("authorization", "").removeprefix("Bearer ")
    token_hash = hashlib.sha256(token.encode()).hexdigest()

    if (
        machine_id := database.get_machine_id_from_token_hash(token_hash)
    ) is None:
        logger.warning(f"Authentication failed on token hash {token_hash!r}")

        raise WebSocketException(
            code=status.WS_1008_POLICY_VIOLATION,
            reason="Authentication failed",
        )

    logger.debug(f"Authentication succeeded on token hash {token_hash!r}")

    return machine_id


@dataclass
class Connection:
    client_id: ConnectionID
    ws: WebSocket
    send_lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    pending: dict[str, asyncio.Future[AckPayload]] = field(
        default_factory=dict,
    )

    async def send(self, message: str) -> bool:
        """Send `message` to the client. Return `True` on success,
        `False` otherwise.
        """
        async with self.send_lock:
            try:
                await self.ws.send_text(message)
            except WebSocketDisconnect, WebSocketDisconnected:
                return False

        return True

    def fail_pending(self, e: Exception) -> None:
        """Fail all requests still waiting for an ACK with `e`."""
        for future in self.pending.values():
            if not future.done():
                future.set_exception(e)

        self.pending.clear()


class ConnectionManager:
    """Tracks active WebSocket connections by client id."""

    def __init__(
        self,
        config: ConnectionManagerConfig,
        database: Database,
        on_status: StatusCallback,
        on_connect: OnConnectCallback,
        on_disconnect: OnDisconnectCallback,
    ) -> None:
        self._connections: dict[ConnectionID, Connection] = {}
        self._config: ConnectionManagerConfig = config
        self._database: Database = database

        self._on_status = on_status
        self._on_connect = on_connect
        self._on_disconnect = on_disconnect

    async def connect(self, ws: WebSocket) -> Connection:
        """Establish a connection over `ws`. Return the opened
        connection.
        """
        logger.debug(f"Connecting to {ws.client}")

        machine_id = authenticate(ws, database=self._database)

        logger.debug(f"Authentication passed, got machine {machine_id!r}")

        await ws.accept()

        old = self._connections.get(machine_id)
        conn = Connection(ws=ws, client_id=machine_id)
        self._connections[machine_id] = conn

        if old is not None:
            logger.debug(f"Replacing old connection to {machine_id!r}")

            old.fail_pending(ClientUnavailableError("connection replaced"))

            with contextlib.suppress(
                WebSocketDisconnect,
                WebSocketDisconnected,
            ):
                logger.debug(f"Closing client {old.ws.client}")
                await old.ws.close(
                    code=WS_4001_REPLACED,
                    reason="Got newer connection",
                )

        logger.debug(f"Accepted a connection to {machine_id!r}")

        try:
            if self._on_connect is not None:
                await self._on_connect(conn.client_id, MachineStatus.ONLINE)
        except Exception:
            logger.exception(
                f"On connect callback failed for {conn.client_id!r}",
            )

        return conn

    async def disconnect(
        self,
        conn: Connection,
        *,
        code: int = status.WS_1000_NORMAL_CLOSURE,
        reason: str | None = None,
    ) -> None:
        """Close `conn` with specified `code` and `reason`."""
        logger.debug(f"Disconnecting client {conn.client_id!r}")

        try:
            if self._on_disconnect is not None:
                await self._on_disconnect(
                    conn.client_id,
                    MachineStatus.OFFLINE,
                )
        except Exception:
            logger.exception(
                f"On disconnect callback failed for {conn.client_id!r}",
            )

        self._connections.pop(conn.client_id, None)
        conn.fail_pending(ClientUnavailableError("connection closed"))

        with contextlib.suppress(WebSocketDisconnect, WebSocketDisconnected):
            logger.debug(f"Closing client {conn.ws.client}")
            await conn.ws.close(code=code, reason=reason)

    async def request(
        self,
        conn: Connection,
        type_: str,
        payload: dict[str, Any],
        *,
        timeout: float,  # noqa: ASYNC109
    ) -> None:
        """Send a command to `conn` and wait for its ACK.

        Raises `ClientUnavailableError` if the client is offline,
        disconnects, or does not ACK within `timeout` seconds.
        Raises `CommandRejectedError` if the client ACKs with an error.
        Does not log `payload` to avoid credential leakage.
        """
        command_id = str(uuid4())
        future: asyncio.Future[AckPayload] = (
            asyncio.get_running_loop().create_future()
        )
        conn.pending[command_id] = future

        message = json.dumps(
            {
                "v": self._config.protocol_version,
                "type": type_,
                "id": command_id,
                "payload": payload,
            },
        )

        try:
            async with asyncio.timeout(timeout):
                if not await conn.send(message):
                    msg = f"failed to send a message to {conn.client_id!r}"
                    raise ClientUnavailableError(msg)

                ack = await future

        except TimeoutError as e:
            msg = f"{conn.client_id!r} did not ACK within {timeout} seconds"
            raise ClientUnavailableError(msg) from e

        finally:
            conn.pending.pop(command_id, None)

        if not ack.ok:
            raise CommandRejectedError(ack.error or "unspecified error")

    async def respond(
        self,
        conn: Connection,
        message_id: str,
        error: str | None = None,
    ) -> None:
        """Send ACK of `message_id` to `conn`."""
        payload = AckPayload(ok=(error is None), error=error)
        message = json.dumps(
            {
                "v": self._config.protocol_version,
                "type": "ack",
                "id": message_id,
                "payload": payload.model_dump(mode="json"),
            },
        )

        await conn.send(message)

    async def set_reservation(
        self,
        client_id: ConnectionID,
        *,
        reservation_id: str,
        start: datetime,
        end: datetime,
        password: str | None = None,
    ) -> None:
        """Start or update a reservation. If `password` is `None` the
        password is left unchanged.
        """
        if (conn := self._connections.get(client_id)) is None:
            msg = f"no open connection to {client_id!r}"
            raise ClientUnavailableError(msg)

        payload = SetReservationPayload(
            id=reservation_id,
            start=start,
            end=end,
            password=password,
        )
        await self.request(
            conn,
            "set-reservation",
            payload.model_dump(mode="json"),
            timeout=self._config.ack_timeout,
        )

    async def clear_reservation(
        self,
        client_id: ConnectionID,
        *,
        reservation_id: str,
    ) -> None:
        """End the reservation, locking it with a random password that
        is neither stored nor returned to anything.
        """
        if (conn := self._connections.get(client_id)) is None:
            msg = f"no open connection to {client_id!r}"
            raise ClientUnavailableError(msg)

        payload = SetReservationPayload(
            id=reservation_id,
            start=None,
            end=None,
            password=secrets.token_urlsafe(32),
        )
        await self.request(
            conn,
            "set-reservation",
            payload.model_dump(mode="json"),
            timeout=self._config.ack_timeout,
        )

    def _resolve_ack(
        self,
        conn: Connection,
        command_id: str,
        ack: AckPayload,
    ) -> None:
        future = conn.pending.get(command_id)

        if (future is None) or future.done():
            logger.debug(
                f"Ignoring unknown or late ACK {command_id}"
                f" from {conn.client_id!r}",
            )
            return

        future.set_result(ack)

    async def handle_message(self, conn: Connection, message: str) -> None:
        """Process a message from a WebSocket connection.

        Does not log `message` to avoid credential leakage.
        """
        logger.debug(f"Handling a message from {conn.client_id!r}")

        try:
            parsed = CLIENT_MESSAGE.validate_json(message)
        except ValidationError:
            logger.warning(
                f"Invalid message from {conn.client_id!r}, ignoring",
            )
            return

        match parsed:
            case AckMessage(id=command_id, payload=ack):
                logger.debug(f"ACK from {conn.client_id!r}: {ack}")

                self._resolve_ack(conn, command_id, ack)

            case StatusMessage(id=message_id, payload=report):
                logger.info(f"Status from {conn.client_id!r}: {report}")

                try:
                    if self._on_status is not None:
                        await self._on_status(conn.client_id, report)
                except Exception:
                    logger.exception(
                        f"Status handler failed for {conn.client_id!r}",
                    )
                    await self.respond(
                        conn,
                        message_id,
                        error="internal error",
                    )
                else:
                    await self.respond(conn, message_id)
