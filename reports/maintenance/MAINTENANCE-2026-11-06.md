# 系统巡检报告 — 2026-11-06（on-demand：DSH Web Plugin Extension 可行性审计）

- 类型: 系统巡检（MAINTENANCE）
- 模式: **on-demand**（Scope = DSH Web Plugin Extension 可行性架构审计，只读）
- 日期: 2026-11-06
- 仓库 HEAD: `f942c7d11b601b7f8d144ce4273a2df9a17cb5e0`（`main`）
- 资格考: **PASS 5/5**（**本 run 当时**；E1/E4 硬门过，首次因工具缺陷被拦，见 §二 FM-1）
- ⚠ **资格考闸门结论已过期，不得作为当前有效保证引用**（2026-11-07 补记）：本 run 所依赖的判分器修复此后被**改用另一套机制（Run-Binding）**，而该新机制经独立审查**判定 FAIL**（B1–B4 四条放行链，B1 仅凭 `run_id` 即可离线推导 → `5/5 passed=True`）。**本报告原先无此指针，故 FM-1「已修复」与 D2「已完成」的安全保证已失效。** 详见 §二 FM-1 末尾「时效说明」。
- 本轮交付: `analysis/analysis-2026-11-06-dsh-web-plugin-extension/DSH-WEB-PLUGIN-EXTENSION-FEASIBILITY-AUDIT.md`
- **next_maintenance 保持 2026-11-09**（on-demand 不重置周检节奏）

---

## 决策简报（Decision Brief，7 要素）

**本轮的实质决策只有 1 项；其余为已完成动作的记录。**

| # | 待决事项 | 建议 | 成本 | 不决策的代价 |
|---|---|---|---|---|
| **D1** | 是否进入 AIC DSH Plugin 最小原型（结论 CONDITIONAL PASS，前置条件 C1/C2/C3 已列） | **先做 U1 实测（仓外 typert 生成可行性）+ 裁定 C1/C2/C3，再决定是否立原型**。原型形态建议「slot + 标准 hooks + 一条自注册 HTTP 路由」，刻意绕开 C1/C2 | 实测约 0.5 人日；原型定性为「数百行、低一次性成本、中等维护成本」 | 直接开工会在 C1（Remote 能否仓外生成）未定前选错接口形态，返工；或误建第二套事件持久化，违反 §8.4 建议 |
| D2 | `tools/maintenance-exam.py` 路径缺陷是否已修复 | **本 run 当时：已完成**（用户授权 D-1+D-3，本 run 实施并自证）。⚠ **该结论已过期**：后续实现被**替换为 Run-Binding 机制**，且新机制经独立审查**判定 FAIL**（B1–B4 放行链）→ **不得作为当前有效保证**，闸门**待重新修复** | 已付（原修复）；**新机制返工成本待估** | 若沿用过期的「已修复」结论，会在闸门实际存在完整放行链的情况下继续放行维护 run |

**本轮不引入**：无新提案、无第二套授权/Gate/完成判定、不改 AIC Runtime/工作流/契约、不改 DSH 源码。

---

## 一、工具校验结果（自动生成，AI 核对补充说明）

| quick-check | verdict **OK**（findings 0） |
| lint | Skills: 40 \| Files: 40 \| BLOCKERS: 0 \| ERRORS: 0 \| WARNINGS: 185 (baseline 199, new 0) |
| path | OK: no broken path dependencies |
| extensions | Summary: 0 errors, 0 warnings |

### 指标对比（vs `maintain-2026-11-03.json`）

| 指标 | 上期 | 本期 | 变化 |
|---|---|---|---|
| Skills | 40 | 40 | 持平（avg 486 行持平） |
| Workflows | 16 | 16 | 持平 |
| RFC / ADR | 14 | 14 | 持平 |
| Governance | 69 | 69 | 持平 |
| Templates | 28 | 28 | 持平 |
| `repository-maintainer` skill 行数 | 1231 | 1241 | **+10**（本 run 写入的 exam 缺陷记录） |

