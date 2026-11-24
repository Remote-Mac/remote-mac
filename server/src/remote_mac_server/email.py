from typing import TYPE_CHECKING
from dataclasses import dataclass

import requests

if TYPE_CHECKING:
    from collections.abc import Mapping


@dataclass
class Email:
    subject: str
    body: str
    sender_email: str
    recipient_email: str
    sender_name: str | None = None
    recipient_name: str | None = None


@dataclass
class EmailResponse:
    status_code: int
    json: Mapping


def send_email(
    api_base_url: str,
    api_key: str,
    domain: str,
    email: Email,
    timeout: float = 5,
) -> EmailResponse:
    if email.sender_name:
        _from = f"{email.sender_name} <{email.sender_email}>"
    else:
        _from = f"<{email.sender_email}>"

    if email.recipient_name:
        _to = f"{email.recipient_name} <{email.recipient_email}>"
    else:
        _to = f"<{email.recipient_email}>"

    payload = {
        "from": _from,
        "to": _to,
        "subject": email.subject,
        "html": email.body,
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
