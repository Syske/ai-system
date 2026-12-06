# 系统巡检报告 — 2026-11-20（on-demand）

- 类型: 系统巡检（MAINTENANCE）
- 模式: **on-demand**
- Scope: `projects/coolcollege-skills` 技能与 `ai-workspace/extensions` 的关联/识别（附带 `extensions` 巡检 + 全量门禁）
- 日期: 2026-11-20
- 资格考: 5/5 PASS（`metrics/maintenance-exam-20261120-182826-01835273.json`，run-binding OK）

---

## 决策简报（Decision Brief）

**1. 问题** — 本次要回答：`projects/coolcollege-skills` 要"直接关联到 `ai-workspace/extensions`、让 skill command 能识别"，具体该怎么做。

**2. 收益** — 采纳后：① 同名技能不再两份并行维护；② `/skill:<name>` 与 `aic skill` 两个入口的可见性边界变清晰；③ 不再出现「配置了却识别不到」的盲区。

**3. 风险（必写）** —
- 直接软链会被 `extensions-lint` 与 `repo-lint` 判为异常布局：本仓 2026-10-19 已有先例（`extensions/yapi-openapi` 曾软链到 `coolcollege-skills` 旧布局 → 缺 `SKILL.md` 告警），最终改为自包含真实目录（`config/maintenance.yaml:411`）。
- `projects/coolcollege-skills` 是**另一团队的 git 仓**（`origin=codeup.../coolcollege-skills.git`），在其中落软链/`.pi` 配置会被提交进他们的仓库。
- 把 `extensions/` 加进 agent 自动发现路径，会让 9 个扩展技能常驻每个会话的索引（设计上刻意规避的上下文成本，见 `extensions/README.md:8-12`）。

**4. 建议** — 走「两条腿、都不动仓库」的方案：**`aic skill` 侧登记技能源（配置）+ agent 侧登记 `resources.skills`（机器本地）**；不对技能目录做软链，也不改对方仓库。

**5. 权衡（需用户价值判断）** —
| 选择 | 推荐 | 理由 |
|---|---|---|
| 单一来源取 `extensions` 还是 `coolcollege-skills` | **extensions**（推荐） | 扩展侧更完整（有测试/`issues.md`/`OPTIMIZATION_LOG`），且受本仓门禁覆盖 |
| 是否让对方仓继续留着同名 skills | 保留（不干预） | 属对方团队的发布物，本仓只做 hand-over 建议 |

**6. 待决策项（3 项）** —
- **Q1 技能识别方案 A/B/C**（见 §七）→ 推荐 **A + B**。成本：改 2 个配置文件（各 3–6 行）；不决策成本：继续靠人工记路径，`aic skill` 与 `/skill:` 都看不到项目技能。
- **Q2 `codeup-submit-mr` / `yapi-openapi` 单一来源归谁** → 推荐 **以 `extensions` 为准**，对方仓按 hand-over 处理。成本：需与对方团队同步一次；不决策成本：两份已分叉的实现在两边继续漂移（`diff -rq` 已显示 SKILL.md/脚本/参考文档全部不同）。
- **Q3 3 份 `CRS-*.md` 未提交报告如何处置**（造成 `check.py` 5 项红）→ 推荐 **补索引 + 脱敏 + 补 run-log 归属后提交**；替代方案是移出仓库。成本：约 10 分钟编辑；不决策成本：门禁长期红，后续每次巡检都要重复解释。

**7. 未验证** —
- `aic skill` 的 `local` 源是否**应当**扫描当前项目目录（现已确认"实际不扫"，见 §二-中1；是否改为扫描属 L2 设计变更，未验证其影响面）。
- 本项目会话所用 agent 是 `pi`；若团队实际用 opencode / claude，可发现技能目录不同（`.opencode/skills`、`.claude/skills`），方案 B 需换配置位置，**未实机验证**。
- 用户诉求的两种读法（"让 extensions 的技能在本项目可用" vs "让本项目技能被识别、且不重复维护"）**已按前者 + 去重两件事一并回答**，若理解有偏需用户纠正。

---

## 一、工具校验结果

| 门禁 | 结果 | 判定 |
|---|---|---|
| 资格考（P98 Stage 0） | 5/5 PASS，硬失败 none | PASS |
| quick-check | verdict **ISSUES**（1 finding，`path-audit: BROKEN (3)`） | **红** |
| repo-lint | Skills 40 / Files 40 / BLOCKERS 0 / ERRORS 0 / WARNINGS 185（baseline 199，new 0） | PASS |
| path-audit | files 278 / refs 1200 / placeholders 181 / known_debt 3 / **BROKEN 3** | **红** |
| extensions-lint | 0 errors，0 warnings | PASS |
| check.py | 1459 tests，**FAILED (failures=5)** → 9 error / 6 warn | **红** |
| proposal-audit | 107 提案索引；18 开放提案；4 open action items；0 gate error / 4 WARN | 需处置 |
| prompt-metrics | workflows 16 / commands 14 / 189,065 字符（~47,266 tok）/ prefix_stable 16/16 | PASS（趋势观测，非 token 目标） |
| context-audit | 活跃上下文 ~42,183 tok / 1,000,000 = **4.2% GREEN**；累计 52,239 tok | PASS |
| maintain-delta | verdict **CHANGED**（自 2026-11-12 起 3 提交 / 11 文件；区域 cli/config/governance/reports/rfc/templates/tools）→ 已按建议跑对应子集 | 已执行 |
| 语言门禁 | 见文末 | — |

