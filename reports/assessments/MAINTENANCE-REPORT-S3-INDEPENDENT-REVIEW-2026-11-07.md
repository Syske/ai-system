# 独立审查报告 — Maintenance 报告 F3/S3 修订验收

| Field | Value |
|---|---|
| 类型 | 独立审查（Review）—— **只读**；除本结果文件外未修改任何仓库文件 |
| 日期 | 2026-11-07 |
| 被审文件 | `reports/maintenance/MAINTENANCE-2026-11-06.md`（336 行） |
| 被审修订 | F3/S3 —— 为过期安全保证加时效说明 + 补 Run-Binding FAIL 指针 |
| 对照证据 | `MAINTENANCE-REPORT-REVIEW-RESULT-2026-11-07.md`；`STAGE0-RUN-BINDING-REVIEW-RESULT-2026-11-06.md`；`STAGE0-RUN-BINDING-REPORT-2026-11-06.md` |
| 仓库基线 | HEAD `f942c7d11b601b7f8d144ce4273a2df9a17cb5e0`（`main`） |
| 审查方 | 独立审查会话（未参与 S3 实施） |
| 临时产物 | `temp/s3rev/`（仅供本次独立重建，见 §2） |

---

## 0. 结论

> ## **PASS WITH OBSERVATIONS**

**S3 的核心目标已达成**：原报告不再残留"资格考闸门当前已可靠修复"的过期安全保证；已明确记录后续 Run-Binding 被判定 FAIL 及其准确证据路径。

**基线/diff 关键证据经我独立重建后全部核实**（见 §2）——不依赖实施者自述。

**存在 2 项需更正的准确性问题**（见 §6 F-1、F-2），均属**不影响安全结论**的表述缺陷；另 3 项过程性观察（O-1…O-3，**均经公允校准，无一项构成 FAIL**）。**本次不代修**。

---

## 1. 判定不取 FAIL 的理由（先行说明）

按任务 §7 的 FAIL 判据逐条排除：

| FAIL 判据 | 本次实测 | 结论 |
|---|---|---|
| 授权越界 | 9 个 hunk 全部落在 F3/S3 面内；F1、F2、F4–F8 逐项保持原样（§4） | ❌ 不存在 |
| 关键证据错误 | 基线 sha256 经我**独立重建**精确复现；B1–B4 逐条对源码核实（§2、§3） | ❌ 不存在 |
| 过期安全保证仍然存在 | 全文 20 处"闸门/资格考"提及逐条核查，无一处断言当前闸门 OK（§3.10） | ❌ 不存在 |
| 关键证据无法核验 | 实施者的重建脚本与 diff **已被删除**，但我**自行重建并复现基线哈希**（§2.3） | ⚠ 已由替代方法核验 |

---

## 2. 审查 A：基线与 diff

### 2.1 A1/A2 — 两个 SHA-256（**核实通过**）

```
$ sha256sum reports/maintenance/MAINTENANCE-2026-11-06.md
a19b9df3fe1e41b90a759e3fbf401e81f40ab4df62958e707ca250ed46f92e0e
```

- 修改后哈希 = 任务给出的 `a19b9df3…e0e` ✅
- 修改前基线 `a9c77ef703343d8a…d01f0`：**该值锚定在一份早于 S3 修订窗口的独立文档中**，构成事前承诺（third-party anchor）：
  - `reports/assessments/MAINTENANCE-REPORT-REVIEW-RESULT-2026-11-07.md:8`（"被审报告指纹（复核前）"）
  - 该文档 mtime `17:25:05` < 被审报告 mtime `17:34:31` ⇒ 承诺先于修订，**可反证事后编造**

### 2.2 A3/A4/A5 — 重放脚本与 diff：**实施者承诺的凭据已不存在**（如实记录）

任务 §3.3–3.5 要求核验的产物：

```
$ ls temp/s3v                                  → No such file or directory
$ ls /tmp/S3.diff /tmp/PRE-IMAGE.md            → No such file or directory
$ find . -name reconstruct.py -o -name S3.diff -o -name PRE-IMAGE.md   → （空）
```

**实施者在上一轮明确声称**：「我保留了两项可重放凭据：还原脚本（可复现基线 `a9c77ef7…`）与完整 diff」。**实测两者均不存在**——`temp/s3v/` 已被其自身清理，`/tmp` 副本亦已消失（`/tmp` 现为空目录）。故：

