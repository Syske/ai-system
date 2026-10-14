#!/usr/bin/env python3
"""B2-03 —— Git porcelain 路径解码契约（2026-09-30）。

## 缺陷

`git status --porcelain`（v1，非 `-z`）对含 **空格 / 双引号 / 反斜杠 / 制表符**
的路径会整体加引号并做 C-style 转义：

```text
 M "src/含 空格.java"
 M "src/含\"引号.java"
 M "src/含\\反斜杠.java"
```

于是 `line[3:].strip()` 得到的**不是路径**：

| 站点 | 原处理 | 后果 |
|---|---|---|
| `format-check.py` | `.strip('"')` | 空格可还原；`\"` `\\` 仍带转义 → 路径不存在 → 丢弃 |
| `format-jdt-gate.py` | 不剥引号 | 结尾是 `"` 而非 `.java` → 丢弃 |
| `comment-lint.py` | `.strip('"')` | 同 format-check |
| `checkstyle-gate.py` | `startswith('"')` → `continue` | **显式排除整类路径** |
| `protected_paths.py` | `.strip('"')` | 产出不存在的路径 → 保护判定漏判 |

> **丢弃是完全静默的**：无告警、无 diagnostics、无非零退出。
> 含特殊字符的 `.java` 可以完全逃过 develop 门禁。

## 修复

统一改用 `-z`（NUL 分隔）—— git 输出**原始字节**，无引号无转义。
刻意**不**在引号剥离上继续打补丁：`.strip('"')` 只能还原「含空格」一类。

## `-z` 带来的 rename 语义（已冻结）

```text
porcelain v1:  R  "old" -> "new"      一个字段，含箭头
porcelain -z:  R  <new>\0<old>\0      两个字段，**无箭头**
```

**第一个字段是新路径，紧随的字段是旧路径。**

> 若只把 `--porcelain` 换成 `--porcelain -z` 而保留 `" -> "` 分割，
> 旧路径字段会被当成状态行切片（`src/Old.java`[3:] → `d.java`），
> **引入一个比原缺陷更隐蔽的新缺陷**。

门禁只纳入**新路径**（N3 Contract 不变）；`protected_paths.py` 例外 ——
保护路径判定**新旧都要**（旧路径被腾空也算改动）。

## 本文件要证明的核心命题

> **Git 合法路径的解码不会改变 N3 已冻结的 changed-scope 语义。**

正反两面都要证明：
1. 六类路径（含空格/双引号/反斜杠/制表符/非 ASCII/普通）在四种 git 状态下
   被**正确解码**；
2. N3 的纳入/排除规则在解码修复后**依然成立**（renamed 只纳入新路径、
   deleted 排除、untracked/staged 纳入）。
"""
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools"))


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, REPO / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


FC = _load("fc_b203", "tools/format-check.py")
JDT = _load("jdt_b203", "tools/format-jdt-gate.py")
CL = _load("cl_b203", "tools/comment-lint.py")
CS = _load("cs_b203", "tools/checkstyle/checkstyle-gate.py")
# protected_paths 用相对导入（from .base import ...），必须按包导入而非独立加载
from checks.protected_paths import _git_deleted_paths as _pp_deleted   # noqa: E402
PP = type("PP", (), {"_git_deleted_paths": staticmethod(_pp_deleted)})

# 六类路径：普通 / 非 ASCII / 空格 / 双引号 / 反斜杠 / 制表符
SPECIAL = {
    "Ord.java": "普通",
    "含中文.java": "非 ASCII",
    "含 空格.java": "含空格",
    '含"引号.java': "含双引号",
    r"含\反斜杠.java": "含反斜杠",
    "含\t制表.java": "含制表符",
}


def _names(vals):
    return sorted(Path(str(v)).name for v in (vals or []))


def _git(*a, cwd):
    subprocess.run(["git", "-C", str(cwd), *a], check=True, capture_output=True)


