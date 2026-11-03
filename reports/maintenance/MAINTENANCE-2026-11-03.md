# 系统巡检报告 — 2026-11-03（on-demand）

- 类型: 系统巡检（MAINTENANCE）
- 模式: **on-demand**，Scope = `extensions/hotfix-test-doc`（按上游 `coolcollege-skills/skills/beisen-hotfix-onepage-creater` 最新提交 `79a4eca` 对齐）
- 日期: 2026-11-03
- 基线: ai-system HEAD `542a5ba`（`maintain-delta --check` = **NO_CHANGES**，自 2026-11-02 完整巡检后无提交 → 按 delta 结论跳过全量审计，只跑 quick-check + 状态卫生 + 本次扩展专项）
- 资格考（P98）: **5/5 通过**（E1–E5 全 PASS），记录 `metrics/maintenance-exam-20261103-104535.json`
- 上游来源版本: `coolcollege-skills` @ `79a4eca`（2026-10-25「优化模板内容：新增配置文件格式契约」），工作树仅 CRLF 差异（`git diff --ignore-cr-at-eol` 为空）

---

## 决策简报（Decision Brief）

**1. 问题** — 本轮回答：`extensions/hotfix-test-doc` 是否仍与上游 HotFix 一页纸技能的**最新模板契约**一致；不一致的已改什么、还剩什么没改。

**2. 收益** — 已闭合 3 处文档漂移：表格规范从「8 表」纠正为线上模板实际的「10 表」、补上 v21 七-b「配置文件」章节契约、把 v22 模板的 class/列宽实况写清（避免照旧规格重建表格触发 `data-layout` 门禁 FAIL）；批 2 把七-b 两张配置表从「靠文字规则手工清示例行」变为「字段生成 + 门禁拦截」。

**3. 风险** — 批 1 只改文档；批 2 改 3 个脚本 + 重生成模板产物（令牌 16→19、行区 3→5，模板 sha 不变）。新字段缺省即输出「无变更」，旧 `fields.json` 向后兼容；主要风险是模板再次被重存时 `sync_template` 硬失败（预期设计：锚点缺失即报警，不产出坏模板）。

**4. 建议** — 方向：批 1（文档对齐）+ 批 2（七-b 填充能力）均已完成并验证 → 下一步是**提交**，以及按 §十一 的「泔水」（AI 内容稀释）评估做一次裁剪。

**5. 取舍（需用户价值判断）** — ① **七-b 修法**：已按推荐实施（行区令牌 + 字段生成 + 门禁）；② **表格规格写法**：本轮只加「v22 校准说明」，未逐表重写 v20 规格（见 §十一 S1）；③ **滀水裁剪**：删死脚本 / 合并重复规则 / 归档日志（见 §十一 S2–S4）。

**6. 待决事项** — **Q1 已实施（批 2）**；余下：Q2 扩展仓改动是否提交（建议提交）；Q3 `review.md` 十段契约（建议 defer 季度）；**Q4 滀水裁剪范围**（建议先 S2+S3，S1/S4 季度）。逐项成本见 §十一。

**7. 未验证** — ① repo-lint WARNINGS 185 vs 基线 199 的 −14 具体来源未定位（仅确认 `new 0`）[S]；② 上游 WIKI-TABLES 表格 9/10 写 `class="fixed-table"`（无 `wrapped`）与线上 v22 实测 `fixed-table wrapped` 不一致的原因未核实（二进制/编辑器行为）[S]；③ 文档/脚本改动对**实际建页**的效果未端到端验证（本轮未建/改任何 Confluence 页面，只做本地渲染 + 门禁 + XML 良构）[S]；④ 运行分母来自日志文件名（AI 手写），非独立仪器 [N]；⑤ 「说人话」阈值（150/60/100 字）来自 4 个真实页面的基线，样本小，未做团队共识验证——改阈值只影响 WARN/FAIL 比例，不影响语义 [S]。

---

