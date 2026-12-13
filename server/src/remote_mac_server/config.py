# type: ignore[ty:invalid-assignment], `getenv_str` and `getenv_int` never return `None` when `required=True`

import logging
import traceback
from pathlib import Path
from datetime import timedelta
from dataclasses import dataclass

from dotenv import load_dotenv

from remote_mac_server.utils import getenv_int, getenv_str
from remote_mac_server.utils.env import getenv_float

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
class EmailConfig:
    api_key: str
    api_base_url: str
    domain: str
    sender_name: str
    sender_email: str
    datetime_format: str


@dataclass(frozen=True)
class AccessAppConfig:
    name: str
    url: str


@dataclass(frozen=True)
class PasswordConfig:
    alphabet: str
    length: int


@dataclass(frozen=True)
class SchedulerConfig:
    interval: timedelta


@dataclass(frozen=True)
class ConnectionManagerConfig:
    protocol_version: int
    liveness_timeout: float
    ack_timeout: float


@dataclass(frozen=True)
class Config:
    server: WebServerConfig
    database: DatabaseConfig
    auth: AuthConfig
    reservation: ReservationConfig
    email: EmailConfig
    access_app: AccessAppConfig
    password: PasswordConfig
    scheduler: SchedulerConfig
    conn_manager: ConnectionManagerConfig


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

        # Email
        api_key: str = getenv_str("EMAIL_API_KEY", required=True)
        api_base_url: str = getenv_str("EMAIL_API_BASE_URL", required=True)
        domain: str = getenv_str("EMAIL_DOMAIN", required=True)
        sender_name: str = getenv_str("EMAIL_SENDER_NAME", required=True)
        sender_email: str = getenv_str("EMAIL_SENDER_EMAIL", required=True)
        datetime_format: str = getenv_str(
            "EMAIL_DATETIME_FORMAT",
            required=True,
        )

        # Access app
        name: str = getenv_str("ACCESS_APP_NAME", required=True)
        url: str = getenv_str("ACCESS_APP_URL", required=True)

        # Password
        alphabet: str = getenv_str("PASSWORD_ALPHABET", required=True)
        length: int = getenv_int("PASSWORD_LENGTH", required=True)

        # Scheduler
        _interval_seconds: int = getenv_int(
            "SCHEDULER_INTERVAL_SECONDS",
            required=True,
        )
        interval: timedelta = timedelta(seconds=_interval_seconds)

        # Connection manager
        protocol_version: int = getenv_int(
            "WSCC_PROTOCOL_VERSION",
            required=True,
        )
        liveness_timeout: float = getenv_float(
            "WSCC_LIVENESS_TIMEOUT",
            required=True,
        )
        ack_timeout: float = getenv_float("WSCC_ACK_TIMEOUT", required=True)

    except ValueError as e:
        logger.warning(f"Loading config failed with {e!r}")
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
        email=EmailConfig(
            api_key=api_key,
            api_base_url=api_base_url,
            domain=domain,
            sender_name=sender_name,
            sender_email=sender_email,
            datetime_format=datetime_format,
        ),
        access_app=AccessAppConfig(name=name, url=url),
        password=PasswordConfig(alphabet=alphabet, length=length),
        scheduler=SchedulerConfig(interval=interval),
        conn_manager=ConnectionManagerConfig(
            protocol_version=protocol_version,
            liveness_timeout=liveness_timeout,
            ack_timeout=ack_timeout,
        ),
    )
