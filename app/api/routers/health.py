import time

from fastapi import APIRouter, Depends, Request

from app.api.deps import get_print_service, get_repo
from app.models.job import HealthResponse, StatsResponse
from app.repositories.job_repository import JobRepository
from app.services.print_service import PrintService


router = APIRouter(tags=["system"])


@router.get("/health", response_model=HealthResponse)
async def health(
    request: Request,
    repo: JobRepository = Depends(get_repo),
    print_service: PrintService = Depends(get_print_service),
) -> dict:
    stats = await repo.get_stats()
    printer_status = _printer_status(print_service)
    uptime = int(time.monotonic() - request.app.state.started_at)
    return {
        "status": "healthy" if printer_status != "UNKNOWN" else "degraded",
        "db": "connected",
        "printer": printer_status,
        "download_worker": _task_status(request.app.state.download_task),
        "print_worker": _task_status(request.app.state.print_task),
        "queue_depth": stats["queue_depth"],
        "uptime_seconds": uptime,
    }


@router.get("/stats", response_model=StatsResponse)
async def stats(
    request: Request,
    repo: JobRepository = Depends(get_repo),
    print_service: PrintService = Depends(get_print_service),
) -> dict:
    data = await repo.get_stats()
    data["printer_status"] = _printer_status(print_service)
    data["uptime_seconds"] = int(time.monotonic() - request.app.state.started_at)
    return data


def _task_status(task) -> str:
    if task is None:
        return "not_started"
    return "stopped" if task.done() else "running"


def _printer_status(print_service: PrintService) -> str:
    try:
        return print_service.get_printer_status().value
    except Exception:
        return "UNKNOWN"

