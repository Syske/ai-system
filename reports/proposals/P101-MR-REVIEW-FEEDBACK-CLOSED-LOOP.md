# Change Proposal: P101 — MR 评审评论驱动的修复闭环（Codeup · 两场景）

| Field | Value |
|---|---|
| Status | **Implemented** |
| Type | Structural（新增 1 个 skill + 扩展 1 处硬化 + 1 条链；**不改 tracked config、不改工作流/runtime 行为**） |
| Author | AI Maintainer |
| Created | 2026-10-19 |
| Reference | 用户 2026-10-19 需求「提供 MR 地址 → 根据 review 评论确认并修复 → 回复修复结果」+ 同日裁定「考虑在扩展模块引入」→「A（链路 MVP）」→「A2（一条链两场景）」；差额澄清：**两场景 —— 有 workspace（主链项目）与无 workspace（日常 bugfix）**；仓内依据 = `logs/maintain-20261019-111727.md`、`MAINTENANCE-2026-10-19.md` §四 |
| Process | OPERATIONS §12 Change Management |

---

## 3.1 外部成熟实践

### 采纳

| 外部做法 | 出处 | 为什么适合本系统 |
|---|---|---|
| **修复落到原 PR 分支，不新开分支**："When you address feedback, you can: apply a reviewer's suggested change directly, which **commits the suggestion to your branch**; make broader edits locally and **push new commits to the branch**" | GitHub 官方文档《Incorporating feedback in your pull request》<https://docs.github.com/en/pull-requests/how-tos/review-pull-requests/incorporating-feedback-in-your-pull-request> | 与本仓 `Workspace Discipline`（已确认分支不可变）方向一致：MR 的 `sourceBranch` 是既定事实，修复只能推回它 |
| **同一变更上的新 patch set，绝不新开变更**：Gerrit 用 Change-Id 把多次修订归到同一 change（"These iterations of a commit are referred to as patch sets"）；且**拒绝**同 Change-Id 出现在多个 change —— "it would introduce a dependency upon itself… Gerrit prevents such dependencies between patch sets within the same change **to keep the review process simple**" | Gerrit 官方文档《Patch Sets》<https://gerrit-review.googlesource.com/Documentation/concept-patch-sets.html>、《Changes》<https://gerrit-review.googlesource.com/Documentation/concept-changes.html>、《same Change-Id in multiple changes》<https://gerrit-review.googlesource.com/Documentation/error-same-change-id-in-multiple-changes.html> | 解释了「为何不能新开分支/MR」的**评审代价**：否则评审者得同时评多个 patch set。也决定了回复必须**绑定 patchset**（行号锚会漂） |
| **未解决 thread 作为驱动输入 + 回复后 resolve**：GitLab Discussions API 支持「只列未解决且可 resolve 的讨论」；"resolving threads is what clears a merge request's `blocking_discussions_resolved` flag **so it can merge**"；且"**plain comments on the merge request can't be resolved**"（只有 thread 可 resolve） | GitLab 官方文档《Discussions API》<https://docs.gitlab.com/api/discussions/>、《Comments and threads》<https://docs.gitlab.com/user/discussions/>；实践说明 <https://pipedream.com/apps/gitlab/actions/resolve-merge-request-thread> | ① 支持"以未解决评论为输入"；② 提醒 **resolve 会影响可合并性 ⇒ 不可自动 resolve**；③ 提醒**并非所有评论都可结案**（全局评论只能回复、不能 resolve）——本仓 `codeup-mr.py comments --resolved false` + `comment-update --resolved` 正是同一能力 |
| **超出范围的反馈 → 开 issue（而不是硬修）**：同 GitHub 文档，"…or **open an issue to track out-of-scope suggestions**" | 同上（GitHub《Incorporating feedback…》） | 给"逐条确认"里的 drop/redirect 一个正规去处，且与本仓 **Issue Capture**（`governance/policies/issue-policy.md`）天然吻合：评论指出但不在本次范围的缺陷 → 登记 issue，不扩大本次任务 |
| **评论状态操作是独立写操作**：GitHub 的 thread resolve 只在 GraphQL（`resolveReviewThread`）提供，REST 无对应端点；`minimizeComment` 只是折叠、**不是** resolve；gh CLI 至今需回落 `gh api graphql` | GitHub GraphQL 参考 <https://docs.github.com/en/graphql/reference/pulls>；<https://www.commontrace.org/trace/github-resolving-pr-review-threads-requires-graphql-resolvereviewthread-not-mini/>；cli/cli#12419 <https://github.com/cli/cli/issues/12419> | 印证"回复"与"结案"是两个独立动作，必须显式、可审计（本仓 `comment` 与 `comment-update --resolved` 分离即正确形态） |

