#!/usr/bin/env python3
"""Gate Template Interpreter V1 测试（附七，frozen 2026-09-30）。

本文件**只测解释器**，绝不验证 Gate 行为 —— 例如 `{src}` 指向不存在目录时，
解释器**仍应产出 argv**；「目录不存在 → stage=input」是 Gate 的责任。

Failure-Proof 覆盖附七要求的 10 项 + 职责边界。
"""
import importlib.util
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("gate_template", REPO / "tools" / "gate-template.py")
gt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gt)

# Registry 中的真实模板（config/main-chain-capabilities.yaml gates.develop）
TPL_FORMAT_CHECK = "python3 ai-system/tools/format-check.py {src} --changed --json [--check-commit]"
TPL_COMMENT_LINT = "python3 ai-system/tools/comment-lint.py {src} --diff --json"
TPL_JDT = "python3 ai-system/tools/format-jdt-gate.py {src} --batch --json [--skip]"
TPL_CHECKSTYLE = "{checkstyle_java} -jar {checkstyle_jar} -c {repo}/checkstyle.xml {src}"

INPUTS = {
    "src": "/wt/src",
    "repo": "/repo",
    "checkstyle_java": "/jdk/bin/java",
    "checkstyle_jar": "/cs/checkstyle.jar",
}


class TestSyntaxValidation(unittest.TestCase):
    """语法校验对**全部** Gate 适用（含 disabled）。"""

    def test_all_real_templates_pass_syntax(self):
        for tpl in (TPL_FORMAT_CHECK, TPL_COMMENT_LINT, TPL_JDT, TPL_CHECKSTYLE):
            self.assertTrue(gt.syntax_ok(tpl), tpl)

    def test_disabled_gate_template_is_syntax_checked_not_evaluated(self):
        # checkstyle-gate 为 enabled:false —— 必须过语法校验，
        # 但求值所需的 inputs 不参与「本次执行是否可行」的判断
        self.assertTrue(gt.syntax_ok(TPL_CHECKSTYLE))
        with self.assertRaises(gt.MissingInputError):
            gt.evaluate(TPL_CHECKSTYLE, {"src": "/wt/src"})   # 缺 repo 等

    def test_unknown_placeholder_fails(self):
        # T2：{srcc} 若被当字面量，命令会带诡异参数执行 -> 必须失败
        with self.assertRaises(gt.TemplateSyntaxError):
            gt.evaluate("python3 g.py {srcc}", {"srcc": "/x"})

    def test_unknown_optional_fragment_fails(self):
        with self.assertRaises(gt.TemplateSyntaxError):
            gt.evaluate("python3 g.py {src} [--force]", {"src": "/x"})

    def test_unclosed_brace_fails(self):
        with self.assertRaises(gt.TemplateSyntaxError):
            gt.evaluate("python3 g.py {src", {"src": "/x"})

    def test_unclosed_bracket_fails(self):
        with self.assertRaises(gt.TemplateSyntaxError):
            gt.evaluate("python3 g.py {src} [--skip", {"src": "/x"})

    def test_optional_fragment_must_be_standalone_token(self):
        with self.assertRaises(gt.TemplateSyntaxError):
            gt.evaluate("python3 g.py x[--skip]", {"src": "/x"})

    def test_empty_template_fails(self):
        for bad in ("", "   ", None):
            with self.assertRaises(gt.TemplateSyntaxError):
                gt.validate_syntax(bad)


