"""虚构数据层：栏目与节目。

500 期虚构节目由确定性种子生成（uuid5 + 固定时间步进），
每次运行结果一致，便于翻页遍历断言“无重复、无遗漏”。
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

BASE_TIME = datetime(2026, 11, 27, 0, 0, 0, tzinfo=timezone.utc)
NAMESPACE = uuid.UUID("6ba7b810-9dad-11d1-80b4-00c04fd430c8")

HOSTING_MODES = ("studio", "remote", "live")


@dataclass(frozen=True)
class Column:
    code: str
    name: str
    cover_url: str
    enabled: bool = True


COLUMNS = (
    Column("founder-talk", "创始人播客", "https://example.invalid/covers/founder-talk.png"),
    Column("member-story", "会员故事", "https://example.invalid/covers/member-story.png"),
    Column("industry-note", "产业手记", "https://example.invalid/covers/industry-note.png"),
    Column("archive", "归档栏目", "https://example.invalid/covers/archive.png", enabled=False),
)


@dataclass
class Episode:
    id: str
    slug: str
    title: str
    subtitle: str
    cover_url: str
    column_code: str
    duration_sec: int
    published_at: str  # ISO 8601 UTC，字符串可直接按字典序比较
    guests: list  # 每位仅含 display_name / company_short，无联系方式
    is_sponsored: bool
    disclosure_label: str | None
    hosting_mode: str
    status: str = "published"  # published | draft
    deleted_at: str | None = None

    def is_visible(self) -> bool:
        return self.status == "published" and self.deleted_at is None


def make_episode(index: int) -> Episode:
    """index 0..499：published_at 严格递减（每期 37 分钟），id 唯一。"""
    published = BASE_TIME - timedelta(minutes=37 * index)
    column = COLUMNS[index % 3]
    n_guests = index % 3  # 0、1、2 位嘉宾轮换
    guests = [
        {
            "display_name": f"虚构嘉宾{chr(0x41 + index % 26)}{g + 1}",
            "company_short": f"虚构企业{index % 50 + 1:02d}",
        }
        for g in range(n_guests)
    ]
    sponsored = index % 9 == 0
    return Episode(
        id=str(uuid.uuid5(NAMESPACE, f"episode-{index:03d}")),
        slug=f"ep-{index + 1:03d}-fictional",
        title=f"虚构节目·第 {index + 1:03d} 期",
        subtitle=f"虚构副标题 {index + 1:03d}：本期只用虚构内容做分页与缓存验证",
        cover_url=f"https://example.invalid/covers/ep-{index + 1:03d}.png",
        column_code=column.code,
        duration_sec=600 + (index * 37) % 2400,
        published_at=published.strftime("%Y-%m-%dT%H:%M:%SZ"),
        guests=guests,
        is_sponsored=sponsored,
        disclosure_label="赞助内容" if sponsored else None,
        hosting_mode=HOSTING_MODES[index % 3],
    )


def seed_500() -> list[Episode]:
    return [make_episode(i) for i in range(500)]


@dataclass
class Store:
    episodes: list[Episode] = field(default_factory=list)

    def visible(self, column: str | None = None) -> list[Episode]:
        rows = [ep for ep in self.episodes if ep.is_visible()]
        if column is not None:
            rows = [ep for ep in rows if ep.column_code == column]
        rows.sort(key=lambda ep: (ep.published_at, ep.id), reverse=True)
        return rows

    def get(self, episode_id: str) -> Episode | None:
        for ep in self.episodes:
            if ep.id == episode_id:
                return ep
        return None

    def unpublish(self, episode_id: str) -> Episode:
        ep = self.get(episode_id)
        if ep is None:
            raise KeyError(episode_id)
        ep.status = "draft"
        return ep

    def publish(self, episode_id: str) -> Episode:
        ep = self.get(episode_id)
        if ep is None:
            raise KeyError(episode_id)
        ep.status = "published"
        ep.deleted_at = None
        return ep

    def soft_delete(self, episode_id: str) -> Episode:
        ep = self.get(episode_id)
        if ep is None:
            raise KeyError(episode_id)
        ep.deleted_at = "2026-11-27T00:00:00Z"
        return ep
