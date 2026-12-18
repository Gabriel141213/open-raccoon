from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = Field(description="postgresql+asyncpg://user:password@host:port/db")
    admin_token: SecretStr = Field(min_length=16)
    mcp_token: SecretStr = Field(min_length=16)
    public_url: str = "http://127.0.0.1:8000"
    host: str = "127.0.0.1"
    port: int = 8000
    openclaw_hook_url: str = Field(description="OpenClaw Gateway POST /hooks/agent URL")
    openclaw_hook_token: SecretStr = Field(min_length=8)
    openclaw_agent_id: str = "main"
    max_parallel: int = Field(default=1, ge=1)
    stuck_after_minutes: int = Field(default=20, ge=1)
    tick_seconds: float = Field(default=5.0, gt=0)
    cookie_secure: bool = False
    frontend_dist: str = "frontend/dist"
