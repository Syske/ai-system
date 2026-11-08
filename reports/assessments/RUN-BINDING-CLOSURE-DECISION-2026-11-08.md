# Run-Binding 收尾判定记录 — 2026-11-08

| Field | Value |
|---|---|
| 类型 | 收尾判定记录（**只读汇总**；非新审查、非测试重跑、非正式验收） |
| 日期 | 2026-11-08 |
| 依据 | 本会话已有事实；`reports/assessments/STAGE0-RUN-BINDING-REVIEW-RESULT-2026-11-06.md`（定点读取其结论头）；已知 43 项测试记录；已知 DSH 历史会话 `session-e71fb12d-53ff-4301-8721-8173d64fac86` / `session-1df9c2b6-4e9e-47c9-b507-6719c5e58fd8` / `session-6a980ee9-ae90-4019-8065-b0bfe901176a` |
| 仓库基线 | 记录起草时 HEAD `7ef05a9`（`main`）、无 stash、单 worktree；登记时运行状态见 §6 |
| 范围约束 | 不提交、不推送、不修改五个实现文件、不运行测试、不清理 `temp/reviewer-probe/`；不做全仓扫描 |
| 归属 | **未确认**（见 §5） |

## 0. 结论（先行）

- Run-Binding 的**代码形态**已形成并随 commit `6be3891` 提交（B1–B4 + Gate 重复记录拒绝），但**尚未获得一次针对该实现的独立复核确认**，故**未完成最终验收**。
- 此前唯一一份针对 Run-Binding 的独立静态审查判定 **改判 FAIL**，依据是 **B1–B4 四条放行链**；但该审查基线为**旧实现**（HEAD `f942c7d1`，seed=run_id），**不是**当前工作树。
- 安全定位（与内嵌文档一致）：**防误用 / 陈旧结果重放**；**不**抵御本机文件读/写者；**不**提供真实性保证。

## 1. 已确认实现项（仅"代码已提交"，非"已验证有效"）

| 项 | 当前实现（已提交 `6be3891`） | 证据 |
|---|---|---|
| **B1** seed / run_id 解耦 | `run_id` 为公开可抄录值（uuid4 hex[:16]）；`seed` 为每 run 私有随机秘密（`secrets.token_hex(16)`）；token 由 seed 派生，seed 不入题面、不由 run_id 推导 | `tools/maintenance-exam.py`（工作树 diff）：`new_run_id` / `write_run_identity` / `start` / `run` |
| **B2** E2 精确匹配 + fail-closed | `answers_bound_to_run` 取**完全相等**（非交集，注释标 "2026-11-07 加固，闭合 B2"）；绑定不成立 → `binding_ok=False`、`passed=False`、`REJECTED` | 同上：`answers_bound_to_run` / `finish` / `run` |
| **B3** 旧标识重放限制（缓解，非完全防御） | `_fixture_consistent(root, seed)` 拒绝"自写 `run-id.json` 却无匹配 fixture"（`fixture-missing`）；旧 `run-id.json` 因 seed 每 run 新生成而不复用于本轮 | 同上：`_fixture_consistent` / `finish` |
| **B4** 移除生产入口 `--run-id` | 生产 CLI 不再暴露 `--run-id`；仅模块私有 `_run_id`/`_seed` 供测试注入 | 同上：`run()` 注释 "移除 B4 钩子" |
| **Gate** 重复记录拒绝 | `maintain-report.py` 门禁要求**唯一**绑定记录；同 run 多于一条（歧义）/ 不匹配 / 指纹不可验 → 拒绝，不回退历史通过记录 | `skills/repository-maintainer/workflow.md` / `tools/README.md`（工作树 diff） |

> 上表只证明"防护代码/文档在工作树中存在"，**不**等于"已重新验证其抗攻击有效"；本轮未做任何攻击复现或代码评审。

## 2. 测试记录（已有 43 项；不是本轮重跑）

- 已知存在一份 **43 项**测试记录（来源：会话已知记录）。
- **本轮未运行测试、未复验其通过/失败结果**；仅登记"该 43 项记录存在"，不据此断言当前工作树全绿。

