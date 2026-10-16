#!/usr/bin/env python3
r"""check.py — System integrity + runnability gate (thin entrypoint).

Run after any ai-system modification:

    python tools/check.py

Validates:
1. Python sources compile and all CLI modules import
2. config/menu.yaml structure and referential integrity
3. config/workflow-registry.yaml chain (config -> workflow -> runtime)
4. Command files (aic-* prefix, kebab-case, no opsx- remnants)
5. Prompt build smoke: every registered workflow and command builds a prompt
6. Wizard dry-run: the config-driven target menu builds without a TTY
7. tools/repo-lint.py passes (BLOCKER/ERROR == 0)
8. governance/memory structure, entry format, language, and index
9. tools/path-audit.py reports no broken path references
10. Every tools/*.py is registered in tools/README.md
11. ADR integrity: numbering, status, date, sections, README registry
12. Workflow definition size <= 100 lines (RFC-0003 gate)
13. CLI service unit tests pass (C1 test base)
14. Workflow/command audit: dangling command refs, menu registration
15. bugfix-modes.yaml availability: modes/phases/template/parser resolve,
    and the active `bugfix.mode` in the merged environment config is registered
16. Phase contract: frontmatter `phases` vs runtime Phase headings, activation
    expressions, pass_criterion references, declared artifacts (P76)
17. reports/ ownership: every entry matches a declared category pattern;
    business artifacts rejected (P74)
18. Issue pointer frame: reports/ISSUES.md source/evidence pointers resolve
    under the unified ai-workspace root frame; code evidence locators are
    verified in the declared repository's checkout (P91)
19. Identity desensitization: tracked content must not name the local machine
    (host name / user name) — use <machine-id> / <user>

The check logic lives in `tools/checks/` submodules; this file keeps the
documented command entrypoint stable.

Exit code 0 = pass, 1 = failures (system may be unrunnable).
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

from checks import run_all


def main():
    return run_all()


if __name__ == "__main__":
    sys.exit(main())
