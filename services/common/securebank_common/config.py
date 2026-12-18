"""Environment-driven settings. Defaults are for local development only."""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    service_name: str = "securebank"
    environment: str = "local"
    log_level: str = "INFO"
    database_url: str = "sqlite:///./securebank-local.db"
    redis_url: str = ""
    jwt_secret: str = "local-dev-only-change-me"
    jwt_algorithm: str = "HS256"
    access_token_seconds: int = 900
    refresh_token_seconds: int = 60 * 60 * 24 * 7
    mfa_token_seconds: int = 300
    idle_timeout_seconds: int = 900
    internal_service_token: str = "local-dev-internal-token"
    bcrypt_rounds: int = 12
    seed_on_start: bool = False
    demo_mode: bool = True
    cors_origins: str = "http://localhost:8081,http://localhost:8090,http://localhost:19006"
    auth_url: str = "http://localhost:8001"
    accounts_url: str = "http://localhost:8002"
    transactions_url: str = "http://localhost:8003"
    transfers_url: str = "http://localhost:8004"
    notifications_url: str = "http://localhost:8005"
    audit_url: str = "http://localhost:8006"
    gateway_url: str = "http://localhost:8080"
    login_rate_limit: int = 10
    login_rate_window_seconds: int = 60
    transfer_rate_limit: int = 20
    transfer_rate_window_seconds: int = 60
    api_rate_limit: int = 120
    api_rate_window_seconds: int = 60
    transfer_max_cents: int = 250_000
    transfer_daily_limit_cents: int = 500_000
    deposit_review_threshold_cents: int = 1_000_000
    max_devices: int = 5
    gitlab_api_url: str = ""
    gitlab_token: str = ""
    gitlab_project_id: str = ""
    ops_api_token: str = "local-ops-demo-token"
    ops_state_path: str = "artifacts/ops/state.json"
