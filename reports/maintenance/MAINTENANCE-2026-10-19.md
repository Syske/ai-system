# 系统巡检报告 — 2026-10-19（weekly）

- 类型: 系统巡检（MAINTENANCE）
- 模式: weekly
- 日期: 2026-10-19

---

## 一、工具校验结果（自动生成，AI 核对补充说明）

| quick-check | verdict **OK**（findings 0） |
| lint | Skills: 39 \| Files: 39 \| BLOCKERS: 0 \| ERRORS: 0 \| WARNINGS: 199 (baseline 199, new 0) |
| path | OK: no broken path dependencies |
| extensions | Summary: 0 errors, 0 warnings |

### 指标对比（自动生成，需 AI 核对变化原因）

| 指标 | 上期 | 本期 | 变化 |
|---|---|---|---|
| Skills | 39 | 39 | = |
| Workflows | 16 | 16 | = |
| RFC | 14 | 14 | = |
| Governance | 74 | 68 | -6 |
| Templates | 27 | 27 | = |

（上期快照 timestamp: 2026-10-18T22:10:23.192933）

**指标变化说明（AI 核对，非机器生成）**

- **Governance 74 → 68（−6）**：**不是治理资产减少**。上期 74 = 真实治理文档 68 + `governance/memory/drafts/`（Experience Inbox，git-ignored）中 6 份候选草稿；本轮 Inbox 已清空（目录为空）→ 计数回到 68。10-15 报告 §9.5 已提出「把 drafts/ 从 governance 计数剔除」的建议，**本轮随 B2 实施**（见第四节）。
- **lint 行格式变更（P100）**：本报告生成于基线落地前，§一起始值为 `WARNINGS: 199`；实施 P100 后统一为 `WARNINGS: 199 (baseline 199, new 0)`（存量冻结 / 新增可行动），本行已就地更新为终态。
- Skills 39 / Workflows 16 / RFC 14 / Templates 27 均与上期持平；Skills 平均 492 → 493 行（`bugfix` +1、`repository-maintainer` +2、`review` +19，为 P97/P98 措辞与门禁文案改动）。
- **增量基线（maintain-delta）判定 `NO_CHANGES`，本轮仍执行全量**：`metrics/maintain-delta-state.json` 记录于 **2026-10-19 10:49**（HEAD `0c718e2`），由 P99 收尾会话写入、**非维护 run**；上期维护报告（10-18）之后落地的 P97/P98/P99 六个提交（`1d284b8`…`0c718e2`）只有诊断日志、**从未进入任何维护报告**。周检到期（`next_maintenance: 2026-10-19`），故按 SOP 全量执行。基线写入纪律见第四节 B3。

---

## 二、巡检发现（按严重度分级）

### 高（BLOCKER / ERROR）

| # | 发现 | 证据（本轮实跑） | 状态 |
|---|---|---|---|
| **H1** | **`cli/commands/aic-maintain.md` 118 行，突破 RFC-0003 薄命令门禁（>100 行）**。由 P98 引入：`git show` 逐提交计数 `e08e52e`=99 行 → `3fbd40f`（fix(maintain): P98 门槛移入维护提示词）=**118 行**（+19 = Step 0 资格考段落搬进提示词）。 | `python3 tools/workflow-command-audit.py --repo-root .` → `[ERROR] aic-maintain.md: 118 lines (thin-command gate, RFC-0003)`；`Summary: 0 blockers, 1 errors, 0 warnings`；退出码 **1**。`--json` 键 `errors` 非空。 | **已修（本轮授权，A1）** |
| **H2** | **`check.py` 静默丢弃该 ERROR —— 薄命令门禁实际从未生效**。`tools/checks/misc.py::check_workflow_command_audit` 只消费 `data["blockers"]` 与 `data["warnings"]`，而工具的 >100 行判定写入 `errors`（`tools/workflow-command-audit.py:139`）→ 上报了但无人读。这是 2026-09-21 外部盲检主题「门禁自己悄悄失效」在**消费者侧**的复现。 | 同一轮：`workflow-command-audit` 退出 1，而 `python3 tools/check.py` → `PASS: 2 warning(s)`（仅提案提示），**无 H1 任何痕迹**。`grep` 确认 check.py 对命令文件长度无第二处校验（`tools/checks/workflow.py` 只覆盖 `workflows/`）。该消费缺口自门禁挂接（`9bdd6bc`）以来一直存在，命令 >100 升为 `errors`（`c332e65`，R4「强度统一」）后**从未被消费**。 | **已修（本轮授权，A2）** |