### 指标对比（vs `metrics/maintain-2026-11-12.json`）

| 指标 | 上期 | 本期 | 变化 | 说明 |
|---|---|---|---|---|
| Skills | 40 | 40 | = | 无新增/删除 |
| Workflows | 16 | 16 | = | 契约稳定 |
| RFC | 14 | 15 | +1 | RFC-0005 v0.2.3 采纳评审修订后新增一份 |
| Governance | 69 | 71 | +2 | 新增 `standards/api/service-prefix-registry.md`、`standards/api/v3-adaptation.md`（当前未提交） |
| Templates | 28 | 28 | = | — |
| Frontmatter | 40 valid | 40 valid / 0 missing | = | — |
| 最大 Skill | — | 2,466 行 | — | 未超 >3000 行审查阈值 |

---

## 二、巡检发现（按严重度）

### 高 1｜3 份 `CRS-*.md` 未提交报告造成门禁红灯，且无 run-log 归属

- 现象：`check.py` 5 项失败全部指向这 3 个未跟踪文件：
  - `path-audit`：`reports/maintenance/CRS-P1-DESIGN-REVIEW.md:13/14` 的链接被解析为「文件:行号」→ BROKEN ×3；
  - `reports/README.md` 分类索引：3 份报告 + `MAINTENANCE-2026-11-13.md` 均未登记；
  - desensitize：`CRS-P1-DESIGN-REVIEW.md:13/14` 含本地用户名（应写 `<user>`），`MAINTENANCE-2026-11-13.md:117/119` 含本机主机名（应写 `<machine-id>`）。
- 归属：`logs/` 全量检索无 `CRS-` 记录 → **无 run-log 归属**，按 2026-09-01 规则不得直接提交。
- 影响：门禁长期红，后续每次巡检/提交都要重复解释；本机路径与主机名已进入待提交内容。
- 建议：补索引 + 脱敏（`/home/<user>/…`、`<machine-id>`）+ 补一份归属记录后提交，或移到 `workspaces/_artifacts/`（不在 `reports/` 门禁面）。**仅建议，未改动**。

### 高 2（跨仓）｜`codeup-submit-mr` / `yapi-openapi` 双实现已分叉

- 事实：`extensions/<name>` 与 `projects/coolcollege-skills/skills/<name>` 同时存在，`diff -rq` 显示 SKILL.md、脚本、参考文档**全部不同**：
  - `codeup-submit-mr`：extensions 侧多 `__pycache__`、`doc/code-review-notes.md`、`scripts/codeup_mr_test.py`，`codeup-mr.py` 已分叉（extensions 更新至 2026-11-18 18:00）；
  - `yapi-openapi`：extensions 侧多 `OPTIMIZATION_LOG.md`、`issues.md`、`references/platform-behavior.md`、`references/spec-format.md`。
- 影响：若两个目录同时进入 agent 发现范围，**同名技能先到先得 + 产生告警**（pi 文档：`Name collisions keep the first discovered skill and produce a warning`），实际加载哪份取决于扫描顺序 → 静默不一致。
- 归属口径：`coolcollege-skills` 属另一团队仓，本仓只出 hand-over 建议（沿用 2026-10-19 结论）。

### 中 1｜`aic skill` 的 `local` 源永远扫不到"当前项目"的技能目录（用户诉求的根因）

- 证据：`cli/services/skill_scan.py:369-377` 的 `local` 源以 `scan(root)` 的 `root`（即 ai-system 根）为起点、`_git_root()` 只上溯到 ai-system 自身 git 根；`skill_launcher.py:211` 传入的正是 `self.wizard.root`。
- 结论：即便 `projects/coolcollege-skills` 下有 `.claude/skills` / `.agents/skills`，`aic skill` **也不会列出**；`config/skill-groups.yaml` 注释里「local=项目内 `.opencode|.claude|.agents/skills`」在当前实现口径下只对 ai-system 自身成立。
- 建议：要么改设计（L2，扫描 cwd 所属 git 根），要么按 §七 方案 A 用 `skill_roots` 显式登记。**仅建议**。

### 中 2｜`extensions` 仓有 1 个未提交改动无 run-log 归属

- `extensions/confluence-markdown-publisher/scripts/publish_markdown_to_confluence.py`（+30 行，mtime 2026-11-18 21:08，`<pre><code>` → Confluence 代码块宏）。
- `logs/` 检索：只有 2026-09-29 的旧记录提到该文件；11-18 当天 5 份日志（`adhoc-task-20261118-153441` / `bugfix-20261118-111827` / `hotfix-20261118-171000` / `-174500` / `review-20261118-192231` / `scan-20261118-103732`）均未覆盖此改动 → **待归属**。
- 另 2 个未提交文件（`tr5/issues.md`、`tr5/scripts/build_tr5_storage.py`，mtime 2026-11-12 17:18–17:19）有 `logs/tr5-toolfix-20261112-150811.md` 同日记录，**归属成立**。

### 中 3｜状态卫生：`.aic-state.yaml` 指向不存在的项目目录

- `workspaces/.aic-state.yaml`：`projects` 共 11 项，1 项目录不存在；`last_project: 202612-api-v3-r7-standalone` → `workspaces/202612-api-v3-r7-standalone` **不存在**。
- 影响：`aic` 恢复上下文时可能落到空项目。建议改为现存项目或清除该键。

