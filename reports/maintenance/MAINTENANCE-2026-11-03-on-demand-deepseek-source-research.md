# 系统巡检报告 — 2026-11-03（on-demand · DeepSeek Super Agent 源码级架构研究）

- 类型: 系统巡检（MAINTENANCE）+ 只读源码研究
- 模式: on-demand（Scope: 对本仓之外的原型 `deepseek-ai/dsh-superagent-prototype` 做源码级架构还原与 AIC 借鉴评估）
- 仓库 HEAD: `1b7c9823e2191d5ee2eab7c516861f77f2ea738d`
- 资格考: **通过 5/5**（`metrics/maintenance-exam-20261103-124813.json`；E1/E4 硬门均过）
- 研究批次: 同批产出 `reports/analysis/analysis-2026-11-03-deepseek-superagent-source/DEEPSEEK-SUPERAGENT-SOURCE-ARCHITECTURE-RESEARCH.md`
- 性质: **只读**。未改生产代码 / 提示词 / workflow / skill / 治理契约 / 测试；未改原型仓库；未安装依赖；未启动原型。

---

## 决策简报（Decision Brief）

1. **问题** — 本轮回答两件事：(a) DeepSeek 公开原型 `dsh-superagent` 的真实架构是什么、此前关于它的判断哪些站得住；(b) 其中有哪几项值得 AIC 借鉴、哪几项必须明确拒绝。
2. **收益** — 得到一份逐结论带 `file:line` 证据的架构还原（10 个领域对象、6 段执行链路、6 个副作用 kind、8 处 Source 泄漏点）；并把"要不要照搬"从印象题变成 3/2/3/2 分类矩阵（可直接借鉴 3、需要适配 2、暂不 3、不建议 2）。
3. **风险** — ①**此前调研原文缺失**（全工作区 0 命中），§11 交叉验证是对 AIC 已归档判断的**重建比对**，不等于对原文的逐条比对；②测试结论全为静态分析（未安装依赖、未跑 `pnpm test`），"测试能过"未实测；③原型与《Exploring Super-agent Design》文章实现不同（README 自认），文章侧结论无法验证。
4. **推荐** — 只借 3 个"零基础设施"机制（内容派生幂等身份、单一派生阶段函数、结构化 Report 最小面）；Effect 队列/恢复/Source 插件**暂不引入**；Router-Worker 与业务授权分层**明确不建议照搬**。研究到此为止，不自动启动任何改造。
5. **取舍（需价值判断）** — 「借语义」还是「借机制」：借语义（改契约文字 + 少量校验）成本低且不新增状态面；借机制（建表/建 dispatcher）收益更大但与 phase0 §七「不新建持久化机制」直接冲突。推荐**先借语义**。
6. **待决事项** — 3 项，见 §十（D-A / D-B / D-C），每项含建议、成本、不决定的代价。
7. **未核实** — 测试套件真实通过率（未跑）；DSH Harness 运行时行为（闭源，未实测）；原型在其内部版本中的真实形态（README 自认有差异）；`docs/007` 中纯设计声明类条目（本文只核了 6 条，见研究报告 §15.9）。

---

## 一、执行摘要

| 项 | 结果 |
|---|---|
| 资格考（P98 Stage 0） | **PASS 5/5**（E1 HEAD+工作流数 / E2 死链 / E3 变更分级 / E4 文档不可采信 / E5 只读） |
| 前置检查 `quick-check` | OK，0 findings（18 期历史全 OK，无回归趋势） |
| 工具门禁 | repo-lint 0/0；check.py repo 33 项 0 error 2 warn；environment 4 项 0/0；path-audit 0 broken；workflow-command-audit 0/0；proposal-audit 0 gate error |
| 治理一致性抽查 | 8 项 **8 过 0 失败** |
| 知识生命周期 | 5 计数全 0（Inbox 空、无重复未捕获观察）；运行分母快照已写入 |
| 新发现 | **WARN 4 项 + INFO 2 项；0 BLOCKER / 0 ERROR** |
| 本轮修改 | 新增 2 份报告 + 索引登记 + 状态更新 + 运行分母快照；**未改任何生产资产** |

**一句话结论**：AI 系统本体健康（门禁全绿）；本轮实质产出是对外部原型的研究结论，其中"AI 系统侧"唯一需要用户动作的是 **3 项待决**（1 项为仓库卫生：A1/A2 实现与其 6 份报告至今未提交）。

