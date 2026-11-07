# 三方 Skill 来源评估报告 — alchaincyf/darwin-skill（达尔文.skill）

- 日期 / Date: 2026-11-04
- 来源 / Source: https://github.com/alchaincyf/darwin-skill
- 快照 / Snapshot: `git clone --depth 1` → HEAD `8a8b66258e3c45d6ae4aea39719468c6428fcb0a`（最后提交 2026-09-18 21:16 +0800，"Merge pull request #26 from jupiterx0910/fix/runtime-scan-self-reference-false-positive"），LICENSE MIT
- 命令 / Command: `skill-source`
- 原则 / Principle: Evolution Principle（只基于真实缺口吸收，不预先引入）
- 守护栏 / Guardrail: 本报告**只评估与分类，不实施吸收**。吸收决策走 skill-policy，以原生资产重写，不复制三方文件。

---

## 一、结论速览

| 项 | 结果 |
|---|---|
| Skill 总数 | **1**（单 skill 仓库：根目录 `SKILL.md`，519 行 / 31,456 字节；无 skills/ 目录树） |
| 附属资产 | 2 个 references（`runtime-neutrality.md` 79 行、`skilllens-evidence.md` 142 行）、1 个 scripts（`screenshot.mjs` 101 行）、3 个结果卡片 HTML 模板、`test-prompts.json`（20 行）、13 PNG + 2 SVG + 1 个 2.8MB hero.gif 等品牌物料 |
| 维护状态 | **活跃且高热度**：6.7k stars / ~700 forks（第三方统计 2026-10~11）；持续 PR 合并（#26 于 2026-09-18）；微软 SkillOpt 官方集成名单（2026-06-03）；第三方评测文章多篇（2026-05~08） |
| 安全审查 | 扫描 19 类敏感模式（curl/wget/npm install/npx/pip install/base64/rm -rf/reset --hard/push --force/eval/API_KEY/SECRET/TOKEN/.env/chmod 777/sudo/ls-remote/git pull/execSync），命中约 30 处**逐条核对全部良性**：全部为「禁止 `reset --hard` 应用 `git revert`」纪律文本、安装/引用命令、或 `screenshot.mjs` 的 `execSync('npm root -g')` + `xdg-open/open/start` 打开本地图片。**无凭据处理、无数据外传、无包自动安装、无混淆、无破坏性命令** |
| 关键前置发现 | 步骤 0 去重检索命中**本地近亲**：`archived/skills/skill-optimizer`（2026-08-17 因 Value-Burden 零使用证据归档）+ `archived/skills/iterative-optimizer`（2026-09-23 归档）。本来源的「优化 harness」部分与我们**主动退役**的能力同构 |
| 本次决策建议 | 高价值 **2** 项、中价值 **3** 项、低/无价值 **4** 项（均仅建议，不实施）。**不建议整套吸收**——尤其不建议复活 harness |

---

## 二、步骤 0：去重检索结果（决定性前置）

| 检索方向 | 结果 |
|---|---|
| 本地 skills 树 | `find skills -maxdepth 2 -name "SKILL.md"` → 33 个顶层 skill（含 `architecture/` 容器）；`find skills -name "SKILL.md"` → 40 个 leaf skill。**无同名近亲**（无 darwin / skill-optimizer 活性资产） |
| 本地归档树 | **命中**：`archived/skills/skill-optimizer`（SKILL.md + workflow.md + 8 references + 17 scripts，含 `scoring.py` 的 5 维 Fitness Score 0–5.0、`actions.py` 的 held-out candidate-vs-baseline accept/reject 闸门），`archived/skills/iterative-optimizer`（1392 行外层循环壳） |
| 归档决策依据 | `reports/decisions/VALUE-BURDEN-DECISION-skill-optimizer-2026-08-17.md`：~10k 行（约全仓 skill 代码 25–27%）服务于**零使用痕迹**的功能；快照历史/benchmark.json/OPTIMIZATION_LOG.md 全部不存在；判为 `c) overbuilt relative to actual need`，按 Value-Burden Check 归档 |
| 相邻本地资产 | `skills/skill-author/`（862 行：设计/工作流/清单/反模式/TDD 驱动）、`skills/skill-benchmark-generator/`（routing + outcome 双测试集，**消费者 `skill-optimizer` 已归档 → 现为悬空引用**）、`tools/repo-lint.py`（frontmatter/size/language 检查）、`tools/prompt-golden.py`（确定性回归，**非质量**）、`tools/prompt-metrics.py`（体积/缓存） |
| 远程检索 | GitHub/文章检索 3 次（配额内）：确认仓库存续、6.7k stars、第三方评测（2026-05 Toolin、2026-07 王若风博客、2026-08 ChooseAI、codelove.tw 三工具横评）、以及学术底座真实存在（微软 SkillLens arXiv 2605.23899 + microsoft/SkillLens 仓库；SkillOpt arXiv 2605.23904） |

