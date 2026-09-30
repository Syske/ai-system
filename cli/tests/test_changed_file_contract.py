#!/usr/bin/env python3
"""`--changed` 文件集合 Contract（frozen 2026-09-30）—— 四个 Gate 的统一验证。

## Contract

> **`--changed` 检查当前工作区中发生变更且当前存在的源码文件；
> modified、untracked、staged-new 和 renamed 的新路径纳入检查，
> deleted 及 renamed 的旧路径不纳入检查。**

| Git 状态 | `--changed` 文件集合 |
|---|---|
| modified | 当前路径 |
| untracked | 当前路径 |
| staged new | 当前路径 |
| **deleted** | **排除** |
| **renamed** | **新路径** |

**关键性质**：输入集合是「**当前存在的文件路径集合**」，而不是 Git diff
**操作集合**。这比把 `M/A/D/R` 状态暴露给 Gate 更稳定。

## 修的是什么（N3a / N3b）

裁定前实测（每场景独立全新仓库）：

| 场景 | format-check | format-jdt-c2 | comment-lint | checkstyle-gate |
|---|---|---|---|---|
| deleted | `[]` | `[Keep]` | `[Keep]` | `[Keep]` |
| renamed | `[]` | `[Renamed]` | `[Renamed]` | `[Renamed]` |

即 **1 vs 3 分歧、且两个方向相反**：`format-check` 排除了 deleted 却把
renamed 整条丢弃；其余三个取 rename 新路径却把已删除文件送进下游。

`deleted` 进入下游的危险链条（`format-jdt-c2` 独有）：

```text
deleted → --files-list 写入已删除路径 → wrapper → env/failed → block（假阻断）
```

## 本文件覆盖

四类场景 × 四个 Gate，并断言**四者在同一 worktree 上得到一致集合**。
"""
import contextlib
import importlib.util
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, REPO / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


FC = _load("fc_n3", "tools/format-check.py")
JDT = _load("jdt_n3", "tools/format-jdt-gate.py")
CL = _load("cl_n3", "tools/comment-lint.py")
CS = _load("cs_n3", "tools/checkstyle/checkstyle-gate.py")


def _names(vals):
    return sorted(Path(str(v)).name for v in (vals or []))


def _git(*a, cwd):
    subprocess.run(["git", "-C", str(cwd), *a], check=True, capture_output=True)


class ChangedFileContractBase(unittest.TestCase):

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.repo = Path(self.td.name)
        _git("init", "-q", ".", cwd=self.repo)
        for k, v in (("user.email", "t@e.com"), ("user.name", "t"),
                     ("commit.gpgsign", "false")):
            _git("config", k, v, cwd=self.repo)
        self.src = self.repo / "src"
        self.src.mkdir()
        (self.src / "Base.java").write_text("class Base {}\n", encoding="utf-8")
        (self.src / "Keep.java").write_text("class Keep {}\n", encoding="utf-8")
        _git("add", "-A", cwd=self.repo)
        _git("commit", "-qm", "init", cwd=self.repo)

    def tearDown(self):
        self.td.cleanup()

    def collect_all(self):
        """四个 Gate 在同一 worktree 上的枚举结果。"""
        return {
            "format-check": _names(FC._changed_java_files(self.src)),
            "format-jdt-c2": _names(JDT._changed_java_files(str(self.src))),
            "comment-lint": _names(CL.git_changed_java_files(self.repo, self.src)),
            "checkstyle-gate": _names(CS.changed_java_files(self.repo, self.src)),
        }

    def assert_all_agree(self, expected, why):
        got = self.collect_all()
        for gate, names in got.items():
            self.assertEqual(names, expected, f"{why}：{gate} 得到 {names}，期望 {expected}")