> H1 与 H2 已按裁定**同批处理**（只修 H2 会让 `check.py` 先转红）。实施与验证见第四节 A 区。

### 中（WARN，需处置决策，不阻塞）

| # | 观察 | 状态 |
|---|---|---|
| M1 | `repo-lint` WARN **200**（上期 206，−6）。构成：**182** 条 Rule 2「英文代码注释」（P81 留债，仅新条目约束）、**16** 条「skill.md N 行但无 workflow.md」、1 条 `skills/idea-build/SKILL.md:119` Maven 命令字面量、1 条 `cli/commands/aic-env-init.md` Guardrails 含中文（3 行）。**上期报告「全部为 Rule 2 英文注释」的口径不精确**（16+2 条非 Rule 2）。 | 留债维持（存量不清洗）；**其中语言告警已随 B1 修复 → 200 → 199** |
| M2 | 开放提案 **15** + open action item **4**，与上期同量级（P97/P98 已转 Implemented，未新增）。逐项处置见第四节表。 | 维持，待月度/季度批次 |
| M3 | 开放 issue **8**（1 fixing / 7 open）。其中 `ISSUE-20261018-01`（`format-check` 提交信息 leg 从未执行）在本轮 `logs/explore-20261019-102904.md`（项目侧 T-029）被独立实测再次命中（`--check-commit` 在 0 个改动 `.java` 时早退）→ 佐证真实、仍开。 | 已登记，维持 |
| M4 | **在途变更（3 文件 / 2 仓）—— 归因已查清（本轮 B4），属有日志但未提交的完成件，非无主改动**：`config/main-chain-capabilities.yaml`（为 `review` 阶段注册 `extensions/codeup-submit-mr`，mtime 10-16 17:48）、`reports/skill-sources/skill-source-2026-10-16-codeup-review/skill-source-report.md`（写路径真机验证回填，14:28）、`extensions/codeup-submit-mr/SKILL.md`（`comment-delete` + 分组逐条确认门禁，18:00；上次提交 `a9c2d32`）。**来源**：`logs/skill-source-20261016-115156.md` 的「追加阶段 / 追加阶段二」——用户指定在真实 MR（`coolcollege/backend/third-ability` MR 18）上走完整流程；写路径实测全部通过（行内/全局/回复/解决/删除），新增 `comment-delete`。**验证证据**：该日志 10 单测 + provider 契约 4 + `extensions-lint` 0/0 + `check.py` exit 0；本轮复跑 `test_main_chain_caps` 4 例 OK、`check.py` PASS。 | **已归因并提交（B4，ai-system `11b719d` · extensions `02c2115`）** |
| M5 | **增量基线被非维护会话写入**：`maintain-delta-state.json`（head=`0c718e2`, date=2026-10-19, mtime 10:49）由 P99 收尾会话 `--record`，使本轮被判定 `NO_CHANGES`。工具行为正确，但基线语义是「上次**完整巡检**后」；由实现会话写入会**把未审计的提交豁免出增量审计**（本轮 P97/P98/P99 即如此）。 | 建议：`--record` 只由维护 run 收尾调用（第四节 B3） |
| M6 | **`maintain-report.py` 指标表转义缺陷复现**：`tools/maintain-report.py:51` 把含 `\|` 的 `lint_summary` 直接写入表格行 → 第一节 lint 行被拆列。10-12 报告已就地修报告、未修生成器，故本轮再次生成同一坏行。 | 建议：生成器转义 + 回归（B6） |

### 低（信息）

- **依赖图**：与上期同构 —— Layer1 5 / Layer2-Test 13 / Layer2-OpenSpec 6 / Layer4 1 / Unclassified 15；3 处 DOC-ONLY mention cycle（`java-maven↔idea-build`、`review↔review-changes`、`explore↔explore-codebase`）均为文档互提、非真实依赖，无需处置。`repository-governor → bugfix`、`repository-maintainer → java-maven` 为唯一两条跨层边（既有）。
- **孤立资产**：`skills/` 34 目录 / 39 SKILL.md，与 repo-metrics 上期持平，无未登记 skill 新增；无新孤儿模板/工作流。
- **prompt-metrics**（P70 趋势观察，非 token 目标）：16 workflows / 14 commands，合计 167,551 字符（~41,887 tok），workflow 均值 6,200 字符，`prefix_stable` **16/16**。
- **context-audit**（P70，本会话）：ACTIVE **4.2%**（~41,689 tok / 1,000,000）GREEN，无 compaction；累计用量 44,085 tok。远低于阈值，无动作。
- **机器级（只进诊断日志，不入 last_findings）**：`extensions` 仓有 1 个未提交文件（`codeup-submit-mr/SKILL.md`），与 M4 同源。
- **Health.md lint 阈值矛盾（承接上期）**：`skills/repository-maintainer/health.md` 判据「Linter WARNING > 20 = critical」与实际 200 条存量仍冲突，属政策裁定项，本轮未改。

