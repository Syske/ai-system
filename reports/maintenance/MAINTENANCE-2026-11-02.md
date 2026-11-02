# 系统巡检报告 — 2026-11-02（weekly）

- 类型: 系统巡检（MAINTENANCE）
- 模式: weekly（`config/maintenance.yaml → next_maintenance = 2026-11-01`，当日到期）
- 日期: 2026-11-02
- 基线: ai-system `e67d216`（本轮 HEAD）；工作树含未提交改动（见 §二 I1 / §三-9）
- 资格考（P98）: **5/5 通过**（E1–E5 全 PASS），记录 `metrics/maintenance-exam-20261102-105148.json`

---

## 决策简报（Decision Brief）

**1. 问题** — 本轮要回答：2026-10-29 之后（8 提交 / 32 文件变化）系统资产是否仍自洽，以及是否存在必须先修的缺陷。

**2. 收益** — 若采纳 R1+R2：`aic` 技能选择器恢复 40/40 可达（现为 34/40，7 个 architecture 技能菜单不可选）；7 份 SKILL.md frontmatter 恢复机器可解析（现被共享解析器读成 `{}`，仅靠正则兜底掩盖）。

**3. 风险** — R1 属 `cli/` 代码变更（L2 级别，需确认）；R2 触碰受保护路径 `skills/`（7 文件纯文本引号化，不改语义，需逐项确认）；两项都不改契约与流程。若只记录不改：7 技能长期不可达、frontmatter 契约违规长期隐蔽。

**4. 建议** — 方向：先修**枚举一致性**（R1，复用已存在的 `tools/skill_index.py` 单一来源，1 个函数），再修 frontmatter（R2，7 处引号化）；17 个开放提案的逐项处置继续压到季度回顾。

**5. 取舍（需用户价值判断）** — ① **枚举修法**：让 `skill_scan._skills_in` 复用 `skill_index.skill_dirs`（推荐，消除第二套枚举）vs 在 `_skills_in` 内自己递归（更小但保留双口径）；② **frontmatter 修法**：给 7 处 description 加引号（推荐，资产侧合规）vs 放宽共享 parser 容忍裸冒号（会弱化 P25「单一解析器」契约）。

**6. 待决事项** — **Q1 已于 2026-11-02 裁定「实施」并完成（见 §十一）**；Q2（frontmatter 门禁化）与 Q3（脱敏盲区登记）经裁定**暂不实施**（避免同一批次扩展检查范围）；R6（上期 S2/S3）仍未裁定。

**7. 未验证** — ①技能选择器之外是否还有第三条加载路径（本轮只验证 `skill_scan` 与 `skill_index` 两个入口）[S]；②7 个 architecture 技能的真实调用频次（无仪器，只有 `workflows/review.md:85` / `templates/runtime/runtime-review.md:249` 的按名引用）[S]；③「修好后菜单显示 40 项」未在 TTY 实测，仅验证函数返回值 [M→未端到端]；④运行分母来自 AI 手写日志文件名，非独立仪器 [N]。

---

## 一、工具校验结果

| 检查 | 结果 |
|---|---|
| quick-check | verdict **OK**（findings 0）；快照 `metrics/quick-check-2026-11-02.json` |
| repo-lint | Skills 40 / Files 40 / **BLOCKERS 0 / ERRORS 0** / WARNINGS 199（baseline 199，new 0） |
| path-audit | files=274，refs=1083，placeholders=139，known_debt=3，**BROKEN 0** |
| extensions-lint | 0 errors / 0 warnings |
| workflow-command-audit | 16 workflows + 14 commands，**0 blockers / 0 errors / 0 warnings** |
| proposal-audit | `--refresh-index` → 0 gate error；106 提案索引，17 开放，4 open action item |
| check.py | **PASS — 0 error / 2 warning**（repo scope 33 项 0 失败；environment scope 4 项 0 失败）；2 条 warning 均为既有「开放提案 / open action item」 |
| prompt-metrics | workflows=16 commands=14；total 187,924 字符（~46,981 tok）；workflow_avg 7,411；**prefix_stable 16/16** |
| context-audit --recent | 本会话 active ~33.9k tok / 1M（3.4%）→ GREEN，无 compaction |
| maintain-delta | `verdict=CHANGED`：自 2026-10-29 起 8 提交 / 32 文件，涉及 cli / config / reports / templates / tools |