class TestChangedFileContract(ChangedFileContractBase):
    """六类状态 × 四 Gate，全部必须一致。"""

    def test_clean(self):
        self.assert_all_agree([], "clean")

    def test_modified(self):
        (self.src / "Mod.java").write_text("class Mod {}\n", encoding="utf-8")
        _git("add", "-A", cwd=self.repo)
        _git("commit", "-qm", "add Mod", cwd=self.repo)
        (self.src / "Mod.java").write_text("class Mod { int x; }\n", encoding="utf-8")
        self.assert_all_agree(["Mod.java"], "modified")

    def test_untracked(self):
        (self.src / "New.java").write_text("class New {}\n", encoding="utf-8")
        self.assert_all_agree(["New.java"], "untracked")

    def test_untracked_in_untracked_dir(self):
        d = self.src / "newmod"
        d.mkdir()
        (d / "C.java").write_text("class C {}\n", encoding="utf-8")
        self.assert_all_agree(["C.java"], "untracked in untracked dir")

    def test_staged_new(self):
        (self.src / "New.java").write_text("class New {}\n", encoding="utf-8")
        _git("add", "src/New.java", cwd=self.repo)
        self.assert_all_agree(["New.java"], "staged new")

    def test_deleted_is_excluded(self):
        """N3a：deleted 不进入检查对象（文件已不存在）。"""
        _git("rm", "-q", "src/Keep.java", cwd=self.repo)
        self.assert_all_agree([], "deleted 必须被排除")

    def test_deleted_staged_is_excluded(self):
        (self.src / "New.java").write_text("class New {}\n", encoding="utf-8")
        _git("add", "-A", cwd=self.repo)
        (self.src / "New.java").unlink()
        self.assert_all_agree([], "staged 后删除（index 有、worktree 无）也必须排除")

    def test_renamed_takes_new_path_only(self):
        """N3b：rename 只纳入新路径，旧路径排除。"""
        _git("mv", "src/Base.java", "src/Renamed.java", cwd=self.repo)
        self.assert_all_agree(["Renamed.java"], "renamed 必须只取新路径")

    def test_renamed_never_emits_arrow_string(self):
        """防御：不得把 porcelain 的 `old -> new` 当路径传出。"""
        _git("mv", "src/Base.java", "src/Renamed.java", cwd=self.repo)
        for gate, names in self.collect_all().items():
            for n in names:
                self.assertNotIn("->", n, f"{gate} 传出了 arrow 字符串：{n!r}")

    def test_mixed_state_all_agree(self):
        """混合状态：一次覆盖四种纳入规则 + 两种排除规则。"""
        # 先建立 Mod 的**已提交基线**（只提交 Mod 本身）——
        # 若用 `git add -A` 会把后续的 rename / staged / untracked 一并提交，
        # 使它们不再是「changed」。首版正是这样写错的。
        (self.src / "Mod.java").write_text("class M {}\n", encoding="utf-8")
        _git("add", "src/Mod.java", cwd=self.repo)
        _git("commit", "-qm", "add Mod baseline", cwd=self.repo)
        (self.src / "Mod.java").write_text("class M { int x; }\n", encoding="utf-8")
        _git("mv", "src/Base.java", "src/Renamed.java", cwd=self.repo)   # renamed -> new
        _git("rm", "-q", "src/Keep.java", cwd=self.repo)                   # deleted -> 排除
        (self.src / "Untracked.java").write_text("class U {}\n", encoding="utf-8")
        (self.src / "Staged.java").write_text("class S {}\n", encoding="utf-8")
        _git("add", "src/Staged.java", cwd=self.repo)                     # staged new
        self.assert_all_agree(
            ["Mod.java", "Renamed.java", "Staged.java", "Untracked.java"],
            "混合状态")


class TestDownstreamSafety(ChangedFileContractBase):
    """deleted 不得进入下游（`format-jdt-c2` 曾写入 `--files-list` 致假阻断）。"""

    def test_deleted_never_reaches_files_list(self):
        _git("rm", "-q", "src/Keep.java", cwd=self.repo)
        (self.src / "Mod.java").write_text("class Mod {}\n", encoding="utf-8")
        _git("add", "-A", cwd=self.repo)
        _git("commit", "-qm", "m", cwd=self.repo)
        (self.src / "Mod.java").write_text("class Mod { int x; }\n", encoding="utf-8")
        rels = JDT._changed_java_files(str(self.src))
        self.assertNotIn("Keep.java", rels,
                         "已删除文件进入 --files-list 会导致 wrapper env/failed 假阻断")
        for r in rels:
            self.assertTrue((self.src / r).exists(),
                            f"{r} 不存在却被纳入检查对象")


if __name__ == "__main__":
    unittest.main()
