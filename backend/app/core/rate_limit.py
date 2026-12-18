"""Login lockout and rate-limiting stores (Redis + in-memory fallback)."""

import threading
import time
from typing import Protocol


class LoginLockoutStore(Protocol):
    """Interface for tracking failed login attempts and temporary lockouts."""

    def get_lockout_remaining(self, key: str) -> int:
        """Return remaining lockout seconds, or 0 if not locked."""

    def record_failure(self, key: str, max_attempts: int, lockout_seconds: int) -> tuple[int, bool]:
        """Record a failed attempt and return (attempts_count, is_now_locked)."""

    def clear(self, key: str) -> None:
        """Clear failed attempts after successful login."""


class InMemoryLockoutStore:
    """Thread-safe in-memory lockout store used in tests and single-node fallback."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._attempts: dict[str, tuple[int, float]] = {}
        self._locked_until: dict[str, float] = {}

    def get_lockout_remaining(self, key: str) -> int:
        now = time.monotonic()
        with self._lock:
            until = self._locked_until.get(key)
            if until is None:
                return 0
            if now >= until:
                self._locked_until.pop(key, None)
                self._attempts.pop(key, None)
                return 0
            return int(until - now) + 1

    def record_failure(self, key: str, max_attempts: int, lockout_seconds: int) -> tuple[int, bool]:
        now = time.monotonic()
        with self._lock:
            count, window_expires = self._attempts.get(key, (0, now + lockout_seconds))
            if now >= window_expires:
                count = 0
                window_expires = now + lockout_seconds
            count += 1
            self._attempts[key] = (count, window_expires)
            if count >= max_attempts:
                self._locked_until[key] = now + lockout_seconds
                return count, True
            return count, False

    def clear(self, key: str) -> None:
        with self._lock:
            self._attempts.pop(key, None)
            self._locked_until.pop(key, None)


class RedisLockoutStore:
    """Redis-backed distributed login lockout store."""

    def __init__(self, redis_client: object) -> None:
        self._redis = redis_client

    def _attempt_key(self, key: str) -> str:
        return f"ocj:login_attempts:{key}"

    def _lock_key(self, key: str) -> str:
        return f"ocj:login_lock:{key}"

    def get_lockout_remaining(self, key: str) -> int:
        ttl = self._redis.ttl(self._lock_key(key))  # type: ignore[attr-defined]
        return max(0, int(ttl)) if ttl and int(ttl) > 0 else 0

    def record_failure(self, key: str, max_attempts: int, lockout_seconds: int) -> tuple[int, bool]:
        attempt_key = self._attempt_key(key)
        count = int(self._redis.incr(attempt_key))  # type: ignore[attr-defined]
        if count == 1:
            self._redis.expire(attempt_key, lockout_seconds)  # type: ignore[attr-defined]
        if count >= max_attempts:
            self._redis.setex(self._lock_key(key), lockout_seconds, "1")  # type: ignore[attr-defined]
            return count, True
        return count, False

    def clear(self, key: str) -> None:
        self._redis.delete(self._attempt_key(key), self._lock_key(key))  # type: ignore[attr-defined]

