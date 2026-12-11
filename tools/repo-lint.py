#!/usr/bin/env python3
"""
repo-lint.py — Repository Governance Linter

Checks the entire ai-system structure against RFC-0001, RFC-0002, and
RFC-0003. Reports BLOCKERs, ERRORs, WARNINGs, and INFOs.

Usage:
    python repo-lint.py --repo-root <path>
    python repo-lint.py --repo-root . --json     # JSON output
    python repo-lint.py --repo-root . --verbose  # Detailed output

Exit codes:
    0 = passed (may have warnings/infos)
    1 = errors found
    2 = blockers found
"""

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from checks.comment_language import WORKFLOW_KEYWORD_RE

SKILLS_SUBDIR = "skills"

EXCLUDED_DIRS = {".venv", "node_modules", "__pycache__", "dist", "build", ".git"}

# P100：存量告警基线（只减不增）。相对 repo-root 的路径。
BASELINE_REL = "config/lint-baseline.yaml"


def warning_class(message):
    """告警归类 —— 基线身份 = 类别 + 文件（与行号/正文解耦）。

    P100（2026-10-19）：行号随无关编辑漂移、正文随改写变化，用二者做身份会造出
    假「新增」。口径与 P96（task-card 标记基线）/ ESLint bulk suppressions 一致：
    **按文件计数**，文件级恶化即报、下降不吸收。
    """

    m = message
    if m.startswith("English comment"):
        return "english-comment"
    if "no workflow.md found" in m:
        return "skill-no-workflow"
    if m.startswith("Maven command literal"):
        return "maven-literal"
    if m.startswith("Possible hardcoded path"):
        return "hardcoded-path"
    if "contains Chinese" in m:
        return "flow-control-chinese"

    # 兜底：首个分隔符前的稳定片段，去掉数字
    head = re.split(r"[:(]", m, 1)[0]
    return re.sub(r"\d+", "N", head).strip().lower().replace(" ", "-")[:40]


def _rel_path(root, file_str):
    try:
        return str(Path(file_str).resolve().relative_to(root))
    except Exception:
        return Path(file_str).name


def current_warning_counts(root, warnings):
    """{rule_class: {relpath: count}}"""

    counts = {}
    for w in warnings:
        cls = warning_class(w["message"])
        rel = _rel_path(root, w.get("file") or "")
        counts.setdefault(cls, {})
        counts[cls][rel] = counts[cls].get(rel, 0) + 1

    return counts


def load_baseline(root):
    """读基线；缺失/损坏 → None（行为退回「无基线」，不报错）。"""

    p = root / BASELINE_REL
    if not p.exists():
        return None

    try:
        import yaml

        data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    except Exception:
        return None

    return data if isinstance(data, dict) else None


def diff_baseline(root, warnings):
    """返回 (baseline_total, new_items, new_total)；无基线 → (None, [], None)。"""

    base = load_baseline(root)
    if base is None:
        return None, [], None

    allowed = base.get("rules") or {}
    new_items = []

    for cls, files in current_warning_counts(root, warnings).items():
        allow_files = ((allowed.get(cls) or {}).get("files") or {})
        for rel, n in files.items():
            a = int(allow_files.get(rel, 0) or 0)
            if n > a:
                new_items.append({
                    "rule": cls,
                    "file": rel,
                    "current": n,
                    "allowed": a,
                    "new": n - a,
                })

    new_items.sort(key=lambda x: (-x["new"], x["file"]))

    return int(base.get("total", 0) or 0), new_items, sum(i["new"] for i in new_items)


def write_baseline(root, warnings):
    """把当前告警写入基线文件（显式、可审查的 diff）。返回 (path, total)。"""

    import datetime
    import yaml

    counts = current_warning_counts(root, warnings)
    rules = {}

    for cls in sorted(counts):
        files = counts[cls]
        rules[cls] = {
            "total": sum(files.values()),
            "files": {k: files[k] for k in sorted(files)},
        }

    total = sum(v["total"] for v in rules.values())

    data = {
        "_doc": (
            "repo-lint 存量告警基线（P100，只减不增）。写一次即冻结：新增告警须修复；"
            "确需上移用 `python3 tools/repo-lint.py --repo-root . --update-baseline` "
            "并在提交信息里说明。口径/消费方见 skills/repository-maintainer/metrics.md。"
        ),
        "generated": datetime.date.today().isoformat(),
        "total": total,
        "rules": rules,
    }

    out = root / BASELINE_REL
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        yaml.safe_dump(data, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )

    return out, total


