# 外部盲检报告 — 2026-11-13

> 本报告是本次运行的**唯一持久载体**。外部评委结论一律视为「未经核验的输入」：
> 只有逐条在仓库中重新定位/复现、并通过入站闸门（KEEP / REVISE / REJECT / UNVERIFIABLE）
> 裁定的条目才计入。运行期证据（投喂包、双评委原始产出、findings-index、运行日志）
> 不入库、不登记，本报告也不引用其路径。

## 一、结论（一页）

| 项 | 结果 |
|---|---|
| 制品 | `ai-system`，git-tracked 863 文件，范围 = 全部分层 |
| 投喂包 | 7 个，均 ≤ 200K tokens；卫生 `--check` PASS（0 身份泄漏 / 0 排除文件头 / 0 二进制） |
| 评委 | 主 `magpie/codex/gpt-6-luna`（OpenAI）；交叉 `magpie/workbuddy/kimi-k3-1`（Moonshot Kimi） |
| 执行 | **14/14 pass 可用**（7 包 × 2 评委），0 失败、0 重试；`pi` 1.5.0 |
| 原始发现 | **187 条**（0 BLOCKER / 33 ERROR / 91 WARN / 63 INFO）；GPT 36 条、Kimi 151 条 |
| 逐条核验 | 本报告 §四 对 **9 条**给出一手证据与裁定；其余按 §六 列为未逐条裁决 |
| 入站闸门 | KEEP 7 / REVISE 2 / REJECT 0 / UNVERIFIABLE 178（未逐条核验长尾，见 §六） |
| 成本与耗时 | 评委运行 11:33–12:23（约 50 分钟）；双评委输入约 2×1.16M tokens；未取得计费金额 |
| 修复 | **本轮零代码修改**。所有 KEEP 项转后续流程（小修需确认 / 结构项立案） |

**最重要的一句话**：两位互不知情的评委同时指出 `CONTEXT_LOADING.md` 内部
「Contract / Specification 顺序」自相矛盾；同时，评委对**门禁自身**的指控命中率最高 ——
`quick-check.py` 的子工具崩溃会被记为健康、`pre_commit_gate.py` 的契约校验可被绕过、
`phase_contract.py` 的 C8 只写在文档里、`blind-bundle.py` 的脱敏声明失实。
这类「门禁悄悄失效」正是内部自查的盲区，也是本工作流存在的理由。

## 二、方法与盲检纪律

| 项 | 本次执行 |
|---|---|
| 被评审制品 | `ai-system`，git-tracked 863 文件，分支 `main` |
| 范围 | 全部分层：doc + cli + tools-config + skills |
| 投喂包 | 7 个，均 ≤ 200K tokens；由 `tools/blind-bundle.py` 构建，超限包由运行期脚本按目录切分 |
| 卫生证明 | `--check` PASS：0 身份泄漏 / 0 排除文件头（`reports/` `logs/` `metrics/` `workspaces/` `archived/`）/ 0 二进制 |
| 双评委 | 主评委 `magpie/codex/gpt-6-luna`（OpenAI）；交叉评委 `magpie/workbuddy/kimi-k3-1`（Moonshot Kimi） |
| 独立性 | 两者来自不同厂商，且均不属于制品作者模型家族（DeepSeek / GLM / Claude）；未使用同族模型兜底 |
| 隔离 | 每次 pass 为全新会话；`-nt`（禁全部工具）`-nc`（禁上下文文件）`-ne`（禁扩展）`-ns`（禁技能）`-np`（禁提示模板）`--no-session`（不持久化）；工作目录为制品之外的空目录 |
| 投喂 | 每 pass 一条提示（doc 层用 Pass A，代码层用 Pass B），不追加任何额外提示或引导；提示文本按 `templates/prompts/external-blind-review.md` 原文逐字提取 |
| 确定性 | 客户端无法设置采样温度；未对同一包做同评委双跑，故**本轮无方差观测** |
| 形状检查 | rc=0、输出 >2000 字节、无 tool-call 标记、无 `NNN:` HTTP 错误行；失败单次重跑，仍失败即排除 |
| 核验 | 每条计入的发现均在仓库中重新定位（路径列仅作提示），可执行主张尽量复现；不能复现的一律标 UNVERIFIED |
| 只读性 | 全程未修改被评审制品的代码/配置；仅新增本报告与索引 1 行 |

### 快照口径（重要限制）

`tools/blind-bundle.py` 用 `git ls-files` 决定**文件清单**，但正文取自**工作区文件**，
因此本次被评审的快照**不是某个 commit**，而包含本轮开始前已存在的 10 个未提交修改
（属另一未提交任务）。交叉环境复现前须先固定快照。核验结论中凡依赖该差异的条目，
均标注 `snapshot=working-tree` 与 `snapshot=HEAD` 两种口径；该漂移本身**不作为
评委发现的缺陷计入**。

