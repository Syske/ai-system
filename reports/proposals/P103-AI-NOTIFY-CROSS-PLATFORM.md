# Change Proposal: P103 — AI Notify 跨平台通知接口（V1）

| Field | Value |
|---|---|
| Status | **Implemented** |
| Type | Structural（新增 `tools/ai-notify/` 工具三件套 + 入口部署；不改 Gate / Runtime / Workflow） |
| Author | AI Maintainer |
| Created | 2026-10-23 |
| Reference | 用户 2026-10-23 架构提案与评审裁定（四项确认 + Q1/Q2 裁定 + 四项补强 + 范围边界）；机器本地已验证实现 `%USERPROFILE%\.ai-notify\notify.ps1`（本会话实证：BurntToast 1.1.0 已装、pwsh.exe 可自 WSL 调用）；运行诊断 `logs/maintain-20261022-172114.md` |
| Process | OPERATIONS §12 Change Management |

---

## 3.1 外部成熟实践

### 采纳

| 外部做法 | 出处 | 为什么适合本系统 |
|---|---|---|
| **每平台原生通知后端 + 轻量统一前端**：Windows Toast（BurntToast 封装 WinRT Toast API）、Linux `notify-send`（freedesktop Desktop Notifications Specification 的标准客户端） | BurntToast <https://github.com/Windows-PowerShell/BurntToast>（MIT，PowerShell Gallery 分发）；freedesktop.org《Desktop Notifications Specification》 | 两者都是各自平台的**标准机制**：Toast 是 Windows 10+ 系统通知正道（免常驻服务、系统级投递）；notify-send 是 Linux 桌面事实标准。调用方只面对统一命令，平台差异留在后端 |
| **版本化 shim 优于 Shell Profile 函数**：PATH 中的可执行入口文件 vs 用户 Profile 内定义的函数 | Microsoft Learn《about_Profiles》（Profile 属用户/机器态，非版本化部署单元） | Profile 函数是机器配置（不入库、跨机不可复制、漂移不可检）；PATH shim 入仓版本化、可测试、可审计 —— 与本仓 P36 机器层惯例（机器配置不入库，契约入库）一致 |
| **退出码三态语义**（成功提交 / 后端不可用 / 参数非法） | POSIX 惯例 + git/gh 等 CLI 的退出码分层实践 | 调用方（OpenCode/Pi/AIC Workflow）无需解析输出即可分流处理；参数错误与后端不可用是两类完全不同的失败 |
| **通知即旁路副作用**：通知失败不得影响主任务结果 | Chromium/VSCode 等桌面应用的 notification provider 隔离惯例（通知渠道失败静默降级，主流程不受影响） | 本仓 Gate 判定链（P79 三态 + 防伪造）必须与桌面副作用完全正交 |

### 不采纳（及理由）

| 不采纳 | 理由（具体） |
|---|---|
| **跨平台 Python 统一运行时**（单一可执行文件覆盖三平台） | Windows Toast 依赖 WinRT，Python 仍需 pywin32/winsdk 桥接 = 新增重依赖；且 WSL+PowerShell 栈已验证可用 —— 为统一而引入新运行时违背最小变更。V1 校验逻辑 bash/PowerShell 各一份（每平台单一权威映射），代价可接受 |
| **通知中心 / 历史持久化 / 消息队列** | 无消费者（Evolution Principle）：当前需求 = 任务完成/等待决策/失败/空闲四类即时提醒；历史与聚合属 V2+ 待真实需求 |
| **自动 Install-Module / 自动安装 notify-send** | 通知是旁路副作用，安装是**系统变更** —— 失败语义应为显式报告 + 指引，不允许工具自改系统（与 P72 系统变更需确认的精神一致） |
| **Profile 函数作为 Windows 入口** | 机器态、不可版本化、跨机漂移不可检（见采纳第 2 行）；留作 README 可选便捷方式 |
| **terminal-notifier（macOS）** | 平台不在 V1 范围（WSL ≈ Windows > Linux）；引入即扩大验收矩阵 |
| **交互按钮 / 点击跳转 / ActivationType 协议激活** | 已验证 `Background` 激活（不打开新终端）即满足 V1；交互属 V2+ |

### 映射

