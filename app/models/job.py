from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class JobStatus(str, Enum):
    PENDING = "PENDING"
    DOWNLOADING = "DOWNLOADING"
    DOWNLOADED = "DOWNLOADED"
    QUEUED = "QUEUED"
    PRINTING = "PRINTING"
    PRINTED = "PRINTED"
    PRINTER_OFFLINE = "PRINTER_OFFLINE"
    FAILED = "FAILED"
    FAILED_PERM = "FAILED_PERM"


class PrinterStatus(str, Enum):
    ONLINE = "ONLINE"
    OFFLINE = "OFFLINE"
    ERROR = "ERROR"
    PAUSED = "PAUSED"
    UNKNOWN = "UNKNOWN"


class CreateJobRequest(BaseModel):
    order_number: str = Field(min_length=1, max_length=128)
    user_code: str = Field(min_length=1, max_length=128)
    pdf_url: HttpUrl


class JobResponse(BaseModel):
    id: int
    order_number: str
    user_code: str
    pdf_url: str
    status: JobStatus
    retry_count: int
    error_message: Optional[str] = None
    file_size_bytes: Optional[int] = None
    created_at: datetime
    updated_at: datetime
    downloaded_at: Optional[datetime] = None
    printed_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class PaginatedJobsResponse(BaseModel):
    items: list[JobResponse]
    total: int
    page: int
    limit: int
    total_pages: int


class StatsResponse(BaseModel):
    total: int
    by_status: dict[str, int]
    today_printed: int
    today_failed: int
    queue_depth: int
    printer_status: str
    uptime_seconds: int


class HealthResponse(BaseModel):
    status: str
    db: str
    printer: str
    download_worker: str
    print_worker: str
    queue_depth: int
    uptime_seconds: int


class PrinterStatusResponse(BaseModel):
    name: str
    status: PrinterStatus
    details: dict[str, object]

