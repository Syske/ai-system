# Change Proposal: P118 — 会话命名规范（Session Naming Discipline）

| Field | Value |
|---|---|
| Status | **Implemented**（2026-12-19 实施完成） |
| Type | Doc（治理规则正文 + `aic` 入口指针；零代码改动） |
| Author | AI Maintainer |
| Created | 2026-12-19 |
| Reference | 用户 2026-12-19 任务「变更规格（R1）」：OPERATIONS.md §1.9 增会话命名 bullet（单一来源）+ `skills/aic/SKILL.md` 加指针行；外部交付物与顺序：P-proposal → 批准 → 实施（上述两文件）→ 实施记录 + check.py/repo-lint/path-audit 输出；DSH 侧 agent 自动 rename 属 R3（插件）本次不做 |
| Process | OPERATIONS §12 Change Management |

---

## 1. Problem

AI 会话的首条消息没有统一命名格式，会话标题只能依赖 DSH 默认回退（首条消息/自动摘要），并行会话在列表里难以辨认、检索与按 workflow/project 归组。

- 现行 `OPERATIONS.md` §1.9 Cross-Cutting Discipline 没有会话命名条目（仅有 Context loading order / Change control / Every completion reports Deviations 三条）。
- `skills/aic/SKILL.md` 的「规则在哪（指针）」表也没有会话命名入口，AI 不知道存在该规则。
- DSH 行为前提：会话标题默认回退承接首条消息；用户显式 rename 会 pin 标题——因此命名约定必须约束「首条消息」这一层，且不能依赖标题被自动改写。

## 2. Root-Cause

- **规则缺失**：命名语法与唯一来源从未写入规则层，首条消息格式由各会话自由决定。
- **入口未暴露**：`aic` 作为入口路由，其「规则在哪」表未指向该规则，AI 无法在开工时发现。
- **单一来源约束**：命名语法规格只能存在一处（`OPERATIONS.md` §1.9）；`aic` charter（L10）明确禁止复述规则正文，只能放指针行。若把语法抄进 `aic` 或多处文档，会产生漂移与第二权威。

## 3. Options

### 3.1 外部成熟实践

> 调研日期 2026-12-19。依据来自可检索的官方文档与公开 issue/PR 摘要。

**采纳**

| 外部做法 | 可查出处 | 为什么适合本系统 |
|---|---|---|
| 会话可显式命名/重命名并 pin 标题（`claude -n <name>`、`/rename <name>`、session picker 显示自定义名） | Claude Code Docs "Manage sessions"（code.claude.com/docs/en/sessions）；openai/codex PR #8991 "Conversation naming"（`/rename my_session`） | 与 DSH「用户显式 rename 会 pin 标题」一致；自动标题不可靠时，规则约束首条消息即可稳定承接默认标题 |
| 首条消息结构化前缀（用户建议首条消息以 `ProjectName` 开头以对抗模糊自动标题——feature request，非已交付行为；插件从首条 prompt 生成 `<project> - <topic>` 标题） | anthropics/claude-code issue #37777（feature request）；brunobola-portfolio/claude-session-namer README | 支持 `[<workflow>] <project> <change|topic>`：机器可读前缀 + 既有 workflow 词表，无需新词表 |
| 前缀标签复用既有命名约定（commit convention 的 `type(scope): subject` 形态；OpenSpec change-id 既有命名） | 通用工程惯例 + 本仓既有 workflow 命名（`config/workflow-registry.yaml`、`workflows/README.md`） | workflow 取既有 workflow 命名（按 `config/workflow-registry.yaml`，如 `prepare`/`spec`/`review`），维护会话用 `maintain`（命令，非 workflow）；避免新增第二套词表；语法只在 §1.9 定义 |

**不采纳**

| 不采纳 | 理由 |
|---|---|
| agent 自动 rename 插件（R3） | 属 R3（插件）范围，本次 R1 不做；规则层不依赖运行时代码，插件可后置接入且不改本规则正文 |
| 在规则正文硬编码会话标题长度上限 | 上限属 DSH 配置，不在本节硬编码；只给 ≤40 字符建议（只取引导词） |
| 新建独立命名规范文档或第二套 workflow 词表 | 违反单一来源（`governance/SOURCE_OF_TRUTH.md`）；规则正文只落 OPERATIONS §1.9，workflow 取既有命名（按 `config/workflow-registry.yaml`） |
| 在 `skills/aic/SKILL.md` 复述命名语法 | 违反 `aic` charter L10「规则只引用、不复制」；只加一行指针 |

**映射**

- 规则层：`OPERATIONS.md` §1.9 Cross-Cutting Discipline 唯一正文来源。
- 入口路由：`skills/aic/SKILL.md`「规则在哪」表一行指针（`| 会话怎么命名 | OPERATIONS.md §1.9 |`）。
- 无代码/模板/Runtime/Workflow 改动；DSH 默认回退承接，用户显式 rename pin 标题；DSH 自动 rename 属 R3。

### 3.2 方案对比

| 方案 | 内容 | 成本 | 风险 | 判定 |
|---|---|---|---|---|
| A. OPERATIONS §1.9 bullet + aic 指针（推荐） | 规则正文一处 + 指针一行，零代码 | 极低（2 文件各 1 行） | 首条消息前缀需人工遵守 | **推荐** |
| B. 新建独立规范文档 + 多处引用 | 单独文档定义语法，OPERATIONS/aic 指向它 | 中（新增文档 + 索引） | 第二权威与漂移，违反单一来源 | 不采纳 |
| C. DSH 插件自动 rename | 插件在首条消息后自动改写标题 | 高（跨仓插件开发） | 属 R3，超范围；依赖 DSH 配置上限 | 不采纳（归 R3） |

