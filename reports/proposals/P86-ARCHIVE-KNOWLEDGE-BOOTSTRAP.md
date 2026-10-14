# Change Proposal: P86 — 归档 `knowledge` 工作流；`bootstrap` 拆分归档（保留 setup.py）

| Field | Value |
|---|---|
| Status | **Proposed**（⚠ 实施阶段证伪，**需重做后再实施** —— 见 `DIAGNOSIS-P86-REFERENCE-SURFACE-UNDERCOUNT.md`） |
| Type | Structural（归档 2 工作流 + 13 处引用改写 + 测试处置 + 规范内联） |
| Author | AI Maintainer |
| Created | 2026-10-13 |
| Reference | 用户 2026-10-13 工作流议题②裁定（`bootstrap` 归档；`knowledge` 从未执行、要求评估价值）；本 run 实测证据（见 §1） |
| Process | OPERATIONS §12 Change Management |

---

## 1. Problem

### 1.1 两个工作流的执行入口均已死亡

| 工作流 | 自述触发方式 | 实测 |
|---|---|---|
| `bootstrap` | `workflows/bootstrap.md:31-33`：「Triggered by the AI（per ADR-0009）—— `bootstrap.status == none` → AI 触发；`in-progress` → 恢复」 | **① 无任何代码读取 `.aic-state.yaml → bootstrap.status`**（全仓 grep 仅命中自身文档与注释）→ AI 自动触发从未实现；**② 状态文件实测为 `bootstrap: {status: done, environment: local, last_run: 2026-08-13}`** → 触发条件永不成立；**③ 运行日志 0 份**（见下表） |
| `knowledge` | `workflows/knowledge.md`：「lifecycle managed by AI **inside the maintenance cycle**（OPERATIONS 1.7）；may be invoked directly on demand but is not a standalone user menu entry」 | `OPERATIONS.md:176-180` 明写维护周期执行的是「the **maintenance-cycle subset** of the `knowledge` workflow operations」。即**从未由该工作流执行**；**运行日志 0 份**（见下表） |

两者均在 `hidden_workflows` / `hidden_commands`，菜单不可见。

**机器取证：运行日志分布**（`logs/` 共 **141 份**）

| 前缀 | 份数 | | 前缀 | 份数 |
|---|---|---|---|---|
| `develop` | 22 | | `change-impact` | 8 |
| `maintain` | 16 | | `dev-setup` | 5 |
| `spec` | 11 | | `review` | 3 |
| `prepare` | 11 | | `verify` | 2 |
| **`bootstrap`** | **0** | | **`knowledge`** | **0** |

> 注：状态文件真实路径是**工作区根**的 `workspaces/.aic-state.yaml`（**不在** `ai-system/workspaces/`）。取证时易误判为文件不存在。

### 1.2 能力已被别处覆盖（归档不会造成能力损失）

| 操作 | 实际执行者 | 依据 |
|---|---|---|
| collect / review / archive | **`maintain` 工作流步骤 2.6** | `cli/commands/aic-maintain.md` 步骤 2.6；本 run 正在执行（五计数 0/0/0/0/0 + 运行分母快照） |
| update | **`memory-capture` skill** | `skills/memory-capture/SKILL.md` + `governance/memory/MEMORY_GUIDELINES.md` |
| search | 记忆库 + `CONTEXT_LOADING.md` 三档加载优先级 | — |
| 环境初始化 | **`tools/setup.py --env-init`** | `cli/commands/aic-env-init.md:22` |

**知识能力实际在跑，但由主链驱动**：`metrics/by-machine/LAPTOP-PAUJ4QB5/knowledge-runs.jsonl` 记录知识条目的产生与分流，最近一次非空快照 `by_type = {change-impact: 5}`、12 份来源文件经逐份核实**全部是 `develop` / `review` / `change-impact` 的运行诊断日志**（文件首行分别为 `# change-impact 运行诊断…`、`# develop 运行诊断…`）。即**知识条目来自主链工作流，无一来自 `knowledge` 工作流** —— 归档不损失该能力。

> ⚠ **命名陷阱（须处置，见 §5.5-4）**：`knowledge-runs.jsonl` 字面像「`knowledge` **工作流**的运行次数」，实为「**知识条目**产生数」（含 `generated`/`triaged`/`promoted`/`redirected`/`discarded` 五计数与 `by_type` 归因）。取证时极易误读为「knowledge 工作流跑过」。

