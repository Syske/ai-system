"""Phase Contract gate (check.py item 16).

Validates the machine contract for Runtime Phases against
`governance/policies/phase-contract.md` (P76).

The contract lives in each workflow's **frontmatter** (`workflow.phases`);
the execution spec lives in the Runtime template (`## Phase <id> — <name>`).
The two are joined by Phase id.

Gates (see the policy §8):

    C1  activation references a phase("id") that does not exist        ERROR
    C2  phase("id").passed where <id> has no pass_criterion            ERROR
        any Phase without pass_criterion (not referenced by .passed)   INFO
        (one aggregated line: total + per-workflow counts; policy §8 C2)
    C3  a Phase declares an artifact absent from workflow ## Outputs   ERROR
    C4  a workflow ## Outputs entry declared by no Phase               not reported
    C5  phases[].id set != the Runtime's Phase heading set             ERROR
    C6  duplicate id, or empty name                                   ERROR
    C7  activation not parseable (natural language, unknown mode key)  ERROR
    C8  the `## Phases` body section is missing                       ERROR
    C9  Phase named Invoke/Execute without pass_criterion             WARN
    C10 Phase declares skills but no verify command                   ERROR
    C11 A Review/Verify Phase accepting only the executor self-report
        or session memory as evidence (no artifact / diff / command
        output)                                                        WARN
    C12 a `loops` re-entry point (`workflow.loops`) with a missing
        from/to, an undeclared phase id, or a forward target            ERROR
        (`reason_required` not true/false, unknown loop key)           WARN

Every gate ships with a negative test in cli/tests/test_phase_contract.py —
a gate that cannot be proven to fail may silently stop working.
"""

import re

from .base import ROOT

# `## Phase 1 — Name` / `# Phase 4.5 — Name` (em/en dash, or a bare space
# for runtimes that predate the dash convention).
_PHASE_HEADING = re.compile(
    r"^#{1,2} Phase ([0-9]+(?:\.[0-9]+)?)\s*(?:[—–-]\s*)?(.+?)\s*$",
    re.M,
)

# `WHEN mode.<key> ∋ <value> ∧ phase("4.5").<state>` — v1 grammar, see policy §4.1.
_WHEN = re.compile(r"^\s*WHEN\s+(.+?)\s*$")
# `mode.<key> <op> <value>` or `phase("<id>").<state>` — v1 grammar, policy §4.1.
# A mode term may carry a trailing comparator + value (`∋ branch`, `= plan`).
_ATOM = re.compile(
    r"""^\s*(?:
          mode\.(?P<mkey>[A-Za-z_][A-Za-z0-9_]*)\s*(?:[∋=]+\s*\S+)?   # mode config key
        | phase\(\s*"(?P<pid>[0-9]+(?:\.[0-9]+)?)"\s*\)               # phase ref
          \.\s*(?P<state>active|completed|passed)
        )\s*$""",
    re.X,
)
_STATE_SUFFIX = re.compile(
    r"""phase\("(?P<pid>[0-9]+(?:\.[0-9]+)?)"\)\.(?P<state>active|completed|passed)"""
)

# Fallback: recognise a well-formed term even when the strict atom above
# rejects it, so the error message can name the offending reference.
_PHASE_REF = re.compile(
    r"""phase\(\s*"(?P<pid>[0-9]+(?:\.[0-9]+)?)"\s*\)"""
    r"""\.\s*(?P<state>active|completed|passed)"""
)

# Keys a mode config may expose to an activation expression.
_MODE_KEYS = {"approval_gate", "phases", "base", "branch", "mr", "doc",
              "commit", "extension", "target_branch"}

# C11：把“执行者自述 / session 记忆”当作唯一证据的判定信号。
# 评审文档使用的规范短语是 `executor self-report`；下面其它写法覆盖同一缺陷
# 用不同措辞表达的情况。
_SELF_REPORT = re.compile(
    r"executor self[- ]report|self[- ]report|session memory|session 记忆"
    r"|执行者自述|自述",
    re.I,
)
_NEGATION = ("not evidence", "never", "不是证据", "isn't evidence", "no evidence")


def _self_report_signal(text):
    """Return the first non-negated self-report phrase in *text*, else None.

    Lines that explicitly say a self-report is NOT evidence are the rule text
    itself, so they must not count as a violation.
    """
    for line in text.splitlines():
        m = _SELF_REPORT.search(line)
        if not m:
            continue
        low = line.lower()
        if any(neg in low for neg in _NEGATION):
            continue
        return m.group(0)
    return None


def _strip_condition_suffix(name):
    """Drop a trailing "(hotfix mode only, …)" qualifier from a heading."""
    return re.sub(r"\s*\(.*?(?:only|when|driven by).*?\)\s*$", "", name).strip()


