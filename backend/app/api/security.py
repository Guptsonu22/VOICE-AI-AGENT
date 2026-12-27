from __future__ import annotations

import hmac
import threading
import time
from collections import defaultdict, deque
from typing import Any

from fastapi import Depends, HTTPException, Request, status

from app.config.settings import Settings, get_settings


class InMemoryRateLimiter:
    """Thread-safe sliding-window per-client rate limiter."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str, limit: int, window_seconds: float = 60.0) -> tuple[bool, int]:
        if limit <= 0:
            return True, 0
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            dq = self._hits[key]
            while dq and dq[0] <= cutoff:
                dq.popleft()
            if len(dq) >= limit:
                retry_after = max(1, int(window_seconds - (now - dq[0])))
                return False, retry_after
            dq.append(now)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


class IdempotencyCache:
    """Short-TTL idempotency cache preventing duplicate replay mutations."""

    def __init__(self, ttl_seconds: float = 300.0, max_entries: int = 512) -> None:
        self._store: dict[str, tuple[float, dict[str, Any]]] = {}
        self._ttl = ttl_seconds
        self._max_entries = max_entries
        self._lock = threading.Lock()

    def get(self, key: str) -> dict[str, Any] | None:
        now = time.monotonic()
        with self._lock:
            item = self._store.get(key)
            if not item:
                return None
            expires_at, payload = item
            if now > expires_at:
                del self._store[key]
                return None
            return payload

    def set(self, key: str, payload: dict[str, Any]) -> None:
        now = time.monotonic()
        with self._lock:
            if len(self._store) >= self._max_entries:
                expired = [k for k, (exp, _) in self._store.items() if now > exp]
                for k in expired:
                    del self._store[k]
                if len(self._store) >= self._max_entries:
                    oldest_key = next(iter(self._store))
                    del self._store[oldest_key]
            self._store[key] = (now + self._ttl, payload)

    def clear(self) -> None:
        with self._lock:
            self._store.clear()


def verify_api_auth(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> None:
    """Enforce optional API key authentication when API_AUTH_KEY is configured."""
    expected = settings.api_auth_key.strip()
    if not expected:
        return
    if request.url.path in {"/health", "/api/health"}:
        return

    header_key = request.headers.get("X-API-Key", "").strip()
    auth_header = request.headers.get("Authorization", "").strip()
    bearer = auth_header[7:].strip() if auth_header.lower().startswith("bearer ") else ""
    candidate = header_key or bearer

    if not candidate or not hmac.compare_digest(candidate, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API authentication credentials.",
            headers={"WWW-Authenticate": "Bearer"},
        )
