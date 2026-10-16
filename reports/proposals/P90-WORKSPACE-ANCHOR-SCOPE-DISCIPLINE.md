# Change Proposal: P90 — Workspace 锚定与范围纪律（explore 定位契约 · 范围声明渲染 · 菜单对称过滤 · 术语统一）

| Field | Value |
|---|---|
| Status | **Implemented** |
| Type | Structural（命令字段契约 + 提示词渲染注入 + 菜单过滤 + 术语统一；不新增 workflow / runtime / 命令；不改执行引擎） |
| Author | AI Maintainer |
| Created | 2026-10-14 |
| Reference | 用户立案授权（2026-10-14：explore 运行提示词评估 → ①workspace 锚定缺失 ②选定范围声明 ③无关目标反向隐藏 ④弱化 project 概念）；立车道 = AIR Issue Capture（JIT 读取 proposal-policy §1.2 + OPERATIONS §12 后立案） |
| Process | OPERATIONS §12 Change Management |

---

## 1. Problem

### 1.1 explore 运行提示词无 workspace 锚定（用户实证）

2026-10-14 用户贴出 `aic explore` 的生产渲染提示词：Topic 为"需要结合当前项目 qa-manage 的代码，检索攒批写入的上游逻辑，梳理 web 接口…"，但**渲染全文（Operating Rules / Path Anchor / 命令定义 / Inputs）没有出现任何 workspace / 项目定位行**——Inputs 仅有一行 `Topic: …`。执行 agent 拿到"qa-manage"这个词，却没有机器可读的容器锚点（哪个 workspace、仓库映射在哪、范围到哪里）。

### 1.2 缺口三层，全部有 file:line / 命令证据

| # | 层 | 缺口 | 证据 |
|---|---|---|---|
| G1 | 字段契约 | explore 只声明 `Topic` 一个字段；向导选择的工作区在字段层被丢弃 | `config/menu.yaml:219-220`（`explore` command_fields 仅 `Topic`）；auto-fill 仅对「已声明 ∩ `auto_fields`」生效（`cli/services/wizard/steps.py:182-193`） |
| G2 | 启动上下文 | 命令提示词自 ai-workspace 根启动，explore 技能的上下文检查在根目录静默空转 | `cli/main.py:296` / `:462`（`_launch(..., builder.root.parent)`）；2026-10-14 实测：工作区内 `openspec-cn list --json` → change `qa-housekeeping-optimization`（19/26，in-progress，`root.source=nearest`）；ai-workspace 根 → `changes: []`（`root.source=implicit`） |
| G3 | 命令/技能体 | explore 命令与技能均无"先定位工作区"步骤 | `cli/commands/aic-explore.md`（48 行，全文无定位段）对照范式 `cli/commands/aic-trace.md:11-13`（"Locate workspace and repositories"）；`skills/explore/SKILL.md:33-45`（`openspec-cn list --json` 未指定锚定目录） |

### 1.3 真实拓扑证明缺口可致失败（非纸面担忧）

qa-manage 实测（2026-10-14）：`projects/qa_manage` **不存在**；主仓在 `/mnt/d/workspace/project-resources/qa_manage`（branch `cc20260303_python-db-manage-fix_qa-manage`），开发工作树在 `workspaces/202610-qa-housekeeping-optimization/worktrees/qa_manage-cc20260910_ipd_qa-housekeeping-optimization_qa-manage`（branch `cc20260910_...`，HEAD `dfab762`）。即使 agent 尽责，仅凭"qa-manage"一词也无从可靠定位——目标仓库既不在 `projects/` 下，也没有任何显式映射进入提示词。

### 1.4 范围纪律缺位（用户第二诉求）

选定工作区后，提示词全文无任何"在所选范围内执行、不要超出"语句（全仓检索 "stay within" / "不要超出" 类运行时语句无命中）。后果：agent 在全仓漫游（其他 workspace、无关路径）——浪费时间与 token，且放大本次运行的失败面。

### 1.5 菜单过滤单向（用户第三诉求）

