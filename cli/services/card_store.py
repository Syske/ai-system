"""Task Card JSON 原生存储（P2-3′）。

JSON 是唯一事实源，markdown 由 tools/render-card.py 渲染生成。本模块只负责
路径解析、读写、ID 分配与少量字段编辑；渲染/解析逻辑全部复用 t38 的
render-card.py，避免出现第二套卡片格式实现。
"""

from __future__ import annotations

import hashlib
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


def spec_baseline_metadata(spec_path):
    """计算 spec 冻结基线：相对仓库根路径 + 原始字节 sha256。"""
    path = Path(spec_path).expanduser()
    if not path.is_file():
        raise CardStoreError(f"spec 文件不存在: {spec_path}")
    resolved = path.resolve()
    try:
        relative = os.path.relpath(resolved, REPO)
    except ValueError:
        relative = str(resolved)
    return {
        "path": Path(relative).as_posix(),
        "sha256": hashlib.sha256(resolved.read_bytes()).hexdigest(),
    }


def _set_spec_baseline(card, spec_path):
    """把 spec_baseline 写入卡片 IR：frontmatter 元数据 + `**Spec引用**` 下一行。"""
    metadata = spec_baseline_metadata(spec_path)
    frontmatter = card.get("frontmatter")
    if not isinstance(frontmatter, dict):
        frontmatter = {}
    frontmatter["spec_baseline"] = metadata
    card["frontmatter"] = frontmatter

    render = render_module()
    line_text = render._spec_baseline_line(metadata)
    blocks = card.get("blocks", [])

    existing = next(
        (i for i, block in enumerate(blocks)
         if str(block.get("text", "")).lstrip().startswith("**Spec 基线**")),
        None,
    )
    if existing is not None:
        block = blocks[existing]
        block["text"] = line_text
        block["kind"] = "field"
        block["key"] = "Spec 基线"
        block["sep"] = ":"
        block["value"] = line_text.split(":", 1)[1]
        return card

    ref_index = next(
        (i for i, block in enumerate(blocks)
         if str(block.get("text", "")).lstrip().startswith("**Spec引用**")),
        None,
    )
    if ref_index is None:
        title_index = next(
            (i for i, block in enumerate(blocks)
             if str(block.get("text", "")).startswith("# ")),
            -1,
        )
        ref_block = {
            "kind": "field", "key": "Spec引用", "sep": ":",
            "value": " " + metadata["path"],
            "text": f"**Spec引用**: {metadata['path']}",
            "line": title_index + 2,
        }
        blocks.insert(title_index + 1, ref_block)
        ref_index = title_index + 1

    baseline_block = {
        "kind": "field", "key": "Spec 基线", "sep": ":",
        "value": line_text.split(":", 1)[1],
        "text": line_text, "line": ref_index + 2,
    }
    blocks.insert(ref_index + 1, baseline_block)
    return card


_CONTRACT_FIELDS = (
    ("in_scope", "In Scope"),
    ("out_of_scope", "Out of Scope"),
    ("verify", "Verify"),
)


def _set_contract_fields(card, in_scope=None, out_of_scope=None, verify=None):
    """写入结构化合同字段：frontmatter 数组 + 紧随 Spec 基线的固定 md 行。

    只处理显式传入（非 None）的列表；空列表表示删除该字段。未传入的字段不动。
    """
    provided = {
        "in_scope": in_scope,
        "out_of_scope": out_of_scope,
        "verify": verify,
    }
    if all(value is None for value in provided.values()):
        return False

    frontmatter = card.get("frontmatter")
    if not isinstance(frontmatter, dict):
        frontmatter = {}
    for key, _label in _CONTRACT_FIELDS:
        values = provided[key]
        if values is None:
            continue
        normalized = []
        for value in values:
            text = str(value).strip()
            if not text:
                raise CardStoreError("结构化合同字段包含空值")
            normalized.append(text)
        if normalized:
            frontmatter[key] = normalized
        else:
            frontmatter.pop(key, None)
    card["frontmatter"] = frontmatter

    render = render_module()
    blocks = card.get("blocks", [])
    labels = {label for _key, label in _CONTRACT_FIELDS}
    blocks = [
        block for block in blocks
        if not any(str(block.get("text", "")).lstrip().startswith(f"**{label}**")
                   for label in labels)
    ]

    lines = []
    for key, label in _CONTRACT_FIELDS:
        values = frontmatter.get(key)
        if isinstance(values, list) and values:
            lines.append((label, render._contract_list_line(label, values)))
    if lines:
        anchor = render._contract_anchor_index([block.get("text", "") for block in blocks])
        new_blocks = []
        for offset, (label, line_text) in enumerate(lines, start=1):
            new_blocks.append({
                "kind": "field", "key": label, "sep": ":",
                "value": line_text.split(":", 1)[1],
                "text": line_text, "line": anchor + 1 + offset,
            })
        blocks[anchor + 1:anchor + 1] = new_blocks
    card["blocks"] = blocks
    return True


