r"""Audit proposals / open action items + enforce proposal-policy gates.

Scans ai-system/reports/ for:

1. Proposal files (P*.md): validates `Status`, consistency with Review Log /
   Implementation Record, and index (PROPOSALS.md) sync per
   governance/policies/proposal-policy.md.
2. Open action items: `- [ ]` checkboxes in MAINTENANCE-* / P* files (live
   leftover sources), excluding historical analysis/migration checklist
   templates.
3. Issues registry (reports/ISSUES.md): mechanically counts unclosed issues by
   status per governance/policies/issue-policy.md (P88 ruling ④, 2026-10-14).
   Report-only — the count never participates in the exit verdict and is not
   comparable with proposal counts / gate results / severity.

Gate failures (ERROR) break check.py; leftover proposals / open items are
WARN for the maintenance report.

Usage:
    python tools/proposal-audit.py               # audit (exit 1 on leftover/gate fail)
    python tools/proposal-audit.py --json        # JSON output
    python tools/proposal-audit.py --refresh-index  # rewrite PROPOSALS.md index
"""

import argparse
import json
import re
import sys
from datetime import date, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

VALID_STATUSES = {
    "proposed",
    "approved",
    "rejected",
    "implemented",
    "archived",
}

CLOSED_STATUSES = {
    "approved",
    "implemented",
    "rejected",
    "archived",
}

STATUS_LINE = re.compile(
    r"^\|\s*Status\s*\|\s*\*\*(.+?)\*\*",
    re.MULTILINE
)

CREATED_LINE = re.compile(
    r"^\|\s*Created\s*\|\s*([^|]+)",
    re.MULTILINE
)

TITLE_LINE = re.compile(
    r"^# Change Proposal:\s*(?:P\d+|S\d+)\s*[—-]\s*(.+)$",
    re.MULTILINE
)

REVIEW_LOG = re.compile(
    r"^\| User.*?\|\s*\*\*(.+?)\*\*",
    re.MULTILINE
)

IMPL_RECORD = re.compile(r"^## Implementation Record", re.MULTILINE)

# 注意：字符类用 [ \t]，不可用 \s —— \s 含 \n，会让 `^\s*` 吞掉**前导空行**，
# 致使 text[m.start():].splitlines()[0] 取到空串、开放项文本丢失（2026-09-21 修复）。
OPEN_TODO = re.compile(r"^[ \t]*-[ \t]*\[[ \t]*\][ \t]*(?P<text>.*)$", re.MULTILINE)

# proposal-policy §1.2（2026-10-13 生效）：提案须含外部实践调研。
# 判定式刻意宽松 —— 只认「有 §3.1 小节且小节非空」这一个机械事实，**不**去解析内容质量：
# 「有出处 / 有取舍 / 有映射」三条判据由评审在 §3 step 4 把关。
# 门禁只能证明「写了」，不能证明「写对了」；把它说成后者即门禁越权。
# 确无外部对应实践者，允许在该节写明原因（§1.2.3）—— 内容非空即可，不判其真假。
EXTERNAL_REF_HEAD = re.compile(r"^##+[ \t]*3\.1\b[^\n]*\n", re.MULTILINE)
NEXT_TOP_HEADING = re.compile(r"^##[ \t]+(?!#)", re.MULTILINE)
CREATED_LINE = re.compile(r"^\|\s*Created\s*\|\s*(\d{4})-(\d{2})-(\d{2})", re.MULTILINE)

# 生效日：此前的存量提案不追溯（proposal-policy §1.2.5）。
EXTERNAL_REF_EFFECTIVE = (2026, 10, 13)

# P88 Issue 注册表（issue-policy §2/§3，2026-10-14）：未关闭计数与清单是
# 报告增强（裁定④），**非门禁** —— 数量 >0 不影响 exit 判定，也刻意不与
# 提案计数 / Gate 结果 / 严重程度做任何比较。
# 条目头 `## ISSUE-<YYYYMMDD>-<NN> — <symptom>`；状态取条目内 `| Status | x |` 行。
ISSUE_HEAD = re.compile(
    r"^## (ISSUE-\d{8}-\d{2})\s*(?:[—-]\s*(.*))?$",
    re.MULTILINE
)
ISSUE_STATUS_LINE = re.compile(
    r"^\|\s*Status\s*\|\s*([^|]+?)\s*\|",
    re.MULTILINE
)

