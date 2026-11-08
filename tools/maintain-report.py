#!/usr/bin/env python3
r"""maintain-report.py — 巡检报告骨架自动生成（Q1-3，省 AI 手写 token）。

从已有 JSON/工具输出自动拼装 MAINTENANCE-{date}.md 的「工具校验结果 /
指标对比 / quick-check 趋势 / 提案状态」四节；巡检发现 / 一致性抽查结论 /
修复清单等叙事节留给 AI 填写。非破坏：目标文件已存在时不覆盖。

Usage:
    python tools/maintain-report.py --date 2026-08-23
    python tools/maintain-report.py --date 2026-08-23 --dry-run   # 只打印不写盘
"""

import argparse
import glob
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import runtime_state  # noqa: E402  （运行时态路径单一来源）

METRICS = runtime_state.METRICS_DIR
REPORTS = ROOT / "reports"


def run(args):
    return subprocess.run(
        [sys.executable] + args,
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    ).stdout.strip()


def load_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _cell(v):
    """Markdown 表格单元格：转义 `|`。

    `lint_summary` 形如 `Skills: 39 | Files: 39 | BLOCKERS: 0 | ...`，未转义会把
    一个单元格拆成多列（2026-10-12 曾就地手改报告；2026-10-19 定为生成器缺陷，本轮根治）。
    """

    return str(v).replace("|", "\\|")


def quick_check_section(date):
    qc = load_json(METRICS / f"quick-check-{date}.json")
    if qc is None:
        return "- quick-check: 无当日 JSON（未运行或未记录）\n"
    rows = [
        ("quick-check", f"verdict **{qc.get('verdict', '?')}**（findings {qc.get('finding_count', '?')}）"),
        ("lint", qc.get("lint_summary", "?")),
        ("path", qc.get("path_summary", "?")),
        ("extensions", qc.get("extensions_summary", "?")),
    ]
    return "\n".join(f"| {_cell(k)} | {_cell(v)} |" for k, v in rows) + "\n"


def metrics_diff_section(date):
    snap = load_json(METRICS / f"maintain-{date}.json")
    if snap is None:
        return "- 指标快照 maintain-{date}.json 缺失\n"

    # 上期 = timestamp 小于本期且**最接近**的一份指标快照。
    # 注意：metrics/ 下有旁路状态文件（如 maintain-delta-state.json）**不带 timestamp**，
    # 不能当作上期快照（否则上期列全为 ?）；快照文件名形态不一（含无横线形态），
    # 也不能按字典序选，只能按 timestamp 比较。
    cur_ts = snap.get("timestamp", "")
    prev_data = None
    prev_ts = ""
    for p in sorted(glob.glob(str(METRICS / "maintain-*.json"))):
        if "maintain-" + date + ".json" in p:
            continue
        d = load_json(Path(p))
        if not d:
            continue
        ts = d.get("timestamp", "")
        if not ts or ts >= cur_ts:
            continue
        if ts > prev_ts:
            prev_ts = ts
            prev_data = d

    def value(data, key):
        """取指标计数：快照中既可能是 {'count': N}，也可能是裸数值。"""
        if data is None:
            return None
        v = data.get(key)
        if isinstance(v, dict):
            v = v.get("count")
        return v if isinstance(v, (int, float)) else None

    def cell(v):
        return "?" if v is None else f"{v}"

    def delta(prev_v, cur_v):
        """真实增量（不再是硬编码 '='）：缺任一侧则为 '?'。"""
        if not isinstance(prev_v, (int, float)) or not isinstance(cur_v, (int, float)):
            return "?"
        d = cur_v - prev_v
        if d == 0:
            return "="
        return f"{d:+g}"

    lines = [
        "| 指标 | 上期 | 本期 | 变化 |",
        "|---|---|---|---|",
    ]
    for label, key in (
        ("Skills", "skills"),
        ("Workflows", "workflows"),
        ("RFC", "rfc"),
        ("Governance", "governance"),
        ("Templates", "templates"),
    ):
        pv, cv = value(prev_data, key), value(snap, key)
        lines.append(f"| {label} | {cell(pv)} | {cell(cv)} | {delta(pv, cv)} |")

    if prev_data is None:
        lines.append(
            "\n（未找到可用的上期快照——请核对 metrics/ 是否存在更早的 maintain-*.json）"
        )
    else:
        lines.append(f"\n（上期快照 timestamp: {prev_ts}）")

    return "\n".join(lines) + "\n"


