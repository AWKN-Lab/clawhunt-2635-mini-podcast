"""AC4：未登录请求的响应中不含 my_progress 字段；已登录用户有进度。"""

import pytest

from podcast_api import PodcastService, ProgressStore, Store, seed_500


@pytest.fixture()
def svc():
    records = {
        "user-fictional-1": {},
    }
    eps = seed_500()
    records["user-fictional-1"][eps[0].id] = {"position_sec": 123, "completed": False}
    records["user-fictional-1"][eps[1].id] = {"position_sec": 900, "completed": True}
    return PodcastService(Store(eps), progress=ProgressStore(records))


def test_guest_response_has_no_my_progress(svc):
    page = svc.list_episodes(limit=10)
    assert "my_progress" not in page
    for item in page["items"]:
        assert "my_progress" not in item, f"访客响应混入 my_progress：{item['id']}"
    import json

    assert "my_progress" not in json.dumps(page, ensure_ascii=False)


def test_guest_second_page_has_no_my_progress(svc):
    p1 = svc.list_episodes(limit=10)
    p2 = svc.list_episodes(limit=10, cursor=p1["next_cursor"])
    for item in p2["items"]:
        assert "my_progress" not in item


def test_logged_in_response_has_my_progress(svc):
    page = svc.list_episodes(limit=10, user_id="user-fictional-1")
    by_id = {item["id"]: item for item in page["items"]}
    first = seed_500()[0]
    assert by_id[first.id]["my_progress"] == {"position_sec": 123, "completed": False}
    second = seed_500()[1]
    assert by_id[second.id]["my_progress"] == {"position_sec": 900, "completed": True}
    # 无记录的节目给默认进度，而不是缺字段
    third = seed_500()[2]
    assert by_id[third.id]["my_progress"] == {"position_sec": 0, "completed": False}


def test_progress_uses_batch_lookup(svc):
    svc.list_episodes(limit=10, user_id="user-fictional-1")
    assert svc.progress.batch_calls == 1, "一页只应批量查一次进度，禁止逐条查询"
    svc.list_episodes(limit=10, user_id="user-fictional-1")
    assert svc.progress.batch_calls == 2
