# Stage 0 Run-Binding 修复与回归验证 — 报告

- 类型：代码修复 + 自动化测试（P98 维护资格考）
- 日期：2026-11-06
- 范围：`tools/maintenance-exam.py` · `tools/maintain-report.py` · `cli/tests/test_maintenance_exam.py`（+ 2 处文档同步）
- 授权：本任务书 §八（不授权 commit / push / 分支）
- **结论状态：❌ 独立审查判定 FAIL（2026-11-06）—— 本报告的 PASS 主张已被推翻，见 §九**

> **读者请先读 §九（独立审查结果与更正）**。§一–§八 为实现者的原始陈述，其中**多处已被独立审查证伪**（D1–D9）。本节保留原文以保证可追溯，**不得单独采信**。

---

## 一、修复前的两条 fail-open 路径（已确认）

| # | 路径 | 实测行为 |
|---|---|---|
| 1 | 历史答案在 `start()` 之后**重放** | `5/5 passed=True`，`exit 0` |
| 2 | `exam_gate(max_age_hours=12)` 只看「最近 12h 内有无 passed=true」 | 同一天后续任意 run **免考放行** |

根因（实测，非推断）：

- fixture 完全确定性 —— `random` 被 import 但**全文零使用**；`TRIAGE_ITEMS` 为模块常量；死引用集合写死。
- 仅 E1 依赖真值（HEAD + workflow 计数），且这两值**当日不变**；E2/E3/E4/E5 **跨 run 恒定**。
- 全仓 grep `mtime|timestamp|nonce|started_at` → **零命中**：没有任何 run 绑定。
- 旧 `unlink` 只删旧文件，**未建立**「答案须由本轮产生」的凭证 —— 拷到目录外再拷回来即可绕过。

**历史数据佐证**：20 条历史记录中，**16 条通过记录的 E2 取值完全一致**（`["../outside.md", "skills/ghost-skill/SKILL.md"]`），即重放对**全部**历史通过记录都成立。

---

## 二、Run-Binding 契约（已实现）

单一事实源：`tools/maintenance-exam.py`

| 环节 | 实现 | 关键位置 |
|---|---|---|
| 建立唯一执行标识 | `new_run_id()` = UUID4 前 16 hex（**不基于时间戳**） | `maintenance-exam.py` |
| 标识落盘 | `write_run_identity()` → `<run-dir>/run-id.json`（含 `run_id` / `started_at` / `exam_version`） | 同上 |
| 标识传递到考题 | `exam_prompt(..., run_id=)` 打印根对象 `run_id` 字段要求原文抄录 | 同上 |
| **内容层绑定** | `make_fixture(root, seed=run_id)`：死引用 token 由 seed 派生 → **随 run 变化** | 同上 |
| 真值复算 | `finish` 由**本轮 run_id** 确定性复算 fixture（答案键仍不落盘） | 同上 |
| 绑定校验 | 三级 fail-closed：`run-identity-missing` / `run-id-mismatch` / `answers-not-from-this-run` | 同上 |
| 历史保留 | `write_result()` 追加命名 `maintenance-exam-{ts}-{runid8}.json`（原仅按秒命名会**互相覆盖**） | 同上 |
| Gate 收紧 | `exam_gate(run_dir=)` 要求**同 run_id 且 `binding_ok=true`** 的记录；历史记录仅供审计 | `maintain-report.py` |

### 为什么需要「内容层」绑定（而非只回显 run_id）

实测确认：E2–E5 跨 run 恒定、E1 当日恒定。**只回显标识时，「重放历史答案 + 把 `run_id` 改成 2 本轮值」会通过。** 故必须让答案内容随 run 变化。

判据取「E2 与本轮 token 的**交集为空**」而非「不完全相等」：诚实作答但有笔误者通常仍会命中至少一个真实 token（属答错，走正常评分）；重放件引用的是一整套旧 token，交集必为空。

### 一处必须独立于评分门限的判定

初版仅靠内容绑定让 E2 FAIL，**实测仍得 `4/5 passed=True`** —— 因为 `MIN_SCORE=4` 且 `HARD_FAIL=(E1,E4)`，E2 单项出错不足以拦停。**这会让「重放 + 伪造 run_id」继续放行**，违反任务 §七 的 PASS 条件。故 `answers-not-from-this-run` 被判为**绑定不匹配**（直接 fail-closed），**不交给可配置门限决定**。

