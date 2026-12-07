"""Process-local cache with expiry and a size bound."""

import time
from collections import OrderedDict
from collections.abc import Callable


class InMemoryCache:
    """LRU + TTL cache for a single instance (the default).

    Each instance has its own copy, which is fine because entries are only an
    optimization: a miss just recomputes. Use Redis to share across instances.
    All methods run on the event loop without awaiting, so no lock is needed.
    """

    def __init__(self, max_entries: int, clock: Callable[[], float] = time.monotonic) -> None:
        self._max_entries = max_entries
        self._clock = clock
        self._entries: OrderedDict[str, tuple[float, str]] = OrderedDict()

    def __len__(self) -> int:
        return len(self._entries)

    async def get(self, key: str) -> str | None:
        """Return a live value and mark it recently used."""
        entry = self._entries.get(key)
        if entry is None:
            return None
        expires_at, value = entry
        if expires_at <= self._clock():
            del self._entries[key]
            return None
        self._entries.move_to_end(key)
        return value

    async def set(self, key: str, value: str, ttl_seconds: int) -> None:
        """Store a value, evicting the least recently used entry when full."""
        if ttl_seconds <= 0:
            return
        self._entries[key] = (self._clock() + ttl_seconds, value)
        self._entries.move_to_end(key)
        while len(self._entries) > self._max_entries:
            self._entries.popitem(last=False)

    async def close(self) -> None:
        """Nothing to release."""
        self._entries.clear()
