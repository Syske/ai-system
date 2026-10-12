r"""Audit proposals / open action items + enforce proposal-policy gates.

Scans ai-system/reports/ for:

1. Proposal files (P*.md): validates `Status`, consistency with Review Log /
   Implementation Record, and index (PROPOSALS.md) sync per
   governance/policies/proposal-policy.md.
2. Open action items: `- [ ]` checkboxes in MAINTENANCE-* / P* files (live
   leftover sources), excluding historical analysis/migration checklist
   templates.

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


def audit():
    """Return audit dict: proposals (with gate findings) + open_items."""

    reports = ROOT / "reports"

    proposals = []
    errors = []
    warnings = []

    for p in sorted(reports.glob("P*.md")):

        if p.name == "PROPOSALS.md":
            continue

        text = p.read_text(encoding="utf-8", errors="ignore")

        status = _status(text)

        if status is None:

            errors.append(f"{p.name}: missing Status field")

            continue

        if status.lower() not in VALID_STATUSES:

            errors.append(
                f"{p.name}: invalid Status '{status}'"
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
                    f"{p.name}: filed on/after {EXTERNAL_REF_EFFECTIVE[0]}-"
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
                f"{p.name}: Status Approved but Review Log has no Approved"
            )

        if (
            status.lower() == "implemented"
            and not has_impl
        ):
            errors.append(
                f"{p.name}: Status Implemented but no Implementation Record"
            )

        proposals.append({
            "file": p.name,
            "status": status,
        })

    open_items = []

    for p in sorted(reports.glob("*.md")):

        if not (
            p.name.startswith("MAINTENANCE-")
            or p.name.startswith("P")
        ):
            continue

        # R4：索引文件本身不是提案（PROPOSALS.md 也以 P 开头）
        if p.name == "PROPOSALS.md":
            continue

        text = p.read_text(encoding="utf-8", errors="ignore")

        for m in OPEN_TODO.finditer(text):

            open_items.append({
                "file": p.name,
                "line": text[:m.start()].count("\n") + 1,
                "item": m.group("text").strip(),
            })

    # 报告索引纪律（proposal-policy §6）：reports/ 下每个报告 .md 必须登记
    # 到 reports/README.md；索引文件本身豁免。
    index_path = reports / "README.md"
    if index_path.exists():
        index_text = index_path.read_text(encoding="utf-8", errors="ignore")
        for p in sorted(reports.glob("*.md")):
            if p.name in ("README.md", "PROPOSALS.md"):
                continue
            if p.name not in index_text:
                warnings.append(
                    f"{p.name}: not registered in reports/README.md index "
                    f"(proposal-policy §6)"
                )

    return {
        "proposals": proposals,
        "open_items": open_items,
        "errors": errors,
        "warnings": warnings,
    }


def refresh_index():
    """Rewrite reports/PROPOSALS.md index table from P*.md Status fields."""

    reports = ROOT / "reports"

    rows = []

    for p in sorted(reports.glob("P*.md")):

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

        rows.append((status, title, created, p.name))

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

    proposals = result["proposals"]
    open_items = result["open_items"]
    errors = result["errors"]
    warnings = result["warnings"]

    print(f"reports/ scanned: {len(list((ROOT / 'reports').glob('*.md')))} files")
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

    print(f"PROPOSALS NOT CLOSED ({sum(1 for p in proposals if p['status'].lower() not in CLOSED_STATUSES)}):")

    for p in proposals:

        if p["status"].lower() not in CLOSED_STATUSES:
            print(f"  {p['file']}: status={p['status']}")

    print()

    print(f"OPEN ACTION ITEMS ({len(open_items)}):")

    for o in open_items[:15]:
        print(f"  {o['file']}:{o['line']}  {o['item']}")

    if len(open_items) > 15:
        print(f"  ... +{len(open_items) - 15} more")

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
