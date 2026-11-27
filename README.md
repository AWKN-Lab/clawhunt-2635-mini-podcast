# clawhunt-2635-mini-podcast

ClawHunt #2635（S6-POD-016）样品仓库：会员空间平台 · 小程序节目列表接口——
栏目筛选、游标分页与缓存。

> 样品说明：本仓是任务核心功能的最小可验证样品（纯 Python 内存实现），
> 证明栏目筛选、(published_at, id) 游标分页、访客 Redis 缓存与失效、
> 字段白名单序列化、收听进度批量查询五件事都能按验收标准跑通。
> 正式交付按提案改为 FastAPI + PostgreSQL 16 + 真实 Redis，
> 接口、游标格式、缓存 key 与失效语义与本样品一致。
> 只用虚构测试数据，不出现客户名称与任何真实个人信息。

## 接口

- `GET /api/mini/podcast/columns`：返回启用中的栏目（code、name、cover_url、已发布期数）。
- `GET /api/mini/podcast/episodes?column=&cursor=&limit=`：只返回
  status=published 且未软删除的节目，按 published_at 倒序，
  游标基于 (published_at, id)，limit 默认 10、最大 30。
  每条返回 id、slug、title、subtitle、cover_url、column（code、name）、
  duration_sec、published_at、guests（最多 2 位：显示名、企业简称）、
  is_sponsored 与披露标签、hosting_mode。
  已登录用户额外返回 my_progress（position_sec、completed）；
  未登录访客不返回 my_progress 字段。
  访客请求按 (column, cursor) 在 Redis 缓存 60 秒，
  节目发布或下架时清除对应缓存。
- OpenAPI 文档：`docs/openapi.yaml`。

## 运行与测试

```bash
bash setup.sh   # pytest → 变异自证 → 压测 → MANIFEST 核对，末尾打印 SELFTEST: PASS
```

也可手动跑：

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
PYTHONPATH=src .venv/bin/python -m pytest -q
PYTHONPATH=src .venv/bin/python scripts/bench.py
```

Python >= 3.11，只依赖 pytest。临时目录走家目录（`$HOME/.cache/clawhunt-tmp`），
不往 /tmp 写大文件。

## 结构

- `src/podcast_api/store.py`：虚构数据层，500 期节目确定性种子生成。
- `src/podcast_api/service.py`：栏目筛选、游标分页、缓存、序列化。
- `src/podcast_api/cache.py`：Redis 风格缓存（TTL 60 秒，进程内模拟）。
- `src/podcast_api/progress.py`：收听进度批量查询桩（一次批量调用，防 N+1）。
- `tests/`：26 个测试，分 AC1 翻页、AC2 缓存失效、AC4 访客进度、
  栏目与序列化白名单四组。
- `scripts/mutation_check.py`：变异自证（3 处单点变异必须被测试抓住）。
- `scripts/bench.py`：500 期下访客请求 P95 压测。
- `scripts/make_manifest.py`：生成 `MANIFEST.sha256`。
- `evidence/`：pytest、变异、压测、一键复跑原始日志。

## 测试结果（2026-11-27 实测）

- pytest：26 passed in 0.52s（`evidence/pytest-20261127.log`）
- 变异自证：MUTATION CHECK: PASS——游标翻转、下架不清缓存、
  访客也返进度三处单点变异均被对应测试变红抓住；
  变异前后 `service.py` SHA256 不变（`evidence/mutation-20261127.log`）
- 压测：500 期、200 次访客混合请求，P50 0.002ms、P95 0.006ms、
  最大 0.352ms，阈值 300ms，BENCH: PASS（`evidence/bench-20261127.log`）
- 一键复跑：`bash setup.sh` 末尾 SELFTEST: PASS
  （`evidence/selftest-setup-sh-20261127.log`）

## 验收对照

见 `ACCEPTANCE-EVIDENCE.md`：四条平台验收标准逐条对照测试与证据。

## 已知限制

- 本样品是内存实现，不是 FastAPI + PostgreSQL + 真实 Redis；
  压测是进程内调用，不含真实网络与真实 Redis 往返，
  正式交付时用同一脚本口径对真实栈重跑，P95 < 300ms 以正式压测报告为准。
- 缓存用进程内 `Cache` 类模拟 Redis 语义；正式交付换 redis-py 客户端，
  key 格式与失效范围不变。
- 进度查询是接口桩；正式交付接 S2-IAM / 进度表批量查询。