- **落层**：`ai-system/tools/ai-notify/`（工具层，与 gate-runner/format-check 同域，非 skill、非 workflow、非 Gate 组件）。
- **复用**：机器本地已验证实现（`%USERPROFILE%\.ai-notify\notify.ps1`，BurntToast 1.1.0）原样收编为 P103 首个实施步骤；`tools/runtime_state.py` 的仓库根解析惯例。
- **既有约束**：`tools/` 属 P72 保护面（只新增不删除）；repo-lint / path-audit / check.py 门禁全覆盖；通知失败与 Gate 判定链（P79 三态）零交互。

---

## 1. Problem

1. **已验证能力未固化**：WSL→pwsh.exe→BurntToast→Toast（含 Background 激活不弹终端）已实测可用，但实现散落在机器本地（`%USERPROFILE%\.ai-notify\notify.ps1`），未入仓、未版本化、不可审计、换机即失。
2. **无统一接口契约**：`ai-notify` 不在 WSL PATH，OpenCode / Pi / AIC Workflow 若要通知，各自实现平台判断与调用 —— 三处重复且漂移。
3. **纯 Windows 无入口**：Windows 侧会话只能依赖 WSL 或手工调 PowerShell，无版本化命令入口。
4. **失败语义未约定**：通知失败与任务结果、Gate 判定的关系没有契约化（是否覆盖退出码、是否影响三态），存在旁路副作用污染主链的风险。

## 2. Root-Cause

平台能力（Toast/notify-send）与调用方（OpenCode/Pi/AIC）之间**缺一层薄适配**：不是缺通知技术，而是缺「统一命令契约 + 每平台单一权威实现 + 明确失败语义」。已验证实现证明了技术路径，缺的是把它收编为有契约、有边界、可验收的仓库资产。

## 3. Options

| 方案 | 内容 | 结论 |
|---|---|---|
| **A** | Python 统一运行时：单一跨平台可执行 + 平台插件 | Windows Toast 仍需 WinRT 桥接重依赖；Linux 只需 notify-send 一行 —— 复杂度与收益不成比例。**不采纳**（§3.1） |
| **B（推荐）** | 统一命令契约（位置参数 + 四标准事件 + 三态退出码）+ 每平台轻量入口/后端：WSL `bin/ai-notify`（symlink 上 PATH）→ pwsh.exe → `notify.ps1`；纯 Windows `windows/ai-notify.cmd`（自定位）→ 同一 `notify.ps1`；Linux `notify.sh` → notify-send | 复用已验证栈；每平台单一权威映射；机器本地脚本收编入仓版本化 |
| **C** | 维持现状：机器本地脚本 + 各调用方自行调用 | 不可版本化、不可审计、换机即失、三调用方三处漂移 |

## 4. Recommendation

**方案 B**。接口契约、事件集合、退出码语义按本提案 §4-§5；Windows 家族（WSL + 纯 Windows）事件映射单一来源 = `notify.ps1`；Linux 家族映射 = `notify.sh`；入口只做校验与分发。已验证实现**先原样收编、后契约调整**（两个可评审步骤，不趁收编重构 Toast 实现）。

## 5. Proposed Changes

### 5.1 文件布局（新增，零删改既有资产）

```
ai-system/tools/ai-notify/
├── bin/ai-notify          # WSL/Linux 入口：参数与事件校验 → 后端选择（不做事件映射）
├── windows/notify.ps1     # Windows 家族唯一权威：事件→标题映射 + BurntToast Toast 构造
├── windows/ai-notify.cmd  # 纯 Windows 入口 shim：以自身所在目录定位 notify.ps1（不依赖 cwd）
├── linux/notify.sh        # Linux 事件→标题映射 + notify-send 调用
└── README.md              # 接口契约、环境前提、安装（symlink/.cmd+PATH）、验证方法
```

### 5.2 接口契约

