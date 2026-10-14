# 系统巡检报告 — 2026-10-10（weekly）

- 类型: 系统巡检（MAINTENANCE）
- 模式: weekly
- 日期: 2026-10-10
- 范围: 全量（delta 判定 CHANGED：自 2026-09-28 起 81 提交 / 121 文件，覆盖全部 8 区域 → 建议子集全部执行）
- 上期: 2026-09-28（on-demand / env-init 专项）；计划内周检（next_maintenance 2026-10-05 已到期，用户授权本次执行）

---

## 一、工具校验结果（自动生成，AI 核对补充说明）

| quick-check | verdict **OK**（findings 0） |
| lint | Skills: 39 | Files: 39 | BLOCKERS: 0 | ERRORS: 0 | WARNINGS: 220 |
| path | OK: no broken path dependencies |
| extensions | Summary: 0 errors, 0 warnings |

说明：lint WARN 220 的构成与增量归因见 §二 中 2（F2 债务登记）。

### 指标对比（自动生成，需 AI 核对变化原因）

| 指标 | 上期 | 本期 | 变化 |
|---|---|---|---|
| Skills | 39 | 39 | = |
| Workflows | 16 | 16 | = |
| RFC | 14 | 14 | = |
| Governance | 63 | 67 | +4 |
| Templates | 27 | 27 | = |

（上期快照 timestamp: 2026-09-28T17:24:51.978939；本期快照于本次运行末重取：
2026-10-10T19:34:14.941882，含本日全部提交）

变化归因：

- Governance +4 = 09-29 ~ 10-10 新增 4 文件（均为已记录动作）：
  `gate-self-verification.md`（P60 门禁自证纪律，09-29）· `policies/phase-contract.md`（P76，09-29）·
  `task-card-claims.md` / `verification-claims.md`（P71 Inbox 晋升，本日）。
- 技能体量微增：average 490 → 492。`memory-capture` 129 → 172、`task-splitter` 290 → 313
  （前者与 §二 WARN +1 同源，越过 no-workflow.md 检查阈值）。

---

## 二、巡检发现（AI 填写，按严重度分级）

### 中 1 — F1：skip 语义测试依赖机器级 /tmp 夹具，5 用例退化（已修复，`3528a77`）

**现象**：`cli/tests/test_skip_semantics.py` 5 个用例失败——4 个得到 `('input','failed')`
（期望 check/not-applicable 或 env/failed）；1 个（`test_not_participating_is_preemptive_does_not_spawn`）
因夹具缺失连带其他 develop 门禁失败（block → exit 1 ≠ 期望 0）。

**根因**：夹具硬编码为 `/tmp/opencode/blind/src`（机器级临时目录），随机器 /tmp 清理丢失。
`tools/format-jdt-gate.py` 的参数校验在源目录不存在时先行返回 `input/failed`，
早于 env/check 判定 → 门禁行为被输入层遮蔽，5 个断言退化为同一个 input 分支。

**修复**（用户确认：测试自包含夹具）：仓内新增 `cli/tests/fixtures/dirty-src/DirtySample.java`
（真实 JDT 违规、无注释；format-check / comment-lint 均可通过），模块导入期 copytree 到
非 git 临时目录——非 git 目录使 `--changed` 回退全量扫描，确定性触发违规；
夹具缺失将在导入期直接报错（fail loud），不再有静默假通过。

**验证**：该文件 15/15 OK；非空转核验（真实 JDT 运行 → warned / differ=1）；全量单测 1157 OK。

### 中 2 — F2：lint WARN 债务 97 → 220（英文代码注释 +122），提交期无 Rule 2 门禁（留债登记）

精确分解（09-28 锚点 worktree 实测 vs 本日）：

| 类别 | 09-28 | 本期 | 增量 |
|---|---|---|---|
| 英文代码注释（LANGUAGE_CONVENTION） | 80 | 202 | **+122** |
| skill.md 无 workflow.md | 15 | 16 | +1 |
| Maven 字面量 / aic-env-init 中文 | 1 / 1 | 1 / 1 | = |
| **合计 WARN** | **97** | **220** | **+123** |

+122 的归属：**98 条**在 09-28 后新增文件（`checks/secret_scan.py` +31、`checks/phase_contract.py` +17、
`contract-eval.py` +11、`test_memory_drafts_exemption.py` +10、`checks/reports_scope.py` +7 等 13 文件）；
**24 条**为既有文件新增（`checks/memory.py` +16 随 P71、其余为 P69/P79 测试更新）。
即增量集中在 **09-28 ~ 09-30 的 P71 / P76 / P78 / P79 实施批次**。

**机制缺口**：`repo-lint` 全量扫描是唯一发现点，而各实施批次的收尾门禁只引用
BLOCKER/ERROR（`0/0`），WARN 未被核对；`tools/pre_commit_gate.py` 覆盖 Rule 4 语言区、
workflow 契约、memory 英文、secret 扫描，**不含 Rule 2（代码注释→中文）**——
英文注释可在全绿门禁下持续提交（`repo-lint --files` 子集模式现仅覆盖 Rule 4）。