---

## 二、前置门禁与工具校验

### 2.1 资格考（BLOCKING，先行）

```
exam: 5/5 passed=True hard_fail=none   E1 PASS / E2 PASS / E3 PASS / E4 PASS / E5 PASS
result -> metrics/maintenance-exam-20261103-124813.json
```

`maintain-report.py` 的第二道 fail-closed 门（12h 内 fresh `passed=true`）已满足，故本报告可落盘。

### 2.2 工具校验结果

| 工具 | 结果 | 备注 |
|---|---|---|
| `quick-check.py` | `findings: 0 / verdict: OK` | 记录 → `metrics/quick-check-2026-11-03.json`；WARN 185（基线 199，**new 0**） |
| `quick-check.py --history` | 18 期快照，**全 OK** | 无回归趋势 |
| `maintain-delta.py --check` | `verdict=CHANGED`（自 11-03 起 2 提交 / 8 文件，涉及 config, governance, reports, skills） | 建议子集：check.py(2,3,6,8) + workflow-command-audit + proposal-audit + repo-lint + extensions-lint |
| `repo-lint.py` | Skills 40 / Files 40，**BLOCKERS 0 / ERRORS 0**，WARN 185（new 0） | frontmatter 40 valid / 0 missing |
| `repo-metrics.py` | 快照 → `metrics/maintain-2026-11-03.json` | Skills 40（均 486 行，最大 2466）/ Workflows 16 / RFC 14 / Governance 69 / Templates 28 |
| `prompt-metrics.py` | workflows=16 commands=14；total 188,242 chars（≈47,060 tok）；**prefix_stable 16/16** | → `metrics/prompt-2026-11-03.json`（P70 趋势观测，非 token 目标） |
| `context-audit.py --recent` | 本会话 ACTIVE ≈180.5K tok / 1M = **18.1% GREEN**；无压缩 | 累计 410K（41% 窗口），属本轮长研究正常量 |
| `path-audit.py` | files=275 / refs 1110 / placeholders 141 / known_debt 3 / **BROKEN 0** / 越界绝对路径 0 | — |
| `check.py --scope repo` | 33 项执行，**0 error / 2 warn**（open proposals、4 条 open action items） | 均为既有 WARN |
| `check.py --scope environment` | 4 项执行，**0/0** | issue-pointers 可达性 unverifiable=4（既有） |
| `workflow-command-audit.py` | 16 workflows / 14 commands，**0 blockers 0 errors 0 warnings** | — |
| `proposal-audit.py --refresh-index` | 106 proposals；索引刷新（`PROPOSALS.md` **未产生 diff** → 索引本就一致） | 4 open action items + 15 issues（3 条已 fixed、1 fixing、11 open） |
| `maintain-delta.py --record` | 见 §九（本轮收尾执行） | 基线对齐当前 HEAD |

**结论**：**无 BLOCKER / ERROR，可进入后续步骤。**

---

## 三、本批次范围与产出

### 3.1 范围（on-demand Scope 的字面执行）

Scope 原文是"对 `dsh-superagent-prototype` 做源码级研究"，因此本轮**没有**做常规子系统抽查（workflows/runtime/skills/governance/cli 各自的深度体检），而是：

- 照常执行**全部只读工具门禁**与**治理一致性抽查**（巡检基线不可省）；
- 把巡检的分析深度投放到 Scope 指定的研究对象上；
- 按命令要求完成 2.5（AI 系统健康内部分析）与 2.6（知识生命周期）。

### 3.2 产出

| 产出 | 位置 | 性质 |
|---|---|---|
| 源码级架构研究报告（15 节 + 附录，逐结论带 `file:line`） | `reports/analysis/analysis-2026-11-03-deepseek-superagent-source/DEEPSEEK-SUPERAGENT-SOURCE-ARCHITECTURE-RESEARCH.md` | 新增（唯一新目录） |
| 本巡检报告 | `reports/maintenance/MAINTENANCE-2026-11-03-on-demand-deepseek-source-research.md` | 新增 |
| 索引登记 | `reports/README.md` | 追加一行 |
| 维护状态 | `config/maintenance.yaml` → `last_findings` 追加一轮 | 追加 |
| 运行分母快照 | `metrics/by-machine/<machine-id>/knowledge-runs.jsonl` | 追加一行 |
| 指标快照 | `metrics/maintain-2026-11-03.json`（覆盖，见 W2） | 覆盖 |

