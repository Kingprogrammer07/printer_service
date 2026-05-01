from fastapi import APIRouter, Depends

from app.api.deps import get_print_service
from app.models.job import PrinterStatusResponse
from app.services.print_service import PrintService


router = APIRouter(prefix="/printer", tags=["printer"])


@router.get("/status", response_model=PrinterStatusResponse)
async def get_printer_status(print_service: PrintService = Depends(get_print_service)) -> dict:
    status = print_service.get_printer_status()
    details = print_service.get_detailed_status()
    return {
        "name": print_service.printer_name,
        "status": status.value,
        "details": details,
    }

