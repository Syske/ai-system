r"""Scaffold a new workflow: node config entry + handwritten bodies.

Usage:
    python tools/workflow-scaffold.py <name>
    python tools/workflow-scaffold.py <name> --purpose "One-sentence purpose"
    python tools/workflow-scaffold.py <name> --next review
    python tools/workflow-scaffold.py --list          # list existing workflows + Purpose

Generates (non-destructive, never overwrites existing files):
    config/workflow-nodes.yaml      appends the new node (description/runtime/inputs/next/phases)
    workflows/<name>.md             body only (9-section entry contract, no frontmatter)
    templates/runtime/runtime-<name>.md  runtime skeleton (extends runtime-base.md)

Then calls `tools/workflow-gen.py --write`, which renders the machine artifacts from
`config/workflow-nodes.yaml` (idempotent: refuses when the workflow name already exists):
    workflows/<name>.md frontmatter
    config/workflows/<name>.yaml
    config/workflow-registry.yaml

Prints the menu.yaml / workflows/README.md registration checklist.

After scaffolding, the operator fills in the node phases in config/workflow-nodes.yaml
(+ regenerates) and the 9 body sections, then runs:
    python tools/check.py
    python tools/repo-lint.py --repo-root .
"""

import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

NAME_RE = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")

WORKFLOW_TEMPLATE = """# Workflow: {Title}

## Purpose

{purpose}

## Runtime

- templates/runtime/runtime-{name}.md

## Preconditions

- TBD

## Inputs

Required:

- TBD

Optional:

- TBD

## Context

Load only:

- TBD

Never load the entire repository tree into context.

## Outputs

- {lower}-report.md

  (按 outputs-convention：`workspaces/_artifacts/{lower}/{yyMMdd}-{descriptor}/`，
  descriptor 为本次会话主题 kebab-case ≤30 字符；同日重跑追加 -N)

## Exit Criteria

Success:

- TBD

Stop:

- TBD

## Next

{next_line}
"""

RUNTIME_TEMPLATE = """# Runtime: {Title}

Extends:

- runtime-base.md

---

## Purpose

{purpose}

The Runtime produces {lower} outputs. No implementation is performed.

---

## Governance

This Runtime is bound by:

- AI Operating Rules: governance/AI_OPERATING_RULES.md
- Source of Truth: governance/SOURCE_OF_TRUTH.md
- Context Loading: governance/CONTEXT_LOADING.md
- Repository First: governance/REPOSITORY_FIRST.md
- Reflection Rules: governance/REFLECTION_RULES.md

Context is loaded according to governance/CONTEXT_LOADING.md.
Standards are loaded according to loaders/standards-loader.md.

---

## Responsibilities

The Runtime is responsible for:

- TBD

---

## Runtime Context

Provided by Runtime Base:

- Runtime Configuration
- Operating Rules

Resolved by {Title} Runtime:

- TBD

---

## Phase 1 — TBD

Collect:

- TBD

Generate:

- TBD

---

## Outputs

Generate:

- TBD

## Reflection

Before declaring completion, execute Reflection according to governance/REFLECTION_RULES.md.

Evaluate:
1. Simpler implementation possible?
2. Code duplication introduced?
3. Standards violated?
4. Over-engineering present?
5. Anything incomplete?

Record the Reflection Report in the Completion output.
Do NOT modify code during Reflection.

---

## Completion

Return:

- TBD
"""

NODE_TEMPLATE = """  {name}:
    description: {purpose}
    runtime: templates/runtime/runtime-{name}.md
    inputs:
      required: [TBD]
      optional: []
    next: [{next_target}]
    phases:
      - id: "1"
        name: "TBD"
"""


def _title(name):

    return " ".join(
        part.capitalize()
        for part in name.split("-")
    )


def _write(path, content):

    if path.exists():
        print(f"EXISTS (skipped): {path}")
        return False

    path.write_text(content, encoding="utf-8")

    print(f"created: {path}")

    return True