### 原定评委通道的处置（实测，非推断）

| 通道 | 实测结果 |
|---|---|
| `qwen-token-plan-cn`（原定 `qwen3.8-max` + `kimi-k2.7-code`） | `429 insufficient_quota: Your token-plan quota has been exhausted.` |
| magpie Qwen / Kimi-for-coding / GLM / MiniMax / Doubao | `403 AllocationQuota.FreeTierOnly` / `401 invalid_authentication_error` / `400 InvalidSubscription` / `402 insufficient_balance_error` / `404 UnsupportedModel` |
| `deepseek/deepseek-v4-pro` | 可用，但属制品作者模型家族 → **按纪律禁用为评委** |
| magpie GPT-6-luna / workbuddy Kimi-k3-1 / loomy Spark-x2.6 | 可用；选用前两者（跨厂商且上下文足以承载 200K 包） |

`pi auth check` 对失效通道仍返回 `ready`（只验凭据存在，不验额度），因此可用性以**真实推理调用**为准，不以模型目录或凭据检查为准。
`pi` 1.5.0 的 `@file` 投喂参数会挂起（实测 60s 超时、0 字节），本轮改用 stdin 拼接投喂；隔离标志与单提示纪律不变。

## 三、跨模型情报

- **双评委共识（高置信）**：文档层的「上下文加载顺序」冲突被两侧同时指出，且措辞不同、证据指向同一处
  （`governance/CONTEXT_LOADING.md` 的 `## Loading Order` 纵向优先级链 vs `## Per-Runtime Rules` 横向加载链）。
  经一手复核属实，见 §四 F1。
- **严重度标定不可跨评委合并**：GPT 在 7 个包共报 36 条（1 ERROR），Kimi 报 151 条（32 ERROR）。
  两者对 ERROR 的门槛明显不同；本报告不把两边的严重度直接相加当作「真实缺陷密度」，
  只把 187 当作**原始发现数**。
- **评委改写路径**：Kimi 多处引用的是脱敏后的包内相对路径与片段，需按片段重新在仓库中检索定位；
  §四 每条均以仓库内实际 `file:line` 复现，未直接采信评委给的行号。
- **误报与反向教训**：编排侧最初只检索到 `CONTEXT_LOADING.md` 的横向加载行，
  一度把 F1 判为「评委误读」；补读 `## Loading Order` 纵向链后改判为双评委共识。
  这恰好印证纪律第 6、7 条：**路径与片段只是提示，必须重新定位，且「看起来像误报」不等于误报**。
  本轮未发现可确证的评委误报，故 REJECT = 0；该结论仅覆盖已逐条核验的 9 条。
- **长尾共享误读**：WARN/INFO 长尾未逐条裁决，不能断言其中不存在成对的共同误读（见 §六）。

## 四、经一手核验并计入的发现

> 「证据」列均为本轮在仓库内**实际执行**的检索/读取结果，不是评委转述。

