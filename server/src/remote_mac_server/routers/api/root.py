# type: ignore[ty:empty-body]


import hashlib
import logging
import secrets
from typing import TYPE_CHECKING, Any
from datetime import datetime
from collections.abc import Sequence  # noqa: TC003

from fastapi import HTTPException, status
from google.oauth2 import id_token
from fastapi.responses import JSONResponse
from fastapi_error_map import ErrorAwareRouter
from google.auth.transport import requests as g_requests
from google.auth.exceptions import GoogleAuthError

from remote_mac_server.models import (
    AuthSession,
    Reservation,
    AvailabilityEntry,
    MinimalReservation,
    ListAvailabilityRequest,
    VerifyGoogleTokenRequest,
    CreateReservationSelfRequest,
)
from remote_mac_server.exceptions import ForbiddenError, UnauthorizedError
from remote_mac_server.dependencies import ConfigDep, APIAuthDep, DatabaseDep  # noqa: TC001

from .users import router as router_users
from .machines import router as router_machines
from .reservations import router as router_reservations

if TYPE_CHECKING:
    from collections.abc import Mapping


logger = logging.getLogger(__name__)


router = ErrorAwareRouter(
    prefix="/api",
    error_map={
        UnauthorizedError: status.HTTP_401_UNAUTHORIZED,
        ForbiddenError: status.HTTP_403_FORBIDDEN,
    },
)

router.include_router(router_users, tags=["User management"])
router.include_router(router_machines, tags=["Machine management"])
router.include_router(router_reservations, tags=["Reservation management"])


def _safe_next(value: str | None, default: str = "/") -> str:
    """Only allow same-site relative paths."""
    if (
        value
        and value.startswith("/")
        and not value.startswith("//")
        and "\\" not in value
    ):
        return value
    return default


@router.post("/auth/verify")
def verify(
    body: VerifyGoogleTokenRequest,
    *,
    database: DatabaseDep,
    config: ConfigDep,
) -> JSONResponse:
    forbidden = ForbiddenError("Access denied")

    logger.debug(f"Processing an authentication request {body}")

    try:
        claims: Mapping[str, Any] = id_token.verify_oauth2_token(
            body.credential,
            g_requests.Request(),
            config.auth.google_client_id,
        )

    except (ValueError, GoogleAuthError) as e:
        logger.debug("Invalid Google token, access denied")

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid Google token",
        ) from e

    user_data: Mapping[str, str] = {
        "user_id": claims["sub"],
        "user_email": claims["email"],
    }

    logger.debug(f"Checking the user {user_data}")

    user = database.find_user(**user_data)

    if user is None:
        logger.debug("The user does not exist, access denied")
        raise forbidden

    if user.is_enabled is False:
        logger.debug("The user is disabled, access denied")
        raise forbidden

    database.fill_missing_user_identifiers(**user_data)

    logger.debug("Creating a session")

    session_token = secrets.token_urlsafe(32)
    _session_token_hash = hashlib.sha256(session_token.encode()).hexdigest()

    now = datetime.now().astimezone()
    issued_at = now
    expires_at = now + config.auth.session_token_ttl

    session = AuthSession(
        token_hash=_session_token_hash,
        issued_at=issued_at,
        expires_at=expires_at,
        user_id=claims["sub"],
        user_email=claims["email"],
        user_name=claims["name"],
        host_domain=claims["hd"],
    )

    database.create_auth_session(session)

    logger.debug(f"Created a session {session}")

    response = JSONResponse({"redirect": _safe_next(body.next)})

    cookie_ttl = int(config.auth.session_token_ttl.total_seconds())
    response.set_cookie(
        "session",
        session_token,
        max_age=cookie_ttl,
        httponly=True,
        secure=True,
        samesite="strict",
    )

    logger.debug(f"Sending a response {response.body} with a session cookie")

    return response


@router.get("/machines")
def list_machines(*, auth: APIAuthDep) -> Sequence[str]:
    pass


@router.post("/availability")
def list_availability(
    body: ListAvailabilityRequest,
    *,
    auth: APIAuthDep,
) -> Sequence[AvailabilityEntry]:
    pass


@router.get("/reservations")
def list_reservations(*, auth: APIAuthDep) -> Sequence[MinimalReservation]:
    pass


@router.post("/reservations")
def create_reservation(
    body: CreateReservationSelfRequest,
    *,
    auth: APIAuthDep,
) -> MinimalReservation:
    pass
