from app.models import WorkOrder


class WorkOrderRepository:
    def __init__(self) -> None:
        self.orders = {
            42: WorkOrder(
                id=42,
                title="Ремонт скважины № 14",
                status="CREATED",
                parts=[{"sku": "P-42", "quantity": 3}],
            )
        }

    def get(self, order_id: int) -> WorkOrder | None:
        return self.orders.get(order_id)