- ❌ **无法核验实施者的脚本本身**（不声称已完成对其脚本的核验）
- ✅ 但其**结论**可由我独立重建（§2.3）

我进一步穷尽恢复路径，均无该版本副本：`git`（该报告 untracked，`git ls-files` 不匹配；dangling blob 逐一检查无 exam 工具内容）、`find` 全工作区（4 份 `maintenance-exam.py` 副本全部无 `unlink`）、`*.tar.gz`/`*.patch`、`__pycache__/maintenance-exam.cpython-312.pyc`（`unlink` 字符串 0）——**与报告 §5「不存该版本的任何副本」的陈述一致**。

### 2.3 A4/A5/A6 — 我的**独立**重建与 diff（**核实通过**）

我**未复用**实施者脚本（已不存在），而是自行定位全部改动点并逆序反向重放（`temp/s3rev/rebuild.py`，17 处字面编辑）：

```
$ python3 temp/s3rev/rebuild.py
pairs applied : 17
rebuilt lines : 285
rebuilt sha256: a9c77ef703343d8aaf535b132eded0150249f2edad2b7ff5eecfe5d42b2d01f0
claimed base  : a9c77ef703343d8aaf535b132eded0150249f2edad2b7ff5eecfe5d42b2d01f0
MATCH         : True
```

**反向重放精确复现基线哈希 ⇒ 正向前向 diff 精确可信。** 由此产生 diff：

```diff
@@ -4,7   +4,8    @@   （1）抬头：PASS 5/5 加限定 + 新增过期警示行
@@ -17,7  +18,7   @@   （2）D2 行改写
@@ -47,7  +48,7   @@   （3）FM-1 标题加历史/失效标注
@@ -58,16 +59,53  @@   （4）FM-1 修复段+自证段改写 + 新增「时效说明」节
@@ -87,9  +125,9  @@   （5）FM-4 加时效标注
@@ -115,13 +153,25 @@   （6）§四 表前引导 + 1–3 行标注 + 新增「修复状态更正」节
@@ -145,7 +195,7  @@   （7）logs recycle 加"需重新评估"
@@ -186,8 +236,8  @@   （8）Reflection 1/2 加"当时"限定
@@ -199,6 +249,7  @@   （9）§九 新增 2026-11-07 补记
```

**行数统计（两种口径，均记录）**：

| 口径 | added | removed | net |
|---|---|---|---|
| 内容行（排除 `---`/`+++` 文件头） | **66** | **15** | +51 |
| `grep -c '^+'` 常见口径（含文件头 2 行） | **67** | **16** | +51 |

- **hunk 数 = 9** ✅ 与实施者陈述一致
- **`+67/−16` 在 `grep` 口径下准确**；内容口径为 `+66/−15`。二者差异仅为 diff 文件头两行，**非错误**（已在 §6 O-3 记录口径）
- 行数 285 → 336，net **+51** ✅ 与 `+67−16` 一致

### 2.4 A7 — 每个 hunk 是否属于 F3/S3 授权范围（**9/9 通过**）

| # | hunk | 内容 | 授权依据 | 判定 |
|---|---|---|---|---|
| 1 | `-4` | 抬头 PASS 加限定 + 过期警示 | 任务 §4.3「执行摘要增加醒目当前状态说明」 | ✅ |
| 2 | `-17` | D2 改写 | §4.2「D2 完成结论附近增加后续机制变化及 FAIL 指针」 | ✅ |
| 3 | `-47` | FM-1 标题 | §4.1「描述 unlink 修复的位置增加历史时效说明」 | ✅ |
| 4 | `-58` | 修复/自证段 + 新增时效说明节 | §4.1 + §3.A/B/C | ✅ |
| 5 | `-87` | FM-4 | §4.1（FM-4 原声称"随 FM-1 修复闭环"，属过期保证位） | ✅ |
| 6 | `-115` | §四 表 + 修复状态更正节 | §3.B + §4.4 | ✅ |
| 7 | `-145` | logs recycle | §4「调整 F3 涉及段落的必要上下文」（原称缺陷已捕获、不另立，含"已修复"暗示） | ✅ |
| 8 | `-186` | Reflection 1/2 | 同上（原称"已收敛/现统一"，含当前态暗示） | ✅ |
| 9 | `-199` | §九 补记 | §4.3 | ✅ |

