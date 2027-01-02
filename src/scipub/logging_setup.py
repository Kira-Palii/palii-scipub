import logging
import sys


def setup(level: str = "INFO") -> None:
    """Налаштовує журналювання один раз, у точці входу."""
    logging.basicConfig(
        level=level.upper(),
        format="%(asctime)s %(levelname)-8s %(name)s | %(message)s",
        datefmt="%H:%M:%S",
        stream=sys.stdout,
    )
    # бібліотеки пишуть рядок на кожен запит; власних повідомлень достатньо
    for name in ("httpx", "httpcore"):
        logging.getLogger(name).setLevel(logging.WARNING)