def walk_skill_files(skill_dir, suffix=None):
    """Yield files under a skill dir, skipping generated/vendor dirs."""
    import os

    for dirpath, dirnames, filenames in os.walk(skill_dir):
        dirnames[:] = [
            d for d in dirnames
            if d not in EXCLUDED_DIRS and not d.startswith(".")
        ]
        for name in filenames:
            p = Path(dirpath) / name
            if suffix is None or p.suffix in suffix:
                yield p


def resolve_root(root):
    """Return the ai-system root regardless of whether repo-root points at
    the workspace (containing ai-system/) or at ai-system/ itself.
    """
    if (root / "ai-system").is_dir():
        return root / "ai-system"
    return root


def find_skills(root):
    """技能目录（含容器目录下的嵌套技能）——单一来源 `tools/skill_index.py`。

    R1 修复（2026-09-21）：原实现把「无入口但有子目录」的**容器目录整棵跳过**，
    导致 `skills/architecture/` 下 7 个技能永不进入 lint 视野。
    """

    import skill_index

    skills, _containers = skill_index.skill_dirs(root)

    return list(skills)


def find_entrypoint(skill_dir):
    for name in ("skill.md", "SKILL.md"):
        path = skill_dir / name
        if path.exists():
            return path
    return None


def read_file(path):
    try:
        return path.read_text(encoding="utf-8")
    except Exception:
        return ""


def count_lines(path):
    try:
        return len(path.read_text(encoding="utf-8").splitlines())
    except Exception:
        return 0


class Results:
    def __init__(self):
        self.blockers = []
        self.errors = []
        self.warnings = []
        self.infos = []
        self.files_checked = 0

    def blocker(self, msg, file=None):
        self.blockers.append({"severity": "BLOCKER", "message": msg, "file": file})

    def error(self, msg, file=None):
        self.errors.append({"severity": "ERROR", "message": msg, "file": file})

    def warning(self, msg, file=None):
        self.warnings.append({"severity": "WARNING", "message": msg, "file": file})

    def info(self, msg, file=None):
        self.infos.append({"severity": "INFO", "message": msg, "file": file})

    @property
    def passed(self):
        return len(self.blockers) == 0 and len(self.errors) == 0

    def to_dict(self):
        return {
            "passed": self.passed,
            "blockers": self.blockers,
            "errors": self.errors,
            "warnings": self.warnings,
            "infos": self.infos,
            "summary": {
                "skills_checked": 0,
                "files_checked": self.files_checked,
                "blockers": len(self.blockers),
                "errors": len(self.errors),
                "warnings": len(self.warnings),
                "infos": len(self.infos),
            },
        }


def check_frontmatter(skill_dir, results):
    entrypoint = find_entrypoint(skill_dir)
    if entrypoint is None:
        results.blocker(f"No skill.md or SKILL.md found", file=str(skill_dir))
        return None

    results.files_checked += 1
    content = read_file(entrypoint)

    m = re.match(r"^---\s*\n(.*?)\n---", content, re.DOTALL)
    if not m:
        results.blocker(f"No YAML frontmatter in {entrypoint.name}", file=str(entrypoint))
        return None

    frontmatter = m.group(1)
    name_m = re.search(r"^name:\s*(\S+)", frontmatter, re.MULTILINE)
    if not name_m:
        results.blocker(f"Missing 'name:' in frontmatter", file=str(entrypoint))
    else:
        skill_name = name_m.group(1)
        dir_name = skill_dir.name
        if skill_name != dir_name:
            results.error(
                f"name '{skill_name}' does not match directory '{dir_name}'",
                file=str(entrypoint),
            )

    desc_m = re.search(
        r"^description:\s*(?:\>\s*\n)?\s*(.+)",
        frontmatter,
        re.MULTILINE | re.DOTALL
    )
    if not desc_m:
        results.error(f"Missing 'description:' in frontmatter", file=str(entrypoint))
    else:
        desc = desc_m.group(1).strip()
        desc_len = len(desc)
        if desc_len < 100:
            results.error(f"Description too short: {desc_len} chars (min 100)", file=str(entrypoint))
        elif desc_len > 1024:
            results.error(f"Description too long: {desc_len} chars (max 1024)", file=str(entrypoint))
        else:
            results.info(f"Description: {desc_len} chars (OK)", file=str(entrypoint))

    return entrypoint