### 中 4｜`workflows/review.md` 十段 vs 九段契约（既知遗留，维持 deferred）

- `command grep -c '^## '`：15 份工作流均为 9 段，唯 `review.md` 为 10（多 `When to Use`）。
- 出处：`MAINTENANCE-2026-11-03` 低 3 已记录，判定 **defer 到季度**；本次维持该结论，不重复开项。

### 低 1｜`extensions` 巡检明细（Scope=extensions 必查项）

- 目录 11 个：9 个含 `SKILL.md`（`archive-ipd-workspace`、`codeup-submit-mr`、`confluence-markdown-publisher`、`hotfix-test-doc`、`oncall-weekly-report`、`release-config-review`、`release-env-matrix`、`tr5`、`yapi-openapi`）+ 1 个 parser 提供者（`hotfix-branch-parser`，规则允许无 SKILL.md）+ 1 个非技能域（`company-standards`）。
- `OPTIMIZATION_LOG.md` 覆盖率：9/9 技能目录齐备（parser 与非技能域豁免）。
- `extensions-lint --fix-missing-log` **未执行**：无缺失项，无需补脚手架。
- 仓同步：`git -C extensions status` 有 3 个 `M`（见中 2），**未提交**——属机器级观察，只记本报告与 per-run 日志，不进 `config/maintenance.yaml → last_findings`。

### 低 2｜`extensions/codeup-submit-mr/__pycache__`、`scripts/__pycache__` 存在于工作树

- `extension-rules.yaml → forbidden_suffixes` 已含 `.pyc/__pycache__`，`extensions-lint` 报 0 error 说明当前被 `.gitignore` 覆盖；仅提示不要 `git add -f`。

### 信息｜AI 系统健康（2.5）与知识生命周期（2.6）

- 健康模型 15 维：**适用 13 维**（`playbooks/`、`checklists/` 目录不存在 → Dim 7 / Dim 8 记 **N/A**），13 维**全部通过** → 维度分 **13/13 = 100**。
- **但门禁口径不是健康**：`check.py` 5 项失败（高 1）→ 本次整体结论取 **DEGRADED**。两套口径并列呈现，不用维度分掩盖红灯。
- 依赖图：`cycles.real = []`（3 条 `doc_only` 为文档互引，非真实依赖环）；最大链深未超阈值。
- 知识生命周期：见 §五。

---

## 三、一致性抽查结论（逐项）

| # | 抽查项 | 结论 | 证据 |
|---|---|---|---|
| 1 | `workflows/*.md` 九段在序 | **15/16 通过**，`review.md` 10 段（既知 deferred） | `grep -c '^## '` |
| 2 | 术语与 `workflows/README.md` 对齐 | 通过 | 注册表 16 项与目录一致 |
| 3 | `config/workflows/*.yaml` 注册表最小化（不复发 `inputs/outputs/next`） | **通过** | 16 份均为 `version/name/workflow/runtime`；`bugfix-modes.yaml` 为模式配置非注册表 |
| 4 | Runtime 引用存在 | 通过 | `repo-lint` 0 error |
| 5 | Preconditions / Next 链闭合 | 通过 | check.py workflow 用例 0 失败 |
| 6 | 被引用路径存在（`governance/standards/`、`loaders/`、`templates/prompts/`、`cli/commands/`） | **失败 3**（全在未提交 `CRS-P1-DESIGN-REVIEW.md`） | `path-audit.py` |
| 7 | 文档 vs 实际（AGENTS.md / AI_DEVELOPMENT_CONTRACT 图、OPERATIONS 章节） | 通过 | `extensions/`、`workspaces/_artifacts/`、`logs/`、`metrics/` 均与描述一致 |
| 8 | 状态卫生（`.aic-state.yaml` 项目/变更引用仍存在） | **失败 1** | `last_project` 目录缺失（中 3） |
| 9 | run-log 覆盖（未提交改动 vs `logs/`） | **失败 2 处** | `CRS-*.md` ×3 无归属；`publish_markdown_to_confluence.py` 无归属（中 2） |
| 10 | 提案遗留处置 | **4 WARN + 18 开放 + 4 open item** | 见 §六 |
| 11 | 软链/junction 目标可解析 | 通过（当前 `extensions/` 内无技能软链） | 历史 M3 已由用户决策改为真实目录 |

---

## 四、修复动作与建议清单

**本次未做任何修改**（仅 Inspection + 报告；`reports/`、`config/` 属受保护路径，改动须先确认）。

| 编号 | 严重度 | 动作 | 需要确认 |
|---|---|---|---|
| F1 | 高 | 3 份 `CRS-*.md` + `MAINTENANCE-2026-11-13.md`：登记进 `reports/README.md` 索引；`/home/<user>/…` → `<user>`；本机主机名 → `<machine-id>`；补归属记录后提交（或移出 `reports/`） | 是（L2：批量改 protected 路径） |
| F2 | 高（跨仓） | `codeup-submit-mr` / `yapi-openapi` 单一来源定 `extensions`，另一份以 hand-over 交对方团队 | 是（Q2） |
| F3 | 中 | `.aic-state.yaml` 的 `last_project` 改为现存项目（或清除） | 是 |
| F4 | 中 | 技能识别落地（方案 A + B，见 §七） | 是（Q1） |
| F5 | 中 | `extensions` 3 个未提交文件：2 个已归属可提交；`publish_markdown_to_confluence.py` 需补归属后再提交 | 是 |
| F6 | 中 | 是否让 `aic skill` 的 `local` 源扫描 cwd 所属 git 根（L2 设计变更，走 proposal 更稳） | 是（可延后） |
| F7 | 低 | `review.md` 十段契约 —— 维持 defer 到季度 | 否（既知） |

