# 系统巡检报告 — 2026-10-25（on-demand）

- 类型: 系统巡检（MAINTENANCE）
- 模式: on-demand
- 范围（Scope）: 近期立案记录清点 —— 哪些具备实施条件、可考虑实施
- 日期: 2026-10-25
- 资格考（P98）: 5/5 通过（E1-E5 全过，`metrics/maintenance-exam-20261025-135850.json`）
- maintain-delta 判定: CHANGED（自 2026-10-22 起 28 提交 / 23 文件，涉及 cli, config, reports, templates, tools）→ 建议子集含 proposal-audit，与本次 Scope 一致，已执行

---

## 一、工具校验结果（自动生成，AI 核对补充说明）

| quick-check | verdict **OK**（findings 0，已记录 `metrics/quick-check-2026-10-25.json`） |
| lint | Skills: 40 \| Files: 40 \| BLOCKERS: 0 \| ERRORS: 0 \| WARNINGS: 199 (baseline 199, new 0) |
| path | OK: no broken path dependencies |
| extensions | Summary: 0 errors, 0 warnings |
| proposal-audit | 0 gate error / 0 warn（P103 修复后复核） |

无 BLOCKER / ERROR，未阻断后续步骤。

### 指标对比（vs `metrics/maintain-2026-10-22.json`，本次快照 `metrics/maintain-2026-10-25.json`）

| 指标 | 2026-10-22 | 2026-10-25 | 变化 |
|---|---|---|---|
| skills | 40 | 40 | 0 |
| workflows | 16 | 16 | 0 |
| rfc | 14 | 14 | 0 |
| governance | 68 | 68 | 0 |
| templates | 27 | 27 | 0 |
| frontmatter（valid/missing） | 33 / 1 | 33 / 1 | 0 |

零漂移。`missing=1` 为存量基线工件：`skills/architecture/` 是分类容器目录（内含子技能，无 skill.md），repo-metrics 扫描将其计为 missing，非缺陷，不处置。

---

## 二、巡检发现（按严重度分级）

### 高

无。

### 中

无。

### 低

1. **P103 状态同步遗漏**（已修复，见第四节）：用户 2026-10-23 最终验收裁定「Status → Implemented，允许落库」，提交 `cb00cb2` 仅落库裁定正文，提案文件的机读 `Status` 字段与 `reports/PROPOSALS.md` 索引仍停留 **Approved**。proposal-audit 门禁检测不到此类不一致（它只校验文件↔索引一致性，两个都旧时同旧）——属门禁盲区，本次靠人工清点发现。

### 信息

1. `next_maintenance: 2026-10-26` 已到期边缘。本次为 on-demand 运行，**不重置周检节奏**（沿用 2026-10-22 先例）；明日周检需覆盖本次 Scope 外的全量巡检项。
2. P71 知识生命周期：Experience Inbox（`governance/memory/drafts/`）为**空**，零候选；logs 回收扫描未见未捕获的复现（≥2 次）观察 —— 本期新增观察仅 ISSUE-20261025-01（当日已立案，`f977b03`/`cdcd61d`/`2af14f1`）。
3. extensions 检查 0/0；P102-P104 引用路径全部可达（`outputs/`、`logs/` 为 workspace 根相对路径，非仓内缺失）。

---

## 三、一致性抽查结论（Scope = 提案域；全量项留待 2026-10-26 周检）

| # | 检查项 | 结论 |
|---|---|---|
| 1 | proposal-audit --refresh-index 门禁（状态合法性 / 索引一致 / Implementation Record / §1.2 外部实践） | ✅ 0 error / 0 warn |
| 2 | `reports/PROPOSALS.md` 索引 ↔ 提案文件 Status 一致 | ✅（P103 修复后） |
| 3 | `reports/README.md` 分类索引登记（P102/P103/P104 均有行，状态与裁定同步） | ✅ |
| 4 | 近期提案（P102/P103/P104）引用路径存在性（含 workspace 根相对的 outputs/、logs/） | ✅ 全部可达 |
| 5 | 开放 action items（P22:144 / P26:52 / P28:46 / P65:298）处置状态 | ✅ 均为「触发条件未到」型 defer，非悬空 |
| 6 | workflows 八节结构 / config/workflows 注册表最小性 / .aic-state.yaml 状态卫生 / 全量 doc-vs-reality | ➡️ 超出本次 Scope，留待 2026-10-26 周检 |

---

## 四、修复动作与建议清单

### 已执行修复（in-place minor fix，依据既有用户裁定）

| 动作 | 依据 | 提交 |
|---|---|---|
| P103 `Status: Approved → Implemented`（文件第 5 行）+ `PROPOSALS.md` 索引行同步 | 用户 2026-10-23 最终验收裁定「Status → Implemented，允许落库」（P103 最终验收裁定节）——本次仅机械补齐 `cb00cb2` 遗漏的机读字段 | `817ddb2` |

复核：`proposal-audit --refresh-index` 后 0 error / 0 warn；README / 文件 / 索引三处状态一致（Implemented）。

### 建议（结构性/授权类，仅建议不实施 —— OPERATIONS §11）

