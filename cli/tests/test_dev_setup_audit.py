#!/usr/bin/env python3
"""dev-setup-audit 契约测试（D1-γ）。

被测对象是**诊断器**，不是 dev-setup 本身：
- 只读、退出码恒 0、不进门禁（`check.py` 不装配本工具）；
- 四态分支（ok / missing / legacy / unclassified）与三态 mapping 的判定边界；
- 文本与 JSON 共用同一份判定结果（防止两套逻辑漂移）；
- 真实语料回归（工作区不存在时跳过，不伪造结论）。
"""
import contextlib
import importlib.util
import io
import json
import pathlib
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parents[2]
_TOOL = REPO / "tools" / "dev-setup-audit.py"

spec = importlib.util.spec_from_file_location("dev_setup_audit", _TOOL)
dsa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dsa)

CARD = "# 卡片\n"
GOOD_CTX = "project_id: demo\nbranches:\n  api: cc20261001_demo_api\n"
GOOD_MAP = (
    "task:\n  id: T-1\n"
    "repository:\n"
    "  available:\n"
    "  - service: api\n"
    "    path: api\n"
    "    branch: master\n"
    "    dev_branch: cc20261001_demo_api\n"
    "    remote: git@example.com:demo/api.git\n"
    "  unavailable: []\n"
    "specification:\n  reference: openspec/changes/demo/\n"
)


def build(root, ws_id="demo", cards=1, ctx=GOOD_CTX, mapping=GOOD_MAP):
    """在工作区根下造一个最小可用工作区（cards=0 用于 not-scope 用例）。"""
    ws = pathlib.Path(root) / "workspaces" / ws_id
    change = ws / "openspec" / "changes" / "demo"
    (change / "tasks" / "cards").mkdir(parents=True, exist_ok=True)
    (ws / "contexts").mkdir(parents=True, exist_ok=True)
    for index in range(cards):
        (change / "tasks" / "cards" / ("T-%03d.md" % (index + 1))).write_text(CARD, encoding="utf-8")
    if ctx is not None:
        (ws / "contexts" / "project-context.yaml").write_text(ctx, encoding="utf-8")
    if mapping is not None:
        (ws / "workspace.yaml").write_text(mapping, encoding="utf-8")
    return ws


# 结构性不变量（2026-11-12，用户授权 D1）：三态封闭集合取自
# tools/dev-setup-audit.py 的 context_state / mapping_state / branch_state。
# 语料新增项目不再触发数量红灯，但每个项目（含新增项）仍须落在封闭集合内。
CONTEXT_STATES = frozenset({"valid", "missing", "empty", "malformed"})
MAPPING_STATES = frozenset({"ok", "missing", "keys-missing", "path-absolute"})
BRANCH_STATES = frozenset({"ok", "legacy", "unclassified", "missing"})


def corpus_violations(results):
    """返回结构性违规描述列表；空列表代表结构合规。

    与具体语料数量解耦：新增 in-scope 项目不再让基线红灯（2026-11-10、11-12
    两次因硬编码项目数复发）。判定面从「数字」转到「结构」，强度不降。
    """
    problems = []
    for item in results:
        for field, allowed in (
            ("context", CONTEXT_STATES),
            ("mapping", MAPPING_STATES),
            ("branches", BRANCH_STATES),
        ):
            value = getattr(item, field)
            if value not in allowed:
                problems.append(
                    "%s.%s=%r outside %s"
                    % (item.id, field, value, sorted(allowed))
                )
        if item.cards < 1:
            problems.append("%s.cards=%r below 1" % (item.id, item.cards))
    return problems


class TestContextLayers(unittest.TestCase):
    """L1 存在性/非空 + L2 语法；L3 语义本轮不纳入。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    def _state(self):
        results, _ = dsa.audit(pathlib.Path(self.root) / "workspaces")
        return results[0].context, results[0].context_error

    def test_valid(self):
        build(self.root)
        self.assertEqual(self._state()[0], "valid")

    def test_missing(self):
        build(self.root, ctx=None)
        self.assertEqual(self._state()[0], "missing")

    def test_empty(self):
        build(self.root, ctx="   \n\n")
        self.assertEqual(self._state()[0], "empty")

    def test_malformed_carries_integer_location(self):
        build(self.root, ctx="project_id: demo\nname: [x]y\n")
        state, error = self._state()
        self.assertEqual(state, "malformed")
        self.assertIsInstance(error.get("line"), int)
        self.assertIsInstance(error.get("column"), int)


class TestMapping(unittest.TestCase):
    """必备键 + 相对路径形式；不检查目标路径是否存在。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    def _result(self):
        results, _ = dsa.audit(pathlib.Path(self.root) / "workspaces")
        return results[0]

    def test_ok(self):
        build(self.root)
        self.assertEqual(self._result().mapping, "ok")

    def test_missing(self):
        build(self.root, mapping=None)
        self.assertEqual(self._result().mapping, "missing")

    def test_keys_missing_names_the_service(self):
        broken = GOOD_MAP.replace("    branch: master\n", "")
        build(self.root, mapping=broken)
        result = self._result()
        self.assertEqual(result.mapping, "keys-missing")
        self.assertEqual(result.mapping_detail["keys_missing"]["api"], ["branch"])

    def test_absolute_path_is_flagged(self):
        absolute = GOOD_MAP.replace("    path: api\n", "    path: /home/x/ws/projects/api\n")
        build(self.root, mapping=absolute)
        result = self._result()
        self.assertEqual(result.mapping, "path-absolute")
        self.assertEqual(result.mapping_detail["path_absolute"], ["api"])

    def test_target_path_existence_is_not_checked(self):
        # 设计约束：ADR-0008 用存在性做 available/unavailable 分类，不是 Exit Criteria 要求
        build(self.root)          # path=api，但 projects/api 并不存在
        self.assertEqual(self._result().mapping, "ok")