---

## 五、知识生命周期（P71 5.9）

### 五计数（本机 `<machine-id>`）

| 计数 | 值 | 说明 |
|---|---|---|
| generated | **0** | 本次运行未产生新候选 |
| triaged | **0** | `governance/memory/drafts/` **为空**（`ls` 实测 0 文件） |
| promoted | **0** | — |
| redirected | **0** | — |
| discarded | **0** | 无逐项 discard 原因（无候选即合法结果） |

> Inbox 全程只做 triage 读，未把任何候选当知识引用（P71 4.10）。

### 运行分母快照（已追加）

- 路径：`metrics/by-machine/<machine-id>/knowledge-runs.jsonl`（第 3 条）
- watermark `20260929-170742`；文件计数（含 `files` 逐字保留，可审计）：**develop=63 / review=26 / bugfix=3 / change-impact=5（合计 97）**
- 对比 2026-11-13 快照（36/17/0/5）：develop +27、review +9、bugfix +3、change-impact 0
- 分母来源：`logs/` 518 份记录中，文件名时间戳晚于 watermark 且非 `.detail.md` 的 383 份，按族规则归类（`develop-T-*`/`develop-live-verify-*` → develop；`review-fix-*`/`review-to-fix-*` → review；`maintain/explore/scan/spec/prepare/verify/proposal/code-review/adhoc` 非仪表化）

### logs 回收（窗口 20261110–20261120，106 份）

- 反复出现（≥2×）的簇集中在 `check_tr5` / `validate_tr5` 模板标记行与 Confluence 404 取数，**均已在 `extensions/tr5/issues.md` / `extensions/*/OPTIMIZATION_LOG.md` 捕获** → 本次 0 新增捕获、0 新提案。
- 未发现「技能识别/技能关联」类反复观察 → 本问题属**首次出现**，按 Issue Capture 走本报告 + Q1 决策，不另开提案。

---

## 六、提案与遗留

- proposal-audit：107 提案索引 / 18 开放 / 4 open action items / **0 gate error、4 WARN**（4 WARN 全部为高 1 的新报告未登记索引）。
- 18 个开放提案（`P67/P68/P73/P75/P77/P83/P84/P85/P86/P89/P92/P93/P94/P95/P107/P108/P111/P113`）：本次**不逐条处置**（非本 Scope），状态维持 Proposed。
- 4 个 open action items 维持原处置：`P22:144`（季度候选 C）、`P26:52`（按需）、`P28:46`（触发条件未到）、`P65:298`（按需）。
- 未关闭 ISSUE 12 条（open 11 / fixing 1）：与本次 Scope 无交集，不重复展开。

---

## 七、专项答复：`projects/coolcollege-skills` 如何关联 `extensions` 并让 skill command 识别

### 先厘清机制（已核实）

| 事实 | 证据 |
|---|---|
| `extensions/` **刻意不被 agent 自动扫描**（目录名避开 `skills`/`.claude/skills`/`.agents/skills`） | `extensions/README.md:8-12`、`cli/services/skill_scan.py:5-10` |
| 官方在用路径是 `aic skill`（= `aic skill-launch`）：扫描 → 分组 → 生成**瘦提示**（只给 `- <name> (<abs path>)`）→ 启动 agent，由 agent 自己读 `SKILL.md` | `cli/commands/aic-skill.md`、`templates/prompts/skill-launch.md:7-11` |
| `aic skill` 的技能源**配置驱动**，加目录不用改代码 | `config/skill-groups.yaml:11-13` + `skill_scan.py:228-269`（注释明确「需要新增技能目录时在此登记即可」） |
| agent 侧（pi）支持把任意目录登记为技能源，**绝对路径可用** | `docs/settings.md:151-162`（`skills: string[]`；"Absolute paths and `~` are supported"）；用户级配置在 `<agent-dir>/settings.json` = `~/.pi/agent/settings.json` |
| pi 的项目级技能目录是 `.pi/skills/`；Agent Skills 通用路径是 `.agents/skills/`（项目）/`~/.agents/skills/`（全局） | `docs/configuration.md:35`、`docs/skills.md:60` |
| 同名技能冲突：**保留先发现的，并产生告警** | `docs/skills.md`（Name collisions…） |

> 结论：**"让 skill command 识别"和"关联目录"是两件事**，不需要软链——两边各有一条配置入口。

### 方案（按侵入度排序，推荐 A + B）

**A. `aic skill` 侧登记（改 1 个 ai-system 配置文件，L2）**

`ai-system/config/skill-groups.yaml`：

```yaml
skill_roots:
  core: "{ai_system_root}/skills"
  extensions: "{workspace_root}/extensions"
  coolcollege: "{workspace_root}/projects/coolcollege-skills/skills"   # 新增

groups:
  - title: skill_group_coolcollege        # 需在 config/i18n/zh.yaml 加一条
    type: source
    value: coolcollege
```

