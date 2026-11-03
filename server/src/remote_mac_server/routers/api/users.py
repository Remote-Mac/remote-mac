# type: ignore[ty:empty-body]


import logging
from collections.abc import Sequence  # noqa: TC003

from fastapi import status
from fastapi_error_map import ErrorAwareRouter

from remote_mac_server.models import (  # noqa: TC001
    User,
    CreateUserRequest,
    DeleteUserRequest,
    UpdateUserRequest,
)
from remote_mac_server.exceptions import ForbiddenError, UnauthorizedError
from remote_mac_server.dependencies import (  # noqa: TC001
    APIAuthDep,
)

logger = logging.getLogger(__name__)


router = ErrorAwareRouter(
    prefix="/admin/users",
    error_map={
        UnauthorizedError: status.HTTP_401_UNAUTHORIZED,
        ForbiddenError: status.HTTP_403_FORBIDDEN,
    },
)


@router.get("/")
def list_users(*, auth: APIAuthDep) -> Sequence[User]:
    pass


@router.post("/")
def create_user(body: CreateUserRequest, *, auth: APIAuthDep) -> User:
    pass


@router.put("/")
def update_user(body: UpdateUserRequest, *, auth: APIAuthDep) -> User:
    pass


@router.post("/delete")
def delete_user(body: DeleteUserRequest, *, auth: APIAuthDep) -> None:
    pass