`config/menu.yaml:29-38` `project_required` 只编码"无工作区时隐藏开发主链（spec / dev-setup / develop / review / verify / release + trace）"；**反向不存在**：选定工作区后，系统级目标（maintain / workflow / command / skill / skill-source / extensions-init / env-init）仍全部可见（`cli/services/wizard/selection.py:242-245`、`:283-305` 仅单向过滤）。

### 1.6 术语双轨（用户第四诉求）

"Project ID" 与 "Workspace ID" 是两个内建别名，同指容器 id（`workspaces/` 目录名，注释见 `cli/services/wizard/fields.py:180-189`），但声明面混用：trace 字段声明 `"Project ID"`（`menu.yaml:144`）、`default_command_fields` 同（`menu.yaml:224`）、失效链/图标/特判三处并行维护（`fields.py:107-108` / `:187`、`menu.yaml:248-249`）。而实际语义中 `projects/` 仅是本地代码克隆目录（本次实测 `projects/` 下无 qa_manage → "项目容器"概念落空），与用户心智不符——用户要求弱化为：workspace = 锚点容器（含 worktree），projects = 本地代码仓库。

## 2. Root-Cause

四因并存：

1. **字段契约未声明**——explore 是唯一"以内容/主题为输入"的命令，其字段表只声明了 Topic；向导的工作区选择结果只通过「已声明 ∩ auto_fields」回填（`steps.py:182-193`），未声明的 explore 在字段层拿不到容器 id，Inputs 因此永远只有 Topic。
2. **渲染层无范围语义**——渲染产物只做变量替换（`templates/prompts/command.md` + `cli/services/prompt_builder.py:375-409 _build_command`，仅传 name/definition/inputs/roots）；范围/边界概念在 workflow 路径有语言纪律段，命令路径无对应物。
3. **菜单过滤语义单向**——`project_required` 的语义是"开发主链强依赖容器"（生命周期入口保护），不是"系统级目标与容器无关"（上下文披露）；后者此前无人编码。
4. **术语演进未收口**——"Workspace ID" 早已具备全功能别名地位（auto_fields、失效链、providers、i18n 双键均就绪），但声明面（trace / default）未切换，双轨至今。

## 3.1 外部成熟实践

### 采纳

| # | 外部做法（可查出处） | 为什么适合本系统 |
|---|---|---|
| 1 | **MCP Roots**（modelcontextprotocol.io，客户端原语，2025-06-18 规范）："Roots define the boundaries of where servers can operate within the filesystem"，"Servers SHOULD respect root boundaries"；用户交互模型明确"根通常通过工作区/项目配置接口公开——提供工作区/项目选择器" | 与本系统结构同构：向导步骤 0 的 workspace 选择器 = root 选择器；E1（把选择结果注入命令契约）与 E2（把范围边界渲染进提示词）分别对应"root 可被服务器查询"与"边界应被尊重"两条规范行为。规范措辞是 SHOULD（纪律）而非 MUST（强制）——与 E2 的提示词层定位一致 |
| 2 | **kubectl current context**（kubernetes.io，"Configure Access to Multiple Clusters" / "Organize Cluster Access Using kubeconfig"）：context = 集群 + 用户 + 命名空间；当前上下文决定后续命令的默认作用域；切换是显式动作 | 选定 workspace = 当前上下文：后续命令默认锚定其范围。采纳"选择即生效"；**不**额外引入运行时切换命令——本系统的"切换"即重新选择（向导步骤 0） |
| 3 | **VS Code multi-root workspace**（code.visualstudio.com，"What is a VS Code workspace" / "Multi-root Workspaces"）：workspace = 文件夹集合的容器；设置/任务挂工作区级作用域；UI 以 "(workspace)" 标示容器上下文；2026 版 agent 按名字解析 workspace 且重名时报出候选而不静默选一个 | 直接支撑术语对齐：workspace = 容器（本系统 `workspaces/<id>/` 含 worktrees/，`workspace.yaml` 相当于工作区级配置）；"重名不静默"对应 workspace id 目录名唯一性 |
| 4 | **OWASP LLM06:2025 Excessive Agency**（genai.owasp.org）：根因 = 功能过度 / 权限过大 / 自主过高；缓解 = 最小化功能面 / 权限面 / 自主性 | 范围声明（E2）= 最小化"本次运行可触及的路径面"；菜单隐藏（E3）= 最小化"选定上下文下暴露的功能面"。省时间省 token 是次级收益，主收益是运行失败面收窄 |
| 5 | **NN/g Progressive Disclosure**（nngroup.com，Nielsen 2006）："defers advanced or rarely used features to a secondary screen, making applications easier to learn and less error-prone" | E3 的显式状态过滤（选定工作区 → 隐藏系统级目标）遵循该原则：菜单呈现随上下文分层 |

