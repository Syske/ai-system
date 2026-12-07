# Change Proposal: P116 — Skill 产出契约（Artifact Contract）

| Field | Value |
|---|---|
| Status | **Implemented**（2026-12-07）— M1–M5 声明面 40/40 完成；运行时校验（M6/P0）落地：`tools/artifacts.py verify` + `skill-artifact` capability。不改判据链、不扩工作流 |
| Type | Structural（新增技能 frontmatter 字段 + 一条产物校验 + 目录来源收口；不改技能执行语义、不改 P79 判据） |
| Author | AI Maintainer |
| Created | 2026-12-06 |
| Reference | 用户 2026-12-06 裁定「四类都保留，§4 五个边界按建议裁定」；分类草案 `AIC-skill产出型分类草案-2026-12-06.md`（仓外）；P115（可信调用链收口，Implemented）；`governance/outputs-convention.md` §4/§7；`cli/services/artifacts.py`（2026-12-06 落地） |
| Process | OPERATIONS §12 Change Management |

---

## 1. Problem

产物落盘是**文档约定**，不是可执行事实。证据：

| 事实 | 位置 |
|---|---|
| 16 个工作流只有 `develop` / `bugfix` 有 `pass_criterion` | `workflows/*.md` 实测 |
| 41 个技能里只有 2 个解析 `outputs_root` / `resolve_environment` | `skills/**` 实测（`skill-author`、`idea-build`） |
| 约定明写"不是 check.py 门禁，靠 AI 读文档执行" | `governance/outputs-convention.md` §4 |
| `aic skill` 只写 `skill-launch-report.md`，技能交付物不落盘且不报错 | `cli/services/skill_launcher.py` |
| 实际观测：技能产物只在用户明确要求后由 AI 现场生成 | 2026-12-06 用户反馈 |

后果：**"没产出"与"正常结束"在机器上不可区分**。这类失败不会报警，只会表现为"忘了要"。

`cli/services/artifacts.py`（2026-12-06）解决了"路径从哪来"，但没有解决"没写要不要失败"——因为还缺一个前提：**哪些技能本来就该产出**。

## 2. 决策

### 2.1 保留四分类

| 类别 | 判据（按出口条件，不按过程） | 数量 |
|---|---|---|
| **P1 文档型产出** | 完成后需要跨会话可读的文件（报告/文档/数据集） | 16 |
| **P2 代码型产出** | 完成后需要代码或仓库状态变更（含生成代码文件） | 7 |
| **P3 执行型** | 完成后需要外部系统状态变化（构建/索引/浏览器/集群查询） | 5 |
| **C 咨询型** | 以上皆非；交付物是会话内结论 | 13 |

`base` 类（如 `architecture-base`）不算独立执行体，归 C。

### 2.2 分类结果（41 个技能）

- **P1（16）**：`agent-debug-diagnosis` · `contract-maintainer` · `deepseek-share-to-md` · `handoff` · `memory-capture` · `openspec-archive-change` · `propose-openspec` · `repository-governor` · `repository-maintainer` · `review` · `review-changes` · `skill-author` · `skill-benchmark-generator` · `spec-updater` · `task-splitter` · `wayfinder`
- **P2（7）**：`autowork` · `bugfix` · `comment-cleaner` · `implement` · `mock-test` · `mr-feedback` · `open-cli`
- **P3（5）**：`agent-browser` · `idea-build` · `index-project` · `java-maven` · `k8s-logs`
- **C（13）**：`architecture-base` · `context-architect` · `design-review` · `platform-governor` · `provider-architect` · `runtime-architect` · `workflow-architect` · `debug-issue` · `explore` · `explore-codebase` · `grilling` · `openspec-explore` · `evidence-driven-collaboration`

逐项依据见分类草案（每项一条判据）。

### 2.3 边界案例裁定（Owner 2026-12-06 接受建议）

| 技能 | 裁定 | 理由 |
|---|---|---|
| `design-review` | **C** | SKILL.md 无落盘要求；评审结论留在会话，需要归档时由调用方走 `review` |
| `debug-issue` | **C** | 诊断结论默认不落盘；需要留证时走 `_artifacts/debug-issue/` |
| `explore-codebase` | **C** | 探索结论成文属用户显式要求，不是技能出口条件 |
| `autowork` | **P2** | 执行型但产物是代码变更 → 校验用"是否有 git 变更"，不用"目录非空" |
| `memory-capture` | **P1 + `target: knowledge`** | 产物是 Coding Memory，不落 `_artifacts` |