def _read(path):
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _frontmatter(text):
    """Return (frontmatter_text, body_text)."""
    m = re.match(r"\A---[ \t]*\n(.*?)\n---[ \t]*\n", text, re.S)
    if not m:
        return "", text
    return m.group(1), text[m.end():]


def _workflow_outputs(body):
    """Artifact names listed under `## Outputs` (file-like entries only)."""
    m = re.search(r"^## Outputs\s*\n(.*?)(?=^## |\Z)", body, re.M | re.S)
    if not m:
        return []
    out = []
    for line in m.group(1).splitlines():
        s = line.strip()
        if not s.startswith("- "):
            continue
        item = s[2:].strip()
        # Strip trailing "# comment" and markdown emphasis.
        item = re.sub(r"\s*#.*$", "", item).strip()
        item = item.replace("**", "").strip()
        if not item:
            continue
        # Take the first path-ish token: `sql/  # Executable SQL files…`
        token = item.split()[0].strip("`")
        if "/" in token or token.endswith(".md"):
            out.append(token)
    return out


def _runtime_phase_ids(runtime_text):
    """{phase_id: name} from the Runtime template's Phase headings."""
    found = {}
    for m in _PHASE_HEADING.finditer(runtime_text):
        pid = m.group(1)
        name = _strip_condition_suffix(m.group(2))
        if pid not in found:
            found[pid] = name
    return found


def _unquote(raw):
    """Strip surrounding quotes and undo backslash escapes inside them.

    The contract stores expressions as YAML double-quoted scalars, so a
    literal quote inside (e.g. `phase(\"6.5\").completed`) arrives escaped.
    """
    s = raw.strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "\"'":
        inner = s[1:-1]
        if s[0] == '"':
            inner = inner.replace('\\"', '"').replace("\\\\", "\\")
        return inner
    return s


def _parse_phases(frontmatter_text):
    """Parse the `phases:` block under `workflow:` → list of dicts.

    Minimal line-oriented reader (the block is a fixed shape; a full YAML
    parse of the frontmatter is not needed here and keeps error messages
    tied to this gate).
    """
    lines = frontmatter_text.splitlines()
    phases = []
    in_block = False
    current = None
    for line in lines:
        if re.match(r"^\s{2}phases:\s*$", line):
            in_block = True
            continue
        if in_block:
            m = re.match(r"^\s{4}-\s+(\w+):\s*(.*?)\s*$", line)
            if m:
                if current:
                    phases.append(current)
                current = {m.group(1): _unquote(m.group(2))}
                continue
            m = re.match(r"^\s{6}(\w+):\s*(.*?)\s*$", line)
            if m and current is not None:
                current[m.group(1)] = _unquote(m.group(2))
                continue
            # Dedent out of the block.
            if line.strip() and not line.startswith("      "):
                if current:
                    phases.append(current)
                    current = None
                in_block = False
    if current:
        phases.append(current)
    return phases


def _parse_loops(frontmatter_text):
    """Parse the `loops:` block under `workflow:` → list of dicts.

    Same line-oriented shape as `_parse_phases`. Each entry is a re-entry
    point (`from` → `to`), validated by gate C12.
    """
    lines = frontmatter_text.splitlines()
    loops = []
    in_block = False
    current = None
    for line in lines:
        if re.match(r"^\s{2}loops:\s*$", line):
            in_block = True
            continue
        if in_block:
            m = re.match(r"^\s{4}-\s+(\w+):\s*(.*?)\s*$", line)
            if m:
                if current is not None:
                    loops.append(current)
                current = {m.group(1): _unquote(m.group(2))}
                continue
            m = re.match(r"^\s{6}(\w+):\s*(.*?)\s*$", line)
            if m and current is not None:
                current[m.group(1)] = _unquote(m.group(2))
                continue
            if line.strip() and not line.startswith("      "):
                if current is not None:
                    loops.append(current)
                    current = None
                in_block = False
    if current is not None:
        loops.append(current)
    return loops


def _declares_list(raw):
    """`declares` may be inline (`[a.md]`) or absent."""
    if not raw:
        return []
    raw = raw.strip()
    if raw in ("[]", "—", "-"):
        return []
    inner = raw.strip("[]")
    return [x.strip().strip("\"'`") for x in inner.split(",") if x.strip()]


