"""跨文件规则重复检测（P0-6）。

判据：**同一规则短语（同义词集合）或同一字段集出现在 >=3 个活跃文件** → WARN。

为什么需要它（04 报告 §0①）：现有 34 项检查全部是「单文件内形态」断言，
`grep -rl` 只能命中字面串，既不能判定「字段集等价」（同一规则换一套字段名），
也不能表达「>=3 文件」的阈值。重复因此只能事后人肉发现，并随提交线性增长。

活跃文件 = 规则/模板/流程/Skill/配置层（`governance/`、`templates/`、
`workflows/`、`skills/`、`config/` 与仓库根 `OPERATIONS.md`、`README.md`），
**不含** `reports/`、`governance/archive/`、`cli/tests/` —— 历史报告与归档
不是活跃规则，计入会制造噪声。

只 WARN，不阻断提交。误报收敛入口：`config/dup-rules-allow.yaml`。
"""

import re
from pathlib import Path

from .base import ROOT, load_yaml

ALLOW_REL = Path("config") / "dup-rules-allow.yaml"

ACTIVE_GLOBS = (
    "governance/**/*.md",
    "templates/**/*.md",
    "workflows/*.md",
    "skills/**/*.md",
    "config/*.yaml",
    "OPERATIONS.md",
    "README.md",
)

# 04 报告 D1–D8 的八组重复；每组 = 一个规则概念的同义表达集合。
# `fields` 用于「字段集等价」：文件必须同时包含全部字段才算一份副本。
GROUPS = (
    {
        "id": "D1",
        "title": "protected paths / destructive git operations",
        "phrases": (r"protected[- ]paths", r"git clean", r"git reset --hard",
                    r"受保护路径"),
    },
    {
        "id": "D2",
        "title": "language boundary",
        "phrases": (r"LANGUAGE_CONVENTION", r"language-gate", r"语言边界"),
    },
    {
        "id": "D3",
        "title": "completion-report field set",
        "fields": ("## 运行对象", "## 结果", "## 验证", "## 修改文件", "## 偏差"),
    },
    {
        "id": "D4",
        "title": "one decision per turn",
        "phrases": (r"One Decision Per Turn", r"每次一个决策", r"每次只做一个?决策"),
    },
    {
        "id": "D5",
        "title": "evidence-first gate function",
        "phrases": (r"gate function", r"Evidence First"),
    },
    {
        "id": "D6",
        "title": "per-run diagnostic record",
        "phrases": (r"runtime-diagnostic-log", r"diagnostic log", r"诊断记录"),
    },
    {
        "id": "D7",
        "title": "priority hierarchy",
        "phrases": (r"Governance always overrides", r"priority hierarchy",
                    r"优先级层级"),
    },
    {
        "id": "D8",
        "title": "asset classification / responsibility boundary",
        "phrases": (r"DIRECTORY-RESPONSIBILITY", r"Directory Responsibility",
                    r"职责边界"),
    },
)


def _read(path):
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _active_files(root):
    """{repo-relative posix path: Path} for the active rule surface."""
    found = {}
    for pattern in ACTIVE_GLOBS:
        for path in root.glob(pattern):
            if not path.is_file():
                continue
            rel = path.relative_to(root).as_posix()
            if "/archive/" in rel or "/__pycache__/" in rel:
                continue
            found[rel] = path
    return found


def _load_allow(root):
    """({group_id: {allowed file paths}}, error-or-None)."""
    path = Path(root) / ALLOW_REL
    if not path.exists():
        return {}, None
    data = load_yaml(path)
    if not isinstance(data, dict) or "__error__" in data:
        return {}, f"unreadable {ALLOW_REL} — whitelist ignored"
    allowed = {}
    for item in data.get("allow") or []:
        if not isinstance(item, dict):
            continue
        gid = str(item.get("id", "")).strip()
        if gid:
            allowed[gid] = {str(f) for f in (item.get("files") or [])}
    return allowed, None


def _hits(texts, group):
    patterns = [re.compile(p, re.I) for p in group.get("phrases", ())]
    fields = group.get("fields", ())
    matched = []
    for rel, text in texts.items():
        if patterns and any(p.search(text) for p in patterns):
            matched.append(rel)
        elif fields and all(f in text for f in fields):
            matched.append(rel)
    return sorted(matched)


def check_dup_rules(c, root=None):
    """WARN when one rule concept is restated in >=3 active files."""
    r = Path(root or ROOT)
    texts = {rel: _read(path) for rel, path in _active_files(r).items()}
    allowed, error = _load_allow(r)
    if error:
        c.warn(f"dup-rules: {error}")

    for group in GROUPS:
        gid = group["id"]
        skip = allowed.get(gid, set())
        if "*" in skip:
            continue
        files = [rel for rel in _hits(texts, group) if rel not in skip]
        if len(files) < 3:
            continue
        shown = ", ".join(files[:6]) + (" …" if len(files) > 6 else "")
        c.warn(
            f"dup-rules {gid}: {group['title']} is restated in {len(files)} "
            f"active files — keep one SSOT and turn the rest into pointers: "
            f"{shown} (allow via {ALLOW_REL})"
        )
