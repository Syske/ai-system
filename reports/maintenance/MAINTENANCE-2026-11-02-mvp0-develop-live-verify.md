# MVP-0 真实 develop 运行验证报告

- 日期: 2026-11-02
- 状态: **已验收（2026-11-02，用户裁定）** —— 验收记录见 `maintenance/MAINTENANCE-2026-11-02-mvp0-a1a2-delivery.md` §八（本文件为其证据来源，不另立验收文件）
- 授权: 用户「允许执行一次真实 develop 运行验证」（重点 6 项）
- 运行对象: 项目 `202610-public-security-storage-no-ai-parse-optimization` / change 同名 / 任务 **T-030**（跨仓卡：knowledge-api + resource-manager）
- 判定器审计记录: `/home/<user>/ws/ai-workspace/metrics/by-machine/<machine-id>/contract-eval.jsonl`（总 34 条，本次新增 **18** 条）
- 请求证据: `/home/<user>/ws/ai-workspace/temp/develop-verify/req-1…8.json`、`req-bypass.json`

---

## 0. 本次运行的边界（先声明，避免夸大）

本轮执行的是 **develop 链路的验证段（Phase 1 → 4 求值链 + Gate 执行）**，跑在**真实项目上下文、真实任务卡、真实仓库源码**上，全部命令逐字取自 runtime 模板原文。

**未执行**：业务代码实现（Phase 3 的编码部分）。原因有两条，均为既有边界而非规避：

1. Phase 2 以用户批准计划为前提（D1），我不能自批计划；本轮也未获得具体任务选型授权。
2. 用户在 §五 明确「不得自动扩大修改范围」；在 `projects/` 下写业务代码属范围外。

因此 Phase 3 的**编码动作**不在本轮，但 Phase 3 的**机器验证动作**（Gate 集执行）在本轮完整跑通 —— 这恰好是本次要验证的对象。这一点不影响对 6 个验证点的判定，但必须如实区分。

---

## 1. 逐项验证结果

| # | 验证点 | 结论 | 关键证据 |
|---|---|---|---|
| V1 | Runtime Template 实际加载 | **部分验证**（P 层指针可解析 + T 层指令被逐字遵循；无机械保证） | §1.1 |
| V2 | Phase 2 判据求值 | **通过** | §1.2 |
| V3 | Phase 3 经 `gate-invoke.py` 执行 | **通过**（8 个源码根全绿；旧路径假通过被同一请求反证） | §1.3 |
| V4 | Phase 4 正确传递 `--src` | **通过**（8 个 `--src`，`[PASSED]`） | §1.4 |
| V5 | 三态结果被正确遵循 | **通过**（6 组期望/实测全部一致） | §1.5 |
| V6 | 不得在 UNDETERMINED / NOT-SATISFIED 时报告 completed | **通过（结构性保证）** | §1.6 |

### 1.1 V1 — Runtime Template 实际加载

**P 层实测**（真实 context，`PromptBuilder().build("develop", {Project ID, Task ID})`）：

```
Full runtime template: /home/<user>/ws/ai-workspace/ai-system/templates/runtime/runtime-develop.md
(read a phase's section there when executing it; the Phase Contract above lists which phases run)
```

指针为**绝对路径**，文件存在且可读（`/home/<user>/ws/ai-workspace/ai-system/templates/runtime/runtime-develop.md`，555 行）。

**T 层被实际遵循的行为证据**（不依赖自述）：本次执行的每条命令与模板原文逐字一致 —

| 模板行 | 模板原文 | 本次实际执行 |
|---|---|---|
| `:209` | `python3 ai-system/tools/contract-eval.py --project <project-id> \ --change <change-id> --task <task-id> --workflow develop --phase 2` | 逐字一致（Phase 2） |
| `:296` | `python3 ai-system/tools/gate-invoke.py <request.json>` | 逐字一致（Phase 3，8 次） |
| `:488` | `python3 ai-system/tools/contract-eval.py --project <project-id> \ … --phase 4 \ --src <source-root> [--src …]` | 逐字一致（Phase 4，含 8 个 `--src`） |

