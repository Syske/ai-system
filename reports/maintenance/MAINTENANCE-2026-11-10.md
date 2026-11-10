# 系统巡检报告 — 2026-11-10（weekly）

- 类型: 系统巡检（MAINTENANCE）
- 模式: **weekly**（`next_maintenance=2026-11-09`，已到期；本周检节奏）
- 日期: 2026-11-10
- 仓库 HEAD: `65d3b446fca680c29e0367bccfffdb1cc7032df9`（`main`，工作树在修复前干净）
- 资格考（P98）: **PASS 5/5**（E1–E5 全 PASS，`binding_ok=true`）→ `metrics/maintenance-exam-20261110-160249-3694d1e2.json`

---

## 决策简报（Decision Brief，7 要素）

1. **问题**：本周 AI System 是否仍处于可交付状态；`check.py` 为什么从 PASS 变成 2 项红。
2. **收益**：修完 2 项红灯后 `check.py` repo scope 恢复 0 error，后续每次提交不再在「已知红灯」噪声下做判断。
3. **风险**：① 两项修复都动了受保护/门禁相关面（`reports/` 改名、语料基线数字），如果语料判定口径本身错了，会把「红灯」合法化成基线（已用「只改数字、不动既有 9 项断言」限制放大面）；② 18 个开放提案长期悬挂，提案池正在失去分诊价值。
4. **建议**：本轮只做 2 项 D-REPRO 修复（已获授权并已执行），提案池处置推到季度回顾统一裁定。
5. **权衡**：`test_baseline` 漂移的处置有两条路——改断言（本轮采用，成本 1 行，承认新项目入语料）或修语料（把新项目排除在 in-scope 外，成本更高且与作用域规则冲突）。
6. **待决事项**（详见 §四）：
   - **D1** 18 个开放提案 + 4 个 open action item 批量裁定 · 建议季度回顾统一过 · 成本约 1 次回顾会 · 不决策代价：提案池每轮巡检重复报告同一批条目，分诊信息持续贬值
   - **D2** 2026-11-02 遗留 R5「内容门禁未跟踪文件盲区」 —— **本轮已裁决并落地（不登记 ISSUE，直接修）**：评估发现缺陷同时覆盖 `secret_scan`，用户裁定「扩扫描面」并要求明确范围 → 已按 L1（索引 ∪ 未忽略的未跟踪）实施，4+2 个回归用例，`check.py` 仍 0 error（详见 §二 M1 / §四 F5–F8）。
   - 超出 V1 上限（≤3）的候选项 **D3**（2026-11-07 巡检遗留的 ANCHOR 缺陷单独立项）**本轮不提出**，仅记录在 §二。
7. **未核实**：`[M]`=实测、`[S]`=源码/文档读取、`[N]`=推断。标注 `[N]` 的条目未经运行验证。

---

## 一、工具校验结果

| 门禁 | 运行前 | 修复后 |
|---|---|---|
| quick-check | verdict **OK**（findings 0） | OK（findings 0） |
| repo-lint | 0 BLOCKER / 0 ERROR / 185 WARN（baseline 199，new 0） | 同左 |
| path-audit | 275 文件 / 1113 引用 / 142 占位 / 3 已知债 / **0 broken** | 275 文件 / 1117 引用 / 143 占位 / 3 已知债 / **0 broken**（新增引用来自本轮报告与 `last_findings`） |
| workflow-command-audit | 16 workflows / 14 commands / **0/0/0** | 同左 |
| extensions-lint | 0 errors / 0 warnings | 同左 |
| proposal-audit | 0 gate error / 0 gate warn | 同左 |
| prompt-metrics | 16 workflows / 14 commands / 188,242 chars / prefix_stable 16/16 | 同左 || **check.py（repo scope）** | **33 items，failed=2，error=2 → FAIL** | **33 items，failed=0，error=0，warning=2 → PASS** |
| maintain-delta | `--check` verdict **CHANGED**（自 2026-11-03 起 14 提交 / 50 文件，涉及 cli, config, reports, skills, templates, tools, workflows → 按建议跑全部子集） | `--record` 已执行（基线 = 本轮末 HEAD） |
| context-audit | 本会话 ~31.4k tokens / 1M window = **3.1% GREEN**，无压缩（P70 趋势观察，非 token 目标） | 同左 |