> 结论：**无 BLOCKER / ERROR**，可按命令要求进入后续步骤。

### 指标对比

| 指标 | 上期（2026-10-29） | 本期（2026-11-02） | 变化 |
|---|---|---|---|
| Skills | 40 | 40 | = |
| Workflows | 16 | 16 | = |
| RFC / ADR | 14 | 14 | = |
| Governance | 68 | 68 | = |
| Templates | 28 | 28 | = |
| Frontmatter | 33 valid / 1 missing | 33 valid / 1 missing | =（该 1 为**误报**，见 §二-低-1） |
| Skills 平均体量 | 486 行 | 486 行 | = |
| 最大资产 | implement 2,466 行 | implement 2,466 行 | =（< 3,000，Value-Burden 检查未触发） |
| cli 单测模块 | — | 84（repo scope 全绿） | 新增 1 个测试模块 |
| 未提交改动 | 0（clean） | 3 改 + 3 新增 | ↑（见 §三-6） |

规模零增长、门禁零红灯，本轮属**存量缺陷发现型**巡检，非回归型。

---

## 二、巡检发现（按严重度）

### 高

**H1 — `aic` 技能选择器只枚举到 34/40 个技能，7 个 architecture 技能菜单不可达** `[M]`

- 实测：`skill_scan.scan('.')` → **34** 条；`tools/skill_index.py → skill_dirs()` → **40** 个叶子 + 容器 `architecture`。
- 缺失集合（逐个列出，可复核）：`architecture-base`、`context-architect`、`design-review`、`platform-governor`、`provider-architect`、`runtime-architect`、`workflow-architect`。
- 根因 `[S]`：`cli/services/skill_scan.py:128-155` 的 `_skills_in()` 只用 `root.iterdir()` 取**第一层**子目录并要求 `child/SKILL.md` 存在；`skills/architecture/` 是容器目录（无 SKILL.md）→ 整枝跳过。而 `tools/skill_index.py:skill_dirs()` 明确区分叶子与容器（容器下叶子入列），三个工具（repo-lint / repo-metrics / dependency-graph）都用它。
- 受影响入口 `[S]`：`cli/services/skill_launcher.py:211`（交互式技能选择器）。
- 未被测试覆盖 `[S]`：`cli/tests/test_skills_contracts.py:106`（`TestSkillEnumerationSingleSource`）只断言「repo-lint / repo-metrics / dependency-graph 三工具口径一致」，**未包含 cli 侧 `skill_scan`** —— 单一来源不变量只覆盖了一半。
- 严重度取「高」而非「阻断」：7 个技能仍可通过**按名/按路径引用**使用（`workflows/review.md:85`、`templates/runtime/runtime-review.md:249` 直接引用 `design-review.md`），坏的是**发现性与口径一致性**，不是运行时崩溃。

### 中

**M1 — `skills/architecture/*` 的 7 份 SKILL.md frontmatter 不是合法 YAML（description 裸冒号）** `[M]`+`[S]`

- 实测：`yaml.safe_load` 对 7 个文件全部报 `mapping values are not allowed here`（例：`description: Review architecture and workflow designs before implementation begins: challenge ...` 第二个 `: `）。
- 后果 `[M]`：共享解析器 `cli/services/frontmatter.py:read_frontmatter()` 异常即返回 `{}` → 7 个技能的 `name` / `description` 机器侧为空；CLI 侧因 `_read_frontmatter` 还有正则兜底（`FRONTMATTER_NAME` / `FRONTMATTER_DESC`）而**看起来正常**（实测 desc 218~226 字符可恢复）——即故障被兜底掩盖。
- 契约冲突 `[S]`：P25 确立「skill 与 workflow 共用同一 YAML 解析器」；这 7 份资产使该契约在真实数据上不成立。
- 影响面：任何走 `yaml.safe_load` 的消费者（工具链、未来的 lint 严格化、外部打包器）读到空元数据；目前未造成可见故障。

