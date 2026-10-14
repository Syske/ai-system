# Change Proposal: P87 — Environment Context 供给归属校正（替代 P86 的归档议题）

| Field | Value |
|---|---|
| Status | **Implemented**（2026-10-14：步骤 1–7 由 zcode 会话实施；步骤 8–9 验证与收尾由 maintain 会话完成——V1–V8 全绿，实施批 `0022b9e`） |
| Type | Structural（文档归属校正 + 死代码清理 + 新增架构门禁） |
| Author | AI Maintainer |
| Created | 2026-10-13 |
| Reference | 用户 2026-10-13 裁定「P86 重新梳理」；`DIAGNOSIS-P86-REFERENCE-SURFACE-UNDERCOUNT.md` |
| Supersedes | **P86**（P86 状态已标「需重做」，本提案取代其议题） |
| Process | OPERATIONS §12 Change Management |

---

## 1. Problem

### 1.1 8 个 runtime 声明了错误的供给归属

```
$ grep -rn "Provided by Bootstrap Runtime" templates/runtime/ | wc -l
8
```

| runtime | 声明内容 |
|---|---|
| `runtime-spec.md:51` · `runtime-develop.md:47` · `runtime-verify.md:50` · `runtime-release.md:51` · `runtime-bugfix.md:55` · `runtime-review.md:51` · `runtime-prepare.md:51` | Environment Context (`repository_root`, `workspaces_root`) |
| `runtime-dev-setup.md:51,64` | Environment Context (`workspace_root`, `repository_root`, `workspaces_root`) + **Workspace Metadata** |

工作流层另有 3 处同源 precondition：`workflows/prepare.md:50,72` · `workflows/dev-setup.md:53,72` · `workflows/spec.md:70`，均写「Environment Context (from Bootstrap)」。

**但 Bootstrap Runtime 从不供给这些内容。** 逐项查实 `runtime-bootstrap.md:36-47` 自称的 6 项职责：

| 自称职责 | 实际执行者 | 状态 |
|---|---|---|
| Provision Environment（run `tools/setup.py`） | `tools/setup.py`，经 `aic env-init` | ✅ 活 |
| Load Environment Configuration | `cli/services/environment.py::paths()` | ✅ 活 |
| Derive Workspace / Repository / Workspaces / Methodologies Root | `cli/services/environment.py::paths()` | ✅ 活 |
| Initialize Workspace Directory | `tools/setup.py:601` | ✅ 活 |
| Build Environment Context | `PromptBuilder._resolve_root_placeholders()`（`cli/services/prompt_builder.py:411`） | ✅ 活 |
| **Persist Environment State**（`bootstrap.status`） | **无任何代码读写** | ❌ **孤儿** |

**5/6 由代码承担。** 且 `workflows/bootstrap.md:33-34` 自陈：

> every session resolves the Environment Context automatically at entry (`cli/main.py`), **bootstrap is NOT re-run**

运行日志佐证：`logs/` 共 141 份，`^bootstrap` 命中 **0**。

→ **这 8 处声明是过时归属** —— 把一个每 session 由代码完成的供给，记在了一个从不运行的 runtime 名下。**不是断裂依赖，是文档层在说一件与事实相反的事。**

### 1.2 两个 Phase 的产物从未存在

| Phase | 声称 | 实测 |
|---|---|---|
| Phase 4 — Persist（`runtime-bootstrap.md:148-166`） | 存 `ai-system/config/environments/context.yaml` | **文件不存在**（该目录只有 `local.yaml.template` / `wsl.yaml.template`） |
| Phase 5 — Initialize Workspace（`:167-198`） | 初始化 Workspace ID / Status / Metadata | 无代码路径；工作区标识实际由 `workspaces/.aic-state.yaml` 的 `last_project` 与 `projects:` 段承载 |

### 1.3 状态字段是孤儿

`workspaces/.aic-state.yaml` 实测含 `bootstrap: {status: done, environment: local, last_run: 2026-08-13}`，但**无任何代码读写该字段** —— `workflows/bootstrap.md:31-33` 依赖它做触发判断，而那段判断没有任何执行者。

