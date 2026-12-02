"""In-process sliding-window rate limiting.

Deliberately dependency-free: Phase 2 needs to blunt credential stuffing and OTP
brute force, not to run a distributed quota service. The limiter is per process;
a multi-instance deployment should swap `limiter` for a Redis-backed
implementation behind the same `enforce` signature.

Keys are namespaced (`bucket:subject`) so the sign-in, signup, OTP, reset and
resend budgets stay independent of each other.
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from fastapi import Request

from app.core.config import get_settings
from app.core.exceptions import RateLimitError


# Guards against unbounded growth if a caller rotates its identity/key freely.
_MAX_TRACKED_KEYS = 10_000


class SlidingWindowRateLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def retry_after(self, key: str, *, limit: int, window_seconds: int) -> int | None:
        """Record a hit; return seconds to wait when the budget is spent."""
        now = time.monotonic()
        cutoff = now - window_seconds

        with self._lock:
            if len(self._hits) > _MAX_TRACKED_KEYS:
                self._prune(cutoff)

            hits = self._hits[key]
            while hits and hits[0] <= cutoff:
                hits.popleft()

            if len(hits) >= limit:
                oldest = hits[0]
                return max(1, int(window_seconds - (now - oldest)) + 1)

            hits.append(now)
            return None

    def reset(self) -> None:
        """Clear every counter (used by tests)."""
        with self._lock:
            self._hits.clear()

    def _prune(self, cutoff: float) -> None:
        """Drop keys whose window has fully expired, so memory stays bounded."""
        stale = [key for key, hits in self._hits.items() if not hits or hits[-1] <= cutoff]
        for key in stale:
            self._hits.pop(key, None)


limiter = SlidingWindowRateLimiter()


def client_identifier(request: Request) -> str:
    """Best-effort caller identity.

    `X-Forwarded-For` is only trusted when a reverse proxy sets it; without one it
    can be spoofed, which is why every limiter below also keys on something the
    caller cannot rotate freely (an email address).
    """
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def enforce_rate_limit(
    request: Request,
    *,
    bucket: str,
    subject: str | None = None,
    limit: int,
    window_seconds: int,
) -> None:
    """Count this request against `bucket` and raise 429 when the budget is spent."""
    settings = get_settings()
    if not settings.rate_limit_enabled:
        return

    key = f"{bucket}:{(subject or client_identifier(request)).strip().lower()}"
    retry_after = limiter.retry_after(key, limit=limit, window_seconds=window_seconds)
    if retry_after is not None:
        raise RateLimitError(
            "Too many requests. Please wait before trying again.",
            headers={"Retry-After": str(retry_after)},
            details={"retryAfterSeconds": retry_after},
        )
