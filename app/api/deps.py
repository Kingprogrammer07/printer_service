from fastapi import Request

from app.repositories.job_repository import JobRepository
from app.services.print_service import PrintService


def get_repo(request: Request) -> JobRepository:
    return request.app.state.job_repo


def get_print_service(request: Request) -> PrintService:
    return request.app.state.print_service

