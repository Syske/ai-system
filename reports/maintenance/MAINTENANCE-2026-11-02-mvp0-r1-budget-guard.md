# R1 交付报告 — Prompt Budget Guard 测量口径修正

- 日期: 2026-11-02
- 状态: **已验收（2026-11-02，用户裁定）** —— 验收记录见 `maintenance/MAINTENANCE-2026-11-02-mvp0-a1a2-delivery.md` §八（本文件为其证据来源，不另立验收文件）
- 授权: 用户「R1：修正测量口径」；R2 未启动（须 R1 验收后独立授权）
- 性质: **仅改测试测量口径**。提示词内容零改动、预算上限零改动、骨架化机制零改动
- 变更文件: `cli/tests/test_services.py`（+76 / −4，**唯一改动文件**）

---

## 1. 变更文件及 diff（R1 增量，非累计）

相对上一轮（A2 已把 `PROMPT_BUDGET` 定为 9600、并加了 develop 空 context 钉住），本轮增量如下：

### 1.1 测量口径注释与常量（`PROMPT_BUDGET` 之后新增）

```python
#
# 测量口径（MVP-0/R1，2026-11-02）：**必须用真实 context 测**。
# 旧口径只测 `context={}`，而真实运行的提示词会插入 Project ID / Task ID /
# Related Issue 等输入值；develop 实测空 context 9536 → 两项输入 9618（**超 18**）。
# 空 context 只是**下限**，不能当上限回归的判据（与上一条 prepare 历史同根：
# 「上限存在，但测的不是真实输入后的长度」）。预算上限本身**未变**（9600）。
PROMPT_BUDGET = 9600                      # ← 上限未变

REAL_PROJECT_ID = "202610-public-security-storage-no-ai-parse-optimization"   # 实测最长真实 id（55 字符）
REAL_TASK_ID = "T-030"
REAL_ISSUE_ID = "ISSUE-20261030-01"

DEVELOP_BUDGET_SCENARIOS = (               # R1 要求覆盖的四个场景
    ("空 context", {}),
    ("Project ID", {"Project ID": REAL_PROJECT_ID}),
    ("Project ID + Task ID", {"Project ID": REAL_PROJECT_ID, "Task ID": REAL_TASK_ID}),
    ("三项输入", {"Project ID": REAL_PROJECT_ID, "Task ID": REAL_TASK_ID,
                 "Related Issue": REAL_ISSUE_ID}),
)

OTHER_WORKFLOW_REAL_INPUTS = {             # 其他主链 workflow 按**各自声明的输入字段**给全值
    "release": {"Workspace ID": …, "Release Version": "v1.2.0", "Environment": "prod"},
    "prepare": {"Change Request": …, "Change ID": …, "Requirement Documents": …, "Related Issues": …},
    "code-review": {"Projects": …, "MR": "22", "Target Theme": …, "Branch Mapping": …,
                    "Base Branch": "ipd", "Review Focus": "all", "Confluence Spec Page Id": "123456"},
}
```

### 1.2 新增断言助手（超限时报出具体长度与超出量）

```python
    def _assert_within_budget(self, workflow, label, context):
        """真实 context 下的预算回戒：超限时报出具体长度与超出量。"""
        size = len(self.pb.build(workflow=workflow, context=context))
        self.assertLess(
            size, PROMPT_BUDGET,
            f"{workflow} 提示词超限（场景：{label}）：{size} >= {PROMPT_BUDGET}"
            f"（超出 {size - PROMPT_BUDGET} 字符）—— 预算上限不得上调，"
            f"应在提示词内部做等义压缩")
        return size
```

### 1.3 新增两个预算用例

```python
    def test_develop_prompt_budget_real_contexts(self):
        for label, context in DEVELOP_BUDGET_SCENARIOS:
            with self.subTest(scenario=label):
                self._assert_within_budget("develop", label, context)

    def test_other_workflows_prompt_budget_real_contexts(self):
        for workflow, context in OTHER_WORKFLOW_REAL_INPUTS.items():
            with self.subTest(workflow=workflow):
                self._assert_within_budget(workflow, "全部已声明输入", context)
```

### 1.4 移除旧口径断言（`test_workflow_prompt_skeletonized`）

删掉这三行（它们只测空 context，正是缺陷所在）：

