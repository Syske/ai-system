# Registry Governance V1 — 立案前调研报告

- **日期**：2026-10-14
- **性质**：立案前**只读调研**（非提案；未预占 P 编号；未创建正式提案；未提交推送）
- **任务书**：Registry Governance V1 — AIC 注册表结构化治理与统一管理机制（§1–§10）
- **工作目录**：`~/ws/ai-workspace/ai-system`（WSL Ubuntu-24.04）
- **本报告落点**：`reports/assessments/REGISTRY-GOVERNANCE-V1-REPORT.md`（命名合规性见 §1.4）

证据标注约定（全文适用）：

- **事实** = 有直接证据（路径 / 行号 / 命令输出 / Git 对象）；**推论** = 由已列事实推导；**建议** = 候选设计；**未知** = 尚未核实。
- 消费者认定一律要求调用点证据（文件:行号）；"搜索未发现"统一标注为"尚未发现证据"，不等于"确定不存在"。

---

## 1. 执行范围与仓库状态

### 1.1 只读边界（任务书 §7）与遵守结果

禁止项（逐字执行）：未创建正式 Registry Governance 提案；未修改 `PROPOSALS.md` / `README.md` / 任何索引；未修改生产配置 / Schema / Registry / 消费者代码；未引入依赖 / 数据库 / 新服务；未修改 Issue Registry；未重解冻结的 Gate Runtime V1；未创建 P 编号；未执行未经确认的修复或格式化；未提交 / 推送 / 重写历史。

允许项实际执行：仓库文件与 Git 历史只读读取；不修改工作树的只读命令（git log / show / grep / sed / stat）；`tools/proposal-audit.py` 复跑（只读审计）；唯一创建物 = 本报告文件。

### 1.2 仓库状态（事实 · 调研时点）

- HEAD = `99b1e0f`（`git rev-parse --short HEAD`）；最近两提交均为 P88（`99b1e0f` 实施 2026-10-14 13:34:58 +0800；`4b309d4` 立项），**领先 origin/main 2 个提交，均未推送**。
- `core.hooksPath = .githooks`（`git config core.hooksPath`）；**无服务端 CI**：`.github/`、`.gitlab-ci.yml`、`.gitea` 均不存在（`ls` 实测空）。
- **工作树存在过一处非本调研产生的未提交修改（后于调研期间消失——双观测）**（事实）：首次观测 `git status --porcelain` 显示 ` M templates/runtime/runtime-verify.md`（第 55 行 `Provided by Dev Setup Runtime:` → `Provided by Diagnostic Log Runtime:`；文件 mtime `2026-10-14 13:53:58 +0800`，晚于 99b1e0f 提交时刻 13:34:58）；约半小时后复查：该修改**已消失**（`git diff` 为空、文件与 HEAD 一致），且**无新提交**（HEAD 仍 `99b1e0f`）——即被外部（并行会话/用户）写入后又撤销，除了本报告的记录外**无痕**。**本调研未触碰该文件**；该并发写现象列入 §12 待裁定 Q7 与 §7 案例 #9。
- 除上述外工作树干净（`git status --porcelain` 仅一行 ` M`）。

### 1.3 调研方法与盘面复用

- 事实核查基于当前工作树真实文件；P88 收尾核查盘面复跑：`python3 tools/proposal-audit.py` → 0 ERROR / 0 WARN，13 条 Proposed 提案，4 条 open action items，3 条 open issues（`reports/ISSUES.md`：ISSUE-20261014-01/02/03 全 open）。**退出码更正（2026-10-14 Q8 收尾）**：早期"退出码 0"读数为捕获层伪值——上述 leftover 盘面恒使真实退出码为 1（§14.3-#2）。
- 任务书 §8/§9/§10 原文从会话记录提取核对（`node` 只读读取本会话 JSONL），确保报告结构与完成标准逐项对应。

### 1.4 报告命名与登记的规则核实（事实）

- 任务书候选名 `REGISTRY-GOVERNANCE-V1-RESEARCH.md` **不合规**：`tools/checks/reports_scope.py:42-62` 的允许清单（proposal-policy §6.1 固化）中 assessments 关键词为 `(ASSESSMENT|REVIEW|DIAGNOSIS|ANALYSIS|REEVALUATION|OPTIMIZATION|REPORT|HANDOVER)`（:50-53），`RESEARCH` 不在其列 → `_category()`（:75-80）返回 None → S1 检查（:152-160）报 ERROR。即任务书 §8"若规则不允许新增该文件"的分支条件成立。
- 合规替代名 `REGISTRY-GOVERNANCE-V1-REPORT.md`（含 `REPORT`，命中 assessments）→ 本报告采用；`reports_scope` 对该名的判定为"允许创建"（推论，依据 :42-62 正则逐条比对）。
- 登记纪律冲突：`reports/README.md:7`"新报告入目录即登记" vs 本轮 §7"禁改任何索引"→ **本轮选择不登记**（§7 是任务书显式约束，优先级更高）；`proposal-policy §6` Rule 4（:194-196）规定未登记报告 → `proposal-audit` **WARN**（非 ERROR）——如实记录于 §14，后续维护轮按 §12 Q8 裁定补登记。

---

## 2. 适用的治理规则及其证据

| 规则 | 位置（证据） | 与本调研的关系 |
|---|---|---|
| JIT 加载纪律（AIR:291 相关） | `governance/AI_OPERATING_RULES.md:293-296`："Load trigger: before recording anything, JIT-load the matching policy — proposals: proposal-policy.md + OPERATIONS.md §12; issues: issue-policy.md (once, only at that moment; never into runtime-base as a resident dependency)" | 本轮加载提案/议题规则的确切出处；也解释了"为何注册表治理不应以常驻依赖方式加载" |
| proposal-policy §1 必需模板 | `governance/policies/proposal-policy.md:6-43`（模板 §1–§7 + Review Log + Implementation Record） | 正式立项时的结构要求 |
| proposal-policy §1.2 外部实践强制 | 同文件 `:79` 起（"**MANDATORY**"；§3 步 2 复述：采纳+出处 / 不采纳+理由 / 落到本系统哪一环） | 本报告 §8 直接服务该步 |
| proposal-policy §2 生命周期 | 同文件 `:123-137`（Proposed→Approved→Implemented / Rejected / Archived；Status 与 Review Log 门禁一致性） | 状态机边界 |
| proposal-policy §3 流程 | 同文件 `:138-158`（8 步；步 6 指向 OPERATIONS §12；步 8 每维护轮跑 proposal-audit） | 立案后路径 |
| proposal-policy §6 报告登记纪律 | 同文件 `:180-200`（Rule 3：索引文件自身不登记；Rule 4：未登记 → WARN） | §1.4 偏差依据 |
| OPERATIONS §12 Change Management | `OPERATIONS.md:668` 起（Analyze → Propose → Review → Approve → Implement → Validate） | 变更管理总规程 |
| Repository First | `governance/REPOSITORY_FIRST.md:1`；`AI_OPERATING_RULES.md:17` 索引 | 调研方法（先查仓库再断言） |
| 编号规则 | 取下一空闲编号；先例：`reports/README.md:113` P81 行"含 P80 编号预留说明"。**实测 `reports/P89*` 不存在（空闲）**；本轮未预占 | 立案时才分配 |
| P88 Issue Capture 边界 | `governance/policies/issue-policy.md`（10 字段 Record Contract、status×disposition 正交、边界表）；`reports/proposals/P88-ISSUES-MECHANISM.md:38` | 本调研不触碰 Issue Registry（§11 边界再述） |

**执行前核对结论**（对应 §9 清单前两项）：AIR 立案规则已加载（上表第 1 行）；提案索引与编号规则已核实（`reports/PROPOSALS.md` 头部 + README 索引 + P89 空闲实测），**未分配新编号**。

---

## 3. 注册表清单（基于真实文件）

