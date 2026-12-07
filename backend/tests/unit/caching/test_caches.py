"""In-memory and Redis cache backends, and the factory that picks one."""

import pytest
from redis.exceptions import ConnectionError as RedisConnectionError

from app.caching.factory import build_cache
from app.caching.memory import InMemoryCache
from app.caching.redis import RedisCache
from app.core.config import Settings
from app.core.exceptions import CacheError


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


# ------------------------------------------------------------------ in-memory


async def test_memory_round_trip() -> None:
    cache = InMemoryCache(max_entries=10)
    await cache.set("k", "v", ttl_seconds=60)
    assert await cache.get("k") == "v"
    assert await cache.get("missing") is None


async def test_memory_entries_expire() -> None:
    clock = FakeClock()
    cache = InMemoryCache(max_entries=10, clock=clock)
    await cache.set("k", "v", ttl_seconds=60)
    clock.now += 59
    assert await cache.get("k") == "v"
    clock.now += 1
    assert await cache.get("k") is None
    assert len(cache) == 0


async def test_memory_evicts_least_recently_used() -> None:
    cache = InMemoryCache(max_entries=2)
    await cache.set("a", "1", ttl_seconds=60)
    await cache.set("b", "2", ttl_seconds=60)
    await cache.get("a")  # "a" is now the most recently used
    await cache.set("c", "3", ttl_seconds=60)
    assert await cache.get("b") is None
    assert await cache.get("a") == "1"
    assert await cache.get("c") == "3"


async def test_memory_zero_ttl_is_not_stored() -> None:
    cache = InMemoryCache(max_entries=2)
    await cache.set("k", "v", ttl_seconds=0)
    assert await cache.get("k") is None


async def test_memory_close_clears() -> None:
    cache = InMemoryCache(max_entries=2)
    await cache.set("k", "v", ttl_seconds=60)
    await cache.close()
    assert len(cache) == 0


# ------------------------------------------------------------------ Redis adapter


class FakeRedis:
    def __init__(self, *, fail: bool = False) -> None:
        self.store: dict[str, tuple[str, int]] = {}
        self.fail = fail
        self.closed = False

    async def get(self, name: str) -> str | None:
        if self.fail:
            raise RedisConnectionError("unreachable")
        entry = self.store.get(name)
        return entry[0] if entry else None

    async def set(self, name: str, value: str, ex: int) -> bool:
        if self.fail:
            raise RedisConnectionError("unreachable")
        self.store[name] = (value, ex)
        return True

    async def aclose(self) -> None:
        self.closed = True


async def test_redis_round_trip_with_expiry() -> None:
    client = FakeRedis()
    cache = RedisCache(client)
    await cache.set("k", "v", ttl_seconds=30)
    assert await cache.get("k") == "v"
    assert client.store["k"] == ("v", 30)


async def test_redis_bytes_are_decoded() -> None:
    client = FakeRedis()
    client.store["k"] = (b"v", 30)  # type: ignore[assignment]
    assert await RedisCache(client).get("k") == "v"


async def test_redis_zero_ttl_is_not_stored() -> None:
    client = FakeRedis()
    await RedisCache(client).set("k", "v", ttl_seconds=0)
    assert client.store == {}


async def test_redis_errors_become_cache_errors() -> None:
    cache = RedisCache(FakeRedis(fail=True))
    with pytest.raises(CacheError):
        await cache.get("k")
    with pytest.raises(CacheError):
        await cache.set("k", "v", ttl_seconds=30)


async def test_redis_close_releases_client() -> None:
    client = FakeRedis()
    await RedisCache(client).close()
    assert client.closed


# ------------------------------------------------------------------ factory


async def test_factory_defaults_to_memory() -> None:
    assert isinstance(build_cache(Settings(_env_file=None)), InMemoryCache)


async def test_factory_builds_redis_from_url() -> None:
    cache = build_cache(Settings(_env_file=None, cache_url="redis://cache:6379/0"))
    assert isinstance(cache, RedisCache)
    await cache.close()


def test_unsupported_cache_url_is_rejected() -> None:
    with pytest.raises(ValueError, match="cache_url"):
        Settings(_env_file=None, cache_url="memcached://x")
