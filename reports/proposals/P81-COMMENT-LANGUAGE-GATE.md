# Change Proposal: P81 — 提交期代码注释语言门禁（Rule 2 行级增量）

| Field | Value |
|---|---|
| Status | **Implemented** |
| Type | Structural（提交期门禁新增 + repo-lint Rule 2 抽取共享模块） |
| Author | AI Maintainer |
| Created | 2026-10-10 |
| Reference | `reports/maintenance/MAINTENANCE-2026-10-10.md` §二 中 2（F2 债务登记）+ §四 建议 1；用户 2026-10-10 确认立项 |
| Process | OPERATIONS §12 Change Management |

> 编号说明：P80 已由 `reports/proposals/P79-CONTRACT-EVALUATOR-V1.md` 预留（verification-report evaluator，2026-09-30 裁定 No-Go、带重开条件），本提案取下一空闲编号 P81。

---

## 1. Problem

### 1.1 事实：12 天 +122 条英文代码注释，全部经「全绿提交」进入仓库

`MAINTENANCE-2026-10-10` §二 中 2（F2）以 09-28 锚点 worktree 精确实测（非估算）：

| 类别 | 09-28 | 10-10 | 增量 |
|---|---|---|---|
| 英文代码注释（LANGUAGE_CONVENTION Rule 2） | 80 | 202 | **+122** |
| skill.md 无 workflow.md | 15 | 16 | +1 |
| 其余（Maven 字面量 / aic-env-init 中文） | 2 | 2 | = |
| **WARN 合计** | **97** | **220** | **+123** |

+122 的归属：**98 条在新文件**（`checks/secret_scan.py` +31、`checks/phase_contract.py` +17、
`contract-eval.py` +11、`test_memory_drafts_exemption.py` +10、`checks/reports_scope.py` +7 等 13 文件）；
**24 条在既有文件**（`checks/memory.py` +16 随 P71，其余为 P69/P79 测试更新）。

关键事实：这批注释全部在 **BLOCKER/ERROR 0/0 的「全绿」提交**中进入仓库——各实施批次的
收尾门禁只核对 BLOCKER/ERROR，WARN 维度无人读取。

### 1.2 机制缺口（巡检定位）

提交期唯一的语言类闸门是 `tools/pre_commit_gate.py`，其调用的 `repo-lint --files`
**子集模式只覆盖 Rule 4**（`templates/runtime/*.md` + `workflows/*.md`，strict ERROR），
其余文件一律 `skipped (not English-discipline zone)`（`tools/repo-lint.py:541-558`）。

Rule 2（代码注释→中文，范围 `cli/**/*.py` + `tools/**/*.py`）**在提交期零覆盖**：

```
pre-commit 现有四道检查（pre_commit_gate.py:151-207）：
  Rule 4 语言区 / workflow↔runtime 契约 / memory 英语 / secret+injection
  → 不含 Rule 2

repo-lint 全量扫描能发现 Rule 2（逐行定位 file:line），但只在 check.py / maintain 时
运行，且 WARN 不影响 PASS、不进批次收尾核对。
```

### 1.3 为什么需要预防机制

- **增速**：约 10 条/天（122 条 / 12 天），且集中在 `cli/`、`tools/` —— 即本系统
  **每一批自身实现**都会继续产出（本轮 P71/P76/P78/P79 四个批次即来源）。
- **先例对照**：同类语言纪律已有提交期执行点（Rule 4 → pre-commit strict；
  memory 英语 → pre-commit + check.py 第 8 项；secret → pre-commit + check.py 第 18 项）。
  Rule 2 是其中**唯一与实现批次高频耦合却无执行点**的规则。
- **既定处置顺序**：本轮 F2 留债登记（不清洗存量）——先预防、后清洗，
  避免「清完再涨」（MAINTENANCE §四）。

## 2. Root-Cause

双因：

- **R1 机制缺位**：Rule 2 的检测能力已存在（全量扫描逐行可定位），但**没有提交期执行点**；
  实现批次在本地提交，check.py 不在提交链上，WARN 信号无人消费。