_ACCEPTANCE_STATUSES = ("passed", "failed", "pending")


def _parse_acceptance_result_arg(value):
    """解析 `criterion|status|evidence`；坏格式/坏 status 抛 CardStoreError。"""

    text = str(value or "").strip()
    parts = text.split("|", 2)
    if len(parts) != 3:
        raise CardStoreError(
            '--acceptance-result 需要 "criterion|status|evidence": %r' % (value,)
        )
    criterion, status, evidence = (part.strip() for part in parts)
    if not criterion:
        raise CardStoreError("--acceptance-result 的 criterion 不能为空")
    status = status.lower()
    if status not in _ACCEPTANCE_STATUSES:
        raise CardStoreError(
            '--acceptance-result 的 status 必须是 passed/failed/pending: %r' % (status,)
        )
    return {"criterion": criterion, "status": status, "evidence": evidence}


def _set_acceptance_results(card, raw_results=None, clear=False):
    """写入/替换/清空顶层 acceptance_results，并同步 `**验收结果**` 段。"""
    if raw_results is None and not clear:
        return False
    results = [] if clear else [_parse_acceptance_result_arg(item) for item in raw_results]

    render = render_module()
    blocks = card.get("blocks", [])
    label = render.ACCEPTANCE_RESULTS_LABEL
    start = next(
        (i for i, block in enumerate(blocks)
         if block.get("kind") == "field" and block.get("key", "").strip() == label),
        None,
    )
    if start is not None:
        end = start + 1
        while end < len(blocks) and blocks[end].get("kind") in ("bullet", "item", "text"):
            end += 1
        del blocks[start:end]
        if not results and start > 0 and start < len(blocks):
            if blocks[start - 1].get("kind") == "blank" and blocks[start].get("kind") == "blank":
                del blocks[start]

    if results:
        section = [{
            "kind": "field", "key": label, "sep": ":",
            "value": "", "text": f"**{label}**:", "line": 1,
        }]
        section.extend({
            "kind": "bullet", "text": render._acceptance_result_line(item), "line": 1,
        } for item in results)
        anchor = render._acceptance_anchor_index([block.get("text", "") for block in blocks])
        if anchor >= len(blocks):
            if blocks and blocks[-1].get("kind") != "blank":
                section.insert(0, {"kind": "blank", "text": "", "line": 1})
            blocks.extend(section)
        else:
            if blocks[anchor].get("kind") != "blank":
                section.append({"kind": "blank", "text": "", "line": 1})
            blocks[anchor:anchor] = section
        for offset, block in enumerate(blocks):
            block["line"] = offset + 1

    card["blocks"] = blocks
    if results:
        card["acceptance_results"] = results
    else:
        card.pop("acceptance_results", None)
    return True