- 效果：`aic skill` 菜单多出「酷学院技能」分组，14 个项目技能可选；不改代码、不拷贝文件。
- 代价：`aic skill` 是全量扫描，项目技能会进菜单（但**不进** agent 常驻上下文）。

**B. agent 侧登记（改 1 个机器本地文件，不入库）**

`~/.pi/agent/settings.json`（键为**平铺**，`packages` 同级）：

```json
{
  "skills": [
    "/home/<user>/ws/ai-workspace/extensions",
    "/home/<user>/ws/ai-workspace/projects/coolcollege-skills/skills"
  ]
}
```

- 效果：任意会话里 `/skill:<name>` 直接可用（本会话已验证当前可见技能仅来自 `~/.agents/skills`，故未登记则不识别）。
- 代价：**每个会话**都会把这 9+14 个技能的名字/描述注入系统提示（上下文成本）；且 `codeup-submit-mr`/`yapi-openapi` 同名 → 先到先得 + 告警。
- 缓解：用 `!pattern` / `-path` 精确排除，或**只登记 `extensions`**，项目技能走 A。

**C. 目录软链 / junction（不推荐）**

```bash
# 目标形态：projects/coolcollege-skills/.agents/skills/<name> -> ../../../extensions/<name>
ln -s "$PWD/extensions/tr5" projects/coolcollege-skills/.agents/skills/tr5   # WSL
mklink /J "…\coolcollege-skills\.agents\skills\tr5" "…\extensions\tr5"      # Windows
```

不推荐的三条理由（均有本仓证据）：
1. 软链会把「技能实体」绑到另一个仓的生命周期上——2026-10-19 的 `yapi-openapi` 就因软链指向对方仓旧布局而缺 `SKILL.md`，最终改为自包含真实目录（`config/maintenance.yaml:411`）；
2. `projects/coolcollege-skills` 是**对方团队的 git 仓**，软链会被提交进他们的仓库；
3. `repo-ensure.py:113-116` 明确拒绝仓内软链（P58 迁移后不应存在软链）。

### 若你的本意是「不要两份、只要一份」

那是 Q2 的问题，与 A/B/C 正交：把 `codeup-submit-mr` / `yapi-openapi` 的**单一来源定在 `extensions`**，对方仓按 hand-over 处理；否则两处会继续分叉（现已全文件不同），任何"关联"都只是让冲突更隐蔽。

---

## 八、quick-check 趋势（近 24 次快照）

2026-09-24 … 2026-11-13 全部 **OK（0 findings）**；**2026-11-20 ISSUES（1 finding）** —— 单点回归，根因即高 1 的 3 份未提交报告（`CRS-*.md` 引入前，11-13 仍为 OK）。

---

## 九、变更状态与语言门禁

- 本次修改：**0**（`reports/` 下仅本报告由骨架生成后填充；`config/maintenance.yaml` 的 `last_run/next_maintenance/last_findings` 待用户确认后更新，见结语）。
- 语言门禁（P45）：`python3 tools/language-gate.py reports/maintenance/MAINTENANCE-2026-11-20.md` → 结果见运行日志。

---

## 十、后续：用户裁定 A 并实施（同一 run）

**裁定**：Q1 采纳方案 **A**（`aic skill` 侧登记技能源）。同时用户提出「删除 `projects/coolcollege-skills/skills`、把技能直接放到 `ai-workspace` 下面」的建议 —— 该建议**未执行**，评估见第十一节。

### 已实施（3 处配置，无代码改动）

| 文件 | 改动 |
|---|---|
| `config/skill-groups.yaml` | `skill_roots` 新增 `coolcollege: "{workspace_root}/projects/coolcollege-skills/skills"`；`groups` 新增 `skill_group_coolcollege`（`type: source`，置于 `公司技能` 之后、`核心按需技能` 之前） |
| `config/i18n/zh.yaml` | `sections.skill_group_coolcollege: "酷学院技能"` |
| （未做）`~/.pi/agent/settings.json` | 方案 B 未执行（用户只裁定了 A）；`/skill:<name>` 仍不可用，若需要另行裁定 |

**验证（实测）**：`skill_scan.scan(ai-system root)` 结果 **64 个技能** = core 40 / extensions 9 / **coolcollege 14** / global 1；`_group_skills` 渲染菜单新增「酷学院技能」分组，可选 **12** 项（`codeup-submit-mr`、`yapi-openapi` 因先出现在「常用组合」/「公司技能」被去重）。`check.py` 仍 **9 error / 6 warning**（均为既存 `CRS-*.md` 问题，未新增）；`repo-lint` 0-0-**185**（new 0）不变。

### 新发现（中）｜`_group_skills` 在 `type: list` 组内不按技能名去重

- 现象：`常用组合` 分组出现 3 行 —— `codeup-submit-mr [ext]`、`hotfix-test-doc [ext]`、**`codeup-submit-mr [coolcollege]`**（同名同技能两个来源各占一行）。
- 根因：`cli/services/skill_launcher.py:_group_skills` 的 `assigned` 去重集合在**组内**不生效（成员先全部收集、`assigned.add()` 在组后统一执行），`type: source` 组因跨组顺序而侥幸正确。
- 影响：仅菜单可读性（选中任一行都会正常加载），无功能错误。
- 处置：**仅记录，未修**（maintain 模式下代码改动为建议项）。修复方式为在 `members` 收集处按 `s["name"]` 去重，约 3 行。

