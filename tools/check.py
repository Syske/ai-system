#!/usr/bin/env python3
r"""check.py — System integrity + runnability gate (thin entrypoint).

Choose an execution profile after an ai-system modification:

    python tools/check.py --profile=change     # 日常变更反馈（默认 repo scope）
    python tools/check.py                      # 等价 --profile=full --scope=all
    python tools/check.py --profile=full --scope=repo
    python tools/check.py --profile=full --scope=environment

change 档复用现有检查注册表与 pre-commit 增量门禁，只读、不跑全量单测；
full 档保留 P112 的完整 Repository / Environment 检查。

P112：34 条检查按**依赖边界**分为两个 scope（依赖分类，不是执行阶段，也不是
质量等级；`environment` 不代表重要性更低）：

Repository（依赖仓库可携带、可复现的内容；`git clone` 副本内应 0 error）：
config_yaml / jdt_ignore / compile / imports / tuple_return_arity /
tests_collected / menu / hidden_registry / registry / runtime_attribution /
next_sections / workflow_size / frontmatter_consistency / branch_parser /
commands / outputs_convention / build / wizard_dry_run / repo_lint /
tools_readme / workflow_command_audit / proposal_audit / memory /
protected_paths / adr / phase_contract / reports_scope / desensitize，
加上 4 条混合检查的 Repository 腿与 2 条需 `git` 的检查：
- cli_tests[repo]：除显式环境依赖模块外的全部测试
- path_audit[repo]：仓库内路径引用
- bugfix_modes[repo]：配置结构 / 阶段 / 占位符（不含 provider 解析）
- issue_pointers[repo]：注册表解析、字段与计数一致性、根帧书写格式
- secret_scan：内容扫描；`git ls-files` 不可用时其"仅跟踪集"覆盖腿 SKIP
- protected_paths：`git` 不可用时删除检测腿受限（沿用既有 WARN）

Environment（依赖仓库之外的运行环境、工作区资源或机器状态）：
- cli_tests[runtime]：显式声明的环境依赖测试模块
- path_audit[cross-root]：跨根引用（依赖 `<workspace>` 下的运行时根）
- bugfix_modes[providers]：`extensions/` 中的 parser / mr.provider 解析
- issue_pointers[reachability]：`logs/`、`projects/`、`worktrees/`、提交可达性

外部依赖缺失时该腿 **SKIP(原因)**：不计 error、不计 warning、不计 PASS，
且在汇总行与每层统计中显式可见。依赖存在时照常真实执行，失败即 FAIL。

`--lane=a|b|all` 是兼容别名（曾对外发布），映射为 repo / environment / all。

Exit code: 0 = pass, 1 = failures, 2 = 参数错误（argparse）。
"""

import sys
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _TOOLS_DIR.parent

# 使 tools/ 与仓库根均可导入（不依赖 CWD）。
# 从其他目录运行 check.py 时 `import cli`（仓库根包）会失败；
# CI workflow 从仓库根运行，但这里只插入了 tools/，故需显式加入根。
sys.path.insert(0, str(_REPO_ROOT))
sys.path.insert(0, str(_TOOLS_DIR))

from checks import run_all, collect_findings
from checks.baseline import load_baseline, save_baseline

# 默认基线文件（相对仓库根）；--write-baseline / --baseline 未给路径时使用
_DEFAULT_BASELINE = _REPO_ROOT / "config" / "check-baseline.yaml"


def _resolve(path_str):
    """把用户给的基线路径解析为绝对路径：相对路径按仓库根解析。"""
    p = Path(path_str)
    return p if p.is_absolute() else (_REPO_ROOT / p)


def _git_changed_files(ref):
    """`git diff --name-only <ref>` → 仓库相对文件集合；git 失败返回 None。"""
    import subprocess

    r = subprocess.run(
        ["git", "-C", str(_REPO_ROOT), "diff", "--name-only", ref],
        capture_output=True, text=True,
    )
    if r.returncode != 0:
        return None
    return {ln.strip() for ln in r.stdout.splitlines() if ln.strip()}


def main(argv=None):
    import argparse

    parser = argparse.ArgumentParser(
        description="System integrity + runnability gate (P112 scopes).",
    )
    parser.add_argument(
        "--profile",
        choices=("change", "full"),
        default="full",
        help="change = fast read-only change feedback; full = complete integrity "
             "gate (default)",
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--scope",
        choices=("repo", "environment", "all"),
        default=None,
        help="repo = repository-only checks; environment = runtime checks; "
             "all = both (default)",
    )
    group.add_argument(
        "--lane",
        choices=("a", "b", "all"),
        default=None,
        help="compatibility alias for --scope (a=repo, b=environment)",
    )
    parser.add_argument(
        "--write-baseline",
        nargs="?", const=str(_DEFAULT_BASELINE), default=None, metavar="PATH",
        help="snapshot current findings as a baseline file (default "
             "config/check-baseline.yaml) and exit 0",
    )
    parser.add_argument(
        "--baseline",
        nargs="?", const=str(_DEFAULT_BASELINE), default=None, metavar="PATH",
        help="ratchet mode: only findings NOT in this baseline fail "
             "(default config/check-baseline.yaml)",
    )
    parser.add_argument(
        "--new-from",
        default=None, metavar="GIT_REF",
        help="ratchet mode: only findings on files changed since GIT_REF count",
    )
    args = parser.parse_args(argv)

    scope = args.scope or {"a": "repo", "b": "environment"}.get(
        args.lane, "repo" if args.profile == "change" else "all"
    )
    if args.profile == "change" and scope != "repo":
        parser.error("--profile=change only supports --scope=repo")

    if args.write_baseline:
        bpath = _resolve(args.write_baseline)
        findings = collect_findings(scope=scope, profile=args.profile)
        n = save_baseline(bpath, findings, roots=(_REPO_ROOT, _REPO_ROOT.parent))
        print(f"baseline written: {n} finding(s) -> {bpath}")
        return 0

    baseline = None
    baseline_path = None
    changed = None
    git_ref = None
    if args.baseline:
        bpath = _resolve(args.baseline)
        baseline = load_baseline(bpath)["fingerprints"]
        baseline_path = args.baseline
    if args.new_from:
        git_ref = args.new_from
        changed = _git_changed_files(args.new_from)
        if changed is None:
            print(f"[ERROR] cannot resolve --new-from {args.new_from!r} "
                  f"(git diff failed)")
            return 2

    if baseline is None and changed is None:
        # 默认（非棘轮）路径：调用签名与历史完全一致
        return run_all(scope=scope, profile=args.profile)
    return run_all(
        scope=scope, profile=args.profile,
        baseline=baseline, baseline_path=baseline_path,
        ratchet_files=changed, git_ref=git_ref,
    )


if __name__ == "__main__":
    sys.exit(main())
