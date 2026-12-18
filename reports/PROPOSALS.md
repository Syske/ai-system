# Proposals Index

集中索引 ai-system 的所有变更提案（`reports/P*.md`），便于查看与确认。

- 每行一个提案：状态 / 主题 / 创建日期 / 文件。
- 状态定义见 `governance/policies/proposal-policy.md`（Proposed / Approved / Rejected / Implemented / Archived）。
- 维护：新增提案时登记一行；状态变更时同步更新本表 + 提案文件 Status 字段。
- 门禁：`python tools/proposal-audit.py` 校验本表与提案文件 Status 一致性、遗留项清单。

---

## 提案清单

| 状态 | 提案 | 创建 | 文件 |
|---|---|---|---|
| Implemented | skill-optimizer 脚本拆分（消除 3 个超限文件 + 双入口重复） | 2026 | `proposals/P10-SKILL-OPTIMIZER-SPLIT.md` |
| Implemented | repo-lint 存量告警基线化（存量冻结 / 新增可行动） | 2026 | `proposals/P100-LINT-BASELINE-FREEZE.md` |
| Implemented | MR 评审评论驱动的修复闭环（Codeup · 两场景） | 2026 | `proposals/P101-MR-REVIEW-FEEDBACK-CLOSED-LOOP.md` |
| Approved | AIC 可信事件采集与机器判定接线（run 日志 + resume 原型） | 2026 | `proposals/P102-AIC-TRUSTED-EVENT-COLLECTION.md` |
| Implemented | AI Notify 跨平台通知接口（V1） | 2026 | `proposals/P103-AI-NOTIFY-CROSS-PLATFORM.md` |
| Implemented | AIC 任务生命周期：语义基线与观测能力调研 | 2026 | `proposals/P104-AIC-TASK-LIFECYCLE.md` |
| Implemented | AIC 决策简报与交付链决策纪律(A+ 路径 A1-A3) | 2026 | `proposals/P105-AIC-DECISION-BRIEFING.md` |
| Implemented | 待决聚合只读视图(proposal-audit 聚合输出 + 仓外快照) | 2026 | `proposals/P106-PENDING-DECISION-AGGREGATE-VIEW.md` |
| Proposed | retro 会话复盘→环境资产回路吸收（skill-source 派生扩展） | 2026 | `proposals/P107-RETRO-ABSORPTION.md` |
| Proposed | writing-for-agents 写作杠杆吸收（skill-author 增补式派生） | 2026 | `proposals/P108-WRITING-LEVERS-ABSORPTION.md` |
| Implemented | 任务项契约（Task Item Contract v0.13）入库落地 | 2026 | `proposals/P109-TASK-ITEM-CONTRACT.md` |
| Implemented | Skill Optimizer 网络思想吸收（SkillOpt / DSPy / TextGrad / Claude skill-creator） | 2026 | `proposals/P11-SKILL-OPTIMIZER-ABSORPTION.md` |
| Approved | develop 用户建议评估与实施控制纪律（跨工作流决策质量诊断后首点落地） | 2026 | `proposals/P110-USER-SUGGESTION-EVALUATION.md` |
| Proposed | 菜单长列表视口跟随（CLI 长列表可达性） | 2026 | `proposals/P111-MENU-LONG-LIST-VIEWPORT.md` |
| Implemented | check.py 可移植性分层（Lane A 仓库检查 / Lane B 运行时检查） | 2026 | `proposals/P112-CHECK-PORTABILITY-SCOPES.md` |
| Proposed | Skill 内容质量三维度规范吸收（darwin-skill H1：失败路径 / 约束明确性 / 操作边界） | 2026 | `proposals/P113-SKILL-CONTENT-QUALITY-DIMENSIONS.md` |
| Implemented | 回复塑形维度吸收（i-have-adhd M1–M3：action-first / 多步编号 / 跨轮状态 / 具体估计 / 成果可见 / 平实错误 / 清理含糊词） | 2026 | `proposals/P114-OUTPUT-SHAPING-ABSORPTION.md` |
| Implemented | AIC 可信调用链收口（最小能力目录 + 统一机器调用入口 + develop 接线；P1–P5 实施完成） | 2026 | `proposals/P115-TRUSTED-INVOCATION-SPINE.md` |
| Implemented | Skill 产出契约（四分类 frontmatter 40/40 声明 + `tools/artifacts.py verify` 运行时校验 + `skill-artifact` capability；不扩工作流判据） | 2026 | `proposals/P116-SKILL-ARTIFACT-CONTRACT.md` |
| Implemented | 技能目录与按需加载入口（`skill_index` 共享递归发现 + `skill_scan` 全 roots 复用（extensions 10→16，递归总数 79）+ `skill_catalog.py` 薄投影 + 既有 `capabilities list/query/verify` v1 契约不变、新增 `capabilities skill list/find/show --content` 子面；根配置复用 `skill-groups.yaml`；跨 kind 按 realpath 去重（main-chain canonical 优先，source=extensions，5 路径不双份）+ 4 组裸名歧义 exit 2（含 `hotfix-test-doc` workflow vs skill）+ 缺源 SKIP；Phase 2 可选 MCP/pi 扩展工具按需加载；Phase 1 已实施，独立复核 review.md §12 通过，O1/O2 已修） | 2026 | `proposals/P117-SKILL-CATALOG-ON-DEMAND-LOADING.md` |
| Implemented | 会话命名规范（Session Naming Discipline：OPERATIONS §1.9 唯一规则正文 + aic 指针行；零代码改动） | 2026 | `proposals/P118-SESSION-NAMING-DISCIPLINE.md` |
| Implemented | 移除 langchain 依赖（openai SDK 直调） | 2026 | `proposals/P12-LANGCHAIN-REMOVAL.md` |
| Implemented | 破除 3 个 Skill 依赖环（S3） | 2026 | `proposals/P13-DEPENDENCY-CYCLE-CLEANUP.md` |
| Implemented | 跨服务 SNAPSHOT 治理纪律（S4） | 2026 | `proposals/P14-SNAPSHOT-GOVERNANCE.md` |
| Implemented | 多-SKILL.md 输入防护（E3 缺陷修复） | 2026 | `proposals/P15-MULTISKILL-GUARD.md` |
| Implemented | wizard 状态写入增加项目存在性校验（S2 根因修复） | 2026 | `proposals/P16-STATE-WRITE-GUARD.md` |
| Implemented | java-maven 委派规范（D1 根治） | 2026 | `proposals/P17-MAVEN-DELEGATION-GOVERNANCE.md` |
| Implemented | aic-apply / aic-explore 命令瘦身（thin-command 门禁） | 2026 | `proposals/P18-THIN-COMMAND-SLIMMING.md` |
| Implemented | explore 与 explore-codebase 技能合并评估（D5） | 2026 | `proposals/P19-EXPLORE-SKILLS-RELATIONSHIP.md` |
| Implemented | hotfix-test-doc 发布链护栏增强（校验误报 + 空单元格自动修复） | 2026 | `proposals/P20-HOTFIX-TEST-DOC-GUARDRAILS.md` |
| Implemented | hotfix-test-doc 模板标题渲染缺陷修复与回填工具 | 2026 | `proposals/P21-HOTFIX-TEST-DOC-RENDER-FIX.md` |
| Implemented | WSL 环境集成与初始化能力 | 2026 | `proposals/P22-WSL-ENVIRONMENT-INTEGRATION.md` |
| Implemented | 跨平台（Linux/WSL + Windows）混合维护治理约定 | 2026 | `proposals/P23-CROSS-PLATFORM-MAINTENANCE-GOVERNANCE.md` |
| Implemented | Provider Wizard 契约测试夹具修复（win32 平台 check.py 回归） | 2026 | `proposals/P24-PROVIDER-CONTRACT-TEST-FIX.md` |
| Implemented | 统一 Workflow 资产语法为 SKILL.md frontmatter 约定 | 2026 | `proposals/P25-WORKFLOW-FRONTMATTER-SYNTAX.md` |
| Implemented | 开发主链分支创建规则（cc{date}_ipd_{desc}_{service}，暂定）+ 创建后不可变 | 2026 | `proposals/P26-MAIN-CHAIN-BRANCH-RULE.md` |
| Implemented | Change ID 自动生成（规则 slug 派生优先，AI 可选后续） | 2026 | `proposals/P28-CHANGE-ID-GENERATION.md` |
| Implemented | 机器层环境配置迁移至 ~/.config（跨平台原生，首启按系统生成） | 2026 | `proposals/P29-HOME-ENV-CONFIG.md` |
| Implemented | 提示词渲染期解析根路径占位符（{workspace_root} 等，模板零改动） | 2026 | `proposals/P30-PROMPT-ROOT-PLACEHOLDERS.md` |
| Implemented | standards/cool 公司规范迁出通用层（extensions + loader 可配置） | 2026 | `proposals/P31-STANDARDS-COOL-MIGRATION.md` |
| Implemented | prepare 工作流子报告输出位置与 AGENTS.md 约定对齐 | 2026 | `proposals/P32-PREPARE-OUTPUTS-LOCATION.md` |
| Implemented | 日常运行中发现变更时的上下文加载触发规则（Issue Capture） | 2026 | `proposals/P33-ISSUE-CAPTURE-CONTEXT-LOADING.md` |
| Implemented | maintenance 状态纳入 ai-system 提交（拆分：系统级入 git / 机器级留本地） | 2026 | `proposals/P34-MAINTENANCE-STATE-INTO-GIT.md` |
| Implemented | python 解释器鲁棒性（`python` shim 在 WSL 不可用，scripts/docs 用法不一） | 2026 | `proposals/P35-PYTHON-INTERPRETER-ROBUSTNESS.md` |
| Implemented | 初始化脚本完善（--env-init 补齐目录骨架 + 引导指定代码仓库） | 2026 | `proposals/P36-SETUP-ENV-INIT-SCAFFOLD.md` |
| Implemented | 工作流必填参数必要性评估（省掉不必要的必填项，提升用户使用效率） | 2026 | `proposals/P37-REQUIRED-INPUTS-TRIAGE.md` |
| Implemented | 逐 aic 工作流用户交互审计（wizard 交互序列/确认节奏/呈现） | 2026 | `proposals/P38-WORKFLOW-INTERACTION-AUDIT.md` |
| Implemented | extensions-lint 隐藏目录误判为扩展（--fix-missing-log 污染 .git/.githooks） | 2026 | `proposals/P39-EXTENSIONS-LINT-HIDDEN-DIRS.md` |
| Implemented | OpenSpec-CN Change Name 字母开头约束与 workspace 命名惯例冲突 | 2026 | `proposals/P40-OPENSPEC-CHANGE-NAME-NAMING.md` |
| Implemented | tr5 脚本健壮性批次（§1 语义 + 工时校验 + 服务名正则 + tr4_url 条件化） | 2026 | `proposals/P41-TR5-SECTION1-SEMANTICS.md` |
| Implemented | 新增 tr5_template.md 一页纸骨架模板 | 2026 | `proposals/P42-TR5-TEMPLATE-SKELETON.md` |
| Implemented | tr5 §0 数据槽位恒空（inline 正文解析缺失 → 发布页 §0 露引导占位符） | 2026 | `proposals/P43-TR5-SECTION0-INLINE-BODIES.md` |
| Implemented | Worktree 约定完善（项目级隔离 + 生命周期管理） | 2026 | `proposals/P44-WORKTREE-CONVENTION.md` |
| Implemented | 运行时语言门禁（completion-time language gate，方案 B 正式化） | 2026 | `proposals/P45-RUNTIME-LANGUAGE-GATE.md` |
| Implemented | tr5 发布债收口 + review/verify 验证标记检查 | 2026 | `proposals/P46-TR5-DEBT-VALIDATION-MARKER.md` |
| Implemented | develop 前置处理规则与产物目录约定 | 2026 | `proposals/P47-WORKFLOW-PRECONDITIONS-OUTPUTS.md` |
| Implemented | 配置默认值治理（@Value 单一默认源 + 对象化路线） | 2026 | `proposals/P48-CONFIG-DEFAULT-SOURCING.md` |
| Implemented | 返回值粒度可区分性 + 非必要不新增实体/方法 + 实现层复用核验（清单三落点） | 2026 | `proposals/P49-RETURN-GRANULARITY-REUSE-CHECKLIST.md` |
| Implemented | 方法粒度双确认模型（开发主链前置方案确认 + 后置一致性确认） | 2026 | `proposals/P50-METHOD-GRANULARITY-DUAL-CONFIRMATION.md` |
| Implemented | format-jdt-gate 增量差分语义（hunk × 改动行交集） | 2026 | `proposals/P51-JDT-GATE-INCREMENTAL-DIFF.md` |
| Implemented | SOFA/PowerMock/jacoco 测试兼容性纪律 + 全量回归环境性基线登记 | 2026 | `proposals/P52-SOFA-POWERMOCK-TEST-CONVENTIONS.md` |
| Implemented | 消除双重计划（implement Stage 2 复用已确认计划） | 2026 | `proposals/P54-DEDUP-PLANNING.md` |
| Implemented | methodologies 整体移除（价值资产迁入 ai-system） | 2026 | `proposals/P55-METHODOLOGIES-REMOVAL.md` |
| Implemented | SenSpec 价值吸收上链（证据等级/读取纪律/熔断/指针/图形规则） | 2026 | `proposals/P56-SENSPEC-VALUE-ABSORPTION.md` |
| Implemented | scan 命令 service 级选择 + 字段收集死循环出口 | 2026 | `proposals/P57-SCAN-SERVICE-SELECTION.md` |
| Implemented | projects/ 真实目录 + repositories 源按需 clone | 2026 | `proposals/P58-PROJECTS-REPOSITORIES-ONDELIVERY.md` |
| Implemented | 模板层作者纪律（折行≠token 优化 + 归一比对） | 2026 | `proposals/P59-TEMPLATE-AUTHORING-DISCIPLINE.md` |
| Implemented | Skill Size Reconciliation | 2026 | `proposals/P6-SKILL-SIZE-PROPOSAL.md` |
| Implemented | 门禁自校验（Gate Self-Verification） | 2026 | `proposals/P60-GATE-SELF-VERIFICATION.md` |
| Implemented | 外部盲检纳入运维形式（External Blind Review as a Maintenance Form） | 2026 | `proposals/P61-EXTERNAL-BLIND-REVIEW-AS-MAINTENANCE.md` |
| Implemented | 任务提交信息 `T-<id>` 强制性与实践脱节（Standard ↔ Practice ↔ Gate 三方不一致） | 2026 | `proposals/P62-TASK-COMMIT-TRACEABILITY.md` |
| Implemented | 主链分支命名：非迭代需求形态（省略 `ipd` 段）未文档化 | 2026 | `proposals/P63-BRANCH-NAMING-NON-ITERATION.md` |
| Implemented | spec 前置条件口径不一致（"Prepare completed" 无 SSOT、实际 0/12 变更具备 prepare 产物） | 2026 | `proposals/P64-SPEC-PRECONDITION-CONSISTENCY.md` |
| Implemented | C2 格式 profile 的语义边界与校准（`lineSplit=120` vs `alignment=0`） | 2026 | `proposals/P65-C2-PROFILE-SEMANTICS.md` |
| Implemented | code-review / change-impact 重复追问项目与分支（应按项目信息直接推断） | 2026 | `proposals/P66-CR-CHANGE-IMPACT-DERIVE.md` |
| Proposed | 结构性坏味道：检测 / 映射 / 劣化门（不含自动重构执行） | 2026 | `proposals/P67-STRUCTURAL-SMELL-CAPABILITY.md` |
| Proposed | 工作队列式交接（Work-Queue Handover）契约与模板 | 2026 | `proposals/P68-WORKQUEUE-HANDOVER.md` |
| Implemented | AI 注释泔水治理（Comment Quality Gate） | 2026 | `proposals/P69-AI-COMMENT-SLOP-GATE.md` |
| Implemented | `aic-workflow` Authoring Command | 2026 | `proposals/P7-WORKFLOW-AUTHOR-COMMAND.md` |
| Implemented | AI 输出纪律（Output Discipline：回复文本 · 阶段形态 · 子代理契约） | 2026 | `proposals/P70-OUTPUT-DISCIPLINE.md` |
| Implemented | Experience Inbox（经验候选队列）+ 巡检确认提取 | 2026 | `proposals/P71-MEMORY-INBOX.md` |
| Implemented | 受保护路径 + 破坏性操作默认拒绝（Protected Paths & Destructive Operations） | 2026 | `proposals/P72-PROTECTED-PATHS.md` |
| Proposed | code-review 历史重入（选择项目 → 载入历史报告与分支 → 输入新需求） | 2026 | `proposals/P73-CODE-REVIEW-HISTORY-REENTRY.md` |
| Implemented | reports/ 目录分类治理（按类型建子目录 + 引用地址治理） | 2026 | `proposals/P74-REPORTS-DIRECTORY-GOVERNANCE.md` |
| Proposed | runtime 模板体量治理（体量门禁 + 报告模板外提 + 契约下沉 base） | 2026 | `proposals/P75-RUNTIME-TEMPLATE-SIZE-GOVERNANCE.md` |
| Implemented | Phase Contract（Phase 一等契约：第九段 + Activation 语义 + Declares 校验） | 2026 | `proposals/P76-PHASE-CONTRACT.md` |
| Proposed | Hindsight 评估：Experience Knowledge Layer 候选定位与前置验证 | 2026 | `proposals/P77-HINDSIGHT-EVALUATION.md` |
| Implemented | Secret 与 Prompt-Injection 门禁（AI 自动写入内容的入库防线） | 2026 | `proposals/P78-SECRET-INJECTION-GATE.md` |
| Implemented | AIC Contract Evaluator V1（develop Phase 4 单点验证） | 2026 | `proposals/P79-CONTRACT-EVALUATOR-V1.md` |
| Implemented |  |  | `proposals/P79-D2-INTEGRATION-REVIEW.md` |
| Implemented |  |  | `proposals/P79-V1-AUDIT.md` |
| Implemented | `aic-command` Authoring Command | 2026 | `proposals/P8-COMMAND-AUTHOR.md` |
| Implemented | 提交期代码注释语言门禁（Rule 2 行级增量） | 2026 | `proposals/P81-COMMENT-LANGUAGE-GATE.md` |
| Implemented | 变异验证纳入质量纪律（接线层零覆盖缺口） | 2026 | `proposals/P82-MUTATION-VERIFICATION-DISCIPLINE.md` |
| Proposed | release 退出条件补报告覆盖门禁（每卡 review/verify 齐备性） | 2026 | `proposals/P83-RELEASE-REPORT-COVERAGE-GATE.md` |
| Proposed | 归档 `aic propose` + `verify` 契约维度显式降级 | 2026 | `proposals/P84-ARCHIVE-PROPOSE-LITE-FULL-TIER.md` |
| Proposed | 规格校验工具抽象层（配置化 provider + 约束前置校验） | 2026 | `proposals/P85-SPEC-TOOL-ABSTRACTION-LAYER.md` |
| Proposed | 归档 `knowledge` 工作流；`bootstrap` 拆分归档（保留 setup.py） | 2026 | `proposals/P86-ARCHIVE-KNOWLEDGE-BOOTSTRAP.md` |
| Implemented | Environment Context 供给归属校正（替代 P86 的归档议题） | 2026 | `proposals/P87-ENVIRONMENT-CONTEXT-ATTRIBUTION.md` |
| Implemented | Issues 机制（跨工作流问题捕获与派发的最小契约） | 2026 | `proposals/P88-ISSUES-MECHANISM.md` |
| Proposed | Registry Governance V1（方案 B：正典清单 + 按类型契约 + 只读校验闭环） | 2026 | `proposals/P89-REGISTRY-GOVERNANCE-V1.md` |
| Implemented | `aic-skill-launch` Skill Launcher | 2026 | `proposals/P9-SKILL-LAUNCHER.md` |
| Implemented | Workspace 锚定与范围纪律（explore 定位契约 · 范围声明渲染 · 菜单对称过滤 · 术语统一） | 2026 | `proposals/P90-WORKSPACE-ANCHOR-SCOPE-DISCIPLINE.md` |
| Implemented | Issue 记录指针统一参照系（ai-workspace 根 · 代码证据 checkout 定位） | 2026 | `proposals/P91-ISSUE-POINTER-REFERENCE-FRAME.md` |
| Proposed | code-review 目标分支默认取需求分支（选项目场景；收口 P66 的 dev_branch 推断遗留） | 2026 | `proposals/P92-CODE-REVIEW-REQUIREMENT-BRANCH-DEFAULT.md` |
| Proposed | Session/Task Handoff 治理契约（交接触发 · 职责边界强制 · 跨会话承接；与 P68 分案互补） | 2026 | `proposals/P93-SESSION-HANDOFF-GOVERNANCE.md` |
| Proposed | 知识分类与标识符作用域治理（四类知识判定 + 局部编号作用域 + 转述核验；术语标准与语料对照库均不建独立资产） | 2026 | `proposals/P94-KNOWLEDGE-CLASSIFICATION-IDENTIFIER-SCOPE.md` |
| Proposed | Triage 路由治理车道补齐（Inbox → Issue Registry / P Proposal · 去重核对正式注册表） | 2026 | `proposals/P95-TRIAGE-GOVERNANCE-LANES.md` |
| Implemented | Task Card 轴标记 tripwire 的冻结前基线化（消除与新建卡规范的互斥） | 2026 | `proposals/P96-TASK-CARD-AXIS-TRIPWIRE-FREEZE-BASELINE.md` |
| Implemented | 变更分诊与交互纪律（效果门 + 一决一 turn） | 2026 | `proposals/P97-CHANGE-TRIAGE-AND-INTERACTION-DISCIPLINE.md` |
| Implemented | 维护资格考（启动层前置拦截） | 2026 | `proposals/P98-MAINTENANCE-ELIGIBILITY-EXAM.md` |
| Implemented | Prompt Testability: Answer Replay + Golden Contract | 2026 | `proposals/P99-PROMPT-TESTABILITY-ANSWER-REPLAY-AND-GOLDEN.md` |

## 当前遗留（未关闭）

由 `python tools/proposal-audit.py` 生成：

<!-- proposal-audit 结果会在此区更新；不要手工维护本段 -->