class TestBranches(unittest.TestCase):
    """四态封闭：ok / missing / legacy / unclassified（不设 invalid）。"""

    def test_ok(self):
        self.assertEqual(dsa.branch_state("cc20261001_demo_api")[0], "ok")

    def test_missing(self):
        self.assertEqual(dsa.branch_state("")[0], "missing")

    def test_legacy_needs_pre_rule_date(self):
        state, date_part = dsa.branch_state("cc20260701_wecom_live_api")
        self.assertEqual(state, "legacy")
        self.assertLess(date_part, dsa.BRANCH_RULE_SINCE)

    def test_unparseable_after_rule_is_not_legacy(self):
        # 下划线导致不可切分 → parse 失败，但日期晚于规则：必须判 unclassified
        self.assertEqual(dsa.branch_state("cc20261029_foo_bar_api")[0], "unclassified")

    def test_unparseable_without_date_is_unclassified(self):
        self.assertEqual(dsa.branch_state("handmade-branch")[0], "unclassified")

    def test_workspace_aggregation_is_worst_wins(self):
        with tempfile.TemporaryDirectory() as tmp:
            mixed = GOOD_MAP.replace("cc20261001_demo_api\n", "cc20261029_foo_bar_api\n")
            build(tmp, mapping=mixed)
            results, _ = dsa.audit(pathlib.Path(tmp) / "workspaces")
            self.assertEqual(results[0].branches, "unclassified")
            self.assertEqual(results[0].branch_unclassified, ["cc20261029_foo_bar_api"])


class TestScope(unittest.TestCase):
    """候选集与 in-scope 判据：不硬编码工作区清单。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_no_cards_is_skipped_with_reason(self):
        build(self.root, ws_id="scratch", cards=0)
        results, skipped = dsa.audit(self.root / "workspaces")
        self.assertEqual(results, [])
        self.assertEqual(skipped, [{"id": "scratch", "reason": "no-cards"}])

    def test_archived_is_skipped_with_reason(self):
        build(self.root, ws_id="archived", cards=1)
        _, skipped = dsa.audit(self.root / "workspaces")
        self.assertEqual(skipped, [{"id": "archived", "reason": "archived"}])

    def test_skipped_entries_are_visible_not_silent(self):
        build(self.root, ws_id="real")
        build(self.root, ws_id="scratch", cards=0)
        results, skipped = dsa.audit(self.root / "workspaces")
        self.assertEqual([item.id for item in results], ["real"])
        self.assertEqual([item["id"] for item in skipped], ["scratch"])


class TestOutputContract(unittest.TestCase):
    """退出码恒 0、文本与 JSON 同源、双跑一致。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name
        build(self.root, ctx=None)          # 造一个必然有 finding 的用例

    def tearDown(self):
        self._tmp.cleanup()

    def test_findings_do_not_change_exit_code(self):
        results, skipped = dsa.audit(pathlib.Path(self.root) / "workspaces")
        self.assertTrue(results[0].finding())
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(dsa.main(["--workspace-root", self.root]), 0)

    def test_text_and_json_share_one_result(self):
        results, skipped = dsa.audit(pathlib.Path(self.root) / "workspaces")
        text = dsa.render_text(self.root, results, skipped)
        payload = json.loads(dsa.render_json(self.root, results, skipped))
        self.assertIn("context    : missing", text)
        self.assertEqual(payload["workspaces"][0]["context"]["state"], "missing")
        self.assertEqual(payload["summary"]["in_scope"], 1)

    def test_two_runs_are_byte_identical(self):
        root = pathlib.Path(self.root) / "workspaces"
        first = dsa.render_text(self.root, *dsa.audit(root))
        second = dsa.render_text(self.root, *dsa.audit(root))
        self.assertEqual(first, second)


class TestReservedWorkspaceNames(unittest.TestCase):
    """`_artifacts` 不是工作区：既不 in-scope，也不作为 skipped 上报（2026-11-10）。"""

    def test_t3_artifacts_dir_is_neither_in_scope_nor_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            build(tmp, ws_id="demo")
            (pathlib.Path(tmp) / "workspaces" / "_artifacts" / "scan").mkdir(parents=True)
            in_scope, skipped = dsa.discover(pathlib.Path(tmp) / "workspaces")
            self.assertEqual([e["id"] for e in in_scope], ["demo"])
            self.assertEqual(skipped, [])


