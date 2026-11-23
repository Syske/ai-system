# 三方 Skill 来源评估报告 — ayghri/i-have-adhd（ADHD-friendly 输出塑形）

- 日期 / Date: 2026-11-23
- 来源 / Source: https://github.com/ayghri/i-have-adhd（输入 `git@github.com:ayghri/i-have-adhd.git`）
- 快照 / Snapshot: `git clone --depth 1` → HEAD `1ecea1993b7fce257ffbd686c070948b5e07eda6`（最后提交 2026-10-11 11:03 -0500，"Merge pull request #251 … french-translation"），版本 `v0.4.1`，LICENSE MIT
- 命令 / Command: `skill-source`
- 原则 / Principle: Evolution Principle（只基于真实缺口吸收，不预先引入）
- 守护栏 / Guardrail: 本报告**只评估与分类，不实施吸收**。吸收决策走 skill-policy，以原生资产重写，不复制三方文件。

---

## 一、结论速览

| 项 | 结果 |
|---|---|
| Skill 总数 | **1**（单 skill 仓库：规范源 `skills/i-have-adhd/SKILL.md` 142 行 / 7,201 字节；`.cursor/skills/i-have-adhd/SKILL.md` 为**逐字节相同的镜像**；无其他 `SKILL.md`） |
| 附属资产 | 多平台插件管线（`.claude-plugin/` `.codex-plugin/` `.agents/` `.cursor/` `.opencode/` + qwen/kimi/gemini/grok 清单）、hooks（`always-on.mjs/.sh/.ps1`）、Pi/OMP 扩展（`extensions/i-have-adhd.ts`、`context-compat.ts`）、自带评测（`evals/`、`scripts/judge.py`、`run_evals.py`）、`INSTALL.md` 910 行 |
| 维护状态 | **活跃且高热度**：~61.8k stars / ~3.6k forks / 103 open issues（第三方统计）；创建 2026-05-13，持续发版（v0.4.1，2026-10-19）；多平台（Claude Code / Codex / Cursor / Gemini / OpenAI / Kimi / Qwen / Grok / OpenCode / Pi / OMP）；被 pydantic/pydantic-ai、CopilotKit、dwahdany/claude-skills 等**内联引用** |
| 安全审查 | 扫描敏感模式后**逐条核对全部良性**：`SKILL.md` 为**纯指令文本**（无 shell / 无文件写 / 无网络 / 无凭据）；hooks 与扩展均为**用户显式 opt-in**（需创建 `.i-have-adhd-always` 标志或运行命令）且**失败安全**（异常 `exit 0`，不阻断会话）；`scripts/*` 为开发期评测工具（调用模型子进程统计 token），`check_pi_extension.py` 仅按环境变量名过滤，**无凭据处理、无数据外传、无自动装包、无破坏性命令** |
| 关键前置发现 | 步骤 0 去重检索：本地**无同名/近亲 skill**；最接近的活性资产是 `governance/standards/common/output-discipline.md`（已内化"丢弃填充/套话、保留结论/证据"维度），与本来源**部分重叠但不重合** |
| 本次决策建议 | **高价值 0 项、中价值 3 项、低/无价值 5 项**（均仅建议，不实施）。**不建议整套吸收、不建议新建常开式输出 skill**；建议以**派生扩展**方式将"回复塑形"方法论并入既有 `output-discipline.md` |

---

## 二、步骤 0：去重检索结果（决定性前置）

| 检索方向 | 结果 |
|---|---|
| 本地 skills 树 | `find skills -maxdepth 2 -name "SKILL.md"` → 33 个顶层 skill（含 `architecture/` 容器）；`grep` 全部 frontmatter description → **无 `i-have-adhd` / 无"输出塑形 / action-first"近亲** |
| 本地最接近资产 | `governance/standards/common/output-discipline.md`：已内化"丢弃填充/客套/过程叙述/重复总结"，以及"永不丢弃结论、证据、约束、风险、验证结果、用户决策请求"。**覆盖本来源的 drop/keep 维度，但不覆盖结构塑形维度**（见 §五） |
| 本地其余相关 | `skills/handoff/`（Keep/Drop 优先级，面向会话交接而非单条回复塑形）、`governance/standards/common/*`（无输出语气/时间估计/成果可见性条目） |
| 远程检索 | 3 次 web 检索（配额内）：确认仓库存续、~61.8k stars、v0.4.1、多平台安装说明；并确认被多个知名仓库内联 vendored（pydantic/pydantic-ai、CopilotKit、dwahdany/claude-skills），**来源真实且被广泛引用** |

**判定**：本地不存在**活性近亲**，允许继续评估；但最接近的 `output-discipline.md` 已占据"drop/keep"这一半，本来源的增量价值集中在"结构塑形"那一半 → 决定其整体定级为**中价值（借鉴）而非高价值（直接吸收）**。

