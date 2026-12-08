from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

router = APIRouter()


@router.get("/health/live")
async def live() -> dict[str, str]:
    return {"status": "alive"}


@router.get("/health/ready")
async def ready(request: Request) -> JSONResponse:
    ready = getattr(request.app.state, "ready", False)
    return JSONResponse(
        {"status": "ready" if ready else "not_ready"}, status_code=200 if ready else 503
    )


@router.get("/health/diagnostics")
async def diagnostics(request: Request) -> dict[str, str | int]:
    service = request.app.state.availability
    return {
        "circuit_breaker": service.breaker.state,
        "consecutive_failures": service.breaker.failures,
        "bulkhead_active": service.bulkhead.active,
        "bulkhead_limit": service.bulkhead.limit,
    }
