from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Publication:
    title: str
    author: str
    year: int | None
    category: str

    @property
    def key(self) -> tuple[str, str]:
        return self.title, self.author
