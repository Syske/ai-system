"""Compile, import, command, prompt-build, and repo-lint checks."""

import ast
import json
import os
import re
import subprocess
import sys

from .base import ROOT


def py_files():
    files = []

    for base in (ROOT / "cli", ROOT / "tools"):
        for p in base.rglob("*.py"):
            files.append(p)

    return sorted(set(files))


def check_compile(c):
    for p in py_files():
        try:
            source = p.read_text(encoding="utf-8")
            compile(source, str(p), "exec")
        except Exception as exc:
            c.error(
                f"compile failed: {p.relative_to(ROOT)}: {exc}"
            )


def _run_gate_tool(cmd, c, label, timeout=120):
    """运行外部门禁工具，返回合并输出；**超时/不可执行 → 报错而非崩溃**（R4）。

    原实现直接 `subprocess.run(..., timeout=120)`，一旦超时抛
    `subprocess.TimeoutExpired` 会让整个 check.py 崩掉（门禁最不该崩的地方）。
    """

    try:

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout
        )

    except subprocess.TimeoutExpired:

        c.error(f"{label} 超时（>{timeout}s）—— 门禁未完成，请检查该工具")
        return None, None

    except OSError as exc:

        c.error(f"{label} 无法执行: {exc}")
        return None, None

    return result.stdout + result.stderr, result.returncode


def _own_returns(fn):
    """`fn` **自身**的 return 节点（不含嵌套函数 / lambda）。

    R4 修复：原实现用 `ast.walk(fn)`，嵌套函数的 return 会被计入外层函数，
    使"元组返回元数"检查产生误报。
    """

    stack = list(getattr(fn, "body", []))

    while stack:

        node = stack.pop()

        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            continue

        if isinstance(node, ast.Return):
            yield node

        stack.extend(ast.iter_child_nodes(node))


def check_tuple_return_arity(c):
    """静态检查：同一函数的所有 tuple-return 元数必须一致。

    防止多返回值签名变更时只改部分 return 导致 UnpackingError
    （曾发生：wizard skill 目录 return 4 元组、意图链路径 5 元组，
    启动即 'ValueError: not enough values to unpack'）。
    """

    import ast

    def tuple_arity(node):
        if not isinstance(node, ast.Tuple):
            return None
        return len(node.elts)

    for p in py_files():

        try:

            tree = ast.parse(
                p.read_text(encoding="utf-8")
            )

        except SyntaxError:
            # check_compile 已单独报
            continue

        for fn in ast.walk(tree):

            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue

            arities = []

            # R4：只看**函数自身**的 return —— 原 `ast.walk(fn)` 会把嵌套函数/lambda
            # 的 return 计入，制造"元组返回元数不一致"的误报。
            for n in _own_returns(fn):

                if not n.value:
                    continue

                arity = tuple_arity(n.value)

                if arity is not None:
                    arities.append(arity)

            if len(set(arities)) > 1:

                c.error(
                    f"{p.relative_to(ROOT)}::{fn.name}: inconsistent tuple "
                    f"return arity {sorted(set(arities))} "
                    f"(expected a single arity)"
                )


def check_imports(c):
    try:
        import cli.main  # noqa: F401
        import cli.services.wizard  # noqa: F401
        import cli.services.prompt_builder  # noqa: F401
        import cli.utils.menu  # noqa: F401
    except Exception as exc:
        c.error(f"import smoke failed: {exc!r}")


def check_commands(c):

    names = []

    for p in sorted((ROOT / "cli" / "commands").glob("*.md")):

        if not p.name.startswith("aic-"):
            c.error(
                f"command file not using aic- prefix: {p.name}"
            )

        stem = p.stem

        if stem.startswith("aic-"):
            stem = stem[len("aic-"):]

        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", stem):
            c.error(f"command name not kebab-case: {p.name}")

        names.append(stem)

        text = p.read_text(encoding="utf-8")

        if "/opsx-" in text:
            c.error(
                f"{p.name} still references /opsx- "
                "(naming migration incomplete)"
            )

    if len(names) != len(set(names)):
        c.error("duplicate command display names")

    for p in (ROOT / "cli").rglob("*.py"):

        if "opsx" in p.read_text(encoding="utf-8"):
            c.error(
                f"{p.relative_to(ROOT)} still contains 'opsx'"
            )


