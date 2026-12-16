"""Small in-memory sliding-window rate limiter (one server process).

    LIMITS = Limiter({"login": (10, 60)})     # 10 hits per 60 s per key
    if not LIMITS.hit("login", ip): reject
"""
import threading
import time
from collections import deque


class Limiter:
    def __init__(self, rules, enabled=True):
        self.rules = rules
        self.enabled = enabled
        self.hits = {}
        self.lock = threading.Lock()
        self.last_sweep = time.monotonic()

    def hit(self, bucket, key, now=None):
        if not self.enabled:
            return True
        n, window = self.rules[bucket]
        now = time.monotonic() if now is None else now
        with self.lock:
            q = self.hits.setdefault((bucket, key), deque())
            while q and q[0] <= now - window:
                q.popleft()
            if len(q) >= n:
                return False
            q.append(now)
            if now - self.last_sweep > 300:                 # forget idle keys so memory stays flat
                self.last_sweep = now
                for k in [k for k, v in self.hits.items() if not v or v[-1] <= now - self.rules[k[0]][1]]:
                    del self.hits[k]
            return True

    def reset(self):
        with self.lock:
            self.hits.clear()
