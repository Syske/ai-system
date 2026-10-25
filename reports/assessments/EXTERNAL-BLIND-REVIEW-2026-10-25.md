# 外部盲检评审报告（External Blind Review）— ai-system

- 日期：2026-10-25（评审执行 23:35 – 2026-10-26 01:13）
- 对象：`ai-system` @ `main` `7a085de`（810 个 git 跟踪文件，工作树干净）
- 评委：`qwen3.8-max`（阿里，主评委）· `kimi-k2.7-code`（月之暗面，交叉评委）
  - 通道：既有 `qwen-token-plan-cn` 套餐，**零边际成本**；两评委均与制品的作者模型家族
    无关（当前工作区默认作者模型为 DeepSeek 系 `deepseek-v4-flash`；历史会话含 GLM 系，
    故同时避开 DeepSeek 与 GLM 两族）
- 一页结论：**278 条发现（6 BLOCKER / 54 ERROR / 154 WARN / 64 INFO），其中 30 项经
  仓库逐条核验证实，2 项误读驳回，2 项降级，1 项判非缺陷**。最高优先级：两个脚手架
  工具一运行即崩溃（已实测复现）、`secret_scan` 对 `.env.*` 的放行缺口、`cli/main.py`
  的 `shell=True` + 吞退出码、以及一批「文档声称 / 实现不符」双源漂移。本次为纯评审运行，
  **未修改任何被评审代码**；全部 KEEP 项按 §六 路由到常规变更流程。

---

## 一、方法与盲检纪律（下次运行照此执行，不必重推导）

| 环节 | 本次事实 |
|---|---|
| 分层投喂包 | `tools/blind-bundle.py` 四分域（doc / cli / tools-config / skills）；仓库自 368 → 810 文件后，cli（≈429K tok）与 tools-config（≈268K tok）超出单包 ≤200K tok 上限，**用仓库外运行期脚本按目录分组再切分**为 7 包（最大 199.5K tok）。分片脚本为运行期产物，不入库、不改动被评审仓库 |
| 卫生证明 | 构建后 `--check` PASS：**0 一级身份泄漏 / 0 排除文件头 / 0 二进制**（仓库名自引用为工具定义的二级备注，非阻断） |
| 隔离运行 | `pi -p --provider qwen-token-plan-cn --model <judge> -nt -nc -ne -ns -np --no-session --system-prompt …`，于空目录 `/tmp` 运行，逐包独立会话；提示词为 `templates/prompts/external-blind-review.md` 的既有验证版原样粘贴块（Pass A 文档层 / Pass B 代码层） |
| 形状校验 | 每包产出后机器校验（时长 / 字节数 / 无 `<tool_call>` 文本签名），失败自动重跑一次。实测：qwen skills 包首跑 359B 工具调用文本签名 → 重跑成功 19.5KB；**12/12 包全部可用，无缺口** |
| 确定性 | `pi` 未暴露温度参数；以双评委独立收敛 + 仓库逐条核验替代（与 2026-09-21 首次盲检同口径） |
| 成本/耗时 | 套餐内零边际成本；kimi 6 包 26 分钟，qwen 6 包 90 分钟（并行执行，墙钟 ≈90 分钟）；编排含验证合计 ≈2 小时 |
| 运行期证据 | 投喂包、双评委原始产出、findings-index、运行日志留存于工作区运行目录（**不入库**，本报告不引用其路径） |

与前次盲检（2026-09-21）的方法差异：① 评委由 `qwen3.8-max + glm-5.3` 换为
`qwen3.8-max + kimi-k2.7-code`（规避作者模型家族，见上）；② 大包切分；③ 本次产出
**落库的持久报告**（前次仅有运行期报告，未入 `reports/`，属补欠账）。

## 二、已验证发现（每条均对仓库定位或实测复现）

### 2.1 BLOCKER（全部核验）

