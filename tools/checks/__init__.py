"""Integrity check submodules aggregated into a single runnable gate."""

import subprocess

from .base import Checker, ROOT
from .baseline import (
    filter_findings,
    make_finding,
    partition,
)
from .adr import check_adr
from .bugfix_modes import check_bugfix_modes, check_bugfix_modes_providers
from .desensitize import check_desensitize
from .dup_rules import check_dup_rules
from .context_stack import check_context_stack
from .run_logs import check_run_logs
from .card_sync import check_card_sync
from .commit_trailer import check_commit_trailer
from .input_whitelist import check_input_whitelist
from .spec_drift import check_spec_drift
from .acceptance_evidence import check_acceptance_evidence
from .verify_bound import check_verify_bound
from .scope_guard import check_scope_guard
from .language_gate_evidence import check_language_gate_evidence
from .capability_refs import check_capability_refs
from .completion_evidence import check_completion_evidence
from .review_independence import check_review_independence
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
from .contract_yaml import check_contract_yaml
from .openspec_validate import check_openspec_validate
from .workflow_gen import check_workflow_gen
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

# 执行档位与 P112 依赖分类正交：full 保留全部检查，change 只做快速变更反馈。
PROFILES = ("change", "full")
CHANGE_CHECK_NAMES = (
    "config_yaml",
    "compile",
    "imports",
    "tuple_return_arity",
    "tests_collected",
    "commands",
    "outputs_convention",
    "path_audit",
    "tools_readme",
    "workflow_command_audit",
    "protected_paths",
    "adr",
    "phase_contract",
    "reports_scope",
    "skill_artifacts",
    "dup_rules",
    "context_stack",
    "run_logs",
    "card_sync",
    "commit_trailer",
    "input_whitelist",
    "spec_drift",
    "scope_guard",
    "acceptance_evidence",
    "verify_bound",
    "language_gate_evidence",
    "capability_refs",
    "completion_evidence",
    "review_independence",
    "contract_yaml",
    "openspec_validate",
    "workflow_gen",
)


def changed_files(root=ROOT):
    """Return changed tracked files plus untracked files, relative to root.

    change 档需要真实的 Git 工作树；无法取得变更集时返回 None，由调用方
    fail-closed，而不是把“不知道改了什么”当成空变更通过。
    """

    commands = (
        ["git", "diff", "--name-only", "-z", "--diff-filter=ACMR"],
        ["git", "diff", "--cached", "--name-only", "-z", "--diff-filter=ACMR"],
        ["git", "ls-files", "--others", "--exclude-standard", "-z"],
    )
    files = set()
    for command in commands:
        result = subprocess.run(
            command, cwd=root, capture_output=True, check=False,
        )
        if result.returncode != 0:
            return None
        files.update(
            item for item in result.stdout.decode("utf-8", errors="replace").split("\0")
            if item
        )
    return sorted(files)


def _change_preflight(c, files):
    """Reuse the pre-commit gates for the current change set (no writes)."""

    from pre_commit_gate import CODE_RE, MEMORY_RE, ZONE_RE, run_checks

    zone = [rel for rel in files if ZONE_RE.match(rel)]
    memory = [rel for rel in files if MEMORY_RE.match(rel)]
    code = [rel for rel in files if CODE_RE.match(rel)]
    contracts = [rel for rel in files if rel.endswith((".md", ".yaml"))]
    blocked, lines = run_checks(
        ROOT, zone, memory, files, code, contract_files=contracts,
    )
    for line in lines:
        c.error(f"change-preflight: {line}")
    return blocked