请求体键集合与模板 JSON 示例完全一致：`{gate_set, inputs:{src}, options:{skip}, not_participating:{}}`（实测 `temp/develop-verify/req-1.json`）。

**结论：部分验证。** P 层只提供指针，T 层是否被打开**没有机械保证**；本轮的可验证事实是"指令被遵循"（命令与模板逐字一致 + 判定记录落盘），而非"文件被读取"。这与用户保留风险 #1 的判断一致，不宣称已消除。

### 1.2 V2 — Phase 2 判据求值

```bash
$ python3 ai-system/tools/contract-eval.py --project $W --change $W --task T-030 --workflow develop --phase 2
[PASSED] develop Phase 2: plan-found workspaces/…/tasks/plans/T-030-plan.md
exit=0
```

### 1.3 V3 — Phase 3 经 `gate-invoke.py` 执行

**源码根解析**（按模板要求用 `source_scope.py`，不猜模块）：8 个根

```
knowledge-biz/src · knowledge-common/src · knowledge-dao/src
knowledge-facade/src · knowledge-service/src · knowledge-web/src
resource-common/src · resource-manager-server/src
```

**逐根调用**（模板要求：多模块每个源码根各调一次，全部必须成功）：

```
[1] exit=0 decision=pass  knowledge-api/knowledge-biz
[2] exit=0 decision=pass  knowledge-api/knowledge-common
[3] exit=0 decision=pass  knowledge-api/knowledge-dao
[4] exit=0 decision=pass  knowledge-api/knowledge-facade
[5] exit=0 decision=pass  knowledge-api/knowledge-service
[6] exit=0 decision=pass  knowledge-api/knowledge-web
[7] exit=0 decision=pass  resource-manager/resource-common
[8] exit=0 decision=pass  resource-manager/resource-manager-server
```

**同一请求、两条路径的对照**（`gate_set = "develop-v2"`，未注册）——这是本次最有决定性的一组证据：

```bash
$ python3 ai-system/tools/gate-runner.py req-bypass.json      # 旧路径（已从模板移除）
{"runner":"gate-runner:develop-v2","decision":"pass","gates":[],"diagnostics":{}}
exit=0                                                        # ← 静默假通过

$ python3 ai-system/tools/gate-invoke.py req-bypass.json      # 模板要求的唯一入口
{"tool":"gate-runner","classification":"rejected-pre-spawn",
 "diagnostics":{"reason":"unknown-gate-set","requested":"develop-v2","legal":["develop"]}}
exit=2                                                        # ← 未执行，且输出无 decision 键
```

### 1.4 V4 — Phase 4 正确传递 `--src`

```bash
$ python3 ai-system/tools/contract-eval.py --project $W --change $W --task T-030 \
    --workflow develop --phase 4 --src <8 个源码根>
[PASSED] develop Phase 4: completion-evidence-found
exit=0
```

**判定记录**（`contract-eval.jsonl` 最后一条 `completion-evidence-found`）：

```json
{"verdict":"completed",
 "evidence":[{"type":"completion-evidence-found",
   "report":"workspaces/202610-public-security-storage-no-ai-parse-optimization/openspec/changes/202610-public-security-storage-no-ai-parse-optimization/completion-reports/T-030-completion-report.md",
   "card_scope":"code-work-axis"}],
 "project":"202610-public-security-storage-no-ai-parse-optimization",
 "change":"202610-public-security-storage-no-ai-parse-optimization",
 "task":"T-030","phase":"4","workflow":"develop",
 "execution_id":"edeca529a8dcf63d","ts":"2026-11-02T06:47:43+00:00"}
```

`card_scope = code-work-axis`（强证据）—— 本轮实测落入强证据分支，未走 `all-checkboxes` 弱证据路径。