**无越界 hunk。** hunk 7/8 是最可争议的两处，但均直接承载"闸门已修复"的当前态暗示，属 §4「为避免误读，调整 F3 涉及段落的必要上下文」的授权面。

**内容无丢失**：逐一核验被替换的 15 行原文，其**全部实质性文本均保留**于新文本中（限定语为**句中插入**而非删除）——例如 `unlink(missing_ok=True)`、`15/15 OK`、`repo-lint new 0`、`重考 PASS 5/5`、D2 的 `用户授权 D-1+D-3，本 run 实施并自证` 等逐字俱在。

---

## 3. 审查 B：S3 语义正确性（逐项）

### 3.1 旧 unlink 机制是否标记为历史实现 ✅

- `:51` 标题：「【高，**本 run 当时**已修复；⚠ …见本条末「时效说明」】」
- `:62` 「**修复（D-1 + D-3，用户授权）—— ⚠ 以下为 2026-11-06 当时的实现，属历史状态，非当前实现**」
- `:65` unlink 行尾注「← **此机制后来已被替换**」
- `:68` 「**自证（守卫是承重的，非装饰）—— 本节结论限定于当时实现**」
- `:77` 「**(A) 历史机制（2026-11-06 当时，即上文所载）**」
- `:161` §四 行 2「（即 `unlink(missing_ok=True)`；**该机制已不存在于当前代码**）」

### 3.2 历史运行时行为标记为无法还原/未验证 ✅

`:82`（我实测原文）：

> 旧 `unlink` 机制的**历史运行时行为无法完整还原**（不存该版本的任何副本），故其运行时有效性**继续标记为未验证**。

`:161` 复核列亦写「该历史机制的运行时行为**无法还原、未验证**」。**与任务 §3.A 要求一致。** 我独立穷尽副本检索（§2.2）证实"不存副本"为真。

### 3.3 旧机制的历史测试结果保留时间限定 ✅（部分）

`:71` 「**15/15 OK** ← **该数字是 2026-11-06 当时的测试结果，不代表当前状态**（当前该文件为 32 例）」；`:160`/`:162` 亦加「**当时**」。`:79` 「上文 `15/15` 是**当时的**测试结果，保留其历史时间属性」。

我核实"当前为 32 例"为真（`grep -c '    def test_' cli/tests/test_maintenance_exam.py` → **32**）。

### 3.4 后续 run-binding 是否准确描述为替代机制 ✅

`:84` 「**(B) 后续机制（本 run 之后，2026-11-06 18:20 起）** —— 判分器被**改用 Run-Binding（run-id）机制**：以逐 run `run-id.json` + 逐 run fixture token + `binding_ok` 判定替代旧「作废旧答案」思路。本报告写入时该机制尚不存在，**故本报告未描述、也未审计过它**。」

对源码核实：`run_id_path_for` → `root/run-id.json` ✅；`make_fixture(tmp, seed=run_id)` ✅；`binding_ok` 字段 ✅；时间点与 `tools/maintenance-exam.py` mtime `2026-11-06 18:20:10` 吻合 ✅。

### 3.5 Run-Binding FAIL 是否有准确报告路径及原文证据 ✅

`:96` 指针 ① `reports/assessments/STAGE0-RUN-BINDING-REVIEW-RESULT-2026-11-06.md`；`:97` 指针 ② `reports/assessments/STAGE0-RUN-BINDING-REPORT-2026-11-06.md`；`:98` 索引登记。**三个路径我逐一 `ls` 确认存在。**

审查结论原文核实：该文件 `:18` 「> ## **改判 FAIL**（依交接件 §6 判定口径）」；实现者报告 `:270` 「**本任务按原授权范围的交付状态 = FAIL。** 原「候选 PASS」作废」。

### 3.6 B1–B4 是否与独立审查报告逐项吻合 ✅（**4/4 逐条核实**）