**收录判据**（事实→推论链）：一个数据源入选"真注册表"须满足至少一条——①有机器消费者（调用点 file:line 证据）；②受门禁/审计校验；③是 AI/人工流程的强制登记点（如提案索引）。三者皆无者不收录；**不为扩大治理范围把普通配置文件归为注册表**。

### 3.1 表 A — `config/` 机器消费型注册表

| # | 名称（路径） | 格式 | 结构定义（SSOT） | 主要消费者（证据） | 校验入口 | 变更方式 | 保护机制 | 置信度 |
|---|---|---|---|---|---|---|---|---|
| A1 | `config/workflow-registry.yaml` | YAML：`version` + `workflows`（名称→绑定文件映射，16 个） | 文件自身 + 脚手架模板（`tools/workflow-scaffold.py:11,189-190`） | `cli/services/prompt_builder.py:107-118`（查表→加载绑定）；`cli/services/wizard/selection.py:165`；`cli/services/menu_config.py:212`；`tools/checks/reports_scope.py:69` | `tools/checks/workflow.py` check_registry；`tools/checks/menu.py` check_menu | 直接编辑 / `workflow-scaffold.py` 生成 | P72（`config` 整目录，`missing: error`） | 高 |
| A2 | `config/workflows/<name>.yaml` ×16 绑定 + `bugfix-modes.yaml`（特例：模式注册表，非绑定） | YAML：`version/name/workflow/runtime` | `tools/checks/phase_contract.py:201-203` 注释："authoritative source is config/workflows/<name>.yaml" | `prompt_builder._build_workflow`（:112-118）；`phase_contract.py:204-214` | check_registry（`## Runtime` 声明 vs 绑定）；`bugfix_modes.py`（409 行全量校验，全仓最严） | `workflow-scaffold.py` / 直接编辑 | P72 | 高 |
| A3 | `config/main-chain-capabilities.yaml` | YAML：`capabilities:`（外部技能）+ `gates.develop:`（4 gate）双职 | gates 段：Gate Execution Contract V1（P79 附四/附八，冻结文本在报告内） | `tools/gate-runner.py:94`（load_registry）；`cli/services/main_chain_caps.py`（capabilities 段，缺失静默 `[]`） | `cli/tests/test_gate_registry_alignment.py`（13 例：`supports_json ⟺ --json` 等） | 直接编辑 | P72 | 高 |
| A4 | `config/menu.yaml` | YAML：`locale` / menu 树 / `command_fields` / 引用声明 | 文件头部；:14 声明 workflows/README 为主链拓扑来源 | `cli/services/menu_config.py:18-24`；`cli/utils/menu/base.py:34`；`cli/services/prompt_builder.py:549` | `tools/checks/menu.py` check_menu + check_wizard_dry_run | 直接编辑 | P72 | 高 |
| A5 | `config/i18n/zh.yaml`（唯一 locale 文件） | YAML：键树（含 `input_labels`） | 无独立 SSOT（词条约定） | **3 处独立解析（重复解析实证）**：`menu_config.py:49`；`menu/base.py:19,46`；`prompt_builder.py:797-802` | check_menu（i18n 交叉引用校验） | 直接编辑 | P72 | 高 |
| A6 | `config/skill-groups.yaml` | YAML：`skill_roots`（core/extensions）+ `groups` + `tasks` | 文件头部注释 | `menu_config.py:286-330`；`cli/services/skill_launcher.py:69` | 尚未发现专项校验（§5 层 3 的缺口实证） | 直接编辑 | P72 | 高（消费者）/ 缺校验=事实 |
| A7 | `config/chains.yaml` | YAML：`version` + 链列表（场景→有序块链；块 type ∈ workflow/command/skill） | 文件头部注释（语义完整） | `cli/services/chain.py:17-30`（load_chains；缺失→`[]`）；`chain_launcher.py:56,93` | 尚未发现专项校验 | 直接编辑（+AI 按 `.aic-state` 的 `ai_chains` 演进） | P72 | 高 |
| A8 | `config/intents.yaml` | YAML：`version` + intents 列表（头部含字段 Schema 注释：name/label/icon/commands/prompt/builtin） | 文件头部注释（自述 Schema） | `cli/services/wizard/intake.py:25-34`（builtin 加载；AI 新建走另一路） | 尚未发现专项校验 | 直接编辑 + AI 维护 | P72 | 高 |
| A9 | `config/providers.yaml` | YAML：provider 列表 | 文件头部 | `menu_config.py:26`（provider_config）；wizard 供应商选择 | 尚未发现专项校验 | 直接编辑 | P72 | 中（消费者链条未全展开） |
| A10 | `config/branch-formats.yaml` | YAML：格式串集合 | 格式串契约（手写格式串必须解析返回 None） | 运行时分支解析器；`tools/checks/workflow.py` check_branch_parser | check_branch_parser（预设样例 plain/ipd + 手写格式串） | 直接编辑 | P72 | 高 |
| A11 | `config/protected-paths.yaml` | YAML：`version/classes/regression/not_protected` | 文件头部注释（`missing: error|warn` 语义） | `tools/checks/protected_paths.py`（唯一机器消费者） | protected_paths 自证（清单缺失即 warn） | 直接编辑 | **自身即保护机制清单**（元级）；P72 | 高 |

### 3.2 表 B — 索引 / 声明型注册表

| # | 名称（路径） | 格式 | 结构定义（SSOT） | 消费者（证据） | 校验入口 | 变更方式 | 保护机制 | 置信度 |
|---|---|---|---|---|---|---|---|---|
| B1 | `rfc/README.md`（RFC 4 + ADR 9 索引表） | Markdown 表 | 表头约定 | `tools/checks/adr.py`（全文件 93 行） | adr 检查 | 手工编辑 | P72（`rfc` 在 ai-system-body） | 高 |
| B2 | `reports/PROPOSALS.md` | Markdown 表（状态/主题/创建/文件） | `proposal-policy §2`（:123-137） | `tools/proposal-audit.py`（状态一致性 + 存续校验） | proposal-audit | 手工（新增/状态同步） | P72（`reports`） | 高 |
| B3 | `reports/ISSUES.md` | Markdown 记录（10 字段 Record Contract） | `governance/policies/issue-policy.md` | `proposal-audit.py` `scan_issues`（P88 新增计数；`--json` 增 `issues` 键） | proposal-audit（计数）；字段合规靠契约纪律 | AI 附条件自动登记（P88 裁定③） | P72 | 高 |
| B4 | `reports/README.md` | Markdown 分类表 | `proposal-policy §6`（:180-200） | proposal-audit（未登记 → WARN 的反向校验） | proposal-audit | 手工（"入目录即登记"，:7） | P72 | 高 |
| B5 | `tools/README.md` | Markdown 工具表 | "每个 `tools/*.py` 必须登记" | `tools/checks/misc.py:274-299` check_tools_readme（**ERROR** 级） | check_tools_readme | 手工（+门禁强制） | P72（`tools`） | 高 |
| B6 | `skills/README.md`（Workflow-Bound 17 / On-Demand 22） | Markdown 手动索引 | 无机器 SSOT | **无代码消费者（grep 零命中）** | 无 | 手工 | P72（`skills`） | 高（"无消费者"本身是测得事实） |
| B7 | `workflows/README.md`（声明"主链拓扑唯一来源"） | Markdown 声明 | 自述 | 无代码消费者；`menu.yaml:14` 引用其声明；**机器实际按各 workflow 的 `## Next` 节**（`tools/checks/workflow.py` check_next_sections + wizard）→ **声明与机器错位候选**（推论） | check_next_sections（校验的是 workflow 文件，不是本表） | 手工 | P72（`workflows`） | 高 |
| B8 | `cli/commands/aic-*.md`（目录约定） | 文件枚举 | 命名约定 `aic-<name>.md` | `tools/checks/menu.py` check_menu（command 条目须有对应命令文件） | check_menu | 新增/改名文件 | P72 | 高 |

### 3.3 分类排除（明确不作为注册表治理对象）

