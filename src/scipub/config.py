from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Налаштування застосунку: змінні середовища перекривають .env."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    data_path: Path = Path("data/large.jsonl")
    log_level: str = "INFO"
    batch_size: int = 500
