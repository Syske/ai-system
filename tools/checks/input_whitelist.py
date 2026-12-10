"""input_whitelist 检查项：两份 runtime 必须保留「输入白名单」隔离契约（P2-1）。

验证者不得把执行者自述当证据。review 版 runtime-review.md 已有该段，
verify 版 runtime-verify.md 补齐；本检查强制两份 runtime 都满足：

- 存在标题 `### Input Whitelist (isolation contract)`；
- 该段位于 Phase 1 内（Phase 1 标题之后、Phase 2 标题之前）；
- 段内含必备语义短语：`separate process` / `executor self-report` / `UNDETERMINED`。

缺段、标题或措辞被替换、段落被移出 Phase 1 → ERROR（隔离契约不可静默丢失）。
只读检查，不修改任何文件。
"""

import re
from pathlib import Path

from .base import ROOT

# 需要强制隔离契约的两份 runtime（顺序稳定，便于错误信息可读）
RUNTIMES = ("runtime-review.md", "runtime-verify.md")
HEADING = "### Input Whitelist (isolation contract)"
REQUIRED_PHRASES = (
    "separate process",
    "executor self-report",
    "UNDETERMINED",
)

_PHASE1_RE = re.compile(r"(?m)^# Phase 1\b")
_PHASE2_RE = re.compile(r"(?m)^# Phase 2\b")


def _rel(path):
    """尽量给出相对 ROOT 的路径，便于错误信息定位。"""
    try:
        return str(Path(path).resolve().relative_to(ROOT))
    except (ValueError, OSError):
        return str(path)


def check_input_whitelist(c, runtime_dir=None):
    """对 review / verify 两份 runtime 校验输入白名单段，缺段或失位 → error。"""
    base = Path(runtime_dir) if runtime_dir else ROOT / "templates" / "runtime"
    for name in RUNTIMES:
        path = base / name
        if not path.is_file():
            c.error(f"input_whitelist: {_rel(path)} 缺失（应存在输入白名单隔离契约）")
            continue

        text = path.read_text(encoding="utf-8")

        if HEADING not in text:
            c.error(
                f"input_whitelist: {_rel(path)} 缺少白名单段 `{HEADING}`"
            )
            continue

        missing = [p for p in REQUIRED_PHRASES if p not in text]
        if missing:
            c.error(
                f"input_whitelist: {_rel(path)} 白名单段缺少必备语义短语: "
                + ", ".join(f"`{p}`" for p in missing)
            )

        # 段落必须落在 Phase 1 内（若两端标题都可定位）
        h = text.index(HEADING)
        p1 = _PHASE1_RE.search(text)
        p2 = _PHASE2_RE.search(text)
        if p1 and p2 and not (p1.start() < h < p2.start()):
            c.error(
                f"input_whitelist: {_rel(path)} 白名单段不在 Phase 1 内"
                "（被移动到其它 Phase 或 Phase 之外）"
            )
