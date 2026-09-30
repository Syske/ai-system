#!/usr/bin/env python3
"""Capability Matrix —— 能力事实，而非验证声明。

## 为什么矩阵必须可执行

文档里的矩阵会静默腐烂：Registry 加了参数、矩阵没更新，没有任何东西会失败。
于是「文档声称已验证」和「实际已验证」之间的偏差只能靠人眼发现 ——
这正是 N5 类缺陷（能力早已实现但从未真正验证）的温床。

因此本文件把矩阵声明为数据，并**从三个方向交叉校验**：

| 测试 | 保证 |
|---|---|
| `test_registry_only_declares_verified_cells` | Registry 不能声明未验证的格子（**规则化**） |
| `test_verified_cells_really_execute` | 声称 `Real` 的格子必须真跑通过（**事实化**） |
| `test_adopted_flag_matches_registry` | `adopted` 必须与 Registry 实际一致（**防漂移**） |
| `test_reverse_lookup_candidates` | 反查候选并钉住（**反向检查**） |

## 规则（Capability Revalidation）

> **任何 Registry command 的新增、删除或参数变化，都必须使 Capability Matrix
> 中至少一个能力单元发生对应变化，并完成该单元的
> Contract / Runner / Real / Failure-Proof 验证。**

```text
Gate Mode
   ↓
Result Contract
   ↓
Runner
   ↓
真实执行
   ↓
Failure-Proof
   ↓
Capability Matrix
   ↓
Registry        ← 最后一步，不是能力发现机制
```

**Registry 是最后一步。** 「Gate 有这个参数」不等于「Registry 应该加上」——
后者是产品/流程决策，见 `test_reverse_lookup_candidates`。

## 「能力可执行」≠「develop 应该使用这个能力」

矩阵中 `Contract/Runner/Real = ✅` 且 `Registry = ❌` 的格子是**候选**，
不是**缺陷**。本文件只**列出**它们，不自动接入。
"""
import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

# 与**能力**无关的通用开关：它们不构成独立能力单元。
NEUTRAL_FLAGS = frozenset({"--json", "--skip"})

# 兼容用：仅在「构造某个格子的 cmd」时用来剔除其它格的 mode flag。
# 注意它**不**用于判定 Registry 声明了哪个能力 —— 那会漏掉未知 flag。
MODE_FLAGS = ("--changed", "--check-commit", "--diff", "--apply", "--batch")


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, REPO / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


GR = _load("gr_capability_matrix", "tools/gate-runner.py")

# ── 能力矩阵（声明）──────────────────────────────────────────────────────
# **Cell 的基本单位是「实际 command 组合」，不是单个 flag。**
#
#   --changed ✓  +  --check-commit ✓   并不证明   --changed --check-commit ✓
#
# Registry 实际执行什么，那个组合就是一个 cell。单个 flag 只能作为
# `auxiliary` 辅助单元存在，**不能替代组合级验证**。
#
# kind: adopted（Registry 正在执行）| auxiliary（已验证的辅助能力单元）
#       deferred（V1 排除）| disabled（Registry 未启用）
#
# verified: True 表示 Contract / Runner / Real 三者均已实测通过
# `adopted` 不再是独立布尔列 —— 它由 kind 表达，消除了「已验证」与
# 「已采用」被同一列混淆的可能（N5 与本轮两次踩过这个坑）。
MATRIX = (
    # gate,             mode,                             flags,                                          kind,        verified
    # ── adopted：Registry 当前真实执行的 command 组合 ────────────────────
    ("format-check",    "--changed --check-commit",      frozenset({"--changed", "--check-commit"}),   "adopted",   True),
    ("comment-lint",    "--diff",                        frozenset({"--diff"}),                         "adopted",   True),
    ("format-jdt-c2",   "--batch",                       frozenset({"--batch"}),                       "adopted",   True),
    # ── auxiliary：已验证但未被采用的候选，**不能替代上面的组合验证** ──────
    ("format-check",    "default",                       frozenset(),                                   "auxiliary", True),
    ("format-check",    "--changed",                     frozenset({"--changed"}),                     "auxiliary", True),
    ("format-check",    "--check-commit",                frozenset({"--check-commit"}),                "auxiliary", True),
    ("comment-lint",    "default",                       frozenset(),                                   "auxiliary", True),
    ("format-jdt-c2",   "default",                       frozenset(),                                   "auxiliary", True),
    ("format-jdt-c2",   "--changed",                     frozenset({"--changed"}),                     "auxiliary", True),
    # ── deferred / disabled ──────────────────────────────────────────────
    ("format-jdt-c2",   "--apply",                       frozenset({"--apply"}),                       "deferred",  False),
    ("checkstyle-gate", "default",                       frozenset(),                                   "disabled",  False),
    ("checkstyle-gate", "--changed",                     frozenset({"--changed"}),                     "disabled",  False),
)