- **普通配置文件**（工具参数，非登记/枚举载体）：`config/ui.yaml`、`config/comment-lint.yaml`；`config/environments/`（模板目录——P87 实证其 `context.yaml` **从不存在**，属"声明状态与文件系统不符"的既有案例，见 §7-4）。
- **运行时数据**：`config/maintenance.yaml`（运维记录；P60 事故主体）、`workspaces/.aic-state.yaml`（wizard 写：projects/bootstrap/`projectless_usage`/`ai_usage`/`ai_intents`/`ai_chains`）、`outputs/`、`logs/`、`metrics/`（后两者在仓库外工作区层，P72）。
- **静态目录索引**：`skills/` 目录本身（定义在 `tools/skill_index.py`："技能 = 含 SKILL.md 的目录，递归展开容器"；R1 曾修复三工具口径分裂 33 vs 32）。
- **仅同格式误认**：**未发现**。所有 `config/` 下 YAML 均有明确归属（注册表 / 参数 / 运行时），不存在"格式像注册表但无任何消费者"的对象（事实，基于 A1–A11 的消费者遍历）。

**汇总**（事实）：真注册表 **19 项** = 表 A 11 项（其中 A2 含 17 个文件） + 表 B 8 项；普通配置 3 项、运行时数据 5 类、静态目录索引 1 项。

---

## 4. 注册表—消费者依赖关系（任务书 §3.2 六问）

**方法论**（事实）：消费者认定要求调用点证据；**仅凭文件名或文档陈述不认定消费者**——反例：`skills/README.md`、`workflows/README.md` 均有"索引/唯一来源"的自述，但 grep 全仓无任何代码读取它们（见 R13 行），故其"消费者"仅为人类流程，不构成机器依赖。六问覆盖：谁读 / 直接还是经适配层 / 重复解析 / 缺失与非法行为 / 变更影响 / 绕过路径。

| # | 注册表 | 谁读（调用点证据） | 通道 | 缺失 / 非法行为（实测或窗口内证据） | 重复解析 | 变更影响与绕过路径 |
|---|---|---|---|---|---|---|
| R1 | `workflow-registry.yaml` | `prompt_builder.py:107-118`；`wizard/selection.py:165`；`reports_scope.py:69`（经 `_workflow_names` 适配） | 直接读 ×2 + 适配 ×1 | 窗口内未见显式容错（未穷举 → §6 未知项） | 无 | 影响无工具（§5-7）；绕过 = 直接编辑 YAML（唯一变更路径，无写入 API） |
| R2 | `config/workflows/*.yaml` 绑定 | `_build_workflow`（prompt_builder.py:112-118）；`phase_contract.py:204-214` | 直接读 | 同上 | 无（两处读取为**交叉校验**：check_registry 比对 `## Runtime` 声明，非重复解析） | 同上 |
| R3 | `main-chain-capabilities.yaml` | `gate-runner.py:94`（直接）；`main_chain_caps.py`（适配层） | 直接 + 适配 | **capabilities 段缺失 → 静默返回 `[]`**（事实）；gates 段缺失行为未实测（未知） | 无 | 影响无工具；gates 段是 P79 冻结契约对象（改动的评审门槛高） |
| R4 | `menu.yaml` | `menu_config.py:18-24`；`menu/base.py:34`；`prompt_builder.py:549` | 直接读 ×3 | **`MenuConfig._load` 吞所有异常 → `{}`**（menu_config.py:33-37，fail-silent 实证） | **3 处读取** | 影响无工具 |
| R5 | `i18n/zh.yaml` | `menu_config.py:49`；`menu/base.py:19,46`；`prompt_builder.py:797-802` | 直接读 ×3 | menu_config 吞异常 → `{}`；prompt_builder 窗口内无容错 | **3 处独立解析（重复解析实证）** | 影响无工具；新增词条需 3 处口径同步（无校验） |
| R6 | `skill-groups.yaml` | `menu_config.py:286-330`；`skill_launcher.py:69` | 直接读 | 未实测（未知） | 无 | 影响无工具 |
| R7 | `chains.yaml` / `intents.yaml` | `chain.py:17-30`（load_chains）；`wizard/intake.py:25-34` | 直接读 | **缺失 → `[]` / 空意图列表**（事实；chain_launcher.py:56 仅提示文案） | 无 | 影响无工具 |
| R8 | `branch-formats.yaml` | 运行时分支解析器 + `checks/workflow.py` check_branch_parser | 直接读 | 解析器**回退默认、不抛异常**（check_branch_parser 契约即为此而设） | 无 | 影响无工具 |
| R9 | `protected-paths.yaml` | `checks/protected_paths.py`（唯一机器消费者） | 直接读 | 清单缺失 → warn skip（`check_protected_paths` 首段） | 无 | **仅事后发现、无法阻止命令本身**（docstring 自述："诚实边界"）；绕过 = 直接删文件（构建期与运行期均无拦截） |
| R10 | `rfc/README.md` | `checks/adr.py` | 直接读 | 未实测（未知） | 无 | 影响无工具 |
| R11 | `PROPOSALS.md` / `ISSUES.md` / `reports/README.md` | `proposal-audit.py`（状态一致性 / scan_issues 计数 / 未登记 WARN） | 直接读 | 审计容错未穷举（未知） | 无 | 审计为报告层非阻断；绕过 = 不跑 audit |
| R12 | `tools/README.md` | `checks/misc.py:274-299` check_tools_readme | 直接读 | **未登记 → ERROR**（事实，正向强制例） | 无 | 门禁强制（check.py 人工触达前有效） |
| R13 | `skills/README.md` / `workflows/README.md` | **无代码消费者（grep 零命中）；`menu.yaml:14` 引用 workflows/README 的"唯一来源"声明（声明级引用）** | 声明级 | — | — | 手工索引漂移风险——P88 E5 已实证同类（`reports/README.md` 行文字滞后于代码事实，见 §7-5） |
| R14 | `.aic-state.yaml`（运行时数据对照，非注册表） | `cli/services/state_store.py`；wizard | 直接读 | **损坏 → fail-loud WARN 到 stderr**（state_store.py:1-81） | 无 | 写入经 `save_yaml`——**非原子**（§5-9）；同类丢失更新窗口见 maintenance M2 |

**三个横向发现**（推论，基于上表）：

1. **"门禁严、运行松"分裂**：门禁读 YAML 用严格模式（`checks/config_yaml.py:25-42` `strict_load`，明言"deliberately does NOT reuse base.load_yaml, which swallows parse errors"），而**消费侧大面积 fail-silent**（R3/R4/R5/R7——静默 `[]` / `{}`）。同一份配置，门禁能看到的问题运行时不报。
2. **重复解析实证**：i18n 3 处、menu.yaml 3 处独立加载——口径同步靠人工纪律，且三处容错行为不一致（吞异常 vs 无容错）。
3. **变更影响无工具**：没有任何工具能回答"改 X 会坏什么"——本表是**人工建立**的（这本身即为 §5-7"影响检查缺失"的证据）。

---

## 5. 现有校验与保护能力矩阵（任务书 §3.3 · 12 层 × 四态）

四态标注：**已有且有证据** / **部分具备** / **尚未发现证据**（≠确定不存在）/ **已确认缺失**。

