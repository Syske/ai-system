# Change Proposal: P99 — Prompt Testability: Answer Replay + Golden Contract

| Field | Value |
|---|---|
| Status | **Implemented** |
| Type | Structural（新增 CLI 参数契约 + 测试资产 + 只读校验工具；不新增 workflow / runtime；不改执行引擎） |
| Author | AI Maintainer |
| Created | 2026-10-19 |
| Reference | 用户 2026-10-19 对话请求「aic 交互式提示词生成的测试建议；aic 已被改坏好几次」→ 用户「继续」（授权按最小切片实施：答案回放 + golden 契约，先覆盖 6 条高频命令/工作流） |
| Process | OPERATIONS §12 Change Management |

---

## 1. Problem

提示词的失败模式集中在「交互 → 提示词」的接缝与「整篇提示词」的形状，而现有
测试层次偏低，抓不到这些改动。已发生的五类事故（均有 git 记录）：

| # | 事故形态 | 证据 | 现有测试为何漏 |
|---|---|---|---|
| 1 | 向导导航死循环（BACK 落在被跳过字段） | `6065030`、`a931766` | 只驱动 `_steps()`，不经过 `main.py` 装配 |
| 2 | 字段被改名/漏收集 → 提示词静默少一项 | `140ffef` 记录多处静默失败 | `test_prompt_builder` 只断言「未声明字段被过滤」，**从不反向断言「声明的字段必须出现」** |
| 3 | 段落模板丢片/重复/顺序错（骨架去重、Phase Contract、caps） | `e0bdc65`、`2e3832b`、`1e3978c` | 用 `assertIn` 子串断言，整段消失仍可绿 |
| 4 | 作用域/归属渲染错（Workspace Scope、Environment Context） | `85873e0`、`0022b9e` | 单例覆盖，无「全命令 × 全工作流」矩阵 |
| 5 | 路径/平台差异（根占位符、Windows 分隔符） | `0607829`、`01e6357` | 断言写在单点，缺全量基线 |

另有两处硬缺口（本次实测确认）：

- **没有任何测试真正启动 `aic`**：`cli/tests/` 无 subprocess/PTY 驱动入口；提示词只由
  `PromptBuilder.build()` 直接测，context 是手写 dict。真实向导产出的 context 从未喂入 builder。
- **没有完整提示词基线**：`cli/tests/` 无 golden / 快照目录；`tools/check.py` 第 5 项只做
  「能构建出非空提示词」的冒烟，不做内容与结构比对。

因此每次改动的验证强度取决于当下跑了哪些子串断言，与「提示词是否仍然正确」之间没有闭环。

## 2. Root-Cause

1. **缺少可复现的输入通道**：提示词生成的输入来自交互会话，不可重放；无 TTY / CI 下无法稳定复现现场。
2. **断言停在函数层**：字段、骨架、注入段各自有测试，但没有一处断言「一条完整提示词的结构契约」。
3. **契约是单向的**：只测「多出来的被滤掉」，不测「该有的没少」。
4. **门禁只到冒烟**：`check.py` 验证「能构建」，不验证「构建结果未变（或变化被审阅）」。

## 3. Options

### 3.1 外部成熟实践（MANDATORY）

**采纳**

| 外部做法 | 出处 | 为什么适合本系统 |
|---|---|---|
| 快照/审批测试（golden file）：把复杂输出整体入库，变更必须显式批准 | Jest Snapshot Testing（jestjs.io/docs/snapshot-testing）；ApprovalTests（Llewellyn Falco / approvaltests.com） | 提示词是「大量结构化文本」，正是快照测试的适用面；30 份体量小、可人工审阅 |
| 快照规范化（normalize volatile data before compare） | pytest-regressions 文档（pytest-regressions.readthedocs.io） | 根路径/环境/时间会漂移，必须归一化后才可作基线 |
| 用伪终端/管道驱动交互程序做端到端测试 | pexpect（pexpect.readthedocs.io）；本系统已有 `input()` 非 TTY 兜底 | 覆盖「用户按键 → 最终提示词」的真实路径，防导航死循环 |
| 变异验证（mutation）确认测试真的能红 | P82《变异验证纳入质量纪律》（本仓） | 与既有纪律一致：每条关键不变量配一次变异实测 |
| 提示词评测工具把「提示词资产」当被测对象管理 | promptfoo（promptfoo.dev）的 test/RED-TEAM 资产化思路 | 只借其「提示词可被断言、可进 CI」的组织方式 |

