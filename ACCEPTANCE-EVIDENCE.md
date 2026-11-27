# 验收证据对照（ClawHunt #2635，S6-POD-016）

平台验收标准原文（`2635-ac.txt`，逐字）：

1. 翻页遍历 500 期虚构节目，无重复、无遗漏（有测试）
2. 下架一期节目后再次请求列表，该期不再出现（缓存失效测试）
3. 500 期数据下访客请求 P95 小于 300ms（附压测报告）
4. 未登录请求的响应中不含 my_progress 字段（有测试）

## AC1 翻页遍历 500 期，无重复、无遗漏

- 测试：`tests/test_pagination.py::test_full_traversal_no_dup_no_loss`
  （limit=10 走 50 页，500 个 id 全唯一且等于全量种子集合），
  另有 limit=30（17 页）、limit=1（500 页）两档遍历、
  默认 limit=10、上限钳制 30、倒序、游标不重叠、非法游标报错。
- 结果：26 passed（`evidence/pytest-20261127.log`）。

## AC2 下架后该期不再出现（缓存失效）

- 测试：`tests/test_cache.py::test_unpublish_invalidates_cache`
  （先请求并命中缓存，再下架首页第一期，重请求后该期消失且仍满 10 条），
  另有发布后出现、软删除后消失、栏目 key 隔离、TTL 过期、登录请求不走访客缓存。
- 结果：26 passed（`evidence/pytest-20261127.log`）。
- 变异自证 M2：把下架时的缓存失效改成 pass，
  `test_unpublish_invalidates_cache` 变红，证明该测试真能抓住“下架不清缓存”
  的回归（`evidence/mutation-20261127.log`）。

## AC3 500 期下访客请求 P95 小于 300ms

- 压测：`scripts/bench.py`，500 期种子，访客首屏 / 翻页 / 栏目筛选混合请求 200 次。
- 结果（`evidence/bench-20261127.log`）：
  requests 200，mean 0.007ms，P50 0.002ms，P95 0.006ms，P99 0.310ms，
  max 0.352ms，threshold 300ms，BENCH: PASS。
- 诚实说明：本样品压测是进程内调用，不含真实网络与真实 Redis 往返；
  正式交付时用同一脚本口径对 FastAPI + 真实 Redis 重跑，
  P95 < 300ms 以正式压测报告为准。

## AC4 未登录请求不含 my_progress 字段

- 测试：`tests/test_guest_progress.py::test_guest_response_has_no_my_progress`
  （逐条断言 + 整页 JSON 文本断言均不含 my_progress），
  另有第二页同样断言、已登录用户有进度且无记录时给默认值、
  进度一页只批量查一次。
- 结果：26 passed（`evidence/pytest-20261127.log`）。
- 变异自证 M3：把登录才查进度的判定改成恒真，
  `test_guest_response_has_no_my_progress` 变红，证明该测试真能抓住
  “访客混入进度”的回归（`evidence/mutation-20261127.log`）。

## 变异自证总结果

`scripts/mutation_check.py`：A 相原样 26 passed；B 相三处单点变异
（M1 游标过滤 `<` 改 `>`、M2 下架不清缓存、M3 访客也返进度）
对应测试全部变红；C 相原样重跑 26 passed，变异前后
`service.py` SHA256 一致（8b029cf84d9c18b74abb0fff675776f9062d50f7189af05a42354960f73e6bd7），
MUTATION CHECK: PASS（`evidence/mutation-20261127.log`）。

## 一键复跑

`bash setup.sh`：pytest → 变异自证 → 压测 → MANIFEST 核对，
末尾 SELFTEST: PASS（`evidence/selftest-setup-sh-20261127.log`）。
