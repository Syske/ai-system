# 系统巡检报告 — 2026-12-22（weekly）

- 类型: 系统巡检（MAINTENANCE）
- 模式: weekly
- 日期: 2026-12-22

---

## 一、工具校验结果（自动生成，AI 核对补充说明）

| quick-check | verdict **OK**（findings 0） |
| lint | Skills: 41 \| Files: 41 \| BLOCKERS: 0 \| ERRORS: 0 \| WARNINGS: 178 (baseline 199, new 0) |
| path | OK: no broken path dependencies |
| extensions | Summary: 0 errors, 0 warnings |

### 指标对比（自动生成，需 AI 核对变化原因）

| 指标 | 上期 | 本期 | 变化 |
|---|---|---|---|
| Skills | 40 | 41 | +1 |
| Workflows | 16 | 16 | = |
| RFC | 15 | 15 | = |
| Governance | 71 | 63 | -8 |
| Templates | 28 | 30 | +2 |

（上期快照 timestamp: 2026-11-20T18:32:38.404050）

**AI 核对（变化原因）**：
- Governance 71 → 63（-8）：commit `13dfb66` 删 6 个空 standards stub；`tools/repo-metrics.py` 现在排除 `governance/memory/drafts/`（git-ignored Experience Inbox，避免草稿增删抖动计数）。
- Skills 40 → 41（+1）：新增 `aic`（入口路由 skill）；其余 40 个未变（`skills/` 下另有 1 个目录名被环境脱敏为 `k8s-logs`，待人工确认，见发现 L5）。
- Templates 28 → 30（+2）：P0+P1 hardening 同期新增模板；Workflows 16 / RFC 15 未变，`reports/` 无结构性变化。
- 运行快照：`../metrics/maintain-2026-12-22.json`、`../metrics/prompt-2026-12-22.json`、`../metrics/quick-check-2026-12-22.json`、`../metrics/maintenance-exam-20261222-161718-35475de7.json`（Stage 0 资格考 5/5 通过，run_id 35475de760bb4a25）。
- 维护逾期：`config/maintenance.yaml` last_run=2026-11-20、next_maintenance=2026-11-27 → 本期为逾期 ~25 天的补做；`maintain-delta --check` verdict=CHANGED（自 2026-11-23 基线 head `726a7b7` 起 80 commits / 279 files，areas: cli, config, governance, reports, rfc, skills, templates, tools, workflows）。

---

## 二、巡检发现（AI 填写，按严重度分级）

### 高

- **H1 维护逾期 ~25 天**：`config/maintenance.yaml` last_run=2026-11-20、next_maintenance=2026-11-27（今日 2026-12-22）；自上次基线 2026-11-23 起累积 80 commits / 279 files 未巡检（`maintain-delta --check` = CHANGED）。本期为补做。
- **H2 明文 OAuth 凭据落盘（已处置）**：`workspaces/202612-agent-mcp-capability-batch2/temp/` 下有 1012 B 的 JSON（mtime 2026-12-22 13:33，文件名本身命中敏感值模式，被环境脱敏为 `temp/mcp_token_ct2.json`），内容键为 `access_token` / `refresh_token` / `scope` / `token_type` / `client_id` / `expires_in`。该 `temp/` 在 `.gitignore` 内，但明文仍在盘；文件名含 secret 值本身也是泄漏面。
  - **处置（用户确认后执行）**：同类清扫到 **7 个**带明文 token 的文件并删除：batch2 `temp/` 5 个（`mcp_token.json` 1014 B / `mcp_token_ct2.json` 1012 B / `mcp_token_ct2_2.json` 1071 B / `mcp_token_verify_ct2.json` 1071 B / `mcp-oauth.log` 821 B），batch1 `temp/` 2 个（`tok.json` / `token3.json`，995 B 各一）。键形状为 `access_token`/`refresh_token`/`id_token` = 24+ 字符的长串（不含 node_modules/worktrees）。二次扫描已无匹配。token 本身仍需服务端吊销/过期（本机已无副本）。剩余命中为项目源码/文档副本（如 `202609-error-log-reduction/temp/raw/*.xlsx`、`t057-verify/**/application-*.properties`），**保留不动**（不属于本轮新鲜抓取的 token 转储）。
