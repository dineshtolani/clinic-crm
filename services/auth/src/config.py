from pydantic_settings import BaseSettings
from functools import lru_cache
from typing import List


class Settings(BaseSettings):
    # Application
    app_name: str = "clinic-crm-auth"
    app_env: str = "development"
    app_secret_key: str = "change-me"

    # CORS
    cors_origins: str = "http://localhost:3000,http://localhost:8080"

    # PostgreSQL
    postgres_host: str = "postgres"
    postgres_port: int = 5432
    postgres_db: str = "clinic_crm"
    postgres_user: str = "clinic_admin"
    postgres_password: str = "change-me"

    # Redis
    redis_host: str = "redis"
    redis_port: int = 6379
    redis_password: str = "change-me"

    # JWT
    jwt_secret_key: str = "change-me"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 15
    jwt_refresh_token_expire_days: int = 7

    # MFA
    mfa_issuer_name: str = "ClinicCRM"

    # Encryption
    pgcrypto_key: str = "change-me"

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",")]

    @property
    def database_url(self) -> str:
        return (
            f"postgresql://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def redis_url(self) -> str:
        return f"redis://:{self.redis_password}@{self.redis_host}:{self.redis_port}/0"

    class Config:
        env_file = ".env"
        case_sensitive = False


@lru_cache()
def get_settings() -> Settings:
    return Settings()
