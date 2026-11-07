# 独立复核结果 — MAINTENANCE-2026-11-06.md（维护报告一致性与时效性）

| Field | Value |
|---|---|
| 类型 | 独立复核（Review）—— **只读** + 独立重跑取证；除本结果文件与索引登记外未修改任何文件 |
| 日期 | 2026-11-07 |
| 被审对象 | `reports/maintenance/MAINTENANCE-2026-11-06.md`（285 行） |
| 被审报告指纹（复核前） | sha256 `a9c77ef703343d8aaf535b132eded0150249f2edad2b7ff5eecfe5d42b2d01f0` |
| 仓库基线 | HEAD `f942c7d11b601b7f8d144ce4273a2df9a17cb5e0`（`main`） |
| 被审实现指纹 | `tools/maintenance-exam.py` `324a1b811362f11c…`; `cli/tests/test_maintenance_exam.py` `b0cf18a77901218d…` |
| 审查方 | 独立复核会话（未参与该维护 run，也未参与 Run-Binding 实现） |
| 授权边界 | 只读复核；**未**修改被审报告、**未**修改 Run-Binding 实现、**未**修改 `check.py` / 测试 / `reports/ISSUES.md`、**未**删除原报告残留内容、**未**实施任何建议 |
| 临时产物 | `temp/mrrev/`（工作区 `temp/` 下自建 scratch，复核结束**已清理**）。**仓外唯一写入** = `metrics/quick-check-2026-11-07.json`（`quick-check.py` 的固有行为，见 §7） |

---

## 0. 结论（先行）

> ## **需修订**

**不是「不可采信」。** 本报告的核心机器数据（P71 五计数与分母、指标快照、门禁逐项结果、`.aic-state.yaml` 引用、FM-1 原始缺陷）经我逐项独立重跑**吻合**——其中 P71 分母 32/14/0/4 与"口径更正说明"尤其诚实（报告主动披露了自己早前的误算）。

判「需修订」的原因是三类**结构性缺陷**，而非结论不可靠：

1. **文档内自相矛盾**：同一文档对同一指标（`proposal-audit` 告警数）给出**两个不同值**，且同一节号出现两遍（F1）。
2. **必报门禁结论缺失**：该 run 的 `check.py` 整体判定为 **FAIL / 2 error**，报告从未给出该总判定（F2）。
3. **过期安全保证**（**最高优先级**，F3）：报告以 durable 记录的形式断言资格考闸门"已修复并自证"，而该修复此后被**独立审查改判 FAIL**；报告对此**零指针**。只读该报告的读者会得出"闸门已可靠"的错误结论。

---

## 1. 审查基线与方法

复核在 HEAD `f942c7d1` 上执行，未修改任何被审对象。方法上刻意**不复用报告自述或其作者当时使用的测试**，而是自己重跑门禁与工具、自己读源码、自己复现：

```sh
git -C ai-system rev-parse HEAD
sha256sum ai-system/reports/maintenance/MAINTENANCE-2026-11-06.md
python3 ai-system/tools/check.py --scope repo
python3 -m unittest cli.tests.test_maintenance_exam
python3 ai-system/tools/quick-check.py
python3 ai-system/tools/repo-lint.py --repo-root .
python3 ai-system/tools/path-audit.py
python3 ai-system/tools/proposal-audit.py
git -C ai-system show HEAD:tools/maintenance-exam.py
grep -c unlink ai-system/tools/maintenance-exam.py
```

**注意**：被审报告描述的是 **2026-11-06 当时的系统状态**，而 `tools/` 下的实现此后被**其它会话重写**（`tools/maintenance-exam.py` 与 `cli/tests/test_maintenance_exam.py` mtime 均为 `2026-11-06 18:20:10`，晚于报告正文）。因此下文严格区分两类陈述：

- **【时效性差异】** —— 报告写入时可能正确，今天已不再成立（实现被改写）。
- **【写入时即不准确】** —— 与代码或工具在该时点的行为相矛盾。

---

## 2. 经我独立重跑、判定为**准确**的项