| # | 校验层 | 状态 | 证据与边界 |
|---|---|---|---|
| 1 | 语法解析 | **部分具备** | `checks/config_yaml.py:25-75`：`config/**/*.yaml` 严格 fail-loud（含 line/column；覆盖"top level must be mapping"）。边界：仅 `config/`；②消费侧大面积吞错（§4 横向①）；③Markdown 型注册表（B1–B7）无语法层需求 |
| 2 | Schema（结构契约） | **已确认缺失（通用机制）**；手写局部存在 | `grep -rn 'jsonschema'` 于 `cli/ tools/` **零命中**；全仓无 `$schema` 文件。等价物为手写校验：`checks/menu.py`（kind/command_fields/comman 文件）、`bugfix_modes.py`（modes 结构）、`issue-policy.md` 10 字段（**无机器校验器**，靠契约纪律） |
| 3 | 语义 | **部分具备** | `bugfix_modes.py`（parser 契约静态解析返回注解；MR 契约）；`check_branch_parser`（手写格式串必须返回 None）；`check_frontmatter_consistency`。覆盖面窄且逐注册表手写 |
| 4 | 唯一性 | **部分具备** | `checks/menu.py` 重复条目检测；提案编号唯一性隐含于文件命名 + audit。**YAML 重复键未检测**（PyYAML 默认后键覆盖）——**尚未发现证据**，未穷举 |
| 5 | 跨注册表引用 | **部分具备（相对最强层）** | `menu.py`：i18n 交叉引用 / command 须有 `aic-*.md` / workflow 须在 registry / command_fields 须有命令文件；`bugfix_modes.py` phases 并集（R4）；`adr.py`；`reports_scope.py:68-105`（workflow 名反查） |
| 6 | 消费者兼容 | **尚未发现证据（唯一单点先例）** | 全仓唯一先例 = `cli/tests/test_gate_registry_alignment.py`（13 例：`supports_json ⟺ --json`、enabled 必须有契约、未登记工具即失败）——针对 Gate Registry **单点**，无通用机制 |
| 7 | 影响检查 | **已确认缺失** | 无任何"谁消费 X"工具；§4 消费者表为人工建立；无反向索引 |
| 8 | 变更前校验（preflight） | **已确认缺失** | 校验发生在**提交点**（pre-commit hook）与**人工门禁点**（check.py）；无变更前探针。P85 `preflight` 概念仅 Proposal（未实施）。强制点 ≠ 变更点：编辑注册表文件的瞬间无任何反馈 |
| 9 | 原子写入 / 并发 | **已确认缺失** | `cli/utils/yaml.py:29` `save_yaml` = `open("w")` 直写；生产代码无 `os.replace` / `NamedTemporaryFile`（grep 命中仅 tests）；无文件锁（`fcntl/flock/filelock` 零命中；`msvcrt` 仅键盘输入 `cli/utils/menu/keys.py`）；同类丢失更新窗口 = maintenance M2（§7-8） |
| 10 | 删除覆盖保护 | **部分具备（事后 · 清单内）** | `protected_paths.py` 四检测：清单 `missing` 强度（warn/error）/ git 删除或重命名 → error / 回归信号 → warn / 非 git → warn。边界：**"只能事后发现，无法阻止命令本身"**（docstring 自述）；保护面 = 清单 `ai-system-body` 8 条 + 机器 3 条（`config/protected-paths.yaml` `classes`）；**键级删除无检测**（如 registry 中删一个 workflow 条目，门禁无感） |
| 11 | 审计 | **部分具备（非阻断）** | `proposal-audit.py`（提案状态一致性 / 未关闭 action items / issues 计数）；git 历史；诊断日志。均为报告层，不阻断 |
| 12 | CI / Runtime 防绕过 | **部分具备（薄）** | **无服务端 CI**（`.github/`、`.gitlab-ci.yml`、`.gitea` 均不存在——`ls` 实测）；仅 `.githooks/pre-commit` shim → `tools/pre_commit_gate.py`（`core.hooksPath=.githooks`），且 `--no-verify` 逃逸已文档化；check.py 依赖人工纪律（"check.py 人工触达前有效"）。**强制点在提交，变更点在编辑——两者之间无拦截** |

**覆盖速览**（推论）：覆盖率最高 = `menu.yaml` / `workflow-registry.yaml` / `bugfix-modes.yaml`（语法+语义+交叉引用+部分唯一性）；最低 = `chains.yaml` / `intents.yaml` / `skill-groups.yaml` / `providers.yaml`（仅"能解析"级，语义/引用基本空缺）；索引型（B1–B8）靠 `adr.py` / `proposal-audit` / `check_tools_readme` / `check_menu` 局部点名。

---

## 6. 已证实缺口、部分证实事项与未知项

### 6.1 已证实缺口（有直接证据）

| # | 缺口 | 证据 |
|---|---|---|
| G1 | **影响检查缺失**：无工具回答"改 X 坏什么" | §4 表人工建立；§5-7 |
| G2 | **变更前校验缺失**：校验点≠变更点；编辑即生效 | §5-8；pre-commit 唯一拦截点可 `--no-verify` |
| G3 | **原子写入/并发控制缺失** | `cli/utils/yaml.py:29`；grep 零命中；M2 丢update 窗口（§7-8） |
| G4 | **消费者兼容机制缺失**（唯一单点先例） | §5-6；`test_gate_registry_alignment.py` |
| G5 | **无 CI 防绕过**：唯一自动拦截在提交点且可绕过 | §5-12；`ls` 实测无 CI 配置 |
| G6 | **消费者 fail-silent 面**：门禁 fail-loud vs 运行时静默回退 | R3/R4/R5/R7（静默 `[]`/`{}`）；`config_yaml.py` docstring 自述分裂 |

### 6.2 部分证实事项

| # | 事项 | 已证实部分 / 未覆盖部分 |
|---|---|---|
| P1 | Schema 层"手写局部 exist" | menu/bugfix 等 4 处手写校验已证实；无通用机制；**未穷举**是否有更多局部校验 |
| P2 | 删除保护"仅事后 + 仅清单项" | 四检测逻辑已读实；**键级删除**、清单外注册表删除均无覆盖 |
| P3 | 审计"非阻断" | proposal-audit 已在维护轮执行；leftover/open items 为 WARN 级、check.py 可 PASS，无阻断路径；容量/漂移容忍度未定（EXIT 读数更正见 §14.3-#2） |

### 6.3 未知 / 未核实（不得以猜测补齐）

| # | 未知项 | 说明与需要的动作 |
|---|---|---|
| U1 | R1/R2 缺失行为 | `prompt_builder.py:107-118` 窗口内未见容错；未实测 registry/绑定文件缺失时的行为 |
| U2 | YAML 重复键系统性风险 | PyYAML 默认后键覆盖；全仓未扫描重复键实例 |
| U3 | `adr.py` / `proposal-audit.py` 对畸形输入的容错 | 未穷举 |
| U4 | `skills/README.md` 手动索引漂移程度 | 未与 `skill_index.py` 全量对照（量化漂移数） |
| U5 | 外部：K8s 乐观并发（resourceVersion/409） | 两次抓取官方页仅得导航内容，**未取得可引用一手证据** → 不作为论证依据（§8 标注） |
| U6 | 各注册表"非法值"行为全量 | 仅抽样（如 menu 吞异常）；未逐注册表穷举 |

---

## 7. 真实失效案例及当前状态（任务书 §3.4 七类）

判定纪律（事实）：**已修问题不当当前缺陷**——下表"修复状态"列区分 `已修（commit/证据）` 与 `未修（持续）`；"能否支撑必要性"仅基于**剩余结构性风险**评估。

