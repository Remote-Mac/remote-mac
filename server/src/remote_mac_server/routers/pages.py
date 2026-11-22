import logging
from urllib.parse import urlencode

from fastapi import Request, status
from fastapi.responses import FileResponse, RedirectResponse
from fastapi_error_map import ErrorAwareRouter

from remote_mac_server.exceptions import ForbiddenError, UnauthorizedError
from remote_mac_server.dependencies import PageAuthDep, AdminPageAuthDep  # noqa: TC001

logger = logging.getLogger(__name__)


router = ErrorAwareRouter(
    warn_on_unmapped=False,
    error_map={
        UnauthorizedError: status.HTTP_401_UNAUTHORIZED,
        ForbiddenError: status.HTTP_403_FORBIDDEN,
    },
)


def redirect_to_login_error_handler(
    request: Request,
    _: Exception,
) -> RedirectResponse:
    """Redirect to the login page with the original path preserved in
    the URL query.
    """
    target = request.url.path

    if request.url.query:
        target += f"?{request.url.query}"

    logger.debug(f"Redirecting to login from: {target!r}")

    return RedirectResponse(
        f"/login?{urlencode({'next': target})}",
        status_code=status.HTTP_303_SEE_OTHER,
    )


@router.get("/")
def main(*, _: PageAuthDep) -> FileResponse:
    return FileResponse("static/private/index.html")


@router.get("/admin")
def admin(*, _: AdminPageAuthDep) -> FileResponse:
    return FileResponse("static/private/admin/index.html")


@router.get("/admin/users")
def admin_users(*, _: AdminPageAuthDep) -> FileResponse:
    return FileResponse("static/private/admin/users.html")


@router.get("/admin/machines")
def admin_machines(*, _: AdminPageAuthDep) -> FileResponse:
    return FileResponse("static/private/admin/machines.html")


@router.get("/admin/sessions")
def admin_sessions(*, _: AdminPageAuthDep) -> FileResponse:
    return FileResponse("static/private/admin/sessions.html")


@router.get("/admin/reservations")
def admin_reservations(*, _: AdminPageAuthDep) -> FileResponse:
    return FileResponse("static/private/admin/reservations.html")