---

## 三、评估框架（沿用先例）

1. **高价值** — 填补真实缺口，方法论可直接吸收
2. **中价值** — 方法论可借鉴，非直接复制
3. **低/无价值** — 平台特定 / 个人写作 / 已内化 / 依赖外部工具 / 已废弃

吸收方式：以原生资产重写（skill-policy），不复制三方文件。

对照基线：`skills/`（33 顶层 skill）、`governance/standards/common/`（含 `output-discipline.md`）、`governance/AI_OPERATING_RULES.md`、`templates/runtime/`、`tools/`。

---

## 四、来源内部一致性核查

方法论**内部自洽、工程质量高**，无明显矛盾（与 darwin-skill 的文本漂移相反）：

- 10 条规则 + "何时打破规则" + "发送前检查"三层结构清晰，规则之间无冲突。
- **关键完整性护栏到位**：Rule 9 明确"Never omit relevant items when completeness matters. This rule shapes presentation only; it must not limit analysis, search, tool results, candidate generation, or retained information"——即列表封顶**只塑形、不削减**，与 ai-system `output-discipline.md` 的"正确性 > 完整性 > 可审计性 > 简洁性"优先级**方向一致**，不构成证据丢失风险。
- "何时打破规则"含两条元纪律：**"规则与任务冲突 → 任务胜，形状保留"**、**"规则与 harness 冲突 → 系统提示词高于本 skill"**，属稳健的越权护栏。

**结论**：文本层本身可移植性好；但仍属**个人输出风格偏好**范畴，且与 `output-discipline.md` 有实质重叠 → **只借方法论、必须以原生资产重写，不整体复制**。

---

## 五、分类（按能力单元，共 8 项）

> 单位说明：本来源只有 1 个 skill，但内含可独立判定的塑形维度与机制；按单元分类比按"1 个 skill"分类更有决策价值。

### 高价值（0 项）

**无。** 判定依据：本来源是**面向读者的输出风格偏好技能**，而非开发方法论/治理能力。其"drop/keep"纪律已由 `output-discipline.md` 内化；其余增量维度（结构塑形、语气、发送前清理）属**可借鉴的呈现层方法**，不构成需要"直接吸收为独立原生 skill"的系统级真实缺口。按 Evolution Principle，不因"做得更好"而吸收。

### 中价值（3 项，方法论借鉴，非直接复制）

| 单元 | 借鉴点 | 对照 ai-system 的真实缺口 | 建议落点（原生重写） | 不直接复制的理由 |
|---|---|---|---|---|
| **M1. 回复结构塑形** | Rule 1 首行即给下一步动作；Rule 2 多步任务编号、一步一动作；Rule 3 末尾给一个 ≤2 分钟的下一步；Rule 5 每轮复述状态（"第 3/5 步完成"） | `output-discipline.md` 只规定"丢什么/留什么"，**未规定回复的结构骨架**（如何让"下一步"在首行可见、多步如何编号、跨轮状态如何不丢） | `governance/standards/common/output-discipline.md` 增补"回复塑形"小节：action-first 首行、多步编号、跨轮状态复述；**必须显式保留**其"正确性/完整性优先、证据不可删"的前置约束 | 属呈现层方法，且须与既有 drop/keep 纪律融合；直接照搬会与其"简洁性排最后"的优先级产生语义摩擦，须重写调和 |
| **M2. 语气与可感知性** | Rule 6 具体时间估计（禁用"一点/很快"）；Rule 7 让成果可见（"现在登录支持魔法链接，试 `npm run dev`"）；Rule 8 平实错误语气（禁用"Uh oh"，给原因+修复） | `output-discipline.md` **无语气/时间估计/成果可见性维度**；"验证结果"只要求保留，未要求以"可感知的方式"呈现 | `output-discipline.md` "Must never be dropped / 呈现"节补：具体时间估计、成果可见化、平实错误陈述三条塑形指引 | 属沟通风格偏好，非强制治理；须作为"建议性塑形"而非硬规则写入，避免与证据优先冲突 |
| **M3. 发送前清理** | Rule 9 列表封顶 5（仅塑形、不削减）；Rule 10 无开场白/无收尾套话/无重复复述；pre-send check 删"宣布即将做什么"的首句、删"还需要别的吗"尾句、删"顺便"旁支、删无信息含糊词与习语 | `output-discipline.md` 的"May be dropped"已覆盖填充/客套/过程叙述/重复总结，**但未覆盖含糊副词与习语清理、也未显式标注"列表封顶不得削减完整性"** | `output-discipline.md` "May be dropped"清单增补：含糊副词（perhaps/might/could possibly）、习语（circle back 等）；并显式写入"列表封顶仅塑形、完整性优先"的护栏 | 大部分已内化，仅增量部分可借鉴；整体照搬属重复 |

