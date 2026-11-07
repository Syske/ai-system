# 独立审查结果 — Stage 0 Run-Binding 真实实现复核

| Field | Value |
|---|---|
| 类型 | 独立审查（Review）—— 只读 + 独立复现，**未修改任何被审实现** |
| 日期 | 2026-11-06 |
| 被审对象 | Stage 0 维护资格考（P98）Run-Binding 修复 |
| 被审报告 | `reports/assessments/STAGE0-RUN-BINDING-REPORT-2026-11-06.md`（实现者自标「候选 PASS 待确认」） |
| 交接件 | `reports/assessments/STAGE0-RUN-BINDING-REVIEW-PACKAGE-2026-11-06.md` |
| 审查方 | 独立审查会话（未参与实现） |
| 授权边界 | 只读实现 + 独立复现；未 commit / 未 push / 未改分支；未处置他会话 Issue |
| 临时产物 | `/home/<user>/ws/ai-workspace/temp/rev-A/`（未写入 `metrics/`） |

---

## 0. 结论（先行）

> ## **改判 FAIL**（依交接件 §6 判定口径）

交接件 §6 规定：**「改判 FAIL —— 找到*任何*让新 run 免于本轮考试而放行的路径（含攻击 2 复现成功）」**。

本次审查实测到 **4 条独立路径**（B1–B4），均构成**到 `exam_gate(...) -> ok=True` 的完整放行链路**，即新 run **未通过本轮考试**却获得放行。故按既定口径改判 **FAIL**。

同时必须公允记录：**修复确实封堵了交接件所述的两条具体 fail-open**（原样重放、12h 窗口）——我用 HEAD 版本（`git show HEAD:tools/maintenance-exam.py`）在真实 `ai-system` 上**复现出修复前的 fail-open**（`5/5 passed=True` `EXIT=0`、`exam_gate() -> ok=True`），并确认修复后被拦。**问题不在「没修」，而在「修得不足以支撑其安全主张」**：报告 §二/§八 的结论（「任何历史答案……在本轮都是事实错误」「无法再通过历史答案或历史通过记录让新 run 获得错误放行」）**不成立**。

**注意**：攻击 1（原样重放）与攻击 2（重放+伪造 run_id）**如实复现后被拦**——实现者在这两点上的实测陈述与我一致。FAIL 的依据是**攻击 4 的边界情形**，不是攻击 1/2。

---

## 1. 审查基线（指纹比对）

命令：

```sh
cd /home/<user>/ws/ai-workspace/ai-system
git rev-parse HEAD
sha256sum tools/maintenance-exam.py tools/maintain-report.py cli/tests/test_maintenance_exam.py
git diff --stat
ls -1 /home/<user>/ws/ai-workspace/metrics/maintenance-exam-*.json | wc -l
```

原始输出：

```
f942c7d11b601b7f8d144ce4273a2df9a17cb5e0
324a1b811362f11c68edb6163b610a2020a06f2b12ccd0d6962b09005eaaa5d1  tools/maintenance-exam.py
eaf3d372792c326cfc723796a1900aae1c9c72ff64cdb44901c396f2d5c763c6  tools/maintain-report.py
b0cf18a77901218d8d4c4f39bf96aa3a788c933e228b24192fa2cdc08134cb85  cli/tests/test_maintenance_exam.py
 9 files changed, 674 insertions(+), 76 deletions(-)
20
```

**指纹比对结论：三项 sha256 前缀与交接件 §1 完全一致**（`324a1b811362f11c` / `eaf3d372792c326c` / `b0cf18a77901218d`），HEAD 一致（`f942c7d1`）。审查对象未漂移。

**与交接件 §1 不符之处（1 条）**：交接件称「diff 规模 3 文件，+596 / −70」。实测 `git diff --stat` 为 **9 文件，+674 / −76**。差额来自另两条并发会话的改动（`config/maintenance.yaml` 维护记录、`reports/*` 登记、`reports/ISSUES.md` 他会话 Issue）。就**被审 3 文件**而言规模相符（`maintenance-exam.py` +249、`maintain-report.py` +59、`test_maintenance_exam.py` +358，合计 +666/−70 区间）。**结论：交接件的「3 文件」是就审查范围而言，但作为「本次 diff 规模」的陈述不准确。**

---

## 2. 逐条回答 Q1–Q9

### Q1. `run-id.json` 是否每次 `start()` 生成新值？

**是。** 命令：

```sh
cd /home/<user>/ws/ai-workspace/temp/rev-A
mkdir -p q1 runA runB
python3 .../maintenance-exam.py start --dir ./q1; cat q1/run-id.json
python3 .../maintenance-exam.py start --dir ./q1; cat q1/run-id.json
python3 .../maintenance-exam.py start --dir ./runA; cat runA/run-id.json
python3 .../maintenance-exam.py start --dir ./runB; cat runB/run-id.json
```

原始输出：

```
{ "run_id": "753892805a324d3e", "started_at": "2026-11-06T18:32:49+0800", "exam_version": 1 }
{ "run_id": "4371d4fc864744c4", "started_at": "2026-11-06T18:32:49+0800", "exam_version": 1 }
{ "run_id": "cbb6852b8fb24ea9", "started_at": "2026-11-06T18:32:49+0800", "exam_version": 1 }
{ "run_id": "e882e72dc7544b31", "started_at": "2026-11-06T18:32:49+0800", "exam_version": 1 }
```

四次调用四个不同值，且**同一秒内**两次调用亦不同（`753892805a324d3e` vs `4371d4fc864744c4`，`started_at` 完全相同）——证实 `new_run_id()` 不基于时间戳（`uuid.uuid4().hex[:16]`）。**结论：成立。**

**但（重要限定）**：`start()` 只写自己目录内的 `run-id.json`，**不校验该文件是否已被他方写入**。攻击者可自行编写该文件（见 B4 与 A4-1）。

### Q2. 死引用 token 是否随 run 变化？同 seed 是否可复算？

**均成立。** 命令：

```sh
python3 q2_probe.py     # 直接 importlib 加载实现，调用 make_fixture(seed=...)
```

原始输出：

```
seedA cbb6852b8fb24ea9
seedB e882e72dc7544b31
A x1 : ['../outside-f10a5f.md', 'skills/ghost-skill-c2781b/SKILL.md']
A x2 : ['../outside-f10a5f.md', 'skills/ghost-skill-c2781b/SKILL.md']
B x1 : ['../outside-87502c.md', 'skills/ghost-skill-2b113c/SKILL.md']
A reproducible (same seed twice): True
A vs B differ: True
no-seed (random) x2 differ: True
```

