#!/usr/bin/env python3
"""render-card.py — Task Card md ⇄ JSON 无损往返（P2-3 第①步）。

设计要点（只生成，不切换任何下游消费者）：
  * 结构化「行块」模型：把 md 按 \\n 切成行，每行一个 block，block["text"] 保存该行
    精确文本（含缩进/尾随空格）。渲染 = 以 \\n 连接所有 block 的 text，因此
    render(parse(md)) 与原文**逐字节一致**（含「无末尾换行」「以 frontmatter 开头」
    这两类边角，例如 T-024）。这是本步唯一硬指标。
  * 派生视图：在行块之上按轴标记/模板小节抽取 fields / axes / completion_definition /
    external_actions / acceptance_criteria / quality_checklist / baseline_branch_point /
    evidence_level / stats，供第②③步的 JSON 消费者使用。派生视图不参与渲染。
  * 轴标记常量与正则对齐 tools/checks/task_card.py:58-63（CODE_WORK_MARK / EXTERNAL_MARK /
    AXIS_FIELD）与 tools/contract-eval.py:296-300；小节结构对齐
    templates/prompts/tasks-template.md。

用法：
  python3 tools/render-card.py --roundtrip [--glob GLOB]   # 默认动作：全量往返比对
  python3 tools/render-card.py --md-to-json CARD.md [--out out.json]
  python3 tools/render-card.py --json-to-md card.json [--out out.md]
  python3 tools/render-card.py --stats CARD.md
退出码：--roundtrip 全部一致=0，存在差异=1；--md-to-json 非卡片=2。
本工具只用标准库，不 import cli.*，不修改任何磁盘卡片（roundtrip 只读）。
"""

from __future__ import annotations

import argparse
import glob
import json
import re
import sys
from pathlib import Path

# 仓库根 = ai-system/（tools/ 的上一级）；workspace 根 = 其上一级
REPO = Path(__file__).resolve().parents[1]
WORKSPACE = REPO.parent

SCHEMA_VERSION = 1

# —— 与 tools/checks/task_card.py:58-63 保持一致的轴标记常量（勿改字面量）——
CODE_WORK_MARK = "**完成定义**（**Code Work 轴**）"
EXTERNAL_MARK = "**外部动作**（**External Work 轴**）"
AXIS_FIELD = re.compile(
    r"^\*\*(?P<key>[^*\n]+)\*\*（\*\*(?P<axis>Code Work|External Work) 轴\*\*）[：:](?P<rest>.*)$"
)
# 普通字段行：**字段名**: value（轴字段含内层 ** 不会被此式命中）
FIELD_LINE = re.compile(r"^\*\*(?P<key>[^*\n]+)\*\*(?P<sep>[：:])(?P<rest>.*)$")
# 勾选条目：缩进 - [ ]/[x]/[X] 描述
ITEM_LINE = re.compile(
    r"^(?P<indent>[ \t]*)-(?P<gap>[ \t]+)(?P<marker>\[[ xX]\])(?P<gap2>[ \t]*)(?P<desc>.*)$"
)
# 行尾任务项标识 (C-nn) [type]
ITEM_ID = re.compile(r"\((?P<id>C-\d+)\)\s*\[(?P<type>[a-z-]+)\]\s*$")
HEADING = re.compile(r"^(?P<hashes>#{1,6})[ \t]+(?P<text>.*)$")
BULLET_LINE = re.compile(r"^[ \t]*[-*][ \t]+(?P<rest>.*)$")
# spec 冻结基线：`**Spec 基线**: <path> @ <sha256> (<frozen_at>)`；frozen_at 可省略。
SPEC_BASELINE_VALUE = re.compile(
    r"^(?P<path>.+?)\s+@\s+(?P<sha256>[0-9a-fA-F]{64})(?:\s+\((?P<frozen_at>[^)]*)\))?\s*$"
)
# 结构化合同字段：frontmatter key ↔ md 固定字段名，顺序固定。
CONTRACT_LIST_FIELDS = (
    ("in_scope", "In Scope"),
    ("out_of_scope", "Out of Scope"),
    ("verify", "Verify"),
)
CONTRACT_LABEL_TO_KEY = {label: key for key, label in CONTRACT_LIST_FIELDS}


def _contract_list_line(label, values):
    """把字符串列表渲染为固定字段行（行内逗号分隔）。"""

    return f"**{label}**: {', '.join(str(value) for value in values)}"