### 低/无价值（5 项，含原因）

| 单元 | 原因 |
|---|---|
| **L1. 会话级持久化 / 常开机制** | "整场会话保持开启，直到 `stop adhd mode`"的 toggle 机制 + hooks `always-on.*` + 扩展的 `registerFlag/registerCommand`。ai-system 的 `output-discipline.md` 是**常驻标准**（始终生效、无需 toggle），再引入一个可切换的"输出模式"属**冗余且与既有常驻纪律冲突**；属个人偏好机制，非系统能力 |
| **L2. 多平台插件管线** | `.claude-plugin/`、`.codex-plugin/`、`.agents/`、`.cursor/` 镜像、`.opencode/`、qwen/kimi/gemini/grok 清单、`extensions/*.ts`。**平台特定**：`AI_OPERATING_RULES` 明令"ai-system assets never reference platform plugin paths""Platform skills are never copied into ai-system"，我们**不做跨 runtime 分发**，该管线无靶子 |
| **L3. "ADHD"个人风格框架与营销/安装文** | `README.md`、`INSTALL.md`（910 行）、多语言翻译、logo 等属**个人写作/分发营销**，非治理方法论，不可移植 |
| **L4. 自带评测 harness** | `evals/rubric.md`、`cases.jsonl`、`scripts/judge.py`、`run_evals.py`、`run_scenario_eval.py`：面向**本 skill 自身质量**的评测工具，依赖模型子进程调用。ai-system 已有 `skills/skill-benchmark-generator/`、`tools/repo-lint.py`、`tools/prompt-golden.py` 服务自身质量；无对应缺口，且平台绑定 |
| **L5. 与 output-discipline 已内化的 drop/keep 维度重叠** | Rule 4 抑制旁支、Rule 1/3 保留"决策/下一步请求"、Rule 10 无开场/收尾——**均已在 `output-discipline.md` 的"May be dropped / Must never be dropped"内化**。"何时打破规则"的护栏（破坏性动作先确认、调试螺旋停手、任务胜于规则、系统提示词高于 skill）亦与 ai-system 的 Confirm/protected-paths、Failure Handling、`output-discipline.md`"never replaces those contracts"一致，**无新增缺口** |

---

## 六、高价值候选的安全与来源审查（步骤 4）

**本来源高价值候选为 0 项**，无需排序吸收的候选（上限 10 不触发）。

对唯一 skill 及附属可执行文件仍执行安全审查，结论如下：

| 审查项 | 结果 |
|---|---|
| `SKILL.md`（142 行） | **纯指令文本**：无 shell、无文件写、无网络、无凭据、无包安装。可安全作为方法论参考 |
| `hooks/always-on.*`、`hooks/hooks.json` | 仅在**用户创建 `.i-have-adhd-always` 标志**后触发；读取本地 `SKILL.md` 并写 stdout；**失败即 `exit 0`，不阻断会话**。无外传、无破坏性命令 |
| `extensions/i-have-adhd.ts`、`context-compat.ts` | Pi/OMP 扩展：读取 `SKILL.md`、注入会话消息、维护 toggle 状态；`contextMessages` 对不兼容 session-manager API **容错降级**。无网络、无凭据 |
| `scripts/*.py`、`evals/*` | 开发期评测工具（配对盲判、token 统计），调用模型子进程；`check_pi_extension.py` 仅按环境变量**名**过滤键，不读取/外传值。属开发工具，非 skill 运行时载荷 |
| 维护度 | **活跃**：v0.4.1（2026-10-19）、持续 PR 合并（#251，2026-10-11）、~61.8k stars、多平台、含 evals/tests/CI、MIT |

**结论**：来源活跃、安全清洁；但其价值形态为"个人输出风格偏好 + 平台分发管线"，不满足"填补系统级真实缺口"的高价值判据。

---

## 七、不吸收项及原因（汇总）

| 类别 | 项 | 原因 |
|---|---|---|
| 个人偏好机制 | L1 常开会话 toggle + hooks | 与常驻 `output-discipline.md` 冗余冲突；非系统能力 |
| 平台特定 | L2 多平台插件管线 / 镜像 | ai-system 不引用平台插件路径、不做跨 runtime 分发，无靶子 |
| 个人写作 | L3 "ADHD"框架 + README/INSTALL 营销文 | 非治理方法论，不可移植 |
| 平台绑定工具 | L4 自带评测 harness | 面向本 skill 自身质量、依赖模型子进程；ai-system 已有等价质量工具，无缺口 |
| 已内化 / 已一致 | L5 drop/keep 维度 + 打破规则护栏 | 已由 `output-discipline.md` 与 ai-system Confirm/Failure Handling 覆盖，无新增缺口 |
| 整体 | 整套 skill（含常开机制 + 平台管线） | 属个人输出风格偏好，非开发方法论；按 Evolution Principle 不整体吸收 |