## 4. Recommendation

选 **A**：最小改动、单一来源、零代码。规则正文只写入 `OPERATIONS.md` §1.9，`skills/aic/SKILL.md` 只加指针行；长度建议（≤40 字符）与语法示例随规则正文给出，不硬编码 DSH 配置上限。

## 5. Proposed Changes

1. `ai-system/OPERATIONS.md` §1.9 Cross-Cutting Discipline 增一条 bullet（建议原文，实施时照录）：

   > 会话命名：首条消息以 `[<workflow>] <project> <change|topic>` 开头（如 `[review] ai-system P117`），交 DSH 会话标题的默认回退承接；用户显式 rename 会 pin 标题。语法规格以本节为唯一来源。

   同节紧接一行语法说明（与 bullet 同属 §1.9 原文，实施时一并写入）：

   > 语法：`[<workflow>] <project> <change|topic>`；`<workflow>` 取既有 workflow 命名（按 `config/workflow-registry.yaml`，如 `prepare`/`spec`/`review`），维护会话用 `maintain`（命令）；总长建议 ≤ 40 字符（只取引导词；具体上限属 DSH 配置，不在本节硬编码）。

   **照录边界**：写入 `OPERATIONS.md` §1.9 的原文 = bullet + 上述「语法：…」行（两处同属 §1.9）；`aic` 仅加指针行，不抄语法或正文。

2. `ai-system/skills/aic/SKILL.md`「规则在哪（指针）」表加一行（仅指针，不复述正文）：

   ```markdown
   | 会话怎么命名 | `OPERATIONS.md` §1.9 |
   ```

3. **不动**：无代码改动；DSH 侧「agent 自动 rename」属 R3（插件），本次不做。

## 6. Validation Plan

- 提案门禁：`python3 tools/proposal-audit.py` 对 P118 无 gate error（Status/Review Log/§3.1 外部实践/模板结构）。
- 实施后：
  - `python3 tools/check.py --profile=change --scope=repo` 输出（PASS/error/warn）；
  - `python3 tools/repo-lint.py` 输出；
  - `python3 tools/path-audit.py` 输出（0 broken）。
- 人工核对：
  - 规则正文只出现在 `OPERATIONS.md` §1.9 一处；`skills/aic/SKILL.md` 仅指针行，无语法复述；
  - `git diff --stat` 仅涉及上述两文件；
  - 示例 `[review] ai-system P117` 长度 ≤ 40 字符。

## 7. Risks

| 风险 | 缓解 |
|---|---|
| 首条消息前缀冗长影响可读性 | 建议 ≤40 字符、只取引导词；语法与示例随规则正文给出 |
| DSH 标题长度上限变化 | 规则不硬编码上限（属 DSH 配置），只给建议值 |
| 规则正文与指针漂移 | 唯一来源声明 + `aic` charter L10（只引用不复述）+ 实施核对两文件 |
| 未批准先改规则文件 | 严格按顺序：提案批准后才实施两文件 |

---

## Review Log

| Reviewer | Decision | Date |
|---|---|---|
| User (AI Maintainer operator) | **Pending** | 2026-12-19 |
| User (AI Maintainer operator) | **Approved**（复核 N1–N4 已修，可批准实施） | 2026-12-19 |

---

## Implementation Record (2026-12-19)

授权:用户 2026-12-19 复核通过并批准实施。

**实施(两文件,零代码改动)**:

1. `OPERATIONS.md` §1.9 Cross-Cutting Discipline 末尾增会话命名 bullet + 紧接「语法：…」纯文本行（不改成第三条 bullet；两行同属 §1.9 唯一来源）：bullet 照录提案原文；语法行为 `语法：[<workflow>] <project> <change|topic>；<workflow> 取既有 workflow 命名（按 config/workflow-registry.yaml，如 prepare/spec/review），维护会话用 maintain（命令）；总长建议 ≤ 40 字符（只取引导词；具体上限属 DSH 配置，不在本节硬编码）。`
2. `skills/aic/SKILL.md`「规则在哪（指针）」表在「两个来源冲突时听谁的」之后新增一行：`| 会话怎么命名 | \`OPERATIONS.md\` §1.9 |`（仅指针，无规则正文/语法复述）。
3. **不动**：无代码改动；DSH 侧「agent 自动 rename」属 R3（插件），本次不做。

**验证**:

- `python3 tools/check.py --profile=change --scope=repo` → `PASS: 0 error(s), 38 warning(s), 17 skipped`
- `python3 tools/repo-lint.py --repo-root .` → `Skills: 41 | Files: 41 | BLOCKERS: 0 | ERRORS: 0 | WARNINGS: 185 (baseline 199, new 0)`
- `python3 tools/path-audit.py` → `OK: no broken path dependencies`（BROKEN 0 / ABSOLUTE OUTSIDE 0）
- `python3 tools/proposal-audit.py` → `GATE ERRORS (0)` / `GATE WARNINGS (0)`
- 人工核对：diff 仅涉及 `OPERATIONS.md` 与 `skills/aic/SKILL.md`；语法规格仅出现在 `OPERATIONS.md` §1.9；`aic` 仅指针行；示例 `[review] ai-system P117` 长度 24 字符 ≤ 40。
