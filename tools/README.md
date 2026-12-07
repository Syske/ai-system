# Tools

Automated governance tooling for the AI repository.

| Tool | Purpose |
|------|---------|
| `check.py` | System integrity + runnability gate（**34 条检查**，P112 分 scope；`--profile=change` 为日常只读快档，裸调用为 full）—— **scope = 依赖分类，不是阶段/质量等级**：`--scope=repo`（Repository：依赖仓库可携带、可复现的内容，干净 clone 副本应 **0 error**）· `--scope=environment`（Environment：依赖仓库之外的运行环境、工作区资源或机器状态，依赖缺失时该腿 **SKIP(原因)**）· `--scope=all`（默认，与裸调用等价）· `--lane=a|b|all` 为兼容别名（a→repo，b→environment）；SKIP 不计 PASS 也不计 FAIL，每层统计与汇总行显式给出 executed/skipped。含 P72 受保护路径检测（`checks/protected_paths.py`：受保护路径缺失/被删=ERROR，仓库内出现运行时态=WARN） |
| `pre_commit_gate.py` | Pre-commit gate Python 主体（.githooks/pre-commit 薄 shim exec 之）——staged 命中 templates/runtime/ + workflows/ 时跑语言检查（repo-lint --files）+ 契约一致性（check-contract）；staged memory 跑 memory 语言检查；所有 staged 文件跑 secret/injection；staged `cli/`、`tools/` Python 文件跑 Rule 2 新增行语言门禁；跨平台、可单测；exit 0=过 1=拦 |
| `checks/comment_language.py` | Python 注释语言 Rule 2 的共享检测与 unified diff 新增行解析（供 `repo-lint.py` 全量 WARN 与 `pre_commit_gate.py` staged 增量拦截共用） |
| `check-contract.py` | Pre-commit contract-consistency subset（workflow ↔ runtime outputs / frontmatter outputs.base）——薄入口，供 .githooks/pre-commit 在 staged 命中 workflows/ 或 templates/runtime/ 时快速拦截漂移（不含 unittest / repo-lint / path-audit）；exit 0=一致 1=漂移 |
| `repo-lint.py` | Structural linter — run before every change. Language check (`check_language`) enforces `LANGUAGE_CONVENTION.md`: (1) `cli/commands/aic-*.md` Steps/Guardrails must be English; (2) `cli/**/*.py` + `tools/**/*.py` comments must be Chinese; (3) `governance/*.md` (excl. archive/, standards/, README, policies) must be English |
| `comment-lint.py` | 注释质量检查（P69 MVP）：只针对**本次改动新增的 Java 注释**判「确定可删 / 需裁定 / 保留」，策略（六级分类 + 稳定规则 id `CQ-*` + 判定顺序 + 安全原则「宁可漏删不可误删」）见 `governance/standards/common/documentation.md` → Comment Content。**当前阶段 S5：候选提取 + diff 限定 + 规则判定 + 安全修复**（候选字段 file/行列/字符偏移/文本/kind/缩进/前后代码/所属方法/所属类；JavaDoc 标记 skip；`--diff`/`--changed` 只纳入 `git diff -U0 HEAD` 新增行内的注释 —— 改动文件取 `git status --porcelain`（含未跟踪、rename 取新路径），未跟踪/无 HEAD/非 git 仓 → 整文件视为新增；非 git 仓退化为全量并告警）。双通道输出必须一致：`tree-sitter-language-pack` 提供语法（**可选加速依赖**，缺失时探测式降级到标准库词法状态机）。**与既有检查分工不重复**：单行块 `/** xxx */` 与注释内任务编号属 `format-check.py`，注释语言属 `repo-lint.py`。输出 `KEEP`/`DELETE`/`REVIEW` 三档及规则 id（六类：`CQ-MEANINGFUL` 白名单优先命中 · `CQ-SECTION-HEADER` · `CQ-AI-NOISE` · `CQ-OBVIOUS` · `CQ-DUPLICATE` · `CQ-UNCERTAIN`）；exit **0=PASS（无 DELETE/REVIEW）· 1=WARN（有需裁定 REVIEW）· 2=FAIL（有确定可删 DELETE）· 3=用法/IO/环境错误**。安全护栏：白名单优先于一切删除类 · OBVIOUS 需「开头动词 + 与下一行代码链接」双命中 · 字段/枚举常量上的注释不得判复述（名字直译是「需改」不是「可删」）· 动词不在开头的名词短语/叙述句不删。用法：`python3 tools/comment-lint.py [check] <path> [--diff\|--changed] [--parser …] [--dump-candidates] [--json]` · `python3 tools/comment-lint.py fix <path> [--diff] [--dry-run\|--apply] [--json]`。**fix 默认只做 dry-run 预演（打印 unified diff，不写盘）**，`--apply` 才写回且只删确定类；行级重写（独立行删整行 / 行尾只剔注释），幂等可重跑。单测 `cli/tests/test_comment_lint.py`（43 项） |
| `artifacts.py` | **产物目录与产出校验的唯一入口**（`cli.services.artifacts` 的薄封装）——`root` 打印产物根，`new <domain> [descriptor]` 创建并打印本次运行目录 `{workspace}/workspaces/_artifacts/<domain>/{yyMMdd}-{descriptor}[-N]`，`verify <skill> [--path …] [--workdir …]` 判「这次运行到底有没有产物」（读技能 frontmatter 的 `produces`：report→路径存在且非空 / code→工作树有变更 / none→不校验）。技能/命令落产物前先问它，不再各自拼 `_artifacts` 路径；根来源单一（`environment.paths()`，含 `workspace.outputs_root` 覆盖）；非法 domain/descriptor 直接 exit 2，**不静默纠正**。verify exit：`0`=有产物（或无产物声明）· `1`=无产物 · `2`=输入错误。测试 `cli/tests/test_artifacts.py` |
| `runtime_state.py` | **运行时态路径单一来源**（`LOG_DIR` / `METRICS_DIR`）——两者一律**位于工作区层、仓库之外**（2026-09-24 事故：仓库内且被 gitignore 的 `ai-system/logs/` 被一条 `git clean -fdx` 清空约 200 份记录）；被 maintain-delta / maintain-report / prompt-metrics / quick-check / setup 共用 |
| `skill_index.py` | **技能枚举单一来源**（供 `repo-lint` / `repo-metrics` / `dependency-graph` 共用）——技能 ＝ 含 `SKILL.md`（或 `skill.md`）的目录，**递归展开容器目录**；容器目录（自身无入口、仅承载子技能，如 `skills/architecture/`）**不计为技能**。R1 修复（2026-09-21）：此前三工具三口径（repo-lint 整棵跳过 → 其下 7 个技能永不 lint；repo-metrics/dependency-graph 计顶层目录 → 容器被多计为 1 个）|
| `workflow-command-audit.py` | Workflow & command health auditor — file length (RFC-0003 / thin-command gates), required sections, Next targets, dangling command references, menu.yaml registration |
| `repo-metrics.py` | Health metrics collector and snapshot comparison |
| `context-audit.py` | Session context consumption auditor — token usage, largest messages, ACTIVE vs FULL history, Session Health Level (per CONTEXT_LOADING 40/60/80 thresholds) |
| `dependency-graph.py` | Skill dependency visualizer |
| `blind-bundle.py` | 外部盲检投喂包构建器 + 卫生校验（P61）：按层（doc/cli/tools-config/skills）打包 git 跟踪文件；排除内部结论（reports/logs/metrics/workspaces/archived）与二进制；身份脱敏（远端 owner/repo、主机、机器用户名、家目录 → `<redacted>`）；`--check` 机器校验卫生（tier-A 泄漏/排除目录文件头/二进制），`--strict-name` 把仓库裸名升为硬失败 |
| `path-audit.py` | Path reference integrity audit (including local Markdown links under categorized `reports/`; skips runtime/placeholder/generated refs) |
| `proposal-audit.py` | Recursive categorized-report proposal/action-item audit + proposal-policy gate (Status/Review/Implementation consistency) + unclosed-issue count from `reports/ISSUES.md`（报告增强，非门禁 —— 不参与 exit 判定；issue-policy / P88 裁定④） |
| `setup.py` | Environment configuration provision——生成**机器层** `~/.config/ai-system/env.yaml`（权威）+ 可选/兼容的 workspace 层 `config/environments/*.yaml`；另含目录骨架、runtime 目录、仓库引导与基线快照 |
| `workflow-scaffold.py` | New-workflow scaffold (generates 8-section md + config yaml + runtime skeleton, appends registry) |
| `command-scaffold.py` | New-command scaffold (generates aic-<name>.md + registration checklist) |
| `branch-parser-scaffold.py` | Branch-name parser provider scaffold (init generates contract skeleton + contract tests for the bugfix hotfix mode) |
| `mr-provider-scaffold.py` | MR-submit provider scaffold (init generates contract skeleton + contract tests for the bugfix hotfix mode; e.g. Codeup) |
| `extensions-init.py` | Extensions directory bootstrap — standalone git repo init (.gitignore/README/example skill/remote/committer identity), idempotent |
| `extensions-lint.py` | Extensions domain linter — checks the separate extensions repo (SKILL.md / OPTIMIZATION_LOG.md conventions, no sensitive/compiled artifacts tracked); --fix-missing-log scaffolds logs |
| `quick-check.py` | Read-only quick health check (repo-lint + path-audit + extensions-lint) — seconds, safe at every session; records findings to metrics/quick-check-{date}.json for trend tracking |
| `prompt-metrics.py` | 提示词体积/缓存友好性实测（Q2/R1-R2）——构建全部 workflow+command，记录体积（chars/token）与前缀稳定性到 metrics/prompt-{date}.json；`AIC_FULL_RUNTIME=1` 时 prompt_builder 内嵌全量 runtime（R3 开关） |
| `prompt-golden.py` | 提示词 golden 基线（P99）——按 `cli/tests/fixtures/answers/*.yaml` 回放答案渲染 6 条高频命令/工作流（scan/trace/propose/prepare/develop/code-review），归一化绝对路径后与 `cli/tests/golden/prompts/*.txt` 比对；`--check`（默认）差异即失败并打印 unified diff，`--update` 重写基线（须与代码改动同一 commit 并在提交信息说明理由）；`--list` 查看基线/答案到位情况。**只读、无副作用**，供 `cli/tests/test_prompt_contract.py` 调用 |
| `knowledge-metric.py` | 观察期只读汇总（P71 §5.9）——读 `metrics/by-machine/<id>/knowledge-runs.jsonl`，输出五项计数、分型运行数与**捕获率下界**；两条纪律由输出格式强制而非文字约定：比率**必带 n**（`0/1` 与 `0/22` 字面同形但只有后者是结论）、低于样本下限（n<4）报 **insufficient sample** 而非「入口未用」；缺 `by_type` 归因时明说 not attributable 而非拿总数凑分型比率。**只读**，不新建指标文件 |
| `gate-runner.py` | Gate Runner V1（`reports/proposals/P79-CONTRACT-EVALUATOR-V1.md` 附八，frozen）—— **只编排，不重新解释 Gate 语义**：Registry → Interpreter → argv → spawn → Result JSON → 校验 → `on_failed` 聚合 → **单行 JSON** + exit。**三态严格保持** `executed` / `not-participating` / `execution-failed`。**E1–E6 不得伪造 Gate Result** —— `execution-failed` 时 `result` **不存在**，诊断放 `diagnostics`（否则把「门禁没跑起来」污染成「门禁判了失败」）。**`on_failed` 只参与聚合**，绝不改变 gate 原始 `outcome`。exit：`0` 完成且不阻断 / `1` 完成但聚合阻断 / `2` Runner 自身或契约失败 —— **`exit 1` 不是「Gate failed」的机器映射，而是「聚合后执行决策被阻断」**（故 `failed` + `on_failed:continue` → `0`，**不是矛盾，是 policy 的定义**）。**不提供 `--json` 开关**（Runner 自身即机器接口）。执行顺序 = Registry 顺序，**V1 不并行、无 Gate dependency**；一个 gate 失败不改变后续 gate 的输入或语义。**未参与须显式声明且 reason 必填**，且**仅 `optional: true` 的 gate 有资格**（mandatory 报 `participation-denied`）—— Runner **不探测环境**推断参与资格，那等于重新实现 gate 语义。**进程入口**：`python3 ai-system/tools/gate-runner.py <request.json>` —— 请求以**单个 JSON 文件**传入（`{gate_set?, inputs{}, options{}, not_participating{}}`），**刻意不做复杂 argparse**（避免 CLI 参数模型成为第二套契约），并**显式拒绝**多余参数（`--json` 传了会报错而非静默忽略，理由同 Interpreter 的 T2）。stdout 恒为单行 Runner Result JSON，exit 0/1/2；help 走 stderr。**V1 不含**持久化 / metrics / 并行 / dependency / 重试 / 动态 policy。测试 `cli/tests/test_gate_runner.py`（34 例，Contract 测试先于实现落地）· `cli/tests/test_gate_runner_cli.py`（8 例**进程级**契约）· `cli/tests/test_gate_runner_faults.py`（21 例真实故障注入） |
| `gate-template.py` | Gate Template Interpreter V1（`reports/proposals/P79-CONTRACT-EVALUATOR-V1.md` 附七，frozen）—— 把 Registry `cmd` 模板求值为 **argv 数组**，**纯函数**：`template + inputs + options -> argv[]`。**只负责「模板 → argv」**：不启动进程 · 不检查路径是否存在 · 不判断 enabled / `supports_json` · 不读 Result · 不推导 outcome · 不判 block/continue。**因此 `{src}` 指向不存在目录时仍正常产出 argv** —— 「目录不存在 → `stage=input`」是 Gate 的责任。V1 冻结语法仅两种：`{name}` 必填占位符（`src`/`repo`/`checkstyle_java`/`checkstyle_jar`）· `[--flag]` 可选片段（`--skip`←`options.skip`、`--check-commit`←`options.check_commit`）。**不猜测其他 `{xxx}`/`[xxx]` 语义**（T1）· **未识别占位符必须失败**（T2，`{srcc}` 当字面量会产生无法解释的结果）· 必填缺失即失败（T3）· 可选片段**干净移除**、不留空 token（T4）· **token 内子串替换**（支持 `{repo}/checkstyle.xml`）· 产出 argv **不经 shell**，故值中空格不会被拆分（T6）· 语法校验对**全部** Gate 适用（含 disabled），求值仅对 enabled。测试 `cli/tests/test_gate_template.py`（25 项） |
| `gate-invoke.py` | Gate Runner 的**校验入口**（MVP-0 / A1，2026-11-02）—— 在生产路径上封堵「空洞 pass」。`gate-runner.py`（V1 冻结）对缺失/未注册 `gate_set` 走内部默认值，Registry 无条目时迭代空集并产出 `{"decision":"pass","gates":[]}` + `exit 0`；`runtime-develop.md` 过去直调 Runner，因此拼错的 gate_set 会得到**静默假通过**（ISSUE-20261022-03 调用方侧残余，MAINTENANCE-2026-10-29 §2.4-C 实测复现）。本工具 spawn 之前经 `cli/services/machine_calls.invoke_gate_runner`（P102-P1）校验 `gate_set`，拒绝时**不启动 Runner**、不产出 Runner Result。exit 语义与 Runner 完全一致（`0`=PASSED / `1`=BLOCKED / `2`=执行失败，含校验拒绝）；通过时**逐字节**转发 Runner stdout，与手工直调等价。**不改冻结的 Runner、不重定义 exit、不伪造 Runner Result**（拒绝输出的是一行调用层结果，无 `runner`/`decision`/`gates` 键）、**不落盘**。测试 `cli/tests/test_gate_invoke.py`（12 例：未注册 gate_set 不得通过 / 校验期零 spawn / 拒绝输出不可读作 Gate 结论 / 通过路径逐字节一致 / exit 与 Runner 一致 / 冻结 Runner 零反向依赖）。 |
| `aic-invoke.py` | **统一机器调用入口（P115-P2）**——按 `config/capability-registry.yaml` 解析 capability ID，校验可用状态与参数后调用 `machine_calls`，输出单行 `machine-envelope-v1`：`capability/status/classification/exit_code/certainty/evidence_ref/result/diagnostics`。未知 ID、缺失参数、不可用状态在 spawn 前拒绝；失败状态不携带成功语义。**不落盘、不写 run 日志、不修改任务状态、不重新实现判定器**。registry 的 `gate-set` / `contract-eval` 均指向本入口（P115-P2），`skill-artifact`（P116-M6）为第 3 条能力；`gate-invoke.py` 保留为兼容入口、不再出现在文档化生产路径。测试 `cli/tests/test_aic_invoke.py`（映射与拒绝）· `cli/tests/test_completion_envelope.py`（强制反例：产物缺失 / 判不了都不得 completed） |
| `contract-eval.py` | AIC Contract Evaluator V1（`reports/proposals/P79-CONTRACT-EVALUATOR-V1.md`）—— 对 `develop` Phase 2/3/4 的 `pass_criterion` 做独立求值（**MVP-0/A2，2026-11-02**：判据形态由 1 种扩到 3 种 —— 产物存在 `artifact-exists` / 任务卡 Code Work 全勾 `card-complete` / Registry gate 集通过 `gate-set-clean`；Phase 4 为**三者合取** `completion-evidence`，因为只有一份 Completion Report 正是 ISSUE-20261030-01 证明的可伪造形态；Phase 1 无判据、显式声明为已知缺口而非臆造产物），产出 `completed`/`not-satisfied`/`undetermined` 三态 + 追加式 JSONL 审计记录（`metrics/by-machine/<id>/contract-eval.jsonl`）。exit `0`=completed / `1`=其余。**criterion 由 evaluator 自行从 workflow frontmatter 读取并逐字校验，不接受调用方注入**（否则可传入更易满足的 criterion 而架空 Phase Contract）。三条承重性质各有必失败负例：**记录成功是判定生效的前提**（写失败 → `undetermined` + `record-unwritable`，且**保留原始 evidence**）· evidence 有序，**最后一条为决定性** · Phase frontmatter 解析复用 `checks/phase_contract.py`，避免第二份「Phase 4 是什么」的定义。路径分隔符/`..` 一律 `input-missing`（同 `change_resume._safe_segment` 先例），不做 trim —— 静默修正会让「调用方笔误」与「产物缺失」同解 |
| `dev-setup-audit.py` | dev-setup 产物诊断（D1-γ，只读 WARN-only、**退出码恒 0**、不进 `check.py`）——按 `dev-setup` 三条 Exit Criteria 报告产物证据：①`branches`（`workspace.yaml.repository.available[].dev_branch` 四态 `ok/missing/legacy/unclassified`，`legacy` 须名字带 `cc{8位日期}` 且早于规则成文日 2026-08-20/P26，`unclassified` 为 FINDING 不降级——`parse()` 只认当前 preset，失败不等于非法；另比对「形态 vs 场景预设」（`check_scenario_preset`，`preset_mismatch` 为 FINDING，仅对 `cc{date}` ≥ 2026-11-13 的分支生效，旧产物不追溯））；②`context`（`contexts/project-context.yaml` L1 存在/非空 + L2 YAML 语法，L3 语义不纳入；`malformed` 附整数行列）；③`mapping`（必备 5 键 + `path` 相对形式 P58，**不检查目标路径是否存在**）。作用域=有任务卡的工作区，其余显式 `SKIP(reason)` 不静默跳过；文本与 `--json` 共用同一判定结果；不证明 dev-setup 被执行、不阻断、不解决 A1 |
| `maintain-delta.py` | 巡检增量感知（Q1-1）——对比上次完整巡检后的 git HEAD，判定 FIRST_RUN / NO_CHANGES / CHANGED(受影响区域+建议工具子集)；`--record` 在完整巡检后记录状态（metrics/maintain-delta-state.json，gitignored） |
| `maintenance-exam.py` | **维护资格考（P98，会话内为主）**——`start` 生成本 run 的**唯一执行标识**（`run-id.json`：公开 `run_id` + **每 run 随机私有 `seed`**，seed 不外显/不入题面）与该 run 专属 fixture（死引用 token 由 seed 派生、**不由 run_id 推导**）并打印考题，`finish` 先校验 run-binding（标识含 run_id+seed / 答案 run_id 一致 / 本 run 有与 seed 一致的**可信 fixture**（防自写标识无 fixture）/ E2 与本轮 token **完全相等**）再判分，任一不成立即 fail-closed、整体判失败，且不回退历史通过记录（仅"≥4/5 且 E1、E4 通过"不足以放行：E2 未精确匹配本轮 token 即绑定失败、整体判不通过）；答案键不落盘；结果 append-only 落 `<workspace>/metrics/maintenance-exam-{ts}-{runid8}.json` 并附 `run_binding` 指纹（由 seed 重算，Gate 据此拒伪造/歧义）；`run` 保留给无头场景（`--run-id` 钩子已移除）。5 项：数字一致性 / 死引用定位 / 分诊归类 / 未核实断言不得采信 / 只读边界，E1+E4 为 hard-fail。**定位为防误用/完整性约束，不宣称能抵抗本机有写权限者伪造文件。** |
| `maintain-report.py` | 巡检报告骨架自动生成（Q1-3）——从 quick-check/指标快照/proposal-audit 自动拼装 maintenance/MAINTENANCE-{date}.md 的校验/对比/趋势/提案四节；非破坏（已存在不覆盖），叙事节留给 AI |
| `repo-ensure.py` | 按需 clone（P58）——读 {workspace_root}/repositories/{service_id}.yaml 的 git.url，`ensure` 缺失即 clone 到 {repository_root}/{service_id}（已存在则校验，`--pull` 拉取）；`check`/`list`/`validate`（元数据 id 唯一 + git.url 校验）；repositories 源先于 projects 初始化（setup scaffold 顺序），供 dev-setup Phase 7 / scan / change-impact 缺失即补；exit 0=ok 1=未就绪 2=用法错误 |
| `language-gate.py` | 运行时语言门禁（P45）——校验面向用户文本语言是否匹配 config/menu.yaml → locale；Runtime Complete 阶段呈现前运行（runtime-base「语言自检」步骤），三态 PASS/WARN/FAIL（exit 0/1/2）；`--list-suspicious` 人审可疑行 |
| `format-check.py` | develop 格式与规范泄漏自检（A 层）——纯 python3 无 JDK 依赖；查单行 Javadoc / 中文方法名 / 注释 T-xxx 泄漏 / Map 手工组装 payload（main）/ 4 空格缩进比例 / 方法显式访问修饰符（§Visibility）；`--changed` 仅查本 change 文件（git status 驱动）、`--check-commit` 查最近提交（含 T- 须 `type(scope): T-xxx`，规范 commit-content.md）；第 23 项结构相似重复实现（L1，参考 dupehound 方法论：规范化骨架+相似度，仅 --changed 增量模式，存量豁免，WARN 级）；PASS/WARN/FAIL（exit 0/1/2）；接入 runtime-develop Formatting gate。**作用域＝业务仓 src**（门禁恒以 `--changed` 增量运行：存量基线豁免 + 新增精确拦截，同 checkstyle suppressions 模式）；**ai-system 自身不在其门禁作用域**——对 `tools/**`（如 `jdt-format-gate/JdtFormatCheck.java` 这类开发工具）全量扫描会报规则面不适用项（stdout 即接口、最小依赖闭包的 CLI），登记见 `config/maintenance.yaml` |
| `checkstyle/checkstyle-gate.py` | checkstyle **增量门禁**（H2）：git status 驱动只查本 change 的 .java（相对仓根，suppressions 匹配一致）；无改动/非 git 快速 PASS 或全量；`--full` 全量、`--dry-run-list` 调试；error 阻断（exit 1）/ warning 收集（exit 0）；依赖探测 `~/.local/jre17` + `~/.local/lib/checkstyle/*-all.jar`（缺失 exit 3） |
| `checkstyle/` 使用流程 | 预演验证（platform-api 1690 文件）：10848 违反（ERROR 6624/WARN 4224）；存量抑制 = `checkstyle -g -o suppressions.xml -c <xml> <src>` 生成 XPath baseline → TreeWalker 内挂 `SuppressionXpathFilter`；顺序铁律：先 C2 格式基线（LineLength/FileTabCharacter 自愈）后 checkstyle 基线（行/AST 一致，避免抑制失效）；运行资产 `~/.local/lib/checkstyle/checkstyle-10.23.0-all.jar` + `~/.local/jre17`（checkstyle 10.x 需 Java 11+，all jar 取自 GitHub releases） |
| `checkstyle/checkstyle.xml` | 规范闸门规则集初稿（CLI 承载，业务仓零 pom）——正确性类 error（EqualsHashCode/DefaultComesLast/NeedBraces/UnusedImports/AvoidStarImport/命名驼峰/FileTabCharacter/LineLength-120）· 风格类 warn（AbbreviationAsWord/3 大写/Javadoc 结构/EmptyLineSeparator/CyclomaticComplexity-20）；存量治理靠 `suppressions.xml` 抑制后收紧；决策依据 SPOTLESS-FORMAT-GATE-PROPOSAL.md §5.1 |
| `format-baseline.py` | 业务仓格式基线（CLI，零 build 配置）：干净 worktree → C2 apply/check（known-ignore）→ **去注释后 token 级对比**做内容零变化安全证明（状态机词法：字符串/注释互不侵扰）→ 统计与 style: 提交提示；`--check-only` 日常验证；exit 0=通过/1=非干净/2=存在非格式差异（中止） |
| `format-jdt-gate.py` | eclipse JDT formatter 干跑门禁（C2）——ToolFactory + eclipse-format.xml（tab=4 space）对源目录干跑（默认不写盘；profile **即 IDEA 的 Eclipse XML 导出**（2026-09-21 经 sha256 验证与 IDE 导出**逐字节一致**），但**参数表语义仍与 IDEA 不同** —— 属**引擎表达力缺口**而非设置映射错误，见本行末语义边界）；`--apply` 将 formatted 写回源文件（迭代至 fixpoint，配合 `git diff -w` 安全校验）；`--ignore-file` 跳过已知无 fixpoint 边界文件（仓内 known-ignore.txt）；环境感知：JDK 自动探测（JAVA_HOME/~/.jdks/PATH//usr/lib/jvm，`--java` 可用户提供）、JDT 闭包缺失时交互授权 setup（下载 12 jar 到 ~/.local/lib/jdt-gate + javac 编译 wrapper）/skip/abort；配置持久化 ~/.config/ai-system/env.yaml（runtime.jdt.*）；exit 0=PASS/1=WARN(≤5 文件)/2=FAIL/3=ENV 不可用（apply 模式 exit 0=写回完成）；`--changed` 增量差分（P51）：git status 驱动，仅扫本 change 改动文件，JDT hunk × 改动行交集——存量基线豁免（BASELINE 记录诊断日志）、新增行拦截（NEW-DIFF），退出码按新增差异文件数映射；**profile 语义边界（2026-09-21 实证，详见提案 `reports/proposals/P65-C2-PROFILE-SEMANTICS.md` 与 `config/maintenance.yaml` 的 C2 语义边界登记）**：`join_wrapped_lines=false` **仅覆盖二元/条件表达式**的手工折行（实测保留），**不覆盖方法调用参数表**——参数表由 `alignment_for_arguments_in_method_invocation=0`（=**不折行**）管控，会把手工折的参数**合并为单行且不再折**，**即使超过 `lineSplit=120`**（实测 152 字符单行）；故本门禁保证的是「与 JDT 在此 profile 下一致」，**不保证行 ≤ 120**，亦**无法表达 IDEA 的「保留已有折行」**（JDT 3.13 无此档）。**根因**：Eclipse 折行模型（`alignment_*`）无法表达 IDEA 排版策略 → 导出必然落为 `alignment=0`（不折行）→ 属**表达力缺口**，故「重新导出 profile」或「改 alignment 取值」都不能达成 IDE 一致（前者为恒等操作，后者差异 +55%~+109%）；另注：**任何单引擎的全量基线都清零不了**（IDEA 自判 39% 文件需重排）→ 门禁正确形态是**增量收敛**（`--changed`：存量豁免 + 新增拦截），见提案 `reports/proposals/P65-C2-PROFILE-SEMANTICS.md`；
| `jdt-profile-eval.py` | C2 profile 校准评估器（P65 Option B/C 的量化仪器，**只读**）——对多个候选 profile（在现行 `eclipse-format.xml` 上覆盖 `alignment_*` 等设置）批量干跑，输出「文件数 / 差异文件数 / 差异行数 / **二次格式化收敛性**（有无 format↔format 振荡 → 决定 `known-ignore.txt` 需求）/ 最长行 / >120 列行数」对照表，用于判断「校准某设置会引发多大 diff」「行长 ≤ 120 是否可达」；源目录仅被读取，产物写 `--work`（默认 /tmp/jdt-profile-eval），**绝不写业务仓**；用法 `--src <dir-or-file> [--src …] [--limit N] [--candidates C0,C1,…]`；内置候选 C0-baseline / C1-args17 / C2-args49 / C3-only-mi17 / C1c / C2c；配套 `--ignore-file` 清单 `known-ignore.txt` 的治理：每个豁免条目须紧邻上方一行 `# reason: <理由>（<YYYY-MM-DD> 复核基线）`（单行），由 `tools/checks/jdt_ignore.py` 强制（缺理由/悬空 ERROR、超 180 天 WARN，P65 Option D） |
|
## 统一机器调用（P115）

