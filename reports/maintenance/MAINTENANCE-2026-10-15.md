# 系统巡检报告 — 2026-10-15（on-demand）

- 类型: 系统巡检（MAINTENANCE）
- 模式: on-demand
- 范围: 用户所填 `Scope` 非巡检范围（合法值 workflows / runtime / skills / governance / cli），实为一次**范围外的运维动作**（ai-system 发布到公司 Git 仓库）；该动作已单独确认并执行，见 §八
- 日期: 2026-10-15

---

## 一、工具校验结果（自动生成，AI 核对补充说明）

| quick-check | verdict **OK**（findings 0） |
| lint | Skills: 39 | Files: 39 | BLOCKERS: 0 | ERRORS: 0 | WARNINGS: 208 |
| path | OK: no broken path dependencies |
| extensions | Summary: 0 errors, 0 warnings |

### 指标对比（自动生成，需 AI 核对变化原因）

| 指标 | 上期 | 本期 | 变化 |
|---|---|---|---|
| Skills | 39 | 39 | = |
| Workflows | 16 | 16 | = |
| RFC | 14 | 14 | = |
| Governance | 68 | 73 | +5 |
| Templates | 27 | 27 | = |

（上期快照 timestamp: 2026-10-14T15:12:40.370344）

---

## 二、巡检发现（按严重度分级）

零 BLOCKER / 零 ERROR。

- 【信息】本次 `Scope` 非巡检范围：合法值为 workflows / runtime / skills / governance / cli，实际填入的是「将 ai-system 发布到公司 Git 仓库」。已按**范围外高影响动作**处理（先确认后执行），不当作巡检静默执行 → §八。
- 【信息】工具门禁全绿：quick-check OK / repo-lint 0-0-208 / path-audit 0 broken / workflow-command-audit 0-0-0 / check.py PASS（2 个既有提示类 WARN）。
- 【信息】仓库指标较上期仅 Governance 68→73（+5，新增治理文件），其余持平；maintain-delta 判定 CHANGED（自 2026-10-14 起 14 提交 / 221 文件，区域 cli, config, governance, reports, skills, templates, tools）。
- 【低】repo-lint WARN 208 为存量（Rule 2 英文代码注释），与上期持平；预防机制已有登记，不在本次清洗。
- 【低】远端推送规则 WARN：提交作者/提交者邮箱与推送账号邮箱不一致（WARN 级，未阻断推送）→ 消除需仓库管理员放宽规则或后续提交改用一致的邮箱；重写历史会改变全部 SHA，与「保留历史」冲突，不建议 → §八。
- 【低】Experience Inbox 有 5 个候选待 triage（本次仅读 + 源核对，晋升待确认）→ §七。

---

## 三、一致性抽查结论（逐项通过/失败）

