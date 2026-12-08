from pydantic import BaseModel, PositiveInt


class Part(BaseModel):
    sku: str
    quantity: PositiveInt


class WorkOrder(BaseModel):
    id: int
    title: str
    status: str
    parts: list[Part]