## 一、工具校验结果

| 检查 | 结果 |
|---|---|
| quick-check | verdict **OK**（findings 0）；快照 `metrics/quick-check-2026-11-03.json` |
| repo-lint | Skills 40 / Files 40 / **BLOCKERS 0 / ERRORS 0** / WARNINGS 185（baseline 199，new 0） |
| path-audit | files=274，refs=1102，placeholders=141，known_debt=3，**BROKEN 0** |
| extensions-lint | **0 errors / 0 warnings**（含本次改动后的扩展域） |
| proposal-audit | `--refresh-index` → 0 gate error；106 提案，**17 开放**，4 open action item，15 未关闭 issue |
| prompt-metrics | workflows=16 commands=14；total **188,242** 字符（~47,060 tok）；workflow_avg 7,431；**prefix_stable 16/16** |
| context-audit --recent | active ~74.9k tok / 1M（7.5%）→ GREEN，无 compaction |
| maintain-delta | `verdict=NO_CHANGES`（自 2026-11-02 完整巡检后 ai-system 无提交）→ 按建议只做 quick-check + 状态卫生 |

> 结论：**无 BLOCKER / ERROR**，可进入专项。

### 指标对比

| 指标 | 上期（2026-11-02） | 本期（2026-11-03） | 变化 |
|---|---|---|---|
| Skills | 40 | 40 | = |
| Workflows | 16 | 16 | = |
| RFC / ADR | 14 | 14 | = |
| Governance | 68 | 68 | = |
| Templates | 28 | 28 | = |
| Frontmatter | 40 valid / 0 missing | 40 valid / 0 missing | = |
| Skills 平均体量 | 486 行 | 486 行 | = |
| 最大资产 | implement 2,466 行 | implement 2,466 行 | =（< 3,000，Value-Burden 未触发） |
| repo-lint WARNINGS | 199 | **185**（baseline 199，new 0） | −14（来源未定位，见 §六-未验证） |
| prompt 字符 | 187,924 | 188,242 | +318（develop/MVP 系列模板改动） |
| 未提交改动（ai-system） | 3 改 + 3 新增 | 12 改 + 6 未跟踪 | ↑（2026-11-02 MVP 产物未收口） |
| 未提交改动（extensions） | 0 | 2 改（hotfix-test-doc v22 同步） | ↑（有日志归属） |

---

## 二、巡检发现（按严重度）

### 高 — 无（本轮 1 项高等级问题当场闭合，见 §四-F1）

### 中

**M1 — `hotfix-test-doc` 七-b 配置表未令牌化，填充后模板示例行随页发布（已修复，批 2 = F6）**

- 证据（修前）：`fill_hotfix_storage.py --fields temp/fields.json` 输出含 1 处 `cmdb-api（举例）` 及「新增：#xxxxxx配置，需要重启服务」示例文本；`check_hotfix_storage.py` 判 SIGNATURE OK（不拦截）。
- 根因（修前）：令牌化只覆盖 一~七.1 标量/块 + 3 个行区；七-b 两张表原样从模板输出。
- 处置：批 2 新增行区令牌 + `config_gray`/`config_prod` 字段 + 示例行门禁（验证见 §九）；修后同命令输出「无变更」×3、示例 0，负例 exit 1。

**M2 — `references/wiki-tables.md` 的表格 class/px 规格停留在 v20 基线，与线上 v22 不一致（本轮加注校准，未逐表重写）**

- 证据（API 实拉 595684344 v22）：表格 1、4、5、6、8、10 为 `class="wrapped"` 且无 `<colgroup>` 宽度；文档写 `fixed-table wrapped` + px 宽度（v20 基线，HEAD 旧 tokens 可验证）。
- 处置：文档新增「v22 校准」段——px 宽度仅描述 v20 基线，改现页**照抄读回 markup、禁止重建**（重建会引入 `data-layout`，门禁 FAIL）。

### 低

