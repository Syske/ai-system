"""Issue pointer reference frame check (P91 §9).

`reports/ISSUES.md` source/evidence pointers must resolve under the
unified ai-workspace root frame, and code evidence must carry a checkout
locator. This module executes only the frozen rules (P91 §9.1 four
states, §9.3 command boundary); it must not invent detection rules
(boundary 1: contract before implementation).

Graded output (P91 §9.1(b)):
- complete = repository + commit -> verified in the declared repo's
  checkout context; failure -> ERROR (unverifiable commit)
- transitional = repository + worktree/branch, no commit -> WARN
- insufficient = code evidence identifiable, repository missing -> WARN
- violation (internal frame / path not found / disallowed form) -> ERROR

Uncovered (fields with no pointers) and undecidable (unclassifiable /
environment not verifiable) are separate diagnostic counts; they are
never mapped to error/warn values (P91 §9.1(d), §9.3(b)).

Q4 boundary (P91 §9.3(a)): command text is not a pointer; only
backticked candidates enter path resolution; annotation and path
resolution are independent checks; no content-authenticity auditing.
"""

import re
import subprocess
from pathlib import Path

from .base import ROOT

ROOT_FRAME_PREFIXES = (
    "ai-system/",
    "workspaces/",
    "outputs/",
    "logs/",
    "projects/",
    "repositories/",
)

# 单 token 反引号串以这些目录名开头 = 缺 `ai-system/` 根帧前缀（P91 §9.3(b)）。
INTERNAL_TOP_DIRS = (
    "reports/", "templates/", "workflows/", "cli/", "tools/",
    "governance/", "config/", "skills/", "loaders/", "rfc/",
)

ANNOTATIONS = {
    "仓库": "repository", "repository": "repository", "repo": "repository",
    "worktree": "worktree", "工作树": "worktree",
    "分支": "branch", "branch": "branch",
    "提交": "commit", "commit": "commit",
}

BACKTICK = re.compile(r"`([^`\n]+)`")
ANCHOR = re.compile(r":\d+(?:,\d+)?$")
WORD_TAIL = re.compile(r"([A-Za-z\u4e00-\u9fff]+)\s*$")
WORD_HEAD = re.compile(r"\s*([A-Za-z\u4e00-\u9fff]+)")
# 7–40 位十六进制；纯数字串视为编号而非提交号（假阳性围栏）。
COMMIT_RE = re.compile(r"^(?=.*[a-f])[0-9a-f]{7,40}$")
PLACEHOLDER_CHARS = ("{", "}", "*", "$", "<", ">")
DRIVE_RE = re.compile(r"^[A-Za-z]:[\\/]")

RECORD_HEAD = re.compile(r"^##\s+(ISSUE-\d{8}-\d{2})\b")
FIELD_ROW = re.compile(r"^\|\s*([A-Za-z ]+?)\s*\|(.*)\|\s*$")


def _parse_records(text):
    """Extract (id, [(field, value)]) for source/evidence rows."""

    records = []
    current = None
    for line in text.splitlines():
        head = RECORD_HEAD.match(line)
        if head:
            current = {"id": head.group(1), "fields": []}
            records.append(current)
            continue
        if current is None:
            continue
        row = FIELD_ROW.match(line)
        if row and row.group(1).strip().lower() in ("source", "evidence"):
            current["fields"].append(
                (row.group(1).strip().lower(), row.group(2).strip())
            )
    return records


def _new_agg():
    return {
        "candidates": 0,
        "root_paths": [],
        "relative": [],
        "repos": [],
        "worktrees": [],
        "branches": [],
        "commits": [],
    }


def _has_placeholder(text):
    return any(ch in text for ch in PLACEHOLDER_CHARS) or "…" in text


def _clean(token):
    return ANCHOR.sub("", token).rstrip("/")


def _annotation_kinds(value, match):
    """Annotation word immediately before/after the backticked token.

    Whole-match coordinates exclude the backtick boundaries; a markdown
    emphasis ``*`` adjacent to the boundary is tolerated. Both orders
    occur in the real registry (``仓库 `X``` and ``worktree `W```).
    """

    kinds = set()
    before = value[max(0, match.start() - 16):match.start()]
    tail = WORD_TAIL.search(before.rstrip(" \t*"))
    if tail and tail.group(1).lower() in ANNOTATIONS:
        kinds.add(ANNOTATIONS[tail.group(1).lower()])
    after = value[match.end():match.end() + 16]
    head = WORD_HEAD.match(after.lstrip("*"))
    if head and head.group(1).lower() in ANNOTATIONS:
        kinds.add(ANNOTATIONS[head.group(1).lower()])
    return kinds


def _resolve_root_path(c, rid, core, ctx):
    ws_root = ctx["ws_root"]
    root = ctx["root"]
    if core.startswith("ai-system/"):
        candidates = [ws_root / core, root / core[len("ai-system/"):]]
    else:
        top = core.split("/", 1)[0]
        if not (ws_root / top).exists():
            # 运行数据根不存在（如无 workspace 的 checkout）→ 无法判定。
            ctx["unverifiable"] += 1
            return
        candidates = [ws_root / core]
    if any(p.exists() for p in candidates):
        return
    c.error(f"issue-pointers {rid}: path not found: {core}")