| # | 案例（分类） | 来源（证据） | 影响 | 修复状态 | 剩余结构性风险 | 支撑必要性 |
|---|---|---|---|---|---|---|
| 1 | **fail-open 静默通过**：workflow registry 缺键时 `ROOT / "" == ROOT`（目录）恒存在 → 校验静默过 | `tools/checks/workflow.py` check_registry 修复注释 | 校验形同虚设 | **已修** | 同类模式（"恒真式校验"）无系统性排查工具 | 支撑（G1/G6） |
| 2 | **fail-open**：hidden registry 原实现完全不校验（悬空条目静默失效） | `tools/checks/menu.py` check_hidden_registry 修复注释（R4） | 隐藏机制可静默失效 | **已修** | 同上 | 支撑 |
| 3 | **fail-open**：bugfix_modes 原"活探针"恒 None 死代码 + 门禁期间执行 provider 代码 | `tools/checks/bugfix_modes.py`（T5：改静态解析返回注解） | 校验恒过 + 门禁副作用 | **已修** | 同类"探针式校验"无排查工具 | 支撑 |
| 4 | **fail-open**：畸形 `maintenance.yaml` 可提交且 exit 0（P60） | `tools/checks/config_yaml.py:3-9` docstring（"a malformed config file was committable with no gate signal"） | 消费方回退默认，错误延迟暴露 | **已修**（config_yaml fail-loud） | 仅 `config/`；消费者仍静默（R3–R5/R7） | 支撑（G6） |
| 5 | **口径分裂**：技能计数三工具 33 vs 32；repo-lint 整棵跳过 `architecture/` 下 7 技能 | `tools/skill_index.py`（R1 记录） | 统计与 lint 覆盖失真 | **已修**（建立单一来源） | 其余工具是否全切换到单一来源——未核实（U 类） | 支撑（兼容性 G4） |
| 6 | **孤儿键 / 死注册表**：`workflow-registry default: bootstrap`（P87 N1 删）；`routing/ai-routing.yaml` 重复注册表（已归档）；`bootstrap.status` 孤儿字段（P87 §5.5 退役注记） | 对应提案行 | 死配置误导消费者 | **已修/已归档** | "注册表内条目是否存在消费者"无机器检测（G1 的键级形态） | 支撑（G1） |
| 7 | **声明与事实矛盾**：8 处 runtime 声明 "Provided by Bootstrap Runtime"（实测 5/6 职责由代码承担） | P87（`b6f8525` C1–C3 门禁；README:120） | 文档层误导 | **已修**（新 3 条门禁） | 归属类声明仅此一处被门禁化；同类声明（`workflows/README.md` 唯一来源）未门禁化 | 支撑（G1） |
| 8 | **声明与事实矛盾**：runtime-develop 引用 `--report-only`（模板已无）；P79 README 行两处"未修/未处理"文字滞后于 `0ef9477`；P84 双行粘滞 | `git show 99b1e0f`（3 处行变更：P79 行改 + 陈旧重复 P84 行替换为从未登记的 P78 行）；`git show 99b1e0f^:reports/README.md:112`（原文"**未修**……待单独裁定"/"**未处理（受保护路径，需单独确认）**"） | 索引与代码事实相反；P78 此前在索引中**无行** | **已修**（`99b1e0f`，2026-10-14） | "记录层滞后"无机器检测（readme 行文字 vs git 事实） | 支撑（G1/G3 索引类） |
| 9 | **并发写现象**（调研期间双观测）：`templates/runtime/runtime-verify.md:55` 修改（`Dev Setup Runtime` → `Diagnostic Log Runtime`，mtime 13:53:58）出现后**又被外部撤销**（无新提交、`git diff` 为空） | `git status --porcelain`（两次观测）+ mtime | 未知（并行会话在途试改/回滚） | **现象未澄清**（§12 Q7）；仓库层**零痕迹**（无提交、无审计记录） | 并行会话对治理盘面的干扰（M2 同族）；**变更-撤销全过程无任何门禁/审计留痕** | 支撑（G3/并发 + 审计盲区） |
| 10 | **引用不存在目标**：P76 G1（bugfix Phase 6 Invoke 指向不存在 skill）；P66/P57 契约字段字面量 `Branch` vs 实际 `Branch Mapping`（从未生效） | README:123 / :136；`git show` 系列 | 文档承诺无实现 | **记录在案（提案层，未实施）** | "文档承诺 → 机器校验"的转换仍靠个案推进 | 支撑（G1） |
| 11 | **约束无执行载体**：P40 字母开头规则写进提案文档 → 16 变更集 **6 违规**（含在用的 `202610-public-security-storage-…`） | P85（README:118）；裁定"新建阻断 / 存量告警" | 规则事实失效 | **裁定已定 · 未实施**（P85 Proposed） | 同类"文档级规则"存量未普查 | 支撑（G1/G2） |
| 12 | **约束无执行载体**：P74 S1 第三方业务报告进入 `reports/` 且完成索引，**无门禁察觉** | `tools/checks/reports_scope.py:6-11` docstring（原文记录） | 报告域被污染 | **已修**（reports_scope 三道 S1–S3） | —（修复较完整，保留为范式案例） | 支撑（范式） |
| 13 | **发布覆盖缺口**：release 退出条件只管"发布包内容"，不管"变更集完备性"（T-021/T-023 无 review/verify 报告） | P83（README:115） | 发布质量缺口 | **Proposed**（未实施；前置：豁免卡机器识别未定义） | "目录非空即过"曾被显式否决（P79 假阳性教训） | 支撑（G1 场景化） |
| 14 | **并发丢失更新**：maintenance.yaml 并发写窗口（save_yaml 非原子） | maintenance M2（勘误 `d1e2695`/`71c3840`） | 状态丢失 | **已勘误**（溯源）/ **结构性风险持续**（无锁、无原子写） | G3；多 AI 会话并行是常驻环境（本仓先例） | 支撑（G3） |

**考古结论**（推论）：14 个案例中，**11 个为"声明/校验存在但无实际执行力或与实际相反"**（fail-open、口径分裂、声明矛盾、无载体、引用不存在）——这正是注册表治理的**核心病理**：不是"没有校验"，而是"校验的强制点不在变更点上"；**2 个为并发/原子性**；**1 个为记录层滞后**。已修案例的**修复模式高度一致**：把声明转为机器断言（C1–C3 门禁、reports_scope、skill_index 单一来源、Registry Alignment 测试）——为候选方案提供本仓内部先例。

---

## 8. 外部成熟实践及其适用性（任务书 §4；采纳 + 出处 / 不采纳 + 理由 / 映射三部分）

获取方式（事实）：2026-10-14 通过 WebSearch/WebFetch 直连官方文档；下方仅列**当次抓取可核**的陈述；未能取证项进"待核实"。

### 8.1 JSON Schema —— 契约与数据分离、`$schema` 声明方言

- **来源**：https://json-schema.org/understanding-json-schema/basics （官方）。
- **事实（原文要点）**：`$schema` 关键字用于 "declare which version of the JSON Schema specification the schema is written to"；schema 独立于实例数据，验证器据 schema 对数据 accept/reject。
- **采纳**：①契约独立表达（注册表结构定义可独立于注册表文件维护）；②"声明遵守哪一版契约"的思想（本仓等价物：注册表头部声明 Record Contract 版本）。
- **不采纳**：引入 JSON Schema 全套/依赖。理由：19 项注册表中 8 项是 Markdown 索引；YAML 结构各异；`check.py` 维持零第三方依赖的既有纪律（事实：checks 全为手写 py）；全量 schema 化改动规模与收益不成比例。
- **映射**：§5 层 2（Schema）——候选 = 每类注册表的最小 Record Contract（必填字段 / 唯一性 / 变更入口），先文档 + 抽样校验，渐进工具化。

### 8.2 Confluent Schema Registry —— 注册时兼容性检查（消费者视角）

- **来源**：https://docs.confluent.io/platform/current/schema-registry/fundamentals/schema-evolution.html （官方）。
- **事实（原文要点）**：新 schema 版本**注册时**执行兼容性检查；BACKWARD = "consumers using new schema can read data written with old schema"；FORWARD = "data produced with a new schema can be read by consumers using the last schema"；FULL = 双向；`*_TRANSITIVE` = 对照全部历史版本；NONE = 关闭检查。
- **采纳**：①**检查时机 = 写入/注册时**（对准 G2）；②兼容性以**消费者视角**定义（新读旧 / 旧读新），而不是"格式是否合法"；③兼容级别可配置（本仓等价物：变更类型 → 检查强度档）。
- **不采纳**：Schema Registry 服务本体 / 版本协商 / SerDes。理由：本仓的"版本化注册中心"就是 git；引入服务与仓库治理纪律（文件 + diff + 人工可读）冲突。
- **映射**：§5 层 6（消费者兼容）——候选 = 注册表条目的"消费者声明"+ 变更时对照；本仓先例 = `cli/tests/test_gate_registry_alignment.py`（把"能力声明 ⟺ CLI 实际接受 `--json`"钉成断言，13 例）。

