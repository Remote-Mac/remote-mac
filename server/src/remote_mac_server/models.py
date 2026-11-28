from enum import Enum
from datetime import datetime  # noqa: TC003
from dataclasses import dataclass

from pydantic import BaseModel


@dataclass(frozen=True, slots=True)
class AuthSession:
    """An authenticated user session.

    Attributes:
        token_hash: Session token hash.
        issued_at: When the session was created.
        expires_at: When the session stops being valid.
        user_id: Google ID of the authenticated user.
        user_email: Email address of the user at the time of login.
        user_name: Display name of the user at the time of login.
        host_domain: Host domain of the user's Google Workspace email
            address.
    """

    token_hash: str
    issued_at: datetime
    expires_at: datetime
    user_id: str
    user_email: str
    user_name: str
    host_domain: str


@dataclass(frozen=True, slots=True)
class AuthenticatedUser:
    session: AuthSession
    user: UserByGoogleID


@dataclass(frozen=True, slots=True)
class StartingEntry:
    machine: str
    remote_id: str
    start: datetime
    end: datetime
    email: str
    id: str


@dataclass(frozen=True, slots=True)
class EndingEntry:
    machine: str
    id: str


class UserByEmail(BaseModel):
    email: str
    google_id: str | None = None
    is_enabled: bool = False
    is_admin: bool = False


class UserByGoogleID(BaseModel):
    email: str | None = None
    google_id: str
    is_enabled: bool = False
    is_admin: bool = False


type User = UserByEmail | UserByGoogleID


class MachineStatus(Enum):
    UNSET = "unset"
    ONLINE = "online"
    OFFLINE = "offline"


class PhysicalMachineStatus(Enum):
    UNSET = "unset"
    ONLINE = "online"
    OFFLINE = "offline"


class Machine(BaseModel):
    id: str
    remote_id: str | None = None
    token_hash: str | None = None
    status: MachineStatus = MachineStatus.UNSET
    physical_status: PhysicalMachineStatus = PhysicalMachineStatus.UNSET


class ReservationStatus(Enum):
    PLANNED = "planned"
    STARTED = "started"
    ENDED = "ended"
    CANCELED = "canceled"


class ReservationType(Enum):
    USER = "user"
    ADMIN = "admin"
    ONSITE = "onsite"
    UNAVAILABLE = "unavailable"


class Reservation(BaseModel):
    id: str
    machine_id: str
    user_google_id: str
    status: ReservationStatus
    start: datetime
    end: datetime
    type: ReservationType


class CreateUserByEmailRequest(BaseModel):
    email: str
    google_id: str | None = None
    is_enabled: bool = False
    is_admin: bool = False


class CreateUserByGoogleIDRequest(BaseModel):
    email: str | None = None
    google_id: str
    is_enabled: bool = False
    is_admin: bool = False


type CreateUserRequest = CreateUserByEmailRequest | CreateUserByGoogleIDRequest


class UpdateUserRequest(BaseModel):
    old: User
    new: User


class DeleteUserByEmailRequest(BaseModel):
    email: str
    google_id: str | None = None


class DeleteUserByGoogleIDRequest(BaseModel):
    email: str | None = None
    google_id: str


type DeleteUserRequest = DeleteUserByEmailRequest | DeleteUserByGoogleIDRequest


class CreateMachineRequest(BaseModel):
    id: str
    remote_id: str | None = None
    token_plaintext: str


class UpdateMachineRequest(BaseModel):
    old: Machine
    new: Machine


class DeleteMachineRequest(BaseModel):
    id: str


class ChangeMachinePasswordRequest(BaseModel):
    id: str
    notify: bool = False


class ChangeMachinePasswordResponse(BaseModel):
    id: str
    password: str


class CreateReservationRequest(BaseModel):
    machine_id: str
    user_google_id: str
    start: datetime
    end: datetime


class UpdateReservationRequest(BaseModel):
    id: str
    machine_id: str | None = None
    user_google_id: str | None = None
    start: datetime | None = None
    end: datetime | None = None


class CancelReservationRequest(BaseModel):
    id: str


class ChangeReservationPasswordRequest(BaseModel):
    id: str
    notify: bool = True


class ChangeReservationPasswordResponse(BaseModel):
    id: str
    password: str


class StartUnplannedSessionRequest(BaseModel):
    machine_id: str
    user_google_id: str | None = None
    start: datetime
    end: datetime


class StartUnplannedSessionResponse(BaseModel):
    reservation: Reservation
    password: str


class EndSessionRequest(BaseModel):
    reservation_id: str


class ListAvailabilityRequest(BaseModel):
    machine: str
    start: datetime


class AvailabilityEntry(BaseModel):
    start: datetime
    end: datetime


class MinimalReservation(BaseModel):
    machine: str
    status: ReservationStatus
    start: datetime
    end: datetime


class CreateReservationSelfRequest(BaseModel):
    machine: str
    start: datetime
    end: datetime


class VerifyGoogleTokenRequest(BaseModel):
    credential: str
    next: str | None = None


class VerifyGoogleTokenResponse(BaseModel):
    redirect: str