def check_skill_size(skill_dir, results):
    # Per-file limit: a single file over 1000 lines is a problem;
    # aggregated docs across many reference files are not. Script files
    # (.py/.cjs/.sh) are checked too (S1: closes the lint blind spot that
    # let skill-optimizer's scripts exceed the RFC-0002 per-file budget).
    max_lines = 0
    max_file = None
    for f in walk_skill_files(skill_dir, (".md", ".yaml", ".yml", ".py", ".cjs", ".sh")):
        n = count_lines(f)
        if n > max_lines:
            max_lines = n
            max_file = f
    if max_lines > 1000:
        results.error(
            f"File exceeds 1000 lines: {max_lines} lines ({max_file.name})",
            file=str(skill_dir),
        )
    return max_lines


def check_prohibited_content(skill_dir, skill_name, results):
    # RFC-0002: no Maven command literals outside java-maven (P17).
    # Matches ANY bare `mvn` word, not just `mvn <goal>` — and there is no
    # per-file exemption: mentioning "java-maven" does not legalize command
    # literals. Skills must delegate via prose ("Delegate to java-maven:").
    if skill_name == "java-maven":
        return

    for f in walk_skill_files(skill_dir, (".md",)):
        content = read_file(f)
        lines = content.splitlines()
        for i, line in enumerate(lines):
            if re.search(r"\bmvn\b", line):
                results.warning(
                    f"Maven command literal on line {i+1}: '{line.strip()[:60]}'",
                    file=str(f),
                )
                break
        for i, line in enumerate(lines):
            if re.search(r'["\']/[A-Za-z]/|["\']C:\\|["\']/home/|["\']/usr/|["\']/workspace/', line):
                results.warning(
                    f"Possible hardcoded path on line {i+1}: '{line.strip()[:60]}'",
                    file=str(f),
                )
                break


def check_workflow_stages(skill_dir, results):
    wf_path = skill_dir / "workflow.md"
    if not wf_path.exists():
        entrypoint = find_entrypoint(skill_dir)
        if entrypoint and count_lines(entrypoint) > 80:
            results.warning(
                f"skill.md is {count_lines(entrypoint)} lines but no workflow.md found",
                file=str(entrypoint),
            )
        return

    content = read_file(wf_path)
    stage_re = re.compile(
        r"^#{1,6}\s+(?:Stage\s+\d+|步骤\s*\d+|第[一二三四五六七八九十]+步|T\d+\s*[:：])",
        re.MULTILINE,
    )
    stages = stage_re.findall(content)
    if len(stages) < 3:
        results.error(f"Only {len(stages)} workflow stages found (minimum 3)", file=str(wf_path))

    # Goal/Steps/Output section markers are an optional convention, not an
    # RFC-0002 requirement; workflows may structure stages differently.
    # Only the "at least 3 stages" check is enforced.


CJK_RE = re.compile(r"[\u4e00-\u9fff]")
# 说明（t98）：本文件的 CJK 度量是「含 CJK 的行数阈值」（Rule1/3 的 ≥2/≥3）且仅认基本区，
# 与 tools/text_metrics.py 的「CJK/ASCII 占比三态」语义不同（实测 skills/explore-codebase
# 占比 0.05 会判 FAIL，但仅 1 行 CJK、本规则不告警），替换将改变门禁行为，故保留本地实现。

RULE4_REPORT_EXEMPT = {
    # User-facing report/artifact templates — language follows system locale
    "runtime-release.md",
    "runtime-review.md",
    "runtime-diagnostic-log.md",
    "runtime-hotfix-test-doc.md",
}


