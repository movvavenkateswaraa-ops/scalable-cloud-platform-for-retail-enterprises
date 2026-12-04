"""Small thread-safe in-memory cache with expiry (stands in for Redis)."""
import threading
import time


class TTLCache:
    def __init__(self, ttl=2.0):
        self.ttl = ttl
        self._data = {}
        self._lock = threading.Lock()

    def get(self, key):
        with self._lock:
            item = self._data.get(key)
            if item and item[1] > time.monotonic():
                return item[0]
            self._data.pop(key, None)
            return None

    def set(self, key, value):
        with self._lock:
            self._data[key] = (value, time.monotonic() + self.ttl)

    def delete(self, key):
        with self._lock:
            self._data.pop(key, None)