def check_build(c, workflows, commands):
    try:
        from cli.services.prompt_builder import PromptBuilder
    except Exception as exc:
        c.error(f"cannot import PromptBuilder: {exc!r}")
        return

    builder = PromptBuilder()

    for name in sorted(workflows):

        try:
            builder.build(name, {})
        except Exception as exc:
            c.error(f"workflow '{name}' fails to build: {exc!r}")

    for name in commands:

        try:
            builder.build(name, {})
        except Exception as exc:
            c.error(f"command '{name}' fails to build: {exc!r}")


# repo-lint 默认输出的汇总行（P100：可选尾缀 `(baseline N, new M)`）。
# 模块级常量：真实输出契约由 cli/tests/test_repo_lint_baseline.py 直接断言。
_REPO_LINT_RE = re.compile(
    r"Skills:\s*(\d+).*BLOCKERS:\s*(\d+)\s*\|\s*ERRORS:\s*(\d+)"
    r".*?WARNINGS:\s*\d+(?:\s*\(baseline\s*(\d+),\s*new\s*(\d+)\))?"
)


def check_repo_lint(c):
    audit = ROOT / "tools" / "repo-lint.py"

    if not audit.exists():
        c.warn("tools/repo-lint.py not found, skipped")
        return

    out, _rc = _run_gate_tool([sys.executable, str(audit), "--repo-root", str(ROOT)], c, "repo-metrics")

    if out is None:
        return

    m = _REPO_LINT_RE.search(out)

    if not m:
        c.error(
            "repo-lint: unrecognized output (tool may be broken)"
        )
        return

    skills = int(m.group(1))
    blockers = int(m.group(2))
    errors = int(m.group(3))
    new_warnings = int(m.group(5)) if m.group(5) is not None else 0

    if skills == 0:
        c.error(
            "repo-lint: detected 0 skills (check root resolution)"
        )

    if blockers or errors:
        c.error(
            f"repo-lint: {blockers} blocker(s), "
            f"{errors} error(s)"
        )

    # P100：存量告警基线之外的新增告警是**可行动信号**（存量已冻结，见
    # config/lint-baseline.yaml）。与提交期 Rule 2 阻断同级：新增即 error。
    if new_warnings:
        c.error(
            f"repo-lint: {new_warnings} new warning(s) above the frozen baseline "
            f"—— 修复它们，或显式运行 'repo-lint --update-baseline' 并在提交信息说明"
        )


def check_path_audit(c, scope="all"):
    """Path dependency audit.

    `scope`（P112）：`all` 保持既有行为；`repo` 只判仓库内引用（Repository 腿）；
    `cross-root` 只判跨根引用（Environment 腿），工作区缺失时整腿 SKIP。
    """

    audit = ROOT / "tools" / "path-audit.py"

    if not audit.exists():
        c.warn("tools/path-audit.py not found, skipped")
        return

    label = "path-audit" if scope == "all" else f"path-audit[{scope}]"

    if scope == "cross-root":
        ws_root = ROOT.parent
        from .base import workspace_present

        if not workspace_present(ws_root):
            c.skip(
                label,
                "workspace absent under %s (looked for workspaces/, or "
                "projects/ + repositories/)" % ws_root,
            )
            return

    cmd = [sys.executable, str(audit)]
    if scope != "all":
        cmd += ["--scope", scope]

    out, rc = _run_gate_tool(cmd, c, label)

    if out is None:
        return

    m = re.search(r"BROKEN \((\d+)\):", out)

    broken = int(m.group(1)) if m else 1

    if rc != 0 or broken:
        c.error(
            f"path-audit: {broken} broken path reference(s)"
        )


def check_tools_readme(c):
    """Every tools/*.py must be registered in tools/README.md."""

    readme = ROOT / "tools" / "README.md"

    if not readme.exists():
        c.warn("tools/README.md not found, skipped")
        return

    text = readme.read_text(encoding="utf-8")

    listed = set(
        re.findall(r"`([a-z0-9_-]+\.py)`", text)
    )

    actual = {
        p.name
        for p in (ROOT / "tools").glob("*.py")
        if p.name not in ("__init__.py",)
    }

    for name in sorted(actual - listed):
        c.error(
            f"tools/{name} not registered in tools/README.md"
        )


