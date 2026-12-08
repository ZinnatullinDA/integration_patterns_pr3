from typing import Annotated

from fastapi import APIRouter, Path, Query, Request
from fastapi.responses import JSONResponse

from app.diagnostics import event
from app.exceptions import WarehouseError

router = APIRouter()


@router.get("/api/v1/parts/{sku}/availability", response_model=None)
async def availability(
    request: Request,
    sku: Annotated[str, Path(pattern=r"^[A-Za-z0-9_-]{1,64}$")],
    quantity: Annotated[int, Query(gt=0)],
) -> dict[str, object] | JSONResponse:
    event("availability_start", sku=sku, quantity=quantity)
    try:
        available = await request.app.state.availability.check(sku, quantity)
        return {
            "sku": sku,
            "quantity": quantity,
            "available": available,
            "status": "AVAILABLE" if available else "NOT_AVAILABLE",
            "message": "Запчастей достаточно"
            if available
            else "Запчастей недостаточно",
        }
    except WarehouseError as exc:
        event("availability_failed", reason=exc.reason)
        return JSONResponse(
            status_code=exc.status,
            content={
                "sku": sku,
                "quantity": quantity,
                "available": None,
                "status": "UNKNOWN",
                "reason": exc.reason,
                "message": "Не удалось проверить наличие запчастей. Попробуйте позже",
            },
        )
