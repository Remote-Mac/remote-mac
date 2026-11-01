import logging

from fastapi import APIRouter
from fastapi.responses import FileResponse

logger = logging.getLogger(__name__)


router = APIRouter()


@router.get("/login")
def login() -> FileResponse:
    return FileResponse("static/public/login.html")