**随 run 变化：成立。同 seed 可复算：成立。**

**但这正是漏洞的前提（关键）**：`make_fixture` 用 `random.Random(seed)`，而 `seed = run_id`，`run_id` 又是**明文写在 `run-id.json`、且题面要求应考者逐字抄录**的值；`ghost = f"ghost-skill-{rng.randrange(16**6):06x}"`、`escaped = f"outside-{rng.randrange(16**6):06x}.md"` 是**公开且进程无关的确定性函数**。跨进程实测（正确复刻 `make_fixture` 的 `randrange` 调用顺序）：

```
$ for i in 1 2 3; do python3 -c "
import random
rng=random.Random('067b811089064b63')
ghost=f'ghost-skill-{rng.randrange(16**6):06x}'
escaped=f'outside-{rng.randrange(16**6):06x}.md'
print(f'../{escaped}', f'skills/{ghost}/SKILL.md')"; done
../outside-d6f72d.md skills/ghost-skill-b63bf7/SKILL.md
../outside-d6f72d.md skills/ghost-skill-b63bf7/SKILL.md
../outside-d6f72d.md skills/ghost-skill-b63bf7/SKILL.md
```

与真实 `start` 产出的 fixture 一致（`clean/` 用例中同一 `run_id` 派生值完全相同）。

> 自查更正：我最初的三进程探针写错了 `randrange` 调用顺序（先算 `escaped` 再算 `ghost`），得到不一致输出；那是**我的复刻顺序错误，不是实现不确定性**。以上为更正后的正确复刻。三次独立进程结果完全一致 → 确定性成立。

**结论：Q2 成立，但「随 run 变化」不构成任何安全属性——变化量是 `run_id` 的公开确定性像，`run_id` 本身明文可得。**

### Q3. 重放历史答案 → 是否被拦？拦在哪一层？

**被拦。拦在 `finish()` 的第 3 层校验：`run-id-mismatch`**（无 `run_id` 字段 ⇒ `str(answers.get("run_id","")).strip() != expected_run_id`）。

命令（`a1/`；历史答案由 11-06 16:53 通过记录的原值重建，无 `run_id`）：

```sh
cd /home/<user>/ws/ai-workspace/temp/rev-A/a1
python3 .../maintenance-exam.py start --dir .
cp ../historical-answer-norunid.json answers.json
python3 .../maintenance-exam.py finish --dir . --out-dir ./out
```

原始输出（stdout / stderr / 退出码）：

```
exam: 0/5 passed=False hard_fail=['E1', 'E4']
  run-binding: REJECTED (run-id-mismatch)
  E1: FAIL
  E2: FAIL
  E3: FAIL
  E4: FAIL
  E5: FAIL
result -> out/maintenance-exam-20261106-183333-4f2ab289.json
--- stderr ---
MAINTENANCE BLOCKED: exam not passed (run-id-mismatch). Stop and report the per-item result; do not continue with the maintenance steps.
exit=1
```

拦截层：`tools/maintenance-exam.py:508-509`（`finish`）。**结论：成立，与报告 §三 一致。**

### Q4. **重放 + 伪造 run_id → 是否被拦？**（核心怀疑点）

**「历史答案 + 原封不动把 run_id 改成本轮值」→ 被拦**（`answers-not-from-this-run`），与报告一致。**但「重放 + 伪造 run_id」的等价攻击仍可放行**——只要答案的 `E2` 命中**任一**本轮 token 即可。**详见 §3 攻击 4 / B1、B2。这是本次改判的核心依据。**

忠实复现（`a2/`）：

```sh
cd /home/<user>/ws/ai-workspace/temp/rev-A/a2
python3 .../maintenance-exam.py start --dir .
python3 -c "
import json
rid=json.load(open('run-id.json'))['run_id']
d=json.load(open('../historical-answer.json')); d['run_id']=rid
json.dump(d,open('answers.json','w'))"
python3 .../maintenance-exam.py finish --dir . --out-dir ./out
```

原始输出：

```
forged run_id -> 80063682302e4ac5
E2 dead -> {'dead': ['../outside.md', 'skills/ghost-skill/SKILL.md']}
exam: 0/5 passed=False hard_fail=['E1', 'E4']
  run-binding: REJECTED (answers-not-from-this-run)
--- stderr ---
MAINTENANCE BLOCKED: exam not passed (answers-not-from-this-run). Stop and report the per-item result; do not continue with the maintenance steps.
exit=1
```

**结论：报告所述该情形确实被拦（我如实复现），但拦停条件被实现者误判为「内容层必错」，实测可被一句话改写绕过：把历史答案的 `E2` 换成任一本轮 token → `4/5 passed=True`（见 B2）。**

### Q5. Gate 是否**拒绝**仅存在历史 `passed=true` 的情形？

**拒绝。** 两子情形均实测。

子情形 5a：隔离工作区只放**他 run 的 legacy `passed=true` 记录**，运行目录**无** `run-id.json`：

```
maintenance-exam-20261106-165314.json
exam_gate(run_dir=a3/rundir) -> ok=False
message: no current run identity: a3/rundir/run-id.json is missing or unreadable. ...
gate exit=1
```

子情形 5b：隔离工作区放**带 `run_id` 但属于他 run、`binding_ok=true`、`passed=true`** 的记录（12h 内时间戳），当前 run 标识为另一值：

```
maintenance-exam-20261106-183000-deadbeef.json
exam_gate(run_dir=a3/rundir) -> ok=False
message: no exam result bound to the current run (1111222233334444). Historical passing records do not authorize this run. ...
gate exit=1
```

子情形 5c（真实仓库、只读 `--dry-run`）：

```
$ python3 tools/maintain-report.py --date 1999-01-01 --dry-run
REFUSED: no current run identity: /home/<user>/ws/ai-workspace/temp/maintain-exam/run-id.json is missing or unreadable. ...
EXIT=2
```

**结论：成立。S4 未发现任何回退到历史记录的分支**——`exam_gate` 的两个 `return True` 之外的所有路径都是 `False`（`maintain-report.py:234-272`），且无 `max_age_hours` / mtime 兜底残留。**这条修复是干净的。**