### 不采纳（及理由）

| 不采纳 | 理由（具体） |
|---|---|
| **"一键 apply suggestion" 直接把建议作为补丁落库** | GitHub 支持把 reviewer 的建议块一键提交到分支。本仓**不采纳**：需求明确要求"**确认**并修复"，且仓内既有纪律（P97「一决一 turn」+ 扩展 SKILL.md 的 approval gate）要求逐条 keep/drop/rewrite。一键落库会跳过确认门，且对"评论本身是错的"零防御 |
| **自动 resolve** | GitLab 文档明确 resolve 会清 `blocking_discussions_resolved`（影响可合并）；本仓既有 Guardrail 是 "Never post review comments unattended"、"会改变 MR 状态的动作待确认"（前例：MR-18 的 `review` 结论至今未提交）。故 resolve 必须逐条确认 |
| **依赖平台专有协议（如 GraphQL 才能 resolve）** | 那是 GitHub 的能力空洞；本仓目标平台 Codeup 已有 REST 等价能力（`comment-update --resolved`）。为一个平台缺口引入新协议/新依赖 = 无消费者复杂度 |
| **引入"评论 → 自动修复"的 AI 直改（无人工裁决）** | 评论 ≠ 有效缺陷（可能是风格争议/误读）。外部产品（AI review 类工具）多要求人确认后应用；本仓体量小、评审成本低，直接保留人工裁决 |

### 映射

- **落层**：Skills 层（新 `mr-feedback` skill 承载编排/账本/确认纪律）+ Extensions 层（`codeup-submit-mr` 补"处理反馈"一节的可执行化）+ 链（`chain`，声明式入口）。**不动** workflow / runtime / 主链注册表。
- **复用**：`codeup-mr.py`（`comments --json --resolved` / `comment --parent-comment-biz-id` / `comment-update --resolved`）、扩展 SKILL.md 既有 `### From an MR URL` 与 `### B. Act on feedback on your own MR`、Approval gate 的"分组逐条、一次一组"纪律、P97「一决一 turn」、Issue Capture（drop → issue）、`chain-manifest` 交接、`skills/bugfix`（修复主体）。
- **既有约束**：`repo-lint` 对 SKILL.md >80 行且无 `workflow.md` 报 WARN —— 新 skill **必须 ≤80 行或自带 workflow.md**，否则触发 P100 基线的新增告警（`check.py` 对 `new > 0` 报 error）；扩展侧受 `extensions-lint` 与 `extension-rules.yaml`；凭据不得入仓（`forbidden_artifacts`）。

---

## 1. Problem

1. **能力已有约 80%，但没有入口**：`extensions/codeup-submit-mr/SKILL.md` 已有 §`From an MR URL`（地址→repoId/localId→本地 diff 取行号）与 §`B. Act on feedback on your own MR`（列未解决评论→修复→回复+resolve）。但它是**一个 skill 里的两节**，没有以「MR 地址」为输入的链/命令入口。
2. **「确认」门只约束"发"，不约束"改"**：Approval gate 要求发评论前分组逐条确认；而 §B 直接写 "Fix the code and push" —— **改代码前没有任何裁决门**。需求的核心恰是"确认并修复"。
3. **无账本**：§B 是线性 3 步，没有 `comment_bizId ↔ 处置 ↔ 改动位置 ↔ 回复文本 ↔ patchset` 的对应记录 ⇒ 无法幂等（重复执行会重复回复）、无法审计（无法回答"哪条评论改了哪里"）。
4. **两场景未被区分**（用户 2026-10-19 指出）：主链项目有 workspace/项目上下文；**日常 bugfix 没有 workspace**。链机制对此有硬约束（见 §2），当前无任何承载。
5. **回复内容无格式契约**：需求要"回复修复结果"，但只有 MR 描述模板（变更概述/验证情况/风险说明），没有回复模板。