**L1 — `workflows/review.md` 有 `## When to Use`（10 段），其余 15 个 workflow 为九段契约**

- 证据：`git log -S` 显示该节自 initial commit（2026-07-31 `99f56d6`）存在，非本轮引入。
- 建议：季度回顾时统一（删该节，或把契约扩为十段并同步 `workflows/README.md`）。本轮 defer。

**L2 — `config/workflows/bugfix-modes.yaml` 非「name/workflow/runtime」最小结构**

- 判定：它是**模式配置**（`default` + `modes`）而非 workflow 注册表，属既定设计；`check.py` 第 15 项已覆盖。记录以免下次维护误判为 A1 复发。

**L3 — extensions 仓 `hotfix-test-doc` 2 个未提交文件**

- 内容：`template_version.json` v20→v22（sha `12070947…`→`498d1f8f…`）+ `templates/hotfix_onepage_storage.tokens.html` 重生成。
- run-log 覆盖：**通过**——`logs/scan-20261031-022519.md:31` 明确记录「工具产物 … 被 sync_template.py 更新至 v22（线上模板漂移 f5f7e9a… → 498d1f8…，属技能既有流程）」。
- 建议：随本轮文档改动一并提交（Q2）。

**L4 — ai-system 工作树 12 改 + 6 未跟踪（2026-11-02 MVP 系列）**

- run-log 覆盖：**通过**（`logs/aic-mvp0-*`、`logs/maintain-20261102-*`、`logs/mvp0-*` 共 7 份当日日志 + `reports/maintenance/MAINTENANCE-2026-11-02-*.md`）。
- 属既有未收口状态，非本轮引入。

### 信息

- **I1** quick-check 连续 18 个快照 verdict=OK、findings=0。
- **I2** 上游 `beisen-hotfix-onepage-creater` 自身有两处文档不一致（不属本工作区资产，仅记录）：①表格 9/10 写 `class="fixed-table"`（无 `wrapped`），线上 v22 实为 `fixed-table wrapped`；②其第 7.4 步仍写「8 个表格」而 §4 已写 10 表。

---

## 三、一致性抽查结论

