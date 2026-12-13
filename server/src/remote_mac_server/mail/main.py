from typing import TYPE_CHECKING
from dataclasses import dataclass

import requests
from pydantic import BaseModel

if TYPE_CHECKING:
    from collections.abc import Mapping


class RenderedEmail(BaseModel):
    recipient: str
    sender: str
    subject: str
    body_html: str


@dataclass
class EmailResponse:
    status_code: int
    json: Mapping


def send_email(
    api_base_url: str,
    api_key: str,
    domain: str,
    email: RenderedEmail,
    timeout: float = 5,
) -> EmailResponse:
    payload = {
        "from": email.sender,
        "to": email.recipient,
        "subject": email.subject,
        "html": email.body_html,
    }

    response = requests.post(
        f"https://{api_base_url}/v3/{domain}/messages",
        auth=("api", api_key),
        data=payload,
        timeout=timeout,
    )

    return EmailResponse(
        status_code=response.status_code,
        json=response.json(),
    )
