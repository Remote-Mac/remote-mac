import logging
from uuid import uuid4
from collections.abc import Sequence  # noqa: TC003

from fastapi import HTTPException, status
from fastapi_error_map import ErrorAwareRouter

from remote_mac_server.models import (
    Reservation,
    EndSessionRequest,
    CancelReservationRequest,
    CreateReservationRequest,
    UpdateReservationRequest,
)
from remote_mac_server.exceptions import ForbiddenError, UnauthorizedError
from remote_mac_server.dependencies import (  # noqa: TC001
    DatabaseDep,
    AdminAPIAuthDep,
    ConnectionManagerDep,
)
from remote_mac_server.connection_manager import (
    CommandRejectedError,
    ClientUnavailableError,
)

logger = logging.getLogger(__name__)


router = ErrorAwareRouter(
    prefix="/admin/reservations",
    error_map={
        UnauthorizedError: status.HTTP_401_UNAUTHORIZED,
        ForbiddenError: status.HTTP_403_FORBIDDEN,
    },
)


@router.get("/")
def list_reservations(
    *,
    auth: AdminAPIAuthDep,
    database: DatabaseDep,
) -> Sequence[Reservation]:
    logger.info(f"Processing a list reservations admin request by {auth.user}")
    return database.get_reservations()


@router.post("/")
def create_reservation(
    body: CreateReservationRequest,
    *,
    auth: AdminAPIAuthDep,
    database: DatabaseDep,
) -> Reservation:
    logger.info(
        f"Processing a create reservation admin request by {auth.user}",
    )

    reservation = Reservation(
        id=str(uuid4()),
        machine_id=body.machine_id,
        user_google_id=body.user_google_id,
        status=body.status,
        start=body.start,
        end=body.end,
        type=body.type,
    )

    database.create_reservation(reservation)
    reservation = database.find_reservation(reservation.id)

    if reservation is None:
        logger.warning("Failed to find a just created reservation")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)

    return reservation


@router.put("/")
def update_reservation(
    body: UpdateReservationRequest,
    *,
    auth: AdminAPIAuthDep,
    database: DatabaseDep,
) -> Reservation:
    logger.info(
        f"Processing an update reservation admin request by {auth.user}",
    )

    database.update_reservation(id=body.old.id, reservation=body.new)
    reservation = database.find_reservation(body.new.id)

    if reservation is None:
        logger.warning("Failed to find a just updated reservation")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)

    return reservation


@router.post("/cancel")
def cancel_reservation(
    body: CancelReservationRequest,
    *,
    auth: AdminAPIAuthDep,
    database: DatabaseDep,
) -> None:
    logger.info(
        f"Processing a cancel reservation admin request by {auth.user}",
    )
    database.cancel_reservation(body.id)


@router.post("/end-session")
async def end_session(
    body: EndSessionRequest,
    *,
    auth: AdminAPIAuthDep,
    database: DatabaseDep,
    manager: ConnectionManagerDep,
) -> None:
    logger.info(f"Processing an end session admin request by {auth.user}")

    machine_id = database.get_machine_id_for_reservation(body.reservation_id)

    logger.debug(f"Ending reservation {body.reservation_id}")

    try:
        await manager.clear_reservation(
            client_id=machine_id,
            reservation_id=body.reservation_id,
        )
    except (ClientUnavailableError, CommandRejectedError) as e:
        logger.warning(
            f"Failed to end reservation {body.reservation_id}, got {e!r}",
        )
        return

    # Update the reservation status
    database.end_reservation(body.reservation_id)