def rule4_file(root, p, results, strict=False):
    """Rule 4: English-discipline zone — single-file check for
    templates/runtime/*.md and workflows/*.md. AI flow-control prose must be
    English (LANGUAGE_CONVENTION); CJK is allowed only as inline-code literals
    (field names / product terms), English-dominant mixed lines (term
    references), table cells (user-facing), and user-facing report templates
    (RULE4_REPORT_EXEMPT). In strict mode (pre-commit hook) a hit is recorded
    as an ERROR so the commit is blocked; otherwise WARN (heuristic,
    human-reviewable).
    """

    if p.name in RULE4_REPORT_EXEMPT:
        return
    text = read_file(p)
    cjk_lines = []
    for ln in text.splitlines():
        s = ln.strip()
        if not s or s.startswith("|"):
            continue  # table row (user-facing)
        if not CJK_RE.search(s):
            continue
        no_code = re.sub(r"`[^`]*`", "", s)  # strip inline-code spans
        if not CJK_RE.search(no_code):
            continue  # CJK only inside backticks (literal identifier)
        cjk_n = len(CJK_RE.findall(s))
        if cjk_n / len(s) < 0.3:
            continue  # English-dominant mixed line (term reference)
        cjk_lines.append(ln)
    if len(cjk_lines) >= 2:
        msg = (
            f"{p.name} contains Chinese flow-control prose "
            f"(LANGUAGE_CONVENTION: English-discipline zone; "
            f"{len(cjk_lines)} lines)"
        )
        if strict:
            results.error(msg, file=str(p))
        else:
            results.warning(msg, file=str(p))


def check_language(root, results):
    """Enforce governance/LANGUAGE_CONVENTION.md (方案 A / Batch L1).

    Three rules, all WARN-level (heuristic, human-reviewable):

    1. cli/commands/aic-*.md — Flow-control content (Steps / Guardrails)
       must be English; CJK-only sentences in these sections are flagged.
    2. cli/**/*.py and tools/*.py — code comments must be Chinese per
       documentation.md (LANGUAGE_CONVENTION: code comments → Chinese);
       non-ASCII-free English comment lines are flagged.
    3. governance/*.md (excluding archive/, README.md) — AI-internal
       governance layer must be English per LANGUAGE_CONVENTION;
       documents that are user-facing reports or reference bilingual
       identifiers (proposal-policy, DIRECTORY-RESPONSIBILITY) may carry
       CJK and are exempted below.

    Keep thresholds tolerant to avoid false positives on identifiers.
    """
    root = resolve_root(root)

    # Rule 1: command docs — Steps/Guardrails should be English
    cmd_dir = root / "cli" / "commands"
    if cmd_dir.exists():
        for p in sorted(cmd_dir.glob("aic-*.md")):
            text = read_file(p)
            # Only inspect Steps.. (up to next ## or end) blocks
            for section_name in ("Steps", "Guardrails"):
                m = re.search(rf"^\*\*{section_name}\*\*.*$", text, re.MULTILINE)
                if not m:
                    continue
                # collect the following list items until a blank + ** or EOF
                seg = text[m.end():]
                seg = re.split(r"\n\s*\*\*[A-Z]", seg)[0]
                lines = [ln for ln in seg.splitlines() if ln.strip()]
                # 表格行是“以系统语言呈现给用户”的选项（如 skill-source 的
                # 吸收决策表），属用户可见内容，豁免（LANGUAGE_CONVENTION
                # 仅约束 AI 流程控制指令，不约束用户面向展示）。
                cjk_lines = [
                    ln for ln in lines
                    if CJK_RE.search(ln)
                    and len(ln.strip()) > 2
                    and not ln.lstrip().startswith("|")
                ]
                if len(cjk_lines) >= 2:
                    results.warning(
                        f"{p.name} {section_name} contains Chinese (LANGUAGE_CONVENTION: "
                        f"flow control must be English; {len(cjk_lines)} lines)",
                        file=str(p),
                    )

    # Rule 2: python comments must be Chinese (documentation.md)
    from checks.comment_language import SELF_SCAN_BOUNDARY, english_comment_lines

    # 自检兼容边界：保留 repo-lint.py 历史 Rule 2 告警面；提交门禁仍检查后续新增行。
    for base in (root / "cli", root / "tools"):
        if not base.exists():
            continue
        for p in sorted(base.rglob("*.py")):
            if any(x in p.parts for x in EXCLUDED_DIRS):
                continue
            try:
                text = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            preserve_legacy = p.resolve() == Path(__file__).resolve()
            for line_no, body in english_comment_lines(
                    text, preserve_legacy_self_scan=preserve_legacy):
                results.warning(
                    f"English comment (LANGUAGE_CONVENTION: code comments → Chinese): "
                    f"{p.name}:{line_no}: {body[:60]}",
                    file=str(p),
                )

    # Rule 3: governance/*.md AND rfc/*.md (ADR/RFC) documents must be
    # English (AI-internal layer). ADR/RFC are Governance-layer records per
    # LANGUAGE_CONVENTION (English is less ambiguous); a Chinese ADR (e.g.
    # ADR-0008 initial draft) must be flagged.
    for target_dir in (root / "governance", root / "rfc"):
        if not target_dir.exists():
            continue
        # Files that legitimately carry CJK are exempt:
        #  - README / index (bilingual navigation)
        #  - policies that are user-facing (proposal-policy, skill-policy)
        #  - standards docs that define WHEN Chinese is used, which carry
        #    bilingual examples by design (documentation, chinese-documentation)
        exempt_names = {
            "README.md",
            "DIRECTORY-RESPONSIBILITY.md",
            "LANGUAGE_CONVENTION.md",
            "proposal-policy.md",
            "skill-policy.md",
        }
        # Sub-directories whose docs define Chinese usage by design
        exempt_subdirs = {"standards"}
        for p in sorted(target_dir.rglob("*.md")):
            if any(x in p.parts for x in EXCLUDED_DIRS):
                continue
            if "archive" in p.parts:
                continue
            if p.name in exempt_names:
                continue
            if any(x in p.parts for x in exempt_subdirs):
                continue
            # P71 Experience Inbox（governance/memory/drafts/）：草稿区按设计任何
            # 语言可写（MEMORY_GUIDELINES "Any language, any format"），目录已
            # gitignore，属机器本地运行态。语言规则与 checks/memory.py 同口径，
            # 只豁免该目录，正典区中文文档仍照常告警。
            if "memory" in p.parts and "drafts" in p.parts:
                continue
            try:
                text = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            # Strip fenced code blocks / tables so CJK inside examples is not
            # counted; flag only when prose sentences carry CJK.
            body = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
            body = re.sub(r"\n\|[^\n]*\|\n", "", body)  # table rows
            cjk_lines = [
                ln for ln in body.splitlines()
                if CJK_RE.search(ln) and len(ln.strip()) > 2
            ]
            if len(cjk_lines) >= 3:
                results.warning(
                    f"{p.name} contains Chinese (LANGUAGE_CONVENTION: "
                    f"AI-internal layer must be English; {len(cjk_lines)} lines)",
                    file=str(p),
                )

    # Rule 4: templates/runtime/*.md + workflows/*.md — English-discipline zone
    # (LANGUAGE_CONVENTION). See rule4_file for exemptions; strict=False here
    # (heuristic WARN inside the full-scan report).
    for base_name, glob in (("templates/runtime", "*.md"), ("workflows", "*.md")):
        base = root / base_name
        if not base.exists():
            continue
        for p in sorted(base.glob(glob)):
            rule4_file(root, p, results)