```diff
-        self.assertLess(len(prompt), PROMPT_BUDGET)
-        prepare_prompt = self.pb.build(workflow="prepare", context={})
-        self.assertLess(len(prepare_prompt), PROMPT_BUDGET)
-        # develop 钉住（MVP-0/A2）…
-        develop_prompt = self.pb.build(workflow="develop", context={})
-        self.assertLess(len(develop_prompt), PROMPT_BUDGET)
```

该用例**保留**其原有职责：断言骨架化确实生效（`# Phase 1` 标题保留 + `Full runtime template` 指针存在），只是不再用空 context 兼任预算回归。

> 注：`git diff` 对 HEAD 显示的 `-PROMPT_BUDGET = 9300` 是**累计**差异（含上一轮未提交的 A2）。R1 的净增量是上文 1.1–1.4。

---

## 2. 修改前后的测量口径

| | 修改前 | 修改后 |
|---|---|---|
| 被测对象 | `pb.build(workflow=W, context={})` | `pb.build(workflow=W, context=<真实输入>)` |
| develop 场景数 | 1（空） | **4**（空 / Project ID / Project ID+Task ID / 三项输入） |
| release / prepare | 空 context | **全部已声明输入**（`Workspace ID`+`Release Version`+`Environment`；`Change Request`+`Change ID`+`Requirement Documents`+`Related Issues`） |
| code-review | 未纳入 | **全部已声明输入**（7 个字段） |
| 失败信息 | `AssertionError: 9603 not less than 9600`（无场景名） | 带 workflow + 场景 + 实际长度 + 超出量 + 处置指向 |
| 输入取值 | — | 实测**最长**真实 project id（55 字符），口径不偏乐观 |
| 预算上限 | 9,600 | 9,600（**未变**） |

**为什么 code-review 也纳入**：同一类缺陷（"上限存在，但测的不是真实输入后的长度"）在任一主链 workflow 上都成立；其字段名与 develop 不同，只测空 context 同样测不到插值。实测它 8,468（余 1,132），纳入零成本且堵住同一盲区。**未新增任何 workflow 的预算约束语义**，只是把既有上限测对。

---

## 3. 对应测试与真实 context 测量结果

### 3.1 真实测量（本轮 R1 直接产出）

| workflow | 场景 | 长度 | 对 9,600 |
|---|---|---|---|
| **develop** | 空 context | 9,536 | 余 64 |
| **develop** | Project ID | **9,603** | **超 3** |
| **develop** | Project ID + Task ID | **9,618** | **超 18** |
| **develop** | 三项输入 | **9,651** | **超 51** |
| release | 全部已声明输入 | 9,160 | 余 440 |
| prepare | 全部已声明输入 | 9,360 | 余 240 |
| code-review | 全部已声明输入 | 8,468 | 余 1,132 |

**结论：预算越界是 develop 独有，且只在输入插值后出现。**

### 3.2 测试执行

```
$ python3 -m unittest cli.tests.test_services -v
FAIL: test_develop_prompt_budget_real_contexts (scenario='Project ID')
  AssertionError: 9603 not less than 9600 : develop 提示词超限（场景：Project ID）：9603 >= 9600（超出 3 字符）
FAIL: test_develop_prompt_budget_real_contexts (scenario='Project ID + Task ID')
  AssertionError: 9618 not less than 9600 : develop 提示词超限（场景：Project ID + Task ID）：9618 >= 9600（超出 18 字符）
FAIL: test_develop_prompt_budget_real_contexts (scenario='三项输入')
  AssertionError: 9651 not less than 9600 : develop 提示词超限（场景：三项输入）：9651 >= 9600（超出 51 字符）

$ python3 -m unittest cli.tests.test_services.TestPromptBuilder.test_other_workflows_prompt_budget_real_contexts
OK

全量套件：Ran 1551 tests → **FAILED (failures=3)**（3 个失败全部是本用例的三个超限子场景）
```

### 3.3 **红灯是 R1 的预期结果，不是回归**

守卫修好后第一次如实报出越界。这不是新引入的缺陷，而是**把一直存在但被空 context 掩盖的越界暴露出来**。

因此当前仓库处于 **`check.py` FAIL 1 error** 状态（该 error 即此用例）。这一状态在 R2 完成前**不应**被"修绿"——可选的做法只有三种，均被用户 §三 禁止（上调预算 / 压缩判据逻辑 / 重构骨架化）。已在 §7 登记。

---

## 4. 预算余量