### 低

**L1 — `repo-metrics` 的「Frontmatter 1 missing」是容器目录误报** `[M]`+`[S]`

- `tools/repo-metrics.py:141-167` 对 `skills/*` 每个子目录要求 `SKILL.md`，无则 `missing += 1`；容器 `skills/architecture/` 命中该分支。
- 与 `config/skill-groups.yaml` 明确约定的「无 SKILL.md 的目录（分组容器）自动跳过」相反。
- 影响：指标长期显示 1 missing，掩盖「真实 missing 是否为 0」这一信息。

**L2 — 章节口径 8 vs 9 仍未收敛（2026-10-29 报告「一致性 6」的延续项）** `[M]`+`[S]`

- 事实：`tools/workflow-command-audit.py:36-46` 的 `WORKFLOW_SECTIONS` 为 **9** 项（含 `Phases`），缺失即 **BLOCKER**；16 份 workflow 正文全部含 `## Phases`。
- 落后文档：`workflows/README.md:136-145` 的必备章节编号清单只有 **8** 项（无 Phases）；`cli/commands/aic-maintain.md:72` 仍写 `eight sections in order`。
- 影响：人读文档与机器门禁口径不一致，会诱导后续 workflow 作者漏写 `## Phases`（届时才被 BLOCKER 拦下）。

**L3 — `check.py` 的脱敏门禁在无显式文件列表时只扫 git 已跟踪文件** `[S]`

- 事实：`tools/checks/desensitize.py:_candidates()` 在 `files is None` 时以 `git ls-files` 结果过滤；`tools/checks/__init__.py:124` 的 repo scope 调用**不传** `files`。
- 含义：**「`check.py` PASS」不等于「新建未 `git add` 的文件干净」**（2026-09-24 已实际踩到，记录于 `MAINTENANCE-2026-10-29.md` §10）。
- 现状：`pre-commit` 显式传 staged 列表，因此提交时仍会被拦 —— 属**门禁顺序盲区**，非无界泄漏；但该缺陷目前**只存在于巡检报告**，`reports/ISSUES.md` 与 `reports/proposals/` 均无对应条目（P112 记录的是另一盲区：身份参数）。`[M]`+`[N]`

### 信息

**I1 — 运行日志覆盖：P111 菜单专项只有「间接归属」** `[M]`

- 未提交的 3 改 + 3 增（`cli/services/wizard/selection.py`、`cli/utils/menu/select.py`、`cli/tests/test_project_menu_visibility.py`、`reports/assessments/MENU-LONG-LIST-ASSESSMENT-2026-10-30.md`、`reports/proposals/P111-...`）**没有**对应日期（2026-10-30）的 run log。
- 归属线索存在但为二次引用：`logs/b1-develop-completion-delivery-20261031-010545.md:12` 与 `logs/sa-observation-protocol.md:145` 均声明「工作树既有未提交改动（P111 菜单 / ISSUES / test_dev_setup_audit）未被触碰」。→ 可归属，缺第一手记录。

**I2 — `reports/ISSUES.md` 本轮已有他人未提交改动**（+32 行，新增 ISSUE-20261030-01/02），本轮**未触碰**该文件，避免混入他人变更。`[M]`

**I3 — 机器级观察（仅入 per-run 诊断日志，不入 `last_findings`）**：`extensions` 仓 2 文件未提交（`hotfix-test-doc/template_version.json`、`hotfix-test-doc/templates/hotfix_onepage_storage.tokens.html`）。

---

## 三、一致性抽查结论（逐项）