## 2. Root-Cause

**需求不是"缺能力"，而是缺三层"外壳"，且被链机制的一个语义卡住。**

- 层一（入口）：能力藏在 SKILL.md 小节里，没有被"场景→块链"识别为可组合能力。
- 层二（纪律）：既有 approval gate 只覆盖写方向（发评论）；读方向（改代码）缺同构门。
- 层三（状态）：无账本 ⇒ 幂等与审计缺载体。

**链机制的卡点（实测 `cli/services/chain.py:84` / `chain_launcher.py:115-233`）**：

```python
def project_requirement(chain):
    explicit = chain.get("project")          # required|optional|none 优先
    # 否则推断：含 workflow 或 command 块 → required；仅 skill 块 → none
```

| 事实 | 后果 |
|---|---|
| 含 `workflow`/`command` 块的链被推断为 `required` | 无 workspace 时向导**强制索取项目**（空白=取消）→ 日常 bugfix 被卡 |
| 显式 `project: optional` 时的注入**只对 `workflow`/`command` 块生效** | **`skill` 块拿不到项目上下文**（只拿 `args.task`）→ 有 workspace 场景需 skill 自行读取 |
| MR 的 `sourceBranch` 是既定事实 | 修复不能新建分支；现有 bugfix 模式不合用（`standard` 无 commit/mr；`hotfix` **必起分支**） |

## 3. Options

| # | 形态 | 有/无 workspace | tracked config | 门禁 | 成本（估） |
|---|---|---|---|---|---|
| **A2（推荐，MVP）** | **一条链**：`project: optional` + 三个 **skill** 块（`mr-feedback` → `bugfix` → `codeup-submit-mr`），两场景在 skill 内分流 | 一条链通吃 | **0**（临时链写 `.aic-state.yaml`） | ⚠️ 无（skill 块不跑 runtime 门禁） | ~1.5–2 轮 |
| A1 | 两条链 + 新 bugfix mode：有项目用 `workflow: bugfix(mode=mr-feedback)` 拿注入与门禁；无项目用纯 skill 链 | 分开 | +1 mode（`bugfix-modes.yaml`，受 check.py item 15） | ✅ | ~2.5–3 轮 |
| A3 | 单条链 + 新 bugfix mode（`project: optional`，workflow 块） | 一条链，但无项目时 workflow 块缺必填 `Project ID` | +1 mode | ✅（仅限有项目时） | ~2.5–3 轮 |

## 4. Recommendation

**MVP 取 A2**：以最小改动验证「MR 评论驱动的修复闭环」是否真有价值；明确接受两项代价（项目上下文不进 skill 块 / 不跑 runtime 门禁），并把它写进 §7 而非假装没有。真机跑通后再按需升级 A1（那时才动 `bugfix-modes.yaml`）。

## 5. Proposed Changes