- workflows/*.md 结构：16 份工作流（+README）均含统一节组（Purpose / Runtime / Phases / Preconditions / Inputs / Context / Outputs / Exit Criteria / Next）→ **通过**
- config/workflows/*.yaml 注册表最小化：键集 = `name / workflow / runtime / version`，未回流 `inputs/outputs/next` → **通过**（`bugfix-modes.yaml` 为 modes 定义，非注册条目）
- 引用路径存在：path-audit 0 broken（275 文件 / 988 引用）→ **通过**
- doc-vs-reality：check.py 工作流↔运行时契约一致性 PASS → **通过**
- 状态卫生：`.aic-state.yaml` 6 个项目 + 6 个 `last_change` 引用目录全部存在，`missing=none` → **通过**
- run-log 覆盖：提交前工作树干净；本次新增文件（本报告 / 状态 / 索引）将随运行日志归因 → **通过**
- 提案遗留：16 开放提案 + 4 open action item（清单见 §六）→ **记录**（处置归属见 §四）

---

## 四、修复动作与建议清单

- 本次**零就地修复动作**（检查先行；发现项均为存量或需授权执行的独立动作）。
- 已完成动作：仓库发布到公司 Git 仓库（见 §八）。
- 建议（待裁定）：
  1. 公司仓库默认分支现为 `master`（删除 `company` 后自动切换），符合预期，无需额外设置。
  2. 推送规则邮箱不一致为 WARN：如企业要求消除，由管理员放宽规则，或后续提交统一改用公司邮箱；**不建议**重写历史。
  3. Experience Inbox 5 候选：建议先裁定晋升范围，再由下轮 triage 写入正典并提交（各候选建议路由见 §七）。
  4. 16 开放提案 + 4 open action item 处置归属：延续既有登记；建议优先复核本轮新增 P92–P95。

---

## 五、quick-check 趋势（自动生成）

| 日期 | verdict | findings |
|---|---|---|
| 2026-09-24 | OK | 0 |
| 2026-09-28 | OK | 0 |
| 2026-09-29 | OK | 0 |
| 2026-09-30 | OK | 0 |
| 2026-10-10 | OK | 0 |
| 2026-10-12 | OK | 0 |
| 2026-10-13 | OK | 0 |
| 2026-10-14 | OK | 0 |
| 2026-10-15 | OK | 0 |

## 六、提案状态（自动生成）

- proposal-audit: 0 gate error / 0 warn / 16 开放提案 / 4 open action items
  - 开放: proposals/P46-TR5-DEBT-VALIDATION-MARKER.md
  - 开放: proposals/P67-STRUCTURAL-SMELL-CAPABILITY.md
  - 开放: proposals/P68-WORKQUEUE-HANDOVER.md
  - 开放: proposals/P73-CODE-REVIEW-HISTORY-REENTRY.md
  - 开放: proposals/P75-RUNTIME-TEMPLATE-SIZE-GOVERNANCE.md
  - 开放: proposals/P77-HINDSIGHT-EVALUATION.md
  - 开放: proposals/P83-RELEASE-REPORT-COVERAGE-GATE.md
  - 开放: proposals/P84-ARCHIVE-PROPOSE-LITE-FULL-TIER.md
  - 开放: proposals/P85-SPEC-TOOL-ABSTRACTION-LAYER.md
  - 开放: proposals/P86-ARCHIVE-KNOWLEDGE-BOOTSTRAP.md
  - 开放: proposals/P89-REGISTRY-GOVERNANCE-V1.md
  - 开放: proposals/P90-WORKSPACE-ANCHOR-SCOPE-DISCIPLINE.md
  - 开放: proposals/P92-CODE-REVIEW-REQUIREMENT-BRANCH-DEFAULT.md
  - 开放: proposals/P93-SESSION-HANDOFF-GOVERNANCE.md
  - 开放: proposals/P94-KNOWLEDGE-CLASSIFICATION-IDENTIFIER-SCOPE.md
  - 开放: proposals/P95-TRIAGE-GOVERNANCE-LANES.md
  - proposals/P22-WSL-ENVIRONMENT-INTEGRATION.md:144 `contexts/project.yaml` 与 `workspace.yaml` 两处 repo 路径来源统一（`repo_path_for` 仍只读 project.yaml，实际数据在 workspace.yaml）→ 仍开（季度候选 C；P58 已使 workspace.yaml 成为容器映射权威源，剩余为 `repo_path_for` 收口）。
  - proposals/P26-MAIN-CHAIN-BRANCH-RULE.md:52 分支扩展 provider（extensions/ 提供者，按需；契约已预留）
  - proposals/P28-CHANGE-ID-GENERATION.md:46 D：AI 可选生成（skill 层落点）——触发条件未到（不引入 wizard LLM，Evolution Principle）
  - proposals/P65-C2-PROFILE-SEMANTICS.md:298 C2（按需）：若业务侧提出「门禁须与 IDE 行为同源」，按 CI/批处理形态引入 IDEA 引擎基线（`format.sh`/`format.bat`，需解析 stdout 取代退出码、并处理单实例互斥与冷启动成本）—— 见 §C2 二审

---

## 七、知识生命周期（P71）

**五计数（机器 `<machine>`）**：generated / triaged / promoted / redirected / discarded = **5 / 5 / 0 / 0 / 0**

- Inbox（`governance/memory/drafts/`）本次有 **5** 个候选；本次完成「读 + 源核对」，**晋升（写入正典并提交）待用户确认**（本 run 授权动作是仓库迁移，非知识晋升）→ 偏差已登记。
- 无 discard（每条均有建议路由）；无 redirect（本轮未改派）。
- 未将任何 Inbox 候选作为"知识"引用（P71 4.10 只读硬规则）。

| # | 候选 | 来源工作流 | 类别 | 建议路由 |
|---|---|---|---|---|
| 1 | `20261014-cross-branch-merge-impact-verify` | change-impact | skill | 正典记忆/技能：合并影响面须「验语义」（依赖版本 / 构建配置 / testExcludes / 被删符号调用方），不能只看 merge-tree 冲突数 |
| 2 | `20261015-branch-level-review-cross-task-stacking` | review | skill | review 能力：分支级复审必查「跨任务改动叠加」，逐卡 PASS 不等于分支安全 |
| 3 | `20261015-contract-external-target-branch-inference` | review | standards | 与 **P92** 部分重复 → 建议 redirect 至 P92，或将「契约外推断必须记偏差」补为通用纪律 |
| 4 | `20261015-jms-topicname-checked-exception` | review | memory | java 记忆：`ActiveMQTopic#getTopicName()` 受检异常，移除 `throws/try-catch` 前须 `javap` 核实块内全部调用 |
| 5 | `20261015-review-revision-vs-branch-head` | verify | standards | 标准：评审须记被评审 commit SHA；verify/release 比对「评审 SHA vs 分支头 SHA」，漂移即触发增量 re-review |

**运行分母快照**：`metrics/by-machine/<machine>/knowledge-runs.jsonl`（watermark `20260929-170742` 不变）。
自 2026-10-14T15:25 快照新增 **3** 个仪表化运行：`change-impact-20261014-160436` / `develop-20261015-152845` / `review-20261015-183140`（develop 1 / review 1 / bugfix 0 / change-impact 1）。

**logs recycle**：扫描 `logs/` 无 ≥2 次复现且未捕获的新观察（状态路径陷阱、方法缺陷等均已有文档载体）。

---

## 八、范围外动作 — ai-system 发布到公司 Git 仓库

**背景**：用户要求将 ai-system 收编至公司 Git 仓库（`<repo-url>`）：先建公司分支再推送，且**保留完整提交历史**。

**执行**：

1. `git remote add codeup <repo-url>`
2. 推送 `company` 分支（完整历史）→ 成功（远端推送规则 WARN：作者邮箱与推送账号不一致，未阻断）
3. 按用户指示追加 `master` 分支（完整历史）→ 成功
4. 按用户指示删除 `company`（远端 + 本地）→ 远端删除成功（**默认分支自动切换为 `master`**），本地删除成功

**结果**：公司仓库仅保留 `master @ 77bf68d`，含完整 **660** 提交历史；本地 `main @ 77bf68d`、工作树干净；远端 `codeup` 已登记。发布内容为全部 748 个受版本管理文件（含 `reports/`、`archived/` 等内部记录——用户已授权）。

**验证 (gate)**：
- `git ls-remote --symref codeup` → `ref: refs/heads/master HEAD`；`refs/heads/master 77bf68db...`（唯一分支）
- `git rev-list --count company`（推送后、删除前）= **660**；`main == master == 77bf68d`
- 本地 `git branch` 仅余 `main`

**偏差 (L2)**：本次为运行中新增的范围外指令，已按「先确认后执行」处理（分支名、删除范围各确认一次）。

**风险**：(a) `reports/`、`archived/` 等内部记录已随之发布到公司仓库（已授权）；(b) 推送规则邮箱 WARN 未阻断，如需消除见 §四建议 2；(c) 无其他。

**下一步建议**：确认公司仓库成员/权限范围与是否需保留 `origin`（GitHub）；如需同步后续提交，可在 codeup 侧配置镜像或按需 `git push codeup main:master`。

---

## 九、第二轮（on-demand · P90 专项）— 2026-10-15 晚

- 类型: 系统巡检（MAINTENANCE，同日第二轮）
- 模式: on-demand
- 范围: 继续推进 P90 剩余事项（P90 = Workspace 锚定与范围 discipline：explore 定位契约 · 范围声明渲染 · 菜单对称过滤 · 术语统一）
- 日期: 2026-10-15

### 9.1 工具校验结果（本轮）

| 项 | 结果 |
|---|---|
| quick-check | verdict **OK**（findings 0），已记录 quick-check-2026-10-15.json |
| repo-lint | 0 BLOCKER / 0 ERROR / **209 WARN**（+1 = E1+E2 批 `prompt_builder.py` 新增英文注释，存量 Rule 2 类别） |
| path-audit | 0 broken（275 文件 / 988 引用口径不变） |
| workflow-command-audit | 0 blocker / 0 error / 0 warn（16 workflows / 14 commands；explore 51 行 < 100） |
| check.py / CLI 单测 | 1251 测试 2 失败 = 同日已登记的 T-027/T-028 轴标记（并行会话回填的工作区任务卡，非 ai-system 仓库引入；check.py error 1 个同源） |
| prompt-metrics | 前缀稳定 16/16；context-audit GREEN |
| proposal-audit | 16 开放提案 / 4 open action items（与第一轮持平） |
| 指标 | Governance **74**：其中 1 文件为 git-ignored 的 Inbox 新草稿（`20261015-t027-mapper-resulttype.md`，并行 develop 会话产物），**非真实治理资产增长**——repo-metrics 的 governance 计数包含 drafts/，建议后续把 drafts/ 从该计数剔除（建议项，见 9.5） |

### 9.2 P90 推进（本轮核心）

- **V3 端到端补验通过**（真实 CLI 非交互 fallback 菜单驱动，容器 = `202610-public-security-storage-no-ai-parse-optimization`）：
  1. `explore`（新键 `Workspace ID`）→ `## Inputs` 含 `Workspace ID: <容器>`（auto-fill 证据）+ Path Anchor 后 `# Workspace Scope` 段完整渲染（worktrees/、workspace.yaml 第一读取源 + 冻结 dev_branch 双向核验、"Stay within this scope" 纪律句）✅
  2. `trace`（legacy 键 `Project ID`）→ Inputs 含 `Project ID: <容器>` + 同样出现 Scope 段（fallback 键驱动成立）✅
  3. 无容器（EOF 直落）→ `## Inputs` 空、全文无 Scope 段（14 命令零回归）✅
- 证据已补记 P90 Implementation Record（本轮提交）；E1+E2 批验证至此 V1/V3/V4①/V5 全通过。
- **P90 剩余 = E3 批（菜单对称过滤）+ E4 批（术语统一）**：按评审决定（2026-10-15）待 Q3/Q4/Q5 裁定后实施；V2 单测与 V4② 变异随 E3 补验；全部批完成后提案进入评审收口。Q1/Q2 按提案建议维持不动。

### 9.3 一致性抽查（7 项全过）

- workflows/*.md 结构 + 命令审计：0/0/0 ✅
- config/workflows/*.yaml 注册表最小化：16 份键集 = name/workflow/runtime/version，未回流 ✅
- 引用路径存在：path-audit 0 broken ✅
- doc-vs-reality：check.py 契约一致（除上属工作区侧 error）✅
- 状态卫生：`.aic-state.yaml` 6 项目 / last_change 引用全部存在，missing=none ✅
- run-log 覆盖：本轮新增文件（P90 补记 / 本节报告 / 状态更新）随运行日志归因 ✅
- 提案遗留：16 开放 + 4 action items，处置归属延续第一轮 §四（P92–P95 优先复核；P90 本轮专项推进中）✅

### 9.4 知识生命周期（P71）

**五计数（`LAPTOP-PAUJ4QB5`）**：generated / triaged / promoted / redirected / discarded = **7 / 7 / 0 / 0 / 0**

- Inbox 6 文件 / **7 候选**（较第一轮 +1 文件：`20261015-t027-mapper-resulttype.md` 含 2 候选）。本轮完成读 + 源核对 + 路由判定；**晋升仍待用户裁定晋升范围**（延续第一轮 §七建议；偏差登记，非静默）。
- 逐条处置建议：① 跨分支合并语义验证 → coding-memory；② 分支级复审跨卡叠加 → review 能力；③ 契约外推断须记偏差 → 案例已被 **P92 F6** 收编（cf19281），通用化建议并入 P92 方案或偏差纪律（部分重复，保留候选待裁定）；④ JMS 受检异常 → `governance/memory/java/mq.md`；⑤ 评审 SHA vs 分支头比对 → standards；⑥a MyBatis resultType 容器映射 → coding-memory；⑥b format-check 门禁缺口（源码已实证 `tools/format-check.py:497` / `:602-604` / `:620`）→ 建议 Issue Capture 注册 issue（P95 车道未批前暂挂为建议）。
- 无 discard、无 redirect（③ 为部分重复、处置待裁定，保留候选）。
- **运行分母快照**：追加至 `metrics/by-machine/LAPTOP-PAUJ4QB5/knowledge-runs.jsonl`（自 19:55 快照新增 2 个仪表化运行：develop-20261015-214026 / review-20261015-214611；watermark 20260929-170742 不变）。
- **logs recycle**：19:55 后 5 份新日志扫描，无 ≥2 次复发且未捕获的新观察（develop 运行偏差节记录健康）。

### 9.5 修复动作与建议

- 本轮**就地修复 0**（检查先行；V3 为验证动作，非修复）。
- 建议（待裁定）：
  1. P90 Q3 → Q4 → Q5 逐项裁定（本轮结束时提请），裁定后实施 E3/E4 两批。
  2. Inbox 晋升范围裁定（第一轮 §四建议 3 延续）：裁定后由下轮 triage 写入正典并提交。
  3. `repo-metrics` governance 计数剔除 git-ignored 的 `governance/memory/drafts/`（避免收件箱流量污染治理资产趋势；小改动，下轮可就地修）。
  4. T-027/T-028 轴标记：归属并行会话任务自收（工作区侧，非本仓修复项）。
