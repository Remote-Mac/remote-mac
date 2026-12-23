import hashlib
import logging
from typing import TYPE_CHECKING, Annotated
from datetime import datetime
from functools import lru_cache

from fastapi import Depends, Request

from remote_mac_server.config import Config
from remote_mac_server.config import load_config as _load_config
from remote_mac_server.models import (
    MachineStatus,
    UserByGoogleID,
    AuthenticatedUser,
)
from remote_mac_server.database import Database
from remote_mac_server.exceptions import (
    ForbiddenError,
    UnauthorizedError,
    UnauthorizedPageError,
)
from remote_mac_server.connection_manager import (
    ConnectionID,
    StatusPayload,
    ConnectionManager,
)

if TYPE_CHECKING:
    from fastapi.requests import Request


logger = logging.getLogger(__name__)


@lru_cache
def get_config() -> Config:
    return _load_config()


@lru_cache
def get_database() -> Database:
    config = get_config()

    return Database(
        file=config.database.file,
        init_script=config.database.init_script,
    )


@lru_cache
def get_connection_manager() -> ConnectionManager:
    config = get_config()
    database = get_database()

    async def on_status(
        client_id: ConnectionID,
        status: StatusPayload,
    ) -> None:
        database.update_machine_remote_id(
            id=client_id,
            remote_id=status.remote_id,
        )

    async def on_connect(
        client_id: ConnectionID,
        status: MachineStatus,
    ) -> None:
        database.update_machine_status(id=client_id, status=status)

    async def on_disconnect(
        client_id: ConnectionID,
        status: MachineStatus,
    ) -> None:
        database.update_machine_status(id=client_id, status=status)

    return ConnectionManager(
        config=config.conn_manager,
        database=database,
        on_status=on_status,
        on_connect=on_connect,
        on_disconnect=on_disconnect,
    )


def _authenticate(
    request: Request,
    database: DatabaseDep,
    unauthorized: Exception,
) -> AuthenticatedUser:
    session_token = request.cookies.get("session")

    if session_token is None:
        logger.debug("Got no session token, access denied")

        raise unauthorized

    logger.debug("Checking auth session")

    session_token_hash = hashlib.sha256(session_token.encode()).hexdigest()

    session = database.read_auth_session(session_token_hash)

    logger.debug(f"Read a session {session}")

    if session is None:
        logger.debug("Got no session for this token, access denied")
        raise unauthorized

    if session.expires_at < datetime.now().astimezone():
        logger.debug("Got an expired token, access denied")
        raise unauthorized

    user = database.find_user(user_id=session.user_id)

    logger.debug(f"Found a user {user}")

    if user is None:
        logger.warning(
            "Got a valid session for non-existent user, access denied",
        )
        raise unauthorized

    if not isinstance(user, UserByGoogleID):
        logger.warning(
            "Got a valid session for a non-`UserByGoogleID` user"
            ", access denied",
        )
        raise unauthorized

    return AuthenticatedUser(session=session, user=user)


def require_authentication_page(
    request: Request,
    database: DatabaseDep,
) -> AuthenticatedUser:
    logger.debug("Requiring authentication for a webpage")

    return _authenticate(
        request,
        database,
        UnauthorizedPageError("Not authenticated"),
    )


def require_authentication_api(
    request: Request,
    database: DatabaseDep,
) -> AuthenticatedUser:
    logger.debug("Requiring authentication for an API endpoint")

    return _authenticate(
        request,
        database,
        UnauthorizedError("Not authenticated"),
    )


def require_admin_authorization_page(
    request: Request,
    database: DatabaseDep,
) -> AuthenticatedUser:
    logger.debug("Requiring admin authorization for a webpage")

    auth = _authenticate(
        request,
        database,
        UnauthorizedPageError("Not authenticated"),
    )

    if not auth.user.is_admin:
        logger.debug("User is not an admin, access denied")

        msg = "Access denied"
        raise ForbiddenError(msg)

    return auth


def require_admin_authorization_api(
    request: Request,
    database: DatabaseDep,
) -> AuthenticatedUser:
    logger.debug("Requiring admin authorization for an API endpoint")

    auth = _authenticate(
        request,
        database,
        UnauthorizedError("Not authenticated"),
    )

    if not auth.user.is_admin:
        logger.debug("User is not an admin, access denied")

        msg = "Access denied"
        raise ForbiddenError(msg)

    return auth


ConfigDep = Annotated[Config, Depends(get_config)]
DatabaseDep = Annotated[Database, Depends(get_database)]

PageAuthDep = Annotated[
    AuthenticatedUser,
    Depends(require_authentication_page),
]
APIAuthDep = Annotated[AuthenticatedUser, Depends(require_authentication_api)]

AdminPageAuthDep = Annotated[
    AuthenticatedUser,
    Depends(require_admin_authorization_page),
]
AdminAPIAuthDep = Annotated[
    AuthenticatedUser,
    Depends(require_admin_authorization_api),
]

ConnectionManagerDep = Annotated[
    ConnectionManager,
    Depends(get_connection_manager),
]