## 3. 机制

### 3.1 frontmatter 声明

```yaml
---
name: deepseek-share-to-md
produces: report           # report | code | none
artifact_target: artifacts # artifacts | reports | project | repo | knowledge
---
```

**缺省 `produces: none`**，即必须显式声明才接受校验——存量技能不会因缺字段集体变红。这一条是本次设计的承重点：它让"未声明"与"声明为无产物"显式区分，避免把迁移没做完当成缺陷。

**`artifact_target` 取值（M1 实测修订）**：原设计只有 `artifacts|reports|knowledge` 三值，
实施 M1 时发现覆盖不足，扩为五值：

| 取值 | 落点 | 实例 |
|---|---|---|
| `artifacts` | `workspaces/_artifacts/<domain>/` | `deepseek-share-to-md`、`review` |
| `reports` | `ai-system/reports/`（运维记录） | 巡检类技能（M2） |
| `project` | `workspaces/<project_id>/openspec/…` 或 `contexts/…` | `task-splitter`、`handoff` |
| `repo` | ai-system 仓内路径 | `wayfinder`（`.wayfinder/`） |
| `knowledge` | Coding Memory | `memory-capture` |

把 `handoff` 归到 `project` 是一次实测纠正：其 SKILL.md 明写 "workspace state — NOT a report
(`workspaces/_artifacts/`)"，原分类按关键词误判为 `artifacts`。

### 3.2 三类校验

| produces | 校验 | 失败语义 |
|---|---|---|
| `report` | 本次 session 目录（`artifacts.py new` 返回值）非空 | `no-artifact-produced` |
| `code` | 工作树存在与本次任务相关的变更 | `no-change-produced` |
| `none` | 不校验 | — |

### 3.3 目录来源收口

`report` 类技能的 SKILL.md 出口条件必须写明：目录来自
`python3 tools/artifacts.py new <skill-name> <descriptor>`。

配**反向断言**（同 P115 旁路反例思路）：`skills/**/SKILL.md` 不得出现自拼的 `_artifacts/...` 字面路径。

### 3.4 不进入判据链

本提案只做"技能侧产出校验"，**不改** `contract-eval` 的 `_CRITERIA` 与 `workflows/*.md` 的 `pass_criterion`。把 `artifact-exists` 扩到其他工作流是独立扩面，须另立提案（P115 §4 边界）。

## 4. 迁移顺序

| 阶段 | 内容 | 风险 |
|---|---|---|
| M1 | 5 个已确认产物技能加 `produces: report` + 接线 `artifacts.py`（`deepseek-share-to-md` 已完成） | 低：改文档 + 一条命令 |
| M2 | P2 的 7 个加 `produces: code`（校验看 git 变更） | 低：不动提示词 |
| M3 | C 类 13 个显式写 `produces: none` | 极低：不改行为 |
| M4 | 校验接入 `check.py` / 完成判定 | 中：需要全量基线稳定后做 |

M4 之前必须满足：41 个技能的 `produces` 全部显式声明（无缺省项）。

## 5. Risks

| 风险 | 影响 | 缓解 |
|---|---|---|
| 校验制造假失败 | 咨询型技能被要求产物 | `produces: none` 显式声明 + 缺省不校验 |
| 分类错判 | 该产出的技能被判 C | 分类可改；改分类只改 frontmatter，不改代码 |
| 一次改 41 个技能 | 无法归因 | 分 M1–M4，每阶段独立验证 |
| 目录空 ≠ 没干活 | 技能写到了别处（如 `reports/`） | `artifact_target` 区分三种目标根 |
| 与 P115 混淆 | 两条链各说各话 | 本提案不改判据链；P115 管调用，本提案管产出 |

## 6. Validation Plan

| 编号 | 验证项 | 标准 |
|---|---|---|
| V1 | 分类完整性 | 41 个技能全部有类别，无"未分类" |
| V2 | 缺省不校验 | 未声明 `produces` 的技能不产生任何产物失败 |
| V3 | P1 正例 | 一个 P1 技能按 `artifacts.py new` 落盘 → 校验通过 |
| V4 | P1 反例 | 同一技能不落盘 → `no-artifact-produced` 显式失败 |
| V5 | P2 反例 | `produces: code` 且工作树无变更 → `no-change-produced` |
| V6 | 旁路 | `skills/**/SKILL.md` 出现自拼 `_artifacts/` 路径 → 检查失败 |
| V7 | 门禁 | `check.py` PASS；proposal-audit 状态一致 |