| 报告陈述 | 我的复核方法 | 结果 |
|---|---|---|
| P71 运行分母 32 / 14 / 0 / 4（合计 50） | 读 `metrics/by-machine/<machine-id>/knowledge-runs.jsonl` 末行 | ✅ 逐字吻合；`files` 字段 50 条 |
| P71 五计数 0/0/0/0/0 | 同上 JSONL `counts` | ✅ 吻合；Inbox 空 |
| 报告主动披露的分母误算更正 | 读 `files` 清单复算 | ✅ 更正说明与实测一致 |
| 指标 Skills 40 / avg 486 / Workflows 16 / Governance 69 / Templates 28 / RFC·ADR 14 | 读 `metrics/maintain-2026-11-06.json` | ✅ 全部吻合 |
| `repository-maintainer` 上期 1231 → 本期 1241 | 读 11-02 / 11-03 / 11-06 三份快照 | ✅ 1231 / 1231 / 1241，`+10` 成立 |
| repo-lint `0 / 0 / 185（baseline 199, new 0）` | 重跑 `repo-lint.py` | ✅ 逐字吻合 |
| path-audit `0 broken` | 重跑 `path-audit.py` | ✅ 吻合 |
| quick-check `verdict OK / findings 0` | 重跑 `quick-check.py` | ✅ 吻合（`extensions 0/0` 亦吻合） |
| FM-1 原始缺陷（题面路径 vs 判分器路径分裂） | `git show HEAD:tools/maintenance-exam.py` 逐行核 | ✅ **缺陷真实存在**：`:101` / `:117` 称 "the working directory"、`:325` 打印 `root/answers.json` 且 `:334` 读 `root/answers.json`，而题面声明的工作目录为 `fixture/`——两者不同路径 |
| E4 文本与 11-03 记录逐字相同 | 比对 `metrics/maintenance-exam-20261106-163549.json` 与 11-03 记录 | ✅ 吻合（首考确为误采信陈旧答案） |
| 开放提案 18 / open items 4 | 重跑 `proposal-audit.py` | ✅ 吻合（18 个开放提案 + 4 条 open action items） |
| `.aic-state.yaml` 9 个项目引用均存在 | 逐个 `is_dir()` | ✅ 9/9 存在，无悬空 |
| `workspaces/` 16 个非归档目录 | 列举 + 排除 `archived` | ✅ 16 |
| FM-5（`unittest.main()` 位置问题） | 读文件 | ✅ 属实且**报告主动披露未修** |
| language-gate PASS（维护报告 cjk 0.48） | 重跑 `language-gate.py` | ✅ `PASS cjk_ratio=0.50`（0.48/0.50 属同量级，非实质差异） |

**结论**：报告的**机器采集面**可靠。缺陷集中在**文档组织、必报项完整性、以及时效性指针**三处。

---

## 3. 发现（F1–F8）

### F3【最高优先级】资格考闸门的"已修复"保证已过期，报告零指针指向后续 FAIL 审查

> 本条是本复核的核心发现。

**报告如何陈述**（写入时）：

| 位置 | 原文要点 |
|---|---|
| 头部 `:7` | `资格考: **PASS 5/5**` |
| `:20`（决策简报 D2） | "`tools/maintenance-exam.py` 路径缺陷是否已修复 → **已完成**（用户授权 D-1+D-3，本 run 实施并自证）" |
| `:61–65`（§二 FM-1 修复） | "新增 `answers_path_for(root)` 作为**唯一事实源** …… `start()` 增加 `unlink(missing_ok=True)` **作废旧答案**（堵 fail-open）" |
| `:67–70`（自证） | "**移除 `start()` 的 unlink 后**：同样的预置答案 → `5/5 passed=True`，`exit 0`（fail-open 即时复现）…… 回归 `15/15 OK`" |
| `:120–122`（§四 已实施修复表） | 动作 1/2/3 均标"已实施"，验证列写 `15/15 测试 OK` |
| `:96`（FM-5） | 明确"未修"，且本轮只做授权范围 D-1/D-3 |

**实际情况（两类，须分开）**：

**(a)【时效性差异】旧 `unlink` 路径已不存在，且已被换成另一套机制。**

```
grep -c unlink ai-system/tools/maintenance-exam.py               → 0
grep -c unlink ai-system/cli/tests/test_maintenance_exam.py      → 1（仅为 run_id_path_for(d).unlink()，测试自身动作）
python3 -m unittest cli.tests.test_maintenance_exam              → Ran 32 tests ... OK
```

