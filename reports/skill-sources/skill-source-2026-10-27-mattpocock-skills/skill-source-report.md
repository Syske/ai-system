# 三方 Skill 来源评估报告 — mattpocock/skills（增量再评估）

- 日期 / Date: 2026-10-27
- 来源 / Source: https://github.com/mattpocock/skills
- 快照 / Snapshot: commit `59db609eb1e18aaf59b63284d0e52255aff0c63c`（最后提交 2026-10-27 07:44 UTC，"Close blank issues and route requests by kind (#1169)"），版本 v1.3.1，LICENSE MIT
- 命令 / Command: `skill-source`
- 性质 / Nature: **增量再评估**。步骤 0 去重检索发现同一来源已有先例评估：`reports/assessments/THIRD-PARTY-SKILL-ASSESSMENT-2026-08-01.md`（当时 39 skills，吸收 3 项、借鉴 4 项、其余不吸收）。本次不再重复评估已判定项，聚焦增量与新增。
- 原则 / Principle: Evolution Principle（只基于真实缺口吸收，不预先引入）
- 守护栏 / Guardrail: 本报告**只评估与分类，不实施吸收**。吸收决策走 skill-policy，以原生资产重写，不复制三方文件。

---

## 一、结论速览

| 项 | 结果 |
|---|---|
| Skill 总数 | **38**（engineering 20 / productivity 7 / in-progress 7 / misc 4；`skills/deprecated/` 已清空，仅剩 README） |
| 维护状态 | **活跃**：评估当日仍有提交；changesets 发布流（v1.3.1）；issue 模板 + 自动分诊 workflow（needs-info / triage-label / release）；SCOPE.md 设有明确的收录门槛（真实会话失败 + 契合理念） |
| 安全审查 | 敏感模式扫描 42 处命中，逐一核对**全部良性**：wizard 的凭据处理属防御性设计（隐藏输入 `ask_secret`、`confirm` 门、`bash -n`/shellcheck 静态验证、禁止 agent 代跑）；diagnosing-bugs 的 Redact 段是脱敏纪律本身；其余为文档示例（`process.env.STRIPE_KEY`）与误报（teach 的 "retrieval"、scaffold-exercises 的路径）。**无网络外传、无包安装、无 base64/eval 混淆、无破坏性命令、无凭据硬编码** |
| 本次决策建议 | 高价值吸收候选 **2** 项、中价值借鉴候选 **4** 项（均仅建议，不实施）；其余不吸收 |

## 二、评估框架（沿用先例）

1. **高价值** — 填补真实缺口，方法论可直接吸收
2. **中价值** — 方法论可借鉴，非直接复制
3. **低/无价值** — 平台特定 / 个人写作 / 已内化 / 依赖外部工具 / 已废弃

吸收方式：以原生资产重写（skill-policy），不复制三方文件。

对照的 ai-system 现有资产：`skills/` 34 项（含 grilling、wayfinder、handoff、implement、bugfix、task-splitter、skill-author 等）、`governance/standards/` 9 域（java/api/python/common/database/go/mq/architecture/dependency-version）、`templates/runtime/` 18 项。

## 三、与 2026-08-01 先例的差异（依据 CHANGELOG v1.2.0–v1.3.1 与快照核对）