1. **授权 P102-P2（运行事件契约）** —— P102 是当前唯一「已批准、具备实施条件」的开放提案：P1 已于 2026-10-23 最终验收（`5e55bf1`/`fb91f7d`，定向 21/21、全量 1378 OK），验收记录明确「P2-P5 各自独立授权」。授权后按「先契约后接线」启动 P2 Spec。
2. **评审 P104**（AIC 任务生命周期调研提案，2026-10-23 立案）：阶段零代码、批准后第一阶段为只读调研，风险最低；差「评审通过」一步。
3. **安排 P92-P95 子决策评审轮**（2026-10-15 立案）：P93/P94/P95 已「立案通过」但 §4.1/§3.3 子决策待裁定（P93 核心 = Fix-Apply 执行边界；P95 核心 = 新车道措辞），P92 Review Log 仍 Pending；P68（2026-09-23 起 Pending）与 P93 分案互补，建议同轮裁定。
4. **存量提案批量裁定**（11 项 Proposed：P46 / P67 / P73 / P75 / P77 / P83 / P84 / P85 / P86 / P89 等，最早 2026-09-01）：逐项 approve / reject / defer，避免长期滞留。

### 提案清点结论（本次 Scope 核心交付）

| 提案 | 状态 | 实施条件评估 | 处置建议 |
|---|---|---|---|
| P102（AIC 可信事件采集） | Approved | **具备**（P1 已验收；P2 待独立授权） | 授权 P2 |
| P103（AI Notify V1） | Implemented（本次同步） | 已闭环（七项人工验收全过；覆盖缺口已登记 V2） | 关闭归档 |
| P104（AIC 生命周期调研） | Proposed | 不具备（待评审） | 先评审 |
| P92（code-review 需求分支默认） | Proposed | 不具备（Review Log Pending） | 评审轮裁定 |
| P93（Session/Task Handoff） | Proposed | 不具备（六项子决策待裁定；关联 ISSUE-20261025-01 与 P68） | 评审轮裁定 |
| P94（知识分类与标识符作用域） | Proposed | 不具备（六项子决策待裁定） | 评审轮裁定 |
| P95（Triage 路由治理车道） | Proposed | 不具备（四项子决策待裁定） | 评审轮裁定 |
| P46/P67/P68/P73/P75/P77/P83-P89（存量 11 项） | Proposed | 不具备（未评审，部分已陈旧） | 批量裁定 |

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
| 2026-10-16 | OK | 0 |
| 2026-10-18 | OK | 0 |
| 2026-10-19 | OK | 0 |
| 2026-10-22 | OK | 0 |
| 2026-10-25 | OK | 0 |

## 六、提案状态（自动生成 + 本次处置）

- proposal-audit: 0 gate error / 0 warn / 16 开放提案 / 4 open action items
  - 开放: proposals/P104-AIC-TASK-LIFECYCLE.md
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
  - 开放: proposals/P92-CODE-REVIEW-REQUIREMENT-BRANCH-DEFAULT.md
  - 开放: proposals/P93-SESSION-HANDOFF-GOVERNANCE.md
  - 开放: proposals/P94-KNOWLEDGE-CLASSIFICATION-IDENTIFIER-SCOPE.md
  - 开放: proposals/P95-TRIAGE-GOVERNANCE-LANES.md
  - proposals/P22-WSL-ENVIRONMENT-INTEGRATION.md:144 `contexts/project.yaml` 与 `workspace.yaml` 两处 repo 路径来源统一（`repo_path_for` 仍只读 project.yaml，实际数据在 workspace.yaml）→ 仍开（季度候选 C；P58 已使 workspace.yaml 成为容器映射权威源，剩余为 `repo_path_for` 收口）。
  - proposals/P26-MAIN-CHAIN-BRANCH-RULE.md:52 分支扩展 provider（extensions/ 提供者，按需；契约已预留）
  - proposals/P28-CHANGE-ID-GENERATION.md:46 D：AI 可选生成（skill 层落点）——触发条件未到（不引入 wizard LLM，Evolution Principle）
  - proposals/P65-C2-PROFILE-SEMANTICS.md:298 C2（按需）：若业务侧提出「门禁须与 IDE 行为同源」，按 CI/批处理形态引入 IDEA 引擎基线（`format.sh`/`format.bat`，需解析 stdout 取代退出码、并处理单实例互斥与冷启动成本）—— 见 §C2 二审

- 本次处置落库: P103 → Implemented（`817ddb2`，补 `cb00cb2` 机读字段遗漏）；其余开放提案处置建议见第四节。

---

## 七、P71 知识生命周期五计数（P71 5.9）

| 计数 | 本 run |
|---|---|
| generated | 0 |
| triaged | 0 |
| promoted | 0 |
| redirected | 0 |
| discarded | 0 |

- Inbox 为空（`governance/memory/drafts/` 0 候选），无候选被引用为知识（P71 4.10 遵守）；「无候选」为合法结果。
- 分母快照：`<workspace>/metrics/by-machine/<machine-id>/knowledge-runs.jsonl` 追加 1 行（ts=2026-10-25T14:08:31+08:00；仪表化运行增量 +0，累计 develop=12 / review=8 / bugfix=0 / change-impact=4，files=[] 留存审计；具体 machine-id 见本机诊断日志，不入库）。