`check.py` environment scope 本轮 4/4 通过、0 失败 `[M]`。

### 指标对比（vs `maintain-2026-11-06.json`）

| 指标 | 上期 | 本期 | 变化 |
|---|---|---|---|
| Skills | 40 | 40 | = |
| Skill 平均行数 | 486 | 487 | +1 |
| Workflows | 16 | 16 | = |
| RFC | 14 | 14 | = |
| Governance | 69 | 69 | = |
| Templates | 28 | 28 | = |
| Frontmatter 合规 | 40 / 0 missing | 40 / 0 missing | = |
| `repository-maintainer` 行数 | 1241 | 1261 | **+20**（2026-11-07 run-binding 加固写入） |

快照：`metrics/maintain-2026-11-10.json`。结论：核心资产零增长，唯一变化是 11-07/11-08 那批 run-binding 修订 `[M]`。

---

## 二、巡检发现（按严重度分级）

### 高

**H1 — `check.py` repo scope 2 项红灯（**已在用户授权后修复**，证据见 §四）** `[M]`

- **H1-a `reports_scope` 分类违规**：`reports/assessments/RUN-BINDING-CLOSURE-DECISION-2026-11-08.md: entry does not match category 'assessments'`。
  - 根因：HEAD `65d3b44` 新增文件名后缀 `DECISION`，不在 `tools/checks/reports_scope.py:23-27` 的 assessments 词表（`ASSESSMENT|REVIEW|DIAGNOSIS|ANALYSIS|REEVALUATION|OPTIMIZATION|REPORT|HANDOVER`）；`decisions/` 只接受 `VALUE-BURDEN-DECISION-*`，因此该文件**在现有分类体系下没有合法归属**。该文件自身 §5 亦自记「归属未确认」。
  - 交叉证据：`cli/tests/test_reports_scope.py::test_real_repo_is_clean` 同源失败——门禁与单测一致，不是偶发。
- **H1-b `test_baseline` 语料漂移**：`10 != 9`（`cli/tests/test_dev_setup_audit.py:245`）。
  - 根因：本机 `workspaces/` 2026-11-10 新增第 10 个 in-scope 项目 `202612-api-v3-conversion`（9 张卡；`project-context.yaml`/`workspace.yaml`/branches 三项 missing）。断言设计上即「语料漂移 → 强制人工复核」`[S]`。
  - 历史：该漂移 2026-11-07 巡检已记录并列为待裁定项（`logs/maintain-20261107-212834.md`「下一步建议 2」），11-08 未决，今日复现。

### 中

**M1 — 内容门禁「未跟踪文件盲区」第 3 次复现 → 本轮已修复（用户授权 L1）** `[M]`+`[S]`

- 事实：`tools/checks/desensitize.py` 与 `tools/checks/secret_scan.py` 在 `files is None` 时均以 `if rel not in tracked: continue` 过滤到 git **索引**；`check.py` repo scope 不传 `files` —— 而同构缺陷在 **两个门禁** 里逐字重复（评估时才发现，上轮报告只写了脱敏）。
- 复现（临时 git 仓，零改动本仓）：同一份未 `git add` 的 `new-report.md`（含本机主机名 + 一个假 key 形态）→ `findings(None)`（= `check.py`）**0 命中 ×2**；`findings(['new-report.md'])`（= `pre-commit`）**1 命中 ×2**（`D1` / `S1`）。
- 真实命中：`reports/maintenance/MAINTENANCE-2026-10-29.md:252` —— 那次报告把主机名写进 P71 表，`check.py` 判 PASS，是 `.githooks/pre-commit` 在提交时拦下的。
- **已修（见 §四 F5–F8）**：扫描集由「索引」改为「索引 ∪ 未忽略的未跟踪」（`git ls-files --cached --others --exclude-standard`），单源落 `checks/base.scanned_rels()`；忽略文件（`.env`、机器层配置、Experience Inbox、构建产物）**仍排除**。
- 影响边界（修复前）：`pre-commit` 显式传 staged 列表仍会拦，属**门禁顺序盲区**而非无界泄漏；但 `core.hooksPath` 需每克隆手动设置、`--no-verify` 可逃、无服务端 CI ⇒ 新克隆上该窗口无任何门禁。

