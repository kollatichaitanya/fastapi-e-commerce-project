from functools import lru_cache
from decimal import Decimal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = Field(default="FastAPI E-Commerce Platform", alias="APP_NAME")
    environment: str = Field(default="development", alias="ENVIRONMENT")
    api_v1_prefix: str = "/api/v1"
    database_url: str = Field(default="sqlite+aiosqlite:///./ecommerce.db", alias="DATABASE_URL")
    jwt_secret_key: str = Field(default="change-me-in-production", alias="JWT_SECRET_KEY")
    jwt_algorithm: str = Field(default="HS256", alias="JWT_ALGORITHM")
    access_token_expire_minutes: int = Field(default=30, alias="ACCESS_TOKEN_EXPIRE_MINUTES")
    refresh_token_expire_days: int = Field(default=7, alias="REFRESH_TOKEN_EXPIRE_DAYS")
    cors_origins: str = Field(default="*", alias="CORS_ORIGINS")
    default_currency: str = Field(default="USD", alias="DEFAULT_CURRENCY")
    tax_rate: Decimal = Field(default=Decimal("0.08"), alias="TAX_RATE")
    shipping_flat_rate: Decimal = Field(default=Decimal("12.00"), alias="SHIPPING_FLAT_RATE")
    free_shipping_threshold: Decimal = Field(default=Decimal("150.00"), alias="FREE_SHIPPING_THRESHOLD")
    db_echo: bool = Field(default=False, alias="DB_ECHO")
    initial_admin_email: str | None = Field(default=None, alias="INITIAL_ADMIN_EMAIL")
    initial_admin_password: str | None = Field(default=None, alias="INITIAL_ADMIN_PASSWORD")
    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")
    openai_model: str = Field(default="gpt-5.4-mini", alias="OPENAI_MODEL")
    openai_base_url: str = Field(default="https://api.openai.com/v1", alias="OPENAI_BASE_URL")
    openai_timeout_seconds: int = Field(default=20, alias="OPENAI_TIMEOUT_SECONDS")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        if self.cors_origins.strip() == "*":
            return ["*"]
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def normalized_database_url(self) -> str:
        database_url = self.database_url.strip()

        if database_url.startswith("postgres://"):
            return database_url.replace("postgres://", "postgresql+asyncpg://", 1)

        if database_url.startswith("postgresql://") and "+asyncpg" not in database_url:
            return database_url.replace("postgresql://", "postgresql+asyncpg://", 1)

        return database_url


@lru_cache
def get_settings() -> Settings:
    return Settings()
