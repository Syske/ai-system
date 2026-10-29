# 系统巡检报告 — 2026-10-29（on-demand）

- 类型: 系统巡检（MAINTENANCE）
- 模式: on-demand（Scope = AIC「读取 → 校验 → 判定」能力现状与缺口诊断，只读）
- 日期: 2026-10-29

---

## 决策简报（Decision Brief）

**1. 问题** — 本次输出的用途：判定 AIC 是否已具备「基于可验证证据的读取 → 校验 → 判定」能力，并定位形成最小闭环的最关键缺口。

**2. 收益** — 若采纳建议：`develop` Phase 4 的 `pass_criterion` 从「声明但无消费者」变为真实执行的判定（同一冻结判定器，零改造）；`not-satisfied` / `undetermined` 在真实运行中变得可达且留痕（JSONL 审计）。

**3. 风险** — ①在 runtime 增加一处调用指令属 L1 变更，但会改变 develop 的执行时序（Phase 4 多一次子进程），需确认；②若把 `undetermined` 设为阻断，历史任务命名不合规会立即挡路（P79 已记录该假阴性）；③本次未修改任何代码，诊断结论依赖静态路径追踪 + 三处活体执行，未经一次真实 develop 端到端验证。

**4. 建议** — 最该补的是**调用编排（接线）**，不是证据采集或证据校验：两个判定器（`contract-eval.py`、`gate-runner.py`）已冻结、已测试、已活体验证，但生产调用方为 0；再补采集层会加重「判了却没人调」的既有结构问题。

**5. 取舍（需用户价值判断）** — ①只接 `contract-eval`（最小、覆盖 Phase 4 criterion）vs 同时接 `gate-runner`（覆盖 develop 门禁，需定义「谁跑门禁」）— 推荐先只接前者；②`undetermined` 是否阻断 — 推荐阻断（P79 D3 已裁定不可静默通过）。

**6. 待决事项** — ①**P1（`check.py` 红灯）— 已批准并完成**（结论：测试转绿，仅证扫描面收敛，**不证**判定链能力）；②**R1（runtime Phase 4 接线 contract-eval）— 暂缓**，保留为下一项候选（成本：1–2 行 + 观测契约；不做的成本：Phase 4 判据继续无消费者）；③**S2/S3/S4 — 暂缓**（S2 成本 1 处 runtime 改道；S3 成本 1 处 issue 状态补记；S4 成本 2 处文档口径）；④**本报告登记进 `reports/README.md` 索引 — 待决**（不做的成本：每轮 `check.py` 多 1 条 WARN，本报告在索引中不可见）。

**7. 未验证** — ①「真实 develop 运行中 Phase 4 判定会被执行」— 当前不存在该链路，只能断言缺失，无法测其行为；②「AI 声称完成但检查失败」的拦截 — 未验证，且当前无任何机制；③审计 JSONL「6 条全为 2026-09-30」是**单机**口径（per-machine 路径），**跨机使用情况未知**（不代表全组织没用过）；④「14 次 develop 运行」的分母来自**AI 手写的 log 文件名**，非独立仪器。

---

## 零、证据台账（二次核查后重写：每条结论 → 证据 → 未证明边界）

三类证据，逐条标注，不混用：**[M]** 本次实测（可重跑）· **[S]** 静态读码（行号可核对）· **[N]** 缺席验证（“本应存在的东西搜不到”）。

| # | 结论 | 证据 | 类型 | 不证明什么 |
|---|---|---|---|---|
| G-A | Phase 4 判据在运行环里**无人消费**（机器、AI 都看不到） | ① 用真实构建器生成 develop prompt：`Completion Report for`=0、`pass_criterion`=0、`contract-eval`=0、`gate-runner`=0（8141 字符）② `runtime-develop.md` / `runtime-base.md` / `prompt_builder.py` 三者 `pass_criterion` 计数均 0 ③ `_phase_contract_section` 只渲染 `# / Phase / Activation / Declares` 四列，无判据列 | **M**+**S**+**N** | 不证明「判据本身不合理」；也不证明其他 workflow 的判据同此 |
| G-B | `machine_calls` 生产调用方 = 0 且不落盘 | ① 全 workspace `launch/`、`extensions/`、`cli/commands/`、`config/` 内检索 `machine_calls` / `invoke_contract_eval` / `invoke_gate_runner` → 仅命中**本次自己写的** maintenance.yaml 与 lint 行数基线 ② `cli/main.py` imports 5 个 service，无之 ③ 模块 docstring 明写「不落盘」 | **S**+**N** | 不证明永不会有人接；不证明设计错 |
| G-C | 空洞 pass 在文档指定路径上仍可达 | ① 活体：未知 gate_set → `{"decision":"pass","gates":[]}` exit **0** ② `runtime-develop.md:280` 指定直调 ③ `gate-runner.py:193` 空列表回退 | **M**+**S** | 不证明有人真这样调用过（属可达性，非发生事实） |
| G-A 补充 | 判定器的**单机**使用痕迹止于 2026-09-30 | 审计文件 6 条 ts 全为 2026-09-30；其后 14 次 develop 运行的 log 中**无一提到** contract-eval（唯一命中的 3 个 log 是 task-item-id-analysis 与两次 maintain） | **M**+**N** | **跨机未知**；且分母来自 AI 手写 log |
| L-0 | `check.py` 红灯根因 = 测试扫描面错误，非实现缺陷 | ① 实现 `task_card.py:246-255` 有意保留原文（模块自身文档也写「缺失时显式写 `未记录`｜保留事实，不伪造」）② `task_card_baseline_scope.py` 模块文档已声明「全树零标记断言与模板互斥，第一张合规卡即引爆」 ③ 同类兄弟测试 `test_real_cards_have_no_branch_point_field` 用 `self._cards()` → 通过；失败那条**绕过**了它、自己 `rglob`。**已按 P1 修复并验收**（该文件 28/28、全量 1428/0/0、`check.py` PASS） | **S**+**M** | 不证明 workspaces 数据「该改」；也不能由「测试转绿」推出判定链能力已成 |
| L-0 度量 | 违规量 | 全树 188 张卡：首 20 张中 **1** 张违反 `status==missing`、**8** 张违反 `commit==""`；全 188 张：**4** / **15** | **M** | 不说明历史卡是否需要回填 |
| 场景 2 | 无 claim vs evidence 对账 | 全仓**唯一**触碰 completion-report 路径的代码是 `contract-eval.py:58/168`（拼路径 + 判存在），**无任何工具读取报告内容**；`check.py` 19 项全为仓库资产完整性 | **S**+**N** | 不等于“没人看过报告”（人看不算机制） |
| R1 通道 | 把一行指令写进 runtime 是**有效的投递通道** | 24 份 log 含模板要求的 `Runtime-file reads (R1)` 自报行；其中 `develop-20261015-152845.md:87` 明写“已读 runtime-develop.md 第 1–120 行…未执行 Phase 2–4，故未读其段落”；`develop-20261010-141648.md:37` 明写“未运行 gate-runner / 单测 —— 未进入 Phase 3” | **M** | **均为 AI 自报**，无机器校验；且证明 Phase 4 指令只在 Phase 4 真正到达时被读——并非无条件执行 |
| R1 价值定位 | 比现状严格更强的一点：审计记录是**机器写的** | 自报可造假且不可验；`contract-eval` 审计 JSONL 由求值器自身 `append_record` 写入（`contract-eval.py:220`），**缺失可被事后审计发现** | **S** | 仍不防「完全不跑」以外的情况（不跑只留“无记录”，需下游有人查） |
| 一致性 6 | 章节口径 8 vs 9 | `workflow-command-audit.py:36-46` `WORKFLOW_SECTIONS` 9 项含 `Phases`；`workflows/README.md` 编号清单只有 8 项（无 Phases）；`aic-maintain.md:72` 写 eight | **S** | 不判断哪边“对”——由契约来源定（P76 `## Phases` 为 ERROR 级，故 README 落后） |
| 一致性 7 | `--refresh-index` 覆盖手工描述 | `git diff reports/PROPOSALS.md` 4 行；生成器 `proposal-audit.py:306-341` 从提案文件标题重建行 | **M**+**S** | 不证明丢失信息不可恢复（提案文件为 SSOT） |


