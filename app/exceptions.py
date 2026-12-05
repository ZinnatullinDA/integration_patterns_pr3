class WarehouseError(Exception):
    def __init__(
        self, reason: str, status: int, retryable: bool = False, technical: bool = True
    ) -> None:
        super().__init__(reason)
        self.reason = reason
        self.status = status
        self.retryable = retryable
        self.technical = technical
