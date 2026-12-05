from fastapi import APIRouter
from app.models import WorkOrder
from app.services.work_order_service import WorkOrderService

router = APIRouter()
service = WorkOrderService()


@router.get("/api/v1/work-orders/{id}", response_model=WorkOrder)
async def get_work_order(id: int) -> WorkOrder:
    return service.get(id)