当前实现里资格考的 fail-open 防线是**运行绑定（run-binding）**：`run-id.json` + `run_id_path_for` / `new_run_id` / `write_run_identity` / `read_run_identity` / `binding_ok`，而非报告所述的"作废旧答案"。`tools/maintenance-exam.py` mtime `2026-11-06 18:20:10`，`reports/assessments/STAGE0-RUN-BINDING-REPORT-2026-11-06.md` mtime `18:45`——即**报告 §九 声明"等待用户审阅，不自动继续"之后**，另有会话把该工具**重写为对偶机制**。

**因此必须按时间区分**：

| | 时期 | 防线形态 | 报告是否描述 |
|---|---|---|---|
| **旧机制** | 报告写作时（约 17:2x） | `answers_path_for` 单一事实源 + `start()` `unlink(missing_ok=True)` 作废旧答案 | 是（`:61–65`、`:120–122`） |
| **新机制** | 2026-11-06 18:20 起 | 运行绑定：`run-id.json` + 逐 run fixture token + `binding_ok` 闸门 | **否**（报告零提及） |

报告写的 `15/15` 与旧机制**内部自洽**（HEAD 版测试 13 例，`13 + 2` 新回归 = 15），因此该数字**不是**当时的错误陈述；但它对今天**不可复现**（测试已为 32 例）。这属时效性差异，不应读作"报告写了一个不实的数字"。

**(b)【写入时即不准确 —— 真正严重的一条】该修复此后被独立审查改判 FAIL，报告无任何指针。**

`reports/assessments/STAGE0-RUN-BINDING-REVIEW-RESULT-2026-11-06.md` 的判定为 **改判 FAIL**，依据是 4 条完整放行链 B1–B4。其中 **B1 是致命的**：`make_fixture(seed=run_id)` 为公开确定性函数，而 `run_id` 由题面明示要求抄录 → 攻击者可**离线**算出 E2 的 fixture token，从而在零 fixture 读取的情况下得到 `5/5 passed=True`。

而报告索引 `reports/README.md:234` 已如实登记该 FAIL 与"待重新修复"。

**我实测的指针缺失**：

```
grep -c "STAGE0-RUN-BINDING-REVIEW-RESULT" MAINTENANCE-2026-11-06.md  → 0
grep -c "ANALYSIS-EVIDENCE-REVIEW-RESULT"  MAINTENANCE-2026-11-06.md  → 0
grep -c "FAIL"                             MAINTENANCE-2026-11-06.md  → 0
```

**影响**：本报告是资格考闸门"修好了没有"的**唯一 durable 记录**。今天只读该报告的人，会得到"闸门缺陷已修复并已自证"的结论；而该结论**已被独立审查推翻**。这不是措辞问题，而是**以权威记录形式保留了过期安全保证**——属治理风险。

**该发现在本次复核授权范围内未被处置**（本任务明确禁止修改被审报告）。处置建议见 S3。

---

### F1【高】节号重复 + 同一文档对同一指标给出两个互相矛盾的值

报告存在**两套「四 / 五 / 六」节号**：

| 行 | 节标题 | 性质 |
|---|---|---|
| `:114` / `:136` / `:169` | 四、修复动作与建议清单 / 五、P71 知识生命周期 / 六、quick-check 趋势 | 人工填写版（正文） |
| `:204` / `:208` / `:232` | **四、修复动作与建议清单（AI 填写）** / **五、quick-check 趋势（自动生成）** / **六、提案状态（自动生成）** | **工具生成的空白骨架，被截留在 §九 之后** |

`reports/maintenance/MAINTENANCE-2026-11-06.md:204–260` 是 `tools/maintain-report.py` 在目标文件不存在时生成的骨架（`maintain-report.py:299–305`「exists, not overwriting」），其中 `:206` 的「## 四、修复动作与建议清单（AI 填写）」之下**完全空白**。

**矛盾点**——同一指标两个值：

| 位置 | 陈述 |
|---|---|
| `:180`（§七） | `proposal-audit`：**0 gate error / 0 warn**（索引刷新后） |
| `:234`（残留 §六） | `proposal-audit: **0 gate error / 1 warn** / 18 开放提案` |
| `:235`（残留 §六） | `- WARN analysis/analysis-2026-11-06-dsh-web-plugin-extension: not registered in reports/README.md index` |

**当前真值**（我重跑 `proposal-audit.py`）：`GATE ERRORS (0)` / `GATE WARNINGS (0)`，`not registered` 命中数 **0**。