### 不采纳

| # | 不采纳项 | 理由（具体） |
|---|---|---|
| 1 | Terraform CLI workspaces 的隔离语义 | 同名异义：Terraform workspace 隔离的是 **state**（同一配置的多状态实例），不是代码/路径操作范围；官方定位其为轻量容器、不承担环境强隔离（developer.hashicorp.com，"Managing Workspaces"）。本系统 workspace 是路径与操作锚点，隔离职责在 worktree/branch 纪律——照搬其隔离语义会引入错误的执行层假设 |
| 2 | k8s namespace 多租户权限模型 | 无多租户与鉴权场景；引入权限体系超出本问题范围（P89 已明确 V1 不重开执行层治理） |
| 3 | 运行时强制（路径守卫 / hook 拦截越界读） | 与分层冲突：命令产物是提示词，执行者是外部 agent，本层不掌握其 IO；提示词层用纪律语气（同 MCP 的 SHOULD），机器强制归门禁层（`tools/checks`）。在提示词层假装强制会造成"防住了"的假象 |
| 4 | Adaptive menus（按使用频次重排） | Nielsen 2026 明确区分 progressive disclosure 与 adaptive menus；本系统隐藏规则由"是否选定工作区"这一**显式状态**决定，不用使用统计驱动重排（可预期性优先） |

### 映射

| 外部原则 | 落到本系统哪一层 | 复用既有机制 | 受何约束 |
|---|---|---|---|
| Root 选择器 + 边界（MCP） | 字段契约层（E1）+ 提示词渲染层（E2） | declared ∩ auto_fields 回填（steps.py:182-193）；`_build_command` 渲染 | 字段只增不改义；thin-command 门禁；命令体须英文（repo-lint） |
| 当前上下文（kubectl） | 向导步骤 0（已存在） | 容器选择 + auto-fill | 不新增运行时切换机制 |
| 容器术语（VS Code） | 声明与文案层（E4） | "Workspace ID" 全功能别名（P37/P57/P58 已就绪） | 消费链双键兼容保留；`{project_id}` 占位符本批不动（P30 白名单） |
| 功能面最小化（OWASP） | 菜单层（E3）+ 范围声明（E2） | menu.yaml sections + selection.py 过滤 | recency/推荐段同步过滤，避免"隐藏了又被推荐" |
| 上下文披露（NN/g） | 菜单层（E3） | 既有 no_project 单向过滤（selection.py:242-245） | 隐藏集稳定可预期；可发现路径 = 取消选择工作区 |

## 3. Options

| 方案 | 内容 | 优势 | 代价 |
|---|---|---|---|
| A. 点修 explore | 只改 `aic-explore.md` 文案 + `SKILL.md` 锚定步骤 | 最便宜（2 文件） | G1 字段契约缺口留着（向导选择继续被丢弃）；用户四项诉求中的三项（范围声明 / 菜单过滤 / 术语统一）不覆盖 |
| **B. E1–E4 四批体系化（推荐）** | 锚定契约 + 渲染注入 + 菜单对称 + 术语统一 | 每批独立可验证；全部落既有机制（字段/模板/菜单配置），零新运行时；用户四点全覆盖 | 波及 6 个产品文件 + 2 配置 + 1 技能 + 1 测试文件；需回归 14 命令渲染 |
| C. 运行时强制 | cwd 强制切进 workspace + 路径守卫拦截越界 | "真正"防住 | 执行者是外部 agent，本层不掌握其 IO；成本最高且与提示词产物分层冲突（§3.1 不采纳 3） |

