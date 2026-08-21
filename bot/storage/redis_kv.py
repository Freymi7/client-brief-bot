from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Optional

from upstash_redis import Redis


@dataclass(frozen=True)
class RedisKVConfig:
    url: str
    token: str
    prefix: str = "cd"


class RedisKV:
    def __init__(self, cfg: RedisKVConfig) -> None:
        self._cfg = cfg
        self._redis = Redis(url=cfg.url, token=cfg.token)

    def _key(self, key: str) -> str:
        return f"{self._cfg.prefix}:{key}"

    async def get_bool(self, key: str) -> Optional[bool]:
        def _sync_get() -> Optional[bool]:
            value = self._redis.get(self._key(key))
            if value is None:
                return None
            if isinstance(value, (bytes, bytearray)):
                value = value.decode("utf-8", errors="ignore")
            s = str(value).strip().lower()
            if s in ("1", "true", "yes", "y", "on"):
                return True
            if s in ("0", "false", "no", "n", "off"):
                return False
            return None

        return await asyncio.to_thread(_sync_get)

    async def get_str(self, key: str) -> Optional[str]:
        def _sync_get() -> Optional[str]:
            value = self._redis.get(self._key(key))
            if value is None:
                return None
            if isinstance(value, (bytes, bytearray)):
                value = value.decode("utf-8", errors="ignore")
            return str(value)

        return await asyncio.to_thread(_sync_get)

    async def get_int(self, key: str) -> Optional[int]:
        def _sync_get() -> Optional[int]:
            value = self._redis.get(self._key(key))
            if value is None:
                return None
            if isinstance(value, (bytes, bytearray)):
                value = value.decode("utf-8", errors="ignore")
            s = str(value).strip()
            try:
                return int(s)
            except ValueError:
                return None

        return await asyncio.to_thread(_sync_get)

    async def set_bool(self, key: str, value: bool, ttl_seconds: Optional[int] = None) -> None:
        def _sync_set() -> None:
            v = "1" if value else "0"
            if ttl_seconds is None:
                self._redis.set(self._key(key), v)
                return
            self._redis.set(self._key(key), v, ex=ttl_seconds)

        await asyncio.to_thread(_sync_set)

    async def set_str(self, key: str, value: str, ttl_seconds: Optional[int] = None) -> None:
        def _sync_set() -> None:
            v = str(value)
            if ttl_seconds is None:
                self._redis.set(self._key(key), v)
                return
            self._redis.set(self._key(key), v, ex=ttl_seconds)

        await asyncio.to_thread(_sync_set)

    async def set_int(self, key: str, value: int, ttl_seconds: Optional[int] = None) -> None:
        def _sync_set() -> None:
            v = str(int(value))
            if ttl_seconds is None:
                self._redis.set(self._key(key), v)
                return
            self._redis.set(self._key(key), v, ex=ttl_seconds)

        await asyncio.to_thread(_sync_set)


class NullRedisKV(RedisKV):
    def __init__(self) -> None:
        self._store: dict[str, str] = {}

    async def get_bool(self, key: str) -> Optional[bool]:
        value = self._store.get(key)
        if value is None:
            return None
        return value == "1"

    async def set_bool(self, key: str, value: bool, ttl_seconds: Optional[int] = None) -> None:
        self._store[key] = "1" if value else "0"

    async def get_int(self, key: str) -> Optional[int]:
        value = self._store.get(key)
        if value is None:
            return None
        try:
            return int(value)
        except ValueError:
            return None

    async def set_int(self, key: str, value: int, ttl_seconds: Optional[int] = None) -> None:
        self._store[key] = str(int(value))

    async def get_str(self, key: str) -> Optional[str]:
        return self._store.get(key)

    async def set_str(self, key: str, value: str, ttl_seconds: Optional[int] = None) -> None:
        self._store[key] = str(value)