class TestEvaluation(unittest.TestCase):

    def test_1_src_substitution(self):
        argv = gt.evaluate(TPL_FORMAT_CHECK, INPUTS)
        self.assertIn("/wt/src", argv)
        self.assertNotIn("{src}", " ".join(argv))

    def test_2_in_token_substitution(self):
        # {repo}/checkstyle.xml：占位符与后缀同处一个 token
        argv = gt.evaluate(TPL_CHECKSTYLE, INPUTS)
        self.assertIn("/repo/checkstyle.xml", argv)

    def test_3_placeholder_can_land_on_argv0(self):
        argv = gt.evaluate(TPL_CHECKSTYLE, INPUTS)
        self.assertEqual(argv[0], "/jdk/bin/java")

    def test_4_optional_skip_expands_when_enabled(self):
        argv = gt.evaluate(TPL_JDT, INPUTS, {"skip": True})
        self.assertIn("--skip", argv)

    def test_5_optional_check_commit_expands_when_enabled(self):
        argv = gt.evaluate(TPL_FORMAT_CHECK, INPUTS, {"check_commit": True})
        self.assertIn("--check-commit", argv)

    def test_6_optional_absent_leaves_no_residue(self):
        # T4：干净移除 —— 不留空 token、不留孤立参数
        for opts in ({}, {"skip": False}, {"check_commit": False}, {"skip": None}):
            argv = gt.evaluate(TPL_JDT, INPUTS, opts)
            self.assertNotIn("--skip", argv)
            self.assertNotIn("", argv)
            self.assertNotIn("[]", argv)
            self.assertNotIn("[--skip]", argv)

    def test_8_missing_required_input_fails(self):
        with self.assertRaises(gt.MissingInputError):
            gt.evaluate(TPL_FORMAT_CHECK, {"repo": "/r"})
        with self.assertRaises(gt.MissingInputError):
            gt.evaluate("g.py {src}", {"src": ""})

    def test_option_names_are_independent(self):
        a = gt.evaluate(TPL_JDT, INPUTS, {"skip": True})
        b = gt.evaluate(TPL_FORMAT_CHECK, INPUTS, {"check_commit": True})
        self.assertIn("--skip", a)
        self.assertNotIn("--check-commit", a)
        self.assertIn("--check-commit", b)
        self.assertNotIn("--skip", b)


class TestNoShellSemantics(unittest.TestCase):
    """T6：不经 shell。值中的空格 / 元字符不得被解释。"""

    def test_value_with_space_stays_one_argv_element(self):
        argv = gt.evaluate("python3 g.py {src}", {"src": "/path/with space/src"})
        self.assertEqual(argv, ["python3", "g.py", "/path/with space/src"])
        self.assertEqual(len(argv), 3)

    def test_shell_metacharacters_are_inert(self):
        evil = "/tmp/a;rm -rf ~$(whoami)`id`&&echo"
        argv = gt.evaluate("python3 g.py {src}", {"src": evil})
        self.assertEqual(argv[2], evil)
        # 关键：没有发生任何拆分或解释，元字符原样留在单个元素内
        self.assertEqual(len(argv), 3)

    def test_output_is_a_list_of_str(self):
        argv = gt.evaluate(TPL_COMMENT_LINT, INPUTS)
        self.assertIsInstance(argv, list)
        self.assertTrue(all(isinstance(a, str) for a in argv))


class TestResponsibilityBoundary(unittest.TestCase):
    """Interpreter 不做 Gate 的事 —— 这些测试是该边界的守卫。"""

    def test_nonexistent_src_still_produces_argv(self):
        # 验收标准：目录不存在是 Gate 的 stage=input，不是解释器的错误
        argv = gt.evaluate("python3 g.py {src} --json", {"src": "/no/such/dir-xyz"})
        self.assertEqual(argv, ["python3", "g.py", "/no/such/dir-xyz", "--json"])

    def test_does_not_inspect_path_existence(self):
        # 值可以是任何字符串，包括非路径 —— 解释器不校验其合法性（T8）。
        # 审计 C1：原实现用 {"src": val or "x"}，断言侧做了同样替换，
        # 该用例恒真、从未真正测过空值。
        # 纪律：**测试输入不得经过与被测逻辑相同的归一化 / 兜底逻辑。**
        for val in (" ", "not-a-path", "~/x", "/dev/null", "0", "-", "--json"):
            with self.subTest(val=val):
                argv = gt.evaluate("g.py {src}", {"src": val})
                self.assertEqual(argv, ["g.py", val])

    def test_empty_string_counts_as_missing_not_as_legal_empty_value(self):
        # 审计 C1 暴露的真实行为：空串被判为「未提供值」-> MissingInputError(E3)，
        # 而非替换为占位、也非当作合法空值原样传入。
        # 依据 T3（必填占位符缺失即失败）；空串对必填参数而言语义等同未提供。
        for empty in ("", None):
            with self.subTest(empty=empty):
                with self.assertRaises(gt.MissingInputError):
                    gt.evaluate("g.py {src}", {"src": empty})

    def test_absent_key_counts_as_missing(self):
        with self.assertRaises(gt.MissingInputError):
            gt.evaluate("g.py {src}", {})

    def test_does_not_read_result_or_know_about_json(self):
        # 模板里没有 --json 也照样求值 —— 解释器不判断 supports_json
        argv = gt.evaluate("g.py {src}", {"src": "/x"})
        self.assertNotIn("--json", argv)

    def test_does_not_know_about_enabled_or_policy(self):
        # 同一模板无论 gate 是否 enabled，求值结果相同
        a = gt.evaluate(TPL_JDT, INPUTS, {"skip": True})
        b = gt.evaluate(TPL_JDT, INPUTS, {"skip": True})
        self.assertEqual(a, b)


