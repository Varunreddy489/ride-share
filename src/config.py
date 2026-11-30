import os
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class GoogleMapsSettings:
    """
    Configuration for Google Maps integration
    """

    @property
    def google_maps_base_url(self) -> str:
        """Return the configured Google Maps API base URL."""
        return os.environ.get(
            "GOOGLE_MAPS_BASE_API", "https://maps.googleapis.com/maps/api"
        )

    @property
    def maps_timeout(self) -> int:
        """Return the configured Google Maps timeout."""
        return int(os.environ.get("MAPS_TIMEOUT", "10"))


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", case_sensitive=False, extra="ignore"
    )

    # Database
    pg_user: str = "postgres"
    pg_password: str = "postgresdb"
    pg_host: str = "localhost"
    db_name: str = "ride_share"
    db_port: int = 5432

    # Google Maps
    google_maps_api_key: str | None = os.environ.get("GOOGLE_MAPS_KEY")

    # JWT (optional, for future auth if needed)
    jwt_secret: str | None = None
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 30

    # App
    app_name: str = "FastAPI Starter"
    debug: bool = False

    @property
    def redis_url(self) -> str:
        """Build the Redis connection URL from settings."""
        auth = f":{self.redis_password}@" if self.redis_password else ""
        return f"redis://{auth}{self.redis_host}:{self.redis_port}/{self.redis_db}"

    @property
    def database_url(self) -> str:
        """Build the PostgreSQL connection URL from settings."""
        return f"postgresql+psycopg://{self.pg_user}:{self.pg_password}@{self.pg_host}:{self.db_port}/{self.db_name}"

    @property
    def google_maps_settings(self) -> GoogleMapsSettings:
        """Return the Google Maps settings."""
        return GoogleMapsSettings()


@lru_cache
def get_settings() -> Settings:
    """Return the cached application settings."""
    return Settings()
