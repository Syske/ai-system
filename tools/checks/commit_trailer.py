"""commit_trailer 检查项：统计近期提交里缺 `Aic-Run-Id:` trailer 的比例。

report-only：只产出 1 条聚合 WARN，绝不 error（历史提交不可改，硬 error 会阻断一切）。
默认区间：优先 `@{upstream}`，否则 `HEAD~10`；两者都取不到则 skip，不报错。
"""

import re
import subprocess
from pathlib import Path

from .base import ROOT

# 一行带非空值的 Aic-Run-Id trailer；键名大小写不敏感。
_TRAILER_RE = re.compile(r"(?im)^[ \t]*Aic-Run-Id:[ \t]*\S")
_SKIP_MARK = re.compile(r"\[skip-trailer\]", re.I)


def has_trailer(message):
    """消息中是否存在一行带非空值的 `Aic-Run-Id:` trailer。"""
    return bool(_TRAILER_RE.search(message or ""))


def _subject(message):
    """首个非注释、非空行（subject）。"""
    for line in (message or "").splitlines():
        if line.startswith("#"):
            continue
        if line.strip():
            return line.strip()
    return ""


def is_exempt(message):
    """无需 trailer 的提交：merge / revert / 含 [skip-trailer]。"""
    subject = _subject(message)
    if subject.startswith("Merge ") or subject.startswith("Revert "):
        return True
    return bool(_SKIP_MARK.search(message or ""))


def _git(repo, args):
    """运行 git；成功返回 stdout，失败返回 None（不抛）。"""
    try:
        r = subprocess.run(
            ["git", "-C", str(repo)] + list(args),
            capture_output=True, text=True, check=False,
        )
    except OSError:
        return None
    if r.returncode != 0:
        return None
    return r.stdout


def resolve_ref(repo):
    """选择对比区间起点：HEAD~10（近 10 次提交）→ upstream 分支 → None。

    先试 HEAD~10：本地提交即使已推送（upstream 与 HEAD 同点、upstream..HEAD 为空）
    也能覆盖最近 10 次提交，符合「近期提交 trailer 可观测」的目标。
    """
    if _git(repo, ["rev-parse", "--verify", "--quiet", "HEAD~10"]):
        return "HEAD~10"
    up = _git(repo, ["rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}"])
    if up and up.strip():
        return up.strip()
    return None


def git_commits(repo, ref):
    """返回 [(sha, full_message), ...]（区间 ref..HEAD）；git 失败抛 RuntimeError。"""
    out = _git(repo, ["log", "--format=%H%x1f%s%x1f%b%x1e", f"{ref}..HEAD"])
    if out is None:
        raise RuntimeError(f"git log failed for range {ref}..HEAD in {repo}")
    commits = []
    for chunk in out.split("\x1e"):
        chunk = chunk.strip("\n")
        if not chunk.strip():
            continue
        sha, sep, rest = chunk.partition("\x1f")
        if not sep:
            continue
        subject, sep2, body = rest.partition("\x1f")
        message = subject if not sep2 else f"{subject}\n{body}"
        commits.append((sha.strip(), message))
    return commits


def count_missing(repo, ref):
    """返回 (missing, total)：区间内缺 trailer 的提交数与总数。"""
    commits = git_commits(repo, ref)
    missing = 0
    for _sha, message in commits:
        if is_exempt(message) or has_trailer(message):
            continue
        missing += 1
    return missing, len(commits)


def check_commit_trailer(c, root=None, ref=None):
    """report-only 聚合 WARN；任何失败都降级为 skip，绝不 error。"""
    repo = Path(root) if root else Path(ROOT)
    chosen = ref if ref is not None else resolve_ref(repo)
    if not chosen:
        c.skip("commit_trailer", f"no usable git ref in {repo} (upstream/HEAD~10 unavailable)")
        return
    try:
        missing, total = count_missing(repo, chosen)
    except RuntimeError as exc:
        c.skip("commit_trailer", f"git log failed: {exc}")
        return
    if total == 0:
        c.skip("commit_trailer", f"no commits in {chosen}..HEAD")
        return
    if missing:
        c.warn(
            f"commit_trailer: {missing}/{total} commit(s) since {chosen} "
            f"missing Aic-Run-Id"
        )