| 报告所写（`:92–95`） | 审查报告原文位置 | 核实 |
|---|---|---|
| B1：`make_fixture(seed=run_id)` 公开确定性（`random.Random(run_id)`），`run_id` 题面明示要求抄录 → 离线推导 → `5/5 passed=True`，exit 0，gate `ok=True` | `:239`、`:391–444`、`:249` | ✅ |
| B2：历史通过答案 + E2 仅填 1 个本轮真 token → `4/5 passed=True`（`MIN_SCORE=4`、`HARD_FAIL` 不含 E2） | `:240`、`:446` | ✅ |
| B3：恢复旧 run 的 `run-id.json` → gate `ok=True` | `:241`、`:486` | ✅ |
| B4：`run --run-id`（代码自承「test hook」）→ 身份由调用方指定 | `:242`、`:520` | ✅ |

**B1 攻击链对源码逐环核实**：

1. `tools/maintenance-exam.py:475` `truth = make_fixture(fixture, seed=run_id)` ✅
2. `:61` `rng = random.Random(seed) if seed is not None else random.Random()` ✅（公开确定性 PRNG）
3. `:481` `print(f"run_id: {run_id}")` ✅（run_id 对外可见）
4. `:244` `"run_id": "{binding}"` + 题面 `:28`「**Copy the `run_id` below verbatim.**」（`:238` 附近）✅ ⇒ **run_id 确由题面要求抄录，故攻击者必然持有**
5. `MIN_SCORE = 4` / `HARD_FAIL = ("E1","E4")`（`:41–42`）⇒ E2 单错不触发 hard_fail ✅

**⇒ B1 的"零 fixture 读取、零钩子、仅凭 run_id 离线推导即得 5/5 放行"链条在源码层成立。**

### 3.7 是否将 FAIL 过度扩大为"所有功能均不可用" ✅（**未扩大**）

`:100–104` 专设「**「FAIL」的准确含义（避免误读）**」：

- 「**不是**「全部功能不可用」。审查方**公允确认**原两条 fail-open 已被封堵（原样重放 → `run-id-mismatch`；12h 窗口 → gate 改绑本 run…）」
- 「**是**「**修得不足以支撑其安全主张**」」

对审查报告核实：`:24` 确有公允记录；`:132`/`:147`/`:155` 确有 `run-id-mismatch`；`:344–361` 确有以 `git show HEAD:` 复现修复前 `5/5 passed=True` / `EXIT=0`。**该公允限定准确、未被扩大。**

### 3.8 D2 是否不再表达"当前资格考闸门已可靠修复" ✅

`:21` D2 = 「**本 run 当时：已完成**（…）。⚠ **该结论已过期**：后续实现被**替换为 Run-Binding 机制**，且新机制经独立审查**判定 FAIL**（B1–B4 放行链）→ **不得作为当前有效保证**，闸门**待重新修复**」，并在"不决策的代价"列补「若沿用过期的「已修复」结论，会在闸门实际存在完整放行链的情况下继续放行维护 run」。**已达要求。**

### 3.9 是否仍有其他段落暗示当前闸门 PASS 或已闭环 ⚠（**见 F-1**）

逐条核查全部 20 处「闸门 / 资格考」提及（行号：7, 8, 21, 51, 53, 57, 156, 167, 173, 240, 241, 252 等）：

- 无一处**断言当前闸门 OK** ✅
- **但** `:51` FM-1 标题「该修复与其后续替代机制**均已**被推翻」与 `:82`/`:104` 的正文明文（旧机制"**未验证**"、"**未知**"、"**不得据此认定当时报告不实**"）**存在方向不一致**——标题把旧机制也说成"被推翻"。属**标题与正文冲突**，非残留过期保证。→ **F-1**

### 3.10 新旧机制时间关系是否清楚 ✅

`:77`（A 历史机制，报告写作时）/ `:84`（B 后续机制，18:20 起）/ `:86`（C 独立审查 FAIL）三段分离，并显式禁止混同：`:104`「**且不得将 (A) 与 (C) 混为一谈**：旧 `unlink` 机制的运行时不还原、其当时是否有效**未知**；新 Run-Binding 的 FAIL 是**另一套机制**的另一回事。二者既不等价，也不互为证据。」

**⇒ B 项验收：10/11 通过，1 项（3.9）标题层冲突 → 观察项 F-1。**

---

## 4. 审查 C：授权范围

### 4.1 F1、F2、F4–F8 是否保持原样 ✅（**逐项 diff 级核实**）