即：`:234–235` 是**登记前**的旧输出，`:110` / `:123` 与 `:180` 描述的是**登记后**状态。读者无法从文档本身判断哪个是最终值。该残留段**早于** `:261` 起的 §十（2026-11-07 追加），故非 §十 引入。

---

### F2【高】该 run 的 `check.py` 门禁总判定为 **FAIL / 2 error**，报告从未给出

维护命令 `cli/commands/aic-maintain.md:40` 明确规定：**"Do not proceed to later steps until BLOCKER / ERROR are fixed (report only, do not fix on your own)"** —— 至少必须**报告**。

我重跑 `python3 tools/check.py --scope repo`：

```
[INFO] scope=repo: items=33 executed=31 failed=2 skipped=0 error=2 warning=2
  [FAIL] cli tests[repo] failed: ... Ran 1423 tests ... FAILED (failures=5)
  [FAIL] desensitize reports/ISSUES.md:271: D3 local-username
FAIL: 2 error(s), 2 warning(s), 0 skipped
```

报告对 `check.py` 的**全部**提及只有 §二 FM-2 的 `:74` 一句：

> `check.py --scope repo` 报 `cli tests[repo]` 5 项失败，其中 2 项根因为 …

`grep -c "error(s)"` 与 `grep -c "FAIL"` 在报告中均为 **0**。报告 §一（工具校验结果）的 4 行只列 quick-check / lint / path / extensions，**没有 check.py 行**，也没有任何地方给出"本轮门禁整体 FAIL"。

**影响**：报告读者无法得知该 run 的门禁是**红的**。这与 `:40` 的命令契约直接冲突。

（FM-2 已说明其中 2 项为他会话并发写入所致、未处置——**归属诚实**；问题在于**总判定缺失**，不在归属。）

---

### F4【中】命令要求的 4 项工具缺证据，其中 `maintain-delta --record` 确认未执行

`cli/commands/aic-maintain.md` 明列必跑项。我对报告全文逐个统计出现次数：

| 工具 | 命令中的规定 | 报告出现次数 |
|---|---|---|
| `repo-lint.py` | 必跑 | 有（§一 lint 行） |
| `repo-metrics.py --snapshot` | 必跑 | **0**（其产物以 §一「指标对比」表体现，快照 `metrics/maintain-2026-11-06.json` 存在，timestamp `2026-11-06T17:26:49`） |
| `prompt-metrics.py` | 必跑（P70 trend obs） | **0** |
| `context-audit.py --recent` | 必跑（P70 trend obs） | **0** |
| `path-audit.py` | 必跑 | 有（§一 path 行） |
| `maintain-delta.py --check` | 必跑 | **0** |
| `maintain-delta.py --record` | 命令 `:37` 注明 **after the full run** | **0** |

**`maintain-delta --record` 确认未执行**：

```
cat metrics/maintain-delta-state.json
{ "head": "1b7c9823e2191d5ee2eab7c516861f77f2ea738d",
  "date": "2026-11-03", "mode": "weekly" }
```

`date` 仍为 `2026-11-03`——**没有 2026-11-06 的记录**。这会让下一次巡检的 delta 基线停在 11-03，把本 run 之后的所有提交都算作"自 11-03 以来"，影响增量判定（属既有 B3 议题，见 `MAINTENANCE-2026-10-19.md` 待裁定项）。

**公允说明**：`prompt-metrics` 的 11-06 快照 `metrics/prompt-2026-11-06.json` mtime 为 `2026-11-06 22:56`，由**更晚的会话**产生，故报告写作时无从引用。此处判据是"报告是否如实说明未跑/未列"，而非"是否跑了"。

---

### F5【中】5 项测试失败中报告**只点名 3 项**，其中 1 项与 ISSUE 无关且完全未提及

我复现出全部 5 项失败（仓库腿 87 模块，`Ran 1423 tests ... FAILED (failures=5)`）并逐项归属：