---

## 一、工具校验结果（自动生成，AI 核对补充说明）

| quick-check | verdict **OK**（findings 0） |
| lint | Skills: 40 \| Files: 40 \| BLOCKERS: 0 \| ERRORS: 0 \| WARNINGS: 199 (baseline 199, new 0) |
| path | OK: no broken path dependencies |
| extensions | Summary: 0 errors, 0 warnings |

补充校验（本次实际执行）：`workflow-command-audit` 0 blockers / 0 errors / 0 warnings（16 workflows + 14 commands）；`proposal-audit --refresh-index` 0 gate error（104 提案索引，16 开放 + 4 open action item）；`prompt-metrics` 16/16 prefix 稳定，总量 184,343 字符（~46,085 tok）；`context-audit --recent` 本会话 6.7% 窗口（GREEN）。

**`check.py` 结果（巡检当时）：FAIL（1 error / 3 warnings，1428 例中 1 例失败）** → **已修复并验收：PASS（3 warnings，1428 例全绿）**，见 §四-高-0 与 §五-S5。剩余 3 warning = 2 条既有（开放提案 / open action item）+ 1 条由本报告自身产生（未登记进 reports/README.md 索引，待决）。

判定器活体执行（唯一定量证据源，均为本次新跑）：

| 命令 | 结果 |
|---|---|
| `test_contract_eval.py` | Ran 39 tests — **OK** |
| `test_machine_calls.py` | Ran 21 tests — **OK** |
| `test_gate_runner*.py` | Ran 64 tests — **OK** |
| `contract-eval.py`（临时 workspace） | card 在/报告缺 → `[NOT-SATISFIED]` exit **1**；补报告 → `[PASSED]` exit **0**；卡不存在 → `[UNDETERMINED]` exit **1** |
| `gate-runner.py`，未注册 gate_set | `{"decision": "pass", "gates": [], "diagnostics": {}}` exit **0** ← 空洞 pass 仍活着 |

### 指标对比（自动生成，需 AI 核对变化原因）

| 指标 | 上期 | 本期 | 变化 |
|---|---|---|---|
| Skills | 40 | 40 | = |
| Workflows | 16 | 16 | = |
| RFC | 14 | 14 | = |
| Governance | 68 | 68 | = |
| Templates | 28 | 28 | = |

（上期快照 timestamp: 2026-10-26T10:26:43.560675；本期快照 `metrics/maintain-2026-10-29.json`。变化原因：本次为只读诊断，无资产增删，五项持平属预期。）

---

## 二、AIC「读取 → 校验 → 判定」诊断（本次 on-demand 主体）

### 2.1 能力链路图（按**实际调用路径**绘制，非按文件存在性）

```text
L1 读取 ─────────────────────────────────────────────────────────────
  workflow frontmatter pass_criterion   ← workflows/develop.md:34（Phase 4，单条判据）
        │
        ├─[[ 只有 contract-eval 读它 ]]
        ▼
  tools/contract-eval.py
    resolve_criterion()  :115  ← 逐字比对 KNOWN_CRITERION(:60)，不匹配=criterion-invalid
    evaluate()           :180  ← Task Card 存在 + Completion Report 存在（纯文件存在性）
        │
  config/main-chain-capabilities.yaml gates.develop（4 gate + cmd）
        │
        ▼
  tools/gate-runner.py
    run()                :180  ← registry.get("gates",{}).get(gate_set,[])
        │
L2 校验 ─────────────────────────────────────────────────────────────
  gate 工具（format-check / comment-lint / format-jdt-c2）--json 单行 Result
  gate-runner 校验 Result Contract（E1-E6），不解析 exit 猜语义
        │
        │  ~~~ 业务代码测试（mvn / pnpm）~~~
        └─→ AI 自己跑，把输出**粘贴**进 Completion Report / diagnostic log（无机器采集）
        │
L3 判定 ─────────────────────────────────────────────────────────────
  gate-runner  → decision(pass/blocked) + exit 0/1/2   ✅ 确定性
  contract-eval→ verdict 三态 + exit 0/1              ✅ 确定性
        │
        ▼
  AIC（AI）读 exit code 按 runtime-develop.md:288-300 表映射动作   ← 判定**动作**由 AI 执行
        │
L4 记录 / 追溯 ──────────────────────────────────────────────────────
  <ws>/metrics/by-machine/<m>/contract-eval.jsonl  ← 机器写，append-only，execution_id
  <ws>/logs/<wf>-<ts>.md                           ← **AI 手写** markdown，自由文本
        │
L5 编排（接线）──────────────────────────────────────────────────────
  ✗ cli/services/machine_calls.py（P102-P1，13.9K，21 测试全绿）— 生产调用方 **0**
  ✗ 无任何 workflow / runtime 模板 / CLI 命令调用 contract-eval
  ✗ cli/main.py 不 import machine_calls（imports 仅 5 个 service）
```