class ChangedPathDecodingBase(unittest.TestCase):

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.repo = Path(self.td.name)
        _git("init", "-q", ".", cwd=self.repo)
        for k, v in (("user.email", "t@e.com"), ("user.name", "t"),
                     ("commit.gpgsign", "false"), ("core.quotePath", "false")):
            _git("config", k, v, cwd=self.repo)
        self.src = self.repo / "src"
        self.src.mkdir()
        for n in SPECIAL:
            (self.src / n).write_text("class X {}\n", encoding="utf-8")
        (self.src / "Old.java").write_text("class Old {}\n", encoding="utf-8")
        (self.src / "Del.java").write_text("class Del {}\n", encoding="utf-8")
        _git("add", "-A", cwd=self.repo)
        _git("commit", "-qm", "init", cwd=self.repo)

    def tearDown(self):
        self.td.cleanup()

    def collect_all(self):
        """五站点中四个门禁的枚举结果（protected_paths 单独测）。"""
        return {
            "format-check": _names(FC._changed_java_files(self.src)),
            "format-jdt-c2": _names(JDT._changed_java_files(str(self.src))),
            "comment-lint": _names(CL.git_changed_java_files(self.repo, self.src)),
            "checkstyle-gate": _names(CS.changed_java_files(self.repo, self.src)),
        }

    def assert_all_agree(self, expected, why):
        for gate, names in self.collect_all().items():
            self.assertEqual(names, expected,
                             f"{why}：{gate} 得到 {names}，期望 {expected}")


class TestSpecialCharPathDecoding(ChangedPathDecodingBase):
    """六类路径 × 四 Gate 必须被正确解码。"""

    def _modify_all_special(self):
        for n in SPECIAL:
            (self.src / n).write_text("class X { int v; }\n", encoding="utf-8")

    def test_all_six_path_classes_decoded_when_modified(self):
        """B2-03 核心：含空格/双引号/反斜杠/制表符的 .java 必须被纳入。"""
        self._modify_all_special()
        self.assert_all_agree(sorted(SPECIAL), "六类路径 modified")

    def test_quoted_paths_really_are_quoted_by_git(self):
        """前提断言：确认 git 确实对这些路径加引号。

        若 git 某版本改变策略（如不再加引号），本测试的前提就不再成立 ——
        那时应重新评估是否仍需要 -z，而不是让断言静默通过。
        """
        self._modify_all_special()
        out = subprocess.run(
            ["git", "-C", str(self.repo), "status", "--porcelain", "-uall"],
            capture_output=True, text=True, check=True).stdout
        quoted = {ln[3:] for ln in out.splitlines() if ln[3:].startswith('"')}
        self.assertTrue(any("空格" in q for q in quoted),
                        "前提失效：git 未对含空格路径加引号")
        self.assertTrue(any("反斜杠" in q for q in quoted),
                        "前提失效：git 未对含反斜杠路径加引号")
        self.assertTrue(any("制表" in q for q in quoted),
                        "前提失效：git 未对含制表符路径加引号")

    def test_decoding_works_for_untracked_staged_renamed(self):
        """六类路径在 untracked / staged / renamed 三种状态下同样被正确解码。

        注意：`SPECIAL` 里的文件在 setUp 中已提交且**未被修改**，故 clean 状态
        下不应出现在变更集里 —— 期望值只含本次真正制造的状态。
        """
        # untracked
        for n in SPECIAL:
            (self.src / f"新{n}").write_text("class Y {}\n", encoding="utf-8")
        expect_untracked = sorted(f"新{n}" for n in SPECIAL)
        self.assert_all_agree(expect_untracked, "六类路径 untracked")

        # staged new（untracked 文件转为 staged，集合不应变化）
        for n in SPECIAL:
            _git("add", "-f", f"src/新{n}", cwd=self.repo)
        self.assert_all_agree(expect_untracked, "六类路径 staged new")

        # renamed：把已提交的 SPECIAL 改名到含特殊字符的新名 -> 只应纳入新名
        for n in SPECIAL:
            _git("mv", f"src/{n}", f"src/移{n}", cwd=self.repo)
        expect_renamed = sorted([f"移{n}" for n in SPECIAL] + [f"新{n}" for n in SPECIAL])
        self.assert_all_agree(expect_renamed, "六类路径 renamed（只纳入新路径）")

    def test_backslash_path_is_not_double_escaped(self):
        """反斜杠不得被还原成双反斜杠（`.strip('"')` 的典型失败模式）。"""
        (self.src / r"含\反斜杠.java").write_text("class X { int v; }\n", encoding="utf-8")
        for gate, names in self.collect_all().items():
            self.assertIn(r"含\反斜杠.java", names,
                          f"{gate} 未正确还原单反斜杠路径：{names}")

    def test_quote_path_is_not_escaped(self):
        (self.src / '含"引号.java').write_text("class X { int v; }\n", encoding="utf-8")
        for gate, names in self.collect_all().items():
            self.assertIn('含"引号.java', names, f"{gate} 未正确还原含引号路径：{names}")

    def test_tab_path_is_real_tab_not_backslash_t(self):
        (self.src / "含\t制表.java").write_text("class X { int v; }\n", encoding="utf-8")
        for gate, names in self.collect_all().items():
            self.assertIn("含\t制表.java", names,
                          f"{gate} 把 \\t 字面量当成了路径：{names}")