- **R2 结构障碍**：Rule 2 检测逻辑内联在 `repo-lint.py` 的 `check_language()`
  （:364-420），**不可被第二个执行点复用**。而本仓已确立的闸门共享模式是
  `tools/checks/*` 模块（`checks/memory.py` 供 check.py 第 8 项 + pre-commit；
  `checks/secret_scan.py` 供 check.py 第 18 项 + pre-commit）——Rule 2 未按此模式
  抽出，导致「检测存在、接线缺位」。

## 3.1 外部成熟实践（2026-10-13 补，见 proposal-policy §1.2）

> **本节为事后补做。** 原提案的「存量豁免 + 新增拦截」策略方向正确，但未说明其来源与边界。

### 采纳

| 外部做法 | 出处 | 对本提案的意义 |
|---|---|---|
| **增量 lint `--new-from-rev` / `--new`：只报新引入的问题**；官方文档明写「对把 golangci-lint 集成进**既有大型代码库**非常有用」「在集成时修完全部既有问题不现实，**更好的做法是不允许新代码引入问题**」 | golangci-lint Configuration / pre-commit hooks 官方文档 | **本提案的核心策略不是发明，而是主流 lint 工具推荐的标准集成路径。**这大幅提高了方案的正当性 |
| 增量模式的**适用边界**：「only modified files are linted, so linters that need to scan all files won't work as expected」 | golangci-lint `.pre-commit-hooks.yaml` 注释 | **本提案未提及的约束**：提交期增量只适用于**逐行可判定**的规则。Rule 2 适用；跨文件的 policy / workflow 契约检查**不得**以同样方式进 pre-commit。这条应写进提案避免日后误用 |
| 提交期 hook 的标准接法：`entry: <linter> run --new-from-rev HEAD --fix`，`pass_filenames: false` | golangci-lint pre-commit hooks | 我们 `pre_commit_gate.py` 已按 staged files 运行，方向一致 |
| 配置自身可校验（`config verify` 作为独立 hook） | 同上 | 可为 `pre_commit_gate.py` 的配置完整性增加自检，避免配置错误导致门禁**静默空跑**（与本 run `path-audit` 缺陷同类） |
| severity 分级与抑制规则 | golangci-lint `severity` / `issues.exclude-rules` | 与 P67 §3.1 引用的 jQA 分级一致；本仓已有 WARN/ERROR，宜统一术语 |

### 不采纳

| 不采纳 | 理由（结合本系统实际） |
|---|---|
| `--fix` 自动修复注释语言 | 注释语言无法可靠自动判定「何为自然的中文表述」；自动改写会产生更差的文本。本提案只做检测与拦截 |
| 以配置排除（exclude）代替分级 | 排除是「永久豁免」，本提案要的是「存量永久豁免 + 新增永不豁免」两态并存，分级机制已足够 |
| 把 Rule 2 提升为 ERROR 全量拦截 | 存量 202 条会让门禁立刻全红 → 重复 P81 已识别的「门禁天天红即被绕过」链条。维持 WARN + 提交期拦截 |

### 映射

落在 **提交期门禁（`tools/pre_commit_gate.py`）+ repo-lint Rule 2 抽取共享模块**，
与提案 Type 一致；不改 Workflow、不改 Runtime。
复用既有 `--files` 子集模式，新增为**逐行可判定**的 Rule 2 检查，边界照 §3.1「适用边界」执行。

---

## 3. Options

### Option A（推荐）— 行级增量提交门禁

抽取 Rule 2 为共享模块 `tools/checks/comment_language.py`（行为保持重构）；
pre-commit 新增检查项：staged 的 `cli/**/*.py`、`tools/**/*.py` 中，
**仅拦截本次新增/修改行**（`git diff --cached -U0` 新增侧行号 ∩ 检测结果）。
新文件全部行天然为新增行，无需特判。

- 覆盖两类失效：新文件（+98）+ 既有文件的新增行（+24）；
- 存量 202 条豁免——不清扫、不阻断无关编辑；
- 与仓内既有增量门禁同构：P51（format-jdt-gate「hunk × 改动行交集」）、
  P65（format-check「存量豁免 + 新增拦截」）；
