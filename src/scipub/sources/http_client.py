"""HTTP-запит із таймаутами й повторними спробами."""

import logging
import random
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

import httpx

from ..errors import SourceError

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT = httpx.Timeout(connect=3.0, read=10.0, write=10.0, pool=3.0)
RETRYABLE_STATUS = frozenset({429, 500, 502, 503, 504})


@dataclass(frozen=True, slots=True)
class RetryPolicy:
    """Скільки разів пробувати і скільки чекати між спробами."""

    attempts: int = 4
    backoff_base: float = 0.5
    backoff_max: float = 8.0
    jitter: float = 0.1
    retry_after_max: float = 60.0

    def delay(self, attempt: int) -> float:
        """Експоненційна витримка з невеликим випадковим зсувом."""
        raw: float = min(self.backoff_base * 2.0 ** (attempt - 1), self.backoff_max)
        return raw + random.uniform(0.0, self.jitter * raw)

    def wait_for(self, response: httpx.Response, attempt: int) -> float:
        """Прохання сервера важливіше за власну витримку, але чекати вічно не будемо."""
        requested = retry_after(response)
        if requested is None:
            return self.delay(attempt)
        if requested > self.retry_after_max:
            raise SourceError(
                f"{response.url.path}: server asks to wait {requested:.0f} s, "
                f"limit is {self.retry_after_max:.0f} s"
            )
        return requested


def retry_after(response: httpx.Response) -> float | None:
    """Читає Retry-After у формі секунд або дати."""
    value = response.headers.get("Retry-After")
    if value is None:
        return None
    try:
        return max(0.0, float(value))
    except ValueError:
        pass
    try:
        moment = parsedate_to_datetime(value)
    except ValueError:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return max(0.0, (moment - datetime.now(UTC)).total_seconds())


def default_headers(token: str) -> dict[str, str]:
    headers = {"Accept": "application/json", "User-Agent": "scipub/0.1"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def get_with_retries(
    client: httpx.Client,
    url: str,
    policy: RetryPolicy,
    params: Mapping[str, str | int] | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> httpx.Response:
    last_error: Exception | None = None
    for attempt in range(1, policy.attempts + 1):
        try:
            response = client.get(url, params=params)
        except httpx.TransportError as exc:  # обрив, таймаут, збій DNS
            last_error = exc
            wait = policy.delay(attempt)
        except httpx.RequestError as exc:  # решта помилок від повтору не зникне
            raise SourceError(f"{url}: {exc}") from exc
        else:
            if response.status_code not in RETRYABLE_STATUS:
                if response.is_error:
                    raise SourceError(f"{url} -> HTTP {response.status_code}")
                return response
            last_error = SourceError(f"{url} -> HTTP {response.status_code}")
            wait = policy.wait_for(response, attempt)
        if attempt < policy.attempts:
            logger.debug("%s: attempt %d failed, waiting %.2f s", url, attempt, wait)
            sleep(wait)
    raise SourceError(f"{url}: gave up after {policy.attempts} attempts") from last_error