def _append_node(name, node_block):

    nodes_path = ROOT / "config" / "workflow-nodes.yaml"

    if not nodes_path.exists():
        print(f"ERROR: {nodes_path} not found")
        return False

    text = nodes_path.read_text(encoding="utf-8")

    if re.search(rf"^  {re.escape(name)}:\s*$", text, re.MULTILINE):
        print(f"EXISTS in workflow-nodes (skipped): {name}")
        return False

    text = text.rstrip() + "\n\n" + node_block.rstrip() + "\n"

    nodes_path.write_text(text, encoding="utf-8")

    print(f"nodes: appended '{name}' to {nodes_path}")

    return True


def _run_generator():

    gen = ROOT / "tools" / "workflow-gen.py"

    result = subprocess.run(
        [sys.executable, str(gen), "--write"],
        cwd=ROOT, check=False,
    )

    return result.returncode == 0


def _list_workflows():

    """Print existing workflows with their Purpose for overlap assessment."""

    wf_dir = ROOT / "workflows"

    rows = []

    for path in sorted(wf_dir.glob("*.md")):

        if path.name == "README.md":
            continue

        text = path.read_text(encoding="utf-8")

        purpose = ""

        section = None

        for line in text.splitlines():

            stripped = line.strip()

            if stripped.startswith("## "):
                section = stripped[3:]
                continue

            if section == "Purpose" and stripped:
                purpose = stripped
                break

        rows.append((path.stem, purpose))

    if not rows:

        print("no workflows registered")

        return

    width = max(len(name) for name, _ in rows)

    for name, purpose in rows:

        print(f"{name.ljust(width)}  {purpose}")


def main():

    if len(sys.argv) < 2:

        print(__doc__)

        return 1

    if sys.argv[1] == "--list":

        _list_workflows()

        return 0

    name = sys.argv[1]

    if not NAME_RE.match(name):

        print(
            "ERROR: workflow name must be kebab-case "
            "(lowercase letters, digits, hyphens), got: "
            f"'{name}'"
        )

        return 1

    purpose = "TBD"
    next_target = None

    args = sys.argv[2:]

    i = 0

    while i < len(args):

        if args[i] == "--purpose":

            i += 1

            if i < len(args):
                purpose = args[i]

        elif args[i] == "--next":

            i += 1

            if i < len(args):
                next_target = args[i]

        i += 1

    title = _title(name)

    next_line = (
        f"- {next_target}"
        if next_target
        else "- None"
    )

    config_path = ROOT / "config" / "workflow-nodes.yaml"

    wf = ROOT / "workflows" / f"{name}.md"
    rt = ROOT / "templates" / "runtime" / f"runtime-{name}.md"

    workflow_body = WORKFLOW_TEMPLATE.format(
        Title=title,
        purpose=purpose,
        name=name,
        next_line=next_line,
    )

    runtime_body = RUNTIME_TEMPLATE.format(
        Title=title,
        purpose=purpose,
        lower=name,
    )

    node_block = NODE_TEMPLATE.format(
        name=name,
        purpose=purpose,
        next_target=next_target or "None",
    )

    created_any = False

    created_any |= _write(wf, workflow_body)
    created_any |= _write(rt, runtime_body)

    appended = _append_node(name, node_block)

    generated = False
    if created_any or appended:
        generated = _run_generator()

    print()
    print("Scaffold complete. Remaining manual steps:")
    print()
    print(f"1. Fill the node entry in config/workflow-nodes.yaml (phases), then run")
    print("   python3 tools/workflow-gen.py --write")
    print(f"2. Fill the TBD sections in workflows/{name}.md:")
    print("   Preconditions / Inputs / Context / Outputs / Exit Criteria")
    print(f"3. Fill the TBD phases in templates/runtime/runtime-{name}.md")
    print("4. Register in config/menu.yaml: add a `kind: workflow` item")
    print("   under a sections entry (icon required) for discovery")
    print("5. Update workflows/README.md selection table + terminology")
    print("   if new fields are introduced")
    print("6. Validate:")
    print("   python tools/check.py")
    print("   python tools/repo-lint.py --repo-root .")

    if not (created_any or appended):

        print()
        print("Nothing created — name likely already registered.")

        return 0

    return 0 if generated else 1


if __name__ == "__main__":
    sys.exit(main())
