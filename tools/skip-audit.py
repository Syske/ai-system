#!/usr/bin/env python3
"""只读绕过率审计：统计 git commit 是否带 `Aic-Run-Id:` trailer。

bypass_ratio = 缺 trailer 的 commit 数 / 总 commit 数。
另统计 runs/*.jsonl 中带 skills 事件的 run 占比（skill_event_ratio）。
不修改仓库、不写文件、不参与任何 checker 判定。
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

# 一个 commit 允许有多行 `Aic-Run-Id:`，只要求至少一行非空值。
_TRAILER_RE = re.compile(r"(?m)^Aic-Run-Id:\s*\S+")


def _git_log(repo, ref, limit):
    """返回 [(sha, body), ...]；失败抛 RuntimeError。"""
    command = ["git", "log", "--format=%H%x1f%B%x1e"]
    if limit is not None:
        command.extend(["-n", str(limit)])
    # --from REF 表示「REF 之后到 HEAD」的区间；HEAD 本身表示全量历史。
    command.append("HEAD" if ref == "HEAD" else f"{ref}..HEAD")
    try:
        result = subprocess.run(
            command,
            cwd=str(repo),
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError as exc:
        raise RuntimeError(f"cannot run git: {exc}") from exc
    if result.returncode != 0:
        message = (result.stderr or result.stdout).strip()
        raise RuntimeError(message or f"git log failed: {result.returncode}")

    commits = []
    for chunk in result.stdout.split("\x1e"):
        chunk = chunk.strip("\n")
        if not chunk.strip():
            continue
        sha, separator, body = chunk.partition("\x1f")
        if not separator:
            continue
        commits.append((sha.strip(), body))
    return commits


def _has_trailer(body):
    return bool(_TRAILER_RE.search(body))


def _run_files(workspace):
    """列出 workspace 内的 run JSONL（不递归 temp）。"""
    files = []
    if workspace.is_dir():
        files.extend((workspace / "runs").glob("*.jsonl"))
        workspaces = workspace / "workspaces"
        if workspaces.is_dir():
            files.extend(workspaces.glob("*/runs/*.jsonl"))
    return sorted({path.resolve() for path in files if path.is_file()})


def _run_has_skills(path):
    """run JSONL 中是否存在带非空 skills 的 agent_launched 事件。"""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("type") != "agent_launched":
            continue
        payload = event.get("payload")
        if isinstance(payload, dict) and payload.get("skills"):
            return True
    return False


def _ratio(numerator, denominator):
    return 0.0 if denominator == 0 else numerator / denominator


def _audit(args):
    try:
        commits = _git_log(Path(args.repo), args.from_ref, args.limit)
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    total = len(commits)
    without = sum(1 for _, body in commits if not _has_trailer(body))
    bypass = _ratio(without, total)
    print(
        f"bypass_ratio={bypass * 100:.1f}% "
        f"commits_without_trailer={without} total={total}"
    )

    runs = _run_files(Path(args.workspace))
    with_skills = sum(1 for path in runs if _run_has_skills(path))
    skill_ratio = _ratio(with_skills, len(runs))
    print(
        f"skill_event_ratio={skill_ratio * 100:.1f}% "
        f"runs_with_skills={with_skills} total_runs={len(runs)}"
    )
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="skip-audit.py",
        description="Read-only audit of Aic-Run-Id commit trailers.",
    )
    parser.add_argument(
        "--from",
        dest="from_ref",
        default="HEAD",
        metavar="REF",
        help="git log starting ref (default: HEAD).",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        metavar="N",
        help="Only inspect the newest N commits.",
    )
    parser.add_argument(
        "--repo",
        default=".",
        help="Git repository path (default: current directory).",
    )
    parser.add_argument(
        "--workspace",
        default=str(Path(__file__).resolve().parents[2]),
        help="Workspace root containing runs/ (default: ai-workspace).",
    )
    args = parser.parse_args(argv)
    if args.limit is not None and args.limit < 0:
        parser.error("--limit must be non-negative")
    return _audit(args)


if __name__ == "__main__":
    sys.exit(main())