| # | 检查项 | 结论 | 证据 |
|---|---|---|---|
| 1 | `workflows/*.md` 必备章节齐全且顺序一致 | **通过** | 16/16 均按 Purpose→Runtime→(Phases)→Preconditions→Inputs→Context→Outputs→Exit Criteria→Next 排列；`review.md` 的 `When to Use` 位于 Purpose 之后，恰为 README:147-149 允许的可选节 `[M]`+`[S]` |
| 2 | 章节数量口径与机器门禁一致（8 vs 9） | **失败** | 见 §二 L2 `[M]`+`[S]` |
| 3 | 注册表保持最小（name/workflow/runtime/version） | **通过** | `config/workflows/*.yaml` 16 份全部仅 4 键；`bugfix-modes.yaml` 是模式配置非注册表 `[M]` |
| 4 | Workflow → Runtime 引用存在 | **通过** | 16 份注册表 `runtime:` 目标全部存在（脚本核对，0 缺失）`[M]` |
| 5 | Preconditions / Next 链路闭合 | **通过** | 16 份 frontmatter `next` 目标全部为已注册 workflow 或 `None`；`check.py check_next_sections` 0 error `[M]` |
| 6 | 引用路径存在（governance/standards、loaders、templates/prompts、cli/commands、symlink targets） | **通过** | path-audit 1,083 refs 0 broken；AGENTS.md 49 个路径型 token 的 13 个"未解析"逐个核对均为合法（`.codegraph/`/`.obsidian/` 等可选运行态目录、`ai-system/logs/` 历史路径、命令 flag 片段）；`projects/` symlink 解析正常 `[M]` |
| 7 | Doc-vs-reality（AGENTS.md / OPERATIONS / 契约） | **通过（1 处已知残留）** | `OPERATIONS.md` 唯一未解析路径为 `playbooks/`（本仓无该资产类，`health.md` 记为 N/A）；`AI_DEVELOPMENT_CONTRACT.md` 实际位于 `governance/contracts/`，引用一致 `[M]` |
| 8 | 状态卫生：`.aic-state.yaml` 的项目/变更引用存在 | **通过** | 7 个项目全部存在；`last_change` 指向的 `openspec/changes/<id>` 全部存在（0 缺失）`[M]` |
| 9 | 运行日志覆盖（未提交改动 ↔ logs 记录） | **通过（1 条信息级）** | 3 改 + 3 增均有归属线索；P111 为间接归属，见 §二 I1 `[M]` |
| 10 | 提案遗留逐项处置 | **未批量裁定** | 17 开放 + 4 open action item，见 §九；按 2026-10-29 同口径，批量处置需逐项 D1 决策，不在本轮范围 `[S]` |

---

## 四、修复动作与建议清单

> 纪律：结构调整只提建议；minor fix 需用户确认后执行。本轮**未做任何就地修改**（除工具自身产出：`maintenance.yaml`、索引与快照）。

