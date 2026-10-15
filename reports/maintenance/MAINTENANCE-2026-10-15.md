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
- 【低】公司仓库推送规则 WARN：提交作者/提交者邮箱 `715448004@qq.com` 与推送用户 `lei.cao@coolcollege.cn` 不一致（WARN 级，未阻断推送）→ 消除需企业管理员放宽规则或后续提交改用公司邮箱；重写历史会改变全部 SHA，与「保留历史」冲突，不建议 → §八。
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

**五计数（机器 `LAPTOP-PAUJ4QB5`）**：generated / triaged / promoted / redirected / discarded = **5 / 5 / 0 / 0 / 0**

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

**运行分母快照**：`metrics/by-machine/LAPTOP-PAUJ4QB5/knowledge-runs.jsonl`（watermark `20260929-170742` 不变）。
自 2026-10-14T15:25 快照新增 **3** 个仪表化运行：`change-impact-20261014-160436` / `develop-20261015-152845` / `review-20261015-183140`（develop 1 / review 1 / bugfix 0 / change-impact 1）。

**logs recycle**：扫描 `logs/` 无 ≥2 次复现且未捕获的新观察（状态路径陷阱、方法缺陷等均已有文档载体）。

---

## 八、范围外动作 — ai-system 发布到公司 Git 仓库

**背景**：用户要求将 ai-system 收编至公司仓库 `git@codeup.aliyun.com:6183d17ff1ae9b61971d96b5/ai-system.git`：先建公司分支再推送，且**保留完整提交历史**。

**执行**：

1. `git remote add codeup git@codeup.aliyun.com:6183d17ff1ae9b61971d96b5/ai-system.git`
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
