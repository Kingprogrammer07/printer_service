import asyncio
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routers import health, jobs, printer
from app.core.config import settings
from app.core.database import initialize_database
from app.core.logger import get_logger
from app.repositories.job_repository import JobRepository
from app.services.archive_service import cleanup_archive
from app.services.download_service import DownloadService
from app.services.print_service import PrintService
from app.services.printer_monitor import PrinterMonitor
from app.workers.download_worker import DownloadWorker
from app.workers.print_worker import PrintWorker


logger = get_logger(__name__)


def create_directories() -> None:
    for path in (
        settings.downloads_dir,
        settings.pending_dir,
        settings.ready_dir,
        settings.archive_dir,
        Path(settings.db_path).parent,
    ):
        Path(path).mkdir(parents=True, exist_ok=True)


def start_archive_scheduler():
    try:
        from apscheduler.schedulers.background import BackgroundScheduler
    except ImportError:
        logger.warning("archive_scheduler_not_started", reason="apscheduler missing")
        return None

    scheduler = BackgroundScheduler(timezone="UTC")
    scheduler.add_job(
        cleanup_archive,
        "cron",
        hour=2,
        minute=0,
        args=[settings.archive_dir, settings.archive_retention_days],
        id="archive_cleanup",
        replace_existing=True,
    )
    scheduler.start()
    return scheduler


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("system_starting")
    app.state.started_at = time.monotonic()
    app.state.scheduler = None
    app.state.download_task = None
    app.state.print_task = None
    app.state.monitor_task = None

    create_directories()
    database = await initialize_database(settings.db_path)
    repo = JobRepository(database)
    await repo.mark_stale_jobs_pending()

    printer_ready_event = asyncio.Event()
    download_service = DownloadService(settings)
    print_service = PrintService(settings.printer_name)
    download_worker = DownloadWorker(repo, download_service, settings)
    print_worker = PrintWorker(repo, print_service, printer_ready_event, settings)
    printer_monitor = PrinterMonitor(print_service, repo, printer_ready_event, settings)

    app.state.database = database
    app.state.job_repo = repo
    app.state.print_service = print_service
    app.state.download_worker = download_worker
    app.state.print_worker = print_worker
    app.state.printer_monitor = printer_monitor
    app.state.scheduler = start_archive_scheduler()

    app.state.download_task = asyncio.create_task(download_worker.run())
    app.state.print_task = asyncio.create_task(print_worker.run())
    app.state.monitor_task = asyncio.create_task(printer_monitor.run())
    logger.info("workers_started")

    try:
        yield
    finally:
        logger.info("system_stopping")
        download_worker.stop()
        printer_monitor.stop()
        await print_worker.wait_current_job_finish()
        print_worker.stop()

        tasks = [app.state.download_task, app.state.print_task, app.state.monitor_task]
        for task in tasks:
            if task is not None:
                task.cancel()
        await asyncio.gather(*(task for task in tasks if task is not None), return_exceptions=True)

        if app.state.scheduler is not None:
            app.state.scheduler.shutdown(wait=False)
        logger.info("system_stopped")


app = FastAPI(
    title="PDF Print Queue Service",
    version="1.0.0",
    lifespan=lifespan,
    debug=settings.debug,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(jobs.router, prefix="/api/v1")
app.include_router(printer.router, prefix="/api/v1")
app.include_router(health.router, prefix="/api/v1")

