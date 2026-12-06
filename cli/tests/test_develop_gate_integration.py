#!/usr/bin/env python3
"""D2 接入契约测试 —— 测**调用方**（`runtime-develop.md`），不测 Runner。

Runner 本身已由 ⑩（34 例 + Failure-Proof 8/8）与 ⑬（21 例真实故障注入）覆盖。
本文件回答的是另一个问题：

> **Stage 6 是否严格遵守 D2-2 / D2-3 冻结的接入契约？**

T7 的存在理由不是"检查当前文字"，而是**防止已经发生过两次的漂移复发**
（E1：`checkstyle-gate` 已被 `enabled: false` 却在模板中仍被描述为可执行；
E5：B1 改名后 `format-check-a` 仍残留于枚举式叙述）。因此 T4 / T7 采用
**反向断言**（禁止词 / 禁止模式），而不是搜索某一句旧文案。
"""
import json
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TEMPLATE = REPO / "templates" / "runtime" / "runtime-develop.md"

# D2-2 §1 冻结的最小 request Schema
REQUEST_KEYS = {"gate_set", "inputs", "options", "not_participating"}
# 明确禁止出现的字段（分别属 Registry / Interpreter / Runner 内部职责）
FORBIDDEN_REQUEST_KEYS = {
    "repo", "check_commit", "json", "on_failed", "cmd", "enabled",
    "supports_json", "optional", "execution_policy", "gates",
}

# D2-3 §7 特别钉死：不得再产生的派生结构
FORBIDDEN_SUMMARY_KEYS = {
    "passed_gates", "failed_gates", "warnings", "gate_summary", "summary",
}

# 模板中**不得**再出现的执行/解释文案（D2-3 §3/§6 + L1–L8）
FORBIDDEN_PATTERNS = [
    (r"Exit:\s*0\s*=\s*PASS", "gate exit 解释（L2/L4）"),
    (r"Exit:\s*1\s*=\s*WARN", "gate exit 解释（L2/L4）"),
    (r"Exit:\s*2\s*=\s*FAIL", "gate exit 解释（L2/L4）"),
    (r"format-check-a", "B1 改名残留（E5）"),
    (r"each gate name\s*\+\s*exit", "手工诊断格式（L6）"),
    (r"exit/pass state", "手工诊断格式（L6）"),
    (r"\{checkstyle_java\}", "checkstyle-gate 执行文案（L5 / E1）"),
    (r"checkstyle-gate\.py", "checkstyle-gate 执行文案（L5 / E1）"),
    (r"ai-system/tools/format-check\.py", "直接执行 gate（L1 / T3）"),
    (r"ai-system/tools/comment-lint\.py \{", "直接执行 gate（L2 / T3）"),
    (r"ai-system/tools/format-jdt-gate\.py", "直接执行 gate（L4 / T3）"),
]

# D2-3 §4：三种 Completion 语义
COMPLETION_PHRASES = [
    "Gate Decision: PASSED",
    "Gate Decision: BLOCKED",
    "Gate Execution: FAILED",
]


def _text():
    return TEMPLATE.read_text(encoding="utf-8")


def _request_blocks(text):
    """抽出模板中所有 ```json 代码块里可解析为对象的部分。"""
    out = []
    for m in re.finditer(r"```json\n(.*?)```", text, re.S):
        try:
            out.append(json.loads(m.group(1)))
        except ValueError:
            continue
    return out


def _develop_request(text):
    """定位 develop 的 gate request（唯一含 gate_set 的 json 块）。"""
    for obj in _request_blocks(text):
        if isinstance(obj, dict) and "gate_set" in obj:
            return obj
    return None


def _walk_keys(node, path=""):
    """递归产出所有键路径。"""
    if isinstance(node, dict):
        for k, v in node.items():
            yield f"{path}.{k}" if path else k
            yield from _walk_keys(v, f"{path}.{k}" if path else k)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _walk_keys(v, f"{path}[{i}]")


