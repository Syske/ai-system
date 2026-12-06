"""Integrity check submodules aggregated into a single runnable gate."""

from .base import Checker, ROOT
from .adr import check_adr
from .bugfix_modes import check_bugfix_modes, check_bugfix_modes_providers
from .desensitize import check_desensitize
from .issue_pointers import (
    check_issue_pointers,
    check_issue_pointers_reachability,
    check_issue_pointers_repo,
)
from .phase_contract import check_phase_contract
from .reports_scope import check_reports_scope
from .secret_scan import check_secret_scan
from .misc import (
    check_build,
    check_commands,
    check_compile,
    check_imports,
    check_outputs_convention,
    check_path_audit,
    check_cli_tests,
    check_proposal_audit,
    check_repo_lint,
    check_tools_readme,
    check_tuple_return_arity,
    check_workflow_command_audit,
)
from .menu import check_hidden_registry, check_menu, check_wizard_dry_run
from .config_yaml import check_config_yaml
from .jdt_ignore import check_jdt_ignore
from .memory import check_memory
from .protected_paths import check_protected_paths
from .runtime_attribution import check_runtime_attribution
from .skill_artifacts import check_skill_artifacts
from .tests_collected import check_tests_collected
from .workflow import (
    check_branch_parser,
    check_frontmatter_consistency,
    check_next_sections,
    check_registry,
    check_workflow_size,
    discover,
)

# P112：执行范围（scope）语义——是**依赖分类**，不是阶段或质量等级。
#   repo        检查结果依赖仓库可携带、可复现的内容，以及明确声明的基础工具条件
#   environment 检查结果依赖仓库之外的运行环境、工作区资源或机器状态
#   all         两类都执行（默认）
SCOPES = ("repo", "environment", "all")
# 兼容别名：`--lane=a|b|all` 曾对外发布，保留映射，不破坏既有调用。
LEGACY_LANE_ALIASES = {"a": "repo", "b": "environment", "all": "all"}


def _entries(workflows, commands):
    """34 条检查的 scope 归属表（P112：Repository / Environment）。

    每条 = ``(名称, {scope: 执行函数})``。单腿条目只登记 ``"repo"``；混合检查按
    **子职责**拆成 repo/environment 两腿（cli_tests / path_audit / bugfix_modes /
    issue_pointers），不把整个模块推给 environment 层。

    归类依据（2026-10-30 实测）：`git archive` / `git clone` 副本中逐条执行，
    28 条 0 error / 0 warn；error 仅来自 path_audit 的跨根引用与 issue_pointers
    的可达性解析，warn 仅来自 protected_paths（无 .git）、bugfix_modes（无
    extensions/）与 proposal_audit（内容态，非环境）。
    """

    return [
        ("config_yaml", {"repo": lambda c: check_config_yaml(c)}),
        ("jdt_ignore", {"repo": lambda c: check_jdt_ignore(c)}),
        ("compile", {"repo": lambda c: check_compile(c)}),
        ("imports", {"repo": lambda c: check_imports(c)}),
        ("tuple_return_arity", {"repo": lambda c: check_tuple_return_arity(c)}),
        (
            "cli_tests",
            {
                "repo": lambda c: check_cli_tests(c, selection="repo"),
                "environment": lambda c: check_cli_tests(c, selection="runtime"),
            },
        ),
        ("tests_collected", {"repo": lambda c: check_tests_collected(c)}),
        ("menu", {"repo": lambda c: check_menu(c, workflows, commands)}),
        ("hidden_registry", {"repo": lambda c: check_hidden_registry(c)}),
        ("registry", {"repo": lambda c: check_registry(c)}),
        ("runtime_attribution", {"repo": lambda c: check_runtime_attribution(c)}),
        ("skill_artifacts", {"repo": lambda c: check_skill_artifacts(c)}),
        ("next_sections", {"repo": lambda c: check_next_sections(c, workflows)}),
        ("workflow_size", {"repo": lambda c: check_workflow_size(c)}),
        ("frontmatter_consistency", {"repo": lambda c: check_frontmatter_consistency(c)}),
        ("branch_parser", {"repo": lambda c: check_branch_parser(c)}),
        ("commands", {"repo": lambda c: check_commands(c)}),
        ("outputs_convention", {"repo": lambda c: check_outputs_convention(c)}),
        ("build", {"repo": lambda c: check_build(c, workflows, commands)}),
        ("wizard_dry_run", {"repo": lambda c: check_wizard_dry_run(c, workflows, commands)}),
        ("repo_lint", {"repo": lambda c: check_repo_lint(c)}),
        (
            "path_audit",
            {
                "repo": lambda c: check_path_audit(c, scope="repo"),
                "environment": lambda c: check_path_audit(c, scope="cross-root"),
            },
        ),
        ("tools_readme", {"repo": lambda c: check_tools_readme(c)}),
        ("workflow_command_audit", {"repo": lambda c: check_workflow_command_audit(c)}),
        ("proposal_audit", {"repo": lambda c: check_proposal_audit(c)}),
        ("memory", {"repo": lambda c: check_memory(c)}),
        ("protected_paths", {"repo": lambda c: check_protected_paths(c)}),
        ("adr", {"repo": lambda c: check_adr(c)}),
        (
            "bugfix_modes",
            {
                "repo": lambda c: check_bugfix_modes(c),
                "environment": lambda c: check_bugfix_modes_providers(c),
            },
        ),
        ("phase_contract", {"repo": lambda c: check_phase_contract(c)}),
        ("reports_scope", {"repo": lambda c: check_reports_scope(c)}),
        (
            "issue_pointers",
            {
                "repo": lambda c: check_issue_pointers_repo(c),
                "environment": lambda c: check_issue_pointers_reachability(c),
            },
        ),
        ("secret_scan", {"repo": lambda c: check_secret_scan(c)}),
        ("desensitize", {"repo": lambda c: check_desensitize(c)}),
    ]