### 2.2 各环节事实来源与可信度

| 环节 | 实现（文件:位置） | 输入事实来自 | 确定性校验 | 能证明 | 不能证明 |
|---|---|---|---|---|---|
| 判据读取 | `tools/contract-eval.py:115` `resolve_criterion`（frontmatter 只由它读） | Workflow Contract frontmatter；**AI 侧不可见**（prompt 实测 0 次） | ✅ 逐字比对常量，失配=criterion-invalid，无 fallback | 「这条判据就是被实现的那一条」 | 判据本身是否足以代表 Phase 4；也不证明 AI 能自评 |
| 判据执行 | `contract-eval.py:180` `evaluate` | workspace 文件系统 | ✅ 纯存在性判断 | 「`<task>`-completion-report.md 这个文件存在」 | 报告内容真假、测试是否跑过、测试是否通过 |
| 门禁读取 | `config/main-chain-capabilities.yaml` `gates:` | Registry（AIC 自己读） | ⚠️ gate-runner 不校验 gate_set 存在性（:193 空列表→pass） | 已注册集合的内容 | 「未知集合」≠ 错误（当前判 pass） |
| 门禁执行 | `tools/gate-runner.py:180` `run()` | 子进程真实执行 + stdout 单行 JSON | ✅ E1-E6 防伪造，不解析 exit 猜语义 | 每个 gate 的机器事实（`facts`/`outcome`） | 门禁**是否被调用过** |
| 业务测试 | 无工具，`runtime-develop.md` 指令 AI 自行执行 | **AI 声明** + 粘贴文本 | ❌ 无确定性校验 | 无（文本可信度取决于 AI） | exit code 真假、是否为本次运行产出 |
| 审计记录 | `contract-eval.py:243` `finalize` + `:220` `append_record` | 求值器自己写 | ✅ 写失败→`record-unwritable`→降级 `undetermined`（P79 抓到过真实假通过） | 一次判定的完整证据链 | 跨进程并发归属（无 per-run token，已如实声明） |
| 运行记录 | `<ws>/logs/*.md` | **AI 手写自由文本** | ❌ 无 schema、无校验 | 存在某次运行的叙述 | 叙述真实性（模板仅纪律要求「只记实跑输出」`runtime-diagnostic-log.md:91`） |
| 采集层 | `cli/services/machine_calls.py` | 子进程 exit/raw stdout+stderr | ✅ fail-closed 7 类（rejected-pre-spawn / spawn-failed / unparseable-output / eval-evidence-missing / -corrupt / -mismatch / -ambiguous） | 若被调用，可证明「实际退出码 + 原始输出 + 审计归属」 | **它自己不落盘**（P102-P1 明确「不落盘」），且无调用方 |

### 2.3 能力清单

**已具备（有测试 + 本次活体验证）**

- 确定性判据解析与三态判定（`contract-eval`，39 例；活体三态复现）。
- 判定的持久化前置：记录写不进去 = `undetermined`，不得 `completed`（`finalize`，有真实缺陷回归测试）。
- 门禁机器的 Result Contract + 防伪造（`gate-runner`，64 例）。
- 采集层的 fail-closed 分类与审计归属三态（`machine_calls`，21 例）。
- 任务归属键：`execution_id = sha256(project|change|task|phase)[:16]` + 记录内 5 字段一致性比对。

**部分具备**

- 「检查未执行/异常」的识别：**能力有、接线无**。`machine_calls` 能区分 7 类异常，但生产路径不走它。
- 「证据缺失/格式错误/属其他任务」：同上，判定逻辑齐备且有负例测试，但无调用方 → 真实运行中不生效。
- 「任务归属」：`execution_id` 确定性复现（可核对），但**不含时间、无 per-run token**，同上下文两次执行在内容上不可区分。

**尚未具备**

- **调用编排**：`contract-eval` 与 `machine_calls` 在生产链路上零调用方（本报告 §2.4-B）。
- **AI 声明 vs 机器事实的对账**：任何位置都未比对「AI 说完成」与「测试/门禁实际通过」（场景 2 完全未验证）。
- 业务测试结果的机器采集：仍是 AI 粘贴文本（真实 develop 日志 `logs/develop-20261026-143156.md:18-27` 即为粘贴的 mvn 输出）。
- 门禁执行证据的存在性要求：无任何检查要求「本次运行跑过门禁并留下记录」。

### 2.4 三个最关键缺口（附证据）

**A（高）— Phase 4 判据是「声明但无消费者」的伪契约**

- `workflows/develop.md:34` 定义了唯一一条 `pass_criterion`。
- 全仓唯一读取它的是 `tools/contract-eval.py`（`KNOWN_CRITERION:60` / `resolve_criterion:115`）。
- 运行环三处**均无**该判据：实测构建出的 develop prompt 中 `Completion Report for` / `pass_criterion` / `contract-eval` **均为 0 次**；`runtime-develop.md` / `runtime-base.md` / `prompt_builder.py` 的 `pass_criterion` 计数均为 **0**；`_phase_contract_section` 只渲染 `# / Phase / Activation / Declares` 四列（`prompt_builder.py:244-258`）。
- 即：**判据既不被机器执行，也不进入 AI 的提示词**——它在运行环里彻底不可见。
- 实证（单机）：真实审计文件 `<ws>/metrics/by-machine/<id>/contract-eval.jsonl` 仅 **6 条**，全部 `2026-09-30`（即其自验那天）；watermark 后 14 次 develop 运行的 log 中**无一提到** contract-eval。
- 如实声明未证边界：审计文件是 **per-machine** 路径，**跨机使用情况未知**；分母（14）来自 AI 手写的 log 文件名，非独立仪器。
- 这正是 P79 自己在 R1 里点名的风险形态（「声明而无消费者」），现已复发。

