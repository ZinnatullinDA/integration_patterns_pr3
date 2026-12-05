import logging
from contextvars import ContextVar

request_id: ContextVar[str] = ContextVar("request_id", default="-")
logger = logging.getLogger("work_orders")


def event(name: str, **fields: object) -> None:
    logger.info(
        "request_id=%s event=%s %s",
        request_id.get(),
        name,
        " ".join(f"{key}={value}" for key, value in fields.items()),
    )
