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
# contract/runner/real: True | False | "deferred" | "disabled"
# adopted: 该 Gate+Mode 是否已被 Registry 声明为 develop 门禁
#
# `adopted` 不是人工填写的结论 —— `test_adopted_flag_matches_registry`
# 会把它与 Registry 实际内容比对，填错即失败。
MATRIX = (
    # (gate,              mode,              flags,                     contract,      runner, real,  adopted)
    ("format-check",     "default",         frozenset(),                        True,           True,   True,  False),
    ("format-check",     "--check-commit",  frozenset({"--check-commit"}),       True,           True,   True,  False),
    ("format-check",     "--changed --check-commit",
                         frozenset({"--changed", "--check-commit"}),
                                                            True,           True,   True,  True),
    ("format-check",     "--changed",       frozenset({"--changed"}),            True,           True,   True,  False),
    ("comment-lint",     "default",         frozenset(),                        True,           True,   True,  False),
    ("comment-lint",     "--diff",          frozenset({"--diff"}),               True,           True,   True,  True),
    # `--batch` 是真实模式差异：无 TTY 且未显式 `--skip` 时 exit 3。
    # Runner 以 subprocess spawn（无 TTY），故 develop 门禁必须带 `--batch`。
    ("format-jdt-c2",    "--batch",         frozenset({"--batch"}),              True,           True,   True,  True),
    ("format-jdt-c2",    "default",         frozenset(),                        True,           True,   True,  False),
    ("format-jdt-c2",    "--changed",       frozenset({"--changed"}),            True,           True,   True,  False),
    ("format-jdt-c2",    "--apply",         frozenset({"--apply"}),              "deferred",     False,  False, False),
    ("checkstyle-gate",  "default",         frozenset(),                        "disabled",     False,  False, False),
    ("checkstyle-gate",  "--changed",       frozenset({"--changed"}),            "disabled",     False,  False, False),
)

COLUMNS = ("gate", "mode", "flags", "contract", "runner", "real", "adopted")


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
    return [c for c in cells if c[3] is True and c[4] is True and c[5] is True]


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

    def test_adopted_flag_matches_registry(self):
        """`adopted` 必须与 Registry 实际内容一致（防文档漂移）。"""
        gates = _registry_gates()
        for c in MATRIX:
            row = _row(c)
            g = gates.get(row["gate"])
            actual = bool(g and g.get("enabled", False)
                          and _flags_of(g["cmd"]) == row["flags"])
            self.assertEqual(
                row["adopted"], actual,
                f"{row['gate']} {row['mode']} 的 adopted={row['adopted']} 与 "
                f"Registry 实际（{actual}）不符")

    def test_reverse_lookup_candidates(self):
        """反向检查：列出「能力已验证但未被 Registry 声明」的候选。

        这些是**候选**，不是缺陷。是否让 develop 使用它们是**产品/流程决策**，
        本测试只钉住名单，防止名单被无声改动。
        """
        candidates = {(_row(c)["gate"], _row(c)["mode"])
                      for c in _verified(MATRIX) if not _row(c)["adopted"]}
        # 注意：此处 6 项，而非 N5 时的 3 项。原因是当时的矩阵把
        # 「已验证」误当作「已采用」——Registry 实际声明的是**组合模式**
        # （format-check = --changed --check-commit；format-jdt-c2 = --batch），
        # 因此任何单 flag 格都从未被采用。组合模式被补入后，真实候选暴露出来。
        self.assertEqual(candidates, {
            ("format-check", "default"),
            ("format-check", "--check-commit"),
            ("format-check", "--changed"),
            ("comment-lint", "default"),
            ("format-jdt-c2", "default"),
            ("format-jdt-c2", "--changed"),
        }, "候选能力名单已变动 —— 需同步 Capability Revalidation 记录")

    def test_no_adopted_deferred_or_disabled(self):
        """deferred / disabled 单元不得被 Registry 声明。"""
        for c in MATRIX:
            row = _row(c)
            if row["contract"] in ("deferred", "disabled"):
                self.assertFalse(row["adopted"],
                                 f"{row['gate']} {row['mode']} 为 {row['contract']}，"
                                 f"不得被 Registry 声明")


if __name__ == "__main__":
    unittest.main()
