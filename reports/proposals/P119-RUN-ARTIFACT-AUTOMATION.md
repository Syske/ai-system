# Change Proposal: P119 — 运行产物自动化与证据固定（Run-Artifact Automation & Evidence Pinning）

| Field | Value |
|---|---|
| Status | **Implemented** |
| Type | Structural（新增 CLI 子命令 + 工具脚本 + 技能取证步骤改写；不改 runtime/workflow 正文、不改既有 check 判定口径） |
| Author | AI Maintainer |
| Created | 2026-12-22 |
| Reference | 用户 2026-12-22 巡检后指示（「日常使用是否有发现有价值信息，比如获取工具能力需要增强等」→「同意」）；触发证据 `reports/maintenance/MAINTENANCE-2026-12-22.md` 的 §二 M4 / §三「一致性抽查」/ §四 P1 行；同轮巡检 WARN：`run_logs 103/276`、`commit_trailer 10/10`、`review 共享 worktree` |
| Process | OPERATIONS §12 Change Management |

---

## 1. Problem

2026-12-22 巡检发现三条「日常使用中反复出现、且本可机械消除」的缺口，全部有当轮证据：

**W1｜运行诊断日志的必填节靠 AI 手写，缺失成常态。**
`tools/checks/run_logs.py`（依据 `cli/services/run_log.py:56-66` 的 `REQUIRED_SECTIONS` 九节）报 **103 / 276** 份历史运行日志缺必填节；按节统计：`## 新建文件` 缺 78 份、`## 偏差 (L1/L2)` 缺 62 份、`## 修改文件` 缺 49 份。同一轮 `commit_trailer` 报默认区间 **10/10** 提交缺 `Aic-Run-Id:` trailer。

缺的这三节中，`## 修改文件` 与 `## 新建文件` 的答案在 git 里（`git diff --name-status` / 未跟踪文件）；`## 偏差 (L1/L2)` 属 Change Control 的变更分类（`governance/AI_OPERATING_RULES.md:243`），由运行/评审时人工判断，不来自 `check.py`。前两节要人重新检索一遍才能补上，于是常态性漏填。

**W2｜评审/验证的证据不固定在 commit SHA 上，共享 worktree 下会读到会变的树。**
`logs/` 全量 656 份诊断日志中，175 份提到 `worktree`、142 份提到「未提交 / uncommitted」；近期 45 份日志里 review 占 34 份。已两次踩坑：

- 评审：`workflow-review-20261214-140445-fb34bcf1` 中，`training-manage-api` 的 worktree 14:05 显示 2 个 `M`，约 20 分钟后 `git diff --stat` 变空（同批 T-004 返工在同一个 worktree 写入），同一份报告的两条结论对应了两个代码状态（`governance/memory/drafts/20261214-review-shared-worktree-evidence.md`）。
- 验证：`mvn install` / `mvn test` 在共享 worktree 里跑编译的是别人正在改的树；verify 侧改用 `git worktree add /tmp/<dir> --detach <sha>` 才消除歧义（同草稿补记，实测 `a550529a41` 检出 `git status` 为空、`install` exit 0）。

两条做法只写在草稿与技能文本里，靠 AI 每次自觉实现。

**W3｜经验没有被吸收成能力（回路停摆）。**
`governance/memory/drafts/`（git-ignored Experience Inbox）**3 篇**候选未 triage（2026-11-25 ×1、2026-12-14 ×2）；`reports/PROPOSALS.md` 18 条 open proposals / `metrics/pending-snapshots.jsonl` 79 条 pending（78 条 >21 天、最老 130 天）；`metrics/by-machine/<machine-id>/knowledge-runs.jsonl` 快照停在 2026-11-20。草稿的出口——P95（Triage 车道）与 P107（retro 吸收）——本身就是 18 条 Proposed 之二。

**非目标**：不改 runtime / workflow / 模板正文；不新增资产目录；不改 `tools/checks/*` 的判定口径；不回填 103 份历史日志；不触碰受保护路径的删除/替换。

## 2. Root-Cause

