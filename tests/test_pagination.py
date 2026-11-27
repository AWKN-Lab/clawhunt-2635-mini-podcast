"""AC1：翻页遍历 500 期虚构节目，无重复、无遗漏。"""

import pytest

from podcast_api import PodcastService, Store, seed_500
from podcast_api.service import DEFAULT_LIMIT, MAX_LIMIT


@pytest.fixture()
def svc():
    return PodcastService(Store(seed_500()))


def walk(svc, limit):
    seen, pages, cursor = [], 0, None
    while True:
        page = svc.list_episodes(limit=limit, cursor=cursor)
        seen.extend(item["id"] for item in page["items"])
        pages += 1
        cursor = page["next_cursor"]
        if not page["has_more"]:
            break
        assert pages < 1000, "翻页未收敛"
    return seen, pages


def test_full_traversal_no_dup_no_loss(svc):
    seen, pages = walk(svc, 10)
    assert len(seen) == 500
    assert len(set(seen)) == 500, "出现重复节目"
    assert set(seen) == {ep.id for ep in seed_500()}, "出现遗漏节目"
    assert pages == 50


def test_traversal_limit_30(svc):
    seen, pages = walk(svc, 30)
    assert len(seen) == 500 and len(set(seen)) == 500
    assert pages == 17  # 16 页满 + 1 页 20 条


def test_traversal_limit_1(svc):
    seen, pages = walk(svc, 1)
    assert len(seen) == 500 and len(set(seen)) == 500
    assert pages == 500


def test_default_limit_is_10(svc):
    page = svc.list_episodes()
    assert len(page["items"]) == DEFAULT_LIMIT
    assert page["has_more"] is True


def test_limit_clamped_to_30(svc):
    page = svc.list_episodes(limit=999)
    assert len(page["items"]) == MAX_LIMIT


def test_order_descending_by_published_at(svc):
    page = svc.list_episodes(limit=30)
    stamps = [item["published_at"] for item in page["items"]]
    assert stamps == sorted(stamps, reverse=True)
    assert len(set(stamps)) == len(stamps), "published_at 必须唯一，否则游标会丢数据"


def test_cursor_roundtrip_pages_do_not_overlap(svc):
    p1 = svc.list_episodes(limit=10)
    p2 = svc.list_episodes(limit=10, cursor=p1["next_cursor"])
    ids1 = {i["id"] for i in p1["items"]}
    ids2 = {i["id"] for i in p2["items"]}
    assert not ids1 & ids2
    assert p2["items"][0]["published_at"] < p1["items"][-1]["published_at"]


def test_invalid_cursor_raises(svc):
    with pytest.raises(ValueError):
        svc.list_episodes(cursor="not-a-cursor!!!")


def test_unknown_column_raises(svc):
    with pytest.raises(ValueError):
        svc.list_episodes(column="no-such-column")
