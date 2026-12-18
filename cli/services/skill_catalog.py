"""Skill Catalog — 只读薄投影（P117 Phase 1）。

消费 `cli/services/skill_scan.py` 的扫描结果（其底层复用
`tools/skill_index.py` 的共享递归发现），输出稳定的技能目录条目：

- **稳定 id**：
  - core（`skills/`）：`skill:<相对 skills/ 的路径各部分用 : 连接>`
  - extensions / coolcollege / global / local：`skill:<source>:<相对 source root 的路径各部分用 : 连接>`
  - 已被 `main-chain:` 覆盖的同一 realpath 保留 canonical id `main-chain:<name>`（不生成第二份 `skill:` 条目）
- **跨 kind 去重**：以 realpath 为键；main-chain canonical 优先；投影中 main-chain 条目
  补 description/source 供 `capabilities skill` 展示（source 取扫描来源，如 extensions）。
- **薄投影**：不自行扫描、不读第二份根配置（根配置仍由 `config/skill-groups.yaml`
  经 `skill_scan` 消费）；description 一律来自 `SKILL.md` frontmatter。
- **只读**：无写盘、无缓存、无网络。

用法（CLI 子面在 `cli/services/capabilities.py` 的 `capabilities skill`）：
  aic capabilities skill list [--source SOURCE] [--detail] [--json]
  aic capabilities skill find <query> [--source SOURCE] [--json]
  aic capabilities skill show <id|name> [--content] [--json]
"""

from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from pathlib import Path

from cli.services import skill_scan
from cli.services.frontmatter import read_frontmatter

STATUS_AVAILABLE = "available"
EVIDENCE_DECLARED = "declared"

COMPACT_FIELDS = ("id", "kind", "name", "source", "path")
DETAIL_FIELDS = COMPACT_FIELDS + (
    "description",
    "aliases",
    "triggers",
    "produces",
    "artifact_target",
)

_POINTER_FIELDS = (
    "id",
    "kind",
    "entrypoint",
    "path",
    "status",
    "aliases",
    "evidence_level",
    "verified_at",
)


class SkillCatalogError(Exception):
    """Skill Catalog 查询基类错误。"""


class UnknownSkill(SkillCatalogError):
    """未找到技能：精确拒绝，不做模糊猜测。"""

    def __init__(self, token):
        super().__init__(token)
        self.token = token


class AmbiguousSkill(SkillCatalogError):
    """裸名命中多个候选（含跨 kind 同名，如 workflow vs skill）。"""

    def __init__(self, token, candidates):
        super().__init__(token)
        self.token = token
        self.candidates = candidates


def _default_root():
    return Path(__file__).resolve().parents[2]


def _load_yaml(path):
    try:
        from cli.utils.yaml import load_yaml
    except ImportError:  # pragma: no cover
        return {}

    try:
        data = load_yaml(path)
    except OSError:
        return {}

    return data if isinstance(data, dict) else {}


def _iso_from_mtime(path):
    try:
        mtime = path.stat().st_mtime
    except OSError:
        return None

    return datetime.fromtimestamp(mtime, tz=timezone.utc).isoformat(timespec="seconds")


def _rel_posix(path, root):
    try:
        rel = os.path.relpath(str(path), str(root))
    except ValueError:  # pragma: no cover - 跨盘符等极端情况
        rel = str(path)

    return Path(rel).as_posix()


def _scalar(value):
    if value is None:
        return None

    text = str(value).strip()

    return text or None


def _normalize_triggers(data):
    """frontmatter `triggers`（列表）或 `trigger`（字符串）→ 字符串数组。"""

    raw = data.get("triggers")

    if raw is None:
        raw = data.get("trigger")

    values = []

    def add(value):
        if value is None:
            return
        if isinstance(value, (list, tuple)):
            for item in value:
                add(item)
            return
        for part in re.split(r"[\n,，]", str(value)):
            part = part.strip()
            if part:
                values.append(part)

    add(raw)

    out = []
    seen = set()

    for value in values:
        if value not in seen:
            seen.add(value)
            out.append(value)

    return out


def _main_chain_map(root):
    """realpath(entrypoint) → main-chain skill 名（canonical 去重映射）。"""

    data = _load_yaml(root / "config" / "main-chain-capabilities.yaml")

    capabilities = data.get("capabilities") or {}

    mapping = {}

    for phase in sorted(capabilities):
        for item in capabilities[phase] or []:
            skill = item.get("skill")

            if not skill:
                continue

            declared = (item.get("path") or "").rstrip("/")

            if not declared:
                declared = f"extensions/{skill}"

            if declared.startswith("skills/"):
                # 核心技能已由 skills/ 覆盖，不重复登记。
                continue

            base = root.parent / declared

            entry = None

            for name in ("SKILL.md", "skill.md"):
                candidate = base / name
                if candidate.exists():
                    entry = candidate
                    break

            if entry is None:
                continue

            mapping[os.path.realpath(entry)] = skill

    return mapping


def _local_root(skill_md):
    """定位 local 技能所属的 `.opencode|.claude|.agents/skills` 根目录。"""

    directory = Path(skill_md).parent

    for ancestor in (directory, *directory.parents):
        if ancestor.name == "skills" and ancestor.parent.name in (
            ".opencode",
            ".claude",
            ".agents",
        ):
            return ancestor

    return directory.parent


