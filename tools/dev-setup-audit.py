#!/usr/bin/env python3
"""dev-setup artifact audit (D1-gamma) - read-only, warn-only, exit code always 0.

Diagnoses the artifact evidence behind the three `dev-setup` Exit Criteria:

  1. "All service branches confirmed"   -> branches state per workspace.yaml entry
  2. "Workspace Context persisted"      -> contexts/project-context.yaml (L1 existence, L2 YAML syntax)
  3. "Repository Mapping generated"     -> workspace.yaml required keys + relative path form

What this tool is NOT:

  - It does not prove `dev-setup` was executed. It only reports whether the
    artifacts its Exit Criteria name are present and well-formed.
  - It is not a gate. It never enters `check.py`, never blocks, and never
    changes the exit code because of a finding (see `check.py` / WF-8 decision).
  - It does not check L3 (semantic completeness of the context) - no production
    consumer exists yet, so no consumer contract exists to check against.
  - It does not check whether a mapping target path exists on disk: ADR-0008
    uses that fact to classify available/unavailable, it is not an Exit
    Criteria requirement of its own.

Judgment is deliberately conservative:

  - `legacy` needs evidence (a `cc{date}` prefix older than the first codified
    branch rule, 2026-08-20 / P26). A bare parse() failure is NOT legacy.
  - `unclassified` is reported as a finding, not downgraded: `parse()` only
    knows today's presets, so "cannot parse" never proves "invalid".

Usage:
    python3 tools/dev-setup-audit.py
    python3 tools/dev-setup-audit.py --json
    python3 tools/dev-setup-audit.py --workspace-root /tmp/fixture
"""
import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml

_TOOLS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _TOOLS_DIR.parent
sys.path.insert(0, str(_REPO_ROOT))
sys.path.insert(0, str(_TOOLS_DIR))

# 保留名唯一来源：`archived` 与 `_artifacts` 都不是工作区。
# bootstrap 已在上方（_REPO_ROOT 入 sys.path），可直接导入。
from cli.services.environment import RESERVED_WORKSPACE_NAMES  # noqa: E402

# 分支规则的成文起点：P26（cc96a7b，2026-08-20）；P63（b45cbd4）只是 preset 化
BRANCH_RULE_SINCE = "20260820"
# 候选集跳过：归档工作区不参与诊断
SKIP_DIRS = ("archived",)
# 其余保留名（如 `_artifacts`）不是工作区，也不应作为 skipped 上报（
# 否则会给“不存在的缺陷”制造观测噪声）。两者必须同源于保留名集合。
RESERVED_SKIP = RESERVED_WORKSPACE_NAMES - set(SKIP_DIRS)
CONTEXT_REL = ("contexts", "project-context.yaml")
MAPPING_NAME = "workspace.yaml"
# ADR-0008:71 与 runtime-dev-setup 生成规范逐字列出的 5 个必备键
REQUIRED_KEYS = ("service", "path", "branch", "dev_branch", "remote")
# 聚合用 worst-wins 秩：数值越大越严重
BRANCH_RANK = {"ok": 0, "legacy": 1, "unclassified": 2, "missing": 3}
MAP_RANK = {"ok": 0, "path-absolute": 1, "keys-missing": 2, "missing": 3}
DATE_RE = re.compile(r"^cc(\d{8})")


@dataclass
class WorkspaceResult:
    """单个工作区的诊断结果——文本与 JSON 两套输出共用此判定结果。"""

    id: str
    cards: int
    context: str
    mapping: str
    branches: str
    context_error: dict = field(default_factory=dict)
    mapping_detail: dict = field(default_factory=dict)
    branch_unclassified: list = field(default_factory=list)
    branch_legacy: list = field(default_factory=list)
    # 形态与场景预设不符（2026-11-13 漏 ipd 事故）：四态之外的**独立**证据，不改变 branches 的封闭取值
    branch_preset_mismatch: list = field(default_factory=list)
    note: str = ""

    def to_dict(self):
        # 字段名固定，不随缺失变化；null 也用显式键占位
        return {
            "id": self.id,
            "scope": {"kind": "in-scope", "cards": self.cards},
            "context": {"state": self.context, "error": self.context_error or None},
            "mapping": {"state": self.mapping, "detail": self.mapping_detail or None},
            "branches": {
                "state": self.branches,
                "unclassified": list(self.branch_unclassified),
                "legacy_count": len(self.branch_legacy),
                "legacy": list(self.branch_legacy),
                "preset_mismatch": list(self.branch_preset_mismatch),
            },
            "note": self.note,
        }

    def finding(self):
        if self.context in ("missing", "empty", "malformed"):
            return True
        if self.mapping in ("missing", "keys-missing", "path-absolute"):
            return True
        if self.branch_preset_mismatch:
            return True
        return self.branches in ("missing", "unclassified")