| 变更 | 明细 | 影响 |
|---|---|---|
| 更名+扩写 | `writing-great-skills` → **`writing-for-agents`**（81 行 SKILL.md + SKILL-MECHANICS.md），并改为 model-invoked | 先例吸收其前身；本次按增量重评，见 §四 高价值 |
| 转正 | `pr`、`retro`、`implement-spec` 自 in-progress 转正入 engineering；`to-questionnaire` 转正入 productivity | 先例未评估，本次纳入分类 |
| 删除 | `resolving-merge-conflicts` 删除；`deprecated/` 清空（design-an-interface、qa、request-refactor-plan、ubiquitous-language 已移除；batch-grill-me、edit-article、obsidian-vault 亦已删除） | 先例"已废弃/个人写作"各项随之落库，无需再跟踪 |
| 增量 | `diagnosing-bugs` 新增 **Redact** 段（v1.2.3）：展示命令/输出/工件前先脱敏（`<REDACTED>`、循环基于环境变量、auth 头只引信号行） | 见 §五 |
| 命名约定 | `CONTEXT.md`/`CONTEXT-MAP.md` → `GLOSSARY.md`/`GLOSSARY-MAP.md`（波及 domain-modeling 等 11 个技能） | 先例借鉴 domain-modeling 时如落地需对齐新名 |
| 维持原判 | 先例已判定的 24 项维持：已吸收 4（grilling、diagnosing-bugs、writing-great-skills→更名项、codebase-design）+ 已借鉴 4（to-tickets→task-splitter、tdd→testing 标准、code-review→review/smell-baseline、domain-modeling→rfc+grilling）+ 不吸收 16 | grilling 30 行（仅轮次模板加 `---` 分隔、去 em-dash，格式微调）；codebase-design 114 行、tdd 38 行、to-tickets 105 行、code-review 89 行、domain-modeling 74 行，职责未变 |

## 四、本次新评估 14 项分类

### 高价值（2 项，吸收建议 = 决策选项，不实施）

| skill | 内容 | 真实缺口 | 建议落点（原生重写） |
|---|---|---|---|
| **writing-for-agents**（81 行 + SKILL-MECHANICS.md，增量） | 面向 agent 文档的完整写作纪律：context pointer 双职责（是什么 + 哪些分支触发）、双负载（context load / cognitive load）、信息层级三级阶梯（in-file step / in-file reference / disclosed reference）、步骤完成判据（clarity × demand，防 premature completion）、leading word（复用预训练先验；negation 是失败模式，正向表述优先）、pruning（单一事实源、环境即事实源 vs 缓存、no-op 判定、sediment 警示） | ai-system 本体即治理系统，runtime 模板 / skills / standards 全是 agent 消费文档；skill-author 已吸收前身（invocation 设计），但新增的这批杠杆直接针对"模板膨胀与失真"这一真实维护面（Value-Burden Check、CONTEXT_LOADING 均为此服务） | `skills/skill-author/design.md` 增补 + `governance/standards/common/` 文档规范扩展；SKILL-MECHANICS.md 的 invocation 矩阵并入 skill-author |
| **retro**（44 行，新增） | 会话复盘 → 改进 **agent 环境**而非代码：navigation pointer / automated checks / coding standards / AGENTS.md 瘦身 / tool economy / no-ops / information access 七类；核心规则"机械违规→确定性检查（linter/pre-commit/CI），CODING_STANDARDS.md 只留真判断题"；"仓库无任何 guardrail 本身即发现" | ai-system 的 REFLECTION_RULES（五问）+ 诊断日志只做**单次运行**自检并落日志，没有把**反复出现的摩擦**转化为持久环境资产（检查/规范/导航指针）的回路；诊断日志"下一步建议"目前是人工挂起的悬空钩子 | `governance/REFLECTION_RULES.md` 增补复盘→资产回路（或原生重写为 `skills/retro/`），机械违规检查对接 repo-lint / check 门禁 |

### 中价值（4 项，方法论借鉴，非直接复制）