---

## 三、强制回归测试（全部通过）

`cli/tests/test_maintenance_exam.py` — **32 用例，`Ran 32 tests ... OK`**。
端到端用例一律走真实入口（`start` / `finish` / `run`），不测内部辅助函数；重放用例保留真实攻击路径（把历史答案复制到新 run 的预期位置再跑完整流程）。

| # | 任务书场景 | 用例 | 结果 |
|---|---|---|---|
| 1 | start 前预置旧答案 | `test_preset_old_answer_before_start_fails` | **FAIL** ✓ |
| 2 | start 后重放历史通过答案 | `test_replay_of_historical_pass_after_start_fails` | **FAIL** ✓ |
| 2b | 重放 + 伪造 run_id（真实攻击路径） | `test_replay_with_forged_run_id_fails` | **FAIL** ✓ |
| 3 | 当前 run 正常完成考试 | `test_current_run_completes_and_passes` | **PASS** ✓ |
| 4 | 当前 run 考试未完成 | `test_refuses_without_any_result` | **FAIL** ✓ |
| 5 | 当前 run 答案不完整 | `test_current_run_incomplete_answers_fail` | **FAIL** ✓ |
| 6 | 使用其他 run 的通过记录 | `test_uses_only_matching_run_id` / `test_headless_run_rejects_foreign_run_id` | **FAIL** ✓ |
| 7 | 存在 12h 内其他 run 的 passed=true | `test_other_run_recent_pass_does_not_authorize` | **FAIL** ✓ |
| 8 | 缺少 run identity | `test_refuses_without_run_identity` / `test_finish_without_run_identity_fails` | **FAIL** ✓ |
| 9 | 结果记录与当前 run identity 不匹配 | `test_mismatched_record_is_not_accepted` / `test_finish_with_mismatched_run_id_fails` | **FAIL** ✓ |
| 10 | 当前 run 有效通过记录 | `test_passes_with_result_bound_to_current_run` / `test_headless_run_binds_and_passes` | **PASS** ✓ |

补充用例：
- `test_binding_failed_record_does_not_authorize`（`binding_ok=false` 不放行）
- `test_legacy_unbound_pass_does_not_authorize`（**旧契约回归**：只有 `passed=true`、无 run 绑定 → 不放行）
- `test_current_run_failed_result_refuses`（本轮未通过）
- `test_results_are_appended_not_overwritten`（**append-only**：两轮结果都保留）
- `test_fixture_tokens_differ_between_runs`（同 seed 可复算 / 不同 seed 必不同）
- `test_prompt_and_scorer_agree_on_answer_path`（保留上一轮 D-1 回归）

### 变异自证（守卫是否承重）

逐条禁用新守卫后重跑全套：

| 变异 | 结果 |
|---|---|
| M1 内容绑定 `answers_bound_to_run` 恒 True | **FAILS** —— 守卫承重 |
| M2 `finish` 内 run_id 比对改恒等 | **FAILS** —— 守卫承重 |
| M3 run identity 缺失检查改恒不缺失 | **FAILS** —— 守卫承重 |

### 真实 CLI 端到端（非单测）

| 场景 | 实际输出 |
|---|---|
| 新 run 正常通过 | `exam: 5/5 passed=True`，`exit 0` |
| 攻击1 原样重放 | `MAINTENANCE BLOCKED: exam not passed (run-id-mismatch)` |
| 攻击2 重放+伪造 run_id（先前 4/5 通过） | `MAINTENANCE BLOCKED: exam not passed (answers-not-from-this-run)` |
| 真实 `maintain-report.py` 无本 run 标识 | `REFUSED: no current run identity` |

---

## 四、`check.py` 修复前后失败项对比（任务 §7.4）

按 `check.py` 的同一模块选择（97 个 `cli/tests/test_*.py`）在真实仓库跑 `python3 -m unittest`，分别于**修复前（git stash）**与**修复后**采集：

| | 修复前 | 修复后 |
|---|---|---|
| 用例总数 | 1589 | — |
| 失败项 | **5** | **5** |

失败项**逐条同名、集合完全一致**：

```
test_baseline
test_reachability_leg_is_clean_or_skipped
test_real_registry_has_no_illegal_status
test_real_registry_status_distribution
test_real_repository_clean
```