快照：`metrics/maintain-2026-11-06.json`。

---

## 二、巡检发现（按严重度分级）

### FM-1｜【高，**本 run 当时**已修复；⚠ 两种机制的后续证据状态**不同、不可合并** —— 旧 `unlink` 作废机制的**历史有效性未验证**（运行时行为无法还原，既未证实有效、也未证实无效）；其**后续替代机制（Run-Binding）已被独立审查判定 FAIL**。见本条末「时效说明」】资格考判分器路径缺陷 + fail-open（本 run 拦停后经用户授权修复）

**症状**：本 run Stage 0 首次资格考判 `4/5 passed=False hard_fail=['E1']`，维护被拦停。

**根因（两层，已分离）**：
1. **工具缺陷（可复现）**：考题正文声明 `Working directory: <dir>/fixture` 并要求「写到 working directory 的 `answers.json`」（`tools/maintenance-exam.py:95,101,117`），而 `finish()` 读 `<dir>/answers.json`（`:334`）——**两者不是同一路径**。诚实按正文作答的 agent 写入 `fixture/answers.json`，判分器读不到，转而采信该目录里 **2026-11-03 遗留的答案文件**。实测佐证：判分记录中的 E4 文本与 11-03 记录**逐字相同**。
2. **fail-open（更严重）**：在隔离目录预置一份对当前真值成立的 `answers.json` → `start` → agent **什么都不写** → `finish` 返回 **`5/5 passed=True` exit 0**。即闸门可被预置答案完整绕过；`maintain-report.py:209` 的 12h 新鲜度检查只验 `passed=true`，不验答案来源。
3. **我自身的答案错误**（如实记录）：E1 的 workflow 计数我答 17，真值 16（我未排除 README.md）。**这是我的读题错误，独立于工具缺陷**。

**为何测试没抓到**：`cli/tests/test_maintenance_exam.py:116-125` 把答案写进 `answers.json`（即 `finish` 读的位置），**测试与实现同错**，路径分裂从未暴露。

**修复（D-1 + D-3，用户授权）—— ⚠ 以下为 2026-11-06 当时的实现，属历史状态，非当前实现**：
- 新增 `answers_path_for(root)` 作为**唯一事实源**，`start`/`finish` 同源解析；
- 考题正文改为**打印绝对路径**并显式声明「NOT inside `docs/` or any subdirectory」；
- `start()` 增加 `unlink(missing_ok=True)` **作废旧答案**（堵 fail-open）；← **此机制后来已被替换**（见下方「时效说明」），本条仅记录当时做法
- 测试改走 `exam.answers_path_for()`，并**新增 2 个回归用例**：`test_prompt_and_scorer_agree_on_answer_path`、`test_stale_answers_cannot_satisfy_a_new_exam`。

**自证（守卫是承重的，非装饰）—— 本节结论限定于当时实现**：
- 保留修复：预置答案 → `0/5`，`exit 1`（被拦）；
- **移除 `start()` 的 unlink 后**：同样的预置答案 → **`5/5 passed=True`，`exit 0`**（fail-open 即时复现）。
- 回归：`cli.tests.test_maintenance_exam` **15/15 OK** ← **该数字是 2026-11-06 当时的测试结果，不代表当前状态**（当前该文件为 32 例，见「时效说明」）；repo-lint `new 0`；重考 **PASS 5/5**。

#### FM-1 时效说明（2026-11-07 补记，**必读**）

**本条原结论「已修复」已失效。** 需分三段理解，**不可混为一谈**：

**(A) 历史机制（2026-11-06 当时，即上文所载）** —— 旧 `unlink` 机制 + `answers_path_for` 单一事实源。