## 7. 明确不在范围

- 改 `contract-eval` / `workflows/*.md` 判据（扩面另立提案）；
- 改任何技能的执行语义或提示词结构；
- 新增治理长文（落地形态是 frontmatter + 一条检查）；
- 一次性改完 41 个技能；
- 事件落盘、run 记录（P102 面）。

---

## Review Log

| Reviewer | Decision | Date |
|---|---|---|
| User (AI Maintainer operator) | **Approved** — 四类保留；§2.3 五个边界按建议裁定；授权从 M1 开始实施 | 2026-12-06 |

---

## Implementation Record

### M1 — 5 个已确认产物技能（2026-12-06，部分实施）

- **授权**：Owner 2026-12-06「可以，从 M1 开始给 5 个确认产物技能加 produces」。
- **起点 HEAD**：`ac52a53`。
- **方法**：逐个读 SKILL.md 的出口条件后再加字段，**不批量改**——批量正是误判来源。

**已声明（5）**：

| 技能 | produces | artifact_target | 依据 |
|---|---|---|---|
| `deepseek-share-to-md` | `report` | `artifacts` | 场景 2 写 md + `attachments/`（2026-12-06 已接线 `artifacts.py`） |
| `handoff` | `report` | `project` | 产物是 `workspaces/<project>/contexts/session-state.md`；SKILL.md 明确"NOT a report(_artifacts)" |
| `review` | `report` | `artifacts` | Output 段四份报告（review / design / code / quality），原文未定路径 → 本次收敛到 `artifacts.py new review <描述>` |
| `task-splitter` | `report` | `project` | 产物是 `openspec/changes/<change>/tasks/cards/T-*.md` + `global-plan.md` |
| `wayfinder` | `report` | `repo` | 产物是 `.wayfinder/<effort>/map.md` + `tickets/*.md` |

**M1 实测修订**：`artifact_target` 由三值扩为五值（见 §3.1）；`handoff` 的分类由 `artifacts` 纠正为 `project`。

**验证**：

- `python3 tools/artifacts.py new review demo` → 目录可建（服务层已于 2026-12-06 验证 9/9）；
- `python3 tools/check.py`：PASS；
- 未改任何技能的执行逻辑，只加 frontmatter 字段与产物段说明。

**未做**：M2（P2 七个 `produces: code`）、M3（C 类显式 `none`）、M4（校验接入 check.py）。

### M2 — 7 个代码型技能（2026-12-06）

- **授权**：Owner 2026-12-06「继续，M2 按主值 code 加 produces」。
- **起点 HEAD**：`7533339`。
- **声明**：`autowork` · `bugfix` · `comment-cleaner` · `implement` · `mock-test` · `mr-feedback` · `open-cli` 全部 `produces: code`。
- **`artifact_target` 不写**：代码型产物的落点是工作树变更，不是某个产物根——写了反而制造"有目录就通过"的假判据。

**双产物技能裁定（`mr-feedback`）**：主值 `code`（主要产物是修复提交），ledger 是附带追溯记录；
校验看工作树变更，不看 ledger 是否存在。**不引入 `also_produces` 字段**——单值 + 文档备注即可表达，
多一个字段就多一处漂移面。其 ledger 目录同时改为经 `tools/artifacts.py new mr-feedback <desc>` 取得。

**验证**：

- `python3 tools/check.py`：PASS，0 error / 3 warning（新字段不影响技能解析，仍识别 41 个）；
- `proposal-audit`：0 gate error；
- 未改任何执行逻辑。

**M2 实测发现（`open-cli` 触顶）**：该技能 SKILL.md 恰在 `skill-no-workflow` 阈值边界
（`count_lines > 80` 即告警），加入 `produces: code` 后立刻 +1 new warning。
处置：**净零行数**（合并 frontmatter 后的一个多余空行），而非把它写进 `config/lint-baseline.yaml`。
理由：基线只减不增；为一行 frontmatter 登记存量豁免，会把真正的"技能过长且无 workflow"信号永久掩盖。