### 1.4 归属漂移无机器校验

`grep "Provided by" tools/checks/*.py tools/check.py` → **零命中**。声明可以指向任何东西，包括不存在的 runtime，且门禁不会发现。这正是本漂移能长期存在的机制原因。

---

## 2. Root-Cause

**根因一：归属信息写在消费方，无契约。** 「谁提供什么」记在 8 个**消费方**的 runtime 里，每个都是手写副本，既无单一来源，也无校验。「Provided by X」形态上是依赖声明，实际上是**注释**。

**根因二：供给从 runtime 迁到代码时，未回头校正消费方声明。** `environment.py` 与 `PromptBuilder` 接管了全部 Environment Context 供给（`environment.py:197` 返回 `workspace_root`/`repository_root`/`workspaces_root` 等；`PromptBuilder._resolve_root_placeholders()` 在渲染期替换占位符）。迁移时改了供给侧，**没改 8 个声明**。

**根因三：架构约束无 fitness function。** 与 ArchUnit 所治的病症同构 —— 规则只存在于约定，违反不会让任何东西失败。`templates/runtime/` 的 8 条依赖声明就是 8 条从不失败的规则。

---

## 3.1 外部实践（proposal-policy §1.2）

### 采纳

| 外部做法 | 出处 | 对本提案的意义 |
|---|---|---|
| **架构 fitness function**：把架构约束写成**自动失败**的测试，而非建议 | InfoQ《Fitness Functions for Your Architecture》(2025-04-14)：fitness functions「can be thought of as automated (unit) tests for your architecture」，违反时「issue a warning or maybe even 'break' the build」；usq0x6e best-practices 表列出「依赖方向 / 分层违规 / 命名约定」均由 ArchUnit、dependency-cruiser、depguard 等自动校验 | 本提案 §5.4 的 C1–C3 三条门禁即本仓的 fitness function；把「Provided by 归属」从未失败的注释变成会失败的检查 |
| **分层/依赖声明用声明式规则表达** | ArchUnit User Guide §4.6 Layer Checks：`layeredArchitecture().consideringAllDependencies().layer("X").definedBy(...)` —— 不逐处手写，而是声明「谁属于哪层、允许哪些依赖」 | C1 采用声明式：**不逐个 runtime 手写校验，而是「凡 `Provided by X` 出现的 X 必须是已登记 runtime」这一条规则覆盖全部** |
| **AI 生成代码尤其需要 fitness function，且要「少数强不变量」** | ArchUnit Blog《Fitness functions for AI-generated code》(2026-08-20)：「Prefer a few strong invariants… Protect the boundaries whose violation creates real cost… A small set of trusted rules is easier to understand and harder to ignore. Every green result should mean that a valuable claim was actually evaluated」 | 只加 3 条，不做「文档-代码全量一致性检查器」；每条都对应一类真实成本（本提案的 C1 即「不得指向不存在的供给方」） |
| **失败必须挡住构建，且失败信息要解释规则为何存在** | software-design-skills `arch-fitness-functions/SKILL.md`：「Make fitness function failures fail the build — a warning that's been ignored for a year is not a fitness function. Treat fitness functions like tests: each has a clear failure message that explains **why** the rule exists」 | 门禁**进 `check.py` 为 ERROR**（非 WARN）；失败信息写明「Environment Context 由代码供给，runtime 不得冒领」 |

### 不采纳

| 不采纳 | 理由（结合本系统实际） |
|---|---|
| 引入 ArchUnit / dependency-cruiser / depguard 等外部库 | 这些是 **Java / JS / Go 生态**的字节码/模块分析工具；本仓 runtime 是 Markdown、供给者是 Python 符号。`tools/checks/*.py` 已是零依赖的自有门禁体系，为 3 条规则引入外部库不成比例 |
| 由代码**生成** runtime 文档 | `runtime-*.md` 含 Purpose / Governance / Reflection 等不可代码化的内容；生成会产出无人维护的模板。改为「校正归属 + 校验」 |
| 「文档-代码全量一致性检查」 | ArchUnit 明确劝阻「encode every preference」，只保护「violation creates real cost」的边界。本仓若做全量一致性，会立刻被 `Knowledge` 资产类型等同名异义淹没（见 `DIAGNOSIS-P86` 根因 C） |

