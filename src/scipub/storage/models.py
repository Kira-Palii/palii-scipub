"""Опис таблиці. Це не доменна модель: тут ідеться лише про те, як покласти дані в базу."""

from datetime import UTC, datetime

from sqlalchemy import DateTime, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    """Момент за UTC без зсуву: SQLite не зберігає часових поясів."""
    return datetime.now(UTC).replace(tzinfo=None)


class Base(DeclarativeBase):
    """Спільний предок усіх таблиць: тримає метадані схеми."""


class PublicationRow(Base):
    __tablename__ = "publications"
    __table_args__ = (
        UniqueConstraint("title", "author", name="uq_publications_title_author"),
        Index("ix_publications_category", "category"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    author: Mapped[str] = mapped_column(String(200), nullable=False)
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    category: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
