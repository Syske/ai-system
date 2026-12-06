# Change Proposal: P115 — AIC 可信调用链收口（Trusted Invocation Spine）

| Field | Value |
|---|---|
| Status | **Implemented**（2026-12-06）— P1–P5 已全部实施；D5 前置完成并获 Owner 放行；V4/V5 真实验证通过。范围仅 `develop`，其他工作流扩面另立提案 |
| Type | Structural（新增最小能力目录 + 统一机器调用入口 + develop runtime 接线；不改 P79/P102 冻结契约，不新增状态系统） |
| Author | AI Maintainer |
| Created | 2026-12-06 |
| Reference | 用户 2026-12-06 授权「立正式提案，并准备实施」；此前 D1–D5 按推荐裁定；`MAINTENANCE-2026-11-13.md` §二/§三；`MAINTENANCE-2026-11-02-on-demand-aic-mvp-phase0.md` §二/§四；`MAINTENANCE-2026-11-02-mvp0-a1a2-delivery.md` §一/§三/§四；`MAINTENANCE-2026-11-20.md` §二 |
| Process | OPERATIONS §12 Change Management |

---

## 1. Problem

AIC v1 已经拥有机器判定能力，但这些能力仍分散在脚本、registry、runtime 提示词和报告中。Agent 仍需要“记住该调哪个脚本”，并可能通过文档化路径之外的旧入口得到成功结果。

已记录的真实问题包括：

| 问题 | 证据 |
|---|---|
| runtime 中存在 5 个不存在的 skill 裸名引用 | `MAINTENANCE-2026-11-13.md` §三 C1/C2 |
| `tools/` 没有机器可枚举的能力目录；Agent 想调用 `aic check`，实际入口是 `tools/check.py --scope=...` | 同上 C4 |
| Reviewer 曾把 `diagnostics.findings` 误读为 `facts.findings`，导致 findings 恒为空 | 同上 C7 |
| 未注册 `gate_set` 走旧 `gate-runner.py` 入口可得到 `decision=pass`、空 gates、exit 0 | 同上 C8；`MAINTENANCE-2026-11-02-mvp0-develop-live-verify.md` §1.3 |
| 完成报告、Task Card 与机器判定之间仍可能出现“存在 ≠ 完成”的滑移 | `MAINTENANCE-2026-11-02-on-demand-aic-mvp-phase0.md` §六 判断 1 |
| 当前工作树存在多处未提交改动，部分报告无 run-log 归属 | `MAINTENANCE-2026-11-20.md` §二 高 1 / 中 2 |

本提案不试图解决所有治理债，只处理其中最根本的一条：**规范入口不可统一发现，机器判定结果没有统一调用契约。**

---

## 2. Root-Cause

根因可收敛为三点：

1. **能力发现靠记忆和散文**
   - 工作流 registry、skill index、gate registry、tools README 各自独立；
   - runtime 中的裸名引用没有统一解析入口；
   - 文件存在、可读、可调用、会自动注入四种状态未区分。

2. **机器判定能力接线不完整**
   - `machine_calls.py` 与 `gate-invoke.py` 已在 develop 生产路径中落地；
   - 但其他机器能力和旧调用方式仍分散存在；
   - P79 冻结工具本身不能改，只能在调用层收口。

3. **完成判定依赖具体调用纪律**
   - 当前 develop Phase 4 已有三腿合取判据；
   - 但完成报告仍可能引用 Agent 转述，而非统一调用产生的机器结果；
   - 没有统一的“这个结果来自机器调用路径”的可识别信封。

因此，最小修复不是再写一套治理说明，而是提供一个**唯一、可校验、可检测的机器调用入口**。

---

## 3. Options

### 3.1 外部成熟实践

**采纳**：