**B（高）— 采集层的输出没有消费者、也没有持久化**

- `cli/services/machine_calls.py` 返回的 `_result()`（exit_code / stdout_raw / stderr_raw / classification / audit）是**内存 dict**，P102-P1 Spec 明确「不落盘」。
- 生产调用方为 0：全仓引用仅 `cli/tests/test_machine_calls.py`（21 处）；`cli/main.py` 的 imports 不含该模块。
- 结论：即便 AI 想用，也没有任何上游入口；即便被调用，结果也不留痕（留痕属 P102-P2，未实施）。

**C（高）— 门禁的「空洞 pass」在文档指定的调用路径上仍然可达**

- `runtime-develop.md:280` 指令 AI 直接执行 `python3 ai-system/tools/gate-runner.py <request.json>`（**绕过** `machine_calls` 的 gate_set 前置校验）。
- `gate-runner.py:193` `registry.get("gates", {}).get(gate_set, [])` → 未注册集合得空列表。
- 本次活体：`{"decision": "pass", "gates": [], "diagnostics": {}}`，exit **0**。
- 而 `reports/ISSUES.md:179` 记 ISSUE-20261022-03 状态为 **fixed（2026-10-23，`ce1fc0a`，按专属条件单独关闭、明确「不声称 P1 整体」）**——修复点落在**调用方**（`machine_calls._validate_gate_set`）。其 Acceptance 原文「空洞 pass 路径在调用方侧不可达」**字面成立**（该调用方确实拒绝未注册集合），但**生产路径不经过该调用方**，因此冻结工具本身的漏洞在实际 develop 运行中仍可达。这是「修复登记字面成立」与「用户可见安全属性未达成」之间的偏差，属既有 issue 的状态口径问题，不是新缺陷。

### 2.5 五个风险场景的验证结论（不虚构）

| # | 场景 | 结论 | 依据 / 缺口 |
|---|---|---|---|
| 1 | 实际检查通过 | **工具层已验证**；**端到端未验证** | `contract-eval` completed/exit 0 活体复现；`machine_calls` 正例有真实子进程逐字节一致测试（`test_byte_identity`）。但「一次真实 develop 运行中 Phase 4 判定被通过」不成立——链路不存在 |
| 2 | 检查失败但 AI 声称完成 | **未验证，且无机制** | 全仓无「claim vs evidence」对账代码（`grep -rniE "声称|claim.*evidence|对账" tools/ cli/` 仅命中无关的 baseline 对账与注释）；Completion Report 的验证章节是自由文本 |
| 3 | 检查未执行或执行异常 | **工具层已验证；生产路径不可检测** | `machine_calls` 七类 fail-closed 有负例测试；但生产链路既无「必须执行」要求，也无「执行过」证据；且缺口 C 的空洞 pass 走 exit 0，看起来与正常通过无区别 |
| 4 | 证据缺失 / 格式错误 / 属其他任务 | **工具层已验证；生产不生效** | `test_audit_missing/corrupt/mismatch/ambiguous_fail_closed` + `test_tool_incomplete_foreign_record_fail_closed` 全绿；`contract-eval` 侧 `criterion-invalid` / 严格 task 名匹配有测试（含「不合规文件名是已知假阴性」的显式断言）。因无调用方，保护不进入真实运行 |
| 5 | 结果记录失败 | **已验证** | `contract-eval.finalize:262-283` 写失败 → `undetermined` + `record-unwritable`，并有回归测试；P79 记录该处曾抓到真实假通过（`payload` 复制 verdict 导致仍 exit 0）。`machine_calls` 不落盘，故该场景对其不适用（如实记录） |

---

## 三、一致性抽查结论

