# Change Proposal: P100 — repo-lint 存量告警基线化（存量冻结 / 新增可行动）

| Field | Value |
|---|---|
| Status | **Implemented** |
| Type | Structural（门禁语义补齐：repo-lint 输出契约 + check.py 消费点 + 新基线文件；**不改规则集合、不改退出码语义**） |
| Author | AI Maintainer |
| Created | 2026-10-19 |
| Reference | `reports/maintenance/MAINTENANCE-2026-10-19.md` §二 M1/§四 B5；用户 2026-10-19 裁定「评估后按①执行」；系统性来源 = `MAINTENANCE-2026-10-10.md` §二 F2（用户裁定「留债登记，不清洗存量」）+ **P81（Implemented）** 提交期 Rule 2 增量门禁 |
| Process | OPERATIONS §12 Change Management |

---

## 3.1 外部成熟实践

### 采纳

| 外部做法 | 出处 | 为什么适合本系统 |
|---|---|---|
| **基线文件 + 只减不增**：`rubocop --auto-gen-config` 生成 `.rubocop_todo.yml`，把当前全部 offense 折成配置，"The point is for the user to remove these configuration records one by one as the offenses are removed" | RuboCop 官方文档 <https://docs.rubocop.org/rubocop/latest/usage/auto_gen_config.html>；rubocop 仓自述文件 <https://github.com/rubocop/rubocop/blob/master/.rubocop_todo.yml> | 与本仓「存量 199 已裁定留债」的处境同构：需要的不是清洗，而是**把存量与新增分开** |
| **per-file「恶化即报、不吸收」**：ESLint bulk suppressions 以文件为单位抑制，文件内新增即重新报警 | P96 §3.1 已引（ESLint v9.24.0，该节为 P96 实施时的一手核验） | 决定基线的**身份粒度**：按「类别 + 文件」计数，而非按行/按消息；避免行号漂移造成假新增 |
| **只看新代码**：`golangci-lint` 的 `issues.new-from-rev` / `new-from-merge-base` / `new-from-patch`，"The idea is to not fix all existing issues. Fix only newly added issue" | <https://golangci-lint.run/docs/welcome/faq/>；字段定义 <https://github.com/golangci/golangci-lint/blob/ab192139/pkg/config/issues.go> | 印证「新增才是可行动信号」；本仓 **P81 已按此形态落在提交期**（staged added-line 门禁）→ 复用而非重造 |
| **新代码零容忍 + 不设专项还债冲刺**：SonarQube「Clean as You Code」new code definition，"requiring new code to be issue-free … gradually improve the overall codebase quality … without dedicated debt-addressing sprints" | <https://docs.sonarsource.com/sonarqube-server/user-guide/about-new-code>；<https://www.sonarsource.com/blog/clean-as-you-code/> | 为「阈值只对 new 生效、存量不设清洗冲刺」提供依据（正是 10-10 留债裁定的机理化表达） |

### 不采纳（及理由）

| 不采纳 | 理由（具体，非「不适合我们」） |
|---|---|
| **golangci-lint 的 git-rev 差分作为 full-run 判据** | 本仓 P81 已在**提交期**用 rev/added-line 形态覆盖；full run 再做一次 rev 差分 = 同一机制的第二个消费者，且会漏掉「工作区已改但未提交」的新增。full run 需要的是**与提交状态无关**的存量/新增分离 → 用基线文件而非 rev |
| **RuboCop 式的「按文件关闭 cop / 排除文件」吸收** | 那是**关闭规则**；本仓规则集合（`LANGUAGE_CONVENTION` Rule 2 等）是治理资产，不得因存量而降级。基线只记录**计数上限**，文件一旦恶化立即报 —— 正是 ESLint 的「不吸收恶化」那一半 |
| **SonarQube 的「new code period / 时间窗」** | 依赖服务端时间窗状态与历史分析库；本仓门禁必须**离线、确定性、单机可复算**（`check.py` 无服务端）。故取「基线快照」而非「时间窗」 |
| **CI 自动重基线** | RuboCop 官方对反复重基线的反模式警告（P96 §3.1 已引）→ 本仓把重基线限定为**显式人工动作**，且要求在提交信息说明 |

### 映射