def quick_check_trend_section():
    snaps = sorted(glob.glob(str(METRICS / "quick-check-*.json")))
    if not snaps:
        return "- 无 quick-check 历史\n"
    lines = ["| 日期 | verdict | findings |", "|---|---|---|"]
    for p in snaps:
        d = load_json(Path(p))
        if d:
            date = Path(p).stem.replace("quick-check-", "")
            lines.append(
                f"| {date} | {d.get('verdict', '?')} | {d.get('finding_count', '?')} |"
            )
    return "\n".join(lines) + "\n"


def proposal_section():
    out = run(["tools/proposal-audit.py", "--json"])
    try:
        d = json.loads(out)
    except Exception:
        return "- proposal-audit --json 输出异常\n"

    # R4：大小写不敏感（proposal-audit 用 .lower() 比较；此处原为精确匹配 → 口径不一致）
    closed = {"implemented", "approved", "rejected", "archived"}
    open_props = [
        p["file"] for p in d.get("proposals", [])
        if str(p.get("status") or "").lower() not in closed
    ]
    items = d.get("open_items", [])

    lines = [
        f"- proposal-audit: 0 gate error / {len(d.get('warnings', []))} warn / "
        f"{len(open_props)} 开放提案 / {len(items)} open action items"
    ]
    for w in d.get("warnings", []):
        lines.append(f"  - WARN {w}")
    for p in open_props:
        lines.append(f"  - 开放: {p}")
    for it in items:
        lines.append(
            f"  - {it.get('file', '?')}:{it.get('line', '?')} {it.get('item', '')}"
        )
    return "\n".join(lines) + "\n"


def render(date):
    return (
        f"# 系统巡检报告 — {date}（weekly）\n\n"
        "- 类型: 系统巡检（MAINTENANCE）\n"
        f"- 模式: weekly\n- 日期: {date}\n\n"
        "---\n\n"
        "## 一、工具校验结果（自动生成，AI 核对补充说明）\n\n"
        + quick_check_section(date)
        + "\n### 指标对比（自动生成，需 AI 核对变化原因）\n\n"
        + metrics_diff_section(date)
        + "\n---\n\n"
        "## 二、巡检发现（AI 填写，按严重度分级）\n\n"
        "<!-- 高 / 中 / 低 / 信息 -->\n\n"
        "---\n\n"
        "## 三、一致性抽查结论（AI 填写，逐项通过/失败）\n\n"
        "---\n\n"
        "## 四、修复动作与建议清单（AI 填写）\n\n"
        "---\n\n"
        "## 五、quick-check 趋势（自动生成）\n\n"
        + quick_check_trend_section()
        + "\n## 六、提案状态（自动生成）\n\n"
        + proposal_section()
    )