def generated_card_md(card_id, title, project, change=None, service=None,
                      description=None, spec=None):
    """生成新卡的初始 markdown；随后立即 parse 成 JSON，md 仅作为首次渲染物。"""

    service = service or project
    change_line = f"- 归属: change {change}" if change else "- 归属: （未指定）"
    desc = description or title
    spec_lines = [f"**Spec引用**: {spec}", ""] if spec else []
    return "\n".join(
        [
            f"# {card_id}: {title}",
            "",
            "- **Status**: ready",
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
            *spec_lines,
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


def verification_source(path):
    if path.suffix != ".md":
        return path
    for suffix in (".card.json", ".json"):
        source = path.with_suffix(suffix)
        if source.is_file():
            return source
    return path


def read_verification_card(source):
    if source.suffix != ".md":
        return read_card(source)
    render = render_module()
    try:
        return render.md_to_json(source.read_text(encoding="utf-8"), source_path=str(source))
    except render.NotACardError as exc:
        raise CardStoreError(str(exc)) from exc


def verification_entries(card):
    if not isinstance(card, dict):
        return []
    frontmatter = card.get("frontmatter")
    if isinstance(frontmatter, dict) and isinstance(frontmatter.get("verify"), list):
        return frontmatter["verify"]
    entries = card.get("verify")
    return entries if isinstance(entries, list) else []


def scoped_verification_commands(workspace, scope):
    from cli.services.run_log import task_key

    if scope is None or task_key(*scope) is None:
        raise CardStoreError("任务范围不明确")
    project, change, task = scope
    directory = workspace / "workspaces" / project
    if change is not None:
        directory = directory / "openspec" / "changes" / change
    path = directory / "tasks" / "cards" / f"{task.strip()}.md"
    source = verification_source(path)
    if not source.is_file() or source.resolve() != source:
        raise CardStoreError(f"找不到范围内的任务卡: {path}")
    entries = verification_entries(read_verification_card(source))
    if not entries or any(not isinstance(command, str) or not command.strip() or "\x00" in command
                          for command in entries):
        raise CardStoreError(f"任务卡缺少有效的 verify 命令: {source}")
    return source, entries


def write_card(card, json_path, md_path=None):
    """先写 JSON（事实源），再由该 JSON 渲染 md；两者都原子落盘。"""

    validate_ir(card)
    text = json.dumps(card, ensure_ascii=False, indent=2) + "\n"
    _atomic_write(json_path, text)
    if md_path is not None:
        _atomic_write(md_path, card_to_md(card))
    return md_path


def new_card(project, title, change=None, card_id=None, service=None,
             description=None, root=None, card_dir=None, force=False,
             spec=None, in_scope=None, out_of_scope=None, verify=None):
    if not title or not str(title).strip():
        raise CardStoreError("必须提供非空 --title")

    spec_relative = None
    if spec:
        spec_relative = spec_baseline_metadata(spec)["path"]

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
        spec=spec_relative,
    )
    card = md_to_card(text, md_path)
    if spec:
        _set_spec_baseline(card, spec)
    _set_contract_fields(card, in_scope=in_scope, out_of_scope=out_of_scope, verify=verify)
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


# —— 字段行编辑（G1/G2/G4）——
# 字段标记 `**Key**:`；同一行可写多个字段 `- **Priority**: P1 / **Status**: ready / ...`。
# 非语义行块（注释/代码/frontmatter）不参与字段编辑。
_FIELD_MARKER_ANY = re.compile(r"\*\*(?P<key>[^*\n]+)\*\*[：:]")
_ANCHOR_PREFIX = re.compile(r"^[ \t]*(?:[-*][ \t]+)?$")
_NON_EDITABLE_KINDS = {
    "comment", "comment_delim", "code", "code_fence_delim",
    "frontmatter", "frontmatter_delim",
}


def _field_marker(key):
    return re.compile(r"\*\*" + re.escape(key) + r"\*\*[：:]")


def _is_field_start(text, pos):
    """pos 之后是否紧跟另一个 `**Key**:` 字段标记（用于识别行内多字段分隔符）。"""

    return _FIELD_MARKER_ANY.match(text, pos) is not None


def _available_field_keys(card):
    """列出卡内实际存在的字段键（含 `- **Key**:` 与行内多字段形式），供报错提示。"""

    keys = []
    for field in card.get("fields", []):
        key = str(field.get("key") or "").strip()
        if key and key not in keys:
            keys.append(key)
    for block in card.get("blocks", []):
        if block.get("kind") in _NON_EDITABLE_KINDS:
            continue
        for match in _FIELD_MARKER_ANY.finditer(str(block.get("text", ""))):
            key = match.group("key").strip()
            if key and key not in keys:
                keys.append(key)
    return keys


def _no_field_error(card, key):
    available = _available_field_keys(card)
    keys_text = ", ".join(available) if available else "（无可编辑字段）"
    hint = ""
    if any(item.lower() == str(key).lower() for item in available):
        hint = "（注意键名区分大小写）"
    return CardStoreError(f"卡片没有字段 {key!r}；可用键: {keys_text}{hint}")


def _field_value_bounds(text, marker_match):
    """定位字段值在当前行内的结束下标。

    行内多字段以「 / 」分隔且分隔符后紧跟另一个 `**Key**:` 标记；命中则只替换
    本字段的值段（返回 (end, True)）。否则值延伸至行尾（返回 (len, False)）。
    """

    start = marker_match.end()
    search_from = start
    while True:
        sep = text.find(" / ", search_from)
        if sep == -1:
            return len(text), False
        if _is_field_start(text, sep + 3):
            return sep, True
        search_from = sep + 3


def _set_field(card, key, value):
    """替换字段值；支持行首 `**Key**:`、项目符号 `- **Key**:` 与行内多字段行。

    多处出现（歧义）或无法安全定位值边界时抛 CardStoreError，绝不静默改坏其它字段。
    """

    marker = _field_marker(key)
    matches = []
    for block in card.get("blocks", []):
        if block.get("kind") in _NON_EDITABLE_KINDS:
            continue
        text = str(block.get("text", ""))
        for match in marker.finditer(text):
            matches.append((block, match))
    if not matches:
        raise _no_field_error(card, key)
    if len(matches) > 1:
        lines = ", ".join(str(block.get("line")) for block, _ in matches)
        raise CardStoreError(
            f"字段 {key!r} 在卡片中出现 {len(matches)} 处（行 {lines}），"
            "歧义无法确定目标，拒绝编辑（避免写坏其它字段）"
        )

    block, match = matches[0]
    text = str(block.get("text", ""))
    value_end, inline = _field_value_bounds(text, match)
    segment = text[match.end():value_end]
    if _FIELD_MARKER_ANY.search(segment):
        raise CardStoreError(
            f"字段 {key!r} 所在行混有其它字段且缺少「 / 」分隔，无法安全定位其值边界，"
            f"拒绝编辑: {text!r}"
        )
    gap = " " if not value.startswith((" ", "\t")) else ""
    prefix = text[:match.start()]
    if inline:
        # 行内多字段：只替换本字段的值段，保留同一行其它字段。
        block["text"] = text[:match.end()] + gap + value + text[value_end:]
    elif _ANCHOR_PREFIX.match(prefix):
        # 单字段行（可带项目符号/缩进）：替换冒号后到行尾的全部内容。
        block["text"] = text[:match.end()] + gap + value
    else:
        raise CardStoreError(
            f"字段 {key!r} 不在行首且无法识别行内多字段分隔，拒绝编辑: {text!r}"
        )
    for field in card.get("fields", []):
        if field.get("key") == key:
            field["value"] = value
            field["key_raw"] = block["text"]
    return block["text"]


def edit_card(json_path, title=None, sets=None, spec=None, in_scope=None,
              out_of_scope=None, verify=None, acceptance_results=None,
              clear_acceptance_results=False):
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
    if spec is not None:
        _set_spec_baseline(card, spec)
        changed = True
    if _set_contract_fields(card, in_scope=in_scope, out_of_scope=out_of_scope, verify=verify):
        changed = True
    if _set_acceptance_results(
            card, raw_results=acceptance_results, clear=clear_acceptance_results):
        changed = True
    if not changed:
        raise CardStoreError(
            "edit 至少需要 --title / --set / --spec / --in-scope / --out-of-scope "
            "/ --verify / --acceptance-result / --clear-acceptance-results"
        )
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


def list_stale(project=None, change=None, root=None, card_dir=None):
    """列出 spec_baseline 已失效（mismatch）或 spec 文件缺失（missing）的卡。

    输出固定 `card_id<TAB>path<TAB>status`，无 spec_baseline 的旧卡不计。
    卡片目录不存在时输出 `no cards` 并返回空，不视为错误。
    """
    try:
        cards_dir = resolve_cards_dir(
            project=project, change=change, root=root, card_dir=card_dir
        )
    except CardStoreError:
        return "no cards\n"
    if not cards_dir.is_dir():
        return "no cards\n"

    lines = []
    for json_path in sorted(cards_dir.glob("T-*.json")):
        try:
            card = read_card(json_path)
        except CardStoreError:
            continue
        frontmatter = card.get("frontmatter")
        baseline = frontmatter.get("spec_baseline") if isinstance(frontmatter, dict) else None
        if not isinstance(baseline, dict):
            continue
        relative = str(baseline.get("path") or "").strip()
        expected = str(baseline.get("sha256") or "").strip().lower()
        if not relative or not expected:
            continue
        spec_path = Path(relative)
        if not spec_path.is_absolute():
            spec_path = REPO / spec_path
        if not spec_path.is_file():
            lines.append(f"{json_path.stem}\t{relative}\tmissing")
            continue
        actual = hashlib.sha256(spec_path.read_bytes()).hexdigest()
        if actual != expected:
            lines.append(f"{json_path.stem}\t{relative}\tmismatch")
    return "\n".join(lines) + ("\n" if lines else "")