- 命令：`ai-notify <event> [project] [summary]`；位置参数；`project` 默认 `AI Coding`、`summary` 默认 `任务状态更新`。
- 事件：`task.completed`（AI 任务完成）/ `decision.required`（等待人工决策）/ `task.failed`（AI 任务失败）/ `agent.idle`（AI 会话空闲，**永不等于 task.completed**）。
- 退出码：`0` 通知请求已成功提交 / `1` 后端执行失败或不可用 / `2` 参数或事件不合法。**校验先于后端**（参数错即 2，不 spawn 后端）。
- 语义边界：通知成功≠任务完成；通知失败≠任务失败；接口不判验收条件。
- **提交语义（评审补充，2026-10-23）**：exit `0` 仅表示通知后端**成功提交**，**不保证用户已看到通知** —— 接口不对操作系统通知的展示行为作出超出自身控制范围的承诺。

### 5.3 平台实现要点

- **WSL**：`bin/ai-notify` 校验后经 `pwsh.exe` 调 `windows/notify.ps1`（传 event/project/summary，**不传标题** —— 映射单一来源在 ps1）；脚本路径由 ps1 内部解析，不依赖 `wslpath`。
- **纯 Windows**：`ai-notify.cmd` 以 `%~dp0` 自定位同目录 `notify.ps1`；不依赖 Bash/WSL/Profile。
- **Linux**：`linux/notify.sh` 自己的映射 + `notify-send`；无桌面/无通知服务 → exit 1 + 指引。
- **BurntToast 缺失**：exit 1 + 安装指引；**不自动 Install-Module**。
- **收编步骤（首个实施任务卡）**：机器本地 `%USERPROFILE%\.ai-notify\notify.ps1` **原样**复制入仓（保留已验证行为），契约调整（事件映射校验、退出码）作为**第二个独立可评审变更** —— 不趁收编重构 Toast 实现。

### 5.4 交付物

`tools/ai-notify/` 五文件 + README（接口/前提/安装/验证）+ 自动化冒烟（§6）+ 人工验收清单（§6）。**不含**：OpenCode/Pi 事件钩子配置、AIC Workflow 通知节点、Gate Evaluator 任何改动、通知历史/重试/交互按钮/常驻服务。

## 6. Validation Plan

### 6.1 自动化冒烟（无需桌面，入 cli/tests 或工具自测）

- 非法事件 → exit 2；参数校验与默认值；入口参数传递与退出码传播；
- Linux 缺 notify-send → exit 1（隔离 PATH 环境，无需真卸载）；
- Windows 缺 BurntToast → exit 1（**隔离 PSModulePath** 探测，**禁止卸载已装模块**）；
- **两项硬性断言**（调用方隔离测试 + 契约测试，非 README 文字）：①通知失败不得覆盖业务任务退出码、不得改变 `completed / not-satisfied / undetermined` Gate 判定；②`agent.idle` 永不被解释为 `task.completed`。

### 6.2 人工环境验收

Windows Toast 确实显示且点击不开新终端；WSL 确实调通 Windows 通知；Linux 桌面通知确实显示；纯 Windows shim 正常执行；symlink 部署后调用到的是**仓库最新版**（改动入口脚本后行为随变）+ `~/.local/bin` 在 PATH。

## 7. Risks

| 风险 | 缓解 |
|---|---|
| BurntToast / Windows Toast 行为随系统更新漂移 | 收编时原样保留已验证实现；行为变化属外部依赖演进，README 记录已验证版本（BurntToast 1.1.0 / pwsh 7） |
| 通知内容敏感（锁屏可见） | 契约约定：summary 单行、长度上限、不含密钥/完整提示词（§8.7 调用方纪律 + 入口长度截断） |
| PowerShell 引号注入（summary 来自调用方） | notify.ps1 统一转义责任；V1 入口不做内容审查 |
| symlink 部署漂移（仓库移动后链接失效） | README 记录重链方法；验收含「改动入口脚本 → 行为随变」传播性检查 |
| 双表漂移（Windows/Linux 映射各自演化） | 每平台单一权威映射位置（§5.1 职责表）；跨平台一致性靠事件集合契约（四事件名单固定） |
| 通知失败污染主链 | §6.1 两项硬性断言（隔离测试 + 契约测试） |

---

## Review Log

| Reviewer | Decision | Date |
|---|---|---|
| User (AI Maintainer operator) | **Approved** | 2026-10-23 |
| User (AI Maintainer operator) | **Approved（范围修订：触发接入纳入 + T3 Spec 裁定，路径乙）** | 2026-10-23 |