| # | 文件 / 资产 | 变更 |
|---|---|---|
| 1 | `skills/mr-feedback/SKILL.md`（**新增**） | 编排主体：① 解析 MR 地址 → 拉未解决评论；② **逐条确认门**（keep / drop / rewrite + 不修后果；一次一条或一组，STOP 等裁决）；③ **账本**（`comment_bizId ↔ 处置 ↔ 改动位置 ↔ 回复文本 ↔ patchset`）；④ 两场景分流（有 workspace 读项目上下文、无则用 MR 自带坐标）；⑤ **推回 MR 的 `sourceBranch`，绝不新建分支**；⑥ 回复模板 + resolve 条件（可结案的 thread 才 resolve）。**注意 ≤80 行或自带 `workflow.md`**（见 §3.1 映射的 repo-lint 约束） |
| 2 | `extensions/codeup-submit-mr/SKILL.md`（硬化 §B，**另仓提交**） | 把 §B 从 3 步扩为可执行流程：补「改前确认门」、账本要求、回复模板；显式写「不得新建分支」「resolve 需逐条确认」「全局评论只回复不 resolve」「超出范围 → 登记 issue（Issue Capture）」 |
| 3 | 链（1 条） | MVP 用**临时链**（`.aic-state.yaml → ai_chains`，运行时、不追踪）；`project: optional`；`blocks: [skill: mr-feedback, skill: bugfix, skill: codeup-submit-mr]`。跑通后再评估是否沉淀为 builtin（`config/chains.yaml`） |
| 4 | 账本产物 | `outputs/mr-feedback/{yyMMdd}-{desc}/feedback-ledger.md`（+ 若走链则登记入 `chain-manifest.yaml`） |

**明确不做**：不改 `workflows/bugfix.md` / `templates/runtime/runtime-bugfix.md` / `config/workflows/bugfix-modes.yaml` / `config/main-chain-capabilities.yaml`。

## 6. Validation Plan

| # | 验证 | 期望 |
|---|---|---|
| V1 | **真机单条评论端到端**（真实 MR）：读 → 确认 → 改 → 推 → 回复 → resolve | 账本 5 列齐全；MR 上出现回复且 thread 结案 |
| V2 | **两场景**：① 有 workspace 项目 ② 无 workspace 日常 bugfix | ① 能读项目上下文；② 不弹项目向导（`project: optional` 生效）、用 MR 自带坐标完成修复 |
| V3 | **不新建分支** | `git rev-parse --abbrev-ref HEAD` == MR `sourceBranch`；MR 上出现新 patchset，且**未**出现新 MR |
| V4 | **幂等** | 重复执行同一 MR → 不重复回复（账本 + `--parent-comment-biz-id` 去重） |
| V5 | **drop/redirect 路径** | 超出范围的评论 → 登记 issue（issue-policy）而非硬修；账本记录理由 |
| V6 | 门禁 | `check.py` PASS（新 skill **未**触发 `skill-no-workflow` 新增告警）· `extensions-lint` 0/0 · 全量单测 0 失败 |
| V7 | 变异（可失败性） | 人为把账本去掉 → 重复执行出现重复回复（证明确实依赖账本）；还原后一致 |

## 7. Risks

| 风险 | 说明 | 缓解 |
|---|---|---|
| **无 runtime 门禁**（A2 代价） | skill 块不经过 `runtime-develop` 的 gates（format-check/comment-lint/jdt） | MVP 阶段手工跑一次 `gate-runner`；或升级 A1 拿回门禁 |
| **项目上下文不进 skill 块**（A2 代价） | 链注入只对 workflow/command 块 | `mr-feedback` 自读 `.aic-state.yaml → last_project` / `workspaces/<id>`；读不到则按无 workspace 分支 |
| **resolve 影响可合并性** | GitLab 文档：resolve 清 `blocking_discussions_resolved` | resolve 必须逐条确认；不可自动 |
| **并非所有评论可结案** | 全局评论不可 resolve（仅 thread 可） | 账本区分"回复即可"与"回复+结案" |
| **patchset 漂移** | 评论行号锚在旧 patchset | 回复引用**原文 + patchset**，回复正文不依赖行号 |
| **凭据泄露** | token 是写操作前提 | 沿用机器层凭据（`~/.codeup/credentials.json`）；`credentials.json` 属 `forbidden_artifacts` |
| **新增资产触发基线门禁** | 新 skill 若 >80 行且无 `workflow.md` → `skill-no-workflow` 新增告警 → P100 基线门禁报 error | build 时即控制在 ≤80 行或补 `workflow.md`（V6 验证） |

---

## Review Log