### 偏差

- **L1**：本次在原报告 §四「F4 技能识别落地」中标注「需确认」，现用户确认 A 后实施；实施范围严格限于配置项，未触碰 `cli/` 代码。

---

## 十一、评估：删除 `projects/coolcollege-skills/skills` 并移入 `ai-workspace`（未采纳）

> **裁定（2026-11-20，用户）**：**维持现状，不搬迁、不挂载、不删除**（"那就不折腾了"）。
> 结论：`extensions/` 与 `projects/coolcollege-skills/skills` 各自保留；`aic skill` 通过本轮已落地的方案 A 同时覆盖两者；
> 不做「挂载 coolcollege-skills 到 extensions + 退役 extensions 仓 + 移动我方技能」的改造（影响分析见下节，其中 3 项阻断 / 2 项保护丢失）。
> 本裁定为 D-DECIDE（方向选择，不宣称效果），记入 `config/maintenance.yaml` 与 per-run 日志，后续巡检不再重开。

### 结论

**不做「删除」**；「搬到 ai-workspace」只在 MCP-free 的部分成立。归属已澄清为自有团队仓，因此下面**只保留技术性依据**（原第 1 条已更正为机制事实）。

| # | 约束 | 证据 |
|---|---|---|
| 1 | **已更正（2026-11-20 用户澄清：该仓为其团队仓，且含用户本人提交）** —— 归属**不是**阻塞项。仍然成立的是机制层事实：它是被 `repositories/coolcollege-skills.yaml` 纳管的受管仓（`default_branch: master`），本地删除会被下次拉取还原；要"删掉"须在其 `master` 上提交并删掉 **79 个已跟踪文件**（`deprecated/` 另有 59 个） | `repositories/coolcollege-skills.yaml`、`git ls-files skills \| wc -l` = 79 |
| 2 | `skills/<skill-name>/` 是对方仓的**对外安装契约**（`npx skills add … --all` 一次装全部、README 明确该布局与"name 严格大写 SKILL.md"等规则）→ 删除即打断其发布物 | `projects/coolcollege-skills/README.md:12-30,78,105-110` |
| 3 | 新建 `ai-workspace/skills/` **不是本工作区的架构层**（分层：`ai-system/`、`extensions/`、`projects/`…），且裸 `skills/` 正是 agent 的**自动发现路径**——`extensions/` 当初就是靠改名来规避它（"目录名 `extensions` 避开 opencode/pi 的自动发现路径（`skills`/`.claude/skills`/`.agents/skills`），技能不会污染 agent 上下文"） | `extensions/README.md:8-12` + `AGENTS.md` 分层结构（无顶层 `skills/`） |
| 4 | 移入会**增加**重复而非减少：14 个中 2 个（`codeup-submit-mr`、`yapi-openapi`）已在 `extensions/`，2 个与既有扩展同能力（`beisen-tr5-onepage-creater` ↔ `extensions/tr5`、`beisen-hotfix-onepage-creater` ↔ `extensions/hotfix-test-doc`）→ 直接平移=第三种实现并存 | `diff -rq`、2026-10-19 报告「H1 能力重叠」 |

### 若目标是"这些技能要归我们维护"，可执行路径（沿用本仓既有先例）

- 先例：2026-10-19 **全量吸收** `beisen-hotfix-onepage-creater` 到 `extensions`（方案 A→B1–B6 实施）；`yapi-openapi` 由软链改为自包含真实目录。
- 代价与阻塞（已核实）：**9/14 个 SKILL.md 声明了 MCP 依赖**（`beisen-*` 6 个、`codeup-create-merge-request`、`tara-error-auto-analysis`、`uml-class-diagram-generator`）→ 吸收前须先按 `confluence-markdown-publisher`/`codeup-submit-mr` 的口径登记 MCP；4 个与既有扩展重叠 → 须先定合并而非并存。
- 因此该动作是**结构性变更**（新建/合并 12 个扩展 + MCP 登记），按 OPERATIONS 11 只能先出提案（proposal），不宜在巡检 run 内直接搬动。

### 立即可用的替代（零搬运）

方案 A 已生效：`aic skill` 里「酷学院技能」分组直接可用；技能实体仍留在对方仓（跟随其 `4566d13` 更新自动受益）。若后续确需离线/自主维护，再按上表流程吸收。

---

## 十二、Q3 处置：4 份遗留报告归位 + 脱敏 + 登记（**未提交**）

用户裁定「处理仍开着的第 1 项」后执行；按用户后续指示**不做提交、不做 push**，改动留在工作树待逐步推进。

### 做了什么

| 动作 | 明细 |
|---|---|
| 归位（分类词表决定目录） | `CRS-P1-DESIGN-REVIEW.md` → `reports/assessments/`；`CRS-P1A-DESIGN-FREEZE.md` → `reports/assessments/CRS-P1A-DESIGN-FREEZE-ASSESSMENT.md`（补 `ASSESSMENT` 词以满足分类）；`CRS-RFC-0005-TARGETED-REVISION-PROPOSAL.md` → `reports/proposals/` |
| 脱敏 | CRS-P1 的 3 个绝对链接 `/home/<user>/…:行号` → **仓库相对路径 + 去行号**（同时消除 path-audit BROKEN 与 D3 用户名命中）；`MAINTENANCE-2026-11-13.md:117/119` 主机名 → `<machine-id>` |
| 相对链修正 | 移动导致 7 条兄弟相对链断裂（`(MAINTENANCE-2026-11-13.md)` / `(CRS-P1A-DESIGN-FREEZE.md)` 等）→ 改为 `../maintenance/…`、`../assessments/…`（含改名后的新文件名） |
| 索引登记 | `reports/README.md` 新增 4 行：提案表 1（CRS-RFC-0005）、维护表 1（2026-11-13）、评估表 2（CRS P1 / P1-A） |

