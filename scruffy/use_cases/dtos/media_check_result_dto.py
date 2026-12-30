"""DTOs for media check results."""

from dataclasses import dataclass, field

from scruffy.use_cases.dtos.media_info_dto import MediaInfoDTO
from scruffy.use_cases.dtos.request_dto import RequestDTO


@dataclass(frozen=True)
class RetentionResultDTO:
    """DTO for retention calculation results."""

    remind: bool
    delete: bool
    days_left: int = 0
    extended: bool = False
    reminder_sent: bool = False
    extension_days: int = 0  # what an extension adds, used or not


@dataclass(frozen=True)
class MediaCheckResultDTO:
    """DTO for media check results including retention information."""

    request: RequestDTO
    media: MediaInfoDTO
    retention: RetentionResultDTO


@dataclass(frozen=True)
class ProcessingRequestDTO:
    """An approved request whose media is not fully available yet."""

    request: RequestDTO
    media: MediaInfoDTO


@dataclass(frozen=True)
class RequestListDTO:
    """Every request Scruffy cares about, split by whether retention applies."""

    tracked: list[MediaCheckResultDTO]
    processing: list[ProcessingRequestDTO]
    failures: list[dict] = field(default_factory=list)