| # | 动作 | 级别 | 成本 | 不做的成本 |
|---|---|---|---|---|
| **R1** | 修 H1：`cli/services/skill_scan.py` 的 `_skills_in()` 改为复用 `tools/skill_index.py:skill_dirs()`（或递归容器），并给 `TestSkillEnumerationSingleSource` 增加 cli 侧断言「`scan()` 数量 == `skill_dirs()` 叶子数」 | L2（cli 代码） | ~10 行 + 1 测试 | 7/40 技能长期菜单不可达；两套枚举继续漂移，未来新增容器会再次静默漏技能 |
| **R2** | 修 M1：给 7 份 `skills/architecture/*/SKILL.md` 的 `description` 加引号（或改用 `>-` 折叠块），保持文本内容逐字不变 | minor（受保护路径 `skills/`，7 文件） | ~7 行 | frontmatter 契约长期违规；任何严格 YAML 消费方读到空元数据 |
| **R3** | 修 L1：`repo-metrics.get_frontmatter_quality()` 跳过容器目录（与 `skill_index`/`skill-groups.yaml` 口径一致） | minor（`tools/`） | ~5 行 | 「1 missing」误报长期掩盖真实缺口 |
| **R4** | 修 L2：`workflows/README.md:136-145` 必备章节补 `Phases`（8→9）；`cli/commands/aic-maintain.md:72` 的 `eight sections` 改 `nine sections` | minor（文档） | 2 处文字 | 作者按 README 写作将被 BLOCKER 拦下；口径继续漂移 |
| **R5** | 处置 L3：把「脱敏门禁未跟踪文件盲区」登记为 `ISSUE-*`（含 `tools/checks/desensitize.py:154-182` 行号证据），或并入 P112 作为附加盲区 | 记录级 | 1 条记录 | 每轮巡检重复发现、重复记录但不闭环 |
| **R6** | 上期遗留决策状态确认：R1（Phase 4 接线）已由 `fd94013` 落地、B1 已由 `e67d216` 落地；S2/S3/S4 未见对应提交 → 建议显式裁定「继续 / 关闭」 | 决策级 | 1 次裁定 | 决策悬挂，`reports/README.md:227` 的「待用户决策」长期不收敛 |

**未提修复建议的项**：17 个开放提案（§九）按季度回顾节奏推进，本轮不批量裁定。

> **2026-11-02 授权后状态**：**R1、R2 已实施并验收**（diff / 测试 / 受保护路径核对见 §十一）；R3–R6 仍未实施。Q2、Q3 经裁定暂不实施。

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

连续 17 个快照 verdict=OK、findings=0；quick-check 的检查面本轮未捕获到 §二 的 H1/M1（两者不在其扫描范围：quick-check 做 lint/路径/扩展面，不做「枚举一致性」与「frontmatter 可解析性」）→ **建议把 M1 的可解析性检查并入 repo-lint**（见 §八 Q2 的成本说明）。

---

## 六、健康分（15 维模型）

适用 13 维（Dim7 Playbook Coverage / Dim8 Checklist Reuse **N/A**：本仓无 `playbooks/`、无 `checklists/`）。

| 维度 | 结论 | 依据 |
|---|---|---|
| 1 结构 | 通过 | 资产目录归属正确（repo-lint 0 error） |
| 2 Skill 架构 | **未通过** | M1：7 份 frontmatter 非法 YAML；H1：cli 枚举 34/40 |
| 3 Workflow 架构 | 通过 | workflow-command-audit 0/0/0；体量门禁 16/16 ≤100 行正文 |
| 4 能力分布 | 通过 | 跨技能 5 行以上逐字重复块 = **0**（全文比对 40 份 SKILL.md） |
| 5 依赖图 | 通过 | `cycles.real = []`；3 组 `doc_only` 环为既有已知文档级表述 |
| 6 知识组织 | 通过 | 项目知识位于 `governance/memory/`；技能内无项目专有内容 |
| 9 模板复用 | 通过 | 28 份模板**零孤儿**（严格路径引用计数 0/28 未引用） |
| 10 命名一致 | 通过 | repo-lint 0 error |
| 11 版本一致 | 通过 | RFC-0001..0004 + ADR-0001..0009 连续无缺口 |
| 12 生命周期 | 通过 | 归档资产在 `archived/`；活跃区无 deprecated 残留 |
| 13 复杂度 | 通过 | 体量/文件数/依赖深度与上期持平 |
| 14 增长 | 通过 | 5 项核心指标零增长 |
| 15 向后兼容 | 通过 | 40 技能名单与上期完全一致，无移除/改名 |

**评分：12 / 13 = 92.3 → HEALTHY（borderline）**

> 口径说明：92.3 是公式输出，不等于「无问题」。唯一未通过的 Dim2 恰好是**技能可发现性与元数据契约**，属能力入口问题，故本轮将其列为首要建议项。

---

## 七、P71 5.9 知识生命周期计数

