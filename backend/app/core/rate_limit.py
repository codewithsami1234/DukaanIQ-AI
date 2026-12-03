"""In-process fixed-window limits.

No separate cache service is required. Each server process keeps its own
counters, which matches a single local process and a single web process.
Set RATE_LIMIT_TRUST_PROXY=true when one reverse proxy appends the client
address to X-Forwarded-For.
"""

import threading
import time

from fastapi import Request

from app.core.config import get_settings
from app.core.errors import AppError


class RateLimiter:
    def __init__(self) -> None:
        self._buckets: dict[str, tuple[float, int]] = {}
        self._lock = threading.Lock()

    def now(self) -> float:
        return time.monotonic()

    def clear(self) -> None:
        with self._lock:
            self._buckets.clear()

    def retry_after(self, key: str, limit: int, window_seconds: int) -> int:
        now = self.now()
        with self._lock:
            start, count = self._buckets.get(key, (now, 0))
            if now >= start + window_seconds or count < limit:
                return 0
            return max(1, int(start + window_seconds - now))

    def record(self, key: str, window_seconds: int) -> None:
        now = self.now()
        with self._lock:
            start, count = self._buckets.get(key, (now, 0))
            if now >= start + window_seconds:
                start, count = now, 0
            self._buckets[key] = (start, count + 1)


limiter = RateLimiter()


def client_ip(request: Request) -> str:
    if get_settings().rate_limit_trust_proxy:
        forwarded = request.headers.get("x-forwarded-for", "")
        parts = [part.strip() for part in forwarded.split(",") if part.strip()]
        if parts:
            return parts[-1]
    if request.client is not None and request.client.host:
        return request.client.host
    return "unknown"


def _too_many(keys: list[tuple[str, int, int]]) -> None:
    wait = 0
    for key, limit, window in keys:
        wait = max(wait, limiter.retry_after(key, limit, window))
    if wait:
        raise AppError(
            "Too many attempts. Try again later.",
            429,
            headers={"Retry-After": str(wait)},
        )


def enforce_login(request: Request, email: str) -> None:
    settings = get_settings()
    ip = client_ip(request)
    window = settings.login_rate_window_seconds
    limit = settings.login_rate_limit
    _too_many([(f"login:ip:{ip}", limit, window), (f"login:email:{email.lower()}", limit, window)])


def record_login_failure(request: Request, email: str) -> None:
    settings = get_settings()
    ip = client_ip(request)
    window = settings.login_rate_window_seconds
    limiter.record(f"login:ip:{ip}", window)
    limiter.record(f"login:email:{email.lower()}", window)


def enforce_register(request: Request) -> None:
    settings = get_settings()
    key = f"register:ip:{client_ip(request)}"
    _too_many([(key, settings.register_rate_limit, settings.register_rate_window_seconds)])
    limiter.record(key, settings.register_rate_window_seconds)


def enforce_parse(request: Request, user_id: int) -> None:
    settings = get_settings()
    window = settings.parse_rate_window_seconds
    limit = settings.parse_rate_limit
    ip_key = f"parse:ip:{client_ip(request)}"
    user_key = f"parse:user:{user_id}"
    _too_many([(ip_key, limit, window), (user_key, limit, window)])
    limiter.record(ip_key, window)
    limiter.record(user_key, window)