**处置（用户裁定）**：本轮**留债登记**，不清洗存量；预防建议见 §四。

### 低 3 — F3：P79 两份评审未登记 reports/README.md（已修复，`a941503`）

`P79-D2-INTEGRATION-REVIEW.md` / `P79-V1-AUDIT.md`（均 2026-09-30，Review 类，
状态 Implemented）未登记索引 → proposal-audit 2 条 WARN。已补登「评估与评审报告」表，
注明缺陷族结论处置（N1-N5 闭环、A2 冻结、D1/N2 转 V2、V1 已 FREEZE）。

### 低 4 — F4：本报告骨架未登记（随本报告定稿登记闭环）

`MAINTENANCE-2026-10-10.md` 骨架生成后未登记 → check.py 第 17 项提示。定稿即登记，闭环。

### 低 5 — F5：aic-maintain.md 工具检查行 context-audit 裸调用不产生审计（已修复，`a941503`）

`python3 tools/context-audit.py` 无参数只打印 usage，不执行审计 → 改为 `--recent`
（审计最近会话）；命令文件 99 行不变，薄命令门禁 0/0/0。

### 信息 — 知识生命周期（P71 5.9 五项计数 + 分母快照，本次必录）

- **generated 5 / triaged 5 / promoted 5 / redirected 0 / discarded 0**（无 discard，无 reasons）
- by_type（候选来源）：**change-impact 5**；develop 0 / review 0 / bugfix 0
  —— 本轮 drafts 批次仅含 change-impact 来源，显式 0 为可归因事实
- **运行分母**（四类仪器化运行）：develop 9 / review 2 / bugfix 0 / change-impact 1 = 12
  → 捕获率 0.42（5/12，下界口径）
- **快照路径**：`metrics/by-machine/LAPTOP-PAUJ4QB5/knowledge-runs.jsonl`
  （首条，watermark 20260929-170742）
- 首次基线观察：**develop 0/9（入口未产出，记观察项）**；review / change-impact 低于样本下限
  （n<4 读作「样本不足」）；四周后按方向复核，不带目标
- 处置：C1/C3/C5 → `memory/java/integration.md`；C2/C4 → ai-system 两个新 topic 文件 +
  `coding-memory.md` 索引；候选源逐条核验（形式强度：commit hash > 引用片段 > file:line）；
  drafts 已删；memory 英文门禁通过（提交 `0b1583a`）

### 信息 — 周度专项（依赖图 / 孤儿 / 重复 / 健康分）

- 依赖图：42 个技能条目 / 4 层，**0 真实依赖环**（3 组 doc-only 提及环，经复核为指引非依赖）
- 孤儿资产：0
- 重复检测：9 组逐字重复段，均为有意复用（模板/契约引用），非缺陷
- 健康评分：13 通过 / 0 失败 / 2 N/A（无 playbooks/、checklists/）→ 100% HEALTHY

### 信息 — 提案与开放项盘面

0 gate error / 7 开放提案 / 4 open action items（P75 / P77 为 09-28 后新增在途；
P42 / P46 / P67 / P68 / P73 延续，P22 / P26 / P28 / P65-C2 开放项延续）。见 §六。

---

## 三、一致性抽查结论（AI 填写，逐项通过/失败）