def _entries(workflows, commands):
    """检查条目的 scope 归属表（P112：Repository / Environment；条目数由本表派生，不写死）。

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
        ("dup_rules", {"repo": lambda c: check_dup_rules(c)}),
        ("context_stack", {"repo": lambda c: check_context_stack(c)}),
        ("run_logs", {"repo": lambda c: check_run_logs(c)}),
        ("card_sync", {"repo": lambda c: check_card_sync(c)}),
        ("commit_trailer", {"repo": lambda c: check_commit_trailer(c)}),
        ("input_whitelist", {"repo": lambda c: check_input_whitelist(c)}),
        ("spec_drift", {"repo": lambda c: check_spec_drift(c)}),
        ("acceptance_evidence", {"repo": lambda c: check_acceptance_evidence(c)}),
        ("verify_bound", {"repo": lambda c: check_verify_bound(c)}),
        ("scope_guard", {"repo": lambda c: check_scope_guard(c)}),
        ("language_gate_evidence", {"repo": lambda c: check_language_gate_evidence(c)}),
        (
            "issue_pointers",
            {
                "repo": lambda c: check_issue_pointers_repo(c),
                "environment": lambda c: check_issue_pointers_reachability(c),
            },
        ),
        ("secret_scan", {"repo": lambda c: check_secret_scan(c)}),
        ("desensitize", {"repo": lambda c: check_desensitize(c)}),
        ("capability_refs", {"repo": lambda c: check_capability_refs(c)}),
        ("completion_evidence", {"repo": lambda c: check_completion_evidence(c)}),
        ("review_independence", {"repo": lambda c: check_review_independence(c)}),
        ("contract_yaml", {"repo": lambda c: check_contract_yaml(c)}),
        ("openspec_validate", {"repo": lambda c: check_openspec_validate(c)}),
        ("workflow_gen", {"repo": lambda c: check_workflow_gen(c)}),
    ]


def run_all(scope="all", entries=None, profile="full", baseline=None,
            baseline_path=None, ratchet_files=None, git_ref=None):
    """按 scope 与 profile 执行；裸调用保持 full + all 的既有行为。

    `entries` 仅用于测试注入（默认按 `_entries()` 构建真实条目，条数由表派生），
    生产调用不传。change 档只接受 repo scope，并额外执行变更文件预检。
    """

    scope = LEGACY_LANE_ALIASES.get(scope, scope)

    if scope not in SCOPES:
        raise ValueError(f"unknown scope: {scope!r} (expected one of {SCOPES})")
    if profile not in PROFILES:
        raise ValueError(f"unknown profile: {profile!r} (expected one of {PROFILES})")
    if profile == "change" and scope != "repo":
        raise ValueError("change profile only supports --scope=repo")

    c = Checker()

    workflows, commands = discover()

    if entries is None:
        entries = _entries(workflows, commands)

    if profile == "change":
        files = changed_files()
        if files is None:
            c.error("change profile requires a readable Git working tree")
            files = []
        else:
            _change_preflight(c, files)
        entries = [(name, legs) for name, legs in entries
                   if name in CHANGE_CHECK_NAMES]
        print(f"[INFO] profile=change: changed_files={len(files)} "
              f"static_items={len(entries)} (full tests deferred)")
    else:
        print("[INFO] profile=full: complete integrity gate")

    scopes = ("repo", "environment") if scope == "all" else (scope,)

    _roots = (str(ROOT), str(ROOT.parent))
    findings = []
    # loop 之前由 change 预检产生的 findings（rule 标记为 change_preflight）
    for msg in c.errors:
        findings.append(make_finding("change_preflight", "error", msg, roots=_roots))
    for msg in c.warnings:
        findings.append(make_finding("change_preflight", "warning", msg, roots=_roots))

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
            for msg in c.warnings[w0:]:
                findings.append(make_finding(_name, "warning", msg, roots=_roots))
            for msg in c.errors[e0:]:
                findings.append(make_finding(_name, "error", msg, roots=_roots))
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

    ratchet = baseline is not None or ratchet_files is not None
    if not ratchet:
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

    # —— 棘轮模式：只对基线之外的新增项失败，存量归 KNOWN ——
    scoped = filter_findings(findings, ratchet_files)
    new, known = partition(scoped, baseline or set(), roots=_roots)
    for f in known:
        print(f"  [KNOWN] [{f['rule']}] {f['message']}")
    for f in new:
        tag = "FAIL" if f["level"] == "error" else "WARN"
        print(f"  [{tag}] {f['message']}")
    print()
    if baseline_path:
        label = f"baseline {baseline_path}"
        if git_ref:
            label += f"; new-from {git_ref}"
    else:
        label = f"new-from {git_ref}"
    print(f"new={len(new)} known={len(known)} ({label})")
    if new:
        n_err = sum(1 for f in new if f["level"] == "error")
        n_warn = len(new) - n_err
        print(
            f"FAIL: {len(new)} new finding(s) beyond baseline "
            f"(error={n_err} warning={n_warn}), {len(known)} known"
        )
        return 1
    print(f"PASS: 0 new finding(s), {len(known)} known ({label})")
    return 0


def collect_findings(scope="all", entries=None, profile="full"):
    """执行检查并收集结构化 findings（供 --write-baseline）；只收集，不打印、不判定。"""
    scope = LEGACY_LANE_ALIASES.get(scope, scope)
    if scope not in SCOPES:
        raise ValueError(f"unknown scope: {scope!r} (expected one of {SCOPES})")
    if profile not in PROFILES:
        raise ValueError(f"unknown profile: {profile!r} (expected one of {PROFILES})")
    if profile == "change" and scope != "repo":
        raise ValueError("change profile only supports --scope=repo")

    c = Checker()
    workflows, commands = discover()
    if entries is None:
        entries = _entries(workflows, commands)

    if profile == "change":
        files = changed_files()
        if files is None:
            c.error("change profile requires a readable Git working tree")
            files = []
        else:
            _change_preflight(c, files)
        entries = [(name, legs) for name, legs in entries
                   if name in CHANGE_CHECK_NAMES]

    scopes = ("repo", "environment") if scope == "all" else (scope,)
    _roots = (str(ROOT), str(ROOT.parent))
    findings = []
    for msg in c.errors:
        findings.append(make_finding("change_preflight", "error", msg, roots=_roots))
    for msg in c.warnings:
        findings.append(make_finding("change_preflight", "warning", msg, roots=_roots))
    for _name, legs in entries:
        for ln in scopes:
            fn = legs.get(ln)
            if fn is None:
                continue
            e0, w0 = len(c.errors), len(c.warnings)
            fn(c)
            for msg in c.warnings[w0:]:
                findings.append(make_finding(_name, "warning", msg, roots=_roots))
            for msg in c.errors[e0:]:
                findings.append(make_finding(_name, "error", msg, roots=_roots))
    return findings