**M2 — 2026-11-08 两个提交缺同日 run log** `[M]`

- `6be3891`（feat: run-binding，08:34）、`65d3b44`（docs: 登记收尾判定，08:43）在 `logs/` 无 `2026-11-08` 记录；最近的日志是 `maintain-20261107-212834.md`（21:28，跨日不覆盖 08:34 会话）。
- 关联风险：H1-a 那个「归属未确认」的文件正出自这批无日志提交 → 归属缺口与分类违规同源。

### 低

**L1 — 提案池持续膨胀**：18 Proposed + 3 Approved（P102/P106/P110 已批未实施）+ 4 open action item（P22/P26/P28/P65，与上期同批，无新增）`[M]`。巡检每轮都报告同一张清单，属「重复发现但不收敛」。

**L2 — `reports/assessments/RUN-BINDING-CLOSURE-ASSESSMENT-2026-11-08.md` 内容时效自相矛盾（未修，仅记录）**：文件正文声明「未获独立复核」「不提供真实性保证」，而本轮资格考闸门恰恰依赖 Run-Binding 判据放行 `[S]`。不是本轮可裁定项，但下一轮若引用该文件必须连读其 §0 否定性结论。

### 信息

**I1 — 依赖图工具分层推断局限**：`dependency-graph.py` 把 15 个技能判为 `unknown` 层（关键词推断），非真实缺陷 `[M]`。

**I2 — 机器级观察（只入诊断日志，不入 `last_findings`）**：`202612-api-v3-conversion` 与 `202612-agent-mcp-optimize` 两个 workspace 今日新建（14:24 / 14:35），后者 0 卡故不进 in-scope。

**I3 — M1 修复后评估附带发现（2 项，均未修）** `[M]`+`[N]`

- **非 git 环境的不对称诚实** `[M]`：`git` 不可用时两者都退化为全量扫描，但 `secret_scan` 有 1 处 `c.skip` 覆盖腿（明确记「覆盖率不可验证」），`desensitize` 有 **0** 处 → 同情形下后者**静默**。约 3 行可对齐，本抡未做（未列入授权范围）。
- **非 git 回退的潜在假阳性** `[N]`（**未实测触发**）：git 不可用时忽略规则失效 → `config/environments/local.yaml`（被 gitignore、内含 `/home/<user>`）会进入 desensitize 扫描面并可能 ERROR。本机仅 `.template` 故未观察；常见于 tarball / CI 副本。

---

## 三、一致性抽查结论（逐项）

| # | 检查项 | 结论 | 证据 |
|---|---|---|---|
| 1 | `workflows/*.md` 九章节齐全且顺序一致 | **通过** | `workflow-command-audit` 以 `WORKFLOW_SECTIONS`（9 项）逐份核对，16/16，0 blocker/0 error `[M]` |
| 2 | 章节数量口径一致（README vs 命令文档 vs 门禁） | **通过** | `workflows/README.md:138` 已含 `Phases`；`cli/commands/aic-maintain.md:72` 写 `nine sections`（2026-11-02 R4 已落地）`[S]` |
| 3 | `config/workflows/*.yaml` 注册表最小 | **通过** | 17 份文件，16 份 workflow 注册表仅 `name/workflow/runtime/version`，额外键文件仅 `bugfix-modes.yaml`（模式配置，非注册表）`[M]` |
| 4 | Workflow → Runtime 引用存在 | **通过** | `check.py` workflow 相关项 0 error；`templates/runtime/` 引用全部命中 `[M]` |
| 5 | Preconditions / Next 链路闭合 | **通过** | `check_next_sections` 0 error；16 份 frontmatter `next` 目标均为已注册 workflow 或 `None` `[M]` |
| 6 | 引用路径存在（governance/standards、loaders、templates/prompts、cli/commands、symlink） | **通过** | `path-audit` 1113 refs / **0 broken**；`projects/` 符号链接解析正常 `[M]` |
| 7 | Doc-vs-reality（AGENTS.md 目录树 / OPERATIONS 节） | **通过** | AGENTS.md 九个顶层目录 9/9 实际存在；`OPERATIONS.md` §9 Repository Maintenance Rules 存在且与 maintain 步骤对应 `[M]` |
| 8 | 状态卫生：`.aic-state.yaml` 项目/变更引用存在 | **通过** | 9 个项目目录全部存在；`last_change` 指向的 `openspec/changes/<id>` 0 缺失；`last_project=202612-api-v3-conversion` 存在 `[M]` |
| 9 | 运行日志覆盖（未提交改动 ↔ logs） | **未通过（M2）** | 工作树修复前干净；但 2026-11-08 两提交无同日日志 `[M]` |
| 10 | 提案遗留逐项处置 | **未批量裁定（L1）** | 18 开放 + 4 action item，按 2026-10-29/11-02 同口径需逐项 D1 决策，不在本轮范围 `[S]` |