| # | 发现 | 证据（已核验） | 双评委 | 处置建议 |
|---|---|---|---|---|
| V1 | **两个脚手架工具一运行即 KeyError 崩溃**：`tools/command-scaffold.py:169` 与 `tools/workflow-scaffold.py:345` 的 `TEMPLATE.format()` 未传模板中的 `{lower}` 等占位符 | **实测复现**：两命令均在所引行抛 `KeyError: 'lower'`，产物未写出，工具整体不可用 | qwen 独报（B1/B2） | 修 format 传参或转义示例占位符；补「临时目录实跑」冒烟测试 |
| V2 | **`secret_scan` 放行 `.env.*` 变体**：精确 `.env` 被跟踪 → critical（`tools/checks/secret_scan.py:407`），但 `.env.local`/`.env.production` 命中 `_is_excluded`（:190 `name.startswith(".env")`）被整包跳过 | 代码定位核验；与 :403 注释「tracked `.env` must never be skipped」意图相悖 | qwen 独报（BLK-01） | 被跟踪的 `.env*`（除 `.env.example`）一律 critical |
| V3 | **`cli/main.py` 以 `shell=True` 启动 agent 且失败不传播**：`_launch` `subprocess.call(..., shell=True)`（cli/main.py:76-79）；agent 非零退出只打印，进程恒 exit 0（全文件无 `sys.exit`） | 代码定位核验 | **双方**（kimi 定 BLOCKER / qwen 定 WARN+INFO） | 改 argv 列表 + `shell=False`；退出码向上传播 |

### 2.2 ERROR（核验子集）

| # | 发现 | 证据 | 双评委 |
|---|---|---|---|
| V4 | `spec_reference_path()`（cli/services/change_resume.py:194-210）直接拼接 `project`/`change_id`，不复用同文件 `_safe_segment`（:29，`change_artifact_path` 已用）→ 路径穿越面 | 代码定位核验 | **双方**（CL-01） |
| V5 | `unique_dir()`（cli/utils/file.py:31-49）`range(2,1000)` 全占用后**返回原路径**，与 docstring「追加 -N」承诺相悖（覆写风险） | 代码定位核验 | **双方** |
| V6 | `tools/setup.py` `_parse_args` 缺值时 `return 2`（:109/:117），`main()`（:702）按四元组解包 → `TypeError`，友好用法信息不可达 | 代码定位核验 | kimi 独报 |
| V7 | `tools/proposal-audit.py` **同 名 正 则 重复定义**：:54 完整版被 :82 短版覆盖；`refresh_index` 用 `group(1)` → 索引「创建」字段退化为**年份** | 代码定位核验（:323-325 group 用法） | qwen 独报 |
| V8 | `tools/maintain-report.py` 双源 metrics 路径：:25 用 `runtime_state.METRICS_DIR`，`exam_gate` :218 硬算 `REPORTS.parent.parent / "metrics"` → `AI_SYSTEM_WORKSPACE_ROOT` 覆盖时考试门查错目录 | 代码定位核验 | **双方** |
| V9 | `tools/extensions-lint.py` 两处 fail-open：规则文件缺失/解析失败回退**空规则**继续（:67-69）；缺 SKILL.md/OPTIMIZATION_LOG.md 仅 warn（:186/:192），`return 1 if res.errors else 0`（:270）不失败 —— 与「required」声明不符 | 代码定位核验 | **双方**（两条合并） |
| V10 | `tools/repo-metrics.py` 口径分裂：:57-59 `count_skills` 用 `skill_index` 叶子口径，:126/:150/:176 `iterdir()` 按顶层目录计尺寸/质量 → 同文件两套技能口径 | 代码定位核验 | **双方** |
| V11 | `tools/quick-check.py` 形状失配：子进程异常产出 `ERROR: {exc}`（:46），收集器只认 `^\[([A-Z]+)\]`（:65）→ 依赖工具启动失败时 findings=0 仍判 OK（虚假健康） | 代码定位核验 | qwen 独报 |
| V12 | `tools/checks/misc.py` `check_cli_tests` 的 `timeout=180`（:434-440）**未包 try/except**（:49 的 TimeoutExpired 捕获属另一函数）→ cli 测试挂起时整个 check.py 崩溃 | 代码定位核验 | qwen 独报 |
| V13 | `generate_contract.py`（skills/contract-maintainer/scripts）：**先构造后校验**（:370 `build_scenario_entry` 先于 :373 `validate_scenario_entries`）→ 缺 `id` 时友好校验不可达，裸 KeyError；且 `build_mq_entry` :102 `mq['topic']` 直取，RPC 侧 :85 有 `_require_keys` 双标 | 代码定位核验 | **双方**（CL-23 + qwen #1） |
| V14 | `skills/idea-build/idea-mcp.py` `cmd_build`：:160 `result.get("result", {})`，JSON-RPC 顶层 `error` 响应无 result 键 → exit 0 假成功（编译门禁穿透） | 代码定位核验 | qwen 独报 |
| V15 | 剪贴板假成功：`cli/main.py` 四条复制路径中 :472/:555 **不检查 `copy()` 返回值**即打印「✓ Prompt copied.」（:343 一处已检查）→ 复制失败时提示词既不落盘也不打印，直接丢失 | 代码定位核验 | qwen 独报 |
| V16 | Phase 标题级别自相矛盾且实际漂移：`governance/policies/phase-contract.md` :53 规定 `## Phase <id>`，:258 C5 却写 `# Phase <id>`；runtime 语料实测 **7 个文件用 `## Phase`、9 个用 `# Phase`** | 代码定位 + 全量 grep 计数核验 | **双方** |
| V17 | 治理英文口径矛盾：`governance/LANGUAGE_CONVENTION.md:36`「Rules, standards, policies → English」vs `governance/README.md:71` Rule 3 检查范围**排除** `standards/`、`policies/` | 代码定位核验 | **双方** |
| V18 | bugfix 链路三源漂移：`workflows/bugfix.md:15-17` `next: [review, hotfix-test-doc]`（无 verify）；`runtime-bugfix.md:249-252` Phase 6 Regression Verification **已记录偏差**「不再进入 verify」；而 `OPERATIONS.md:68` 与 `workflows/README.md:82` 仍写 `bugfix → review → verify`；`README.md:37` 只写 `bugfix → review` | 代码定位核验；kimi 定 BLOCKER，因偏差已记录**降级为 ERROR 文档漂移** | 双方（定级分歧已裁决） |

