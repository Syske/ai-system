# Change Proposal: P114 — 回复塑形维度吸收（i-have-adhd M1–M3：action-first / 多步编号 / 跨轮状态 / 具体估计 / 成果可见 / 平实错误 / 清理含糊词）

| Field | Value |
|---|---|
| Status | **Implemented** |
| Type | Doc（`governance/standards/common/output-discipline.md` 增补"回复塑形"小节；**零新工具 / 零新资产 / 零存量技能改写 / 零新命令**） |
| Author | AI Maintainer |
| Created | 2026-11-23 |
| Reference | 用户 2026-11-23 指令（`skill-source` 评估 `ayghri/i-have-adhd` 后答复"接受建议"，授权按派生扩展落地）；来源评估 `reports/skill-sources/skill-source-2026-11-23-i-have-adhd/skill-source-report.md` §五 M1–M3 |
| Process | OPERATIONS §12 Change Management |

---

## 1. Problem

### 1.1 背景与来源

用户于 2026-11-23 完成三方来源 `ayghri/i-have-adhd` 的评估（`reports/skill-sources/skill-source-2026-11-23-i-have-adhd/skill-source-report.md`）。该报告判定：高价值 0、中价值 3（M1 回复结构塑形 / M2 语气与可感知性 / M3 发送前清理）、低无价值 5（常开 toggle、平台管线、个人写作、自评测 harness、已内化 drop/keep）。

本提案只承接 **M1–M3**（塑形方法论），不引入常开机制（L1）、平台管线（L2）、个人写作（L3）、自评测 harness（L4）、已内化 drop/keep（L5）。

### 1.2 缺口（〔A〕AIC 当前实现事实）

`governance/standards/common/output-discipline.md` 只规定**丢什么 / 留什么**（"May be dropped" / "Must never be dropped"），**未规定回复的结构骨架与语气塑形**：如何让"下一步"首行可见、多步如何编号、跨轮状态如何不丢、时间估计如何具体、成果如何可见、错误如何平实陈述、含糊词/习语如何清理。用户答复"接受建议"即判定该塑形维度存在可借鉴的真实缺口。

## 2. Root-Cause

P70（Implemented）建立 output-discipline 时聚焦"**内容级纪律**"（禁止复述/旁白/填充，保留结论/证据/裁决），刻意不引入"电报体/压缩指标"。其结果是：**该删的都删了，但"留下的内容如何组织才便于行动"未成文**。本提案补的正是这一层——**结构塑形（呈现层），不触碰内容级纪律与证据优先**。

## 3.1 外部成熟实践（proposal-policy §1.2 MANDATORY）

| 部分 | 内容 |
|---|---|
| **采纳 + 出处** | `ayghri/i-have-adhd`（github.com/ayghri/i-have-adhd，HEAD `1ecea19`，MIT，~61.8k stars，创建 2026-05-13）：10 条 ADHD-friendly 输出规则 + "发送前检查"。核心可采：首行给动作/决策、多步编号、跨轮复述状态、末尾单一下一步、具体时间估计、成果可见、平实错误语气、含糊词/习语清理、列表封顶仅塑形。出处可查：仓库 `skills/i-have-adhd/SKILL.md`（142 行，快照 `1ecea19`，`git rev-parse HEAD` 实测）；被 pydantic/pydantic-ai、CopilotKit、dwahdany/claude-skills 内联 vendored；其自评 rubric（`evals/rubric.md`）单列 Actionability(20%) / Concision(10%) 维度。**为何适合**：这些是**呈现层塑形**，可与 P70 的内容级 drop/keep 纪律叠加而不冲突。 |
| **不采纳 + 理由** | ① 常开 toggle / 会话持久化（`hooks/always-on.*`、`registerFlag/registerCommand`）——与常驻 `output-discipline.md` 冗余冲突，属个人偏好机制；② 多平台插件管线（`.claude-plugin`/`.codex-plugin`/`.cursor` 镜像/`.opencode`/qwen·kimi·gemini·grok 清单）——ai-system 明令不引用平台插件路径、不做跨 runtime 分发；③ 自带评测 harness（`scripts/judge.py`/`run_evals.py`）——面向本 skill 自身质量、依赖模型子进程，本仓已有等价质量工具（`skill-benchmark-generator`/`repo-lint`/`prompt-golden`）；④ "ADHD" 个人风格框架与 README/INSTALL（910 行）营销文——个人写作，不可移植。理由具体：与分层边界 / 单仓受控 / 无跨 runtime 分发三项既有约束冲突，且无消费者。 |
| **映射** | 落在 **Standards 层**（`governance/standards/common/output-discipline.md`），复用 P70 既有 "Priority / May be dropped / Must never be dropped" 结构，仅新增 "Reply shaping (structure)" 小节；受既有约束：零新资产/工具/命令、不改 runtime 阶段形态（"Where reply shape is owned" 未动）、语言门禁（标准英文、报告中文）。 |