| # | 失败用例 | 根因归属 | 报告是否提及 |
|---|---|---|---|
| 1 | `test_real_registry_has_no_illegal_status` | `ISSUE-20261105-01` 致 16→17 条 | ✅ `:76` |
| 2 | `test_real_registry_status_distribution` | 同上（`open` 11→12） | ✅ `:77` |
| 3 | `test_real_repository_clean`（desensitize） | 同上（`ISSUES.md:271` 用户名） | ✅ `:88`（FM-3） |
| 4 | `test_reachability_leg_is_clean_or_skipped` | **同上**（报错原文含 `issue-pointers ISSUE-20261105-01: path not found`） | ❌ 未提及 |
| 5 | `test_baseline`（`test_dev_setup_audit.py:245`，`AssertionError: 10 != 9 : in-scope 数变化需人工复核作用域规则`） | **无关**：`workspaces/` in-scope 9→10 | ❌ **完全未提及** |

第 5 项的根因（我实测复现）：`tools/dev-setup-audit.py:106–118` 的 in-scope 判据 = 「该工作区至少有一张任务卡」。新增的第 10 个工作区为 `workspaces/202612-api-v3-conversion/`，其 9 张任务卡 mtime 为 **2026-11-06 17:16–17:19**——即**落在本维护 run 的窗口内**（run-log `logs/maintain-20261106-164500.md` 与 `-173000.md`），由并发 `spec` 会话写入（`logs/spec-20261106-172031.md` 自述新增 9 张卡）。

**因此 F5 有两层问题**：

- 归因不完整：5 项失败中实际 **4 项同源于 `ISSUE-20261105-01`**，报告仅点名 2 项并把 desensitize 单列，**未指出第 4 项同源**。
- **漏报**：`test_baseline` 与 ISSUE **无因果关系**，是"本 run 窗口内的并发会话新增工作区"所致——恰属维护纪律中"并发会话归因"必须记录的一类，报告 §三 的"run-log 覆盖"一行未捕获。

---

### F6【中】决策简报不符合 7 要素契约

契约 `templates/prompts/decision-brief.md` 要求 7 个**具名**要素，其中 **Risks 与 Unverified 为强制项**（"MANDATORY；none 时显式写 'none'"）。报告标题写了「7 要素」（`:13`），实际内容（`:15–22`）只有：

- 一句"本轮的实质决策只有 1 项"
- 一张 2 行表（D1 / D2）
- 一句"本轮不引入"

**实测标签命中**：

```
Problem=0  Benefit=0  Risks=0  Recommendation=0  Trade-offs=0
Pending decisions=0  Unverified=0
```

对照同批报告，7 要素编号式（`1. **问题** … 7. **未核实**`）是既有惯例，且近期 5 份报告已采用：

| 报告 | 编号要素数 |
|---|---|
| `MAINTENANCE-2026-10-26.md` | 7 |
| `MAINTENANCE-2026-10-27-on-demand-gate-closure.md` | 7 |
| `MAINTENANCE-2026-11-02-on-demand-aic-mvp-phase0.md` | 7 |
| `MAINTENANCE-2026-11-03-on-demand-deepseek-source-research.md` | 7 |
| `MAINTENANCE-2026-11-03-warn-closure.md` | 7 |
| **`MAINTENANCE-2026-11-06.md`** | **0** |

**最实质的缺口是 Risks 与 Unverified**——尤其本 run 恰恰存在必须写入「未核实」的内容（见 §5），而报告未在简报层呈现。

---

### F7【中】机器标识在同一节内不一致；且该写法若提交会触犯脱敏门禁

| 位置 | 陈述（身份 token 已按门禁要求替换为占位符；原文逐字见该行） |
|---|---|
| `:145` | ``\| `<machine>` \|`` ← 值填的是**本机用户名**（`<user>`；非 JSONL 键） |
| `:165` | ``追加至 metrics/by-machine/<machine-id>/knowledge-runs.jsonl（<machine-id> = <machine-id>）`` ← 值填的是 JSONL 键 |

JSONL 实际 `machine` 字段与目录名均为 `<machine-id>`（其形态为 OS 默认主机名：`LAPTOP-` 前缀 + 5 位以上大写字母数字，即 `desensitize` D2 规则所覆盖的那一类）；`:145` 填的是**本机用户名**，与 JSONL 键不同。同一节（§五）对"机器"给出两个不同值。

> 注：上表刻意用 `<machine-id>` / `<user>` 占位代替原文字面值——被审报告 `:145` / `:165` 的字面值会使**本文件自身**触发同一门禁（本文件初稿即因此被 D2/D3 命中 3 处，已按门禁要求改写）。因此 F7 既是对被审报告的发现，也在本文件上被**就地验证**了一次。