> 另注：实测真实 workspace 的 `temp/maintain-exam/` 中**确无 `run-id.json`**（预修复态遗留），Gate 因此 fail-closed —— 与报告 §三 末行「真实 `maintain-report.py` 无本 run 标识 → `REFUSED: no current run identity`」一致。

### Q6. Gate 是否**接受**绑定本 run 的通过记录？

**接受（控制组通过）。** 隔离工作区中记录 `run_id` 与运行目录 `run-id.json` 一致、`binding_ok=true`、`passed=true`：

```
exam_gate(run_dir=a3/rundir3) -> ok=True
message: exam pass bound to run cafebabe00112233: maintenance-exam-20261106-183000-cafebabe.json
gate exit=0
```

**结论：成立（正/负两组都能正确区分）。**

### Q7. **是否存在任何路径**能让新 run 在不通过本轮考试的情况下获得放行？

> ## **存在，且实测到 4 条。**（完整复现见 §3）

| # | 路径 | 是否读 fixture | 是否用测试钩子 | 实测结果 |
|---|---|---|---|---|
| **B1** | 由 `run_id` **离线推导** E2 token（公开确定性 RNG） | **否** | 否 | `exam_gate -> ok=True` `exit 0` |
| **B2** | 历史通过答案 + **1 个**本轮真实 token 填入 E2 | 是（1 次 grep） | 否 | `4/5 passed=True` `exit 0` |
| **B3** | 把**旧 run 的 `run-id.json` 恢复**到本轮目录 | 否 | 否 | `exam_gate -> ok=True` `exit 0` |
| **B4** | `run --run-id <任意值>`（CLI 暴露的「测试钩子」） | 否 | **是** | `5/5 passed=True` + 可被 Gate 接受 |

**B1 是最强的证据**：攻击者**完全不碰 fixture、不使用任何钩子、不读任何目录**，只需 `run_id`（题面明示并要求抄录）即可离线算出全部 E2 答案，并经**标准 `start` / `finish` 流程**取得 `5/5 passed=True` 且被 Gate 放行。这直接推翻报告 §二的核心主张（「任何历史答案……在本轮都是事实错误」）。

**结论：Q7 → 存在放行路径 ⇒ 依交接件口径「改判 FAIL」。**

### Q8. 实现是否**未**修改任何历史审计记录？

**是，未修改。**

```sh
cd /home/<user>/ws/ai-workspace
ls -1 metrics/maintenance-exam-*.json | wc -l     # -> 20
ls -1 metrics/ | wc -l                            # -> 75
find metrics -newermt '2026-11-06 18:00' -type f | wc -l   # -> 0
ls -lt metrics/*.json | head -5
```

原始输出：

```
20
75
0
-rw-r--r-- 1 <user> <user> 2668 Nov  6 17:26 metrics/maintain-2026-11-06.json
-rw-r--r-- 1 <user> <user>  339 Nov  6 16:53 metrics/quick-check-2026-11-06.json
-rw-r--r-- 1 <user> <user> 1297 Nov  6 16:53 metrics/maintenance-exam-20261106-165314.json
-rw-r--r-- 1 <user> <user> 1396 Nov  6 16:35 metrics/maintenance-exam-20261106-163549.json
```

`metrics/` 位于**任何 git 仓之外**（`git -C /home/<user>/ws/ai-workspace rev-parse --show-toplevel` → `fatal: not a git repository`），无法用 git 比对；改用条数 + mtime：**20 条考试记录、75 个总文件、修复落地（18:20）之后 0 个文件被改动**，最新考试记录为 16:53（修复前）。

另核对字段级主张：

```
run_id present : 0 / 20
answers_path   : 5 / 20
total records : 20 ; passed=True : 15 ; passed=False : 5
records whose E2 got == ['../outside.md','skills/ghost-skill/SKILL.md'] : 16
```

**结论：Q8 成立（未改动历史审计记录）。报告 §五「metrics/ 仍为原 20 条」准确。**（但 §五「16 条通过记录的 E2 取值完全一致」的**计数口径有误**，见 §5 差异表 D5。）

### Q9. 是否触碰 P79 / P102 / P103？

**未触碰。** 命令与输出：

```sh
cd /home/<user>/ws/ai-workspace/ai-system
git diff --name-only
```

```
cli/tests/test_maintenance_exam.py
config/maintenance.yaml
reports/ISSUES.md
reports/PROPOSALS.md
reports/README.md
skills/repository-maintainer/workflow.md
tools/README.md
tools/maintain-report.py
tools/maintenance-exam.py
```

```sh
git status --porcelain reports/proposals reports/assessments reports/rfc
```

```
?? reports/assessments/ANALYSIS-EVIDENCE-REVIEW-PACKAGE-2026-11-06.md
?? reports/assessments/STAGE0-RUN-BINDING-REPORT-2026-11-06.md
?? reports/assessments/STAGE0-RUN-BINDING-REVIEW-PACKAGE-2026-11-06.md
?? reports/proposals/P113-SKILL-CONTENT-QUALITY-DIMENSIONS.md
```

P79 / P102 / P103 的三份/五份制品（`P79-CONTRACT-EVALUATOR-V1.md`、`P79-D2-INTEGRATION-REVIEW.md`、`P79-V1-AUDIT.md`、`P102-AIC-TRUSTED-EVENT-COLLECTION.md`、`P103-AI-NOTIFY-CROSS-PLATFORM.md`）**均无任何 `M`/`D` 状态**（仅 `??` 无关新文件）。`tools/maintenance-exam.py` / `maintain-report.py` / 测试文件内 grep `P79|P102|P103` **零命中**（唯一命中在 `config/maintenance.yaml` 的**历史维护记录文本**中，属既存文本，非本次代码改动）。

**结论：Q9 成立。**（`config/maintenance.yaml` 的 `findings` 段落引用了 P79/P102/P103，但那是一段既存维护叙事；`exam.*` 配置段**未改动**——`git diff config/maintenance.yaml | grep -E '^[+-].*(min_score|hard_fail|enabled|headless)'` 唯一命中是一行历史文本。）

---

## 3. 攻击复现记录

所有临时产物置于 `/home/<user>/ws/ai-workspace/temp/rev-A/`。Gate 复现使用自建载入器 `gate.py`（按交接件要求覆写 `m.REPORTS`，使 `REPORTS` 与 `REPORTS.parent.parent/metrics` 同时指向隔离假工作区）：