| 日期 | 结论 | 说明 |
|---|---|---|
| 2026-10-19 | **Approved** | 形态 A2 经用户确认（一条链两场景、扩展只做窄接口、修复编排落 skill）；实施与本提案同一 run 完成 |

---

## Implementation Record (2026-10-19)

Applied per approval (OPERATIONS §12 → Implement → Validate)。

### 落地

| # | 资产 | 实际变更 |
|---|---|---|
| 1 | `ai-system/skills/mr-feedback/SKILL.md`（新） | 编排主体（职责划分 / 守卫 / 输出）；**≈70 行**，≤80 行不得触发 `skill-no-workflow` |
| 2 | `ai-system/skills/mr-feedback/workflow.md`（新） | **5 个 Stage**（读 → 确认 → 修复 → 回复结案 → 账本/幂等），满足 ≥3 阶段门禁 |
| 3 | `ai-system/skills/README.md` | On-Demand 表 +1 行（22 → 23，含段落计数同步） |
| 4 | `ai-system/config/chains.yaml` | +1 条链 `mr-feedback-fix`（`project: optional` + 3 个 skill 块）—— 见下方偏离 |
| 5 | `extensions/codeup-submit-mr/SKILL.md`（另仓） | §B 硬化 5 点（`--json`/patches 锚、改码前确认门、推回 sourceBranch 不新建分支、resolve 规则含全局评论不可 resolve、账本幂等） |
| 6 | `extensions/codeup-submit-mr/OPTIMIZATION_LOG.md`（另仓） | 追加本次硬化记录 |

### 验证

| # | 验证 | 结果 |
|---|---|---|
| V6 门禁 | `check.py` / `repo-lint` / `extensions-lint` / `path-audit` | **PASS**（2 warning = 提案提示）· Skills **40** / WARNINGS **199 (baseline 199, new 0)** —— **新 skill 未产生新增告警**（≤80 行 + workflow.md 的设计生效）· extensions-lint 0/0 · path-audit 0 broken |
| — 链机制 | 链加载与项目语义 | `chain.load_chains` 找到 `mr-feedback-fix`；`project_requirement` = **optional**（显式覆盖「含 workflow/command → required」的推断，验证了无 workspace 不弹向导的前提）；块解析为 3 个 skill |
| **V1 前半**（读评论 → 确认 → 账本 → 回复草稿） | **已在真实 MR 上完成**（用户选定 A 模式 = 只读 + dry-run） | ✅ 见下「真机验证」 |
| V3 写路径 / 真实发布回复 / V2 链启动 | **A 模式固有不可验** | 见下「未验证项」 |

### 真机验证（2026-10-21，用户选定 **A 模式 = 只读 + dry-run**）

目标 MR：`qa_manage` **!41**（repoId `3954919` / localId `41`，评审 `TO_BE_MERGED`，
source `cc20260910_ipd_qa-housekeeping-optimization_qa-manage` → `master`；
**7 / 7 未解决评论**，均 INLINE，锚定 patchset `328aae9b`（版本3））。

| 阶段 | 结果 | 证据 |
|---|---|---|
| Stage 1 读 + 归一化 | ✅ | `search-repos -q qa_manage` → repoId **动态解析**（未采信凭据内的 repo_id）；`get` / `patches` / `comments --resolved false --json`；7 条评论归一化为账本行 |
| Stage 2 逐条确认门 | ✅ | 分 4 组（G1–G4）逐组呈现、逐组裁决；**一次一组**（不提前给下一组） |
| Stage 5 账本 | ✅ | 7 行均含 decision / reason / change / reply；分类 **5 rewrite + 2 keep**（无 drop） |
| Stage 4 回复草稿 + dry-run | ✅ | 7 条草稿全部预览成功；**回复自动继承父评论位置**（实测锚点分别落到 `common/adb.py:147`、`task/beisenMsgHandle.py:555`、`task/fileParseJobQuery.py:574`、`service/knowledgeChunkService.py:331`、`common/config.py:381` …） |
| **零写入实证** | ✅ | 全程 `totalCommentCount` / `unResolvedCommentCount` 恒为 **7 / 7**（每次 dry-run 前后各校一次） |
| 链腿（渲染级） | ✅ | 新增 2 例：每个块渲染出非空 prompt 且携带其 `task`；`create_chain_run` 落 `chain-manifest.yaml`（临时 outputs 根）—— 补上「链已实现但未驱 agent」的空缺 |