def _skill_id(root, source, skill_md, roots):
    """稳定 id：core 不带 source 前缀；其余 `skill:<source>:<rel path : joined>`。"""

    path = Path(skill_md)

    if source == "core":
        base = root / "skills"
    elif source in roots:
        base = Path(roots[source])
    elif source == "global":
        base = Path.home() / ".agents" / "skills"
    elif source == "local":
        base = _local_root(path)
    else:  # pragma: no cover - 未知来源按目录名兜底
        base = path.parent.parent

    try:
        rel = path.parent.resolve().relative_to(Path(base).resolve())
    except ValueError:  # pragma: no cover - 路径异常兜底
        rel = Path(path.parent.name)

    parts = rel.parts or (path.parent.name,)

    joined = ":".join(parts)

    if source == "core":
        return f"skill:{joined}"

    return f"skill:{source}:{joined}"


def _item_from_scan(root, roots, main_chain, scan_item):
    skill_md = Path(scan_item["path"])

    source = scan_item["source"]

    real = os.path.realpath(skill_md)

    try:
        text = skill_md.read_text(encoding="utf-8")
    except OSError:
        text = ""

    data, _ = read_frontmatter(text)

    if not isinstance(data, dict):
        data = {}

    description = str(scan_item.get("description") or "").strip()

    if not description:
        description = re.sub(r"\s+", " ", str(data.get("description") or "")).strip()

    name = str(scan_item.get("name") or skill_md.parent.name).strip()

    rel_path = _rel_posix(skill_md, root)

    canonical = main_chain.get(real)

    if canonical:
        cid = f"main-chain:{canonical}"
        kind = "main-chain"
    else:
        cid = _skill_id(root, source, skill_md, roots)
        kind = "skill"

    return {
        "id": cid,
        "kind": kind,
        "name": name,
        "source": source,
        "path": rel_path,
        "entrypoint": rel_path,
        "description": description,
        "aliases": [name],
        "triggers": _normalize_triggers(data),
        "produces": _scalar(data.get("produces")),
        "artifact_target": _scalar(data.get("artifact_target")),
        "status": STATUS_AVAILABLE,
        "evidence_level": EVIDENCE_DECLARED,
        "verified_at": _iso_from_mtime(skill_md),
    }


def build_catalog(ai_root=None):
    """构建完整技能目录投影（含 detail 字段），按 id 排序，确定性输出。"""

    root = Path(ai_root).resolve() if ai_root is not None else _default_root()

    roots = skill_scan._skill_roots(root, skill_scan.env.DEFAULT_ENV)

    main_chain = _main_chain_map(root)

    items = {}

    for scan_item in skill_scan.scan(root):
        item = _item_from_scan(root, roots, main_chain, scan_item)
        # 同一 canonical id 仅保留一份（例如多阶段声明同一 main-chain skill）。
        existing = items.get(item["id"])
        if existing is not None:
            if existing["path"] == item["path"]:
                continue
            # P117 O2：不同路径映射到同一 id 不静默丢弃（如两个 local root
            # 下的同名技能）；显式报告冲突，由调用方修正目录/命名。
            raise SkillCatalogError(
                f"duplicate skill id {item['id']}: "
                f"{existing['path']} vs {item['path']}"
            )
        items[item["id"]] = item

    return [items[key] for key in sorted(items)]


def capability_entries(ai_root=None):
    """pointer-only 注册表条目（仅 kind=skill；main-chain 仍由既有派生覆盖）。"""

    entries = []

    for item in build_catalog(ai_root):
        if item["kind"] != "skill":
            continue
        entries.append({field: item[field] for field in _POINTER_FIELDS})

    return entries


def compact(item):
    return {field: item.get(field) for field in COMPACT_FIELDS}


def detail(item):
    return {field: item.get(field) for field in DETAIL_FIELDS}


def find(query, source=None, ai_root=None):
    """按 name/description/alias 子串匹配（大小写不敏感）；无结果返回 []。"""

    needle = str(query or "").strip().lower()

    if not needle:
        return []

    matches = []

    for item in build_catalog(ai_root):
        if source and item["source"] != source:
            continue
        haystack = [item["name"].lower(), (item["description"] or "").lower()]
        haystack.extend(alias.lower() for alias in item["aliases"])
        if any(needle in text for text in haystack):
            matches.append(item)

    return matches


def show(token, ai_root=None, extra_candidates=None):
    """按 id 精确命中优先，其次裸名；裸名多命中 → AmbiguousSkill。"""

    items = build_catalog(ai_root)

    exact = [item for item in items if item["id"] == token]

    if exact:
        return exact[0]

    bare = [item for item in items if token in item["aliases"] or item["name"] == token]

    candidates = [{"id": item["id"], "kind": item["kind"]} for item in bare]
    candidates.extend(extra_candidates or [])

    unique = []
    seen = set()

    for candidate in candidates:
        if candidate["id"] in seen:
            continue
        seen.add(candidate["id"])
        unique.append(candidate)

    if not bare:
        raise UnknownSkill(token)

    if len(unique) > 1:
        raise AmbiguousSkill(token, unique)

    return bare[0]


def read_content(item, ai_root=None):
    """读取条目的完整 SKILL.md 文本（供 `show --content`）。"""

    root = Path(ai_root).resolve() if ai_root is not None else _default_root()

    path = root / item["entrypoint"]

    return path.read_text(encoding="utf-8")