| skill | 借鉴点 | 建议落点 | 不直接复制的理由 |
|---|---|---|---|
| to-questionnaire（54 行） | "grill the send, not the subject"：知识持有人不是用户时，把待定决策转成**发现式问卷**（Purpose/Context/How to answer/主题分组/答案占位/why-this-matters），最重要优先（异步可能只有一轮） | 并入 `skills/grilling/` 作为分支（用户答不出时的出口），或独立 productivity 技能 | 触发场景（决策依赖第三方）在 ai-system 尚未高频出现 |
| wizard（44 行 + template.sh） | 仅人工可执行步骤（开通服务/凭据/割接）的 **HITL 向导**模式：stage 进度、逐段确认、密文输入、幂等 .env 写入、不可逆动作前 confirm、agent 只静态验证不代跑 | templates/runtime 新模板或 `skills/wizard/` 原生化 | template.sh 是 bash + gh CLI；ai-system 主环境为 PowerShell（有 WSL），壳层需重做评估 |
| pr（170 行） | PR/MR 描述模板三段式：Summary（最小可视化：伪代码/调用树/组件树/文件树/Mermaid/diff 五选一）+ Evidence（before/after）+ **Merge Danger**（one-way/two-way door + blast radius 一词） | `templates/runtime/` review/release 模板或 mr-feedback 扩展文档 | ai-system 走 Codeup MR 流，模板需适配 codeup-submit-mr |
| improve-codebase-architecture（71 行） | 架构扫描回路：git log 热区定范围（YAGNI）→ sub-agent 有机探索摩擦点 → deletion test 筛选 → 候选卡报告（Files/Problem/Solution/Benefits/before-after 图/推荐强度三档）→ grilling 决策循环；ADR 冲突仅在"摩擦足够大"时重开 | `skills/architecture/` 扫描入口，复用已吸收的 design-review/vocabulary.md | 词汇表已内化（先例）；HTML 报告属展示层，落点只需候选卡结构 |

### 低/无价值（8 项，含原因）

| skill | 原因 |
|---|---|
| implement（17 行） | 与本地 `skills/implement/` 同名同职责，已内化 |
| implement-spec（40 行） | 依赖后台并行 subagent + worktree + 合并器子代理；与 develop 单任务卡架构不同（同先例拒收 superpowers subagent-driven-development 的理由） |
| setup-matt-pocock-skills | 该仓库自举配置（tracker/标签/文档布局），资产特定 |
| chief-of-staff / claude-handoff / loop-me | in-progress；依赖 Claude CLI 后台代理与个人工作流 |
| handoff（16 行） | 与本地 `skills/handoff/`（CONTEXT_RETENTION 版）重叠，已内化；其"redact 敏感信息"一句与"suggested skills"节可作为微增项记入本地 handoff，不构成吸收 |
| wait-what（7 行） | 个人沟通偏好（ASD-STE100 复述）；GLOSSARY 复用习惯可随手用，非资产 |

## 五、已吸收项增量

| skill | 增量 | 处置 |
|---|---|---|
| diagnosing-bugs（138 行） | v1.2.3 新增 **Redact** 段：展示前脱敏、凭据留在环境变量、auth 头只引信号行；hitl-loop.template.sh 的 capture 会回显，签名类输入保持为 step | 与 2026-08-08 自 johnqtcg/awesome-skills 吸收的 log-analyzer **PII 脱敏**（bugfix/workflow.md Stage 2.4a）部分重叠；增量仅"捕获工件（HAR/log/core dump）与 auth 头"颗粒度。**触发条件**：bugfix 流程出现凭据进入捕获工件的风险时，对齐补齐 |

## 六、不吸收项及原因（汇总）

- **本次新增不吸收**：§四 低/无价值 8 项（implement、implement-spec、setup-matt-pocock-skills、chief-of-staff、claude-handoff、loop-me、handoff、wait-what）。
- **先例维持不吸收 16 项**（判定沿用 2026-08-01，此处仅列类目）：平台特定 4（git-guardrails-claude-code、setup-pre-commit、migrate-to-shoehorn、setup-ts-deep-modules）；个人写作 4（writing-beats、writing-fragments、writing-shape、scaffold-exercises；edit-article、obsidian-vault 已被上游删除）；已内化 2（grill-me、grill-with-docs）；依赖外部工具 4（triage、to-spec、ask-matt、wayfinder——tracker 依赖，路由由菜单承担）；工程方法论 2（prototype、research——通用纪律，explore/analysis 已覆盖）。
- **misc/ 桶整体冻结**：上游 SCOPE.md 明示 "frozen and unmaintained, every issue is closed"，不建议再从中取材。