### 验证（实测）

| 门禁 | 处置前 | 处置后 |
|---|---|---|
| `check.py` | **FAIL: 9 error**(failures=5) / 6 warn | **PASS: 0 error / 2 warning** |
| `path-audit` | BROKEN **3** | BROKEN **0**（1,203 refs） |
| `proposal-audit` | 4 WARN（未登记索引） | **0 WARN** / 0 gate error |
| `quick-check` | ISSUES（1 finding） | **OK（0 findings）** |
| 内容完整性 | — | 行数不变（320 / 239 / 443 / 138），仅链接与身份字段变更 |

### 归属说明（不伪造）

这 4 份文件在 `logs/` 中**无任何对应记录**，内容来源不可追溯。本次只做归位、脱敏与登记，未改写任何结论；归属缺失已在本节与 per-run 日志中记明。`MAINTENANCE-2026-11-13.md` 末行「language-gate：待执行」保持原样（该会话未收口）。

### 未提交改动清单（供评审）

`M`：`config/skill-groups.yaml`、`config/i18n/zh.yaml`、`config/maintenance.yaml`、`reports/README.md`（另 `cli/tests/test_dev_setup_audit.py`、`loaders/standards-loader.md` 为**本 run 之前**的既存未提交改动，未触碰）
`??`：`reports/assessments/CRS-P1-DESIGN-REVIEW.md`、`reports/assessments/CRS-P1A-DESIGN-FREEZE-ASSESSMENT.md`、`reports/proposals/CRS-RFC-0005-TARGETED-REVISION-PROPOSAL.md`、`reports/maintenance/MAINTENANCE-2026-11-12.md`、`reports/maintenance/MAINTENANCE-2026-11-13.md`、`reports/maintenance/MAINTENANCE-2026-11-20.md`

---

## 十三、收尾（2026-11-23）

本 run 跨日：**开工 2026-11-20 18:28**（资格考时间戳），**收尾 2026-11-23**（会话中断后继续）。报告与状态按开工日记账，此处记录收尾实测。

### 最终门禁（收尾实测）

| 门禁 | 结果 |
|---|---|
| `check.py` | **PASS: 0 error / 3 warning** |
| `quick-check` | **OK（0 findings）** → `metrics/quick-check-2026-11-23.json` |
| `repo-lint` | BLOCKERS 0 / ERRORS 0 / WARNINGS **185**（baseline 199，new 0） |
| `path-audit` | **OK: no broken path dependencies** |
| `proposal-audit` | **1 WARN** / 0 gate error |
| `extensions-lint` | 0 errors / 0 warnings |
| `language-gate`（本报告） | **PASS** cjk_ratio 0.68 |

### 3 条 WARN 的来源（均非本轮引入）

1. `skill-sources/skill-source-2026-11-23-i-have-adhd`：**2026-11-23 另一会话**新建的 skill-source 报告，未登记 `reports/README.md` 索引 —— 属他人 run 的产物，本 run 不代登记（记录待其归属会话收口）。
2. `open proposals`（18 个 Proposed）：既存状态，本轮未处置（非本 Scope）。
3. `4 open action items`：同上，维持 P22/P26/P28/P65 原处置。

### 完成情况

| 项 | 状态 |
|---|---|
| Q1 技能识别方案 A | **已落地**（`skill_roots.coolcollege` + 分组 + i18n；扫描 64 = core 40 / ext 9 / coolcollege 14 / global 1） |
| 搬迁/挂载/删除团队仓技能 | **不做**（D-DECIDE，已记录，后续巡检不重开） |
| Q3 遗留报告归位/脱敏/登记 | **已完成**（`check.py` 9 error → 0） |
| Q2 双实现单一来源 | **未决**（留待后续） |
| `_group_skills` 组内不去重缺陷 | **已记录未修**（建议项，约 3 行） |
| 方案 B（`~/.pi/agent/settings.json`） | **未做** |
| 提交 | **未提交、未 push**（用户指示） |

---

## 十四、提案遗留逐项处置建议（步骤 3 补齐）

步骤 3 要求「报告每个开放提案的处置（approve / implement / reject / defer）」。§六 只给了计数，此处补齐。**均为建议，批准权在用户**（OPERATIONS 11）。

