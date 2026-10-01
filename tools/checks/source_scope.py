"""源码范围解析（② Scope Contract 落地，Context 层）。

## 冻结的语义

> **`src` = 源码树（source tree）** —— 本仓中视为项目源码的目录集合。

| 仓结构 | 源码根集合 |
|---|---|
| 单模块 | `<worktree>/src` |
| 多模块 | 各模块的 `<module>/src` |

**不**限定 `src/main/java`；**`src/test/java` 必须在范围内**
（单模块约定下 `<worktree>/src` 本就含 test，多模块必须等价，
否则单/多模块语义会不一致）。

## 职责边界（② 裁定）

```text
workspace → project context → source roots（集合）
          → Stage 6 inputs.src → Registry → Gate
```

- **Context 层负责解析**源码根（本模块）。
- **Stage 6 不得自行猜模块** —— 它只消费 Context 给出的集合。
- **不得**把仓根当作源码根的隐式替代。
- **空字符串不得**作为「扫描全部 worktree」的 fallback。
- 解析不出来就**明确失败**，不静默扩大范围。

## 为什么不能用仓根顶替

仓根作为 scope 时门禁**能正常 pass** —— 它只是范围偏宽。
**失败模式是「假通过」而非「报错」**，因此比空字符串（会报错）更危险。

实测（knowledge-api 六模块仓）：仓内源码根之外 `0` 个 `.java`，
故今天 `仓根 ≡ 6×<module>/src`。**今天等价不等于可以赌它等价** ——
一旦仓内出现非源码位置的 `.java`（脚本目录、doc 示例、归档代码），
仓根会静默纳入。
"""
from pathlib import Path

# ── 契约常量 ────────────────────────────────────────────────────────────
SRC_DIR_NAME = "src"
# 源码根的判定特征：含 main/java 或 test/java 之一
MARKER_SUBDIRS = ("main/java", "test/java")


class ScopeResolutionError(Exception):
    """源码范围无法解析。**必须显式失败**，不得静默扩大范围。"""


def _is_source_root(d: Path) -> bool:
    if not d.is_dir() or d.name != SRC_DIR_NAME:
        return False
    return any((d / m).is_dir() for m in MARKER_SUBDIRS)


def discover(worktree):
    """从 worktree 结构发现源码根集合（**Context 层**的解析动作）。

    规则：
      1. `<worktree>/src` 存在 → 单模块，返回它
      2. 否则扫描一级子目录的 `src`
      3. 都没有 → `ScopeResolutionError`（**不**回退仓根）

    只看一层模块目录：Maven/Gradle 聚合仓的模块都在顶层，
    深一层是包目录（`src/main/java/com/...`），不是模块。
    """
    wt = Path(worktree)
    if not wt.is_dir():
        raise ScopeResolutionError(f"worktree 不存在：{wt}")

    top = wt / SRC_DIR_NAME
    if _is_source_root(top):
        return [top.resolve()]

    roots = []
    for child in sorted(wt.iterdir()):
        if not child.is_dir() or child.name.startswith("."):
            continue
        cand = child / SRC_DIR_NAME
        if _is_source_root(cand):
            roots.append(cand.resolve())

    if not roots:
        # 刻意**不**回退到仓根：仓根能通过门禁但范围偏宽，
        # 失败模式是「假通过」，比报错更危险。
        raise ScopeResolutionError(
            f"未能解析源码根：{wt} 下既无 src/，也无任何 <module>/src/。"
            f"不得回退到仓根（范围偏宽且失败模式是假通过）。")

    # 仓根同时存在 src/ 与模块 src/ 时以仓根为准（单模块形态）
    return roots


def validate(roots, worktree):
    """校验每个源码根存在且确实像源码树。返回规范化后的路径列表。"""
    wt = Path(worktree).resolve()
    out = []
    for r in roots:
        p = Path(r).resolve()
        if not p.is_dir():
            raise ScopeResolutionError(f"源码根不存在：{p}")
        if p == wt:
            raise ScopeResolutionError(
                f"源码根不得是仓根本身：{p} —— 范围偏宽，且失败模式是假通过")
        if not _is_source_root(p):
            raise ScopeResolutionError(
                f"不是源码树（缺 {' 或 '.join(MARKER_SUBDIRS)}）：{p}")
        out.append(p)
    if not out:
        raise ScopeResolutionError("源码根集合为空 —— 不得用空值触发全量扫描")
    return out


def is_empty_scope(value):
    """空字符串 / None / 空白 —— 一律视为**非法**，不得当作全量扫描。

    与「Gate 对不存在路径返回 input/failed」配合，使空值在进入 Gate 前
    就被拒绝，而不是退化成扫描整个工作区。
    """
    return value is None or (isinstance(value, str) and not value.strip())