### 映射

落在 **Runtime 模板 / 治理文档 / 门禁（`tools/checks/`）** 三层。
不改 Workflow 拓扑、不改代码路径（Environment Context 供给逻辑一行不动）、不新增工作流。
复用既有 `tools/check.py` 门禁装配与 `tools/checks/` 检查器惯例。

---

## 3. Options

| 选项 | 内容 | 评价 |
|---|---|---|
| **A（推荐，用户裁定）** | **校正归属 + 删死 Phase + 保留 runtime 文件** + 加 3 条 fitness function | 文档与事实对齐；不碰代码路径；防复发 |
| B | 整个 `runtime-bootstrap.md` 归档，8 处声明改指 `runtime-base.md` | **层级倒置** —— `runtime-base.md` 是所有 runtime 的共同底座，把具体路径解析塞进去会让底座依赖具体供给 |
| C | 8 处声明直接改指 `cli/services/environment.py` / `PromptBuilder` | 诚实但产生**反向依赖** —— runtime 层不应引用 CLI 代码符号（ADR-0009 分层） |
| D | 只删死 Phase，不动 8 处声明 | 治标：声明继续冒领 Environment Context，下次仍会误导 |

---

## 4. Recommendation

**采纳 A**（用户 2026-10-13 裁定）。

1. **B 层级倒置**：`runtime-base.md` 是共同底座，注入具体供给细节会让「底座」依赖「具体供给者」，方向反了。
2. **C 产生反向依赖**：runtime 是文档层，引用 CLI 代码符号会让分层从「向下」变成「横向穿透」，违反 ADR-0009。
3. **D 不解决问题**：漂移的载体是 8 处声明，不是 Phase。
4. **A 的关键**：把 `runtime-bootstrap.md` 从「Environment Context 的供给者」**重新定位**为「Environment Context 的说明者」—— 它继续描述本 runtime 需要哪些环境上下文与它们各自的**计算方**（指向代码，不冒领），而不再声称自己产出它们。

---

## 5. Proposed Changes

### 5.1 校正 8 处供给归属（消费方声明）

`templates/runtime/runtime-{spec,develop,verify,release,bugfix,review,prepare}.md`：
`Provided by Bootstrap Runtime:` → **指向校正后的供给说明**（见 §5.3），并明确标注 Environment Context 由 `environment.paths()` 计算、`PromptBuilder` 渲染。

`templates/runtime/runtime-dev-setup.md:51,64`：同上；**额外** —— 其 `Workspace Metadata` 声明一并校正（实际由 `workspaces/.aic-state.yaml` 承载，Bootstrap Runtime 不产出）。

### 5.2 工作流层 3 处 precondition

`workflows/prepare.md:50,72` · `workflows/dev-setup.md:53,72` · `workflows/spec.md:70` 的「(from Bootstrap)」改为指向校正后的供给说明。

### 5.3 `runtime-bootstrap.md` 重定位（用户裁定 A：只删 Phase，保留文件）

| 处置 | 章节 | 理由 |
|---|---|---|
| **删除** | Phase 4 — Persist（`:148-166`） | 声称产物 `context.yaml` 从不存在（§1.2）；`bootstrap.status` 无代码读写（§1.3） |
| **删除** | Phase 5 — Initialize Workspace（`:167-198`） | `setup.py:601` 已做；Workspace ID/Metadata 实由 `.aic-state.yaml` 承载 |
| **重写** | Responsibilities（`:36-47`） | 6 项中 5 项改述为「说明 X 的计算方是 Y」，不再声称自己产出 |
| **重写** | Resolved by Bootstrap Runtime（`:57-70`） | 改为「Environment Context 的构成与计算方」说明，字段与 `environment.paths()` 返回键对齐 |
| **保留** | Purpose / Governance / Runtime Context / Outputs / Reflection / Completion | 仍是该 runtime 的有效骨架 |