---

## 八、后续触发条件（Evolution Principle：不预先引入）

| 项 | 触发条件 |
|---|---|
| **M1 落地** | 出现"用户反复漏看回复中的下一步 / 跨轮状态丢失"的真实反馈（≥2 次），或 `output-discipline.md` 迭代窗口（属同类文档修订，成本极低） |
| **M2 落地** | 出现"时间估计含糊导致排期误判"或"成果不可见导致重复追问"的真实案例 |
| **M3 落地** | 出现"含糊副词/习语/套话反复出现"的回复质量问题，或 `output-discipline.md` "May be dropped"清单扩展时 |
| **M1–M3 合并落地** | 建议三者**一次性并入 `output-discipline.md` 的"回复塑形"小节**，作为建议性塑形指引，并**显式保留**其"正确性/完整性优先、证据不可删"前置——避免塑形规则侵蚀证据 |
| **L1（常开 toggle）** | **不推荐**。除非未来确有"输出纪律需按会话切换"的强需求，且与常驻标准的设计冲突被显式解决 |
| **L2（平台管线）/ L4（评测 harness）** | **不推荐**。平台分发与自评测均无对应缺口；若需跨 runtime 分发能力，须另立治理决策（非本来源范围） |

---

## 九、吸收决策选项（供用户决定，本报告不实施）

| 选项 | 含义 | 本轮适用对象 |
|---|---|---|
| **直接吸收** | 以原生资产重写同名能力（skill-policy，不复制三方文件） | **本轮无推荐项**。无高价值单元；本来源为个人输出风格偏好，不满足"填补系统级真实缺口"的直接吸收判据 |
| **派生扩展** | 以最接近的现有资产为基座改造 | **M1 + M2 + M3** → 以 `governance/standards/common/output-discipline.md` 为基座，增补"回复塑形"小节（action-first、多步编号、跨轮状态、具体时间估计、成果可见、平实错误语气、含糊词/习语清理、列表封顶护栏），**原生重写、不复制**，并显式保留其证据/完整性优先 |
| **新建** | 确认无近亲后新建原生资产 | **本轮无推荐项**。不建议新建常开式"输出风格 skill"——与常驻 `output-discipline.md` 冗余冲突，且属个人偏好机制；塑形能力以扩展既有标准承载更符合 Single Source of Truth |

不作为选项：整套吸收 i-have-adhd（含常开 toggle、平台插件管线、评测 harness）。理由见 §七。

---

## 十、证据与校验

- **克隆**：`git clone --depth 1 git@github.com:ayghri/i-have-adhd.git /tmp/i-have-adhd-skill-src-*`，退出码 0（SSH 一次成功）；`git rev-parse HEAD` = `1ecea1993b7fce257ffbd686c070948b5e07eda6`；`git log -1` = 2026-10-11 11:03:54 -0500（PR #251 合并，french translation）。
- **盘点**：`find . \( -iname SKILL.md -o -iname skill.md \)` → 仅 2 处（`skills/i-have-adhd/SKILL.md`、`.cursor/skills/i-have-adhd/SKILL.md`），`diff` **逐字节相同** → **skill 计数 = 1**（.cursor 为镜像）。`SKILL.md` 142 行 / 7,201 字节；`INSTALL.md` 910 行；`README.md` 107 行；`package.json` version `0.4.1`、keywords 含 `pi-package`、声明 `pi.skills/pi.extensions`。
- **本地对照（实测非假设）**：`find skills -maxdepth 2 -name SKILL.md` → 33 顶层 skill；全量 `grep` frontmatter description → **无输出塑形/action-first/adhd 近亲**；`output-discipline.md` 全文已读，确认其覆盖 drop/keep 维度、未覆盖结构塑形维度。
- **安全扫描**：对 `SKILL.md` + `hooks/*` + `extensions/*` + `scripts/*` 执行敏感模式 grep（curl/wget/npm/npx/pip/base64/rm -rf/reset --hard/force/eval/exec/API_KEY/SECRET/TOKEN/.env/sudo 等），命中项（`marketplace.json` 的仓库 URL、`run_evals.py` 的 token 统计字段、`check_pi_extension.py` 的环境变量名过滤）**逐条人工核对全部良性**。判定：**无凭据处理、无外传、无自动装包、无破坏性命令**。
- **维护度**：web 检索 3 次（配额内）——~61.8k stars / ~3.6k forks / 103 open issues；创建 2026-05-13；v0.4.1 发布 2026-10-19；被 pydantic/pydantic-ai、CopilotKit、dwahdany/claude-skills 内联 vendored。
- **临时目录清理**：`/tmp/i-have-adhd-skill-src-*` 克隆目录已删除（见诊断日志）。
