# 系统巡检报告 — 2026-11-03（on-demand · 四项 WARN 风险收敛）

- 类型: 系统巡检（MAINTENANCE）· 风险收敛（非架构改造）
- 模式: on-demand；Scope = 2026-11-03 DeepSeek 源码研究巡检中提出的 **W1–W4** 四项 WARN
- 仓库: `ai-system`，分支 `main`，HEAD `1b7c9823e2191d5ee2eab7c516861f77f2ea738d`（`origin/main` 落后 0 / **领先 16**）
- 前序报告: `maintenance/MAINTENANCE-2026-11-03-on-demand-deepseek-source-research.md`
- 本轮性质: **取证 + 备份 + 方案**。零生产代码修改、零提交、零删除、零 stash。
- 明确不做: 不重开 MVP-0 / 不裁定 D-2 / 不动 P79·P102·P103 / 不改 Super Agent 研究结论 / 不清理无关文件

---

## 决策简报（Decision Brief）

1. **问题** — 四项 WARN 中哪些已经可以安全消除、哪些必须由你决定：W1 是**丢失风险**（已给出可验证备份），W2/W3/W4 都卡在"改动落在 P72 受保护路径或需要数据变更"的授权边界上。
2. **收益** — W1 的丢失风险**已实际消除**（两层备份 + 9 项完整性验证，23/23 文件字节一致）；W2 的修复已在原型上**端到端验证**（含真实消费者），一行命令即可落地；W3 的根因与影响被精确定位（3 条 `fixed` 被机器误计为**未关闭**，开放 issue 数虚高 3）；W4 的保护边界已确认（`reports/` 属 `ai-system-body` 保护类）。
3. **风险** — ① W1 若长期不提交，备份也只是本机副本（换机仍需重放，虽已验证可行）；② W2/W3 若只留方案不落地，下次同日多轮仍会覆盖、开放 issue 计数仍虚高 3；③ W4 的 7 行孤儿记录会让"最近 7 次维护"在表格视图中持续不可见。
4. **推荐** — 先批准 W1 提交（唯一有丢失风险项）；W2 批准后我按已附 patch 落地（1 文件 +34/−4）；W3/W4 一并批准后在**同一批次**修 3 条 issue 数据 + 迁移 7 行索引。
5. **取舍（需价值判断）** — W3 的处理方式：**方案 A 数据合规化**（改 3 条 Status，引用移入已有 Evidence）vs **方案 B 加机器校验**（`proposal-audit` 对非法 status 报 WARN）。推荐 **B 先行 + A 随后**（先让问题可见，再修数据）；明确**不采纳方案 C**（解析时静默归一化 `fixed（…）`→`fixed`，会让非法值永久隐身）。
6. **待决事项** — 4 项（D-W1…D-W4），每项含建议 / 成本 / 不决定的代价，见 §八。
7. **未核实** — W2 的 patch 未在**真实 `metrics/`** 上跑过（只在 `temp/w2-proto/metrics/` 隔离目录验证，避免污染真实快照）；W1 的 16 个未推送提交是否有意保留未核实（需你确认，可能牵涉推送授权）。

---

## 一、执行摘要

| WARN | 定位（根因） | 本轮处理 | 状态 | 需你决策 |
|---|---|---|---|---|
| **W1** A1/A2 未提交 | 2026-11-02 交付完成后未执行提交；工作树三层批次混放 | 完整取证 + 两层备份 + 9 项完整性验证 | **丢失风险已消除**（备份就绪，内容未动） | ✅ D-W1（是否提交） |
| **W2** 同日覆盖 | `repo-metrics.py:251` 裸 `open(path,"w")` 截断写；日期名由调用方给定 | 复现缺陷 + 最小修复**原型验证通过**（含真实消费者） | **方案就绪，未落地**（`tools/` 属 P72 保护） | ✅ D-W2（是否应用 patch） |
| **W3** status 聚合 | `scan_issues()` 纯解析、issue 侧**无** vocabulary 校验；3 条把修复引用写进了 Status 单元格 | 定位契约（`issue-policy.md:71/83-85`）+ 量化影响（开放数虚高 3） | **方案就绪，未落地**（禁批量改状态） | ✅ D-W3（A/B/先B后A） |
| **W4** 索引孤儿行 | 7 行被追加到文件 EOF（`## 维护纪律` 之后），表格外 | 量化（L313–L319）+ 保护边界确认 + 迁移方案 | **方案就绪，未落地**（`reports/` 受保护） | ✅ D-W4（是否迁移） |