**并且这是一个前瞻性门禁风险**：`tools/checks/desensitize.py:93–110` 的 D3 规则 = 匹配本机用户名。我对被审报告直接跑该检查：

```
reports/maintenance/MAINTENANCE-2026-11-06.md:145  D3 local-username
```

即：该报告**一旦提交**，脱敏门禁（`pre_commit_gate.py:215–218` 对暂存文件、`check.py` 对 tracked 文件）会报 error。参照 `MAINTENANCE-2026-10-29.md:369` 的既有写法（`<machine>` → `<machine-id>`，注明"本机真实值只留 per-run 诊断记录，不入仓"），本报告 `:145` 属**写法回退**。当前文件是未跟踪状态，故门禁暂未报出。

---

### F8【低】§三「文档-现实一致」的结论与所给证据对象错配

`:107`：

> | 文档-现实一致（AGENTS.md / 契约图） | **通过** | 本轮已实测核对 **DSH 侧结论** |

断言对象是 **AIC 的** `AGENTS.md` / 契约图，给出的理由却是"DSH 侧结论"——**对象错配**，该行不构成对其断言对象的证据。

**背景（提高该行标准的原因）**：同一批次的审计报告已自查出 5 处把 DSH **根** `AGENTS.md` 的内容误引为 `docs/AGENTS.md`。我在只读克隆中独立复核：

```
（在 DSH 克隆根）
grep -c storage AGENTS.md                 → 1     docs/AGENTS.md → 0
grep -c identity AGENTS.md                → 1     docs/AGENTS.md → 0
grep -c "Registrations are effects" AGENTS.md → 1  docs/AGENTS.md → 0
```

（`docs/AGENTS.md` 存在且被审计报告引用 5 次。）在该背景下，维护报告以"DSH 侧结论"作为 AIC 文档一致性的证据并判"通过"，**结论偏强**。按本复核能力范围，我**未**独立重跑 AIC `AGENTS.md`／契约图的逐条一致性核对，故对此行的处置仅为"证据错配"，不主张其结论为假。

---

## 4. 观察（提示，非缺陷）

1. **FM-5 属诚实披露**：报告明确写 `unittest.main()` 位置问题**未修**（`:96`），并说明原因是"本轮只做授权范围 D-1/D-3"。该缺陷至今仍在（`cli/tests/test_maintenance_exam.py:121` 的 `unittest.main()` 位于 `TestInSessionMode`（`:124`）之前）。**这是加分项**，非缺陷。
2. **§九「等待用户审阅，不自动继续」（`:201`）与后续会话实际继续不符**：报告之后（18:20 起）确有会话重写了该工具。这属**跨会话事实**，不是报告缺陷；但它是 F3 时间线的重要证据（旧机制 → 新机制的切换点）。
3. **报告主动记录自身误算**（`:163` 分母口径更正）——记录了错误、更正过程、以及"未污染机器记录"的边界。这是符合治理要求的做法，与 F1 的残留骨架形成对比（前者是受控的更正记录，后者是未清理的旧输出）。
4. `reports/README.md:234`（索引中 Stage 0 行）**已如实登记 FAIL**——索引层信息完整，缺口只在被审报告自身（F3）。

---

## 5. 未能核查事项（不得当作已核实）