## 4. Recommendation

**方案 B**。理由：①四批各自对应一个已实证缺口（G1–G3 + 范围 + 菜单 + 术语），小步可验证；②全部复用既有机制（字段契约 / 渲染模板 / 菜单配置 / 别名体系），无新增运行时与依赖；③E2 的渲染注入天然覆盖全部 14 个命令，命令侧只加一个槽位，回归面可控；④与外部实践五项采纳一一映射（§3.1）。

## 5. Proposed Changes

### 批 E1 · explore 锚定契约（4 处）

| # | 文件 | 改动 |
|---|---|---|
| 1 | `config/menu.yaml:219-220` | `explore` command_fields 增加 `["Workspace ID", false]`（置前）——选定容器时经 auto_fields 自动回填并进入 Inputs；无容器时保留为可跳过的提问 |
| 2 | `cli/commands/aic-explore.md` | Inputs 段后增定位句（对照 `aic-trace.md:11-13` 范式）：Workspace ID 存在时锚定 `workspaces/{workspace_id}/`（含 `worktrees/`；仓库经 `workspace.yaml` 映射）；并修复 42/43 行间缺失空行（`**Output**` 段） |
| 3 | `skills/explore/SKILL.md`（"Check the context" 节） | 增锚定步骤：先进入 `workspaces/<Workspace ID>/` 再执行 `openspec-cn list --json`（nearest root 语义；实测在 ai-workspace 根会静默返回空）；无 Workspace ID 时在 ai-system 自身范围执行 |
| 4 | （验证项） | `aic explore` 选定容器渲染：Inputs 含 `Workspace ID: <id>`（auto-fill 证据） |

### 批 E2 · 范围声明渲染（2 处）

| # | 文件 | 改动 |
|---|---|---|
| 1 | `templates/prompts/command.md` | Path Anchor 段后新增 `{{workspace_scope}}` 槽位 |
| 2 | `cli/services/prompt_builder.py`（`_build_command`，:375-409） | 计算 scope 块：context 含 `Workspace ID`（或 legacy `Project ID`）非空时渲染 "Workspace Scope" 段（英文；锚定 `workspaces/<id>/` 含 worktrees/、workspace.yaml 仓库映射、不越界、仅显式要求例外）；缺失时渲染空串 → 14 命令零回归 |

### 批 E3 · 菜单对称过滤（3 处）

| # | 文件 | 改动 |
|---|---|---|
| 1 | `config/menu.yaml`（`project_required` 块后） | 新增 `workspace_excluded`：`commands: [maintain, workflow, command, skill, skill-source, extensions-init, env-init]`；`workflows: []`（本批无 workflow 入列，见 Q3） |
| 2 | `cli/services/menu_config.py`（:202-214 旁） | 新 accessor `workspace_excluded() -> (set, set)`（缺省空集，+单测） |
| 3 | `cli/services/wizard/selection.py`（:242-245、:283-305、及 recency/推荐段 :321-358） | 对称条件：已选定工作区（`no_project=False`）∩ 目标 ∈ `workspace_excluded` → 隐藏；推荐/recency 同步过滤 |

### 批 E4 · 术语统一（6 处）

| # | 文件 | 改动 |
|---|---|---|
| 1 | `config/menu.yaml` | 声明面切换：`trace` 字段（:144-145）与 `default_command_fields`（:224-225）`"Project ID"` → `"Workspace ID"`；`project_required` 键改名 `workspace_required`（:29，注释同步） |
| 2 | `cli/services/menu_config.py` | accessor 改名 `workspace_required()`（:202-214，docstring 同步） |
| 3 | `cli/services/wizard/selection.py:226-227` | 调用点改名（hasattr 兼容写法同步调整） |
| 4 | `cli/services/wizard/fields.py:187` | 静默推导特判改 `if field in ("Project ID", "Workspace ID") and project:` |
| 5 | `cli/services/wizard/selection.py:84/90/94`（+相关注释） | 文案："system (no project)" → "system (no workspace)"；"AI 引导（无项目任务）" → "AI 引导（无工作区任务）" |
| 6 | `config/i18n/zh.yaml:25-26`、`cli/commands/aic-trace.md:7`、`cli/tests/test_menu_config.py` | 字段说明对齐（Project 遗留键注明兼容）；trace Inputs 标签同步；测试适配 |

