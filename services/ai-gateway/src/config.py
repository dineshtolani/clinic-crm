import os
from pydantic_settings import BaseSettings
from functools import lru_cache
from typing import List


class Settings(BaseSettings):
    app_name: str = "clinic-crm-ai-gateway"
    app_env: str = "development"

    ollama_host: str = "127.0.0.1"
    ollama_port: int = 11434
    llm_model: str = "llama3.1"

    postgres_host: str = "127.0.0.1"
    postgres_port: int = 5432
    postgres_db: str = "clinic_crm"
    postgres_user: str = "clinic_admin"
    postgres_password: str = "change-me"

    redis_host: str = "127.0.0.1"
    redis_port: int = 6379
    redis_password: str = "change-me"

    jwt_secret_key: str = os.getenv("JWT_SECRET_KEY", "change-me-use-openssl-rand-hex-32")
    jwt_algorithm: str = "HS256"

    cors_origins: str = "http://localhost:3000,http://localhost:8080"

    ai_gateway_max_tokens: int = 4096
    ai_gateway_temperature: float = 0.3
    ai_gateway_timeout_seconds: int = 30

    pgcrypto_key: str = "change-me"

    @property
    def ollama_url(self) -> str:
        return f"http://{self.ollama_host}:{self.ollama_port}"

    @property
    def database_url(self) -> str:
        return (
            f"postgresql://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def redis_url(self) -> str:
        return f"redis://:{self.redis_password}@{self.redis_host}:{self.redis_port}/0"

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",")]

    class Config:
        env_file = ".env"
        case_sensitive = False


@lru_cache()
def get_settings() -> Settings:
    return Settings()