| 计数 | 值 | 说明 |
|---|---|---|
| generated（生成候选） | **0** | `governance/memory/drafts/` 为空（`find` 实测 0 文件） |
| triaged（已分诊） | **0** | 无候选可分诊 |
| promoted（晋升正典） | **0** | — |
| redirected（改道 standards/skills/project） | **0** | — |
| discarded（丢弃） | **0** | 无丢弃即无 per-候选理由 |

- **本机标识**：`<machine-id>`（按脱敏门禁，报告不写具体主机名）。
- **Inbox 硬规则遵守**：本轮未把任何候选当作知识引用；`drafts/` 内容为空，无引用可能。
- **logs recycle 扫描** `[M]`：扫描 `logs/` 中 2026-10-01 之后的 **182 份**日志，用复发标记（复发/再次出现/重复出现/反复/仍是/回归/recurrence 等）命中 150 行，**逐行聚类后无重复主题**（150 行分属 150 个不同表述）→ 无「≥2 次且未被捕获」的观察需要落库。已捕获面复核：`extensions 仓未提交` 属机器级（本轮重现，见 I3，只入诊断日志）；`冻结判定器无调用方` 已由 `ISSUE-20261022-03` 捕获（不重复立案）。
- **运行分母快照** `[M]`：已追加 `metrics/by-machine/<machine-id>/knowledge-runs.jsonl` —— watermark `20260929-170742`，**develop 17 / review 12 / bugfix 0 / change-impact 4（合计 33）**，`files` 33 条逐字留档。计数规则与上期一致：`develop-T-*` 归 develop 族、`review-fix-*` / `review-to-fix-*` 归 review 族、`.detail.md` 附件排除、`maintain` 不计入四类仪器。
- **增量核对**：上期 develop 14 / review 11 → 本期 17 / 12，**+3 develop**（`develop-20261029-221332`、`develop-20261030-212358`、`develop-20261031-211500`）、**+1 review**（`review-20261031-005000`），与文件名时间戳一致。

---

## 八、待决事项（每项含推荐 / 成本 / 不决策的成本）

### Q1 —— 是否现在修 H1（技能枚举 34/40）+ M1（frontmatter）？

- **推荐**：修，R1 + R2 同一批（先 R1 后 R2，各自独立验证）。
- **成本**：R1 ~10 行 cli 代码 + 1 条契约测试；R2 7 行文本引号化；验证 = `skill_scan.scan()` 返回 40、`check.py` 全绿、全量单测。
- **不决策的成本**：7 技能继续菜单不可达；frontmatter 契约违规继续被正则兜底掩盖；下个容器目录会再静默漏技能。

### Q2 —— 是否把「frontmatter 可解析性」并入 `repo-lint`（门禁补强）？

- **推荐**：是（与 R2 同批），否则同类缺陷仍只能靠人工巡检发现。
- **成本**：`tools/repo-lint.py` 增加一条 yaml 解析检查（~15 行）+ 既有 7 文件修复（R2）。
- **不决策的成本**：契约层缺陷继续只能事后发现；quick-check 连续 17 次 OK 的「绿」会持续掩盖该类问题。

### Q3 —— L3（脱敏门禁未跟踪文件盲区）登记到哪？

- **推荐**：登记为独立 `ISSUE-*`（证据完整、非设计决策），不并入 P112。
- **成本**：1 条 ISSUE 记录（含 `desensitize.py` 行号与复现方式）。
- **不决策的成本**：该缺陷已连续两轮巡检被记录但无承载物，`reports/ISSUES.md` 查询不到，等于靠人记忆。

> 另有上期遗留 S2/S3/S4 三项（`runtime-develop.md:280` 改道 / `ISSUE-20261022-03` 状态补记 / 章节口径 8→9）状态未裁定 —— 其中 S4 已并入本轮 R4，S2/S3 建议在 Q1 之后单独一轮处理（不同文件、不同验证方式，不合并批次）。

---

## 九、提案状态（`--refresh-index` 后）

