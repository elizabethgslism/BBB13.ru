from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # hide_input_in_errors: секреты не попадают в лог при ошибке конфигурации
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    # Без значений по умолчанию: приложение не стартует с общеизвестными секретами
    database_url: str
    admin_token: str
    cors_origins: str = "http://localhost:3000,http://localhost:5173"
    enable_docs: bool = False
    session_ttl_hours: int = Field(24, ge=1, le=720)
    max_body_bytes: int = Field(64 * 1024, ge=1024)

    @field_validator("admin_token")
    @classmethod
    def _strong_token(cls, v: str) -> str:
        if len(v) < 32 or not v.isascii():
            raise ValueError("ADMIN_TOKEN: минимум 32 ASCII-символа (см. .env.example)")
        return v

    @field_validator("cors_origins")
    @classmethod
    def _no_wildcard(cls, v: str) -> str:
        if "*" in v:
            raise ValueError("CORS_ORIGINS: перечислите адреса фронта явно, '*' запрещён")
        return v

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