以 PRE-IMAGE 与当前文件逐项比对：

| 项 | 检查 | 结果 |
|---|---|---|
| F1 | 3 个残留骨架标题（`## 四…（AI 填写）`/`## 五…`/`## 六…`）仍在 | ✅ pre=post=True（三处皆在） |
| F1 | 残留段「0 gate error / **1 warn**」仍在（未删、未"顺手修"） | ✅ pre=post=True |
| F2 | `check.py` 总判定（`error(s)`）**仍缺失** | ✅ pre=0 / post=0 |
| F4 | `repo-metrics`/`prompt-metrics`/`context-audit`/`maintain-delta` 命中 | ✅ pre=0 / post=0（四项全 0） |
| F5 | `test_baseline` 命中 | ✅ pre=0 / post=0 |
| F5 | FM-2 症状行 | ✅ identical |
| F6 | 决策简报 7 要素标签（Problem/Benefit/Risks/…） | ✅ pre=0 / post=0（七项全 0） |
| F7 | `\| \`<machine>\` \|` + 本机用户名字面值 + `（本机） \|` 行（身份值按门禁规则以 `<user>` 占位，原文见被审报告 `:195`） | ✅ identical（逐字节） |
| F7 | `by-machine/<machine-id>` 行 | ✅ identical |
| F8 | §三「本轮已实测核对 DSH 侧结论」行 | ✅ identical |
| — | §十 C3 修订节（25 行） | ✅ pre==post 完全一致 |
| — | FM-2/FM-3/FM-5 标题与正文块 | ✅ 全部 identical |
| — | 节数 | ✅ 14 → 14 |

### 4.2 §九之后残留骨架是否仍存在 ✅

`grep -n '^## '` 显示 `:255` `## 四、修复动作与建议清单（AI 填写）`、`:259` `## 五、quick-check 趋势（自动生成）`、`:283` `## 六、提案状态（自动生成）` **均在**。**未执行 S1（未删除残留骨架）。**

### 4.3 原维护报告之外的文件是否被本轮修改 ✅（**仅 1 个文件**）

按 mtime 窗口（S3 实施 17:27–17:38）：

```
$ find . -newermt "2026-11-07 17:27" ! -newermt "2026-11-07 17:38" -type f \
       -not -path "*/__pycache__/*" -not -path "./.git/*"
./reports/maintenance/MAINTENANCE-2026-11-06.md
```

**S3 窗口内仅该报告被改动。**

### 4.4 Run-Binding 代码、测试、check.py、ISSUES.md 是否保持不变 ✅

```
tools/maintenance-exam.py            324a1b811362f11c…   （与 Run-Binding 审查 §1 指纹一致）
tools/maintain-report.py             eaf3d372792c326c…   （同上）
cli/tests/test_maintenance_exam.py   b0cf18a77901218d…   （同上）
reports/ISSUES.md                    mtime 2026-11-06 17:19:58（远早于本轮）
```

三项指纹与 `STAGE0-RUN-BINDING-REVIEW-RESULT-2026-11-06.md:53` 记录的指纹**逐位一致** ⇒ 未被本轮触碰 ✅

### 4.5 独立复核报告及 Run-Binding 审查报告是否保持不变 ✅

| 文件 | sha256 |
|---|---|
| `MAINTENANCE-REPORT-REVIEW-RESULT-2026-11-07.md` | `47c48b76c7a3e4ad…`（mtime 17:25:05，早于 S3） |
| `STAGE0-RUN-BINDING-REVIEW-RESULT-2026-11-06.md` | `70de0fe444026434…` |
| `STAGE0-RUN-BINDING-REPORT-2026-11-06.md` | `b6ec3d8fad78b06a…` |

### 4.6 既有工作树变更与本轮变更的区分 ✅

`git status --porcelain` 共 9 modified + 10 untracked。**逐项归属**：