- **H3 cli 全量单测无法跑完（已修复）**：`timeout 70 python3 -u -m unittest discover -s cli/tests -v` → 通过 193 个后卡在 `test_card_sync.TestRealRepo.test_real_repo_all_legacy_no_error`，exit 124；`timeout 150 -q` 同样 exit 124。与 `logs/verify-20261221-153000.md`（「full 门禁超时 | 复现：timeout 190 → exit 124」）一致；该日志并更正了计数：`cli/tests/test_*.py` 实为 149 个（非 139），`cli/tests` 共 154 项。
  - **根因（本轮定位）**：6 个检查模块用 `workspaces/**` 无剪枝 glob（`card_sync` / `spec_drift` / `acceptance_evidence` / `language_gate_evidence` / `completion_evidence` / `scope_guard`），实际遍历 **45,686** 个目录（`temp/` 11,481 + 各项目 `worktrees/` 数万），而卡只存在于 `tasks/cards` 两级下（实测 20 个 cards 目录 / 277 张 md 卡，全部在 `openspec/` 内）。
  - **修复**：`tools/checks/base.py` 新增共享 `iter_card_dirs(ws_root)` / `iter_card_md(ws_root)`（`os.walk` + 剪掉 `temp` / `worktrees` / `.git` / `node_modules` / `.venv` / `venv` / `__pycache__`），6 个调用方改为复用；新增回归测试 `cli/tests/test_card_sync.py::TestSemantics::test_scan_prunes_temp_and_worktrees`。
  - **验证**：结果集与旧 impl 逐项一致（20 目录 / 277 md，排序相等）；`cli/tests` 全量 **2,484 测试 592s 跑完**（修复前 >150s 卡死）；`check.py --profile=change --scope=repo` 从 **170s → 17.2s**，findings 不变（1 FAIL / 38 WARN / 17 SKIP）。

### 中

- **M1 check.py 有 1 项 FAIL**：`202612-workbuddy-mcp-apps/202612-workbuddy-mcp-apps` — 「Change 必须至少有一个 delta. 未找到 deltas…」（今日 `logs/prepare-20261222-161024.md` 刚建的 change，只有 `prepare/`，尚无 `specs/`）。属 prepare→spec 之间的预期中间态，但门禁在 prepare 一出就跑红，`config/openspec-validate-allow.yaml`（38 条存量债，只减不增）未覆盖。
- **M2 review 状态枚举不一致**：`workspaces/202612-agent-mcp-capability-batch2/runs/*.jsonl` 有 8 处 `review_completed` 的 `review_state` 写了 `'pass'` / `'changes_required'` / `'approved'`，不在 `REVIEW_STATES` 枚举内，触发 `review_independence` WARN（检查器按 `verdict` 兜底映射）。写方（review 工作流）与枚举 SSOT 不同步。
- **M3 功能护栏对批次2 实际失效**：18 张卡（`T-001`..`T-022`）`spec_drift` WARN（spec sha 漂移 / 缺 `_conventions.md`，修法 `aic card edit --spec`）；同时 17 张卡被 `scope_guard` SKIP（「多服务且卡未声明 service，无法定位仓库」）。→ 契约基准与改动范围两侧都没卡住。
- **M4 运行日志/审计链断裂**：`run_logs` 103/276 主链 run 日志缺必填节（基线 90/243，约 37%），高频缺失 `## 新建文件` ×78、`## 偏差 (L1/L2)` ×62、`## 修改文件` ×49；`commit_trailer` 10/10 最近提交缺 `Aic-Run-Id`。`check.py --stats` 显示 70 项注册检查中 46 项 never_fired（run 日志里只有 2 次 run 记过 `check_run` 事件）→ 检查体系的可视性已大幅衰减。
- **M5 规则重复仍在**（dup-rules 7 类共 78 处）：D2 language boundary 23 文件、D6 per-run diagnostic record 21、D4 one decision per turn 11、D1 protected paths 8、D5 evidence-first 7、D8 asset classification 5、D7 priority hierarchy 3。
- **M6 两份 contract YAML 解析失败**：`workspaces/pywechat-live-2608/openspec/changes/wecom-live-integration/contracts/contract_manual.yml:76,6`（`expected <block end>, but found '<block mapping start>'`）与同目录 `interop_contract.yml:187,5`（`could not find expected ':'`）。
- **M7 近期运行反复出现的同一批风险**（12-14→12-22 的 34 份 review 日志）：① worktree 留有未提交改动（近 30 份日志中 10 份提到「未提交」）；② 既有红测 `CourseCommonServiceTest` / `EnterpriseUserServiceTest` / `TutorialsSystemServiceTest`，`training-manage-service` `BizOperationService*` 6 个既有失败；③ MyBatis XML 仅 mock 单测、未真库验证；④ 复合索引待生产确认；⑤ D-120/D-121/D-122 约束（不改现网已有逻辑、现网语句零改动）。
- **M8 积压无消耗**：18 个开放提案 + 11 个 open issue（open 7 / fixing 1 / triaged 3，含 `ISSUE-20261214-01`）；`PENDING AGGREGATE` total 79，其中 78 条 >21 天、最老 130 天，与上次快照 delta 为 0。

