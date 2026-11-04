# type: ignore[ty:empty-body]


import hashlib
import logging
import secrets
from typing import TYPE_CHECKING, Any
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from collections.abc import Sequence  # noqa: TC003

from fastapi import HTTPException, status
from google.oauth2 import id_token
from fastapi.responses import JSONResponse
from fastapi_error_map import ErrorAwareRouter
from google.auth.transport import requests as g_requests
from google.auth.exceptions import GoogleAuthError

from remote_mac_server.models import (
    AuthSession,
    AvailabilityEntry,
    ReservationStatus,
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
    # TODO: remove the mock
    return (
        "iMac №1",
        "iMac №2",
        "iMac №3",
        "iMac №4",
        "iMac №5",
        "iMac №6",
        "iMac №7",
        "iMac №8",
        "iMac №9",
        "iMac №10",
    )


@router.post("/availability")
def list_availability(
    body: ListAvailabilityRequest,
    *,
    auth: APIAuthDep,
) -> Sequence[AvailabilityEntry]:
    # TODO: remove the mock
    dt = datetime(  # noqa: DTZ001
        year=body.date.year,
        month=body.date.month,
        day=body.date.day,
    )
    date_start = dt.astimezone(tz=ZoneInfo(body.timezone))
    date_end = date_start + timedelta(days=1)

    # WARNING: this mock uses a hardcoded timezone, so the result may be
    #          incorrect (off by one day) near midnight in the hardcoded
    #          timezone. In the actual implementation, `date_start` and
    #          `date_end` shall be used.
    d0 = (
        datetime.today()
        .astimezone(tz=ZoneInfo("Europe/Kyiv"))
        .replace(hour=0, minute=0, second=0, microsecond=0)
    )
    d1 = d0 + timedelta(days=1)

    s1, e1 = d0.replace(hour=11, minute=10), d0.replace(hour=17, minute=50)
    s2, e2 = d0.replace(hour=20, minute=5), d0.replace(hour=22, minute=0)
    s3, e3 = d1.replace(hour=7, minute=30), d1.replace(hour=10, minute=0)
    s4, e4 = d1.replace(hour=17, minute=0), d1.replace(hour=22, minute=0)

    if body.date == d0.date():
        return (
            AvailabilityEntry(start=s1, end=e1),
            AvailabilityEntry(start=s2, end=e2),
        )

    if body.date == d1.date():
        return (
            AvailabilityEntry(start=s3, end=e3),
            AvailabilityEntry(start=s4, end=e4),
        )

    return []


@router.get("/reservations")
def list_reservations(*, auth: APIAuthDep) -> Sequence[MinimalReservation]:
    # TODO: remove the mock
    d0 = datetime.today().astimezone(tz=ZoneInfo("Europe/Kyiv"))
    d1 = d0 + timedelta(days=1)
    dm1 = d0 - timedelta(days=1)

    m1, t1 = "iMac №1", ReservationStatus.ENDED
    m2, t2 = "iMac №1", ReservationStatus.PLANNED
    m3, t3 = "iMac №4", ReservationStatus.CANCELED

    s1, e1 = dm1.replace(hour=11, minute=23), dm1.replace(hour=14, minute=0)
    s2, e2 = d1.replace(hour=14, minute=0), d1.replace(hour=17, minute=0)
    s3, e3 = d0.replace(hour=17, minute=30), d0.replace(hour=18, minute=0)

    return (
        MinimalReservation(machine=m1, status=t1, start=s1, end=e1),
        MinimalReservation(machine=m2, status=t2, start=s2, end=e2),
        MinimalReservation(machine=m3, status=t3, start=s3, end=e3),
    )


@router.post("/reservations")
def create_reservation(
    body: CreateReservationSelfRequest,
    *,
    auth: APIAuthDep,
) -> MinimalReservation:
    # TODO: remove the mock
    return MinimalReservation(
        machine=body.machine,
        status=ReservationStatus.PLANNED,
        start=body.start,
        end=body.end,
        password_sent=False,
    )