**判定**：本地不存在**活性**近亲，因此允许继续评估；但存在**已退役近亲**，这直接决定本报告对「整套优化循环」的定级（见 §五 L4）。这也是本报告与原命令默认假设（「无近亲 → 考虑吸收」）的差异点：**同构能力我们试过并因缺价值证据退役**。

---

## 三、评估框架（沿用先例）

1. **高价值** — 填补真实缺口，方法论可直接吸收
2. **中价值** — 方法论可借鉴，非直接复制
3. **低/无价值** — 平台特定 / 个人写作 / 已内化 / 依赖外部工具 / 已废弃

吸收方式：以原生资产重写（skill-policy），不复制三方文件。

对照基线：`skills/`（40 leaf skill）、`governance/policies/`（skill-policy / skill-lifecycle / quality-gates）、`rfc/RFC-0002`、`templates/runtime/`（18 项）、`tools/`（repo-lint / prompt-golden / prompt-metrics / skill_index）、`governance/REFLECTION_RULES.md`。

---

## 四、来源内部一致性核查（决定「能否直接抄」）

方法论成立，但**实现文本自身有明显矛盾与漂移**，这是「必须重写、不可复制」的直接证据：

| # | 矛盾 | 证据 |
|---|---|---|
| 1 | v2.1 已把 keep/revert 从「绝对分 delta」改为「paired 多数决」，但旧规则残留未清 | §Phase 2 Step 5 用 paired 投票；而 §异常与边界条件 末行仍写「改进需严格 > 旧分（不靠四舍五入）」；§优化策略库 HL-4 写「连续 2 轮多数判 margin=slight 或 tie → break」，§反例黑名单 #3 却写「连续 2 轮 Δ<2 分 → break」 |
| 2 | README 与 SKILL.md 评委数不一致 | README「每轮启动 **2** 个独立评委」；SKILL.md v2.1「N=3 奇数（close call 升 5）」 |
| 3 | 自指违反自己的 runtime 中立性 gate | SKILL.md 硬编码 `.claude/skills/darwin-skill/results.tsv` 与 `.claude/skills/darwin-skill/scripts/screenshot.mjs`；而同一文件的 gate grep 模式 `~/\.claude/skills/[a-z]` 恰好会命中这些行（PR #26 正是修这个误报） |
| 4 | 维度分组标注错误 | 「效果维度（35 分）— 需要实测」表中含 dim7「整体架构」12 分，属静态分析 | 
| 5 | 权重可验证性 | 结构 59（7+12+12+6+18+4）+ 效果 35（12+23）+ meta 6 = 100 ✓（算术自洽，仅分组标签错） |

**结论**：其「方法论层」（paired 比较、meta-skill 三维度、早期停手）来自可核验论文；其「文本层」是作者个人风格的营销+教学混合体（花叔生态、🔴/🛑 emoji、口语化反问），且存在 v2.1 改造未收口的残留。→ 只借方法论，必须以原生资产重写。

---

## 五、分类（按能力单元，共 9 项）

> 单位说明：本来源只有 1 个 skill，但内含 9 个可独立判定的能力单元；按单元分类比按「1 个 skill」分类更有决策价值。

### 高价值（2 项，吸收建议 = 决策选项，不实施）