### 1.3 但 `bootstrap` 的能力主体**必须保留**（实测纠正了「已被取代」的初判）

初判「bootstrap 已被自动初始化取代」**只对了一半**：

| 事实 | 出处 |
|---|---|
| `tools/setup.py` **存在且活跃**（17,868 字节，2026-09-24 修改） | — |
| 它是 **`aic env-init` 的后端** | `cli/commands/aic-env-init.md:22` |
| **首启环境文件由它生成** | `cli/services/environment.py:4,31` |
| **3 个测试直接调用它** | `cli/tests/test_home_env.py:195,237,270` |
| `environment.py:4` 声明其环境解析语义**镜像自 `runtime-bootstrap.md` Phase 2** | 同上 |

→ **触发机制已死，执行能力在用。** 归档须拆分：移出工作流与 runtime 模板，**保留 `tools/setup.py`**。

### 1.4 归档会产生的悬空引用（实测）

| 位置 | 问题 | 性质 |
|---|---|---|
| `cli/services/wizard/selection.py:36` | 用户可见文案「environment missing — **bootstrap will run tools/setup.py**」 | **对用户的错误承诺** |
| `cli/services/environment.py:4` | 注释「Mirrors `runtime-bootstrap.md` Phase 2」 | 指向将被移走的文件 |
| `cli/tests/test_prompt_builder.py:133` | `self.builder.build("bootstrap", {})` 并断言 `config/environments` 在提示词中 | **归档后测试必然失败** |

---

## 3.1 外部成熟实践（proposal-policy §1.2）

### 采纳

| 外部做法 | 出处 | 对本提案的意义 |
|---|---|---|
| **能力下线须分阶段**：announce deprecation → 标记 deprecated（仍可用）→ 移除；且「**to avoid breaking existing users**」是政策存在理由 | Kubernetes Deprecation Policy（`kubernetes.io/docs/reference/using-api/deprecation-policy`） | 本提案的归档说明与索引登记即「announce」阶段；`git mv` 到 `archived/` 而非 `rm` 即「保留可回溯」 |
| **下线清单须逐项列明 Deprecated / Removed 两列与替代路径** | GKE Feature & API deprecations（`docs.cloud.google.com/kubernetes-engine/docs/deprecations`，含「More information」「Does GKE detect and report usage?」两列） | `reports/ARCHIVED-KNOWLEDGE-BOOTSTRAP.md` 索引须含**替代路径**与**是否有使用检测**两列 —— 后者对 `knowledge`/`bootstrap` 均为「无机器检测」（§1.1），应如实标注 |
| **废弃期与移除期分离，且按稳定性等级区别对待** | 同上：GA 「may be marked deprecated, but **must not be removed within a major version**」；Alpha 「may be removed in any release without prior deprecation notice」 | 本仓无版本号分级，故统一走「`git mv` 到 `archived/` + 索引登记」，**不做物理删除**；若将来工作流引入稳定性分级，可据此细化 |
| **持久化数据不随能力移除而清除** | 同上：「API versions that have been persisted to storage may not be removed」 | `.aic-state.yaml → bootstrap.status` 字段**保留不清理**（§5.4） |

### 不采纳

| 不采纳 | 理由（结合本系统实际） |
|---|---|
| 引入正式的 deprecation 生命周期状态机 / 废弃期计时 | Kubernetes 的分级与时间线依赖**版本号**体系；本仓工作流无版本号、无发行节奏。引入即为一个无消费者的子系统 |
| 先挂 deprecated 警告运行一个周期再移除 | 本仓两个工作流**均已无执行记录、菜单不可见**（§1.1），不存在会被「废弃期」影响的使用者。走完整废弃期是空转 |
| 用 dead-code 工具（vulture 等）自动判定「零使用」 | 本次判据是**人工取证**（执行记录 + 菜单可见性 + 能力覆盖 + 引用面），已足够；且「零执行记录」本轮已被证伪为不可靠信号（`proposal` 零日志却有 80 份产出，见 §7 R4），自动化判定同样会错 |

### 映射