周检四项（重复/依赖/孤儿/健康分）：

- **重复**：40 份 `SKILL.md` 全文比对，≥5 行逐字重复块 = **0** `[M]`
- **依赖图**：`cycles.real = []`，3 组 `doc_only`（review↔review-changes、idea-build↔java-maven、explore↔explore-codebase，均为文档级表述）`[M]`
- **孤儿资产**：40 个技能中外部引用为 0 的 = **0**；28 份模板引用为 0 的 = **0** `[M]`
- **健康分**：见 §八

---

## 四、修复动作与建议清单

### 已执行（用户 2026-11-10 授权，逐个列明受保护路径）

| # | 动作 | 文件 | 性质 |
|---|---|---|---|
| F1 | 重命名（内容零改动） | `reports/assessments/RUN-BINDING-CLOSURE-DECISION-2026-11-08.md` → `RUN-BINDING-CLOSURE-ASSESSMENT-2026-11-08.md` | 受保护路径 `reports/`，改名经用户逐项确认 |
| F2 | 同步索引引用（1 行） | `reports/README.md:274` | 同上 |
| F3 | 语料基线 `9 → 10` + 根因注释（既有 9 项断言未改） | `cli/tests/test_dev_setup_audit.py:245` | `cli/`，非受保护 |

### 已执行第二轮（用户 2026-11-10 二次授权，M1 止血：扩扫描面 L1）

| # | 动作 | 文件 | 性质 |
|---|---|---|---|
| F5 | 新增单源 `scanned_rels()`：`git ls-files --cached --others --exclude-standard`（索引 ∪ 未忽略的未跟踪）；git 不可用 → `None`（保留「不过滤」旧语义，不得静默不扫） | `tools/checks/base.py`（+~28 行） | 受保护路径 `tools/`，经用户明确确认 L1 范围 |
| F6 | 删本地 `_tracked_rels`，改用 `scanned_rels(ROOT)` | `tools/checks/desensitize.py` | 同上 |
| F7 | 同上（`_tracked_rels` 保留为薄封装，`c.skip` 覆盖腿判据不变） | `tools/checks/secret_scan.py` | 同上 |
| F8 | 6 个回归用例（临时 git 仓，不碰本仓）：未跟踪文件命中 `D1`/`S1`、已 staged 仍扫、已忽略文件**不**扫（`.env` + 机器配置）、嵌套仓内文件**不**扫、非 git 目录返回 `None` | `cli/tests/test_scan_scope.py`（新建） | `cli/`，非受保护 |

**明确未动**：`SCAN_SUFFIXES`（两模块各 11/20 项）、`EXCLUDED_PREFIXES`、显式传参分支、`repo-lint` 内 git 集（已正确）、`reports_scope`/`path_audit`/`protected_paths`/`memory`/`comment_language`/`task_card` 等其它门禁。

**验收（实测）**：复现命中 0/2 → **2/2**；`scanned_rels` 862 = 861 索引 + 1 个本轮新建未 add 的测试文件（自证生效）；候选数 842/850 → **843/851**（仅多出该文件）；两门禁全仓 findings 仍 **0**；全量单测 **1606 OK**；`check.py` **PASS 0 error**。

