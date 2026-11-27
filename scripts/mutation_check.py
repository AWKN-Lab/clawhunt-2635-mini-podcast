#!/usr/bin/env python3
"""变异自证：证明关键测试真能抓住回归。

- A 相：原样全量 pytest，全过。
- B 相 M1：复制一份仓，把游标过滤 `<` 改成 `>`（只改这一处），
  跑 tests/test_pagination.py::test_full_traversal_no_dup_no_loss，
  该测试必须变红。
- B 相 M2：复制一份仓，把下架时的缓存失效改成 pass（只改这一处），
  跑 tests/test_cache.py::test_unpublish_invalidates_cache，
  该测试必须变红。
- B 相 M3：复制一份仓，把登录才查进度的判定改成恒真（只改这一处），
  跑 tests/test_guest_progress.py::test_guest_response_has_no_my_progress，
  该测试必须变红。
- C 相：原样全量 pytest 再跑一遍，全过；并核对 service.py SHA256
  变异前后一致（变异只动复制件，不动本仓）。

变异实验只在临时目录里做，不改本仓任何文件。
临时目录与 venv 均走家目录，不用 /tmp。
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "src" / "podcast_api" / "service.py"

MUTATIONS = [
    (
        "M1-cursor-flip",
        "rows = [ep for ep in rows if (ep.published_at, ep.id) < cursor_key]",
        "rows = [ep for ep in rows if (ep.published_at, ep.id) > cursor_key]  # MUTATED",
        "tests/test_pagination.py::test_full_traversal_no_dup_no_loss",
    ),
    (
        "M2-no-invalidate-on-unpublish",
        "        ep = self.store.unpublish(episode_id)\n        self.cache.invalidate_column(ep.column_code)",
        "        ep = self.store.unpublish(episode_id)\n        pass  # MUTATED: 下架不再清除缓存",
        "tests/test_cache.py::test_unpublish_invalidates_cache",
    ),
    (
        "M3-progress-for-guests",
        "        if user_id is not None:\n            progress_map = self.progress.get_progress(user_id, [ep.id for ep in page])",
        "        if True:  # MUTATED: 访客也查进度\n            progress_map = self.progress.get_progress(user_id, [ep.id for ep in page])",
        "tests/test_guest_progress.py::test_guest_response_has_no_my_progress",
    ),
]

TMP_BASE = Path(os.environ.get("CLAWHUNT_TMPDIR", Path.home() / ".cache" / "clawhunt-tmp"))
TMP_BASE.mkdir(parents=True, exist_ok=True)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pick_py() -> str:
    for cand in (ROOT / ".venv" / "bin" / "python", Path(sys.executable)):
        try:
            proc = subprocess.run(
                [str(cand), "-c", "import pytest"],
                capture_output=True, timeout=30,
            )
            if proc.returncode == 0:
                return str(cand)
        except (OSError, subprocess.SubprocessError):
            continue
    return sys.executable


def run(cmd, cwd):
    env = dict(os.environ)
    env["PYTHONPATH"] = str(Path(cwd) / "src") + os.pathsep + env.get("PYTHONPATH", "")
    return subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, env=env)


def main() -> int:
    test_py = pick_py()
    before = sha256(TARGET)
    print(f"service.py SHA256 before: {before}")

    print("=== A 相：原样全量 pytest ===")
    proc = run([test_py, "-m", "pytest", "-q"], ROOT)
    print(proc.stdout[-2000:])
    print(proc.stderr[-1000:])
    if proc.returncode != 0:
        print("A 相失败：原样测试未全过，变异自证拒绝继续")
        return 1

    for name, anchor, replacement, test_id in MUTATIONS:
        print(f"=== B 相 {name}：{test_id} 必须变红 ===")
        tmp = Path(tempfile.mkdtemp(prefix="mutation-2635-", dir=str(TMP_BASE)))
        try:
            shutil.copytree(
                ROOT, tmp / "repo",
                ignore=shutil.ignore_patterns(".venv", "__pycache__", ".pytest_cache", ".git", "evidence"),
            )
            target = tmp / "repo" / "src" / "podcast_api" / "service.py"
            text = target.read_text(encoding="utf-8")
            assert text.count(anchor) == 1, f"{name} 锚点出现 {text.count(anchor)} 次（应为 1）"
            target.write_text(text.replace(anchor, replacement), encoding="utf-8")
            proc = run([test_py, "-m", "pytest", "-q", test_id], tmp / "repo")
            tail = (proc.stdout + proc.stderr)[-1500:]
            print(tail)
            if proc.returncode == 0:
                print(f"{name} 未变红：测试没能抓住该回归，MUTATION CHECK: FAIL")
                return 1
            print(f"{name} 已变红（exit {proc.returncode}），测试抓住了回归")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    print("=== C 相：原样全量 pytest 再跑一遍 ===")
    proc = run([test_py, "-m", "pytest", "-q"], ROOT)
    print(proc.stdout[-2000:])
    if proc.returncode != 0:
        print("C 相失败")
        return 1
    after = sha256(TARGET)
    print(f"service.py SHA256 after:  {after}")
    if after != before:
        print("本仓 service.py 在变异中被改动，MUTATION CHECK: FAIL")
        return 1
    print("MUTATION CHECK: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
