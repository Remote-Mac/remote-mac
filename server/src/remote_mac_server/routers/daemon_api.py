from fastapi import WebSocket, status
from fastapi_error_map import ErrorAwareRouter

from remote_mac_server.exceptions import ForbiddenError, UnauthorizedError

router = ErrorAwareRouter(
    prefix="/api/daemon",
    error_map={
        UnauthorizedError: status.HTTP_401_UNAUTHORIZED,
        ForbiddenError: status.HTTP_403_FORBIDDEN,
    },
)


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    pass