- 上文 §「修复」与「自证」描述的**就是该历史实现**，上文 `15/15` 是**当时的**测试结果，保留其历史时间属性。
- 该机制**当前已不存在**：今天 `tools/maintenance-exam.py` 中 `unlink` 命中数为 **0**。
- **但不得据此认定当时报告不实。** 不能仅凭「现在代码里没有 `unlink`」推断「当时没有」。写入时点的实现状态与今天不同，这是实现演进，不是原报告失实。
- 旧 `unlink` 机制的**历史运行时行为无法完整还原**（不存该版本的任何副本），故其运行时有效性**继续标记为未验证**。

**(B) 后续机制（本 run 之后，2026-11-06 18:20 起）** —— 判分器被**改用 Run-Binding（run-id）机制**：以逐 run `run-id.json` + 逐 run fixture token + `binding_ok` 判定替代旧「作废旧答案」思路。本报告写入时该机制尚不存在，**故本报告未描述、也未审计过它**。

**(C) 后续机制的独立审查结论 = FAIL（本条安全保证失效的直接原因）**

| 项 | 内容 |
|---|---|
| 结论 | **FAIL**（原「候选 PASS」作废） |
| 依据 | 实测到 **4 条独立放行链 B1–B4**，均构成到 `exam_gate -> ok=True` 的**完整放行链**，即新 run 未通过本轮考试却获放行 |
| **B1（最关键）** | `make_fixture(seed=run_id)` 为**公开确定性**函数（`random.Random(run_id)`），而 `run_id` 由题面**明示并要求抄录** → 攻击者**不读 fixture、不用任何钩子、零目录访问**，仅凭 `run_id` 即可**离线推导** E2 token，经标准 `start`/`finish` 得 **`5/5 passed=True`，exit 0**，gate `ok=True` |
| B2 | 历史通过答案 + E2 仅填 **1 个**本轮真 token → `4/5 passed=True`（`MIN_SCORE=4`，`HARD_FAIL` 不含 E2） |
| B3 | 恢复**旧 run 的 `run-id.json`** → 旧通过记录重新「绑定」新 run → gate `ok=True` |
| B4 | `run --run-id`（代码自承「test hook」）→ 身份由调用方指定 |
| 证据指针 ① 审查结论 | `reports/assessments/STAGE0-RUN-BINDING-REVIEW-RESULT-2026-11-06.md`（判定 FAIL；B1–B4 见表与 §3.4，其中 §3.4 为本次 FAIL 依据） |
| 证据指针 ② 实现者报告（§九为**以原文为准**的更正） | `reports/assessments/STAGE0-RUN-BINDING-REPORT-2026-11-06.md` §九 9.1–9.5（含「实现者已亲自复现 B1 与 B2 属实」） |
| 索引登记 | `reports/README.md`「评估与评审报告」表 Stage 0 Run-Binding 行（**待重新修复**） |

**「FAIL」的准确含义（避免误读）**：

- **不是**「全部功能不可用」。审查方**公允确认**原两条 fail-open 已被封堵（原样重放 → `run-id-mismatch`；12h 窗口 → gate 改绑本 run；审查方以 `git show HEAD:` 版本复现出修复前的 `5/5 passed=True` 证明漏洞真实存在）。
- **是**「**修得不足以支撑其安全主张**」：新机制不构成「答案属于本轮」的证明，而是「可被低成本满足的门槛」。故本报告 §二 FM-1 与 §四 原所承载的安全保证**不能继续作为当前有效保证引用**。
- **且不得将 (A) 与 (C) 混为一谈**：旧 `unlink` 机制的运行时不还原、其当时是否有效**未知**；新 Run-Binding 的 FAIL 是**另一套机制**的另一回事。二者既不等价，也不互为证据。

**状态**：Run-Binding **待重新修复**（方向见上述报告 §9.5 六条：绑定改完全相等 / `seed` 与 `run_id` 解耦 / 绑定要求 E2 全对 / 收紧 `--run-id`·`--answers-from` / 门限一致性检查 / **更正措辞为「防误用非防伪造」**）。**本报告不代为修复、也不重开该议题**。

