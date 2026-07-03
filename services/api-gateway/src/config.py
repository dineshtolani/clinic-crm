from pydantic_settings import BaseSettings
from functools import lru_cache
from typing import List


class Settings(BaseSettings):
    app_name: str = "clinic-crm-api-gateway"
    app_env: str = "development"

    auth_service_url: str = "http://auth-service:8001"
    ai_gateway_url: str = "http://ai-gateway:8002"
    patient_management_url: str = "http://patient-management:8003"
    clinical_operations_url: str = "http://clinical-operations:8004"
    pharmacy_url: str = "http://pharmacy:8005"
    notification_url: str = "http://notification:8006"
    audit_url: str = "http://audit:8007"

    redis_host: str = "redis"
    redis_port: int = 6379
    redis_password: str = "change-me"

    jwt_secret_key: str = "change-me"
    jwt_algorithm: str = "HS256"

    cors_origins: str = "http://localhost:3000,http://localhost:8080"

    rate_limit_per_minute: int = 60
    rate_limit_burst: int = 10

    # Paths that don't require JWT validation
    public_paths: str = "/api/v1/auth/register,/api/v1/auth/login,/api/v1/auth/refresh,/api/v1/auth/health,/api/v1/ai/health,/health"

    @property
    def redis_url(self) -> str:
        return f"redis://:{self.redis_password}@{self.redis_host}:{self.redis_port}/0"

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",")]

    @property
    def public_paths_list(self) -> List[str]:
        return [p.strip() for p in self.public_paths.split(",")]

    class Config:
        env_file = ".env"
        case_sensitive = False


@lru_cache()
def get_settings() -> Settings:
    return Settings()