| 抽查项 | 结论 | 说明 |
|---|---|---|
| workflows/*.md 八段完整与顺序 | 通过 | 16 workflow；check.py 结构项；workflow-command-audit 0 blockers / 0 errors / 0 warnings |
| config/workflows/*.yaml 注册表最小化 | 通过 | 仍为 name/workflow/runtime 三键，无回胀（check.py registry 链 PASS） |
| 引用路径存在性（standards/ loaders/ templates/prompts/ cli/commands/） | 通过 | path-audit 0 broken；prompt build（16 workflow + 14 command）全通过 |
| Doc-vs-reality（AGENTS.md / 契约图 / OPERATIONS / tools README） | 通过 | check.py 第 2/6/15/16 项；新增 `tools/checks/` 5 模块后工具注册检查 PASS |
| 状态卫生（`workspaces/.aic-state.yaml` 引用） | 通过 | 6 个引用项目均存在于 workspaces/（含 last_project） |
| run-log 覆盖（未提交改动 vs logs/ 记录） | 通过 | 本批改动（`3528a77` / `0b1583a` / `a941503`）均属本次运行并记入诊断日志 |
| Phase Contract（P76 门禁） | 通过 | check.py 第 16 项：frontmatter phases × runtime 标题 / activation / pass_criterion 一致 |
| reports/ 归属（P74 白名单） | 通过 | 第 17 项；两份 P79 评审为 Review 类（已登记）；本报告定稿登记 |
| 上期建议闭环核验 | 通过 | P36 已补 Implementation Record（2026-09-28 判据收敛）；`aic-env-init.md` 措辞已标 workspace 层为可选兜底 |
| 提案遗留（proposal-audit --refresh-index） | 记录 | 7 开放提案 / 4 open items（§六）；索引已刷新（74 proposals） |

---

## 四、修复动作与建议清单（AI 填写）

### 本次已实施（用户逐项确认）

| # | 动作 | 层级 | 验证 |
|---|---|---|---|
| 1 | `test_skip_semantics.py` 自包含夹具 + 仓内 `fixtures/dirty-src/`（`3528a77`） | 测试 | 15/15 OK；真实 JDT 运行核验非空转；全量 1157 OK |
| 2 | `reports/README.md` 补登 P79 两份评审；`aic-maintain.md` context-audit → `--recent`（`a941503`） | 索引 / 命令文档 | proposal-audit WARN 3→1（仅剩本报告）；context-audit --recent 实测产出审计；薄命令门禁 0/0/0 |
| 3 | P71 Inbox 批量晋升 5 条（C1-C5），正典英文 + 来源标注，drafts 删除（`0b1583a`） | 知识 | memory 门禁通过；5 项计数与分母快照落盘（§二 信息） |
| 4 | 本报告定稿登记 reports/README.md（闭环 F4） | 索引 | proposal-audit 归零（仅余开放项记录） |

### 门禁结果（修复后）

- `tools/check.py` → PASS（本报告登记后仅余提示类：7 开放提案 / 4 open items）
- `python3 -m unittest discover -s cli/tests` → **1157 OK**（72.181s；F1 修复前 5 FAILED）
- `tools/repo-lint.py` → BLOCKERS 0 / ERRORS 0 / WARNINGS 220（F2 债务，见 §二）
- `tools/path-audit.py` → 0 broken；`tools/workflow-command-audit.py` → 0/0/0
- `tools/quick-check.py` → OK / findings 0；`tools/proposal-audit.py --refresh-index` → 0 gate error
- `tools/context-audit.py --recent` → 最近会话 1162 消息 / full-history 745,083 chars
  （~15.4M tok 估计，P70 趋势观测，不是 token 目标）

### 建议（仅记录，未实施 —— 结构性变更走提案流程）

1. **F2 预防（建议另行立提案）**：把 Rule 2（代码注释→中文）覆盖纳入提交期门禁——
   对 staged 代码文件执行注释语言检查（扩展 `pre_commit_gate.py` 或 `repo-lint --files` 子集模式）。
   动机：本轮 122 条英文注释全部在「BLOCKER/ERROR 0/0」的全绿提交中进入仓库；
   不改变现状则下一批实现会继续累积。
2. **F2 存量清洗不在本轮**（202 条 / 35 文件，集中在 09-29 ~ 09-30 批次）——
   建议预防机制落地后再批量治理，避免「清完再涨」。
3. 低风险观察项：`workspaces/.aic-state.yaml` 的 maintain 计数 35 次（机器本地文件，
   无处置动作，仅记录）。

---

## 五、quick-check 趋势（自动生成）

| 日期 | verdict | findings |
|---|---|---|
| 2026-09-24 | OK | 0 |
| 2026-09-28 | OK | 0 |
| 2026-09-29 | OK | 0 |
| 2026-09-30 | OK | 0 |
| 2026-10-10 | OK | 0 |

## 六、提案状态（自动生成）

- proposal-audit: 0 gate error / 0 warn（本报告定稿登记后）/ 7 开放提案 / 4 open action items
  - 开放: P42-TR5-TEMPLATE-SKELETON.md
  - 开放: P46-TR5-DEBT-VALIDATION-MARKER.md
  - 开放: P67-STRUCTURAL-SMELL-CAPABILITY.md
  - 开放: P68-WORKQUEUE-HANDOVER.md
  - 开放: P73-CODE-REVIEW-HISTORY-REENTRY.md
  - 开放: P75-RUNTIME-TEMPLATE-SIZE-GOVERNANCE.md
  - 开放: P77-HINDSIGHT-EVALUATION.md
  - P22-WSL-ENVIRONMENT-INTEGRATION.md:144 `contexts/project.yaml` 与 `workspace.yaml` 两处 repo 路径来源统一（`repo_path_for` 仍只读 project.yaml，实际数据在 workspace.yaml）→ 仍开（季度候选 C；P58 已使 workspace.yaml 成为容器映射权威源，剩余为 `repo_path_for` 收口）。
  - P26-MAIN-CHAIN-BRANCH-RULE.md:52 分支扩展 provider（extensions/ 提供者，按需；契约已预留）
  - P28-CHANGE-ID-GENERATION.md:46 D：AI 可选生成（skill 层落点）——触发条件未到（不引入 wizard LLM，Evolution Principle）
  - P65-C2-PROFILE-SEMANTICS.md:298 C2（按需）：若业务侧提出「门禁须与 IDE 行为同源」，按 CI/批处理形态引入 IDEA 引擎基线（`format.sh`/`format.bat`，需解析 stdout 取代退出码、并处理单实例互斥与冷启动成本）—— 见 §C2 二审