- **2.1 必填节无生成器。** `cli/services/run_log.py:666-688` 的 `check_diagnostic(run)` 只会判定缺失并返回 `DiagnosticCheck(..., "incomplete")`；`templates/runtime/runtime-diagnostic-log.md` 有 §Field Template，但全仓没有「产出日志骨架」的生成器。`## 修改文件/新建文件` 的事实源是 git，而不是模型的工作记忆。
- **2.2 trailer 的打印与检查已有，缺自动注入。** `tools/run-log.py` 已有 `trailer` 子命令（`_trailer` 在 `:131`，子命令注册在 `:893`）打印当前/最近 run 的 `Aic-Run-Id: <run_id>`，`templates/runtime/runtime-develop.md:586` 已在用；`tools/git-hooks/commit-msg`（由 `tools/install-git-hooks.py` 安装，`.git/hooks/commit-msg` 已装，`managed-by` 标记）在提交缺 trailer 时 `exit 1`；`tools/checks/commit_trailer.py:14` 的 `_TRAILER_RE` 只做 report-only 统计。真正缺的是**自动注入**（把 trailer 写进提交消息，而不是手贴）与**回显被固定的 SHA**；`config/hooks.yaml` 是 agent 的 PreToolUse 规则（`tools/aic-hooks.py`），不是 git hook，覆盖不到提交动作。
- **2.3 证据固定停在「纪律」层。** `git show <sha>:path` 与 `git worktree add --detach` 的实现方式写在草稿/技能文本里，各 workflow 各自复述，没有共享命令；verification 报告与 review 报告没有机器可读的 SHA 约束。
- **2.4 草稿没有接收方。** `${repo}/governance/memory/drafts/` 是 git-ignored，triage 需要人工发起；下游车道（P95 / P107）还是 Proposed，于是草稿只进不出——本轮巡检是靠手工 `ls` 才看见的。

## 3. Options

### 3.1 外部成熟实践

> 调研日期 2026-12-22。出处均为官方文档 / 规范原文，逐条附链接与可核对引文。

**采纳**

| 外部做法 | 可查出处 | 为什么适合本系统 |
|---|---|---|
| 提交消息尾部以 `Key: Value` 形式写结构化 trailer；`git interpret-trailers` 可在不打开编辑器的情况下**追加/编辑** trailer（synopsis 含 `--trailer (<key>\|<key-alias>)[(=\|:)<value>]`、`--in-place`、`--trim-empty`） | git-scm: git-interpret-trailers — https://git-scm.com/docs/git-interpret-trailers | `Aic-Run-Id:` 就是这种 trailer；注入工具是 git 自带命令，不引入依赖 |
| `git worktree add <path> <commit-ish> --detach` 在指定路径检出指定 commit 并 detach HEAD；`git worktree remove` 只允许干净 worktree（无 untracked、无已跟踪改动） | git-scm: git-worktree — https://git-scm.com/docs/git-worktree （原文：`With add, detach HEAD in the new worktree.` / `Only clean worktrees (no untracked files and no modification in tracked files) can be removed.`） | 把「编译/测试的到底是哪棵树」固定到 commit；与本系统 `projects/` 多仓库 + 多 worktree 的现状一致 |
| 「产物绑定源修订」的 provenance 思想：把解析到的 git commit 记为依赖（`digest: {"gitCommit": <sha>}`） | SLSA v1.0 Provenance — https://slsa.dev/spec/v1.0/provenance （原文：`a build that takes a git repository URI as a parameter might record the specific git commit that the URI resolved to as a dependency`） | 支撑「证据自带 SHA」的设计取向：报告结论带 `<sha>`，不依赖读者的现场工作树 |

**不采纳**