| 抽查项 | 结论 | 依据 |
|---|---|---|
| workflows/*.md 章节结构与顺序 | ⚠️ **文档漂移（低）** | 实际 16 篇统一为 **9** 节（Purpose/Runtime/**Phases**/Preconditions/Inputs/Context/Outputs/Exit Criteria/Next）；`tools/workflow-command-audit.py:40` 也按 9 节强制且通过。但 `workflows/README.md:138-147` 的模板清单只列 **8** 节（缺 Phases），`cli/commands/aic-maintain.md:72` 同样写「eight sections」→ 两处口径落后于被强制的契约 |
| 术语与 workflows/README.md 一致 | ✅ | workflow-command-audit 0/0/0 |
| Runtime 引用存在 | ✅ | path-audit 0 broken；runtime_attribution C1 通过 |
| Preconditions / Next 链闭合 | ✅ | check_next_sections 通过（check.py 项） |
| config/workflows/*.yaml 保持最小 | ✅ **未复发 A1** | 16 个文件键集 = {version, name, workflow, runtime}，无 inputs/outputs/next 回涨 |
| 引用路径存在（standards/loaders/templates/prompts/cli/commands/、projects 链接目标） | ✅ | path-audit BROKEN 0 / ABSOLUTE OUTSIDE 0 |
| Doc-vs-reality（AGENTS.md / AI_DEVELOPMENT_CONTRACT 图、OPERATIONS 章节） | ✅（未发现新增） | 本次未做逐图比对，仅经 path-audit + repo-lint + workflow-command-audit 覆盖；如实标注为**部分覆盖** |
| State hygiene（workspaces/.aic-state.yaml 引用存在） | ✅ | 6 个项目引用全部存在 |
| Run-log 覆盖（未提交变更 vs logs 记录） | ⚠️ 1 项，已归因 | 唯一变更 `reports/PROPOSALS.md` 由本次 `proposal-audit --refresh-index` 产生（4 行），见 §四-低-2 |
| 提案遗留（`--refresh-index` 后） | 16 开放 + 4 open action item | 见 §九；本次按 on-demand 范围**不做批量处置**，仅记录（处置需逐项 D1 决策） |

---

## 四、巡检发现（按严重度）

**高**

0. **`check.py` FAIL（真实红灯，1 例）— 二次核查后根因已改为“扫描面”，不是“断言语义”** —
   `cli/tests/test_task_card_baseline.py:170 test_real_legacy_card_classifies_as_missing`：
   `AssertionError: '⛔ 未记录（开发期记录回填）' != '' : T-003.md`。
   **根因（S+M，三路证据）**：
   - 该类**已有**共用的扫描面 `_cards()`（→ `baseline_cards()`，P96 基线清单）；兄弟测试 `test_real_cards_have_no_branch_point_field` 用它 → **通过**。失败这条**绕过它**、自己 `rglob("cards/*.md")` 全树扫 188 张。
   - `cli/tests/task_card_baseline_scope.py` 的模块文档**已白纸黑字宣告**这种全树断言错误：“把历史快照写成全树不变量，于是任何合规新卡都会引爆它们…该矛盾自出生即存在”。
   - 度量（M）：首 20 张中 **1** 张违反 `status==missing`、**8** 张违反 `commit==""`；全 188 张中 **4** / **15**。
   故有两个独立错误：①扫描面错误（全树而非基线）②断言假设错误（假定样本全是 legacy 且 commit 必空）。
   **一条断言修不好**：实测“只放宽 commit 断言”仍 **RED**（见 §五-S5 的 P2 实验）。
   **本轮不修**（命令要求 BLOCKER/ERROR 只报不自行修）。
   **→ 后续（2026-10-29，用户单独批准 P1，已完成）**：卡源改为 `self._cards()`（一行，断言零改动）；验收：该文件 28/28、全量 1428/0/0、`check.py` PASS(3w)；变异体（缺失兜底填 HEAD）仍被 2 例捕获。实施细节与边界对账见 §五-S5。
   **附带观察（已降级表述）**：此测试读仓外 `workspaces/`（非 git）→ `check.py` 结论**不 hermetic**；但这是该测试的**已知设计取舍**（P96 就是为治它而设基线的），本轮把“遗留未收敛”当问题，而非“设计错”。

1. **平台判据无消费者**（§2.4-A）：`develop` Phase 4 `pass_criterion` 在运行环里**无人消费**——`contract-eval.py` 在 workflow/runtime/cli 生产路径零调用，且**构建出的 develop prompt 中该判据文本出现 0 次**（实测），故 AI 也不知道有这条判据；审计 JSONL 6 条全为 2026-09-30，其后 14 次 develop 运行的 log 无一提到 contract-eval（**单机口径，跨机未知**）。
2. **采集层零调用方且不落盘**（§2.4-B）：`machine_calls.py` 仅被测试引用；返回值为内存 dict；`cli/main.py` 不 import。
3. **ISSUE-20261022-03 标 fixed 但真实路径仍空洞 pass**（§2.4-C）：`gate-runner.py:193` 活体 exit 0；修复在未接线的调用方内。

**中**

4. **场景 2（失败却声称完成）无任何机制**：无 claim/evidence 对账，Completion Report 验证章节为自由文本，`check.py` 19 项全部是**仓库资产完整性**检查，不触碰任务执行证据（`checks/misc.py:424` 只跑 `cli/tests`）。
5. **`tools/checks/task_card.py`（403 行，三态判定器）未接入 `run_all`**：`checks/__init__.py` 无 `task_card` 导入，全仓仅测试引用 → 与缺口 A/B 同族的第三个「判了没人调」资产（建议登记，不在本轮修）。

**低**

6. **章节口径漂移**：`workflows/README.md:138-147`（8 节）与 `cli/commands/aic-maintain.md:72`（eight sections）落后于 `workflow-command-audit.py:40`（9 节）。单点文档漂移 → 按 Issue Capture 尺寸三分法属「就地修」，但两处均在 P72 保护路径内，本轮仅建议。
7. **`proposal-audit --refresh-index` 会重写索引描述**：本次改动 `reports/PROPOSALS.md` 4 行——3 行手工描述被提案文件标题覆盖（信息量减少），1 行状态由 `Proposed` 校正为 `Approved`（P110，正确）。索引是从提案文件派生的，SSOT 未丢，但**手工描述不稳定**，与本命令「每次巡检都跑 --refresh-index」的指令相冲突。
8. **`contract-eval` stdout 非机器协议**（P79 D5 有意为之）：消费方只能靠审计文件；这对「让 AI 读结果」的场景意味着 AI 必须读 JSONL 而非 stdout，现有 runtime 无此指令。

**信息**

9. `prompt-metrics` 16/16 prefix 稳定、总量 184,343 字符；`pre_commit_gate` 六门在 `core.hooksPath=.githooks` 下生效（`.githooks/pre-commit` → `tools/pre_commit_gate.py`），但**不含**任何测试/check.py 执行——与缺口 4 一致。
10. **提交时实测：`check.py` 的身份脱敏门禁扫不到「新建但未 `git add`」的文件**。首次提交被 `.githooks/pre-commit` 拦下（`D1 local-hostname`：本报告写作时把主机名写进了 P71 计数表与分母快照两处），而**同一条规则在 `check.py` 里是 PASS**。根因查实：`tools/checks/desensitize.py:154-182`，`files=None` 时以 `tracked = _tracked_rels()` **只扫已跟踪文件**，pre-commit 则显式传 staged 列表。影响面窄（新建文件在 commit 时仍会被拦），但含义必须写清：**`check.py` PASS 不等于「新建文件干净」**，本次「先跑 check.py → 再提交」的验收顺序存在这个盲区。处置 = 改内容（`<machine-id>`），**未**用 `--no-verify` 绕过。

---

## 五、最小修复建议（区分复用 / 补强 / 新增）

**复用现有能力（零新组件，推荐第一步）**

- R1. 在 `templates/runtime/runtime-develop.md` Phase 4 增加**一条**指令：Phase 4 结束前执行
  `python3 ai-system/tools/contract-eval.py --project … --change … --task … --workflow develop --phase 4`，
  以 exit code 判定（0 = criterion satisfied 才可声明 Phase 4 产物就绪；1 = 停止并按 evidence 类型处理）。
  六个参数全部显式传入（P79 Input Contract「never derived」）。

  > **为什么这个通道可信（有证据）而不只是“写了就该执行”**：24 份 log 含 `Runtime-file reads (R1)` 自报行，`develop-20261015-152845.md:87` 明写“已读 runtime-develop.md 第 1–120 行…未执行 Phase 2–4，故未读其段落”；故 **runtime 确实被 AI 按 Phase 读取**。
  > **但该通道的天生弱点也在此**：这些都是 **AI 自报**，无机器校验；且 Phase 4 指令只在“真的到了 Phase 4”时生效。因此 R1 的增量价值不是“让 AI 自律”，而是**把结果从自报换成机器写的审计记录**（缺失可事后发现）。若需**与 AI 是否配合无关**的强制，则必须靠仓外调用方（= N1 / P102-P2），不在本步。

  > **这是 D-EFFECT 主张，按 Observation Contract 五字段声明（不得只凭“应该会好”）**
  > Claim：接线后真实 develop 运行中 Phase 4 判定会产生机器证据；
  > Metric：`<ws>/metrics/by-machine/<m>/contract-eval.jsonl` **每次运行的新增记录数**（现成指标，无需新工具）；
  > Baseline：自 2026-09-30 起 **0 新增**（可复现：文件 6 条、ts 同一日）；
  > Window：**3 次真实 develop 运行**；
  > Decision rule：3/3 新增 ≥1 → 保留；否则回滚该行（单行可回滚）。
- R2. 在 `config/main-chain-capabilities.yaml` 的 gate 说明或 runtime 中注明「门禁只经 Runner 执行」的既有约束不变；**不改** `gate-runner` 本体。

**补强现有实现（小改，需确认）**

- S1. 让 `develop` 的 Phase 4 判定结果进入现有 diagnostic log 模板的「验证 (gate)」字段，格式固定为 `contract-eval: <verdict> exit=<n> evidence=<type>`——复用既有 log，不新增文件。
- S2. 把缺口 C 的止血做在**被指定的调用路径**上：`runtime-develop.md:280` 的指令改为经 `machine_calls.invoke_gate_runner`（或在文档中显式要求 AI 先自校验 gate_set 合法名单）——避免「修复在未接线的调用方」重演。
- S3. `reports/ISSUES.md` 的 ISSUE-20261022-03 补记「修复生效条件 = 调用方被接线；当前生产路径仍空洞 pass」并调整状态（不改代码）。
- S4. `strings`/文档口径：`workflows/README.md` 8 → 9 节、`cli/commands/aic-maintain.md:72` 同步（保护路径，需授权）。

**新增组件（本轮不建议）**

- N1（= P102-P2/P3）：`workspaces/<pid>/runs/<run_id>.jsonl` append-only 运行日志 + `machine_calls` 结果落盘。**这是场景 3/4 真正闭环的必要件，但属已批准提案的未实施阶段（P2-P5），需按其分步验收推进，不在本诊断内实施。**
- N2：claim vs evidence 对账器（解决场景 2）。当前**不建议新建**：先把 R1 接上，用 `not-satisfied`/`undetermined` 的机器结论覆盖「AI 声称完成」的主要逃逸口；仍不够时再议。

**S5. `check.py` 红灯修复（待确认）— 上一版的方案已实测**否决**，此处为修正版**

> **自我更正（重要）**：本报告第一版提的方案是“把 `assertEquals(r["commit"], "")` 放宽为‘不得是 40 位 SHA’”。二次核查时用同一份真实数据实测，**仍为 RED**（因为另一条 `status==missing` 断言同样被合法 `recorded` 卡违反）。原方案已作废。证据见下表。

| 方案 | 内容 | 实测结果 | 结论 |
|---|---|---|---|
| P0 | 现状未改 | **RED**（1 failure） | 复现红灯 |
| P2（**原报告方案**） | 仅放宽 commit 断言 | **RED**（1 failure，`status` 断言仍挂） | **已否决** |
| **P1（修正方案）** | 仅把卡源换成 `self._cards()`（P96 基线扫描面），**两条断言一字不改** | 该文件 **28/28 OK**；全量套件 **1428 tests / 0 failures / 0 errors** | **采用** |
| P3 | P1 + 放宽 commit | 28/28 OK | 冗余，不取（多改不如少改） |

**为何 P1 不会削弱门禁（Failure-Proof 实测）**：把 `task_card.py` 的 `empty` 中 `"commit": ""` 变异为 `"HEAD"`（即该测试声称要防的“缺失时兜底填 HEAD”），注入变异体后跑全文件：**28 例中 2 例失败** — `test_missing_does_not_auto_fill_head`（hermetic）与 `test_real_legacy_card_classifies_as_missing`（真实数据，P1 口径）**都捕获**。即：变绿不是靠放宽断言，扫描面收敛后仍能抓住原变异。

**改动面与验收（已于 2026-10-29 经用户批准并实施）**：`cli/tests/test_task_card_baseline.py` **一行**（`cards = list((REPO.parent/'workspaces').rglob('cards/*.md'))` → `cards = self._cards()`）；两条断言原样不动、不动实现/模板/workspaces 数据/其他扫描面。

**实施边界（用户 2026-10-29 批准时的硬约束，逐条对比实测）**

| 约束 | 实测 |
|---|---|
| 只改卡源为 `self._cards()` | ✅ 最终 diff = **+1 −1**，仅该行 |
| 两条断言不放宽、不删除 | ✅ `status==missing` 与 `commit==""` 均未动 |
| 不动生产代码/测试契约/其他扫描范围 | ✅ `git status` 无 `tools/` 变更 |
| 不夹带 R1/S2/S3/S4 | ✅ 未实施（仍排队） |
| 完成后重新验收 | ✅ 见下三项 |

**实施后新鲜验收（本 run 内重跑，非引用旧结果）**

| 命令 | 结果 |
|---|---|
| `python3 -m unittest cli.tests.test_task_card_baseline` | Ran 28 — **OK** |
| `python3 -m unittest discover -s cli/tests` | Ran **1428** — **OK**（0 failures / 0 errors） |
| `python3 tools/check.py` | exit 0 — **PASS: 3 warning(s)**（原为 FAIL 1 error） |

**一处必须披露的执行偏差（已自纠正）**：首轮实施时我**多改了两处**——在 docstring 里加了一段证据说明、并删掉了 `if not cards: self.skipTest(...)`（因 `_cards()` 已内含 skip，已变死代码）。**这两处不在我提供的 P1 实验范围内**（实验只替换卡源一行），会造成“证据与实际改动不一致”；已**全部回退**，最终 diff 回到实验原样的 +1 −1。

**新增观测（未修，待决）**：`check.py` 现 3 warning，其中 1 条由本报告产生（`maintenance/MAINTENANCE-2026-10-29.md: not registered in reports/README.md index`）；修补需改 `reports/README.md`（保护路径），不在 P1 授权范围内，未改。

---

## 六、建议的端到端验证任务（验收条件）

**任务 T-proposal（一次真实 develop，最小工作量）**：在 `ai-system` 自身或任一在册项目上跑一张已完成实现的最小 Task Card 的 Phase 4 收尾，走 R1 接线后的路径。

| # | 验收条件 | 判定证据（可机械核对） |
|---|---|---|
| A1 | 真实运行中判定**被执行** | 运行结束后 `contract-eval.jsonl` 新增 ≥1 条，`project/change/task/phase` 与本次运行一致，`ts` 落在本次运行时间窗内 |
| A2 | 正例（场景 1） | 报告存在 → `[PASSED]` exit 0，且后续 Phase/commit 继续 |
| A3 | 负例：失败却声称完成（场景 2） | 报告移走后仍尝试声明完成 → `[NOT-SATISFIED]` exit 1，运行停下并如实报告；不接受「口头通过」 |
| A4 | 负例：检查未执行（场景 3） | 未产生判定记录时，运行**不得**声明完成；需在 `runtime` 中定义「未执行」的显式措辞（R1 的一部分） |
| A5 | 负例：证据属其他任务（场景 4） | 用另一 task id 判定 → `not-satisfied`/`undetermined`，不得 completed |
| A6 | 负例：记录失败（场景 5） | 审计目录设为只读 → `[UNDETERMINED]` + `record-unwritable`，exit 1（不得 exit 0） |
| A7 | 零改造与回归 | `tools/contract-eval.py`、`tools/gate-runner.py` git diff 为空；39 + 21 + 64 例全绿；`check.py` PASS |

A4 是目前唯一**需要先写清判定语义**的条目（「未执行」既非 passed 也非 failed），建议与 R1 同批。

---

## 七、结论

**当前最应该补的是「调用编排」**，不是证据采集，也不是证据校验：

- 证据校验能力已存在且质量不低：三态判定 + 持久化前置 + fail-closed 七分类 + 判据 SSOT 防伪，均有负例测试，其中一处曾真实抓到假通过。
- 证据采集能力也存在（`machine_calls` 采集 exit code + 原始输出），只是**结果无消费者、不落盘**。
- 判定链路（确定性 verdict → exit code → 三态）是完整且可信的。
- 三条能力**分别存在但从未串联**：唯一缺的是「谁在真实运行中调用它」。R1 一条指令 + 一个测试即可让本报告的高危缺口 A 消失；缺口 B 需 P102-P2 才闭环；缺口 C 是「修复登记与实际路径偏差」，靠 S2 + S3 止血。

**因此本轮不建议新增任何组件**（不做 N2，N1 归 P102 既定分步实施）。建议只做 R1（+ A7 回归），并授权 S2/S3/S4 三处小改。

**另需独立处理的红灯**：`check.py` FAIL 1 例（§四-高-0）。二次核查已把它从“断言语义之争”重新归因为“**扫描面遗留未收敛**（同类兄弟测试已用 P96 基线，这条没用）”，修法降为**一行**，且经四组对照实验定选（P2 原方案实测仍红 → 已作废）。

---

## 八、P71 5.9 知识生命周期计数

| 项 | 值 |
|---|---|
| Inbox 生成（generated） | 0（`governance/memory/drafts/` 空） |
| 已分流（triaged） | 0 |
| 提升为记忆（promoted） | 0 |
| 改投他处（redirected） | 0 |
| 丢弃（discarded） | 0（无候选，故无丢弃理由） |
| `<machine>` | `<machine-id>`（本机真实值只留 per-run 诊断记录，不入仓） |

**logs recycle 扫描**：topic「冻结判定器无调用方 / 空洞 pass」在日志中出现 **2 次**（`code-review-20261015-102355.md`、`maintain-20261022-172114.md`）→ 已达复发阈值，且已被 `ISSUE-20261022-03` 捕获（不重复立提案）；本次新增的事实（修复在未接线调用方内）应**回写该 issue**（S3），不新建记录。

**运行分母快照**（不信 `logs/` 回读）：已追加 `metrics/by-machine/<machine-id>/knowledge-runs.jsonl`，watermark `20260929-170742`，develop 14 / review 11 / bugfix 0 / change-impact 4，`files` 29 条逐字留档（含 `develop-T-001-*` 归 develop 族、`review-fix-*`/`review-to-fix-*` 归 review 族的计数规则说明）。

---

## 九、quick-check 趋势（自动生成）

| 日期 | verdict | findings |
|---|---|---|
| 2026-09-24 | OK | 0 |
| 2026-09-28 | OK | 0 |
| 2026-09-29 | OK | 0 |
| 2026-09-30 | OK | 0 |
| 2026-10-10 | OK | 0 |
| 2026-10-12 | OK | 0 |
| 2026-10-13 | OK | 0 |
| 2026-10-14 | OK | 0 |
| 2026-10-15 | OK | 0 |
| 2026-10-16 | OK | 0 |
| 2026-10-18 | OK | 0 |
| 2026-10-19 | OK | 0 |
| 2026-10-22 | OK | 0 |
| 2026-10-25 | OK | 0 |
| 2026-10-26 | OK | 0 |
| 2026-10-29 | OK | 0 |

## 十、提案状态（自动生成）

- proposal-audit: 0 gate error / 0 warn / 16 开放提案 / 4 open action items
  - 开放: proposals/P107-RETRO-ABSORPTION.md
  - 开放: proposals/P108-WRITING-LEVERS-ABSORPTION.md
  - 开放: proposals/P67-STRUCTURAL-SMELL-CAPABILITY.md
  - 开放: proposals/P68-WORKQUEUE-HANDOVER.md
  - 开放: proposals/P73-CODE-REVIEW-HISTORY-REENTRY.md
  - 开放: proposals/P75-RUNTIME-TEMPLATE-SIZE-GOVERNANCE.md
  - 开放: proposals/P77-HINDSIGHT-EVALUATION.md
  - 开放: proposals/P83-RELEASE-REPORT-COVERAGE-GATE.md
  - 开放: proposals/P84-ARCHIVE-PROPOSE-LITE-FULL-TIER.md
  - 开放: proposals/P85-SPEC-TOOL-ABSTRACTION-LAYER.md
  - 开放: proposals/P86-ARCHIVE-KNOWLEDGE-BOOTSTRAP.md
  - 开放: proposals/P89-REGISTRY-GOVERNANCE-V1.md
  - 开放: proposals/P92-CODE-REVIEW-REQUIREMENT-BRANCH-DEFAULT.md
  - 开放: proposals/P93-SESSION-HANDOFF-GOVERNANCE.md
  - 开放: proposals/P94-KNOWLEDGE-CLASSIFICATION-IDENTIFIER-SCOPE.md
  - 开放: proposals/P95-TRIAGE-GOVERNANCE-LANES.md
  - proposals/P22-WSL-ENVIRONMENT-INTEGRATION.md:144 `contexts/project.yaml` 与 `workspace.yaml` 两处 repo 路径来源统一（`repo_path_for` 仍只读 project.yaml，实际数据在 workspace.yaml）→ 仍开（季度候选 C；P58 已使 workspace.yaml 成为容器映射权威源，剩余为 `repo_path_for` 收口）。
  - proposals/P26-MAIN-CHAIN-BRANCH-RULE.md:52 分支扩展 provider（extensions/ 提供者，按需；契约已预留）
  - proposals/P28-CHANGE-ID-GENERATION.md:46 D：AI 可选生成（skill 层落点）——触发条件未到（不引入 wizard LLM，Evolution Principle）
  - proposals/P65-C2-PROFILE-SEMANTICS.md:298 C2（按需）：若业务侧提出「门禁须与 IDE 行为同源」，按 CI/批处理形态引入 IDEA 引擎基线（`format.sh`/`format.bat`，需解析 stdout 取代退出码、并处理单实例互斥与冷启动成本）—— 见 §C2 二审

> 本次为 on-demand 诊断模式，16 个开放提案与 4 个 open item 的**逐项处置（approve / implement / reject / defer）不做批量裁定**；与本次范围最相关的 P102（P2-P5 未实施，正是缺口 B/N1）与 P75（体积治理）保持原状。P103 通知机制与任务完成判定保持分离，本报告未将二者混同。

---

## 十一、修复动作与遗留

**已实施的唯一代码改动（用户 2026-10-29 单独批准 P1）**

| 文件 | 改动 | 验收 |
|---|---|---|
| `cli/tests/test_task_card_baseline.py` | **+1 −1**：`test_real_legacy_card_classifies_as_missing` 的卡源 `rglob(全树)` → `self._cards()`（P96 零标记卡基线，与同类兄弟测试一致） | 该文件 28/28 OK；全量 1428 OK；`check.py` PASS(3w) |

- 未实施且仍排队（用户明确暂缓）：**R1**（runtime Phase 4 接线 contract-eval）、**S2**（runtime:280 改走 machine_calls）、**S3**（ISSUE-20261022-03 状态补记）、**S4**（README/aic-maintain 8→9 节）。
- 关于 R1 的口径（用户裁定，已采纳）：R1 只提供**可审计性**（机器记录是否产生、缺失可追查），**不提供强制执行**；3 次真实 develop 的 3/3 门槛只验证“记录是否按预期出现”，**不能**由该指标单独证明记录内容真实/完整/与实际执行一致——真正与 AI 配合无关的强制需仓外调用方或受控执行入口。
- 工作区状态（2026-10-29 收尾）：P1 修复已单独提交（`7d398ef`，仅 1 文件 +1/−1）；本报告 + `config/maintenance.yaml` + `reports/PROPOSALS.md` + `reports/README.md` 索引行作为**第二个提交**一并落库（**未推送**；提交 SHA 见 per-run 诊断记录）。
- **提交前对 `reports/PROPOSALS.md` 四行变化的逐行核对（按用户要求，先核实再提交）**：用脚本比对索引行 vs 提案文件自身：`title_match=True` × 4（P107/P108/P109/P110），`index_status == file_status` × 4（P107 Proposed / P108 Proposed / P109 Implemented / P110 **Approved**）——即四行全是 `proposal-audit --refresh-index` 从提案文件派生的结果（3 行标题缩短 + 1 行 P110 状态由旧索引的 Proposed 校正为文件实有的 Approved 并重排位次），**无其他提案被夹带修改**（diff 仅 4 行）。
- 副作用评估：索引描述变短不是信息丢失——提案文件是 SSOT，索引为派生视图。
- 运行态写入（仓外，属允许）：`metrics/maintain-2026-10-29.json`、`metrics/quick-check-2026-10-29.json`、`metrics/prompt-2026-10-29.json`、`metrics/maintenance-exam-20261029-202418.json`、`metrics/by-machine/<m>/knowledge-runs.jsonl`。
- `config/maintenance.yaml` 已更新：`last_run: 2026-10-29`、`mode: on-demand`；`next_maintenance` **保持不变**（2026-11-01，周节奏不因一次 on-demand 顺延）。
