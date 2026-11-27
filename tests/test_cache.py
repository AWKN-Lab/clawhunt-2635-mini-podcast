"""AC2：下架一期节目后再次请求列表，该期不再出现（缓存失效测试）。"""

import pytest

from podcast_api import Cache, PodcastService, Store, make_episode, seed_500


@pytest.fixture()
def svc():
    return PodcastService(Store(seed_500()))


def test_unpublish_invalidates_cache(svc):
    first = svc.list_episodes(limit=10)
    target = first["items"][0]["id"]
    assert svc.cache.hits == 0
    again = svc.list_episodes(limit=10)
    assert again == first
    assert svc.cache.hits == 1, "第二次访客请求应命中缓存"
    svc.unpublish(target)
    third = svc.list_episodes(limit=10)
    ids = [item["id"] for item in third["items"]]
    assert target not in ids, "下架后缓存未失效，旧节目仍出现"
    assert len(third["items"]) == 10
    assert len(set(ids)) == 10


def test_publish_invalidates_cache(svc):
    eps = seed_500()
    draft = make_episode(500)
    draft.status = "draft"
    svc2 = PodcastService(Store(eps + [draft]))
    page = svc2.list_episodes(limit=30)
    assert draft.id not in [i["id"] for i in page["items"]]
    svc2.publish(draft.id)
    seen, cursor = [], None
    while True:
        pg = svc2.list_episodes(limit=30, cursor=cursor)
        seen.extend(i["id"] for i in pg["items"])
        cursor = pg["next_cursor"]
        if not pg["has_more"]:
            break
    assert draft.id in seen and len(seen) == 501


def test_soft_delete_invalidates_cache(svc):
    first = svc.list_episodes(limit=10)
    target = first["items"][1]["id"]
    svc.soft_delete(target)
    page = svc.list_episodes(limit=10)
    assert target not in [i["id"] for i in page["items"]]


def test_cache_key_includes_column(svc):
    svc.list_episodes(column="founder-talk", limit=10)
    svc.list_episodes(column="member-story", limit=10)
    assert svc.cache.misses == 2
    svc.list_episodes(column="founder-talk", limit=10)
    assert svc.cache.hits == 1


def test_cache_ttl_expires():
    cache = Cache(ttl_seconds=0)  # 立刻过期
    svc = PodcastService(Store(seed_500()), cache=cache)
    svc.list_episodes(limit=10)
    svc.list_episodes(limit=10)
    assert cache.hits == 0, "TTL 过期后不应命中"


def test_logged_in_requests_not_cached(svc):
    svc.list_episodes(limit=10, user_id="user-fictional-1")
    svc.list_episodes(limit=10, user_id="user-fictional-1")
    assert svc.cache.misses == 0 and svc.cache.hits == 0, "登录请求带个人进度，不得走访客缓存"