| 不采纳 | 理由 |
|---|---|
| 引入完整 SLSA 证明链 / 独立 attestation 服务 | 前提不成立：本系统无 CI runner、无签名密钥、无 attestation 存储；我们只需要「结论带 SHA」这一个最小事实，做成一条命令即可 |
| 引入第三方 Git hooks 管理器（如 lefthook，https://lefthook.dev/） | 新依赖 + 新配置面，收益仅为「装一次 hook」；本系统已有 `config/hooks.yaml` → `tools/aic-hooks.py` 的规则读取机制，`commit-msg` 直接指向仓库脚本更小 |
| 把 `commit_trailer` / `run_logs` 从 report-only 升为 ERROR 阻断 | 历史提交与历史日志不可回改（`tools/checks/commit_trailer.py` 头部即写明故意 report-only）；先给工具，累积后再评估升门（见 §7 R1） |
| 回填 103/276 份历史日志 | 缺失是事实；回填等于改写证据。只修工具不追历史 |
| 强制给验证报告加 schema 校验 SHA 字段 | 需要改 runtime/模板与多个 check，超出本次「最小工具」范围；先把命令摆好，纪律靠技能文本引用 |

**映射**

- **CLI 层**：`cli/main.py:883-885` 的 `card` 分派（`sys.argv[1] == "card"` → `cli/services/card_cli.py`）是可直接照抄的模式；新子命令落 `cli/services/`（`cli/services/run_log_cli.py`、`cli/services/evidence_pin_cli.py`），不新增入口机制。
- **工具层**：扩展既有 `tools/run-log.py`（`trailer` 加 `--in-place`），新增 `tools/evidence-pin.py`；与 `tools/maintain-report.py` 同级，不接入 runtime。**不**新建 `tools/evidence.py`（该名已被证据 schema v1 占用）。
- **规则层**：取证纪律写进既有 `skills/review`（`skills/review/SKILL.md:97`「Review conclusions are bound to a commit」与 `:110-135` 检查单/SHA 记录）与 `templates/runtime/runtime-verify.md:97-115`（Input Whitelist）/`workflows/verify.md`（skills 只有 `review`，**没有** `skills/verify`）；不新建第二份规则文档（`governance/SOURCE_OF_TRUTH.md`）。
- **受约束**：`reports/`、`config/`、`tools/` 属受保护路径（`ai-system/config/protected-paths.yaml`）；本提案新增的是新文件 + 索引行，不删除、不替换。

### 3.2 方案对比

| 方案 | 内容 | 成本 | 风险 | 判定 |
|---|---|---|---|---|
| **O1** 只写规则 | 在技能/模板文本里再强调「必须填必填节 / 必须固定 SHA」 | 最低（纯文本） | 已被证伪：本轮 `103/276`、`10/10`、共享 worktree 事故都是「规则已有、仍然没做到」 | 否 |
| **O2** 工具化（推荐） | ① `aic run-log draft` 自动生成骨架 + 从 git 派生 `## 修改文件`/`## 新建文件` ② 扩展既有 `tools/run-log.py trailer`（`--in-place`，用 `git interpret-trailers` 注入 `Aic-Run-Id:`）③ `aic evidence-pin show\|checkout\|cleanup` 封装 `git show <sha>:path` / `git worktree add --detach` ④ Inbox 3 篇草稿 triage | 中：1 个 CLI 服务 + 扩展 1 个既有脚本 + 新增 1 个工具脚本 + 4~6 条测试 | 新命令可能再次「没人用」（→ §7 R1 缓解） | **推荐** |
| **O3** 工具 + 门禁升级 | O2 再把 `run_logs` / `commit_trailer` 升 ERROR，缺节即红 | 高：历史存量会让门禁常红，还要写豁免名单 | 阻断主链、噪声大 | 否（后置，见 §7） |

## 4. Recommendation

**O2**。三条命令各自对准一个已存在的 WARN（`run_logs 103/276`、`commit_trailer 10/10`、review 共享 worktree 已两次踩坑），改动面限于「新增 CLI 子命令 + 工具脚本 + 技能文本里一句『先跑』」，不触碰 runtime/workflow/check 判定，符合最小改动与分层（工具能力属于 Skill/Tools 层，不下沉进 Runtime）。

## 5. Proposed Changes

### 5.1 W1｜日志草稿生成（`aic run-log draft`）