1. **`check.py` 在 11-06 当时的失败集合**：无法还原。`tools/` 已在 18:20 被重写，我只能确认**今天的**失败集合（5 项）。报告写作时的 5 项是否与今天同集合，**未核实**。
2. **旧 `unlink` 机制在 11-06 17:2x 的运行时行为**：**不可还原**。HEAD 版无 `unlink`；当前工作树无 `unlink`；`tools/__pycache__/maintenance-exam.cpython-312.pyc`（mtime `18:20:51`）与其余备份副本（`temp/prew2-verify/`、`temp/a1a2-verify-clone/`、`outputs/maintain/261103-a1a2-uncommitted-backup/ai-system-full/`）**均无该版本**（全部为更早的、无 `unlink` 的版本）。故我**只能**确认"该机制今天不存在"，**不能**确认"它当时是否存在/是否有效"。
3. **报告 §四 的 `15/15`**：与旧机制内部自洽（HEAD 13 例 + 2 回归），但**今天不可复现**（32 例）。当时的真实测试数**未核实**。
4. **`maintain-delta --record` 是否曾执行后被覆盖**：状态文件只保留最终态（`2026-11-03`），无法区分"未执行"与"执行后被覆盖"。我按"未执行"报告，但严格说属**未核实**的两种可能。
5. **`repository-maintainer` 1231 基线是否为其上期真值**：我核到 11-02 与 11-03 两份快照均为 1231，故 1231 → 1241 的 +10 成立；但"11-06 报告所依据的上一期"是否即 11-03，只能由时序推断。
6. **AIC `AGENTS.md` / 契约图逐条一致性**（F8）：**未独立重跑**，仅判证据错配。
7. **`check.py` 全量 `--scope all` 的其他腿**（含运行时腿、环境腿）：本复核只跑 `--scope repo`。
8. **历史 exam 记录（11-06 之前 18 条）的有效性**：未复核其答案文本 vs 当时真值（报告 `:132` S4 亦自认"未做"）。**run 归属仍属 undetermined**。
9. **`reports/ISSUES.md` 与 `reports/PROPOSALS.md` 的并发改动内容质量**：本复核只做**归属判断**（确认非本维护 run 所出），未审其内容。
10. **`prompt-metrics` / `context-audit` 是否有未落盘的输出被引用**：未核实。

---

## 6. 建议 S1–S7（**均未实施**，仅为建议）

> 本节全部为**建议**。本复核**未**修改被审报告、**未**删除任何残留内容、**未**实施任何一条。

| # | 建议 | 对应发现 | 归属 |
|---|---|---|---|
| **S1** | **删除 §九 之后的残留骨架段（`:204–260`）**，消除节号重复（两套四/五/六）与 `proposal-audit` 告警数自相矛盾（0 warn vs 1 warn）。删除属 P72 保护路径上的破坏性操作，**须先出 dry-run 清单并经用户确认** | F1 | 被审报告 |
| **S2** | §一 补 `check.py` 行并写明本轮**总判定 FAIL / 2 error**（或明确标注"未运行"）。命令 `:40` 为"report only"，故至少须报 | F2 | 被审报告 |
| **S3** | **为 §二 / §四 的 `unlink` 表述加时效标注，并增补指向后续 run-binding 重写与 FAIL 审查的指针**（`STAGE0-RUN-BINDING-REPORT-2026-11-06.md` / `STAGE0-RUN-BINDING-REVIEW-RESULT-2026-11-06.md`）。**本条优先级最高**：否则 durable 记录持续给出已被推翻的安全保证 | **F3** | 被审报告（**最紧要**） |
| S4 | 补跑 `maintain-delta --record`（基线 `2026-11-03` → 当前 HEAD），或在报告中说明为何未跑 | F4 | 维护 run |
| S5 | 决策简报补齐 7 要素，**至少 Risks 与 Unverified**（Unverified 可直接引用本复核 §5） | F6 | 被审报告 |
| S6 | 统一 §五 机器标识为 JSONL 键 `<machine-id>`，`:145` 改为 `<machine-id>` 占位（参照 `MAINTENANCE-2026-10-29.md:369` 写法），兼解脱敏门禁风险 | F7 | 被审报告 |
| S7 | FM-2 归因改为「**4 项同源于 `ISSUE-20261105-01`** + **1 项无关**（`test_baseline`，因并发 `spec` 会话在本 run 窗口内新增第 10 个工作区的任务卡）」，并在 §三 补一条并发会话归因 | F5 | 被审报告 |

**最要紧的是 S3**：报告目前对"资格考闸门是否可靠"给出**已被独立审查证伪**的保证，而该证伪在 `reports/README.md:234` 有登记、在报告自身**零指针**。

---

## 7. 本次复核的门禁结果与实际改动（如实记录）

**实际改动文件（2 个，均在授权范围内）**：

| 文件 | 动作 |
|---|---|
| `reports/assessments/MAINTENANCE-REPORT-REVIEW-RESULT-2026-11-07.md` | **新建**（本文件） |
| `reports/README.md` | 在「评估与评审报告」表登记本结果一行 |

**未改动**：`reports/maintenance/MAINTENANCE-2026-11-06.md`（指纹 `a9c77ef7…` 保持）、`tools/maintenance-exam.py`、`tools/maintain-report.py`、`tools/check.py`、`cli/tests/**`、`reports/ISSUES.md`、`config/**`、Run-Binding 实现、任何治理规则或状态。**未** 提交 / 推送 / 建分支。

