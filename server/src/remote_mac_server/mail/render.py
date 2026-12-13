from pydantic import BaseModel

from remote_mac_server.templating import templates

from .main import RenderedEmail


class ResevationStartEmailContext(BaseModel):
    recipient_email: str
    recipient_name: str | None = None
    sender_email: str
    sender_name: str | None = None
    timezone_label: str
    remote_id: str
    password: str
    app_name: str
    app_url: str
    machine: str
    start: str
    end: str


def render_reservation_start_email(
    name: str,
    language: str,
    context: ResevationStartEmailContext,
) -> RenderedEmail:
    if context.sender_name:
        sender = f"{context.sender_name} <{context.sender_email}>"
    else:
        sender = f"<{context.sender_email}>"

    if context.recipient_name:
        recipient = f"{context.recipient_name} <{context.recipient_email}>"
    else:
        recipient = f"<{context.recipient_email}>"

    ctx = context.model_dump()

    return RenderedEmail(
        recipient=recipient,
        sender=sender,
        subject=templates.get_template(
            f"mail/{language}/{name}.subject",
        ).render(ctx),
        body_html=templates.get_template(
            f"mail/{language}/{name}.html",
        ).render(ctx),
    )