# 采用单元的**实测检查范围**（2026-09-30，同一 worktree 取证）。
# 这是维度④「是否改变 develop 门禁范围」的依据，不是推断。
#
#   scope: changed  仅 Git 变更且当前存在的文件
#          hunks    变更文件 ∩ 改动行（P51 增量差分，比 changed 更细）
#          full     当前 worktree 全集
#
# **三者当前并不一致** —— 采纳前必须先决定 develop 的门禁语义。
ADOPTED_SCOPE = {
    ("format-check", frozenset({"--changed", "--check-commit"})): "changed",
    ("comment-lint", frozenset({"--diff"})): "hunks",
    ("format-jdt-c2", frozenset({"--batch"})): "full",
}

COLUMNS = ("gate", "mode", "flags", "kind", "verified")


def _row(cell):
    return dict(zip(COLUMNS, cell))


def _registry_gates(chain="develop"):
    return {g["name"]: g for g in GR.load_registry(REPO)["gates"][chain]}


def _flags_of(cmd):
    """Registry cmd 的**完整**能力 flag 集合（中性开关除外），顺序无关。

    必须取 cmd 中出现的**全部** `--xxx`，而不是 MODE_FLAGS 的交集 ——
    否则一个全新 flag（如 `--newmode`）会因不在已知列表里而被静默忽略，
    规则就形同虚设（Failure-Proof 已实测到该漏洞）。
    """
    return frozenset(w for w in cmd.split() if w.startswith("--")) - NEUTRAL_FLAGS


def _verified(cells):
    return [c for c in cells if _row(c)["verified"] is True]


def _of_kind(cells, kind):
    return [c for c in cells if _row(c)["kind"] == kind]


def _git(*a, cwd):
    subprocess.run(["git", "-C", str(cwd), *a], check=True, capture_output=True)


class CapabilityMatrixBase(unittest.TestCase):

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.repo = Path(self.td.name)
        _git("init", "-q", ".", cwd=self.repo)
        for k, v in (("user.email", "t@e.com"), ("user.name", "t"),
                     ("commit.gpgsign", "false")):
            _git("config", k, v, cwd=self.repo)
        self.src = self.repo / "src"
        self.src.mkdir()
        (self.src / "M.java").write_text("class M {\n    void go() {}\n}\n", encoding="utf-8")
        _git("add", "-A", cwd=self.repo)
        _git("commit", "-qm", "init", cwd=self.repo)
        # 保证 `--changed` / `--diff` 有非空输入
        (self.src / "M.java").write_text("class M {\n    void go() { int x=1; }\n}\n",
                                         encoding="utf-8")

    def tearDown(self):
        self.td.cleanup()

    def run_cell(self, gate, flags):
        """经 Runner 真实执行一个能力单元。"""
        reg = GR.load_registry(REPO)
        for g in reg["gates"]["develop"]:
            if g["name"] != gate:
                g["enabled"] = False
                continue
            base = g["cmd"].split()
            for f in MODE_FLAGS:
                while f in base:
                    base.remove(f)
            g["cmd"] = " ".join(base + list(flags))
        code, res = GR.run(reg, "develop", inputs={"src": str(self.src)},
                           options={"skip": True}, not_participating={},
                           spawn=GR.subprocess_spawn)
        return code, res["gates"][0]