**门禁（复核后实测）**：

| 门 | 命令 | 结果 |
|---|---|---|
| check.py（仓库腿） | `python3 tools/check.py --scope repo` | **FAIL — 2 error / 2 warning**（`cli tests[repo]` 5 项失败 + desensitize `ISSUES.md:271`）——**均为既有、非本次引入**（与复核前逐项相同） |
| quick-check | `python3 tools/quick-check.py` | `findings: 0 \| verdict: OK` |
| repo-lint | `python3 tools/repo-lint.py --repo-root .` | `BLOCKERS 0 / ERRORS 0 / WARNINGS 185 (baseline 199, new 0)` |
| path-audit | `python3 tools/path-audit.py` | `OK: no broken path dependencies` |
| proposal-audit | `python3 tools/proposal-audit.py` | `GATE ERRORS (0)` / `GATE WARNINGS (0)`（本行登记后；登记前亦为 0 warn） |
| desensitize（本文件） | `tools/checks/desensitize.py` 对新建文件 | **CLEAN（0 findings）**；见下方过程说明 |
| desensitize（索引行） | 同上，对 `reports/README.md` | **CLEAN（0 findings）**；见下方过程说明 |
| reports scope | 文件名匹配 `assessments` 类别 | `MAINTENANCE-REPORT-REVIEW-RESULT-2026-11-07.md` 含 `REVIEW`，判定为 `assessments` ✅ |
| language-gate | `python3 tools/language-gate.py <本文件>` | `locale=zh verdict=PASS cjk_ratio=0.78` |

**门禁过程说明（如实记录，一次返工）**：本文件与索引行的**初稿**各自被脱敏门禁命中——本文件因引用被审报告 `:145` / `:165` 的**字面身份值**被 D2/D3 命中 3 处，索引行因复述同一值被 D2 命中 1 处。两处均按门禁要求改为 `<machine-id>` / `<user>` 占位后复测通过。该返工**未**削弱 F7 的证据：`:145` 与 `:165` 的原始字面值仍可由读者直接打开被审报告对应行查看（行号已给出），且本节的门禁命中本身即为 F7 的**就地复现**。两次预检均为**写入前/写入后自检**，未产生任何机械记录污染。

**机器记录侧效应披露（1 项，仓外、非治理资产）**：为复核门禁我执行了 `tools/quick-check.py`，该工具按其设计写入 `metrics/quick-check-2026-11-07.json`（`2026-11-07T17:02:36`，`verdict OK / findings 0`）。这是**本复核唯一的仓外写入**。除此之外 `metrics/` 无新增：**未**产生 `maintenance-exam-*.json`（复核中执行 `unittest cli.tests.test_maintenance_exam` 的临时结果落在系统临时目录，非 `metrics/`），`metrics/by-machine/<machine-id>/knowledge-runs.jsonl` 未追加，`metrics/maintain-delta-state.json` 仍为 `2026-11-03`（未执行 `--record`，见 S4）。

---

## 8. 明确声明

1. **本复核结论为「需修订」，不是「不可采信」。** 报告机器数据面经独立重跑吻合，缺陷在文档组织、必报项完整性与时效性指针。
2. **本复核未修改被审报告、未修改 Run-Binding 实现、未删除原报告残留内容、未实施 S1–S7 任何一条。**
3. **`MAINTENANCE-2026-11-06.md` 描述的是 2026-11-06 当时的状态。** 本复核已逐条区分【时效性差异】（实现此后被改写）与【写入时即不准确】（与当时行为相矛盾），未将二者混同。
4. **本复核不构成对 Run-Binding 修复的复核。** 该修复的判定维持独立审查会话的结论：**FAIL**（B1–B4）。本复核仅指出"被审报告未指向该 FAIL"。
5. **运行绑定（run-binding）本身仍未重新修复。** 报告 §9.5 / 索引 `:234` 所列 6 个方向（绑定改完全相等 / `seed` 与 `run_id` 解耦 / 绑定要求 E2 全对 / 收紧 `--run-id`·`--answers-from` / 门限一致性检查 / 更正措辞为"防误用非防伪造"）**均未实施**。
6. **未能核查事项见 §5**，其中第 2 项（旧 `unlink` 机制的运行时行为）判断为**不可还原**，已按要求继续标记为不可核实。