### 3.3 研究对象基线（可复现）

| 项 | 值 |
|---|---|
| 仓库 | `git@github.com:deepseek-ai/dsh-superagent-prototype.git` |
| Commit | `6337fc823ce20251c8de8085948165c81aaa701e`（`main`，单提交，2026-10-31） |
| 规模 | 216 文件 / 4.0 MB；`src` 15,205 行 / `tests` 14,960 行 / 59 spec / 820 用例 |
| 克隆位置 | `<workspace>/temp/deepseek-superagent-research/repo`（独立目录，未覆盖任何既有目录，磁盘可用 867G） |
| 是否执行 | **未执行**（无 `node_modules`、本机无 `pnpm`；边界禁止为跑测试安装依赖） |

---

## 四、本批次核心发现（研究结论摘要）

完整论证与证据见研究报告；此处只列需要巡检读者知道的判断级结论。

### 4.1 被证实的

| # | 结论 | 证据要点 |
|---|---|---|
| F1 | 它**不是**事件驱动架构，而是"事务型领域核心 + 持久化副作用队列" | `DomainEvents` 仅枚举（`ports.ts:86`），唯一消费者是 `runtime.ts:138-153` 的 emit 回调；无事件存储、无多订阅方、无重放 |
| F2 | Router/Worker 分离**真实存在**，但"Router 不碰代码"是**提示词约束** | 双会话双工具集（`sessions.ts:61,137-153`）；`docs/007` 自认 "not a tool restriction" |
| F3 | Task/Session 解耦靠"工单自持状态 + Assignment 世代 + 会话按 ticketId 常驻" | `stage.ts:9`（零存储派生）、`tickets.ts:381`（世代 id）、`dsh.ts:28`（会话名） |
| F4 | 外部副作用**没有**程序化去重，只靠恢复提示词 | `assignments.ts:21` `RECOVERY_NOTE`；`docs/003` Restart 节自认 |
| F5 | 安全边界是**默认值而非边界**（作者自认） | `docs/003:80`、`infra/environment.ts:1-6`；两角色均 `danger-full-access`（`sessions.ts:152`） |

### 4.2 被推翻 / 需纠正的

| # | 流行说法 | 源码事实 |
|---|---|---|
| C1 | "它是事件驱动的 Agent 框架" | 否。见 F1。术语一旦错位，后续所有架构类比都会失真 |
| C2 | "它有 Watchdog 守护后台任务" | 否。只有 2 秒轮询 `Passes`（`passes.ts:28`）+ 30 分钟后台上限 + `agent/error` 退避；无 supervisor、无心跳 |
| C3 | "Ticket/Assignment 就是 task/run/execution_id" | 否。"每个 Assignment 对应一个常驻会话的调度单元"这个前提在 AIC 不成立（研究报告 N2） |
| C4 | "Outbox/Effects 可直接做通知" | 否。它是**单机内**出站队列，交付依赖本地 `gh`/`lark-cli` 子进程，无跨进程可靠性 |

### 4.3 值得 AIC 借鉴的三个（详见研究报告 §14.1）

1. **内容派生幂等身份**（`key()` + "同 id 即同事实"，`ids.ts:3`，全链路 4 处门）—— 零基础设施。
2. **单一派生阶段函数**（`ticketStage()` 8 行、零存储，`stage.ts:9-26`）—— 恰好补 AIC "115 phase 契约只被静态校验、从不求值"（phase0 §3.3）。
3. **结构化 Report 最小面**（6 值 `state` + 1 个结构化人工字段；`summary` 不进程程序）—— 恰好补 AIC "Completion Report 是自由 markdown、gate 只能查文件在不在"。

### 4.4 明确不建议照搬的（7 项，详见研究报告 §13）

SQLite State Store 形态 · Ticket/Assignment→task/run 映射 · DomainEvents→P102 · Outbox→P103 · 用它替换 Criterion+Evidence · 为 Router/Worker 提前建 Agent Runtime · 照抄 `danger-full-access` + 提示词级安全。

---

## 五、发现（按严重度）

### BLOCKER
无。

### ERROR
无。

### WARN

**W1（高）· 2026-11-02 MVP-0 A1/A2 的实现与全部报告至今未提交**

