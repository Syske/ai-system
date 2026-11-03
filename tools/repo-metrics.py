#!/usr/bin/env python3
"""
repo-metrics.py — Repository Health Metrics

Collects quantitative metrics about the repository structure and outputs
them as JSON. Designed to be run periodically (weekly) to track health
trends.

Usage:
    python ai-system/tools/repo-metrics.py --repo-root <path>
    python ai-system/tools/repo-metrics.py --repo-root . --json
    python ai-system/tools/repo-metrics.py --repo-root . --snapshot <file>
    python ai-system/tools/repo-metrics.py --repo-root . --compare <file>
"""

import argparse
import json
import re
from datetime import datetime
import sys
from pathlib import Path
from collections import defaultdict


SKILLS_SUBDIR = "skills"
WORKFLOWS_SUBDIR = "workflows"


def _metric(snapshot, section, key):
    """从历史快照取指标；缺字段**明确报错**（R4：原为裸 KeyError）。"""

    value = (snapshot or {}).get(section, {}).get(key)

    if value is None:
        raise SystemExit(
            f"repo-metrics: 历史快照缺少指标 {section}.{key}（快照格式可能已变更）"
        )

    return value


def resolve_root(root):
    """Return the ai-system root regardless of whether repo-root points at
    the workspace (containing ai-system/) or at ai-system/ itself.
    """
    if (root / "ai-system").is_dir():
        return root / "ai-system"
    return root


def count_skills(root):
    """叶子技能计数（口径与 `repo-lint.find_skills` 一致 —— `tools/skill_index.py`）。

    R1 修复（2026-09-21）：原实现计顶层目录 → 把容器目录 `architecture/`
    多计为 1 个技能（33 vs repo-lint 的 32），且漏掉其下 7 个嵌套技能。
    """

    import skill_index

    skills, _containers = skill_index.skill_dirs(root)

    return len(skills), [p.name for p in skills]


def count_workflows(root):
    root = resolve_root(root)
    wf_dir = root / WORKFLOWS_SUBDIR
    if not wf_dir.exists():
        return 0, []
    wfs = sorted([p.name for p in wf_dir.glob("*.md") if p.name != "README.md"])
    return len(wfs), wfs


def count_files_in_dir(directory):
    if not directory.exists():
        return 0
    return len(list(directory.rglob("*")))


EXCLUDED_DIRS = {".venv", "node_modules", "__pycache__", "dist", "build", ".git"}


def _walk(base, suffix=None):
    """Yield files under base, skipping generated/vendor dirs."""
    import os

    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = [
            d for d in dirnames
            if d not in EXCLUDED_DIRS and not d.startswith(".")
        ]
        for name in filenames:
            p = Path(dirpath) / name
            if suffix is None or p.suffix in suffix:
                yield p


def count_md_files(root, subdir, exclude=()):
    """统计子目录下 `*.md` 数量。

    `exclude` 是相对 `subdir` 的路径前缀（如 `("memory/drafts",)`），用于排除
    **不是治理资产**的 git-ignored 暂存区：`governance/memory/drafts/` 是 P71
    Experience Inbox（未核验候选），计入会让 governance 计数随草稿增删抖动
    （2026-10-15 §9.5 建议；2026-10-19 74→68 波动二次证实）。
    """

    d = root / subdir
    if not d.exists():
        return 0

    n = 0
    for p in d.rglob("*.md"):
        rel = str(p.relative_to(d))
        if any(rel == e or rel.startswith(e + "/") for e in exclude):
            continue
        n += 1

    return n


def average_skill_size(root):
    skills_dir = root / SKILLS_SUBDIR
    if not skills_dir.exists():
        return 0
    total_lines = 0
    skill_count = 0
    for skill_dir in skills_dir.iterdir():
        if not skill_dir.is_dir():
            continue
        skill_lines = 0
        for f in _walk(skill_dir, (".md", ".py", ".sh", ".yaml", ".yml")):
            try:
                skill_lines += len(f.read_text(encoding="utf-8").splitlines())
            except Exception:
                pass
        if skill_lines > 0:
            total_lines += skill_lines
            skill_count += 1
    return round(total_lines / skill_count) if skill_count > 0 else 0


def get_frontmatter_quality(root):
    """Frontmatter quality over the same skill set as `count_skills`.

    R3 (2026-11-02): the enumeration here used to be a first-level
    `skills_dir.iterdir()`. That counted the `skills/architecture/` container
    directory as a skill whose entrypoint is missing, while silently dropping
    the 7 nested skills under it — 33 valid / 1 missing against `count_skills`
    reporting 40. Both now read `tools/skill_index.py`, the repository's single
    definition of a skill (containers are not skills; nested skills are).
    """

    import skill_index

    skills, _containers = skill_index.skill_dirs(root)

    if not skills:
        return {"valid": 0, "missing": 0, "no_desc": 0}

    valid = 0
    missing = 0
    no_desc = 0

    for skill_dir in skills:

        path = skill_index.find_entrypoint(skill_dir)

        if path is None:  # defensive: skill_dirs only yields dirs with an entry
            missing += 1
            continue

        content = path.read_text(encoding="utf-8")

        if re.match(r"^---\s*\n.*?\n---", content, re.DOTALL):
            valid += 1
            if "description:" not in content:
                no_desc += 1
        else:
            missing += 1

    return {"valid": valid, "missing": missing, "no_desc": no_desc}