**明确不做（V1）**：① `{project_id}` 占位符重命名（P30 白名单 + 多模板引用，见 Q1）；② `last_project` 内部命名（机器层状态，不入用户面，见 Q2）；③ 消费链双键 or 保留（`fields.py:107/129/348/609/625`、`providers.py:274`、`steps.py:443`、`chain_launcher.py:215`、`main.py:331`）——兼容至少保留一个版本，不随 E4 删。

## 6. Validation Plan

| # | 验证 | 方法 | 通过标准 |
|---|---|---|---|
| V1 | 渲染注入 | 脚本调用 `PromptBuilder._build_command`（两组 context：含 / 不含 Workspace ID） | 含 → Workspace Scope 段出现且 id 正确；不含 → 与现状一致（14 命令回归基线） |
| V2 | 菜单对称 | selection 过滤单测：{选定, 未选定} × 目标集合矩阵 | 选定 → 7 个系统级目标不可见；未选定 → 与现状一致；recency/推荐不泄漏被隐藏项 |
| V3 | 端到端 | 选定容器渲染 `aic explore` / `aic trace` | Inputs 含 `Workspace ID`；body 含 Scope 段；AI 引导（无容器）路径无 Scope 段 |
| V4 | 失效证明（mutation） | ①移除 explore 的 Workspace ID 声明 → 渲染回退（G1 契约必要性）②禁用 E3 过滤 → maintain 在选定工作区下重现 | 两处均"弄坏→必报" |
| V5 | 门禁 | `check.py` / `repo-lint.py` / `path-audit.py` / `workflow-command-audit.py`（explore 仍 <100 行）+ 相关单测 | 全绿（audit leftover exit 1 属常态，按既有口径） |

## 7. Risks

| # | 风险 | 缓解 |
|---|---|---|
| R1 | 系统级目标隐藏后用户找不到（progressive disclosure 的经典失败模式） | 规则稳定且对称：取消选择工作区即恢复；i18n 可加一行说明（Q5）；不回退为按频次重排 |
| R2 | 字段改名波及向导状态/测试 | 消费链双键保留；无持久化状态含声明键名（`last_project` 为值非键）；`test_menu_config.py` 适配并在 V2 覆盖 |
| R3 | Scope 声明被误当执行强制（"防住了"的假象） | 提案与文案统一用纪律语气（对齐 MCP SHOULD）；执行层强制归门禁，明示分工（§3.1 不采纳 3） |
| R4 | thin-command 门禁（explore 48 行 + 定位段 ≈ +6 行） | 仍远小于 100 行 error 线；V5 覆盖 |
| R5 | 迁移期双术语并存 | E4 一次切换声明面；兼容只保留在消费层（不产生新用户文案） |

---

## Review Log