**「核实而不转述」带来的实质修正（5 处）**：

1. `common/adb.py:147`：Blocker → **降为加固**（`release()` 在 `finally` 置 `self.conn = None`（`:66-67`）→ 二次释放是幂等 no-op，不构成数据正确性问题；真缺口是重入判据）。
2. `task/beisenMsgHandle.py:555` / `task/fileParseJobQuery.py:574`：评审推荐的「改用 `kvs`」**不成立** —— `common/adb.py:923` 的 kvs 路径同样是 `.format` + `"','".join` 拼接，`:941` 仍是无参 `execute(sql)`；且评审引用的 `:868` 行号错误（那是 `query_by_vector` 的 SELECT 格式化）。
3. **新发现（评审未提）**：`kvs={}` → `common/adb.py:916` 的 None 守卫失效 → `:933` 回落 `' 1=1 '` → **整表删除**；`replace_enterprise_data` 的守卫（`:1086-1087`）同样只挡 `None`、挡不住 `{}`。
4. `service/knowledgeChunkService.py:331`：「释放重叠」**不成立**（跨实例，评审自认；`:567`/`:643` 释放的是 `enterprise_db`）；「丢原始堆栈」成立。
5. `common/config.py:381`：事实链**全数证实**（本 MR 真实 diff：`20/5 → 4/2`、`file_parse_job_lock_timeout 20 → 300`；`common/db_manager.py:18-58` 为进程级单例单池）；补充：均为 `os.getenv` 形式 → **可环境变量覆盖**。

**未验证项（A 模式固有，需写权限才能验）**：

- **V3**（修复 → 推送 → MR 新增 patchset 且**不新建分支**）：本模式未改任何代码，无法验。
- **真实发布回复 / resolve**：7 条均为 draft 且仅 `--dry-run` 预览；未执行 `comment-update --resolved`。
- **V2 的「无 workspace 经链启动」**：本轮由**手工按 skill 流程**执行，链未启动 agent（一旦启动即进入修复/写入）；链腿已用渲染级测试补验（见上）。
- **V4 / V5**（幂等 / drop→issue 路径）：幂等设计已入账本与 skill，但本 MR 无 drop 项、未重复执行，故无运行期实证。
| — 过程自证 | 本次实施中的自身缺陷 | issue Evidence 首次把路径写成 `ai-system cli/...`（空格，非可解析指针）→ issue-pointers `uncovered` 由 2 变 3 → **修正 locator 本身**（改为 `ai-system/cli/...`）而非放宽被钉住的 `uncovered=2` 断言；`covered=16 uncovered=2` 恢复 |

### 偏离

1. **L2 —— 「0 tracked config」不可达**：§5 第 3 项原写「临时链写 `.aic-state.yaml`，0 tracked config 改动」，但实测 `ai-system/cli/services/chain.py:21 load_chains()` **只读 `config/chains.yaml`**，全仓 `grep -rn "ai_chains" ai-system/cli --include=*.py` **零命中** —— 即 `aic-chain.md` 声称的「AI 维护链写 state」**有文档无实现**。为不阻断 MVP，链登记进 `config/chains.yaml`（+10 行，仍是单条链、非工作流/运行时改动），并**登记 `ISSUE-20261019-01`**（含 locator）。未扩大本轮任务范围。
2. **L1** —— 链块 args 的 `task` 文案承担上下文传递（因 `skill` 块拿不到自动注入的项目上下文）；已在链注释里写明该限制与原因。
3. **未纳入本轮**：`skills/mr-feedback/` 未加 `OPTIMIZATION_LOG.md`（仓库内 skill 无此约定；该约定属扩展域 `extension-rules.yaml`）。
