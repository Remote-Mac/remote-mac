# type: ignore[ty:invalid-assignment], `getenv_str` and `getenv_int` never return `None` when `required=True`

import logging
import traceback
from pathlib import Path
from datetime import timedelta
from dataclasses import dataclass

from dotenv import load_dotenv

from remote_mac_server.utils import getenv_int, getenv_str

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class WebServerConfig:
    host: str
    port: int


@dataclass(frozen=True)
class DatabaseConfig:
    file: Path
    init_script: Path | None


@dataclass(frozen=True)
class AuthConfig:
    google_client_id: str
    session_token_ttl: timedelta


@dataclass(frozen=True)
class ReservationConfig:
    max_active: int
    min_duration: timedelta
    max_duration: timedelta
    future_cutoff: timedelta
    safety_gap: timedelta


@dataclass(frozen=True)
class Config:
    server: WebServerConfig
    database: DatabaseConfig
    auth: AuthConfig
    reservation: ReservationConfig


def load_config() -> Config:
    load_dotenv()

    try:
        # Webserver
        server_host: str = getenv_str("HOST", required=True)
        server_port: int = getenv_int("PORT", required=True)

        # Database
        _db_file: str = getenv_str("DB_FILE", required=True)
        db_file = Path(_db_file)

        _db_init_script: str | None = getenv_str(
            "DB_INIT_SCRIPT",
            required=False,
        )
        if _db_init_script is None:
            db_init_script = None
        else:
            db_init_script = Path(_db_init_script)

        # Auth
        google_client_id: str = getenv_str(
            "AUTH_GOOGLE_CLIENT_ID",
            required=True,
        )

        _session_token_ttl_seconds: int = getenv_int(
            "AUTH_SESSION_TOKEN_TTL_SECONDS",
            required=True,
        )
        session_token_ttl = timedelta(seconds=_session_token_ttl_seconds)

        # Reservation
        max_active: int = getenv_int("RESERVATION_MAX_ACTIVE", required=True)

        _min_duration_minutes: int = getenv_int(
            "RESERVATION_MIN_DURATION_MINUTES",
            required=True,
        )
        min_duration: timedelta = timedelta(minutes=_min_duration_minutes)

        _max_duration_minutes: int = getenv_int(
            "RESERVATION_MAX_DURATION_MINUTES",
            required=True,
        )
        max_duration: timedelta = timedelta(minutes=_max_duration_minutes)

        _future_cutoff_days: int = getenv_int(
            "RESERVATION_FUTURE_CUTOFF_DAYS",
            required=True,
        )
        future_cutoff: timedelta = timedelta(days=_future_cutoff_days)

        _safety_gap_minutes: int = getenv_int(
            "RESERVATION_SAFETY_GAP_MINUTES",
            required=True,
        )
        safety_gap: timedelta = timedelta(minutes=_safety_gap_minutes)

    except ValueError as e:
        logger.info(f"Loading config failed with {e!r}")
        logger.debug(traceback.format_exc())
        raise

    return Config(
        server=WebServerConfig(host=server_host, port=server_port),
        database=DatabaseConfig(
            file=db_file,
            init_script=db_init_script,
        ),
        auth=AuthConfig(
            google_client_id=google_client_id,
            session_token_ttl=session_token_ttl,
        ),
        reservation=ReservationConfig(
            max_active=max_active,
            min_duration=min_duration,
            max_duration=max_duration,
            future_cutoff=future_cutoff,
            safety_gap=safety_gap,
        ),
    )