| Reviewer | Decision | Date |
|---|---|---|
| User (AI Maintainer operator) | **Pending** | 2026-10-14 |
| User (AI Maintainer operator) | 评审输入补记（E1 相关实证，2026-10-15 本地状态盘点）：workspace.yaml 应为报障定性/代码定位的**第一读取源**，但实测 3 容器 yaml↔worktrees 漂移（rpc_log 7 worktrees vs yaml 4；security 多 `cc20261030_ipdMerge`；error-log 容器下 `cc20261015_path-guard-upgrade` 未登记）且 `projects/knowledge-api` 权威检出停在 release 分支 behind 49——**E1 锚点契约评审时须采「yaml 声明 ↔ worktree 实际存在/分支一致」双向核验形态，不盲信 yaml 单侧**；是否加机器检测按 P94「必误报」教训先验证误报率再定 | 2026-10-15 |
| User (AI Maintainer operator) | **E1+E2 部分批准**（2026-10-15，先梳理后实施批）：按 E1→E2→E3→E4 分批，首批实施 E1+E2；E3/E4 待 Q3/Q4/Q5 裁定。**同批四项裁定**：① `git_status` 语义 = **锁死需求分支**（dev-setup 冻结契约的落痕，P26「创建/校验/回填/冻结」+ P63「组装→确认名→冻结」；非活状态快照，无保鲜问题；现状仅 error-log-reduction 容器带此字段，统一化待后续观察）② 项目状态归项目所有、承载于项目自身 workspace.yaml（状态字段刷新机制后续观察再定）③ pywechat 容器下 `empty-resource-in-sql` worktree = 外部工具产物，非标准流程，维持现状 ④ stacked 变更（T-101 path-guard 叠 202609 分支）维持现状、后续观察。漂移考古结论：4 处 yaml↔worktrees 差异全部有合法创建路径（dev-setup 扩展 / 用户指示合并 / stacked / 外部工具），无违约 | 2026-10-15 |
| User (AI Maintainer operator) | **Q3/Q4/Q5 全部批准，E3+E4 放行实施**（2026-10-16 追认，中断会话期间已开始实施、本会话收尾）：Q3 = 仅收编 7 个系统级命令、`workspace_excluded.workflows` 保持空集（其余目标维持现状另行评估）；Q4 = `maintain` 按「系统级」入列；Q5 = 增加 i18n 可发现性提示行。**过程登记（非静默）**：中断会话（2026-10-16 09:54–10:16）已完成全部代码改动并写入 `config/menu.yaml` 的「Q3/Q4 裁定」注释，但**未提交、未验证、未登记**；收尾会话（maintain on-demand）开工前发现「已提交 Review Log 记为待裁定 / 工作树注释声称已裁定」的冲突，主动向用户求证裁定来源，用户确认「是，此前已裁定，照此收尾」—— 冲突消解路径与求证时点一并留痕 | 2026-10-16 |

**待裁定项（评审时逐项裁定）**：

- **Q1 · `{project_id}` 占位符重命名**——建议 V1 不动：`{project_id}` 出现在 trace 等多处命令体，属 P30 白名单外的语义占位（agent 侧替换）；重命名收益低、波及面杂。
- **Q2 · `last_project` 内部命名**——建议不动：机器层状态（wizard 记录），不出现于任何用户面文案。
- **Q3 · workspace_excluded 归类边界**——`code-review` / `change-impact` / `proposal` / `chain` / `task` 是否也纳入（选定工作区后隐藏）或反向（无工作区时隐藏）：本批仅收编 7 个系统级目标，其余建议维持现状另行评估。
- **Q4 · maintain 归类确认**——maintain 兼具系统级属性与对工作区的巡检能力：本批按"系统级"入列（依据用户原始诉求"与项目无关的应隐藏"）；若评审认为选定工作区时应保留 maintain，移出即可（一行改动）。
- **Q5 · 菜单提示文案**——是否在 i18n 增加"已选定工作区时，系统级目标已隐藏（取消选择可恢复）"说明行（成本一行文案，收益 = 可发现性）。

---

## Implementation Record

### 批 1 · E1+E2（2026-10-15，部分批准后实施）

| 文件 | 变更 |
|---|---|
| `config/menu.yaml` | E1①：explore command_fields 置前增加 `["Workspace ID", false]` |
| `cli/commands/aic-explore.md` | E1②：Inputs 段后增 Workspace anchor 定位句（yaml 第一读取源 + 双向核验措辞，吸收评审输入）；修复 `**Output**` 段前缺失空行（48→51 行） |
| `skills/explore/SKILL.md` | E1③：「Check the context」节增锚定步骤（从 `workspaces/<Workspace ID>/` 执行 nearest-root 检查；yaml 含冻结 dev_branch 绑定为第一读取源；无容器时从 ai-system 根执行） |
| `templates/prompts/command.md` | E2①：Path Anchor 段后新增 `{{workspace_scope}}` 槽位 |
| `cli/services/prompt_builder.py` | E2②：新增 `_workspace_scope(context)`（标签键 Workspace ID/Project ID 或原始键 workspace/project 非空 → 英文 Workspace Scope 段，含冻结 dev_branch 提示；缺失 → 空串零回归）；`_build_command` 接线 |
| `cli/tests/test_prompt_builder.py` | E2③：4 例新增（容器选中渲染 / Workspace ID 标签键 / 原始键驱动 Scope 且不进 Inputs / 无容器零回归） |