### 8.3 GitHub 必需状态检查 / rulesets —— 强制点与显式 bypass

- **来源**：docs.github.com《规则集的可用规则》《关于受保护分支》《About rulesets》（2026-10-14 抓取）。
- **事实（原文要点）**：必需状态检查——"必须通过所有必需的状态检查，协作者才能将更改合并"；未过检查推送受保护分支报 `GH006: Protected branch update failed`；rulesets 采用**显式 bypass 权限模型**（bypass list / bypass permissions）；branch protection 默认对管理员可绕过、可选择收紧。
- **采纳**：①门禁放在**合并/写入路径**上，而非"文档期望"；②**bypass 显式化**（本仓 `--no-verify` 应被当作显式 bypass 对待并留痕，而非隐形逃逸）；③"检查必须在最新 SHA 上通过"——校验对象绑定版本。
- **不采纳**：rulesets 全功能与托管侧架构。理由：本仓无服务端 CI（`.github/` 不存在——实测）；remote 仅作 git 托管。
- **映射**：§5 层 12（防绕过）——候选 = 关键注册表校验挂 pre-commit（提交点已存在）+ `--no-verify` 使用显式留痕；服务端 CI 留待后续（超本轮边界）。

### 8.4 Kubernetes CRD / Validating Admission Policy —— 写入路径前验证 + 存量豁免（ratcheting）

- **来源**：https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/custom-resources/ ；https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/ （官方）。
- **事实（原文要点）**：CRD 的多数校验可直接声明于其内（OpenAPI v3.0 validation schema）；ValidatingAdmissionPolicy（K8s v1.30 stable）用 CEL **声明式**定义规则，作为"validating admission webhooks 的进程内替代"，在 admission（持久化前）验证；另有 CRDValidationRatcheting。
- **采纳**：①**写路径前验证**（admission 先于持久化——正对 G2："校验点=变更点"）；②声明式规则与数据分离；③**ratcheting（存量豁免）**——新规则不追溯炸掉全部存量；本仓先例 = P85 已裁定的"新建阻断 / 存量告警"，此处获得通用形态的外部印证。
- **不采纳**：控制面 / 准入 webhook / CRD / CEL 引擎。理由：形态不匹配（文本文件 + git ≠ API 服务器），引入即无消费者的重架构（负例参 P86 对"无机器检测的正式 deprecation 状态机"的否决先例）。
- **映射**：§5 层 8——候选 = 将来若有受控写入入口时的"写入前检查器"；当前形态可先做"编辑后即校验"（工具左移）。

### 8.5 GitHub Actions 工作流 Schema + 编辑器集成 —— 校验左移与跨引用检查

- **来源**：https://github.blog/news-insights/product-news/announcing-the-github-actions-extension-for-vs-code/ （GitHub 官方博客）；侧证：JetBrains 文档 YAML 章节引用 SchemaStore `github-workflow.json`（第三方文档，仅作侧证）。
- **事实（原文要点）**：扩展提供 "Validation and code completion for the YAML schema"；且能 "detect incorrect references between jobs, steps, and other workflow components"（**跨组件引用检查**）。
- **采纳**：①编辑期即时反馈（左移，早于提交点）；②"跨组件引用检查" = 本仓层 5（跨注册表引用）的同类实践（`check_menu` 已做同类事，但覆盖面窄）。
- **不采纳**：依赖外部 SchemaStore 服务。理由：离线/本地优先纪律；schema 若落地应随仓版本化。
- **映射**：§5 层 5 / 层 8——若落地 Record Contract，交付形态优先"编辑器可消费的 schema 文件"（低成本左移）。

### 8.6 待核实（不作为论证依据）

- K8s **乐观并发**（resourceVersion / test-and-set / 409 Conflict）：两次抓取 `api-concepts` 官方页仅得导航内容，**未取得可引用原文**（U5）。涉及 G3 的外部参照暂缺，本报告对 G3 的论证仅基于本仓事实（M2、save_yaml）。

---

## 9. 三种候选方案的比较（任务书 §6）

| 维度 | 方案 A：最小定向补丁 | **方案 B（推荐候选）：统一契约 + 校验管线 + 渐进受控变更** | 方案 C：结构性扩展（schema 化 + 存储/服务化） |
|---|---|---|---|
| 实际覆盖率（对 §6.1 G1–G6） | G1 部分、G6 部分；G2/G3/G4/G5 不动 | G1/G2/G4/G6 有路径；G5 中（提交点强制）；**G3 单列不动** | 理论全覆盖，但**前提"所有写入方走 API"在本仓不成立**（AI 直接编辑文件是常驻事实） |
| 改动规模 | 小（1–2 工具 + 若干 check 注册） | 中（注册表正典清单 + 按类型契约 + 管线 V1 只读 + 少量 check） | 大（触及全部注册表与消费者；引入 DB/服务/依赖） |
| 运行时风险 | 近零 | 低（V1 全只读，非阻断起步） | 高（运行时基础设施 + 破坏 git diff 审计性与人工可读性） |
| 维护成本 | 低 | 中（契约与清单需同步——但正好由机器校验它） | 高 |
| 兼容性 | 完全兼容 | **完全兼容（统一治理 ≠ 统一存储格式；不改数据格式）** | 不兼容（双副本/一次性迁移——P58 已有"消除双副本"教训） |
| 防绕过 | 无改善 | 中（提交点 + bypass 显式化） | 高（唯一入口）——但依赖不成立的前提 |
| 扩展成本 | 每遇新注册表继续个案手写 | 低（新注册表按类型套契约与管线） | 高 |

**存储格式三选项独立比较**（任务书 §5(D) 要求；**禁止将统一治理等同于统一存储格式、无充分证据不得默认推荐 SQLite**）：

| 选项 | 形态 | 评估 |
|---|---|---|
| ① 保持现状 | YAML / Markdown + git | 保持 diff 可审计、AI 可编辑、人工可读；0 迁移成本（**事实层默认**） |
| ② 混合（推荐随 B 采用） | 数据保持 ①；**契约/schema 独立文件**（不嵌入数据） | 编辑器可消费、diff 友好、渐进（对应 §8.1/§8.5 映射） |
| ③ SQLite / 集中服务 | 数据迁库、写入 API 化 | **无充分证据支撑**：与 git 审计纪律、AI 直接编辑常态、P58 双副本教训均冲突；**不推荐**（与任务书禁令一致） |

**结论**（建议）：**方案 B**，且其 V1 = 只读、非阻断、最小工具面；C 的可行子集（schema 文件、ratcheting 原则）以"②混合 + 裁定项"方式吸收，不动存储与服务化。

---

## 10. 推荐候选方案及其证据

**推荐 = 方案 B：统一治理契约（按类型）+ 统一校验管线（渐进）+ 受控变更入口（左移）**。证据链（事实 → 设计）：

1. **病理对准**（事实 → §7 考古结论）：14 个案例中 11 个为"声明/校验存在但强制点不在变更点"→ B 的两个核心机制（**变更点校验**、**按类型契约**）直接对应该病理，而非泛化重构。
2. **本仓已有成功范式**（事实）：历次修复的形态高度一致——把声明转为机器断言：P87 C1–C3 门禁（`b6f8525`）、`reports_scope` S1–S3、`skill_index.py` 单一来源、`test_gate_registry_alignment.py` 13 例、`check_tools_readme` ERROR 级。B 是**把这些已验证的模式系统化**，不是引入新范式。
3. **外部映射充分**（§8）：写路径前验证（K8s admission）、注册时兼容检查（Confluent）、显式 bypass 与强制点设计（GitHub）、契约分离与校验左移（JSON Schema / GitHub Actions 编辑器）。
4. **边界契合**（任务书 §5）：(A) 按类型契约不要求相同数据结构；(B) 管线为**待验证候选**，V1 只读；(C) 不预设"所有操作必经新服务"；(D) 存储格式保持现状、**不默认 SQLite**；(E) 不重复定义 Issue Record Contract、不合并对象、不加隐式门禁、不重开 Gate Runtime V1。