### 5.4 新增 3 条 fitness function（`tools/checks/`）

| # | 规则 | 失败条件 | 阻断 |
|---|---|---|---|
| **C1** | `Provided by X` 的 X 必须是**存在的** `templates/runtime/runtime-<x>.md` | 指向不存在的 runtime | **ERROR** |
| **C2** | X 必须是**注册表中活跃的** workflow runtime（`config/workflow-registry.yaml`） | 指向已归档 / 未注册的 runtime —— **本次漂移正是此类** | **ERROR** |
| **C3** | X 的 `Resolved by … Runtime` 段必须列出该项 | 供给方声称的字段与消费方声明不一致 | **ERROR** |

失败信息按外部实践写明**规则为何存在**（非「哪里错了」）：例「Environment Context 由 `environment.paths()` 计算、`PromptBuilder` 渲染；runtime 不得冒领为供给方」。

> 门禁装配进 `tools/check.py`；检查器按 `tools/checks/` 现有惯例命名（建议 `runtime_attribution.py`）。

### 5.5 孤儿状态字段处置

`workspaces/.aic-state.yaml` 的 `bootstrap.status` —— **不清理**。依据 K8s「持久化数据不随能力移除而清除」（见 P86 §3.1），且老工作区都带该字段，清理会造成结构不兼容。仅在 `runtime-bootstrap.md` 中**停止引用**。

### 5.6 关联清理（P86 已查明、在此一并处理）

| # | 文件 | 变更 |
|---|---|---|
| 1 | `cli/services/environment.py:4,14` | 注释「Mirrors runtime-bootstrap.md Phase 2」→ 指向 §5.3 重定位后的权威说明（**方向**：runtime 描述需求，代码负责实现） |
| 2 | `cli/services/wizard/selection.py:36` | **用户可见**文案「bootstrap will run tools/setup.py」→ 改指 `aic env-init`（唯一的对用户错误承诺） |
| 3 | `cli/tests/test_prompt_builder.py:133` | 构建 bootstrap 提示词的用例改指 `env-init`（实测 `build("env-init")` 含 `config/environments`，覆盖不丢） |

### 5.7 Dry-run 枚举扩展（N1–N5，2026-10-13 四形态取数新增，用户裁定全纳入）

| # | 位置 | 事实 | 变更 |
|---|---|---|---|
| N1 | `config/workflow-registry.yaml:3` | `default: bootstrap` **孤儿键**——两个消费者（`prompt_builder.py` / `wizard/selection.py`）均只读 `["workflows"]`，无代码读 default；语义误导（默认指向 hidden 且触发已死的流程） | 删除该键 |
| N2 | `OPERATIONS.md` §1.1（:28-33） | "Cold Start (bootstrap) … **Produces Environment Context** and initializes the workspace" —— 归属冒领的正典层残留 | 改述为「bootstrap 描述 Environment Context 的构成与计算方；供给由 `environment.paths()` / `aic env-init` 承担」 |
| N3 | `workflows/bootstrap.md:31-34` · `workflows/README.md:61-62` · `config/menu.yaml:19` 注释 | `bootstrap.status` 状态驱动触发的自述——P86 已证**无任何代码读该字段**，死机制描述 | 触发描述改为「AI 按需调用（ADR-0009）；状态字段已退役（P87 §5.5）」 |
| N4 | `workflows/README.md:133` | "internal/maintenance workflows (analysis / bootstrap / knowledge)" —— bootstrap 与 analysis/knowledge 并列为内部维护流程 | 措辞校正（bootstrap 为环境说明性 runtime，非维护环节） |
| N5 | `templates/runtime/runtime-verify.md:68` | `Provided by Specification Runtime`——`runtime-specification.md` **不存在**（他处均称 Spec Runtime），C1 类现存违规 | 统一为 `Provided by Spec Runtime` |