def _scan_field(c, rid, value, ctx):
    agg = _new_agg()
    for match in BACKTICK.finditer(value):
        token = match.group(1).strip()
        if not token:
            continue

        for kind in _annotation_kinds(value, match):
            if kind == "repository":
                agg["repos"].append(token)
            elif kind == "worktree":
                agg["worktrees"].append(token)
            elif kind == "branch":
                agg["branches"].append(token)
            else:
                agg["commits"].append(token)
            agg["candidates"] += 1

        if _has_placeholder(token):
            continue

        parts = token.split()
        if len(parts) == 1:
            singles = [token]
        else:
            # 命令串：仅根帧路径候选进入解析，非前缀 token 一律跳过
            # （Q4 ①：命令参数不是指针；`-s cli/tests` 不报）。
            singles = [p for p in parts if p.startswith(ROOT_FRAME_PREFIXES)]

        for part in singles:
            core = _clean(part)
            if "://" in core or DRIVE_RE.match(core):
                continue
            if core.startswith(ROOT_FRAME_PREFIXES):
                agg["candidates"] += 1
                agg["root_paths"].append(core)
                # P112：路径可达性属运行时腿；仓库腿只看格式与计数。
                if ctx.get("leg") != "repo":
                    _resolve_root_path(c, rid, core, ctx)
            elif len(parts) == 1 and core.startswith(INTERNAL_TOP_DIRS):
                agg["candidates"] += 1
                # 根帧违例是书写格式问题，属仓库腿。
                if ctx.get("leg") != "reachability":
                    c.error(
                        f"issue-pointers {rid}: root-frame violation "
                        f"(missing top-level prefix): {core}"
                    )
            elif len(parts) == 1 and "/" in core:
                agg["candidates"] += 1
                agg["relative"].append(core)

        if (
            len(parts) == 1
            and COMMIT_RE.match(token)
            and token not in agg["commits"]
        ):
            agg["candidates"] += 1
            agg["commits"].append(token)
    return agg


def _worktree_dirs(agg, ctx):
    """Declared worktree bases: annotated worktrees + worktree path tokens."""

    dirs = []
    seen = set()
    declared = agg["worktrees"] + [
        t for t in agg["root_paths"] if "/worktrees/" in t
    ]
    for item in declared:
        core = _clean(item)
        if _has_placeholder(core):
            continue
        if core.startswith("ai-system/"):
            candidates = [
                ctx["ws_root"] / core,
                ctx["root"] / core[len("ai-system/"):],
            ]
        else:
            candidates = [ctx["ws_root"] / core]
        for path in candidates:
            if path.is_dir() and str(path) not in seen:
                seen.add(str(path))
                dirs.append(path)
    return dirs


def _ownership_ok(checkout, repo):
    """Declared repository identity vs the checkout's git common dir."""

    if repo == "ai-system":
        # 注册表自身所在仓库：checkout 即检测根，无需归属核验（P91 §9.1(b)）。
        return True
    try:
        result = subprocess.run(
            ["git", "-C", str(checkout), "rev-parse",
             "--path-format=absolute", "--git-common-dir"],
            capture_output=True, text=True, timeout=30,
        )
    except Exception:
        return False
    common = result.stdout.strip()
    if result.returncode != 0 or not common:
        return False
    path = Path(common)
    if not path.is_absolute():
        path = (Path(checkout) / path).resolve()
    name = path.parent.name if path.name == ".git" else path.name
    return name == repo


def _commit_status(checkout, sha):
    """True = resolves as a commit, False = absent, None = git unavailable."""

    try:
        result = subprocess.run(
            ["git", "-C", str(checkout), "cat-file", "-e",
             f"{sha}^{{commit}}"],
            capture_output=True, text=True, timeout=30,
        )
    except Exception:
        return None
    return result.returncode == 0


def _resolve_checkouts(repo, wtdirs, ctx):
    if repo == "ai-system":
        return [ctx["root"]]
    found = [d for d in wtdirs if _ownership_ok(d, repo)]
    project = ctx["ws_root"] / "projects" / repo
    if project.is_dir() and _ownership_ok(project, repo):
        found.append(project)
    worktrees = ctx["ws_root"] / "workspaces"
    if worktrees.is_dir():
        for pattern in (f"*/worktrees/{repo}-*", f"*/worktrees/*-{repo}"):
            for path in sorted(worktrees.glob(pattern)):
                if path.is_dir() and _ownership_ok(path, repo):
                    found.append(path)
    return list(dict.fromkeys(found))