### 2.3 WARN（核验子集，测试卫生与双源族）

| # | 发现 | 证据 | 双评委 |
|---|---|---|---|
| V19 | 文件中部 `if __name__: unittest.main()`：test_menu_package(:128)、test_services(:117)、test_skills_contracts(:147)、test_maintenance_exam(:103)、test_r4_tool_consistency(:151) —— 之后均有顶层 `class Test*` 定义。**直接以脚本执行时后续类静默丢失**；import 式发现不受影响（与 2026-09-21 盲检 V1 同缺陷族的残留变体） | grep 行号 + 后续类定位核验 | qwen 独报 ×2 处 |
| V20 | `tools/checks/bugfix_modes.py` `_check_parser_contract` 声称静态校验却 `spec.loader.exec_module(mod)` 执行 provider 顶层代码 | 引文定位 | **双方** |
| V21 | `git status --porcelain -uall -z` 解析在 format-check / format-jdt-gate / comment-lint / checkstyle-gate 四处各自复制（checkstyle-gate 自身 docstring 承认同属「枚举缺陷族」） | 引文定位 | **双方** |
| V22 | `repo-lint` 自豁免（`preserve_legacy_self_scan` / `SELF_SCAN_BOUNDARY`），语言门禁对工具自身开口子 | 引文定位 | **双方**（定级 I/E 分歧，取 WARN+提案） |
| V23 | `config/main-chain-capabilities.yaml:128` 注释「待确认：P69 MVP 立场是『只报不拦』」与同条目 `execution_policy: {on_failed: block}` 并存 | 定位核验 | **双方** |
| V24 | `format-baseline.py:118-120` 读文件异常 `continue`，被跳过文件不入 risk → 「零逻辑改动证明」可漏检 | 定位核验 | **双方** |
| V25 | `workflow-command-audit.py` 以正则扫 YAML（:73/:78/:93，含两空格缩进匹配），格式微调即误报/漏报 | 定位核验 | **双方** |
| V26 | `_trigger_matches`（generate_contract.py:147-151）`a in b` 以触发条件查接口名，方向近恒假 → 虚假「场景过期」告警 | 定位核验 | **双方** |
| V27 | skills 层 8 个脚本**无任何自动化测试**（两位评委独立指出；脚本内多处「实测已修复」注释无回归保障） | 目录核验 | **双方** |
| V28 | 测试卫生族：向真实仓库写探针文件（test_secret_scan/test_pre_commit_gate 等）；硬编码 `/usr/bin/bash`、`/tmp/opencode/*`；`test_change_resume.py:92` 字面 `\n` fixture；`test_main_p36` 全局 patch `Path.exists`；`test_theme` 断言 ANSI 常量；`test_path_audit_repo_root` 依赖共享 `/tmp`；`test_mr_target.py:22` 硬编码第三方平台真实 org-id | 逐条 grep 核验 | **双方**（多项） |
| V29 | 记忆体系漂移：必填字段 OPERATIONS.md:200「five」vs MEMORY_GUIDELINES.md:816「Six」；根索引 `coding-memory.md` 漏登 4 个已存在文件（gate-self-verification / task-card-claims / verification-claims / cross-machine-test-fragility，逐个 `ls`+grep 核验） | 定位核验 | qwen 独报 ×2 |
| V30 | 杂项已核验：`AI_OPERATING_RULES.md:515`「REAMDE」拼写；`governance/standards/common/cross-project-sync.md` 与 `governance/archive/common/…` 双份并存；`spec_updater.py:25` 相对路径依赖 CWD=仓根；`deepseek_share_to_md.py:327` `if False` 死分支；`wizard/intake.py:232` 否定检测只看关键词前单字符；branch_parser:185 / menu_config 多处 `except Exception: return {}` 静默降级 | 逐条定位核验 | 混合（双方/独报） |