| # | 来源 | 严重度 | 事实与一手证据 | 裁定 |
|---|---|---|---|---|
| F1 | doc-gpt D-02 + doc-kimi D01（双评委） | ERROR | `governance/CONTEXT_LOADING.md:27-40` 的 `## Loading Order` 写「Task Card ↓ **Contract ↓ Specification**」，并声明「Context must be loaded in this priority order / Higher items are loaded first」；同文件 `:76`、`:88` 却写「Task Card → **Specification → Contracts**」；`OPERATIONS.md:312` 与 `workflows/README.md:141` 亦为后者。同一治理文件内部两种互斥顺序，且后两者自称引用该文件为权威。 | **KEEP** |
| F2 | doc-kimi D06 | ERROR→WARN | `templates/runtime/runtime-review.md:295` 开启围栏、`:340` 才闭合；`:306`「### Passed Checks」与 `:308`「## Experience Candidates」整段（含 `- General: {passed}/{total}` 等计数行）全部落在围栏内，被当作任务卡模板字面量。对照 `runtime-develop.md:426`、`runtime-bugfix.md:392`，同段均在围栏外为独立小节。属模板结构缺陷，非运行时代码缺陷，故降级。 | **KEEP（降级 WARN）** |
| F3 | tools-config2-kimi E3 | ERROR | `tools/blind-bundle.py:9` 承诺「远端地址 / commit sha / 仓库名 / 机器用户名 → 占位符」，`:185` 的包头亦声明「仓库名…已替换为占位符」；但 `git_identity()`（`:86-111`）只收集 remote / owner-repo / host / user / home，**无 commit sha**，`sanitize()`（`:114-117`）只替换这些串；仓库裸名仅在 `check()` 且带 `--strict-name` 时**计数**，从不脱敏。本轮 `--check` 实测输出 `[note] repo name 'ai-system' appears 135x / 148x / …` 直接证伪包头声明。tier-A 脱敏仍有效（0 泄漏），但包头声明与 runtime 卫生表「repo name」一项不符。 | **KEEP** |
| F4 | tools-config2-kimi E4 | ERROR | `tools/quick-check.py:41-46` 的 `_run()` 在子工具异常/超时（120s）时返回裸串 `ERROR: {exc}`；`:65` 的 `_sev_re = ^\[([A-Z]+)\s*\]` 只认带方括号的严重度标签，`:75-78` 据此收集 findings；`:108` 以 `findings` 空判定 `verdict=OK`、`:166` 返回 exit 0。**子工具崩溃会被记录为健康**（fail-open）。 | **KEEP** |
| F5 | tools-config2-kimi E2 | ERROR | `tools/pre_commit_gate.py:34` 定义 `ZONE_RE`（仅 `templates/runtime/` 与 `workflows/` 的 .md）；`:316` `files = staged_zone_files()`；`:242` `if files:` 内才执行 `:258-269` 的第 2 项「workflow ↔ runtime 契约一致性」。只改 `config/workflows/*.yaml` 的提交使 `files=[]`，契约校验被跳过，而 `check-contract.py` 的 `_affected` 明确支持该目录映射。 | **KEEP** |
| F6 | tools-config1-kimi 1 | ERROR | `tools/checks/phase_contract.py:19` 的 docstring 把「C8 缺少 `## Phases` 正文节」列为 ERROR；全文 `C8` 仅出现 2 次（`:19` 声明、`:222-223` 注释「checked separately below when present」），其后**无任何 C8 实现**。缺少该节的 workflow 静默通过，门禁「自校验」失效。 | **KEEP** |
| F7 | doc-gpt D-04 | WARN | `workflows/bootstrap.md` 的 Purpose 自述「It does not provision」，`:82-83` 的 Exit Criteria 却要求「Environment Context resolved and persisted」「Workspace directory initialized」，Outputs 亦列出「Workspace Metadata (initialized…)」；`templates/runtime/runtime-bootstrap.md:16` 明确「It does not produce or persist it」。同一工作流内部对「是否产出/初始化」自相矛盾。 | **KEEP** |
| F8 | doc-gpt D-03 | WARN | 同上：`bootstrap.md` 的 Exit Criteria 说环境上下文「persisted」，Runtime 说不产生也不持久化；而 `bootstrap.md` 正文把真正责任方指向 `cli/main.py` 与 `aic env-init`。方向属实，但「persisted」可能指别处已解析的状态，故不作强断言。 | **REVISE**：收窄为「Exit Criteria / Outputs 与 Purpose、Runtime 职责表述不一致；需写明责任方与可观察产物」，不作「必然错误实现」的结论 |
| F9 | doc-gpt D-01 | ERROR→INFO | `OPERATIONS.md:689`「Governance (highest priority)」位于 §13「Governance Priority Rule」，约束的是**文档类别冲突时的优先级**；`governance/SOURCE_OF_TRUTH.md:49`「Contract is Supreme」约束的是**实施信息源**（Contract > Specification > Task Card > repository evidence > external）。两者作用域不同，评委所称「会给出相反指令」未被证实。但二者确实缺少交叉引用说明，读者可能混淆。 | **REVISE**：降级 INFO，改为「补一处交叉引用，说明两套层级的作用域与相遇时的裁决顺序」；原 ERROR 结论不采纳 |

**REJECT：0**。本轮未发现可确证的全然误报；但这只覆盖上表 9 条，不能外推到长尾。
**已修复项：无**。按工作流纪律，盲检不改代码；KEEP 项全部转 §八 路由。

## 五、入站闸门裁定汇总

| 判定 | 数量 | 含义 |
|---|---|---|
| KEEP | 7 | F1、F2、F3、F4、F5、F6、F7 —— 证据见 §四，均已逐条复现 |
| REVISE | 2 | F8、F9（方向保留、结论收窄或降级，均已写明修正理由与反证） |
| REJECT | 0 | 无全然误报（仅限已核验范围） |
| UNVERIFIABLE | 178 | 187 − 9：未逐条在仓库中定位/复现，**不作为缺陷陈述** |

「178」不是「178 个缺陷」，而是「178 条尚未获得证据的外部意见」。

## 六、本报告不覆盖的内容（显式声明）

- **长尾未逐条裁决**：178 条 WARN/INFO 为主的外部意见未按 Phase 6 逐条复现，
  全部标 UNVERIFIABLE。上一轮（2026-10-25）278 条中同样只裁决 35 条，口径一致。
- **Pass C（模型交叉裁决）未运行**：冲突由编排侧以仓库证据直接裁决；
  未引入第三个模型做「两份结论互搏」，因此不存在独立裁决置信度。