**零 BLOCKER / 零 ERROR / 零新增 WARN。** 门禁与上一轮完全一致（check.py 0 error / 2 warning）。

---

## 二、W1 — MVP-0 A1/A2 未提交风险

### 2.1 事实核验

| 项 | 值 |
|---|---|
| 分支 / HEAD | `main` / `1b7c982`（2026-11-03 12:45:00） |
| 与远端 | `origin/main`：落后 0 / **领先 16**（16 个未推送提交；是否推送未授权，本轮不处理） |
| 暂存区 | **空**（`git diff --cached` 为 0 字节，`staged.patch` = `e3b0c442…` 空文件哈希） |
| 已跟踪改动 | 12 文件 `+677 / −138` |
| 未跟踪 | 11 项（9 个 A1/A2 文件 + 2 个本轮巡检文件；另有 1 个目录） |
| 仓库内遗留 `logs/` `metrics/` | **不存在**（`.gitignore` 保留项仅为防回归，符合 2026-09-24 事故后的约定） |

### 2.2 批次分离（必须分开提交，严禁混提）

| 批次 | mtime | 文件数 | 归属依据 |
|---|---|---|---|
| **A · MVP-0 A1/A2 交付** | 2026-11-02 13:37–15:19 | **18** | 内容自述（`machine_calls.py` 新增 `--src` 段注释 `MVP-0/A2`；`tools/README.md` 新增 `gate-invoke.py` 条目标注 `MVP-0 / A1, 2026-11-02`）+ 6 份 `MAINTENANCE-2026-11-02-mvp0-*` 报告 + `logs/aic-mvp0-*` 运行记录 |
| **B · 2026-10-30 Issue 登记** | 2026-10-30 23:05 | **1**（`reports/ISSUES.md` +32 行：`ISSUE-20261030-01`/`-02`） | 时间独立于 A；内容为 issue 登记；对应 `logs/issue-capture-20261030-095637.md` |
| **C · 2026-11-03 本轮巡检** | 2026-11-03 13:21–13:22 | **4** | `config/maintenance.yaml`、`reports/README.md` + 2 份新报告；对应 `logs/maintain-20261103-132320.md` |

**批次 A 的 18 个文件**：已跟踪 9（`cli/services/machine_calls.py`、`tools/contract-eval.py`、`tools/README.md`、`templates/runtime/runtime-develop.md`、`workflows/develop.md`、`cli/tests/test_contract_eval.py`、`cli/tests/test_develop_gate_integration.py`、`cli/tests/test_services.py`、`cli/tests/golden/prompts/develop.txt`）+ 新增 3 代码（`tools/gate-invoke.py`、`cli/tests/test_gate_invoke.py`、`cli/tests/test_completion_evidence.py`）+ 新增 6 报告。

> **`reports/ISSUES.md` 不属于 A1/A2**（批次 B）。这条是"不将其他任务改动混入 A1/A2"的关键分界。

### 2.3 备份（独立目录，仓外）

**位置**：`<workspace>/outputs/maintain/261103-a1a2-uncommitted-backup/`（24M）
**选址依据**：`config/protected-paths.yaml:48` 明确 `<workspace>/outputs` 属 `not_protected`，且 `outputs/` 本就用于持久化产物 → 无需额外授权即可写。

| 层 | 内容 | 用途 |
|---|---|---|
| **L1 完整快照** | `ai-system-full/`（`cp -a` 整仓，含 `.git` / index / 工作树 / 被忽略文件） | 最大还原度，可原地 `git status`/`git diff` 复核 |
| **L2 可移植** | `tracked.patch`（`--binary`，全 12 项）· `staged.patch`（空，证明暂存区干净）· `untracked-a1a2.tar.gz`（9 项 A1/A2）· `untracked-this-run-20261103.tar.gz`（2 项本轮）· `evidence/contract-eval.jsonl`（A2 审计证据副本） | 可在任意干净 HEAD 上重建工作树 |
| **辅助** | `git-status.txt` · `git-head.txt` · `MANIFEST-files.sha256`（23 文件）· `MANIFEST-artifacts.sha256`（9 产物）· `ATTRIBUTION.md`（归属/清单/还原手册） | 审计与还原 |