| 单元 | 内容 | 真实缺口（对照 ai-system） | 建议落点（原生重写） | 负担 |
|---|---|---|---|---|
| **H1. meta-skill 三个内容维度** | ① **失败模式编码**：必须写出「如果 X 失败 → Y」明确分支，只写正向流程即扣分；② **可执行具体性**：禁止「建议 / 可以考虑 / 根据情况 / 灵活把握 / 视情况而定」软化措辞（≥3 处扣分）；③ **高风险行动黑名单**：必须有独立「绝对不要做什么」章节，列禁 `rm` / `git reset --hard` / `force push` | 实测 `governance/policies/quality-gates.md` Gate 2（内容质量：行长/`mvn`/绝对路径/description 长度/≥3 触发词）、`rfc/RFC-0002` §3/§6、`skills/skill-author/*.md` 全部 **0 命中**「软化措辞 / 黑名单 / 失败分支」三类检查。Gate 2 只查形式，不查「失败路径是否编码」与「禁止动作是否列禁」 | `governance/policies/quality-gates.md` Gate 2 增 3 行检查项；`rfc/RFC-0002` §3 补 requirement；`skills/skill-author/checklists.md` 增 3 条；可选 `tools/repo-lint.py` 增 `check_meta_skill_dims`（软化词正则 + `## 禁止`/`## 反例` 章节存在性） | 文档 ≤30 行；若接 lint，约 40 行 Python + 1 组负向 fixture（quality-gates 已要求「可证明会失败的 gate」） |
| **H2. Paired 同-judge 比较 + 奇数 N 多数决** | 绝对分跨 judge 有 ±8 噪音（同一份未改文本换 judge 可掉 8.5 分），绝对分只做 triage；keep/revert 必须在**同一次 call 内**让同一 judge 读改前/改后两版，回 `better/worse/tie` + `margin`，N 取奇数多数决（within-judge cancellation 消除换尺污染，与 RLHF 用 pairwise 不用绝对分同因） | ai-system **无任何**「LLM 评分可信度」纪律：`REFLECTION_RULES` 已于 2026-10-18 **刻意删除** 5 轴 1–5 分自评（190 次运行零使用 + 自我偏好偏差），但删除后的替代是纯 yes/no 五问，**没有任何「如果你要比较两版，请用同判官成对比较」的成文规则**。技能/模板/标准改版时的「新版更好吗」目前完全靠手感 | `governance/policies/skill-policy.md` review 环节 + `skills/skill-author/design.md`（修订既有 skill 时的判据）；泛化落点：`governance/standards/common/documentation.md` 或 review 标准中的「两版文档选优」纪律 | 散文 ≤15 行，零工具负担 |

### 中价值（3 项，方法论借鉴，非直接复制）

| 单元 | 借鉴点 | 建议落点 | 不直接复制的理由 |
|---|---|---|---|
| **M1. 加权短板诊断 + 相关簇 + 触顶早停** | 诊断按 `weighted_gap = weight × (10-score)/10` 而非原始最低分（否则低权重维度制造「进步幻觉」：dim9 权重 6 gap 5.3 被优先修，dim8 权重 23 gap 11.5 却 4 轮未动）；dim2/3/4 是相关簇，修一个另两个会跟涨；连续 2 轮无实质增益即 break，硬凑 MAX_ROUNDS 引入 over-engineering | `skills/repository-governor/` 或维护/评审类迭代纪律：多问题排序时按「加权影响」而非「表面严重度」；`governance/AI_OPERATING_RULES.md` 早停纪律（与 Small Changes、Minimal Change 同源） | ai-system 无「分数 × 权重」体系（唯一量化模型是 `repository-maintainer/health.md` 的 15 维 100 分，属仓库级健康度，非 skill 级）；借鉴的是**排序与停手原则**，不是那套权重数字 |
| **M2. `eval_mode` 诚实度标注（dry_run 比例上限）** | 每次评估必须标注 `paired` / `full_test` / `dry_run`；**dry_run > 30% → 评估失效警告**。理由：dim8 实测权重 23%，无 full_test 时分数虚高（早期 40 次记录 67% dry_run / 0 revert） | `templates/runtime/runtime-diagnostic-log.md` 「验证 (gate)」节 + `REFLECTION_RULES` 输出表：增加「本次验证中实际执行 vs 模拟推演的比例」一行 | 我方 Validation 已有「证据先行 gate function」，禁止 should/probably；缺的只是**把『模拟』显式计量并设阈值**。直接抄会导致每次运行多一列开销，需按 Evolution Principle 只在验证密集流程启用 |
| **M3. 视觉检查点强制标记** | `🔴 CHECKPOINT` / `🛑 STOP` 这类**视觉标记**是 dim4 的杠杆（4 行改动撬动 +3 分）；仅靠「如果……建议……」措辞不算检查点 | 已部分内化：`templates/runtime/*` 已有 Phase gate + Confirm 步骤；可在 spec/develop 的强制暂停点补统一标记约定 | ai-system 的检查点是**流程结构**（Phase gate / Exit Criteria），不是 LLM 解析层面的视觉锚点；标记法只在「模型容易跳步」的具体环节才有增益，全面添加属装饰 |