---

## 三、一致性抽查结论（逐项通过/失败）

| 抽查项 | 结论 | 依据（本轮实跑） |
|---|---|---|
| workflows/*.md 八段式与顺序、术语对齐 `workflows/README.md`、Runtime 引用存在、Preconditions/Next 链闭合 | ✅ 通过 | 逐文件脚本核对：16 个 workflow 必需八段顺序全对；唯一额外段 `review.md` 的 `When to Use` 属 README 明列的**可选段（插在 Purpose 之后）**；16/16 Runtime 路径存在；`check.py` workflow 契约检查 0 error |
| config/workflows/*.yaml 注册表保持最小（不回流 inputs/outputs/next） | ✅ 通过 | 17 文件；键集仅 `name / workflow / runtime / version`（`bugfix-modes.yaml` 为 `default / modes` 模式表，非注册表） |
| 引用路径存在（governance/standards、loaders、templates/prompts、cli/commands）；junction/symlink 目标可解析 | ✅ 通过 | `path-audit.py`：files=270 / refs=1006 / placeholders=135 / known_debt=3，**broken 0**、absolute-outside 0；四个目录存在；仓内无 symlink，`projects/` 为工作区根真实目录 |
| Doc-vs-reality：AGENTS.md 与 AI_DEVELOPMENT_CONTRACT 图示、OPERATIONS 第 9 节 vs 实际布局 | ✅ 通过 | AGENTS.md 39 个路径 token → 3 个「缺失」均为 `--flag/-x` CLI 参数（误报）；`AI_DEVELOPMENT_CONTRACT.md` 0 缺失；OPERATIONS §9-12 与实际布局一致；quick-check 0 findings |
| 状态卫生：`workspaces/.aic-state.yaml` 中的 project / change 引用仍存在 | ✅ 通过 | 6 个 project 目录（`pywechat-live-2608`、`202610-cool-italent-sync-plus`、`202610-public-security-storage-no-ai-parse-optimization`、`202610-qa-housekeeping-optimization`、`202609-housekeeping-log-volume-reduction`、`202609-error-log-reduction`）**全部存在**；`last_project` 有效；missing = none |
| Run-log 覆盖：未提交变更 vs logs/ 记录 | ✅ **归因完成（B4）** | `git status` 的 2 个 ai-system 文件 + 仓外 1 个 extensions 文件均溯源到 `logs/skill-source-20261016-115156.md`（同名运行日志存在，含真机 MR-18 验证证据），已随 B4 提交；无无主改动 |
| 提案遗留 | ⚠️ 已知遗留 | 15 开放提案 + 4 open action item + 8 issue，见第六节与第四节表 |
| **命令层薄度（RFC-0003，附加项）** | ✅ **已修后通过** | 修复前 H1（118 行）+ H2（门禁未被消费）；本轮同批修复后：`workflow-command-audit` **0 blockers / 0 errors / 0 warnings，退出 0**；`aic-maintain.md` 正文 **99 行**（总 102，frontmatter 3 行不计）；命令/工作流两腿计数口径已对齐 |

---

## 四、修复动作与建议清单

**本轮修复 A1/A2/A3（第一批）+ B1/B2/B6（第二批）+ B5/P100（第三批，专项）**（用户授权）；其余 B3/B7 待裁定，M1 存量留债未清洗（现由 P100 基线冻结）。

### A. 已实施（本轮授权）

| # | 动作 | 落地 | 验证 |
|---|---|---|---|
| **A1** | **H1 达标 —— 把 Step 0 资格考的详细步骤从命令移入被引文档**，命令内只留 2 行指针（含 BLOCKING / fail→stop / no retake） | `cli/commands/aic-maintain.md`：Step 0 块 19 行 → 3 行；移入 `skills/repository-maintainer/workflow.md` 新增 **Stage 0: Qualification Exam (P98, BLOCKING)**（含 3 条 bash、通过/停止判据、fail-closed 第二道闸说明）；同步 `SKILL.md` 表行 `14-stage` → `15-stage (Stage 0 + 1–14)` | `wc -l`：总 **102** / 正文 **99**（≤100）✓；`workflow-command-audit` **0/0/0，退出 0** ✓ |
| **A2** | **H2 修复 —— check.py 消费工具的 `errors`** | `tools/checks/misc.py::check_workflow_command_audit`：新增 `for e in data.get("errors", []): c.error(...)`；并加 `root` 可注入参数（回归测试需指向坏 fixture，沿用 `check_adr` 先例 + `quality-gates.md`「Writing a Gate That Can Be Proven to Fail」） | **变异验证**：删掉该消费块 → 新回归 `test_oversize_command_surfaces_as_check_error` **FAILED**（MUTATION_OK）；还原后 sha256 一致（RESTORE_OK） |
| **A3** | **行数口径对齐**（单点一致性） | `tools/workflow-command-audit.py::audit_command` 按 `audit_workflow` / `tools/checks/workflow.py` 同口径**先剥 frontmatter 再计数**（同一条 RFC-0003，两腿此前一剥一不剥） | 新回归 `test_frontmatter_is_excluded_from_command_length`：99 正文 + 4 frontmatter → 不报 thin-command ✓ |
| 回归 | 新增 2 例 | `cli/tests/test_workflow_command_audit.py`（frontmatter 计数 + H2 消费）；全量单测 **1310 → 1312 OK** | ✓ |

### B. 已实施（第二批 + B5 专项）／待择机

已实施 B1/B2/B6（单点、D-REPRO 级）+ **B5（结构级，立项 P100）**：

| # | 动作 | 落地 | 验证 |
|---|---|---|---|
| **B1** | `cli/commands/aic-env-init.md` Guardrails 末条 3 行中文 → 英文 | 该文件 Guardrails 全英文 | `repo-lint` WARN **200 → 199**（语言告警消失） |
| **B2** | `repo-metrics.py` 的 governance 计数剔除 `governance/memory/drafts/` | `count_md_files(..., exclude=)` + governance 传 `("memory/drafts",)` | 新回归 2 例（direct + `collect_metrics`）：含 3 份草稿时计数 3、不含 6 |
| **B6** | `tools/maintain-report.py` 表格单元格转义 `\|` | 新增 `_cell()` 并用于 quick-check 四行 | 新回归：`lint_summary` 含 4 个 `\|` 时该行仅 3 个未转义 `\|`；本报告 §一 lint 行已就地修正 |
| **B5** | **存量债务的正确处置不是清洗，而是「基线冻结 + 新增可行动」** —— 立项 **P100** 并同日实施 | `config/lint-baseline.yaml`（199 冻结）+ `repo-lint` 输出/JSON 扩展 + `check.py` 消费点 + `metrics.md` 阈值改为对 new 生效 | 9 例回归；**变异实证**：新增 1 条英文注释 → `new 1`、`check.py` error（还原后 sha256 一致）；删 1 条 → `new 0` 不吸收 |

**B5 处置依据（为何既不清洗也不只改阈值）**：199 = **182** 英文代码注释（33 文件 / ~9.5k 字符）+ **16** 无 workflow.md（39 个 skill 里只有 7 个有 workflow.md → 阈值 >80 行与实践错配）+ **1** Maven 字面量（半误报）。其中 182 条是 **10-10 用户裁定「留债登记，不清洗存量」+ P81（Implemented）提交期增量门禁**的存量面——清洗它们等于推翻已实施决策且零运行时收益；真正缺的是**语义**：一个数同时当「存量债务」与「新增信号」，必然二者皆失。P100 把二者分离，并顺带补上 full-run 门禁（原先 `--no-verify` / 非 staged 路径的新增告警无门禁）。外部依据（RuboCop `.rubocop_todo.yml` / ESLint bulk suppressions / golangci-lint `new-from-rev` / SonarQube Clean-as-You-Code）与**不采纳**项见 `reports/proposals/P100-LINT-BASELINE-FREEZE.md` §3.1。

待执行（**已裁定**）：

| # | 裁定与计划 | 难度 / 工作量（估） | 状态 |
|---|---|---|---|
| **B3** | **做**（方案：把 P98 的「新鲜资格考通过」判定提到 `runtime_state.py` 作为共享 `fresh_exam_pass()`，`maintain-delta --record` 无新鲜通过记录即拒写 + `--force --reason` 逃生口）—— 复用 `maintain-report.py::exam_gate` 与两工具已 import 的 `runtime_state`，无新机制 | 低 · **1 轮** | **挂起**（用户 2026-10-19 15:09 指示：18:00 后先执行 B3） |
| **B7** | **做，方案 A**（语义修正）：`last_findings` 恢复“最近一次”语义 + 单条长度上限；旧条目**归档**（非删除：68 条中仅 41 条带 report/log 定位，27 条无定位且 `logs/` 机机不可恢复；归档同时满足 P72 保护路径要求）—— 需小工具（YAML round-trip 安全写块标量） + 索引登记 + 一次性迁移（先给清单待确认） | 中低 · **1–2 轮** | **挂起**（B3 完成后接着做） |
| B4 | **已实施**：M4 归因完成（溯源 `logs/skill-source-20261016-115156.md`），3 文件随本轮提交（ai-system `11b719d` 2 文件 + extensions `02c2115` 1 文件） | — | ✅ 完成 |

> 挂起时的恢复点：工作树 clean，提交停在 `9c18763`，增量基线 `head=9c18763`；
> 恢复口令 = “继续 B3”（若已完成则转 B7）。背景评估见本行下方的实测数据与 `logs/maintain-20261019-111727.md`。

> 本轮自嘲记录（写报告过程自身命中已知陷阱）：首次写入 `last_findings` 时把 skill-source 报告路径**缩写成带省略号的 token**，**path-audit 立即报 1 broken**（两段式目录 token 无法解析）—— 与 10-18 条目所记陷阱同源；已改为完整真实路径，`check.py` 回到 PASS。说明该陷阱的**预防只能靠写作纪律**，本轮再次实证。

### C. 存量处置归属（沿用既有裁定，本轮不变）

| 项 | 处置 | 归属 |
|---|---|---|
| P22:144 `repo_path_for` 收口 | defer → 季度候选 C | 季度批次 |
| P26:52 分支 provider | defer（触发条件未到，契约已预留） | 按需 |
| P28:46 AI 可选生成 change-id | reject（不引入 wizard LLM，Evolution Principle） | — |
| P65:298 C2 IDEA 引擎基线 | defer（待业务侧提出「与 IDE 同源」） | 按需 |
| P46 / P67 / P68 / P73 / P75 / P77 / P83 / P84 / P85 / P86 / P89 / P92 / P93 / P94 / P95 | defer → 月度/季度评审批次（15 项） | 月度/季度 |
| ISSUE 8 项（1 fixing） | 维持登记，按 issue-policy 后续 run 闭环 | ISSUES.md |

### D. 健康评分（weekly，15 维）

| 项 | 值 |
|---|---|
| 适用维度 | **13**（Dim 7 Playbook / Dim 8 Checklist = N/A，仓库无 `playbooks/`、`checklists/` 资产类） |
| 通过 | 13 |
| 分数 | **13/13 = 100（HEALTHY）** |
| 逐维 | 结构 / Skill 架构 / Workflow 架构 / 能力分布 / 依赖图 / 知识组织 / 模板复用 / 命名 / 版本 / 生命周期 / 复杂度 / 增长 / 向后兼容 全通过；依赖图无真实环；结构、命名、版本、生命周期四维沿用 repo-lint/check.py 0-error 证据 |
| **重要限定** | 该 15 维模型**不覆盖命令层薄度**（RFC-0003 命令门禁）—— 即分数 HEALTHY 与 H1 的真实红灯**并存**。不得据 100 分推断「全绿」；命令层门禁另见 H1/H2 |

### E. 知识生命周期（P71 §2.6，内部步骤，强制计数）

**Experience Inbox 三态计数**（机器 `<machine-id>`）：

| generated | triaged | promoted | redirected | discarded |
|---|---|---|---|---|
| 0 | 0 | 0 | 0 | 0 |

- **Inbox 状态**：`governance/memory/drafts/` **为空**（0 候选）—— 0 是合法结果；无 discard、无候选被当知识引用（P71 4.10）。
- **logs recycle**：自 2026-10-18 22:55 起新增日志仅 `logs/explore-20261019-102904.md`（项目侧 T-029 探索）与本 run 所属维护日志；**无 ≥2 次复发且未捕获** 的系统级观察。其唯一可沉淀观察（`format-check --check-commit` 早退）**已登记为 `ISSUE-20261018-01`**，不重复捕获。
- **运行分母快照**：追加至 `metrics/by-machine/<machine-id>/knowledge-runs.jsonl`（本 run delta：develop 0 / review 0 / bugfix 0 / change-impact 0，files []；自 watermark `20260929-170742` 累计：develop 11 / review 4 / bugfix 0 / change-impact 4）。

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