class TestRealCorpus(unittest.TestCase):
    """真实语料回归：本机基线，工作区不可用时跳过（不伪造结论）。"""

    ROOT = REPO.parent / "workspaces"

    def setUp(self):
        if not self.ROOT.is_dir():
            self.skipTest("workspaces 不可用")

    def test_baseline(self):
        results, skipped = dsa.audit(self.ROOT)
        by_id = {item.id: item for item in results}
        # P112：本用例记录的是**本机参考语料**的基线。工作区根存在但不是该语料
        # （空目录、别的机器的工作区）时不适用 → SKIP；同一语料下数字漂移仍 FAIL。
        reference = {
            "syskedown",
            "pywechat-live-2608",
            "202610-qa-housekeeping-optimization",
            "202610-housekeeping-oss-backup-cleanup",
        }
        if not reference & set(by_id):
            self.skipTest("reference workspace corpus absent (not a real-corpus env)")
        # 2026-11-12（用户授权 D1）：数量硬编码 → 结构性不变量。语料新增项目不再
        # 触发红灯；改校验「必备参考项齐全 + 每项三态封闭 + 每项至少一张卡 +
        # skip reason 集合」。原有 7 条逐项断言未改，判定面从数字转到结构。
        self.assertEqual(
            corpus_violations(results), [],
            "in-scope 项目三态越界需人工复核作用域规则",
        )
        self.assertTrue(
            reference <= set(by_id),
            "参考语料必备项缺失: %s" % sorted(reference - set(by_id)),
        )
        self.assertGreaterEqual(
            len(results), len(reference),
            "in-scope 项目少于参考语料必备项数",
        )
        self.assertEqual({item["reason"] for item in skipped}, {"no-cards", "archived"})
        # 2026-10-30：syskedown 的上下文产物由回填补齐（此前只有 ADR-0008 的
        # project.yaml 映射文件），断言随之从 missing 改为 valid——基线变更来自
        # 被修掉的缺陷本身，不是放宽判定。
        self.assertEqual(by_id["syskedown"].context, "valid")
        self.assertEqual(by_id["pywechat-live-2608"].context, "missing")
        self.assertEqual(by_id["pywechat-live-2608"].branches, "legacy")
        self.assertEqual(len(by_id["pywechat-live-2608"].branch_legacy), 3)
        self.assertEqual(by_id["202610-qa-housekeeping-optimization"].context, "malformed")
        self.assertEqual(by_id["202610-qa-housekeeping-optimization"].mapping, "path-absolute")
        self.assertEqual(by_id["202610-housekeeping-oss-backup-cleanup"].context, "malformed")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(dsa.main(["--workspace-root", str(REPO.parent)]), 0)


class TestCorpusStructure(unittest.TestCase):
    """D1 回归：结构性基线不依赖语料数量，但拒绝三态越界。"""

    def _result(self, ws_id, **overrides):
        values = dict(id=ws_id, cards=1, context="valid", mapping="ok", branches="ok")
        values.update(overrides)
        return dsa.WorkspaceResult(**values)

    def test_accepts_arbitrary_corpus_size(self):
        for size in (4, 5, 11, 20):
            results = [self._result("ws-%02d" % index) for index in range(size)]
            self.assertEqual(corpus_violations(results), [])

    def test_new_project_in_real_corpus_keeps_structure_clean(self):
        """真实临时语料：从 2 个项目增到 3 个，结构判定不受数量影响。"""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "workspaces"
            build(tmp, ws_id="ws-a")
            build(tmp, ws_id="ws-b")
            before, skipped = dsa.audit(root)
            self.assertEqual(len(before), 2)
            self.assertEqual(corpus_violations(before), [])
            self.assertEqual(skipped, [])
            build(tmp, ws_id="ws-c")
            after, _ = dsa.audit(root)
            self.assertEqual(len(after), 3)
            self.assertEqual(corpus_violations(after), [])

    def test_accepts_all_declared_states(self):
        results = [self._result("c-" + state, context=state) for state in CONTEXT_STATES]
        results += [self._result("m-" + state, mapping=state) for state in MAPPING_STATES]
        results += [self._result("b-" + state, branches=state) for state in BRANCH_STATES]
        self.assertEqual(corpus_violations(results), [])

    def test_rejects_unknown_context_state(self):
        problems = corpus_violations([self._result("bad", context="invented")])
        self.assertEqual(len(problems), 1)
        self.assertIn("bad.context", problems[0])

    def test_rejects_unknown_mapping_and_branch_states(self):
        problems = corpus_violations([
            self._result("bad-m", mapping="invented"),
            self._result("bad-b", branches="invented"),
        ])
        self.assertEqual(len(problems), 2)

    def test_rejects_zero_card_entry(self):
        problems = corpus_violations([self._result("bad-cards", cards=0)])
        self.assertEqual(len(problems), 1)
        self.assertIn("cards", problems[0])


if __name__ == "__main__":
    unittest.main()