---

## 6. Validation Plan

| # | 项 | 判据 |
|---|---|---|
| V1 | 归属校正完整 | `grep -rn "Provided by Bootstrap Runtime" templates/runtime/` → **0**；`grep -rn "(from Bootstrap)" workflows/` → **0**；`grep -rn "Bootstrap completed" workflows/` → **0** |
| V2 | **门禁有效性（Failure-Proof）** | 故意把某 runtime 声明改成 `Provided by NotARuntime` → `check.py` **FAIL** 且报 C1；改指已归档 runtime → FAIL 且报 C2；两处还原后 PASS |
| V3 | 供给方字段一致 | C3 全绿：`environment.paths()` 返回键 ⊇ 所有 runtime 声明的 Environment Context 字段 |
| V4 | 用户文案无错误承诺 | wizard 在环境缺失时展示的文案指向真实可用入口，且 `aic env-init --env-init` 实跑通过 |
| V5 | 零功能回归 | 全量单测 OK；`tools/setup.py --env-init` 行为不变（3 个 `test_home_env.py` 用例全绿） |
| V6 | 门禁总绿 | `check.py` PASS / `repo-lint` / `path-audit` / `language-gate` / `proposal-audit` |
| V7 | 反向验证不误伤 | 故意在某 runtime 声明行加入 `paths()` 不存在的字段 → C3 FAIL（证明不是空转；§5.3 重写后 `Resolved by` 段不复存在，V7 改按 C3 的字段形态验证） |
| V8 | 扩展项归零 | `grep -n "default: bootstrap" config/workflow-registry.yaml` → **0**（N1）；`grep -rn "Specification Runtime" templates/runtime/` → **0**（N5）；OPERATIONS/workflows·README/menu 的 N2–N4 措辞逐一目检 |

---

## 7. Risks

| # | 风险 | 缓解 |
|---|---|---|
| R1 | **C3 误伤** —— 字段命名在 runtime 文档与代码间不完全一致 | **已摸底（2026-10-13）**：`paths()` 8 键覆盖全部声明字段，零噪声 → 定级 ERROR（裁定③），降级预案保留在案不启用 |
| R2 | 门禁成为**新的形式主义** | 遵外部实践：失败信息写明规则**为何存在**；且 V2/V7 双向证明门禁真的会失败（防「全绿即空转」） |
| R3 | 校正文档但不碰代码，可能掩盖真实缺陷 | 本提案**只校正归属**，若 §1.1 查实过程中发现 Environment Context 供给真缺（如某字段无人计算），**转为独立提案**，不在本提案内顺手补 |
| R4 | 与 P86 的关系留悬 | 本提案 §Supersedes 已声明取代 P86 议题；P86 状态维持 Proposed 但标注需重做，二者不并行实施 |
| R5 | 触碰 8 个 runtime + 3 个 workflow + 3 个受保护路径文件 | 属受保护路径变更，执行前按 `AI_OPERATING_RULES` 三步条款出 dry-run 清单并确认（**P86 的教训：清单必须按四形态枚举取数，不得用单词搜索**） |
| R6 | 只删 Phase 后 runtime 变薄，与 P75（runtime 体量治理）交叉 | **已裁定（2026-10-13）不合并**：P87 独立实施；P75 自行适配——`runtime-bootstrap.md` 不在其 5 个超 10K 名单内，交叉面小 |

---

## Review Log

| Reviewer | Decision | Date |
|---|---|---|
| User (AI Maintainer operator) | **Approved**（方向 A + 全部待裁定项已裁；实施待续，见 §8） | 2026-10-13 |
| Implementer (zcode session) | 步骤 1–7 实施（§5.1–5.7 + N1–N6）；步骤 8–9 未执行、批未提交（10-14 维护 run M1 发现；步骤 1 = `b6f8525`） | 2026-10-14 |
| Implementer (maintain session) | 步骤 8–9 收尾：L1 三处修正 + V1–V8 全绿 + 实施批 `0022b9e` + 状态登记（运行日志 `p87-closeout-20261014-114759`） | 2026-10-14 |

