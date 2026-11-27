"""Redis 风格缓存（进程内模拟，语义与 Redis 一致）。

- 访客请求按 (column, cursor, limit) 做 key，TTL 60 秒。
- 节目发布 / 下架 / 软删除时清除对应栏目（含 column=None 的全量 key）。
- 正式交付时把本类换成 redis-py 客户端：get/setex/keys+delete，
  key 格式与失效范围不变。
"""

from __future__ import annotations

import time


class Cache:
    def __init__(self, ttl_seconds: int = 60, clock=time.monotonic) -> None:
        self.ttl_seconds = ttl_seconds
        self._clock = clock
        self._data: dict[str, tuple[float, object]] = {}
        self.hits = 0
        self.misses = 0

    @staticmethod
    def key(column: str | None, cursor: str | None, limit: int) -> str:
        return f"mini:podcast:episodes:{column or ''}:{cursor or ''}:{limit}"

    def get(self, key: str):
        entry = self._data.get(key)
        if entry is None:
            self.misses += 1
            return None
        expires_at, value = entry
        if self._clock() >= expires_at:
            del self._data[key]
            self.misses += 1
            return None
        self.hits += 1
        return value

    def set(self, key: str, value) -> None:
        self._data[key] = (self._clock() + self.ttl_seconds, value)

    def invalidate_column(self, column: str) -> int:
        """清除该栏目与全量（column=None）key，返回清除条数。"""
        doomed = [
            k
            for k in self._data
            if k.split(":")[3] in (column, "")
        ]
        for k in doomed:
            del self._data[k]
        return len(doomed)

    def invalidate_all(self) -> int:
        n = len(self._data)
        self._data.clear()
        return n