def get_skill_sizes(root):
    skills_dir = root / SKILLS_SUBDIR
    if not skills_dir.exists():
        return {}

    sizes = {}
    for skill_dir in sorted(skills_dir.iterdir()):
        if not skill_dir.is_dir():
            continue
        total_lines = 0
        for f in _walk(skill_dir, (".md", ".py", ".sh", ".yaml", ".yml")):
            try:
                total_lines += len(f.read_text(encoding="utf-8").splitlines())
            except Exception:
                pass
        if total_lines > 0:
            sizes[skill_dir.name] = total_lines

    return sizes


def collect_metrics(root):
    root = resolve_root(root)
    n_skills, skill_names = count_skills(root)
    n_workflows, wf_names = count_workflows(root)

    return {
        "timestamp": __import__("datetime").datetime.now().isoformat(),
        "skills": {
            "count": n_skills,
            "names": skill_names,
            "sizes": get_skill_sizes(root),
            "average_size_lines": average_skill_size(root),
        },
        "workflows": {
            "count": n_workflows,
            "names": wf_names,
        },
        "rfc": {
            "count": count_md_files(root, "rfc"),
        },
        "governance": {
            "count": count_md_files(root, "governance", exclude=("memory/drafts",)),
        },
        "templates": {
            "count": count_md_files(root, "templates"),
        },
        "quality": {
            "frontmatter": get_frontmatter_quality(root),
        },
    }


def resolve_snapshot_path(snapshot, payload):
    """同日多轮不互相覆盖：目标已存在且内容不同时，先把它保留为带自身 timestamp 的历史名。

    约定：`maintain-<date>.json` 恒为**该日最近一轮**（`tools/maintain-report.py` 按精确名
    读取本期）；历史轮次保留为 `<stem>-<HHMMSS>.json`（同一消费方的
    `glob("maintain-*.json")` 按 timestamp 而非字典序选上期，天然兼容）。
    内容相同则返回 None，表示无需重写（多轮无变化时不产生噪声文件）。

    :returns: 可写入的目标路径；None 表示内容未变。
    """
    if not snapshot.exists():
        return snapshot
    try:
        previous = json.loads(snapshot.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        previous = None
    # 只比指标，不比采集时刻：同一状态下重跑不产生噪声快照。
    comparable = lambda data: {k: v for k, v in (data or {}).items() if k != "timestamp"}
    if previous is not None and comparable(previous) == comparable(json.loads(payload)):
        return None
    suffix = ""
    stamp = str((previous or {}).get("timestamp", ""))
    if "T" in stamp:
        suffix = stamp.split("T", 1)[1].replace(":", "").split(".")[0]
    if not suffix:
        suffix = datetime.fromtimestamp(snapshot.stat().st_mtime).strftime("%H%M%S")
    archived = snapshot.with_name(f"{snapshot.stem}-{suffix}{snapshot.suffix}")
    n = 2
    while archived.exists():
        archived = snapshot.with_name(f"{snapshot.stem}-{suffix}-{n}{snapshot.suffix}")
        n += 1
    snapshot.replace(archived)
    print(f"Previous snapshot kept as {archived}")
    return snapshot


def main():
    parser = argparse.ArgumentParser(description="Repository Health Metrics")
    parser.add_argument("--repo-root", required=True, help="Repository root directory")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    parser.add_argument("--snapshot", type=str, help="Save snapshot to file")
    parser.add_argument("--compare", type=str, help="Compare with snapshot file")
    args = parser.parse_args()

    root = Path(args.repo_root).resolve()
    if not root.exists():
        print(f"Error: {root} does not exist", file=sys.stderr)
        sys.exit(1)

    metrics = collect_metrics(root)

    if args.snapshot:
        payload = json.dumps(metrics, indent=2)
        target = resolve_snapshot_path(Path(args.snapshot), payload)
        if target is None:
            print(f"Snapshot unchanged: {args.snapshot}")
        else:
            with open(target, "w", encoding="utf-8") as f:
                f.write(payload)
            print(f"Snapshot saved to {target}")

    if args.compare:
        with open(args.compare, "r", encoding="utf-8") as f:
            previous = json.load(f)
        deltas = {
            # R4：快照缺字段时给出明确错误，而非裸 KeyError
            "skills_delta": metrics["skills"]["count"] - _metric(previous, "skills", "count"),
            "avg_size_delta": (
                metrics["skills"]["average_size_lines"]
                - _metric(previous, "skills", "average_size_lines")
            ),
        }
        if args.json:
            print(json.dumps({"current": metrics, "previous": previous, "deltas": deltas}, indent=2))
        else:
            print(f"\nMetrics Comparison")
            print(f"{'='*60}")
            print(f"Skills: {_metric(previous, 'skills', 'count')} → {metrics['skills']['count']} ({deltas['skills_delta']:+d})")
            print(f"Avg size: {_metric(previous, 'skills', 'average_size_lines')} → {metrics['skills']['average_size_lines']} ({deltas['avg_size_delta']:+d})")
    else:
        if args.json:
            print(json.dumps(metrics, indent=2))
        else:
            print(f"\nRepository Metrics")
            print(f"{'='*60}")
            print(f"Skills:           {metrics['skills']['count']}")
            print(f"  Avg size:       {metrics['skills']['average_size_lines']} lines")
            if metrics['skills']['sizes']:
                print(f"  Largest:        {max(metrics['skills']['sizes'].values())} lines")
            print(f"Workflows:        {metrics['workflows']['count']}")
            print(f"RFCs:             {metrics['rfc']['count']}")
            print(f"Governance:       {metrics['governance']['count']}")
            print(f"Templates:        {metrics['templates']['count']}")
            print(f"Frontmatter:      {metrics['quality']['frontmatter']['valid']} valid, "
                  f"{metrics['quality']['frontmatter']['missing']} missing")


if __name__ == "__main__":
    main()
