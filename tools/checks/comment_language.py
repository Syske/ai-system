"""Shared Rule 2 detector for Python code comments."""

import re

CJK_RE = re.compile(r"[\u4e00-\u9fff]")
WORKFLOW_KEYWORD_RE = re.compile(
    r"^(Purpose|Runtime|Preconditions|Inputs|Context|Outputs|"
    r"Exit Criteria|Next|Trigger|Stopping Conditions|Steps|Guardrails|Workflow)\b"
)
SELF_SCAN_BOUNDARY = "# 自检兼容边界：保留 repo-lint.py 历史 Rule 2 告警面；提交门禁仍检查后续新增行。"
HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def english_comment_lines(text, preserve_legacy_self_scan=False):
    """Return (line number, body) for comments flagged by LANGUAGE Rule 2."""
    found = []
    in_triple = None
    for number, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if preserve_legacy_self_scan and stripped == SELF_SCAN_BOUNDARY:
            break
        if in_triple:
            if line.count(in_triple) % 2 == 1:
                in_triple = None
            continue
        for quote in ('"""', chr(39) * 3):
            if quote in line and line.count(quote) % 2 == 1:
                in_triple = quote
                break
        if in_triple or not stripped.startswith("#"):
            continue
        if stripped.startswith(("#!/", "# -*-", "# coding", "# ---", "# ==", "# ▸", "# ─")):
            continue
        body = stripped.lstrip("#").strip()
        if not body or CJK_RE.search(body):
            continue
        if re.match(r"^[a-z]+\)?:?\s*$", body) or len(body) < 4:
            continue
        if re.match(r"^(noqa|type|pragma|region|endregion|TODO|FIXME|XXX)[: ]", body, re.IGNORECASE):
            continue
        if WORKFLOW_KEYWORD_RE.match(body):
            continue
        found.append((number, body))
    return found


def added_line_numbers(diff_text):
    """Parse new-side line numbers from a unified diff with zero context."""
    added = set()
    for line in diff_text.splitlines():
        match = HUNK_RE.match(line)
        if not match:
            continue
        start = int(match.group(3))
        count = int(match.group(4) or 1)
        added.update(range(start, start + count))
    return added
