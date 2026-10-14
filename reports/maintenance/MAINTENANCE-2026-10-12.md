# 系统巡检报告 — 2026-10-12（weekly）

- 类型: 系统巡检（MAINTENANCE）
- 模式: weekly
- 日期: 2026-10-12

---

## 一、工具校验结果（自动生成，AI 核对补充说明）

| quick-check | verdict **OK**（findings 0） |
| lint | Skills: 39 / Files: 39 / BLOCKERS: 0 / ERRORS: 0 / WARNINGS: 220 |
| path | OK: no broken path dependencies |
| extensions | Summary: 0 errors, 0 warnings |

### 指标对比（自动生成，需 AI 核对变化原因）

| 指标 | 上期 | 本期 | 变化 |
|---|---|---|---|
| Skills | 39 | 39 | = |
| Workflows | 16 | 16 | = |
| RFC | 14 | 14 | = |
| Governance | 67 | 67 | = |
| Templates | 27 | 27 | = |

（上期快照 timestamp: 2026-10-10T19:34:14.941882）

---

## 二、巡检发现（AI 填写，按严重度分级）

### 高（BLOCKER / ERROR）

无。quick-check verdict **OK**，findings 0；repo-lint / path-audit / workflow-command-audit / check.py 全部 0 blocker、0 error。

### 中（WARN，需处置决策，不阻塞）

| # | 观察 | 状态 |
|---|---|---|
| M1 | repo-lint WARN **220**（上期 220，持平），全部为 Rule 2「英文代码注释」。上期已登记为留债 F2 + 预防建议（提交期覆盖，见 P81）。本期无新增批次，工作树干净、提交仅 1 个（ff10f64 docs(P81) 立项），无新增英文注释文件。 | 留债维持，P81 为承载提案 |
| M2 | 提案开放项 8 个 + 4 个 open action item，与上期一致（新增 P81 立项已于上期计入）。 | 维持，待月度/季度批次处置 |
| M3 | **`tools/path-audit.py` 静默忽略 `--repo-root` 参数**（本 run 事后追加，见 §2.1）—— 工具缺陷，非配置问题 | **已修**（用户授权）：加 argparse + 显式失败 + 工作区遍历分支 + 4 条回归测试；默认行为与修复前逐字节一致 |
| M4 | 运维交接日志（`logs/ops-handover-20261013.md`）暴露两个流程缺口：①**变异验证缺失**（T-022 五项不变量变异，3 项零覆盖且全绿）②**release 未要求报告齐备**（T-021/T-023 缺 review/verify） | 已分别立项 **P82** / **P83** |
| M5 | 同日志 §4 建议 2「`release/sql` 与 `projects` 双副本治理」 | **用户裁定：不做** —— `projects/`（业务仓）与 `release/sql/`（发布快照）天然隔离是**设计意图**，跨树门禁属用治理手段解决非问题。AI 初判错误，已撤回 |
| M6 | **提案流程缺「外部实践调研」约束** —— 用户指出：巡检中提出的提案须借鉴外部成熟方案，**同时避免盲从**，并结合本系统实际 | **已落地**（proposal-policy **§1.2**）：三部分判据（有出处 / **有取舍** / 有映射）+ §3 流程新增第 2 步（调研早于评审，评审时按三条判据核对）+ `proposal-audit` 机器校验（Created ≥ 2026-10-13 须有非空 §3.1，**先 WARN 后评估升级**）+ `cli/tests/test_proposal_external_ref.py` 10 例（含 Failure-Proof） |
| M7 | **存量 8 份开放提案的闭门造车自查** | **6 份有嫌疑已补** §3.1（P42/P46/P68/P73/P75/P81）；**P67 初判有嫌疑 → 复核误判已撤回**（§1.3 已于 09-23 一手核验 arXiv 2601.20160 / 2605.21453），§3.1 改补 severity 阈值与 baseline 机制；**P77 分两层**（评估对象层不构成嫌疑，Option C 自建部分存在对照缺口，登记为实施前置）。调研**实质改变了提案内容**：P75 的「token 不是动机」断言被修正，P73 补上 SHA 锚点在业界的成熟对应物（Gerrit patchset） |

### 2.1 M3 详情：`tools/path-audit.py` 静默忽略 `--repo-root`（本 run 事后追加）

**发现途径**：本 run 收尾阶段为撰写对外推荐材料做产物核对时触发，非计划内巡检项。

**根因**：`tools/path-audit.py:5` 写死 `AIS = Path(__file__).resolve().parents[1]`，
全文无 argparse，`--repo-root` 参数**被接收但不生效**，且不报错、不告警。

**实测证据**（三次调用，返回逐字节相同）：

| 传入 `--repo-root` | 输出 |
|---|---|
| 不传（ai-system 自身） | `files=269 refs_checked=923 placeholders=129 known_debt=3` |
| 项目工作区 `workspaces/202610-public-security-storage-no-ai-parse-optimization` | 同上，完全一致 |
| `/tmp` | 同上，完全一致 |

