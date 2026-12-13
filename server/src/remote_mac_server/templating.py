from pathlib import Path

from jinja2 import (
    Environment,
    StrictUndefined,
    FileSystemLoader,
    select_autoescape,
)
from fastapi.templating import Jinja2Templates

TEMPLATES_DIR = Path(__file__).parent.parent.parent / "templates"

env = Environment(
    loader=FileSystemLoader(TEMPLATES_DIR),
    autoescape=select_autoescape(enabled_extensions=("html",)),
    undefined=StrictUndefined,
    trim_blocks=True,
    lstrip_blocks=True,
    auto_reload=False,
)

templates = Jinja2Templates(env=env)