# 终态集合（issue-policy §3 状态机）：fixed / wontfix / duplicate 为已关闭。
ISSUE_CLOSED_STATUSES = {"fixed", "wontfix", "duplicate"}

# Status 合法词表（issue-policy §2 已冻结）。与提案侧的 VALID_STATUSES 不同：
# 两者是不同记录类型的词表，不构成重复定义。非法值不得静默按未关闭统计，
# 也不得自动纠正为 open（W3-B）。
ISSUE_STATUS_VOCAB = {
    "open",
    "triaged",
    "fixing",
    "fixed",
    "wontfix",
    "duplicate",
}

# P106（2026-12-18 授权实施）：待决聚合只读投影（仅读既有源、不写登记；无阈值判断/提醒语义）
PENDING_MARKER = "待裁定"
PENDING_OVER_DAYS = 21
PENDING_SNAPSHOT_NAME = "pending-snapshots.jsonl"

def _ymd(y, m, d):
    try:
        return date(int(y), int(m), int(d))
    except ValueError:
        return None

def _parse_date(text):
    m = CREATED_LINE.search(text)
    return _ymd(m.group(1), m.group(2), m.group(3)) if m else None

def _issue_date(issue_id):
    m = re.match(r"ISSUE-(\d{4})(\d{2})(\d{2})-", issue_id or "")
    return _ymd(m.group(1), m.group(2), m.group(3)) if m else None

def _metrics_dir():
    try:
        if str(HERE) not in sys.path:
            sys.path.insert(0, str(HERE))
        import runtime_state
        return runtime_state.metrics_dir(ROOT)
    except Exception:
        return ROOT.parent / "metrics"

def aggregate_pending(proposals, open_items, issues, file_created=None, today=None):
    """P106 待决聚合只读投影 → (快照 dict, warnings)；缺 Created 入小计不入最老。"""
    today = today or date.today()
    file_created = file_created or {}
    by_source = {"open_proposals": 0, "pending_markers": 0, "open_items": 0, "open_issues": "n/a"}
    items, unknown = [], set()

    def _add(source, ref, created, n=1, warn=False):
        by_source[source] += n
        if created is None:
            if warn:
                unknown.add(ref)
            return
        items.extend(((today - created).days, source, ref) for _ in range(n))

    for p in proposals:
        if p["status"].lower() in CLOSED_STATUSES:
            continue
        created = date.fromisoformat(p["created"]) if p.get("created") else None
        _add("open_proposals", p["file"], created, warn=True)
        markers = p.get("pending_markers", 0)
        if markers:
            _add("pending_markers", p["file"], created, markers, warn=True)
    for o in open_items:
        _add("open_items", o["file"], file_created.get(o["file"]),
             warn=o["file"].startswith("proposals/"))
    if issues:
        by_source["open_issues"] = 0
        for i in issues:
            if i["status"] in ISSUE_CLOSED_STATUSES:
                continue
            by_source["open_issues"] += 1
            d = _issue_date(i["id"])
            if d is None:
                unknown.add(i["id"])
            else:
                items.append(((today - d).days, "open_issue", i["id"]))
    warnings = [f"{ref}: missing Created; pending age unknown (excluded from oldest/over_21d)"
                for ref in sorted(unknown)]
    total = sum(v for v in by_source.values() if isinstance(v, int))
    oldest_item, oldest_days = None, 0
    if items:
        days, source, ref = sorted(items, key=lambda x: (-x[0], x[1], x[2]))[0]
        oldest_item, oldest_days = f"{source}:{ref}", days
    aggregate = {
        "ts": datetime.now().astimezone().isoformat(timespec="seconds"),
        "total": total, "by_source": by_source,
        "oldest_item": oldest_item, "oldest_days": oldest_days,
        "over_21d": sum(1 for d, _, _ in items if d > PENDING_OVER_DAYS)}
    return aggregate, warnings

def format_pending(aggregate, previous_total=None):
    """聚合表文本行；heuristic 零值按口径明示。"""
    bs = aggregate["by_source"]
    markers = bs["pending_markers"]
    marker_text = f"{markers}(heuristic)" if markers else "0(字面无标记,不含语义待决)"
    oldest = (f"{aggregate['oldest_item']} ({aggregate['oldest_days']}d)" if aggregate["oldest_item"] else "(none)")
    delta = ("首期无趋势" if previous_total is None else f"{aggregate['total'] - previous_total:+d}")
    return [
        "PENDING AGGREGATE (read-only projection; heuristic markers labelled):",
        f"  total: {aggregate['total']}",
        f"  by_source: open_proposals={bs['open_proposals']}  "
        f"pending_markers={marker_text}  open_items={bs['open_items']}  "
        f"open_issues={bs['open_issues']}",
        f"  oldest: {oldest}",
        f"  over_21d: {aggregate['over_21d']}",
        f"  delta_vs_last_snapshot: {delta}",
    ]

