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

`--stats [--json]` 是**独立只读模式**：不执行任何检查、不写盘，只扫描
`<workspace>/workspaces/*/runs/*.jsonl` 中 check 追加的 `check_run` 事件，按检查名
聚合出现次数 / 触发次数 / warn / error / 最近触发时间，并派生 never_fired（registry
里有、历史里从未出现）与 unknown（历史里有、registry 已不存在）两段。

埋点：仅当 `AIC_RUN_JSONL` 与 `AIC_RUN_ID` 同时存在时，一次 check 执行结束后向该
run 日志追加 **1 条** `check_run`（payload: profile/scope/items/errors/warnings/fired/
per_check/duration_ms）。无 env 时零写入、stdout 与退出码逐字节不变；追加失败只提示
到 stderr，绝不改变退出码。嵌套运行（外层埋点期间由子进程再次调用 check）以
`AIC_CHECK_INSTRUMENTED=1` 标记识别，直接执行不重复埋点。

Exit code: 0 = pass, 1 = failures, 2 = 参数错误（argparse）。
"""

import json
import os
import sys
import time
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _TOOLS_DIR.parent
_WORKSPACE_ROOT = _REPO_ROOT.parent

# 使 tools/ 与仓库根均可导入（不依赖 CWD）。
# 从其他目录运行 check.py 时 `import cli`（仓库根包）会失败；
# CI workflow 从仓库根运行，但这里只插入了 tools/，故需显式加入根。
sys.path.insert(0, str(_REPO_ROOT))
sys.path.insert(0, str(_TOOLS_DIR))

from checks import run_all, collect_findings
from checks.baseline import load_baseline, save_baseline

# 默认基线文件（相对仓库根）；--write-baseline / --baseline 未给路径时使用
_DEFAULT_BASELINE = _REPO_ROOT / "config" / "check-baseline.yaml"

# `tools/run-log.py` 文件名含连字符，无法常规 import；按路径加载一次后复用。
_RUN_LOG_TOOL = None


def _run_log_tool():
    """加载 tools/run-log.py 模块（check_run 追加与聚合的唯一实现处）。"""
    global _RUN_LOG_TOOL
    if _RUN_LOG_TOOL is None:
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "aic_tools_run_log", _TOOLS_DIR / "run-log.py"
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _RUN_LOG_TOOL = module
    return _RUN_LOG_TOOL


# 嵌套防护标记：外层 check 埋点期间在 env 里置 1，嵌套 check（子进程里的测试
# 调用）继承后不再埋点，避免同一 run 出现"幻影" check_run（T11）。
INSTRUMENTED_ENV = "AIC_CHECK_INSTRUMENTED"


def check_run_target():
    """埋点开关：`AIC_RUN_JSONL` 与 `AIC_RUN_ID` 都在时返回 (path, run_id)，否则 None。"""
    path = os.environ.get("AIC_RUN_JSONL")
    run_id = os.environ.get("AIC_RUN_ID")
    if not path or not run_id:
        return None
    return Path(path), run_id


def _entries_safely():
    """从检查注册表派生条目；解析失败返回 None（只读统计不应因此失败）。"""
    import checks

    try:
        workflows, commands = checks.discover()
        return checks._entries(workflows, commands)
    except Exception:  # noqa: BLE001 - registry 异常不应让 --stats 崩掉
        return None


def registry_names():
    """SSOT 中的检查名（数量由 `_entries` 决定，不硬编码）。"""
    entries = _entries_safely()
    if entries is None:
        return []
    return sorted({name for name, _legs in entries})


def scheduled_items(profile="full", scope="all"):
    """按注册表推导本次应执行的条目数（与 run_all 打印的 items 同源）。"""
    entries = _entries_safely()
    if entries is None:
        return 0
    if profile == "change":
        from checks import CHANGE_CHECK_NAMES

        entries = [(n, legs) for n, legs in entries if n in CHANGE_CHECK_NAMES]
    lanes = ("repo", "environment") if scope == "all" else (scope,)
    return sum(1 for _name, legs in entries for lane in lanes if lane in legs)


def run_log_files(workspace_root=None):
    """`<workspace>/workspaces/<project>/runs/*.jsonl`（及 workspace 级 `runs/`）。"""
    root = Path(workspace_root) if workspace_root is not None else _WORKSPACE_ROOT
    base = root / "workspaces"
    if not base.is_dir():
        return []
    files = []
    for path in base.rglob("runs/*.jsonl"):
        if not path.is_file():
            continue
        rel = path.relative_to(base).parts
        if (rel[0] == "runs" and len(rel) == 2) or (
            len(rel) == 3 and rel[1] == "runs"
        ):
            files.append(path)
    return sorted(files)


def collect_stats(workspace_root=None, top=5):
    """聚合 check_run 历史 → 可渲染的纯数据 dict（只读，不写盘）。"""
    files = run_log_files(workspace_root)
    per_check, meta = _run_log_tool().aggregate_check_runs(files)
    registry = registry_names()
    seen = set(per_check)
    root = Path(workspace_root) if workspace_root is not None else _WORKSPACE_ROOT
    noisy = [
        name
        for name, row in per_check.items()
        if row["warnings"] + row["errors"] > 0
    ]
    noisy.sort(key=lambda n: (-(per_check[n]["warnings"] + per_check[n]["errors"]), n))
    return {
        "version": 1,
        "root": str(root),
        "files": meta["files"],
        "events": meta["events"],
        "runs": meta["runs"],
        "bad_lines": meta["bad_lines"],
        "empty": meta["events"] == 0,
        "checks": per_check,
        "never_fired": [name for name in registry if name not in seen],
        "unknown": sorted(seen - set(registry)),
        "noisiest": noisy[: max(0, top)],
    }


def render_json(stats):
    return json.dumps(stats, ensure_ascii=False, indent=2, sort_keys=True)


def render_human(stats):
    """人类可读表格：检查名 / runs / fired / warn / error / 最近触发。"""
    lines = [
        "check_run stats — %s" % stats["root"],
        "files=%d events=%d runs=%d bad_lines=%d"
        % (stats["files"], stats["events"], stats["runs"], stats["bad_lines"]),
    ]
    if stats["empty"]:
        lines.append("")
        lines.append("尚无历史：run 日志中没有任何 check_run 事件。")
        lines.append(
            "带 launcher 跑一次 check 即开始积累（需要 AIC_RUN_JSONL 与 AIC_RUN_ID）。"
        )
    else:
        lines.append("")
        lines.append(
            "%-32s%6s%7s%7s%7s  %s"
            % ("check", "runs", "fired", "warn", "error", "last_fired_at")
        )
        for name in sorted(
            stats["checks"], key=lambda n: (-stats["checks"][n]["fired"], n)
        ):
            row = stats["checks"][name]
            lines.append(
                "%-32s%6d%7d%7d%7d  %s"
                % (
                    name,
                    row["runs_seen"],
                    row["fired"],
                    row["warnings"],
                    row["errors"],
                    row["last_fired_at"] or "-",
                )
            )
        if stats["noisiest"]:
            lines.append("")
            lines.append("最吵的检查 top %d:" % len(stats["noisiest"]))
            for rank, name in enumerate(stats["noisiest"], 1):
                row = stats["checks"][name]
                lines.append(
                    "  %d. %s warn=%d error=%d"
                    % (rank, name, row["warnings"], row["errors"])
                )
    lines.append("")
    lines.append(
        "never_fired (%d)：registry 中有、历史中从未出现的检查"
        % len(stats["never_fired"])
    )
    lines.extend("  " + name for name in stats["never_fired"])
    lines.append(
        "unknown (%d)：历史中出现、registry 已不存在的检查名"
        % len(stats["unknown"])
    )
    lines.extend("  " + name for name in stats["unknown"])
    return "\n".join(lines)


class _CheckRunRecorder:
    """包装 `checks.make_finding`，按 rule 观察 warn/error 次数（不改变行为）。

    所有 finding 都经过该函数，因此无需改动 `tools/checks/**` 即可拿到 per_check。
    """

    def __init__(self, checks_module):
        self._module = checks_module
        self._original = None
        self.per_check = {}

    def __enter__(self):
        self._original = self._module.make_finding

        def recording(rule, level="warning", message=None, *args, **kwargs):
            if "level" in kwargs:
                level = kwargs["level"]
            bucket = self.per_check.setdefault(str(rule), {"warn": 0, "error": 0})
            bucket["error" if level == "error" else "warn"] += 1
            return self._original(rule, level, message, *args, **kwargs)

        self._module.make_finding = recording
        return self

    def __exit__(self, *_exc):
        self._module.make_finding = self._original
        return False


def _instrumented_run_all(**kwargs):
    """执行 run_all，并在 env 允许时追加恰好 1 条 check_run 事件。

    埋点失败（路径不可写 / 序列化失败）只在 stderr 提示，退出码与 stdout 不变。
    """
    target = check_run_target()
    # 嵌套防护：外层 check 已在埋点中时，子进程里的 check 调用不属于本 run 的
    # 真实执行，直接运行不重复埋点（T11：避免幻影 check_run）。
    if target is None or os.environ.get(INSTRUMENTED_ENV) == "1":
        return run_all(**kwargs)

    import checks as checks_module

    marker_before = os.environ.get(INSTRUMENTED_ENV)
    os.environ[INSTRUMENTED_ENV] = "1"
    started = time.monotonic()
    try:
        recorder = _CheckRunRecorder(checks_module)
        with recorder:
            code = run_all(**kwargs)
    finally:
        if marker_before is None:
            os.environ.pop(INSTRUMENTED_ENV, None)
        else:
            os.environ[INSTRUMENTED_ENV] = marker_before

    duration_ms = int((time.monotonic() - started) * 1000)
    try:
        payload = {
            "profile": kwargs.get("profile"),
            "scope": kwargs.get("scope"),
            "items": scheduled_items(
                kwargs.get("profile", "full"), kwargs.get("scope", "all")
            ),
            "errors": sum(b["error"] for b in recorder.per_check.values()),
            "warnings": sum(b["warn"] for b in recorder.per_check.values()),
            "fired": sum(
                1 for b in recorder.per_check.values() if b["warn"] + b["error"] > 0
            ),
            "per_check": recorder.per_check,
            "duration_ms": duration_ms,
        }
        _run_log_tool().append_check_run(target[0], target[1], payload)
    except Exception as exc:  # noqa: BLE001 - 埋点失败不影响 check 结论
        print("[aic check] check_run 未记录: %s" % exc, file=sys.stderr)
    return code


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
    parser.add_argument(
        "--stats",
        action="store_true",
        help="read-only: aggregate check_run events from run logs "
             "(runs nothing, writes nothing)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="with --stats: emit JSON instead of a table",
    )
    parser.add_argument(
        "--top",
        type=int, default=5, metavar="N",
        help="with --stats: how many noisiest checks to list (default 5)",
    )
    args = parser.parse_args(argv)

    if args.stats:
        # 独立只读模式：不执行检查、不写盘，永远 exit 0（含空历史与坏行）。
        stats = collect_stats(top=args.top)
        print(render_json(stats) if args.json else render_human(stats))
        return 0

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
        return _instrumented_run_all(scope=scope, profile=args.profile)
    return _instrumented_run_all(
        scope=scope, profile=args.profile,
        baseline=baseline, baseline_path=baseline_path,
        ratchet_files=changed, git_ref=git_ref,
    )


if __name__ == "__main__":
    sys.exit(main())
