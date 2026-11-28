import asyncio
import logging

from fastapi import APIRouter, WebSocket
from starlette.websockets import WebSocketDisconnect, WebSocketDisconnected

from remote_mac_server.dependencies import ConfigDep, ConnectionManagerDep  # noqa: TC001
from remote_mac_server.connection_manager import WS_4003_HEARTBEAT_TIMEOUT

logger = logging.getLogger(__name__)


router = APIRouter(prefix="/api/daemon")


@router.websocket("/ws")
async def websocket_endpoint(
    *,
    websocket: WebSocket,
    config: ConfigDep,
    manager: ConnectionManagerDep,
) -> None:
    conn = await manager.connect(websocket)

    try:
        logger.debug(f"Running a read loop for {conn.client_id!r}")

        while True:
            try:
                async with asyncio.timeout(
                    config.conn_manager.liveness_timeout,
                ):
                    message = await websocket.receive_text()

            except TimeoutError:
                logger.warning(
                    f"No message from {conn.client_id!r} for"
                    f" {config.conn_manager.liveness_timeout} seconds"
                    ", closing",
                )
                await manager.disconnect(
                    conn,
                    code=WS_4003_HEARTBEAT_TIMEOUT,
                    reason="Heartbeat timeout",
                )
                return

            await manager.handle_message(conn=conn, message=message)

    except WebSocketDisconnect, WebSocketDisconnected:
        logger.debug(f"Client {conn.client_id!r} disconnected")

    finally:
        await manager.disconnect(conn)
