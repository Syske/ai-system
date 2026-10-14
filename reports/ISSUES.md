# Issues Registry

> 跨工作流问题注册表（单一逻辑记录集合，Git 为事实来源）。契约：`governance/policies/issue-policy.md`（字段 / 状态机 / 授权规则 / 登记规程）；触发规则：`AI_OPERATING_RULES.md`「Issue Capture」节。
> 登记是受约束的记录操作：不改变当前任务范围，也不改变任何 Gate 判定。

**状态**：`open`（已登记，未分诊）→ `triaged`（已定处置）→ `fixing` → `fixed`（须含修复引用）；旁路终态 `wontfix` / `duplicate`。**处置**：`fix-now` / `dispatch` / `defer` / `accept-risk`（`open` 态为 `-`）。

---

## ISSUE-20261014-01 — test_home_env 裸跑失败（缺 runtime_state 导入路径）

| Field | Value |
|---|---|
| Status | open |
| Disposition | - |
| Source | develop（P87 实施运行；`ai-system/reports/proposals/P87-ENVIRONMENT-CONTEXT-ATTRIBUTION.md` 实施记录「实施期发现」） |
| Evidence | 裸跑 `python3 -m unittest discover -s cli/tests -p 'test_home_env.py'` → `Ran 13 tests` / `FAILED (errors=1)`，`ModuleNotFoundError: No module named 'runtime_state'`；同命令加 `PYTHONPATH=tools` → `Ran 13 tests` / `OK`（2026-10-14 实测复现，P88 §1.2 E1） |
| Target | `tooling: cli/tests` |
| Boundary | 仅补测试自身的导入引导（path bootstrap）；不改 `tools/setup.py` / `cli/services/` 生产代码、不改门禁行为 |
| Acceptance | 无 `PYTHONPATH` 前提下裸跑 `python3 -m unittest discover -s cli/tests -p 'test_home_env.py'` 13/13 OK |
| Gate Baseline | `check.py PASS @ 4b309d4`（2026-10-14；本缺陷不在 check.py 检测面内） |

---

## ISSUE-20261014-02 — runtime-verify 无范围外缺陷捕获面（结构性）

| Field | Value |
|---|---|
| Status | open |
| Disposition | - |
| Source | P88 起草（`ai-system/reports/proposals/P88-ISSUES-MECHANISM.md` §1.2 E2） |
| Evidence | `grep -nE 'finding\|issue\|follow-up' ai-system/templates/runtime/runtime-verify.md` 零命中（2026-10-14 复核）——验证运行中发现的 off-scope 缺陷无登记出口 |
| Target | `component: templates/runtime/runtime-verify.md` |
| Boundary | V1 不改任何 runtime 模板（P88 §5.2 / §5.3）；引入捕获面须走独立提案 |
| Acceptance | 经 P88 pilot 复盘形成裁定：引入捕获面（由后续提案实施后转 `fixed`）；或明确不引入（记 `accept-risk` / `wontfix` 关闭） |
| Gate Baseline | `check.py PASS @ 4b309d4`（2026-10-14） |

---

## ISSUE-20261014-03 — runtime-develop 无 off-scope 处置条款

| Field | Value |
|---|---|
| Status | open |
| Disposition | - |
| Source | P88 起草（`ai-system/reports/proposals/P88-ISSUES-MECHANISM.md` §1.2 E3） |
| Evidence | `grep -ni 'issue' ai-system/templates/runtime/runtime-develop.md` 零命中；`off-scope / offscope / out of scope` 零命中（2026-10-14 复核） |
| Target | `component: templates/runtime/runtime-develop.md` |
| Boundary | 同 ISSUE-20261014-02（V1 不改 runtime 模板） |
| Acceptance | 经 P88 pilot 复盘形成裁定：引入处置 / 登记条款（由后续提案实施后转 `fixed`）；或明确不引入（记 `accept-risk` / `wontfix` 关闭） |
| Gate Baseline | `check.py PASS @ 4b309d4`（2026-10-14） |

---

## ISSUE-20261014-04 — `MIGRATE_RESOURCE_REPLACE_DENIED` javadoc 与替换互斥真实触发条件不符（代码注释漂移）

| Field | Value |
|---|---|
| Status | fixing |
| Disposition | fix-now |
| Source | change-impact（`outputs/change-impact/261014-ipd-security-migration-merge/change-impact-report.md` §5「后续发现」；`logs/change-impact-20261014-160436.md`） |
| Evidence | **修复提交**：`knowledge-api` 仓库 · worktree `workspaces/202610-public-security-storage-no-ai-parse-optimization/worktrees/knowledge-api-cc20260902_ipd_security-migration_knowledge-api/` · 分支 `cc20260902_ipd_security-migration_knowledge-api` · 提交 `8240cefde`（仅 javadoc；`mvn -pl knowledge-common -am compile` BUILD SUCCESS）——待随分支合并入发布分支后转 `fixed`。原始证据：该 worktree 内 `knowledge-common/src/main/java/com/coolcollege/knowledge/common/constants/error/MigrationErrorConstants.java:38` 仍写「公有云入口不受此限制（新件同样落公共存储，url 为完整地址，可正常播放）」；同仓库实现 `BizResourceReplaceRecordServiceImpl#checkMigrationReplaceGuard`（提交 `24e8fcc76`）已改为按**新素材存储类型**触发（新件私有 × 已迁移 ⇒ 拒 `516204`），2026-10-14 订正后的契约 `workspaces/202610-public-security-storage-no-ai-parse-optimization/openspec/changes/202610-public-security-storage-no-ai-parse-optimization/contracts/migration.contracts.md` §6「替换互斥」条亦然——新件落私有存储时公有云入口**同样受限**，原注释说法仅在「新件落公共存储」时成立 |
| Target | `service: knowledge-api` |
| Boundary | 仅改该常量 javadoc 文字：不得改动错误码 `516204`、常量文案「素材迁移中或已迁移，不允许替换」、`checkMigrationReplaceGuard` 实现及其他文件 |
| Acceptance | javadoc 不再声称「公有云入口不受此限制」，表述与契约 §6 触发条件（按新素材存储类型）一致，且 `knowledge-common` 编译通过 |
| Gate Baseline | `check.py PASS @ 65a7fcdd4`（2026-10-14，2 warnings）；KA 定向测试 40 run / 1 error（同一既有 `UnnecessaryStubbingException`）@ `610f4aa0f` |