> **评审依据（§1.2.2 三判据，AI 立案摘要呈报、用户裁定）**：①出处——BurntToast
> （GitHub，MIT）/ freedesktop《Desktop Notifications Specification》/ Microsoft
> 《about_Profiles》官方资料，采纳与不采纳实践区分明确；②取舍——现有脚本收编 +
> 跨平台薄适配器，拒绝 Python 统一运行时、通知中心、自动安装、Profile 专属入口，
> 符合轻量/稳定/最小依赖；③映射——统一接口、平台实现、三态退出码、硬性语义断言
> 与明确非目标均有设计落点。**证据边界**：裁定基于立案摘要呈报，用户未逐行核验
> `15fa395` 提案全文（已补交原文供审查）。
>
> **批准边界（四项，首次评审）**：
> 1. 首任务卡只将机器本地 `notify.ps1` **原样收编**入仓，不借机重构。
> 2. 后续契约调整作为独立、可评审的变更。
> 3. 两项硬性验收必须由**测试**验证（调用方隔离 + 契约测试），非文档声明：
>    通知失败不覆盖业务退出码、不改变 Gate `completed / not-satisfied / undetermined`
>    判定；`agent.idle` 永不等于 `task.completed`。
> 4. 不接入工作流，不修改 Gate Evaluator，不增加历史、重试、按钮或常驻服务。
>
> **评审补充语义（已入 §5.2）**：exit `0` 只表示通知后端成功提交，不保证用户已
> 看到通知。

> **范围修订 + 触发接入裁定（2026-10-23，第二轮）**：经两轮架构诊断与 P0 三项
> 补充调研（`outputs/maintain/261023-aic-notify-trigger-diagnosis/
> ARCHITECTURE-DIAGNOSIS.md`），裁定：**四way 表第 2 行、路径乙** —— 提示词层
> 通知触发（runtime-base @keep 公共纪律 + runtime-develop 两节点）进入最终实施
> 评审；**不建设 AIC 侧 Hook 框架**（结构性无法观测任务终止：任务在客户端进程
> 执行，AIC 只有交付时代码）；**不立 P104**；**不授权 P102-P3**。
> 范围修订：通知触发接入（develop 先行）**纳入 P103 范围**——原批准边界 4 的
> 「不接入工作流」由提案所有者裁定解除，限于 base 纪律节 + develop 双节点。
> 边界五项：①task.failed 不接入 develop V1（无独立失败终止节点——失败路径
> 收敛为交由用户裁决 = decision.required 语义；禁止由 Gate 失败/执行器异常退出
> 推断任务失败通知）；②不承诺机器级可靠性（漏通知不可检测、非正常退出不保证、
> 提示词纪律 ≠ 强制执行，@keep 不是不可绕过的拦截器）；③P79 冻结、P102-P3
> 继续等待独立授权；④不引入 watcher/poll/daemon、不伪造终止事件；⑤其他
> workflow 逐个审查接入，不一次全覆盖。详见下方 T3 Spec。



## Implementation Record (T1, 2026-10-23 — 收编机器本地脚本)

**状态：完成（原样收编，行为零变更）**

- 交付：`tools/ai-notify/windows/notify.ps1`（51 行 / 1196 字节）——自机器本地
  `%USERPROFILE%\.ai-notify\notify.ps1` 以 base64 保真传输收编，
  sha256 `3be2a73f…c261f03` 收编前后一致（逐字节相同的实证）。
- 内容核对（原样保留，未重构）：`Event` ValidateSet 四事件 + 默认值
  （`AI Coding` / `任务状态更新`）+ 事件→标题映射表 + `New-BTContent
  -ActivationType Background` + catch → stderr + exit 1 + 成功 exit 0 —— 与
  本提案 §4.2/§5.2/§5.3 契约要素吻合；无敏感内容（用户名/凭据扫描 clean）。
- **已知行为缺口（T2 契约调整范围，T1 不修）**：非法事件经 ValidateSet 拒绝 →
  PowerShell 退出码 1，尚未实现契约要求的 exit 2（校验先于后端的三态语义）；
  缺 BurntToast → exit 1 已符合。
- 后续任务卡：T2 = 契约调整（exit 2 语义、参数校验与默认值一致性、
  `ai-notify.cmd` / `bin/ai-notify` / `linux/notify.sh` / README / 自动化冒烟），
  独立评审后实施。

