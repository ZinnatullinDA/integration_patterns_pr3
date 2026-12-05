from pydantic import Field, HttpUrl
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    app_port: int = Field(default=8000, ge=1, le=65535)
    warehouse_base_url: HttpUrl = "http://localhost:8081"
    warehouse_timeout_seconds: float = Field(default=1, gt=0)
    request_deadline_seconds: float = Field(default=3, gt=0)
    retry_max_attempts: int = Field(default=2, ge=1, le=2)
    retry_delay_seconds: float = Field(default=0.2, ge=0)
    retry_jitter_seconds: float = Field(default=0.05, ge=0)
    circuit_breaker_failure_threshold: int = Field(default=3, ge=1)
    circuit_breaker_recovery_seconds: float = Field(default=10, gt=0)
    bulkhead_max_concurrent_requests: int = Field(default=3, ge=1)