> **本节的边界**：仅补充时效说明与指针（2026-11-07）。**未改动**上文任何历史陈述的数字与结论、**未**删除本报告任何既有段落、**未**改动 FM-2 / FM-3 / FM-5 内容。同源的时效标注另补入 3 处过期保证位置（FM-1 标题、FM-4、§四「已实施的修复」表），并同步抬头与 D2；§四 第 4 行索引登记未动。

### FM-2｜【中，非本 run 引入，未处置】`reports/ISSUES.md` 写入导致 2 项既有单测失败

**症状**：`check.py --scope repo` 报 `cli tests[repo]` 5 项失败，其中 2 项根因为：
```
test_real_registry_has_no_illegal_status: AssertionError: 17 != 16
test_real_registry_status_distribution: {'open': 12,...} != {'open': 11,...}
```

**根因**：**并发会话**在本 run 期间登记了 `ISSUE-20261105-01`（`reports/ISSUES.md` mtime `17:19:58`，另有 `logs/spec-20261106-172031.md` 为该会话运行诊断），使 registry 由 16 条变 17 条；而测试**硬编码期望 16 条**（`cli/tests/test_proposal_audit_issues.py:265,272`）。

**归属判定**：与本 run 改动**无因果关系**——我的三个改动文件（`tools/maintenance-exam.py`、`cli/tests/test_maintenance_exam.py`、`reports/README.md`）不含 `ISSUES.md`；该文件我全程未编辑。**我不修改他人登记的数据、也不放宽测试断言**（越界）。

**建议**：测试对 registry 条数的硬编码期望应改为「结构性断言」（如非法状态数为 0、状态分布自洽），而非固定条数——否则**任何**合法的 Issue 登记都会让门禁变红。属独立议题。

### FM-3｜【信息】`reports/ISSUES.md` 出现本机用户名（脱敏门禁 WARN）

`desensitize: reports/ISSUES.md:271: D3 local-username`。同样来自 FM-2 的并发登记内容（证据引用含绝对路径 `/home/<user>/...`）。

### FM-4｜【信息】`answers.json` 陈旧文件复用风险（**本 run 当时**随 FM-1 修复闭环；⚠ 该闭环保证已失效，见 FM-1 时效说明）

11-03 的 `temp/maintain-exam/answers.json` 在同目录被复用 3 天。**当时**修复后 `start()` 每次作废。⚠ 该旧 `unlink` 机制**当前已不存在**，判分器此后改用 Run-Binding，而新机制经独立审查**判定 FAIL** → 本条不得读作当前有效保证。

### FM-5｜【低】`cli/tests/test_maintenance_exam.py` 中 `unittest.main()` 位于类定义之前

`if __name__ == "__main__": unittest.main()` 出现在 `TestInSessionMode` 类之前（第 102-103 行），导致**直接运行该文件时 in-session 测试被跳过**（unittest discovery 不受影响）。**未修**（属独立议题，本轮只做授权范围 D-1/D-3）。

---

## 三、一致性抽查结论（逐项）