class TestN3ContractUnchangedByDecodingFix(ChangedPathDecodingBase):
    """核心命题：解码修复**不改变** N3 已冻结的 changed-scope 语义。"""

    def test_renamed_takes_new_path_only_with_special_chars(self):
        _git("mv", "src/Old.java", "src/新 名.java", cwd=self.repo)
        for gate, names in self.collect_all().items():
            self.assertEqual(names, ["新 名.java"],
                             f"{gate}：renamed 必须只纳入新路径，得到 {names}")

    def test_deleted_with_special_chars_is_excluded(self):
        (self.src / "待删.java").write_text("class X {}\n", encoding="utf-8")
        _git("add", "-A", cwd=self.repo)
        _git("commit", "-qm", "add", cwd=self.repo)
        (self.src / "待删.java").unlink()
        self.assert_all_agree([], "deleted（含特殊字符）必须排除")

    def test_clean_worktree_yields_nothing(self):
        self.assert_all_agree([], "clean")

    def test_all_four_gates_agree_on_mixed_special_state(self):
        """混合状态：renamed + deleted + untracked + staged，且全含特殊字符。"""
        (self.src / "混 删.java").write_text("class X {}\n", encoding="utf-8")
        _git("add", "-A", cwd=self.repo)
        _git("commit", "-qm", "add", cwd=self.repo)
        _git("mv", "src/Old.java", 'src/旧"名.java', cwd=self.repo)
        (self.src / "混 删.java").unlink()
        (self.src / "混 新.java").write_text("class Y {}\n", encoding="utf-8")
        (self.src / "混 暂.java").write_text("class Z {}\n", encoding="utf-8")
        _git("add", "-f", "src/混 暂.java", cwd=self.repo)
        self.assert_all_agree(['旧"名.java', "混 新.java", "混 暂.java"],
                              "混合特殊字符状态")