def _parse_contract_list(value):
    """解析 `**In Scope**: a, b` 的行内列表；空值返回 []。"""

    text = (value or "").strip()
    if not text:
        return []
    return [part.strip() for part in text.split(",") if part.strip()]


def _contract_anchor_index(texts):
    """定位结构化合同字段的插入点：Spec 基线 > Spec引用 > 标题（跳过标题后空行）。"""

    for prefix in ("**Spec 基线**", "**Spec引用**"):
        index = next((i for i, text in enumerate(texts)
                      if text.lstrip().startswith(prefix)), None)
        if index is not None:
            return index
    title = next((i for i, text in enumerate(texts) if text.startswith("# ")), None)
    if title is None:
        return -1
    while title + 1 < len(texts) and not texts[title + 1].strip():
        title += 1
    return title


ACCEPTANCE_RESULTS_LABEL = "验收结果"
ACCEPTANCE_STATUSES = ("passed", "failed", "pending")
ACCEPTANCE_RESULT_LINE = re.compile(
    r"^[ \t]*[-*][ \t]+(?P<criterion>.+?)\s+—\s+"
    r"(?P<status>passed|failed|pending)(?:；证据：(?P<evidence>.*))?\s*$"
)


def _acceptance_result_line(item):
    """把一条验收结果渲染为固定行：`- criterion — status；证据：evidence`。"""

    criterion = str(item.get("criterion", "")).strip()
    status = str(item.get("status", "")).strip()
    evidence = str(item.get("evidence") or "").strip()
    return f"- {criterion} — {status}；证据：{evidence}"


def _parse_acceptance_result_line(text):
    """解析固定验收结果行；不合法返回 None。"""

    match = ACCEPTANCE_RESULT_LINE.match(text or "")
    if not match:
        return None
    return {
        "criterion": match.group("criterion").strip(),
        "status": match.group("status"),
        "evidence": (match.group("evidence") or "").strip(),
    }


def _acceptance_anchor_index(texts):
    """验收结果段插入点：紧随 `**验收标准**` 小节之后；否则文末。"""

    acceptance_idx = next(
        (i for i, text in enumerate(texts)
         if text.lstrip().startswith("**验收标准**")),
        None,
    )
    if acceptance_idx is None:
        return len(texts)
    index = acceptance_idx + 1
    while index < len(texts):
        stripped = texts[index].lstrip()
        if stripped.startswith("#") or (
                stripped.startswith("**") and FIELD_LINE.match(texts[index])):
            break
        index += 1
    return index



def _spec_baseline_from_value(value):
    """把 `**Spec 基线**` 字段值解析为 spec_baseline 对象；不合法返回 None。"""

    m = SPEC_BASELINE_VALUE.match((value or "").strip())
    if not m:
        return None
    data = {"path": m.group("path").strip(), "sha256": m.group("sha256").lower()}
    frozen = m.group("frozen_at")
    if frozen is not None and frozen.strip():
        data["frozen_at"] = frozen.strip()
    return data


def _spec_baseline_line(spec_baseline):
    """把 spec_baseline 对象渲染为固定 md 字段行；不完整返回 None。"""

    if not isinstance(spec_baseline, dict):
        return None
    path = str(spec_baseline.get("path") or "").strip()
    sha256 = str(spec_baseline.get("sha256") or "").strip()
    if not path or not sha256:
        return None
    line = f"**Spec 基线**: {path} @ {sha256}"
    frozen = spec_baseline.get("frozen_at")
    if frozen not in (None, ""):
        line += f" ({frozen})"
    return line


# 派生视图不采信的行块类型（注释/代码/frontmatter 内部不参与语义抽取）
_NON_SEMANTIC = {
    "comment", "comment_delim",
    "code", "code_fence_delim",
    "frontmatter", "frontmatter_delim",
}

BLOCK_KINDS = {
    "title", "heading", "frontmatter_delim", "frontmatter",
    "comment_delim", "comment", "code_fence_delim", "code",
    "blank", "field", "axis_field", "item", "bullet", "table", "text",
}


class NotACardError(ValueError):
    """输入不是任务卡片（供 CLI 映射到退出码 2）。"""