def _last_snapshot_total(path):
    if not path.exists():
        return None
    try:
        lines = [l for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    except OSError:
        return None
    for line in reversed(lines):
        try:
            prev = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(prev, dict) and isinstance(prev.get("total"), int):
            return prev["total"]
    return None

def write_pending_snapshot(aggregate, metrics_dir=None):
    """append 快照行；写失败返回 WARN 文本（不抛、不阻断）。"""
    target = Path(metrics_dir or _metrics_dir()) / PENDING_SNAPSHOT_NAME
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(aggregate, ensure_ascii=False) + "\n")
    except OSError as exc:
        return f"pending snapshot write failed ({target}): {exc}"
    return None

def _has_external_ref(text):
    """True when a §3.1 heading exists and its body is non-empty."""

    m = EXTERNAL_REF_HEAD.search(text)

    if not m:
        return False

    rest = text[m.end():]
    nxt = NEXT_TOP_HEADING.search(rest)

    body = rest[:nxt.start()] if nxt else rest

    return bool(body.strip())


def _status(text):

    m = STATUS_LINE.search(text)

    return m.group(1).strip() if m else None


def scan_issues(path=None):
    """机械解析 Issue 注册表（默认 reports/ISSUES.md），返回 {id, title, status}。

    纯解析：不做去重、不判处置、不参与任何 Gate 判定（issue-policy §8）；
    status 为 None 表示条目缺 Status 字段，按未关闭列出（以 '?' 呈现）。
    """

    registry = (ROOT / "reports" / "ISSUES.md") if path is None else Path(path)

    if not registry.exists():
        return []

    text = registry.read_text(encoding="utf-8", errors="ignore")

    heads = list(ISSUE_HEAD.finditer(text))

    issues = []

    for i, m in enumerate(heads):

        body = (
            text[m.end():heads[i + 1].start()]
            if i + 1 < len(heads)
            else text[m.end():]
        )

        sm = ISSUE_STATUS_LINE.search(body)

        issues.append({
            "id": m.group(1),
            "title": (m.group(2) or "").strip(),
            "status": sm.group(1).strip().lower() if sm else None,
        })

    return issues


def _invalid_issue_statuses(issues):
    """返回 [(id, status)] —— Status 非空但不在冻结词表内者。

    空/缺失（``None``）**不**进入本集合：既有行为把它呈现为 ``?`` 且不计
    error（P88 裁定④），本校验不改变它，也绝不把缺失当作合法值。
    规范化沿用 ``scan_issues`` 的 ``.strip().lower()``，不做额外 Markdown 解析。
    """

    return [
        (i["id"], i["status"])
        for i in issues
        if i["status"] is not None and i["status"] not in ISSUE_STATUS_VOCAB
    ]


