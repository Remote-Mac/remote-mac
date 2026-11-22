import logging
from collections.abc import Sequence  # noqa: TC003

from fastapi import HTTPException, status
from fastapi_error_map import ErrorAwareRouter

from remote_mac_server.models import (
    User,
    UserByEmail,
    UserByGoogleID,
    CreateUserRequest,
    DeleteUserRequest,
    UpdateUserRequest,
)
from remote_mac_server.exceptions import ForbiddenError, UnauthorizedError
from remote_mac_server.dependencies import APIAuthDep, DatabaseDep  # noqa: TC001

logger = logging.getLogger(__name__)


router = ErrorAwareRouter(
    prefix="/admin/users",
    error_map={
        UnauthorizedError: status.HTTP_401_UNAUTHORIZED,
        ForbiddenError: status.HTTP_403_FORBIDDEN,
    },
)


def make_user(
    *,
    email: str | None = None,
    google_id: str | None = None,
    is_enabled: bool = False,
    is_admin: bool = False,
) -> User:
    """Create `UserByGoogleID` or `UserByEmail` depending on what
    arguments were provided. Raise `ValueError` when neither `google_id`
    nor `email` were provided.
    """
    if google_id:
        return UserByGoogleID(
            email=email,
            google_id=google_id,
            is_enabled=is_enabled,
            is_admin=is_admin,
        )

    if email:
        return UserByEmail(
            email=email,
            google_id=google_id,
            is_enabled=is_enabled,
            is_admin=is_admin,
        )

    msg = "Got a user with neither `google_id` nor `email` set"
    raise ValueError(msg)


@router.get("/")
def list_users(*, auth: APIAuthDep, database: DatabaseDep) -> Sequence[User]:
    logger.debug("Processing a list users admin request")

    if not auth.user.is_admin:
        msg = "Access denied"
        raise ForbiddenError(msg)

    return database.get_users()


@router.post("/")
def create_user(
    body: CreateUserRequest,
    *,
    auth: APIAuthDep,
    database: DatabaseDep,
) -> User:
    logger.debug("Processing a create user admin request")

    if not auth.user.is_admin:
        msg = "Access denied"
        raise ForbiddenError(msg)

    user = make_user(
        email=body.email,
        google_id=body.google_id,
        is_enabled=body.is_enabled,
        is_admin=body.is_admin,
    )

    database.create_user(user)
    user = database.find_user(user_id=user.google_id, user_email=user.email)

    if user is None:
        logger.warning("Failed to find a just created user")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)

    return user


@router.put("/")
def update_user(
    body: UpdateUserRequest,
    *,
    auth: APIAuthDep,
    database: DatabaseDep,
) -> User:
    logger.debug("Processing an update user admin request")

    if not auth.user.is_admin:
        msg = "Access denied"
        raise ForbiddenError(msg)

    if not (body.old.google_id or body.old.email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Old user is invalid",
        )

    if not (body.new.google_id or body.new.email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New user is invalid",
        )

    user = make_user(
        email=body.new.email,
        google_id=body.new.google_id,
        is_enabled=body.new.is_enabled,
        is_admin=body.new.is_admin,
    )

    if body.old.google_id:
        database.update_user(user_id=body.old.google_id, user=user)

    elif body.old.email:
        database.update_user(user_email=body.old.email, user=user)

    user = database.find_user(user_id=user.google_id, user_email=user.email)

    if user is None:
        logger.warning("Failed to find a just updated user")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)

    return user


@router.post("/delete")
def delete_user(
    body: DeleteUserRequest,
    *,
    auth: APIAuthDep,
    database: DatabaseDep,
) -> None:
    logger.debug("Processing a delete user admin request")

    if not auth.user.is_admin:
        msg = "Access denied"
        raise ForbiddenError(msg)

    if body.google_id:
        database.delete_user(user_id=body.google_id)

    elif body.email:
        database.delete_user(user_email=body.email)
