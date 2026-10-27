# 系统巡检报告 — 2026-10-27（on-demand）

- 类型: 系统巡检（MAINTENANCE）
- 模式: on-demand（用户授权：「on-demand maintain，闭环今天发现的问题」）
- 日期: 2026-10-27

## 决策简报

1. **问题**: check.py 门禁红——repo-lint 冻结基线外新增 1 告警（`[NEW] flow-control-chinese: governance/memory/drafts/20261026-t077-review.md`），`test_repo_lint_baseline` 失败（1406 测试中 1 失败）。
2. **收益**: 门禁恢复全绿（repo-lint new 0、check.py PASS）；P71「语言规则不得触及 drafts」的豁免语义在两处门禁（`checks/memory.py`、`tools/repo-lint.py`）一致落地，此后 Inbox 任意语言候选不再间歇性打红基线。
3. **风险**: 豁免扩大风险——已用对偶单测钉住边界（`test_non_draft_governance_still_flagged`：正典区中文文档必须仍告警）；安全门（secret/injection 扫描）对 drafts 依然生效（既有 `SecurityGateStillAppliesTests` 未动，14/14 全绿含边界）。
4. **建议**: 根因修复（对齐 P71 既有豁免口径），而非 `repo-lint --update-baseline`——后者会把瞬态草稿固化进冻结基线，草稿分诊沉淀后基线残留脏条目。
5. **权衡**: 方案 A：repo-lint Rule 3 补 drafts 豁免（推荐——P71 设计语义一致，改动 4 行 + 2 单测）；方案 B：草稿移出 governance/（违反 P71 用户裁定落点 2026-09-24「落点定为 `governance/memory/drafts/`」）；方案 C：update-baseline（把设计内状态当债务登记，基线变脏）。
6. **待决**: 无新增。① 推送仍待用户授权（main 领先 origin）；② Inbox 候选本身的分诊不在本轮（P71 硬规则：仅 triage 角色可读；该候选属 cool-italent-sync-plus 项目域）。
7. **未核实**: 无——失败点、修复点、验证点均在本次实测覆盖内。

---

## 一、工具校验结果（本 run 实测）

| 项 | 结果 |
|---|---|
| repo-lint | `Skills: 40 \| Files: 40 \| BLOCKERS: 0 \| ERRORS: 0 \| WARNINGS: 199 (baseline 199, new 0)`（修复前: 200, new 1） |
| check.py | **PASS**（2 warning = 开放提案常规提示；修复前: FAIL，1406 测试 1 失败） |
| test_memory_drafts_exemption | 14/14 OK（12 既有 + 2 新增） |
| test_repo_lint_baseline | 9/9 OK（修复前 1 失败） |

---

## 二、巡检发现与修复（Fix Actions）

| # | 发现 | 根因 | 修复 | 验证 |
|---|---|---|---|---|
| H1 | check.py FAIL：`test_repo_lint_baseline` 断言「真实仓新增告警应为 0」失败，`[NEW] flow-control-chinese: governance/memory/drafts/20261026-t077-review.md (1 now, baseline 0, +1)` | P71 落地时（2026-09-29 批）的「一处门禁豁免」只加在 `tools/checks/memory.py`（`rel.startswith(DRAFTS_DIR)` 跳过 + 单测）；`tools/repo-lint.py` 的 `check_language` Rule 3 同样 rglob `governance/**/*.md`，.gitignore 挡不住文件系统扫描 → 中文候选草稿（设计内 any-language，MEMORY_GUIDELINES L813）击中冻结基线 | Rule 3 循环内按 parts 精确跳过 `memory/drafts`（与 memory.py 同口径，注释引 P71 与 MEMORY_GUIDELINES），并加 2 项对偶单测钉住豁免边界 | repo-lint new 0；check.py PASS；`test_memory_drafts_exemption` 14/14、`test_repo_lint_baseline` 9/9 |

改动文件：`tools/repo-lint.py`（+6 行含注释）、`cli/tests/test_memory_drafts_exemption.py`（+1 测试类 2 测试 + importlib 导入）。

---

## 三、今日关联闭环复核（skill-source run 产物）

- skill-source 评估报告落位纠正（`reports/skill-sources/skill-source-2026-10-27-mattpocock-skills/`）、README 登记（评估与评审报告表 + 多文件报告目录清单）、命令路径模板漂移修复（`cli/commands/aic-skill-source.md` ×2 处 + `governance/outputs-convention.md` ×1 处）已由提交 `e8556db` / `8f53a62` 闭环；本轮复核：旧模板全仓残留 0、登记行在位，无遗留。

---

## 四、遗留（不在本轮处置）

| 项 | 说明 |
|---|---|
| Inbox 1 份候选待分诊 | `governance/memory/drafts/20261026-t077-review.md`（cool-italent-sync-plus 项目域）。按 P71 硬规则仅 triage 角色可读；分诊/沉淀属对应流程，本轮只报告存量（MEMORY_GUIDELINES 允许的报告形态） |
| 推送授权 | main 领先 origin（10-26 的 `8f03723` + 10-27 的 `e8556db` / `8f53a62` / 本轮提交），按惯例推送前需秘密扫描与运行时态核对，待用户单独授权 |
| 10-26 遗留两项 | AGENTS.md 补行、根级 err.txt/out.json 清理——非今日发现，未动，仍挂 10-26 报告 |