- **确定性方差未观测**：未做同包同评委双跑，无法给出采样方差。
- **成本金额未取得**：provider 未暴露本轮 token 计费，只记录输入规模与耗时。
- **`rfc/` 层与 `archived/` 不在包内**：前者未被 `blind-bundle.py` 的分域覆盖，后者按纪律排除。
- **快照不是 commit**：见 §二「快照口径」；10 个既存未提交改动使跨环境复现受限。
- **未验证运行时行为**：本轮以静态检索/读取为主，除评委通道外未启动被评审系统的运行时；
  凡涉及「某门禁是否真的在特定条件下放行」的结论，均只到代码级证据，未做端到端复现。
- **本报告不自证**：它本身未经外部复核，也不替代内部门禁。

## 七、偏差与风险

### 偏差

- **L2（已获用户确认）**：原定跨厂商评委对额度耗尽，改用 GPT-6-luna（OpenAI）+ Kimi-k3-1（Moonshot）这一新的跨厂商对。仍满足「不同厂商 + 非作者模型家族」，但模型 id/版本与上一轮不可直接对齐。
- **L1（记录）**：`pi` 1.5.0 的 `@file` 投喂参数挂起，改用 stdin 拼接投喂；隔离标志、单提示纪律与逐 pass 新会话不变。
- **L1（记录）**：三个超限包由仓库外的运行期脚本切分（被评审仓库保持只读）；切分逻辑复用上一轮脚本，仅改运行目录。
- **L1（记录）**：报告落位 `reports/assessments/`，遵循仓库 `reports_scope` 门禁白名单对 REVIEW 类的归属要求。
- **L1（记录）**：执行期 `run-judges.sh` 存在 8 项已记录的失败路径缺陷（失败输出未隔离、worker 退出码恒 0、无输入预检、过快完成未纳入形状判据、tool-call 正则过窄、日志追加不截断等）。本轮**未热改正在执行的脚本**，改以「运行日志中的 OK 行为唯一准入依据、绝不 glob 原始输出」的补偿控制收口；运行期另有未执行的加固版脚本与缺陷登记，均不入库。
- **L1（记录）**：形状检查的「耗时过短」判据只记录未生效；实测 14 个 pass 耗时 41–777 秒，无过快完成，故未造成误收。

### 风险

- 交叉评委单包耗时 197–777 秒，约为主评委的 10 倍；本轮 14/14 全部首跑成功，
  但该通道的时间与额度稳定性未经第二次运行验证。
- 严重度标定不可跨评委合并；187 是「原始发现数」，不是「缺陷数」。
- 178 条长尾全部标 UNVERIFIABLE，若后续要作为修复依据，必须逐条补证据与闸门裁定。
- 被评审仓库在本轮开始前已有 10 个已修改文件及未跟踪文件（属另一未提交任务）；
  运行期间还观察到**其他会话并发写入**（新增未跟踪维护报告），因此投喂快照可能继续漂移。
  提交时仅纳入本报告与索引 1 行，未顺带提交这些改动。
- F3 直接指向本轮所用的投喂包构建器：tier-A 脱敏有效，但包头声明失实、
  仓库裸名与 commit sha 未脱敏。下次盲检前应先修正该声明或启用 `--strict-name`。

## 八、后续路由建议（不在本轮实施）

按 `governance/policies/proposal-policy.md §1.1` 与工作流「Review 不改代码」的边界：

1. **可走带确认的小修（单文件、表述层）**：F8/F9（Bootstrap 职责表述、两套层级加交叉引用）、
   F2（runtime-review 围栏闭合）。均需用户逐项确认后另起 maintain/bugfix 流程。
2. **建议立案（结构层、跨文件）**：F4/F5/F6 三族「门禁自校验失效」——
   `quick-check.py` 异常路径补带标签的 `[ERROR]`、`pre_commit_gate.py` 把契约校验移出 `if files:`、
   `phase_contract.py` 补齐 C8；三者同属「gate 悄悄失效」，适合合并为一个 P 提案。
3. **建议立案（卫生契约）**：F3 修正 `blind-bundle.py` 的 docstring/包头声明并实现 commit sha 脱敏，
   或把 `--strict-name` 设为默认；这是外部盲检自身的完整性问题，优先级建议高于一般文档修复。
4. **F1 需产品裁定**：`CONTEXT_LOADING.md` 两种顺序哪个是权威，须由治理责任人决定后再统一其余引用；
   在裁定前不要按任一顺序批量改文档。
5. **长尾**：178 条 UNVERIFIABLE 建议按「是否同时被两评委指出」排序，下一轮优先裁决高置信子集。

---

*本报告按 `config/menu.yaml → locale: zh` 以简体中文撰写；AI 控制流保持英文。*
