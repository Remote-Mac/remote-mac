import logging

from fastapi import Request, APIRouter
from fastapi.responses import HTMLResponse  # noqa: TC002

from remote_mac_server.templating import templates
from remote_mac_server.dependencies import ConfigDep  # noqa: TC001

logger = logging.getLogger(__name__)


router = APIRouter()


@router.get("/login")
def login(request: Request, *, config: ConfigDep) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "web/login.html",
        context={"google_client_id": config.auth.google_client_id},
    )