- hunk 解析仓内已有两处先例：`format-jdt-gate.py:192`、`comment-lint.py:448`；
- 成本：一次抽取 + 接线 + 测试；需 parity 验证全量扫描行为不变。

### Option B — 仅新文件拦截（diff-filter=A）

机制最简（无行级解析）：只对**新增文件**执行 Rule 2 全文件检查。

- 覆盖 98/122 ≈ 80%；遗漏既有文件的新增行（如 `memory.py` +16 一类）；
- 策略不对称：同一句英文注释，在新文件被拦、在旧文件被放过——后续会被反复追问。

### Option C — 维持观察

不新增机制，仅在维护时跟踪 WARN 并安排计划性清洗。

- 已被实证否证：97→220 恰恰发生在既有观察机制（维护对比表 + 批次收尾）存在的情况下；
  **非阻断信号不改变实现行为**。

**已否决方向（记录以免重开）**：全文件严格 / touch-to-clean（35 个存量文件任一无关
编辑即整文件拦截，把批量清洗倒灌进每次改动，违背「存量豁免 + 新增拦截」既定模式）；
全量清洗后翻转（清完再涨，§1.3 已定预防先行）。

## 4. Recommendation

**Option A**。理由：

1. 与仓内既定增量门禁模式（P51 / P65）一致，语义可预期；
2. 机制碎块均已存在（检测逐行可定位；hunk 解析两处先例；`checks/` 共享模块四处先例），
   本提案主体是**抽取与接线**，不是新机制；
3. 覆盖全部两类失效来源，避免 Option B 的策略不对称；
4. 存量清洗与预防解耦——符合 §1.3 的既定处置顺序。

## 5. Proposed Changes

1. **新建 `tools/checks/comment_language.py`**（检测单一事实源）：把 `repo-lint.py:364-420`
   的 Rule 2 逻辑（三引号状态机 + 豁免清单：shebang / 分隔线 / 裸标签 / noqa / TODO / FIXME /
   Workflow 关键词 / 短文本）**逐条逐字迁移**；模块返回结构化结果
   （`(rel, lineno, body)`）；`repo-lint` 侧的组装消息与现输出**逐字一致**（parity 见 §6）。
2. **`tools/repo-lint.py`**：Rule 2 段改为调用共享模块，仅保留目录遍历与
   EXCLUDED_DIRS 过滤；全量扫描输出与 WARN 计数不变。
3. **`tools/pre_commit_gate.py`**：新增检查项 #5「staged 代码注释语言（Rule 2，行级增量）」：
   - staged 文件过滤 `^(cli|tools)/.*\.py$`（沿用 `staged_files`，同一 git 来源）；
   - 新增行集合 = `git diff --cached -U0 -- <rel>` 的 hunk 新增侧行号
     （解析方式参照 `format-jdt-gate.py:192` `_parse_hunk_ranges`）；
   - 违规 ∩ 新增行非空 → 拦截（exit 1），输出带 `文件:行号` 定位 + `NO_VERIFY_HINT`
     （`--no-verify` 逃生门保留，与既有四项检查一致）。
4. **`tools/README.md`**：登记新模块（check.py 的工具注册检查会核）。
5. **测试**：
   - 单元（检测器）：与现行为 parity 的正反例——中文注释过、英文注释拦、豁免清单逐条、
     三引号字符串内不误报、单行 docstring 后注释不漏报（2026-09-21 外部盲检 C6 场景）；
   - 单元（hunk 解析）：多 hunk / 新文件 / 纯 rename 无 hunk / 空 diff；
   - 集成（临时 git 仓，参照 `cli/tests/test_pre_commit_gate.py` 现有模式）：
     a) 新文件英文注释 → 拦截；b) 新文件中文 → 放行；
     c) 修改文件未触及存量英文注释 → 放行（存量豁免）；
     d) 修改文件中新增英文注释行 → 拦截（新增拦截）；
     e) 无 staged 代码文件 → 不阻塞（现有短路路径不回归）。
   - **Failure-Proof（P60 纪律，每条断言配「弄坏→必报」）**：移除新增行过滤 → (c) 必须失败；
     移除检查注册 → (a) 必须失败；改用工作区 diff 替代 `--cached` → 对应场景必须失败
     （防「测试全绿但检查已死」——2026-09-29 P76/P74 两次实证）。