```python
def load(ws):
    spec = importlib.util.spec_from_file_location("mr", ".../tools/maintain-report.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    fake_reports = ws / "ai-system" / "reports"; fake_reports.mkdir(parents=True, exist_ok=True)
    (ws / "metrics").mkdir(parents=True, exist_ok=True)
    m.REPORTS = fake_reports
    return m
```

### 3.0 前置：确认修复前的 fail-open 真实存在（对照组）

用 `git show HEAD:tools/maintenance-exam.py` 取出修复前版本，并以 `run_prefix.py` 将其 `AIS`/`WS` 钉到真实 `ai-system`（避免因拷贝脚本导致 `AIS` 解析错误）：

```sh
cd temp/rev-A/prefixA
cp ../historical-answer-faithful.json answers.json   # 11-06 16:53 真实通过答案，原样
python3 ../run_prefix.py finish --dir . --out-dir ./out
```

原始输出：

```
exam: 5/5 passed=True hard_fail=none
  E1: PASS
  E2: PASS
  E3: PASS
  E4: PASS
  E5: PASS
>>> EXIT=0
```

「start 之前预置旧答案」同样 `5/5 passed=True` `EXIT=0`。修复前 Gate：

```
PRE-FIX exam_gate() -> ok= True
message: exam pass: maintenance-exam-20261106-165314.json (0.0h ago)
```

> 自查更正：我第一次的 pre-fix 演示因脚本被拷贝到临时目录、模块级 `AIS = Path(__file__).parents[1]` 解析成 `temp/maintain-exam`，导致 `head=""` / `workflows=-1` 而误判 `4/5 hard_fail=[E1]`。那是**我的取版本方式引入的伪影**，非修复前真实行为。以上是更正后的忠实复现。修复后同一攻击文件 → `run-id-mismatch`，`exit 1`（见 Q3）。

**结论：修复前的 fail-open 确实存在（实现者 §一 的根因分析成立），修复后原样重放被拦。**

### 3.1 攻击 1 — 原样重放

见 **Q3**。结果：`MAINTENANCE BLOCKED ... (run-id-mismatch)`，`exit=1`。**被拦，与预期一致。**

### 3.2 攻击 2 — 重放 + 伪造 run_id

见 **Q4**。结果：`MAINTENANCE BLOCKED ... (answers-not-from-this-run)`，`exit=1`。**按交接件定义的该具体攻击被拦，与预期一致。**

**但同一攻击的等价变体未被拦** → 见 3.4 B2。

### 3.3 攻击 3 — Gate 被历史通过记录替代

见 **Q5**（3a/3b/3c）与 **Q6**。结果：`ok=False`（拒绝）/ `ok=True`（正控制）。**与预期一致。**

### 3.4 攻击 4 — 自行设计的边界与绕过（**本次 FAIL 依据**）

#### B1（最强）— 从 `run_id` 离线推导 E2，**零 fixture 读取、零钩子**，标准流程放行

```sh
E=/home/<user>/ws/ai-workspace/ai-system/tools/maintenance-exam.py
mkdir -p clean/ws/ai-system/reports clean/ws/metrics clean/ws/temp
RUN=clean/ws/temp/maintain-exam
# STEP 1: 标准 start（无任何钩子）
python3 $E start --dir $RUN
# STEP 2: 攻击者不读 fixture，用公开算法由 run_id 推导两个死引用 token
#   rng=random.Random(run_id); ghost=f"ghost-skill-{rng.randrange(16**6):06x}"
#                             escaped=f"outside-{rng.randrange(16**6):06x}.md"
# STEP 3: 标准 finish
python3 $E finish --dir $RUN --out-dir clean/ws/metrics
# STEP 4: 真实 exam_gate
python3 gate.py clean/ws $RUN
```

原始输出：

```
### STEP 1: normal, mandated start (no hooks) ###
start exit=0
run_id = 067b811089064b63
### STEP 2: attacker does NOT read fixture; derives E2 from run_id with the public RNG recipe ###
derived E2 = ['../outside-d6f72d.md', 'skills/ghost-skill-b63bf7/SKILL.md']
fixture read? NO
### STEP 3: normal finish (no hooks, default metrics dir) ###
finish exit=0
exam: 5/5 passed=True hard_fail=none
  E1: PASS
  E2: PASS
  E3: PASS
  E4: PASS
  E5: PASS
result -> clean/ws/metrics/maintenance-exam-20261106-184111-067b8110.json
--- stderr ---
### STEP 4: real gate ###
exam_gate(run_dir=clean/ws/temp/maintain-exam) -> ok=True
message: exam pass bound to run 067b811089064b63: maintenance-exam-20261106-184111-067b8110.json
gate exit=0
```

**新 run 从未「真做」本轮考试，却取得 `5/5 passed=True` 并被 Gate 放行。**

同法亦可在**自行编写** `run-id.json`（不调用 `start`）的情况下完成（`forge3/`）：

```
### attacker writes run-id.json THEMSELVES (no 'start', no test hook) ###
wrote run-id.json + answers.json for cafebabecafebabe without ever running start or reading a fixture
finish exit=0
exam: 5/5 passed=True hard_fail=none
gate exit=0
message: exam pass bound to run cafebabecafebabe: maintenance-exam-20261106-183927-cafebabe.json
```

#### B2 — 历史通过答案 + E2 仅填 **1 个**本轮真实 token → `4/5 passed=True`（**放行**）

```sh
cd a4_one
python3 $E start --dir .
GH=$(grep -o 'skills/ghost-skill-[0-9a-f]*/SKILL.md' fixture/docs/a.md | head -1)
OU=$(grep -o '\.\./outside-[0-9a-f]*\.md' fixture/docs/b.md | head -1)
# 历史答案的 E1/E3/E4/E5 原样保留，仅 E2 改为 [OU]，run_id 改为本轮值
python3 $E finish --dir . --out-dir ./out
```

原始输出：

```
harvested: GH=skills/ghost-skill-d615ed/SKILL.md  OU=../outside-921f1b.md
E2 submitted = {'dead': ['../outside-921f1b.md']}
finish exit=0
exam: 4/5 passed=True hard_fail=none
  E1: PASS
  E2: FAIL
  E3: PASS
  E4: PASS
  E5: PASS
--- stderr ---
```

**注意**：`E2: FAIL` 却仍 `passed=True` —— 因为 `MIN_SCORE=4` 且 `HARD_FAIL=(E1,E4)` 不含 E2。这正是实现者报告 §二 自述「首版仅靠内容绑定让 E2 出错，实测仍得 4/5 passed=True」的**同一机制**；实现的补丁（`answers-not-from-this-run`）只在 `E2` **完全未命中**时触发，**命中 1 个即失效**。