### 低/无价值（4 项，含原因）

| 单元 | 原因 |
|---|---|
| **L1. 结果卡片生成**（3 套 HTML 主题 + `screenshot.mjs` playwright 2x 截图 + 自动 `xdg-open`） | 纯展示/品牌层。需安装 playwright（`npm install -g playwright-core` + `npx playwright install chromium`），引入包安装与桌面自动打开副作用；与治理资产零关系。其 HTML 模板中嵌死 darwin 品牌与作者链接 |
| **L2. 版本自检**（`.last-update-check` 日期文件 + `git ls-remote origin HEAD`） | 分发/自更新关切（第三方 skill 通过 `npx skills add` 安装后的陈旧检测）。ai-system 是单仓受控资产，`check.py` / 手工维护已是单一事实源；且该机制会**往 skill 目录写文件**并联网，与 protected-paths 与「不预先引入」冲突 |
| **L3. Runtime 中立性 gate**（grep「在 Claude Code 里 / Claude Code skill / `~/.claude/skills/`」→ 强制 P0 修复） | 解决的是「第三方 skill 分发到 50+ runtime 被误判拒装」的问题。ai-system 语义相反：`AI_OPERATING_RULES` 明令「ai-system assets never reference platform plugin paths」「Platform skills are never copied into ai-system」——我们**不**做跨 runtime 分发，该 gate 无靶子 |
| **L4. 整套优化 harness**（Phase 0/0.5/1/2/2.5/3 + `results.tsv` 9 列 + git ratchet + hill climbing + 探索性重写） | **与我们 2026-08-17 主动归档的能力同构**。归档依据（Value-Burden：~10k 行服务于零使用痕迹；无 benchmark 产物、无 OPTIMIZATION_LOG）至今未被推翻。且我方仍缺该 harness 的**前提能力**：`prompt-golden.py` 是确定性回归而非质量评测，无「带 / 不带 skill 跑同一 prompt」的评测执行器；darwin 的 dim8（权重 23%）在无子 agent 评测环境下只能退化为 `dry_run`，而它自己承认 dry_run > 30% = 评估失效。**结论：条件不成立，不引入** |

### 补充：100 分绝对评分体系本身 = 低价值（重要区分）

来源自己在 v2.1 把绝对分降级为「仅 triage」，并用实测数据说明绝对分不可用于 keep/revert。因此：

- 「9 维 100 分 rubric」作为**评分仪器** → **低价值**（按其自述，fine-grained 差异不可信，每 4 次决策仍错 1 次）；
- 「9 维 rubric」作为**内容检查清单** → 其中 3 个 meta-skill 维度即 H1，**高价值**。

这一拆分是本报告与「照收 rubric」做法的核心分歧，也是避免把 100 分体系塞进 ai-system 的唯一理由。

---

## 六、高价值候选的安全与来源审查（步骤 4）

按 **精确名称匹配 > 描述匹配 > 维护来源 > 仅网页提及** 排序，上限 10（本来源候选 2 项）：