## 七、后续触发条件（Evolution Principle：不预先引入）

| 项 | 触发条件 |
|---|---|
| writing-for-agents 增量吸收 | 下一轮 skill-author 迭代 / 任一 runtime 模板出现膨胀或失真问题时即触发（该来源持续活跃，可按版本跟踪） |
| retro 吸收 | 诊断日志"下一步建议"出现**重复同类摩擦** ≥2 次，或某次会话暴露"检查应存在而不存在"的真实缺陷时 |
| to-questionnaire | grilling 会话因用户不具备答案而停滞首次发生时 |
| wizard | 出现"仅人工可执行"的配置/凭据/割接步骤且 AI 反复被重复解释时 |
| pr | MR/PR 描述质量成为 review 摩擦时 |
| improve-codebase-architecture | 出现真实架构重构需求时 |
| implement-spec（并行子代理实现） | 沿用先例触发：平台并行子代理能力稳定使用且需并行开发 |
| diagnosing-bugs Redact 对齐 | bugfix 捕获工件出现凭据暴露风险时 |

## 八、吸收决策选项（供用户决定，本报告不实施）

| 选项 | 含义 | 本轮适用对象 |
|---|---|---|
| **直接吸收** | 以原生资产重写同名能力（skill-policy，不复制三方文件） | writing-for-agents（并入 skill-author）、retro（并入 REFLECTION_RULES 或原生 skills/retro/） |
| **派生扩展** | 以最接近的现有资产为基座改造 | to-questionnaire（grilling 分支）、pr（review/release 模板或 mr-feedback 适配）、improve-codebase-architecture（architecture 扫描入口） |
| **新建** | 确认无近亲后新建原生资产 | wizard（ai-system 无对应资产，壳层需按 PowerShell/WSL 重建） |

任一选项确认后按 skill-policy 走提案与实现流程；本轮守护栏仅评估，到此为止。

## 九、证据与校验

- **克隆**：`git clone --depth 1 https://github.com/mattpocock/skills` → `%TEMP%\skill-assess-mattpocock-184959`，退出码 0；`git rev-parse HEAD` = `59db609eb1e18aaf59b63284d0e52255aff0c63c`。
- **盘点**：递归 `Get-ChildItem -Filter SKILL.md` 计 38 个；分桶计数 20/7/7/4；`skills/deprecated/` 仅 README.md。全量 frontmatter（name/description/disable-model-invocation）已读取。
- **安全扫描**：对 skills/、scripts/、.github/ 递归扫描 10 类敏感模式（curl/wget/Invoke-*、npm|pip|npx install、base64、rm -rf、git push --force、eval、AWS/API_KEY/SECRET/credential、.env、chmod 777、sudo），42 处命中逐条核对均为良性（详见 §一）；scripts/（link-skills.sh、list-skills.sh、sync-plugin-version.mjs）为仓库自身工具，非技能载荷；.github workflows 为 issue 分诊与发布自动化。
- **维护证据**：CHANGELOG.md 55,806 字节、v1.2.0→v1.3.1 连续发布；issue 模板（bug/idea/config.yml）与 needs-info/triage-label/release workflows；SCOPE.md 收录门槛（真实会话失败 + 契合理念，拒绝推测性改进）。
- **检索**：gh CLI 本机不可用，GitHub search 以 web_search 替代（1 次，配额 3 次）：确认来源存续与第三方活跃信号（AI Hero newsletter ~60,000 订阅、第三方评测文章）。
- **对照**：ai-system 侧 skills 34 项 / standards 9 域 / templates 18 项清单已实测（见 §二）；先例报告全文已读取并对齐框架。
- **临时目录清理**：见诊断日志记录的执行结果。