- 新增 `cli/services/run_log_cli.py`（下划线对齐 `cli/services/run_log.py`；入口照抄 `cli/services/card_cli.py`），在 `cli/main.py` 以 `card` 同款分派接入 `run-log`。
- 产出内容：`REQUIRED_SECTIONS` 九节骨架（`## 运行对象` / `## 结果` / `## 验证 (gate)` / `## 修改文件` / `## 新建文件` / `## 偏差 (L1/L2)` / `## 风险` / `## 下一步建议` / `## Reflection (五问)`；直接 import `cli/services/run_log.py:56-66` 的常量，不另立清单）+ `- Run ID: \`<run_id>\`` 行（`_RUN_ID_LINE_RE` 要求反引号，见 `cli/services/run_log.py:68`；`check_diagnostic` 按整行精确匹配，见 `cli/services/run_log.py:682`）。
- 自动派生（口径统一为 `--base`，默认取与 upstream 的 merge-base，取不到用 `HEAD`）：
  - `## 修改文件` ← `git diff --name-status <base>`（相对 `<base>` 的工作树差异，**含未提交改动**；不用 `..HEAD`，避免写日志时尚未提交的改动被漏掉）
  - `## 新建文件` ← `git diff --name-status --diff-filter=A <base>` ∪ `git status --porcelain` 的 `??` 项（工作树相对 `<base>` 的新增，含已提交新增 + 已 `git add` 未提交新增 + 未跟踪新增；与 `## 修改文件` 同源，不用 `..HEAD`）
  - `## 偏差 (L1/L2)` 不自动派生：属 Change Control 变更分类（`governance/AI_OPERATING_RULES.md:243`），由运行/评审时人工判断填写；工具只留占位
  - 其余节（`## 运行对象` / `## 结果` / `## 验证 (gate)` / `## 风险` / `## 下一步建议` / `## Reflection (五问)`）留占位，交给人填
- 落盘路径：默认 `<workspace>/logs/<workflow>-<YYYYMMDD-HHMMSS>.md`（对齐 `templates/runtime/runtime-diagnostic-log.md` §Where Writes Land 与 `tools/checks/run_logs.py:32` 的 `MAIN_CHAIN_PREFIXES`；否则 `run_logs` 不会扫描到该文件）；`--write <path>` 可指定路径。
- 安全：默认只 `--dry-run` 打印；`--write <path>` 才落盘，且拒绝覆盖已存在文件。

### 5.2 W2｜trailer 自动注入（扩展既有 `tools/run-log.py trailer`）

- **复用**既有 `python3 ai-system/tools/run-log.py trailer`（`tools/run-log.py:131` `_trailer`、`:893` 子命令）；不新造 `aic run-log trailer`。它已通过 `cli/services/run_log.py:471` 的 `latest_run_file` 取最新 run（同时扫 `<workspace>/runs/*.jsonl` 与 `workspaces/*/runs/*.jsonl`），`run_id` 取**首条**事件（`events[0].get("run_id")`，即 `run_started`；不是最后一条事件，`tools/run-log.py:159`）。
- 给 `trailer` 增加：`--in-place [<msgfile>]`（把 `Aic-Run-Id: <run_id>` 写进提交消息）与 `--repo <path>`（多仓库/多 worktree 时指定仓库）；`--print` 保留 stdout 输出。
- `<msgfile>` 默认用 `git -C <repo> rev-parse --git-path COMMIT_EDITMSG`（worktree 下 `.git` 是**文件**不是目录，直接拼 `.git/COMMIT_EDITMSG` 会失败）；该命令返回的是**相对 cwd 的路径**（仓库根 `.git/COMMIT_EDITMSG`、子目录 `../.git/COMMIT_EDITMSG`，已实测），实现须把它拼回 `<repo>` 或按 cwd 解析后再传给 `git interpret-trailers`，不要直接用 `--path-format=absolute`（需 git ≥2.31，与 R3 冲突）；hook 场景由 `$1` 传入。
- 注入命令：`git interpret-trailers --in-place --trailer "Aic-Run-Id: <run_id>" <msgfile>`；旧 git（< 2.2）退化为打印建议行（见 §7 R3）。
- **不**新增 `--install-hook`：commit-msg hook 已存在（`tools/git-hooks/commit-msg`，由 `tools/install-git-hooks.py` 安装，`managed-by` 标记，本仓 `.git/hooks/commit-msg` 已安装），且本提案不引入 hook 管理器；若需增强 hook 文案/行为，改这份源文件并经安装器重装（worktree 需注意 common dir，`git rev-parse --git-common-dir`）。
- `tools/checks/commit_trailer.py` **不动**（保持 report-only；`[skip-trailer]` 语义沿用）。