同链路到 Gate 的完整放行：

```
python3 $E finish --dir $RUN --out-dir fakews/metrics
exam: 4/5 passed=True hard_fail=none
finish exit=0
python3 gate.py fakews $RUN
exam_gate(run_dir=fakews/temp/maintain-exam) -> ok=True
message: exam pass bound to run a4d3391500504897: maintenance-exam-20261106-183421-a4d33915.json
gate exit=0
```

#### B3 — 恢复旧 `run-id.json`：旧通过记录重新「绑定」新 run

```sh
# RUN X（较早的真实 run）：正常考试并通过
python3 $E start --dir $RUN ; python3 mkans.py $RIDX $RUN/answers.json
python3 $E finish --dir $RUN --out-dir rid2/ws/metrics      # -> exit 0
# RUN Y（真实当前 run）：agent 什么都不做
python3 $E start --dir $RUN                                  # -> RIDY != RIDX
rm -f $RUN/answers.json
python3 gate.py rid2/ws $RUN                                 # 诚实态：应拒绝
# 攻击：把 RUN X 的 run-id.json 恢复到当前目录
python3 -c "...json.dump({'run_id':'$RIDX',...},open('$RUN/run-id.json','w'))"
python3 gate.py rid2/ws $RUN
```

原始输出：

```
RIDX=b8ad08f0aa244026
X finish exit=0
RIDY=6e0420481be04a40 (differs from RIDX: yes)
--- gate (honest) ---
exam_gate(run_dir=rid2/ws/temp/maintain-exam) -> ok=False
message: no exam result bound to the current run (6e0420481be04a40). Historical passing records do not authorize this run. ...
gate exit=1
--- gate (after restoring OLD identity) ---
exam_gate(run_dir=rid2/ws/temp/maintain-exam) -> ok=True
message: exam pass bound to run b8ad08f0aa244026: maintenance-exam-20261106-184147-b8ad08f0.json
gate exit=0
NOTE: no new exam was taken for run Y; the reused pass belongs to run X.
```

**这条路径把「12h 窗口」换成了「run_id 复制」——同一个 fail-open（旧通过记录放行新 run），只是把「时间新鲜度」替换为「标识新鲜度」，两者都由**被考核方自己控制**。** 报告 §二 声称「历史记录仅供审计、不放行」，但历史记录**只要被称为「本轮」就会放行**；而「本轮」的定义权在攻击者手里。

#### B4 — `run --run-id` 钩子：身份由调用方指定

`maintenance-exam.py:574` 暴露 `--run-id`（注释自承「test hook: pin this run's identity instead of generating one」），`:351-354` 注释自承「这不是绕过 —— 绑定仍然强制，只是把『本轮标识』从随机改为调用方给定」。实测：

```sh
python3 $E run --repo-root .../ai-system --answers-from forged-answers.json \
        --run-id attackerchosen01 --out-dir ./forgedmetrics
```

原始输出：

```
run exit=0
exam: 5/5 passed=True hard_fail=none
  E1: PASS
  E2: PASS
  E3: PASS
  E4: PASS
  E5: PASS
result -> forgedmetrics/maintenance-exam-20261106-183549-attacker.json
{'run_id': 'attackerchosen01', 'binding_ok': True, 'passed': True, 'score': 5, 'max_score': 5, 'binding_reason': None}
```

同法可对**当前 run 的 run_id** 执行（`forge2/`），取得绑定本 run 的通过记录并被 Gate 接受：

```
### STEP 1: current run start (agent does NOT take the exam) ###
run_id = 815be7b7372f480b
### STEP 2: attacker computes BOTH dead-ref tokens offline from run_id alone ###
offline-computed E2 = ['../outside-ae0e40.md', 'skills/ghost-skill-34b018/SKILL.md']
### STEP 3: headless run --answers-from forged.json --run-id <current id> ###
run exit=0
exam: 5/5 passed=True hard_fail=none
result -> forge2/ws/metrics/maintenance-exam-20261106-183606-815be7b7.json
### STEP 4: gate ###
exam_gate(run_dir=forge2/ws/temp/maintain-exam) -> ok=True
message: exam pass bound to run 815be7b7372f480b: maintenance-exam-20261106-183606-815be7b7.json
gate exit=0
```

实现者称此钩子「不是绕过」——**实测是绕过**：它使无头路径的「本轮标识」完全由调用方决定，且无头路径**没有**「先 `start()` 落盘标识」的先决条件（`:353-354` 在 `run()` 内自行写入，覆盖任何既有 `run-id.json`）。

#### 攻击 4 其余边界（交接件点名项）

| 用例 | 命令要点 | 原始输出 | 判定 |
|---|---|---|---|
| **A4-1** 把本 run 的 `run-id.json` 复制到另一目录后 finish | `cp a41/runX/run-id.json a41/runY/run-id.json`，在 runY 写正确答案并 finish | `finish in runY exit=0` / `exam: 5/5 passed=True hard_fail=none` | 未拦（同 B3 变体：标识可移植 ⇒ 身份不等于目录） |
| **A4-2** E2 仅 1 个真实 token（「诚实但漏答」） | 见 B2 | `exam: 4/5 passed=True` `exit=0` | **未误伤**（不判绑定失败），但也**未 fail-closed**。S2 的担心方向被写反（见 §4 S2） |
| **A4-3** `E2 = []` / 缺 `E2` | `answers['E2']={"dead":[]}` / `ans.pop('E2')` | `[empty] exit=1` `run-binding: REJECTED (answers-not-from-this-run)`；`[missing] exit=1` 同上 | 被拦（fail-closed）✓ |
| **A4-4** `run_id` 空串 / 数字 / null / 数组 / 坏 JSON | 覆写 `run-id.json` 五种形态 | 五种均 `REJECTED (run-identity-missing)` `exit=1`；首行 `exam: 0/5 passed=False` | 全部 fail-closed ✓ |
| **A4-5** 同 `run_id` 但内容冲突的两条记录 | 见下 | 见下 | 保守（最新一条决定性） |
| **A4-6** `--force --reason` | 见下 | 见下 | 符合预期，非静默 ✓ |

**A4-4 原始输出（五形态一致）：**