落在 **Workflows / Runtime 模板 / 配置 / 治理文档 / 索引** 层，**不改** Standards、不新增工作流。
复用既有 `archived/` 目录（仓内已有先例）与 `git mv`（保留历史）。
触发路径护栏按 `AI_OPERATING_RULES` §Protected Paths 三步条款执行（dry-run → 确认该清单 → 执行）。

---

## 2. Root-Cause

**根因一（触发与执行脱钩）**：`bootstrap` 的自动触发依赖 AI 读取状态文件，**没有任何代码实现该读取**；一旦 AI 侧不再主动读文档，触发即死。而它的执行主体 `setup.py` 被 `env-init` 复用，于是**能力活着、流程死了**。

**根因二（规范与执行分离）**：`knowledge` 的操作定义放在工作流里，执行却在 `maintain` 步骤 2.6。`OPERATIONS.md:180` 甚至明写两者是「同一操作的维护周期子集」—— 承认了重叠，却保留了两条路径。

**根因三（引用即依赖的错觉）**：`environment.py` 用注释声明「镜像 bootstrap Phase 2」，形成一条**语义依赖**，但无机器约束。归档时若只删文件不改注释，就会留下指向不存在文件的说明。

---

## 3. Options

| 选项 | 内容 | 评价 |
|---|---|---|
| **A（推荐）** | `knowledge` 整流程归档；`bootstrap` **拆分归档**（移工作流+runtime，保留 `setup.py`）+ 13 处引用改写 + 测试处置 + 规范内联 | 能力零损失；引用全部有归属；符合护栏三步 |
| B | 两者都整流程归档（含 `setup.py`） | **不可行** —— `setup.py` 是 `env-init` 后端 + 3 个测试的目标，会打断 `env-init` |
| C | 只归档 `knowledge`，`bootstrap` 保留 | `bootstrap` 的触发路径已死，保留等于保留一条永远不执行的流程 + 4 处悬空引用 |
| D | 都不归档，仅补文档标注 | 悬空引用与双路径问题原样保留 |

---

## 4. Recommendation

**采纳 A。**

1. **B 不可行**：`tools/setup.py` 是 `aic env-init` 的后端（`aic-env-init.md:22`）、首启配置生成器（`environment.py:4,31`）、3 个测试的目标（`test_home_env.py:195,237,270`）。随工作流归档会打断 `env-init` —— 这是用户不可见但会立刻暴露的功能回归。
2. **C 无意义**：`bootstrap` 的 AI 触发已死（无代码读状态、状态恒为 `done`），保留它只是保留一条永远不执行的流程与 4 处悬空引用。
3. **D 不解决问题**：§1.4 的三处悬空（其中一处是用户可见文案）不会因补文档而消失。
4. **A 的关键设计**是**拆分**：移走「流程」，留下「能力」。用户初判「已被自动初始化取代」经实测只对了一半 —— 取代的是**触发机制**，不是**执行能力**，本提案把这个区分固化为 `tools/setup.py` 的模块文档（用户 2026-10-13 裁定方案 A）。

---

## 5. Proposed Changes

### 5.1 移动（`git mv`，6 项，历史保留）

**沿用既有惯例**：`archived/` 已有 **106 个文件**，含 `archived/ARCHIVE.md`、`archived/config/workflows/{project,workspace}.yaml`、`archived/commands/aic-skill-{optimize,launch}.md` —— 归档不是新机制，是仓内既有形态。

```
workflows/knowledge.md                  →  archived/workflows/knowledge.md
workflows/bootstrap.md                 →  archived/workflows/bootstrap.md
templates/runtime/runtime-knowledge.md  →  archived/runtime/runtime-knowledge.md
templates/runtime/runtime-bootstrap.md  →  archived/runtime/runtime-bootstrap.md
config/workflows/knowledge.yaml         →  archived/config/workflows/knowledge.yaml
config/workflows/bootstrap.yaml        →  archived/config/workflows/bootstrap.yaml
```

### 5.2 引用改写（13 项）