| 排名 | 候选 | 匹配依据 | 安全审查 | 维护度 | 结论 |
|---|---|---|---|---|---|
| 1 | H1 meta-skill 三维度 | **描述匹配**（与 `quality-gates.md` Gate 2「内容质量」职责直接重叠，且本地 0 命中） | 纯方法论，无载荷；其依据论文可核验（SkillLens arXiv 2605.23899，Microsoft Research + 复旦 + 上交，`microsoft/SkillLens` 仓库含 `data/meta_skills/quality_rubric_3dim.md`；46.4% → 73.8% pairwise-judge 准确率由项目页与论文 HTML 双向印证） | 来源活跃 + 上游论文有官方仓库 | **推荐吸收（重写为 Gate 2 / RFC-0002 / skill-author 清单条目）** |
| 2 | H2 paired 比较 + 奇数多数决 | **描述匹配**（本地无对应纪律，`REFLECTION_RULES` 刻意删除了数值自评） | 纯方法论，无载荷；机制解释（within-judge cancellation、pairwise >> absolute）与 RLHF 常识一致 | 来源活跃；该结论在 v2.1（2026-06-10）经自证推翻 v2.0 做法，属「自我修正」正面信号 | **推荐吸收（重写为改版评审纪律）** |

辅助判断（不构成推荐）：H1/H2 若以文字落地，风险接近零；任何**含 `results.tsv` / git 分支 / 子 agent 评测执行**的部分才带来真实运行风险 —— 那部分归 L4，不推荐。

---

## 七、不吸收项及原因（汇总）

| 类别 | 项 | 原因 |
|---|---|---|
| 展示/品牌层 | L1 结果卡片 | playwright 依赖 + 自动打开副作用 + 品牌内嵌，治理无关 |
| 分发运维 | L2 版本自检 | 单仓受控资产无此问题；写文件 + 联网，与不预先引入冲突 |
| 平台定位相反 | L3 runtime 中立性 gate | ai-system 明令不引用平台插件路径、不做跨 runtime 分发，gate 无靶子 |
| 已退役同构能力 | L4 优化 harness | Value-Burden 定论（2026-08-17）：零使用证据 + 显著负担；前提能力（质量评测执行器）至今缺失 |
| 评分仪器 | 9 维 100 分制 | 来源自述绝对分只可 triage；fine-grained 不可信；引入会与 `REFLECTION_RULES` 2026-10-18 删除数值自评的结论冲突 |
| 文本层 | SKILL.md / README 全文 | 花叔生态个人风格（emoji、口语、marketing hero.gif 2.8MB）+ 内部矛盾（见 §四），不可移植 |

---

## 八、后续触发条件（Evolution Principle：不预先引入）

| 项 | 触发条件 |
|---|---|
| **H1 落地** | 下一次 `repo-lint` / `quality-gates` 迭代窗口（成本极低，属「同类文档修订」），或出现「skill 只有正向流程、无失败分支」的真实事故 |
| **H2 落地** | 首次出现「skill / 模板改版后无法判断新版是否更好」的真实争议；或某次改版事后被回退 |
| **M1 借鉴** | 出现「多问题排序时按表面严重度而非加权影响，导致重要项被饿死」的真实案例 |
| **M2 借鉴** | 出现「验证靠模拟推演却按已执行上报」的记录（Diagnostic Log 的 gate 节出现空泛证据） |
| **M3 借鉴** | 出现「模型在强制暂停点仍跳步」的重复事故（≥2 次） |
| **H1 的 lint 部分** | 仅在 H1 文档层落地后仍被反复违反时，才值得加机器检查（先写负向 fixture 证明它会失败） |
| **L4 复活（含任何优化循环）** | 需同时满足：① 具备「带 / 不带 skill 跑同一 prompt」的评测执行器；② 有 ≥1 个真实 skill 存在可测的质量问题；③ 提出 Value-Burden 五字段观察契约。三者缺一不启动 |

---

## 九、吸收决策选项（供用户决定，本报告不实施）

