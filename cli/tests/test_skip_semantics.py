#!/usr/bin/env python3
"""A2 —— `--skip` 产品语义（冻结 2026-09-30）。

## 一句话

> **`--skip` 不是「跳过这个 Gate」，而是「若环境探测失败，则以
> `not-applicable` 代替 `env/failed`」。它是环境降级策略，不是参与开关。**

## 为什么需要单独裁定

`--skip` 此前只是「已识别的历史债务」。门禁语义裁定 B 之后，
Registry 正式采用了它：

```text
format-jdt-c2 {src} --batch --changed --json [--skip]
```

它已成为**当前 adopted command 的产品语义**，不再是历史遗留。

## 冻结的八条

| # | 问题 | 裁定 |
|---|---|---|
| 1 | `--skip` 表示什么 | 环境降级策略（反应式），**不是**参与开关 |
| 2 | 谁可以设置 | **仅调用方**（`options.skip`）；Gate 不得自设，AI 不得按任务自决 |
| 3 | 何时生效 | 仅当 ① 环境探测失败 **且** ② `--batch` 生效；两个分支之外永不读取 |
| 4 | env 正常时 | **必须被忽略**（已实测）；否则退化为「关掉 JDT」的通用开关 |
| 5 | `env/failed` 与 `not-applicable` 的边界 | 边界是**调用方是否预先授权降级**，**不是** Gate 是否 `optional` |
| 6 | develop 是否自动传入 | **不传**（`runtime-develop.md` 钉死 `skip: false`）；`[--skip]` 仅供操作者显式覆盖 |
| 7 | `not_participating` 是否取代 | **不取代** —— 反应式 vs 预判式，职责不同（见下表） |
| 8 | 是否保留现有行为 | **保留**；A2 缺的是冻结的 Contract 与钉住的测试，不是重设计 |

## `--skip` 与 `not_participating` 的边界

| | `--skip` | `not_participating` |
|---|---|---|
| 决定者 | **Gate 自己**（探测后） | **调用方**（spawn 前） |
| 时机 | **反应式** | **预判式** |
| 进程 | 已 spawn | **不 spawn** |
| 产出 | 合法 Result（`check/not-applicable`） | 无 Result，entry = `not-participating` + reason |
| 前置条件 | `--batch` 且环境探测失败 | gate 必须 `optional: true`，reason 必填 |
| 环境正常时 | **被忽略**，门禁照常执行 | 不适用（调用方已判定不参与） |

**选用规则**

```text
调用方已知环境不可用   -> not_participating（不 spawn，reason 必填）
调用方不知道           -> 不传 skip；Gate 自行探测 -> env/failed -> 阻断
操作者显式覆盖         -> options.skip = true（降级为 not-applicable）
```

> 第三条是**操作者级别的逃生舱**，不是 runtime 级别的常规路径。
> 让 runtime 静默降级格式门禁，正是本工作区一直在消除的
> 「Task Verification 与 Repository Baseline 混在一起」的同族问题。
"""
import atexit
import importlib.util
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
EMPTY_HOME = "/tmp/opencode/a2-empty-home"

# 有真实 JDT 违规的源目录：用于「skip 不得掩盖质量失败」。
# 自包含夹具（2026-10-10）：源在仓内 cli/tests/fixtures/dirty-src/，运行时复制到
# 非 git 临时目录——门禁 --changed 在非 git 目录回退全量扫描，确定性触发违规；
# 此前硬编码 /tmp/opencode/blind/src，随机器 /tmp 清理丢失后 5 个测试退化为
# input/failed。夹具缺失时 copytree 在导入期直接报错，不再静默假通过。
_FIXTURE_SRC = REPO / "cli" / "tests" / "fixtures" / "dirty-src"
_DIRTY_TMP = tempfile.mkdtemp(prefix="a2-dirty-src-")
atexit.register(shutil.rmtree, _DIRTY_TMP, ignore_errors=True)
DIRTY = str(Path(_DIRTY_TMP) / "src")
shutil.copytree(_FIXTURE_SRC, DIRTY)


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, REPO / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


