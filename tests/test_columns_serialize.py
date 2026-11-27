"""栏目与序列化白名单：只返回约定字段，不带嘉宾联系方式。"""

import json

import pytest

from podcast_api import PodcastService, Store, make_episode, seed_500
from podcast_api.service import COLUMN_FIELDS, EPISODE_FIELDS


@pytest.fixture()
def svc():
    return PodcastService(Store(seed_500()))


def test_list_columns_returns_enabled_only(svc):
    cols = svc.list_columns()
    assert [c["code"] for c in cols] == ["founder-talk", "member-story", "industry-note"]
    assert all("archive" != c["code"] for c in cols), "停用栏目不得返回"
    assert all(tuple(c.keys()) == COLUMN_FIELDS for c in cols)


def test_column_published_counts_sum_to_500(svc):
    cols = svc.list_columns()
    assert sum(c["published_count"] for c in cols) == 500


def test_episode_fields_whitelist_guest(svc):
    page = svc.list_episodes(limit=10)
    for item in page["items"]:
        assert tuple(item.keys()) == EPISODE_FIELDS
        assert set(item["column"].keys()) == {"code", "name"}


def test_no_contact_fields_anywhere(svc):
    page = svc.list_episodes(limit=30)
    blob = json.dumps(page, ensure_ascii=False).lower()
    for banned in ("phone", "tel", "email", "mail", "wechat", "微信", "mobile", "联系"):
        assert banned not in blob, f"序列化混入疑似联系方式字段：{banned}"


def test_guests_capped_at_two(svc):
    ep = make_episode(0)
    ep.guests = [
        {"display_name": f"虚构嘉宾{i}", "company_short": "虚构企业",
         "phone": "13800000000", "email": "x@example.invalid"}
        for i in range(4)
    ]
    svc2 = PodcastService(Store([ep]))
    item = svc2.list_episodes(limit=10)["items"][0]
    assert len(item["guests"]) == 2
    assert all(set(g.keys()) == {"display_name", "company_short"} for g in item["guests"])


def test_draft_and_deleted_excluded(svc):
    eps = seed_500()
    draft = make_episode(501)
    draft.status = "draft"
    deleted = make_episode(502)
    deleted.deleted_at = "2026-11-27T00:00:00Z"
    svc2 = PodcastService(Store(eps + [draft, deleted]))
    seen, cursor = [], None
    while True:
        page = svc2.list_episodes(limit=30, cursor=cursor)
        seen.extend(i["id"] for i in page["items"])
        cursor = page["next_cursor"]
        if not page["has_more"]:
            break
    assert len(seen) == 500
    assert draft.id not in seen and deleted.id not in seen


def test_sponsored_disclosure_label(svc):
    page = svc.list_episodes(limit=30)
    sponsored = [i for i in page["items"] if i["is_sponsored"]]
    assert sponsored, "种子数据应含赞助节目"
    assert all(i["disclosure_label"] == "赞助内容" for i in sponsored)
    plain = [i for i in page["items"] if not i["is_sponsored"]]
    assert all(i["disclosure_label"] is None for i in plain)
