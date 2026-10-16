"""Identity desensitization gate — tracked artifacts must not name the machine.

ai-desensitize: allow-file

Tracked files are deliverables: they are shared, mirrored, and may be published
(external blind review, public posting). A concrete host name or user name
re-introduces machine identity even when the repository remote is generic, so
each belongs behind a placeholder:

    host name -> <machine-id>     (existing convention: metrics/by-machine/<machine-id>/)
    user name -> <user>           (paths: /home/<user>, /mnt/c/Users/<user>)

Rationale source: the external-blind-review hygiene rule already stated in
`reports/assessments/EXTERNAL-BLIND-REVIEW-2026-09-21.md` and
`reports/proposals/P61-EXTERNAL-BLIND-REVIEW-AS-MAINTENANCE.md` — a package or
published artifact must not carry the repository remote address *or the machine
user name*. Until now that rule had no machine execution; this gate supplies it.

Two deliberate limits:

1. Detection is local and shape-based, not an exhaustive identity registry.
   D1/D3 know only the machine this gate runs on (`platform.node()` /
   `getpass.getuser()`); D2 matches OS-default hostname shapes so a report
   written on another machine of the same class is still caught. This stops the
   realistic leak -- a report naming the machine it was written on -- and claims
   nothing beyond that.

2. A single severity level (ERROR). There is no "looks like identity but is
   legitimate" middle state: the fix is always a placeholder, and the
   placeholders are already the repository convention.

The module carries its own detector literals, so it necessarily matches itself;
`ai-desensitize: allow-file` above is explicit and greppable, never inferred
(same mechanism as ai-secret-scan).
"""

import getpass
import os
import platform
import re
import subprocess
from pathlib import Path

from .base import ROOT

MARKER_LINE = "ai-desensitize: allow"
MARKER_FILE = "ai-desensitize: allow-file"

EXCLUDED_PREFIXES = (
    ".git/",
    "__pycache__/",
    "node_modules/",
    ".venv/",
    "build/",
    "dist/",
)

SCAN_SUFFIXES = (
    ".md", ".py", ".yaml", ".yml", ".json", ".toml", ".cfg", ".ini",
    ".sh", ".bash", ".txt",
)

# 过于通用的名字不构成证据：标记它们只会制造噪声，而非安全。
GENERIC_USERS = frozenset({
    "", "root", "user", "admin", "administrator", "runner", "unknown",
    "nobody", "system", "ci", "builder",
})

GENERIC_NODES = frozenset({
    "", "localhost", "unknown-host", "localhost.localdomain", "host",
})

# OS 默认主机名形态（Windows 自动命名）。刻意按形态匹配：覆盖的是这一类，
# 而不只是某一台机器。
DEFAULT_HOST_RE = re.compile(r"\b(?:LAPTOP|DESKTOP|PC)-[A-Z0-9]{5,}\b")


def identity():
    """Return (user, node) for the machine this gate runs on."""

    try:
        user = getpass.getuser()
    except Exception:
        user = os.environ.get("USER") or os.environ.get("USERNAME") or ""

    return user.strip(), (platform.node() or "").strip()


def _rules():
    """[(rule_id, regex, category)]; rules whose identity is generic are omitted."""

    user, node = identity()

    out = []

    if node and node.lower() not in GENERIC_NODES:
        out.append((
            "D1",
            re.compile(r"\b" + re.escape(node) + r"\b", re.IGNORECASE),
            "local-hostname",
        ))

    out.append(("D2", DEFAULT_HOST_RE, "default-hostname-shape"))

    if user and user.lower() not in GENERIC_USERS:
        out.append((
            "D3",
            re.compile(r"\b" + re.escape(user) + r"\b", re.IGNORECASE),
            "local-username",
        ))

    return out


def _mask(line):
    """Replace every identity token with its placeholder, for safe echoing.

    The gate's own output must not re-introduce the identity it reports.
    """

    user, node = identity()
    s = line

    if node:
        s = re.sub(r"\b" + re.escape(node) + r"\b", "<machine-id>", s,
                   flags=re.IGNORECASE)

    s = DEFAULT_HOST_RE.sub("<machine-id>", s)

    if user and user.lower() not in GENERIC_USERS:
        s = re.sub(r"\b" + re.escape(user) + r"\b", "<user>", s,
                   flags=re.IGNORECASE)

    return s


def _is_excluded(rel):
    return rel.startswith(EXCLUDED_PREFIXES)


def _tracked_rels():
    """Rel paths git tracks. None when git is unavailable or not a repo."""

    r = subprocess.run(
        ["git", "ls-files"], cwd=ROOT, capture_output=True, text=True,
    )

    if r.returncode != 0:
        return None

    return {line for line in r.stdout.splitlines() if line}


def _candidates(files):
    if files is not None:
        out = []
        for f in files:
            p = Path(f)
            if not p.is_absolute():
                p = ROOT / p
            out.append(p)
        return out

    tracked = _tracked_rels()

    out = []
    for p in ROOT.rglob("*"):
        if not p.is_file() or p.suffix not in SCAN_SUFFIXES:
            continue
        if ".git" in p.parts or "__pycache__" in p.parts:
            continue
        if "node_modules" in p.parts or ".venv" in p.parts:
            continue
        if tracked is not None:
            try:
                rel = p.relative_to(ROOT).as_posix()
            except ValueError:
                continue
            if rel not in tracked:
                continue
        out.append(p)
    return sorted(out)


def _header_allows(text):
    """True when the file carries an explicit whole-file allow marker."""

    head = "\n".join(text.splitlines()[:20])
    return MARKER_FILE in head


def _line_allows(line):
    return MARKER_LINE in line


def findings(files=None):
    """Return [(rel, line_no, rule_id, category, masked_excerpt)].

    Single source, shared by check.py (full tracked scan) and the pre-commit
    gate (staged subset) — mirrors `checks.secret_scan.findings`.
    """

    rules = _rules()
    out = []

    for p in _candidates(files):

        try:
            rel = p.relative_to(ROOT).as_posix()
        except ValueError:
            rel = p.as_posix()

        if _is_excluded(rel):
            continue

        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue

        if _header_allows(text):
            continue

        for idx, line in enumerate(text.splitlines(), 1):
            if _line_allows(line):
                continue
            for rid, rx, cat in rules:
                if rx.search(line):
                    out.append((rel, idx, rid, cat, _mask(line)))
                    break

    return out


def check_desensitize(c, files=None):
    """Tracked content must not name the machine it was written on."""

    for rel, line, rid, cat, excerpt in findings(files):

        loc = f"{rel}:{line}" if line else rel

        c.error(
            f"desensitize {loc}: {rid} {cat} — machine identity in tracked "
            f"content; use <machine-id> / <user> — {excerpt.strip()[:120]}"
        )