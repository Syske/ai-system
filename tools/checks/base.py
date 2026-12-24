"""Shared infrastructure for check submodules."""

import os
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]

ROOT = HERE.parent


class Checker:

    def __init__(self):
        self.errors = []
        self.warnings = []
        # P112：第三个桶——「没有执行」不得伪装成 PASS，也不得计作 FAIL。
        # 每条为 (阶段/条目, 原因)；原因必须指名缺失的依赖。
        self.skips = []

    def error(self, msg):
        self.errors.append(msg)

    def warn(self, msg):
        self.warnings.append(msg)

    def skip(self, item, reason):
        """记录一条未执行的检查腿及其缺失依赖（不计 error/warn）。"""
        self.skips.append((item, reason))


CARD_SCAN_SKIP_DIRS = frozenset({
    "temp",
    "worktrees",
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
})


def iter_card_dirs(ws_root):
    """枚举 <ws_root>/**/tasks/cards 目录（按路径排序）。

    只认 `tasks/cards` 两级结构，并在遍历中剪掉 `temp/`、`worktrees/`、`.git/` 等与
    任务卡无关但体积巨大的目录。不剪枝时全量遍历 workspaces/（实测 >4.5 万目录，
    其中 temp/ 与 worktrees/ 占绝大多数）会让 cli 单测与 check.py 卡死
    （2026-12-22：unittest 193 项后停在 test_card_sync.TestRealRepo）。
    """
    found = []
    for dirpath, dirnames, _ in os.walk(ws_root):
        dirnames[:] = sorted(d for d in dirnames if d not in CARD_SCAN_SKIP_DIRS)
        p = Path(dirpath)
        if p.name == "cards" and p.parent.name == "tasks":
            found.append(p)
    return sorted(found)


def iter_card_md(ws_root):
    """枚举 <ws_root>/**/tasks/cards/*.md（按路径排序，与 iter_card_dirs 同一剪枝）。"""
    return sorted(p for d in iter_card_dirs(ws_root) for p in d.glob("*.md"))


def load_yaml(path):
    import yaml

    try:
        with open(path, encoding="utf-8") as fh:
            return yaml.safe_load(fh) or {}
    except Exception as exc:
        return {"__error__": str(exc)}


def scanned_rels(root=None):
    """Repo-relative paths the content gates scan when no file list is given.

    Index (tracked + staged) UNION untracked-but-not-ignored. The second half
    exists because `git ls-files` alone lists only the index: a file the AI has
    just written but not yet `git add`-ed was structurally invisible to
    `check.py`, while the pre-commit gate (explicit staged list) blocked it.
    That made "check.py PASS" a claim it could not support for new files
    (2026-10-29 real occurrence; 2026-11-10 two-gate measurement).

    Ignored files stay out on purpose: a developer's git-ignored `.env` or
    machine-layer config is not a repository risk, and pulling in the
    Experience Inbox would break its read-only rule. `--exclude-standard`
    honors .gitignore / .git/info/exclude / core.excludesFile.

    Returns None when git is unavailable (not a repo, tarball copy, no `git` on
    PATH). Callers then keep the historical "no membership filter" behaviour —
    a filesystem walk — rather than silently scanning nothing.
    """

    r = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=str(root or ROOT), capture_output=True, text=True,
    )

    if r.returncode != 0:
        return None

    return {line for line in r.stdout.splitlines() if line}


def workspace_present(ws_root):
    """工作区形态判定（P112）：`workspaces/` 存在，或 `projects/` 与 `repositories/` 同时存在。

    只用单目录（如 `logs/`、`metrics/`）存在性会误判——`/tmp/logs` 这类无关目录
    就会让运行时段误以为环境齐备。
    """

    if (ws_root / "workspaces").is_dir():
        return True
    return (ws_root / "projects").is_dir() and (ws_root / "repositories").is_dir()