GR = _load("gr_a2", "tools/gate-runner.py")
TPL = _load("tpl_a2", "tools/gate-template.py")


def _spawn_nohome(argv, cwd=None):
    """模拟「环境不可用」：空 HOME → 无 JDK、无 JDT 闭包。"""
    env = {k: v for k, v in os.environ.items() if k != "JAVA_HOME"}
    env["HOME"] = EMPTY_HOME
    p = subprocess.run(argv, cwd=str(cwd or GR.WORKSPACE_ROOT), env=env,
                       capture_output=True, text=True, shell=False, timeout=900)
    return p.returncode, p.stdout, p.stderr


def _counting(inner):
    """包装 spawn 以记录调用次数（用于证明 not_participating 不 spawn）。"""
    calls = []

    def spawn(argv, cwd=None):
        calls.append(argv)
        return inner(argv, cwd)
    spawn.calls = calls
    return spawn


def _jdt(res):
    return next(g for g in res["gates"] if g["gate"] == "format-jdt-c2")


def _run(options=None, np=None, spawn=None, src=DIRTY):
    code, res = GR.run(GR.load_registry(REPO), "develop",
                       inputs={"src": src}, options=options or {},
                       not_participating=np or {}, spawn=spawn or GR.subprocess_spawn)
    return code, res, _jdt(res)


class TestSkipIsEnvDegradationNotParticipation(unittest.TestCase):
    """裁定 1 / 3 / 4 —— skip 是反应式环境降级，且 env 正常时必须被忽略。"""

    def setUp(self):
        Path(EMPTY_HOME).mkdir(parents=True, exist_ok=True)

    def test_skip_is_ignored_when_env_is_healthy(self):
        """裁定 4：环境正常时 `--skip` **必须**被忽略，门禁照常执行。

        这是最容易被绕过的一条：若 skip 在环境正常时也能让门禁不跑，
        它就退化成「关掉 JDT」的通用开关，与 not_participating 职责重叠。
        """
        _, _, j = _run(options={"skip": True})
        self.assertEqual(j["execution_status"], "executed")
        r = j["result"]
        self.assertNotEqual(r["outcome"], "not-applicable",
                            "环境正常时 --skip 不得让门禁不参与（裁定 4）")
        self.assertNotEqual(r["stage"], "env")

    def test_skip_has_no_effect_on_result_when_env_healthy(self):
        """skip=true 与不传 skip，在环境正常时 Result 必须完全一致。"""
        _, _, a = _run(options={"skip": True})
        _, _, b = _run(options={"skip": False})
        self.assertEqual(a["result"]["stage"], b["result"]["stage"])
        self.assertEqual(a["result"]["outcome"], b["result"]["outcome"])
        self.assertEqual(a["result"]["facts"], b["result"]["facts"],
                         "环境正常时 --skip 不得改变任何 Result 事实")

    def test_skip_only_effective_when_env_unusable(self):
        """裁定 1 / 3：仅在环境探测失败时降级为 not-applicable。"""
        code, res, j = _run(options={"skip": True}, spawn=_spawn_nohome)
        self.assertEqual(j["execution_status"], "executed",
                         "skip 路径下进程仍须真实执行并自报 Result")
        self.assertEqual((j["result"]["stage"], j["result"]["outcome"]),
                         ("check", "not-applicable"))
        self.assertEqual(j["result"]["diagnostics"].get("skipped"), "--skip")
        self.assertEqual(code, 0, "not-applicable 不得阻断 develop")

    def test_env_unusable_without_skip_blocks(self):
        """裁定 5 的另一半：无 skip 时 env 不可用必须**阻断**，不得静默通过。"""
        code, res, j = _run(options={"skip": False}, spawn=_spawn_nohome)
        self.assertEqual((j["result"]["stage"], j["result"]["outcome"]),
                         ("env", "failed"))
        self.assertEqual(res["decision"], "block")
        self.assertEqual(code, 1, "env/failed 必须让 develop 阻断（exit 1）")

    def test_skip_cannot_mask_a_quality_failure(self):
        """`--skip` 只守 env 分支，**不得**把质量失败变成通过。"""
        code, res, j = _run(options={"skip": True})   # 环境正常 + 有违规
        self.assertNotIn(j["result"]["outcome"], ("not-applicable", "passed"),
                         "--skip 不得掩盖质量失败（裁定 1：它只管环境降级）")
        self.assertIn(j["result"]["outcome"], ("warned", "failed"))


