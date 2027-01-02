import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any


class JsonSource:
    """Невеликий файл .json із масивом записів; json.load читає його цілком."""

    name = "json"

    def __init__(self, path: Path) -> None:
        self._path = path

    def read(self) -> Iterator[dict[str, Any]]:
        with self._path.open(encoding="utf-8") as f:
            yield from json.load(f)