### M3 — 咨询型与执行型（2026-12-06）

- **授权**：Owner 2026-12-06「就按 none 落，M3 和 M4 一起改」。
- **范围**：17 个**仓内**技能声明 `produces: none`——咨询型 12（`architecture/*` 七个 + `debug-issue` · `explore` · `explore-codebase` · `grilling` · `openspec-explore`）+ 执行型 5（`agent-browser` · `idea-build` · `index-project` · `java-maven` · `k8s-logs`）。

**扫描面修订（M3 实测）**：`evidence-driven-collaboration` 位于 `~/.agents/skills/`，
**不在 ai-system 仓内**，不受本仓 frontmatter 契约约束。故实际契约面是 **40 个仓内技能**
（此前 41 = 40 仓内 + 1 用户级 global）。检查只扫 `<repo>/skills/`。

**执行型判 `none` 的理由**：

| 技能 | 为什么不是 `code` |
|---|---|
| `k8s-logs` · `agent-browser` · `index-project` | 产物是外部系统状态（日志/页面/索引库），工作树通常无变更；按 `code` 校验会把"只读"判成失败 |
| `java-maven` · `idea-build` | 会产 `target/` / `out/`，但那是**构建副产物**，几乎总在 `.gitignore` 里；用它校验等于"编译跑过 = 任务完成"，比不校验更危险 |

若确需"构建必须产出可安装包"，应走 `artifact-exists` 判据指向具体构件路径，而不是复用 `produces`。

### M4 — 声明校验接入 check.py（2026-12-06）

- **新增检查**：`tools/checks/skill_artifacts.py`，成为 `check.py` 第 **34** 条检查（`checks/__init__._entries` 注册，scope=repo）。
- **四类机械判定**（均 ERROR）：

| 判定 | 理由 |
|---|---|
| `produces` 取值非法 | 闭合集合，非法值即契约破坏 |
| `report` 缺 `artifact_target` | 声明有产物却不说落点，等于没说 |
| `code` / `none` 带 `artifact_target` | 自相矛盾：没有产物根却声明了根 |
| `report` + `artifacts` 未引用 `tools/artifacts.py` | 目录来源未收口，回到"AI 现场拼路径" |

- **不做的反向断言**：原计划"禁止 `_artifacts/` 字面路径"，实施时放弃——`handoff`（"NOT a report (`workspaces/_artifacts/`)"）与 `mr-feedback`（ledger 路径说明）都有正当引用，字面禁止必然误伤。改为正向要求"必须出现 `tools/artifacts.py`"，同样的收口效果且无误报。
- **未声明只打 INFO**（`declared N/40, undeclared M`）：迁移未完成 ≠ 缺陷，不得计 FAIL。
- **条数同步**：`check.py` 注释、`checks/__init__` 两处、`tools/README.md`、`cli/tests/test_check_scopes.py`（`test_34_items_are_covered`）33 → 34。
- **契约测试**：`cli/tests/test_skill_artifacts_check.py` 6 例（4 违规 + 2 接受 + 1 未声明不报错）。

**当前水位**：`declared 29/40`，未声明 11 个（均在 P1，属 M1 余量）。

**边界（如实声明）**：`check.py` 只能校验"声明是否合规"，**不能**校验"本次运行到底有没有产物"——
后者需要运行时承载（与 P115 的 machine envelope 同族），属独立议题，不在 M4 内。

**验证**：`repo-lint` new 0；`check.py` PASS，0 error / 3 warning；`test_skill_artifacts_check` + `test_check_scopes` 33/33 OK。

### M5 — P1 余量收口（2026-12-06 → 12-07）

- **授权**：Owner 2026-12-06「开始」→「确认」→ 2026-12-07「三个都按你建议的判，加到 40 个」。
- **起点 HEAD**：`d4cc303`。

**逐个读出口条件后声明（11）**：

