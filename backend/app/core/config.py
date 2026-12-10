"""Application settings.

Single source of truth for runtime configuration. Field names are lowercase
Python attributes; environment variables are matched case-insensitively so
``DATABASE_URL``, ``database_url`` and ``Database_Url`` all work.

Demo parameters (readiness forecast, ETT, hold windows) are synthetic
assumptions from docs/02-design/ALGORITHM_DESIGN.md. They are not calibrated
and must not be presented as clinical effectiveness.
"""

import ipaddress
import json
import math
from functools import lru_cache

from pydantic import AliasChoices, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_env: str = Field(default="demo", description="Environment name")
    demo_mode: bool = Field(default=True, description="Demo mode flag")
    app_debug: bool = Field(default=True, description="Expose OpenAPI docs")
    secret_key: str = Field(
        default="dev-secret-change-in-production",
        description="Secret key for JWT/session signing",
    )
    algorithm: str = Field(default="HS256", description="JWT algorithm")
    session_max_age_seconds: int = Field(
        default=1800, description="Session/access token lifetime in seconds"
    )
    session_cookie_name: str = Field(
        default="pranaroute_session", description="Session cookie name"
    )

    # Database
    database_url: str = Field(
        default="postgresql+psycopg://pranaroute:pranaroute@localhost:5433/pranaroute",
        validation_alias=AliasChoices("database_url"),
        description="PostgreSQL connection URL",
    )

    # Redis (optional cache/pub-sub only; never a capacity authority)
    redis_url: str | None = Field(default=None, description="Redis connection URL")

    # CORS - stored as comma-separated string in env, parsed to list
    allowed_origins_raw: str = Field(
        default="http://localhost:5173",
        validation_alias=AliasChoices("allowed_origins"),
        description="Allowed CORS origins (comma-separated)",
    )

    # Coordination parameters
    request_timeout_seconds: int = Field(
        default=60,
        validation_alias=AliasChoices("request_timeout_seconds", "request_ttl_seconds"),
        description="Pending request TTL in seconds",
    )
    hold_initial_min_seconds: int = Field(
        default=1200,
        validation_alias=AliasChoices("hold_initial_min_seconds", "hold_min_seconds"),
        description="Minimum hold duration in seconds",
    )
    hold_eta_buffer_seconds: int = Field(
        default=600,
        validation_alias=AliasChoices("hold_eta_buffer_seconds"),
        description="ETA buffer added to hold duration",
    )
    hold_max_seconds: int = Field(
        default=3600,
        validation_alias=AliasChoices("hold_max_seconds"),
        description="Maximum hold duration in seconds",
    )

    # Routing
    routing_provider: str = Field(default="fixture", description="Routing provider")

    # Synthetic demo seed credentials (private required in staging/production)
    demo_user_password: str | None = Field(
        default=None,
        description="Operator-configured password for synthetic demo accounts",
    )
    demo_user_passwords_raw: str | None = Field(
        default=None,
        validation_alias=AliasChoices("demo_user_passwords"),
        description="Optional JSON object mapping synthetic demo logins to private passwords",
    )
    demo_user_rotate_passwords: bool = Field(
        default=False,
        description="Rotate existing seeded demo account passwords to configured values",
    )

    # Public self-service demo sessions and workspace isolation
    public_demo_auth_enabled: bool | None = Field(
        default=None,
        description=(
            "Allow unauthenticated visitors to launch temporary isolated demo workspaces "
            "(defaults to False in staging/production unless explicitly enabled)"
        ),
    )
    public_demo_workspace_ttl_seconds: int = Field(
        default=7200,
        ge=60,
        le=86400,
        description="Public demo workspace lifetime in seconds",
    )
    public_demo_session_max_age_seconds: int = Field(
        default=1800,
        ge=60,
        le=14400,
        description="Maximum public demo session token/cookie lifetime in seconds",
    )
    public_demo_max_active_workspaces: int = Field(
        default=50,
        ge=1,
        le=500,
        description="Maximum active concurrent public demo workspaces",
    )
    public_demo_max_users_per_workspace: int = Field(
        default=20,
        ge=3,
        le=100,
        description="Maximum participant sessions allowed in one public demo workspace",
    )
    public_demo_max_incidents_per_workspace: int = Field(
        default=25,
        ge=1,
        le=500,
        description="Maximum synthetic incidents allowed per public demo workspace",
    )
    public_demo_create_rate_limit: int = Field(
        default=10,
        ge=1,
        le=200,
        description="Maximum workspace creation requests per client per rate window",
    )
    public_demo_join_rate_limit: int = Field(
        default=20,
        ge=1,
        le=400,
        description="Maximum workspace join attempts per client per rate window",
    )
    public_demo_rate_window_seconds: int = Field(
        default=600,
        ge=10,
        le=3600,
        description="Sliding rate-limit window for public demo auth requests",
    )
    public_demo_mutation_rate_limit: int = Field(
        default=60,
        ge=1,
        le=1000,
        description="Maximum public demo state mutations per client per workspace window",
    )
    public_demo_workspace_mutation_rate_limit: int = Field(
        default=120,
        ge=1,
        le=2000,
        description="Maximum total public demo state mutations per workspace per window",
    )
    public_demo_mutation_window_seconds: int = Field(
        default=60,
        ge=5,
        le=3600,
        description="Sliding rate-limit window in seconds for public demo mutations",
    )
    trust_proxy_headers: bool = Field(
        default=False,
        description="Whether forwarded client IP headers from trusted proxies may be evaluated",
    )
    trusted_proxy_cidrs_raw: str = Field(
        default="127.0.0.0/8,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,100.64.0.0/10,::1/128",
        validation_alias=AliasChoices("trusted_proxy_cidrs"),
        description="Comma-separated CIDR blocks of trusted upstream reverse proxies",
    )

    # Policy and ruleset versions
    policy_version: str = Field(default="demo-v1", description="Policy version")
    ruleset_version: str = Field(default="suspected-stemi-demo-v1", description="Ruleset version")

    # Readiness forecast (synthetic demo parameters, see ALGORITHM_DESIGN.md)
    readiness_reliability_weight: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        description="Reporting reliability weight r in [0,1]",
    )
    readiness_decay_lambda: float = Field(
        default=math.log(2) / 45,
        ge=0.0,
        description="Readiness decay constant per minute (ln(2)/45 in demo)",
    )
    readiness_quality_high_minutes: int = Field(
        default=30, description="Observation age (minutes) at or below which quality is HIGH"
    )
    readiness_quality_low_minutes: int = Field(
        default=90, description="Observation age (minutes) above which quality is LOW"
    )
    readiness_prior_open: float = Field(
        default=0.95, ge=0.0, le=1.0, description="Report-implied readiness for an open resource"
    )
    readiness_prior_full: float = Field(
        default=0.05, ge=0.0, le=1.0, description="Report-implied readiness for a full resource"
    )
    readiness_prior_degraded: float = Field(
        default=0.4, ge=0.0, le=1.0, description="Report-implied readiness for a degraded resource"
    )
    readiness_prior_default: float = Field(
        default=0.5, ge=0.0, le=1.0, description="Neutral historical prior pi"
    )

    @field_validator(
        "demo_mode", "demo_user_rotate_passwords", "trust_proxy_headers", mode="before"
    )
    @classmethod
    def parse_demo_mode(cls, v):
        if isinstance(v, str):
            return v.lower() in ("true", "1", "yes", "on")
        return bool(v)

    @field_validator("public_demo_auth_enabled", mode="before")
    @classmethod
    def parse_public_demo_auth_enabled(cls, v):
        if v is None:
            return None
        if isinstance(v, str):
            stripped = v.strip().lower()
            if not stripped:
                return None
            return stripped in ("true", "1", "yes", "on")
        return bool(v)

    @field_validator("trusted_proxy_cidrs_raw", mode="after")
    @classmethod
    def validate_trusted_proxy_cidrs(cls, v: str) -> str:
        for entry in v.split(","):
            trimmed = entry.strip()
            if not trimmed:
                continue
            try:
                network = ipaddress.ip_network(trimmed, strict=False)
            except ValueError as exc:
                raise ValueError(f"Invalid CIDR in TRUSTED_PROXY_CIDRS: {trimmed!r}") from exc
            if network.prefixlen == 0:
                raise ValueError("TRUSTED_PROXY_CIDRS cannot allow wildcard /0 ranges")
        return v

    @model_validator(mode="after")
    def resolve_environment_defaults(self):
        if self.public_demo_auth_enabled is None:
            self.public_demo_auth_enabled = not self.is_hosted_env
        return self

    @property
    def trusted_proxy_networks(
        self,
    ) -> tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...]:
        """Parse configured trusted proxy CIDRs into validated network objects."""
        nets: list[ipaddress.IPv4Network | ipaddress.IPv6Network] = []
        for entry in self.trusted_proxy_cidrs_raw.split(","):
            trimmed = entry.strip()
            if trimmed:
                nets.append(ipaddress.ip_network(trimmed, strict=False))
        return tuple(nets)

    @property
    def demo_user_passwords(self) -> dict[str, str]:
        """Parse optional per-account credential JSON mapping."""
        if self.demo_user_passwords_raw is None or not self.demo_user_passwords_raw.strip():
            return {}
        try:
            parsed = json.loads(self.demo_user_passwords_raw)
        except json.JSONDecodeError as exc:
            raise ValueError(
                "DEMO_USER_PASSWORDS must be a JSON object mapping logins to passwords"
            ) from exc
        if not isinstance(parsed, dict) or not all(
            isinstance(login, str) and login.strip() and isinstance(password, str)
            for login, password in parsed.items()
        ):
            raise ValueError(
                "DEMO_USER_PASSWORDS must be a JSON object mapping login strings to password strings"
            )
        return {login.strip(): password for login, password in parsed.items()}

    @property
    def is_hosted_env(self) -> bool:
        return self.app_env in ("staging", "production")

    @field_validator("allowed_origins_raw", mode="before")
    @classmethod
    def parse_origins_raw(cls, v):
        if isinstance(v, str):
            return v
        return "http://localhost:5173"

    @property
    def allowed_origins(self) -> list[str]:
        """Parse comma-separated or JSON-array origins string to list."""
        raw = self.allowed_origins_raw.strip()
        if raw.startswith("["):
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, list):
                    return [str(o).strip() for o in parsed if str(o).strip()]
            except json.JSONDecodeError:
                pass
        return [o.strip() for o in raw.split(",") if o.strip()]

    @field_validator("app_env")
    @classmethod
    def validate_app_env(cls, v):
        if v not in ("demo", "test", "staging", "production"):
            raise ValueError("app_env must be demo, test, staging or production")
        return v

    def is_demo(self) -> bool:
        return self.app_env == "demo" and self.demo_mode


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
