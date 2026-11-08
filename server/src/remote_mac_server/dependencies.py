import hashlib
import logging
from typing import TYPE_CHECKING, Annotated
from datetime import datetime
from functools import lru_cache

from fastapi import Depends, Request

from remote_mac_server.config import Config
from remote_mac_server.config import load_config as _load_config
from remote_mac_server.models import AuthSession
from remote_mac_server.database import Database
from remote_mac_server.exceptions import (
    UnauthorizedError,
    UnauthorizedPageError,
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


def _authenticate(
    request: Request,
    database: DatabaseDep,
    unauthorized: Exception,
) -> AuthSession:
    session_token = request.cookies.get("session")

    if session_token is None:
        logger.debug("Got no session token, access denied")

        raise unauthorized

    session_token_hash = hashlib.sha256(session_token.encode()).hexdigest()

    session = database.read_auth_session(session_token_hash)

    logger.debug(f"Read a session {session}")

    if session is None:
        logger.debug("Got no session for this token, access denied")
        raise unauthorized

    if session.expires_at < datetime.now().astimezone():
        logger.debug("Got an expired token, access denied")
        raise unauthorized

    return session


def require_authentication_page(
    request: Request,
    database: DatabaseDep,
) -> AuthSession:
    logger.debug("Requiring authentication for a webpage")

    return _authenticate(
        request,
        database,
        UnauthorizedPageError("Not authenticated"),
    )


def require_authentication_api(
    request: Request,
    database: DatabaseDep,
) -> AuthSession:
    logger.debug("Requiring authentication for an API endpoint")

    return _authenticate(
        request,
        database,
        UnauthorizedError("Not authenticated"),
    )


ConfigDep = Annotated[Config, Depends(get_config)]
DatabaseDep = Annotated[Database, Depends(get_database)]
PageAuthDep = Annotated[AuthSession, Depends(require_authentication_page)]
APIAuthDep = Annotated[AuthSession, Depends(require_authentication_api)]