class TestRequestContract(unittest.TestCase):
    """T1：request 严格等于 D2-2 冻结的最小 Schema。"""

    def setUp(self):
        self.text = _text()

    def _req(self):
        """取 request；缺失时**以清晰原因失败**，而不是级联 TypeError。

        纪律：契约测试的失败原因必须指向「D2-5 未实现」，
        而不是测试自身的空引用。
        """
        req = _develop_request(self.text)
        self.assertIsNotNone(
            req, "模板中缺少 develop 的 gate request 代码块"
                 "（```json 且含 gate_set）—— D2-5 尚未实施")
        return req

    def test_request_block_exists(self):
        self._req()

    def test_t1_request_keys_exactly_equal_schema(self):
        # 精确相等 —— 防止有人悄悄加字段而测试仍通过
        self.assertEqual(set(self._req()), REQUEST_KEYS,
                         f"request 键集必须精确等于 {sorted(REQUEST_KEYS)}，"
                         f"实得 {sorted(self._req())}")

    def test_t1_inputs_keys_exactly_src_only(self):
        # 校验**键集**而非取值 —— 取值是调用方提供的真实路径，本就该存在
        self.assertEqual(set(self._req()["inputs"]), {"src"},
                         "inputs 的键必须精确为 {src}（唯一真正的新输入）")

    def test_t1_options_keys_exactly_skip_only(self):
        self.assertEqual(set(self._req()["options"]), {"skip"},
                         "options 的键必须精确为 {skip}"
                         "（Registry 声明由 options 决定，不带其他）")

    def test_t1_not_participating_exactly_empty(self):
        # Q3 裁定：接入时不使用 not_participating
        self.assertEqual(self._req()["not_participating"], {},
                         "not_participating 接入时不使用，恒为 {}")

    def test_t1_no_forbidden_keys_anywhere_recursively(self):
        # 递归检查 —— 防止把 repo 塞进 inputs、或把 on_failed 塞进 options
        found = {k.split(".")[-1] for k in _walk_keys(self._req())} & FORBIDDEN_REQUEST_KEYS
        self.assertEqual(found, set(),
                         f"request 出现禁止字段 {sorted(found)} —— "
                         f"它们分别属 Registry / Interpreter / Runner 内部职责")

    def test_t1_gate_set_is_develop(self):
        self.assertEqual(self._req()["gate_set"], "develop")

    def test_no_derived_summary_structure(self):
        # D2-3 §7：不得再产生 passed_gates / failed_gates / gate_summary 等
        found = {k.split(".")[-1] for k in _walk_keys(self._req())} & FORBIDDEN_SUMMARY_KEYS
        self.assertEqual(found, set(), f"request 出现派生汇总结构 {sorted(found)}")


class TestSingleRunnerInvocation(unittest.TestCase):
    """T2：Stage 6 只调用一次 Runner（经校验入口，MVP-0 / A1）。"""

    def setUp(self):
        self.text = _text()

    def test_runner_referenced(self):
        self.assertIn("gate-runner.py", self.text, "模板必须引用 Gate Runner")

    def test_unified_entry_referenced(self):
        # P115-P3：文档化生产路径必须是统一入口，并由其在 spawn 前校验 capability/gate_set。
        self.assertIn("aic-invoke.py", self.text,
                      "Stage 6 必须经 aic-invoke.py（统一入口）调用 Runner")
        self.assertIn("--capability gate-set", self.text,
                      "Stage 6 必须显式声明 gate-set capability")

    def test_runner_invoked_exactly_once(self):
        # 只计**命令行调用**（散文提及不算），否则说明句会被误计为一次调用。
        hits = re.findall(
            r"python3\s+ai-system/tools/aic-invoke\.py\s+--capability\s+gate-set",
            self.text,
        )
        self.assertEqual(len(hits), 1,
                         f"Stage 6 只应命令行调用一次 Runner，实得 {len(hits)} 次 —— "
                         f"逐个调用 gate 或双跑都是违规")

    def test_legacy_gate_invoke_not_command(self):
        hits = re.findall(r"python3\s+ai-system/tools/gate-invoke\.py", self.text)
        self.assertEqual(hits, [],
                         "模板仍含直调 gate-invoke 命令行 —— 应使用 aic-invoke 统一入口")

    def test_no_direct_runner_invocation(self):
        # A1 反向断言：直调 gate-runner 是「空洞 pass」旁路，模板中不得再出现
        # 可执行的直调命令行（散文里的 "Do not call tools/gate-runner.py" 不计）。
        hits = re.findall(r"python3\s+ai-system/tools/gate-runner\.py", self.text)
        self.assertEqual(hits, [],
                         "模板仍含直调 Agent 的 Runner 命令行 —— 绕过 gate_set 校验")


class TestNoDirectGateExecution(unittest.TestCase):
    """T3：不再直接执行 4 个 gate command。"""

    def setUp(self):
        self.text = _text()

    def test_gate_tools_not_invoked_directly(self):
        for pattern, why in FORBIDDEN_PATTERNS[8:11]:
            self.assertIsNone(re.search(pattern, self.text),
                              f"仍直接执行 gate（{why}）：匹配 {pattern!r}")


class TestNoExitInterpretation(unittest.TestCase):
    """T4：不再解释 gate exit code（反向断言）。"""

    def setUp(self):
        self.text = _text()

    def test_no_gate_exit_wording(self):
        for pattern, why in FORBIDDEN_PATTERNS[:3]:
            self.assertIsNone(re.search(pattern, self.text),
                              f"模板仍在解释 gate exit（{why}）：匹配 {pattern!r}")

    def test_no_manual_diagnostic_format(self):
        for pattern, why in FORBIDDEN_PATTERNS[4:6]:
            self.assertIsNone(re.search(pattern, self.text),
                              f"模板仍要求手工诊断格式（{why}）：匹配 {pattern!r}")