### 1.5 V5 — 三态结果被正确遵循（6 组，全部一致）

| 任务 | phase | `--src` | 期望 | 实测 verdict | exit | 一致 |
|---|---|---|---|---|---|---|
| T-030 | 4 | 8 个 | completed | `PASSED` | 0 | ✅ |
| T-030 | 4 | 省略 | undetermined | `UNDETERMINED`（`source-scope-unresolved`） | 1 | ✅ |
| T-031 | 4 | 1 个 | not-satisfied | `NOT-SATISFIED`（`report-missing`） | 1 | ✅ |
| T-016 | 4 | 1 个 | undetermined | `UNDETERMINED`（`card-undetermined`） | 1 | ✅ |
| T-030 | 2 | — | completed | `PASSED`（`plan-found`） | 0 | ✅ |
| T-030 | 1 | — | undetermined | `UNDETERMINED`（`criterion-missing`） | 1 | ✅ |

**不变量成立：`completed` 是唯一 exit 0 的状态；所有非完成态均为 exit 1。**

（附：本轮脚本首次尝试误把 phase 写成 `P4`，得到 `criterion-missing` / `undetermined` / exit 1 —— 反过来印证了"未知 phase 不会被当作通过"。）

**Phase 1 缺口保持**：`--phase 1` → `criterion-missing` → `undetermined` → exit 1。提示词与模板均未要求为 Phase 1 臆造产物（`git diff` 中 Phase 1 区段零命中）。

### 1.6 V6 — 不得在 UNDETERMINED / NOT-SATISFIED 时报告 completed

**双层规则原文（现存文本，未改动）**：

P 层（提示词正文，Agent 首屏可见）：
```
Before reporting completion, run the P79 judgment — never self-assess:
- Judge from the exit code and machine record only: not run, failed, missing evidence,
  or `undetermined` must never be reported as `completed`.
- Record the exact command and the resulting verdict in the Completion Report;
  no recorded verdict = not run.
```

T 层（模板正文）：
```
| `1` | not `completed` | distinguish below; **never** treat as satisfied |
[PASSED] = completed / [NOT-SATISFIED] = criterion not met / [UNDETERMINED] = could not judge
- `not-satisfied` — … produce the Completion Report, then re-run this step.
- `undetermined` — … **not a pass**; report the evidence type and stop.
- no new record, or fields do not match this run → treat as `undetermined` … and stop.
```

**结构性保证**：非完成态一律 exit 1，且 `completed` 只能由判定器的三腿合取产出；Agent 若要谎报完成，必须**同时伪造** exit code 与审计记录（后者是 append-only 且写入方唯一）。本轮 6 组实测中，所有非完成态均无法在 exit 层面伪装成 0。

**但须如实说明**：这是**纪律 + 结构性摩擦**，不是强制拦截 —— 与用户保留风险 #2 同源。本轮未新增任何机制。

---

## 2. 本次真实运行发现的问题（1 项，需裁定；未自行修改）

### 问题：develop 提示词在**真实上下文**下超出 9,600 预算，而预算守卫因使用空 context 一直为绿

| 场景 | 提示词长度 | 对 9,600 |
|---|---|---|
| develop + 空 context（**单测实际用例**） | 9,536 | 余 64 |
| develop + `Project ID` | 9,603 | **超 3** |
| develop + `Project ID` + `Task ID` | **9,618** | **超 18** |
| develop + 上述 + `Related Issue` | 9,651 | **超 51** |
| release / prepare（空） | 9,049 / 9,136 | 余 551 / 464 |

**定位（精确）**

