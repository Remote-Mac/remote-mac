import hashlib
import logging
import secrets
from uuid import uuid4
from typing import TYPE_CHECKING, Any
from datetime import datetime, timedelta
from collections.abc import Sequence  # noqa: TC003

from fastapi import HTTPException, status
from google.oauth2 import id_token
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi_error_map import ErrorAwareRouter
from google.auth.transport import requests as g_requests
from google.auth.exceptions import GoogleAuthError

from remote_mac_server.models import (
    AuthSession,
    Reservation,
    ReservationType,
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


def _get_time_range_gaps(
    ranges: Sequence[tuple[datetime, datetime]],
    boundary_start: datetime,
    boundary_end: datetime,
    safety_gap: timedelta,
    ignore_gap: timedelta,
) -> Sequence[tuple[datetime, datetime]]:
    gaps: Sequence[tuple[datetime, datetime]] = []

    cursor = boundary_start

    for range_start, range_end in ranges:
        start = range_start - safety_gap
        end = range_end + safety_gap

        if (start - cursor) >= ignore_gap:
            gaps.append((cursor, start))

        cursor = max(cursor, end)

    if (boundary_end - cursor) >= ignore_gap:
        gaps.append((cursor, boundary_end))

    return gaps


@router.post("/auth/verify")
def verify(
    body: VerifyGoogleTokenRequest,
    *,
    database: DatabaseDep,
    config: ConfigDep,
) -> JSONResponse:
    forbidden = ForbiddenError("Access denied")

    logger.info("Processing an authentication request")

    try:
        claims: Mapping[str, Any] = id_token.verify_oauth2_token(
            body.credential,
            g_requests.Request(),
            config.auth.google_client_id,
            clock_skew_in_seconds=10,
        )

    except (ValueError, GoogleAuthError) as e:
        logger.warning("Invalid Google token, access denied")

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


@router.post("/logout")
async def logout(
    *,
    auth: APIAuthDep,
    database: DatabaseDep,
) -> RedirectResponse:
    logger.info("Processing a logout request")

    database.delete_auth_session(auth.session.token_hash)

    response = RedirectResponse(
        "/login",
        status_code=status.HTTP_303_SEE_OTHER,
    )
    response.delete_cookie(
        "session",
        httponly=True,
        secure=True,
        samesite="strict",
    )

    return response


@router.get("/machines")
def list_machines(*, auth: APIAuthDep, database: DatabaseDep) -> Sequence[str]:
    logger.info(f"Processing a list machines request by {auth.user}")
    return database.list_machine_identifiers()


@router.post("/availability")
def list_availability(
    body: ListAvailabilityRequest,
    *,
    auth: APIAuthDep,
    database: DatabaseDep,
    config: ConfigDep,
) -> Sequence[AvailabilityEntry]:
    logger.info(
        f"Processing a list availability request {body} by {auth.user}",
    )

    start = body.start
    end = start + timedelta(days=1)

    machines = database.list_machine_identifiers()
    if body.machine not in machines:
        logger.debug(
            f"List availability request for a non-existent"
            f" machine {body.machine!r}",
        )

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Bad machine ID",
        )

    reserved_time = database.get_reserved_time(
        machine=body.machine,
        start=start,
        end=end,
    )

    _rt = [
        f"{start.isoformat()} – {end.isoformat()}"  # noqa: RUF001
        for start, end in reserved_time
    ]
    logger.debug(f"Got reserved time {_rt}")

    gaps = _get_time_range_gaps(
        ranges=reserved_time,
        boundary_start=start,
        boundary_end=end,
        safety_gap=config.reservation.safety_gap,
        ignore_gap=config.reservation.min_duration,
    )

    available_time = [
        AvailabilityEntry(start=start, end=end) for start, end in gaps
    ]

    logger.debug(f"Got available time {available_time}")

    return available_time


@router.get("/reservations")
def list_reservations(
    *,
    auth: APIAuthDep,
    database: DatabaseDep,
) -> Sequence[MinimalReservation]:
    logger.info(f"Processing a list reservations request by {auth.user}")
    return database.get_reservations_for_user(user_id=auth.user.google_id)


@router.post("/reservations")
def create_reservation(
    body: CreateReservationSelfRequest,
    *,
    auth: APIAuthDep,
    database: DatabaseDep,
    config: ConfigDep,
) -> MinimalReservation:
    logger.info(f"Processing a create reservation request by {auth.user}")

    if body.start >= body.end:
        logger.debug("Reservation request with start time not before end time")

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="End time must be after start time",
        )

    # Disallow creating reservation with start time too far in the past
    now = datetime.now().astimezone()
    now = now.replace(second=0, microsecond=0)  # Floor datatime to minutes
    if (now - body.start) > timedelta(seconds=20):
        logger.debug(
            f"Reservation request with start time {body.start.isoformat()}"
            " too far in the past",
        )

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Start time must not be too far in the past",
        )

    # Disallow creating reservation with end time too far in the future
    now = datetime.now().astimezone()
    if (body.end - now) > config.reservation.future_cutoff:
        logger.debug(
            f"Reservation request with end time {body.end.isoformat()}"
            " too far in the future",
        )

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="End time must not be too far in the future",
        )

    # Enforce minimum reservation duration
    duration = body.end - body.start
    if duration < config.reservation.min_duration:
        logger.debug(
            f"Reservation request with duration {duration}"
            f" is smaller than min duration {config.reservation.min_duration}",
        )

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Reservation duration is too small",
        )

    # Enforce maximum reservation duration
    duration = body.end - body.start
    if duration > config.reservation.max_duration:
        logger.debug(
            f"Reservation request with duration {duration}"
            f" is larger than max duration {config.reservation.max_duration}",
        )

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Reservation duration is too large",
        )

    # Enforce maximum active reservation number
    def _is_active(reservation: MinimalReservation) -> bool:
        return reservation.status in (
            ReservationStatus.PLANNED,
            ReservationStatus.STARTED,
        )

    reservations = database.get_reservations_for_user(auth.user.google_id)
    _active_reservations = tuple(filter(_is_active, reservations))
    if len(_active_reservations) >= config.reservation.max_active:
        logger.debug(
            f"Reservation request with {len(_active_reservations)}"
            f" active reservations which is more or equal to the max of"
            f" {config.reservation.max_active} active reservations",
        )

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Too many active reservations",
        )

    # Verify the requested machine exists
    machines = database.list_machine_identifiers()
    if body.machine not in machines:
        logger.debug(
            f"Reservation request for a non-existent machine {body.machine!r}",
        )

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Bad machine ID",
        )

    # Verify the reservation does not overlap with existing reservations
    reserved_time = database.get_reserved_time(
        machine=body.machine,
        start=body.start - config.reservation.safety_gap,
        end=body.end + config.reservation.safety_gap,
    )

    _rt = [
        f"{start.isoformat()} – {end.isoformat()}"  # noqa: RUF001
        for start, end in reserved_time
    ]
    logger.debug(f"Got reserved time {_rt}")

    if reserved_time:
        logger.debug(
            "Reservation request for unavailable time range"
            f" start={body.start.isoformat()}, end={body.end.isoformat()}",
        )

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Time range is not available for reservation",
        )

    # Create a reservation
    reservation = Reservation(
        id=str(uuid4()),
        machine_id=body.machine,
        user_google_id=auth.user.google_id,
        status=ReservationStatus.PLANNED,
        start=body.start,
        end=body.end,
        type=ReservationType.USER,
    )

    database.create_reservation(reservation)

    return MinimalReservation(
        machine=reservation.machine_id,
        status=reservation.status,
        start=reservation.start,
        end=reservation.end,
    )