def _parse_frontmatter(lines):
    """解析文件开头的 --- ... --- frontmatter，返回 dict（朴素 key: value / key: [a, b]）。"""
    data = {}
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        m = re.match(r"^(?P<k>[A-Za-z0-9_-]+)\s*[:：]\s*(?P<v>.*)$", line)
        if not m:
            continue
        key, val = m.group("k"), m.group("v").strip()
        if val.startswith("[") and val.endswith("]"):
            data[key] = [x.strip().strip("\"'") for x in val[1:-1].split(",") if x.strip()]
        else:
            data[key] = val.strip("\"'")
    return data


def _item_from_match(m, line_no, text):
    desc = m.group("desc")
    item_id = item_type = None
    mid = ITEM_ID.search(desc)
    if mid:
        item_id = mid.group("id")
        item_type = mid.group("type")
    return {
        "axis": None,
        "checked": m.group("marker") in ("[x]", "[X]"),
        "text": text,
        "desc": desc,
        "item_id": item_id,
        "type": item_type,
        "line": line_no,
    }


def parse_card(text, source_path=None):
    """把卡片 md 文本解析为 IR（blocks + 派生视图）。render_card 可无损还原。"""
    # split("\n") 保证 "" → [""], join 还原 ""；"a\n" → ["a",""] join 还原 "a\n"
    lines = text.split("\n")
    blocks = []

    # frontmatter 区间
    fm_start = fm_end = -1
    if lines and lines[0].strip() == "---":
        fm_start = 0
        for j in range(1, len(lines)):
            if lines[j].strip() == "---":
                fm_end = j
                break
        if fm_end == -1:
            fm_start = -1  # 未闭合，不当作 frontmatter

    in_comment = False
    in_code = False
    for i, raw in enumerate(lines):
        line_no = i + 1
        stripped = raw.strip()
        block = {"kind": "text", "text": raw, "line": line_no}

        if fm_start <= i <= fm_end:
            block["kind"] = "frontmatter_delim" if i in (fm_start, fm_end) else "frontmatter"
            blocks.append(block)
            continue

        if in_code:
            if stripped.startswith("```"):
                block["kind"] = "code_fence_delim"
                in_code = False
            else:
                block["kind"] = "code"
            blocks.append(block)
            continue

        if in_comment:
            block["kind"] = "comment"
            if "-->" in raw:
                in_comment = False
            blocks.append(block)
            continue

        if stripped.startswith("```"):
            block["kind"] = "code_fence_delim"
            in_code = True
            blocks.append(block)
            continue

        if stripped.startswith("<!--"):
            if "-->" in raw:
                block["kind"] = "comment"
            else:
                block["kind"] = "comment_delim"
                in_comment = True
            blocks.append(block)
            continue

        if stripped == "":
            block["kind"] = "blank"
            blocks.append(block)
            continue

        hm = HEADING.match(raw)
        if hm:
            level = len(hm.group("hashes"))
            block["kind"] = "title" if level == 1 else "heading"
            block["level"] = level
            block["heading_text"] = hm.group("text")
            blocks.append(block)
            continue

        am = AXIS_FIELD.match(raw)
        if am:
            block["kind"] = "axis_field"
            block["axis"] = am.group("axis")
            block["key"] = am.group("key").strip()
            block["value"] = am.group("rest")
            blocks.append(block)
            continue

        fm = FIELD_LINE.match(raw)
        if fm:
            block["kind"] = "field"
            block["key"] = fm.group("key").strip()
            block["sep"] = fm.group("sep")
            block["value"] = fm.group("rest")
            blocks.append(block)
            continue

        im = ITEM_LINE.match(raw)
        if im:
            block["kind"] = "item"
            block.update({k: im.group(k) for k in ("indent", "gap", "marker", "gap2", "desc")})
            block["checked"] = im.group("marker") in ("[x]", "[X]")
            mid = ITEM_ID.search(im.group("desc"))
            if mid:
                block["item_id"] = mid.group("id")
                block["type"] = mid.group("type")
            blocks.append(block)
            continue

        if stripped.startswith("|"):
            block["kind"] = "table"
            blocks.append(block)
            continue

        if BULLET_LINE.match(raw):
            block["kind"] = "bullet"
            blocks.append(block)
            continue

        blocks.append(block)

    card = {
        "schema_version": SCHEMA_VERSION,
        "source_path": str(source_path) if source_path else None,
        "title": None,
        "frontmatter": None,
        "blocks": blocks,
        "fields": [],
        "axes": {
            "code_work": {"present": False, "marker": None, "source": None, "items": []},
            "external_work": {"present": False, "marker": None, "source": None, "items": []},
        },
        "completion_definition": [],
        "external_actions": [],
        "acceptance_criteria": [],
        "acceptance_results": [],
        "quality_checklist": [],
        "baseline_branch_point": None,
        "evidence_level": None,
    }

    if fm_end > fm_start:
        card["frontmatter"] = _parse_frontmatter(lines[fm_start + 1:fm_end])

    # —— 标题 ——
    for b in blocks:
        if b["kind"] == "title":
            card["title"] = b.get("heading_text", b["text"]).strip()
            break
    if card["title"] is None and card["frontmatter"]:
        card["title"] = card["frontmatter"].get("title")

    # —— 顶层字段 + 其后条目/基线键值 ——
    n = len(blocks)
    for i, b in enumerate(blocks):
        if b["kind"] not in ("field", "axis_field"):
            continue
        raw = b["text"]
        if raw[:1] in (" ", "\t"):
            continue  # 缩进行不是顶层字段
        key = b.get("key", "")
        axis = b.get("axis")
        axis_source = "marker" if axis else None
        if axis is None:
            if "完成定义" in key:
                axis, axis_source = "Code Work", "key"
            elif "外部动作" in key:
                axis, axis_source = "External Work", "key"
        field = {
            "key": key,
            "key_raw": raw,
            "axis": axis,
            "axis_source": axis_source,
            "value": b.get("value", ""),
            "line": b["line"],
            "_items": [],
        }
        # 收集紧随其后的条目/基线键值。
        # 轴字段（Code/External Work）与 contract-eval._card_axis_counts 一致：
        # 轴块一直延续到下一个轴/字段行为止，中间的子标题不截断；
        # 普通字段则遇到下一个标题即止。
        is_axis = b["kind"] == "axis_field"
        j = i + 1
        while j < n:
            nb = blocks[j]
            if nb["kind"] in _NON_SEMANTIC:
                j += 1
                continue
            if nb["kind"] in ("field", "axis_field", "title"):
                break
            if nb["kind"] == "heading" and not is_axis:
                break
            if nb["kind"] == "item":
                field["_items"].append(_item_from_match(ITEM_LINE.match(nb["text"]), nb["line"], nb["text"]))
            j += 1
        card["fields"].append(field)
        if key.strip() == "Spec 基线":
            spec = _spec_baseline_from_value(field["value"])
            if spec is not None:
                fm = card.get("frontmatter")
                if not isinstance(fm, dict):
                    fm = {}
                    card["frontmatter"] = fm
                fm["spec_baseline"] = spec
        elif key.strip() in CONTRACT_LABEL_TO_KEY:
            fm = card.get("frontmatter")
            if not isinstance(fm, dict):
                fm = {}
                card["frontmatter"] = fm
            fm[CONTRACT_LABEL_TO_KEY[key.strip()]] = _parse_contract_list(field["value"])

    # —— 验收结果段：**验收结果**: 后的固定 bullet 行 ——
    for i, block in enumerate(blocks):
        if block.get("kind") != "field" or block.get("key", "").strip() != ACCEPTANCE_RESULTS_LABEL:
            continue
        results = []
        j = i + 1
        while j < n:
            candidate = blocks[j]
            if candidate["kind"] in ("blank", "comment"):
                j += 1
                continue
            if candidate["kind"] not in ("bullet", "item", "text"):
                break
            parsed = _parse_acceptance_result_line(candidate["text"])
            if parsed is not None:
                results.append(parsed)
            j += 1
        card["acceptance_results"] = results
        break

    # —— 轴 → 完成定义 / 外部动作 ——
    for field in card["fields"]:
        if field["axis"] == "Code Work" and not card["axes"]["code_work"]["present"]:
            items = field["_items"]
            for it in items:
                it["axis"] = "Code Work"
            card["axes"]["code_work"] = {
                "present": True,
                "marker": CODE_WORK_MARK if field["axis_source"] == "marker" else None,
                "source": field["axis_source"],
                "items": items,
            }
            card["completion_definition"] = items
        elif field["axis"] == "External Work" and not card["axes"]["external_work"]["present"]:
            items = field["_items"]
            for it in items:
                it["axis"] = "External Work"
            card["axes"]["external_work"] = {
                "present": True,
                "marker": EXTERNAL_MARK if field["axis_source"] == "marker" else None,
                "source": field["axis_source"],
                "items": items,
            }
            card["external_actions"] = items
        elif "验收标准" in field["key"]:
            for it in field["_items"]:
                it["axis"] = "acceptance"
            card["acceptance_criteria"] = field["_items"]
        elif "起点提交" in field["key"]:
            bmap = {}
            j = 0
            k = 0
            # 从字段行之后解析 bullet 键值
            idx = next((x for x, bb in enumerate(blocks) if bb is b), None)
            if idx is not None:
                k = idx + 1
                while k < n and blocks[k]["kind"] not in ("field", "axis_field", "title", "heading"):
                    bb = blocks[k]
                    if bb["kind"] == "bullet":
                        bm = BULLET_LINE.match(bb["text"])
                        mm = re.match(r"^(?P<k>[^:：]+)[：:]\s*(?P<v>.*)$", bm.group("rest").strip()) if bm else None
                        if mm:
                            bmap[mm.group("k").strip()] = mm.group("v").strip()
                    k += 1
            card["baseline_branch_point"] = bmap or None
        elif "证据等级" in field["key"]:
            card["evidence_level"] = field["value"].strip() or None

    # —— 代码质量检查（## 代码质量检查 下的 ### 小节）——
    in_qc = False
    current = None
    for b in blocks:
        if b["kind"] in ("title", "heading"):
            text = b.get("heading_text", "")
            if b["kind"] == "heading" and b.get("level") == 2:
                in_qc = "代码质量检查" in text
                current = None
            elif b["kind"] == "heading" and b.get("level") == 3 and in_qc:
                current = {"heading": text.strip(), "items": []}
                card["quality_checklist"].append(current)
            elif b["kind"] == "title":
                in_qc = False
                current = None
            continue
        if in_qc and b["kind"] == "item":
            it = _item_from_match(ITEM_LINE.match(b["text"]), b["line"], b["text"])
            it["axis"] = "quality"
            if current is not None:
                current["items"].append(it)

    # —— 统计 ——
    items = [b for b in blocks if b["kind"] == "item"]
    done = [b for b in items if b.get("checked")]
    code_items = card["axes"]["code_work"]["items"]
    code_done = [it for it in code_items if it["checked"]]
    lines_bytes = len(text.encode("utf-8"))
    card["stats"] = {
        "lines": len(lines),
        "bytes": lines_bytes,
        "item_total": len(items),
        "item_done": len(done),
        "item_pending": len(items) - len(done),
        "code_work_total": len(code_items),
        "code_work_done": len(code_done),
        "code_work_pending": len(code_items) - len(code_done),
    }

    # 给 fields 去掉内部 _items（避免输出冗余；派生视图已单独给出）
    for field in card["fields"]:
        field.pop("_items", None)

    return card


