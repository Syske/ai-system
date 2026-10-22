# 系统巡检报告 — 2026-10-22（on-demand）

- 类型: 系统巡检（MAINTENANCE）
- 模式: on-demand（Scope：探索报告 `outputs/explore/261022-aic-interaction-evolution/` 读取立案 → 修复授权实施）
- 日期: 2026-10-22
- 触发: 用户指示按探索报告执行「读取 → 分类 → 立案 → 治理修复」流程

---

## 一、工具校验结果（自动生成，AI 核对补充说明）

| quick-check | verdict **OK**（findings 0） |
| lint | Skills: 40 \| Files: 40 \| BLOCKERS: 0 \| ERRORS: 0 \| WARNINGS: 199 (baseline 199, new 0) |
| path | OK: no broken path dependencies |
| extensions | Summary: 0 errors, 0 warnings |

### 指标对比（自动生成，需 AI 核对变化原因）

| 指标 | 上期 | 本期 | 变化 |
|---|---|---|---|
| Skills | 39 | 40 | +1 |
| Workflows | 16 | 16 | = |
| RFC | 14 | 14 | = |
| Governance | 68 | 68 | = |
| Templates | 27 | 27 | = |

（上期快照 timestamp: 2026-10-19T18:51:56.456282）

---

## 二、巡检发现（AI 填写，按严重度分级）

### 高

无。

### 中

无。

### 低 / 信息

1. **探索报告证据核验（本 run 主任务）**：`outputs/explore/261022-aic-interaction-evolution/`（R1，2026-10-22）5 项关键代码/测试证据在当前 HEAD（`fc76f062`）全部复核成立；报告引用文件未被近 5 次 CLI 提交触碰。详见该报告 01/05/06 与 `evidence/e1-e7`。
2. **新立案 4 项 issue（ISSUES.md，用户批准）**：
   - ISSUE-20261022-01 chain_launcher 未透传 environment → **已修复**（`b058b9d`）
   - ISSUE-20261022-02 providers 损坏 yaml 静默返空 → **已修复**（`8cb6b94`）
   - ISSUE-20261022-03 gate-runner 未注册 gate_set 空洞 pass（N1）→ open，处置指向 P102-P1 调用方校验（Runner Contract 冻结面不动）
   - ISSUE-20261022-04 record_artifact 文档宣称与实现脱节 → open，处置指向 P102 后续轮裁定
3. **P102 草案待注册**：报告 07 为提案草案（非已批准契约）。注册前阻塞裁定项：★Q1（run 日志位置 + P72 保护清单登记）、★Q2'（AIC 侧调用形态确认）。注册走既有提案流程（aic-propose / 提案评审）。
4. **未验证假设（3 项，不立案）**：pi 第二客户端活体采样（上游 model 404）、「@keep 骨架遵守度」未直测、gate 成功路径沙盒未完整重放（既有 63 测试覆盖）→ 均为 P102 实施期首项验证。
5. **Skills 39→40**：P101 实施新增 `skills/mr-feedback/`（提交 `5cd5c92`），正常演进，非异常。
6. **weekly 巡检临近**：`next_maintenance = 2026-10-26`（weekly 节奏，本 on-demand run 不重置）；本次因 Scope 限定未执行的全量一致性抽查项（注册表最小化 / 状态卫生 / 文档-现实）由该次 weekly 补全。

---

## 三、一致性抽查结论（AI 填写，逐项通过/失败）

| 项 | 结论 |
|---|---|
| Issue Registry 指针框架（P91） | 通过 —— issue-pointers records=13 / covered=24 / uncovered=2（存量，非本 run 引入）/ unverifiable=4（存量）；新增 4 条全部 covered |
| 提案索引刷新 | 通过 —— proposal-audit --refresh-index：95 项，0 gate error / 0 gate warn |
| workflow-command-audit | 通过 —— 16 workflows / 14 commands，0/0/0 |
| extensions-lint | 通过 —— 0 errors / 0 warnings |
| CLI 全量单测 | 通过 —— 1357 OK（上期 1352，本 run +5 回归测试） |
| check.py | 通过 —— PASS（2 warning 均为既有开放提案/待办提示） |
| 注册表最小化 / 状态卫生 / 文档-现实全量抽查 | 未执行（on-demand Scope 限定为探索报告立案链路；weekly 窗口补全） |

---

## 四、修复动作与建议清单（AI 填写）

### 已执行（用户逐项授权）

| 动作 | 凭证 |
|---|---|
| 登记 ISSUE-20261022-01..04（dedup 通过：与存量 9 条无重叠） | `e616af5`（ISSUES.md） |
| 修复 ISSUE-20261022-01：chain_launcher 透传 environment（getattr 回退 None 向后兼容）+ 2 渲染级回归测试 | `b058b9d` |
| 修复 ISSUE-20261022-02：project_meta / project_repos 损坏 yaml fail-loud 化（仿 state_store：缺失静默 / 损坏 WARN）+ 3 回归测试 | `8cb6b94` |
| P71 5.9 五计数 0/0/0/0/0（Inbox 空）+ 分母快照追加 `metrics/by-machine/<machine-id>/knowledge-runs.jsonl` | 分母 develop=12 review=8 bugfix=0 change-impact=4 |

### 建议（不动手，待决策）

1. **注册 P102**（`outputs/explore/261022-aic-interaction-evolution/07-minimal-formal-proposal-draft.md` 为输入）：先裁 ★Q1 / ★Q2'，走提案评审后实施 P1-P5 分步验收。
2. **ISSUE-20261022-03 / -04**：随 P102 实施闭环（03=P1 验收标准②；04=后续轮裁定 wire 或 deprecated）。
3. **weekly 巡检（2026-10-26）**：补全本次因 Scope 限定未执行的注册表最小化 / 状态卫生 / 文档-现实一致性抽查。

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

## 六、提案状态（自动生成）

- proposal-audit: 0 gate error / 0 warn / 15 开放提案 / 4 open action items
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
