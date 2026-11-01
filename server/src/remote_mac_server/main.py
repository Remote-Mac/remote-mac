import logging

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from remote_mac_server.utils import setup_logging
from remote_mac_server.routers import api, pages, public, daemon_api
from remote_mac_server.exceptions import UnauthorizedPageError
from remote_mac_server.dependencies import get_config, get_database
from remote_mac_server.routers.pages import redirect_to_login_error_handler

logger = logging.getLogger(__name__)


def main() -> None:
    setup_logging(level=logging.INFO, logfile="server.log")

    config = get_config()

    _ = get_database()

    app = FastAPI()

    app.include_router(public, tags=["Public pages"])
    app.include_router(pages, tags=["Authenticated pages"])
    app.include_router(api)
    app.include_router(daemon_api, tags=["Daemon API"])

    app.mount(
        "/",
        StaticFiles(directory="static/public", html=True),
        name="static",
    )

    app.add_exception_handler(
        UnauthorizedPageError,
        redirect_to_login_error_handler,
    )

    uvicorn.run(
        app,
        host=config.server.host,
        port=config.server.port,
        log_config=None,
    )


if __name__ == "__main__":
    main()