**验证**：sha256 一致；`check.py PASS（2 warning）`；desensitize 扫描 clean。

---

## Implementation Record (T2, 2026-10-23 — 契约调整 + 三平台入口 + 自动化冒烟)

**状态：完成（自动化冒烟通过；真实通知人工验收待执行）**

- 交付（提交 `4e70e50`，7 files / +505-22）：
  - `windows/notify.ps1` 契约调整：$args 位置参数；**参数数量/事件校验先于后端**
    （非法事件 → exit 2，即使 BurntToast 缺失 —— 约束 1）；内容单行化 + 截断
    （project ≤ 100 / summary ≤ 200）；BurntToast 构造不变（T1 行为零回归）。
  - `bin/ai-notify`：readlink -f 解析 symlink 部署；事件校验；后端选择
    （pwsh.exe → notify.ps1 只传 event/project/summary；否则 notify.sh；皆无 →
    exit 1）—— 入口不维护 Windows 标题映射（映射单一来源）。
  - `windows/ai-notify.cmd`：%~dp0 自定位 shim + 逐次 `-ExecutionPolicy Bypass`。
  - `linux/notify.sh`：Linux 家族映射 + notify-send（--urgency=normal --）。
  - `README.md`：契约/事件/退出码/部署（symlink 传播性 + cmd PATH）/卸载/
    ExecutionPolicy 说明/EOL。
  - `.gitattributes`：补 `*.cmd text eol=crlf`（与既有 *.bat 同规；**.ps1 CRLF
    系既有 P23 策略，未改动** —— 收编检出按策略规范化，blob 保持 LF 规范形）。
  - 自动化冒烟 17 用例（`cli/tests/test_ai_notify.py`）。
- **实施期发现（测试立功，已修）**：`\\wsl.localhost\...` UNC 路径属 RemoteSigned
  远程区域，未签名脚本被 ExecutionPolicy 拒绝 → 入口/shim 逐次
  `-ExecutionPolicy Bypass`（仅影响本调用进程，不改机器策略；README 明示
  勿用 Set-ExecutionPolicy 改机器策略）。
- **验证**：定向冒烟 17/17 OK（含隔离 PSModulePath 缺 BurntToast → exit 1、
  非法事件优先 exit 2、Linux stub 成功 0/失败 1/参数转发、双平台映射完整性
  agent.idle ≠ task.completed、调用方业务退出码隔离、Gate 零交互源级契约）；
  全量 **1395 OK**（+17）；check.py PASS(2w)；repo-lint 0/0/199 基线。
- **待人工验收（§6.2）**：Windows Toast 实际显示 + 点击不开新终端；WSL 实际
  调通 Windows 通知；Linux 桌面通知实际显示；纯 Windows shim 实际执行。

**后续阶段待办（各自独立授权）**：P2（运行事件契约，先契约后接线）→ P3（采集落地）→
P4（`aic resume` 原型）→ P5（负例集）；P72 清单最小扩展为独立小项（§5.6）。

---

## 最终验收裁定（2026-10-23，用户）

**状态：Implemented（P103 → Implemented，允许落库）**

**裁定记录**：七项人工验收全部通过（部署前置 / 三场景 / 通知交互 / 跨环境 /
证据归档，见上方 §6.2 验收执行记录）+ T3 实施、自动化测试与门禁通过 →
P103 满足整体交付收口条件，Status → **Implemented**。

**Implemented 语义限定（收口要求）**：
1. 仅表示 P103 当前批准范围已实施并验收通过；**不代表**漏通知已能被机器检测，
   **不代表**实现了通用生命周期 Hook。
2. 既定限制保留：`task.failed` 在 develop V1 不接入；漏通知不可检测；通知触发
   依赖 Agent 遵循提示词纪律（@keep 非机器强制）。
3. 不顺带修改 P102、P79 或推送提交。

**裁定边界**：P79 继续冻结；P102-P3 继续待授权；P102-P2–P5 继续阻断；
生命周期架构提案（hook 能力）独立推进，不作为 P103 后续实施依赖；Git 推送
仍需单独授权。

---

