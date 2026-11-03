# type: ignore[ty:empty-body]


import logging
from collections.abc import Sequence  # noqa: TC003

from fastapi import status
from fastapi_error_map import ErrorAwareRouter

from remote_mac_server.models import (  # noqa: TC001
    Reservation,
    EndSessionRequest,
    CancelReservationRequest,
    CreateReservationRequest,
    UpdateReservationRequest,
    StartUnplannedSessionRequest,
    StartUnplannedSessionResponse,
    ChangeReservationPasswordRequest,
    ChangeReservationPasswordResponse,
)
from remote_mac_server.exceptions import ForbiddenError, UnauthorizedError
from remote_mac_server.dependencies import (  # noqa: TC001
    APIAuthDep,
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
def list_reservations(*, auth: APIAuthDep) -> Sequence[Reservation]:
    pass


@router.post("/")
def create_reservation(
    body: CreateReservationRequest,
    *,
    auth: APIAuthDep,
) -> Reservation:
    pass


@router.put("/")
def update_reservation(
    body: UpdateReservationRequest,
    *,
    auth: APIAuthDep,
) -> Reservation:
    pass


@router.post("/cancel")
def cancel_reservation(
    body: CancelReservationRequest,
    *,
    auth: APIAuthDep,
) -> Reservation:
    pass


@router.post("/change-password")
def change_reservation_password(
    body: ChangeReservationPasswordRequest,
    *,
    auth: APIAuthDep,
) -> ChangeReservationPasswordResponse:
    pass


@router.post("/start-unplanned-session")
def start_unplanned_session(
    body: StartUnplannedSessionRequest,
    *,
    auth: APIAuthDep,
) -> StartUnplannedSessionResponse:
    pass


@router.post("/end-session")
def end_session(body: EndSessionRequest, *, auth: APIAuthDep) -> Reservation:
    pass
