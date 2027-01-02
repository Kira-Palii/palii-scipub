"""Міграції накочуються, відкочуються й дають ту саму схему, що й моделі."""

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from scipub.storage.db import make_engine

ROOT = Path(__file__).parents[2]


def test_upgrade_check_and_downgrade(tmp_path: Path) -> None:
    path = tmp_path / "migrated.db"
    config = Config(ROOT / "alembic.ini")
    config.set_main_option("sqlalchemy.url", f"sqlite:///{path.as_posix()}")

    command.upgrade(config, "head")
    command.check(config)  # кидає виняток, якщо моделі й міграції розійшлися
    command.downgrade(config, "base")

    engine = make_engine(path)
    assert inspect(engine).get_table_names() == ["alembic_version"]
    engine.dispose()
