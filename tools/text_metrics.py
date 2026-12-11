"""CJK / 非散文判定的单一实现（t98）。纯函数、零第三方依赖（仅标准库 re / pathlib）。

背景：语言门禁（tools/language-gate.py）与若干静态检查各自维护了一份「CJK 检测 /
非散文文件识别」逻辑，存在分叉风险。本模块把**语言门禁口径**的那一套提取为单一实现，
供 language-gate 复用；其它工具（repo-lint / format-check）的语言规则口径不同（基于
「含 CJK 的行数阈值」或「布尔存在性」，而非 CJK/ASCII 占比），只有在逐字节等价时才应
替换——详见各文件内注释与 t98 报告。

对外 API：
  strip_code_blocks(text)                 去除 ``` 围栏代码块与行内 `code`
  cjk_ascii_counts(text)                  -> (cjk_count, ascii_letter_count)（行级过滤后）
  cjk_ratio(text)                         面向用户正文的 CJK 占比（无内容记 1.0）
  classify(ratio, pass_th=0.20, fail_th=0.10) -> "PASS"/"WARN"/"FAIL"
  is_non_prose_path(path)                 扩展名级：机器/源码文件 -> True
  is_non_prose_text(text)                 内容级启发式：frontmatter/键值占绝对多数 -> True
  skip_reason(text, file_path=None)       综合判定非散文原因（供 language-gate 复用）
"""

from __future__ import annotations

import re
from pathlib import Path

# CJK 统一表意文字（基本区 + 扩展 A），与 language-gate 原实现保持一致。
CJK_RE = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf]")
ASCII_LETTER_RE = re.compile(r"[A-Za-z]")
# 双语标题白名单：`## 中文 / English` 这类行（中文斜杠英文），是约定的混合标题模式
BILINGUAL_HEADING_RE = re.compile(r"^\s*#{1,6}\s*\S.{0,80}?\s*/\s*\S.{0,80}\s*$")
# 表格分隔线 / 纯符号行
SEPARATOR_RE = re.compile(r"^\s*[|\-:+\s]+$")
# 行内技术标识符（路径 / 命令 / 配置键）——不计入英文正文
TOKEN_RE = re.compile(r"[A-Za-z0-9_\-./\\:{}()\[\]<>+=*#@%^&|~`'\"]")
KEY_VALUE_RE = re.compile(r"^\s*(?:-\s+)?[A-Za-z0-9_.\-/]+\s*:\s*\S")
FRONTMATTER_FENCE = "---"

# 非散文文件：扩展名命中即跳过（机器可读/源码，不做自然语言判定）。
MACHINE_EXTENSIONS = frozenset({
    ".yaml", ".yml", ".json", ".jsonl", ".toml", ".ini", ".conf", ".env",
    ".cfg", ".properties", ".xml", ".csv", ".tsv", ".sql",
    ".py", ".pyi", ".js", ".jsx", ".ts", ".tsx", ".vue", ".svelte",
    ".java", ".kt", ".kts", ".scala", ".groovy", ".clj",
    ".go", ".rs", ".c", ".h", ".cc", ".cpp", ".cxx", ".hpp", ".hh",
    ".cs", ".fs", ".rb", ".php", ".pl", ".pm", ".lua", ".r", ".swift",
    ".sh", ".bash", ".zsh", ".fish", ".ps1", ".bat", ".cmd",
    ".html", ".htm", ".css", ".scss", ".sass", ".less",
    ".proto", ".graphql", ".gql", ".tf", ".hcl", ".nix", ".dockerfile",
})
PROSE_EXTENSIONS = frozenset({".md", ".markdown"})

PASS_THRESHOLD = 0.20  # CJK 占比 ≥ 20% → PASS
FAIL_THRESHOLD = 0.10  # CJK 占比 < 10% → FAIL；之间 → WARN


def strip_code_blocks(text):
    """移除 ``` 围栏代码块与行内代码段，避免技术内容拉低 CJK 占比。"""
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"`[^`]*`", " ", text)
    return text


def _iter_scorable_lines(text):
    """按语言门禁口径产出参与计分的行：去代码块后，跳过空行/分隔线/双语标题。"""
    for raw in strip_code_blocks(text).splitlines():
        line = raw.strip()
        if not line or SEPARATOR_RE.match(line) or BILINGUAL_HEADING_RE.match(line):
            continue
        yield line


def cjk_ascii_counts(text):
    """返回 (cjk_count, ascii_letter_count)：按语言门禁口径行级过滤后统计。"""
    cjk = 0
    letters = 0
    for line in _iter_scorable_lines(text):
        cjk += len(CJK_RE.findall(line))
        letters += len(ASCII_LETTER_RE.findall(line))
    return cjk, letters


def cjk_ratio(text):
    """面向用户正文的 CJK 占比；无任何计分字符时返回 1.0（与 language-gate 一致）。"""
    cjk, letters = cjk_ascii_counts(text)
    total = cjk + letters
    return (cjk / total) if total else 1.0


def classify(ratio, pass_th=PASS_THRESHOLD, fail_th=FAIL_THRESHOLD):
    """按 CJK 占比给出三态：>=pass_th → PASS；<fail_th → FAIL；之间 → WARN。"""
    if ratio >= pass_th:
        return "PASS"
    if ratio < fail_th:
        return "FAIL"
    return "WARN"


def _strip_frontmatter(lines):
    if lines and lines[0].strip() == FRONTMATTER_FENCE:
        for idx in range(1, len(lines)):
            if lines[idx].strip() == FRONTMATTER_FENCE:
                return lines[idx + 1:]
    return lines


def is_non_prose_text(text):
    """内容级启发式：frontmatter/键值行占绝对多数 → 视为机器文件（非散文）。"""
    lines = [line for line in str(text).splitlines() if line.strip()]
    if not lines:
        return True
    has_frontmatter = lines[0].strip() == FRONTMATTER_FENCE
    body = _strip_frontmatter(lines)
    meaningful = [
        line for line in body
        if line.strip() and not line.lstrip().startswith("#")
        and not SEPARATOR_RE.match(line.strip())
    ]
    if not meaningful:
        return has_frontmatter
    kv_lines = sum(1 for line in meaningful if KEY_VALUE_RE.match(line))
    threshold = 0.6 if has_frontmatter else 0.8
    if kv_lines / len(meaningful) < threshold:
        return False
    return not any(
        len(line.strip()) > 60 and not KEY_VALUE_RE.match(line)
        for line in meaningful
    )


def is_non_prose_path(path):
    """扩展名级判定：机器/源码扩展名（或非 .md/.markdown 的已知后缀）→ True。"""
    if not path:
        return False
    suffix = Path(path).suffix.lower()
    if suffix in MACHINE_EXTENSIONS:
        return True
    if suffix and suffix not in PROSE_EXTENSIONS:
        return True
    return False


def skip_reason(text, file_path=None):
    """返回非散文跳过原因（non-prose-file）；散文返回 None。"""
    if is_non_prose_path(file_path):
        return "non-prose-file"
    if is_non_prose_text(text):
        return "non-prose-file"
    return None