class TestCompletionSemantics(unittest.TestCase):
    """T5：exit 0/1/2 按三种 Completion 语义处理。"""

    def setUp(self):
        self.text = _text()

    def test_three_completion_phrases_present(self):
        for phrase in COMPLETION_PHRASES:
            self.assertIn(phrase, self.text, f"缺少 Completion 语义：{phrase!r}")

    def test_t5_exit1_and_exit2_stated_as_not_interchangeable(self):
        # D2-3 §4：不得因「都是失败」而合并 1 与 2。缺这句话时，
        # 模板很容易把 exit 1 也写成 "Execution: FAILED"。
        self.assertRegex(
            self.text, r"`1` and `2` are \*\*not\*\* interchangeable",
            "必须显式声明 exit 1 与 exit 2 不可互换（附八规则 9 的审计价值）")

    def test_t5_exit1_row_is_decision_not_execution_failure(self):
        # exit 1 的措辞必须是 Decision: BLOCKED，不能是 Execution: FAILED
        row = [ln for ln in self.text.splitlines()
               if "`1`" in ln and "BLOCKED" in ln]
        self.assertTrue(row, "模板缺少 exit 1 的 BLOCKED 行")
        for ln in row:
            self.assertNotIn("Execution: FAILED", ln,
                             "exit 1 不得被表述为 Gate Execution: FAILED")

    def test_t5b_diagnostic_block_records_machine_facts_exactly(self):
        # 必须是机器事实形态；退回 Agent 判定的 pass/fail 即违规。
        # 断言**字面行**，因为 execution_status 在别处也出现，仅 assertRegex
        # 会在「别处仍有该词」时漏过。
        self.assertIn("- per-gate: <gate> = <execution_status>", self.text,
                      "诊断块必须逐字记录 per-gate execution_status（机器事实）")
        self.assertNotRegex(self.text, r"per-gate:\s*\S+\s+passed",
                            "不得退回 Agent 判定的 passed/failed")

    def test_records_machine_facts_not_agent_judgement(self):
        # 诊断记录必须是机器事实（decision/exit/execution_status）
        self.assertRegex(self.text, r"execution_status",
                         "Completion 必须记录 per-gate execution_status（机器事实）")
        self.assertNotRegex(self.text, r"each gate name",
                            "不得要求 Agent 手写 gate name + pass/fail")


class TestRemediationOutsideExecution(unittest.TestCase):
    """T6：`comment-lint fix` 保留，但在 execution contract 之外。"""

    def setUp(self):
        self.text = _text()

    def test_fix_retained(self):
        self.assertIn("comment-lint.py fix", self.text,
                      "补救动作 comment-lint fix 应保留（Runner 不负责 remediation）")

    def test_fix_not_described_as_gate_execution(self):
        """段落**作用域**断言。

        D2-7 变异证据：首版断言只看含 `comment-lint.py fix` 的**单行**，
        而该说明跨 5 行 —— 把末行的「not part of the Gate Execution
        Contract」改成「part of ...」完全不可见，**M9 漏过**。
        """
        para = self._fix_paragraph()
        low = para.lower()
        for bad in ("gate 命令", "在 gate 执行中"):
            self.assertNotIn(bad, low, f"fix 不得被描述为门禁执行的一部分：{bad!r}")
        # 必须**显式**声明不属于 Gate Execution Contract
        self.assertRegex(
            para, r"not part of the Gate Execution Contract",
            "fix 补救必须显式声明不属于 Gate Execution Contract")

    def _fix_paragraph(self):
        """取包含 `comment-lint.py fix` 的整个段落（以 `- ` 开头的项）。"""
        blocks, cur = [], []
        for ln in self.text.splitlines():
            if ln.startswith("- "):
                if cur:
                    blocks.append("\n".join(cur))
                cur = [ln]
            elif cur:
                cur.append(ln)
        if cur:
            blocks.append("\n".join(cur))
        hit = [b for b in blocks if "comment-lint.py fix" in b]
        self.assertTrue(hit, "模板中找不到 comment-lint fix 补救说明段落")
        return hit[0]


class TestLegacyResidueGone(unittest.TestCase):
    """T7：旧残留全部消失（反向断言，防漂移复发）。"""

    def setUp(self):
        self.text = _text()

    def test_no_stale_gate_name(self):
        self.assertNotIn("format-check-a", self.text,
                         "B1 已将 Registry 改名 format-check，模板仍有旧名（E5）")

    def test_no_checkstyle_execution_prose(self):
        for pattern in (r"\{checkstyle_java\}", r"checkstyle-gate\.py"):
            self.assertIsNone(re.search(pattern, self.text),
                              f"checkstyle-gate 已 enabled:false，不得保留执行文案（E1）：{pattern}")

    def test_checkstyle_only_mentioned_as_excluded_if_at_all(self):
        if "checkstyle" in self.text:
            for ln in self.text.splitlines():
                if "checkstyle" in ln.lower():
                    low = ln.lower()
                    self.assertTrue(
                        any(k in low for k in ("exclud", "dormant", "not enabled",
                                               "未启用", "不参与", "v1")),
                        f"checkstyle 只能以「V1 排除」身份出现，实际行：{ln.strip()!r}")

    def test_no_gate_enumeration_narrative(self):
        # L7：计数/枚举式叙述会在 Registry 变更后成为新事实源冲突
        self.assertIsNone(
            re.search(r"gate results summary\s*\(", self.text, re.I),
            "不得再以枚举式叙述罗列 gate（Registry 才是唯一来源）")


if __name__ == "__main__":
    unittest.main()