def exam_gate(run_dir=None):
    """P98 Run-Binding：报告生成前必须验证**当前 run** 的**唯一可信**通过记录。

    返回 (ok, message)。ok=False 时 main 拒绝写报告（--force 可覆盖，须给理由）。

    与 2026-11-06 初版相比的加固（2026-11-07）：
    - 需要 `run-id.json` 内同时含 `run_id` 与 `seed`（seed 不外显，仅可信 finish 与 gate 可得）；
    - 同一 `run_id` 若存在**多条**记录 → 判为**歧义**并拒绝（必须唯一）；
    - 唯一记录必须能被本轮 `seed` **重算校验**（`run_binding` 指纹一致），否则视为伪造/过期；
    - 拒绝一切回退到历史通过记录的分支。
    """

    import hashlib
    import json

    def _expected_binding(run_id, seed, score, e2_digest):
        return hashlib.sha256(
            f"{run_id}|{seed}|{score}|{e2_digest}".encode("utf-8")
        ).hexdigest()[:32]

    if run_dir is None:
        run_dir = REPORTS.parent.parent / "temp" / "maintain-exam"
    run_dir = Path(run_dir)

    # 1) 当前 run 标识必须存在（run_id + seed），否则无从证明任何记录属于本轮
    ident_path = run_dir / "run-id.json"
    try:
        ident = json.loads(ident_path.read_text(encoding="utf-8"))
    except Exception:
        ident = None
    run_id = ident.get("run_id") if isinstance(ident, dict) else None
    seed = ident.get("seed") if isinstance(ident, dict) else None
    if not (isinstance(run_id, str) and run_id):
        return False, (
            f"no current run identity: {ident_path} is missing or unreadable. "
            "The exam is bound to a run; start this run's exam first:\n"
            "  python3 tools/maintenance-exam.py start --dir "
            "<workspace>/temp/maintain-exam"
        )
    if not (isinstance(seed, str) and seed):
        return False, (
            f"run identity has no seed: {ident_path} lacks a trusted fixture seed. "
            "Re-run this run's exam (older identities without a seed are not accepted)."
        )

    # 2) 收集**属于本 run_id** 的全部记录（其余仅供审计）
    metrics = REPORTS.parent.parent / "metrics"  # <workspace>/metrics（仓库外）
    if not metrics.is_dir():
        return False, f"no metrics dir: {metrics}"

    bound = []
    for path in sorted(metrics.glob("maintenance-exam-*.json"), reverse=True):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(data, dict) and data.get("run_id") == run_id:
            bound.append((path, data))

    if not bound:
        return False, (
            f"no exam result bound to the current run ({run_id}). Historical passing "
            "records do not authorize this run. Run this run's exam first:\n"
            "  python3 tools/maintenance-exam.py start --dir <workspace>/temp/maintain-exam\n"
            "  # answer, then:\n"
            "  python3 tools/maintenance-exam.py finish --dir <workspace>/temp/maintain-exam"
        )

    # 3) 歧义拒绝：同一 run_id 必须唯一一条记录
    if len(bound) > 1:
        names = ", ".join(p.name for p, _ in bound)
        return False, (
            f"ambiguous: {len(bound)} exam records bound to run {run_id} "
            f"({names}). Exactly one trusted record is required."
        )

    path, data = bound[0]

    # 4) 唯一记录必须绑定成立且通过
    if data.get("binding_ok") is not True:
        return False, (
            "exam result for this run failed run-binding "
            f"({data.get('binding_reason', 'unknown')}): {path.name}"
        )
    if data.get("passed") is not True:
        return False, (
            f"exam not passed for this run ({run_id}): {path.name} "
            f"score={data.get('score')}/{data.get('max_score')}"
        )

    # 5) 可信性：记录指纹必须能由本轮 seed 重算校验（拒手写/伪造记录）
    rb = data.get("run_binding")
    e2d = data.get("e2_digest")
    if not (isinstance(rb, str) and rb and isinstance(e2d, str) and e2d):
        return False, (
            f"record not verifiable against run seed (missing trusted fingerprint): {path.name}"
        )
    if rb != _expected_binding(run_id, seed, data.get("score"), e2d):
        return False, (
            f"record binding fingerprint mismatch (forged or stale): {path.name}"
        )

    return True, f"exam pass bound to run {run_id}: {path.name}"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument("--date", required=True, help="报告日期 YYYY-MM-DD")
    parser.add_argument("--dry-run", action="store_true", help="只打印不写盘")
    parser.add_argument("--force", action="store_true",
                        help="跳过资格考检查（必须同时给 --reason）")
    parser.add_argument("--reason", default="")
    args = parser.parse_args()

    ok, msg = exam_gate()
    if not ok:
        if not args.force or not args.reason.strip():
            print(f"REFUSED: {msg}", file=sys.stderr)
            print("Override (recorded): --force --reason '<why>'", file=sys.stderr)
            return 2
        print(f"WARNING: exam gate bypassed — {args.reason}")

    content = render(args.date)

    if args.dry_run:
        print(content)
        return 0

    target = REPORTS / "maintenance" / f"MAINTENANCE-{args.date}.md"
    if target.exists():
        print(f"exists, not overwriting: {target}")
        return 0

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    print(f"generated skeleton: {target}（AI 填写巡检发现/一致性/修复清单节）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