| 场景 | 余量（正=可再增，负=已超） |
|---|---|
| develop 空 context | **+64** |
| develop Project ID | **−3** |
| develop Project ID + Task ID | **−18** |
| develop 三项输入 | **−51** |
| release 全输入 | +440 |
| prepare 全输入 | +240 |
| code-review 全输入 | +1,132 |

**R2 的硬约束**：等义压缩需使最坏场景（三项输入 9,651）降到 < 9,600，即**至少 −51**；用户要求"至少 120 字符"，则压缩后最坏场景应为 **9,531（余 69）**。

---

## 5. 语义保持检查

| 检查 | 方法 | 结果 |
|---|---|---|
| 提示词内容未变 | 改前/改后同一 context 比对长度 | 9,536 / 9,603 / 9,618 / 9,651 —— **逐项相同** |
| 提示词 golden 基线 | `prompt-golden.py` | **6/6 一致**（未 `--update`） |
| prefix stability | `prompt-metrics.py` | **16/16**（见 §6） |
| 生产代码 | `git diff` 范围 | **仅 `cli/tests/test_services.py`**；`cli/services/prompt_builder.py` 零改动 |
| 骨架化机制 | 同上 | 未触碰（`_skeletonize_runtime` 零 diff） |
| 预算上限 | 常量 | `PROMPT_BUDGET = 9600`，未变 |
| 其他用例职责 | `test_workflow_prompt_skeletonized` | 仍断言 `# Phase 1` + `Full runtime template`，原有意图保留 |
| Criterion / 契约 | 未触碰 | `workflows/develop.md`、`tools/contract-eval.py`、`tools/gate-*` 本轮零改动 |

**未删除任何既有约束**：被删的 3 行是同一条预算约束在空 context 下的旧测法，已由覆盖更全的新用例替代（原意保留并加强）。

---

## 6. 相关门禁结果

| 门禁 | 结果 | 说明 |
|---|---|---|
| 全量单测（repo 腿） | **1551 / FAILED(3)** | 3 个失败 = 设计目的（真实超限），非回归 |
| `test_other_workflows_prompt_budget_real_contexts` | **OK** | release / prepare / code-review 全输入均在限内 |
| `prompt-golden` | **6/6 一致** | 提示词未变 |
| `prompt-metrics` | **prefix_stable 16/16** | 未变 |
| `repo-lint` | 0 BLOCKER / 0 ERROR / **185（baseline 199, new 0）** | 修掉了一处被启发式误判为英文注释的续行 |
| `path-audit` | **0 broken** | 未变 |
| `check.py` | **FAIL 1 error / 2 warning** | error = 上述预算用例。**预期红灯**，R2 前不该转绿 |
| `language-gate`（本报告） | PASS | — |

---

## 7. 未解决风险

| # | 风险 | 状态 |
|---|---|---|
| 1 | **`check.py` 现为 FAIL 1 error**（真实预算越界被如实报出） | 预期内；**必须由 R2 解除**。R2 未授权前，仓库处于红灯态（pre-commit 会拦提交）。这是"诚实守卫"的代价，已如实登记。 |
| 2 | develop 三项输入仍超 51 字符 | 待 R2 等义压缩（≥120 字符） |
| 3 | `PROMPT_BUDGET` 是**单点上限**，不随 workflow 分级；develop 因 Phase Contract 最重而长期贴顶 | 观察项，非本轮范围（分级预算属治理变更） |
| 4 | 真实运行的其他变因（如超长 Change Request、多行输入）未纳入测量基线 | 观察项。当前口径取"实测最长真实 project id + 典型任务/Issue id"，未覆盖病态长输入 |
| 5 | MVP-0 保留风险（Template 加载部分验证 / gate 入口非强制 / 编码链路未验） | 与本轮无关，仍开放 |

---

## 8. 结论与请求

R1 完成：**测量口径已从"空 context 下限"改为"真实输入插值"，四场景 + 三 workflow 全覆盖，越界可准确报出（带场景名、长度、超出量）。**

- 实测确认：**develop 在 Project ID / +Task ID / 三项输入 三个场景超限（+3 / +18 / +51）**；release / prepare / code-review 均有余量。
- 提示词内容、预算上限、骨架化机制、Criterion、P79/P102/P103 契约**均未改动**；golden 6/6、prefix 16/16。
- `check.py` 现为 **FAIL 1 error**，即该真实越界 —— 这是 R1 的目的，不是回归。

**按要求在此停住，未进入 R2。** 请验收 R1；验收后再授权 R2（等义压缩 ≥120 字符 + 空/真实 context 双钉 + 全场景 < 9,600）。