| 外部做法 | 出处 | 采纳什么 / 为什么适合本系统 |
|---|---|---|
| 多 Agent 项目中的规范入口与发布前机器校验 | [Ethan Mollick: Fable 5.2 and Jagged AGI](https://www.oneusefulthing.org/p/fable-52-and-jagged-agi)、[emollick/ai-portals](https://github.com/emollick/ai-portals) | AI Portals 由主 Agent 统筹并行团队，并在发布前通过渲染截图、试玩进行检查。AIC 同样需要少量“唯一入口 + 发布前判定”，而不是更多自由调用的脚本 |
| 委派效率取决于人类基线时间、一次成功率与 AI 流程时间 | [Ethan Mollick: Management as AI superpower](https://www.oneusefulthing.org/p/management-as-ai-superpower) | 本提案只收口机器调用，不追求全面自动化；目标是提高一次成功率 P、降低核查时间 A |
| 结构化输出协议与来源可信度分层 | P102 §3.1 已审理的外部证据（Pi `--mode json`、Goose `--output-format json`、Polycode certainty_layer） | 复用“结构化结果 + 来源分区”思想；本提案采用统一结果信封，但暂不落盘事件，不触碰 P102 P2–P5 |
| 多人 AI 需要共享基础设施而非私人账号 | [Ethan Mollick: The Organizational AI Gap](https://www.oneusefulthing.org/p/the-organizational-ai-gap) | 把机器能力从“每个人记住脚本名”变成共享能力目录与规范入口 |

**不采纳**：

| 不采纳 | 理由 |
|---|---|
| 一次性建设 CRS 调查建议的完整能力/资源目录 | 覆盖 tools/skills/workflows/contracts/templates/governance 全部资源，消费者和元数据 SSOT 尚未裁定；本提案只覆盖机器可调用能力，先产生真实消费者 |
| 完整 headless / exec 执行模式 | P102 已因授权模型未定而拒绝；本提案不改变人工启动边界 |
| SQLite 会话库、事件总线、常驻 Runtime | 与 AIC 文件 + git 惯例冲突，且 P102 / ADR-0006 已拒绝；当前问题不需要新基础设施 |
| 改 `gate-runner.py` 或 `contract-eval.py` 契约本体 | P79 / Runner Contract V1 冻结；只能在调用层收口 |
| 一次接入全部 16 工作流 | 缺少统一结果契约的真实运行证据；先在 develop 完成双向验证 |
| 新增大量治理文档解释调用规则 | 会重演 AI Portals 的 rulebook 膨胀；规则应落在代码、测试与一页工具说明中 |

**映射**：

- 落层：`config/`（最小能力目录）、`tools/`（统一入口）、`templates/runtime/`（develop 调用接线）、`cli/tests/`（正反例）、`tools/README.md`（工具索引）。
- 复用：`machine_calls.py`、`gate-invoke.py`、`contract-eval.py`、gate registry、Phase Contract 表、prompt golden 与 `check.py`。
- 约束：不改 P79 冻结契约；不触碰 P102 P2–P5；不新增状态写面；不扩大到全部工作流；不改变人工启动模式。

### 3.2 候选方案

| 方案 | 内容 | 判定 |
|---|---|---|
| O0 维持现状 | 修个别死引用，继续由 runtime 直接调用各脚本 | 不解决规范入口、结果信封和旁路检测问题；不采纳 |
| O1 只做能力清单 | 增加机器可读 YAML，但不接调用路径 | 清单无人消费，容易成为第二份漂移文档；不采纳 |
| **O2 最小可信调用链（推荐）** | 最小能力目录 + 统一调用入口 + develop runtime 接线 + 正反例 | 范围小、复用现有机器判定器、可验证；**推荐** |
| O3 完整 CRS Runtime | 全资源目录、引用校验、加载状态、adapter 等 | 前置架构决策未定，成本与本问题不匹配；不采纳 |

---

## 4. Recommendation

推荐 **O2：最小可信调用链**。

理由：

1. 它直接解决已复现的失败：未知名称、裸名引用、字段误读、旧入口假通过；
2. 它不修改任何冻结契约，不需要新状态系统；
3. 它把已有的机器判定资产串成一条可审计路径；
4. 它给后续 P102 P2–P5、review/verify 扩面、能力目录建设提供真实消费者和证据。

本提案的成功标准不是“增加了一个工具”，而是：

> **在 develop 生产路径中，Agent 无法靠记忆或自述绕开机器判定入口。**

---

## 5. Proposed Changes

### 5.1 前置基线（实施前必须完成）

1. 记录当前 v1 HEAD 与 `git status --short`；
2. 对 11/20 报告中的未提交文件补齐 run-log 归属或移出受保护面；
3. 记录当前 `check.py`、prompt golden、`proposal-audit` 基线；
4. 若基线不干净，不得开始实施。

本提案本身不执行以上动作。

### 5.2 P1 — 最小能力目录

新增 `config/capability-registry.yaml`，首版只收录机器可调用能力：

| capability ID | 规范入口 | SSOT |
|---|---|---|
| `contract-eval` | `machine_calls.invoke_contract_eval` | P79 判据 / workflow frontmatter |
| `gate-set` | `machine_calls.invoke_gate_runner` | gate registry / Runner Contract V1 |

每条记录字段：

```yaml
- id: gate-set
  status: available
  entrypoint: tools/aic-invoke.py
  parameters: {}
  result_shape: machine-envelope-v1
  canonical_sources:
    - config/main-chain-capabilities.yaml
  deprecated_entries:
    - tools/gate-runner.py
  certainty: machine
```

约束：

- registry 只存指针与调用元数据，不复制判据内容；
- gate registry 仍是 gate set 的 SSOT；
- workflow frontmatter 仍是 criterion 的 SSOT；
- 未知 ID、deprecated entry、缺失必填参数一律拒绝。

### 5.3 P2 — 统一调用入口

新增 `tools/aic-invoke.py`，作为**唯一的机器调用信封产生者**。

建议接口：

```bash
python3 tools/aic-invoke.py --capability gate-set --request <request.json>
python3 tools/aic-invoke.py --capability contract-eval --project <p> --change <c> --task <t> --workflow develop --phase 4 --src <root>
```

执行规则：

1. 先按 capability registry 解析 ID 与参数；
2. 调用现有 `machine_calls.py`，不重新实现判定器；
3. 输出一行 JSON 信封；
4. 不解析“非机器协议”的 stdout；
5. 拒绝路径不产生 `passed` / `decision` / `completed` 等成功字段。

建议信封：

```json
{
  "capability": "contract-eval",
  "status": "completed | not-satisfied | undetermined | rejected | execution-failed",
  "classification": "eval-completed | eval-not-satisfied | eval-undetermined | rejected-pre-spawn | ...",
  "evidence_ref": "...",
  "exit_code": 0,
  "certainty": "machine",
  "diagnostics": {}
}
```

本阶段不落盘事件、不写 run 日志、不改任务状态。

### 5.4 P3 — develop runtime 接线

修改 `templates/runtime/runtime-develop.md`：

- 将直接调用 `gate-runner.py` / `contract-eval.py` 的命令改为 `aic-invoke.py`；
- 增加一行完成纪律：完成报告必须记录统一入口产生的机器结果，不得只写 Agent 转述；
- 保留原 Phase Contract 表，不重写判据语义；
- prompt golden 同 commit 更新。

明确边界：

- 旧 `gate-runner.py` 仍存在于代码中，P79 不动；
- 但它不再是文档化生产路径；
- runtime 中不得再出现直调旧入口的命令；
- 测试必须断言“文档化路径无旁路”。

### 5.5 P4 — 测试与反例

新增或扩展测试：

| 测试 | 目标 |
|---|---|
| `test_capability_registry.py` | 未知 ID、废弃入口、缺参数、重复 ID 全部拒绝 |
| `test_aic_invoke.py` | 合法 capability 正确路由；失败分类不含成功语义 |
| `test_develop_invocation.py` | runtime 不包含直调 `gate-runner.py` / `contract-eval.py` 命令 |
| `test_completion_envelope.py` | 无机器信封不得产生完成结论 |
| golden 回归 | 提示词差异必须等于获授权的命令替换与一行纪律 |
| prompt budget | develop 仍低于既有上限（当前钉住 9600 字符量级） |

永久反例：

1. 未知 capability ID；
2. deprecated entry；
3. 缺参数；
4. 产物存在但 Task Card 未勾选；
5. Agent 声称完成但无机器信封；
6. 旧入口对未知 gate set 产生空 pass（证明旁路仍存在但不在文档化路径上）。

### 5.6 P5 — 文档最小化

只更新：

- `tools/README.md`：新增 `aic-invoke.py` 与 capability registry 说明；
- 提案 Implementation Record：记录命令、退出码和测试结果；
- 必要的一页验证报告。

不新增治理文件，不改 README 总体架构长文。

---

## 6. Validation Plan

| 编号 | 验证项 | 标准 |
|---|---|---|
| V0 | 前置基线 | HEAD、工作树状态、check.py、golden、proposal-audit 基线均记录 |
| V1 | 能力目录 | 首个 registry 仅含 2 个 capability；未知 ID 负例通过 |
| V2 | 调用层 | `aic-invoke.py` 正例路由正确；失败例不含任何成功字段 |
| V3 | runtime 接线 | develop runtime 中零直调旧入口；golden 差异逐字等于授权内容 |
| V4 | 真实正例 | 一个真实 develop 任务具备报告、任务卡、Gate 结果 → `completed` |
| V5 | 真实例外 | 同一任务缺失产物或机器信封 → 不得 `completed` |
| V6 | 旁路证明 | 旧 `gate-runner.py` 对未知 gate set 仍可能空洞 pass；但 runtime 不再文档化该路径 |
| V7 | 门禁 | `check.py` PASS；repo-lint 0 BLOCKER/ERROR；path-audit 0 broken；proposal-audit 状态一致 |
| V8 | 体量 | develop prompt 不超预算；无新增治理长文 |

**实施完成 ≠ 效果验证**：V4/V5 必须基于真实 workspace 与真实任务产物，不能仅用 mock 替代。

---

## 7. Risks

| 风险 | 影响 | 缓解 |
|---|---|---|
| capability registry 变成第二份 SSOT | 与 gate registry、workflow frontmatter 漂移 | 只存指针与调用元数据；判据内容不复制 |
| 统一信封被 Agent 自行伪造 | “机器证据”退化成自述 | 信封由 AIC 代码路径产生；Agent 写入路径不能标记 `machine` |
| 旧入口仍可调用 | 用户或 Agent 可能绕过统一入口 | 不改冻结工具；从 runtime 移除文档化路径，并用测试检测残留 |
| prompt 膨胀 | 触发既有预算门禁 | 只加一行纪律 + 命令替换；golden 同 commit 更新 |
| 范围蔓延到全部工作流 | 验收成本爆炸 | 本提案只接 develop；扩面另立提案 |
| 当前工作树不干净 | 门禁红无法归因 | 实施前置基线为必须条件 |
| 只做能力清单无人消费 | 产生新漂移资产 | registry 与 `aic-invoke.py` 同批实施、同批验收 |

---

## 8. 明确不在范围

- P79 / Runner Contract V1 本体修改；
- P102 P2–P5 实施；
- `runs/<run_id>.jsonl`、事件写入、`aic resume`；
- Task Runtime、Task 状态表；
- SQLite、事件总线、调度器；
- 全量 16 工作流接入；
- 107 个开放提案清理；
- 184–185 条 warning 基线清零；
- AIC v2 的任何修改。

---

## 9. 开放决策（Project Owner 裁定）

| 编号 | 决策 | 推荐 | Owner 裁定（2026-12-06） |
|---|---|---|---|
| D-1 | 是否采纳 O2 作为本轮唯一优化 | 是 | **Accepted — 按推荐采纳 O2** |
| D-2 | 是否同意首版 registry 仅覆盖 `contract-eval` 与 `gate-set` | 是 | **Accepted — 按推荐覆盖两个 capability** |
| D-3 | 是否接受旧入口仍存在于代码中、但不再是文档化生产路径 | 接受，并以测试检测 runtime 残留 | **Accepted — 按推荐接受，并以测试检测残留** |
| D-4 | 统一信封是否仅输出到 stdout，不落盘 | 是；事件持久化留待 P102 P2–P5 | **Accepted — 按推荐仅 stdout，不落盘** |
| D-5 | 是否先将实施前基线清理列为独立前置 | 是；否则无法可靠验收 | **Accepted — 按推荐将基线清理列为独立前置**；执行清单见 `AIC-v1-D5实施前置清单-2026-12-06.md` |

> 裁定边界：以上五项为方向性决策。正式提案已于 2026-12-06 登记为 P115；实施启动仍以 D5 前置完成与 Project Owner 放行确认为准。

---

## Review Log

| Reviewer | Decision | Date |
|---|---|---|
| User (AI Maintainer operator) | **Approved-with-conditions** | 2026-12-06 |

> 裁定记录：Project Owner 于 2026-12-06 对 D-1 至 D-5 **全部按推荐接受**，并授权建立正式提案及实施准备。条件：①本裁定确认方向与方案边界；②提案正式登记为 P115；③实施启动仍须在 D5 前置完成后由 Project Owner 放行；④D-5 的基线清理为进入实施前的独立前置；⑤不得因提案 Approved 而视为编码授权。

---

## Implementation Record

### P1 — 最小能力目录（2026-12-06）

- **授权**：Project Owner 2026-12-06「确认，继续」；D5 前置完成并放行。
- **BASELINE_SHA**：`26f3a2162f210ea0bbbbf52e71a33eb2313869ad`
- **范围**：仅 P1；P2 统一调用入口、runtime 接线、事件落盘均未开始。

**交付**：

| 文件 | 内容 |
|---|---|
| `config/capability-registry.yaml` | 首版仅登记 `gate-set` 与 `contract-eval`；entrypoint 指向当前真实入口；`gate-runner.py` 标为 deprecated |
| `cli/services/capability_registry.py` | 加载与结构校验：版本、必填字段、ID 唯一性、状态/ certainty / result_shape、entrypoint 与 canonical source 存在性 |
| `cli/tests/test_capability_registry.py` | 10 例：真实 registry 加载、两个 capability 契约、未知 ID 不猜测、重复 ID / 非法状态 / 缺字段 / 缺入口 / 非列表 / 错版本拒绝 |

**验证**：

- `python3 -m unittest cli.tests.test_capability_registry -v`：10/10 OK；
- `python3 tools/check.py`：PASS，0 error / 3 warning；
- `path-audit`：0 broken；
- 首轮曾因 YAML 注释中的未来入口路径被 path-audit 判为断链；已改为不含路径的说明，复跑通过；
- 提交：`5733e4f feat(p115): 建立最小机器能力目录 P1`。

**边界**：

- registry 只存指针，不复制 gate set 或 criterion 的判据内容；
- P1 的 `result_shape` 为 `tool-native`；P2 引入统一入口后再切换为 `machine-envelope-v1`；
- 未修改 P79 / Runner Contract V1；
- 未新增状态系统、未落盘、未接线 runtime。

### P2 — 统一调用入口（2026-12-06）

- **授权**：Owner 继续执行；起点 HEAD `7327a59`（P1 记录提交）。
- **范围**：仅 P2；runtime 接线、事件落盘仍未开始。

**交付**：

| 文件 | 内容 |
|---|---|
| `tools/aic-invoke.py` | 按 registry 解析 ID；未知/不可用/缺参数在 spawn 前拒绝；调用 `machine_calls`；输出单行 `machine-envelope-v1` |
| `config/capability-registry.yaml` | `gate-set` / `contract-eval` 的 entrypoint 切到 `tools/aic-invoke.py`；`result_shape` 切为 `machine-envelope-v1`；`gate-invoke.py` 标为 deprecated |
| `cli/tests/test_aic_invoke.py` | 8 例：未知 capability / 缺 request / 缺参数 / Gate passed-blocked-error 映射 / contract-eval completed-undetermined 映射 |
| `cli/tests/test_capability_registry.py` | 更新 registry 规范入口与 result_shape 断言 |
| `tools/README.md` | 登记 `aic-invoke.py`，说明统一入口边界 |

**状态映射**：

- Gate：`passed→completed`、`blocked→not-satisfied`、`runner-error/spawn-failed/unparseable→execution-failed`、`rejected-pre-spawn→rejected`；
- Evaluator：`eval-completed→completed`、`eval-not-satisfied→not-satisfied`、`eval-undetermined/eval-evidence-missing→undetermined`、证据损坏/错配/歧义→`execution-failed`；
- `completed` 才 exit 0；`not-satisfied` / `undetermined` exit 1；`rejected` / `execution-failed` exit 2。

**验证**：

- `python3 -m unittest cli.tests.test_capability_registry cli.tests.test_aic_invoke -v`：18/18 OK；
- `python3 tools/check.py`：PASS，0 error / 3 warning；
- 未修改 P79 / Runner Contract V1；未落盘、未接线 runtime；
- 提交：`2a40e08 feat(p115): 新增统一机器调用入口 P2`。

### P3 — develop runtime 接线（2026-12-06）

- **授权**：Owner 继续 P3；起点 HEAD `d3d8c85`。
- **范围**：仅 `develop` runtime；其他工作流未接入；未修改 P79 契约。

**交付**：

| 文件 | 内容 |
|---|---|
| `templates/runtime/runtime-develop.md` | Phase 2/3/4 的机器判定命令切到 `tools/aic-invoke.py`；gate 消费改为 `envelope.result`；Phase 4 消费 `status` + audit record；禁止直调 `gate-runner` / 旧 `gate-invoke` |
| `cli/tests/golden/prompts/develop.txt` | 仅更新 Phase 4 要求行中的命令；`prompt-golden --check` 6/6 |
| `cli/tests/test_develop_gate_integration.py` | 钉住 gate-set 经 `aic-invoke` 恰一次调用；禁止旧 `gate-invoke` 命令行 |
| `cli/tests/test_develop_phase4_eval_wiring.py` | Phase 4 经 `aic-invoke --capability contract-eval` 恰一次；保留 audit record 为权威 |
| `cli/tests/test_develop_completion_delivery.py` | prompt 骨架中的完成要求改为统一入口命令 |

**验证**：

- `test_develop_gate_integration` + `test_develop_phase4_eval_wiring`：35/35 OK；
- `test_develop_completion_delivery`：14/14 OK；
- `prompt-golden --check`：6/6；
- `python3 tools/check.py`：PASS，0 error / 3 warning；
- 首轮全量测试发现旧断言仍期待 `tools/contract-eval.py` prompt 行，已按 P3 语义更新；无实现回退；
- 提交：`8d130ce feat(p115): develop runtime 接入统一调用入口 P3`。

### P4 — 强制反例与真实验证（2026-12-06）

- **授权**：Project Owner 2026-12-06「P4 先补一个强制反例，再跑一遍真实验证」；起点 HEAD `31f6a29`。
- **范围**：只加反面不变量与真实运行；未改判定器语义，未扩面到其他工作流。

**强制反例**（`cli/tests/test_completion_envelope.py`，4 例）：

| 用例 | 钉住的反面事实 |
|---|---|
| `test_missing_report_cannot_be_completed` | 任务卡全部勾选、完成报告缺失 → `not-satisfied` / exit 1 / evidence `report-missing`；信封内无 `passed` / `decision` / `completed` |
| `test_unjudgeable_is_not_completed` | 报告存在但缺 `--src` → `undetermined` / `source-scope-unresolved`；「判不了」不得顶替完成 |
| `test_develop_runtime_has_no_legacy_command` | develop runtime 无 `python3 … tools/{gate-runner,contract-eval}.py` 命令行：旁路即「没有信封的完成」 |
| `test_certainty_is_written_by_code_not_by_caller` | `certainty: machine` 只由入口代码写入；入口无任何参数可让调用方自述 |

反例走**真实子进程**调用 `tools/aic-invoke.py`（不 mock `machine_calls`），因此 envelope 映射与 `contract-eval` 三态语义被同时钉住：任一侧把失败「优化」成完成即变红。

**真实验证**（V4 / V5，真实 workspace `workspaces/202612-agent-mcp-optimize`，未使用 mock 产物）：

| 任务 | status | exit | 决定性 evidence |
|---|---|---|---|
| T-006（enterprise-manage-api） | `completed` | 0 | `completion-evidence-found`，`card_scope=code-work-axis` |
| T-008（agentic-mcp-api） | `completed` | 0 | `completion-evidence-found`，`card_scope=code-work-axis` |
| T-009（未完成） | `not-satisfied` | 1 | `card-incomplete`，Code Work 轴 `pending=1` / `done=5` |

三条均带 `certainty=machine`、`evidence_ref=<contract-eval.jsonl>`，结论来自审计记录而非 Agent 转述。

**旁路证明**（V6）：

- 直调 `tools/gate-runner.py` 且 `gate_set=definitely-not-registered` → `{"decision":"pass","gates":[]}`，exit 0 —— 冻结工具的空洞 pass 仍在（P79 面，本提案不修）；
- 同一请求经 `aic-invoke.py --capability gate-set` → `rejected` / `rejected-pre-spawn` / `reason=unknown-gate-set` / `evidence_ref=null`，exit 2 —— 文档化路径不再产生该空洞 pass。

**验证**：

- `python3 -m unittest cli.tests.test_completion_envelope -v`：4/4 OK；
- `python3 tools/check.py`：PASS，0 error / 3 warning；
- `prompt-golden --check`：6/6（P4 未改提示词）；
- 提交：`87c3867 test(p115): 补完成结论的强制反例并记录真实验证 P4`。

### P5 — 文档最小化（2026-12-06）

- **授权**：Project Owner 2026-12-06「把 P5 文档最小化做完」；起点 HEAD `07eca34`。
- **范围**：只改 `tools/README.md` 与本节；不新增治理文件，不改 README 架构长文。

**交付**：

| 位置 | 内容 |
|---|---|
| `tools/README.md` → 「统一机器调用（P115）」 | 两条调用命令、信封字段、exit 语义、registry「只存指针」的边界、旧入口不再是文档化路径 |
| `tools/README.md` → `aic-invoke.py` 行 | 补测试指针（含 P4 强制反例模块） |
| 本节 | 命令、退出码、测试与真实验证结论 |

**未新增独立验证报告**：P4 的 V4/V5/V6 实证已按任务 / status / exit / 决定性 evidence 记在 P4 节；另写一份一页报告与之重复，且会触发 `reports/` 索引登记（proposal-policy §6），与「不新增治理文件」的边界冲突。验证结论以本节 + P4 节为准。

**文档化的唯一机器路径**：

```text
python3 tools/aic-invoke.py --capability gate-set --request <request.json>
python3 tools/aic-invoke.py --capability contract-eval --project <p> --change <c> \
    --task <t> --workflow develop --phase 4 --workspace <ws> --src <root>
```

| exit | 含义 |
|---|---|
| `0` | `completed` |
| `1` | `not-satisfied` / `undetermined` |
| `2` | `rejected` / `execution-failed` |

**验证**：

- `python3 tools/check.py`：PASS，0 error / 3 warning；
- `prompt-golden --check`：6/6（P5 未改提示词）；
- `path-audit`：0 broken（新增文档块无断链）；
- `test_completion_envelope` / `test_aic_invoke` / `test_capability_registry`：4 + 8 + 10 全通过；
- 提交：`242f7f7 docs(p115): 统一机器调用入口与能力目录说明 P5`。
