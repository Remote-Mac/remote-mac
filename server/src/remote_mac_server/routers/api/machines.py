# type: ignore[ty:empty-body]


import logging
from collections.abc import Sequence  # noqa: TC003

from fastapi import status
from fastapi_error_map import ErrorAwareRouter

from remote_mac_server.models import (  # noqa: TC001
    Machine,
    CreateMachineRequest,
    DeleteMachineRequest,
    UpdateMachineRequest,
    ChangeMachinePasswordRequest,
    ChangeMachinePasswordResponse,
)
from remote_mac_server.exceptions import ForbiddenError, UnauthorizedError
from remote_mac_server.dependencies import APIAuthDep  # noqa: TC001

logger = logging.getLogger(__name__)


router = ErrorAwareRouter(
    prefix="/admin/machines",
    error_map={
        UnauthorizedError: status.HTTP_401_UNAUTHORIZED,
        ForbiddenError: status.HTTP_403_FORBIDDEN,
    },
)


@router.get("/")
def list_machines(*, auth: APIAuthDep) -> Sequence[Machine]:
    pass


@router.post("/")
def create_machine(body: CreateMachineRequest, *, auth: APIAuthDep) -> Machine:
    pass


@router.put("/")
def update_machine(body: UpdateMachineRequest, *, auth: APIAuthDep) -> Machine:
    pass


@router.post("/delete")
def delete_machine(body: DeleteMachineRequest, *, auth: APIAuthDep) -> None:
    pass


@router.post("/change-password")
def change_machine_password(
    body: ChangeMachinePasswordRequest,
    *,
    auth: APIAuthDep,
) -> ChangeMachinePasswordResponse:
    pass