def check_line_endings(root, results):
    """Enforce cross-platform line-ending policy (P23, L1 storage layer).

    WARN-level heuristic: text files tracked by git must not mix CRLF/LF.
    The repo canonical ending is LF (see .gitattributes); working trees
    may carry CRLF under Windows via text=auto, but a file that mixes both
    inside one working tree signals two-platform editing and will produce
    noisy diffs.

    Scope: tracked text files (git ls-files) with a text extension;
    skipped: .bat/.ps1 (canonical CRLF), binary-ish files.
    """
    root = resolve_root(root)
    binary_ext = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".woff", ".woff2", ".ttf", ".pyc"}
    crlf_canonical = {".bat", ".ps1"}
    text_ext = {".md", ".py", ".yaml", ".yml", ".json", ".sh", ".js", ".ts", ".txt"}
    try:
        tracked = subprocess.run(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
            cwd=str(root), capture_output=True, text=True, check=True,
        ).stdout.splitlines()
    except Exception:
        return
    for rel in tracked:
        p = root / rel
        if not p.is_file() or p.suffix in binary_ext:
            continue
        if p.suffix not in text_ext and p.suffix not in crlf_canonical:
            continue
        try:
            data = p.read_bytes()
        except OSError:
            continue
        crlf_count = data.count(b"\r\n")
        # true LF-only lines: LF not preceded by CR
        lf_only = data.replace(b"\r\n", b"").count(b"\n")
        if crlf_count and lf_only:
            results.warning(
                f"mixed line endings (CRLF {crlf_count} / LF {lf_only}) — "
                f"same file edited on both Windows and WSL; normalize to LF (P23 L1)",
                file=str(p.relative_to(root)),
            )