**不采纳**

| 外部做法 | 不采纳理由 |
|---|---|
| LLM-as-judge / 在线评测判提示词质量 | 本层要判的是「确定性结构契约」（少段、漏字段、顺序错），用非确定性模型判确定性属性，成本高且不可复现 |
| 全文逐字节快照、且不做归一化 | 根路径/环境/时间导致高频假红，团队会习惯性 `--update`，基线失效（pytest-regressions 明确要求归一化，理由同此） |
| 引入 pytest / 第三方快照库 | 本仓测试栈是 `unittest discover`（`tools/checks/misc.py`），引入新框架会破坏门禁与跨平台约定；用自带工具实现同等能力 |
| 浏览器/PTY 覆盖全部 14 命令 | 非 TTY 兜底已经能覆盖「输入 → 提示词」主干；PTY 只作少量高危交互（BACK/EOF）补充，避免测试脆化 |

**映射**：落在 `cli/`（可执行契约）与 `cli/tests/`（测试资产）两层；复用既有
`PromptBuilder`、`cli.utils.yaml`、`unittest discover` 门禁、`tools/*` 注册门禁（第 10 项）
与 `proposal-audit` 流程；受既有约束：语言门禁（提示词/代码英文，注释与报告中文）、
不得新增依赖（`pyproject.toml` 不动）、tools 新文件必须登记 `tools/README.md`。

### 3.2 方案对比

| 方案 | 做法 | 成本 | 判据 |
|---|---|---|---|
| A（推荐）答案回放 + 结构契约 + golden 基线 | 加 `--answers/--print-prompt`；矩阵结构断言；6 份 golden + `--check/--update` | 中（约 1 天） | 五类事故全部可拦，且可扩到全量 |
| B 只做结构契约（不加回放） | 矩阵断言 + 完整提示词结构校验 | 低 | 抓不到「交互收集 → context」段的问题（事故 1、2 的一半） |
| C 只做 golden（不做结构断言） | 6 份基线 + 差异门 | 低 | 抓得到变化，但变化「是对是错」依赖人眼；缺可读的失败原因 |

## 4. Recommendation

采纳 **A**。理由：

- 事故 1/2 发生在接缝，只有把「用户输入」变成可重放的确定输入才能稳定复现；
- 结构契约让失败可读（「缺 `## Inputs`」比「golden 不一致」有用）；
- golden 兜住结构断言表达不了的「顺序/重复/注入位置」；
- 三者共用同一条回放通道，边际成本低。

## 5. Proposed Changes

| 文件 | 改动 |
|---|---|
| `cli/main.py` | 新增 `--answers <yaml>`（非交互渲染：`{workflow, context, chain}`）与 `--print-prompt`（只打印，跳过剪贴板/保存/启动）；`--answers` 隐含 `--print-prompt` |
| `cli/tests/fixtures/answers/*.yaml` | 回放答案样例（每条命令/工作流一份「满字段」） |
| `cli/tests/test_prompt_contract.py` | 新增：①矩阵结构契约（全 16 工作流 + 全 14 命令）②确定性（两次构建一致）③Inputs 双向契约（声明的必出现、未声明的不出现）④CLI 回放端到端（subprocess）⑤golden 门（调用 `tools/prompt-golden.py --check`） |
| `cli/tests/golden/prompts/*.txt` | 6 份首批基线：`scan`/`trace`/`propose`（命令）+ `prepare`/`develop`/`code-review`（工作流） |
| `tools/prompt-golden.py` | 新增只读工具：渲染基线集 → 归一化 → `--check`（默认，差异即失败）/`--update`（写基线） |
| `tools/README.md` | 登记 `prompt-golden.py`（否则 check.py 第 10 项拒绝） |