def check_proposal_audit(c):
    """Proposal-policy gate via tools/proposal-audit.py.

    Errors break the build (invalid Status, missing Implementation Record).
    Leftover proposals / open items are reported as warnings for the
    maintenance report.
    """

    script = ROOT / "tools" / "proposal-audit.py"

    if not script.exists():
        c.warn("tools/proposal-audit.py not found, skipped")
        return

    try:

        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "proposal_audit_check",
            script
        )

        mod = importlib.util.module_from_spec(spec)

        spec.loader.exec_module(mod)

    except Exception as exc:

        c.error(f"cannot load proposal-audit: {exc!r}")

        return

    try:

        result = mod.audit()

    except Exception as exc:

        c.error(f"proposal-audit failed: {exc!r}")

        return

    for e in result.get("errors", []):
        c.error(f"proposal: {e}")

    for w in result.get("warnings", []):
        c.warn(f"proposal: {w}")

    leftover = [
        p["file"]
        for p in result.get("proposals", [])
        if p["status"].lower() not in mod.CLOSED_STATUSES
    ]

    open_items = result.get("open_items", [])

    if leftover:
        c.warn(
            f"proposal: open proposals — {', '.join(leftover)}"
        )

    if open_items:
        c.warn(
            f"proposal: {len(open_items)} open action item(s) in reports/"
        )


def check_workflow_command_audit(c, root=None):
    """Dangling command refs and structural health of workflows/commands.

    `root` 可注入（D-REPRO 回归需要指向坏 fixture）；默认真实仓根。
    """

    root = root or ROOT

    audit = root / "tools" / "workflow-command-audit.py"

    if not audit.exists():
        c.warn("tools/workflow-command-audit.py not found, skipped")
        return

    out, _rc = _run_gate_tool(
        [sys.executable, str(audit), "--repo-root", str(root), "--json"],
        c,
        "workflow-command-audit"
    )

    if out is None:
        return

    try:
        data = json.loads(out)
    except Exception:
        c.error("workflow-command-audit: unrecognized output (tool may be broken)")
        return

    for b in data.get("blockers", []):
        c.error(f"wfc-audit: {b}")

    # 工具把「命令 >100 行」写入 `errors`（workflow-command-audit.py::audit_command）。
    # 此前只消费 blockers/warnings，导致该 ERROR 级门禁**上报但无人读**（2026-10-19 H2）。
    for e in data.get("errors", []):
        c.error(f"wfc-audit: {e}")

    for w in data.get("warnings", []):
        c.warn(f"wfc-audit: {w}")


# P112：显式声明依赖外部运行时资源（JDK/JDT 工具链、extensions/、工作区、
# Gate 运行链）的测试模块。默认：新模块进 Repository；只有确证依赖外部资源的
# 才登记到本清单。清单必须与磁盘实际模块对齐（陈旧/拼错即 ERROR）。
ENV_DEPENDENT_TEST_MODULES = frozenset({
    "test_capability_matrix",
    "test_d2_6_integration",
    "test_gate_runner",
    "test_gate_runner_cli",
    "test_gate_runner_faults",
    "test_machine_calls",
    "test_n5_single_result",
    "test_prompt_contract",
    "test_skip_semantics",
    "test_source_scope",
})


def _test_module_plan(tests_dir):
    """返回 (仓库腿模块, 运行时腿模块, 未分类, 陈旧声明)。

    仓库腿 = 磁盘上的全部测试模块 − 运行时清单 → **新模块默认进 A**，
    结构上不存在"被静默排除"的模块；未分类恒为空集，但保留该出口以便
    将来引入第三种归属时失败而非静默。
    """

    discovered = sorted(p.stem for p in tests_dir.glob("test_*.py"))
    runtime = [m for m in discovered if m in ENV_DEPENDENT_TEST_MODULES]
    repo = [m for m in discovered if m not in ENV_DEPENDENT_TEST_MODULES]
    unclassified = [
        m for m in discovered if m not in set(repo) | set(runtime)
    ]
    stale = sorted(ENV_DEPENDENT_TEST_MODULES - set(discovered))
    return repo, runtime, unclassified, stale


def _nested_test_env():
    """跑 cli/tests 子进程用的环境：剥离埋点变量（T11）。

    嵌套执行的 `cli/tests` 是独立会话，其中的 `check.main()` 调用不属于外层
    run；若继承 `AIC_RUN_JSONL`/`AIC_RUN_ID`，外层埋点会把它误记成"又一次
    真实 check"（幻影 check_run：per_check={}、duration≈0），污染命中率。
    剥离后嵌套测试零写入，`--stats` 只统计真实运行；测试自身仍可在干净的
    环境下验证埋点行为（嵌套标记一并剥离）。
    """

    env = dict(os.environ)
    # AIC_CHECK_INSTRUMENTED 也要清：嵌套测试自身会验证"有 env 时恰好 1 条"，
    # 继承外层的嵌套标记会让这些验证被跳过（测试环境必须是干净起点）。
    for key in ("AIC_RUN_JSONL", "AIC_RUN_ID", "AIC_CHECK_INSTRUMENTED"):
        env.pop(key, None)
    return env