### 2.4 驳回 / 修正（入站闸门裁决，证据在案）

| 原发现 | 裁决 | 反证 |
|---|---|---|
| kimi tc1 B1（BLOCKER）：checkstyle-gate 增量只处理 D/R 且用未定义变量 `p` | **REJECT（误读）** | `tools/checkstyle/checkstyle-gate.py:58-100` 为已修复版本：遍历**全部**状态、`p` 为 :80 局部变量、R/C 消费旧路径字段（docstring 自证为 2026-09-21 盲检 T4 修复产物）。kimi 疑将注释中的历史缺陷描述误读为现状 |
| qwen doc E01（ERROR）：CONTEXT_LOADING 与 OPERATIONS 加载顺序冲突 | **REJECT（误读）** | CONTEXT_LOADING.md:76 与 OPERATIONS.md:312 均为 `Task Card → Specification → Contracts → …`，顺序一致；OPERATIONS 全文无 Contract 先于 Specification 的行 |
| kimi doc F1（BLOCKER）：bugfix 不进 verify 为流程断裂 | **REVISE（降级 ERROR）** | runtime-bugfix.md:249-252 已记录偏差：Phase 6 Regression Verification 即回归验证、不再重入 verify。真实缺陷是 OPERATIONS/README/工作流 README 未同步该偏差（→ V18） |
| qwen tc1 ERR-01：phase_contract 无 phases 即跳过 = 可绕过 | **REVISE（降级设计备注）** | `tools/checks/phase_contract.py:221-224` 注释明示「无契约声明的无事可校验；C8 另查 body 段」——为已文档化的选择性契约设计；残余风险（frontmatter 不声明即豁免 C1-C7）登记为观察项 |
| kimi doc F6（WARN）：memory 索引预留目录不存在 | **判非缺陷** | `coding-memory.md:22/:29` 明写「reserved — create when … exists」，自描述式预留 |

## 三、跨模型情报（评委行为，供下次选型参考）

- **产出量**：qwen 202 条（密集、引文完整、自带编号体系）vs kimi 76 条（少而准）。两人自评置信度 qwen 0.55–0.72 / kimi 0.75–0.85。
- **一致即高置信实测成立**：30 个同识簇中抽验全部属实（含 V4/V5/V8/V9/V10/V20-V27 等）；单侧发现经核验约 **6 实 / 3 误**（误读率 ≈1/3），验证闸门必要。
- **严重度标定差异**：同一 `shell=True` 问题 kimi 定 BLOCKER、qwen 定 WARN；`repo-lint` 自豁免 kimi INFO / qwen ERROR。跨评委严重度不可直接合并，以本报告核验后定级为准。
- **路径改写失真**：kimi 曾引用 `archive/common/…`（`archived/` 前缀本被排除，为推断路径）；两评委行号均自述可能偏差（包内无行号）——**定位一律以「原文片段重搜」为准**，本次全部如此核验。
- **分片理解**：两评委均正确理解「第 i/N 部分」包头，无因分片产生的伪缺陷。
- **已知失败签名复现**：`-nt` 禁工具下偶发「文本形式工具调用」（359B / <1 分钟）——单次重跑即恢复，与 2026-09-21 首次盲检结论一致。

