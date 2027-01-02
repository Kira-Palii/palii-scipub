from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PublicationRecord:
    """Публікація разом з її ідентифікатором у сховищі."""

    id: int
    title: str
    author: str
    year: int | None
    category: str
