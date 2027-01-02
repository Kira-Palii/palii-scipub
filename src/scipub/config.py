from pathlib import Path
from typing import Literal

from pydantic import ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

from .errors import ConfigError

LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR"]


class Settings(BaseSettings):
    """Налаштування застосунку: змінні середовища перекривають .env."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    data_path: Path = Path("data/large.jsonl")
    db_path: Path = Path("data/scipub.db")
    log_level: LogLevel = "INFO"
    batch_size: int = 500
    api_base_url: str = ""
    api_token: str = ""


def load_settings() -> Settings:
    try:
        return Settings()
    except ValidationError as exc:
        names = ", ".join(str(error["loc"][0]).upper() for error in exc.errors())
        raise ConfigError(f"invalid settings: {names}") from exc


def mask(secret: str) -> str:
    """Лишає видимими лише останні чотири символи."""
    if len(secret) <= 4:
        return "****"
    return "*" * (len(secret) - 4) + secret[-4:]