def audit():
    """Return audit dict: proposals (with gate findings) + open_items."""

    reports = ROOT / "reports"

    proposals = []
    errors = []
    warnings = []

    for p in sorted(reports.rglob("P*.md")):

        if p.name == "PROPOSALS.md":
            continue

        text = p.read_text(encoding="utf-8", errors="ignore")

        status = _status(text)

        if status is None:

            errors.append(f"{p.relative_to(reports).as_posix()}: missing Status field")

            continue

        if status.lower() not in VALID_STATUSES:

            errors.append(
                f"{p.relative_to(reports).as_posix()}: invalid Status '{status}'"
            )

        review = REVIEW_LOG.search(text)

        has_review_approved = bool(
            review
            and "approved" in review.group(1).lower()
        )

        has_impl = bool(IMPL_RECORD.search(text))

        # proposal-policy §1.2：Created ≥ 生效日的提案须有 §3.1 外部实践调研。
        # 只产出 WARN，不产出 ERROR（§1.2.5 分阶段收紧）。
        created = CREATED_LINE.search(text)

        if created and tuple(
            int(created.group(i)) for i in (1, 2, 3)
        ) >= EXTERNAL_REF_EFFECTIVE:

            if not _has_external_ref(text):
                warnings.append(
                    f"{p.relative_to(reports).as_posix()}: filed on/after {EXTERNAL_REF_EFFECTIVE[0]}-"
                    f"{EXTERNAL_REF_EFFECTIVE[1]:02d}-{EXTERNAL_REF_EFFECTIVE[2]:02d} "
                    f"but no §3.1 external-practice reference "
                    f"(proposal-policy §1.2; if genuinely none applies, "
                    f"state why explicitly)"
                )

        if (
            status.lower() == "approved"
            and not has_review_approved
        ):
            warnings.append(
                f"{p.relative_to(reports).as_posix()}: Status Approved but Review Log has no Approved"
            )

        if (
            status.lower() == "implemented"
            and not has_impl
        ):
            errors.append(
                f"{p.relative_to(reports).as_posix()}: Status Implemented but no Implementation Record"
            )

        created_dt = _parse_date(text)
        proposals.append({
            "file": p.relative_to(reports).as_posix(),
            "status": status,
            "created": created_dt.isoformat() if created_dt else None,
            "pending_markers": text.count(PENDING_MARKER),
        })

    open_items = []
    file_created = {}

    for p in sorted(reports.rglob("*.md")):

        if not (
            p.name.startswith("MAINTENANCE-")
            or p.name.startswith("P")
        ):
            continue

        # R4：索引文件本身不是提案（PROPOSALS.md 也以 P 开头）
        if p.name == "PROPOSALS.md":
            continue

        text = p.read_text(encoding="utf-8", errors="ignore")
        rel = p.relative_to(reports).as_posix()
        file_created[rel] = _parse_date(text)

        for m in OPEN_TODO.finditer(text):

            open_items.append({
                "file": p.relative_to(reports).as_posix(),
                "line": text[:m.start()].count("\n") + 1,
                "item": m.group("text").strip(),
            })

    # 报告索引纪律（proposal-policy §6）：reports/ 下每个报告 .md 必须登记
    # 到 reports/README.md；索引文件本身豁免（README / PROPOSALS / ISSUES）。
    index_path = reports / "README.md"
    if index_path.exists():
        index_text = index_path.read_text(encoding="utf-8", errors="ignore")
        index_entries = []
        for category in ("analysis", "skill-sources"):
            directory = reports / category
            if directory.is_dir():
                index_entries.extend(
                    child.relative_to(reports).as_posix()
                    for child in sorted(directory.iterdir())
                    if child.is_dir()
                )
        for category in (
            "proposals", "maintenance", "assessments", "incidents",
            "migrations", "decisions", "standards",
        ):
            directory = reports / category
            if directory.is_dir():
                index_entries.extend(
                    child.relative_to(reports).as_posix()
                    for child in sorted(directory.iterdir())
                    if child.is_file() and child.suffix.lower() == ".md"
                )
        for rel in index_entries:
            if rel not in index_text:
                warnings.append(
                    f"{rel}: not registered in reports/README.md index "
                    f"(proposal-policy §6)"
                )

    issues = scan_issues()

    # W3-B：非法 Status 是数据格式违规，不是数量指标 —— 走 errors 通道，
    # 由 check_proposal_audit 转成 Checker.error()。未关闭数量仍不影响退出码。
    for issue_id, status in _invalid_issue_statuses(issues):
        errors.append(
            f"ISSUES.md: {issue_id} has invalid Status '{status}'"
        )

    pending, pending_warnings = aggregate_pending(proposals, open_items, issues, file_created)
    warnings.extend(pending_warnings)

    return {
        "proposals": proposals,
        "open_items": open_items,
        "issues": issues,
        "pending": pending,
        "errors": errors,
        "warnings": warnings,
    }


