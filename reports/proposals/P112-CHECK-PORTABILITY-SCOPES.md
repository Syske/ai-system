# Change Proposal: P112 — check.py 可移植性分层（Lane A 仓库检查 / Lane B 运行时检查）

| Field | Value |
|---|---|
| Status | **Implemented**（2026-10-30 实施；验收矩阵见 Implementation Record） |
| Type | Structural（`tools/check.py` 执行接口 + 检查条目分类 + 缺失语义；**不改任何检查的判据内容**，不重开 P79/P102/P103） |
| Author | AI Maintainer |
| Created | 2026-10-30 |
| Reference | 用户任务「制定 check.py 可移植性治理提案」（2026-10-30，只授权提案设计）；证据来源见 §1 与 §2（全部本仓实测）；前置诊断 `reports/assessments/CHECK-PORTABILITY-ASSESSMENT-2026-10-30.md`（其结论已逐条复核，两处偏差见 §7.2） |
| Process | OPERATIONS §12 Change Management |

---

## 1. Problem

**同一份仓库内容，在不同环境产生不同判决。**

| 环境 | 命令 | 结果 |
|---|---|---|
| 本机完整工作区 | `python3 tools/check.py` | `PASS: 2 warning(s)`，0 error |
| `git clone` 干净副本（有 `.git`、仅跟踪文件） | 同上 | **`FAIL: 8 error(s), 4 warning(s)`** |
| `git archive` 副本（无 `.git`） | 同上 | **`FAIL: 8 error(s), 5 warning(s)`**（错误构成不同） |

`check.py` 是文档化的标准步骤（`cli/commands/aic-command.md:51,73`、`cli/commands/aic-workflow.md:52,75` 均要求提交前运行），却在换机器/新克隆时必然红。后果：

1. 判决不可复现 → 无法作为合并门禁，也无法移植到任何 CI；
2. 红灯内容与本仓代码质量无关（`logs/`、`metrics/`、`extensions/` 是否存在），排查成本高；
3. 历史上已因此误判两次：`test_task_card_baseline` 因扫描工作区而假红；`test_issue_pointers` 因注册表计数漂移而假红（后者见 §10 排除项）。

## 2. Root-Cause

**两类性质不同的判定被压进同一个红/绿判决**：

| 类别 | 输入 | 可复现性 |
|---|---|---|
| 仓库检查 | Git 跟踪内容 + 仓库内路径 | 与机器无关 |
| 运行时检查 | `<workspace>/logs`、`projects/`、`metrics/`、`worktrees/`、`.git` 工作树、`extensions/` | 依赖本机状态 |

叠加一个机制缺口：`Checker`（`tools/checks/base.py:10-20`）只有 `errors` / `warnings` 两个桶，**没有"未执行"的表达**。于是"依赖不存在"只能被写成 error（假红）或 warning（淹没在既有 2 条基线 warn 里），无法区分"检查通过"与"检查没跑"。

实测：33 条中 **28 条在干净副本 0 error / 0 warn**，污染集中在 5 条（§3 表内标 **B** 者）与 `cli_tests` 的 13 个测试模块。

## 3. 方案与外部依据

### 3.1 外部成熟实践

**采纳**（均可查出处）：