def render_card(card):
    """把 IR 渲染回 md。以 \\n 连接每行精确文本 → 与 parse 的输入逐字节一致。

    兼容 JSON 原生卡：若 frontmatter.spec_baseline 存在但 blocks 里还没有对应
    字段行（例如 CLI 刚写入 metadata），则在 `**Spec引用**` 后补一行；若 blocks
    已含该行则原样输出，绝不重复。无 spec_baseline 的旧卡完全走原路径。
    """
    texts = [b["text"] for b in card["blocks"]]
    fm = card.get("frontmatter")
    spec_baseline = fm.get("spec_baseline") if isinstance(fm, dict) else None
    line = _spec_baseline_line(spec_baseline)
    if line is not None and not any(t.lstrip().startswith("**Spec 基线**") for t in texts):
        idx = next((i for i, t in enumerate(texts) if t.lstrip().startswith("**Spec引用**")), None)
        if idx is None:
            idx = next((i for i, t in enumerate(texts) if t.startswith("# ")), -1)
        texts.insert(idx + 1, line)

    # 结构化合同字段：只在 frontmatter 有非空列表、且 blocks 尚无该行时补渲染。
    contract_lines = []
    if isinstance(fm, dict):
        for key, label in CONTRACT_LIST_FIELDS:
            values = fm.get(key)
            if isinstance(values, list) and values:
                if not any(t.lstrip().startswith(f"**{label}**") for t in texts):
                    contract_lines.append(_contract_list_line(label, values))
    if contract_lines:
        baseline_idx = _contract_anchor_index(texts)
        for offset, contract_line in enumerate(contract_lines):
            texts.insert(baseline_idx + 1 + offset, contract_line)

    # 结构化验收结果：只在顶层 acceptance_results 有值、且 blocks 尚无该段时补渲染。
    results = card.get("acceptance_results")
    if isinstance(results, list) and results and not any(
            t.lstrip().startswith(f"**{ACCEPTANCE_RESULTS_LABEL}**") for t in texts):
        result_lines = [
            _acceptance_result_line(item)
            for item in results
            if isinstance(item, dict) and item.get("criterion") and item.get("status")
        ]
        if result_lines:
            section = [f"**{ACCEPTANCE_RESULTS_LABEL}**:"] + result_lines
            anchor = _acceptance_anchor_index(texts)
            if anchor >= len(texts):
                if texts and texts[-1].strip():
                    section = [""] + section
                texts.extend(section)
            else:
                if texts[anchor].strip():
                    section = section + [""]
                texts[anchor:anchor] = section
    return "\n".join(texts)


