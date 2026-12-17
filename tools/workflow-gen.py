#!/usr/bin/env python3
"""Generate workflow machine artifacts from config/workflow-nodes.yaml.

Usage:
    python3 tools/workflow-gen.py --check    # 只读：按源重新渲染，与磁盘逐字节比对
    python3 tools/workflow-gen.py --write    # 重新生成三份产物

Source (SSOT): config/workflow-nodes.yaml
Generated:
    workflows/<id>.md              frontmatter（body（9 段正文）手写，不生成）
    config/workflows/<id>.yaml     4 行指针
    config/workflow-registry.yaml  整份 registry

Handwritten (never generated):
    workflows/<id>.md body
    templates/runtime/runtime-<id>.md

Drift contract (tools/checks/workflow_gen.py 第 51 项复用本文件):
    * `--check` 不写盘；不一致 → exit 1，逐条打印
      `stale: <file> (source: config/workflow-nodes.yaml) — run: ...`
    * 归属（哪个文件由哪个源决定）写在 config/workflow-nodes.yaml，
      不靠生成物里的 header comment 推断
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

NODES_REL = Path("config") / "workflow-nodes.yaml"
REGISTRY_REL = Path("config") / "workflow-registry.yaml"
REPAIR_COMMAND = "python3 tools/workflow-gen.py --write"

NAME_RE = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")

NODE_KEYS = {"description", "runtime", "inputs", "next", "outputs", "loops", "phases"}
PHASE_KEYS = {"id", "name", "pass_criterion", "verify", "skills", "activation"}
LOOP_KEYS = {"from", "to", "reason_required"}
INPUT_KEYS = {"required", "optional"}
OPTIONAL_KEYS = {"name", "default"}
OUTPUT_KEYS = {"base"}

# 需要加引号的字符（plain scalar 不安全）
_SPECIAL = set(":#'\"[]{}&*!|>%@`,\n")


class NodeConfigError(Exception):
    """config/workflow-nodes.yaml 结构非法。"""


def _q(value):
    """Double-quoted YAML scalar."""
    s = str(value).replace("\\", "\\\\").replace('"', '\\"')
    return f'"{s}"'


def _plain(value):
    """Plain scalar when safe, otherwise double-quoted."""
    s = str(value)
    if not s or s != s.strip() or any(c in _SPECIAL for c in s):
        return _q(s)
    return s


def _inline_list(items):
    return "[" + ", ".join(_plain(item) for item in items) + "]"


def render_frontmatter(name, node):
    """Render the `--- ... ---` block for workflows/<name>.md."""
    lines = ["---", f"name: {name}", f"description: {_plain(node['description'])}"]
    lines.append("workflow:")
    lines.append("  inputs:")
    inputs = node.get("inputs") or {}
    required = inputs.get("required") or []
    optional = inputs.get("optional") or []
    lines.append(f"    required: {_inline_list(required)}")
    if optional:
        lines.append("    optional:")
        for item in optional:
            if isinstance(item, dict):
                lines.append(f"      - name: {_plain(item['name'])}")
                if item.get("default") is not None:
                    lines.append(f"        default: {_plain(item['default'])}")
            else:
                lines.append(f"      - name: {_plain(item)}")
    else:
        lines.append("    optional: []")
    lines.append(f"  next: {_inline_list(node.get('next') or [])}")
    outputs = node.get("outputs")
    if outputs:
        lines.append("  outputs:")
        lines.append(f"    base: {_q(outputs['base'])}")
    loops = node.get("loops") or []
    if loops:
        lines.append("  loops:")
        for loop in loops:
            lines.append(f'    - from: {_q(loop["from"])}')
            lines.append(f'      to: {_q(loop["to"])}')
            if "reason_required" in loop:
                lines.append(f'      reason_required: {str(bool(loop["reason_required"])).lower()}')
    lines.append("  phases:")
    for phase in node.get("phases") or []:
        lines.append(f'    - id: {_q(phase["id"])}')
        lines.append(f'      name: {_q(phase["name"])}')
        if phase.get("pass_criterion") is not None:
            lines.append(f'      pass_criterion: {_q(phase["pass_criterion"])}')
        if phase.get("verify") is not None:
            lines.append(f'      verify: {_q(phase["verify"])}')
        if phase.get("skills"):
            lines.append(f'      skills: {_inline_list(phase["skills"])}')
        if phase.get("activation") is not None:
            lines.append(f'      activation: {_q(phase["activation"])}')
    lines.append("---")
    return "\n".join(lines) + "\n"


def render_workflow_config(name, node):
    """Render config/workflows/<name>.yaml (4-line pointer)."""
    return (
        "version: 1\n\n"
        f"name: {name}\n\n"
        f"workflow: workflows/{name}.md\n"
        f"runtime: {node['runtime']}\n"
    )


def render_registry(names):
    """Render config/workflow-registry.yaml (全部 16 条映射)."""
    lines = ["version: 1", "", "workflows:"]
    for name in names:
        lines.append(f"  {name}: config/workflows/{name}.yaml")
    return "\n".join(lines) + "\n"


def split_frontmatter(text):
    """Return (frontmatter_block, body)."""
    m = re.match(r"\A---\n.*?\n---\n", text, re.S)
    if not m:
        return "", text
    return m.group(0), text[m.end():]


def _fail(message):
    raise NodeConfigError(message)


def _expect_mapping(value, where):
    if not isinstance(value, dict):
        _fail(f"{where} must be a mapping")
    return value


def _unknown_keys(mapping, allowed, where):
    extra = sorted(set(mapping) - allowed)
    if extra:
        _fail(f"{where}: unknown key(s) {', '.join(extra)}")


def _expect_str_list(value, where):
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        _fail(f"{where} must be a list of strings")
    return value


def _validate_node(name, node):
    _expect_mapping(node, f"node {name}")
    _unknown_keys(node, NODE_KEYS, f"node {name}")
    if not isinstance(node.get("description"), str) or not node["description"].strip():
        _fail(f"node {name}: description must be a non-empty string")
    if not isinstance(node.get("runtime"), str) or not node["runtime"].strip():
        _fail(f"node {name}: runtime must be a non-empty string")

    inputs = node.get("inputs")
    if inputs is not None:
        _expect_mapping(inputs, f"node {name}: inputs")
        _unknown_keys(inputs, INPUT_KEYS, f"node {name}: inputs")
        _expect_str_list(inputs.get("required"), f"node {name}: inputs.required")
        for idx, item in enumerate(inputs.get("optional") or []):
            where = f"node {name}: inputs.optional[{idx}]"
            if isinstance(item, str):
                continue
            _expect_mapping(item, where)
            _unknown_keys(item, OPTIONAL_KEYS, where)
            if not isinstance(item.get("name"), str) or not item["name"].strip():
                _fail(f"{where}: name must be a non-empty string")

    _expect_str_list(node.get("next"), f"node {name}: next")

    outputs = node.get("outputs")
    if outputs is not None:
        _expect_mapping(outputs, f"node {name}: outputs")
        _unknown_keys(outputs, OUTPUT_KEYS, f"node {name}: outputs")
        if not isinstance(outputs.get("base"), str) or not outputs["base"].strip():
            _fail(f"node {name}: outputs.base must be a non-empty string")

    loops = node.get("loops") or []
    if not isinstance(loops, list):
        _fail(f"node {name}: loops must be a list")
    for idx, loop in enumerate(loops):
        where = f"node {name}: loops[{idx}]"
        _expect_mapping(loop, where)
        _unknown_keys(loop, LOOP_KEYS, where)
        for key in ("from", "to"):
            if not isinstance(loop.get(key), (str, int)) or str(loop.get(key)).strip() == "":
                _fail(f"{where}: {key} must be a phase id")
        if "reason_required" in loop and not isinstance(loop["reason_required"], bool):
            _fail(f"{where}: reason_required must be true/false")

    phases = node.get("phases")
    if not isinstance(phases, list) or not phases:
        _fail(f"node {name}: phases must be a non-empty list")
    seen = set()
    for idx, phase in enumerate(phases):
        where = f"node {name}: phases[{idx}]"
        _expect_mapping(phase, where)
        _unknown_keys(phase, PHASE_KEYS, where)
        if not isinstance(phase.get("id"), (str, int)) or str(phase.get("id")).strip() == "":
            _fail(f"{where}: id must be a phase id")
        if str(phase["id"]) in seen:
            _fail(f"{where}: duplicate phase id {phase['id']!r}")
        seen.add(str(phase["id"]))
        if not isinstance(phase.get("name"), str) or not phase["name"].strip():
            _fail(f"{where}: name must be a non-empty string")
        for key in ("pass_criterion", "verify", "activation"):
            if key in phase and not isinstance(phase[key], str):
                _fail(f"{where}: {key} must be a string")
        if "skills" in phase and phase["skills"] is not None:
            _expect_str_list(phase["skills"], f"{where}: skills")


def load_nodes(root=None):
    """Load + validate config/workflow-nodes.yaml → (nodes, problem)."""
    r = Path(root or ROOT)
    path = r / NODES_REL
    if not path.is_file():
        return None, f"missing source: {NODES_REL}"
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        return None, f"{NODES_REL} unreadable/unparseable: {exc}"
    if not isinstance(raw, dict):
        return None, f"{NODES_REL}: top level must be a mapping"
    if raw.get("version") != 1:
        return None, f"{NODES_REL}: version must be 1 (got {raw.get('version')!r})"
    nodes = raw.get("nodes")
    if not isinstance(nodes, dict) or not nodes:
        return None, f"{NODES_REL}: nodes must be a non-empty mapping"
    try:
        for name, node in nodes.items():
            if not NAME_RE.match(str(name)):
                _fail(f"node {name!r}: name must be kebab-case")
            _validate_node(str(name), node)
    except NodeConfigError as exc:
        return None, f"{NODES_REL}: {exc}"
    return nodes, None


def expected_files(root=None):
    """Render all generated files → ({rel_path: text}, problem)."""
    r = Path(root or ROOT)
    nodes, problem = load_nodes(r)
    if problem:
        return {}, problem
    out = {}
    for name, node in nodes.items():
        md_path = r / "workflows" / f"{name}.md"
        if not md_path.is_file():
            return {}, f"missing workflow body file: workflows/{name}.md"
        text = md_path.read_text(encoding="utf-8")
        _, body = split_frontmatter(text)
        out[f"workflows/{name}.md"] = render_frontmatter(name, node) + body
        out[f"config/workflows/{name}.yaml"] = render_workflow_config(name, node)
    out["config/workflow-registry.yaml"] = render_registry(list(nodes))
    return out, None


def drift(root=None):
    """Compare rendered output with disk → (stale rels, problem)."""
    r = Path(root or ROOT)
    files, problem = expected_files(r)
    if problem:
        return [], problem
    stale = []
    for rel, expected in files.items():
        path = r / rel
        actual = path.read_text(encoding="utf-8") if path.is_file() else None
        if actual != expected:
            stale.append(rel)
    return sorted(stale), None


def write(root=None):
    """Write all rendered files → list of rel paths whose content changed."""
    r = Path(root or ROOT)
    files, problem = expected_files(r)
    if problem:
        raise NodeConfigError(problem)
    changed = []
    for rel, expected in sorted(files.items()):
        path = r / rel
        actual = path.read_text(encoding="utf-8") if path.is_file() else None
        if actual != expected:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(expected, encoding="utf-8")
            changed.append(rel)
    return changed


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    mode = "--check"
    for arg in args:
        if arg in ("--write", "--check"):
            mode = arg
        elif arg in ("-h", "--help"):
            print(__doc__)
            return 0
        else:
            print(f"ERROR: unknown argument: {arg}")
            print(__doc__)
            return 2

    if mode == "--write":
        try:
            changed = write()
        except NodeConfigError as exc:
            print(f"ERROR: {exc}")
            return 1
        for rel in changed:
            print(f"wrote: {rel}")
        if not changed:
            print("OK: nothing to write — all generated files already up to date")
        return 0

    stale, problem = drift()
    if problem:
        print(f"ERROR: {problem}")
        return 1
    for rel in stale:
        print(
            f"stale: {rel} (source: config/workflow-nodes.yaml) — "
            f"run: {REPAIR_COMMAND}"
        )
    if stale:
        print(f"DRIFT: {len(stale)} file(s) out of date")
        return 1
    print("OK: generated workflow files are up to date")
    return 0


if __name__ == "__main__":
    sys.exit(main())