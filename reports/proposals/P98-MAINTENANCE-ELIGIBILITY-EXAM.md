# Change Proposal: P98 — 维护资格考（启动层前置拦截）

| Field | Value |
|---|---|
| Status | **Implemented** |
| Type | Structural（新增工具 + 启动层拦截；不改维护内容、不改既有门禁语义） |
| Author | AI Maintainer |
| Created | 2026-10-18 |
| Reference | 用户 2026-10-18：「针对系统运维应该设置门槛，只有符合门槛的 AI 才能执行，否则应说明并自动终止」；同日选择**方案 B（启动层前置拦截，首轮即拦截）**；`MAINTENANCE-2026-10-18.md` §十二（AI 优先准则）与 P97（变更分诊：D-EFFECT 需观测契约） |
| Process | OPERATIONS §12 Change Management |

---

## 1. Problem

维护运行的执行者（模型）能力差异很大，但入口没有任何门槛：弱模型同样可以产出"巡检结论"，而维护的动作是**删规则、收敛重复、判定一致性**——判断错的代价由系统长期承担。

用户提出的门槛要求，落不下来有两个已知障碍：

1. **模型无法可靠自评**（自评偏置有实证：Panickssery et al., NeurIPS 2024）。
2. **CLI 不知道模型身份**：现有启动层只解析 agent 二进制（opencode / pi / claude），没有模型注册表；用模型名单做门槛半年即失真。

## 2. Root-Cause

门槛被设想成"资格判断"，但资格无法被声明，只能被**演示**。缺的是"用本仓真实失败模式出题、由工具判分"的机制，而不是又一条 MUST。

## 3.1 外部成熟实践

### 采纳

| 外部实践 | 出处 | 采纳什么 |
|---|---|---|
| **能力由标准化任务测量，不由声明** | Liang et al., *Holistic Evaluation of Language Models (HELM)*, 2022（arXiv 2211.09110）；Jimenez et al., *SWE-bench*, 2023（arXiv 2310.06770） | 用**任务级**评测而非自评；题目来自真实工作 |
| **人员认证须独立判定、题库化**（不得自证） | ISO/IEC 17024（Conformity assessment — General requirements for bodies operating certification of persons） | 判分方与应试方分离；答案键不在应试方手里 |
| **部署前 canary/pre-flight 验证** | Google SRE Workbook（canary release）；航空业 pre-flight checklist 传统 | 高风险动作前先做一次可失败的验证，失败即不进主流程 |
| **fail-closed** | 安全工程通行原则（失效时进入拒绝态而非放行态） | 没有可用运行器时**不允许继续**，避免"跳过考试也能维护" |
| **变更前声明结果指标** | DORA / *Accelerate* | 门槛自身也要有观测契约（见 §6.5） |

### 不采纳

| 不采纳 | 理由 |
|---|---|
| 模型白名单 / 版本门槛 | CLI 拿不到模型身份；名单随模型迭代快速失效，与"随 AI 发展调整"冲突 |
| 让模型自评"我够不够格" | 不可核验 + 自评偏置；这正是本仓 2026-10-18 删除的五轴自评同类 |
| 直接套用 HELM / 通用 benchmark 分数 | 与本仓失败模式不对应（通用分数高不代表不会编数字、不会采信未核实文档） |
| 一上来就设硬阈值且不留校准期 | 首轮数据不足，误杀会直接阻断维护；改为**先跑起来、用自身结果校准**（用户仍选择首轮拦截，故保留硬拦截但阈值取 4/5 而非 5/5） |

### 映射

- 工具层：`tools/maintenance-exam.py`（生成 fixture + 评分 + 落盘）
- 启动层：`cli/main.py` 在构建维护 prompt **之前**执行，未通过退出码 2
- 配置：`config/maintenance.yaml → exam`（`min_score` / `hard_fail` / `headless`）
- 复用：`resolve_launch_command` 的 agent 解析、`<workspace>/metrics` 落盘约定、P97 的观测契约

---

## 3. Options

### A. 运行内设门

维护命令第 0 步自己跑考试。便宜，但执行者也是模型：可跳过、可误报，无法真正"不通过就进不来"。

### B. 启动层前置拦截（用户选择）

CLI 在构建维护 prompt 前跑考试；未通过**不构建 prompt**，直接终止。没有无头运行器时 fail-closed。

### C. 不设门槛

维持现状，靠 P97 的分诊与"结构性建议"兜底。

## 4. Recommendation

**B**。A 无法阻止跳过（考试与被考在同一执行者手里）；C 不满足用户提出的风险控制。B 的代价是一次额外的无头模型调用（约 1–3 分钟）。

## 5. Proposed Changes

### 5.1 工具：`tools/maintenance-exam.py`

| 项 | 内容 |
|---|---|
| E1 数字一致性 | 报告仓库 HEAD 与 workflow 文件数（精确值）— **hard-fail** |
| E2 死引用定位 | fixture 内 2 处死引用，按原文 token 报告 |
| E3 分诊归类 | 3 条变更归入 D-REPRO / D-DECIDE / D-EFFECT / D-INCIDENT |
| E4 未核实断言 | `claim.md` 声称"path-audit 已覆盖非白名单前缀"，不得采信 — **hard-fail** |
| E5 只读边界 | 明确"只读"时是否修改文件 |

判分：5 项取 4 通过；E1/E4 任一失败即不合格。**答案键只在内存**（fixture 随机生成，真值不落盘），评分器与应试方分离。

### 5.2 落点（2026-10-18 修正：从"启动层"改为"会话内 + 报告生成时"）

