"""Task Card 轴标记基线（P96）—— 两条真实 backlog 断言的共享扫描面。

## 背景

`templates/prompts/tasks-template.md:17/:33/:43/:46` 要求**新生成**的卡必带
`Code Work 轴` 与 `起点提交（branch point）`；模板 `:85-87` 自述「本模板只约束
新生成的卡片」。而 `test_task_card_eligibility` 与 `test_task_card_baseline`
的两条真实 backlog 断言原为「全 `workspaces/` 树零标记」—— 把**历史快照**写
成了**全树不变量**，于是任何合规新卡都会引爆它们（T-027 / T-028 即第一张）。

触发器与规范同日同批次落地（`f182c38` / `f26c97c` / `40be3a4`，均 2026-10-01），
该矛盾自出生即存在，只因长期没有合规卡而未显形。

## 本模块的职责

把两条断言的扫描面从「全树」收敛到**零标记卡基线**（`fixtures/
task-card-axis-baseline.txt`），且让两个测试共用同一份判据 —— 避免同一条
判据出现两份实现而漂移。

## 为什么基线是「观测」而非「按日期划分」

本系统**没有**可用的卡片创建时间来源：`Date` 字段大量缺失且可变、mtime 混淆
创建与编辑、`workspaces/` 非 git 仓。故基线直接记录「当前不含任何轴标记」的
全部卡路径 —— 无需对任何一张卡做创建时间推断，且严格更保守（全量保护）。

## 为什么这不是「关掉门禁」

基线**只减不增**，且基线卡一旦出现标记仍判 **ERROR**（零容忍，不设数量容
差）。真正的防线由 `test_axis_baseline_detects_injected_marker` 守住：向任一
基线卡注入标记必须让测试失败。**没有该断言，基线化与删门禁不可区分。**

对齐外部实践：ESLint bulk suppressions（v9.24.0，存量记录 + 「恶化即报、不
吸收」语义）与 RuboCop `.rubocop_todo.yml`；「禁止 CI 自动重基线」取自 RuboCop
官方对 `--regenerate-todo` 的反模式警告。
"""

from pathlib import Path

BASELINE_FILE = (
    Path(__file__).resolve().parent
    / "fixtures"
    / "task-card-axis-baseline.txt"
)

MARKERS = (
    "**完成定义**（**Code Work 轴**）",
    "**起点提交（branch point）**",
)


def baseline_relpaths():
    """基线卡的 workspace 相对路径（已去注释/空行/去重）。"""
    lines = BASELINE_FILE.read_text(encoding="utf-8").splitlines()
    out = []
    for line in lines:
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if s not in out:
            out.append(s)
    return out


def baseline_cards(workspaces_root):
    """返回 (存在的基线卡 Path 列表, 失效条目列表)。

    失效条目（卡被归档 / 改名 / 删除）**不抛错**，交由调用方按 WARN 级提示
    清理 —— 归档流转是正常业务动作，不应让门禁变红。带标记才是 ERROR。
    """
    found, stale = [], []
    for rel in baseline_relpaths():
        path = workspaces_root / rel
        if path.is_file():
            found.append(path)
        else:
            stale.append(rel)
    return found, stale


def cards_with_marker(cards, markers=MARKERS):
    """返回带任一轴标记的卡。判据刻意只做**字面包含**，不解析自然语言 ——
    与 `test_task_card_eligibility` 声明的边界 2 一致。"""
    out = []
    for c in cards:
        text = c.read_text(encoding="utf-8")
        if any(m in text for m in markers):
            out.append(c)
    return out