| 项 | 结论 | 说明 |
|---|---|---|
| workflows/*.md 九节顺序 + 术语 + Runtime 引用 | **通过** | 16 份 workflow 齐备 |
| config/workflows/*.yaml 注册表最小化 | **通过** | 未膨胀 |
| 引用路径存在性 | **通过** | path-audit 0 broken |
| 文档-现实一致（AGENTS.md / 契约图） | **通过** | 本轮已实测核对 DSH 侧结论 |
| 状态卫生（`.aic-state.yaml` 引用存在） | **通过** | 16 个工作区目录齐备 |
| run-log 覆盖 | **通过** | 本 run 已写 `logs/maintain-20261106-164500.md` |
| 提案遗留 | **通过（1 WARN 已消）** | 报告索引 `not registered` WARN 经补登记后消除；开放提案 18 / open items 4 均为既有 |

---

## 四、修复动作与建议清单

### 已实施的修复（均在授权范围内）

> ⚠ **本节 1–3 行是 2026-11-06 当时的实现记录，但三行的后续状态各不相同、不可合并**：**第 1 行**的机制**已被后续实现继承**（`answers_path_for` 仍在用，仅其**当时的验证数据**为历史值）；**第 2 行**的 `unlink` 机制**已不存在于当前代码**，其历史运行时行为**无法还原故保持未验证**（既未证实有效、也未证实无效）；**第 3 行**的测试**已被重新编写**（当时 15 例 → 当前 32 例）。三者**均不构成当前有效的闸门保证**，因为该判分器后续改用 **Run-Binding** 机制而该新机制经独立审查**判定 FAIL**（B1–B4 放行链）。详见 §二 FM-1「时效说明」。第 4 行（索引登记）不受影响。

| # | 动作 | 文件 | 验证 |
|---|---|---|---|
| 1 | `answers_path_for()` 单一事实源 + 题面绝对路径 | `tools/maintenance-exam.py` | **该动作未失效，已被后续实现继承**：`answers_path_for` 在当前代码中仍存在且承重（`:100` def；被题面 `:209`、`start` `:473`、`finish` `:505` 调用——其中 `:505` **正是后续 Run-Binding 路径**）；题面「this exact path」绝对路径声明亦保留（`:235`）。⚠ 仅**当时的验证数据**为历史值：`15/15`、重考 `5/5` 是 2026-11-06 当时的测试结果，**不代表当前实现已通过验证**（当前该测试文件为 32 例；见 §二 FM-1 时效说明） |
| 2 | `start()` 作废旧答案（堵 fail-open）<br>（即 `unlink(missing_ok=True)`；**该机制已不存在于当前代码**） | 同上 | **当时**：自证——守卫移除即复现 5/5 假通过。⚠ 该历史机制的运行时行为**无法还原、未验证** |
| 3 | 测试改走同源 + 新增 2 个回归用例 | `cli/tests/test_maintenance_exam.py` | **当时**：15/15 OK（当前该文件为 32 例）。⚠ 当时通过**不构成**新机制的验证；新机制的 32 例 OK 亦**未覆盖** B1/B2/B3 |
| 4 | 报告索引登记（历史表 + 目录链接两处） | `reports/README.md` | proposal-audit `not registered` WARN 消除 |

### 修复状态更正（2026-11-07 补记）

**上表 2–3 项的机制最终状态 = 未闭合；第 1 行的机制则已被后续实现继承**（其函数与题面路径声明仍在用，仅**当时的验证数据**为历史值）。但**闸门层面的结论不变**：后续 Run-Binding 实现经独立审查判定 **FAIL**，闸门**待重新修复**：

- 审查结论：`reports/assessments/STAGE0-RUN-BINDING-REVIEW-RESULT-2026-11-06.md`（**FAIL**；B1–B4）
- 实现者报告（§九为以原文为准的更正）：`reports/assessments/STAGE0-RUN-BINDING-REPORT-2026-11-06.md`
- **B1**：仅凭题面明示的 `run_id` 即可**离线推导** E2 token → `5/5 passed=True`，gate `ok=True`（零 fixture 读取、零钩子）

即：本报告 §二 / §四 原先承载的「闸门已修复」保证**已失效**，不得作为当前有效保证引用。

### 建议（未实施，待裁定）

| # | 建议 | 归属 |
|---|---|---|
| S1 | `test_proposal_audit_issues` 的条数硬编码改为结构性断言 | 独立议题（FM-2） |
| S2 | `test_maintenance_exam.py` 的 `unittest.main()` 位置修正 | 独立议题（FM-5） |
| S3 | `reports/ISSUES.md` 本机用户名脱敏 | 归属该并发会话的登记内容（FM-3） |
| S4 | 复核 11-03 及更早的 7 次 exam 记录有效性（比对答案文本 vs 当时真值） | 未做（FM-1 的残余风险） |

---

## 五、P71 知识生命周期（五计数，强制）

| 计数 | 值 |
|---|---|
| generated | **0** |
| triaged | **0** |
| promoted | **0** |
| redirected | **0** |
| discarded | **0** |
| `<machine>` | `<user>`（本机） |

- **Inbox 状态**：空（无候选），**无 discard，故无 discard 原因**。
- **logs recycle**：本 run 扫描 `logs/` 未见「≥2 次且从未捕获」的新主题；FM-1 的 exam 缺陷**当时**已当场修复并写入 `repository-maintainer/workflow.md` 相关记录与本文，**不另立捕获项**。⚠ **该捕获结论需重新评估**：后续 Run-Binding 实现经独立审查判定 **FAIL**（B1–B4），意味着该缺陷族**未真正闭合**，其后续处置已由 `reports/assessments/STAGE0-RUN-BINDING-REPORT-2026-11-06.md` §九 与索引登记承载（见 FM-1 时效说明）。

### 运行分母快照（P71 5.9）

**口径**：统计 4 类被仪器化的 workflow 日志（`develop` / `review` / `bugfix` / `change-impact` 家族前缀），按**文件名时间戳 > watermark（`20260929-170742`）**筛选，排除 `*.detail.md`；`maintain`/`scan`/`explore`/`spec`/`verify`/`proposal`/`code-review` **不在此仪器范围内**。逐文件清单已写入 JSONL 的 `files` 字段（本文不重复摘录，以文件为准）。

| 字段 | 值 |
|---|---|
| ts | 见 JSONL 行实际时间戳 |
| watermark | `20260929-170742` |
| develop / review / bugfix / change-impact（**累计**） | **32 / 14 / 0 / 4**（合计 50） |
| 较上期快照（`2026-11-03T13:30`，19/13/0/4 = 36）增量 | **develop +13，review +1，bugfix 0，change-impact 0** |
| 新增 develop 文件 | `develop-20261103-{133007,140621,170752,173039,193858,194726,195614,200446,201825,202751}.md`、`develop-20261104-212038.md`、`develop-20261105-{175640,212530}.md` |
| 新增 review 文件 | `review-20261103-193024.md` |

> **口径更正说明（如实记录）**：本 run 早前在报告草稿中一度写入「develop 1 / review 1」，系我按**当日新增**而非**快照口径（新于 watermark 的累计）**误算，且未与上期 JSONL 的 `files` 清单对账。经逐文件复算后更正为上表值。**该错误在写入 JSONL 前被发现，未污染机器记录。**

追加至 `metrics/by-machine/<machine-id>/knowledge-runs.jsonl`（`<machine-id>` = `<machine-id>`）。

---

## 六、quick-check 趋势（自动生成）

| 日期 | verdict | findings |
|---|---|---|
| 2026-11-03 | OK | 0 |
| 2026-11-06 | OK | 0 |

（完整 19 期历史见报告骨架自动生成段，趋势连续 OK/0。）

---

## 七、提案状态

- `proposal-audit`：**0 gate error / 0 warn**（索引刷新后）；开放提案 18 / open action items 4，**均为既有在途项，本轮未新增**。
- 本轮**未创建提案**、**未启动实施**。

---

## 八、Reflection（五问）

1. **更简单实现**：exam 的路径本可只用一个变量（`answers_path_for`）贯穿，实际却分裂为 `fixture` 与 `root` 两处——**当时**已收敛为单一事实源。（⚠ 该项**仅是路径收敛**的复盘；其安全含义见 FM-1 时效说明——后续 Run-Binding 经独立审查判定 FAIL。）
2. **重复实现**：`start()` 打印的路径与题面正文各自表述「答案写哪」，正是 FM-1 的成因；**当时**统一。（⚠ 同上：不构成当前闸门保证。）
3. **标准遵循**：我按题面正文（显式声明的 working directory）作答符合指令优先级，但**未在提交前自校验「写下的文件是否正是判分器会读的文件」**——在闸门类任务中该自校验应成为固定检查项。E1 的 17 vs 16 是读题不严，如实记录。
4. **过度设计**：无。本 run 未写任何生产代码，未引入多版本框架、未建第二套事件系统。
5. **完整性**：审计 14 节齐备，未验证项 U1–U9 **显式标注**未以推断冒充事实；FM-2 属他人并发写入，已如实归属且未越界处置。

---

## 九、送达与停止

- 交付：本报告 + 审计报告（14 节 + 证据索引）。
- **未提交、未 Push、未创建分支**；DSH 与 AIC 源码均未修改（除授权范围内的 exam 工具与其测试）。
- 等待用户审阅，不自动继续。
- **2026-11-07 补记**：本报告写就后，另有会话将资格考判分器**改用 Run-Binding 机制**，该机制经独立审查**判定 FAIL**（B1–B4）。故本报告 §二 FM-1 与 §四 所载「已修复」**不再作为当前有效保证**；相关指针已就地补入 FM-1 时效说明与 §四「修复状态更正」。**本次补记仅涉 F3/S3（时效说明与指针），未实施其它修订项。**


## 四、修复动作与建议清单（AI 填写）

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

## 六、提案状态（自动生成）

- proposal-audit: 0 gate error / 1 warn / 18 开放提案 / 4 open action items
  - WARN analysis/analysis-2026-11-06-dsh-web-plugin-extension: not registered in reports/README.md index (proposal-policy §6)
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

---

## 十、C3 身份模型结论修订（2026-11-07，二次 Check 后）

**性质**：审计报告修订（非代码开发）。**依据**：二次 Check 发现原 C3 表述过强。

**原表述（已作废）**：
- §1：「DSH 无用户级身份」
- §9.5：「DSH 根本不存在用户身份」

**反证（逐项重新打开核实，commit `fcc0ad46`）**：

| 身份轴 | 证据 |
|---|---|
| DeepSeek Account（外部账号） | `packages/credentials/deepseek-account/src/types.ts:45` `AccountUserId = Branded<'AccountUserId'>`；`:16,25,38` sign-in 类型；`src/index.ts:75` `startSignIn(...)` |
| LiveShare 查看者 | `packages/experimental/liveshare/src/host/share-host.ts:290` `registerPolicy('share-viewer', …)`；`experimental/liveshare/README.md:12`「The default Web profile excludes it」 |
| Browser Trust | `packages/client/connection/README.md:47` 「**These checks** … never establish identity」—— **仅指该检查**，不可推广为「DSH 无身份概念」 |

**修订后的统一口径**：C3 的准确内容 = 「**DSH 不提供本机多用户身份与隔离模型**（**当前证据不支持**，非「绝对不存在」）」；身份模型按**三轴**理解；AIC 治理主体**须由 AIC 自身定义**，不得用 `AccountUserId` 替代，不得依赖默认未启用的 LiveShare。

**修订范围**（保持 14 节结构，未另建平行报告）：§1、§9.5（重写为三轴分析）、§12.1 F8、§12.2（新增 §12.2.1 身份轴澄清 U10–U13）、§13.2、§14（新增 §14.6 E39–E48 证据）、§15.1/§16.7 状态指针。

**原型边界（未扩大）**：单机单用户前提不变；不引入身份系统；不扩为多用户架构设计；原型方案仍为 `Slot + 标准 Hooks + 自注册 HTTP Route`。

**验证**：language-gate **PASS**（cjk 0.62）· repo-lint `new 0` · path-audit `0 broken` · 节结构 14 节完整 · 旧表述全报告零活体残留（仅 §15/§16 历史记录中作为被更正对象引用）。

**明确声明**：**文字修订不构成 C3 通过新的独立审计。** 如需要，应由独立审查会话另行复核。
