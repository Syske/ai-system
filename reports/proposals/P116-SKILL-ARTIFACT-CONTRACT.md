# Change Proposal: P116 — Skill 产出契约（Artifact Contract）

| Field | Value |
|---|---|
| Status | **Proposed** |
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
artifact_target: artifacts # artifacts（默认）| reports | knowledge；仅 report 需要
---
```

**缺省 `produces: none`**，即必须显式声明才接受校验——存量技能不会因缺字段集体变红。这一条是本次设计的承重点：它让"未声明"与"声明为无产物"显式区分，避免把迁移没做完当成缺陷。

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
| — | 待裁定 | — |

---

## Implementation Record

未开始。
