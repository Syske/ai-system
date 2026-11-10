"""Shared infrastructure for check submodules."""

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
