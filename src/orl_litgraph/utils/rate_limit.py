"""Простой потокобезопасный rate limiter (token bucket по интервалу)."""

from __future__ import annotations

import threading
import time


class RateLimiter:
    """Гарантирует, что между вызовами проходит минимум 1/rps секунд."""

    def __init__(self, max_per_second: float) -> None:
        self.max_per_second = max(0.01, float(max_per_second))
        self.min_interval = 1.0 / self.max_per_second
        self._last_call = 0.0
        self._lock = threading.Lock()

    def wait(self) -> None:
        with self._lock:
            now = time.monotonic()
            delta = now - self._last_call
            wait_for = self.min_interval - delta
            if wait_for > 0:
                time.sleep(wait_for)
            self._last_call = time.monotonic()
