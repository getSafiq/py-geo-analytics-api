"""Environment-driven settings for py-geo-analytics-api."""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings prefixed with GEOAPI_."""

    model_config = SettingsConfigDict(
        env_prefix="GEOAPI_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str | None = Field(
        default=None,
        description="PostGIS PostgreSQL DSN; uses InMemoryGeoStore when unset.",
    )
    log_level: str = Field(default="INFO")