def refresh_index():
    """Rewrite reports/PROPOSALS.md index table from P*.md Status fields."""

    reports = ROOT / "reports"

    rows = []

    for p in sorted(reports.rglob("P*.md")):

        if p.name == "PROPOSALS.md":
            continue

        text = p.read_text(encoding="utf-8", errors="ignore")

        status = _status(text) or "Proposed"

        created = ""
        cm = CREATED_LINE.search(text)
        if cm:
            created = cm.group(1).strip()

        title = ""
        tm = TITLE_LINE.search(text)
        if tm:
            title = tm.group(1).strip()

        rows.append((status, title, created, p.relative_to(reports).as_posix()))

    header = (
        "| 状态 | 提案 | 创建 | 文件 |\n"
        "|---|---|---|---|\n"
    )

    body = "".join(
        f"| {status} | {title} | {created} | `{name}` |\n"
        for status, title, created, name in rows
    )

    index = reports / "PROPOSALS.md"

    if index.exists():

        text = index.read_text(encoding="utf-8")

        marker = re.compile(
            r"## 提案清单\n.*?\n(?=\n## 当前遗留|\Z)",
            re.DOTALL
        )

        if marker.search(text):

            text = marker.sub(
                "## 提案清单\n\n" + header + body,
                text,
                count=1
            )

        else:

            text = text.rstrip() + "\n\n## 提案清单\n\n" + header + body + "\n"

    else:

        text = (
            "# Proposals Index\n\n"
            "## 提案清单\n\n" + header + body + "\n"
        )

    index.write_text(text, encoding="utf-8")

    print(f"index refreshed: {index} ({len(rows)} proposals)")

    return rows


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--json",
        action="store_true"
    )

    parser.add_argument(
        "--refresh-index",
        action="store_true"
    )

    args = parser.parse_args()

    if args.refresh_index:

        refresh_index()

        return 0

    result = audit()

    if args.json:

        print(json.dumps(result, ensure_ascii=False, indent=2))

        return 0

    # P106：快照 append 仓外 metrics/（写失败只 WARN，不阻断主流程）
    prev_total = _last_snapshot_total(_metrics_dir() / PENDING_SNAPSHOT_NAME)
    snap_warn = write_pending_snapshot(result["pending"])
    if snap_warn:
        result["warnings"].append(snap_warn)

    proposals = result["proposals"]
    open_items = result["open_items"]
    issues = result["issues"]
    errors = result["errors"]
    warnings = result["warnings"]

    print(f"reports/ scanned: {len(list((ROOT / 'reports').rglob('*.md')))} files")
    print()

    print(f"GATE ERRORS ({len(errors)}):")

    for e in errors:
        print(f"  ERROR {e}")

    if not errors:
        print("  (none)")

    print()

    print(f"GATE WARNINGS ({len(warnings)}):")

    for w in warnings:
        print(f"  WARN {w}")

    if not warnings:
        print("  (none)")

    print()

    open_proposals = [
        p for p in proposals
        if p["status"].lower() not in CLOSED_STATUSES
    ]

    print(f"PROPOSALS NOT CLOSED ({len(open_proposals)}):")

    for p in open_proposals:
        print(f"  {p['file']}: status={p['status']}")

    if open_proposals:
        counts = {}
        for p in open_proposals:
            counts[p["status"]] = counts.get(p["status"], 0) + 1
        print("  by status: " + ", ".join(
            f"{s}={counts[s]}" for s in sorted(counts)))

    print()

    print(f"OPEN ACTION ITEMS ({len(open_items)}):")

    for o in open_items[:15]:
        print(f"  {o['file']}:{o['line']}  {o['item']}")

    if len(open_items) > 15:
        print(f"  ... +{len(open_items) - 15} more")

    print()

    # P88 裁定④（2026-10-14）：Issue 未关闭计数 —— 报告增强，非门禁。
    # 机械计算（scan_issues），数量 >0 不判失败；与提案计数/Gate 结果互不引用。
    open_issues = [
        i for i in issues
        if i["status"] not in ISSUE_CLOSED_STATUSES
    ]

    print(f"ISSUES NOT CLOSED ({len(open_issues)}):")

    if open_issues:
        for i in open_issues:
            print(f"  {i['id']}: status={i['status'] or '?'}  {i['title']}")
        counts = {}
        for i in open_issues:
            key = i["status"] or "?"
            counts[key] = counts.get(key, 0) + 1
        print("  by status: " + ", ".join(
            f"{k}={counts[k]}" for k in sorted(counts)))
    else:
        print("  (none)")

    print()

    for line in format_pending(result["pending"], prev_total):
        print(line)

    print()

    leftover = any(
        p["status"].lower() not in CLOSED_STATUSES
        for p in proposals
    )

    if errors:

        print(f"FAIL: {len(errors)} gate error(s).")

        return 1

    if leftover or open_items:

        print("Leftover proposals / open items found — evaluate before finishing.")

        return 1

    print("OK: no gate errors; no leftover proposals or open action items.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