| 技能 | produces | target | 依据 |
|---|---|---|---|
| `agent-debug-diagnosis` | report | project | 产物是 `.agent-insight/agent-debug-final.json`，路径由挂载方给出（SKILL.md:23/52-56） |
| `contract-maintainer` | report | project | 脚本输出 `openspec/changes/<change>/contracts/interop_contract.yml` |
| `spec-updater` | report | project | 写入 `specs/<service>/spec.md` + `switch_scenarios.yml` |
| `propose-openspec` | report | project | 创建 `./openspec/changes/<name>/` 全套产物 |
| `openspec-archive-change` | report | project | `mv openspec/changes/<name> → archive/YYYY-MM-DD-<name>` |
| `memory-capture` | report | repo | 写 `governance/memory/drafts/…` 与 `governance/memory/<category>/coding-memory.md` |
| `skill-author` | report | repo | 交付物是 `SKILL.md` + `references/`/`scripts/` |
| `repository-governor` | report | reports | "Generates evolution reports"；落 `reports/` 与既有运维记录一致（Owner 裁定） |
| `repository-maintainer` | report | reports | 巡检报告落 `reports/maintenance/MAINTENANCE-<date>.md`（Owner 裁定） |
| `skill-benchmark-generator` | report | project | 产出 dataset items，交给项目侧数据集链路入库（Owner 裁定） |
| `review-changes` | none | — | "Output Format" 是**呈现方式**（按 high/medium/low 分组），全文无落盘路径 |

**分类纠正**：`review-changes` 由 P1 改为 C——草案阶段按"code review 会出报告"归类，实读发现它只规定怎么呈现发现，不规定写文件。

**水位**：`declared 40/40`——M4 的前置条件（全部显式声明）达成。

**验证**：`repo-lint` new 0；`check.py` PASS，0 error / 3 warning。

**剩余边界（已由 M6 补齐）**：`check.py` 只校验声明合规，不校验"本次运行是否真的产出了产物"；
后者由 M6 的 `tools/artifacts.py verify` 承载（2026-12-07）。

### M6 — 运行时产出校验（2026-12-07，P0）

补齐 M4/M5 反复声明的「运行时那半」：沿用 P115 的 machine envelope 回答
「这一次运行到底有没有产物」，不新建状态系统、不进判据链。

**落地（三个面）**：

| 面 | 位置 | 内容 |
|---|---|---|
| 判定 | `cli/services/artifacts.py` → `verify_skill_artifact()` | 读技能 frontmatter 的 `produces`，返回闭合分类 `{classification, diagnostics}`；只判「有没有」，不判「对不对」（质量属 review） |
| 命令 | `tools/artifacts.py verify <skill> [--path …\|--workdir …]` | exit `0`=有产物（或声明 none）· `1`=无产物 · `2`=输入错误；`--json` 输出分类 |
| 能力 | `config/capability-registry.yaml` → `skill-artifact` | 第 3 条 capability，entrypoint 指向 `aic-invoke.py`，与 `gate-set` / `contract-eval` 并列 |

**分类 → 状态**（`aic-invoke.py`）：`artifact-found` / `artifact-not-applicable`
→ `completed`；`no-artifact-produced` / `no-change-produced` → `not-satisfied`；
`skill-unknown` / `missing-artifact-path` / `missing-workdir` → `rejected`。

**顺带修正（P115 入口）**：`aic-invoke.py` 的 `main()` 原先把 `_dispatch` 内
`_reject()` 返回的完整信封当成判定结果二次映射，`missing-arguments` 等
classification 不在映射表 → 兜底成 `execution-failed`，掩盖「spawn 前拒绝」。
M6 令完整信封直接透传，`_reject` 一律 `rejected`（P115 §映射本意）；
`test_aic_invoke.py` 三条拒绝用例补 `status == rejected` 断言固化。

**验证**：

- `tools/artifacts.py verify` 端到端 5 例：report 空目录→`no-artifact-produced`(1) ·
  report 有产物→`artifact-found`(0) · code 干净工作树→`no-change-produced`(1) ·
  none→`artifact-not-applicable`(0) · 未知技能→`skill-unknown`(2)；
- `aic-invoke --capability skill-artifact`（缺产物）→ `not-satisfied` + `certainty=machine` + rc=1；
  缺 `--skill` → `rejected` + rc=2；
- 单测 `test_artifacts` / `test_aic_invoke` / `test_capability_registry` 共 36 项 OK；
- `python3 tools/check.py`：**PASS，0 error / 3 warning**（3 warning 均为既有 open proposals）；
  `skill-artifacts` 检查 `declared 40/40`。

**边界（不变）**：仍不进入 `contract-eval._CRITERIA` / 工作流 `pass_criterion`；
不判产物质量；不校验产物是否属于「本次任务」——由调用方给出 `--path` / `--workdir`。