def is_card(path, text):
    """判断给定文件是否为任务卡片（目录在 cards/ 下即算；否则用启发式）。"""
    p = Path(path) if path else None
    if p is not None:
        if p.parent.name == "cards":
            return True
        if re.match(r"^T-[0-9A-Za-z_-]+\.md$", p.name):
            return True
    if CODE_WORK_MARK in text or EXTERNAL_MARK in text:
        return True
    if re.search(r"^\*\*完成定义\*\*[：:]", text, re.M):
        return True
    if re.search(r"^\*\*服务\*\*[：:]", text, re.M):
        return True
    if re.search(r"^#\s+T-\d+", text, re.M):
        return True
    return False


def md_to_json(text, source_path=None):
    """md 文本 → IR dict；非卡片抛 NotACardError。"""
    if not is_card(source_path, text):
        raise NotACardError(f"不是任务卡片: {source_path or '<stdin>'}")
    return parse_card(text, source_path)


def validate_card(card, schema=None):
    """轻量自校验：返回错误串列表（空=通过）。不依赖 jsonschema 库。"""
    errs = []
    for key in ("schema_version", "blocks", "fields", "axes",
                "completion_definition", "external_actions", "stats"):
        if key not in card:
            errs.append(f"缺少顶层键 {key}")
    if card.get("schema_version") != SCHEMA_VERSION:
        errs.append(f"schema_version 应为 {SCHEMA_VERSION}")
    blocks = card.get("blocks")
    if not isinstance(blocks, list):
        errs.append("blocks 必须是数组")
        blocks = []
    for i, b in enumerate(blocks):
        if not isinstance(b, dict):
            errs.append(f"block[{i}] 不是对象")
            continue
        if "kind" not in b or "text" not in b:
            errs.append(f"block[{i}] 缺 kind/text")
        elif b["kind"] not in BLOCK_KINDS:
            errs.append(f"block[{i}] 未知 kind={b['kind']!r}")
        elif not isinstance(b["text"], str):
            errs.append(f"block[{i}].text 非字符串")
    if not isinstance(card.get("fields"), list):
        errs.append("fields 必须为数组")
    fm = card.get("frontmatter")
    if fm is not None:
        if not isinstance(fm, dict):
            errs.append("frontmatter 必须为对象或 null")
        elif fm.get("spec_baseline") is not None:
            sb = fm["spec_baseline"]
            if not isinstance(sb, dict):
                errs.append("frontmatter.spec_baseline 必须为对象")
            else:
                path = sb.get("path")
                sha = sb.get("sha256")
                if not isinstance(path, str) or not path.strip():
                    errs.append("spec_baseline.path 必须为非空字符串")
                if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{64}", sha):
                    errs.append("spec_baseline.sha256 必须为 64 位小写十六进制")
                frozen = sb.get("frozen_at")
                if frozen is not None and not isinstance(frozen, str):
                    errs.append("spec_baseline.frozen_at 必须为字符串")
    axes = card.get("axes")
    if not isinstance(axes, dict) or "code_work" not in axes or "external_work" not in axes:
        errs.append("axes 缺 code_work/external_work")
    stats = card.get("stats")
    if not isinstance(stats, dict):
        errs.append("stats 必须为对象")
    else:
        for k in ("lines", "bytes", "item_total", "item_done", "item_pending"):
            if k not in stats:
                errs.append(f"stats 缺 {k}")
    return errs


