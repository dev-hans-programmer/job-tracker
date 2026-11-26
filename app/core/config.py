"""Typed configuration loaded at the composition root."""

from typing import Annotated, Literal

from pydantic import AnyHttpUrl, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="JOB_TRACKER_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
        hide_input_in_errors=True,
    )

    environment: Literal["development", "testing", "staging", "production"] = (
        "development"
    )
    database_url: SecretStr | None = None
    database_pool_size: Annotated[int, Field(ge=1, le=100)] = 5
    database_max_overflow: Annotated[int, Field(ge=0, le=100)] = 5
    database_timeout_seconds: Annotated[float, Field(gt=0, le=60)] = 5.0
    readiness_timeout_seconds: Annotated[float, Field(gt=0, le=30)] = 2.0
    otlp_traces_endpoint: AnyHttpUrl | None = None


class JobApiSettings(Settings):
    token_signing_key: SecretStr | None = None