| 实践 | 出处 | 采纳什么 |
|---|---|---|
| 用**资源依赖**划分检查边界（"小测试 = 单线程单进程单机、不允许 I/O"） | [Google Testing Blog: Test Sizes](https://testing.googleblog.com/2010/12/test-sizes.html)、[Software Engineering at Google ch.12](https://abseil.io/resources/swe-book/html/ch12.html) | 分层轴取「输入是否越出版本库」，而非按目录/模块 |
| 外部资源不可用 → **skip（带 reason），不判 fail** | [pytest skipping 文档](https://docs.pytest.org/en/8.2.x/how-to/skipping.html)（"skipping tests that depend on an external resource which is not available"；`skipif(condition, reason=...)`） | SKIP 的语义与「reason 必须写清缺什么」 |
| skip 必须**进入汇总且不改变绿灯**，与 pass 区分 | [Go `testing` 跳过语义](https://www.gofaq.org/en/how-to-skip-tests-conditionally-in-go/)（"tracks every skip, prints the reason … and reports it in the final summary"；exit code 保持 0 除非真有失败） | SUMMARY 行强制输出 `executed / skipped` 三个计数，禁止把 SKIP 计成 PASS |
| 单元测试与集成测试**范围分离**（环境重量级检查不拖住轻量门禁） | [Maven Surefire vs Failsafe](https://maven.apache.org/components/surefire/maven-failsafe-plugin/faq.html)（Failsafe "designed for integration tests, decouples failing the build from actually running the tests"） | "两种执行范围"的概念；**不采纳**其"两个独立插件/入口"形态（见下） |

**不采纳**（逐条给理由）：

| 不采纳 | 理由 |
|---|---|
| 拆成两个独立脚本/入口（`check.py` + `runtime-check.py`，Failsafe 式双插件） | 与任务约束「A、B 是同一检查体系的执行范围」冲突；且 `cli/commands/aic-command.md`、`aic-workflow.md` 已把裸 `python3 tools/check.py` 写成标准步骤，双入口会让"该跑哪条"变成记忆负担 |
| 全量采用 pytest 式 `skipif`（逐测试标条件） | 33 个门禁条目不是 pytest 测试；逐条标条件会把"缺什么依赖"散进代码。本仓改为**条目级 Lane 归类 + 单一 B 清单常量**，集中可审 |
| Google 的 small/medium/large 标签 | 标签主观（原博客亦自认"choice of label is subjective"），不可机械判定；本仓改用可执行的判据："`git archive` 副本内能否 0 error" |
| Maven「集成测试默认不在构建周期内」 | 若 B 层默认不跑，本机环境问题将无人发现；本仓要求 `--lane=all` 为默认，B 照常执行 |

**映射**（落到本系统哪一层、复用什么、受何约束）：

- 落在 **`tools/check.py` 执行入口 + `tools/checks/` 归类**，不碰 Runtime / Workflow / Standards / CLI 业务代码；
- 复用现有 `Checker` 两桶（新增第三个 `skips` 桶，不引入新结果模型）；复用 `run_all()` 单入口；复用既有 `[WARN]/[FAIL]` 输出格式；
- 受约束：①默认裸调用不变（`aic-command` / `aic-workflow` 文档依赖它）；②不降低已具备执行条件时的严格度；③不改任何检查的判定内容（本提案只改"谁来跑、何时 SKIP"）；④不影响 P79/P102/P103。

### 3.2 候选方案（Options）

| 方案 | 内容 | 成本 | 干净副本 A 层 | 判定 |
|---|---|---|---|---|
| O1 只修病灶 | 不改接口，只修 §7 两处 | 低 | 仍红（issue_pointers 6 + cli_tests） | 不成立 |
| **O2 分层 + SKIP（推荐）** | Lane A/B + `--lane` + `skips` 桶 | 中 | **可达成 0 error** | **推荐** |
| O3 双脚本（`check.py` / `runtime-check.py`） | 两套入口各自判决 | 中 | 可达成 | 不采纳（§3.1 理由） |
| O4 全量 SKIP 化 | 不区分 Lane，缺依赖一律跳过 | 低 | 可达成，但失去"仓库门禁" | 不采纳：A 层不再是可移植门禁 |

### 3.3 33 条检查分类清单（全覆盖，逐条实测）

分类依据：`git archive` / `git clone` 副本逐项执行（各 `check_*` 以独立 Checker 调用）+ 源码核对输入依赖。
"A（前置 .git）"= 检查本身只读仓库，但实现依赖 `git` 命令；`git` 不可用时应 SKIP 该腿而非 FAIL。

| # | 检查条目 | 当前输入依赖 | Lane | 外部依赖 | 缺失时预期 | 分类依据 |
|---|---|---|---|---|---|---|
| 1 | `config_yaml` | `config/menu.yaml` | A | — | — | 干净副本 0/0 |
| 2 | `jdt_ignore` | `tools/jdt` 配置 + 跟踪文件 | A | — | — | 0/0 |
| 3 | `compile` | 全部 `*.py` 语法编译 | A | — | — | 0/0 |
| 4 | `imports` | `cli/` 模块导入 | A | — | — | 0/0 |
| 5 | `tuple_return_arity` | `cli/` AST | A | — | — | 0/0 |
| 6 | `cli_tests` | `cli/tests` 全套 | **A+B（拆分）** | JDK/JDT、`extensions/`、工作区 | B 部分 SKIP | 干净副本 38F+8E，涉及 13 个模块（§4.4） |
| 7 | `tests_collected` | 测试声明 vs 收集数量 | A | — | — | 0/0 |
| 8 | `menu` | `config/menu.yaml` + workflow/command 清单 | A | — | — | 0/0 |
| 9 | `hidden_registry` | registry hidden 项 | A | — | — | 0/0 |
| 10 | `registry` | `config/workflow-registry.yaml` 链 | A | — | — | 0/0 |
| 11 | `runtime_attribution` | `templates/runtime/*` + `cli/services/environment.py` | A | — | — | 0/0（源码确认仅读仓库） |
| 12 | `next_sections` | workflow `Next` 段 | A | — | — | 0/0 |
| 13 | `workflow_size` | `workflows/*.md` 行数 | A | — | — | 0/0 |
| 14 | `frontmatter_consistency` | workflow frontmatter | A | — | — | 0/0 |
| 15 | `branch_parser` | `cli/services/branch_parser.py` + 预设 | A | — | — | 0/0 |
| 16 | `commands` | `cli/commands/*.md` | A | — | — | 0/0 |
| 17 | `outputs_convention` | workflow Outputs 段 | A | — | — | 0/0 |
| 18 | `build` | 每个 workflow/command 构建提示词 | A | — | — | 0/0（干净副本全量构建通过） |
| 19 | `wizard_dry_run` | 无 TTY 向导 | A | — | — | 0/0 |
| 20 | `repo_lint` | `tools/repo-lint.py` + 基线 | A | — | — | 0/0 |
| 21 | `path_audit` | 仓库内路径引用 | **A+B（拆分）** | `workspaces/`、`projects/`、`metrics/` | B 部分 SKIP | §4.2；干净副本 1 error（3 处 broken 全属 B） |
| 22 | `tools_readme` | `tools/*.py` vs `tools/README.md` | A | — | — | 0/0 |
| 23 | `workflow_command_audit` | workflow↔command 字段一致 | A | — | — | 0/0 |
| 24 | `proposal_audit` | `reports/P*` + `PROPOSALS.md` | A | — | — | 0/0（其 2 条 warn 是内容态，非环境） |
| 25 | `memory` | `governance/memory/*` | A | — | — | 0/0 |
| 26 | `protected_paths`（删除检测腿） | 受保护清单 + `.git` 工作树 | A（前置 .git） | `.git` | SKIP(删除腿) | archive 副本 WARN "not a git work tree"；clone 副本无此 WARN |
| 27 | `adr` | `rfc/` + ADR 索引 | A | — | — | 0/0 |
| 28 | `bugfix_modes` | `config/bugfix-modes.yaml` + 模板/解析器 | **A+B（拆分）** | `extensions/`（provider） | B 部分 SKIP | 干净副本 2 WARN（parser / mr.provider 未验证） |
| 29 | `phase_contract` | workflow frontmatter vs runtime Phase | A | — | — | 0/0 |
| 30 | `reports_scope` | `reports/**` 命名与归属 | A | — | — | 0/0（仅散文提及 workspaces） |
| 31 | `issue_pointers` | `reports/ISSUES.md` + 指针目标 | **A+B（拆分）** | `logs/`、`projects/`、`worktrees/`、git 提交 | B 部分 SKIP | 干净副本 6 error，全属 B（§4.1） |
| 32 | `secret_scan`（覆盖断言腿） | `git ls-files` 跟踪集 | A（前置 .git） | `git` | SKIP(覆盖腿) | archive 副本 2 测试失败；clone 副本通过 |
| 33 | `desensitize` | 跟踪内容 + 本机身份（`USER`） | A | — | — | 0/0；注：身份是**参数**而非外部状态（§12 记录其固有盲区） |

合计：**A 纯 25 条 + A（前置 .git）2 条 + 拆分条目 4 条 + 其余 2 条已计入**（第 6/21/28/31 行为拆分项，其 A/B 子职责见 §4）。

## 4. 混合检查拆分设计

### 4.1 `issue_pointers`

| 子职责 | 现状实现 | Lane | 说明 |
|---|---|---|---|
| 解析注册表、字段完整性、`records/fields/covered/uncovered` 计数一致性 | `_parse_records` / `_scan_field` / 聚合 | **A** | 只读 `reports/ISSUES.md`（跟踪内容） |
| 指针**可达性**（`logs/`、`projects/`、`worktrees/` 是否存在；commit 是否可验证） | `_resolve_root_path` / `_worktree_dirs` / `_resolve_checkouts` / `_judge_record` | **B** | 干净副本 6 error 全部来自这里 |

拆分后 A 部分仍保留"格式违反"判定（例如 `repository` 标了但值为空、证据字段缺失），不因 B 缺失而失效。

### 4.2 `path_audit`

| 子职责 | Lane | 说明 |
|---|---|---|
| 仓库内路径引用（`workflows/`、`templates/`、`governance/`、`config/` …） | **A** | 干净副本判定有效 |
| 跨根引用（`workspaces/`、`projects/`、`repositories/`、`metrics/`、`logs/` 等运行时根） | **B** | 干净副本 3 处 broken 全属此类 |

现状 `tools/path-audit.py:115` 已有 `RUNTIME_ROOTS = (workspaces/, projects/, repositories/)` 的雏形；`metrics/` 不在其中，故 `config/maintenance.yaml` 的机器本地引用被判 broken（§7.1）。

### 4.3 `bugfix_modes`

| 子职责 | Lane |
|---|---|
| `config/bugfix-modes.yaml` 结构、`modes/phases` 引用、模板存在性、`bugfix.mode` 已注册 | **A** |
| provider（`hotfix-branch-parser` / `codeup-submit-mr`）在 `extensions/` 的可用性验证 | **B** |

### 4.4 `cli_tests`（唯一"测试套件级"拆分）

干净 clone 实测：**38 failures + 8 errors，涉及 13 个模块**（其余模块全绿，6 skipped 属正确降级）：

| 模块 | 失败数 | 归因 |
|---|---|---|
| `test_skip_semantics` | 10 | JDK/JDT 工具链 |
| `test_capability_matrix` | 10 | JDK/JDT 工具链 |
| `test_d2_6_integration` | 8 | Gate 运行链 |
| `test_gate_runner_faults` | 6 | Gate 运行链 |
| `test_gate_runner_cli` | 3 | Gate 运行链 |
| `test_n5_single_result` | 2 | Gate 运行链 |
| `test_gate_runner` / `test_machine_calls` / `test_source_scope` | 各 1 | Gate 运行链 |
| `test_issue_pointers` | 1 | §4.1 的 B 部分（真实注册表可达性） |
| `test_path_audit_repo_root` / `test_path_audit_retired_layout` | 各 1 | §7.1 病灶一（修完即回 A） |
| `test_prompt_contract` / `test_golden_prompts_match` | 各 1 | `extensions/` 缺失导致提示词清单差异 |

设计：A 部分 = 全套测试**减去**"声明为环境依赖"的模块清单；B 部分 = 该清单。清单以单一常量声明（初版即上表，实现期复核），**不是**按文件正则猜测。严格性不下降：B 在依赖存在时照常真实执行（本机今天 1458 例全绿）。

## 5. Lane 执行接口

```bash
python3 tools/check.py            # 等价 --lane=all（默认，兼容既有调用）
python3 tools/check.py --lane=a   # 仅仓库检查
python3 tools/check.py --lane=b   # 仅运行时检查
python3 tools/check.py --lane=all # 全部
```

- 实现在 `tools/check.py`（`argparse`，`choices=["a","b","all"]`，默认 `all`）→ `tools/checks/run_all(lane="all")`。
- **A/B 是同一检查体系的执行范围**：同一 `Checker`、同一输出、同一退出码语义；不是两套脚本。
- 非法值 → argparse 退出码 2（参数错误，不产生判决），与既有"exit 2 = 参数构造错误"约定一致。
- 不改其他参数（当前无其他参数），不改 `cli/commands/*.md` 中已文档化的裸调用。
- `check.py` 顶部的编号条目清单（现为 1–19，实际 33 条）同步更新为按 Lane 分组——**现存文档与实现的偏差在 §12 记录**。

## 6. SKIP 语义与总体判决

**最小扩展**（不引入新结果模型）：`Checker` 增加第三个桶 `skips`；一个方法 `skip(item, reason)`；输出 `[SKIP] item: reason`。SKIP **不计** error、**不计** warning。

| 规则 | 内容 |
|---|---|
| 依赖存在 | 必须真实执行；失败照常 `FAIL` |
| 依赖缺失 | 该腿/该条目 `SKIP(reason)`，reason 必须写出**缺什么**（如 `SKIP issue_pointers: logs/ 目录不存在`） |
| 禁止 | SKIP 不得计为 PASS，不得计为 FAIL，不得静默丢弃 |
| 总体判决 | `errors > 0` → FAIL；否则 PASS；**SUMMARY 行必须同时给出三个计数与每 Lane 的执行统计** |

输出形态（设计，非实现）：

```text
[INFO] lane=a: 31/33 executed, 2 skipped, 0 error
[SKIP] secret_scan: git unavailable (coverage leg)
[SKIP] issue_pointers: workspace roots absent (reachability leg)
[INFO] lane=b: 2/5 executed, 3 skipped, 0 error
discovered: 16 workflows, 14 commands
  [WARN] ...
PASS: 0 error(s), 2 warning(s), 3 skipped
```

**防"B 全 SKIP 伪装 PASS"**：末行必须带 `N skipped`；每 Lane 必须打印 `executed/skipped`；若某 Lane 全部 SKIP，额外输出一行 `[INFO] lane=b: nothing executed (all dependencies absent)`。`--lane=all` 下 A 失败仍判总体 FAIL。

## 7. 两处实体病灶（首批必做）

### 7.1 `config/maintenance.yaml` 的机器本地 metrics 引用

- **核实**：3 处（`:81`、`:96`、`:230`）在巡检记录正文里写了 `metrics/maintenance-exam-<ts>.json`；`tools/path-audit.py` 的 `PATH_RE` 白名单含 `metrics`，故被判为仓库路径引用 → 干净副本 3 broken。
- **语义**：这些是**本机**资格考快照（`metrics/` 按 AGENTS.md 属机器本地运行状态），路径对其他机器无意义；原配置真正要表达的是"资格考 5/5 通过"这一事实。
- **最小修复**：改为不带固定路径的表述，保留结论与可检索线索，例如「资格考 5/5（本机 metrics 快照，2026-10-25 17:58）」；不删除记录、不删条目、不改 YAML 结构。
- **不采纳的替代**：把 `metrics/` 加入 `path-audit.py` 的 `RUNTIME_ROOTS` —— 会放宽仓库内 `metrics/` 引用的审计语义，掩盖真实漂移；如需，另立提案。

### 7.2 `test_secret_scan.RealRepositoryTests`（诊断报告此处需更正）

- **核实结果**：`governance/memory/coding-memory.md` **是跟踪文件**（`git ls-files governance/memory/` 共 15 条，含该文件）。诊断报告称"未跟踪文件依赖"**不成立**，系该次核查用 `head` 截断所致——按纪律在此记录差异，不回改报告。
- **真实原因**：`secret_scan._tracked_rels()`（`tools/checks/secret_scan.py:195-209`）以 `git ls-files` 取跟踪集；`git archive` 副本**无 `.git`** → 返回 `None` → `test_scan_actually_covers_the_repository` / `test_repository_scan_covers_the_governance_core` 失败。
- **最小修复**：把"git 不可用"定义为**该腿 SKIP**（不是 FAIL、不是放宽覆盖）：覆盖断言在 `git` 不可用时输出 `SKIP(secret_scan coverage: git unavailable)`；`git` 可用时断言保持不变（现状 `>200` 跟踪文件与三个代表性文件照旧）。**不新增文件、不降低扫描范围**，`findings()` 扫描逻辑不动。

## 8. 验收矩阵与核心不变量

**核心不变量**：干净副本执行 Lane A 必须 `0 error`。

| 环境 | 执行范围 | 验收要求 | 当前实测 |
|---|---|---|---|
| 干净副本（见 §8.1 缺口） | A | 0 error | ✗（现状 8 error：path_audit 1 + issue_pointers 6 + cli_tests 1） |
| 完整工作区 | A | 与干净副本 A 层判决一致 | 待实施后验证 |
| 完整工作区 | B | 依赖存在则真实执行；缺失则 SKIP | 待验证 |
| 完整工作区 | all | A、B 结果分别可见；A 失败即总体失败 | 待验证 |

附加验收：默认裸调用结果不变（本机 `all` = 今日 0 error / 2 warn）；33 条无遗漏无重复（A 集合 ∪ B 集合 = 33，交集按 §4 拆分定义）；SKIP reason 可定位；既有测试无非预期变化。

### 8.1 设计缺口（需用户裁定，不在实现中擅自降标）

任务书给的验收命令是 `git archive` 解包后跑 `--lane=a`。实测该环境**无法达到 0 error**，因为两条 Lane A 检查依赖 `git` 本身（`secret_scan` 的覆盖腿、`protected_paths` 的删除腿）。两种收敛方式，二选一：

| 方案 | 内容 | 影响 |
|---|---|---|
| **A-copy** | 验收环境改为 `git clone`（有 `.git`，仍是"仅跟踪内容"） | 四条 git 依赖项天然满足；`git archive` 场景退化为 SKIP |
| **A-lenient** | 保留 `git archive`，把"git 不可用"统一 SKIP | 与 §6 语义一致，但对"覆盖保护"的检查在该环境下不执行 |

本提案建议 **A-copy**（更接近真实使用：任何机器上的仓库副本都有 `.git`），并把 `git archive` 作为"二次变体"校验 SKIP 行为。**该选择需要用户明确裁定**，见 §12。

## 9. 兼容性、风险与回滚

| 项 | 内容 |
|---|---|
| 默认兼容 | 裸 `python3 tools/check.py` = `--lane=all`，输出新增 SKIP/Lane 统计行，判决语义不变（errors>0 → exit 1） |
| 文档 | `tools/check.py` docstring（现列 1–19，实际 33）与 `tools/README.md` 同步；`cli/commands/aic-*.md` 的裸调用无需改 |
| 风险 1 | 分层后"A 层红、本地全绿"被忽视 → 缓解：`all` 下 A 失败即总体失败，B 仅降级为 SKIP |
| 风险 2 | 把条目误归 B 导致覆盖下降 → 缓解：B 清单以小集合起步（5 条 + 13 个测试模块），评审逐条核；新增 B 条目需在提案/实施记录中说明 |
| 风险 3 | SKIP 泛滥 → 缓解：reason 必须指名缺失对象；SUMMARY 强制显示 skipped 计数；Lane 全 SKIP 时额外告警 |
| 回滚 | 单提交（`tools/check.py`、`tools/checks/base.py`、`__init__.py`、`misc.py`/`issue_pointers.py`/`path_audit` 相关、`secret_scan.py`、两处病灶、测试）；`git revert` 即恢复现状 |

## 10. 排除范围（明确不做）

- `unverifiable` 等诊断计数的动态化 / 断言名单化；
- INFO 聚合输出改为按记录 ID 归因；
- 并发共享注册表（两会话写同一 `reports/ISSUES.md`）问题；
- `Checker` 全面重构、所有检查器接口统一；
- 新增运行时采集机制；
- CI 体系全面重构；
- 与可移植性无直接关系的历史问题（含既有 2 条基线 warn 的清理）；
- 不重开 P79（Contract Evaluator V1，Implemented/冻结）、P102（事件采集，Approved）、P103（通知契约，Implemented）——三者与本提案无交集：本提案不触碰求值器契约、不新增事件层、不涉及通知。

## 11. 实施阶段与验收条件

| 批 | 内容 | 验收 |
|---|---|---|
| B1 接口 | `--lane` + `run_all(lane)` + `Checker.skips`/`skip()` + 输出与 SUMMARY | 裸调用结果与本机今日一致；`--lane=a`/`=b`/非法值行为符合 §5/§6 |
| B2 分类与拆分 | 33 条按 §3 归类；`issue_pointers`/`path_audit`/`bugfix_modes`/`cli_tests` 四处分拆 | 干净副本 `--lane=a` error 从 8 降至 0（含 B3）；B 集合清单评审通过 |
| B3 病灶 | §7.1 文案改述；§7.2 git 不可用 → SKIP | 干净副本 `path_audit` 0 broken；`git archive` 变体出现预期 SKIP |
| B4 文档与不变量 | docstring 按 Lane 重排；`tools/README.md`；把 §8 矩阵写成复核命令 | 一条命令可复核不变量；`check.py` PASS、`repo-lint` new=0 |

## 12. 未解决问题与需用户裁定事项

1. **验收环境**：`git archive`（无 `.git`）还是 `git clone`（有 `.git`）作为"干净副本"基准？本提案建议 clone（§8.1）。
2. **`cli_tests` 的 B 模块清单**：是否接受"以本次实测 13 个模块为初版、实现期复核"的方式（清单需要维护，属新增簿记）。
3. **`bugfix_modes` 是否按 §4.3 拆分**（拆分后 provider 验证在 B 层 SKIP，而非现在的 WARN）。
4. **已知固有盲区（记录，不修）**：`desensitize` 以本机 `USER` 为参数，只能发现"本机身份"泄漏，无法发现其他机器的身份泄漏；属该检查的定义边界，不在本提案范围。
5. **文档与实现偏差（记录，随 B4 修）**：`tools/check.py` docstring 列 19 条，实际 33 条。

---

## Implementation Record (2026-10-30)

按用户任务（P112 实施授权）落地；仅实施、验证、记录，**未提交、未推送**。

### 1. 实际修改文件与目的

| 文件 | 目的 |
| --- | --- |
| `tools/check.py` | 新增 `--lane=a\|b\|all`（默认 all，裸调用等价）；docstring 由 19 条旧编号改为按 Lane 的 33 条清单 |
| `tools/checks/__init__.py` | `run_all(lane)` + 33 条 `(名称, {lane: 执行函数})` 归属表 + 每层统计（items/executed/failed/skipped/error/warning）+ 整层未执行提示 |
| `tools/checks/base.py` | `Checker.skips` 与 `skip(item, reason)`；`workspace_present()`（工作区形态单点判定，避免单目录误判） |
| `tools/checks/misc.py` | `check_path_audit(scope)`；`check_cli_tests(selection)` + `ENV_DEPENDENT_TEST_MODULES` + `_test_module_plan()`（新模块默认 A、陈旧声明 ERROR） |
| `tools/checks/issue_pointers.py` | 拆 `check_issue_pointers_repo` / `_reachability`；`leg` 贯穿 `_scan_field`/`_judge_record`；无工作区时只跳可达性部分 |
| `tools/checks/bugfix_modes.py` | 拆 `check_bugfix_modes_providers`（provider 解析移出仓库腿） |
| `tools/checks/secret_scan.py` | `git ls-files` 不可用 → `secret_scan[coverage]` SKIP（扫描本体不变） |
| `tools/path-audit.py` | 新增 `--scope=repo\|cross-root\|all`（默认 all = 既有行为）；跨根判定 = 顶层目录不在仓库内 |
| `config/maintenance.yaml` | 病灶 A：3 处机器本地 metrics 固定路径改为「本机 metrics 快照 + 时间」，结论与检索线索保留，YAML 结构不变 |
| `tools/README.md` | `check.py` 条目由「10 checks」改为 33 条 + Lane/SKIP 语义 |
| `cli/tests/test_check_lanes.py`（新增） | 23 例：注册表完整性、Lane 选择、SKIP 语义、cli_tests 模块计划、issue_pointers 两腿、path-audit 三档 scope、argparse 兼容 |
| `cli/tests/test_issue_pointers.py` | 真实注册表断言改为仓库腿 + 「可达性腿干净或 SKIP」；wiring 断言适配新注册形态 |
| `cli/tests/test_secret_scan.py` | 覆盖断言腿在 git 不可用时 `skipTest` |
| `cli/tests/test_pre_commit_gate.py`、`test_memory_drafts_exemption.py` | 3 例 git 依赖用例在无 `.git` 环境 `skipUnless` |

### 2. Lane A/B 最终分类（33 条）

- **Lane A（33 条全部有 A 腿）**：A 纯 29 条 + 需 `git` 的 2 条（`secret_scan`、`protected_paths`，`git` 不可用时其对应腿 SKIP/既有 WARN）+ 4 条混合检查的仓库腿。
- **Lane B（4 条腿）**：`cli_tests[runtime]`、`path_audit[cross-root]`、`bugfix_modes[providers]`、`issue_pointers[reachability]`。

### 3. 混合检查拆分结果

| 条目 | A 腿 | B 腿 |
| --- | --- | --- |
| `issue_pointers` | 解析、字段完整性、covered/uncovered 计数、根帧书写违例 | 指针目标可达性（`logs/`/`projects/`/worktrees/提交），无工作区 → SKIP |
| `path_audit` | 仓库内引用（`./`、`../`、退役布局、reports 链接） | 跨根引用（顶层目录不在仓库内），无工作区 → SKIP |
| `bugfix_modes` | 配置结构、阶段引用、占位符、`mr` 阶段依赖 | `extensions/` 中的 parser / mr.provider 解析与契约，缺 `extensions/` → SKIP |
| `cli_tests` | 磁盘上全部测试模块 − 显式环境依赖清单（新模块默认 A） | 声明清单 10 个模块；依赖 = `extensions/` + 工作区形态，缺失 → SKIP |

`cli_tests` 的 B 清单（10）：`test_capability_matrix`、`test_d2_6_integration`、`test_gate_runner`、`test_gate_runner_cli`、`test_gate_runner_faults`、`test_machine_calls`、`test_n5_single_result`、`test_prompt_contract`、`test_skip_semantics`、`test_source_scope`。
**证据**：干净副本全量单测的失败模块集合与本清单**严格相等**（10 = 10，无多余、无遗漏）；清单中的陈旧/拼错模块名会被 `_test_module_plan()` 判 ERROR。

### 4. SKIP 语义与输出示例

SKIP 进入独立桶，不计 error/warning/PASS；每条给出缺失依赖；每层给 executed/failed/skipped；汇总行带 skipped 计数；整层未执行有专门提示。

```text
[INFO] lane=a: items=33 executed=32 failed=0 skipped=1 error=0 warning=3
[INFO] lane=b: items=4 executed=0 failed=0 skipped=4 error=0 warning=0
[INFO] lane=b: nothing executed (all dependencies absent)
  [SKIP] secret_scan[coverage]: git unavailable (git ls-files failed) — tracked-set coverage unverifiable; scan fell back to filesystem walk
  [SKIP] cli_tests[runtime]: runtime test environment absent under /tmp/arc (missing extensions/, projects/ or workspaces/)
  [SKIP] path-audit[cross-root]: workspace absent under /tmp/arc (looked for workspaces/, or projects/ + repositories/)
  [SKIP] bugfix_modes[providers]: extensions/ unavailable (run extensions-init to provision)
  [SKIP] issue_pointers[reachability]: workspace roots absent under /tmp/arc (looked for projects, workspaces, repositories)
PASS: 0 error(s), 3 warning(s), 5 skipped
```

### 5. 两处实体问题

| 问题 | 结果 |
| --- | --- |
| A `config/maintenance.yaml` | 3 处固定路径已改述（`资格考 5/5（本机 metrics 快照，<时间>）`）；YAML 仍可解析、条目未删；`path-audit` 不再报 broken；未扩大 `path-audit` 白名单 |
| B `secret_scan` | `git` 不可用时 `secret_scan[coverage]` SKIP（不伪装 PASS、不判 FAIL）；`git` 可用时覆盖断言不变（`>200` 跟踪文件 + 3 个代表文件，机器上 34 例全过、0 skip）；`findings()` 扫描逻辑未改 |

### 6. 测试与双环境验证证据

| 环境 | 命令 | 结果 |
| --- | --- | --- |
| 完整工作区 | `--lane=a` | `items=33 executed=33 failed=0 skipped=0 error=0 warning=2` → PASS |
| 完整工作区 | `--lane=b` | `items=4 executed=4 skipped=0 error=0` → PASS |
| 完整工作区 | `--lane=all` / 裸调用 | A+B 分别统计，`PASS: 0 error(s), 2 warning(s), 0 skipped`（两者输出一致） |
| 干净 clone（工作树快照 + 新 git 仓） | `--lane=a` | **`error=0`，33/33 executed**（核心不变量达成） |
| 干净 clone | `--lane=all` | A 层 0 error；B 层 4/4 SKIP + "nothing executed" + `4 skipped` |
| `git archive`（无 `.git`） | `--lane=a` | `0 error`，`1 skipped`（`secret_scan[coverage]`），`protected-paths` 既有 WARN |
| `git archive` | `--lane=all` | `0 error`，`5 skipped`，SKIP 原因逐条可见，无伪 PASS |
| 无效参数 | `--lane=z` | exit **2** |
| 全量单测 | `python3 -m unittest discover -s cli/tests` | **1487 OK**（1463 基线 + 23 新增 lane 测试 + 1 新增可达性测试） |
| 门禁 | `tools/check.py` / `repo-lint` | PASS（2 warning，均既有）/ 199 baseline、new 0 |

### 7. 与原提案的偏差及原因

1. **B 模块清单 13 → 10**：`test_issue_pointers` 与两个 `test_path_audit_*` 在腿拆分 / 病灶 A 修好后已可在干净副本通过，故归 A；按"以实际证据为准"收窄，并在实测中验证清单与失败集合严格相等。
2. **`path_audit` 拆分实现为 `--scope` 参数**（提案只写"拆分职责"）：默认 `all` 保持既有行为，check 侧按 Lane 传 `repo` / `cross-root`。
3. **新增 `base.workspace_present()`**（提案未列）：首版用"任一运行时目录存在"判定，实测被 `/tmp/logs` 误判为有工作区（B 腿误执行），改为"`workspaces/` 或 `projects/` + `repositories/`"并单点复用。
4. **`secret_scan` 的 SKIP 落在两处**：check 侧的 `coverage` 腿 + 3 个 git 依赖测试的 `skipUnless`（提案只写检查侧）；理由：干净副本下 A 层必须 0 error，测试同样不得假红。
5. **`cli_tests[runtime]` 依赖守卫**（提案未定具体判据）：取 `extensions/` + 工作区形态；缺失即整腿 SKIP。

### 8. 未完成事项与后续建议

- `--lane=b` 在**真实缺 extensions 的机器**上未实测（只有干净副本的模拟），建议在一台无 `extensions/` 的机器上补一次。
- 本提案明确排除的三项仍开放：`unverifiable` 精确断言/归因、并发共享注册表、`Checker` 全面重构——建议另行立案。
- `desensitize` 的本机身份盲区属定义边界，未改。

### 9. 补充验收：真实缺 `extensions/` 场景（2026-10-31，**模拟环境**）

真实缺 `extensions/` 的机器暂不可得，按"允许隔离模拟、但必须标注"执行；两套隔离环境均由工作树快照构建，**不是真机**。

**模拟 A（单变量）**：`ws_root` 的 `logs/ metrics/ projects/ repositories/ workspaces/` 全部 symlink 到真实目录（历史完整 clone，`d2e6a35` 可验证），**唯独不提供 `extensions/`**。

| 命令 | 结果 |
| --- | --- |
| `--lane=a` | `items=33 executed=33 failed=0 skipped=0 error=0 warning=2` → **PASS**（A 层与 `extensions/` 无关，未因缺目录降级） |
| `--lane=b` | `items=4 executed=2 failed=0 skipped=2 error=0` → PASS；**执行**：`path_audit[cross-root]`、`issue_pointers[reachability]`；**SKIP**：`cli_tests[runtime]`（`missing extensions/`）、`bugfix_modes[providers]`（`extensions/ unavailable`） |

结论：缺 `extensions/` 时只跳依赖它的两条腿，其余运行时职责照常执行且零错误；SKIP 原因指名缺失目录。

**模拟 B（无关目录误判）**：`ws_root` 只有 `logs/`、`metrics/`，无 `projects/`、`repositories/`、`workspaces/`。

| 检查 | 结果 |
| --- | --- |
| `--lane=b` | `executed=0 skipped=4`，四腿全部 SKIP + `nothing executed (all dependencies absent)`，`PASS: 0 error(s), 0 warning(s), 4 skipped` |
| `workspace_present()` | `/tmp/p112-unrelated` → **False**；`/tmp/p112-sim` → True；真实工作区 → True |

结论：无关目录（`/tmp/logs` 这类）不再被误判为工作区。

**模拟过程中发现并修复的两处（均为可移植性问题，非分层缺陷）**：

1. `cli/tests/test_dev_setup_audit.py::test_baseline` 断言"本机参考语料"的 9 个工作区；在工作区根存在但语料不同的是**不适用**而非失败 → 增加语料存在性守卫（四条参考 id 全不在时 `skipTest`），同一语料下数字漂移仍 FAIL。
2. `cli/tests/test_issue_pointers.py::test_reachability_leg_is_clean_or_skipped` 把 `unverifiable=4` 钉死；该计数随机器工作区内容变化（属 P112 明确排除的"诊断计数断言"项），导致 A 层无法跨机移植 → 改为"计数被报出且为整数"，真实门禁仍是 `errors == []`。

### 10. 检查范围语义收口（2026-10-31）：Lane A/B → Repository / Environment

**定稿语义**（依赖分类，**不是**执行阶段，也**不是**质量等级；`environment` 不代表重要性更低）：

| scope | 定义 |
| --- | --- |
| `repo` | 检查结果依赖仓库可携带、可复现的内容，以及明确声明的基础工具条件 |
| `environment` | 检查结果依赖仓库之外的运行环境、工作区资源或机器状态 |
| `all` | 两类都执行（默认） |

是否依赖 `git` 等工具**不单独决定**分类；分类依据是检查的实际职责与依赖边界。33 条 Repository 检查与 4 条 Environment 职责腿的归属**未变**（本次仅命名收口）。

**新旧命名映射**

| 旧 | 新 | 说明 |
| --- | --- | --- |
| `--lane=a` | `--scope=repo` | 保留 `--lane` 兼容别名（a→repo） |
| `--lane=b` | `--scope=environment` | 兼容别名（b→environment） |
| `--lane=all` / 裸调用 | `--scope=all` / 裸调用 | 默认行为不变 |
| 内部腿键 `"a"` / `"b"` | `"repo"` / `"environment"` | `_entries()` 的 legs 键与 `run_all` 统计键 |
| 输出 `[INFO] lane=x:` | `[INFO] scope=x:` | `nothing executed` 行同步 |
| `LANES = ("a","b","all")` | `SCOPES = ("repo","environment","all")` + `LEGACY_LANE_ALIASES` | `run_all(scope=...)`；别名在入口归一 |

**CLI 兼容处理**：`--scope` 为主参数；`--lane` 保留为兼容别名；两者置于 `argparse` 互斥组——同时给出 → **exit 2**；非法取值 → exit 2（与既有错误契约一致）；默认 `all`。

**未改变**：33/4 分类、各检查判据、SKIP/ERROR/WARNING/PASS 语义、退出码、汇总行格式（仅前缀由 lane 改 scope）。

**验证**（全部本轮实跑）：

| 环境 | 命令 | 结果 |
| --- | --- | --- |
| 本机 | `--scope=repo` | `items=33 executed=33 error=0 warning=2` → PASS |
| 本机 | `--scope=environment` | `items=4 executed=4 error=0` → PASS |
| 本机 | `--scope=all` / 裸调用 / `--lane=all` | 三者输出一致（A+B 分别统计） |
| 本机 | `--lane=a` / `--lane=b` | 与 `--scope=repo` / `--scope=environment` 逐字一致 |
| 干净 clone | `--scope=repo` | `33/33 executed`，**0 error**（核心不变量保持） |
| 干净 clone | `--scope=all` | repo 0 error；environment 4/4 SKIP + `nothing executed` + `4 skipped` |
| `git archive` | `--scope=repo` | 0 error，1 skipped（`secret_scan[coverage]`） |
| `git archive` | `--scope=all` | 0 error，5 skipped |
| 全量单测 | `unittest discover` | **1490 OK**（1487 + 3 个兼容/互斥用例） |
| 门禁 | `tools/check.py` / `repo-lint` | PASS(2w) / 199 baseline new=0 |

**偏差说明**：任务目标接口写的是 `aic check --scope=...`；当前仓库**没有** `aic check` 子命令，P112 边界亦禁止"引入第二套检查入口"，故实现落在等价入口 `python3 tools/check.py --scope=...`，未新增子命令。

**术语残留（有意保留）**：SKIP 标签中的腿名 `cli_tests[runtime]`、`path-audit[cross-root]`、`bugfix_modes[providers]`、`issue_pointers[reachability]`、`secret_scan[coverage]` 描述的是**子职责**，不是旧 Lane 术语，故未改。