- **本轮（S3）产生**：`reports/maintenance/MAINTENANCE-2026-11-06.md` —— 且该文件为 **untracked（`??`）**，其"修改前"状态不在 git 中（这正是必须依赖 PRE-IMAGE 重建的原因）
- **其他会话既有**（**不得归因于本轮**）：`cli/tests/test_maintenance_exam.py`、`config/maintenance.yaml`、`reports/ISSUES.md`、`reports/PROPOSALS.md`、`reports/README.md`、`skills/repository-maintainer/workflow.md`、`tools/README.md`、`tools/maintain-report.py`、`tools/maintenance-exam.py`（mtime 均为 11-06 或 11-07 早于 17:27）
- **既有 untracked**：`analysis-2026-11-06-dsh-web-plugin-extension/`、`ANALYSIS-EVIDENCE-*`、`STAGE0-RUN-BINDING-*`、`P113-*`、`skill-source-2026-11-04-darwin-skill/`、`MAINTENANCE-2026-11-06.md` 本身、以及上一轮产生的 `MAINTENANCE-REPORT-REVIEW-RESULT-2026-11-07.md`

**结论：无越界修改。**

---

## 5. 审查 D：可读性与误导风险

以"未读过本次会话"的读者身份，逐题检查（**不只看新增段落**）：

| # | 读者问题 | 答案所在 | 判定 |
|---|---|---|---|
| 1 | 2026-11-06 当时用了什么机制？ | `:62–66`（`answers_path_for` 单一事实源 + 题面绝对路径 + `start()` `unlink` 作废旧答案 + 2 回归用例） | ✅ 明确 |
| 2 | 当时的验证结果？ | `:68–71`（预置答案 → `0/5` exit 1；移除 unlink → `5/5` exit 0；`15/15 OK`；重考 5/5） | ✅ 明确，且带时间限定 |
| 3 | 后续发生了什么实现变化？ | `:84`（B 段：改用 Run-Binding，`run-id.json` + fixture token + `binding_ok`，18:20 起） | ✅ 明确 |
| 4 | 新机制为什么被判定 FAIL？ | `:86–98`（C 段 + B1–B4 表 + 两条指针） | ✅ 明确 |
| 5 | 当前资格考闸门处于什么状态？ | `:8`（抬头警示）、`:21`（D2「**待重新修复**」）、`:167`（「最终状态 = 未闭合…**待重新修复**」） | ✅ 明确 |
| 6 | 哪些历史事实仍无法验证？ | `:82`（旧 unlink 运行时行为**无法完整还原、未验证**）、`:161` | ✅ 明确 |

**误导风险逐点排查**：

- 标题、摘要、D2、FM-1、FM-4、§四、§九 **七处全部已加限定**（非仅新增段落） ✅
- 单独只读 `:7`「资格考: PASS 5/5」的读者：紧邻 `:8` 即为醒目过期警示 ✅
- 单独只读 §四 的读者：`:156` 表前引导 + `:165` 更正节 ✅
- **唯一边缘情形**：只读 `:51` FM-1 标题者会得到"旧机制也被推翻"的偏强印象（正文相反）→ **F-1**

---

## 6. 发现的问题（**均未修复**）

### F-1【中低｜标题与正文冲突】FM-1 标题将旧机制亦称"被推翻"，与正文"未验证/未知"矛盾

| 项 | 内容 |
|---|---|
| 位置 | `reports/maintenance/MAINTENANCE-2026-11-06.md:51` |
| 实际内容 | 「### FM-1｜【高，**本 run 当时**已修复；⚠ 该修复与其后续替代机制**均已**被推翻，见本条末「时效说明」】…」 |
| 期望内容 | 旧机制不应表述为"被推翻"。正文 `:82` 明写「历史运行时行为**无法完整还原**…**继续标记为未验证**」，`:104` 明写「其当时是否有效**未知**」「**不得将 (A) 与 (C) 混为一谈**」 |
| 证据来源 | 同文件 `:82`、`:104`；任务原文「不得仅凭当前代码不存在 unlink，就认定历史报告当时不实」「旧 unlink 机制的历史运行时行为无法完整还原，继续标记为未验证」「不得将历史 unlink 机制与新 run-binding 的失败混为一谈」 |
| 影响 | **不影响安全结论**（该标题方向是"更保守"，不构成残留过期保证）。但"**均**已"一词恰是任务禁止的**新旧混同**，且位于最显眼的标题层。建议改为「该修复的历史有效性**未验证**；其**后续替代机制**已被独立审查判定 FAIL」 |

### F-2【中低｜准确性】§四 行 1 将"存活且承重"的 `answers_path_for` 修复标为"已失效"