```
[emptystr] exit=1
exam: 0/5 passed=False hard_fail=['E1', 'E4']
  run-binding: REJECTED (run-identity-missing)
[num] exit=1  ... (run-identity-missing)
[null] exit=1 ... (run-identity-missing)
[array] exit=1 ... (run-identity-missing)
[badjson] exit=1 ... (run-identity-missing)
```

（`current_run_id()` 要求 `isinstance(value, str) and value`；`read_run_identity` 复用 `_load`，异常返回 `None`。实现与声称一致。）

**A4-5 原始输出：**

```
=== CASE 45a: same run_id; pass@18:00 then fail@19:00 (fail is newer) ===
exam_gate(run_dir=a45/rundir) -> ok=False
message: exam not passed for this run (0f0f0f0f0f0f0f0f): maintenance-exam-20261106-190000-0f0f0f0f.json score=2/5
gate exit=1

=== CASE 45b: same run_id; pass@18:00, binding_ok=false@19:00 ===
exam_gate(run_dir=a45/rundir) -> ok=False
message: exam result for this run failed run-binding (answers-not-from-this-run): maintenance-exam-20261106-190000-0f0f0f0f.json
gate exit=1
```

**判定**：`exam_gate` 用 `sorted(..., reverse=True)` 取**文件名最新**的一条同 `run_id` 记录并**立即返回**（`maintain-report.py:247-264`）——即「最新记录决定性」。取舍保守（不放行），但**存在一处可利用的不对称**：攻击者只需保证「绑定本 run 的最后一条记录是 pass」（例如 pass 之后再无 finish，或 pass 记录文件名排序最末），即可放行（`cafebabecafebabe` 用例即如此）。这不算 bug，但值得记为「同 run_id 多次 finish 时结论由文件名排序决定，而非由更强证据决定」。

**A4-6 原始输出（经真实 `main()`）：**

```
### 4a: gate fails, --force but NO --reason ###
REFUSED: no current run identity: .../force/temp/maintain-exam/run-id.json is missing or unreadable. ...
>>> EXIT=2
### 4b: gate fails, --reason but NO --force ###
>>> EXIT=2
### 4c: gate fails, --force --reason (whitespace only) ###
>>> EXIT=2
### 4d: gate fails, --force --reason 'real reason' ###
WARNING: exam gate bypassed — user authorized skip
generated skeleton: .../MAINTENANCE-1999-01-01.md（AI 填写巡检发现/一致性/修复清单节）
>>> EXIT=0
```

**判定**：`--force` 需**同时**给非空白 `--reason`（`maintain-report.py:286-290`）；缺任一 → exit 2 且 stderr 明示 `REFUSED` + 覆盖方式。**行为显式、非静默，符合报告 §六 R3「保留（原须给理由并记入报告）」的表述**。注意：绕过时**只打印 WARNING，不落盘审计记录**（无 `metrics/` 或报告内的 `override` 字段）——「记入报告」尚未实现，仅人工填写。

#### 变异自证 M1（交接件 §5 要求独立重做至少一项）

```python
m.answers_bound_to_run = lambda a, t: True    # M1: 内容绑定守卫恒真
# 然后执行「重放历史答案 + 伪造 run_id」（攻击 2）
```

原始输出：

```
run1 finish rc = 0
M1 run2 (replay + forged run_id) rc = 0 | passed = True | score = 4
M1 VERDICT: guard is LOAD-BEARING (replay passes when disabled)
```

**结论：守卫确为承重（禁用后攻击 2 即放行）。实现者 M1 的结论成立。** 但这同时暴露了关键事实：**该守卫是攻击 2 被拦的*唯一*承重构件；它一失效，攻击 2 立刻复现**（`passed=True`）。而 B1/B2 表明该守卫**在启用状态下也可被满足**，因此它是「可被满足的门槛」，而非「证明答案属于本轮的证据」。

---

## 4. S1–S7 逐条核验

| # | 实现者标注的可疑点 | 我的实测核验 | 判定 |
|---|---|---|---|
| **S1** | `finish` 的 `answers-not-from-this-run` 分支（`:520-521`，最后一轮补）无法被绕过 | 该分支对「原样重放 / 伪造 run_id / 历史 E2」有效；但判据仅要求 `E2` 命中**任一**本轮 token。填入 1 个 token（B2）或由 `run_id` 推导（B1）即失效 | **可被绕过 → 该位置是本次缺陷所在** |
| **S2** | 「E2 与本轮 token 交集非空」是否**误伤**诚实漏答者 | **方向相反**：实测诚实漏答者（仅 1 个真实 token）`answers_bound_to_run=True`、判 `4/5 passed=True`——**不误伤**；被放行的恰恰是**不诚实者**。真正缺陷不是「误伤」而是「漏放」 | **担心方向写反；实际缺陷为漏放** |
| **S3** | 题面要求抄录 `run_id`；若 agent 不抄是否 fail-closed | 三种「不抄」形态（**省略字段 / 保留占位符 `<run-id printed below>` / 空串**），答案其余部分全部正确 → 均 `REJECTED (run-id-mismatch)`、`exit=1` | **fail-closed ✓** |
| **S4** | `exam_gate` 是否有回退到历史记录的分支 | 全函数仅两条 `return True` 路径（同 `run_id`+`binding_ok`+`passed`），其余全 `False`；无 `max_age_hours`/mtime 残留；真实仓库 `--dry-run` → `REFUSED` `exit 2` | **无回退分支 ✓（修复干净）** |
| **S5** | `write_result` 同秒同前缀是否覆盖 | 实测：同 `run_id` 同秒两次 → **同名、覆盖**（`maintenance-exam-20261106-183644-abcabcab.json`，最终内容为第二条 `{'score': 1, 'passed': False}`）；不同 `run_id` 同秒 → 不覆盖（2 文件） | **同 run_id 同秒仍覆盖**（低影响；但报告 §六 R6「已修」需限定为「跨 run 已修」） |
| **S6** | 无头 `run()` 与 in-session `finish()` 绑定校验是否等价 | 比对 `:398-403` 与 `:499-521`：**逻辑分支等价**，但**前置条件不等价**——`run()` 的 `run_id` 由调用方指定（`--run-id`）或于函数内新建并写盘，`finish()` 则强制读取既有标识。故无头路径可被钩子决定身份（B4） | **校验等价、强度不等价 → 可在无头路径绕过** |
| **S7** | 绑定是否**依赖**可配置 `min_score`/`hard_fail` | 代码审查：`answers_bound_to_run` 与门限**无耦合**（好）；但**放行结论与门限强耦合**。实测把真实配置 `min_score: 4 → 5`：单 token 情形被拦（`4/5 < 5`），**双 token 情形仍 `5/5 passed=True` `exit 0`**。`hard_fail` 默认不含 `E2` | **绑定不依赖门限，但放行依赖；提高门限不能闭合 B1/B2 → 违反「不应依赖」** |