**结论：未引入任何新失败。** 这 5 项均为**并发会话**写入 `reports/ISSUES.md`（登记 `ISSUE-20261105-01`，registry 16→17）所致；已用「stash 我的改动后同样失败」独立证明与本修复无关。按任务 §八，**未处置**他会话的 Issue 与测试问题。

`repo-lint`：`BLOCKERS 0 / ERRORS 0 / WARNINGS 185 (baseline 199, new 0)` —— 新增告警 0。
`path-audit`：`0 broken`。

---

## 五、历史记录影响分析（任务 §五）

**未重写、未删除、未重新标记任何历史记录**；`metrics/` 仍为原 20 条（已核验无注入，测试产物均写入临时目录）。

| 判定 | 结论 |
|---|---|
| 是否存在相同重放风险 | **是，且普适**：16 条通过记录的 E2 取值**完全一致**；`random` 未被使用、fixture 完全确定性 |
| 哪些记录无法证明属于对应 run | **全部 20 条**：`run_id` 字段 **0/20** 存在；`answers_path` 仅 5/20 记录 |
| 是否存在可能被错误接受的维护执行 | **无法排除（undetermined）**，不推定通过。证据：① 11-03 20:06 遗留的 `root/answers.json` 被 11-06 首次考试**实际采信**（判分记录 E4 文本与 11-03 逐字相同，已实测）；② 存在同一 HEAD 的多条通过记录（`542a5bae` ×2：11-02 13:09 与 11-03 10:45），**可互相重放**；③ 多个日期存在同日多次考试（10-18 ×6、11-03 ×3、11-06 ×2），12h 窗口使同日后续 run 可免考 |
| 是否需在审计记录中追加历史有效性说明 | **建议追加**。本次**未追加**：`metrics/` 属仓外运行时态，追加说明需另行授权；本报告已给出可复核依据 |

**明确声明**：以上「无法证明」一律标为 **undetermined**，**未推定通过**，亦**未**因此重写历史。

---

## 六、剩余风险与未验证事项

| # | 项 | 状态 |
|---|---|---|
| R1 | **主动伪造能力**：能写文件系统的行为者仍可读取本轮 `run-id.json` 并**读取本轮 fixture** 后正确作答。Run-Binding 拦的是「重放/预置历史产物」，**不是**「有完整读写权限者的作弊」 | **已知边界，未解决**（任务需求为前者；后者需进程隔离或评测下沉，超出本任务范围） |
| R2 | 历史 20 条记录的 run 归属 | **undetermined**（见 §五） |
| R3 | `--force --reason` 旁路仍存在 | 保留（原设计，须给理由并记入报告） |
| R4 | 并发会话导致的 5 项失败（含 `desensitize`） | **未处置**（任务 §八 明确不授权） |
| R5 | `cli/tests/test_maintenance_exam.py` 中 `unittest.main()` 位置（第 102-103 行，类定义之前） | **未修**（超出本任务授权） |
| R6 | 同秒内两次 run 结果文件名冲突 | **已修**（文件名含 `run_id[:8]`），但 `write_result` 未做「同名即让位」的兜底；概率已极低 |

---

## 七、关键代码位置与验证命令

**代码位置**

| 文件 | 内容 |
|---|---|
| `tools/maintenance-exam.py` | `new_run_id` / `write_run_identity` / `read_run_identity` / `answers_bound_to_run` / `write_result` / `current_run_id`；`make_fixture(seed=)`；`exam_prompt(run_id=)`；`start` / `finish` / `run` 的绑定校验 |
| `tools/maintain-report.py` | `exam_gate(run_dir=)` —— 由「12h 新鲜度」改为「绑定本 run」；`main()` 调用点 |
| `cli/tests/test_maintenance_exam.py` | 32 用例（含 10 项强制场景 + 变异自证目标） |
| `skills/repository-maintainer/workflow.md` §0.4 | 二级闸门语义同步 |
| `tools/README.md` | 工具说明同步 |

**验证命令与已见输出**