class TestBothEnvBranchesAreCovered(unittest.TestCase):
    """`--skip` 守着**两个** env 分支，两个都必须被覆盖。

    首版只覆盖了 JDT 闭包分支 —— 因为空 HOME 模拟下 JDK 仍能从
    `/usr/lib/jvm/*` 找到（find_java 的最后一级探测）。于是「撤回 JDK 分支的
    skip 条件」这一变异**不会让任何测试失败**：分支根本没被执行到。

    > 覆盖缺口与断言强度是两回事：断言可以很强，但若它守护的分支从未执行，
    > 它对缺陷就完全免疫。

    用 `--java <不存在的路径>` 确定性触发 JDK 分支（find_java 对显式路径
    只做存在性判断，不存在即返回 None）。
    """

    def _reg_with_bad_java(self):
        reg = GR.load_registry(REPO)
        jdt = next(g for g in reg["gates"]["develop"] if g["name"] == "format-jdt-c2")
        jdt["cmd"] = jdt["cmd"].replace("--json", "--java /nonexistent/java --json")
        return reg

    def _run_bad_java(self, options):
        code, res = GR.run(self._reg_with_bad_java(), "develop",
                           inputs={"src": DIRTY}, options=options,
                           not_participating={}, spawn=GR.subprocess_spawn)
        return code, res, _jdt(res)

    def test_jdk_missing_branch_with_skip_is_not_applicable(self):
        code, res, j = self._run_bad_java({"skip": True})
        self.assertEqual(j["execution_status"], "executed")
        self.assertEqual((j["result"]["stage"], j["result"]["outcome"]),
                         ("check", "not-applicable"),
                         "JDK 缺失 + skip 应降级为 not-applicable")
        self.assertEqual(code, 0)

    def test_jdk_missing_branch_without_skip_blocks(self):
        code, res, j = self._run_bad_java({"skip": False})
        self.assertEqual((j["result"]["stage"], j["result"]["outcome"]),
                         ("env", "failed"),
                         "JDK 缺失且未授权降级必须 env/failed 阻断")
        self.assertEqual(res["decision"], "block")
        self.assertEqual(code, 1)

    def test_both_env_branches_behave_identically(self):
        """两个 env 分支的 skip 语义必须一致（否则行为取决于哪次探测先失败）。"""
        _, _, closure = _run(options={"skip": True}, spawn=_spawn_nohome)
        _, _, jdk = self._run_bad_java({"skip": True})
        self.assertEqual(closure["result"]["stage"], jdk["result"]["stage"])
        self.assertEqual(closure["result"]["outcome"], jdk["result"]["outcome"])
        self.assertEqual(closure["result"]["diagnostics"].get("skipped"),
                         jdk["result"]["diagnostics"].get("skipped"))