### 5.3 W3｜证据固定（`aic evidence-pin`）

- 命名避开既有 `tools/evidence.py`（证据 schema v1，被 `cli/tests/test_evidence.py` 测试）：命令名 `aic evidence-pin`，脚本 `tools/evidence-pin.py`，测试 `cli/tests/test_evidence_pin.py`；涉及仓库的命令都要 `--repo <path>`（默认 cwd 所属仓库；本工作区 `projects/` 多仓库，`git show` / `git worktree add` 必须落在正确仓库）。
- `aic evidence-pin show <sha> <path> --repo <repo>`：执行 `git show <sha>:<path>`，输出 sha256 + 前 N 行摘要（报告里直接引 `sha256` 可复核）。
- `aic evidence-pin checkout <sha> --repo <repo> [--dir /tmp/<dir>]`：`git worktree add <dir> --detach <sha>`，回显路径与 `git -C <dir> rev-parse HEAD`。
- `aic evidence-pin cleanup <dir> [--repo <repo>]`：`git worktree remove <dir>`（若脏，要求显式 `--force` 并回显将删内容）。
- 技能/模板侧（实施时改文本）：`skills/review/SKILL.md:97`「Review conclusions are bound to a commit」与 `:110-135` 检查单改为「先跑 `aic evidence-pin`」；`templates/runtime/runtime-verify.md:97-115`（Input Whitelist，`:103` 的 separate process 命令行）与 `workflows/verify.md` 的命令证据步骤同样改为「先跑 `aic evidence-pin`」（verify 的 phases 声明 `skills: [review]`）；检查侧本轮不强制（→ §7 R2）。

### 5.4 W4｜Inbox triage（不改内容归属，只登记去留）

| 草稿 | 拟议去向 | 说明 |
|---|---|---|
| `20261214-no-tests-to-run-not-unittest-pass.md` | verify 判定口径 | `mvn test` exit 0 + `No tests to run` 应记 `unittest = not-applicable` + 显式未验证项，不是 `pass` |
| `20261214-review-shared-worktree-evidence.md` | review 取证纪律 | 直接对应 W3 的 `aic evidence-pin` |
| `20261125-code-review-ut-coverage.md`（两条） | review 检查项 | ①覆盖率口径是否落地到 `pom.xml`；②`lenient(` / `MockitoJUnitRunner.Silent` 的 master→branch 增量 |

落点（standards / check / 技能）由 triage 时决定；本提案只把它列为待执行项，不在此处写规则正文。

### 5.5 测试

- `cli/tests/test_run_log_cli.py`：骨架含 9 节 + Run ID 行（整行匹配 `_RUN_ID_LINE_RE`）；`--dry-run` 不写文件；`--write` 不覆盖已有文件；git 派生名单在临时仓库可复现（含未提交改动与已提交新增）；默认落盘命名可被 `run_logs` 扫描到。
- `cli/tests/test_evidence_pin.py`：`git worktree add --detach <sha>` 在临时仓库上能检出指定 commit 且 `git status` 为空；`git show <sha>:<path>` 拒绝不存在路径；`--repo` 指向非当前仓库可用；cleanup 对脏 worktree 拒绝不带 `--force`。
- `cli/tests/test_run_log.py`（既有，扩展）：`trailer --in-place` 在 worktree 场景（`.git` 为文件）经 `--git-path COMMIT_EDITMSG` 正确定位并写入；`run_id` 取首条事件。

## 6. Validation Plan

| 项 | 判定标准 |
|---|---|
| `python3 tools/check.py --profile=change --scope=repo` | `run_logs` WARN 比例在下一轮试用后下降（基线 103/276）；`commit_trailer` 缺 trailer 比例下降（基线 10/10） |
| 单测 | 新增测试全绿；既有 `cli/tests` 不退化（"2,484 tests / 592s" 为 2026-12-22 巡检引用，实施前实跑一次取基线） |
| `tools/check.py --stats` | 新命令若不进事件记录，`never_fired` 不会变化——因此本提案**不**把「已使用」写进验收，改用「下一轮巡检报告的人工/日志证据」 |
| 回归 | `path-audit` 0 BROKEN；`proposal-audit` 通过（本提案的 §3.1 有外引、索引已登记） |

