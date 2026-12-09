#!/usr/bin/env python3
"""安装仓库本地 Git hooks（目前只有 commit-msg）。

把 tools/git-hooks/commit-msg 安装到 `git rev-parse --git-dir`/hooks/commit-msg，
并 chmod +x。幂等：源内容与目标一致时不重写；若目标已存在且不是本工具安装的，
先备份为 `commit-msg.bak`（再存在则用带时间戳的备份名）并提示。

只读源文件、只写 .git/hooks，不触碰工作树与其它 hook。
"""

import argparse
import os
import shutil
import stat
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_DEFAULT = HERE.parent  # tools/ 的父目录即仓库根（ai-system）
HOOK_SRC = HERE / "git-hooks" / "commit-msg"
HOOK_NAME = "commit-msg"
# 用于识别「本工具安装的 hook」的标记
MARKER = "managed-by: ai-system/tools/install-git-hooks.py"


def _git_dir(repo):
    """`git rev-parse --git-dir` → 绝对路径；失败抛 RuntimeError。"""
    try:
        r = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "--git-dir"],
            capture_output=True, text=True, check=False,
        )
    except OSError as exc:
        raise RuntimeError(f"cannot run git: {exc}") from exc
    if r.returncode != 0:
        msg = (r.stderr or r.stdout).strip()
        raise RuntimeError(msg or f"git rev-parse --git-dir failed: {r.returncode}")
    gd = Path(r.stdout.strip())
    return gd if gd.is_absolute() else (Path(repo) / gd)


def _is_ours(path):
    try:
        return MARKER in path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False


def install(repo=REPO_DEFAULT, hook_src=HOOK_SRC, hook_name=HOOK_NAME):
    """安装 hook；返回 (status, target, backup)。status ∈ installed/updated/unchanged。"""
    repo = Path(repo)
    hook_src = Path(hook_src)
    if not hook_src.is_file():
        raise RuntimeError(f"hook source not found: {hook_src}")
    gd = _git_dir(repo)
    hooks_dir = gd / "hooks"
    hooks_dir.mkdir(parents=True, exist_ok=True)
    target = hooks_dir / hook_name

    source_bytes = hook_src.read_bytes()
    backup = None

    if target.exists():
        if target.read_bytes() == source_bytes:
            status = "unchanged"
            _make_executable(target)
            return status, target, backup
        if not _is_ours(target):
            backup = target.with_name(target.name + ".bak")
            if backup.exists():
                backup = target.with_name(
                    f"{target.name}.bak.{int(time.time())}"
                )
            shutil.copy2(target, backup)
        status = "updated"
    else:
        status = "installed"

    target.write_bytes(source_bytes)
    _make_executable(target)
    return status, target, backup


def _make_executable(path):
    mode = path.stat().st_mode
    path.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="install-git-hooks.py",
        description="Install ai-system local git hooks (commit-msg) into this repo.",
    )
    parser.add_argument(
        "--repo", default=str(REPO_DEFAULT),
        help="Repository root (default: ai-system root).",
    )
    args = parser.parse_args(argv)

    try:
        status, target, backup = install(Path(args.repo))
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if status == "unchanged":
        print(f"commit-msg hook already up to date: {target} (no rewrite)")
    else:
        verb = "installed" if status == "installed" else "updated"
        print(f"commit-msg hook {verb}: {target}")
    if backup is not None:
        print(f"  existing non-ai-system hook backed up to: {backup}")
    print("  取 run_id: python3 tools/run-log.py trailer")
    print("  紧急豁免: AIC_SKIP_TRAILER=1 或 git commit --no-verify")
    return 0


if __name__ == "__main__":
    sys.exit(main())