class TestRuleEnforcement(CapabilityMatrixBase):
    """规则：Registry 只能声明已验证的能力单元。"""

    def test_registry_only_declares_verified_cells(self):
        """Registry 的每个 command 必须对应一个已验证的矩阵单元。

        这是 Capability Revalidation 规则的**可执行形态**：
        Registry 新增一个未经 Contract/Runner/Real 验证的参数 → 此测试失败。
        """
        declared = {(_row(c)["gate"], _row(c)["flags"]) for c in _verified(MATRIX)}
        for name, g in _registry_gates().items():
            if not g.get("enabled", False):
                continue
            flags = _flags_of(g["cmd"])
            self.assertIn(
                (name, flags), declared,
                f"Registry 声明了未验证的能力单元：{name} {list(flags)}\n"
                f"先在 MATRIX 中新增该单元并完成 Contract/Runner/Real 验证，"
                f"才能写入 Registry。Registry 是最后一步，不是能力发现机制。")

    def test_verified_cells_really_execute(self):
        """声称 Contract/Runner/Real 全 ✅ 的格子必须真的跑通。"""
        for c in _verified(MATRIX):
            row = _row(c)
            with self.subTest(gate=row["gate"], mode=row["mode"]):
                code, e = self.run_cell(row["gate"], row["flags"])
                self.assertEqual(e["execution_status"], "executed",
                                 f"{row['gate']} {row['mode']} 未真实执行")
                self.assertIsNotNone(e.get("result"),
                                     f"{row['gate']} {row['mode']} 无 Result")
                self.assertIn(e["result"]["stage"],
                              ("check", "measure", "compute", "manual"),
                                  "Result stage 非法")
                self.assertIn(code, (0, 1), f"Runner exit 非法：{code}")

    def test_adopted_cells_match_registry_exactly(self):
        """`kind=adopted` 的 flag 集合必须与 Registry 实际内容逐一相等。

        这同时是**防漂移**：Registry 任何静默的新增/删除/参数变化都会被抓到。
        """
        gates = _registry_gates()
        registry = {(n, _flags_of(g["cmd"])) for n, g in gates.items()
                    if g.get("enabled", False)}
        adopted = {(_row(c)["gate"], _row(c)["flags"])
                   for c in _of_kind(MATRIX, "adopted")}
        self.assertEqual(adopted, registry,
                         "adopted 单元与 Registry 实际不一致")

    def test_combination_cannot_be_substituted_by_components(self):
        """**核心规则**：组合级验证不可被单 flag 验证替代。

        `--changed` ✓ 与 `--check-commit` ✓ **不证明**
        `--changed --check-commit` ✓ —— 那才是 Registry 真正执行的单元。

        本测试确保每个 adopted 组合自身就是一个已验证单元，
        而不是靠它的组成部分「顺便」覆盖。
        """
        verified = {(_row(c)["gate"], _row(c)["flags"]) for c in _verified(MATRIX)}
        # 遍历源必须是 **Registry 实际命令**，不能是矩阵里的 adopted 格。
        # 若遍历矩阵，删除组合格会使循环体不执行 -> 空循环通过（vacuous），
        # 核心规则反而在最需要它的场景下失效（Failure-Proof 已实测到）。
        registry = {(_row(c)["gate"], _row(c)["flags"])
                    for c in _of_kind(MATRIX, "adopted")}
        self.assertTrue(registry, "adopted 单元为空 —— 矩阵与 Registry 脱节")
        for gate, g in _registry_gates().items():
            if not g.get("enabled", False):
                continue
            flags = _flags_of(g["cmd"])
            self.assertIn(
                (gate, flags), verified,
                f"Registry 实际执行的组合 {gate} {sorted(flags)} 未作为独立单元"
                f"验证 —— `--changed` ✓ 与 `--check-commit` ✓ 并不证明"
                f"`--changed --check-commit` ✓，不得用组成部分替代")

    def test_auxiliary_cells_are_never_adopted(self):
        """辅助单元不得被标为 adopted（避免「验证过」被当成「在用」）。"""
        for c in _of_kind(MATRIX, "auxiliary"):
            row = _row(c)
            g = _registry_gates().get(row["gate"])
            if g and g.get("enabled", False):
                self.assertNotEqual(
                    _flags_of(g["cmd"]), row["flags"],
                    f"{row['gate']} {row['mode']} 已是 Registry 实际 command，"
                    f"应标为 adopted 而非 auxiliary")

    def test_reverse_lookup_candidates(self):
        """反向检查：列出「能力已验证但 Registry 未采用」的辅助单元。

        这些是**候选**，不是缺陷。是否让 develop 使用它们是产品/流程决策。
        本测试只钉住名单，防止名单被无声改动。
        """
        candidates = {(_row(c)["gate"], _row(c)["mode"])
                      for c in _of_kind(MATRIX, "auxiliary") if _row(c)["verified"]}
        self.assertEqual(candidates, {
            ("format-check", "default"),
            ("format-check", "--check-commit"),
            ("format-check", "--changed"),
            ("comment-lint", "default"),
            ("format-jdt-c2", "default"),
            ("format-jdt-c2", "--changed"),
        }, "候选能力名单已变动 —— 需同步 Capability Revalidation 记录")

    def test_adopted_scope_is_recorded(self):
        """每个 adopted 单元都必须记录**实测检查范围**（维度④）。

        范围是「是否改变 develop 门禁语义」的判据，不能靠推断。
        同时钉住当前的不一致状态，避免它被无声「统一」。
        """
        scopes = {}
        for c in _of_kind(MATRIX, "adopted"):
            row = _row(c)
            self.assertIn((row["gate"], row["flags"]), ADOPTED_SCOPE,
                          f"adopted 单元 {row['gate']} 未记录实测范围")
            scopes[row["gate"]] = ADOPTED_SCOPE[(row["gate"], row["flags"])]
        # 现状：format-check / comment-lint 是变更范围，JDT 是全量 worktree。
        # 采纳任何 --changed 候选前必须先决定 develop 的门禁语义。
        self.assertEqual(scopes, {
            "format-check": "changed",
            "comment-lint": "hunks",
            "format-jdt-c2": "full",
        }, "adopted 单元的实测范围已变动 —— 需重新评估 develop 门禁语义")

    def test_no_adopted_deferred_or_disabled(self):
        """deferred / disabled 单元不得被 Registry 声明。"""
        gates = _registry_gates()
        for c in MATRIX:
            row = _row(c)
            if row["kind"] in ("deferred", "disabled"):
                g = gates.get(row["gate"])
                self.assertFalse(
                    g and g.get("enabled", False)
                    and _flags_of(g["cmd"]) == row["flags"],
                    f"{row['gate']} {row['mode']} 为 {row['kind']}，不得被 Registry 声明")


if __name__ == "__main__":
    unittest.main()