**验证**：V1 test_prompt_builder 35/35 OK（含 4 新例）；V4 变异① 移除 explore 的 Workspace ID 声明 → Inputs 回退（G1 契约必要性证毕，MUTATION_OK，还原后 RESTORE_OK）；V5 repo-lint 0 blockers/0 errors、workflow-command-audit 0/0/0（explore 51 行 < 100）、path-audit=0、全量单测 1251 中仅 2 失败 = T-027.md 被并行会话回填所致（独立复跑 + mtime 证实与本次 6 文件 diff 无关）。check.py 由此报 1 error（非本批引入）。

**V3 端到端补验**（2026-10-15 晚，maintain on-demand · P90 专项；非交互 fallback 菜单驱动真实 CLI）：

| 路径 | 结果 |
|---|---|
| 向导选定容器 → `explore`（新键 `Workspace ID`） | `## Inputs` 含 `Workspace ID: 202610-public-security-storage-no-ai-parse-optimization`（auto-fill 证据）；Path Anchor 后出现 `# Workspace Scope` 段（锚定 `workspaces/<id>/` 含 worktrees/、workspace.yaml 第一读取源 + 冻结 dev_branch 提示 + 与实际 worktree/分支双向核验、"Stay within this scope" 纪律句）✅ |
| 向导选定容器 → `trace`（legacy 键 `Project ID`） | `## Inputs` 含 `Project ID: <同容器>`；body 同样出现 `# Workspace Scope` 段（fallback 键驱动成立）✅ |
| 无容器（EOF 直落） | `## Inputs` 为空、全文无 Scope 段（14 命令零回归）✅ |

V3 通过 = E1（字段契约 → auto-fill → Inputs）与 E2（Scope 渲染注入）在真实启动路径上闭环；V2 / V4② 随 E3 批实施后补验。

### 批 2 · E3+E4（2026-10-16，收尾会话实施）

代码由中断会话（09:54–10:16）完成，验证与登记由收尾会话补齐。

| 文件 | 变更 |
|---|---|
| `config/menu.yaml` | E3①：`workspace_required` 块后新增 `workspace_excluded`（commands 7 项 / workflows 空集）；E4①：`project_required` → `workspace_required`（含注释）、trace 与 `default_command_fields` 声明面 `Project ID` → `Workspace ID` |
| `cli/services/menu_config.py` | E3②：新增 accessor `workspace_excluded() -> (set, set)`；E4②：`project_required()` → `workspace_required()`（docstring 同步） |
| `cli/services/wizard/selection.py` | E3③：sections 段 + `其他流程` / `其他命令` 兜底段两侧对称过滤 + Q5 提示行（`excluded_hidden` 仅在 sections 段命中时置位——当前 7 项均登记于 sections，故覆盖完整）；E4③：调用点改名 + `hasattr` 兼容写法；E4⑤：文案 `system (no project)` → `system (no workspace)`、`AI 引导（无项目任务）` → `（无工作区任务）` |
| `cli/services/wizard/fields.py` | E4④：静默推导特判 `field == "Project ID"` → `field in ("Project ID", "Workspace ID")` |
| `cli/main.py` | 消费链双键兼容：`context.get("Workspace ID") or context.get("Project ID")` |
| `cli/services/chain_launcher.py` | 容器 id 注入键增补 `Workspace ID`（旧键保留，兼容至少一个版本） |
| `config/i18n/zh.yaml` | Q5：`menu.workspace_excluded_note`；E4⑥：`Project ID` field_note 标注为「旧键，消费兼容保留」 |
| `cli/commands/aic-trace.md` | E4⑥：Inputs 标签 `Project ID` → `Workspace ID`；仓库解析措辞对齐 yaml 第一读取源 + 双向核验 |
| `cli/tests/test_menu_config.py` | 配置层：accessor 改名适配 + `TestWorkspaceExcluded`（读取 / 两侧不相交不变量 / 缺省空集） |
| `cli/tests/test_prompt_builder.py` | E4 负例锁定：trace 已声明 `Workspace ID`，旧键 `Project ID` 成为未声明键应被滤除 |
| `cli/tests/test_wizard_target_filter.py`（新） | **V2 行为层**：真实 menu.yaml + registry + commands 清单驱动 `_select_target`，仅 mock `choose()`；12 例覆盖两侧矩阵、两侧不相交、「无目标两侧皆隐藏」永久丢失不变量、兜底段不泄漏、recency/推荐默认项不指向被隐藏目标、提示行来自 i18n 非硬编码 |

