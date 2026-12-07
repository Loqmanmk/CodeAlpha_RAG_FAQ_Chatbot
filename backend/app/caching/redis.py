"""Shared cache on Redis, for running several API instances (Adapter)."""

from collections.abc import Awaitable
from typing import Protocol

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.exceptions import CacheError

REDIS_TIMEOUT_SECONDS = 0.5


class AsyncRedisClient(Protocol):
    """The slice of the redis.asyncio client this adapter uses (eases testing)."""

    def get(self, name: str) -> Awaitable[str | bytes | None]: ...

    def set(self, name: str, value: str, ex: int) -> Awaitable[object]: ...

    def aclose(self) -> Awaitable[None]: ...


class RedisCache:
    """Adapts redis.asyncio to the ``Cache`` protocol.

    Short timeouts keep a slow Redis from slowing the chat: on any Redis error
    the adapter raises ``CacheError`` and the service carries on uncached.
    """

    def __init__(self, client: AsyncRedisClient) -> None:
        self._client = client

    @classmethod
    def from_url(cls, url: str) -> RedisCache:
        """Build from ``redis://`` or ``rediss://`` (TLS) URLs."""
        client = Redis.from_url(
            url,
            decode_responses=True,
            socket_timeout=REDIS_TIMEOUT_SECONDS,
            socket_connect_timeout=REDIS_TIMEOUT_SECONDS,
        )
        return cls(client)

    async def get(self, key: str) -> str | None:
        """Read one key."""
        try:
            value = await self._client.get(key)
        except RedisError as exc:
            raise CacheError(str(exc)) from exc
        return value.decode() if isinstance(value, bytes) else value

    async def set(self, key: str, value: str, ttl_seconds: int) -> None:
        """Write one key with an expiry."""
        if ttl_seconds <= 0:
            return
        try:
            await self._client.set(key, value, ex=ttl_seconds)
        except RedisError as exc:
            raise CacheError(str(exc)) from exc

    async def close(self) -> None:
        """Release the connection pool."""
        await self._client.aclose()