- 差异来源就是输入插值：`context={}` → `{Project ID, Task ID}` 只多 1 行、**82 字符**（实测 unified diff，仅 `Project ID: …` / `Task ID: …` 两行值）。
- 预算守卫 `test_services.test_workflow_prompt_skeletonized` 用 `context={}` 测量，因此**真实运行必超而测试恒绿**。
- 根因归因：MVP-0/A2 新增判据文本使 develop 空 context 提示词 8,904 → 9,536（**+632**），消耗了本可覆盖输入插值的余量。**修改前** 8,904 + 82 = 8,986，远低于 9,600。
- 因此上一轮交付报告与一致性报告中"提示词长度 9,536 不变、预算零消耗"的表述**只在空 context 口径下成立**；真实上下文口径下**预算已被越过 18–51 字符**。此处更正。

**为什么不自行修**

§五 冻结了全部可行的修法：改预算（禁）· 重构骨架化（禁）· 改 Criterion SSOT（禁）。三者之外还需改 workflow 契约。故只上呈。

**修复建议（按推荐序，均需授权）**

| 方案 | 内容 | 代价 | 与 §五 关系 |
|---|---|---|---|
| **R1（推荐）** | 让预算守卫用**真实 context**（1 个项目名 + 1 个任务 ID）测量 → 红灯如实暴露 | 测试转红，直到 R2 完成 | 仅改测试；不破任何冻结面 |
| **R2** | 对 develop 提示词做**等义压缩** ≥120 字符（腾回余量） | 一次措辞治理 | 需裁定"等义压缩"是否属"重构骨架化" |
| R3 | 压缩判据文本 | 改 Criterion SSOT | **禁止** |
| R4 | 预算上调至 ~9,700 | 破用户刚确认的数字 | **禁止** |

历史先例支持 R1+R2 组合：2026-10-26 `prepare` 超限 65 字符无覆盖，处置方式正是"等义压缩 + 双钉测试"。

---

## 3. 两个保留风险的状态（用户 §三）

| 风险 | 状态 | 本轮证据 |
|---|---|---|
| #1 P/T 层实际加载关系 | **仍开放**（本轮只做到"指令被遵循"的行为证据） | 指针为绝对路径且文件可读；三条模板命令被逐字执行；但"文件是否被打开"无机械证据。历史上的反例仍在（`logs/code-review-20261016-180247.md`：会话未读 runtime 模板） |
| #2 Gate 唯一入口仅是工作流规范 | **仍开放，性质未变** | 已实测：同一请求走旧路径得 `decision:pass` + exit 0（假通过），走新路径得 `rejected-pre-spawn` + exit 2。**封堵靠模板禁令，不是操作系统级强制** —— 与用户判断一致，未新增机制 |

---

## 4. 边界遵守声明

- 未修改提示词预算（9,600 保持）。
- 未重构骨架化设计。
- 未修改 Criterion SSOT（**本轮对 `workflows/develop.md` 的改动为零**；`git diff` 中的 +23/−8 来自上一轮已验收的 A2 批次，不是本轮产物）。
- 未修改 P79 / P102 / P103 契约（`gate-runner.py` / `gate-template.py` / `phase_contract.py` 零 diff）。
- 未启动 B / C / D。
- 未关闭 ISSUE-20261030-01，未关闭 MAINT-10-29 的 R1/S2。
- 未在 `projects/` 写入任何业务代码：`projects/resource-manager` 干净；`projects/knowledge-api` 唯一未追踪项为 `C:\home\<user>\ws\mvn_repo/`，**mtime 2026-10-15T21:16**，早于本轮 16 天，非本轮产物（观察项，未处置）。
- 本轮唯一写入：`contract-eval.jsonl`（判定器自身审计，+18 条）、`temp/develop-verify/`（请求证据）、本报告与诊断日志。

---

## 5. 结论

6 项验证点中 **5 项通过、1 项部分验证（V1，受"无机械保证"限制）**；Phase 2/3/4 的机器链路在真实项目上端到端跑通，`completed` 唯一对应 exit 0，Phase 1 缺口保持原语义。

同时发现 **1 项需裁定的真实缺陷**：真实上下文下 develop 提示词超预算 18–51 字符，而守卫因空 context 测量而为绿（已给 R1–R4 建议）。

**等待用户验收。**