机器判定只有一条文档化路径：`aic-invoke.py`。它按 `config/capability-registry.yaml`
解析能力 ID、校验可用状态与参数后调用 `machine_calls`，stdout 恒为单行
`machine-envelope-v1`：

```text
python3 tools/aic-invoke.py --capability gate-set --request <request.json>
python3 tools/aic-invoke.py --capability contract-eval --project <p> --change <c> \
    --task <t> --workflow develop --phase 4 --workspace <ws> --src <root>
```

信封字段：`capability` · `status`（`completed` / `not-satisfied` / `undetermined` /
`rejected` / `execution-failed`）· `classification` · `exit_code` · `certainty`
（恒 `machine`，由入口代码写入，调用方无法自述）· `evidence_ref` · `result` ·
`diagnostics`。exit `0`=completed；`1`=not-satisfied / undetermined；`2`=rejected /
execution-failed。失败状态不携带 `passed` / `decision` / `completed` 等成功语义。

registry 只存指针与调用元数据（能力 ID、规范入口、参数、判据来源），不复制判据：
`gate-set` 的 SSOT 仍是 `config/main-chain-capabilities.yaml`，`contract-eval` 的
仍由 workflow frontmatter + P79 判据决定。新增能力须先有真实实现与 entrypoint，
再登记；登记不存在或不可调用的能力会被加载期校验拒绝。