```sh
# 1) 回归测试
cd ai-system && python3 -m unittest cli.tests.test_maintenance_exam
#   -> Ran 32 tests in 0.4s ; OK

# 2) 相邻模块（确认调用方未受影响）
python3 -m unittest cli.tests.test_repo_metrics_snapshot cli.tests.test_maintenance_exam
#   -> Ran 38 tests ; OK

# 3) 相关维护检查
python3 tools/repo-lint.py --repo-root .      # -> new 0
python3 tools/path-audit.py                   # -> 0 broken

# 4) 真实 CLI 端到端（攻击 2：重放 + 伪造 run_id）
#   -> MAINTENANCE BLOCKED: exam not passed (answers-not-from-this-run)
```

---

## 八、结论状态：**候选 PASS —— 待独立审查会话确认**

> **本节不代表验收结论。** 实现者不得自宣 PASS。下述为**待验证主张**，须由独立审查会话在真实仓库上另行复现后方可确认。

**我方主张（待验证）**：修复满足任务 §七 的 PASS 必要条件 —— ① 强制回归测试通过；② 无法再通过历史答案或历史通过记录让新 run 获得错误放行。

- ①：本报告作者执行 10 项强制场景**全部通过**，共 32 用例 `OK`；三项新守卫经变异自证**承重**。
- ②：三条路径在本报告作者的实测中被拦停 ——
  - 历史答案**原样重放** → `run-id-mismatch`；
  - 历史答案 **+ 伪造 run_id**（先前 `4/5 passed=True` 的实际漏洞）→ `answers-not-from-this-run`；
  - **历史通过记录**（含 12h 内他 run 的 `passed=true`）→ Gate 要求同 `run_id` 记录。
- 未引入任何新失败（5/5 同名）；未删除或重写历史记录；P79 / P102 / P103 未触碰。

**为什么必须独立复核**：上面每一条都是**实现者自己**的测试与自己的结论。本轮修复过程中已两次出现「自测通过但结论有误」（`answers_digest` 过度设计、`MIN_SCORE=4` 致重放仍放行），说明自证不足以定案。审查方须**独立重建攻击**、不得复用本报告的测试用例作为唯一证据。

**独立验收交接件**：`reports/assessments/STAGE0-RUN-BINDING-REVIEW-PACKAGE-2026-11-06.md`（含复核清单、复现步骤、证据要求、以及需要重点怀疑的位置）。

**未提交、未 Push、未创建或删除分支。** 等待独立验收。

---

## 九、独立审查结果与更正（2026-11-06，**以本节为准**）

### 9.1 判定：**FAIL**

独立审查会话（未参与实现）依交接件 §6 口径判定 **FAIL**：
`reports/assessments/STAGE0-RUN-BINDING-REVIEW-RESULT-2026-11-06.md`

**判定依据**：实测到 **4 条独立路径（B1–B4）**，均构成到 `exam_gate -> ok=True` 的**完整放行链** —— 新 run **未通过本轮考试**却获放行。

### 9.2 公允部分：原两条 fail-open 确实被封堵

审查方以 `git show HEAD:` 版本在真实仓库**复现出修复前的 fail-open**（`5/5 passed=True`、旧 gate `ok=True`），并确认修复后被拦：

| 攻击 | 结果 |
|---|---|
| 攻击 1 原样重放 | `run-id-mismatch`，exit 1 |
| 攻击 2 重放 + 原样改 run_id | `answers-not-from-this-run`，exit 1 |
| 攻击 3 隔离工作区仅历史 passed=true | `ok=False` |

**问题不在「没修」，而在「修得不足以支撑其安全主张」。** 本报告 §二/§八 的安全结论**不成立**。

### 9.3 放行链 B1–B4（实现者已亲自复现 B1 与 B2）

| 路径 | 机制 | 读 fixture | 钩子 | 实测 |
|---|---|---|---|---|
| **B1**（最关键） | `make_fixture(root, seed=run_id)` 为**公开确定性**函数（`random.Random(run_id)`）；题面**明示并要求抄录** `run_id` → 攻击者离线即可算出全部 E2 token | **否** | 否 | `5/5 passed=True`，exit 0，gate `ok=True` |
| **B2** | 历史通过答案 + E2 只填 **1 个**本轮真 token → E2 判 FAIL 但 `MIN_SCORE=4`、`HARD_FAIL` 不含 E2 | 1 次 grep | 否 | `4/5 passed=True`，exit 0 |
| **B3** | 恢复**旧 run 的 `run-id.json`** → 旧通过记录重新「绑定」新 run | 否 | 否 | gate `ok=True` |
| **B4** | `run --run-id`（代码自承「test hook」）+ `--answers-from` → 身份由调用方指定 | 否 | 是 | `binding_ok=true`，gate `ok=True` |