- **落层**：Standards/Tooling 层（`tools/repo-lint.py` + `config/lint-baseline.yaml`）。不改 Runtime / Workflow / Skills 的职责边界。
- **复用**：P96 的「冻结基线 + 只减」纪律与其 fixture 形态；P81 的 Rule 2 共享模块 `tools/checks/comment_language.py`（**不复制**判定逻辑，只消费其 warning 列表）；`tools/checks/*` 既有分层「工具只上报、gate 决定严重度」。
- **既有约束**：`config/**/*.yaml` 必须可解析为 mapping（`tools/checks/config_yaml.py`）→ 基线放 `config/lint-baseline.yaml` 即获免费完整性校验；本提案新增代码注释一律中文（Rule 2 不被自己触发）；`repo-lint` 退出码语义不变（warning 仍 exit 0）。

---

## 1. Problem

1. **事实**：full run 恒定 `WARNINGS: 199`（`english-comment` 182 / `skill-no-workflow` 16 / `maven-literal` 1，共 33 + 16 + 1 文件）。
2. **这 199 是"已裁定的存量"**，不是漏网缺陷：`MAINTENANCE-2026-10-10` §二 F2 记录用户裁定「留债登记，不清洗存量」，随后 **P81（Implemented）** 把治理方式定为提交期行级增量门禁。
3. **后果① 噪声**：同一数字在 10-10 / 10-15 / 10-16 / 10-18 / 10-19 被反复解释，每次都得出同一结论。
4. **后果② 判据失真**：`skills/repository-maintainer/metrics.md` 的 `Linter WARNING count` 阈值仍写 `<10 / 10-20 / >20 = critical`，与 199 长期矛盾（10-18 报告 §M5、10-19 §B5 两次登记）。
5. **后果③ 信号丢失**：full run 无法区分存量与新增；`check.py` 只消费 BLOCKER/ERROR，**绕过提交钩子（`git commit --no-verify`）或未经 staged 路径进入的告警没有任何 full-run 门禁**。

## 2. Root-Cause

**一个数承担了两个语义。** P81 只把增量门禁接在提交期（staged added lines），full run 从未引入「基线」概念，于是 `WARNINGS: 199` 既是"存量债务"又是"新增信号"，必然两者皆失。

次因（决定了不能照搬 rev 差分）：告警身份此前无定义 —— `repo-lint` 的告警消息内嵌**行号与正文**（`f.py:194: <comment text>`），任何无关编辑都会平移行号、任何改写都会变更正文，因此以「消息相等」或「rev 差分」做 full-run 身份都会产生假新增。

## 3. Options

| # | 方案 | 成本 | 收益 | 风险 |
|---|---|---|---|---|
| **A（推荐）** | **基线文件**（类别 + 文件计数，只减不增）；输出 `WARNINGS: 199 (baseline 199, new N)`；`check.py` 对 `new > 0` 报 error | 中（1 新文件 + 2 处代码 + 1 处文档 + 测试） | 恒定噪声 → **可行动信号**；阈值可对 new 生效；补齐 full-run 门禁；不再逐轮重议同一数字 | 基线漂移；按文件计数对"同量跨文件迁移"不敏感（见 §7） |
| B | 只调阈值（199 → 250） | 极小 | 消除判据矛盾 | 存量仍是恒定噪声；**不动机制**，明年重开同一议题 |
| C | 全量清洗 182 条英文注释 | 大（33 文件 / ~9.5k 字符） | WARN 数字变小 | **推翻 10-10 用户裁定**；零运行时收益；审查成本高；且不解决"未来还会长出来" |
| D | full-run 引入 git-rev 差分 | 中 | 增量可判 | 与 P81 提交期机制重复；漏"未提交的新增"；依赖 rev 稳定性 |

## 4. Recommendation

**选 A。** 理由：C 修的是"数字"、B 修的是"阈值"，只有 A 修的是**语义**（把存量与新增分开）——而语义才是后果①②③的共同根因。A 同时复用 P96 的既有纪律与 P81 的既有模块，不引入与提交期重复的机制，也不关闭任何规则。

## 5. Proposed Changes

| # | 文件 | 变更 |
|---|---|---|
| 1 | `config/lint-baseline.yaml` | **新增**：199 条存量基线，按 `rules.<class>.files.<relpath>: count` 冻结；含 `_doc` 纪律说明与 `generated` 日期 |
| 2 | `tools/repo-lint.py` | 新增 `warning_class()` / `current_warning_counts()` / `load_baseline()` / `diff_baseline()` / `write_baseline()`；新增 `--update-baseline`；默认与 `--verbose` 输出追加 `(baseline N, new M)`；`--json` 增加 `baseline` / `new_warning_count` / `new_warnings`（**原字段与退出码不变**） |
| 3 | `tools/checks/misc.py` | 汇总行正则提为模块级 `_REPO_LINT_RE`（可被测试直接钉住）；`new > 0` → `c.error(...)` 并给出两条出路（修复 / 显式重基线） |
| 4 | `skills/repository-maintainer/metrics.md` | 阈值行改为对 **new** 生效；新增「Lint Baseline (P100)」小节（身份粒度、只减纪律、消费方、重基线命令） |
| 5 | `cli/tests/test_repo_lint_baseline.py` | **新增** 9 例：归类 / 恶化即报 / 下降不吸收 / 迁移口径 / write→diff 归零 / 真实仓输出契约 / check 层 new>0 报错 |