def _cards_of(ws):
    """该工作区在主链上留下的任务卡数量（in-scope 判据的唯一来源）。"""
    return sorted(ws.glob("openspec/changes/*/tasks/cards/*.md"))


def discover(root):
    """候选集 = workspaces/*（排除归档）；in-scope = 至少一张任务卡。"""
    in_scope, skipped = [], []
    for ws in sorted((p for p in root.iterdir() if p.is_dir()), key=lambda p: p.name):
        if ws.name in SKIP_DIRS:
            skipped.append({"id": ws.name, "reason": "archived"})
            continue
        if ws.name in RESERVED_SKIP:
            continue
        cards = _cards_of(ws)
        if not cards:
            skipped.append({"id": ws.name, "reason": "no-cards"})
            continue
        in_scope.append({"id": ws.name, "path": ws, "cards": len(cards)})
    return in_scope, skipped


def context_state(ws):
    """L1 存在性/非空 + L2 YAML 语法；L3 语义本轮不纳入。"""
    path = ws.joinpath(*CONTEXT_REL)
    if not path.is_file():
        return "missing", {}
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return "malformed", {"problem": type(exc).__name__}
    if not text.strip():
        return "empty", {}
    try:
        yaml.safe_load(text)
    except yaml.MarkedYAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        return "malformed", {
            "line": (mark.line + 1) if mark is not None else None,
            "column": (mark.column + 1) if mark is not None else None,
            "problem": str(getattr(exc, "problem", type(exc).__name__))[:120],
        }
    except yaml.YAMLError as exc:
        return "malformed", {"problem": type(exc).__name__}
    return "valid", {}


def branch_state(name):
    """ok / missing / legacy / unclassified —— 四态封闭，不新增 invalid。"""
    if not name:
        return "missing", ""
    try:
        from cli.services import branch_parser

        parsed = branch_parser.parse(name)
    except Exception:  # noqa: BLE001 - 解析器不可用时不猜，落到 unclassified
        parsed = None
    if parsed is not None:
        return "ok", ""
    match = DATE_RE.match(name)
    if match and match.group(1) < BRANCH_RULE_SINCE:
        return "legacy", match.group(1)
    return "unclassified", ""


def branch_preset_mismatch(name):
    """分支形态是否与「需求」场景要求的预设一致；不一致返回原因，一致/不适用返回 ""。

    与 branch_state 的分工：branch_state 只判「名字能否按某个预设解析」（四态封闭），
    本函数判「解析出来的形态是否是本场景应有的形态」——2026-11-13 本需求跟 TR 迭代却
    漏了 ipd 段，plain 名字通过了全部既有校验，故补此交叉校验。
    """
    if not name:
        return ""
    match = DATE_RE.match(name)
    if not match:
        return ""
    try:
        from cli.services import branch_parser

        since = branch_parser.preset_rule_since()
        if not since or match.group(1) < since:
            # 早于生效日（或未配置）：不追溯判定，旧产物按当时规则合规
            return ""
        return branch_parser.check_scenario_preset(name) or ""
    except Exception:  # noqa: BLE001 - 解析器不可用时不猜，视为无证据
        return ""


def mapping_state(ws):
    """必备键 + 相对路径形式；不检查目标路径是否存在。"""
    path = ws / MAPPING_NAME
    if not path.is_file():
        return "missing", {}
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        return "keys-missing", {"unparseable": type(exc).__name__}
    if not isinstance(data, dict):
        return "keys-missing", {"unparseable": "not-a-mapping"}
    available = ((data.get("repository") or {}).get("available") or [])
    keys_missing, path_absolute = {}, []
    for entry in available:
        if not isinstance(entry, dict):
            keys_missing["<non-mapping-entry>"] = list(REQUIRED_KEYS)
            continue
        service = str(entry.get("service") or "?")
        lacking = [key for key in REQUIRED_KEYS if not entry.get(key)]
        if lacking:
            keys_missing[service] = lacking
        if str(entry.get("path") or "").startswith("/"):
            path_absolute.append(service)
    if not ((data.get("specification") or {}).get("reference")):
        keys_missing.setdefault("<workspace>", []).append("specification.reference")
    if keys_missing:
        return "keys-missing", {"keys_missing": keys_missing}
    if path_absolute:
        return "path-absolute", {"path_absolute": sorted(path_absolute)}
    return "ok", {}