def check_phase_contract(c, root=None):
    """Validate Phase contracts across all workflows."""
    r = ROOT if root is None else root
    wf_dir = r / "workflows"

    if not wf_dir.exists():
        return

    # C2 的 INFO 档：无人引用且缺判据的 Phase 不再逐条 WARN，改为结束时
    # 聚合为一行（总数 + 按 workflow 计数），见 policy §8 C2。
    unreferenced_missing = {}

    for wf_path in sorted(wf_dir.glob("*.md")):
        if wf_path.name == "README.md":
            continue

        name = wf_path.stem
        text = _read(wf_path)
        if not text:
            continue

        fm, body = _frontmatter(text)

        # Locate the runtime this workflow declares. The authoritative source
        # is config/workflows/<name>.yaml (check_registry validates the
        # workflow's own `## Runtime` section against it); the body section is
        # only a fallback.
        rt_rel = None
        cfg_path = r / "config" / "workflows" / f"{name}.yaml"
        if cfg_path.exists():
            cm = re.search(
                r"^runtime:\s*(\S+)\s*$",
                _read(cfg_path),
                re.M,
            )
            if cm:
                rt_rel = cm.group(1).strip().strip('"')
        if not rt_rel:
            m = re.search(r"^## Runtime\s*\n+\s*-\s+(.+)", body, re.M)
            if m:
                rt_rel = m.group(1).strip().replace("ai-system/", "").lstrip("./")

        phases = _parse_phases(fm)

        if not phases:
            # No contract declared — nothing to validate (C8 covers the
            # body section, checked separately below when present).
            continue

        ids = [p.get("id", "").strip() for p in phases]
        by_id = {i: p for i, p in zip(ids, phases) if i}

        # ---- C6: duplicate id / empty name ----
        seen = set()
        for pid in ids:
            if not pid:
                c.error(f"{name}: phase contract has an entry without an id")
                continue
            if pid in seen:
                c.error(f"{name}: duplicate phase id '{pid}' in the contract")
            seen.add(pid)
            if not by_id[pid].get("name", "").strip():
                c.error(f"{name}: phase '{pid}' has an empty name")

        # ---- C5: contract ids == runtime heading ids ----
        if rt_rel:
            rt_path = r / rt_rel
            if rt_path.exists():
                rt_phases = _runtime_phase_ids(_read(rt_path))
                missing = sorted(set(rt_phases) - set(ids))
                extra = sorted(set(ids) - set(rt_phases))
                if missing:
                    c.error(
                        f"{name}: runtime {rt_rel} has Phase(s) {missing} "
                        f"missing from the frontmatter contract"
                    )
                if extra:
                    c.error(
                        f"{name}: contract declares Phase(s) {extra} that do "
                        f"not exist in runtime {rt_rel}"
                    )
            else:
                c.warn(
                    f"{name}: runtime file not found for phase contract "
                    f"validation: {rt_rel}"
                )

        # ---- C2 / C9 / C10：判据是否存在、声明的 skill 是否可验证 ----
        # 从所有 activation（含不可解析的）收集 `.passed` 引用：被引用者仍走
        # C2 的 ERROR 语义；无人引用的 Phase 降为 WARN，但不再静默。
        passed_refs = {}
        for pid, entry in by_id.items():
            for m in _STATE_SUFFIX.finditer(entry.get("activation", "")):
                if m.group("state") == "passed":
                    passed_refs.setdefault(m.group("pid"), []).append(pid)

        for pid, entry in by_id.items():
            phase_name = entry.get("name", "").strip()
            has_criterion = bool(entry.get("pass_criterion", "").strip())

            if pid in passed_refs and not has_criterion:
                # C2（ERROR 档）：passed 不等于 completed。
                referrers = ", ".join(f"'{p}'" for p in passed_refs[pid])
                c.error(
                    f"{name}: phase {referrers} activation requires "
                    f"phase(\"{pid}\").passed but '{pid}' declares no "
                    f"pass_criterion — passed is not a synonym for completed "
                    f"(policy §4.2)"
                )
            elif not has_criterion:
                # C2（INFO 档）：无人引用但缺判据仍是契约缺口，但 79 条
                # 逐条 WARN 只会稀释信号 —— 结束时聚合为一行 INFO。
                unreferenced_missing.setdefault(name, []).append(pid)

            if not has_criterion and re.search(r"Invoke|Execute", phase_name):
                # C9：名字承诺了 invoke/execute，却没有对应的通过判据。
                c.warn(
                    f"{name}: phase '{pid}' ('{phase_name}') invokes or "
                    f"executes work but declares no pass_criterion — the "
                    f"invocation has no pass/fail verdict (policy §8 C9)"
                )

            declared_skills = _declares_list(entry.get("skills", ""))
            if declared_skills and not entry.get("verify", "").strip():
                # C10：声明了 skill 就必须带可机器执行的 verify 命令。
                c.error(
                    f"{name}: phase '{pid}' declares skills {declared_skills} "
                    f"but no verify command — a declared skill must be "
                    f"verified at the Phase exit (policy §8 C10)"
                )

            # ---- C11：review/verify 不得只采信执行者自述 ----
            is_second_process = name in ("review", "verify") or bool(
                re.search(r"Review|Verify", phase_name)
            )
            if is_second_process:
                evidence = " ".join(
                    entry.get(k, "") for k in ("pass_criterion", "verify")
                )
                for artifact in _declares_list(entry.get("declares", "")):
                    ap = r / artifact
                    if ap.exists() and ap.is_file():
                        evidence += "\n" + _read(ap)
                hit = _self_report_signal(evidence)
                if hit:
                    c.warn(
                        f"{name}: phase '{pid}' ('{phase_name}') accepts "
                        f"executor self-report / session memory as evidence "
                        f"('{hit}') — a second-process review must cite an "
                        f"artifact, the diff/SHA, or command output produced "
                        f"by a separate process; self-report alone ⇒ "
                        f"UNDETERMINED (policy §8 C11)"
                    )

        # ---- C1 / C7: activation expressions ----
        for pid, entry in by_id.items():
            activation = entry.get("activation", "").strip()
            if not activation or activation == "always":
                continue

            m = _WHEN.match(activation)
            if not m:
                c.error(
                    f"{name}: phase '{pid}' activation '{activation}' must be "
                    f"'always' or 'WHEN <expression>' (natural language is not "
                    f"parseable — see policies/phase-contract.md §4.1)"
                )
                continue

            for atom in m.group(1).split("∧"):
                if not atom.strip():
                    continue
                am = _ATOM.match(atom)
                if not am:
                    c.error(
                        f"{name}: phase '{pid}' activation term "
                        f"'{atom.strip()}' is not parseable (expected "
                        f"mode.<key> or phase(\"<id>\").<state>)"
                    )
                    continue
                if am.group("mkey"):
                    key = am.group("mkey")
                    if key not in _MODE_KEYS:
                        c.error(
                            f"{name}: phase '{pid}' activation references "
                            f"unknown mode key 'mode.{key}'"
                        )
                else:
                    ref = am.group("pid")
                    if ref not in by_id:
                        c.error(
                            f"{name}: phase '{pid}' activation references "
                            f"phase(\"{ref}\") which is not declared"
                        )
                        continue

        # ---- C12: loops (re-entry points declared as data, no prose) ----
        for loop in _parse_loops(fm):
            src = loop.get("from", "").strip()
            dst = loop.get("to", "").strip()
            if not src or not dst:
                c.error(
                    f"{name}: loop entry {loop} must declare both 'from' and "
                    f"'to' phase ids (policy §8 C12)"
                )
                continue
            undeclared = [tok for tok in (src, dst) if tok not in by_id]
            if undeclared:
                c.error(
                    f"{name}: loop {src}→{dst} references undeclared phase "
                    f"id(s) {undeclared} (policy §8 C12)"
                )
                continue
            try:
                backward = float(dst) < float(src)
            except ValueError:
                backward = False
            if not backward:
                c.error(
                    f"{name}: loop {src}→{dst} must target an earlier phase "
                    f"('to' < 'from' — a loop is a re-entry, not a forward "
                    f"skip; policy §8 C12)"
                )
            for key in loop:
                if key not in ("from", "to", "reason_required"):
                    c.warn(
                        f"{name}: loop {src}→{dst} has unknown key '{key}' "
                        f"(policy §8 C12)"
                    )
            reason_required = loop.get("reason_required", "").strip()
            if reason_required and reason_required not in ("true", "false"):
                c.warn(
                    f"{name}: loop {src}→{dst} reason_required must be "
                    f"true or false, got {reason_required!r} (policy §8 C12)"
                )

        # ---- C3: declares ⊆ workflow outputs (C4 intentionally unchecked) ----
        outputs = _workflow_outputs(body)
        for pid, entry in by_id.items():
            for artifact in _declares_list(entry.get("declares", "")):
                base = artifact.split("/")[-1]
                if any(
                    o == artifact or o.split("/")[-1] == base
                    or artifact.endswith(o) or o.endswith(base)
                    for o in outputs
                ):
                    continue
                c.error(
                    f"{name}: phase '{pid}' declares artifact "
                    f"'{artifact}' which is not declared by the workflow's "
                    f"## Outputs (wild artifact)"
                )

    if unreferenced_missing:
        total = sum(len(ids) for ids in unreferenced_missing.values())
        per_wf = ", ".join(
            f"{wf} {len(unreferenced_missing[wf])}"
            for wf in sorted(unreferenced_missing)
        )
        print(
            f"  [INFO] phase-contract: {total} phase(s) in "
            f"{len(unreferenced_missing)} workflow(s) lack pass_criterion "
            f"(unreferenced by any phase(...).passed; completion not "
            f"machine-checkable): {per_wf} — criterion forms "
            f"'artifact_exists: <path>' / 'artifact_contains: <path> :: "
            f"<heading>' / 'cmd: <command>'; policy §8 C2"
        )