验证：`python3 -m unittest cli.tests.test_dev_setup_audit cli.tests.test_reports_scope` → **32 tests OK** `[M]`；随后全量 `check.py` 复跑结果见文末「验证」。

### 建议（未执行，需逐项裁定）

| # | 动作 | 级别 | 成本 | 不做的成本 |
|---|---|---|---|---|
| **R1** | ~~把 M1 登记为 `ISSUE-*`~~ → **已由 F5–F8 直接修复代替**（用户裁定：不记账，改扫描面）；残余项见下表 R5 | — | — | — |
| **R2** | 补 2026-11-08 提交的归属说明（在两份 run log 中加「跨日提交归属」注记，或写一条补记日志），避免 M2 的归属缺口留在「未确认」态 | 记录级 | 1 条补记 | 下轮巡检继续把该批提交标为「无日志」（第三次） |
| **R3** | `reports_scope` 是否需要一个中性的「decision / closure 记录」类别：现状迫使这类文件改名为 `ASSESSMENT` 才能合规，语义有损；若要新增类别属结构调整 | **结构建议（L2/L3）** | 提案 1 份 | 下次同样情形作者仍要先踩一次红灯才知道 |
| **R4** | 18 开放提案 + 4 open action item 的批量裁定（季度回顾统一过） | 决策级 | 1 次回顾 | 提案池信息持续贬值，巡检重复报告 |
| **R5** | ~~扫描枚举单源化~~ → **已裁定（用户 2026-11-10）：降级为观察项，不动代码**。评估证据：修后两模块 `_candidates` 主体**逐字节相同**（仅成员集一行不同），`git show 65d3b44` 实测两者自创建起**从未分叉**，净减仅 ~11 行 ⇒ 收益是「防未来单边修改」的期权，无当前问题支撑（Evolution Principle）。**重新评估触发条件（任一）**：① `checks/` 出现第三份同类走查（现仅 2 份；`path-audit`/`extensions-lint`/`repo-metrics` 的 rglob 语义不同，不算）；② 有人只改一处走查（测试/评审都拓不到的真正分叉形态）；③ 走查本身出缺陷（符号链接环 / 非 UTF-8 路径 / 超长路径 / 权限错误） | 观察项（不实施） | 0（仅记录） | 期权收益暂不兑现；若触发则需一次性支付 ~20 行重构 + 回归 |
| **R6** | M1 的**治理层**残余不在本缺陷内：`core.hooksPath` 每克隆手动设置、`--no-verify` 逃逸、无服务端 CI | 治理建议 | 需提案 | 新克隆上仍无「提交前」强制点（与扫描面无关） |

---

## 五、quick-check 趋势（自动生成）

见下表；连续 10 期（2026-10-19 起）verdict=OK、findings=0。`quick-check` 的检查面不含「报告分类归属」与「本机语料基线」，故本轮 H1 两项**不可能**被它捕获——这是两个工具的分工，不是 quick-check 漏检 `[S]`。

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
| 2026-11-06 | OK | 0 |
| 2026-11-07 | OK | 0 |
| 2026-11-10 | OK | 0 |

---

## 六、提案状态（自动生成）

- proposal-audit：0 gate error / 0 gate warn / **18 开放提案** / 4 open action items
- 分布：Implemented 86 / Proposed 18 / Approved 3（P102、P106、P110 已批准未实施）
- 开放清单与 open action item 全文见生成区块（P107、P108、P111、P113、P67、P68、P73、P75、P77、P83、P84、P85、P86、P89、P92、P93、P94、P95；action item：P22:144、P26:52、P28:46、P65:298）
- 处置：**本轮不批量裁定**（见 §四 R4）；4 个 action item 与上期完全同批，无新增 `[M]`

---

## 七、P71 5.9 知识生命周期计数

| 计数 | 值 | 说明 |
|---|---|---|
| generated（生成候选） | **0** | `governance/memory/drafts/` 实测 0 文件（目录存在、为空）`[M]` |
| triaged（已分诊） | **0** | 无候选可分诊 |
| promoted（晋升正典） | **0** | — |
| redirected（改道 standards/skills/project） | **0** | — |
| discarded（丢弃） | **0** | 无丢弃即无 per-候选理由 |