### 低 / 信息

- **L1 经验回路停滞**：`governance/memory/drafts/`（git-ignored）3 篇候选未 triage（`20261125-code-review-ut-coverage.md`、`20261214-no-tests-to-run-not-unittest-pass.md`、`20261214-review-shared-worktree-evidence.md`）；`metrics/by-machine/<machine-id>/knowledge-runs.jsonl` 最后快照停在 2026-11-20 18:38（watermark `20260929-170742`）。
- **L2 新项目待裁决**：`logs/prepare-20261222-161024.md` → `workspaces/202612-workbuddy-mcp-apps`（change `202612-workbuddy-mcp-apps`，`preparation-report.md`，Readiness Ready for Specification）；Q1–Q3 悬而未决：新仓库地址、包名命名空间、ext-apps/工具链版本；`pnpm 12.16.1` vs 参考仓 `pnpm@9.15.9`；`structuredContent` 包装待确认。
- **L3 未闭环扫描**：`logs/scan-20261218-141830.md` — immProject 配置不匹配根因未验证（未访问 Apollo 控制台），资源停在 `RESOURCE_UPLOADED`，存在日志放大风险。
- **L4 健康项（全部通过）**：quick-check verdict OK / findings 0（26 次历史快照自 2026-11-02 起连续 OK）；repo-lint 178 WARN、baseline 199、**new 0**；path-audit 283 文件 / 1387 引用 / 0 broken；extensions-lint 0 error 0 warn；状态卫生 11 项目 / 8 last_change 目录 0 缺失；prompt-metrics 195,994 chars、prefix_stable 16/16；context-audit active ~66.8K / 1,000,000（6.7% GREEN）；frontmatter 41 valid / 0 missing。
- **L5 已见旧账（非新增）**：`skills/` 下 1 个目录名被环境脱敏为 `k8s-logs`（字母序位于 `java-maven` 与 `memory-capture` 之间，与 H2 同属「敏感值模式」命中）；`reports/README.md` 的 2026-09-23 行已有「未登记于 `skills/README.md`」记录 → 延续项，非本期新增。
- **L6 分支与产物状态**：`feat/batch2-dev` 领先 `origin/main` 19 commits（未推送）；本期 `proposal-audit --refresh-index` 已改写 tracked 文件 `reports/PROPOSALS.md`（4 行标题被缩短），为当前唯一未提交改动，须确认保留还是回滚。
- **L7 未跑项**：`tools/workflow-command-audit.py` 需 `--repo-root` 参数，本期未执行；`tools/maintain-delta.py --record` 待本报告落盘后执行。

