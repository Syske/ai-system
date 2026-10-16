# 系统巡检报告 — 2026-10-16（on-demand · P90 收尾专项）

- 类型: 系统巡检（MAINTENANCE）+ 提案实施收尾
- 模式: on-demand
- Scope: 收尾其他会话（Zcode）中断的运维任务 —— 实施 **P90**（E3 菜单对称过滤 + E4 术语统一）
- 日期: 2026-10-16

---

## 一、工具校验结果（自动生成，AI 核对补充说明）

| quick-check | verdict **OK**（findings 0） |
| lint | Skills: 39 | Files: 39 | BLOCKERS: 0 | ERRORS: 0 | WARNINGS: 209 |
| path | OK: no broken path dependencies |
| extensions | Summary: 0 errors, 0 warnings |

### 指标对比（自动生成，需 AI 核对变化原因）

| 指标 | 上期 | 本期 | 变化 |
|---|---|---|---|
| Skills | 39 | 39 | = |
| Workflows | 16 | 16 | = |
| RFC | 14 | 14 | = |
| Governance | 74 | 74 | = |
| Templates | 27 | 27 | = |

（上期快照 timestamp: 2026-10-15T22:03:10.415509）

---

## 二、巡检发现（AI 填写，按严重度分级）

### M1（高，已收尾）· P90 E3+E4 批代码完整、验证与登记全缺

开工时 `git status` 有 10 个未提交文件（写入时间 2026-10-16 09:54–10:16），即中断会话的产物。盘点结论：

- **已实施**：E3 菜单对称过滤（`workspace_excluded` 7 项 + accessor + selection 三处过滤 + Q5 提示行）、E4 术语统一（`project_required`→`workspace_required`、trace/default 声明面切 `Workspace ID`、`fields.py` 双键特判、文案 no project→no workspace、`aic-trace.md` 同步）、配置层单测。
- **全缺**：V2 行为测试（`_select_target` 过滤**从无任何测试**）、V4② 变异证明、V3 端到端、门禁跑批、提案 Status / Implementation Record、提交、运行日志。

**风险等级判为「高」而非「低」**：E3/E4 的判定逻辑集中在 `_select_target` 这一**零测试覆盖**的函数；`workspace_required` 是一次跨配置键 + accessor + 调用点的改名，改名后的断链只会在真实交互时暴露为「开发主链目标在选定工作区后消失」或「未选定工作区时全部可见」。基线体检证实它没破坏任何既有门禁 —— 但**没有任何一处验证过它的实际行为**。

**裁定来源冲突（已求证消解，非静默处理）**：中断会话在 `config/menu.yaml` 写入注释「Q3/Q4 裁定 2026-10-15：仅收编以下 7 个，maintain 入列」，而已提交的提案 Review Log 仍记「E3/E4 待 Q3/Q4/Q5 裁定」。收尾会话开工前主动向用户求证，用户确认「是，此前已裁定，照此收尾」。求证时点与冲突事实一并写入提案 Review Log。

### M2（中，已立项 → P96）· 全量单测 2 例失败 —— T-027/T-028 轴标记

`test_task_card_eligibility.test_existing_cards_have_no_axis_marker` 与 `test_task_card_baseline.test_real_cards_have_no_branch_point_field` 失败，指向工作区侧 `202610-public-security-storage-no-ai-parse-optimization` 的 T-027/T-028 被回填了轴标记。**连续第 3 次巡检复现同一项**，前两轮已判定为「工作区侧并行会话回填，非本仓引入」，本轮独立复跑证实与 P90 的 11 文件 diff 无关。

**本轮处置已完成**：业务侧提交了自包含交接报告
`outputs/scan/261016-task-card-axis-tripwire-conflict/task-card-axis-tripwire-conflict-report.md`，
owner 逐条复核后**立项 P96**（用户裁定采纳方案 A），并于同日**实施完毕**（`Status = Implemented`）。

- 新增 `cli/tests/fixtures/task-card-axis-baseline.txt`（148 条零标记卡基线）+ 共享判据 `cli/tests/task_card_baseline_scope.py`
- 两条断言扫描面由「全树」收敛为「基线集合」；原 `:224` 单张抽样改为遍历全部基线卡（消除 rglob 顺序依赖）
- **门禁自证**：对真实基线卡 T-013 分别注入两种轴标记，各致测试失败；还原后 sha256 逐字节一致
- 结果：`check.py` 由 1 error → **PASS**；全量单测 **1268 项 0 失败**（本轮第三次巡检以来首次全绿）

> 复核补充了交接报告未找到的根因：模板与两条触发器**同日同批次落地**
> （`f182c38` / `f26c97c` / `40be3a4`，均 2026-10-01）—— 测试从未「先绿后红」，出生即与规范互斥。
> 详见 P96 §1.3 与 Implementation Record。

### M3（低，留债）· repo-lint WARN 209

全部为 Rule 2 英文代码注释存量，与上期 209 持平（+0）。预防机制由 P81 承载，存量不清洗。

### M4（低，建议）· repo-metrics 的 governance 计数包含 git-ignored 的 memory/drafts

`governance/memory/drafts/`（Inbox 草稿，gitignored）被计入 Governance 文件数，Inbox 每新增一个候选就产生一次**假增长**。上期已提出，本期未变。属工具口径问题，非结构变更。

### M5（信息）· 残留「无项目」术语

E4 §5 只覆盖 `selection.py:84/90/94` 三处用户面文案。仓内仍有内部注释与**一条用户面 hook 文案**用「无项目」：`cli/services/command_hooks.py:232`（`无项目时请直接提供仓库路径/URL。`）、`config/intents.yaml` / `config/chains.yaml` 头注释、`selection.py:120/352/354/388`、`steps.py:100`、`output.py:194-195`、`chain_launcher.py:116`。`workflows/README.md:105` 字段表仍记 `Project ID` —— **该处准确**：E4 只切换命令侧声明面，工作流字段键未动。