class TestSkipBoundaryWithNotParticipating(unittest.TestCase):
    """裁定 5 / 7 —— 两者职责不同，边界是「谁预先知道」。"""

    def test_not_participating_is_preemptive_and_does_not_spawn(self):
        """预判式：进程根本不启动。"""
        spawn = _counting(GR.subprocess_spawn)
        code, res, j = _run(np={"format-jdt-c2": "JDT 环境未安装"}, spawn=spawn)
        self.assertEqual(j["execution_status"], "not-participating")
        self.assertEqual(j["diagnostics"]["reason"], "JDT 环境未安装")
        self.assertEqual(code, 0)
        self.assertFalse(any("format-jdt-gate.py" in " ".join(a) for a in spawn.calls),
                         "not_participating 不得 spawn 该 Gate")

    def test_not_participating_requires_reason(self):
        """reason 必填（附四规则 10：未参与必须记录原因、不得静默）。"""
        code, res, j = _run(np={"format-jdt-c2": ""})
        self.assertEqual(j["execution_status"], "execution-failed")
        self.assertEqual(j["diagnostics"]["error"], "participation-reason-missing")
        self.assertEqual(code, 2, "缺 reason 是 Runner 自身失败（exit 2），不得放行")

    def test_not_participating_denied_for_non_optional_gate(self):
        """`optional: true` 只授予 not_participating 资格。"""
        code, res, _ = _run(np={"format-check": "试图退出"})
        entry = next(g for g in res["gates"] if g["gate"] == "format-check")
        self.assertEqual(entry["execution_status"], "execution-failed")
        self.assertEqual(entry["diagnostics"]["error"], "participation-denied")

    def test_optional_does_not_imply_skip(self):
        """裁定 5：`optional: true` **不隐含** skip 权限。

        `format-jdt-c2` 是 `optional: true`，但环境不可用且未授权降级时
        依然 env/failed 阻断 —— optionality 与降级是两件事。
        """
        reg = GR.load_registry(REPO)
        jdt = next(g for g in reg["gates"]["develop"] if g["name"] == "format-jdt-c2")
        self.assertTrue(jdt.get("optional"))
        code, res, j = _run(options={"skip": False}, spawn=_spawn_nohome)
        self.assertEqual(res["decision"], "block",
                         "optional gate 在 env 不可用且未授权时必须阻断")


class TestSkipExpansionIsCallerControlled(unittest.TestCase):
    """裁定 2 / 6 —— 只有调用方能设；develop 不自动传入。"""

    def _argv(self, options):
        reg = GR.load_registry(REPO)
        jdt = next(g for g in reg["gates"]["develop"] if g["name"] == "format-jdt-c2")
        return TPL.evaluate(jdt["cmd"], inputs={"src": DIRTY}, options=options)

    def test_skip_expands_only_when_options_says_so(self):
        self.assertIn("--skip", self._argv({"skip": True}))
        self.assertNotIn("--skip", self._argv({"skip": False}))
        self.assertNotIn("--skip", self._argv({}))

    def test_gate_never_self_declares_skip(self):
        """裁定 2：Gate 不得为自己设置 skip（那等于自证合规）。"""
        src = (REPO / "tools/format-jdt-gate.py").read_text(encoding="utf-8")
        # 允许「读取 args.skip」；禁止「把自己写进 not_participating」之类自设
        self.assertNotIn("not_participating", src,
                         "Gate 不得自设 not_participating（那是调用方的决定）")
        self.assertIn("args.skip", src)

    def test_develop_pins_skip_false(self):
        """裁定 6：`runtime-develop.md` 钉死 `skip: false`。

        这意味着 Registry 的 `[--skip]` 在 develop 路径上**从未被行使** ——
        它是操作者级别的显式覆盖能力，不是 runtime 的常规开关。
        """
        rt = (REPO / "templates/runtime/runtime-develop.md").read_text(encoding="utf-8")
        m = re.search(r'"options"\s*:\s*\{[^}]*\}', rt)
        self.assertIsNotNone(m, "runtime-develop.md 未找到 options 片段")
        self.assertIn('"skip": false', m.group(0),
                      "develop 必须钉死 skip: false（裁定 6：不自动降级）")


if __name__ == "__main__":
    unittest.main()
