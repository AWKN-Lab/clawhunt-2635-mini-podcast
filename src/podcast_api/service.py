"""节目列表服务：栏目筛选、游标分页、缓存、字段白名单序列化。

接口（正式交付为 FastAPI 路由，本样品为同语义的 Python 服务）：
- GET /api/mini/podcast/columns
- GET /api/mini/podcast/episodes?column=&cursor=&limit=

游标基于 (published_at, id)，按 published_at 倒序；limit 默认 10、最大 30。
"""

from __future__ import annotations

import base64
import json

from .cache import Cache
from .progress import ProgressStore
from .store import COLUMNS, Store

DEFAULT_LIMIT = 10
MAX_LIMIT = 30

EPISODE_FIELDS = (
    "id",
    "slug",
    "title",
    "subtitle",
    "cover_url",
    "column",
    "duration_sec",
    "published_at",
    "guests",
    "is_sponsored",
    "disclosure_label",
    "hosting_mode",
)

COLUMN_FIELDS = ("code", "name", "cover_url", "published_count")


def encode_cursor(published_at: str, episode_id: str) -> str:
    raw = json.dumps({"t": published_at, "id": episode_id}, separators=(",", ":"))
    return base64.urlsafe_b64encode(raw.encode()).decode()


def decode_cursor(cursor: str) -> tuple[str, str]:
    try:
        data = json.loads(base64.urlsafe_b64decode(cursor.encode()).decode())
        return str(data["t"]), str(data["id"])
    except Exception as exc:  # noqa: BLE001 - 任何非法游标都按 400 处理
        raise ValueError(f"invalid cursor: {cursor!r}") from exc


class PodcastService:
    def __init__(
        self,
        store: Store,
        cache: Cache | None = None,
        progress: ProgressStore | None = None,
    ) -> None:
        self.store = store
        self.cache = cache or Cache(ttl_seconds=60)
        self.progress = progress or ProgressStore()

    def list_columns(self) -> list[dict]:
        counts: dict[str, int] = {}
        for ep in self.store.visible():
            counts[ep.column_code] = counts.get(ep.column_code, 0) + 1
        return [
            {
                "code": col.code,
                "name": col.name,
                "cover_url": col.cover_url,
                "published_count": counts.get(col.code, 0),
            }
            for col in COLUMNS
            if col.enabled
        ]

    def list_episodes(
        self,
        column: str | None = None,
        cursor: str | None = None,
        limit: int = DEFAULT_LIMIT,
        user_id: str | None = None,
    ) -> dict:
        if column is not None and column not in {c.code for c in COLUMNS}:
            raise ValueError(f"unknown column: {column!r}")
        try:
            limit = int(limit)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"invalid limit: {limit!r}") from exc
        limit = max(1, min(MAX_LIMIT, limit))
        cursor_key = decode_cursor(cursor) if cursor else None

        is_guest = user_id is None
        cache_key = Cache.key(column, cursor, limit) if is_guest else None
        if cache_key is not None:
            cached = self.cache.get(cache_key)
            if cached is not None:
                return cached

        rows = self.store.visible(column)
        if cursor_key is not None:
            rows = [ep for ep in rows if (ep.published_at, ep.id) < cursor_key]
        page = rows[:limit]
        next_cursor = None
        if len(rows) > limit:
            last = page[-1]
            next_cursor = encode_cursor(last.published_at, last.id)

        progress_map: dict[str, dict] = {}
        if user_id is not None:
            progress_map = self.progress.get_progress(user_id, [ep.id for ep in page])
        items = [self._serialize(ep, progress_map.get(ep.id)) for ep in page]
        result = {"items": items, "next_cursor": next_cursor, "has_more": next_cursor is not None}
        if cache_key is not None:
            self.cache.set(cache_key, result)
        return result

    @staticmethod
    def _serialize(ep, my_progress: dict | None) -> dict:
        column = next(c for c in COLUMNS if c.code == ep.column_code)
        item = {
            "id": ep.id,
            "slug": ep.slug,
            "title": ep.title,
            "subtitle": ep.subtitle,
            "cover_url": ep.cover_url,
            "column": {"code": column.code, "name": column.name},
            "duration_sec": ep.duration_sec,
            "published_at": ep.published_at,
            # 嘉宾最多 2 位，只含显示名与企业简称，不带任何联系方式
            "guests": [
                {"display_name": g["display_name"], "company_short": g["company_short"]}
                for g in ep.guests[:2]
            ],
            "is_sponsored": ep.is_sponsored,
            "disclosure_label": ep.disclosure_label,
            "hosting_mode": ep.hosting_mode,
        }
        if my_progress is not None:
            item["my_progress"] = {
                "position_sec": my_progress["position_sec"],
                "completed": my_progress["completed"],
            }
        assert tuple(item.keys()) == EPISODE_FIELDS or (
            tuple(item.keys()) == EPISODE_FIELDS + ("my_progress",)
        ), f"序列化字段超出白名单：{sorted(item.keys())}"
        return item

    # -- 发布 / 下架：改状态后立即清除对应缓存 -------------------------
    def unpublish(self, episode_id: str) -> dict:
        ep = self.store.unpublish(episode_id)
        self.cache.invalidate_column(ep.column_code)
        return {"id": ep.id, "status": ep.status}

    def publish(self, episode_id: str) -> dict:
        ep = self.store.publish(episode_id)
        self.cache.invalidate_column(ep.column_code)
        return {"id": ep.id, "status": ep.status}

    def soft_delete(self, episode_id: str) -> dict:
        ep = self.store.soft_delete(episode_id)
        self.cache.invalidate_column(ep.column_code)
        return {"id": ep.id, "status": ep.status, "deleted_at": ep.deleted_at}
