#!/usr/bin/env python3
"""压测：500 期虚构节目下访客请求 P95（AC3）。

做法：500 期全量种子 + 访客首屏 / 翻页 / 栏目筛选混合请求 200 次，
逐次计时，输出 N / P50 / P95 / 最大值；P95 < 300ms 即通过。
本样品为进程内调用（不含真实网络与真实 Redis）；正式交付时
用同一脚本口径对 FastAPI + 真实 Redis 重跑，报告附在压测结果里。
"""

from __future__ import annotations

import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from podcast_api import PodcastService, Store, seed_500  # noqa: E402


def percentile(values: list[float], pct: float) -> float:
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(len(ordered) * pct / 100)))
    return ordered[idx]


def main() -> int:
    svc = PodcastService(Store(seed_500()))
    latencies: list[float] = []
    cursor = None
    for i in range(200):
        if i % 3 == 0:
            start = time.perf_counter()
            page = svc.list_episodes(limit=10)
            cursor = page["next_cursor"]
        elif i % 3 == 1:
            start = time.perf_counter()
            page = svc.list_episodes(limit=10, cursor=cursor)
            cursor = page["next_cursor"] or None
        else:
            start = time.perf_counter()
            svc.list_episodes(column="founder-talk", limit=30)
        latencies.append((time.perf_counter() - start) * 1000)
    p50 = percentile(latencies, 50)
    p95 = percentile(latencies, 95)
    p99 = percentile(latencies, 99)
    print(f"episodes: 500")
    print(f"requests: {len(latencies)}")
    print(f"mean_ms: {statistics.mean(latencies):.3f}")
    print(f"p50_ms: {p50:.3f}")
    print(f"p95_ms: {p95:.3f}")
    print(f"p99_ms: {p99:.3f}")
    print(f"max_ms: {max(latencies):.3f}")
    print(f"threshold_ms: 300")
    if p95 < 300:
        print("BENCH: PASS (p95 < 300ms)")
        return 0
    print("BENCH: FAIL (p95 >= 300ms)")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