## 6. Validation Plan

| # | 验证 | 期望 |
|---|---|---|
| V1 | `repo-lint --repo-root .` | `WARNINGS: 199 (baseline 199, new 0)` |
| V2 | `check.py` | PASS（基线内不产生 error） |
| V3 | **可失败性**：临时给某 py 文件加 1 条英文注释 | repo-lint 打印 `[NEW]`；`check.py` 报 error（含 "new warning"）；还原后 sha256 一致 |
| V4 | 临时删 1 条存量注释 | `new 0`（下降被吸收，不产生 noise） |
| V5 | `--update-baseline` round-trip | 重基线后 `new 0` |
| V6 | 全量单测 | 0 失败（基线 1315 + 9） |
| V7 | `config_yaml` 校验 | 基线文件解析为 mapping，无新增 error |

## 7. Risks

| 风险 | 影响 | 缓解 |
|---|---|---|
| 基线长期不更新、新增持续红灯 | 阻塞提交 | 这是**正确行为**；error 文本给出「修复 / 显式重基线」两条出路 |
| 按「类别 + 文件」计数 → 同量跨文件迁移不计新增 | 漏判 1 类 | 已知残留：提交期 Rule 2 门禁仍会拦新增**行**；如未来需要更细粒度，另立提案（不在本提案范围） |
| `--update-baseline` 被滥用重置 | 基线失去意义 | 显式人工动作 + 基线 diff 进入 review + 提交信息须说明（`_doc` 与 metrics.md 双处写明） |
| `quick-check` 取 `splitlines()[-1]` 作 lint 摘要 | 输出格式改动可能破坏解析 | `TestRealRepoOutputContract` 直接钉住真实输出与 `check.py` 正则的接缝 |

---

## Review Log

| 日期 | 结论 | 说明 |
|---|---|---|
| 2026-10-19 | **Approved** | 用户裁定「接受建议，按①执行」（选项 A）。前置评估见 `MAINTENANCE-2026-10-19.md` §四 B5 |

---

## Implementation Record (2026-10-19)

Applied per approval (OPERATIONS §12 → Implement → Validate). 实施与本提案同一 run 完成。

- **落地**：`config/lint-baseline.yaml`（199 冻结；`english-comment` 182 / `skill-no-workflow` 16 / `maven-literal` 1）、`tools/repo-lint.py`（5 个函数 + `--update-baseline` + 输出/JSON 扩展）、`tools/checks/misc.py`（`_REPO_LINT_RE` + `new > 0` → error）、`skills/repository-maintainer/metrics.md`（阈值改为对 new 生效 + §Lint Baseline）、`cli/tests/test_repo_lint_baseline.py`（9 例）。
- **V1**：`WARNINGS: 199 (baseline 199, new 0)` ✅
- **V3 变异（可失败性）**：向 `cli/services/interactive.py` 追加 1 条英文注释（**不在 `repo-lint.py` 本身**——该文件受 `SELF_SCAN_BOUNDARY` 冻结，注释不参与扫描）→ 总量 200，输出 `[NEW] english-comment: cli/services/interactive.py (3 now, baseline 2, +1)`，且 `check.py` 报 `repo-lint: 1 new warning(s) above the frozen baseline`（exit 1）；还原后 sha256 `af223001…` 一致 ✅
- **V4**：删除存量注释一条 → `WARNINGS: 198 (baseline 199, new 0)`（下降被吸收、不产生 noise）✅
- **V5**：`--update-baseline` 重基线 → `new 0`，且与重基线前文件**逐字节相同**（同日、计数未变）✅
- **V6**：全量单测 1315 → **1324 项 0 失败** ✅
- **V2/V7**：`check.py` PASS（2 warning = 提案提示）· `config/lint-baseline.yaml` 经 `checks/config_yaml.py` 解析为 mapping ✅
- **偏离**：无。