"""Task Card JSON 原生存储（P2-3′）。

JSON 是唯一事实源，markdown 由 tools/render-card.py 渲染生成。本模块只负责
路径解析、读写、ID 分配与少量字段编辑；渲染/解析逻辑全部复用 t38 的
render-card.py，避免出现第二套卡片格式实现。
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DEFAULT_WORKSPACE_ROOT = REPO.parent / "workspaces"
SCHEMA_PATH = REPO / "config" / "card-schema.json"
RENDER_CARD_PATH = REPO / "tools" / "render-card.py"

_CARD_ID = re.compile(r"^T-(\d{3,})$")


class CardStoreError(ValueError):
    """卡片存储/输入错误；CLI 映射为退出码 2。"""


def _load_render_card():
    """按文件路径加载 tools/render-card.py（文件名含连字符，不能直接 import）。"""

    if not RENDER_CARD_PATH.is_file():
        raise CardStoreError(f"缺少渲染器: {RENDER_CARD_PATH}")

    name = "ai_system_render_card"

    if name in sys.modules:
        return sys.modules[name]

    spec = importlib.util.spec_from_file_location(name, RENDER_CARD_PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def render_module():
    return _load_render_card()


def load_schema():
    """读取并返回 card-schema.json；缺失/坏 JSON 都是明确错误。"""

    try:
        return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise CardStoreError(f"缺少卡片 schema: {SCHEMA_PATH}") from exc
    except json.JSONDecodeError as exc:
        raise CardStoreError(f"卡片 schema 不是合法 JSON: {exc}") from exc


def workspace_root(path=None):
    return Path(path).expanduser().resolve() if path else DEFAULT_WORKSPACE_ROOT


def _project_root(project, root=None):
    if not project:
        raise CardStoreError("必须提供 --project")
    base = workspace_root(root)
    candidate = Path(project).expanduser()
    if candidate.is_absolute():
        return candidate
    # 允许直接传 workspaces/<project> 或仅项目名
    if candidate.parts and candidate.parts[0] == "workspaces":
        return (base.parent / candidate).resolve()
    return (base / candidate).resolve()


def resolve_cards_dir(project=None, change=None, root=None, create=False,
                      card_dir=None):
    """定位 tasks/cards 目录。

    优先级：显式 --card-dir > --change 指定 > 项目下唯一 change >
    项目根 tasks/cards。找不到时 create=True 会创建项目根目录。
    """

    if card_dir:
        path = Path(card_dir).expanduser()
        if not path.is_absolute():
            path = workspace_root(root) / path
        path = path.resolve()
        if create:
            path.mkdir(parents=True, exist_ok=True)
        return path

    base = _project_root(project, root)

    if change:
        return base / "openspec" / "changes" / change / "tasks" / "cards"

    candidates = sorted(
        p for p in base.glob("openspec/changes/*/tasks/cards") if p.is_dir()
    )
    if len(candidates) == 1:
        return candidates[0]

    local = base / "tasks" / "cards"
    if local.is_dir() or create:
        return local

    if len(candidates) > 1:
        names = ", ".join(p.parents[1].name for p in candidates)
        raise CardStoreError(
            f"项目 {project} 下有多个 change，请用 --change 指定：{names}"
        )

    raise CardStoreError(f"项目 {project} 下没有 tasks/cards（可用 --change 指定）")


def _card_id_from_path(path):
    stem = Path(path).stem
    if _CARD_ID.match(stem):
        return stem
    return None


def existing_card_ids(cards_dir):
    ids = set()
    for path in Path(cards_dir).glob("T-*.*"):
        card_id = _card_id_from_path(path)
        if card_id:
            ids.add(int(card_id.split("-")[1]))
    return ids


def allocate_card_id(cards_dir, requested=None):
    if requested:
        if not _CARD_ID.match(requested):
            raise CardStoreError(f"非法卡片 ID: {requested!r}（应为 T-001）")
        return requested
    used = existing_card_ids(cards_dir)
    return f"T-{max(used, default=0) + 1:03d}"


def generated_card_md(card_id, title, project, change=None, service=None,
                      description=None):
    """生成新卡的初始 markdown；随后立即 parse 成 JSON，md 仅作为首次渲染物。"""

    service = service or project
    change_line = f"- 归属: change {change}" if change else "- 归属: （未指定）"
    desc = description or title
    return "\n".join(
        [
            f"# {card_id}: {title}",
            "",
            f"**服务**: {service}",
            "",
            "**起点提交（branch point）**:",
            f"- repository: {project}",
            "- ref: master",
            "- commit: ⛔ 未记录",
            "- 记录时间: ",
            change_line,
            "- 状态: ⛔ 未记录",
            "",
            "**证据等级**: E1",
            "",
            "**完成定义**（**Code Work 轴**）:",
            f"- [ ] {desc} (C-01) [implementation]",
            "",
            "**外部动作**（**External Work 轴**）:",
            "- [ ] 无 (C-02) [external-action]",
            "",
            "**验收标准**:",
            f"- Given {desc} When 执行 Then 满足验收预期",
            "",
            "## 代码质量检查",
            "",
            "### 基线清单（引用，不逐项展开）",
            "- [ ] 通用 / 安全性 / 语言检查：已按 task-quality-checklist.md 自检通过",
            "",
        ]
    )


def _atomic_write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent)
    )
    os.close(fd)
    tmp = Path(tmp_name)
    try:
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


def validate_ir(card):
    mod = render_module()
    errors = mod.validate_card(card)
    if errors:
        raise CardStoreError("卡片 JSON 校验失败: " + "; ".join(errors))
    return card


def card_to_md(card):
    mod = render_module()
    validate_ir(card)
    return mod.render_card(card)


def md_to_card(text, source_path=None):
    mod = render_module()
    try:
        card = mod.md_to_json(text, source_path)
    except mod.NotACardError as exc:
        raise CardStoreError(str(exc)) from exc
    return validate_ir(card)


def read_card(path):
    path = Path(path)
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise CardStoreError(f"卡片 JSON 不存在: {path}") from exc
    except json.JSONDecodeError as exc:
        raise CardStoreError(f"卡片 JSON 不是合法 JSON: {path}: {exc}") from exc


def write_card(card, json_path, md_path=None):
    """先写 JSON（事实源），再由该 JSON 渲染 md；两者都原子落盘。"""

    validate_ir(card)
    text = json.dumps(card, ensure_ascii=False, indent=2) + "\n"
    _atomic_write(json_path, text)
    if md_path is not None:
        _atomic_write(md_path, card_to_md(card))
    return md_path


def new_card(project, title, change=None, card_id=None, service=None,
             description=None, root=None, card_dir=None, force=False):
    if not title or not str(title).strip():
        raise CardStoreError("必须提供非空 --title")

    cards_dir = resolve_cards_dir(
        project=project,
        change=change,
        root=root,
        create=True,
        card_dir=card_dir,
    )
    card_id = allocate_card_id(cards_dir, card_id)
    json_path = cards_dir / f"{card_id}.json"
    md_path = cards_dir / f"{card_id}.md"

    if not force and (json_path.exists() or md_path.exists()):
        raise CardStoreError(f"卡片已存在: {card_id}（如需覆盖用 --force）")

    text = generated_card_md(
        card_id,
        str(title).strip(),
        project,
        change=change,
        service=service,
        description=description,
    )
    card = md_to_card(text, md_path)
    write_card(card, json_path, md_path)
    return card, json_path, md_path


def _replace_title(card, title):
    for block in card.get("blocks", []):
        if block.get("kind") in ("title", "heading") and block.get("text", "").startswith("# "):
            old = block["text"]
            prefix = old.split(":", 1)[0] + ":"
            block["text"] = f"{prefix} {title}"
            card["title"] = f"{prefix.lstrip('# ').strip()} {title}"
            return
    raise CardStoreError("卡片没有可编辑的一级标题")


def _set_field(card, key, value):
    pattern = re.compile(
        r"^(?P<head>[ \t]*\*\*" + re.escape(key) + r"\*\*[：:])(?P<value>.*)$"
    )
    for block in card.get("blocks", []):
        m = pattern.match(block.get("text", ""))
        if m:
            gap = " " if not value.startswith((" ", "\t")) else ""
            block["text"] = m.group("head") + gap + value
            for field in card.get("fields", []):
                if field.get("key") == key:
                    field["value"] = value
            return
    raise CardStoreError(f"卡片没有字段 {key!r}")


def edit_card(json_path, title=None, sets=None):
    card = read_card(json_path)
    validate_ir(card)
    changed = False
    if title is not None:
        _replace_title(card, title)
        changed = True
    for assignment in sets or []:
        if "=" not in assignment:
            raise CardStoreError(f"--set 需要 KEY=VALUE: {assignment!r}")
        key, value = assignment.split("=", 1)
        _set_field(card, key.strip(), value)
        changed = True
    if not changed:
        raise CardStoreError("edit 至少需要 --title 或 --set KEY=VALUE")
    md_path = Path(json_path).with_suffix(".md")
    write_card(card, json_path, md_path)
    return card, Path(json_path), md_path


def resolve_card_path(value, project=None, change=None, root=None):
    """把 T-001 / path.json / path.md 解析为 JSON 路径。"""

    path = Path(value).expanduser()
    if path.suffix == ".json" and path.is_file():
        return path.resolve()
    if path.suffix == ".md" and path.is_file():
        sibling = path.with_suffix(".json")
        if sibling.is_file():
            return sibling.resolve()
        raise CardStoreError(f"{path} 没有对应的 JSON 事实源")

    if _CARD_ID.match(path.stem if path.suffix else path.name):
        cards_dir = resolve_cards_dir(project=project, change=change, root=root)
        candidate = cards_dir / f"{path.stem if path.suffix else path.name}.json"
        if candidate.is_file():
            return candidate.resolve()
        raise CardStoreError(f"找不到卡片: {candidate}")

    if path.is_file():
        return path.resolve()
    raise CardStoreError(f"找不到卡片: {value}")


def show_card(value, project=None, change=None, root=None, fmt="json"):
    json_path = resolve_card_path(value, project=project, change=change, root=root)
    card = read_card(json_path)
    if fmt == "md":
        return card_to_md(card)
    return json.dumps(card, ensure_ascii=False, indent=2) + "\n"


def list_cards(project=None, change=None, root=None, card_dir=None,
               as_json=False):
    cards_dir = resolve_cards_dir(
        project=project, change=change, root=root, card_dir=card_dir
    )
    entries = []
    for json_path in sorted(cards_dir.glob("T-*.json")):
        try:
            card = read_card(json_path)
            entries.append(
                {
                    "id": json_path.stem,
                    "json": str(json_path),
                    "md": str(json_path.with_suffix(".md")),
                    "title": card.get("title"),
                    "md_exists": json_path.with_suffix(".md").is_file(),
                }
            )
        except CardStoreError as exc:
            entries.append(
                {
                    "id": json_path.stem,
                    "json": str(json_path),
                    "md": str(json_path.with_suffix(".md")),
                    "title": None,
                    "error": str(exc),
                }
            )
    if as_json:
        return json.dumps(entries, ensure_ascii=False, indent=2) + "\n"
    lines = []
    for entry in entries:
        status = "" if entry.get("md_exists") else " [md missing]"
        if entry.get("error"):
            status = f" [ERROR: {entry['error']}]"
        lines.append(f"{entry['id']}\t{entry.get('title') or ''}{status}")
    return "\n".join(lines) + ("\n" if lines else "")
