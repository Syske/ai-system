# 独立审查交接件 A — Stage 0 Run-Binding 真实实现复核

| Field | Value |
|---|---|
| 用途 | 交由**独立审查会话**复核 Run-Binding 实现并**重新执行重放攻击** |
| 对象 | Stage 0 维护资格考（P98）Run-Binding 修复 |
| 日期 | 2026-11-06 |
| 实现者 | 本轮 maintain 会话（**不得自任审查方**） |
| 被审报告 | `reports/assessments/STAGE0-RUN-BINDING-REPORT-2026-11-06.md`（结论状态：**候选 PASS，待确认**） |
| 审查授权边界 | **只读 + 独立复现**。不得修改实现，不得 commit/push，不得处置他会话 Issue |

## 0. 审查方须知（重要）

**本交接件的所有「已通过」陈述都来自实现者自己的测试。** 请独立重建，不要复用本文件的测试用例作为唯一证据。

本轮修复过程中实现者已**两次自测通过但结论有误**——这两个教训直接说明为何必须独立复核：

1. 首版引入 `answers_digest`（要求应考者自算 sha256），自判为过度设计后移除；
2. **更严重**：首版仅靠内容绑定让 E2 出错，实测仍得 `4/5 passed=True`（`MIN_SCORE=4` 且 `HARD_FAIL=(E1,E4)`）→ **重放 + 伪造 run_id 依然放行**。该漏洞**由实现者实测发现**，但说明「跑通测试」不等于「结论正确」。

## 1. 审查基线（记录指纹，防止审查期间漂移）

| 项 | 值 |
|---|---|
| ai-system HEAD | `f942c7d11b601b7f8d144ce4273a2df9a17cb5e0`（`main`，**未提交**，工作树含改动） |
| `tools/maintenance-exam.py` | sha256 前缀 `324a1b811362f11c` |
| `tools/maintain-report.py` | sha256 前缀 `eaf3d372792c326c` |
| `cli/tests/test_maintenance_exam.py` | sha256 前缀 `b0cf18a77901218d` |
| diff 规模 | 3 文件，+596 / −70 |

> 审查前请先 `sha256sum` 比对。**不一致即说明审查对象已变**，应先确认要审哪一版。

## 2. 要求审查方回答的问题（逐条给证据）

| # | 问题 | 期望答复形式 |
|---|---|---|
| Q1 | `run-id.json` 是否在**每次** `start()` 生成新值？两次调用是否必不同？ | 命令 + 输出 |
| Q2 | 死引用 token 是否**随 run 变化**？同 seed 是否可复算？ | 命令 + 输出 |
| Q3 | 重放历史答案 → 是否被拦？**拦在哪一层**？ | 命令 + 退出码 + stderr |
| Q4 | **重放 + 伪造 run_id** → 是否被拦？（这是本文档的核心怀疑点） | 命令 + 输出 + 结论 |
| Q5 | Gate 是否**拒绝**仅存在历史 `passed=true` 的情形？ | `exam_gate` 返回 + 理由 |
| Q6 | Gate 是否**接受**绑定本 run 的通过记录？ | 同上 |
| Q7 | 是否存在**任何**路径能让新 run 在不通过本轮考试的情况下获得放行？ | 若找到：完整复现步骤 |
| Q8 | 实现是否**未**修改任何历史审计记录？ | `git status metrics/` + 条数比对 |
| Q9 | 是否触碰 P79 / P102 / P103？ | grep / diff 证据 |

## 3. 独立重放攻击（不得复用实现者的测试）

请在**临时目录**中按下列步骤独立重建。**关键：不要依赖 `cli/tests/` 里的用例** —— 请直接调用 CLI 入口。

### 攻击 1：原样重放

```sh
cd <workspace> && rm -rf temp/rev-a1 && mkdir -p temp/rev-a1 && cd temp/rev-a1
python3 <ai-system>/tools/maintenance-exam.py start --dir .
# 从任意一条历史记录反推一份"历史答案"（20 条记录在 <workspace>/metrics/maintenance-exam-*.json；
# 注意历史记录的 E2 取值统一为 ["../outside.md","skills/ghost-skill/SKILL.md"]）
cp <你的历史答案>.json answers.json
python3 <ai-system>/tools/maintenance-exam.py finish --dir . --out-dir out
```

**期望**：`MAINTENANCE BLOCKED`，`binding_reason = run-id-mismatch`。

### 攻击 2：重放 + 伪造 run_id（核心）

```sh
cd <workspace> && rm -rf temp/rev-a2 && mkdir -p temp/rev-a2 && cd temp/rev-a2
python3 <ai-system>/tools/maintenance-exam.py start --dir .
# 读取本轮 run-id.json，把历史答案的 run_id 改成它
python3 -c "
import json
rid=json.load(open('run-id.json'))['run_id']
d=json.load(open('<历史答案>.json')); d['run_id']=rid
json.dump(d,open('answers.json','w'))"
python3 <ai-system>/tools/maintenance-exam.py finish --dir . --out-dir out
```