### 2.4 ★ 备份完整性验证（W1 专项）

| # | 验证 | 命令 / 方法 | 结果 |
|---|---|---|---|
| V1 | HEAD 一致 | `rev-parse HEAD` 源 vs 备份 | **一致** `1b7c9823…` |
| V2 | 工作树状态一致（含 index 与忽略文件） | `git status --porcelain=v1` diff | **完全一致** |
| V3 | 全树字节一致 | `diff -r --exclude=.git ai-system <bkp>/ai-system-full` | **无差异** |
| V4 | 备份 `.git` 对象完整 | `git fsck --no-dangling` | **exit 0** |
| V5 | patch 可应用于干净 HEAD | `git clone` + `checkout 1b7c982` + `git apply --check --binary` | **OK** |
| V6 | 应用后 diffstat 与源一致 | `git diff --stat` | **12 files / +677 / −138**（与源逐行相同） |
| V7 | tar 完整性 | `gzip -t` + `tar -tzf` | **9 + 2 项全列出** |
| V8 | **重建体逐文件 sha256 对比** | patch + 两份 tar 应用到干净 clone → 逐文件 `sha256sum` | **23/23 字节一致，fail=0** |
| V9 | 清单复验 | `sha256sum -c MANIFEST-files.sha256`（对**真实工作树**、对**完整快照**各一次） | **全部 OK**（两次） |
| V10 | 备份产物自身 | `sha256sum -c MANIFEST-artifacts.sha256` | **9/9 OK** |
| V11 | 备份过程未动源仓 | 备份后 `git status` 与 `git-status.txt` diff | **UNCHANGED since backup** |

**结论**：备份在"整仓快照"与"可移植重建"两条独立路径上均可完整还原当前工作树，**无丢失风险**。

> **复验时点说明**：备份是 **13:36 时点快照**。其后本轮自身又编辑了 2 个**批次 C** 文件（`config/maintenance.yaml` 追加状态、`reports/README.md` 登记本报告），因此现在重跑 `sha256sum -c` 会看到这 2 个文件 `FAILED` —— **属预期**。实测：跳过这 2 个文件后，**剩余 21 个文件（含 A1/A2 全部 18 个）与备份 0 不一致**。

### 2.5 尚存风险

- 备份是本机副本：换机/丢盘仍需按 `ATTRIBUTION.md` §五 重放（已验证可行，但不等于已提交）。
- 16 个未推送提交同为"仅本机 + 远端无"的状态（是否推送 = 独立授权项，本轮未动）。

---

## 三、W2 — metrics 同日快照覆盖

### 3.1 根因（代码级）

```python
# tools/repo-metrics.py:251-254（现状）
if args.snapshot:
    with open(args.snapshot, "w", encoding="utf-8") as f:   # ← 裸截断写，无冲突处理
        json.dump(metrics, f, indent=2)
```

- **写入端**：唯一快照写入口是 `--snapshot`，**没有任何冲突检测 / 时间戳 / 唯一化**。
- **命名端**：日期名由调用方给定 —— `cli/commands/aic-maintain.md:34` 用 `maintain-{date}.json`（命令模板），`skills/repository-maintainer/{workflow.md:365,metrics.md:118}` 用 `<date>.json`。`{date}` 精度 = 天 → **同日多轮必然同名**。
- **缺陷复现（实测）**：用**原始**工具同日连跑两轮 → 目录只剩 1 个文件，round1 内容哈希丢失（`6738b2…` → `6383b4…`）。
- **本轮实际损失**：仅 2026-11-03 10:59 那一轮的快照被 13:09 那轮覆盖；其余历史快照（09-24 起 18 份）完好。**未伪造、未补写任何历史快照。**

### 3.2 关键约束（决定修复形状）