**危害等级高于崩溃**：工具对一个**从未扫描过**的目录给出「OK: no broken path dependencies」的
自信结论 —— 制造的是**虚假安全感**，而非显式失败。后果：**项目工作区的路径依赖当前无法审计**，
而这恰是「产物散落」类问题唯一可机器验证的抓手。

**为何本 run 未自动修复**：属工具能力缺口（涉参数解析 + 可能新增工作区扫描模式），
按 OPERATIONS 11 只建议不擅改；按 Issue Capture sizing triage 不属单点文档漂移，
应按 `governance/policies/proposal-policy.md` §1 立项（待用户授权）。

**修复方向建议（未实施）**：

1. 接 argparse，`--repo-root` 真正生效；默认值保持 ai-system 自身（**向后兼容**）。
2. 对无法解析的路径**显式失败**（非零退出 + 明确信息），杜绝静默回落到默认值。
3. 单测补一条：传入非 ai-system 根目录时，`files` 计数必须随目录变化而变化 ——
   现有测试全在默认根下跑，故未能捕获。
4. `AGENTS.md` / `tools/README.md` 若已声明该参数可用，需同步注明当前限制（本次未逐项核对，待修复时一并确认）。

### 低（信息）

- 依赖图：与上期同构（Layer1 5 / Layer2-Test 13 / Layer2-OpenSpec 6 / Layer4 1 / Unclassified 15），3 处 DOC-ONLY mention cycle（java-maven↔idea-build、review↔review-changes、explore↔explore-codebase），均为文档提及而非真实依赖，无需处置。
- 孤立资产：`skills/` 34 目录 / 39 SKILL.md，与 repo-metrics 上期持平，无新增未登记 skill。
- 变更面：maintain-delta `--check` 判定 CHANGED，范围仅 `reports`（自 2026-10-10 起 1 提交 / 3 文件），已按建议跑 `proposal-audit` 子集。
- context-audit（P70 趋势观察，非 token 目标）：当前会话 ACTIVE ≈ 47.8% 窗口，YELLOW 区间；history 1,162 消息 / ~15.37M tokens（含 1 次 compaction，659,356 → 26,644 字符摘要）。较上期无恶化，无需动作。

---

## 三、一致性抽查结论（AI 填写，逐项通过/失败）