## 7. Risks

- **R1 新命令没人用**（最可能）：把入口写进 `skills/review` 与 `templates/runtime/runtime-verify.md` / `workflows/verify.md` 的必经步骤（「取证前先跑」），并在下一轮巡检用诊断日志与 `commit_trailer` 的 WARN 比例（`git log` 的 trailer 覆盖率）对照（`check.py --stats` 只聚合 `check_run` 事件，不能反映新命令是否被使用，见 §6）；若一轮后仍无使用痕迹，再考虑 O3（把 `run_logs` 升 ERROR）。
- **R2 自动派生的文件名单不准**：跨仓库 / 多 worktree 场景下 `git diff` 的区间可能选错 → 默认 `--dry-run`，且工具只产骨架不做结论（错漏由人复核）。
- **R3 `git interpret-trailers` 在旧 git 上不可用**：脚本先探 `git --version`（需要 ≥ 2.2），不可用则退化为「打印建议的 trailer 行」而不是失败。
- **R4 受保护路径**：`config/protected-paths.yaml` 的 `ai-system-body` 含 `tools/`、`skills/`、`templates/`、`reports/`；实施将新增 `reports/proposals/P119-*.md`（已存在）、`tools/evidence-pin.py`、`cli/services/run_log_cli.py`、`cli/tests/test_run_log_cli.py`、`cli/tests/test_evidence_pin.py`，并编辑 `tools/run-log.py`、`skills/review/SKILL.md`、`templates/runtime/runtime-verify.md`、`reports/PROPOSALS.md`（追加索引行）；全部为新增/编辑，**不删除、不替换、不重命名**任何受保护文件。
- **R5 与既有提案的关系**：P107（retro 吸收）、P95（Triage 车道）、P113（技能内容质量）与本案无文件冲突（本条仅即读对照提案清单）；W4 的 triage 由 P95 车道落地时接续。

---

## Review Log

| Reviewer | Decision | Date |
|---|---|---|
| lead（按 `aic` → `skills/review/SKILL.md` 流程；报告 `workspaces/_artifacts/review/261224-P119-proposal-review/review.md`） | **Approved** | 2026-12-24 |

---

## Implementation Record (2026-12-24)

**状态：Implemented（2026-12-24）** — 实施授权：用户 2026-12-24「按这个优先级执行」（本会话，按 Approved 提案 §5 的 W1–W5 全量实施）。

### 交付证据

