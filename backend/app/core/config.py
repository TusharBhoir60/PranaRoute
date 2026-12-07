from functools import lru_cache
from pathlib import Path
from typing import List, Optional

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # Application
    APP_ENV: str = Field(default="demo", description="Environment name")
    DEMO_MODE: bool = Field(default=True, description="Demo mode flag")
    SECRET_KEY: str = Field(
        default="dev-secret-change-in-production",
        description="Secret key for JWT signing",
    )
    ALGORITHM: str = Field(default="HS256", description="JWT algorithm")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=30, description="Access token expiry")

    # Database
    DATABASE_URL: str = Field(
        default="postgresql+psycopg://pranaroute:pranaroute@localhost:5432/pranaroute",
        description="PostgreSQL connection URL",
    )

    # Redis (optional)
    REDIS_URL: Optional[str] = Field(
        default=None, description="Redis connection URL"
    )

    # CORS
    ALLOWED_ORIGINS: List[str] = Field(
        default=["http://localhost:5173"], description="Allowed CORS origins"
    )

    # Coordination parameters
    REQUEST_TTL_SECONDS: int = Field(default=60, description="Request TTL in seconds")
    HOLD_MIN_SECONDS: int = Field(default=1200, description="Minimum hold duration")
    HOLD_ETA_BUFFER_SECONDS: int = Field(default=600, description="ETA buffer for hold")
    HOLD_MAX_SECONDS: int = Field(default=3600, description="Maximum hold duration")

    # Routing
    ROUTING_PROVIDER: str = Field(default="fixture", description="Routing provider")

    # Policy and ruleset versions
    POLICY_VERSION: str = Field(default="demo-v1", description="Policy version")
    RULESET_VERSION: str = Field(
        default="suspected-stemi-demo-v1", description="Ruleset version"
    )

    @field_validator("DEMO_MODE", mode="before")
    @classmethod
    def parse_demo_mode(cls, v):
        if isinstance(v, str):
            return v.lower() in ("true", "1", "yes", "on")
        return bool(v)

    @field_validator("ALLOWED_ORIGINS", mode="before")
    @classmethod
    def parse_origins(cls, v):
        if isinstance(v, str):
            return [o.strip() for o in v.split(",") if o.strip()]
        return v

    @field_validator("APP_ENV")
    @classmethod
    def validate_app_env(cls, v):
        if v not in ("demo", "test", "staging"):
            raise ValueError("APP_ENV must be demo, test, or staging")
        return v

    def is_demo(self) -> bool:
        return self.APP_ENV == "demo" and self.DEMO_MODE


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()