---

## 三、一致性抽查结论（AI 填写，逐项通过/失败）

| 抽查项 | 结论 | 依据 |
|---|---|---|
| quick-check 基线 | PASS | verdict OK / findings 0 |
| 路径引用完整性 | PASS | path-audit 1387 refs / 283 files / 0 broken |
| 工作流/命令发现 | PASS | 16 workflows / 14 commands 全部发现 |
| 状态卫生（.aic-state.yaml） | PASS | 11 projects / 8 change，目录 0 缺失 |
| frontmatter 合规 | PASS | 41 valid / 0 missing |
| 脚本/规则重复（dup-rules） | FAIL | 7 类 78 处（D2 23 / D6 21 / D4 11 / D1 8 / D5 7 / D8 5 / D7 3） |
| openspec validate | FAIL | 1 ERROR（新 change 无 delta）+ 1 WARN（需求文本 >500 字符） |
| 卡契约基准（spec_drift） | FAIL | 18 张卡（T-001..T-022）sha 漂移/缺 `_conventions.md` |
| 改动范围护栏（scope_guard） | FAIL | 17 张卡 SKIP（多服务 + 卡未声明 service） |
| 评审证据状态机（review_independence） | FAIL | 8 处 `review_state` 非法值（pass / changes_required / approved） |
| contract YAML 可解析 | FAIL | 2 文件语法错误（pywechat-live-2608 wecom-live-integration） |
| run 日志必填节（run_logs） | FAIL | 103/276 缺失（约 37%，基线 90/243） |
| commit trailer（Aic-Run-Id） | FAIL | 10/10 最近提交缺失 |
| 检查覆盖率（check --stats） | FAIL | 70 项注册检查中 46 项 never_fired |
| 指标变化可解释性 | PASS | Governance -8 / Skills +1 / Templates +2 均有对应 commit 或口径变更 |

---

## 四、修复动作与建议清单（AI 填写）

**本期执行的修改**（用户确认后）：

1. 删除 7 个明文 token 文件（见 H2 处置），二次扫描无残留。
2. 修 cli 卡死：`tools/checks/base.py` 新增 `iter_card_dirs` / `iter_card_md`；`card_sync.py` / `spec_drift.py` / `acceptance_evidence.py` / `language_gate_evidence.py` / `completion_evidence.py` / `scope_guard.py` 改为复用；新增回归测试 1 条。
3. 落盘：本报告、`reports/README.md` 索引行、`config/maintenance.yaml` 维护态、`../metrics/*-2026-12-22.json` 快照、本运行诊断日志。
4. `reports/PROPOSALS.md` 的 `--refresh-index` 改动：**保留**（工具重新生成的 4 行标题）。

验证：`cli/tests` 全量 2,484 测试 OK（592s）；`check.py --profile=change --scope=repo` 17.2s，findings 与修复前一致（1 FAIL / 38 WARN / 17 SKIP）；`quick-check` OK 0 findings；`test_desensitize` OK。