**B 的 V1 设计要点**：

- **(A) 契约按类型**（4 类候选）：①`config/` YAML 注册表（必填字段 / 唯一性 / 引用目标）；②workflow 绑定（`workflow/runtime` 路径存在 + 与 registry 一致——`check_registry` 已具雏形，扩展即可）；③Markdown 索引表（条目格式 / 状态列 / 登记纪律）；④记录型（Issue 已由 `issue-policy.md` 冻结 = **先例，不重复定义**，只引用）。
- **(B) 校验管线** Parse → Schema → Semantic → Cross-reference → Impact/Protection：现状逐层映射见 §5；V1 优先补**三项最低成本缺口**——YAML 重复键扫描（U2）、i18n 三处一致性（§4 横向②）、由正典清单生成的消费者反向索引（冲击 §5-7）。
- **(C) 受控变更**：不建服务；V1 = "注册表变更检查清单"（制度）+ "编辑后即校验"（工具左移）+ 关键项挂 pre-commit + `--no-verify` 显式留痕（§8.3 映射）。
- **(D) 存储**：数据保持 `①现状`；契约以 `②混合` 形态（独立 schema/清单文件，不嵌入数据）。
- **(E) 边界**：Issue 数量/状态**不进任何门禁判定**（P88 裁定④的延伸）；`gates.develop` 段任何变更仍走 P79 既有裁定路径；本治理不以任何名义扩大冻结契约。

---

## 11. V1 范围与明确不做项

### 11.1 V1 必做（建议 · 待裁定 Q2）

| # | 事项 | 形态 | 预期覆盖 |
|---|---|---|---|
| V1-1 | **注册表正典清单**（registry-of-registries） | 机器可读单文件（落点候选 `config/registry-index.yaml`，命名待 Q4）：§3 的 19 项 + 分类 + 校验入口 + 消费者指针；由既有 check 做双向一致校验（新增文件未登记 → 告警） | G1 基建 |
| V1-2 | **按类型最小 Record Contract**（文档先行） | policy/契约文档 4 类（见 §10(A)）；**不要求相同数据结构** | G4/G6 基线 |
| V1-3 | **校验管线 V1（只读）** | 进 `check.py` 框架的非阻断检测：YAML 重复键扫描、i18n 三处一致性、消费者反向索引生成 | G1 部分 |
| V1-4 | **变更制度** | "注册表变更检查清单"入治理载体（policy 或 proposal-policy 扩展，载体待 Q3）；关键项挂 pre-commit + bypass 留痕 | G2/G5 部分 |

### 11.2 V1 明确不做

- 不做存储迁移 / SQLite / 集中服务 / 写入 API（§9 方案 C 否决项，与任务书 §5(D) 禁令一致）。
- 不合并注册表、不统一数据结构、不批量改造 19 项为同一 YAML 形状。
- 不触碰 `reports/ISSUES.md` 语义；不给 Issue 数量/状态设任何门禁耦合。
- 不重开 Gate Runtime V1 冻结面；`templates/runtime/*` 不因本治理被批量改写。
- 不引入第三方依赖；不新增 CI 服务（服务端强制留待后续）。
- **不解决 G3（原子写入/并发控制）**——涉及 `save_yaml` 改造与并发语义设计，单列为独立后续项（§11.3）。

### 11.3 留待后续（明确移出 V1）

1. **G3 写入路径原子化**：`save_yaml` 原子改写 + 并发保护（M2 结构性风险的根治）——独立提案评估。
2. 服务端 CI / 托管侧强制（GitHub rulesets 形态的本仓等价物）。
3. Impact 检查全自动化（V1 仅静态反向索引）。
4. `skills/README.md` 手动索引与 `skill_index.py` 的量化漂移对齐（U4）。

---

## 12. 待用户裁定的问题

| # | 问题 | 说明 |
|---|---|---|
| Q1 | **方案选择**：A（最小补丁）/ **B（推荐）** / C（结构扩展）？ | §9 给予 B 推荐证据；C 的前提（写入 API 唯一入口）与"AI 直接编辑文件"常态不符 |
| Q2 | **V1 必做四项（V1-1…V1-4）的取舍**：全要 / 拆包排序 / 只取其一？ | 建议至少 V1-1 + V1-3（基建 + 最低成本检测）先落地 |
| Q3 | **契约载体**：新增独立 policy / 扩展 `proposal-policy` / 纯文档 + check？ | 命名纪律：避免与既有机制撞词（先例：P77 裁定②—`reflect` 一词在 `AI_OPERATING_RULES.md:18` 已有他义） |
| Q4 | **正典清单落点与命名**：`config/registry-index.yaml` 或其他？ | 该文件将是"清单的清单"，须先进正典才谈治理；与 `config/protected-paths.yaml` 的关系（是否同属保护）一并裁定 |
| Q5 | **保护范围**：是否将关键注册表**键级**变更（如 `gates.develop`、`workflow-registry` 条目删除）纳入 P72 清单升级（当前仅目录级、事后检测）？ | 涉及 `protected-paths.yaml` 语义扩展——本身是一次受保护路径变更，需显式裁定 |
| Q6 | **ratcheting 原则**：将"新建阻断 / 存量告警"升格为注册表治理**默认原则**（P85 已单案裁定）？ | 影响 V1-3/V1-4 的上线方式（存量不炸） |
| Q7 | **并发写现象确认**：调研期间 `templates/runtime/runtime-verify.md` 的修改出现又被外部撤销（无任何提交/审计痕迹）。请确认操作来源（并行会话在途？试改回滚？）；并裁定是否需要"工作树在途修改可见性"机制（M2 同族） | 现象已双观测记录（§1.2 / §7-#9 / §14）；**本调研未触碰**。Q7 收尾（2026-10-14）：来源**无法归因**、基线**干净稳定**（§14.3-#3） |
| Q8 | **本报告登记偏差处置**：本轮按 §7 未登记 `reports/README.md`；**已处置**（2026-10-14 按裁定补登记 + 复跑）。更正：原"退出码 0 → 1"记录不成立——未登记只新增 1 条 WARN（proposal-policy §6 检查），不参与退出判定；退出码横跨登记前后**恒为 1**（§14.3-#2 更正） | 处置结果：WARN 归零、check.py PASS（2 warnings），`reports/README.md` +1 行（唯一变更） |

---

## 13. 正式立案前置条件

1. Q1–Q6 裁定完成（Q7 为环境澄清、Q8 为收尾处置，可与立案并行但建议先行）。**Q7/Q8 已于 2026-10-14 收尾**（§12 Q7/Q8、§14.3-#2/#3）。
2. 立项时按 `proposal-policy §1` 模板撰写；§1.2 外部实践**直接复用本报告 §8**（已含采纳/不采纳/映射三部分与官方出处）。
3. 分配 P 编号——**实测 P89 空闲**（`reports/P89*` 不存在）；本轮**未预占**，立案时才分配。
4. 若 V1-4 落地"变更制度"：先定载体与命名（Q3），并检查与 `issue-policy.md`（P88 先例）的边界表述一致性。
5. 立案报告基线须记录工作树状态；**并发写现象先澄清**（Q7——已收尾：来源无法归因、基线干净稳定），避免基线含未知在途修改。
6. 实施阶段注意并行会话协议（M2 教训：写入前后核对归属与时间线）。

---

## 14. 检查命令、结果及未执行项

### 14.1 已执行命令与结果（节选关键项；全部只读）

