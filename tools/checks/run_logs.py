"""P1-5 / F07 —— 主链 run 诊断日志的必填节门禁（WARN 基线）。

背景（01 报告 F07）：`logs/` 下 243 份主链 run 诊断记录里，约 90 份（37%）
缺少 `run_log.REQUIRED_SECTIONS` 中的必填节——「偏移防线」缺可观测性。

本检查只把现状变成**可计数、可追踪的基线**，不阻断：命中即一条聚合 WARN
（含命中数 / 基线 / 高频缺失节 / 示例文件），且不产生任何 ERROR。等基线被
治理动作压下去后，可再决定是否升格。

扫描对象：`<workspace>/logs/<prefix>-*.md`，prefix ∈ 主链工作流
{develop, review, spec, verify, prepare, bugfix}；`.detail.md` 旁注不重复计。
日志目录不存在（如干净 clone 无 machine-local logs）时记一条 skip，不误报。
"""

import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .base import ROOT

# 单源：必填节定义只在 cli/services/run_log.py 维护，这里只消费。
_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))
try:
    from cli.services.run_log import REQUIRED_SECTIONS
except Exception as exc:  # pragma: no cover - 仅在 cli 不可导入时兜底
    raise ImportError(
        f"run_logs 检查无法从 cli.services.run_log 导入 REQUIRED_SECTIONS: {exc}"
    )

MAIN_CHAIN_PREFIXES = ("develop", "review", "spec", "verify", "prepare", "bugfix")

# 01 报告 F07 基线（用于 WARN 文案对齐；不参与判定）。
BASELINE_TOTAL = 243
BASELINE_MISSING = 90


def main_chain_logs(logs_dir: Path) -> Optional[List[Path]]:
    """返回主链 run 日志文件列表；目录不存在返回 None（区别于「空目录」）。"""
    if not logs_dir.is_dir():
        return None
    out: List[Path] = []
    for path in sorted(logs_dir.glob("*.md")):
        name = path.name
        if ".detail." in name:
            continue
        prefix = name.split("-", 1)[0]
        if prefix in MAIN_CHAIN_PREFIXES:
            out.append(path)
    return out


def scan_run_logs(
    logs_dir: Path,
) -> Tuple[Optional[List[Path]], List[Tuple[str, List[str]]], Dict[str, int]]:
    """扫描并返回 (文件列表, [(文件名, 缺失节)], 缺失节计数)。

    文件列表为 None 表示目录不存在。纯函数，便于单测直接断言。
    """
    files = main_chain_logs(logs_dir)
    if files is None:
        return None, [], {}
    incomplete: List[Tuple[str, List[str]]] = []
    miss_counter: Dict[str, int] = {}
    for path in files:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        missing = [sec for sec in REQUIRED_SECTIONS if sec not in text]
        if missing:
            incomplete.append((path.name, missing))
            for sec in missing:
                miss_counter[sec] = miss_counter.get(sec, 0) + 1
    return files, incomplete, miss_counter


def check_run_logs(c, root=None) -> None:
    """WARN 级聚合检查：主链 run 日志缺必填节 → 一条汇总 WARN。"""
    root = Path(root) if root is not None else ROOT
    logs_dir = root.parent / "logs"

    files, incomplete, miss_counter = scan_run_logs(logs_dir)
    if files is None:
        c.skip("run_logs", f"no diagnostic log dir at {logs_dir}")
        return
    if not files:
        c.skip("run_logs", f"no main-chain run logs under {logs_dir}")
        return
    if not incomplete:
        return

    total = len(files)
    pct = round(100 * len(incomplete) / total)
    top = sorted(miss_counter.items(), key=lambda kv: (-kv[1], kv[0]))[:3]
    gaps = ", ".join(f"{sec} ×{n}" for sec, n in top)
    example = incomplete[0]
    c.warn(
        f"run_logs: {len(incomplete)}/{total} 份主链 run 诊断日志缺必填节 "
        f"（F07 基线 {BASELINE_MISSING}/{BASELINE_TOTAL}, ~37%）；"
        f"高频缺失: {gaps}；示例 {example[0]} 缺 "
        f"{'/'.join(example[1])}。先落地为基线，补节后此项自然下降 "
        f"（定义见 cli/services/run_log.py REQUIRED_SECTIONS）",
    )
