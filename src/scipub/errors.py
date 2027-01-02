"""Ієрархія винятків застосунку: один корінь, кілька конкретних нащадків."""


class SciPubError(Exception):
    """Базовий виняток застосунку."""


class SourceError(SciPubError):
    """Проблема з джерелом даних: файл, мережа, формат."""


class ParseError(SourceError):
    """Вміст джерела не вдалося розібрати."""


class ConfigError(SciPubError):
    """Некоректна конфігурація застосунку."""


class StorageError(SciPubError):
    """Проблема зі сховищем: підключення, схема, транзакція."""