def audit_workspace(entry):
    ws = entry["path"]
    context, context_error = context_state(ws)
    mapping, mapping_detail = mapping_state(ws)
    states, unclassified, legacy, mismatches = [], [], [], []
    try:
        data = yaml.safe_load((ws / MAPPING_NAME).read_text(encoding="utf-8")) or {}
        available = ((data.get("repository") or {}).get("available") or [])
    except (OSError, yaml.YAMLError):
        available = []
    for item in available:
        name = str((item or {}).get("dev_branch") or "")
        state, date_part = branch_state(name)
        states.append(state)
        mismatch = branch_preset_mismatch(name)
        if mismatch:
            mismatches.append(mismatch)
        if state == "unclassified":
            unclassified.append(name)
        elif state == "legacy":
            legacy.append(name)
    if not states:
        # 没有任何 available 条目 = 没有可确认的 dev_branch，按 missing 记
        branches = "missing"
    else:
        branches = max(states, key=lambda state: BRANCH_RANK[state])
    note = "branches_from_available=%d" % len(states)
    return WorkspaceResult(
        id=entry["id"],
        cards=entry["cards"],
        context=context,
        context_error=context_error,
        mapping=mapping,
        mapping_detail=mapping_detail,
        branches=branches,
        branch_unclassified=unclassified,
        branch_legacy=legacy,
        branch_preset_mismatch=mismatches,
        note=note,
    )


def audit(root):
    in_scope, skipped = discover(root)
    results = [audit_workspace(entry) for entry in in_scope]
    return results, skipped


def _context_detail(result):
    """只拼 context 自己的证据（YAML 定位），不混入 mapping 的信息。"""
    if result.context != "malformed":
        return ""
    err = result.context_error or {}
    parts = []
    if err.get("line") is not None:
        parts.append("line=%s col=%s" % (err.get("line"), err.get("column")))
    if err.get("problem"):
        parts.append(str(err["problem"]))
    return " (%s)" % " ".join(parts) if parts else ""


def _mapping_detail(result):
    """只拼 mapping 自己的证据（键缺失 / 绝对路径服务名）。"""
    detail = result.mapping_detail or {}
    parts = []
    if result.mapping == "path-absolute":
        parts.append("path_absolute=%s" % ",".join(detail.get("path_absolute") or []))
    if result.mapping == "keys-missing":
        lacking = detail.get("keys_missing") or {}
        if lacking:
            parts.append("keys_missing=%s" % ";".join(
                "%s:%s" % (key, "/".join(lacking[key])) for key in sorted(lacking)))
        if detail.get("unparseable"):
            parts.append("unparseable=%s" % detail["unparseable"])
    return " (%s)" % " ".join(parts) if parts else ""


def render_text(root, results, skipped):
    findings = [item for item in results if item.finding()]
    infos = [item for item in results if item.branch_legacy and not item.finding()]
    lines = [
        "dev-setup audit - %s" % root,
        "in-scope: %d   findings: %d   info: %d   skipped: %d"
        % (len(results), len(findings), len(infos), len(skipped)),
        "",
    ]
    for result in results:
        lines.append(result.id)
        lines.append("  scope      : in-scope (cards=%d)" % result.cards)
        lines.append("  context    : %s%s" % (result.context, _context_detail(result)))
        lines.append("  mapping    : %s%s" % (result.mapping, _mapping_detail(result)))
        lines.append("  branches   : %s" % result.branches)
        if result.branch_unclassified:
            lines.append("  unclassified: %s" % ", ".join(sorted(result.branch_unclassified)))
        if result.branch_preset_mismatch:
            for reason in sorted(result.branch_preset_mismatch):
                lines.append("  preset     : %s" % reason)
        if result.branch_legacy:
            lines.append("  legacy     : %d (pre-rule < %s)"
                         % (len(result.branch_legacy), BRANCH_RULE_SINCE))
        lines.append("  note       : %s" % (result.note or "-"))
        lines.append("")
    for item in skipped:
        lines.append("SKIP  %-28s %s" % (item["id"], item["reason"]))
    return "\n".join(lines).rstrip() + "\n"


def render_json(root, results, skipped):
    payload = {
        "tool": "dev-setup-audit",
        "schema": 1,
        "workspace_root": str(root),
        "workspaces": [result.to_dict() for result in results],
        "skipped": skipped,
        "summary": {
            "in_scope": len(results),
            "findings": len([item for item in results if item.finding()]),
            "skipped": len(skipped),
        },
    }
    return json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="dev-setup artifact audit (read-only, warn-only, exit 0)")
    parser.add_argument("--workspace-root", default=None,
                        help="workspace root (default: runtime_state.workspace_root())")
    parser.add_argument("--json", action="store_true", help="emit JSON instead of text")
    args = parser.parse_args(argv)

    if args.workspace_root:
        root = Path(args.workspace_root)
    else:
        from runtime_state import workspace_root

        root = workspace_root()
    root = root / "workspaces" if (root / "workspaces").is_dir() else root
    if not root.is_dir():
        print("dev-setup audit: workspace root not found: %s" % root, file=sys.stderr)
        return 0

    results, skipped = audit(root)
    sys.stdout.write(render_json(root, results, skipped) if args.json
                     else render_text(root, results, skipped))
    # 诊断结果不影响退出码：本工具不是门禁
    return 0


if __name__ == "__main__":
    sys.exit(main())