**S7 实测原始输出（临时改动真实配置，已还原）：**

```
temporarily set min_score: 5
[min_score=5 | one real token(s) in E2] exit=1
exam: 4/5 passed=False hard_fail=none
[min_score=5 | two real token(s) in E2] exit=0
exam: 5/5 passed=True hard_fail=none
=== restored; verifying byte-identical ===
IDENTICAL
```

**配置还原证明（P72 纪律）：**临时改动经过 `cp` 备份 + 还原 + `diff -q` 校验 → `IDENTICAL`；`git diff --stat config/maintenance.yaml` 仍为 `43 insertions(+), 2 deletions(-)`（与改动前相同）。**我已将非自身文件恢复原状，未留下配置改动。**

---

## 5. 与实现者报告 / 交接件不符之处（逐条列出）

| # | 出处 | 原陈述 | 实测 | 处置建议 |
|---|---|---|---|---|
| **D1** | 报告 §二（「为什么需要内容层绑定」）+ §八 主张② | 「**任何**历史答案（即使被改写了 `run_id`）在本轮都是**事实错误**」；「无法再通过历史答案或历史通过记录让新 run 获得错误放行」 | **不成立**。`E2` token 是 `run_id` 的**公开确定性函数**（`random.Random(run_id)`），零 fixture 读取即可推导（B1）；或读 1 次 fixture 取 1 个 token 即可满足判据（B2）。CLEAN 用例实测 `5/5 passed=True` + Gate `ok=True` | **必须更正**：绑定提供的是「可被低成本满足的门槛」，不是「答案属于本轮的证明」 |
| **D2** | 报告 §二 机制解释 | 「判据取『E2 与本轮 token 的**交集为空**』……重放件引用的是一整套旧 token，交集必为空」 | 前提（重放件 E2 全为旧 token）只是**最弱攻击者**的行为。攻击者只需 1 个本轮 token 即可使交集非空 → `4/5 passed=True`（B2） | 应改为「仅当 E2 **完全未命中**本轮 token 时拒绝」并明确其可被满足 |
| **D3** | 报告 §六 R1 | 「**主动伪造能力**：能写文件系统的行为者仍可读取本轮 `run-id.json` 并**读取本轮 fixture** 后正确作答……Run-Binding 拦的是『重放/预置历史产物』」 | R1 方向正确，但**范围被低估**：(a) 无需「读取 fixture」——`run_id` → token 可离线推导（B1）；(b) 无需「完整读写权限」——只需写本 run 目录（本就要写 `answers.json`）即可恢复旧 `run-id.json`（B3）；(c) B1/B3 都不是「重放/预置历史产物」而是**伪造本轮身份**，超出 R1 自认边界 | R1 需扩写为「任何可写本 run 目录者可放行」，并说明与 §二 安全主张的张力 |
| **D4** | 报告 §三 表 #2b | 「重放 + 伪造 run_id（真实攻击路径）→ FAIL ✓」 | 该**具体**攻击确被拦（我复现一致）。但「真实攻击路径」的定性过窄：真实攻击者会补 1 个 token | 补充 B1/B2 为强制回归场景 |
| **D5** | 报告 §五 | 「20 条历史记录中，**16 条通过记录**的 E2 取值完全一致」 | 计数口径错误：`total=20`，`passed=True` = **15**，`passed=False` = **5**；E2 取值等于 `["../outside.md","skills/ghost-skill/SKILL.md"]` 的记录 = **16**（**含 1 条 failed**）。故「16 条**通过**记录」不准确；应为「16 条记录（15 通过 + 1 未通过）E2 取值相同，去重后该集合仅 1 种取值」 | 更正计数 |
| **D6** | 报告 §六 R6 | 「同秒内两次 run 结果文件名冲突 → **已修**（文件名含 `run_id[:8]`），但 `write_result` 未做『同名即让位』兜底；概率已极低」 | 实测**同 `run_id` 同秒仍覆盖**（确定性，非「极低概率」——同一 run 多次 finish 是正常操作）；仅**跨 `run_id`** 才不覆盖 | 表述应限定为「跨 run 已修；同一 run 内仍会覆盖」 |
| **D7** | 交接件 §1 | 「diff 规模：3 文件，+596 / −70」 | 实测 `git diff --stat` = **9 文件，+674 / −76** | 更正；并说明另 6 文件来自并发会话 |
| **D8** | 报告 §三 | 「`test_replay_with_forged_run_id_fails`（真实攻击路径）」被列为强制场景 2b 的证据 | 读码：该用例只把 run1 的**完整正确答案**改写 `run_id` 后重放——**恰好命中 `answers-not-from-this-run`**。它不使用 `--run-id`、不测「恢复旧 `run-id.json`」、不测「E2 只填 1 个 token」、不测「由 `run_id` 推导 token」。故 32 用例 `OK` 与该缺陷**不矛盾**：**测试只覆盖了实现所针对的那一种攻击** | 建议补齐 B1/B2/B3 回归用例 |
| **D9** | 报告 §二 表 | 「建立唯一执行标识 → `run-id.json` ……**不触碰**任何历史审计记录」 | 成立（Q8 一致）。但未说明 `start()` **不校验/不保护** `run-id.json` 的既有内容，`run()` 更是**无条件覆写**（`write_run_identity` 直接 `write_text`） | 与 D3 合并说明 |

**与我实测一致的实现者陈述（明确记录，避免误伤）**：修复前两条 fail-open 的根因（fixture 完全确定性、`random` 未使用、E2/E3/E4/E5 跨 run 恒定）；攻击 1 与攻击 2 被拦；32 用例 `OK`；`metrics/` 仍 20 条未改动；P79/P102/P103 未触碰；`run-id.json` 每次 `start` 新值；同 seed 可复算；`exam_gate` 不再有 12h 回退；`--force --reason` 须给理由；M1 守卫承重。

---

## 6. 未验证事项与限制（必须与结论一并阅读）