| 消费者 | 行为 | 对修复的约束 |
|---|---|---|
| `tools/maintain-report.py:69` | `load_json(METRICS / f"maintain-{date}.json")` —— **精确日期名** | **canonical 名必须恒存在**，不能改成带时间的唯一名 |
| `tools/maintain-report.py:78-90` | `glob("maintain-*.json")`，按 **timestamp 字段**（非字典序）选"本期之前最接近的一份"作上期 | **允许同日多份**，且天然按 timestamp 正确排序 |
| `tools/path-audit.py:43` | FALSE_POSITIVES 前缀 `metrics/maintain-` | 任何后缀都合法，无需改 |
| `cli/tests/test_knowledge_metric.py:101` | 断言"`maintain-<date>.json` collides **across machines**"（故 knowledge-runs 用 by-machine） | 跨机隔离是另一议题，本轮不涉及 |

→ 修复必须是：**canonical = 当日最新**、**历史轮次另存为带自身 timestamp 的名字**、**零消费者改动**、**零数据模型变更**。

### 3.3 最小修复（34 行新增 / 4 行替换，单文件）

策略：写入前若目标已存在且**指标不同**，把旧文件按它自己的 `timestamp` 改名为 `<stem>-<HHMMSS>.json`，再写 canonical。指标相同则不写（避免同日无变化的轮次产生噪声文件）。

```diff
--- a/tools/repo-metrics.py
+++ b/tools/repo-metrics.py
@@ -16,6 +16,7 @@
 import argparse
 import json
 import re
+from datetime import datetime
 import sys
 from pathlib import Path
 from collections import defaultdict
@@ -233,6 +234,42 @@
     }
 
 
+def resolve_snapshot_path(snapshot, payload):
+    """同日多轮不互相覆盖：目标已存在且内容不同时，先把它保留为带自身 timestamp 的历史名。
+
+    约定：`maintain-<date>.json` 恒为**该日最近一轮**（`tools/maintain-report.py` 按精确名
+    读取本期）；历史轮次保留为 `<stem>-<HHMMSS>.json`（同一消费方的
+    `glob("maintain-*.json")` 按 timestamp 而非字典序选上期，天然兼容）。
+    内容相同则返回 None，表示无需重写（多轮无变化时不产生噪声文件）。
+
+    :returns: 可写入的目标路径；None 表示内容未变。
+    """
+    if not snapshot.exists():
+        return snapshot
+    try:
+        previous = json.loads(snapshot.read_text(encoding="utf-8"))
+    except (OSError, ValueError):
+        previous = None
+    # 只比指标，不比采集时刻：同一状态下重跑不产生噪声快照。
+    comparable = lambda data: {k: v for k, v in (data or {}).items() if k != "timestamp"}
+    if previous is not None and comparable(previous) == comparable(json.loads(payload)):
+        return None
+    suffix = ""
+    stamp = str((previous or {}).get("timestamp", ""))
+    if "T" in stamp:
+        suffix = stamp.split("T", 1)[1].replace(":", "").split(".")[0]
+    if not suffix:
+        suffix = datetime.fromtimestamp(snapshot.stat().st_mtime).strftime("%H%M%S")
+    archived = snapshot.with_name(f"{snapshot.stem}-{suffix}{snapshot.suffix}")
+    n = 2
+    while archived.exists():
+        archived = snapshot.with_name(f"{snapshot.stem}-{suffix}-{n}{snapshot.suffix}")
+        n += 1
+    snapshot.replace(archived)
+    print(f"Previous snapshot kept as {archived}")
+    return snapshot
+
+
 def main():
     parser = argparse.ArgumentParser(description="Repository Health Metrics")
     parser.add_argument("--repo-root", required=True, help="Repository root directory")
@@ -249,9 +286,14 @@
     metrics = collect_metrics(root)
 
     if args.snapshot:
-        with open(args.snapshot, "w", encoding="utf-8") as f:
-            json.dump(metrics, f, indent=2)
-        print(f"Snapshot saved to {args.snapshot}")
+        payload = json.dumps(metrics, indent=2)
+        target = resolve_snapshot_path(Path(args.snapshot), payload)
+        if target is None:
+            print(f"Snapshot unchanged: {args.snapshot}")
+        else:
+            with open(target, "w", encoding="utf-8") as f:
+                f.write(payload)
+            print(f"Snapshot saved to {target}")
 
     if args.compare:
         with open(args.compare, "r", encoding="utf-8") as f:
```