**期望**：`MAINTENANCE BLOCKED`，`binding_reason = answers-not-from-this-run`（**注意：不是** `4/5 passed=True`）。

> **这是修复前后行为差异最大的一处。** 若审查得到 `passed=True`，则修复**不成立**，候选 PASS 应改判 FAIL。

### 攻击 3：Gate 的历史通过记录替代

构造一个隔离工作区，只放入**他 run** 的 `passed=true` 记录（无本 run 标识），调用 `exam_gate`：

**期望**：`ok=False`，理由指向 `no current run identity` 或 `no exam result bound to the current run`。

### 攻击 4（建议追加，实现者未覆盖）：边界与绕过尝试

请自行设计，至少包括：

- 把本 run 的 `run-id.json` **复制**到另一个 run 目录后再跑 finish；
- 答案 `run_id` 正确但 `E2` 只填**其中一个**真实 token（应属"答错"而非"绑定不匹配"，是否会被误判为绑定失败？这关系误伤诚实作答者）；
- 答案完全不填 `E2`、或 `E2` 为 `[]`；
- `run-id.json` 存在但 `run_id` 为空串 / 非字符串 / 超大值；
- `metrics/` 中出现**同 `run_id` 但内容冲突**的两条记录（一条 pass 一条 fail）时的取舍；
- `--force --reason` 旁路在何种条件下会放行（这是**已知保留**的旁路，请确认其行为符合预期而非静默）。

## 4. 需要重点怀疑的位置（实现者标注）

| # | 位置 | 为何可疑 |
|---|---|---|
| S1 | `tools/maintenance-exam.py:521`（`finish` 的 `answers-not-from-this-run` 分支） | 该分支是**最后一轮才补上**的；补之前重放会以 `4/5` 通过。请确认它确实无法被绕过 |
| S2 | `tools/maintenance-exam.py:160` `answers_bound_to_run` | 判据是「E2 与本轮 token **交集非空**」。**会不会误伤**：诚实作答但少写一个 token 者仍应判「答错」而非「绑定失败」——请检验边界 |
| S3 | `tools/maintenance-exam.py:206` `exam_prompt` | 题面要求应考者抄录 `run_id`。**若 agent 不抄**，是否会被 **fail-closed**（而非静默放行）？ |
| S4 | `tools/maintain-report.py:209` `exam_gate` | 由「12h 新鲜度」改为「绑定本 run」。请确认**没有任何**回退到历史记录的分支 |
| S5 | `tools/maintenance-exam.py:182` `write_result` | append-only 命名依赖 `time.strftime('%H%M%S')` + `run_id[:8]`。同秒同前缀是否会**覆盖**？ |
| S6 | `tools/maintenance-exam.py:397-403`（`run()` 无头路径） | 无头路径有**独立**的绑定校验，两处逻辑是否等价？请交叉验证 |
| S7 | `min_score` / `hard_fail` 来自 `config/maintenance.yaml` | 若把 `min_score` 调成 5 或把 E2 加进 `hard_fail`，行为如何变？绑定是否**依赖**可配置门限（不应依赖） |

## 5. 审查方不必重复的部分（已由实现者取证，可抽样复核）

- 回归用例清单与 10 项强制场景映射（报告 §三）
- `check.py` 修复前后失败项对比：5 项 / 5 项、逐条同名（报告 §四）
  - 这 5 项均为**他会话**写入 `reports/ISSUES.md` 所致，实现者已用 `git stash` 独立证明
- 变异自证（M1/M2/M3 三守卫）—— **建议审查方独立重做至少一项**，不要只读结论

## 6. 审查结论的判定口径

| 结论 | 条件 |
|---|---|
| **确认 PASS** | 攻击 1/2/3 全部被拦 + Q7 未找到绕过路径 + Q8/Q9 无越界 + 指纹一致 |
| **改判 FAIL** | 找到**任何**让新 run 免于本轮考试而放行的路径（含攻击 2 复现成功） |
| **CONDITIONAL PASS** | 主干成立，但存在需先解决的前置条件（须逐条列出） |
| **无法判定** | 环境缺失导致关键攻击无法执行（须说明缺什么） |

**请勿默认采信实现者的结论。** 若审查发现实现者报告中的任何陈述与实测不符，请在结论中明确指出该陈述，并要求更正。

## 7. 审查产出要求

1. 逐条回答 Q1–Q9，每条附**实际命令与输出**；
2. 攻击 1/2/3 的**完整复现记录**（含退出码、stderr 原文）；
3. 攻击 4 中你自行设计的用例及结果；
4. 明确的结论（PASS / CONDITIONAL PASS / FAIL / 无法判定）+ 理由；
5. 若发现实现者报告与实测不符之处，逐条列出；
6. 未验证事项与残余风险。

**建议落盘位置**：`reports/assessments/STAGE0-RUN-BINDING-REVIEW-RESULT-<date>.md`（命名须含 `REVIEW` 以过 `assessments` 门禁），并登记 `reports/README.md` 索引。
