"""上下文固定栈可见化（P1-1 / F01）。

看清「每轮真实固定输入」而非只看编译后骨架。对单个 workflow 计算三段：

1. **编译后的提示词** —— `PromptBuilder().build(workflow, {})`（交给模型的骨架）
2. **always-load 常驻规则集合** —— 按 `loaders/standards-loader.md` 的 `### Always Load`
   清单逐文件统计（当前 9 个 governance 文件；该清单是 always-load 的单一来源）
3. **runtime 全文** —— `templates/runtime/runtime-<workflow>.md`

每段给出 chars / lines / token 估算；三段求和即固定栈合计。01 报告 F01 实测该栈
≈ 91,216 字符（9,454 提示词 + 54,148 always-load + 27,614 runtime），而当时唯一预算
`PROMPT_BUDGET = 9600` 只覆盖 10.4%。

**默认 report-only**：本检查只打印一行 `[INFO]` 数字，即使整轮栈超过阈值也**不产生
error**（最多 warn），因为提案要求先观察两周再定阈值。阈值与是否升格为门禁均为**显式
开关**：

- `AI_CONTEXT_STACK_THRESHOLD`：字符阈值（默认 120000，取自 F01 建议常量）
- `AI_CONTEXT_STACK_GATE=1`：显式升格为 error（默认关闭；观察期后由提案决定）

token 估算口径：CJK 感知的 `ascii/4 + cjk/1.5`（见 `TOKEN_CALIBER`）。纯 `chars/4`
对英文提示词有效，但本仓治理文档 CJK 占比高，单字约 1 token，`chars/4` 会低估约 2 倍
（F01 已指出）；故主口径用混合估算，同时保留 `tokens_chars4` 列以便与 01 报告的
22.8K（= 91,216/4）直接对比。
"""

import os
import re
import sys
from pathlib import Path

from .base import ROOT

# 单个 CJK 字符在主流 tokenizer（含 DeepSeek）里约 1 token；
# 纯 chars/4 只在英文上成立。混合口径在英文/中文之间取折中。
_CJK_RE = re.compile(
    r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uac00-\ud7af]"
)

DEFAULT_THRESHOLD = 120_000
TOKEN_CALIBER = (
    "cjk-aware: ascii_chars/4 + cjk_chars/1.5 "
    "(CJK≈1 token/char, so chars/4 alone undercounts CJK ~2x per F01); "
    "tokens_chars4 column kept for comparability with 01 report's 22.8K"
)


def _tokens_cjk(text):
    """CJK 感知 token 估算：ascii/4 + cjk/1.5。"""
    cjk = len(_CJK_RE.findall(text))
    return round((len(text) - cjk) / 4 + cjk / 1.5)


def _seg(text, path=None):
    return {
        "path": path,
        "chars": len(text),
        "lines": len(text.splitlines()),
        "tokens_chars4": len(text) // 4,
        "tokens_cjk": _tokens_cjk(text),
    }


def always_load_files(root=None):
    """从 loaders/standards-loader.md 的 `### Always Load` 段解析常驻清单。"""
    root = Path(root or ROOT)
    loader = root / "loaders" / "standards-loader.md"
    files = []
    in_section = False
    for line in loader.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            if in_section and stripped.startswith("###"):
                break  # 下一个 ### 小节结束
            if stripped == "### Always Load":
                in_section = True
            continue
        if in_section and stripped.startswith("* "):
            entry = stripped[2:].strip().strip("`").strip()
            if entry.endswith(".md"):
                files.append(entry)
    return files


def compute_context_stack(workflow="develop", root=None):
    """计算 workflow 的固定上下文栈三段并返回结构化结果（不含阈值判定）。"""
    root = Path(root or ROOT)

    segments = {}

    # 1) 编译后的提示词（骨架）
    try:
        sys.path.insert(0, str(root))
        from cli.services.prompt_builder import PromptBuilder

        compiled = PromptBuilder().build(workflow, {})
        segments["compiled_prompt"] = _seg(compiled)
    except Exception as exc:  # pragma: no cover - 仅在损坏的检出版本触发
        segments["compiled_prompt"] = {
            "path": None, "chars": 0, "lines": 0,
            "tokens_chars4": 0, "tokens_cjk": 0, "error": str(exc),
        }

    # 2) always-load 常驻规则集合（逐文件）
    per_file = []
    for rel in always_load_files(root):
        text = (root / rel).read_text(encoding="utf-8")
        per_file.append(_seg(text, rel))
    segments["always_load"] = {
        "files": per_file,
        "chars": sum(f["chars"] for f in per_file),
        "lines": sum(f["lines"] for f in per_file),
        "tokens_chars4": sum(f["tokens_chars4"] for f in per_file),
        "tokens_cjk": sum(f["tokens_cjk"] for f in per_file),
    }

    # 3) runtime 全文
    runtime_rel = f"templates/runtime/runtime-{workflow}.md"
    runtime_path = root / runtime_rel
    if runtime_path.is_file():
        segments["runtime_full"] = _seg(
            runtime_path.read_text(encoding="utf-8"), runtime_rel
        )
    else:
        segments["runtime_full"] = {
            "path": runtime_rel, "chars": 0, "lines": 0,
            "tokens_chars4": 0, "tokens_cjk": 0,
            "error": "runtime file not found",
        }

    total = {
        "chars": sum(s["chars"] for s in segments.values()),
        "lines": sum(s["lines"] for s in segments.values()),
        "tokens_chars4": sum(s["tokens_chars4"] for s in segments.values()),
        "tokens_cjk": sum(s["tokens_cjk"] for s in segments.values()),
    }

    return {
        "workflow": workflow,
        "segments": segments,
        "total": total,
        "token_caliber": TOKEN_CALIBER,
        "threshold_chars": _threshold(),
    }


def _threshold():
    raw = os.environ.get("AI_CONTEXT_STACK_THRESHOLD")
    if not raw:
        return DEFAULT_THRESHOLD
    try:
        return int(raw)
    except ValueError:
        return DEFAULT_THRESHOLD


def _gate_enabled():
    return os.environ.get("AI_CONTEXT_STACK_GATE", "").strip().lower() in (
        "1", "true", "yes", "on",
    )


def check_context_stack(c, root=None):
    """report-only：只报数；超阈值默认只 warn，绝不 error（除非显式 GATE）。"""
    stack = compute_context_stack("develop", root=root)
    total = stack["total"]["chars"]
    threshold = stack["threshold_chars"]
    over = total > threshold
    verdict = "OVER" if over else "under"
    msg = (
        f"context-stack (report-only, F01/P1-1): develop fixed stack = "
        f"{total} chars (~{stack['total']['tokens_cjk']} tok cjk-aware) vs threshold "
        f"{threshold} — {verdict}"
    )
    print(f"  [INFO] {msg}")
    if not hasattr(c, "infos"):
        c.infos = []
    c.infos.append(msg)
    if over:
        if _gate_enabled():
            c.error(
                f"{msg} — over threshold and AI_CONTEXT_STACK_GATE=1 "
                f"(explicit gate mode; default is report-only)"
            )
        else:
            c.warn(
                f"{msg} — report-only, not gating (P1-1: observe two weeks "
                f"before setting a threshold; set AI_CONTEXT_STACK_GATE=1 to gate)"
            )
