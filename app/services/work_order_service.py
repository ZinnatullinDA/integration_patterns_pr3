from fastapi import HTTPException

from app.models import WorkOrder
from app.repositories.work_order_repository import WorkOrderRepository


class WorkOrderService:
    def __init__(self) -> None:
        self.repository = WorkOrderRepository()

    def get(self, order_id: int) -> WorkOrder:
        order = self.repository.get(order_id)
        if order is None:
            raise HTTPException(404, "Заявка не найдена")
        return order