**落地命令（获批后一条）**：`git -C ai-system apply ../temp/w2-proto/repo-metrics.patch`（`git apply --check` 已通过）

### 3.4 验证（已在隔离目录端到端实测，未污染真实 `metrics/`）

隔离环境：`temp/w2-proto/`（工具副本 + `skill_index.py` 副本 + 假仓 `fakeroot/` + 隔离 `metrics/`）

| 轮 | 动作 | 输出 | 断言 |
|---|---|---|---|
| R1 | repo=ai-system | `Snapshot saved to …/maintain-2026-11-03.json` | — |
| R2 | repo=fakeroot（指标必不同） | `Previous snapshot kept as …-133934.json` + `saved to …maintain-2026-11-03.json` | round1 内容保留 |
| R3 | repo=ai-system | `Previous snapshot kept as …-133935.json` + saved canonical | round2 内容保留 |
| R4 | repo=ai-system（**内容相同**） | `Snapshot unchanged: …` | **不新增文件** |

断言结果：`ASSERTIONS OK: 3 轮全部保留 + canonical=最新 + 无变化重跑不产生新文件`
文件清单：`maintain-2026-11-03.json`（最新）、`maintain-2026-11-03-133934.json`、`maintain-2026-11-03-133935.json`

**消费者兼容（用真实函数跑，不是复刻逻辑）**：

```
# 导入 tools/maintain-report.py，把 METRICS 指向隔离目录
consumer#1 精确日期名读取: OK, timestamp=2026-11-03T13:39:36.677710
consumer#2 metrics_diff_section('2026-11-03') 输出：
| Skills | 1 | 40 | +39 | … （上期快照 timestamp: 2026-11-03T13:39:35.432634）
```

→ 同日历史不只是"保住了"，还**能被上期比较正确选用**（选中的正是 R3 之前的 R2 快照）。

### 3.5 未做与尚存风险

- **未落地**：`tools/` 属 `config/protected-paths.yaml` 的 `ai-system-body` 保护类；且改动共享工具属方法层变更（L2 观感）。按"超出既有授权只提交方案"处理。
- **未在真实 `metrics/` 上试跑**：任何真实试跑都会写出快照，属"不得伪造/补写历史"的边界内不该发生的行为，故只在隔离目录验证。
- 已丢失的 2026-11-03 10:59 快照**不可恢复**（未尝试重建，也不应重建）。

---

## 四、W3 — ISSUES.md status 聚合

### 4.1 正典与实测

| 项 | 结论 | 出处 |
|---|---|---|
| Registry 正典 | `reports/ISSUES.md`（standing index，10 字段表格） | `governance/policies/issue-policy.md:55-73` |
| **合法 status 集合** | `open` / `triaged` / `fixing` / `fixed` / `wontfix` / `duplicate` | `issue-policy.md:71` |
| **词表变更授权** | "Changing the record format, the status vocabulary, or the disposition vocabulary **is a contract change (P-proposal)**" | `issue-policy.md:83-85` |
| 关闭纪律 | `fixing → fixed` 需在条目内**带修复引用**（commit hash / report pointer） | `issue-policy.md:100`（§3） |
| 状态变更留痕 | "Status changes leave one line of rationale (date + reason) in the entry" | `issue-policy.md:159`（§7） |
| **机器校验现状** | `scan_issues()` 是**纯解析**："不做去重、不判处置、不参与任何 Gate 判定（issue-policy §8）" → **issue 侧无 vocabulary 校验**；`VALID_STATUSES` 只校验**提案**文件 | `tools/proposal-audit.py:127-136`（docstring）、`:188`（仅 proposal 路径） |
| 聚合消费者 | `proposal-audit.py:453-454` `by status`；`:473-476` `ISSUES NOT CLOSED` 用 `ISSUE_CLOSED_STATUSES = {"fixed","wontfix","duplicate"}`（`:101`） | 实测输出 |