归一化规则：`<AI_SYSTEM_ROOT>` / `<WORKSPACE_ROOT>` / `<EXTERNAL_REPO>` 替换绝对路径，
统一行尾，去除首尾空行；**不**压缩空行、不裁剪正文（空行与顺序属于形状）。

## 6. Validation Plan

1. `python -m unittest discover -s cli/tests` 全绿（含新增用例）。
2. `python tools/prompt-golden.py --check` 通过。
3. `python tools/check.py` 通过（含第 5 项提示词冒烟、第 10 项 tools 登记）。
4. 变异实测（P82 纪律）：临时删掉 `_inputs` 的一个字段来源 → 矩阵用例红；
   临时改 `templates/prompts/workflow.md` 删掉 `{{language_discipline}}` → golden 红 + 结构断言红；
   恢复后全绿。
5. CLI 回放冒烟：`python -m cli.main --answers cli/tests/fixtures/answers/scan.yaml --print-prompt`
   输出与 `PromptBuilder.build()` 逐字节一致。

## 7. Risks

| 风险 | 缓解 |
|---|---|
| golden 假红（环境/路径漂移） | 强制归一化 + `--update` 前必须人工过 diff；`--check` 输出可读差异 |
| 基线被习惯性重写，失去意义 | 变更基线必须与代码改动同一 commit，并在提交信息里写明理由 |
| 新增 CLI 参数破坏既有习惯 | 两个参数均为新增、默认关闭；`--answers` 仅打印不副作用（不写盘、不启动 agent） |
| 测试变慢 | 矩阵为纯函数调用；golden 为一次子进程调用；控制在秒级 |
| 顺序敏感断言过度约束 | 只断言模板契约要求的锚点与唯一性，不断言运行时生成段的内容 |
| 基线随机器配置漂移（注册了 `extensions/` 的机器会多出能力段） | 基线以本机默认配置采集；漂移时先人工确认能力段再 `--update`，不盲目重写 |

---

## Review Log

| Reviewer | Decision | Date |
|---|---|---|
| User (AI Maintainer operator) | **Approved** | 2026-10-19 |

> 授权来源：用户 2026-10-19 对话「继续」，对应上一轮已确认的最小切片范围
> （答案回放 + golden 契约，先覆盖 scan / trace / propose / prepare / develop / code-review）。

---

## Implementation Record (2026-10-19)

Applied per approval (OPERATIONS §12 → Implement → Validate):

1. `cli/main.py`：`--answers`（读 YAML 的 `{workflow, context, chain}`，构建并打印，无副作用）+
   `--print-prompt`（只输出提示词，跳过剪贴板 / 保存 / 启动 agent，并跳过首启环境自检以免产生交互副作用）；
   交互分支与向导分支均已接线。
2. `cli/tests/test_prompt_contract.py`：矩阵结构契约（全 16 工作流 + 14 命令）、确定性、
   Inputs 双向契约、CLI 回放端到端（subprocess 真入口）、golden 门（子进程调工具）。
3. `tools/prompt-golden.py`：只读基线工具，无参数即校验、`--check` 为显式别名（便于 CI 与文档一致）、
   `--update` 写盘，路径归一化。
4. `cli/tests/golden/prompts/*.txt`：6 份首批基线。
5. `cli/tests/fixtures/answers/*.yaml`：回放答案样例。
6. `tools/README.md`：登记 `prompt-golden.py`。

**Validation**（2026-10-19 实测）：

- 全量单测：`python -m unittest discover -s cli/tests` → **1310 项 OK**（含新增 8 项契约测试）。
- golden 门：`python tools/prompt-golden.py` → `OK: 6/6 条提示词基线与当前渲染一致`。
- 系统门：`python tools/check.py` → **PASS（2 warning，均为存量未关闭提案/待办项，与本提案无关）**。
- 变异实测（P82 纪律，均逐字节还原）：
  - 变异①：`_inputs` 静默丢弃已声明字段 `Code Reference` → `TestInputsContract` **红**（exit 1），还原后 sha256 一致。
  - 变异②：`templates/prompts/workflow.md` 删除 `{{language_discipline}}` 槽位 → `prompt-golden.py` **红**（exit 1），还原后 sha256 一致。