- **机器标识**：`<machine-id>`（按脱敏门禁，报告不写主机名；快照文件内有机器键）。
- **Inbox 硬规则**：本轮未把任何候选当作知识引用；Inbox 为空，无引用可能 `[M]`。
- **logs recycle 扫描** `[M]`：扫描 `logs/` 中 2026-09/10/11 的 **359** 份日志，用复发标记（观察/遗留/待确认/根因/复发/已知问题/坑/风险）命中 **363** 行，聚类后 **357** 个簇，其中 **4 个 ≥2 次**：
  - 「报告写入守卫」×4（`code-review-20261016-*` 同日三次）→ **已捕获**：守卫本体是 `governance/policies/report-write-guard.md`，非未捕获观察
  - 六卡流程描述 ×2（`develop-20260929-*` 同日重复）→ 叙事重复，非观察
  - 旧 worktree 遗留机器路径 ×2、「克隆后冗余」×2（均 `explore-20261014-*`）→ **已捕获/已解决**（P58 `projects/` 重锚）
  - 结论：**无「≥2 次且未捕获」的观察需要落库**，0 新增 capture、0 新增提案。
- **运行分母快照**：水位 `20260929-170742`，本次独立按文件名时间戳重算（`develop-T-*`→develop、`develop-live-verify-*`→develop、`review-fix-*`/`review-to-fix-*`→review、`.detail.md` 排除、maintain/explore/scan 不属四类仪表化类型）：
  - **develop=32 / review=15 / bugfix=0 / change-impact=4，合计 51**
  - 对比 2026-11-06 快照（develop=32 / review=14 / bugfix=0 / change-impact=4 = 50）：**review +1**（`review-20261109-175718.md`），develop 持平
  - 快照落盘：`metrics/by-machine/<machine-id>/knowledge-runs.jsonl`（本轮追加 1 行，`files` 逐字保留 51 项）

---

## 八、健康分（15 维模型，口径同 2026-11-02）

适用 13 维（Dim7 Playbook Coverage / Dim8 Checklist Reuse = **N/A**：本仓无 `playbooks/`、无 `checklists/`）。

| 维度 | 结论 | 依据 |
|---|---|---|
| 1 结构 | 通过 | repo-lint 0 error；资产目录归属正确 `[M]` |
| 2 Skill 架构 | 通过 | frontmatter 40 valid / 0 missing；40 份 SKILL.md 无重复块（2026-11-02 的 M1 已修）`[M]` |
| 3 Workflow 架构 | 通过 | workflow-command-audit 16 份 0/0/0 `[M]` |
| 4 能力分布 | 通过 | ≥5 行逐字重复块 = 0 `[M]` |
| 5 依赖图 | 通过 | `cycles.real=[]`；3 组 doc-only 为已知文档级表述 `[M]` |
| 6 知识组织 | 通过 | 知识在 `governance/memory/`；技能内无项目专有内容 `[S]` |
| 9 模板复用 | 通过 | 28 份模板 0 孤儿 `[M]` |
| 10 命名一致 | **运行前未通过 → 修复后通过** | H1-a 报告文件归属违规，F1/F2 已修 `[M]` |
| 11 版本一致 | 通过 | RFC-0001..0004 + ADR-0001..0009 连续无缺口 `[M]` |
| 12 生命周期 | 通过 | 归档资产在 `archived/`；活跃区无 deprecated 残留 `[S]` |
| 13 复杂度 | 通过 | 体量/文件数/依赖深度与上期持平（avg +1 行）`[M]` |
| 14 增长 | 通过 | 核心 6 项指标零增长 `[M]` |
| 15 向后兼容 | 通过 | 40 技能名单与上期逐字一致，无移除/改名 `[M]` |

**运行前：12/13 = 92.3（HEALTHY，落点 borderline，唯一红灯 Dim10）→ 修复后：13/13 = 100（HEALTHY）** `[M]`

> 口径说明：100 是公式输出，不等于「无问题」——§二 的中/低/信息项（M2 归属缺口、L1 提案池、I3 两项）与 §四 R5（观察项）/R6（待提案）都不在这 15 维内。

---

