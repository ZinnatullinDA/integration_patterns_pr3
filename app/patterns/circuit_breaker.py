import asyncio
import time
from dataclasses import dataclass
from collections.abc import Callable
from app.exceptions import WarehouseError


@dataclass(frozen=True)
class Permit:
    generation: int
    probe: bool


class CircuitBreaker:
    def __init__(self, threshold: int = 3, recovery: float = 10,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self.threshold = threshold
        self.recovery = recovery
        self.clock = clock
        self.state = "CLOSED"
        self.failures = 0
        self.generation = 0
        self.opened_at = 0.0
        self.lock = asyncio.Lock()

    def _open(self) -> None:
        self.state = "OPEN"
        self.opened_at = self.clock()
        self.generation += 1

    async def acquire(self) -> Permit:
        async with self.lock:
            if self.state == "OPEN" and self.clock() - self.opened_at >= self.recovery:
                self.state = "HALF_OPEN"
                self.generation += 1
                return Permit(self.generation, True)
            if self.state != "CLOSED":
                raise WarehouseError("CIRCUIT_OPEN", 503, technical=False)
            return Permit(self.generation, False)

    async def validate(self, permit: Permit) -> None:
        async with self.lock:
            if permit.generation != self.generation:
                raise WarehouseError("CIRCUIT_OPEN", 503, technical=False)

    async def finish(self, permit: Permit, failed: bool) -> None:
        async with self.lock:
            if permit.generation != self.generation:
                return
            if failed:
                self.failures += 1
                if permit.probe or self.failures >= self.threshold:
                    self._open()
            else:
                self.failures = 0
                if permit.probe:
                    self.state = "CLOSED"
                    self.generation += 1

    async def cancel(self, permit: Permit) -> None:
        async with self.lock:
            if permit.probe and permit.generation == self.generation:
                self._open()
