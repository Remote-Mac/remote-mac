import logging
import secrets
from datetime import datetime

from fastapi import status

from remote_mac_server.mail import send_email
from remote_mac_server.config import Config  # noqa: TC001
from remote_mac_server.database import Database  # noqa: TC001
from remote_mac_server.mail.render import (
    ResevationStartEmailContext,
    render_reservation_start_email,
)
from remote_mac_server.connection_manager import (
    ConnectionManager,
    CommandRejectedError,
    ClientUnavailableError,
)

logger = logging.getLogger(__name__)


async def end_reservations(
    database: Database,
    config: Config,
    manager: ConnectionManager,
) -> None:
    logger.info("Ending reservations")

    now = datetime.now().astimezone() - config.reservation.safety_gap

    entries = database.get_ending_entries(now)

    logger.debug(f"Got entries to be ended {entries}")

    for entry in entries:
        logger.debug(f"Ending reservation {entry}")

        try:
            await manager.clear_reservation(
                client_id=entry.machine,
                reservation_id=entry.id,
            )
        except (ClientUnavailableError, CommandRejectedError) as e:
            logger.warning(f"Failed to end reservation {entry.id}, got {e!r}")
            return

        # Update the reservation status
        database.end_reservation(entry.id)


async def start_reservations(
    database: Database,
    config: Config,
    manager: ConnectionManager,
) -> None:
    logger.info("Starting reservations")

    now = datetime.now().astimezone() + config.reservation.safety_gap
    entries = database.get_starting_entries(now)

    logger.debug(f"Got entries to be started {entries}")

    for entry in entries:
        password = "".join(
            secrets.choice(config.password.alphabet)
            for _ in range(config.password.length)
        )

        logger.debug(f"Starting reservation {entry}")

        try:
            await manager.set_reservation(
                client_id=entry.machine,
                reservation_id=entry.id,
                start=entry.start,
                end=entry.end,
                password=password,
            )
        except (ClientUnavailableError, CommandRejectedError) as e:
            logger.warning(
                f"Failed to start reservation {entry.id}, got {e!r}",
            )
            return

        # Send the email notification

        timezone_label = ""
        if entry.start.tzinfo is not None:
            tzname = entry.start.tzinfo.tzname(None)
            if tzname is not None:
                timezone_label = tzname

        start = entry.start.strftime(config.email.datetime_format)
        end = entry.end.strftime(config.email.datetime_format)

        context = ResevationStartEmailContext(
            recipient_email=entry.email,
            recipient_name=None,
            sender_email=config.email.sender_email,
            sender_name=config.email.sender_name,
            timezone_label=timezone_label,
            remote_id=entry.remote_id,
            password=password,
            app_name=config.access_app.name,
            app_url=config.access_app.url,
            machine=entry.machine,
            start=start,
            end=end,
        )
        email = render_reservation_start_email(
            "reservation-start",
            "uk",
            context,
        )

        response = send_email(
            api_base_url=config.email.api_base_url,
            api_key=config.email.api_key,
            domain=config.email.domain,
            email=email,
            timeout=1,
        )

        logger.info(
            f"Sent an email for reservation {entry.id}"
            f", got a {response.status_code} response {response.json}",
        )

        if response.status_code != status.HTTP_200_OK:
            logger.warning(
                f"Failed to send an email for reservation {entry.id}",
            )
            continue

        # Update the reservation status
        database.start_reservation(entry.id)


async def update(
    database: Database,
    config: Config,
    manager: ConnectionManager,
) -> None:
    logger.info("Updating reservations")

    await end_reservations(database, config, manager)
    await start_reservations(database, config, manager)