| 抽查项 | 结论 | 依据 |
|---|---|---|
| workflows/*.md 八段式与顺序、术语对齐 workflows/README.md、Runtime 引用存在、Preconditions/Next 链闭合 | ✅ 通过 | workflow-command-audit：16 workflows / 14 commands，0 blocker 0 error 0 warn |
| config/workflows/*.yaml 注册表保持最小（不回流 inputs/outputs/next） | ✅ 通过 | 17 文件，键集仅 `name / workflow / runtime / version`（`bugfix-modes.yaml` 为 `default / modes / version` 模式表，非注册表） |
| 引用路径存在（governance/standards、loaders、templates/prompts、cli/commands）；junction/symlink 目标可解析 | ✅ 通过 | path-audit：files 269 / refs 919 / placeholders 129 / known_debt 3，broken 0，absolute-outside 0 |
| Doc-vs-reality：AGENTS.md 与 AI_DEVELOPMENT_CONTRACT 图示、OPERATIONS 第 9 节 vs 实际布局 | ✅ 通过 | 16 workflows 与目录实况一致；quick-check 含 doc/引用校验，0 findings |
| 状态卫生：`.aic-state.yaml` 中的 project / change 引用仍存在 | ✅ 通过 | 6 个 project 目录全部存在，6 个 last_change 目录全部存在，last_project 有效，missing = none |
| Run-log 覆盖：未提交变更 vs logs/ 记录 | ✅ 通过（无需归因） | `git status --short` 为空，工作树无未提交变更，不存在无运行日志的改动 |
| 提案遗留 | ⚠️ 已知遗留 | 8 开放提案 + 4 open action item，见第六节；处置：approve / implement / reject / defer 见第四节 |

---

## 四、修复动作与建议清单（AI 填写）

本次巡检 **无 blocker / error**。唯一修复为 **L1 单点文档漂移**：骨架生成器 `maintain-report.py` 未转义指标行内的 `|`，导致第一节 lint 行表格错列（`| lint | Skills: 39 | Files: 39 | ... |` 被拆成 5 列）。按 AI_OPERATING_RULES §Issue Capture sizing triage（单点 doc-drift → 就地修复，不立 P 提案），已就地修正为单列 `Skills: 39 / Files: 39 / BLOCKERS: 0 / ERRORS: 0 / WARNINGS: 220`。除此之外 **无可自动确认的轻微修复项**：M1 为已登记留债（存量 202 条英文注释不清洗），M2 为提案存量，均不属「轻微就地修复」范畴。按 OPERATIONS 11（Analyze → Propose → Review → Approve），本期 **零结构变更建议新增**，仅记录如下既有处置归属：

| 项 | 处置 | 归属 |
|---|---|---|
| M1 英文注释存量 202 条 | defer（不清洗）；预防机制（提交期 Rule 2 覆盖）由 P81 承载 | P81-COMMENT-LANGUAGE-GATE |
| P22-WSL-ENVIRONMENT-INTEGRATION:144 `repo_path_for` 收口 | defer → 季度候选 C | 季度批次 |
| P26-MAIN-CHAIN-BRANCH-RULE:52 分支 provider | defer（触发条件未到，契约已预留） | 按需 |
| P28-CHANGE-ID-GENERATION:46 AI 可选生成 | reject（触发条件未到，不引入 wizard LLM，Evolution Principle） | — |
| P65-C2-PROFILE-SEMANTICS:298 C2 IDEA 引擎基线 | defer（待业务侧提出「门禁须与 IDE 行为同源」） | 按需 |
| P42 / P46 / P67 / P68 / P73 / P75 / P77 | defer → 月度/季度评审批次 | 月度/季度 |

### 知识生命周期（P71 §2.6）

**Experience Inbox 三态计数**（机器 `LAPTOP-PAUJ4QB5`）：

| generated | triaged | promoted | redirected | discarded |
|---|---|---|---|---|
| 0 | 0 | 0 | 0 | 0 |

- 逐候选丢弃理由：**无候选**（`governance/memory/drafts/` 为空，目录存在但 0 文件）。
- Inbox 硬规则遵守：本轮 triage 角色只读检查目录，未将任何候选用作知识依据、未在受跟踪资产中写入 Inbox 路径、未扩大 memory gate 豁免。

**运行分母快照**（不自 `logs/` 回读率值；上期 watermark `20260929-170742` 之后增量统计）：
本次新增 `develop / review / bugfix / change-impact` 运行日志 **0 个**（上期快照 12 个文件已全部入账，最新一条为 `review-20261010-175543.md`，此后仅新增 maintain / git-push / verify 类日志，不计入四类仪表化工作流）。本窗口捕获率分母为 0 → 比率**不可计算**，不做解读。

快照已追加至 `metrics/by-machine/LAPTOP-PAUJ4QB5/knowledge-runs.jsonl`（`files` 原样保留以便审计）。

累计口径（沿用上期基线，不重算）：generated 5 / 运行 12 = **0.42**（下界口径），其中 `develop` 0/9 仍为观察项，原定四周后复核 —— 距上期仅 2 天，本次**不提前结论**，复核窗口顺延至 2026-11-07 前后。

**logs recycle 扫描**：以 watermark 为界复查 `logs/`，本窗口无新增四类仪表化运行，故无新增 ≥2 次复现的未捕获观察；上期已 triage 的 5 个 change-impact 候选已全部晋升并提交（0b1583a），Inbox 现为空。**无新增捕获 / machine-config / 提案待立。**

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

## 六、提案状态（自动生成）

- proposal-audit: 0 gate error / 0 warn / 8 开放提案 / 4 open action items
  - 开放: P42-TR5-TEMPLATE-SKELETON.md
  - 开放: P46-TR5-DEBT-VALIDATION-MARKER.md
  - 开放: P67-STRUCTURAL-SMELL-CAPABILITY.md
  - 开放: P68-WORKQUEUE-HANDOVER.md
  - 开放: P73-CODE-REVIEW-HISTORY-REENTRY.md
  - 开放: P75-RUNTIME-TEMPLATE-SIZE-GOVERNANCE.md
  - 开放: P77-HINDSIGHT-EVALUATION.md
  - 开放: P81-COMMENT-LANGUAGE-GATE.md
  - P22-WSL-ENVIRONMENT-INTEGRATION.md:144 `contexts/project.yaml` 与 `workspace.yaml` 两处 repo 路径来源统一（`repo_path_for` 仍只读 project.yaml，实际数据在 workspace.yaml）→ 仍开（季度候选 C；P58 已使 workspace.yaml 成为容器映射权威源，剩余为 `repo_path_for` 收口）。
  - P26-MAIN-CHAIN-BRANCH-RULE.md:52 分支扩展 provider（extensions/ 提供者，按需；契约已预留）
  - P28-CHANGE-ID-GENERATION.md:46 D：AI 可选生成（skill 层落点）——触发条件未到（不引入 wizard LLM，Evolution Principle）
  - P65-C2-PROFILE-SEMANTICS.md:298 C2（按需）：若业务侧提出「门禁须与 IDE 行为同源」，按 CI/批处理形态引入 IDEA 引擎基线（`format.sh`/`format.bat`，需解析 stdout 取代退出码、并处理单实例互斥与冷启动成本）—— 见 §C2 二审