---

## 三、一致性抽查结论（AI 填写，逐项通过/失败）

| # | 抽查项 | 结论 | 证据 |
|---|---|---|---|
| 1 | workflows/*.md 八段顺序 | **通过** | `workflow-command-audit.py --repo-root .` → 16 workflows + 14 commands，0-0-0 |
| 2 | config/workflows/*.yaml 注册表最小化 | **通过** | 17 文件键集核对：仅 `bugfix-modes.yaml` 含 `modes`/`default` —— 该文件是 bugfix 模式配置而非工作流注册条目，**既有且合理**，非注册表回流 |
| 3 | 引用路径存在 | **通过** | `path-audit.py` → 0 broken / 0 absolute-outside |
| 4 | doc-vs-reality | **通过** | E4 改名后全仓 `project_required` 仅余历史评估报告（`reports/assessments/` 两份快照）与本仓测试，无悬空引用；`workflows/README.md` 的 `Project ID` 属工作流字段（未改，准确）；命令体 `{workspace_id}` 与既有 `aic-explore.md` / `aic-scan.md` 写法一致 |
| 5 | 状态卫生（.aic-state 引用） | **通过** | 6 个 project 目录全存；4 个 `last_change` 引用全存；missing=none |
| 6 | run-log 覆盖 | **通过** | P90 E3+E4 的 11 文件变更由本 run 的诊断日志归属（提交时同批） |
| 7 | 提案遗留 | **通过** | `proposal-audit.py --refresh-index` → 0 gate error / 0 warn / 89 提案索引已刷新 / 15 开放 / 4 open action items；P90 已转 Implemented 并移出开放盘面 |

---

## 四、修复动作与建议清单（AI 填写）

### 本轮已实施（收尾 P90 E3+E4 批，含验证补齐）

| # | 动作 | 验证证据 |
|---|---|---|
| A1 | 补 **V2 行为测试** `cli/tests/test_wizard_target_filter.py`（新文件，12 例）—— 真实 `menu.yaml` + `workflow-registry.yaml` + `cli/commands/*.md` 清单驱动 `_select_target`，仅 mock 交互层 `choose()` | 12/12 OK |
| A2 | 补 **V4② 变异证明** —— 3 处变异逐一被捕获：MUT1 禁用 sections 段过滤 → 4 例失败；MUT2 仅禁用兜底段过滤 → 2 例失败（证明兜底段断言有独立捕获力）；MUT3 禁用提示行 → 2 例失败；还原后 12/12 OK | 变异-还原闭环 |
| A3 | 补 **V3 端到端** —— 真实 CLI fallback 驱动双向验证 | 选定容器 → 7 个系统级目标消失 + Q5 提示行出现 + 开发主链/trace 全可见；选 system → 恰好相反、无提示行 |
| A4 | 补 **V4 E4 变异** —— trace 声明面回退 `Project ID` → `test_prompt_builder` 1 例失败；还原 35/35 OK | 变异-还原闭环 |
| A5 | 提案 P90 Status → **Implemented**，补 Review Log（Q3/Q4/Q5 裁定 + 裁定来源求证过程）与 Implementation Record（批 2 逐文件变更 + 验证表 + 两处自我纠正） | `proposal-audit` 0 gate err |
| A6 | 工具门禁跑批 | `repo-lint` 0/0/209 · `path-audit` 0 broken · `workflow-command-audit` 0-0-0 · 全量单测 **1266 项 / 1264 OK**（2 失败 = M2） · `check.py` 唯一 error 同源 |

**过程中两处自我纠正**（A1 撰写期，留痕以免成为下一次误判的种子）：

1. 首版 recency 断言「未选定工作区时 recency 不得指向 `maintain`」**断言本身错误** —— 该上下文下 `maintain` 合法可见。真实泄漏向量是反方向（未选定工作区时 recency 指向已被 `workspace_required` 隐藏的 `develop`，按 Enter 落到菜单里不存在的选项）。已改为断言真实向量，复用既有 `if key in targets` 守卫。
2. 首版断言「`workspace_excluded.workflows` 必须为空，否则推荐链泄漏」**推理错误** —— 推荐项经 `targets.index(...)` 求默认下标，被过滤项抛 ValueError 后回落 0，不会泄漏。已替换为「推荐默认项下标必须落在可见范围内」的实测断言。

### 建议（结构/口径类，仅建议不擅改 —— OPERATIONS 11）

| # | 建议 | 归属 |
|---|---|---|
| S1 | ~~M2 的 T-027/T-028 轴标记~~ → **P96 已实施完成**（`check.py` 恢复 PASS、全量单测 1268/0）。残留：`archived/` 下 22 张卡随归档流转会使基线条目失效 —— 已按提案 §7 R1 设计为 **WARN 不阻断**（带标记仍 ERROR），归档时需删对应行 | 长期维护项 |
| S2 | M4 `repo-metrics` governance 计数口径：剔除 git-ignored 的 `governance/memory/drafts/`（Inbox），避免假增长 | 工具口径，可走 issue-policy |
| S3 | M5 残留「无项目」术语：`command_hooks.py:232` 是**用户面**文案，建议下一轮统一为「无工作区」；内部注释可批量清理但收益低 | 单点文案 → 可按 minor-fix 通道处理 |
| S4 | P71 Inbox 6 文件 / 7 候选的**晋升范围**仍待用户裁定（连续第 2 轮挂起）——含上期实证的 `format-check` 门禁缺口候选（建议注册 issue 而非晋升为知识） | 用户裁定 |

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
