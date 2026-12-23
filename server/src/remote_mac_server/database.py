import logging
import sqlite3
from typing import TYPE_CHECKING, Any
from pathlib import Path
from datetime import datetime
from contextlib import closing

from remote_mac_server.models import (
    User,
    Machine,
    AuthSession,
    EndingEntry,
    Reservation,
    UserByEmail,
    MachineStatus,
    StartingEntry,
    UserByGoogleID,
    MinimalReservation,
)

if TYPE_CHECKING:
    from os import PathLike
    from collections.abc import Mapping, Sequence


logger = logging.getLogger(__name__)


class Database:
    def __init__(
        self,
        file: PathLike,
        init_script: PathLike | None = None,
    ) -> None:
        """Open a connection to the SQLite database file `file`. Execute
        SQL from `init_script` if it is not `None`.
        """
        self.file = file

        if init_script is not None:
            self._init_database(init_script)

    def _connect(self, file: PathLike) -> sqlite3.Connection:
        """Connect to an SQLite database file and return a new
        `Connection` instance.
        """
        sqlite3.register_adapter(datetime, self._adapt_datetime)
        sqlite3.register_converter("DATETIME", self._convert_datetime)

        connection = sqlite3.connect(
            file,
            detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES,
            autocommit=True,
        )
        connection.row_factory = sqlite3.Row

        connection.execute("PRAGMA journal_mode = WAL;")
        connection.execute("PRAGMA foreign_keys = ON;")

        connection.autocommit = False

        return connection

    def _init_database(self, file: PathLike) -> None:
        """Execute SQL from `file` on the database."""
        sql_script = Path(file).read_text()

        with closing(self._connect(self.file)) as connection:
            connection.executescript(sql_script)
            connection.commit()

    @staticmethod
    def _adapt_datetime(value: datetime) -> str:
        """Adapt a `datetime.datetime` object to an ISO 8601 date."""
        return value.isoformat(sep=" ", timespec="seconds")

    @staticmethod
    def _convert_datetime(value: bytes) -> datetime:
        """Convert an ISO 8601 datetime to a `datetime.datetime` object."""  # noqa: W505
        return datetime.fromisoformat(value.decode())

    @staticmethod
    def _make_user_from_row(row: sqlite3.Row) -> User:
        if row["google_id"]:
            return UserByGoogleID(
                email=row["email"],
                google_id=row["google_id"],
                is_enabled=row["is_enabled"],
                is_admin=row["is_admin"],
            )

        return UserByEmail(
            email=row["email"],
            google_id=row["google_id"],
            is_enabled=row["is_enabled"],
            is_admin=row["is_admin"],
        )

    @staticmethod
    def _make_machine_from_row(row: sqlite3.Row) -> Machine:
        return Machine(
            id=row["id"],
            remote_id=row["remote_id"],
            token_hash=row["token_hash"],
            status=row["status"],
            physical_status=row["physical_status"],
        )

    @staticmethod
    def _make_reservation_from_row(row: sqlite3.Row) -> Reservation:
        return Reservation(
            id=row["id"],
            machine_id=row["machine_id"],
            user_google_id=row["user_google_id"],
            status=row["status"],
            start=row["starts_at"],
            end=row["ends_at"],
            type=row["type"],
        )

    @staticmethod
    def _make_starting_entry_from_row(row: sqlite3.Row) -> StartingEntry:
        return StartingEntry(
            machine=row["machine"],
            remote_id=row["remote_id"],
            start=row["start"],
            end=row["end"],
            email=row["email"],
            id=row["id"],
        )

    @staticmethod
    def _make_ending_entry_from_row(row: sqlite3.Row) -> EndingEntry:
        return EndingEntry(machine=row["machine"], id=row["id"])

    def create_auth_session(self, session: AuthSession) -> None:
        logger.debug(f"Creating auth session {session}")

        query: str = (
            "INSERT INTO auth_sessions (token_hash, issued_at, expires_at,"
            " user_id, user_email, user_name, host_domain)"
            " VALUES (:token_hash, :issued_at, :expires_at, :user_id,"
            " :user_email, :user_name, :host_domain);"
        )
        params: Mapping[str, Any] = {
            "token_hash": session.token_hash,
            "issued_at": session.issued_at,
            "expires_at": session.expires_at,
            "user_id": session.user_id,
            "user_email": session.user_email,
            "user_name": session.user_name,
            "host_domain": session.host_domain,
        }

        with closing(self._connect(self.file)) as connection:
            connection.execute(query, params)
            connection.commit()

    def read_auth_session(self, token_hash: str) -> AuthSession | None:
        logger.debug(f"Reading auth session {token_hash=}")

        query: str = (
            "SELECT * FROM auth_sessions WHERE token_hash = :token_hash;"
        )
        params: Mapping[str, Any] = {"token_hash": token_hash}

        with closing(self._connect(self.file)) as connection:
            row: sqlite3.Row | None = connection.execute(
                query,
                params,
            ).fetchone()

        if row is None:
            logger.debug("Found no matching auth session")
            return None

        logger.debug(f"Got row {dict(row)}")

        return AuthSession(
            token_hash=row["token_hash"],
            issued_at=row["issued_at"],
            expires_at=row["expires_at"],
            user_id=row["user_id"],
            user_email=row["user_email"],
            user_name=row["user_name"],
            host_domain=row["host_domain"],
        )

    def delete_auth_session(self, token_hash: str) -> None:
        logger.debug(f"Deleting auth session {token_hash=}")

        query: str = (
            "DELETE FROM auth_sessions WHERE token_hash = :token_hash;"
        )
        params: Mapping[str, Any] = {"token_hash": token_hash}

        with closing(self._connect(self.file)) as connection:
            connection.execute(query, params)
            connection.commit()

    def get_machine_id_from_token_hash(self, token_hash: str) -> str | None:
        logger.debug(f"Reading machine ID for {token_hash=}")

        query: str = "SELECT id FROM machines WHERE token_hash = :token_hash;"
        params: Mapping[str, Any] = {"token_hash": token_hash}

        with closing(self._connect(self.file)) as connection:
            row: sqlite3.Row | None = connection.execute(
                query,
                params,
            ).fetchone()

        if row is None:
            logger.debug("Found no matching machine")
            return None

        logger.debug(f"Got row {dict(row)}")

        return row["id"]

    def find_user(
        self,
        *,
        user_id: str | None = None,
        user_email: str | None = None,
    ) -> User | None:
        logger.debug(f"Searching for user {user_id=}, {user_email=}")

        if (user_id is None) and (user_email is None):
            msg = "Both searched fields can't be `None` simultaneously"
            raise ValueError(msg)

        conditions: list[str] = []

        if user_id is not None:
            conditions.append("google_id = :google_id")

        if user_email is not None:
            conditions.append("email = :email")

        query: str = f"SELECT * FROM users WHERE {' OR '.join(conditions)};"  # noqa: S608
        params: Mapping[str, Any] = {"google_id": user_id, "email": user_email}

        with closing(self._connect(self.file)) as connection:
            rows: list[sqlite3.Row] = connection.execute(
                query,
                params,
            ).fetchall()

        logger.debug(f"Got rows {[dict(row) for row in rows]}")

        if not rows:
            logger.debug("Found no matching users")
            return None

        if len(rows) > 1:
            logger.warning("Found more than one matching user")

        user_row = rows[0]

        return self._make_user_from_row(user_row)

    def fill_missing_user_identifiers(
        self,
        *,
        user_id: str,
        user_email: str,
    ) -> None:
        logger.debug(
            f"Filling missing identifiers for user {user_id=}, {user_email=}",
        )

        query: str = (
            "UPDATE users SET google_id = COALESCE(google_id, :google_id),"
            " email = COALESCE(email, :email)"
            " WHERE (google_id = :google_id AND email IS NULL)"
            " OR (email = :email AND google_id IS NULL);"
        )
        params: Mapping[str, Any] = {"google_id": user_id, "email": user_email}

        with closing(self._connect(self.file)) as connection:
            connection.execute(query, params)
            connection.commit()

    def get_users(self) -> Sequence[User]:
        logger.debug("Getting users")

        query: str = "SELECT * FROM users;"

        with closing(self._connect(self.file)) as connection:
            rows: list[sqlite3.Row] = connection.execute(query).fetchall()

        logger.debug(f"Got rows {[dict(row) for row in rows]}")

        if not rows:
            logger.debug("Found no users")
            return ()

        return tuple(self._make_user_from_row(row) for row in rows)

    def create_user(self, user: User) -> None:
        logger.debug(f"Creating user {user}")

        query: str = (
            "INSERT INTO users (email, google_id, is_enabled, is_admin)"
            " VALUES (:email, :google_id, :is_enabled, :is_admin);"
        )
        params: Mapping[str, Any] = {
            "email": user.email,
            "google_id": user.google_id,
            "is_enabled": user.is_enabled,
            "is_admin": user.is_admin,
        }

        with closing(self._connect(self.file)) as connection:
            connection.execute(query, params)
            connection.commit()

    def update_user(
        self,
        *,
        user_id: str | None = None,
        user_email: str | None = None,
        user: User,
    ) -> None:
        logger.debug(f"Updating user {user_id=}, {user_email=} with {user}")

        if (user_id is None) and (user_email is None):
            msg = "Both searched fields can't be `None` simultaneously"
            raise ValueError(msg)

        conditions: list[str] = []

        if user_id is not None:
            conditions.append("google_id = :old_google_id")

        if user_email is not None:
            conditions.append("email = :old_email")

        query: str = (
            "UPDATE users SET google_id = :google_id, email = :email,"  # noqa: S608
            " is_enabled = :is_enabled, is_admin = :is_admin"
            f" WHERE {' OR '.join(conditions)};"
        )
        params: Mapping[str, Any] = {
            "old_google_id": user_id,
            "old_email": user_email,
            "google_id": user.google_id,
            "email": user.email,
            "is_enabled": user.is_enabled,
            "is_admin": user.is_admin,
        }

        with closing(self._connect(self.file)) as connection:
            rowcount = connection.execute(query, params).rowcount
            connection.commit()

        if rowcount < 1:
            logger.debug("Found no matching users")

        if rowcount > 1:
            logger.warning("Found more than one matching user")

    def delete_user(
        self,
        *,
        user_id: str | None = None,
        user_email: str | None = None,
    ) -> None:
        logger.debug(f"Deleting user {user_id=}, {user_email=}")

        if (user_id is None) and (user_email is None):
            msg = "Both searched fields can't be `None` simultaneously"
            raise ValueError(msg)

        conditions: list[str] = []

        if user_id is not None:
            conditions.append("google_id = :google_id")

        if user_email is not None:
            conditions.append("email = :email")

        query: str = f"DELETE FROM users WHERE {' OR '.join(conditions)};"  # noqa: S608
        params: Mapping[str, Any] = {"google_id": user_id, "email": user_email}

        with closing(self._connect(self.file)) as connection:
            rowcount = connection.execute(query, params).rowcount
            connection.commit()

        if rowcount < 1:
            logger.debug("Found no matching users")

        if rowcount > 1:
            logger.warning("Found more than one matching user")

    def list_machine_identifiers(self) -> Sequence[str]:
        logger.debug("Listing machine identifiers")

        query: str = "SELECT id FROM machines;"

        with closing(self._connect(self.file)) as connection:
            rows: list[sqlite3.Row] = connection.execute(query).fetchall()

        logger.debug(f"Got rows {[dict(row) for row in rows]}")

        if not rows:
            logger.debug("Found no machines")
            return ()

        return tuple(row["id"] for row in rows)

    def find_machine(self, id: str) -> Machine | None:  # noqa: A002
        logger.debug(f"Searching for machine {id=}")

        query: str = "SELECT * FROM machines WHERE id = :id;"
        params: Mapping[str, Any] = {"id": id}

        with closing(self._connect(self.file)) as connection:
            rows: list[sqlite3.Row] = connection.execute(
                query,
                params,
            ).fetchall()

        logger.debug(f"Got rows {[dict(row) for row in rows]}")

        if not rows:
            logger.debug("Found no matching machines")
            return None

        if len(rows) > 1:
            logger.warning("Found more than one matching machine")

        return self._make_machine_from_row(rows[0])

    def get_machines(self) -> Sequence[Machine]:
        logger.debug("Getting machines")

        query: str = "SELECT * FROM machines;"

        with closing(self._connect(self.file)) as connection:
            rows: list[sqlite3.Row] = connection.execute(query).fetchall()

        logger.debug(f"Got rows {[dict(row) for row in rows]}")

        if not rows:
            logger.debug("Found no machines")
            return ()

        return tuple(self._make_machine_from_row(row) for row in rows)

    def create_machine(self, machine: Machine) -> None:
        logger.debug(f"Creating machine {machine}")

        query: str = (
            "INSERT INTO machines (id, remote_id, token_hash, status,"
            " physical_status)"
            " VALUES (:id, :remote_id, :token_hash, :status,"
            " :physical_status);"
        )
        params: Mapping[str, Any] = {
            "id": machine.id,
            "remote_id": machine.remote_id,
            "token_hash": machine.token_hash,
            "status": machine.status.value,
            "physical_status": machine.physical_status.value,
        }

        with closing(self._connect(self.file)) as connection:
            connection.execute(query, params)
            connection.commit()

    def update_machine(self, *, id: str, machine: Machine) -> None:  # noqa: A002
        logger.debug(f"Updating machine {id=} with {machine}")

        query: str = (
            "UPDATE machines SET id = :id, remote_id = :remote_id,"
            " token_hash = :token_hash, status = :status,"
            " physical_status = :physical_status"
            " WHERE id = :old_id;"
        )
        params: Mapping[str, Any] = {
            "old_id": id,
            "id": machine.id,
            "remote_id": machine.remote_id,
            "token_hash": machine.token_hash,
            "status": machine.status.value,
            "physical_status": machine.physical_status.value,
        }

        with closing(self._connect(self.file)) as connection:
            rowcount = connection.execute(query, params).rowcount
            connection.commit()

        if rowcount < 1:
            logger.debug("Found no matching machines")

        if rowcount > 1:
            logger.warning("Found more than one matching machine")

    def update_machine_status(self, *, id: str, status: MachineStatus) -> None:  # noqa: A002
        logger.debug(f"Updating machine status to {status} for machine {id=}")

        query: str = "UPDATE machines SET status = :status WHERE id = :id;"
        params: Mapping[str, Any] = {"id": id, "status": status.value}

        with closing(self._connect(self.file)) as connection:
            connection.execute(query, params)
            connection.commit()

    def update_machine_remote_id(
        self,
        *,
        id: str,  # noqa: A002
        remote_id: str | None,
    ) -> None:
        logger.debug(
            f"Updating machine remote id to {remote_id} for machine {id=}",
        )

        query: str = (
            "UPDATE machines SET remote_id = :remote_id WHERE id = :id;"
        )
        params: Mapping[str, Any] = {"id": id, "remote_id": remote_id}

        with closing(self._connect(self.file)) as connection:
            connection.execute(query, params)
            connection.commit()

    def delete_machine(self, id: str) -> None:  # noqa: A002
        logger.debug(f"Deleting machine {id=}")

        query: str = "DELETE FROM machines WHERE id = :id;"
        params: Mapping[str, Any] = {"id": id}

        with closing(self._connect(self.file)) as connection:
            rowcount = connection.execute(query, params).rowcount
            connection.commit()

        if rowcount < 1:
            logger.debug("Found no matching machines")

        if rowcount > 1:
            logger.warning("Found more than one matching machine")

    def find_reservation(self, id: str) -> Reservation | None:  # noqa: A002
        logger.debug(f"Searching for reservation {id=}")

        query: str = "SELECT * FROM reservations WHERE id = :id;"
        params: Mapping[str, Any] = {"id": id}

        with closing(self._connect(self.file)) as connection:
            rows: list[sqlite3.Row] = connection.execute(
                query,
                params,
            ).fetchall()

        logger.debug(f"Got rows {[dict(row) for row in rows]}")

        if not rows:
            logger.debug("Found no matching reservations")
            return None

        if len(rows) > 1:
            logger.warning("Found more than one matching reservation")

        return self._make_reservation_from_row(rows[0])

    def get_reservations(self) -> Sequence[Reservation]:
        logger.debug("Getting reservations")

        query: str = "SELECT * FROM reservations ORDER BY starts_at ASC;"

        with closing(self._connect(self.file)) as connection:
            rows: list[sqlite3.Row] = connection.execute(query).fetchall()

        logger.debug(f"Got rows {[dict(row) for row in rows]}")

        if not rows:
            logger.debug("Found no reservations")
            return ()

        return tuple(self._make_reservation_from_row(row) for row in rows)

    def get_reservations_for_user(
        self,
        user_id: str,
    ) -> Sequence[MinimalReservation]:
        logger.debug(f"Getting reservations for user {user_id=}")

        query: str = (
            "SELECT * FROM reservations"
            " WHERE user_google_id = :user_google_id"
            " ORDER BY starts_at ASC;"
        )
        params: Mapping[str, Any] = {"user_google_id": user_id}

        with closing(self._connect(self.file)) as connection:
            rows: list[sqlite3.Row] = connection.execute(
                query,
                params,
            ).fetchall()

        logger.debug(f"Got rows {[dict(row) for row in rows]}")

        if not rows:
            logger.debug("Found no reservations")
            return ()

        return tuple(
            MinimalReservation(
                machine=row["machine_id"],
                status=row["status"],
                start=row["starts_at"],
                end=row["ends_at"],
            )
            for row in rows
        )

    def get_reserved_time(
        self,
        *,
        machine: str,
        start: datetime,
        end: datetime,
    ) -> Sequence[tuple[datetime, datetime]]:
        logger.debug(
            f"Getting reserved time for machine={machine!r}"
            f", start={start.isoformat()}, end={end.isoformat()}",
        )

        query: str = (
            "SELECT starts_at, ends_at FROM reservations"
            " WHERE (machine_id = :machine)"
            " AND (status IN ('planned', 'started'))"
            " AND (unixepoch(starts_at) < unixepoch(:end))"
            " AND (unixepoch(ends_at) > unixepoch(:start))"
            " ORDER BY unixepoch(starts_at) ASC;"
        )
        params: Mapping[str, Any] = {
            "machine": machine,
            "start": start,
            "end": end,
        }

        with closing(self._connect(self.file)) as connection:
            rows: list[sqlite3.Row] = connection.execute(
                query,
                params,
            ).fetchall()

        logger.debug(f"Got rows {[dict(row) for row in rows]}")

        if not rows:
            logger.debug("Found no reservations")
            return ()

        return [(row["starts_at"], row["ends_at"]) for row in rows]

    def create_reservation(self, reservation: Reservation) -> None:
        logger.debug(f"Creating reservation {reservation}")

        query: str = (
            "INSERT INTO reservations (id, machine_id, user_google_id, status,"
            " starts_at, ends_at, type)"
            " VALUES (:id, :machine_id, :user_google_id, :status, :starts_at,"
            " :ends_at, :type);"
        )
        params: Mapping[str, Any] = {
            "id": reservation.id,
            "machine_id": reservation.machine_id,
            "user_google_id": reservation.user_google_id,
            "status": reservation.status.value,
            "starts_at": reservation.start,
            "ends_at": reservation.end,
            "type": reservation.type.value,
        }

        with closing(self._connect(self.file)) as connection:
            connection.execute(query, params)
            connection.commit()

    def update_reservation(self, *, id: str, reservation: Reservation) -> None:  # noqa: A002
        logger.debug(f"Updating reservation {id=} with {reservation}")

        query: str = (
            "UPDATE reservations SET id = :id, machine_id = :machine_id,"
            " user_google_id = :user_google_id, status = :status,"
            " starts_at = :starts_at, ends_at = :ends_at, type = :type"
            " WHERE id = :old_id;"
        )
        params: Mapping[str, Any] = {
            "old_id": id,
            "id": reservation.id,
            "machine_id": reservation.machine_id,
            "user_google_id": reservation.user_google_id,
            "status": reservation.status.value,
            "starts_at": reservation.start,
            "ends_at": reservation.end,
            "type": reservation.type.value,
        }

        with closing(self._connect(self.file)) as connection:
            rowcount = connection.execute(query, params).rowcount
            connection.commit()

        if rowcount < 1:
            logger.debug("Found no matching reservations")

        if rowcount > 1:
            logger.warning("Found more than one matching reservation")

    def start_reservation(self, id: str) -> None:  # noqa: A002
        logger.debug(f"Starting reservation {id=}")

        query: str = (
            "UPDATE reservations SET status = 'started' WHERE id = :id;"
        )
        params: Mapping[str, Any] = {"id": id}

        with closing(self._connect(self.file)) as connection:
            connection.execute(query, params)
            connection.commit()

    def end_reservation(self, id: str) -> None:  # noqa: A002
        logger.debug(f"Ending reservation {id=}")

        query: str = "UPDATE reservations SET status = 'ended' WHERE id = :id;"
        params: Mapping[str, Any] = {"id": id}

        with closing(self._connect(self.file)) as connection:
            connection.execute(query, params)
            connection.commit()

    def cancel_reservation(self, id: str) -> None:  # noqa: A002
        logger.debug(f"Canceling reservation {id=}")

        query: str = (
            "UPDATE reservations SET status = 'canceled' WHERE id = :id;"
        )
        params: Mapping[str, Any] = {"id": id}

        with closing(self._connect(self.file)) as connection:
            connection.execute(query, params)
            connection.commit()

    def get_machine_id_for_reservation(self, id: str) -> str:  # noqa: A002
        logger.debug(f"Getting machine ID for reservation {id=}")

        query: str = "SELECT machine_id FROM reservations WHERE id = :id;"
        params: Mapping[str, Any] = {"id": id}

        with closing(self._connect(self.file)) as connection:
            row: sqlite3.Row = connection.execute(
                query,
                params,
            ).fetchone()

        return row["machine_id"]

    def get_starting_entries(self, now: datetime) -> Sequence[StartingEntry]:
        logger.debug(f"Getting starting entries for now={now.isoformat()}")

        query: str = (
            "SELECT m.id AS machine, m.remote_id AS remote_id,"
            " r.starts_at AS start, r.ends_at AS end, u.email AS email,"
            " r.id as id FROM reservations AS r"
            " JOIN machines AS m ON r.machine_id = m.id"
            " JOIN users AS u ON r.user_google_id = u.google_id"
            " WHERE u.email IS NOT NULL"
            " AND (r.type IN ('user', 'admin'))"
            " AND (r.status = 'planned')"
            " AND (unixepoch(r.starts_at) < unixepoch(:now));"
        )
        params: Mapping[str, Any] = {"now": now}

        with closing(self._connect(self.file)) as connection:
            rows: list[sqlite3.Row] = connection.execute(
                query,
                params,
            ).fetchall()

        logger.debug(f"Got rows {[dict(row) for row in rows]}")

        if not rows:
            logger.debug("Found no starting entries")
            return ()

        return tuple(self._make_starting_entry_from_row(row) for row in rows)

    def get_ending_entries(self, now: datetime) -> Sequence[EndingEntry]:
        logger.debug(f"Getting ending entries for now={now.isoformat()}")

        query: str = (
            "SELECT m.id AS machine, r.id as id FROM reservations AS r"
            " JOIN machines AS m ON r.machine_id = m.id"
            " JOIN users AS u ON r.user_google_id = u.google_id"
            " WHERE u.email IS NOT NULL"
            " AND (r.type IN ('user', 'admin'))"
            " AND (r.status = 'started')"
            " AND (unixepoch(r.ends_at) < unixepoch(:now));"
        )
        params: Mapping[str, Any] = {"now": now}

        with closing(self._connect(self.file)) as connection:
            rows: list[sqlite3.Row] = connection.execute(
                query,
                params,
            ).fetchall()

        logger.debug(f"Got rows {[dict(row) for row in rows]}")

        if not rows:
            logger.debug("Found no ending entries")
            return ()

        return tuple(self._make_ending_entry_from_row(row) for row in rows)