def _judge_record(c, rid, agg, ctx):
    wtdirs = _worktree_dirs(agg, ctx)

    for rel in agg["relative"]:
        if wtdirs:
            if not any((base / rel).exists() for base in wtdirs):
                c.error(
                    f"issue-pointers {rid}: path not found "
                    f"(declared worktree): {rel}"
                )
        else:
            ctx["unverifiable"] += 1

    repos = list(dict.fromkeys(agg["repos"]))
    commits = list(dict.fromkeys(agg["commits"]))

    if commits:
        checkouts = []
        for repo in repos:
            checkouts += _resolve_checkouts(repo, wtdirs, ctx)
        checkouts = list(dict.fromkeys(checkouts))
        for sha in commits:
            if not repos:
                c.warn(
                    f"issue-pointers {rid}: commit {sha} lacks a declared "
                    f"repository (insufficient locator)"
                )
                continue
            if not checkouts:
                ctx["unverifiable"] += 1
                continue
            resolved = False
            unavailable = False
            for checkout in checkouts:
                status = _commit_status(checkout, sha)
                if status is True:
                    resolved = True
                    break
                if status is None:
                    unavailable = True
            if resolved:
                continue
            if unavailable:
                ctx["unverifiable"] += 1
                continue
            c.error(
                f"issue-pointers {rid}: commit {sha} not verifiable in "
                f"declared repo(s) {repos}"
            )
        return

    container = any(
        "/worktrees/" in t or t.startswith(("projects/", "repositories/"))
        for t in agg["root_paths"]
    )
    code_evidence = bool(
        repos or agg["worktrees"] or agg["branches"] or container
    )
    if not code_evidence:
        return
    if repos and (agg["worktrees"] or agg["branches"]):
        c.warn(
            f"issue-pointers {rid}: transitional locator — repository + "
            f"worktree/branch without a commit; add the commit hash once "
            f"available"
        )
    else:
        c.warn(
            f"issue-pointers {rid}: insufficient locator — code evidence "
            f"does not meet the complete (repository+commit) or "
            f"transitional (repository+worktree/branch) form"
        )


def check_issue_pointers(c, root=None, ws_root=None):
    """Graded check; uncovered/undecidable are diagnostic counts only."""

    _run_issue_pointers(c, root, ws_root, "all")


def check_issue_pointers_repo(c, root=None, ws_root=None):
    """Repository 腿：注册表解析、字段与计数一致性、根帧书写格式（不判可达性）。"""

    _run_issue_pointers(c, root, ws_root, "repo")


def check_issue_pointers_reachability(c, root=None, ws_root=None):
    """Environment 腿：指针目标（logs/、projects/、worktrees/、提交）是否可达。"""

    _run_issue_pointers(c, root, ws_root, "reachability")


# 指针可达性依赖的工作区形态：`workspaces/` 存在，或 `projects/` 与 `repositories/`
# 同时存在。只用 logs/ 之类的单目录存在性会误判（`/tmp/logs` 之类无关目录）。
POINTER_RUNTIME_ROOTS = ("projects", "workspaces", "repositories")


def _workspace_roots_present(ws_root):
    from .base import workspace_present

    return workspace_present(ws_root)


def _run_issue_pointers(c, root, ws_root, leg):

    root = Path(root) if root else ROOT
    ws_root = Path(ws_root) if ws_root else root.parent

    registry = root / "reports" / "ISSUES.md"
    if not registry.exists():
        c.warn("issue-pointers: reports/ISSUES.md not found, skipped")
        return

    reachability = leg != "repo"

    # 可达性腿依赖工作区根；缺失时**只**跳过该腿（leg="all" 时仓库腿照常执行）。
    if reachability and not _workspace_roots_present(ws_root):
        c.skip(
            "issue_pointers[reachability]",
            "workspace roots absent under %s (looked for %s)"
            % (ws_root, ", ".join(POINTER_RUNTIME_ROOTS)),
        )
        reachability = False
        if leg == "reachability":
            return

    text = registry.read_text(encoding="utf-8", errors="replace")
    records = _parse_records(text)
    ctx = {"root": root, "ws_root": ws_root, "unverifiable": 0, "leg": leg}

    fields_total = covered = uncovered = 0
    for rec in records:
        agg = _new_agg()
        for _name, value in rec["fields"]:
            fields_total += 1
            part = _scan_field(c, rec["id"], value, ctx)
            agg["candidates"] += part["candidates"]
            for key in ("root_paths", "relative", "repos", "worktrees",
                        "branches", "commits"):
                agg[key] += part[key]
            if part["candidates"]:
                covered += 1
            else:
                uncovered += 1
        if reachability:
            _judge_record(c, rec["id"], agg, ctx)

    if leg == "reachability":
        print(
            f"[INFO] issue-pointers[reachability]: "
            f"unverifiable={ctx['unverifiable']}"
        )
        return

    # 仓库腿的行与历史输出保持一致（含 unverifiable 仅当本调用同时跑了可达性腿）
    tail = (
        f" unverifiable={ctx['unverifiable']}"
        if leg == "all" and reachability else ""
    )
    print(
        f"[INFO] issue-pointers: records={len(records)} "
        f"fields={fields_total} covered={covered} uncovered={uncovered}{tail}"
    )