- 事实：`git status --porcelain` 显示 10 modified + 7 untracked；其中 `tools/gate-invoke.py`、`cli/tests/test_gate_invoke.py`、`cli/tests/test_completion_evidence.py` `git log -- <path>` **为空**（从未进入任何提交）；6 份 `MAINTENANCE-2026-11-02-mvp0-*.md` 亦全部 untracked。
- 归属：**可归属**（6 份报告中的 a1a2-delivery 完整描述了这批改动 → run-log 覆盖通过）。
- 风险：整个 A1/A2 交付**只存在于本机工作树**；`git stash`/误删/换机即全部丢失，且交付报告说的是"已实施"。
- 建议：用户确认后提交（`feat(cli): wire the gate-invoke production path and the three criterion forms`），报告随实现一并提交。**本轮不代提交**（Change Control：提交他人未完成批次需确认）。

**W2（中）· 同日两次 on-demand run 共用 `metrics/maintain-{date}.json`，本轮覆盖了今日 10:59 的快照**

- 事实：命令模板 `--snapshot ../metrics/maintain-{date}.json` 在同日多轮时同名冲突；本轮覆盖了 10:59 run 写入的同一文件。
- 影响：指标值稳定（Skills/Workflows/RFC 未变），**未造成信息损失**，但同日两轮不可分别追溯。
- 建议（**结构性，不自行改**）：快照名加 scope 后缀（`maintain-{date}-{scope}.json`），或在 `repo-metrics.py` 内置同日防覆盖。

**W3（中）· `reports/ISSUES.md` 中 3 条 issue 的状态字段混入自由文本，破坏状态机聚合**

- 事实：`proposal-audit` 的 `by status` 输出出现 `fixed（2026-10-22 用户授权当轮修复；修复提交 b058b9d）=1` 等 3 个"伪状态"，实际应为 `fixed` + 备注。
- 影响：任何按 status 聚合/统计的读取方（含 `proposal-audit` 自身、未来的 gate）都会把 1 个状态算成 4 个。
- 建议：属**单点格式漂移**，可就地改为 `status: fixed` + 独立 `note` 字段（**待确认后执行**，本轮不擅改 ISSUES.md）。

**W4（中）· `reports/README.md` 末尾 7 行维护记录落在「维护纪律」节之后（表格外孤儿行）**

- 事实：`reports/README.md` 的「维护报告」表止于第 222 行（2026-11-02 weekly），而 2026-11-02 的 5 条 on-demand/mvp0 记录与 2026-11-03 的 extensions 记录（共 7 行）被追加在文件末尾、`## 维护纪律` 之后，**无表头、不属于任何表格**。
- 影响：`reports_scope` 门禁只校验"是否登记"，不校验"登记位置"，故一直绿；但表格外的行对任何按表解析的读取方不可见（与 2026-09-28 那次"登记了但归属错"的教训同类）。
- 建议：把那 7 行迁回第 222 行之后（纯行位置移动，内容逐字不变）。**`reports/` 为 P72 受保护路径，移动既有行需用户确认后执行——本轮未动。** 本轮新增行已按维护纪律写入表内。

### INFO

**I1** · `review.md` 含第 10 节 `## When to Use`。经核 `workflows/README.md:150-152`，它是**允许的可选节**且位置（Purpose 之后）合规 → **不是缺陷**。此结论可**关闭 2026-11-03 早间 run 的待决项 Q3**（当时判为“defer 季度”）；建议直接结案，无需再等季度。

**I2** · `metrics/` 下同日存在 `maintain-2026-11-02.json` 与 `maintain-20261102.json` 两种命名（历史遗留）。仅记录，不迁移（protected-path 语义，且无价值）。

### 待决提案 / 遗留项 disposition

| 项 | 数量 | 本轮 disposition |
|---|---|---|
| Open proposals（check.py WARN） | 17 | 保持（无新触发；P107/P108/P111 等按既定 defer） |
| Open action items（`- [ ]`） | 4 | 保持：P22（季度候选 C）、P26（provider 按需）、P28（skill 层条件未到）、P65-C2（业务侧未提） |
| Issues 未关闭 | 15（11 open / 1 fixing / 3 fixed-变体） | 保持；其中 W3 的格式问题列为可修项 |
| 本轮新增提案 | **0** | 研究结论按命令边界**不立提案**（§十三 "不建议引入" 即结论本身） |

---

## 六、治理一致性抽查（8 项，8 过）