def run_all(scope="all", entries=None):
    """按 scope 执行（repo / environment / all；`--lane` 为兼容别名）。

    `entries` 仅用于测试注入（默认按 `_entries()` 构建 34 条真实条目），
    生产调用不传。
    """

    scope = LEGACY_LANE_ALIASES.get(scope, scope)

    if scope not in SCOPES:
        raise ValueError(f"unknown scope: {scope!r} (expected one of {SCOPES})")

    c = Checker()

    workflows, commands = discover()

    if entries is None:
        entries = _entries(workflows, commands)

    scopes = ("repo", "environment") if scope == "all" else (scope,)

    stats = {
        ln: {"items": 0, "executed": 0, "failed": 0, "skipped": 0,
             "errors": 0, "warnings": 0}
        for ln in scopes
    }

    for _name, legs in entries:
        for ln in scopes:
            fn = legs.get(ln)
            if fn is None:
                continue
            st = stats[ln]
            st["items"] += 1
            e0, w0, s0 = len(c.errors), len(c.warnings), len(c.skips)
            fn(c)
            st["errors"] += len(c.errors) - e0
            st["warnings"] += len(c.warnings) - w0
            if len(c.skips) > s0:
                st["skipped"] += 1
            elif len(c.errors) > e0:
                st["failed"] += 1
            else:
                st["executed"] += 1

    print(
        f"discovered: {len(workflows)} workflows, "
        f"{len(commands)} commands"
    )

    for ln in scopes:
        st = stats[ln]
        print(
            f"[INFO] scope={ln}: items={st['items']} executed={st['executed']} "
            f"failed={st['failed']} skipped={st['skipped']} "
            f"error={st['errors']} warning={st['warnings']}"
        )
        # 整层未执行时必须明示，避免用户把"依赖缺失"误读成"检查通过"。
        if st["executed"] == 0 and st["skipped"] > 0:
            print(f"[INFO] scope={ln}: nothing executed (all dependencies absent)")

    for item, reason in c.skips:
        print(f"  [SKIP] {item}: {reason}")

    for w in c.warnings:
        print(f"  [WARN] {w}")

    for e in c.errors:
        print(f"  [FAIL] {e}")

    print()

    if c.errors:
        print(
            f"FAIL: {len(c.errors)} error(s), "
            f"{len(c.warnings)} warning(s), {len(c.skips)} skipped"
        )
        return 1

    print(
        f"PASS: 0 error(s), {len(c.warnings)} warning(s), "
        f"{len(c.skips)} skipped"
    )
    return 0