## T3 Spec（通知触发接入，最终实施评审稿 —— 裁定 B：本 Spec 审查通过后再授权实施）

> 范围（裁定）：双层提示词机制，**@keep 是提示词注入约定，不是不可绕过的执行拦截器**
> —— 本 Spec 全程不声称机器强制。事件语义唯一正本 = `tools/ai-notify/README.md`。

### T3.1 runtime-base.md 追加公共纪律节（文件末尾，3 行，逐字）

```
Notifications (P103): when this runtime marks a notification point, run the exact `ai-notify` command given there — after the node's obligations are met, at most once per task per event. <!-- @keep -->
Contract single source: `tools/ai-notify/README.md` (events, exit codes, isolation rules); notifications are isolated side-effects — a notification failure or non-zero exit must never change the task's exit code, the Completion Report, or any Gate outcome; continue the workflow regardless. <!-- @keep -->
`agent.idle` is a client lifecycle event, never used inside AIC runtimes; do not map notifications to Gate verdicts or claim machine-verified completion; missing a notification is a known, accepted limitation (non-mandatory trigger). <!-- @keep -->
```

- 不复制事件→标题映射（标题权威在 notify.ps1 / notify.sh）；不复制退出码细则。
- 每行带 `<!-- @keep -->`（骨架注入为行粒度，prompt_builder.py:727-731）。

### T3.2 runtime-develop.md 两节点（逐字，均带 @keep）

- **decision.required（唯一节点）**：紧跟 Phase 2 计划确认行（:159）之后追加：

```
Notification point (decision.required): before waiting for the user, run `ai-notify decision.required "<change-id>" "development plan awaiting confirmation"`. <!-- @keep -->
```

- **task.completed（唯一节点）**：Phase 4「Return Completion Report.」之前插入：

```
Notification point (task.completed): after the Completion Report is generated, run `ai-notify task.completed "<change-id>" "<one-line change summary>"`. <!-- @keep -->
```

- **task.failed：明确不接入（裁定 ①）**：develop 无独立失败终止节点（失败路径
  收敛为交由用户裁决 = decision.required 语义；Blocked 为 reply 四态之一）。
  不添加任何 task.failed 指令；**禁止**由 Gate failed/blocked、执行器异常退出或
  会话中止推断任务失败通知。覆盖缺口登记于本节，随其他 workflow 接入评审再议。
- **V1 未接入的暂停点（如实登记）**：Plan Gate 分支暂停（:113）、Contradiction
  Stop（:141）、Post-Implementation Confirmation（:332）——同任务多暂停与
  at-most-once 冲突，V1 以唯一节点规避；多路径需求出现时重新评估去重机制
  （裁定：不得默认提示词提供强制幂等）。

### T3.3 tools/ai-notify/README.md 追加「AIC 集成」节

只说明调用方式、部署前提（symlink）与失败隔离约定；事件语义**引用**本提案
§5.2 与 README 既有契约，不重新定义。

### T3.4 测试设计（cli/tests/test_p103_notify_trigger.py，新文件）

1. **注入机制端到端**：PromptBuilder 构造 develop prompt → 断言包含 base 纪律
   3 行 + 两节点命令（证明 @keep 注入真实生效，而非源文件 grep）；
2. **结构断言**：base 恰 3 行纪律（@keep 标记）、develop 恰 2 节点（@keep 标记）；
3. **task.failed 缺席断言**：两模板无任何 task.failed 通知指令；
4. **语义单一来源断言**：base 引用 `tools/ai-notify/README.md`，且不含事件→
   标题文案（不复制契约）；
5. **不回归**：既有 test_ai_notify 17 用例与全量套件通过；golden 提示词
   （develop/code-review 等 6 份含 base 内容）将变化 → `tools/prompt-golden.py
   --update` 再生成 + 人工审阅 diff；prompt-metrics 复核前缀稳定 16/16。

### T3.5 部署前置与已知残余

- **部署前置**：`~/.local/bin/ai-notify` symlink（Agent 调用前提；未部署则节点
  指令执行失败 → 按纪律静默继续）；部署与传播性检查纳入人工验收。
- **已知残余（裁定 ②，不宣称解决）**：漏通知不可检测；task.failed 无覆盖；
  非正常退出无通知；@keep 可被忽略（非强制）。