| 命令 | 目的 | 结果（摘要） |
|---|---|---|
| `git rev-parse --short HEAD` / `git log --oneline -2` / `git status --porcelain` | 仓库状态 | HEAD=`99b1e0f`；ahead 2 未推送；工作树双观测（见 §1.2） |
| `git show 99b1e0f --stat` | P88 实施批文件清单 | 13 files, +592/−41 |
| `git show 99b1e0f -- reports/README.md`；`git show 99b1e0f^:reports/README.md`（sed/ grep 提取） | "已修未闭合"案例取证 | 变更前 P79 行两处"未修/未处理"文字 + P84 双行；变更后 3 行重组（§7-#8） |
| `git log --oneline -8 -- reports/README.md` | 索引最近改动溯源 | 最新 = `99b1e0f`；其后 `4b309d4`、`fa74d57`… |
| `grep -rn 'jsonschema' cli tools` | Schema 层存在性 | **零命中** |
| `grep -rn 'os.replace\|tempfile\|NamedTemporaryFile' cli tools` | 原子写 | 生产代码零命中（仅 tests） |
| `grep -rn 'fcntl\|msvcrt\|flock\|FileLock' cli tools` | 文件锁 | 仅 `menu/keys.py`（键盘输入，非文件锁） |
| `grep -rn '"w"' cli tools`（排除 tests） | 写路径清点 | 仅 `cli/utils/yaml.py:29`（save_yaml）与 `tools/repo-metrics.py:223`（快照） |
| `ls .github .gitlab-ci.yml .gitea` | CI 存在性 | 均不存在 |
| `ls config/ config/i18n config/workflows` 等 | 注册表真实性 | §3 清单全部逐文件核验 |
| `stat templates/runtime/runtime-verify.md`；`git log -1 -- <该文件>` | 并发写现象 | mtime 13:53:58；最近提交仍 `0022b9e`（§1.2 / §7-#9） |
| `python3 tools/proposal-audit.py`（报告创建**前**） | 基线盘面 | EXIT=0（**捕获层伪值，已更正：真实恒为 1**——§14.3-#2）；0 ERROR / 0 WARN；13 Proposed；4 open action items；3 issues open |
| `PYTHONDONTWRITEBYTECODE=1 python3 tools/check.py`（报告创建**后**） | 门禁复跑 | **PASS（exit 0）**；3 warning：①本报告未登记（新）②13 条 open proposals ③4 条 open action items |
| `PYTHONDONTWRITEBYTECODE=1 python3 tools/proposal-audit.py`（报告创建**后**） | 审计复跑 | EXIT=**1**；0 ERRORS / **1 WARNING = 本报告未登记**；13 Proposed；3 issues open（退出码 1 由 13 open proposals + 4 open items 驱动，与登记偏差无关——§14.3-#2 更正） |
| `python3 tools/proposal-audit.py`（**Q8 登记后**，2026-10-14 收尾复跑：文件化脚本 + 两种 CWD + importlib `main()` 三重交叉验证） | 审计复跑（收尾） | EXIT=**1**（恒 1）；0 ERRORS / **0 WARNING（归零）**；13 Proposed / 4 open items / 3 issues open；同轮 `check.py` **PASS（2 warnings）** |
| WebSearch / WebFetch（4 + 6 次） | 外部实践取证 | §8；1 项失败（K8s concurrency → U5） |

### 14.2 未执行项（如实列出；不以猜测补齐）

1. **未运行全量单测（pytest）**：只读约束下 pytest 会写 `.pytest_cache`（实测该目录不存在且**未被 gitignore**）；未执行，改用 `check.py`（含 `tests_collected` 一致性校验）并设 `PYTHONDONTWRITEBYTECODE=1`。
2. 未对 R1/R2 缺失行为做注入实测（U1）；未全景扫描 YAML 重复键（U2）。
3. 未穷举 `adr.py` / `proposal-audit.py` 畸形输入容错（U3）；未量化 `skills/README.md` 漂移（U4）。
4. 未取得 K8s 乐观并发（resourceVersion/409）可引用原文（U5，两次抓取仅得导航内容）。
5. 未逐注册表穷举非法值行为（U6，仅抽样）。

### 14.3 失败 / 阻塞 / 异常记录

1. 任务书候选命名 `REGISTRY-GOVERNANCE-V1-RESEARCH.md` 不合规（`reports_scope.py:50-53`）→ 改用 `REGISTRY-GOVERNANCE-V1-REPORT.md`（§1.4）。
2. **退出码记录更正（2026-10-14 Q8 收尾实测）**：原记录"未登记报告使 proposal-audit 退出码 0 → 1"**不成立**。退出判定仅由 errors / leftover proposals / open action items 驱动（`tools/proposal-audit.py:479-489`）；未登记报告只落入 warnings（:270-277），不改变退出码。真实语义：登记前后**恒为 1**（13 open proposals + 4 open action items 驱动）。原件"创建前 EXIT=0"与 10-14 复核中两次"直跑 EXIT=0"均为**捕获层伪值**（`$?` 经外层预展开→0；`| tail` 管道吞退出码；两种机制均已复现）。更正后三重交叉验证：登记前 EXIT=1 + 1 WARN；登记后 EXIT=1 + 0 WARN；check.py PASS（2 warnings）。处置：按 Q8 裁定补登记 `reports/README.md`（+1 行，唯一变更）。
3. **并发写现象**：`templates/runtime/runtime-verify.md` 修改出现后又被外部撤销，全程无痕（§1.2 / §7-#9 / §12 Q7）。Q7 收尾核实（2026-10-14）：来源**无法归因**（单文件触碰、无提交对象/锁/reflog 痕迹、无内容命中）；复核基线**干净稳定**（工作树仅未跟踪报告、HEAD=`99b1e0f` 未动、无在途 git 操作；并行进程活动均在仓外）。
4. 外部取证 2 次抓取失败（K8s 官方页导航内容）→ 按纪律标注"待核实"而非补写。

### 14.4 只读约束合规核验（任务书 §7）

- **调研期间**文件系统变更面 = **仅** `reports/assessments/REGISTRY-GOVERNANCE-V1-REPORT.md`（新增，`git status` 显示 `??`）；**无任何已跟踪文件被修改**（`git diff` 为空）。
- 无提交、无推送（HEAD 仍 `99b1e0f`）；未创建 P 编号；未修改 `PROPOSALS.md` / `reports/README.md` / 任何索引 / 生产配置 / Schema / 消费者代码；未触碰 Issue Registry 与冻结契约。
- **Q8 收尾变更（2026-10-14，按用户裁定执行）**：补登记 `reports/README.md`（评估与评审报告表 +1 行）；变更后 `git diff` 仅此一处，无提交/推送，其余约束不变。

### 14.5 完成标准（任务书 §9 · 12 项）核对

| # | 项 | 结果 |
|---|---|---|
| 1 | 已加载适用的 AIR 立案规则 | ✅ §2（AIR:293-296 已读并引用） |
| 2 | 已核实提案索引与编号规则，但未分配新编号 | ✅ P89 空闲实测；未预占 |
| 3 | 注册表清单基于真实文件，而非预设类别 | ✅ §3（收录判据 + 排除分类） |
| 4 | 关键消费者有实际调用证据 | ✅ §4（全 file:line） |
| 5 | 已有能力与缺失能力区分清楚 | ✅ §5 四态 + §6 三态 |
| 6 | 已检查相关历史案例并核实修复状态 | ✅ §7（14 案例；含 `99b1e0f^↔99b1e0f` 差异取证） |
| 7 | 外部实践具有可验证来源 | ✅ §8（官方 URL + 时点；1 项标待核实） |
| 8 | 至少比较三个方案 | ✅ §9（A/B/C + 存储三选项） |
| 9 | 明确区分事实、推论、建议和未知 | ✅ 全文；§6.3 未知清单 |
| 10 | 未修改正式提案、索引、生产配置或冻结契约 | ✅ §14.4 |
| 11 | 未提交或推送 | ✅ HEAD 不变 |
| 12 | 报告中如实列出所有失败、阻塞和未执行项 | ✅ §14.2–14.3 |

---

**报告结束**。证据新鲜度：以上状态均为 2026-10-14 调研时点；本仓存在并发会话，仓库状态可能随时间变化（§1.2 已示范一例）。