### 4.2 违规条目（精确 3 条）

| 行 | 现状 Status |
|---|---|
| `reports/ISSUES.md:149` | `fixed（2026-10-22 用户授权当轮修复；修复提交 \`b058b9d\`）` |
| `reports/ISSUES.md:164` | `fixed（2026-10-22 用户授权当轮修复；修复提交 \`8cb6b94\`）` |
| `reports/ISSUES.md:179` | `fixed（2026-10-23 用户单独审定关闭；修复引用 \`5e55bf1\` + \`fb91f7d\` 测试）` |

**根因**：作者为满足"`fixed` 必须带修复引用"的关闭纪律，把引用**写进了 Status 单元格**（正确的落点是已有的 `Evidence` 字段），而 issue 侧没有机器校验 → 无人拦。

### 4.3 影响（不是美观问题，是计数语义问题）

- `fixed（…）` ∉ `ISSUE_CLOSED_STATUSES` → 这 3 条被当作**未关闭**列出。
- 实测：`ISSUES NOT CLOSED (15)` 中 3 条实为已修复 → **真实未关闭 = 12**（11 open + 1 fixing）。
- `by status` 输出出现 4 个"状态"（3 个变体 + correcting/fixing + open），任何按 status 的聚合/统计都失真。

### 4.4 三个方案与推荐

| 方案 | 内容 | 违反约束? | 评价 |
|---|---|---|---|
| **A 数据合规化** | 3 条 `Status` 改为 `fixed`，把括号内容移入 `Evidence`（引用本就在 Evidence/修复引用位置），并各留一行日期+理由（§7 要求） | 触及 3 条 issue 的状态字段 → 命中你的"不得擅自批量改变 Issue 状态" | 根治计数失真；**需你明确授权** |
| **B 机器校验** | `scan_issues()` 对 `status` 做词表校验，非法值作为 **WARN**（不升级为 ERROR，避免突然亮红）；同时在报告里显式列出非法条目 | 改 `tools/proposal-audit.py`（受保护路径） | 让同类问题**不再隐形**；与 `issue-policy §8`"report enhancement, no gate verdict changes"定位相容 |
| **C 静默归一化** | 解析时把 `fixed（…）` 截断为 `fixed` | 不改数据 | **明确不采纳**：非法值永久隐身，等于掩盖问题（与"静默修正让笔误与缺失同解"的既有教训相悖） |

**推荐：B 先行 + A 随后**（先可见，再修数据），C 不采纳。

### 4.5 未做

未修改 `reports/ISSUES.md`、未改 `tools/proposal-audit.py`、未新建 Registry、未批量改状态 —— 全部按"仅在既有契约明确授权时实施"暂停。契约明确的是"**改词表需 P 提案**"，而"把非法值改回合法值 + 移动引用到正确字段"属数据合规化，**未被任何文件显式授权**，故留给 D-W3。

---

## 五、W4 — reports/README.md 孤儿记录

### 5.1 现状量化

| 项 | 值 |
|---|---|
| `reports/README.md` 总记录行 | 57 |
| 位于 `## 维护报告（MAINTENANCE）` 表内 | **50**（含本轮新增 1 行） |
| 位于 `## 维护纪律` 之后（**表格外孤儿**） | **7**（L313–L319） |
| 其它索引同类漂移 | `reports/ISSUES.md` 0、`reports/PROPOSALS.md` 0 → 仅此一处 |

### 5.2 孤儿行清单（迁移 dry-run 列表，待确认）

> 行号为**本轮本报告登记后**的位置（登记前为 L313–L319，因表内新增 1 行而整体下移 1）。下表为 7 行的前 90 字符摘要；迁移时按**当前行号**取整行。

```
L314 | 2026-11-02 | on-demand/AIC-runtime            | AIC MVP Phase 0 能力审计
L315 | 2026-11-02 | on-demand/mvp0-delivery ✅已验收   | MVP-0 A1/A2 实施交付
L316 | 2026-11-02 | on-demand/mvp0-prompt ✅已验收     | develop 提示词一致性核查与最小补强
L317 | 2026-11-02 | on-demand/develop-live-verify ✅  | MVP-0 真实 develop 运行验证
L318 | 2026-11-02 | on-demand/mvp0-r1 ✅已验收         | R1 Prompt Budget Guard 测量口径修正
L319 | 2026-11-02 | on-demand/mvp0-r2 ✅已验收         | R2 develop 提示词等义压缩
L320 | 2026-11-03 | on-demand/extensions               | extensions/hotfix-test-doc 上游对齐
```