- **P79 / P102-P3**：零交互；P3 联动待独立授权。

### T3.6 验收映射（用户三项加强条件 → 本 Spec 落点）

| 加强条件 | 落点 |
|---|---|
| base 只加通用纪律且 @keep 保护进入最终 prompt | T3.1 + T3.4-1 注入测试 |
| develop 三类节点 + task.failed 明确排除 | T3.2 + T3.4-2/3 |
| README 只说明调用部署、引用语义正本 | T3.3 |
| 测试覆盖事件↔节点映射、@keep 注入、隔离纪律未删 | T3.4-1/2/4 |
| 人工 E2E 三场景 | 确认暂停通知 / 完成通知 / 通知失败任务照常（部署后执行） |

### T3.7 Implementation Task Card（2026-10-23 —— **待授权**，本卡 = 授权评审对象）

> 裁定状态：T3 Spec 边界审查**通过**；本卡按 T3.1-T3.6 准备，纳入三项锁定细节。
> **仓库修改与 golden 再生成尚未授权** —— 本卡批准后一次授权内执行。

**锁定细节落位**：

1. **at-most-once 保证范围**：base 纪律第 1 行措辞调整为
   "at most once per task per event（by node uniqueness and agent discipline —
   **not a machine-enforced idempotency guarantee**）"；测试断言同步使用该表述，
   不宣称机器级幂等。
2. **三个未接入暂停点**：`:113`（Plan Gate 分支）/ `:141`（Contradiction Stop）/
   `:332`（Post-Implementation Confirmation）在 README AIC 节与本卡登记为
   **V1 覆盖缺口**（未接入 decision.required）；develop 模板本体不加注释
   （避免骨架噪音）。
3. **失败隔离验证边界**：测试为**行为级** —— ①调用方业务退出码不被通知退出码
   覆盖（既有用例保留）；②通知失败后**正常收尾路径继续执行**（新增断言：
   notify 失败后调用方仍完成收尾动作）；③Gate 零交互源级契约（既有）。不以
   README 文本检查替代运行时行为验证。

**执行步骤（授权后顺序执行）**：

| # | 动作 | 文件 |
|---|---|---|
| 1 | 追加 base 纪律 3 行（T3.1 逐字文本，第 1 行按锁定细节 1 调整）至文件末尾 | `templates/runtime/runtime-base.md` |
| 2 | 插入两节点指令（T3.2 逐字文本）：Phase 2 确认行后 + Phase 4 Return 前 | `templates/runtime/runtime-develop.md` |
| 3 | 追加「AIC 集成」节（调用/部署/失败隔离约定 + 覆盖缺口登记 = 锁定细节 2） | `tools/ai-notify/README.md` |
| 4 | 新增注入端到端 + 结构 + 缺席 + 语义正本 + 行为隔离用例（T3.4 设计） | `cli/tests/test_p103_notify_trigger.py` |
| 5 | 定向测试 → `tools/prompt-golden.py --update`（与代码改动同 commit）→ **人工审阅 golden diff 仅含预期 base 内容变化** → 全量套件 + check.py + proposal-audit | — |
| 6 | 单 commit 提交（含 golden 再生成理由）→ 汇报 → **§6.2 三场景人工 E2E** 交用户执行 | — |

**验收**：T3.6 映射逐项 + golden diff 人工审阅 + 全量/门禁绿 + 注入测试证明
@keep 纪律进入最终 develop prompt。**边界**：P79 冻结 / P102-P3 待授权 /
不接其他 runtime / 不建 hook。

**授权请求**：本卡批准即授权上述 6 步执行（含仓库修改与 golden 再生成）。

---

## Implementation Record (T3, 2026-10-23 — 通知触发接入)

**状态：完成（六步全执行；自动化验收通过；三场景人工 E2E 待用户执行）**

