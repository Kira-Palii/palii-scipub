import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from ..errors import ParseError, SourceError


class JsonSource:
    """Невеликий файл .json із масивом записів; json.load читає його цілком."""

    name = "json"

    def __init__(self, path: Path) -> None:
        self._path = path

    def read(self) -> Iterator[dict[str, Any]]:
        try:
            handle = self._path.open(encoding="utf-8")
        except OSError as exc:
            raise SourceError(f"cannot open {self._path}") from exc
        with handle as f:
            try:
                rows = json.load(f)
            except json.JSONDecodeError as exc:
                raise ParseError(f"{self._path} is not valid JSON") from exc
        if not isinstance(rows, list):
            raise ParseError(f"{self._path} must contain a JSON array")
        yield from rows