**裁定记录**

| 日期 | 裁定 | 说明 |
|---|---|---|
| 2026-10-13 | **P86 重新梳理，改为能力议题** | 用户裁定方向 A；研究后发现能力从不在 runtime 内，遂定位为「归属校正 + 死代码清理 + 新增门禁」（§4） |
| 2026-10-13 | **`runtime-bootstrap.md` 只删 Phase、保留文件** | 用户裁定：避免 B 的层级倒置与 C 的反向依赖；runtime 层描述需求，代码层负责实现（§5.3） |
| 2026-10-13 | **C1/C2/C3 三条全 ERROR** | C3 摸底已完成（本 run 只读扫描）：`environment.paths()` 返回 8 键覆盖全部消费方声明的 Environment Context 字段（7 处 `repository_root, workspaces_root` + dev-setup 的 `workspace_root`），**零噪声**；C3 判定限定在 Environment Context 声明行（dev-setup 的 Workspace Metadata 由 `.aic-state.yaml` 承载，不属其判定范围）；R1 的降级预案不启用 |
| 2026-10-13 | **`bootstrap.status` 状态记录留在重写段内** | 去向说明写在重写后的 `runtime-bootstrap.md` Runtime Context 段（「已停止读写、保留兼容」一行）；`DIAGNOSIS-P86` 维持方法缺陷诊断单一职责，不加记 |
| 2026-10-13 | **与 P75 不合并，P87 独立实施** | P75 自行适配（R6 消解：`runtime-bootstrap.md` 不在 P75 的 5 个超 10K 名单内，交叉面小；P75 实施前自会重新盘点体量数据） |
| 2026-10-13 | **dry-run 新发现 N1–N5 四项全纳入**（N5 为枚举时新增） | 四形态枚举取数（遵 P86 教训）发现 5 处 §5 未列残留，用户裁定全部纳入本提案一并处理（§5.7）；dry-run 清单已经用户确认，实施可按 §5 + §5.7 直接执行 |

**仍待裁定**

（无 —— 截至 2026-10-13 收尾，全部裁定完毕；实施清单见 §8）

---

## 8. Implementation Checklist（2026-10-13 梳理收尾时登记，待实施）

> 本节由 2026-10-13 巡检/裁定会话写入：四形态枚举已完成、dry-run 清单已经用户确认、
> 三项待裁定事项全部落定。次会话按本清单直接实施，**无需重新取数**。

### 8.1 四形态枚举结果（dry-run 取证，已完成）

- **F1 归属声明**：8 处 `Provided by Bootstrap Runtime`（spec:51 / develop:47 / verify:50 / release:51 / bugfix:55 / review:51 / prepare:51 / dev-setup:64）+ workflow precondition 5 行（prepare.md:50,72 · spec.md:70 · dev-setup.md:53,72 —— `:50/:53` 为 "Bootstrap completed" 措辞）。
- **F2 机器可读边**：`config/workflows/bootstrap.yaml`（name/workflow/runtime，保留）；`menu.yaml:19` hidden 条目（保留，注释属 N3）；**`workflow-registry.yaml:3 default: bootstrap` 为孤儿键**（N1）。
- **F3 正典定义**：`governance/memory/ai-system/workflow-chain.md`（append-only 历史裁定，不改）；`OPERATIONS.md §1.1` 冒领句（N2）；`workflows/bootstrap.md:31-34` + `workflows/README.md:61-62` 死触发描述（N3）。
- **F4 消费者**：`environment.py:14` docstring · `wizard/selection.py:36-38` 用户文案 · `test_prompt_builder.py:133`（均 §5.6 已列）；i18n 0 命中；`tools/README.md:26` 为动词用法（排除）。
- **其余 `Provided by X Runtime` 盘点**（C1/C2 的守备范围）：`Runtime Base`（base 特例，C2 豁免）· `Prepare` · `Spec` · `Dev Setup`（均合法）；**`runtime-verify.md:68 "Provided by Specification Runtime"`——`runtime-specification.md` 不存在，C1 现存违规**（N5）。