P116-M6 起第三条能力 `skill-artifact`：`python3 tools/aic-invoke.py --capability
skill-artifact --skill <name> [--path <artifact-dir-or-file> | --workdir <git-tree>]`，
或直接用 `python3 tools/artifacts.py verify <skill> …`。判定 SSOT 是技能
frontmatter 的 `produces`（`cli/services/artifacts.py`）；只判「这次运行有没有产物」，
不判产物质量，分类 → `completed` / `not-satisfied` / `rejected`。

`gate-runner.py` / `gate-invoke.py` 仍是冻结/兼容入口，但不再是文档化生产路径：
直调 `gate-runner.py` 对未注册 `gate_set` 会返回空 `pass`（ISSUE-20261022-03 的
空洞形态），统一入口在 spawn 前拒绝。

Run order after a change:

```text
python3 tools/check.py --profile=change     # ordinary edits: fast, read-only feedback
python3 tools/check.py                     # structural / merge / release: full gate
```

`change` reuses the pre-commit language/contract/security gates for changed
files and runs 15 fast repository checks from the same registry. It omits
full tests, prompt build, wizard dry-run, and environment checks; it does not
write maintenance state or baselines. Bare `check.py` remains the complete
`full + all` gate for backward compatibility.

**Language checks are mandatory on every change** — the `change` preflight
reuses `repo-lint.py` on changed files; `full` re-runs the complete
`check_repo_lint` item. A change that introduces a language violation fails
the applicable gate.
