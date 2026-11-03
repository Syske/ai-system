# Metrics

This document defines the metrics collected during repository analysis.
Use during Stage 3 of the workflow.

---

## Asset Counts

| Metric | Source | Data type |
|---|---|---|
| Number of Skills | `skills/` directory count | Integer |
| Number of Workflows | `workflows/` directory count | Integer |
| Number of Playbooks | `playbooks/` file count (N/A when absent) | Integer |
| Number of Knowledge documents | `knowledge/` file count (N/A when absent) | Integer |
| Number of Templates | `templates/` file count | Integer |
| Number of Checklists | `checklists/` file count (N/A when absent) | Integer |
| Number of RFCs | `<repo-root>/rfc/RFC-*` file count | Integer |
| Number of ADRs | `<repo-root>/rfc/NNNN-*` file count | Integer |
| Number of governance documents | `<repo-root>/governance` file count | Integer |

## Size Metrics

| Metric | Calculation |
|---|---|
| Total repository lines | Sum of all lines in the scanned asset dirs, `<repo-root>`, `tools/` |
| Average Skill size | Total Skill lines / Number of Skills |
| Largest Skill | Max(Skill total lines) |
| Smallest Skill | Min(Skill total lines) |
| Total RFC lines | Sum of all RFC file lines |
| Total governance lines | Sum of all governance file lines |

## Quality Metrics

| Metric | Calculation | Good | Warning | Critical |
|---|---|---|---|---|
| Frontmatter compliance | % of Skills with valid frontmatter | 100% | 80-99% | < 80% |
| Naming compliance | % of Skills with name matching directory | 100% | 90-99% | < 90% |
| Linter BLOCKER count | Count from tools/repo-lint.py | 0 | 1-3 | > 3 |
| Linter ERROR count | Count from tools/repo-lint.py | < 5 | 5-15 | > 15 |
| Linter WARNING count | **新增**告警数（`new`，存量基线不计，见下节） | 0 | 1-3 | > 3 |

## Duplication Metrics

| Metric | Calculation |
|---|---|
| Duplicate ratio | Number of duplicate checklist items / Total checklist items |
| Shared asset ratio | Number of shared assets referenced / Total shared assets |
| Playbook coverage | Number of Playbooks referenced / Total Playbooks |
| Template usage | Number of Templates referenced / Total Templates |
| Checklist usage | Number of Checklists referenced / Total Checklists |

## Dependency Metrics

| Metric | Calculation |
|---|---|
| Dependency count | Total edges in dependency graph |
| Max depth | Longest transitive dependency chain |
| Cycle count | Number of circular dependencies |
| Orphan count | Number of assets with zero references |
| Isolation ratio | Orphan count / Total assets |

## Lifecycle Metrics

| Metric | Calculation |
|---|---|
| Draft Skills | Skills in Draft stage |
| Experimental Skills | Skills in Experimental stage |
| Stable Skills | Skills in Stable stage |
| Deprecated Skills | Skills in Deprecated stage |
| Archived Skills | Skills in Archived stage |

## Trend Comparison

When a previous metrics snapshot exists, compute deltas:

```
Metric: Skill count
  Previous: 15
  Current:  17
  Delta:    +2
  Trend:    ↑ (growing)

Metric: Duplicate ratio
  Previous: 0.12
  Current:  0.10
  Delta:    -0.02
  Trend:    ↓ (improving)

Metric: Linter ERROR count
  Previous: 25
  Current:  20
  Delta:    -5
  Trend:    ↓ (improving)
```

### What "previous snapshot" means

`previous snapshot` is the **most recent past run** whose `timestamp` is earlier than the
current snapshot's — it is **not** the previous calendar day by definition:

- The canonical snapshot for a date (`maintain-<date>.json`) always holds that day's **latest** run.
- Same-day earlier runs are preserved as `maintain-<date>-<HHMMSS>.json`, so a second run on the
  same day computes deltas against the earlier run of that day.
- A previous **calendar day** is used only when no earlier same-day run exists.

## Lint Baseline (P100)

存量告警**冻结在 `config/lint-baseline.yaml`**，不再作为健康度判据：

- `repo-lint` 输出 `WARNINGS: <总> (baseline <基线>, new <新增>)`；健康度看 **new**。
- 基线身份 = **类别 + 文件**（`english-comment` / `skill-no-workflow` / `maven-literal` /
  `hardcoded-path` / `flow-control-chinese`），**不含行号与正文** —— 行号随无关编辑
  漂移、正文随改写变化，用二者会造出假「新增」。
- 纪律：**写一次即冻结、只减不增**（同 P96 的 task-card 基线；外部依据见 RuboCop
  `.rubocop_todo.yml` 对 CI 重基线的反模式警告、ESLint bulk suppressions 的
  per-file「恶化即报、不吸收」）。文件级上移才需 `--update-baseline`，且须在提交信息说明。
- 消费方：`check.py` 对 `new > 0` 报 **error**（与提交期 Rule 2 阻断同级）；
  `quick-check` / 维护报告的 lint 行原样携带该摘要。
- 工具：`python3 tools/repo-lint.py --repo-root . --update-baseline`（脚本化、diff 可审查）。

---

## Metric Collection Method

```shell
# Collect all metrics via the metrics tool
python3 tools/repo-metrics.py --repo-root . --snapshot <workspace>/metrics/<date>.json

# Compare with previous snapshot
python3 tools/repo-metrics.py --repo-root . --compare <workspace>/metrics/<previous>.json
```