### 8.2 关键设计事实（实施依据）

- `environment.paths()` 返回 8 键：`environment / workspace_root / repository_root / workspaces_root / ai_system_root / skills_root / company_standards_root / outputs_root`（`cli/services/environment.py:242-259`）。
- 注册表两个消费者（`prompt_builder.py:110` / `selection.py:169`）均只读 `["workflows"]`，顶层 `default` 键无读者 → N1 删除安全。
- C3 实现取 V3 形态：解析 runtime 声明行的 `Environment Context (a, b)` 字段表 ⊆ `paths()` return dict 的字面键（文本解析 `environment.py` 的 return 块）；供给方 `Resolved by` 段落形态在 §5.3 重写后不复存在，原 C3 表述（provider 段落列举核对）不再适用。
- C2 对 `Base` 豁免（`runtime-base.md` 是共同底座、非 workflow runtime，不在注册表）；工作流 runtime（如 Bootstrap/Prepare/Spec/Dev Setup）必须在 `config/workflow-registry.yaml` 的 workflows 键内。
- 检查器命名 `tools/checks/runtime_attribution.py`，接入 `tools/checks/__init__.py` 的 run_all；失败信息按 R2 写明规则存在理由（例：「Environment Context 由 `environment.paths()` 计算、`PromptBuilder` 渲染；runtime 不得冒领为供给方」）。
- 诚实边界：本次漂移（Bootstrap 在册且文件存在）通过 C1/C2 —— 两门禁守结构（悬空/未注册），C3 守字段一致性；本次实例靠内容校正修复，门禁防复发。

### 8.3 实施顺序（建议，含小步提交切分）

| # | 步骤 | 涉及 |
|---|---|---|
| 1 | `runtime_attribution.py`（C1/C2/C3 全 ERROR）+ `__init__.py` 接线 + 单测（含失效证明：伪 runtime 名→C1、伪未注册名→C2、伪字段→C3） | §5.4 |
| 2 | N1：删 `workflow-registry.yaml:3` 孤儿 default 键 | §5.7 |
| 3 | §5.3 重定位 `runtime-bootstrap.md`：删 Phase 4（:148-166）/ Phase 5（:167-198）；重写 Responsibilities（:36-47）；`Resolved by Bootstrap Runtime`（:57-70）→ 「Environment Context Composition」表（字段×计算方，与 paths() 8 键对齐）；Outputs 段冒领行同步校正；加 `bootstrap.status` 退役注记（裁定②落点） | §5.3 |
| 4 | §5.1：8 处消费方声明 → 「Environment Context (字段) — 由 `cli/services/environment.py`（`paths()`）计算、`PromptBuilder` 渲染；字段表见 runtime-bootstrap.md § Environment Context Composition」；dev-setup 的 Workspace Metadata 行 → 指向 `.aic-state.yaml`；**N5：verify:68 `Specification Runtime` → `Spec Runtime`** | §5.1 + N5 |
| 5 | §5.2：3 个 workflow 共 5 行 precondition 同步 | §5.2 |
| 6 | §5.6 三处关联清理（docstring / wizard 文案→`aic env-init` / 测试→`build("env-init")`） | §5.6 |
| 7 | N2：OPERATIONS §1.1 冒领句；N3：`workflows/bootstrap.md:31-34` + `workflows/README.md:61-62` + `menu.yaml:19` 注释；N4：`workflows/README.md:133` | §5.7 |
| 8 | 验证 V1–V8（V1 扩展：`(from Bootstrap)` 与 `Bootstrap completed` 措辞均 0 残留；新增 V8：`grep -rn "Provided by Specification Runtime"` → 0）+ 全量 check.py + 单测 + language-gate + proposal-audit | §6 |
| 9 | 收尾：P87 → Implemented、PROPOSALS.md / reports/README.md 登记、诊断日志 | — |
| 3 | 本提案与 P75（runtime 体量治理）的合并评估（R6） |