| 抽查项 | 结论 | 证据 |
|---|---|---|
| workflows/*.md 九段顺序 + 术语 | **部分通过（1 项既有偏差）** | 15/16 个 workflow = `Purpose/Runtime/Phases/Preconditions/Inputs/Context/Outputs/Exit Criteria/Next`；`review.md` 多 `When to Use`（=L1，initial commit 起） |
| config/workflows 注册表最小化 | **通过** | 16 个注册表文件均仅 `version/name/workflow/runtime`；`bugfix-modes.yaml` 为模式配置（=L2） |
| 引用路径存在（governance/standards、loaders、templates/prompts、cli/commands、projects 软链） | **通过** | `path-audit`：refs 1102 / **BROKEN 0** / 绝对外部路径 0 |
| Runtime 引用存在（workflow → templates/runtime/*） | **通过** | 16 个注册表 runtime 字段指向的文件均存在（path-audit 覆盖） |
| Preconditions / Next 链闭合 | **通过** | 抽查 `hotfix-test-doc.md`、`bugfix.md`、`release.md` 的 Next 均指向已存在 workflow |
| Doc-vs-reality（AGENTS.md / AI_DEVELOPMENT_CONTRACT 图 vs 实际布局） | **通过** | 目录图所列 `ai-system/ docs/ launch/ logs/ metrics/ outputs/ projects/ repositories/ temp/ workspaces/` 全部存在；`projects/` 软链目标可达 |
| 状态卫生（`.aic-state.yaml` 项目/变更引用仍存在） | **通过** | 8 个项目目录全部存在；`last_project=202610-housekeeping-oss-backup-cleanup` 存在 |
| Run-log 覆盖（未提交改动 vs logs 记录） | **通过** | ai-system 改动 ↔ 2026-11-02 系列日志；extensions 2 文件 ↔ `logs/scan-20261031-022519.md` |
| 提案遗留（open proposal / `- [ ]` 处置） | **通过（登记）** | 17 开放提案 + 4 open action item + 15 未关闭 issue（其中 3 已 fixed）；本轮无新增/关闭，处置建议见 §四 |

---

## 四、修复动作与建议清单

### 本轮已执行的修复（用户指令：按上游最新版更新扩展；改动前已核对来源与线上模板）

| # | 等级 | 动作 | 文件 | 验证 |
|---|---|---|---|---|
| F1 | 高 | 表格规范 8 表 → **10 表**；新增表格 9（灰度配置表）/表格 10（线上配置表）规格 + 「七-b 节整体结构」段；表 8 从 §4.1 之后移回 §4；错误清单补「表格 9/10 无 `<thead>`」「七-b 表不得删/改结构」「示例行不得随页发布」 | `references/wiki-tables.md` | 18/18 断言 PASS（文档声明 ↔ 线上 v22 实拉模板逐项比对：10 表、列宽 86/91/106/684 与 86/93/108/689px、`highlight-#e6fcff`/`#2684ff`、9/10 无 thead） |
| F2 | 中 | 新增 v22 校准说明（px 宽度仅 v20 基线；改现页照抄读回 markup，禁止重建，否则触发 `data-layout` FAIL） | `references/wiki-tables.md` | 同上 |
| F3 | 高 | `create` 子技能新增特殊规则 6（七-b 保留结构 / 无变更也注明「无变更」/ 示例行必清 / 未令牌化需按锚点手改）；核心规则速查补「七-b 配置文件」行，表格 HTML 行补 v21 表格 9/10 | `skills/create/SKILL.md` | 与上游 79a4eca 章节契约逐条对照；`check_hotfix_storage` 回归 SIGNATURE OK |
| F4 | 中 | `update` 子技能：变更类型映射新增「配置变更 → 七-b」；「8 表样式」→「10 表样式」 | `skills/update/SKILL.md` | 同上 |
| F5 | 低 | 吸收资产表补 10 表 + 七-b 契约；README 结构补 `references/`，rowprotos 描述改「行区原型」；OPTIMIZATION_LOG 新增条目 | `references/mcp-to-scripts.md`、`README.md`、`OPTIMIZATION_LOG.md` | `extensions-lint` 0/0；`sync_template.py --check` → OK（sha `498d1f8f9d88`, v22） |
| **F7** | **高（批 3）** | **一页纸正文「说人话」**：新增 `references/one-pager-writing.md`（8 条规则 + 每节目标长度 + 同一事实反例→正例）；`check_hotfix_storage.py` 增说人话门禁（段落 >150 字 FAIL；句 >60 / 单元格 >100 / 套话 / 跨节重复 → WARN；模板文字排除）；`create`/`update` 技能接入 | `references/one-pager-writing.md`、`scripts/check_hotfix_storage.py`、`skills/create/SKILL.md`、`skills/update/SKILL.md`、`README.md` | 基线 4 真实页：3 页命中长段、简洁页 0 误报；同一事实改写版 PASS（FAIL 0 / WARN 3）；原始 267 字版 FAIL 1 |
| **F6** | **高（批 2 = Q1）** | 七-b 配置表令牌化：`sync_template` 新增 2 个行区令牌；`fill` 新增 `config_gray`/`config_prod`（按服务生成行、rowspan 同步、Blue/BGY 分组、保留说明行、缺省 → 「无变更」）；`check` 新增示例行门禁 | `scripts/sync_template.py`、`scripts/fill_hotfix_storage.py`、`scripts/check_hotfix_storage.py`、`templates/*` | 见 §九：A/B/C 三用例 + XML 良构 + `py_compile` + `sync --check` |

**行为回归面**：批 1 未改脚本；批 2 改 3 个脚本 + 重生成模板产物（令牌 16→19、行区 3→5）。回归证据：无 config 字段的旧 `fields.json` 仍输出 `SIGNATURE OK`（「无变更」×3）；`sync_template --check` 报告模板 sha 未变（`498d1f8f`, v22）。

### 建议（未实施，需决策）

| # | 建议 | 成本 | 不决策的成本 |
|---|---|---|---|
| ~~R1~~ | ~~七-b 配置表令牌化~~ → **已于批 2 实施（F6）** | — | — |
| R2 | `workflows/review.md` 十段 vs 九段契约统一（删 `When to Use` 或扩契约） | 文档 1 处 + 契约同步 | 契约抽查长期保留 1 项既有偏差，后续维护反复重报（L1） |
| R3 | 把「表格规格 ↔ 线上模板」的一致性做成脚本断言（从 `templates/*.tokens.html` 自动生成/校验 `wiki-tables.md` 的表格清单）＝ §十 S1 | 新工具 ~80 行 | 模板每次被重存（如 v20→v22）就再漂一次（M2 即此类） |
| R4 | 17 个开放提案 + 4 open action item + 11 open issue 继续压到季度回顾（本轮无新增、无关闭） | 0（本轮） | 与上期同（既有 defer 决策） |
| R5 | **AI 滀水裁剪**（§十 S2+S3 先做：删 0 引用脚本、重复规则收敛为指针） | 小／~−30 行 + 去 4 处同步义务 | 规则改一处漏三处、死脚本计入维护面 |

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
| 2026-10-26 | OK | 0 |
| 2026-10-29 | OK | 0 |
| 2026-11-02 | OK | 0 |
| 2026-11-03 | OK | 0 |

## 六、提案状态（自动生成）

- proposal-audit: 0 gate error / 0 warn / **17 开放提案** / 4 open action items
  - 开放: P107-RETRO-ABSORPTION, P108-WRITING-LEVERS-ABSORPTION, P111-MENU-LONG-LIST-VIEWPORT, P67-STRUCTURAL-SMELL-CAPABILITY, P68-WORKQUEUE-HANDOVER, P73-CODE-REVIEW-HISTORY-REENTRY, P75-RUNTIME-TEMPLATE-SIZE-GOVERNANCE, P77-HINDSIGHT-EVALUATION, P83-RELEASE-REPORT-COVERAGE-GATE, P84-ARCHIVE-PROPOSE-LITE-FULL-TIER, P85-SPEC-TOOL-ABSTRACTION-LAYER, P86-ARCHIVE-KNOWLEDGE-BOOTSTRAP, P89-REGISTRY-GOVERNANCE-V1, P92-CODE-REVIEW-REQUIREMENT-BRANCH-DEFAULT, P93-SESSION-HANDOFF-GOVERNANCE, P94-KNOWLEDGE-CLASSIFICATION-IDENTIFIER-SCOPE, P95-TRIAGE-GOVERNANCE-LANES
  - open action items: P22-WSL（`repo_path_for` 收口，季度候选 C）、P26（分支扩展 provider，按需）、P28-D（AI 可选生成，触发条件未到）、P65-C2（IDE 引擎基线，按需）
  - 未关闭 issue: 11 open + 1 fixing（其余 3 已 fixed）
- 本轮处置：**无 approve / 无 reject / 无新增提案**；R1–R3 为本报告建议，需用户裁定后才建提案。

---

## 七、知识生命周期（内部阶段）

### 7.1 logs 回收（复发观察）

扫描 `logs/` 中 2026-10-01 之后的运行日志，含复发标记的行聚为 150 个簇（上期同口径），**无「≥2 次复发且从未捕获」的观察**；本轮新增 2 份可归属日志（`develop-20261103-104100.md`、`develop-live-verify-20261102-145344.md`）内容为任务态交付记录，非系统性复发观察 → 无 capture / 无 proposal。

### 7.2 Experience Inbox 分诊（P71）

- Inbox 位置 `ai-system/governance/memory/drafts/`：**不存在/空** → 无候选。
- 计数（P71 5.9，必记）：**generated 0 / triaged 0 / promoted 0 / redirected 0 / discarded 0**；discard 原因：无（无候选）；机器 `<machine-id>`。
- 本轮未引用任何 Inbox 候选作为知识。

### 7.3 运行分母快照（P71 5.9）

- 快照已追加：`metrics/by-machine/<machine-id>/knowledge-runs.jsonl`（ts `2026-11-03T10:59:30+08:00`，watermark `20260929-170742`）。
- 计数：develop **19** / review **12** / bugfix **0** / change-impact **4**（合计 35），`files` 35 条逐字记录；vs 上期 33 → +2（`develop-20261103-104100.md`、`develop-live-verify-20261102-145344.md`，后者按 `develop-` 前缀归入 develop 家族，同 `develop-T-001-*` 惯例）。

---

## 八、本轮改动清单（供提交核对）

```
extensions/hotfix-test-doc/
├── scripts/sync_template.py          (M) 七-b 两表行区令牌化 + 行原型捕获
├── scripts/fill_hotfix_storage.py    (M) config_gray / config_prod 字段 → 行生成
├── scripts/check_hotfix_storage.py   (M) 示例行残留门禁（（举例） / #xxxxxx）
├── templates/hotfix_onepage_storage.tokens.html (M) 重生成：19 令牌 / 5 行区
├── templates/hotfix_onepage.rowprotos.json      (M) 新增 ROWS_CONFIG_GRAY/PROD 原型
├── template_version.json             (M) v22 记录（10-31 同步，本轮 sync 重写、sha 不变）
├── references/wiki-tables.md         (M) 10 表 + 表格 9/10 + 七-b 结构 + v22 校准 + 错误清单
├── references/one-pager-writing.md   (A) 说人话 8 条规则 + 每节目标长度 + 反例→正例
├── references/mcp-to-scripts.md      (M) 吸收资产 8 表→10 表 + 七-b 契约
├── skills/create/SKILL.md            (M) 特殊规则 6（七-b）+ 字段 schema + 核心规则速查
├── skills/update/SKILL.md            (M) 变更类型映射（配置变更 → 七-b）+ 10 表
├── README.md                         (M) 结构补 references/、行区原型措辞
└── OPTIMIZATION_LOG.md               (M) 2026-11-03 两条（批 1 文档 / 批 2 令牌化）
```

本轮共 12 个文件（批 1：6 个文档；批 2：3 个脚本 + 3 个模板/版本产物）。

---

## 九、批 2：七-b 配置表令牌化（Q1 已确认、已实施）

| 文件 | 改动 |
|---|---|
| `scripts/sync_template.py` | `tokenize_config_table(s)`：七-b 两表数据行 → `{{ROWS_CONFIG_GRAY}}` / `{{ROWS_CONFIG_PROD}}`（表头 / `注意事项` 列表 / RocketMQ 说明行原样保留），并捕获行原型 |
| `scripts/fill_hotfix_storage.py` | 新字段 `config_gray` / `config_prod`：按服务生成行、`rowspan` 随行数同步、`config_prod` 按 Blue/BGY 分组并保留组间说明行；字段缺省 → 各环境单行「无变更」 |
| `scripts/check_hotfix_storage.py` | 新门禁：残留 `（举例）` / `#xxxxxx` 判 FAIL |
| `templates/*` + `template_version.json` | 重生成：令牌 16 → **19**，行区 3 → **5**；模板 sha 不变（`498d1f8f`, v22） |
| `skills/create/SKILL.md`、`references/wiki-tables.md`、`README.md`、`OPTIMIZATION_LOG.md` | 字段说明与「不再是手工清示例行」的措词同步 |

**验证（全部本轮实测）**

| 用例 | 结果 |
|---|---|
| A 无 `config_*` 字段 | `fill` + `check` → SIGNATURE OK；「无变更」×3（灰度/Blue/BGY）、示例 0、XML 良构 PASS |
| B 灰度 2 服务 + 线上 Blue×2 / BGY×1 | 灰度 `rowspan=2` / 3 行；线上 `rowspan=2,1` / 5 行（含 RocketMQ 说明行、BGY 组）；示例 0、XML 良构 PASS |
| C 负例（`（举例）` 注入） | `check_hotfix_storage.py` **exit 1** 并指名残留文本 |
| 回归 | `sync_template --check` OK（v22, `498d1f8f`）；`py_compile` PASS；`extensions-lint` 0/0 |

---

## 十、AI 泔水 → 一页纸「说人话」（本轮新增，已实施）

用户澄清：泔水指**发到 Wiki 的一页纸正文**（冗长抽象、读完抓不住重点），要求说人话且不丢语义。先量真实页面，再落规则与门禁。

### 基线（4 个真实页面 + 本扩展示例，read-only 量测）

| 页面 | 最长正文段落 | 门禁结果 |
|---|---|---|
| 727736790 素材解析 NPE | **二节 446 字** | FAIL ×4（二 446 / 三 165+189） |
| 727743513 AI 阅卷 | 一节 172 / 三节 189 字 | FAIL ×2 |
| 727740103 存储白名单 | 二节 153 / 六节 182 字 | FAIL ×2 |
| 727738752 考试统计 Apollo | 七节 162 字 | **PASS（简洁页零误报）** |
| 本扩展示例 fields（六节） | 267 字一段 | FAIL ×1 |

结论：真实泔水不是套话词，而是**大段连续叙述**（133–446 字一段、无要点、复述过程）。

### 已实施（批 3）

| 文件 | 改动 |
|---|---|
| `references/one-pager-writing.md`（新） | 8 条写作规则 + 每节写什么/目标长度 + **同一事实反例→正例**（267 字一段 → 5 个要点）+ 门禁口径 |
| `scripts/check_hotfix_storage.py` | 「说人话」检查：段落 > 150 字 **FAIL**；句 > 60 字 / 单元格 > 100 字 / 套话词 / 跨节重复句 → WARN；模板自带文字（含行原型）排除 |
| `skills/create/SKILL.md` | 建页前门禁第 ⑦ 项；写法不符 → 改 `fields.json` 重跑（不是改 HTML）；速查表加「说人话」行 |
| `skills/update/SKILL.md` | 新写/改写正文同样适用（2 处指针） |

**验证**：同一事实改写版 `fill`+`check` → SIGNATURE OK、FAIL 0、WARN 3（长句提示）；原始浇入版 FAIL 1；真实页面 3/4 命中长段且简洁页 0 误报；模板 RocketMQ 说明（182 字单元格）不再误报；`py_compile` / `extensions-lint` 全过。

### 附：扩展文档侧的同类问题（次要，未实施）

| 信号 | 实测 | 建议 |
|---|---|---|
| 规则重复 | 「禁改章节」「无变更」「data-layout」各出现在 4 个文件 | S3：规范留 1 处 + 指针 |
| 过期规格 | `wiki-tables.md` §4 表格 1/4/5/6/8 的 v20 px 宽度（v22 已无） | S1：改由模板自动生成 |
| 死/legacy 资产 | `fix_empty_td.py` 引用 0；Markdown 建页 legacy ~600 行 | S2：删除或标注未接线 |
| 日志体量 | `OPTIMIZATION_LOG` 529 行占文档 35% | S4：归档到季度文件 |

## 十一、未验证项

1. repo-lint WARNINGS 199→185（−14）的具体条目来源未定位，只确认 `new 0` [S]。
2. 上游 WIKI-TABLES 与线上 v22 在表格 9/10 `class` 上的差异原因未核实 [S]。
3. 文档改动对「实际建页」的影响未端到端验证：本轮未创建/更新任何 Confluence 页面 [S]。
4. 运行分母依赖日志文件名（AI 手写），非独立仪器 [N]。
