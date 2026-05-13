"""简易内存限流器,无 Redis 依赖。生产可换 redis-py。"""
from __future__ import annotations
import time
from collections import defaultdict, deque
from threading import Lock
from typing import Dict, Deque


class InMemoryRateLimiter:
    def __init__(self, max_per_window: int = 10, window_seconds: int = 60):
        self.max = max_per_window
        self.window = window_seconds
        self._buckets: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def allow(self, key: str) -> bool:
        now = time.time()
        with self._lock:
            bucket = self._buckets[key]
            while bucket and now - bucket[0] > self.window:
                bucket.popleft()
            if len(bucket) >= self.max:
                return False
            bucket.append(now)
            return True
