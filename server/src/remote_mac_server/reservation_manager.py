import logging
import secrets
from datetime import datetime

import requests

from remote_mac_server.email import Email, send_email
from remote_mac_server.config import Config  # noqa: TC001
from remote_mac_server.database import Database  # noqa: TC001

logger = logging.getLogger(__name__)


def end_reservations(database: Database, config: Config) -> None:
    logger.debug("Ending reservations")

    now = datetime.now().astimezone() - config.reservation.safety_gap
    reservations = database.end_reservations(now)

    logger.debug(f"Ended reservations {reservations}")


def start_reservations(database: Database, config: Config) -> None:
    logger.debug("Starting reservations")

    now = datetime.now().astimezone() + config.reservation.safety_gap
    entries = database.get_starting_entries(now)

    logger.debug(f"Got entries to be started {entries}")

    for entry in entries:
        password = "".join(
            secrets.choice(config.password.alphabet)
            for _ in range(config.password.length)
        )

        # TODO: Set the remote access password & handle failures

        # Send the email notification
        email_subject = config.email.subject
        email_body = config.email.body.format(
            machine=entry.machine,
            remote_id=entry.remote_id,
            start=entry.start.strftime(config.email.datetime_format),
            end=entry.end.strftime(config.email.datetime_format),
            password=password,
        )

        email = Email(
            sender_name=config.email.sender_name,
            sender_email=config.email.sender_email,
            recipient_email=entry.email,
            subject=email_subject,
            body=email_body,
        )

        response = send_email(
            api_base_url=config.email.api_base_url,
            api_key=config.email.api_key,
            domain=config.email.domain,
            email=email,
            timeout=1,
        )

        logger.info(
            f"Sent an email: {email}"
            f", got a {response.status_code} response {response.json}",
        )

        if response.status_code != requests.codes.ok:
            continue

        # Update the reservation status
        database.start_reservation(entry.id)


async def update(database: Database, config: Config) -> None:
    logger.debug("Updating reservations")

    end_reservations(database, config)
    start_reservations(database, config)