- proposal-audit：**0 gate error / 0 warn；106 提案索引；17 开放；4 open action items**
- 开放提案（全部 `Proposed`）：P67 结构性坏味道、P68 工作队列式交接、P73 code-review 历史重入、P75 runtime 模板体量治理、P77 Hindsight 评估、P83 release 报告覆盖门禁、P84 归档 propose/verify 契约维度、P85 规格校验工具抽象层、P86 归档 knowledge 工作流、P89 Registry Governance V1、P92 code-review 目标分支默认、P93 Session/Task Handoff 治理、P94 知识分类标识符作用域、P95 Triage 路由治理车道、P107 retro 回路吸收、P108 写作杠杆吸收、**P111 菜单长列表视口（此前未提交、本轮首次进入索引；与 H1 同属「菜单可达性」主题但不同根因，不合并）**。
- 4 个 open action item：P22（`repo_path_for` 只读 project.yaml 收口，季度候选 C）、P26（分支扩展 provider，按需）、P28（AI 可选跨库 ID 生成，触发条件未到）、P65（C2 IDEA 引擎基线，按需）。
- **处置建议**：保持 **defer 到季度回顾**（与 2026-10-29 同口径）；增量仅在 P111 —— 其「菜单可达性」主题与 H1 相关，若 Q1 采纳可顺带评估是否并入，但两者根因不同（P111 = 视口跟随，H1 = 枚举遗漏），**不建议合并实施**。
- **索引一致性**：`git diff reports/PROPOSALS.md` 仅 3 行（2 增 1 移动），全部由 `proposal-audit --refresh-index` 从提案文件派生；提案文件仍为 SSOT，无手工描述被误删。

---

## 十、本轮副作用与验证

- 工具产出（仓内，git 可见）：`reports/PROPOSALS.md`（`--refresh-index` 派生重写）、`reports/maintenance/MAINTENANCE-2026-11-02.md`（本文件）、`config/maintenance.yaml`（状态更新）。
- 运行态（仓外，允许）：`metrics/maintain-2026-11-02.json`、`metrics/quick-check-2026-11-02.json`、`metrics/prompt-2026-11-02.json`、`metrics/maintenance-exam-20261102-105148.json`、`metrics/by-machine/<machine-id>/knowledge-runs.jsonl`、`temp/maintain-exam/`。
- **未修改**：任何 `skills/`、`tools/`、`cli/`、`workflows/`、`templates/` 资产（R1–R4 均为建议，待确认）。
- 语言门禁（P45）：见本轮执行记录（`tools/language-gate.py` 结果记录于 per-run 诊断日志）。

---

## 十一、Q1 实施记录（R1 + R2，2026-11-02 授权后）

授权范围：`cli/services/skill_scan.py`、CLI 侧枚举一致性测试、`skills/architecture/` 下 7 份 `SKILL.md` 的 `description` 行。**未包含** commit / push 授权，未触碰其他技能、工具、工作流、模板。Q2 / Q3 按裁定暂不实施。

### 11.1 实际 diff

| 文件 | 变化 | 说明 |
|---|---|---|
| `cli/services/skill_scan.py` | +81 / −8 | 新增 `_skill_index()`（按路径加载 `<ai-root>/tools/skill_index.py`，按 root 记忆化；CLI 以 `aic` 包安装，`tools/` 不可 `import`）、`_skill_entrypoints()`（ai-system 技能树委托 `skill_index.skill_dirs()`；其他来源保持原 depth-1 行为）；`_skills_in(root, ai_root=None)` 改为消费入口列表；`scan()` 的配置来源调用传入 ai-system 根 |
| `cli/tests/test_skills_contracts.py` | +36 / −0 | `TestSkillEnumerationSingleSource` 新增 2 例：`test_cli枚举与单一来源一致`（**按路径集合**比较 scan 与 `skill_dirs()`，不只比数量）、`test_cli枚举_容器下嵌套技能全部可枚举`（容器下技能逐个必现） |
| `skills/architecture/{architecture-base,context-architect,design-review,platform-governor,provider-architect,runtime-architect,workflow-architect}/SKILL.md` | 7 文件 × 1 行（7+/7−） | 仅给 `description` 值加双引号；正文、`name`、`inherits` 与其他字段零改动 |