class TestNulFieldOrderIsLoadBearing(unittest.TestCase):
    """`-z` 的**字段序**必须被消费，否则 rename 旧路径会变成伪造条目。

    ## 为什么这条测试必须用「src_dir == 仓库根」的布局

    门禁站点普遍带作用域守卫（`base in p.parents` / `rel.startswith('..')` /
    `path.startswith(target)`）。在 `src` 为子目录的常规布局下，rename 旧路径
    被 `[3:]` 切片后的残片（如 `src/Old.java` -> `ld.java`）落在**仓库根**，
    会被作用域守卫挡掉 —— 于是「漏消费 old field」这个缺陷**完全隐形**。

    但当 `src_dir` 就是仓库根时（扁平布局，门禁代码本身支持），残片
    `ld.java` 真实存在于扫描范围内，缺陷立刻显形：

    ```text
    R  New.java      -> 正确解析：纳入 New.java，丢弃紧随的 QOld.java
    QOld.java        -> 漏消费时：被当成状态行 [3:] -> 'd.java' -> 误纳入
    ```

    > **守卫会掩盖缺陷。** 判断「漏消费字段」是否可观测，必须找一个
    > 守卫不生效的布局，否则会得出「反正有 exists() 兜着」的错误结论。
    """

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.repo = Path(self.td.name)
        _git("init", "-q", ".", cwd=self.repo)
        for k, v in (("user.email", "t@e.com"), ("user.name", "t"),
                     ("commit.gpgsign", "false"), ("core.quotePath", "false")):
            _git("config", k, v, cwd=self.repo)
        # 扁平布局：src_dir == 仓库根
        #
        # 旧文件刻意命名为 `QOld.java`：其 `[3:]` 恰为 `d.java`。
        # 漏消费 old field 时，该残片会解析成**真实存在**的 `d.java` 而被误纳入。
        # （首版误用 `Old.java` —— `[3:]` 是 `.java`，`Path('.java').suffix` 为空，
        #   于是缺陷被静默掩盖，测试通过而缺陷仍在。）
        (self.repo / "QOld.java").write_text("class Old {}\n", encoding="utf-8")
        (self.repo / "d.java").write_text("class D {}\n", encoding="utf-8")
        _git("add", "-A", cwd=self.repo)
        _git("commit", "-qm", "init", cwd=self.repo)

    def tearDown(self):
        self.td.cleanup()

    def test_rename_old_path_field_is_not_parsed_as_entry(self):
        """`QOld.java`[3:] == `d.java`，而 `d.java` 真实存在 —— 必须不被误纳入。"""
        _git("mv", "QOld.java", "New.java", cwd=self.repo)
        got = {
            "format-check": _names(FC._changed_java_files(self.repo)),
            "format-jdt-c2": _names(JDT._changed_java_files(str(self.repo))),
            "comment-lint": _names(CL.git_changed_java_files(self.repo, self.repo)),
            "checkstyle-gate": _names(CS.changed_java_files(self.repo, self.repo)),
        }
        for gate, names in got.items():
            self.assertEqual(names, ["New.java"],
                             f"{gate} 把 rename 旧路径字段当成了条目：{names}。"
                             f"`QOld.java`[3:] == `d.java`，而该文件真实存在。")

    def test_decoy_file_alone_is_not_collected(self):
        """前提断言：`d.java` 本身是 clean 的，不应出现在变更集里。"""
        self.assertEqual(_names(FC._changed_java_files(self.repo)), [],
                         "前提失效：clean 的 d.java 不应被收集")
        (self.repo / "d.java").write_text("class D { int v; }\n", encoding="utf-8")
        self.assertEqual(_names(FC._changed_java_files(self.repo)), ["d.java"],
                         "前提失效：d.java 自身被修改时应被收集")


class TestProtectedPathsDecoding(ChangedPathDecodingBase):
    """`protected_paths.py` 语义不同：**新旧路径都要**。"""

    def test_rename_records_both_old_and_new(self):
        _git("mv", "src/Old.java", "src/新 名.java", cwd=self.repo)
        got = PP._git_deleted_paths(self.repo)
        self.assertIn("src/新 名.java", got, "新路径必须记录")
        self.assertIn("src/Old.java", got, "旧路径必须记录（保护判定：腾空也算改动）")

    def test_delete_with_special_chars_recorded(self):
        (self.src / "删 除.java").write_text("class X {}\n", encoding="utf-8")
        _git("add", "-A", cwd=self.repo)
        _git("commit", "-qm", "add", cwd=self.repo)
        (self.src / "删 除.java").unlink()
        got = PP._git_deleted_paths(self.repo)
        self.assertIn("src/删 除.java", got, "含空格路径的删除必须被记录")

    def test_backslash_delete_recorded(self):
        (self.src / r"删\除.java").write_text("class X {}\n", encoding="utf-8")
        _git("add", "-A", cwd=self.repo)
        _git("commit", "-qm", "add", cwd=self.repo)
        (self.src / r"删\除.java").unlink()
        got = PP._git_deleted_paths(self.repo)
        self.assertIn(r"src/删\除.java", got,
                      "含反斜杠路径的删除必须被记录（不得带转义）")

    def test_non_deleted_entries_are_absent(self):
        (self.src / "Ord.java").write_text("class X { int v; }\n", encoding="utf-8")
        self.assertEqual(PP._git_deleted_paths(self.repo), set())