| # | 文件 | 变更 |
|---|---|---|
| 1 | `config/workflow-registry.yaml` | 移除两条注册 |
| 2 | `config/menu.yaml` | `hidden_workflows` 移除两者 |
| 3 | `cli/services/wizard/selection.py:36` | 用户可见文案改指 `env-init`（消除对用户的错误承诺） |
| 4 | `cli/services/environment.py:4` | 注释改指 `tools/setup.py`（§4 方案 A：语义下沉） |
| 5 | `cli/tests/test_prompt_builder.py:133` | **见 §5.5 待裁定** |
| 6 | `skills/memory-capture/SKILL.md:19` | 「knowledge workflow `collect` trigger」→ `maintain` 步骤 2.6 |
| 7 | `skills/memory-capture/SKILL.md:85` | 「knowledge workflow `update` operation」→ `MEMORY_GUIDELINES.md` |
| 8 | `templates/runtime/runtime-analysis.md:195` | 「via the Knowledge workflow」→ `memory-capture` skill |
| 9 | `governance/REFLECTION_RULES.md:121` | 工作流清单移除 `bootstrap` |
| 10 | `governance/memory/ai-system/workflow-chain.md` | 索引清理（3 处） |
| 11 | `skills/README.md:19,20` | 索引清理 |
| 12 | `OPERATIONS.md:176,179,180,263` | 五个操作定义**内联进 §1.7**（`collect`/`review`/`archive` 已在；**补 `update`/`search`**）；去掉「作为工作流」暗示 |
| 13 | `tools/setup.py` | **保留文件**；按 §4 方案 A，将原 `runtime-bootstrap.md` Phase 2 的环境解析语义**下沉为其模块文档** |

### 5.3 新增

- `reports/proposals/P86-ARCHIVE-KNOWLEDGE-BOOTSTRAP.md`（本提案，实施后补 Implementation Record）
- `reports/ARCHIVED-KNOWLEDGE-BOOTSTRAP.md` —— 归档索引，含 GKE 式的**替代路径**与**是否有使用检测**两列（§3.1）

### 5.4 明确保留

- `tools/setup.py` —— env-init 后端 + 3 测试依赖
- `.aic-state.yaml → bootstrap.status` 字段（依据 K8s「持久化数据不随能力移除而清除」）
- `reports/` 全部历史报告 —— 不改写

### 5.5 待裁定

1. **`test_prompt_builder.py:133` 处置** —— 该用例测「环境缺失时提示词降级」，断言 `config/environments` 出现在 **bootstrap** 提示词中。
   - 删 → 丢覆盖（环境缺失降级路径将无测试）
   - 改指其他工作流 → 测的不再是同一件事
   - **AI 倾向**：改为**独立断言**（不依赖具体工作流）—— 但需确认 `prompt_builder` 是否提供该路径
2. **`OPERATIONS §1.7` 中 `search` 的定义来源** —— `update` 可从 `memory-capture` + `MEMORY_GUIDELINES` 反推；**`search` 无对应实现可引**。
   - **AI 倾向**：按「记忆库检索 = 文件检索 + `CONTEXT_LOADING.md` 三档加载优先级」撰写，并在文内**标注为重构**（非原文照搬）
3. `setup.py` 承接 Phase 2 语义后，是否需要在 `tools/README.md` 增加交叉引用（防再次悬空）
4. **`knowledge-runs.jsonl` 命名处置** —— 该文件实为「知识条目产生数」而非「knowledge 工作流运行数」，字面误导（取证时已实际踩坑，见 §1.2）。
   - 改名（如 `knowledge-entries.jsonl`）→ 需同步改 P71 引用方（`maintain` 步骤 2.6 / `tools/knowledge-metric.py` / 历史日志）
   - 保留文件名 + 文件内标注口径 → 零改动，但误导持续存在
   - **AI 倾向**：保留文件名并在文件内标注口径（改名会波及 P71 快照链，收益不抵成本）

---

## 6. Validation Plan

| # | 项 | 判据 |
|---|---|---|
| V1 | 归档完整性 | `grep -rln "workflows/knowledge\|workflows/bootstrap\|runtime-knowledge\|runtime-bootstrap"` 在活跃资产中零命中（`archived/`、`reports/` 历史豁免） |
| V2 | **用户文案无错误承诺** | wizard 在环境缺失时展示的文案指向真实可用的入口（`env-init`），且 `env-init` 实测可跑通 |
| V3 | 测试不回归 | 全量单测 OK；若 V5.5-1 采纳改指方案，用例仍覆盖环境缺失降级 |
| V4 | 门禁全绿 | `check.py` PASS（含 `workflow-command-audit` 工作流计数 16→14）/ `repo-lint` / `path-audit` / `language-gate` |
| V5 | 能力零损失 | `maintain` 步骤 2.6 实跑一次（P71 五计数 + 运行分母快照）→ 确认 collect/review/archive 路径不受影响；`aic env-init --env-init` 实跑 |
| V6 | `setup.py` 未受损 | `python3 tools/setup.py --env-init` 行为与归档前一致（3 个相关测试全绿） |
| V7 | Failure-Proof | 把 `environment.py` 注释改回指向 `runtime-bootstrap.md` → V1 必须失败 |

