from uuid import uuid4
from pathlib import Path
from enum import StrEnum, auto

from functools import lru_cache
from pydantic import BaseModel, PrivateAttr
from pydantic_settings import BaseSettings, SettingsConfigDict


def _generate_run_guid() -> str:
    return str(uuid4())


class LogLevel(StrEnum):
    TRACE = auto()
    DEBUG = auto()
    INFO = auto()
    SUCCESS = auto()
    WARNING = auto()
    ERROR = auto()
    CRITICAL = auto()


class LogFileSettings(BaseModel):
    log_level: LogLevel = LogLevel.DEBUG
    file_path: str


class ConsoleLogSettings(BaseModel):
    log_level: LogLevel = LogLevel.INFO
    format = (
        "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
        "<level>{level: <8}</level> | {name}:{function}:{line} - "
        "{message}"
    )


class LoggingSettings(BaseModel):

    run_guid: str = PrivateAttr(default_factory=_generate_run_guid)
    console: ConsoleLogSettings
    flat_file: LogFileSettings
    json_file: LogFileSettings


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_nested_delimiter="__",
        secrets_dir=Path("secrets"),
        nested_model_default_partial_update=True,
    )
    app_name: str = "sqlreportpy"
    logging: LoggingSettings


@lru_cache
def get_app_settings() -> Settings:
    """Get application settings from environment variables and .env file.

    Returns:
        Settings: application settings
    """
    return Settings()  # type: ignore