- 交付（提交 `7bbeae5`，8 files / +206-2）：
  - runtime-base.md：+@keep 通知纪律 3 行（第 1 行含锁定细节 1 的非幂等
    限定措辞）；
  - runtime-develop.md：两节点（Phase 2 计划确认等待前 → decision.required；
    Phase 4 完成宣告后 → task.completed）；
  - tools/ai-notify/README.md：+AIC 集成节（触发节点 / 覆盖缺口登记 =
    锁定细节 2 / 失败隔离 / 语义正本引用 / 部署前提）；
  - cli/tests/test_p103_notify_trigger.py：11 用例（PromptBuilder 注入
    端到端 + 结构 + task.failed 缺席 + 语义单一来源 + 行为级隔离 =
    锁定细节 3-②）；
  - golden：develop/code-review/prepare 再生成；scan/trace/propose 零变化
    （不 extend base）。
- **T3.7 六步执行核对**：①base ✅ ②develop ✅ ③README ✅ ④测试 ✅
  ⑤定向→golden --update→diff 人工审阅（仅预期：3×base 纪律行 + develop
  两节点行；scan/trace/propose 零变化）→ 全量+门禁 ✅ ⑥单 commit ✅。
- **连带调整（如实披露）**：test_services 骨架体积上限 8000 → 9000
  （release prompt 8704——base 纪律 +~0.7K/任务 prompt 为裁定批准内容，
  非漂移；注释注明）。语料级成本：prompt-metrics 总量 167.4K → 179.8K
  chars（≈ +3.1K tok/run 全语料；单任务 ≈ +175 tok）。
- **验证**：全量 **1406 OK**（+11）；check.py PASS(2w)；prompt-golden
  6/6 一致；prompt-metrics 前缀稳定 16/16；proposal-audit 0 error。

**待人工验收（§6.2 三场景，用户执行）**：

1. 决策暂停通知：develop 任务跑到 Phase 2 计划确认 → 收到 decision.required；
2. 完成通知：Phase 4 完成宣告 → 收到 task.completed；
3. 通知失败不影响收尾：通知不可用环境（如未部署 symlink）下任务照常收尾。
   前置：部署 `~/.local/bin/ai-notify` symlink（README 部署节）。

### §6.2 人工验收执行记录（2026-10-23，AI 执行触发 + 用户观察确认）

| 验收项 | 执行证据（exit code / 文件） | 待用户确认 |
|---|---|---|
| 部署前置 | symlink `~/.local/bin/ai-notify` → 仓库入口（readlink -f 一致）；经 symlink 内容与仓库文件 **IDENTICAL**；`which` 命中；无参 → 2、非法事件 → 2 | — |
| 场景一 decision.required | `ai-notify decision.required "202610-demo-change" "development plan awaiting confirmation"` → **exit 0**（develop Phase 2 节点同款命令） | ✅ 用户确认 Toast 显示 |
| 场景二 task.completed | `ai-notify task.completed "202610-demo-change" "P103-T3 manual acceptance"` → **exit 0**（Phase 4 节点同款命令） | ✅ 用户确认 Toast 显示 |
| 场景三 通知不可用任务照常 | 隔离 PATH（无后端）+ 收尾脚本 → **exit 0**，tail.txt = step-business + step-completion（收尾未被打断） | — |
| 通知交互 | Toast 已触发（场景一/二） | ✅ 用户确认：Toast 显示；**点击未打开新终端**（首轮问卷表述误解已澄清） |
| 跨环境 WSL | 场景一/二即 WSL 调用 | — |
| 跨环境 纯 Windows shim | `cmd.exe /c <UNC>\ai-notify.cmd`：非法事件 → **exit 2**（stderr "unknown event (legal: …)"）；`agent.idle` → **exit 0** | ✅ 用户确认 Toast 显示（AI 会话空闲） |
| 证据归档 | /tmp/opencode/shim-invalid.out、shim-idle.out、winpath.txt；本记录 + 诊断日志 | — |

**过程取证修正（如实记录）**：首轮 shim 测试因 zsh echo 转义吃掉 UNC 路径反斜杠
（`\a`/`\t`/`\f`）+ 管道污染退出码 → 证据不可信 → 改文件重定向重取（上述 clean 证据）。

**点击行为确认（2026-10-23，用户复点 + 澄清）**：标题 ✓（等待人工决策）；**点击后
未打开新终端窗口 ✓**（Background 激活符合设计）。首轮问卷"点击✗"系表述误解
（用户将 ✗ 选项理解为「窗口可正常关闭」），非实际缺陷 —— 撤回误记，验收通过。