## 九、完成报告

**修改文件**：`reports/README.md`（1 行路径同步）、`cli/tests/test_dev_setup_audit.py`（基线 9→10 + 注释）、`config/maintenance.yaml`（last_run/mode/next_maintenance/last_findings）、`tools/checks/base.py`（新增 `scanned_rels`）、`tools/checks/desensitize.py` / `tools/checks/secret_scan.py`（改用单源扫描集）

**新建文件**：`reports/maintenance/MAINTENANCE-2026-11-10.md`（本报告）、`cli/tests/test_scan_scope.py`（6 个扫描面回归用例）、`logs/maintain-20261110-160216.md`（per-run 诊断）、`metrics/maintain-2026-11-10.json`、`metrics/quick-check-2026-11-10.json`、`metrics/prompt-2026-11-10.json`、`metrics/maintenance-exam-20261110-160249-3694d1e2.json`（运行时态在仓外）

**重命名文件**：`reports/assessments/RUN-BINDING-CLOSURE-DECISION-2026-11-08.md` → `...-ASSESSMENT-2026-11-08.md`（内容零改动）

**验证**：见文末「验证」区块（本轮复跑）。

**偏差（L1/L2）**：L1-1 —— H1-b 的处置选了「改断言」而非「修语料」，理由与限制写在 §决策简报权衡 5；既有 9 项断言未改，未放宽判定面。L1-2 —— M1 修复中把共享 helper 放 `base.py` 而非就地两份（避免第三次分叉），比最小 diff 多碰 1 个文件。

**风险**：§决策简报风险 1/2；另：M1 修复后 `check.py` 会开始扫「仓内未跟踪未忽略」文件，若后续在仓内放临时稿且不入 ignore，会新增 ERROR（与 pre-commit 行为一致，属预期）。

**下一步建议**：R2（补 2026-11-08 归属注记）、R3（报告分类是否需要中立类目）、R4（季度统一裁定提案池）、**R5 = 观察项（已裁定，不实施，含三项重新评估触发条件）**、R6（提交层治理，需提案）。`next_maintenance` → **2026-11-17**（weekly 节奏）。

---

## 验证（本轮复跑，fresh，修复后）

```text
$ python3 tools/check.py
[INFO] scope=repo: items=33 executed=33 failed=0 skipped=0 error=0 warning=2
[INFO] scope=environment: items=4 executed=4 failed=0 skipped=0 error=0 warning=0
  [WARN] proposal: open proposals — 18 项（见 §六）
  [WARN] proposal: 4 open action item(s) in reports/
PASS: 0 error(s), 2 warning(s), 0 skipped
```

```text
$ python3 -m unittest discover -s cli/tests      # 全量
Ran 1606 tests in 38.686s
OK

$ python3 -m unittest cli.tests.test_scan_scope -v   # M1 回归
Ran 6 tests in 0.053s
OK

$ python3 -m unittest cli.tests.test_desensitize cli.tests.test_secret_scan \
                       cli.tests.test_scan_scope cli.tests.test_check_scopes   # 门禁四件套
Ran 75 tests in 2.504s
OK

$ python3 -c 'checks.base.scanned_rels(ROOT)'      # M1 自证
scanned_rels size: 862          # 861 索引 + 1 个本轮新建未 add 的文件
candidates: desensitize 843 | secret_scan 851     # 修前 842 / 850，差值即那个文件
findings now: desensitize 0 | secret_scan 0

$ python3 tools/path-audit.py
files=275 refs_checked=1117 placeholders=143 known_debt=3 scope=all
BROKEN (0): / ABSOLUTE OUTSIDE environments (0):  OK: no broken path dependencies
```

过程披露（不省略失败态）：①修复前 `check.py` 为 **FAIL 2 error**（H1-a/H1-b）；②修复后首次复跑因**本轮自己写入的 `last_findings` 文本**引入 2 个路径形 token 被 `path-audit` 判为 2 broken → 改写措辞后归零；③M1 扩扫描面后两门禁候选数 **+1**（正是本轮新建、尚未 `git add` 的测试文件）——即缺陷修复的**现场自证**，而 findings 仍为 0。三次中间态均就地修正。