## 四、派生结论（系统层）

1. **「声明 ≠ 执行」是本制品当前最大缺陷族**：required 不失败（V9）、只报不拦注释 vs block 配置（V23）、静态校验实为执行（V20）、五/六字段（V29）、链路三源（V18）、C5 标题级（V16）。门禁的可信度取决于「声称的约束真的会失败」，本族直接侵蚀该前提。
2. **fail-open 收敛点**：quick-check（V11）、extensions-lint（V9）、lint 基线缺失（qwen ERR-03，未单独核验，同族）、check_cli_tests 超时（V12）。门禁自身故障被静默吞掉 = 虚假健康。
3. **测试「现状钉住」债**：源码 grep 断言、真实仓库依赖、探针文件（V19/V28 族）——重构脆性高，与 2026-09-21 盲检 V1/V7 同族，说明该债在累积而非收敛。
4. **skills 层无测试**（V27）+ 脚本内以注释自证「实测已修复」——上轮盲检修复无回归锁，下次盲检仍会报同样的问题。

## 五、未裁决遗留（显式清单）

- 两位评委的 WARN/INFO 长尾（约 220 条）未逐条核验：以类计（测试细节断言、可维护性、文档措辞），代表性样本已抽验（§2.3）；其余按 **UNVERIFIABLE（本次未核验）** 处理，不入 KEEP。
- qwen doc E02–E12 中的 11 条文档双源/冲突（分支默认、Task Card branch 字段、report-write-guard 范围、commit 规范冲突、ADR 命名、bootstrap 输出契约等）：证据引文完整、可信度中等，本次仅核验了 E01（误读）与 E03（属实，并入 V29），**其余保留为待核验清单**。
- qwen tc1 的 ERR-03（lint 基线 fail-open）、ERR-04（format-check 括号深度）、ERR-05/06（Result 契约缺口）、ERR-13（JDT jar 校验）等 14 条单侧 ERROR：同族可信但未逐条复现。
- **Pass C（交叉裁决模型 pass）本次未运行**：冲突项由编排侧直接以仓库证据裁决（比模型裁决更强）；如需保留 Pass C 仪式，下次运行补。
- 运行期端到端行为（check.py 全量、gate-runner 实跑、wizard 交互）未执行——评审为静态 + 定点复现。

## 六、后续路由（入站闸门 KEEP 项；本运行不实施修复）

1. **建议立即小修（单点、低风险，`maintain` 类）**：V1 脚手架 KeyError（两处 format 传参）；V6 setup.py 用法路径；V7 CREATED_LINE 去重；V15 剪贴板返回值；「REAMDE」拼写；V23 注释与配置对齐。每处 ≤ 数行。
2. **建议立案提案（结构性）**：① `.env.*` 凭据文件放行口径（V2，安全门禁语义）；② `shell=True`/退出码传播（V3，CLI 执行链契约）；③ fail-open 收敛（V9/V11/V12 + ERR-03 族，门禁自身可失败性）；④ 文档-实现双源对账（V16/V17/V18/V29，建议一次「声明-执行对账」维护）；⑤ git-status 解析统一模块（V21）；⑥ skills 层最小测试（V27）。
3. **观察项**：phase_contract 选择性契约的豁免面（§2.4 REVISE 项）；测试卫生族按维护节奏渐次收敛。

## 七、本报告不覆盖

- `rfc/` 目录（ADR/RFC 全文）——不在四分域投喂包内，两位评委均列为盲区。
- 运行期产物（`reports/` `logs/` `metrics/` `workspaces/` `archived/`）——盲检纪律排除，属设计内不覆盖。
- 端到端运行行为与性能；`extensions/` 实际扩展仓内容。
- 前次（2026-09-21）盲检已修复项的回归确认——除本次撞见的同族残留（V19/V28）外未专门回溯。

---

*本报告为入站闸门（`templates/prompts/external-ai-review.md` KEEP/REVISE/REJECT/UNVERIFIABLE）裁决后的持久记录；运行期证据（投喂包、原始产出、findings-index、运行日志）不入库、不在此引用路径。*