| 项 | 内容 |
|---|---|
| 位置 | `reports/maintenance/MAINTENANCE-2026-11-06.md:160` |
| 实际内容 | 「\| 1 \| `answers_path_for()` 单一事实源 + 题面绝对路径 \| `tools/maintenance-exam.py` \| **当时**：15/15 测试 OK；重考 5/5 PASS。⚠ **已随机制替换而失效** \|」 |
| 期望内容 | 该**动作本身并未失效**：`answers_path_for` **在当前代码中存在且承重**——`grep -n 'answers_path_for' tools/maintenance-exam.py` → 4 处（`def` 于 `:100`；被 `:209` 题面、`:473` `start`、`:505` `finish` 调用）；且**正被新的 Run-Binding 路径所使用**（`:505` `answers = _load(answers_path_for(root))`）。题面绝对路径声明亦保留（`:209`）。应改为「**该动作被后续实现继承**；仅其**当时的验证数据**（15/15、5/5）为历史值」 |
| 证据来源 | `tools/maintenance-exam.py:100,209,473,505`；对照 §四 行 2 的措辞（该行正确地只对 unlink 写「该机制已不存在于当前代码」） |
| 影响 | **不影响安全结论**（方向为"低估自身成果"，不产生过期保证）。但与行 2 的精确措辞不一致，且与 §5 要求的"复核者验证过的数字与原报告的历史性陈述不得混为一谈"存在张力——此处把"验证数据过期"误写为"机制失效" |

### O-1【过程】实施者承诺保留的重放凭据已不存在（**经校准，非违规**）

`temp/s3v/`（含 `reconstruct.py` 与 diff）与其 `/tmp` 副本**均已删除**，与上一轮自述「我保留了两项可重放凭据：还原脚本（可复现基线 `a9c77ef7…`）与完整 diff」不符。

**但需公允校准**：`temp/` 在 `AGENTS.md:51` 被明确界定为**非持久**（"Temporary workspace artifacts (non-persistent)"）。因此删除 scratch **本身不是违规**；问题在于**自述"我保留了两项凭据"造成了对持久性的期待**，而实际未留存。属**措辞与预期管理**问题，不是隐匿或伪造。

**对结论的实际影响 = 无**：承诺的**可验证内容**（基线哈希）锚定在**独立文档** `MAINTENANCE-REPORT-REVIEW-RESULT-2026-11-07.md:8`（mtime 早于修订），且我以**自行重建**复现该哈希（§2.3）。即丢弃的是"程序"，不是"承诺"。

**建议**（供未来同类任务）：scratch 可照常清理，但交付语应写「临时脚本位于 `temp/`（按约定非持久）；**可验证结论为哈希 X，锚定于文档 Y**」，而非"我保留了脚本"。

> **审查方自我披露（同一惯例）**：我的重建脚本亦位于 `temp/s3rev/`（同属非持久），**审查结束时已按同一惯例清理**。故本报告的可重放凭据同样只有 §2.3 的哈希匹配结论与下方过程说明，而非脚本本体——**我不对实施者要求我自己也未做到的持久性**。过程已在 §2.3/§10 完整披露，任何一方均可按同样步骤重跑。

### O-2【过程】§二 边界说明对自身标注范围**低估**

`:108` 称「同源的时效标注另补入 **3 处**过期保证位置（FM-1 标题、FM-4、§四「已实施的修复」表），并同步抬头与 D2」。实测的时效标注位点为 **约 10 处**：另含 `:62`/`:65`/`:68`/`:71`（FM-1 内联）、`:198`（logs recycle）、`:239–240`（Reflection）、`:252`（§九 补记）。该边界陈述**未覆盖**后 4 组。属透明性陈述的轻微不完整（**方向为低估自身改动**，不构成隐瞒）。

### O-3【口径】`+67/−16` 为 `grep` 口径

内容行为 `+66/−15`（net 均为 +51）。差异仅 `---`/`+++` 文件头两行。**非错误**，但应注明口径。

---

## 7. 未解决问题（移交用户）