| 项 | 交付 | 证据 |
|---|---|---|
| W1 `aic run-log draft` | 新增 `cli/services/run_log_cli.py`（`repo_root_of` / `resolve_base` / `derive_file_lists` / `default_output_path` / `build_skeleton`）；`cli/main.py` 在 `card` 后分派 `run-log` | `cli/tests/test_run_log_cli.py` 13 用例 OK（九节 + Run ID 行、dry-run 不写盘、`--write` 默认 `<workspace>/logs/<workflow>-<ts>.md` 且被 `run_logs.main_chain_logs` 扫到、拒绝覆盖、git 派生含未提交/未跟踪、`--base` 默认 HEAD 无 upstream、非仓库报错、latest run 选择、`cli/main.py` 端到端） |
| W2 `trailer --in-place/--repo/--print` | 扩展 `tools/run-log.py`：`_git_version_tuple` / `_resolve_msgfile`（`git rev-parse --git-path COMMIT_EDITMSG`，相对路径拼回 repo，兼容 worktree）/ `_inject_trailer`（`git interpret-trailers --in-place --trailer "Aic-Run-Id: <run_id>"`；git<2.2 退化打印建议行） | `cli/tests/test_run_log.py` 新增 6 用例（显式 msgfile、worktree 默认 msgfile、`--print`、缺 msgfile 报错、首条事件 run_id、`_git`/`_init_git_repo` 辅助）；`trailer` 原 stdout 行为保留（无 `--in-place` 时仍打印 `Aic-Run-Id:`） |
| W3 `aic evidence-pin` | 新增 `tools/evidence-pin.py`（`show` / `checkout` / `cleanup`，`--repo` 默认 cwd 仓库；`cleanup` 缺省由 worktree 反推仓库）；`cli/main.py` 用 importlib 加载 `tools/evidence-pin.py` 分派 `evidence-pin` | `cli/tests/test_evidence_pin.py` 13 用例 OK（show sha256 + 前 N 行、任意 commit、缺路径报错、他 cwd 经 `--repo`、非仓库拒绝；checkout 干净 detached、拒绝已存在目录、缺省临时目录；cleanup 脏树无 `--force` 拒绝并回显、`--force` 清理并回显将删内容、干净清理、缺 `--repo` 反推、缺目录报错） |
| W3 技能/模板文本 | `skills/review/SKILL.md:97`（commit 绑定段）、检查单（Adversarial Verification）与 Independence Gate whitelist 增「先跑 `aic evidence-pin`」；`templates/runtime/runtime-verify.md` Input Whitelist 增 `show/checkout/cleanup` 三条用法 + 共享 worktree 证据不可采；`workflows/verify.md` Context 增「先跑 `aic evidence-pin`」 | 文本随本实现提交；英文纪律区（`templates/runtime/*.md`、`workflows/*.md`）保持英文 |
| W4 Inbox triage | 3 篇草稿登记去留（下表） | 本记录 |
| W5 测试 | — | `python3 -m unittest cli.tests.test_run_log cli.tests.test_run_log_cli cli.tests.test_evidence_pin -q` → **68 OK** |
| 工具索引 | `tools/README.md` 新增 `evidence-pin.py` 行并更新 `run-log.py` 行 | `check.py` 的 `tools/README.md` 注册校验通过 |

### W4 Inbox triage 登记（不改内容归属，只登记去留）

| 草稿 | 去留 | 去向 / 说明 |
|---|---|---|
| `governance/memory/drafts/20261214-no-tests-to-run-not-unittest-pass.md` | 保留（待后续维护周期 promote） | verify 判定口径：`mvn test` exit 0 + `No tests to run` 应记 `unittest = not-applicable` + 显式未验证项，不是 `pass` |
| `governance/memory/drafts/20261214-review-shared-worktree-evidence.md` | 保留（待后续维护周期 promote） | review 取证纪律：已由本次 W3 文本（`aic evidence-pin`）承接；草稿仍保留其源证据 |
| `governance/memory/drafts/20261125-code-review-ut-coverage.md` | 保留（待后续维护周期 promote） | review 检查项两条：①覆盖率口径是否落地到 `pom.xml`（jacoco excludes）；②`lenient(` / `MockitoJUnitRunner.Silent` 的 master→branch 增量 |

计数：`triaged=3`，`promoted=0`，`redirected=0`，`discarded=0` —— 本轮只登记去留，不改草稿归属、不删除（后续维护周期按 `governance/memory/MEMORY_GUIDELINES.md` Triage 流程 promote）。

### 验证

- `python3 -m unittest cli.tests.test_run_log cli.tests.test_run_log_cli cli.tests.test_evidence_pin -q` → 68 OK
- `python3 tools/check.py --profile=change --scope=repo` → **PASS: 0 error(s), 39 warning(s), 17 skipped**
- `python3 tools/proposal-audit.py` → GATE ERRORS (0)，GATE WARNINGS (0)（`Status` 改为 `Implemented` 后，Approved-but-Review-Log 告警消失；Review Log 历史行未改）
- `git diff --check` → 干净

### 偏离

- **无功能偏离**。实现细节两处补充：`tools/evidence-pin.py` 的 `cleanup --repo` 默认 `None`（由 worktree 反推仓库；提案只写「`--repo` 默认 cwd 所属仓库」，而 cleanup 按 worktree 反推更稳，且显式 `--repo` 仍可用）；`aic evidence-pin` 经 `cli/main.py` importlib 加载 `tools/evidence-pin.py`（带连字符的工具名不能直接 `import`，与直接运行脚本等价）。