**完整性旁证**：7 条指向的报告文件**全部存在**（逐个 `test -f` 通过）→ 这是**结构**缺陷，不是死链缺陷。

### 5.3 是否存在实际检索/索引问题

| 面 | 影响 |
|---|---|
| 门禁 | **无**。`tools/checks/reports_scope.py` 只校验"是否落在合法类别目录 + 是否被登记"，不解析表格行；`grep -rn "reports.*README" tools/checks/*.py` 无表格解析 → 漂移对 CI **不可见**（这也是它能长期存在的原因） |
| Markdown 渲染 | **有**。7 行位于 `## 维护纪律` 的列表之后、无表头相邻 → 渲染为一段裸竖线文本，**不是表格** |
| 表格复制/表格化读取 | **有**。任何"复制维护表"或按表解析的操作都会**丢掉最近 7 次维护**（恰好是 MVP-0 全部批次） |
| grep / 逐字检索 | **无**。行仍在文件内，`grep "MAINTENANCE-2026-11-02-mvp0"` 可命中 |

### 5.4 保护边界（已核实）

- `config/protected-paths.yaml:37-46`：class `ai-system-body` 显式包含 **`<repo>/reports`**，`missing: error`。
- `AI_OPERATING_RULES.md` Protected Paths：`reports/` 的 delete/move/rename/replace/truncate/dir-removal **默认拒绝**，例外需"dry-run 清单 + 用户对该清单的显式确认"。
- 迁移 7 行 = 内容位置移动 → **属 move** → **必须你确认 §5.2 清单后才可执行**。

### 5.5 最小修复方案（待批，不实施）

1. 把 L314–L320 七行**原样**移动到表内最后一行之后（即 `## 评估与评审报告` 之前），**逐字不变、顺序不变**。
2. 校验：迁移前后"全部非空行的多重集"完全相等（零内容增删），且 57 条记录行数不变。
3. 附带预防建议（可选，属门禁新增 → P 提案域）：在 `tools/checks/reports_scope.py` 增加一条"维护记录行必须位于 `##` 段内的表格块中"的**只读检查**（WARN 级），否则同类漂移仍会复发。

---

## 六、门禁与工作树状态（本轮结束时）

| 门 | 结果 | 与上轮对比 |
|---|---|---|
| `quick-check` | `findings: 0 / verdict: OK` | 持平 |
| `check.py --scope repo` | 33 项，**0 error / 2 warning** | 持平（WARN 内容亦相同） |
| `path-audit` | refs 1,110+ / **BROKEN 0** | 持平 |
| `proposal-audit` | 106 proposals / 4 action items；issues 15 unclosed（含 W3 的 3 条误计） | 持平（W3 未修，故计数不变） |
| `language-gate`（本报告） | 见 §九 | — |
| `git status`（本轮新增） | 见 §七 | 仅新增 2 类产物 |

**未推送**：`main` 领先 `origin/main` **16** 个提交（本轮未新增提交）。

---

## 七、本轮修改文件

**新增**
- `reports/maintenance/MAINTENANCE-2026-11-03-warn-closure.md`（本报告）
- `<workspace>/outputs/maintain/261103-a1a2-uncommitted-backup/**`（备份 24M，仓外）
- `<workspace>/logs/maintain-20261103-<HHMMSS>.md`（运行诊断）
- `<workspace>/temp/w2-proto/**`（W2 原型 + 补丁 + 隔离验证（M2 临时，可弃）

**修改**
- `reports/README.md`：表内登记本报告 +1 行（**不动 L313–L319 孤儿行**）
- `config/maintenance.yaml`：`last_findings` 追加本轮一条；`next_maintenance` 保持 `2026-11-09`