## 3. 独立静态审查结论与未验证风险

**独立静态审查结论**（`reports/assessments/STAGE0-RUN-BINDING-REVIEW-RESULT-2026-11-06.md:18-22`）：**改判 FAIL**（依交接件 §6 口径），实测 **B1–B4** 四条到 `exam_gate(...) -> ok=True` 的完整放行链。其审查基线为 HEAD `f942c7d1`、`tools/maintenance-exam.py` sha `324a1b81…`——即**旧实现（seed=run_id）**，非当前工作树。

**因此**：该 FAIL **不**等于"当前工作树仍 FAIL"，亦**不**构成"当前工作树已修复"的验收——当前工作树的 B1–B4 改动**意图**闭合上述放行链，但**尚无新的独立复核确认**。

**未验证风险（本轮均未验证）：**
1. **并发 / TOCTOU**：`start()` 落盘 `run-id.json` 与 `finish()` 校验之间若被并发改写，行为未验证。
2. **完整旧运行目录复制 / 本机写者伪造**：若整目录（含 fixture 与对应 seed 的 `run-id.json`）被复制或由本机写者构造，`_fixture_consistent` 与 seed 机制**不提供**防护；属已知边界，未验证且无完整防线。
3. **同秒记录覆盖**：同一 `run_id` 同秒多次 `finish` 可能同名覆盖（`write_result` 以秒 + `run_id[:8]` 命名）；属**已知可靠性限制**，当前不扩大实现范围。

## 4. 安全边界（与实现内文档一致）

- `seed` **保存在运行目录的 `run-id.json`**；能读取运行目录的执行者**可据此重建答案**（明文答案 token 不直接写入持久文件，但不足以对可读目录者保密）。
- 机制**仅约束正常执行流程、防误用与陈旧结果重放**；**不**抵御本机文件读/写者；**不**提供真实性保证。
- 同秒记录覆盖属已知可靠性限制。

## 5. 来源归属：未确认

- 只能确认：Run-Binding 相关主要修改（`tools/maintenance-exam.py` / `tools/maintain-report.py` / `cli/tests/test_maintenance_exam.py` 等）**在本会话开始前已存在于工作树**（未提交）。
- **不能**归属到具体实施者，也**不**构成本轮正式验收。
- 已知 DSH 历史会话 id：`session-e71fb12d-53ff-4301-8721-8173d64fac86`、`session-1df9c2b6-4e9e-47c9-b507-6719c5e58fd8`、`session-6a980ee9-ae90-4019-8065-b0bfe901176a`——仅作**已知历史引用**，**未**据此推断作者或验收结论。

## 6. 提交状态与范围

- **已提交并推送**：commit `6be38919856532260cd4234e93188f13b209ac58` 已推送至 `origin/main`，本地 HEAD 与远程同步（均为 `6be3891`）。
- 五个 Run-Binding 文件**已提交**（随 commit `6be3891`）；当前仅本 closure 报告在本次登记前为**未跟踪**（本次登记后即纳入提交）：
  `cli/tests/test_maintenance_exam.py`、`skills/repository-maintainer/workflow.md`、`tools/README.md`、`tools/maintain-report.py`、`tools/maintenance-exam.py`。
- `tools/maintenance-exam.py` 指纹：会话开始 `746387aa…`（mtime 2026-11-07 23:32:26）→ 同一会话早前仅对 docstring 第 8–11 行做安全口径文字修正后 `82bc4628…`（mtime 2026-11-08 00:02:07）；属**文档措辞**变更，非逻辑变更。
- `temp/reviewer-probe/`（`probe_binding.py`，mtime 2026-11-07 23:46:06）**未清理、未触碰**。
- 本记录为**新建文件**，已登记 `reports/README.md`「评估与评审报告」表（本次提交一并登记）。

## 7. 明确声明

1. 本记录是**只读汇总**，不是新审查、不是测试重跑、不是正式验收。
2. 未把"代码存在"当作"已验证有效"；§3 的 FAIL 仅针对**旧实现**基线。
3. 未核查/未补猜的事项均标注为"未验证/未确认"；不编造报告路径或验收结论。