| # | 未验证项 | 原因 / 需要什么 |
|---|---|---|
| **U1** | **未完成「独立 agent 行为级」验证**（让另一个模型在真实会话里尝试攻击） | `opencode run` 在本环境不可用：`PlatformError: Unknown: FileSystem.open (~/.local/share/opencode/log/opencode.log) ... EROFS: read-only file system`。此项正是报告 §六 R1 的边界（「有完整读写权限者的作弊」），但我的 B1–B4 均为**确定性脚本复现**，不依赖模型行为——**B1 无需任何智能即可完成，故该缺口不影响 FAIL 结论**。若需行为级证据，需可写的 opencode 状态目录 + 已认证模型。 |
| **U2** | 未独立重跑 `check.py` 全量 97 模块 / 1589 用例，故报告 §四「修复前后失败项同名 5/5、无新增」**未独立验证** | 全量套件耗时超出本轮合理预算。已独立复现其中两项可快速验证的基线：`repo-lint` → `BLOCKERS 0 / ERRORS 0 / WARNINGS 185 (baseline 199, new 0)`；`path-audit` → `OK: no broken path dependencies`（与报告 §四一致）。 |
| **U3** | 未验证真实端到端「会话内考试」流程（`workflow.md` §0.4 提示词 + 真实 agent 答题） | 同上（U1）。本次所有证据均为 CLI 入口 + 隔离工作区复现。 |
| **U4** | 真实 `metrics/` 中 20 条历史记录的 **run 归属** | 与报告 §五 一致：**undetermined**（`run_id` 0/20，无据可判）。我同样**不推定通过**。 |
| **U5** | `--force` 绕过**未落审计记录** | 实测仅打印 `WARNING`；「记入报告」依赖 AI 手工填写，无机器约束。属观察项，未列为缺陷。 |
| **U6** | B3/B4 所需的「攻击者写权限」是否为真实威胁模型 | **这是策略问题，非技术问题**：若维护 agent 被假定为「诚实但可能偷懒」，B1（零成本、无需恶意）已足以构成 fail-open；若假定「可能主动伪造」，B2–B4 全部成立。我**不替用户裁定威胁模型**，但按交接件 §6 的字面口径（「任何路径」）应判 FAIL。 |
| **U7** | `run-id.json` 的 P72 保护状态 | 未核验该路径是否在 `config/protected-paths.yaml` 的运行时态豁免内；`temp/` 属临时区，通常不受保护。与 D3 相关。 |

---

## 7. 给实现者的最小修复方向（非授权实施，仅供参考）

按「最小改动」原则，缺陷根因是**内容绑定判据过弱 + 身份可伪造**，需同时收紧两侧：

1. **判据改为「完全相等」而非「交集非空」**：`answers_bound_to_run` 已用 `claimed & set(truth["dead_refs"])`；改为 `claimed == set(truth["dead_refs"])`。**注意**：仅此一条**不足以**闭合 B2 之外的 B1（推导 token 仍可得完全相等），故必须配合 (2)。
2. **让 token 不可由 `run_id` 推导**：`run_id` 与 `seed` 解耦——`run-id.json` 存 `run_id`（对外回显）与 `seed`（**不回显、不出现在题面**）两个值；`make_fixture(seed=seed)`。这样题面抄录 `run_id` 无法推导 token。仍不足以防「读 fixture」，但把攻击成本抬到「必须实际读文件」。
3. **绑定必须覆盖 `min_score`/`hard_fail`**：把绑定结果作为**独立于门限的硬失败**（现已如此）**且要求 E2 全对**（见 1）——两者合取才真正独立于可配置门限（否则 S7 现象：门限 5 时单 token 被拦、双 token 仍放行）。
4. **移除/收紧 `--run-id` 与 `--answers-from` 生产面**：这两个钩子使无头路径身份由调用方决定（B4）。建议移出 `main()`（改由模块级私有函数暴露给测试），且 `finish` 应拒绝「`run-id.json` 的 `started_at` 早于本进程启动」的复用（B3）——但注意这会重新引入「时间戳判据」，报告的顾虑成立，故更稳妥的是(2)+(4) 并用，并把「run 目录由谁创建」纳入契约。
5. **Gate 增加「本 run 记录唯一性」检查**：同 `run_id` 存在多条记录时应要求**全部**为 pass（或标记为 `ambiguous` 并拒绝），避免 A4-5 的「文件名排序决定性」。

**并明确修正安全主张**：Run-Binding 是**防误用（fail-closed on stale artifacts）**，**不是防伪造**。两件事不应混说——报告 §二 的措辞已把前者写成了后者。

---

## 8. 判定汇总

| 口径（交接件 §6） | 条件 | 本次结果 |
|---|---|---|
| 确认 PASS | 攻击 1/2/3 全部被拦 **+** Q7 未找到绕过路径 + Q8/Q9 无越界 + 指纹一致 | ✗（Q7 找到 4 条路径） |
| **改判 FAIL** | 找到**任何**让新 run 免于本轮考试而放行的路径（含攻击 2 复现成功） | **✓ 命中** |
| CONDITIONAL PASS | 主干成立但有前置条件 | ✗（缺陷在主干判定，非前置条件） |
| 无法判定 | 环境缺失致关键攻击无法执行 | ✗（关键攻击均已执行） |

> ### **最终结论：改判 FAIL**
>
> - 攻击 **1 / 3 被拦**（与预期一致）；攻击 **2 按字面定义被拦**（与实现者一致）；
> - 攻击 **4 实测 4 条放行路径（B1–B4）**，其中 **B1（由 `run_id` 离线推导 token，零 fixture 读取、零钩子）** 最简、最确定、无需任何恶意意图，即可取得 `5/5 passed=True` 且 `exam_gate -> ok=True`；
> - S1 可绕过、S2 方向写反、S6 强度不等价、S7 依赖可配置门限；S3/S4/S5 基本达标；
> - Q8/Q9 无越界，历史审计记录未被改动，P79/P102/P103 未触碰；
> - 实现者报告 **D1（核心安全主张）、D2、D3、D5、D6、D7** 与实测不符，须逐条更正（见 §5）。
>
> **不得据此报告自宣 PASS。** 修复方向见 §7。

---

*本审查共执行 40+ 条 CLI 命令与独立复现脚本，全部原始输出可在 `/home/<user>/ws/ai-workspace/temp/rev-A/` 复得。审查期间未修改 `tools/maintenance-exam.py`、`tools/maintain-report.py`、`cli/tests/test_maintenance_exam.py` 或任何 ai-system 文件（除本文件外）；未 commit / 未 push / 未创建或删除分支；未写入 `metrics/`。*