**明确未修改**
- `tools/repo-metrics.py`（W2 patch 仅存于 `temp/w2-proto/` + 本报告 §3.3）
- `reports/ISSUES.md`（W3 未动一条）
- `reports/README.md` 的 L313–L319（W4 未动一行）
- `tools/proposal-audit.py`、任何 `governance/` `skills/` `workflows/` `templates/` `cli/` 资产
- P79 / P102 / P103 / MVP-0 Criterion·Evidence·Gate Result Contract / Super Agent 研究结论

---

## 八、待用户决策（4 项）

### D-W1 · 是否提交批次 A（A1/A2，18 文件）

- **建议**：**是**（备份已就绪，风险从"可能丢"降为"可恢复"，但只有提交才真正落库）。
- **成本**：1 次提交 + 提交前跑 `check.py` 与相关单测（A1/A2 自带 25 例验收测试）。
- **不决定的代价**：交付仍只存在于本机；16 个未推送提交的问题一并悬置。
- **附带**：批次 B（`ISSUES.md`）与批次 C 应**分开提交**，不混入 A1/A2。

### D-W2 · 是否应用 metrics 防覆盖 patch

- **建议**：**是**（34 行、单文件、零消费者改动、消费者已实测兼容）。
- **成本**：应用 + 1 条回归测试（可选）+ 更新 `aic-maintain.md:34` 说明"canonical = 当日最新"。
- **不决定的代价**：同日任意第二轮仍会静默覆盖当日快照（信息不可恢复，且**不可事后补救**）。

### D-W3 · W3 选哪个组合

- **建议**：**B 先行**（`proposal-audit` 对非法 status 报 WARN，让问题可见）+ **A 随后**（3 条数据合规化，引用移入 `Evidence`，各留一行理由）。
- **成本**：B ≈ 10 行代码 + 1 测试；A = 3 处表格单元格编辑。
- **不决定的代价**：开放 issue 数**永久虚高 3**，且任何"按 status 统计"的结论都失真（这是给未来读者埋的静默错误）。

### D-W4 · 是否迁移 7 行孤儿记录

- **建议**：**是**，按 §5.2 清单原样移动到表内（零内容变更）。
- **成本**：一次移动 + 多重集校验；约 2 分钟。
- **不决定的代价**：最近 7 次维护（含 MVP-0 全部批次）在任何表格视图中持续不可见。
- **可选**：加一条只读 WARN 检查防复发（属门禁新增，另议）。

---

## 九、验证证据（可复跑）

```bash
# ── 门禁基线 ──
cd <workspace>/ai-system
python3 tools/quick-check.py
python3 tools/check.py --scope repo
python3 tools/path-audit.py
python3 tools/proposal-audit.py
python3 tools/language-gate.py reports/maintenance/MAINTENANCE-2026-11-03-warn-closure.md

# ── W1 备份复核 ──
BK=<workspace>/outputs/maintain/261103-a1a2-uncommitted-backup
git -C $BK/ai-system-full rev-parse HEAD          # == 1b7c9823e219…
git -C $BK/ai-system-full fsck --no-dangling      # exit 0
diff -r --exclude=.git <workspace>/ai-system $BK/ai-system-full   # 无差异
( cd <workspace>/ai-system && sha256sum -c $BK/MANIFEST-files.sha256 | grep -c OK )   # 23
( cd $BK && sha256sum -c MANIFEST-artifacts.sha256 )              # 全 OK

# ── W2 缺陷复现 / 修复验证（隔离目录，不动真实 metrics） ──
ls <workspace>/temp/w2-proto/            # repo-metrics-patched.py · skill_index.py · metrics/ · fakeroot/
git -C <workspace>/ai-system apply --check ../temp/w2-proto/repo-metrics.patch   # OK

# ── W3 违规条目 ──
grep -n "^| Status |" <workspace>/ai-system/reports/ISSUES.md | grep -v "| open |\| triaged |\| fixing |\| fixed |\| wontfix |\| duplicate |"

# ── W4 孤儿行 ──
grep -n "^| 20" <workspace>/ai-system/reports/README.md | awk -F: '$1>313'
```

---

*报告结束。四项 WARN 均为"已取证 + 方案就绪 + 等待授权"，W1 的丢失风险已由两层备份 + 11 项验证消除。*