---

## 7. Risks

| # | 风险 | 缓解 |
|---|---|---|
| R1 | 归档误判「零使用」 | 本提案的判据是**四项同时成立**（零执行记录 + 菜单不可见 + 能力被别处覆盖 + 引用面已核清），非仅凭零记录 |
| R2 | **用户可见文案残留错误承诺** | V2 专项验证 —— 这是本次唯一的用户可见面，风险最高 |
| R3 | `setup.py` 受损波及 `env-init` | V6 + 3 个既有测试；文件明确列入 §5.4 保留 |
| R4 | **「零执行记录」作为判据本身不可靠** | 本轮已证伪：`proposal` 零日志却有 **80 份产出**（见 §1.2 与 P84 §0）。本提案**不以零记录作为充分判据**，四项判据并列。**本次补强**：`knowledge`/`bootstrap` 的「零记录」已由机器取证坐实（141 份日志中命中 0），不再依赖用户记忆 |
| R5 | `search` 操作定义凭重构撰写 → 与原意偏离 | §5.5-2 要求**在文内标注为重构**，并保留待裁定状态 |
| R6 | 归档后索引遗漏导致资产「消失」 | `archived/` + 归档索引（含替代路径与使用检测列）双登记；`git mv` 保留历史 |

---

## Review Log

| Reviewer | Decision | Date |
|---|---|---|
| User (AI Maintainer operator) | **Pending** | 2026-10-13 |

**裁定记录**

| 日期 | 裁定 | 说明 |
|---|---|---|
| 2026-10-13 | **`bootstrap` 归档** | 用户裁定「早期用过，后面已改为自动初始化」→ 立项后经实测细化为**拆分归档**（移工作流、保留 `setup.py`），§1.3 |
| 2026-10-13 | **`tools/setup.py` 文档归属取方案 A** | 用户裁定：环境解析语义**下沉为 `setup.py` 模块文档**，`environment.py` 注释改指它（§5.2-13） |
| 2026-10-13 | **`knowledge` 归档（待本提案批准）** | 用户确认「记忆中没执行过」→ 本提案给出能力覆盖证据（§1.2）与引用面（§1.4）支撑 |

**仍待裁定**：§5.5 的三项（测试用例处置 · `search` 定义来源 · `setup.py` 交叉引用）

**⚠ 2026-10-13 实施阶段证伪 —— 本提案需重做**

进入实施后全量复扫发现：**§1.4 与 §5.2 的核心前提不成立**，详见 `DIAGNOSIS-P86-REFERENCE-SURFACE-UNDERCOUNT.md`。

| 缺陷 | 事实 |
|---|---|
| §1.4「仅 3 处悬空」 | **错**。`grep "Provided by Bootstrap Runtime" templates/runtime/` → **8 个 runtime 声明由 Bootstrap Runtime 提供 Environment Context**（spec/dev-setup/develop/verify/release/bugfix/review/prepare），且**无机器校验** |
| §5.1 把 runtime 模板与 workflow 并列为普通 `git mv` | **定性错误** —— `runtime-bootstrap.md` 是在用依赖链的**上游**，归档是切断供给而非清理引用 |
| §5.5-2「`update`/`search` 无定义可引，需按实践重构」 | **证伪**。五操作权威定义在 `config/i18n/zh.yaml:38`，且被向导字段 `Knowledge Operation`（`cli/services/wizard/fields.py:593`）消费。按提案「重构」会**覆盖已有权威定义** |
| §5.2 引用面 13 项 | **低估 2.3 倍**（实为 8 文件约 30 行，4 个文件完全未列） |

**根因（方法层）**：用单词搜索估算引用面。该口径对「以工作流名为数据值的表」「机器可读 frontmatter 边」「正典内操作定义」三类引用结构性失效。

实施已按用户指令**完全回退**。**本提案在重做前不可实施。**