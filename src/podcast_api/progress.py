"""收听进度批量查询（接口桩：正式交付时接 S2-IAM / 进度表批量查询）。

- 一次调用按 episode_id 列表批量返回，不逐条查询（防 N+1）。
- 无记录的节目返回默认进度 position_sec=0、completed=False。
"""

from __future__ import annotations


class ProgressStore:
    def __init__(self, records: dict | None = None) -> None:
        # records: {user_id: {episode_id: {"position_sec": int, "completed": bool}}}
        self._records: dict = records or {}
        self.batch_calls = 0

    def get_progress(self, user_id: str, episode_ids: list[str]) -> dict[str, dict]:
        self.batch_calls += 1
        mine = self._records.get(user_id, {})
        return {
            eid: dict(mine.get(eid, {"position_sec": 0, "completed": False}))
            for eid in episode_ids
        }