---

## Implementation Record (2026-10-14) — 步骤 1–7 实施 + 步骤 8–9 收尾

§5.1–5.7 与 N1–N6 全部落地；V1–V8 全绿。实施分工：步骤 1（门禁 C1/C2/C3 + 11 单测）`b6f8525`；步骤 2–7 由 zcode 会话完成并落于工作树（未提交，步骤 8–9 未执行——10-14 维护 run M1 发现）；步骤 8–9（L1 三处修正 + 失效证明 + 提交 + 状态登记）由 maintain 会话完成，实施批 `0022b9e`（21 文件，+140/−191）。

### 交付物（实施批 `0022b9e`）

| 范围 | 内容 |
|---|---|
| §5.1 | 8 处 runtime 消费方声明改归因（computed by `cli/services/environment.py` `paths()`，rendered by the PromptBuilder）；dev-setup 的 Workspace Metadata 改指 `workspaces/.aic-state.yaml` |
| §5.2 | dev-setup / prepare / spec 共 5 行 precondition / load 同步 |
| §5.3 | `runtime-bootstrap.md` 重定位：删 Phase 4/5；Responsibilities 改描述职责；新增 Environment Context Composition 表（对齐 `paths()` 8 键）；Phase 1–3 内部一致性修正（L1：`aic env-init` 指路 / 去与表重复的旧推导 / 去 Generate 冒领措辞 / 尾部空行） |
| §5.5 | `bootstrap.status` 退役注记（runtime Notes + `workflows/bootstrap.md`） |
| §5.6 | `environment.py` docstring / wizard 文案（`aic env-init`）/ `test_prompt_builder.py` 改指 |
| §5.7 | N1 孤儿 `default` 键删除；N2 OPERATIONS §1.1；N3 三处注释；N4 README 表述；N5/N6 命名漂移（→ Spec / Develop / Verify） |

### 验证（步骤 8，判据 §6）

| # | 结果 | 证据 |
|---|---|---|
| V1 | PASS | 三组 grep 归零（`Provided by Bootstrap Runtime` / `(from Bootstrap)` / `Bootstrap completed`） |
| V2 | PASS | 夹具态 `check.py` FAIL 4 errors：`NotARuntime`→C1 · `Diagnostic Log Runtime`→C2 · `Workspace Runtime`→C1 · 还原后 PASS（md5 校验）。**偏差记录**：判据「改指已归档 runtime → C2」的现实对应为「模板存在但不在注册表」形态（`Diagnostic Log Runtime` 实测触发 C2）；物理归档名因模板已移入 `archived/` 报 C1——门禁 Fail-loud 两者均达成 |
| V3 | PASS | C3 全绿（声明字段 ⊆ `paths()` 8 键） |
| V4 | PASS | wizard 文案与 `aic env-init` 入口一致；backend 隔离实跑完整通过（`--non-interactive`）+ 真实态在 headless 交互点 fail-loud（非静默） |
| V5 | PASS | 全量单测 1190 OK；`test_home_env` 13/13（`PYTHONPATH=tools` 口径） |
| V6 | PASS | check.py PASS；repo-lint 0-0-220 · path-audit 0 broken · language-gate PASS · proposal-audit（本段补齐后无 Implemented 缺记录错误）· workflow-command-audit 0-0-0 |
| V7 | PASS | `nonexistent_root` → C3 FAIL（非空转）；还原后 C3 归零 |
| V8 | PASS | `default: bootstrap`=0 · `Specification Runtime`（templates/runtime）=0 · N2–N4 逐项目检 |

### 实施期发现（观察项，未修）

- `test_home_env` 单跑失败（`ModuleNotFoundError: No module named 'runtime_state'`，依赖 `tools/` 在 `sys.path`）——**既存测试卫生问题**：HEAD worktree（`d1e2695` 态）复现同错、`PYTHONPATH=tools` 单跑全绿、全量 discover 1190 OK；非 P87 引入，留待独立提案处理。