class TestNoLegacyPorcelainV1Remains(unittest.TestCase):
    """五个站点不得再出现非 `-z` 的 porcelain 调用（防止同族缺陷回归）。"""

    SITES = ("tools/format-check.py", "tools/format-jdt-gate.py",
             "tools/comment-lint.py", "tools/checkstyle/checkstyle-gate.py",
             "tools/checks/protected_paths.py")

    @staticmethod
    def _code_only(rel):
        """只返回**代码**文本：剔除注释与 docstring。

        必须剔除 —— 否则本守卫会把自己写的说明文字
        （例如解释「为什么不用 strip('"')」的注释）当成残留代码，
        从而对自己的文档报错。
        """
        import ast
        import io
        import tokenize
        src = (REPO / rel).read_text(encoding="utf-8")
        doc_lines = set()
        for node in ast.walk(ast.parse(src)):
            if isinstance(node, (ast.Module, ast.FunctionDef,
                                 ast.AsyncFunctionDef, ast.ClassDef)):
                body = getattr(node, "body", None)
                if body and isinstance(body[0], ast.Expr) and \
                        isinstance(body[0].value, ast.Constant) and \
                        isinstance(body[0].value.value, str):
                    doc_lines.update(range(body[0].lineno, body[0].end_lineno + 1))
        out = []
        with io.StringIO(src) as fh:
            for tok in tokenize.generate_tokens(fh.readline):
                if tok.type == tokenize.COMMENT:
                    continue
                if tok.type == tokenize.STRING and tok.start[0] in doc_lines:
                    continue
                out.append(tok.string)
        return " ".join(out)

    def test_every_porcelain_call_uses_z(self):
        """凡调用 `git status --porcelain`，其 **argv 列表**必须含 `-z`。

        注意必须检查**同一个 argv 列表**：`"-z"` 是独立列表元素，不是
        `"--porcelain"` 字符串的一部分。只在字符串里找 `-z` 是查不出来的。
        """
        import ast
        checked = 0
        for rel in self.SITES:
            tree = ast.parse((REPO / rel).read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if not isinstance(node, ast.List):
                    continue
                elems = [e.value for e in node.elts
                         if isinstance(e, ast.Constant) and isinstance(e.value, str)]
                if "--porcelain" not in elems:
                    continue
                checked += 1
                # `--porcelain -- <path>` 只判状态位，无需 -z（B2-03 审查已定级）
                if "--" in elems:
                    continue
                self.assertIn("-z", elems,
                              f"{rel}:{node.lineno} 的 porcelain argv 缺 -z：{elems}")
        self.assertGreater(checked, 0, "未匹配到任何 porcelain 调用 —— 守卫已失效")

    def test_no_strip_quote_remains(self):
        for rel in self.SITES:
            code = self._code_only(rel)
            self.assertNotIn("strip('\"')", code,
                             f"{rel} 仍在用 strip('\"') —— 应改用 -z 原始字节")
            self.assertNotIn('startswith(\'"\')', code,
                             f"{rel} 仍在显式排除加引号路径")

    def test_code_only_filter_actually_filters(self):
        """守卫自身的前提：过滤器必须真的剔除了注释与 docstring。

        若它失效（例如未来 Python 改了 tokenize 行为），上面的守卫会开始
        对注释报错 —— 那时必须先怀疑本过滤器，而不是怀疑被测代码。
        """
        rel = "tools/format-check.py"
        raw = (REPO / rel).read_text(encoding="utf-8")
        self.assertIn("strip('\"')", raw, "前提：该文件注释中确实提到了它")
        self.assertNotIn("strip('\"')", self._code_only(rel),
                         "过滤器未剔除注释")


if __name__ == "__main__":
    unittest.main()