6. **明确不做（边界）**：❌ 存量 202 条不在本提案清洗（预防先行，清洗另批）·
   ❌ 不扩展 Rule 2 检测范围（docstring 维持现有语义）· ❌ 不重构 `format-jdt-gate.py`
   的 hunk 解析（两处先例并存成本可接受，统一另案）· ❌ 不覆盖 Rule 1 / Rule 3
   文档类语言检查（低频、非本债来源）。

## 6. Validation Plan

| # | 验证 | 通过标准 |
|---|---|---|
| 1 | 全量单测（含新增） | 全绿；基线 1157 → 1157+N |
| 2 | repo-lint parity | 重构前后 WARN 列表逐条一致（202 条定位不变、WARN 总数 220 不变） |
| 3 | 端到端（真实仓 staged 演练） | 新文件英文注释提交被拦（带行号）；存量文件无关编辑正常提交；存量文件新增英文注释被拦；`--no-verify` 可用 |
| 4 | Failure-Proof | §5.5 破坏清单逐条「弄坏→必报」 |
| 5 | 门禁 | check.py PASS · workflow-command-audit 0/0/0 · path-audit 0 broken · quick-check OK |
| 6 | 实施后观测 | 下一实现批次英文注释类 WARN 增量为 0；存量 220 清减曲线由清洗批次跟踪 |

## 7. Risks

| # | 风险 | 缓解 |
|---|---|---|
| R1 | 误伤合法英文注释（标识符、代码片段、工具指令） | 检测器沿用既有豁免清单（经 2026-09-21 外部盲检 + 2026-10-10 巡检两次实仓校准）；仅拦新增行；`--no-verify` 保留；全量扫描语义不变 |
| R2 | 抽取重构致全量扫描行为漂移 | parity 验证（重构前后逐条 diff）+ 检测器正反例测试（含 C6 回归场景） |
| R3 | hunk 解析错误（漏拦/误拦：多 hunk、CRLF、rename） | 单元 + 集成双层覆盖；与 P51 实战多轮的同构实现对齐 |
| R4 | 摩擦导致绕行 `--no-verify` | 拦截信息含 `文件:行号` + 规则依据 + 修法（改为中文注释）；成本即写注释用中文（LANGUAGE_CONVENTION 本身要求） |
| R5 | 范围蔓延（存量 / docstring / 其它规则混入） | §5.6 显式边界清单 |

---

## Review Log

| Role | Verdict | Notes |
|---|---|---|
| 2026-10-13 | **§3.1 已补**（状态不变） | 事后按 proposal-policy §1.2 评估闭门造车嫌疑：补前无外部依据 → **有嫌疑**，已补 golangci-lint `--new-from-rev` 增量模式 + 提交期增量的适用边界。 |
| User | **Approved Option A**（2026-10-14） | 用户确认继续实施；存量不清洗、仅新增行拦截的边界获准。 |



## Implementation Record — 2026-10-14

- 实施：新增 `tools/checks/comment_language.py` 共享 Rule 2 扫描器；`repo-lint.py` 复用检测逻辑；
  `pre_commit_gate.py` 检查 staged 的 `cli/**/*.py` 与 `tools/**/*.py` 新增行；登记工具并新增集成测试。
- 验证：30 项门禁相关测试通过；三项变异（去掉新增行过滤、改用工作区 diff、移除主流程注册）均被测试捕获。
- repo-lint：基线与实施后均为 221 条 WARN；除 `repo-lint.py` 自检输出的源码行号随抽取移动外，其余发现逐项一致。
- 全量 `tools/check.py`：修复前 1219 tests 中 1 failure；根因为临时仓库未固定 `core.quotePath`，现已在测试夹具显式设为 `false`。修复后单项路径测试与全量 check.py 均 PASS（全量摘要 2 warnings，均为开放提案/报告待办提示）。首次运行另暴露并已修复 `WORKFLOW_KEYWORD_RE` 兼容导出缺失。
- 仅在真实只读仓运行部分旧测试时，6 项因尝试写入仓库 `_probe_*` 文件被文件系统拒绝；测试副本内对应测试可运行。