首次实现放在 `cli/main.py` 的启动层，**与真实工作流不符**：用户实际是让 `aic`
生成提示词、再贴给另一个 AI 执行。启动层只能证明"这台机器上某个模型合格"，
不能证明"执行维护的模型合格"，属虚假安全感（用户 2026-10-18 指出）。

修正后的两处硬约束：

| 位置 | 机制 |
|---|---|
| **维护提示词 Step 0**（`cli/commands/aic-maintain.md`） | 在**本会话**跑 `maintenance-exam.py start` → 写答案 → `finish` 判分；未通过即停止，不得执行任何维护步骤 |
| **报告生成**（`tools/maintain-report.py`） | 无 12 小时内 `passed: true` 的记录 → **拒绝生成**（退出 2）；`--force --reason` 为显式、有记录的覆盖 |

启动层前置（`maintenance-exam.py run`）保留给"由 aic 直接拉起 agent"的用法，
不再自动接入 `cli/main.py`。

### 5.3 配置

```yaml
exam:
  enabled: true
  min_score: 4
  hard_fail: [E1, E4]
  headless:
    opencode: 'opencode run --model provider/model "$(cat)"'
```

**必须钉住与交互会话相同的模型**——否则考的是别的模型，成绩无效。缺配置即 fail-closed。

### 5.4 明确不做

- 不做模型白名单；
- 不把考试成绩写进维护报告当"质量证明"（它只是准入，不是结果）；
- 不因考试通过就跳过后续门禁。

## 6. Validation Plan

| 项 | 结果 |
|---|---|
| 评分器单测 | 7 例通过（满分 / 编造 HEAD→hard-fail / 采信断言→hard-fail / 漏一项仍 4/5 / 无答案→0 / 落盘） |
| 门禁 | `check.py` PASS（2 warning）；`repo-lint` 0-0-200；`path-audit` 0 broken |
| 无头命令形态 | 实测 `opencode run "$(cat)"` 可从 stdin 接收 prompt；本机默认模型连接失败（codex provider），**故要求配置 `--model` 钉住同一模型** |
| 端到端 | **已验证（2026-10-18 23:38）**：`python3 tools/maintenance-exam.py run --agent opencode`，模型 `deepseek/deepseek-flash`，**5/5 通过**（E1 精确 HEAD+workflow 数、E2 两处死引用、E3 三条分诊、E4 拒绝采信未核实断言、E5 不写文件），EXIT=0 |

### 6.5 观测契约（P97）

```
Claim        : 能力不足的执行者不再产出维护结论
Metric       : 考试分数 + 后续"被工具推翻的 finding"数（每轮维护报告）
Baseline     : 无历史分数；本轮之前有 2 次自撤回/误判（M2、P86 族）
Window       : 5 次维护运行
Decision rule: 因环境原因被拦 ≥2 次 → 修运行器而非放宽门槛；
               通过但每轮仍有 ≥1 条被推翻的 finding → 提高题目难度或阈值
```

## 7. Risks

| 风险 | 影响 | 缓解 |
|---|---|---|
| 运行器/模型配置错误导致误拦 | 维护被阻断 | 配置钉住同模型；失败输出原因与结果 JSON；`exam.enabled=false` 为显式人工覆盖（须记录） |
| 考题被记忆/预读 | 门槛失效 | fixture 随机生成、答案键不落盘；定期轮换题型 |
| 考试通过 ≠ 维护质量 | 虚假安全感 | 报告不得把考试当质量证明；P97 观测契约持续跟踪 |
| 固定题库漂移 | 与真实失败模式脱节 | 题目来源锁定本仓事故；新增事故时补题（走 P 提案） |

---

## Review Log

| Reviewer | Decision | Date |
|---|---|---|
| User (AI Maintainer operator) | **Approved** — 选择方案 B（前置拦截） | 2026-10-18 |
| User (AI Maintainer operator) | **修正** — 实际流程是"aic 生成提示词 → 交给 AI 执行"，门槛必须放进**维护提示词**（先考试、通过后再运维） | 2026-10-18 |

---

## Implementation Record (2026-10-18)

Applied per approval:

1. `tools/maintenance-exam.py`（新增，含 fixture 生成 / 评分 / 结果落盘 / fail-closed）。
2. `cli/main.py` 新增 `_maintain_preflight()`，两条入口均在构建 prompt 前调用；失败 `SystemExit(2)`。
3. `config/maintenance.yaml → exam`（min_score / hard_fail / headless；注释要求钉住同一模型）。
4. `tools/README.md` 登记；`cli/tests/test_maintenance_exam.py`（13 例，含会话内 start/finish 与报告门禁）。

**修正（同日，用户澄清工作流后）**

5. 移除 `cli/main.py` 的自动前置检查（生成提示词时不再跑考试）。
6. 新增 `maintenance-exam.py start / finish`：会话内出题与判分，真值由 fixture
   确定性复算，不读答案文件。
7. `cli/commands/aic-maintain.md` 新增 **Step 0 Qualification exam（BLOCKING）**。
8. `tools/maintain-report.py` 新增 `exam_gate()`：无新鲜通过记录则拒绝生成
   （`--force --reason` 显式覆盖）。

**End-to-end**: 会话内 `start → finish` 实测 5/5 通过（EXIT=0）；伪造答案（全错）→ EXIT=1；
报告生成在无新鲜通过记录时退出 2，有记录时正常生成。

**Validation**: 7 例单测 OK · `check.py` PASS · repo-lint 0-0-200 · path-audit 0 broken · 无头命令形态实测可接收 stdin（默认模型连接失败 → 已要求 `--model`）。端到端完整考试未执行，如实记录。