| 提案 | 主题 | 建议处置 | 依据 / 成本 |
|---|---|---|---|
| **P86** | 归档 `knowledge` 工作流；`bootstrap` 拆分 | **reject（关闭为已被替代）** | `P87` 状态 **Implemented** 且标题即「替代 P86 的归档议题」→ 继续开项会导致同域双方案。成本≈0（改状态 + 索引） |
| **P84** | 归档 `aic propose` + `verify` 契约维度降级 | **与 P86 合并裁定** | 同属「归档减法」族；单独实施会与 P86/P87 结论冲突 |
| P83 | release 退出条件补报告覆盖门禁 | **approve（小）** | 可测（每卡 review/verify 齐备性），纯加法门禁；成本小、风险低 |
| P92 | code-review 目标分支默认取需求分支 | **approve（小）** | 收口 P66 的 `dev_branch` 推断遗留；改动局部、可回归 |
| P95 | Triage 路由治理车道补齐 | **approve** | 与已落地的 P71 五计数机制直接衔接，缺口是「车道」而非新机制 |
| P107 | retro 会话复盘 → 环境资产回路吸收 | **approve（增补式）** | 已有真实产物证据：`reports/skill-sources/` 存在多份，2026-11-23 又新增一份 |
| P108 | writing-for-agents 写作杠杆吸收 | **approve（增补式）** | 增补 skill-author，不改既有行为；低风险 |
| P111 | 菜单长列表视口跟随 | **approve（小）** | 技能已达 **64** 个（远超上限 20），本轮 A 落地后更长；可达性痛点有实测基础 |
| P113 | Skill 内容质量三维度规范吸收 | **approve（规范增补）** | 落到 standards 层，与「Skill 体量治理」P75 互补而非重叠 |
| P77 | Hindsight 评估（等 P71 观察期数据） | **转入评估（可收口）** | 它自己声明「等 P71 观察期数据」；本 run 已落 5 条分母快照（最新 97），数据条件已具备 → 下轮按现值评估而非继续挂起 |
| P75 | runtime 模板体量治理 | **defer（先度量后定阈值）** | 体量痛点真实（16 workflow 合计 189,065 字符 ≈47k tok），但提案未定阈值；先跑 1–2 轮 prompt-metrics 趋势再定 |
| P67 | 结构性坏味道检测 | **defer（季度）** | 无当前触发问题（本 run 全量巡检未产出坏味道输入）；新能力成本大 |
| P68 / P93 | 工作队列式交接 / Handoff 治理契约 | **defer（二选一后再定）** | 两案同域互补，同时实施即双实现——正是本 run 否决过的模式 |
| P73 | code-review 历史重入 | **defer（有需求再做）** | UX 增强，无当前项目诉求 |
| P85 | 规格校验工具抽象层 | **defer** | provider 抽象尚无第二种实现（Value-Burden：建而未用的风险） |
| P89 | Registry Governance V1 | **defer（季度）** | 需逐项裁定 Q1–Q8，属结构性变更 |
| P94 | 知识分类与标识符作用域 | **defer** | 与 P71/P95 交叉，须先定注册表口径 |

**收敛为 3 个方向级决策**（符合 V1「≤3 个方向级待决」）：

1. **减法族（P86 / P84）**：是否关闭 P86 为「已被 P87 替代」、并把 P84 并进同一次裁定。
2. **小改动可批准族（P83 / P92 / P95 / P107 / P108 / P111 / P113）**：7 个均为加法或局部改动，可一次打包批准。
3. **择一/延后族（P68 vs P93、P75 / P67 / P73 / P85 / P89 / P94，P77 转评估）**：维持 Proposed，队列化到季度。

### 附：本轮记录的两条小型工具观察（不修）

- `tools/maintain-delta.py:81` 把基线状态 `mode` **硬编码为 `"weekly"`**，本轮实际为 on-demand → 状态文件记载与实际模式不符（仅影响可读性，无消费方）。
- `skill_launcher._group_skills` 的 `assigned` 去重不覆盖 `type: list` 组（见 §十），技能源增至 5 个后更易触发。

### 附：本 run 的精确足迹（2026-11-23 复核）

工作树在同一时段被**其他会话**同时改动（HEAD 未动，仍 `726a7b7`），因此"未提交清单"不能直接当作本 run 的产物。逐项拆分：

| 归属 | 文件 |
|---|---|
| **本 run** | `M config/skill-groups.yaml`（技能源 + 分组）、`M config/i18n/zh.yaml`（分组标题）、`M config/maintenance.yaml`（状态/last_findings）、`M reports/README.md`（4 行索引）；`?? reports/maintenance/MAINTENANCE-2026-11-20.md`、`?? reports/assessments/CRS-P1-DESIGN-REVIEW.md`、`?? reports/assessments/CRS-P1A-DESIGN-FREEZE-ASSESSMENT.md`、`?? reports/proposals/CRS-RFC-0005-TARGETED-REVISION-PROPOSAL.md`；`reports/maintenance/MAINTENANCE-2026-11-13.md`（仅 2 行脱敏，文件本身此前已未跟踪） |
| **非本 run（开工前即存在）** | `M cli/tests/test_dev_setup_audit.py`、`?? reports/maintenance/MAINTENANCE-2026-11-12.md` |
| **非本 run（并行会话，11-23 期间出现）** | `M governance/standards/common/output-discipline.md`、`M reports/PROPOSALS.md`、`?? reports/proposals/P114-OUTPUT-SHAPING-ABSORPTION.md`、`?? reports/skill-sources/skill-source-2026-11-23-i-have-adhd/` |
| **11-20 存在、11-23 已消失（非本 run 所为）** | `M loaders/standards-loader.md`、`?? governance/standards/api/service-prefix-registry.md`、`?? governance/standards/api/v3-adaptation.md` |

> 提交时请只 pick 上表第一行；其余属其他会话，本 run 不代提交、不代回退。
