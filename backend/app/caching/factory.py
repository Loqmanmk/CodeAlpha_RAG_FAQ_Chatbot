"""Pick the cache backend from configuration (Factory).

``APP_CACHE_URL=memory://`` (default) or ``redis://host:6379/0``: scaling out
is a configuration change, not a code change.
"""

from typing import Protocol

from app.caching.memory import InMemoryCache
from app.caching.redis import RedisCache
from app.core.config import Settings
from app.domain.interfaces import Cache


class ClosableCache(Cache, Protocol):
    """A cache that holds resources to release at shutdown."""

    async def close(self) -> None:
        """Release connections or memory."""
        ...


def build_cache(settings: Settings) -> ClosableCache:
    """Return the configured cache backend."""
    if settings.cache_url.startswith(("redis://", "rediss://")):
        return RedisCache.from_url(settings.cache_url)
    return InMemoryCache(max_entries=settings.cache_max_entries)