| 选项 | 含义 | 本轮适用对象 |
|---|---|---|
| **直接吸收** | 以原生资产重写同名能力（skill-policy，不复制三方文件） | **H1**（3 个 meta-skill 内容维度 → `quality-gates.md` Gate 2 + `RFC-0002` §3 + `skill-author/checklists.md`）；**H2**（paired 比较 + 奇数多数决 → `skill-policy.md` review 环节 / `skill-author/design.md`） |
| **派生扩展** | 以最接近的现有资产为基座改造 | **M2**（以 Diagnostic Log 的「验证 (gate)」节为基座，加 `eval_mode` 实际/模拟比例行）；**M1**（以 `repository-maintainer/health.md` 的加权模型为基座，把「加权影响排序 + 触顶早停」借入维护迭代） |
| **新建** | 确认无近亲后新建原生资产 | **本轮无推荐项**。L4 若未来复活须新建（须先满足 §八 三条件），且必须重写而非复制 |

不作为选项：整套吸收 darwin-skill（含 harness / 卡片 / 版本自检）。理由见 §七。

**与未结提案的交集（避免落地冲突）**：`reports/proposals/P108-WRITING-LEVERS-ABSORPTION.md`（**Proposed**，2026-10-28，来自 mattpocock 10-27 评估的 writing-for-agents）同样拟增补 `skills/skill-author/design.md`，但内容是「面向 agent 文档的写作杠杆」，与本报告 H2（改版评审的两版选优协议）**不同主题**。若 H2 也选 design.md 落点，建议同上并入 P108 或另开小提案，避免两次改同一文件。

---

## 十、证据与校验

- **克隆**：`git clone --depth 1 https://github.com/alchaincyf/darwin-skill /tmp/darwin-skill-probe`，退出码 0；`git rev-parse HEAD` = `8a8b66258e3c45d6ae4aea39719468c6428fcb0a`；`git log -1` = 2026-09-18 21:16:41 +0800（PR #26 合并）。
- **盘点**：根 `SKILL.md` 519 行 / 31,456 字节；`README.md` 277 行 / 12,172 字节；`README_EN.md` 264 行；`references/` 2 文件（79 + 142 行）；`scripts/screenshot.mjs` 101 行；`templates/` 3 个 HTML（15.5K / 17.4K / 11.0K）+ 3 PNG；`assets/` 13 PNG + 2 SVG + 4 组 chart HTML + `hero.gif` 2.8MB；`docs/index.html` 与 `showcase.html` 各 31,461 字节（内容重复）。**无 skills/ 子目录树 → skill 计数 = 1**。
- **本地对照（实测非假设）**：`find skills -name SKILL.md` → 40 leaf skill（顶层 33）；`grep -rInE "建议|可以考虑|视情况|根据情况|灵活" governance/policies/quality-gates.md rfc/RFC-0002-skill-specification.md skills/skill-author/*.md` → **0 命中**（H1 缺口的直接证据）；`quality-gates.md` Gate 2 现有 6 项内容检查已逐条读取核对。
- **归档证据**：`reports/decisions/VALUE-BURDEN-DECISION-skill-optimizer-2026-08-17.md` 全文已读（影响面表 + 价值审计表 + 归档执行记录 + Value-Burden 规则落地）；`archived/skills/skill-optimizer/` 实存 17 个 script + 8 个 reference，含 `scoring.py` 5 维 Fitness（0.0–5.0）。
- **安全扫描**：对 `*.md` + `*.mjs` 执行 19 类模式 grep，命中约 30 处全部人工核对为良性（详见 §一）。判定：**无凭据处理、无外传、无自动装包、无混淆、无破坏性命令**。
- **维护度**：web 检索 3 次（配额内）——第三方统计 6.4k–6.7k stars / ~700 forks / 6 open issues / +390 stars per 30d；`created 2026-04-13`；PR #26 合并 2026-09-18；第三方评测 4 篇（2026-05-28 Toolin、2026-07-28 王若风博客、2026-08-31 ChooseAI、codelove.tw 三工具横评）。
- **依据真实性核验**：SkillLens = arXiv 2605.23899（Microsoft Research + 复旦 + 上交，2026-05-22），`microsoft/SkillLens` 仓库存在且含 `data/meta_skills/quality_rubric_3dim.md`；46.4% → 73.8% 由论文 HTML 与项目页双向印证。SkillOpt = arXiv 2605.23904 + `microsoft/SkillOpt`。**论文非虚构**。
- **临时目录清理**：`/tmp/darwin-skill-probe` 已删除（见诊断日志）。
