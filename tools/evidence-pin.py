#!/usr/bin/env python3
"""P119 W3：证据固定命令（`aic evidence-pin`）。

子命令：
  show <sha> <path> [--repo <path>] [--lines N]
      运行 git show <sha>:<path>，输出 sha256 + 前 N 行摘要（报告直接引 sha256）。
  checkout <sha> [--repo <path>] [--dir <dir>]
      运行 git worktree add <dir> --detach <sha>，回显路径与 HEAD；
      省略 --dir 时在系统临时目录下新建唯一路径。
  cleanup <dir> [--repo <path>] [--force]
      运行 git worktree remove <dir>；脏树需显式 --force 并回显将删内容。

涉及仓库的命令都要 --repo <path>（默认 cwd 所属仓库）：workspace 下多仓库 / 多
worktree，git show / git worktree add 必须落在正确仓库。
"""

from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path


def _git(repo, *args, text=True):
    """在指定目录运行 git，返回 CompletedProcess。"""
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=text,
    )


def _require_repo(repo):
    """校验 repo 是 git 仓库并返回解析后的路径；否则抛 ValueError。"""
    target = Path(repo).expanduser().resolve()
    if not target.exists():
        raise ValueError(f"repo path does not exist: {target}")
    result = _git(target, "rev-parse", "--git-common-dir")
    if result.returncode != 0:
        raise ValueError(
            f"not a git repository: {target} "
            f"({result.stderr.strip() or 'git failed'})"
        )
    return target


def cmd_show(args):
    repo = _require_repo(args.repo)
    spec = f"{args.sha}:{args.path}"
    result = _git(repo, "show", spec, text=False)
    if result.returncode != 0:
        stderr = result.stderr.decode("utf-8", errors="replace").strip()
        raise ValueError(f"git show {spec} failed: {stderr or 'git failed'}")
    data = result.stdout
    digest = hashlib.sha256(data).hexdigest()
    text = data.decode("utf-8", errors="replace")
    lines = text.splitlines()
    head = lines[: args.lines] if args.lines > 0 else []
    print(f"sha: {args.sha}")
    print(f"path: {args.path}")
    print(f"sha256: {digest}")
    print(f"bytes: {len(data)}")
    print(f"lines: {len(lines)}")
    print(f"--- first {len(head)} line(s) ---")
    for line in head:
        print(line)
    return 0


def cmd_checkout(args):
    repo = _require_repo(args.repo)
    if args.dir:
        target_dir = Path(args.dir).expanduser().resolve()
        if target_dir.exists():
            raise ValueError(f"target dir already exists: {target_dir}")
    else:
        tmp = tempfile.mkdtemp(prefix=f"evidence-pin-{args.sha[:12]}-")
        target_dir = Path(tmp)
        target_dir.rmdir()
    result = _git(repo, "worktree", "add", "--detach", str(target_dir), args.sha)
    if result.returncode != 0:
        raise ValueError(
            f"git worktree add failed: {result.stderr.strip() or 'git failed'}"
        )
    head = _git(target_dir, "rev-parse", "HEAD")
    if head.returncode != 0:
        raise ValueError(
            f"cannot resolve HEAD in worktree: {head.stderr.strip() or 'git failed'}"
        )
    print(f"✓ worktree: {target_dir}")
    print(f"HEAD: {head.stdout.strip()}")
    return 0


def _derive_repo_from_worktree(worktree):
    """从 worktree 目录反推主仓库根（common dir 的上级目录）。"""
    result = _git(worktree, "rev-parse", "--git-common-dir")
    if result.returncode != 0:
        raise ValueError(
            f"cannot derive repo from worktree {worktree}: "
            f"{result.stderr.strip() or 'git failed'}"
        )
    common = Path(result.stdout.strip())
    if not common.is_absolute():
        common = (worktree / common).resolve()
    return common.parent


def cmd_cleanup(args):
    target_dir = Path(args.dir).expanduser().resolve()
    if not target_dir.exists():
        raise ValueError(f"worktree dir does not exist: {target_dir}")
    repo = (
        _require_repo(args.repo)
        if args.repo
        else _derive_repo_from_worktree(target_dir)
    )
    status = _git(target_dir, "status", "--porcelain")
    dirty_text = status.stdout.strip()
    dirty = status.returncode != 0 or bool(dirty_text)
    if dirty and not args.force:
        detail = dirty_text or status.stderr.strip() or "(git status failed)"
        raise ValueError(
            "worktree is dirty; pass --force to remove. "
            f"Contents that would be removed:\n{detail}"
        )
    if dirty:
        print("dirty worktree contents to be removed:")
        print(dirty_text)
    cmd = ["worktree", "remove"]
    if args.force:
        cmd.append("--force")
    cmd.append(str(target_dir))
    result = _git(repo, *cmd)
    if result.returncode != 0:
        raise ValueError(
            f"git worktree remove failed: {result.stderr.strip() or 'git failed'}"
        )
    print(f"✓ removed {target_dir}")
    return 0


def _add_repo(sub, default=".", help_text=None):
    sub.add_argument(
        "--repo", default=default,
        help=help_text or "git 仓库路径（默认 cwd 所属仓库）",
    )


def build_parser():
    parser = argparse.ArgumentParser(
        prog="aic evidence-pin",
        description="证据固定：show / checkout / cleanup（P119 W3）",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    show = sub.add_parser(
        "show",
        help="输出 git show <sha>:<path> 的 sha256 与前 N 行摘要",
    )
    show.add_argument("sha", help="commit SHA")
    show.add_argument("path", help="仓库根相对路径")
    show.add_argument(
        "--lines", type=int, default=40, metavar="N",
        help="摘要行数（默认 40；0 表示不打印摘要）",
    )
    _add_repo(show)
    show.set_defaults(func=cmd_show)

    checkout = sub.add_parser(
        "checkout",
        help="git worktree add --detach <sha> 拉一份干净检出",
    )
    checkout.add_argument("sha", help="commit SHA")
    checkout.add_argument(
        "--dir", default=None,
        help="检出目录（默认系统临时目录下的唯一路径）",
    )
    _add_repo(checkout)
    checkout.set_defaults(func=cmd_checkout)

    cleanup = sub.add_parser(
        "cleanup",
        help="git worktree remove 清理检出目录（脏树需 --force）",
    )
    cleanup.add_argument("dir", help="worktree 目录")
    cleanup.add_argument(
        "--force", action="store_true", default=False,
        help="强制清理脏 worktree（会回显将删内容）",
    )
    _add_repo(
        cleanup, default=None,
        help_text="git 仓库路径（默认由 worktree 反推）",
    )
    cleanup.set_defaults(func=cmd_cleanup)

    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (OSError, ValueError) as exc:
        print(f"[aic evidence-pin] ERROR: {exc}", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    sys.exit(main())