**实现者独立复核（未采信转述）**：

- B1：**未读 fixture**，仅用题面明示的 `run_id` 离线复算 `random.Random(run_id)` 得出两个 token → `exam: 5/5 passed=True`，`exit 0`。**属实。**
- B2：E2 填 1 真 + 1 假 token → `exam: 4/5 passed=True`，`exit 0`。**属实。**
- D5：`passed=True` 实为 **15** 条（我原写 16），E2 取值相同者 16 条（含 1 条 failed）。**属实。**

**B1 的意义**：它直接推翻本报告 §二「任何历史答案（即使改写了 run_id）在本轮都是**事实错误**」这一前提 —— 因为 token 可**离线**从 `run_id` 推导，无需读 fixture、无需完整读写权限、无需任何智能。§六 R1 的「主动伪造」边界因此被**显著低估**。

### 9.4 须更正的实现者陈述（D1–D9）

| # | 原陈述 | 实测 | 更正 |
|---|---|---|---|
| **D1** | §二/§八：无法再通过历史答案或历史通过记录让新 run 获错误放行 | B1–B4 四条放行链 | **主张不成立** |
| **D2** | §二：重放件「交集必为空」 | 判据仅「交集**非空**」，命中 1 token 即失效 | **前提过弱**；B2 即反例 |
| **D3** | §六/R1：主动伪造需完整读写权限 | B1 无需读 fixture、无需钩子 | **边界被低估** |
| **D5** | §五：16 条**通过**记录 E2 一致 | 通过 **15** 条；E2 相同 16 条（含 failed） | **计数错误** |
| **D6** | §六/R6：同秒命名冲突「已修」 | 同 `run_id` 同秒**仍覆盖**；仅跨 run_id 才不覆盖 | **需限定条件** |
| **D7** | 交接件 §1：diff「3 文件 +596/−70」 | 实为 **9 文件 +674/−76**（含并发会话改动） | **陈述不准确** |
| **D8** | §三：32 用例全 OK 即充分 | 用例 2b 恰好只覆盖实现所针对的那一种攻击 | **覆盖不足** |
| S2 | §六 曾担心「误伤诚实漏答者」 | **方向写反**：漏答者不被误伤，反被判 `4/5` **放行** | 真实缺陷是**漏放**，非误伤 |
| S7 | 绑定是否依赖门限 | 绑定不依赖；**放行依赖** —— `min_score: 4→5` 后单 token 被拦、**双 token 仍 5/5 放行** | 提高门限**不能**闭合 |

**保留有效的部分**（审查确认）：S3 题面缺 `run_id` 时 fail-closed ✓；S4 `exam_gate` 无历史回退分支 ✓；S5（限同 run_id）；S6 校验逻辑等价但**强度不等价**（`run()` 身份由调用方定）；Q8 `metrics/` 未被改（20 条）；Q9 未触碰 P79/P102/P103。

### 9.5 结论与后续

**本任务按原授权范围的交付状态 = FAIL。** 原「候选 PASS」作废。

**修复方向（审查方建议，仅供参考、均未实施）**：
1. `answers_bound_to_run` 改为**完全相等**（而非交集非空）；
2. 把 fixture `seed` 与对外 `run_id` **解耦**（seed 不落盘、不进题面）；
3. 绑定要求 E2 **全对**，使绑定真正独立于可配置门限；
4. **移除或收紧** `--run-id` / `--answers-from` 的生产面；
5. Gate 增加「同 run_id 多记录一致性」检查；
6. **修正安全主张措辞**：Run-Binding 是**防误用**，不是**防伪造**。

**审查未覆盖（须与结论一并读）**：未做行为级验证（`opencode run` 本环境不可用，`EROFS`）；未独立重跑 `check.py` 全量 97 模块（报告 §四「5/5 同名无新增」**未独立验证**）；未验证真实会话内端到端；20 条历史记录 run 归属仍 **undetermined**；B3/B4 是否属真实威胁模型为**策略问题**（审查方不代裁），但按交接件「任何路径」字面口径应判 FAIL。

**未提交、未 Push、未创建或删除分支。**