功能行约 20 行，其余为注释/文档字符串（含根因与边界说明）。**未引入第三套枚举规则**：ai-system 技能树的枚举结果直接来自 `skill_index.skill_dirs()`。

### 11.2 验收证据（均本轮 fresh 执行）

| 验收项 | 证据 |
|---|---|
| 集合一致（不只数量） | `scan(core)` 路径集合 == `skill_dirs()` 叶子集合，两者均 **40**，`missing=[]` / `extra=[]` |
| 40 技能全部可发现 | `scan('.', include_local=False)` 共 **41** 条（40 core + 1 extensions）；`architecture/` 下 7 个逐项在内 |
| 菜单层实际可见 | `_group_skills(MenuConfig(...), scan(...))` → 可选项 **41**，`architecture-base` / `design-review` / `workflow-architect` / `platform-governor` 均在菜单文本中 |
| 测试能捕获漂移 | **变异验证**：临时禁用 ai_root 分支（等价回退旧 depth-1）→ `TestSkillEnumerationSingleSource` **FAILED (failures=2)**；还原后 **6 tests OK** |
| 新增测试全绿 | `python3 -m unittest cli.tests.test_skills_contracts` → **Ran 25 tests, OK** |
| 无回归 | 全量 repo 测试腿 → **Ran 1340 tests, OK**；`check.py` → **PASS 0 error / 2 warning**（既有提案 WARN）；`repo-lint` 0/0/**199 持平**；`repo-metrics` 40/16/14/68/28 与巡检期一致 |
| R2 可解析 | 7 份 `read_frontmatter()` 全部返回非空 dict；`yaml.safe_load` 全部通过 |
| R2 语义不变 | `name` / `description` 与修复前 CLI 正则兜底提取值**逐字符相同**（基线存于仓外 `temp/r2-baseline.json`）；`inherits` 字段保留 |
| 不改其他字段 | `git diff --stat skills/` → 7 文件各 `1 insertion / 1 deletion` |

### 11.3 受保护路径核对（P72）

- 授权清单与实际改动逐项比对：7 个 `skills/architecture/*/SKILL.md` 均在授权清单内，无第八个文件；**无删除 / 移动 / 重命名 / 截断**。
- 全仓受保护路径（`governance/` `skills/` `workflows/` `templates/` `tools/` `config/` `rfc/` `reports/`）本步骤只触碰了授权的 7 个 `SKILL.md`；`tools/skill_index.py` **未修改**（仅被调用）。
- `check.py` 的 `protected_paths` 检查随全量门禁执行：**0 error**。

### 11.4 遗留

- 未 commit / 未 push（按授权）。工作树另有他人未提交改动（P111 菜单 / `ISSUES.md` / 语料基线），提交时需按归属分批。
- `scan()` 的 `source` 归属沿用来源根（`architecture/` 下 7 个技能标记为 `core`），在菜单中与其余 core 技能同属「核心按需技能」分组（实测：`Section.text = 核心按需技能`，索引 1–40 均为 core 技能）—— 属预期展示，不是加载行为变更。
- **缓存语义已实测（非待观察）**：`_SKILL_INDEX_CACHE` 按 ai-root 的 realpath 缓存的是**模块对象**，枚举结果每次现算——实测在同一 root 下新建技能目录后，下一次 `_skill_entrypoints()` 立即包含它（动态目录变化不受影响）；且按路径加载的实例独立于 `sys.modules['tools.skill_index']`，既不破坏测试隔离，也意味着**用 `sys.modules` 打补丁无法拦截 CLI 侧调用**（本批新增测试未使用补丁，故无影响；后续如需 mock，应直插 `skill_scan._skill_index`）。
