"""Application configuration from environment variables."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    tenant_id: str = Field(validation_alias="TENANT_ID")
    client_id: str = Field(validation_alias="CLIENT_ID")
    client_secret: str = Field(validation_alias="CLIENT_SECRET")

    intune_collection_interval: int = Field(
        default=3600, validation_alias="INTUNE_COLLECTION_INTERVAL"
    )
    graph_request_timeout: float = Field(
        default=60.0, validation_alias="GRAPH_REQUEST_TIMEOUT"
    )
    graph_max_retries: int = Field(default=5, validation_alias="GRAPH_MAX_RETRIES")
    graph_use_beta: bool = Field(default=True, validation_alias="GRAPH_USE_BETA")

    log_level: str = Field(default="INFO", validation_alias="LOG_LEVEL")
    http_listen_address: str = Field(
        default="0.0.0.0", validation_alias="HTTP_LISTEN_ADDRESS"
    )
    http_listen_port: int = Field(default=9105, validation_alias="HTTP_LISTEN_PORT")

    collect_startup: bool = Field(default=True, validation_alias="COLLECT_STARTUP")
    collect_application_reliability: bool = Field(
        default=True, validation_alias="COLLECT_APPLICATION_RELIABILITY"
    )
    collect_resource_performance: bool = Field(
        default=True, validation_alias="COLLECT_RESOURCE_PERFORMANCE"
    )
    collect_battery: bool = Field(default=True, validation_alias="COLLECT_BATTERY")
    collect_wfa: bool = Field(default=True, validation_alias="COLLECT_WFA")
    collect_application_aggregates: bool = Field(
        default=False, validation_alias="COLLECT_APPLICATION_AGGREGATES"
    )

    @property
    def graph_v1_base(self) -> str:
        return "https://graph.microsoft.com/v1.0"

    @property
    def graph_beta_base(self) -> str:
        return "https://graph.microsoft.com/beta"

    @property
    def authority(self) -> str:
        return f"https://login.microsoftonline.com/{self.tenant_id}"


@lru_cache
def get_settings() -> Settings:
    return Settings()