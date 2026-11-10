"""reports/ ownership and category-layout gate (P74 S1/S2, check.py item 17).

S1 establishes the allow-list of report categories; S2 enforces the matching
category directory layout. Reports remain AI-system governance assets, not
business deliverables. See proposal-policy §6.1 and P74.
"""

import re

from .base import ROOT, load_yaml

_REPORTS = ROOT / "reports"

EXEMPT_FILES = {"README.md", "PROPOSALS.md", "ISSUES.md"}

CATEGORY_PATTERNS = (
    ("proposals", re.compile(r"^P\d+-[A-Z0-9][A-Za-z0-9-]*\.md$")),
    ("maintenance", re.compile(
        r"^(?:MAINTENANCE|EXTENSIONS-MAINTENANCE|DAILY)"
        r"-\d{4}-?\d{2}-?\d{2}[A-Za-z0-9-]*\.md$")),
    ("assessments", re.compile(
        r"^.*(ASSESSMENT|REVIEW|DIAGNOSIS|ANALYSIS|REEVALUATION|"
        r"OPTIMIZATION|REPORT|HANDOVER)[-A-Za-z0-9]*\.md$", re.I)),
    ("incidents", re.compile(r"^INCIDENT-\d{4}-\d{2}-\d{2}[A-Za-z0-9-]*\.md$")),
    ("migrations", re.compile(r"^MIGRATION-[A-Za-z0-9-]+\.md$")),
    ("decisions", re.compile(r"^VALUE-BURDEN-DECISION-[A-Za-z0-9.-]+\.md$")),
    ("standards", re.compile(r"^EXTENSION-?STANDARDS[A-Za-z0-9-]*\.md$")),
    ("proposals", re.compile(r"^[A-Z0-9-]*-PROPOSAL\.md$")),
    ("analysis", re.compile(r"^analysis-\d{4}-\d{2}-\d{2}-[A-Za-z0-9-]+$")),
    ("skill-sources", re.compile(r"^skill-source-\d{4}-\d{2}-\d{2}-[A-Za-z0-9-]+$")),
)
CATEGORY_DIRS = {name for name, _ in CATEGORY_PATTERNS}
NESTED_DIRECTORY_CATEGORIES = {"analysis", "skill-sources"}


def _category(name):
    for category, pattern in CATEGORY_PATTERNS:
        if pattern.fullmatch(name):
            return category
    return None


def _workflow_names(root):
    data = load_yaml(root / "config" / "workflow-registry.yaml")
    if "__error__" in data or not isinstance(data.get("workflows"), dict):
        return set()
    return set(data["workflows"])


def _looks_like_workflow_output(name, workflows):
    stem = name.rstrip("/")
    for workflow in sorted(workflows, key=len, reverse=True):
        if not stem.startswith(workflow + "-"):
            continue
        suffix = stem[len(workflow) + 1:]
        if suffix and "-" in suffix:
            return workflow, suffix
    return None


def _error(c, message):
    c.error(message)


def check_reports_scope(c, root=None):
    """Require top-level indexes plus one of the declared category directories."""
    repo = ROOT if root is None else root
    reports = repo / "reports"
    if not reports.exists():
        return

    workflows = _workflow_names(repo)
    for entry in sorted(reports.iterdir()):
        name = entry.name
        if entry.is_file() and name in EXEMPT_FILES:
            continue

        if entry.is_file():
            category = _category(name)
            if category:
                _error(c, f"reports/{name}: report must be stored under reports/{category}/")
            else:
                _error(c, f"reports/{name}: does not match any report category")
            continue

        if not entry.is_dir():
            _error(c, f"reports/{name}: unsupported filesystem entry")
            continue

        if name not in CATEGORY_DIRS:
            hit = _looks_like_workflow_output(name, workflows)
            if hit:
                workflow, _suffix = hit
                _error(
                    c,
                    f"reports/{name}: looks like the business output of the '{workflow}' "
                    f"workflow, not an AI System report — such artifacts belong in "
                    f"workspaces/_artifacts/{workflow}/<yyMMdd>-<descriptor>/ "
                    f"(or workspaces/<project-id>/; the legacy outputs/ tree is frozen)."
                )
            else:
                _error(c, f"reports/{name}: directory is not a declared report category")
            continue

        if name in NESTED_DIRECTORY_CATEGORIES:
            for child in sorted(entry.iterdir()):
                if not child.is_dir() or _category(child.name) != name:
                    _error(
                        c,
                        f"reports/{name}/{child.name}: expected a dated {name} report directory",
                    )
                    continue
                for nested in sorted(child.iterdir()):
                    if not nested.is_file() or nested.suffix.lower() != ".md":
                        _error(
                            c,
                            f"reports/{name}/{child.name}/{nested.name}: nested report folders "
                            "may contain Markdown files only",
                        )
            continue

        for child in sorted(entry.iterdir()):
            if not child.is_file() or _category(child.name) != name:
                _error(
                    c,
                    f"reports/{name}/{child.name}: entry does not match category '{name}'",
                )