| 优先级 | 动作 | 落点 |
|---|---|---|
| P0 ✅已执行 | 清理/迁移 temp 下的 OAuth 明文文件（已删 7 个）；**后续**：收紧 OAuth 落盘路径与文件命名（不把 token 写进工作区 temp、文件名不含 secret 值）+ 吊销已泄漏 token | `workspaces/202612-agent-mcp-capability-batch2/temp/`。`workspaces/202612-agent-mcp-capability-batch1/temp/` 触达面 |
| P0 ✅已执行 | 修 `cli/tests` 卡死：6 个检查模块的 `workspaces/**` 无剪枝 glob → 共享 `base.iter_card_dirs`/`iter_card_md`（剪 temp/worktrees/.git/node_modules）；`check.py` 170s→17s | `tools/checks/base.py` + 6 个 checks + `cli/tests/test_card_sync.py` |
| P1 | 刷新批次2 卡契约基准：`aic card edit --spec` 处理 T-001..T-022；给多服务卡补 `service` 字段以解除 scope_guard SKIP | `workspaces/202612-agent-mcp-capability-batch2/openspec/` |
| P1 | review 工作流写 `review_state` 改用 `REVIEW_STATES` 枚举（保留检查器按 verdict 的兜底映射） | review 工作流写入方 |
| P1 | run 日志补必填节（先补 `## 新建文件` / `## 偏差 (L1/L2)` / `## 修改文件`）；commit message 补 `Aic-Run-Id` trailer | runtime 模板 / 各工作流 |
| P1 | 已立提案 **P119**（Proposed，待评审）收口三项：`aic run-log draft` 日志骨架 + git 派生 / `aic run-log trailer` 注入 `Aic-Run-Id:` / `aic evidence` 封装 `git show <sha>:path` 与 `git worktree add --detach`；附 Inbox 3 篇草稿 triage | `reports/proposals/P119-RUN-ARTIFACT-AUTOMATION.md` |
| P2 | 修 2 份 contract YAML 语法；缩短 `202612-agent-mcp-capability-batch2` 中 >500 字符的 ADDED 需求文本 | `workspaces/pywechat-live-2608/.../contracts/`、批次2 openspec |
| P2 | 消耗积压：18 提案 + 11 issue（78/79 条 >21 天）；triage 3 篇 Experience Inbox 草稿；补 knowledge-runs 快照 | `reports/PROPOSALS.md`、`governance/memory/drafts/` |
| P2 | 收敛 dup-rules 大头（D2 23 / D6 21 / D4 11），D1 protected paths 保留 SSOT 引用式 | 各规则文件 |
| P3 | 人工确认 `k8s-logs` 技能目录名是否敏感值误报 | `ai-system/skills/` |
| P3 | 补跑 `tools/workflow-command-audit.py --repo-root .` | ai-system |
| 维护态 | `config/maintenance.yaml` 更新 last_run=2026-12-22、next_maintenance=2026-12-29、last_findings；`tools/maintain-delta.py --record` 记录新基线 | `config/maintenance.yaml` |

**待用户裁决**：
1. `reports/PROPOSALS.md` 的 `--refresh-index` 改动（4 行标题缩短）保留还是回滚。
2. `202612-workbuddy-mcp-apps` 的 Q1–Q3（仓库地址 / 包名命名空间 / ext-apps 工具链版本；`pnpm 12.16.1` vs 参考仓 `9.15.9`）。
3. 上表两项 P0 已获用户确认并执行（删 7 个明文 token 文件、修 cli 卡死）；**余留**：服务端吊销已泄漏 token、收紧 MCP 探针的 OAuth 落盘路径与命名。
4. **P119**（`reports/proposals/P119-RUN-ARTIFACT-AUTOMATION.md`）是否 Approved 并授权实施 §5（新增 `aic run-log` / `aic evidence` 子命令 + 技能取证步骤）。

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
| 2026-11-06 | OK | 0 |
| 2026-11-07 | OK | 0 |
| 2026-11-10 | OK | 0 |
| 2026-11-12 | OK | 0 |
| 2026-11-13 | OK | 0 |
| 2026-11-20 | OK | 0 |
| 2026-11-23 | OK | 0 |
| 2026-12-22 | OK | 0 |

## 六、提案状态（自动生成）

- proposal-audit: 0 gate error / 0 warn / 18 开放提案 / 4 open action items
  - 开放: proposals/P107-RETRO-ABSORPTION.md
  - 开放: proposals/P108-WRITING-LEVERS-ABSORPTION.md
  - 开放: proposals/P111-MENU-LONG-LIST-VIEWPORT.md
  - 开放: proposals/P113-SKILL-CONTENT-QUALITY-DIMENSIONS.md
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