def main():
    parser = argparse.ArgumentParser(description="Repository Governance Linter")
    parser.add_argument("--repo-root", required=True, help="Repository root directory")
    parser.add_argument("--files", help="Comma-separated relative paths (subset mode: "
                                         "English-discipline zone Rule 4 only, strict "
                                         "ERROR-level — used by the pre-commit hook)")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    parser.add_argument("--verbose", action="store_true", help="Verbose output")
    parser.add_argument(
        "--update-baseline",
        action="store_true",
        help=f"Rewrite the存量告警基线 ({BASELINE_REL}) from the current tree. "
             "只减不增：仅当确实需要上移且已在提交信息说明时才用。",
    )
    args = parser.parse_args()

    root = Path(args.repo_root).resolve()
    if not root.exists():
        print(f"Error: {root} does not exist", file=sys.stderr)
        sys.exit(2)

    if args.files:
        results = Results()
        for f in args.files.split(","):
            f = f.strip()
            if not f:
                continue
            p = Path(f)
            if not p.is_absolute():
                p = root / p
            p = p.resolve()
            # Rule 4 applies to the English-discipline zone only
            if (
                p.is_relative_to(root / "templates/runtime")
                or p.is_relative_to(root / "workflows")
            ) and p.suffix == ".md":
                rule4_file(root, p, results, strict=True)
            else:
                results.info(f"skipped (not English-discipline zone): {f}")
        if args.json:
            print(json.dumps(results.to_dict(), indent=2))
        elif args.verbose:
            for item in results.errors + results.warnings + results.infos:
                loc = f" [{item['file']}]" if item["file"] else ""
                print(f"  [{item['severity'].ljust(8)}] {item['message']}{loc}")
        sys.exit(1 if results.errors else 0)

    results = Results()
    skills = find_skills(root)

    for skill_dir in skills:
        entrypoint = check_frontmatter(skill_dir, results)
        if entrypoint:
            skill_name = skill_dir.name
            check_skill_size(skill_dir, results)
            check_prohibited_content(skill_dir, skill_name, results)
            check_workflow_stages(skill_dir, results)

    check_language(root, results)
    check_line_endings(root, results)

    if args.update_baseline:
        _path, total = write_baseline(root, results.warnings)
        print(f"baseline written: {BASELINE_REL} (total {total})")
        sys.exit(0)

    baseline_total, new_items, new_total = diff_baseline(root, results.warnings)

    if baseline_total is None:
        warn_suffix = " (no baseline)"
    else:
        warn_suffix = f" (baseline {baseline_total}, new {new_total})"

    if args.json:
        data = results.to_dict()
        data["baseline"] = {
            "total": baseline_total,
            "source": None if baseline_total is None else BASELINE_REL,
        }
        data["new_warning_count"] = new_total
        data["new_warnings"] = new_items
        print(json.dumps(data, indent=2))
    elif args.verbose:
        print(f"\nRepository Lint Report")
        print(f"{'='*60}")
        print(f"Skills checked: {len(skills)}")
        print(f"Files checked:  {results.files_checked}")
        print("")
        for item in results.blockers + results.errors + results.warnings + results.infos:
            tag = item["severity"].ljust(8)
            loc = f" [{item['file']}]" if item["file"] else ""
            print(f"  [{tag}] {item['message']}{loc}")
        if new_items:
            print("")
            for it in new_items:
                print(f"  [NEW] {it['rule']}: {it['file']} "
                      f"({it['current']} now, baseline {it['allowed']}, +{it['new']})")
        print(f"\nSummary: {len(results.blockers)} blockers, {len(results.errors)} errors, "
              f"{len(results.warnings)} warnings{warn_suffix}, {len(results.infos)} infos")
    else:
        print(f"Skills: {len(skills)} | Files: {results.files_checked} | "
              f"BLOCKERS: {len(results.blockers)} | ERRORS: {len(results.errors)} | "
              f"WARNINGS: {len(results.warnings)}{warn_suffix}")
        if results.blockers:
            for b in results.blockers:
                print(f"  [BLOCKER] {b['message']}")
        if results.errors:
            for e in results.errors:
                print(f"  [ERROR] {e['message']}")
        if new_items:
            for it in new_items:
                print(f"  [NEW] {it['rule']}: {it['file']} "
                      f"({it['current']} now, baseline {it['allowed']}, +{it['new']})")

    if results.blockers:
        sys.exit(2)
    elif results.errors:
        sys.exit(1)
    else:
        sys.exit(0)


if __name__ == "__main__":
    main()