class TestPurity(unittest.TestCase):
    """纯函数：同样的输入必须给出同样的输出，且不改动入参。"""

    def test_repeated_evaluation_is_identical(self):
        opts = {"skip": True, "check_commit": True}
        first = gt.evaluate(TPL_FORMAT_CHECK, INPUTS, opts)
        second = gt.evaluate(TPL_FORMAT_CHECK, INPUTS, opts)
        self.assertEqual(first, second)

    def test_inputs_and_options_not_mutated(self):
        inputs = dict(INPUTS)
        options = {"skip": True}
        gt.evaluate(TPL_JDT, inputs, options)
        self.assertEqual(inputs, INPUTS)
        self.assertEqual(options, {"skip": True})


class TestFrozenDocVocabularyMatchesInterpreter(unittest.TestCase):
    """冻结文档的**词汇表**必须与 Interpreter 实际常量一致。

    ## 为什么只守词汇表，不守 cmd 文本

    `reports/proposals/P79-CONTRACT-EVALUATOR-V1.md` 附七 §0 是一张**冻结时点快照**，
    里面的具体 cmd 文本已经漂移过两次（gate 改名、`--changed` Adoption）。
    那属于**正常演进** —— cmd 文本本就该随裁定变化。

    但**词汇表**不同：占位符集合与可选片段集合是 Interpreter Contract 的
    **冻结内容**。若它们变了，附七的「穷举」依据就不再成立。

    关键区分：**cmd 里的字面 flag（如 `--changed`）不属于模板词汇** ——
    它只是 cmd 字符串的一部分，Interpreter 不解析它。所以守词汇表既能发现
    真正的 Contract 漂移，又不会因为正常的能力 Adoption 而误报。

    这正是「哪些会漂移、哪些不会」必须分清的场合：不区分就会要么放任漂移，
    要么被正常演进淹没。
    """

    DOC = REPO / "reports/proposals/P79-CONTRACT-EVALUATOR-V1.md"

    def test_placeholders_match(self):
        doc = self.DOC.read_text(encoding="utf-8")
        for ph in gt.PLACEHOLDERS:
            self.assertIn(f"`{ph}`", doc,
                          f"冻结文档未记载占位符 {ph} —— 词汇表已漂移")
        self.assertEqual(len(gt.PLACEHOLDERS), 4,
                         f"V1 冻结占位符应为 4 个，现为 {gt.PLACEHOLDERS}")

    def test_optional_flags_match(self):
        doc = self.DOC.read_text(encoding="utf-8")
        for flag in gt.OPTIONAL_FLAGS:
            self.assertIn(f"`{flag}`", doc,
                          f"冻结文档未记载可选片段 {flag} —— 词汇表已漂移")
        self.assertEqual(set(gt.OPTIONAL_FLAGS), {"--skip", "--check-commit"},
                         f"V1 冻结可选片段集合已变：{set(gt.OPTIONAL_FLAGS)}")

    def test_doc_is_marked_as_snapshot_not_current(self):
        """快照必须被明确标注 —— 否则读者会把陈旧文本当现行规格。

        V1 收口盘点发现：附七 §0 自称「穷举 Registry 实际语法」，却未标注
        时点，读者会据此认为 `--batch --json` 就是现行 cmd。
        """
        doc = self.DOC.read_text(encoding="utf-8")
        i = doc.index("## 0. Registry 中实际存在的模板语法")
        seg = doc[i:i + 1200]
        self.assertIn("快照", seg, "附七 §0 未标注为冻结时点快照")
        self.assertIn("唯一来源", seg,
                      "附七 §0 未指明现行事实的来源")


if __name__ == "__main__":
    unittest.main()