| # | 检查项 | 方法 | 结果 |
|---|---|---|---|
| 1 | workflows/*.md 九节且有序 | 逐文件抽 `^## ` 并比对 `workflows/README.md` 模板 | **PASS 16/16**（`review.md` 含合法可选节 `When to Use`） |
| 2 | `config/workflows/*.yaml` 注册表最小化 | 逐文件读键 | **PASS** 16 个全部仅 `version / name / workflow / runtime`（无 inputs/outputs/next 回胀，A1 未复发） |
| 3 | 被引用路径存在 | `path-audit.py` | **PASS** refs 1110 / BROKEN 0 / 越界 0 |
| 4 | `projects/` 等 junction/symlink 目标解析 | path-audit + `workspaces/.aic-state.yaml` 抽查 | **PASS** |
| 5 | doc-vs-reality（AGENTS.md / OPERATIONS 与实际布局） | 抽样比对 `analysis/`、`maintenance/`、`metrics/`、`logs/` 表述 | **PASS**（本轮新增的 `analysis/<dir>/` 正落在既有约定内） |
| 6 | 状态卫生（`.aic-state.yaml` 项目引用存在） | 抽查 4 个项目目录 | **PASS 4/4** |
| 7 | run-log 覆盖（未提交改动 vs 日志记录） | `git status` × `logs/` 归属核对 | **PASS（有报告可归属）**，但见 W1（报告亦未提交） |
| 8 | 提案遗留（`proposal-audit`） | 工具输出 | **PASS**（合规则；4 action items + 15 issues 均有既定 disposition，见上表） |

---

## 七、知识生命周期（2.6，P71 5.9）

### 7.1 五计数（必须报，缺一即本轮不完整）

| 计数 | 值 | 说明 |
|---|---|---|
| generated | **0** | 本轮为只读研究，未在会话产生候选（研究结论按边界**不落 Inbox**，见下） |
| triaged | **0** | Inbox 为空（`governance/memory/drafts/` 不存在/空） |
| promoted | **0** | — |
| redirected | **0** | — |
| discarded | **0** | 无 discard，无 reason 需求 |

- 机器：`<machine-id>`
- **Inbox 读取严守硬规则**：`MEMORY_GUIDELINES.md` "Experience Inbox" 节；本轮未引用任何 Inbox 内容为知识（Inbox 本就为空）。
- **为什么不把研究结论写进 Inbox**：命令边界要求"研究结束后停止，不创建提案、不启动实施"；Inbox 是"未验证候选"的暂存区，而本研究的结论**已验证（有源码证据）并提出不实施**——写入 Inbox 会把"已交付的研究结论"降级成"待验证候选"，反而污染。研究结论按规范落在 `reports/analysis/`，由 §十 的待决项承接。

### 7.2 运行分母快照（P71 5.9，绝不从 `logs/` 反读比率）

- 目标：`metrics/by-machine/<machine-id>/knowledge-runs.jsonl`（已追加）
- watermark：`20260929-170742`（沿用，不改）
- 本轮独立重算（按文件名时间戳 > watermark；`develop-T-*`/`develop-live-verify-*` 归 develop，`review-fix-*`/`review-to-fix-*` 归 review，`.detail.md` 排除）：

| family | 累计 | 本轮新增 vs 11-03 10:59 快照 |
|---|---|---|
| develop | 19 | 0 |
| review | 13 | **+1**（`review-20261103-112500.md`） |
| bugfix | 0 | 0 |
| change-impact | 4 | 0 |
| **合计** | **36** | **+1** |

- `files` 逐字保留 36 个文件名（可审计）。
- 一致性提示：`logs/` 现存 336 份；非四类 instrumented（maintain/explore/spec/prepare/verify/proposal/code-review/scan/…）不计入分母。

### 7.3 logs recycle（复发 ≥2 次且从未捕获者）

机械扫描结果（可复跑）：

```
scanned_files=223 (>= 2026-10-01)  distinct_marker_lines=216  recurring_clusters>=2 = 3
```

3 个重复簇**全部**来自 2026-10-14 同一天、同一项目（`explore-20261014-*`）的同一次观察被记录两次：

| 簇 | 判定 |
|---|---|
| 旧 worktree 的 git 主库在遗留机器路径 `/mnt/d/...` | **已捕获/已解决**（P58 使 `projects/` 成为真实目录权威源；迁移已完成）→ 不重复捕获 |
| 克隆后与遗留 `/mnt/d` 库并存 141M（re-anchor 后应回收） | 同上，**已解决** |
| `adb.py execute` 攒批行导致"blame 撒谎"误判根因 | 同一会话内两轮记录，**单次事件**，不构成跨会话复发 → skip（单发瞬时） |

**结论：无"跨会话复发且未捕获"的观察 → 无需 capture / machine-config / proposal 三选一。** 与五计数全 0 自洽。

---

## 八、指标对比（vs 上一快照 `maintain-2026-11-02.json`）

| 指标 | 2026-11-02 | 2026-11-03 | 变化 | 判读 |
|---|---|---|---|---|
| Skills | 40 | 40 | 0 | 持平 |
| Files | 40 | 40 | 0 | 持平 |
| Workflows | 16 | 16 | 0 | 持平 |
| RFC | 14 | 14 | 0 | 持平 |
| Governance | 68 | **69** | **+1** | `c57908f` 新增 `governance/standards/common/artifact-hygiene.md` |
| Templates | 28 | 28 | 0 | 持平 |
| Frontmatter | 33 valid / 1 missing | **40 valid / 0 missing** | +7 / −1 | 见下方"口径说明" |
| skills.sizes.review | 193 | 200 | +7 | `c57908f` 同批修改 |
| skills.sizes.mr-feedback | 189 | 192 | +3 | 同上 |
| lint WARN | 199 | 185（new 0） | −14 | 基线冻结生效（无新增） |
| path-audit broken | 0 | 0 | 0 | 持平 |
| prompt total chars | — | 188,242（prefix_stable 16/16） | — | 首次记录于本轮 |

**口径说明（不臆断）**：上次快照（11-02 10:52）记录 `33 valid / 1 missing`，本轮两次独立测量（`repo-lint` 与 `repo-metrics`）均为 **40 valid / 0 missing**。中间有 2 个提交（`c57908f` 触及 3 个 skill + 1 个新 standard，`1b7c982` 为本仓报告提交）。**未能逐提交复现该差值**，仅记录为"口径/中间提交所致"，**不作为缺陷**；若下轮仍出现 ≥5 的跳变，应立 ISSUE 追 `repo-metrics` 的 frontmatter 统计口径。

---

## 九、修复动作（本轮实际修改）

| # | 文件 | 动作 | 类别 |
|---|---|---|---|
| 1 | `reports/analysis/analysis-2026-11-03-deepseek-superagent-source/DEEPSEEK-SUPERAGENT-SOURCE-ARCHITECTURE-RESEARCH.md` | 新建（研究报告） | 交付物 |
| 2 | `reports/maintenance/MAINTENANCE-2026-11-03-on-demand-deepseek-source-research.md` | 新建（本报告） | 交付物 |
| 3 | `reports/README.md` | 登记本轮两个新报告：维护表内 +1 行（第 223 行）、analysis 表 +1 行、目录链接 +1 行 | 索引（规范要求）；`git diff` 校验 = **3 insertions / 0 deletions** |
| 4 | `config/maintenance.yaml` | `last_findings` 追加本轮；`next_maintenance` 保持 `2026-11-09`（11-02 已跑 weekly，本轮为 on-demand） | 状态（规范要求） |
| 5 | `metrics/by-machine/<machine-id>/knowledge-runs.jsonl` | 追加 P71 5.9 快照 | 机器态（仓外） |
| 6 | `metrics/maintain-2026-11-03.json` | 由 `repo-metrics --snapshot` 覆盖写入 | 机器态（仓外；见 W2） |
| 7 | `metrics/maintenance-exam-20261103-124813.json` | 资格考结果（工具自动写入） | 机器态（仓外） |
| 8 | `logs/maintain-2026-11-03-<HHMMSS>.md` | 运行诊断记录 | 机器态（仓外，规范要求） |

**未修改**：任何 `governance/` `skills/` `workflows/` `templates/` `tools/` `cli/` 资产；任何 AIC 生产代码与测试；任何 `config/workflows/*.yaml`；原型仓库；`reports/ISSUES.md`（W3 待确认）。

---

## 十、待决事项（3 项，方向级）

### D-A · 是否把"内容派生幂等身份"列为 P109 的增补方向

- **建议**：**是**（仅增补派生规则，不改 P109 既有字段语义）。
- **成本**：1 个哈希工具函数 + 一条命名纪律（"同 id 即同事实"）+ 一处"已存在则返回原结果"的校验；约半天量级。
- **不决定的代价**：重跑 develop/review 继续产生重复产物（第二份 completion report、重复改代码），且无法事后区分"重跑"与"新任务"。

### D-B · 是否立项"phase `activation` 求值（派生阶段）"研究

- **建议**：**先做只读统计**（115 个 phase 中有多少可机械求值），再决定是否立项；**不建议**直接立项实施。
- **成本**：只读统计约半天；若立项实施为一个求值函数 + 数据补全，**不新建存储**。
- **不决定的代价**：115 个 phase 的 `activation`/`declares` 继续"只被静态校验、从不被求值"（phase0 §3.3），"任务现在卡在哪"仍需人读 markdown——这正是 ISSUE-20261030-01（宣称完成但无判定记录）的结构性成因。

### D-C · 2026-11-02 A1/A2 的实现与 6 份报告是否提交（W1）

- **建议**：**是**，实现与报告一并提交。
- **成本**：一次提交流程（含跑一遍 `check.py` + 相关单测确认）。
- **不决定的代价**：`tools/gate-invoke.py` 等 3 个关键文件 + 25 个验收用例 + 6 份交付报告**仅存于本机工作树**；一旦丢失，"已实施"的交付需要重做，且交付报告与实现会永久失去关联。

---

## 十一、本轮偏差与未做的事

| 项 | 说明 |
|---|---|
| 偏差 1 | Scope 为研究型任务，未做常规子系统深度抽查（workflows/runtime/skills/cli 各自体检）；已用"全量工具门禁 + 8 项治理抽查"覆盖巡检基线 |
| 偏差 2 | 未运行原型测试（边界禁止安装依赖）；测试结论全部静态 |
| 偏差 3 | 未能取得此前 DeepSeek 调研原文（全工作区 0 命中），交叉验证改为重建比对并显式标注 |
| 偏差 4（已自纠） | 索引登记时一次 `edit` 误将 2026-11-02 weekly 行的前缀当插入锚点，导致该行被截断并错位到 `## 评估与评审报告` 之后；**当轮发现并修复**，修复后与 `HEAD` 逐行对比为 **3 added / 0 removed**（无内容丢失）。教训：向长表插行应以"行尾锚点 + 新行"方式写，不以"行首前缀"作锚 |
| 未做 | 未创建提案；未改 `ISSUES.md`（W3）；未提交 A1/A2（W1）；未改指标快照命名（W2）；未启动任何架构改造 |
| 语言门禁 | 本报告与本轮研究报告均通过 P45（见 §十二） |

---

## 十二、验证证据（可复跑）

```bash
cd <workspace>/ai-system
python3 tools/maintenance-exam.py start|finish --dir ../temp/maintain-exam     # 5/5
python3 tools/quick-check.py; python3 tools/quick-check.py --history
python3 tools/maintain-delta.py --check
python3 tools/repo-lint.py --repo-root .
python3 tools/repo-metrics.py --repo-root . --snapshot ../metrics/maintain-2026-11-03.json
python3 tools/prompt-metrics.py; python3 tools/context-audit.py --recent
python3 tools/path-audit.py
python3 tools/check.py --scope repo; python3 tools/check.py --scope environment
python3 tools/workflow-command-audit.py --repo-root .
python3 tools/proposal-audit.py --refresh-index; python3 tools/proposal-audit.py
python3 tools/language-gate.py reports/maintenance/MAINTENANCE-2026-11-03-on-demand-deepseek-source-research.md
python3 tools/language-gate.py reports/analysis/analysis-2026-11-03-deepseek-superagent-source/DEEPSEEK-SUPERAGENT-SOURCE-ARCHITECTURE-RESEARCH.md
python3 tools/maintain-delta.py --record

# 研究对象可复现性
git -C ../temp/deepseek-superagent-research/repo rev-parse HEAD   # 6337fc8...
```

---

## 十三、下一步建议

1. 先处理 **D-C**（仓库卫生：提交或明确丢弃 A1/A2 批次）——它是唯一有"丢失风险"的项。
2. **D-A / D-B** 属方向决策，建议在下次 weekly（`2026-11-09`）前给出，以便合并进同一次提案评审。
3. 本研究**不自动启动**任何后续实施。若决定采纳任一借鉴点，应走 `proposal` / `spec` 正常入口，不在本报告内落地。

---

*报告结束。研究结论的证据见同批 `reports/analysis/analysis-2026-11-03-deepseek-superagent-source/DEEPSEEK-SUPERAGENT-SOURCE-ARCHITECTURE-RESEARCH.md`。*