## 3. Options

| 选项 | 内容 | 判定 |
|---|---|---|
| A. 直接吸收为独立新 skill | 新建常开式"输出风格 skill" | **否**：与常驻 `output-discipline.md` 冗余冲突，属个人偏好机制，违反 Single Source of Truth |
| B. 派生扩展既有标准（推荐） | 以 `output-discipline.md` 为基座增补"Reply shaping (structure)"小节，原生重写 | **采纳**：overlap > 60% → 扩展既有（skill-policy §2） |
| C. 不做 | 保留为待评估项 | **否**：用户已明确接受建议 |

## 4. Recommendation

**B（派生扩展）**：在 `governance/standards/common/output-discipline.md` 增补"Reply shaping (structure)"小节，merge M1–M3 的塑形方法论，**原生重写、不复制三方文件**；显式保留 P70 的"证据/完整性优先"前置与"何时塑形让步"三原则（任务胜 / harness 胜 / Priority 胜）。

## 5. Proposed Changes

1. `governance/standards/common/output-discipline.md`：在"## Must never be dropped"与"## Where reply shape is owned"之间新增"## Reply shaping (structure)"小节（约 30 行），含：首行给动作/决策、多步编号、跨轮状态复述、末尾单一下一步、具体时间估计、成果可见、平实错误语气、含糊词/习语清理、列表封顶护栏、冲突让步三原则。
2. `reports/PROPOSALS.md` + `reports/README.md`：登记本提案一行。

## 6. Validation Plan

- `python3 tools/repo-lint.py --repo-root .`（language / frontmatter / size）
- `python3 tools/proposal-audit.py`（Status 与 Review Log / Implementation Record 一致性）
- 人工走查：新小节不削弱"Must never be dropped"六项；"Priority"优先级未被改写。

## 7. Risks

| # | 风险 | 缓解 |
|---|---|---|
| R1 | 塑形规则被误用为"删证据"借口 | 新小节首段与"冲突让步"显式声明：塑形不越 Priority、不删证据/约束/风险/验证/裁决请求 |
| R2 | 与 runtime 阶段形态（`templates/runtime/*`）职责重叠 | 新小节只给"通用塑形默认"，阶段形态仍归 runtime（"Where reply shape is owned"未改） |
| R3 | 列表封顶导致遗漏 | 沿用来源护栏："仅塑形、完整性优先、绝不 omit relevant items" |

---

## Review Log

| Reviewer | Decision | Date |
|---|---|---|
| User (AI Maintainer operator) | **Approved**（答复"接受建议"，授权按派生扩展落地） | 2026-11-23 |

---

## Implementation Record (2026-11-23)

Applied per approval (OPERATIONS §12 → Implement → Validate):

1. `governance/standards/common/output-discipline.md` 新增"## Reply shaping (structure)"小节（M1–M3 原生重写，显式保留证据/完整性优先与三原则让步）。
2. `reports/PROPOSALS.md` + `reports/README.md` 登记本提案。

**Validation**: 见 §6（repo-lint / proposal-audit 结果以本运行诊断记录为准）。
