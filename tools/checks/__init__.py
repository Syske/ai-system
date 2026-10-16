"""Integrity check submodules aggregated into a single runnable gate."""

from .base import Checker, ROOT
from .adr import check_adr
from .bugfix_modes import check_bugfix_modes
from .desensitize import check_desensitize
from .issue_pointers import check_issue_pointers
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
from .tests_collected import check_tests_collected
from .workflow import (
    check_branch_parser,
    check_frontmatter_consistency,
    check_next_sections,
    check_registry,
    check_workflow_size,
    discover,
)


def run_all():

    c = Checker()

    workflows, commands = discover()

    check_config_yaml(c)
    check_jdt_ignore(c)
    check_compile(c)
    check_imports(c)
    check_tuple_return_arity(c)
    check_cli_tests(c)
    check_tests_collected(c)
    check_menu(c, workflows, commands)
    check_hidden_registry(c)
    check_registry(c)
    check_runtime_attribution(c)
    check_next_sections(c, workflows)
    check_workflow_size(c)
    check_frontmatter_consistency(c)
    check_branch_parser(c)
    check_commands(c)
    check_outputs_convention(c)
    check_build(c, workflows, commands)
    check_wizard_dry_run(c, workflows, commands)
    check_repo_lint(c)
    check_path_audit(c)
    check_tools_readme(c)
    check_workflow_command_audit(c)
    check_proposal_audit(c)
    check_memory(c)
    check_protected_paths(c)
    check_adr(c)
    check_bugfix_modes(c)
    check_phase_contract(c)
    check_reports_scope(c)
    check_issue_pointers(c)
    check_secret_scan(c)
    check_desensitize(c)

    print(
        f"discovered: {len(workflows)} workflows, "
        f"{len(commands)} commands"
    )

    for w in c.warnings:
        print(f"  [WARN] {w}")

    for e in c.errors:
        print(f"  [FAIL] {e}")

    print()

    if c.errors:
        print(
            f"FAIL: {len(c.errors)} error(s), "
            f"{len(c.warnings)} warning(s)"
        )
        return 1

    print(f"PASS: {len(c.warnings)} warning(s)")
    return 0