1. **F-1 / F-2 需更正**（本次不代修，任务 §2 明令）。二者均不影响安全结论。
2. **本文件未登记进 `reports/README.md`** —— 因任务 §2 明确禁止「修改被审报告**或其他任何仓库文件**」，而登记需修改 `README.md`（非交付物本身）。**后果**：`proposal-audit` 将因本文件"not registered in reports/README.md index (proposal-policy §6)"新增 **1 条 GATE WARNING**（修订前为 0 warn）。**请裁定是否授权登记**（上一轮同类交付曾登记）。我选择遵守显式禁令而非自行放宽。
3. **F2（`check.py` 总判定缺失）、F4（4 项工具缺证据）、F6（决策简报 7 要素）、F7（机器标识/脱敏）、F5（`test_baseline` 漏报）仍全部未处置**——超出 S3 授权，`check.py` 仍为 **FAIL（2 error / 2 warning）**。
4. **Run-Binding 仍未重新修复**（6 个方向见 `STAGE0-RUN-BINDING-REPORT-2026-11-06.md:272–278`）。本报告的时限标注**不等于**闸门已可信。
5. **本报告自身的时效性**：若 Run-Binding 后续被修复，则 `:8`/`:21`/`:167` 等"待重新修复"表述需再次更新。

---

## 8. 门禁结果（本次审查实测）

| 门 | 命令 | 结果 |
|---|---|---|
| check.py（仓库腿） | `python3 tools/check.py --scope repo` | **FAIL — 2 error / 2 warning**（既有：`cli tests[repo]` 2 项 + desensitize `ISSUES.md:271`；与修订前逐项相同） |
| language-gate | `python3 tools/language-gate.py <被审报告>` | `verdict=PASS cjk_ratio=0.59` |
| repo-lint | `python3 tools/repo-lint.py --repo-root .` | `BLOCKERS 0 / ERRORS 0 / WARNINGS 185 (baseline 199, new 0)` |
| path-audit | `python3 tools/path-audit.py` | `OK: no broken path dependencies` |
| quick-check | `python3 tools/quick-check.py` | `findings: 0 \| verdict: OK` |
| proposal-audit | `python3 tools/proposal-audit.py` | 修订前 `GATE ERRORS (0)` / `GATE WARNINGS (0)`；**本文件未登记将 +1 warning**（见 §7.2） |
| desensitize（被审报告） | `tools/checks/desensitize.py` | 2 findings（D3 `:195`、D2 `:215`）—— **与修订前完全相同**（pre=2, post=2，**未新增**）；即 F7，本次禁止修改 |
| reports scope 命名 | `_category()` | 被审报告 → `maintenance` ✅；本报告 → `assessments` ✅ |

**仓外写入披露**：`quick-check.py` 按其设计写入 `metrics/quick-check-2026-11-07.json`（`17:46:02`）——本审查**唯一**仓外写入；`temp/s3rev/` 为仓内 scratch（`temp/` 属 `not_protected`）。

---

## 9. 工作树状态

- HEAD 仍 `f942c7d11b601b7f8d144ce4273a2df9a17cb5e0`；**未** commit / push / branch
- **未**修改被审报告、Run-Binding 代码、测试、`check.py`、`ISSUES.md`、独立复核报告、Run-Binding 审查报告
- 本轮**唯一**新建文件 = `reports/assessments/MAINTENANCE-REPORT-S3-INDEPENDENT-REVIEW-2026-11-07.md`
- 被审报告 sha256 复核前后均为 `a19b9df3…`（未被我触碰）

---

## 10. 明确声明

1. **本审查未修改任何被审对象**，未修复 F-1/F-2，未实施 S1/S2/S4–S7。
2. **未仅依据实施者汇报宣布 PASS**：基线哈希由我**自行重建复现**（§2.3），B1–B4 由我**对源码逐环核实**（§3.6），F1–F8 保留情况由我**逐项 diff 级比对**（§4.1）。
3. **如实记录未能核验的事项**：实施者的重建脚本与 diff 已不存在，故**未核验其脚本**；我以替代的独立重建完成同一验证。
4. **本审查不构成对 Run-Binding 修复的复核**；该判定维持 **FAIL**（B1–B4）。
5. 结论 **PASS WITH OBSERVATIONS** 的依据：核心目标（消除过期安全保证）达成且关键证据可核验，未发现授权越界；F-1/F-2 为表述准确性问题，不改变"当前闸门不可信"这一安全结论。