def roundtrip_file(path):
    """单文件往返：返回 (identical: bool, detail)。只读，不写盘。"""
    data = Path(path).read_bytes()
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        return False, f"非 UTF-8: {exc}"
    card = parse_card(text, path)
    rendered = render_card(card)
    identical = rendered.encode("utf-8") == data
    if identical:
        return True, "identical"
    # 定位首个差异行，便于排查
    a = text.split("\n")
    b = rendered.split("\n")
    first = next((i for i in range(min(len(a), len(b))) if a[i] != b[i]), min(len(a), len(b)))
    return False, f"首个差异行 {first + 1}: in={a[first] if first < len(a) else '<EOF>'!r} out={b[first] if first < len(b) else '<EOF>'!r}"


def resolve_cards(pattern=None, workspace=None):
    """解析卡片路径列表；默认 workspace/**/tasks/cards/*.md。"""
    if pattern:
        return sorted(glob.glob(pattern, recursive=True))
    ws = Path(workspace) if workspace else WORKSPACE
    pat = str(ws / "**" / "tasks" / "cards" / "*.md")
    return sorted(glob.glob(pat, recursive=True))


def _write(out, text):
    if out:
        Path(out).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Task Card md ⇄ JSON 无损往返工具（P2-3 第①步）")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--roundtrip", nargs="?", const="", default=None,
                   metavar="CARD", help="全量/单文件往返比对（默认动作）")
    g.add_argument("--md-to-json", metavar="CARD", help="卡片 md → JSON（stdout 或 --out）")
    g.add_argument("--json-to-md", metavar="JSON", help="JSON → md（stdout 或 --out）")
    g.add_argument("--stats", metavar="CARD", help="打印单张卡片的派生统计")
    ap.add_argument("--glob", dest="glob_pat", default=None, help="往返时使用的 glob（默认 workspace/**/tasks/cards/*.md）")
    ap.add_argument("--workspace", default=None, help="workspace 根（默认 = 仓库父目录）")
    ap.add_argument("--out", default=None, help="输出文件（md-to-json/json-to-md）")
    ap.add_argument("--quiet", action="store_true", help="roundtrip 仅打印汇总")
    args = ap.parse_args(argv)

    # 默认动作：roundtrip
    if args.md_to_json:
        text = Path(args.md_to_json).read_text(encoding="utf-8")
        try:
            card = md_to_json(text, args.md_to_json)
        except NotACardError as exc:
            print(f"[render-card] {exc}", file=sys.stderr)
            return 2
        errs = validate_card(card)
        if errs:
            print("[render-card] schema 自校验失败: " + "; ".join(errs), file=sys.stderr)
            return 1
        _write(args.out, json.dumps(card, ensure_ascii=False, indent=2) + ("\n" if args.out else ""))
        return 0

    if args.json_to_md:
        card = json.loads(Path(args.json_to_md).read_text(encoding="utf-8"))
        errs = validate_card(card)
        if errs:
            print("[render-card] schema 自校验失败: " + "; ".join(errs), file=sys.stderr)
            return 1
        _write(args.out, render_card(card))
        return 0

    if args.stats:
        card = md_to_json(Path(args.stats).read_text(encoding="utf-8"), args.stats)
        print(json.dumps(card["stats"], ensure_ascii=False, indent=2))
        return 0

    # roundtrip（含默认）
    target = args.roundtrip if isinstance(args.roundtrip, str) else ""
    if target:
        paths = [target]
    else:
        paths = resolve_cards(args.glob_pat, args.workspace)
    if args.glob_pat and not target:
        paths = resolve_cards(args.glob_pat, args.workspace)
    total = len(paths)
    bad = []
    for p in paths:
        ok, detail = roundtrip_file(p)
        if not ok:
            bad.append((p, detail))
            if not args.quiet:
                print(f"[DIFF] {p}: {detail}")
        elif not args.quiet:
            print(f"[ OK ] {p}")
    print(f"\n[render-card] roundtrip: {total} 张卡片, identical={total - len(bad)}, diff={len(bad)}")
    if bad:
        for p, detail in bad:
            print(f"  - {p}: {detail}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
