import hashlib
import logging
from collections.abc import Sequence  # noqa: TC003

from fastapi import HTTPException, status
from fastapi_error_map import ErrorAwareRouter

from remote_mac_server.models import (
    Machine,
    CreateMachineRequest,
    DeleteMachineRequest,
    UpdateMachineRequest,
    ChangeMachinePasswordRequest,
    ChangeMachinePasswordResponse,
)
from remote_mac_server.exceptions import ForbiddenError, UnauthorizedError
from remote_mac_server.dependencies import DatabaseDep, AdminAPIAuthDep  # noqa: TC001

logger = logging.getLogger(__name__)


router = ErrorAwareRouter(
    prefix="/admin/machines",
    error_map={
        UnauthorizedError: status.HTTP_401_UNAUTHORIZED,
        ForbiddenError: status.HTTP_403_FORBIDDEN,
    },
)


@router.get("/")
def list_machines(
    *,
    auth: AdminAPIAuthDep,
    database: DatabaseDep,
) -> Sequence[Machine]:
    logger.info("Processing a list machines admin request")
    return database.get_machines()


@router.post("/")
def create_machine(
    body: CreateMachineRequest,
    *,
    auth: AdminAPIAuthDep,
    database: DatabaseDep,
) -> Machine:
    logger.info("Processing a create machine admin request")

    token_hash = hashlib.sha256(body.token_plaintext.encode()).hexdigest()

    machine = Machine(
        id=body.id,
        remote_id=body.remote_id,
        token_hash=token_hash,
    )

    database.create_machine(machine)
    machine = database.find_machine(machine.id)

    if machine is None:
        logger.warning("Failed to find a just created machine")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)

    return machine


@router.put("/")
def update_machine(
    body: UpdateMachineRequest,
    *,
    auth: AdminAPIAuthDep,
    database: DatabaseDep,
) -> Machine:
    logger.info("Processing an update machine admin request")

    database.update_machine(id=body.old.id, machine=body.new)
    machine = database.find_machine(body.new.id)

    if machine is None:
        logger.warning("Failed to find a just updated machine")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)

    return machine


@router.post("/delete")
def delete_machine(
    body: DeleteMachineRequest,
    *,
    auth: AdminAPIAuthDep,
    database: DatabaseDep,
) -> None:
    logger.info("Processing a delete machine admin request")
    database.delete_machine(body.id)


@router.post("/change-password")
def change_machine_password(
    body: ChangeMachinePasswordRequest,
    *,
    auth: AdminAPIAuthDep,
) -> ChangeMachinePasswordResponse:
    logger.info("Processing a change machine password admin request")
    # TODO: remove the mock
    return ChangeMachinePasswordResponse(id=body.id, password="NEW PASSWORD")  # noqa: S106