def check_cli_tests(c, selection="all"):
    """CLI service unit tests (C1 test base) must pass.

    `selection`（P112）：`all` 保持既有行为（单次 discover）；`repo`/`runtime`
    只跑对应腿的模块，使缺失工具链的机器上运行时腿可被单独判定。
    """

    tests_dir = ROOT / "cli" / "tests"
    if not tests_dir.exists():
        # R4：测试目录缺失是**严重**状况（测试门禁无从执行）→ ERROR（原为 warn 静默跳过）
        c.error("cli/tests not found —— 测试门禁无法执行")
        return

    if selection == "all":
        cmd = [sys.executable, "-m", "unittest", "discover", "-s", str(tests_dir)]
    else:
        repo_mods, runtime_mods, unclassified, stale = _test_module_plan(tests_dir)
        if unclassified:
            c.error(
                "cli tests: unclassified test modules (neither repo nor runtime): "
                + ", ".join(unclassified)
            )
        if stale:
            c.error(
                "cli tests: runtime module list names modules that do not exist: "
                + ", ".join(stale)
            )
        targets = repo_mods if selection == "repo" else runtime_mods
        if not targets:
            return
        if selection == "runtime":
            # 运行时测试环境 = extensions/ + 至少一个工作区根（projects/ 或
            # workspaces/）。缺失即整腿 SKIP，避免在干净克隆上产生"环境缺失假红"。
            ws_root = ROOT.parent
            missing = []
            if not (ws_root / "extensions").exists():
                missing.append("extensions/")
            if not ((ws_root / "projects").exists()
                    or (ws_root / "workspaces").exists()):
                missing.append("projects/ or workspaces/")
            if missing:
                c.skip(
                    f"cli_tests[{selection}]",
                    "runtime test environment absent under %s (missing %s)"
                    % (ws_root, ", ".join(missing)),
                )
                return
        print(
            f"[INFO] cli tests[{selection}]: modules={len(targets)} "
            f"(repo={len(repo_mods)}, runtime={len(runtime_mods)})"
        )
        cmd = [sys.executable, "-m", "unittest"] + [
            f"cli.tests.{m}" for m in targets
        ]

    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=180,
        cwd=str(ROOT),
        env=_nested_test_env(),
    )

    out = result.stdout + result.stderr
    if result.returncode != 0:
        c.error(f"cli tests[{selection}] failed:\n" + out[-2000:])


def check_outputs_convention(c):
    """输出产物路径规范门禁（outputs-convention §6）。

    Business-facing workflow/command docs that reference the artifact root
    MUST use the `{yyMMdd}` date format (e.g. 260818). The legacy
    `{YYYY-MM-DD}` / timestamp-prefixed (`scan-20260817...`) forms are banned
    for new outputs (drifted from code, which uniformly uses yyMMdd since
    2026-08-18).

    锚点包含两个产物根：默认根 `workspaces/_artifacts/`（2026-11-10 迁移）与
    已冻结的历史根 `outputs/`。只留旧锚点会让新文档完全脱离本门禁（静默失效）。
    """

    import re

    ROOT_PAT = r"(?:workspaces/_artifacts|outputs)"
    LEGACY = [
        (ROOT_PAT + r"/\{[Yy]{4}[^}]*\}", "{{YYYY-MM-DD}} old format"),
        (ROOT_PAT + r"/[A-Za-z-]+/\{[Yy]{2,4}-[^}]*\}", "legacy date placeholder"),
        (ROOT_PAT + r"/\{[Yy]{4}-", "{{YYYY-...}} old format"),
        (ROOT_PAT + r"/[A-Za-z-]+/\{[Yy]{2}\}", "{{YY}} placeholder missing descriptor"),
    ]

    # 扫描 business-facing 文档（workflows + 命令 + 脚手架模板）
    targets = []

    for base in ("workflows", "cli/commands"):
        d = ROOT / base
        if d.exists():
            targets.extend(sorted(d.glob("*.md")))

    targets.extend([
        ROOT / "tools" / "workflow-scaffold.py",
        ROOT / "tools" / "command-scaffold.py",
    ])

    for p in targets:

        try:

            text = p.read_text(encoding="utf-8", errors="replace")

        except OSError:
            continue

        for pattern, label in LEGACY:

            if re.search(pattern, text):

                c.error(
                    f"{p.relative_to(ROOT)}: legacy outputs date format ({label}); "
                    f"use {{yyMMdd}} per outputs-convention (§6)"
                )