**验证（收尾会话实跑）**：

| 项 | 结果 |
|---|---|
| V2 | `test_wizard_target_filter` **12/12 OK**（真实生产配置，非夹具） |
| V3 端到端 | 真实 CLI fallback 驱动：选定 `202609-error-log-reduction` → 7 个系统级目标全部消失、Q5 提示行出现、开发主链 + trace 全可见；选 `system (no workspace)` → **恰好相反**，无提示行。E4 文案同步可见（`system (no workspace)` / `AI 引导（无工作区任务）`） |
| V4② 变异 | 3 处变异逐一被捕获：MUT1 禁用 sections 段过滤 → 4 例失败；MUT2 仅禁用兜底段过滤 → 2 例失败（证明兜底段断言有独立捕获力，非被 MUT1 顺带覆盖）；MUT3 禁用提示行 → 2 例失败。还原后 12/12 OK |
| V4 E4 变异 | trace 声明面回退 `Project ID` → `test_prompt_builder` 1 例失败；还原后 35/35 OK |
| V5 门禁 | `repo-lint` 0 blocker / 0 error / **209 WARN**（存量 Rule 2，与上期持平，+0）；`path-audit` 0 broken / 0 absolute-outside；`workflow-command-audit` 16 workflows + 14 commands **0-0-0**；全量单测 **1266 项，1264 OK**，仅 2 例失败 = T-027/T-028 轴标记（工作区侧并行会话回填，沿用既有留债，非本批引入）；`check.py` 唯一 error 同源 |

**过程中的两处自我纠正**（不留痕即为下一次误判的种子）：

1. 首版 recency 测试断言「未选定工作区时 recency 不得指向 `maintain`」—— **断言本身错误**：未选定工作区时 `maintain` 合法可见。真正的泄漏向量是反方向（未选定工作区时 recency 指向已被 `workspace_required` 隐藏的 `develop`，按 Enter 会落到菜单里不存在的选项）。已改为断言真实向量，并复用既有 `if key in targets` 守卫。
2. 首版断言「`workspace_excluded.workflows` 必须为空，否则推荐链会泄漏」—— **推理错误**：推荐项经 `targets.index(...)` 求默认下标，被过滤项抛 ValueError 后回落 0，不会泄漏。已替换为「推荐默认项下标必须落在可见范围内」的实测断言。

**残留术语债（不在 E4 §5 声明面内，未处理）**：内部注释与一条用户面 hook 文案仍用「无项目」—— `cli/services/command_hooks.py:232`（`无项目时请直接提供仓库路径/URL。`，用户面）、`config/intents.yaml` 头注释、`config/chains.yaml` 头注释、`selection.py:120/352/354/388`、`steps.py:100`、`output.py:194-195`、`chain_launcher.py:116`。工作流字段表 `workflows/README.md:105` 仍记 `Project ID` —— **该处准确**：E4 只切换命令侧声明面，工作流字段键未动。

**明确不做（V2，同批未动）**：`{project_id}` 占位符在 `workflows/` / `templates/` 的存量引用保持原样（Q1 裁定）；`last_project` 内部命名保持原样（Q2 裁定）。命令体内 `aic-trace.md` 的 `{project_id}` → `{workspace_id}` 属 E4⑥ 声明面同步，与既有 `aic-explore.md` / `aic-scan.md` 的 `{workspace_id}` 写法一致。
