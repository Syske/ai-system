# AI Notify — 跨平台任务通知（P103 / V1）

为 AI Workspace 提供统一、轻量的任务通知命令：OpenCode / Pi / AIC Workflow 等调用方
只面对一个命令契约，平台差异（Windows Toast / Linux 桌面通知）留在适配层。

## 接口契约

```
ai-notify <event> [project] [summary]
```

| 参数 | 必需 | 默认 | 含义 |
|---|---|---|---|
| `event` | 是 | — | 标准事件名称 |
| `project` | 否 | `AI Coding` | 项目或会话标识 |
| `summary` | 否 | `任务状态更新` | 简短任务说明 |

### 标准事件

| 事件 | 通知标题 | 语义 |
|---|---|---|
| `task.completed` | AI 任务完成 | 调用方确认任务已完成 |
| `decision.required` | 等待人工决策 | 需要用户确认或提供输入 |
| `task.failed` | AI 任务失败 | 调用方确认任务失败 |
| `agent.idle` | AI 会话空闲 | Agent 暂时空闲（**不等于 task.completed**） |

### 退出码

| 退出码 | 含义 |
|---|---|
| `0` | 通知请求已成功提交（**不保证用户已看到通知**） |
| `1` | 通知后端执行失败或不可用 |
| `2` | 调用参数或事件不合法（**校验先于后端**：后端缺失时非法事件仍返回 2） |

### 语义边界（硬性约束）

- 通知成功 ≠ 任务完成；通知失败 ≠ 任务失败；本接口不判断任务是否满足验收条件。
- 通知失败**不得**覆盖调用方的业务退出码，**不得**改变 Gate 的
  `completed / not-satisfied / undetermined` 判定（调用方必须隔离通知失败）。
- 不输出敏感任务内容、密钥或完整提示词；`summary`/`project` 单行化并截断
  （project ≤ 100 字符、summary ≤ 200 字符，由入口执行）。

## 环境前提（已验证版本）

| 平台 | 依赖 |
|---|---|
| WSL | PowerShell 7（`pwsh.exe` 可自 WSL 调用）+ Windows 侧 BurntToast **1.1.0** |
| 纯 Windows | PowerShell 7（`pwsh` 在 PATH）+ BurntToast 1.1.0 |
| Linux | `notify-send`（libnotify-bin）+ 可用桌面通知会话 |

## 部署

### WSL / Linux

```bash
mkdir -p ~/.local/bin
ln -sfn <仓库实际路径>/ai-system/tools/ai-notify/bin/ai-notify ~/.local/bin/ai-notify
```

- `<仓库实际路径>` 替换为本机实际路径；入口经 `readlink -f` 解析符号链接，
  仓库更新后**无需重装**（传播性验收：改动 `bin/ai-notify` 后行为应随变）。
- 确认 `~/.local/bin` 已在 `PATH` 中（`echo $PATH | grep -F ~/.local/bin`）。
- **执行策略说明**：仓库脚本位于 WSL 文件系统，Windows 侧经
  `\\wsl.localhost\...` UNC 路径访问 —— 该路径属 RemoteSigned 策略的远程区域，
  未签名脚本默认被拒。入口已内置逐次 `-ExecutionPolicy Bypass`（仅影响本调用
  进程，不改机器策略）；**不要**用 `Set-ExecutionPolicy` 改机器策略来"解决"。

### 纯 Windows

将 `<仓库>\ai-system\tools\ai-notify\windows` 加入 PATH（或把 `ai-notify.cmd`
复制到已在 PATH 的目录）。`ai-notify.cmd` 以自身所在目录定位 `notify.ps1`
（`%~dp0`），不依赖当前工作目录、Bash、WSL 或 PowerShell Profile。

## AIC 集成（P103-T3 触发接入）

AIC 工作流的 runtime 模板在**明确的生命周期节点**标注通知点，Agent 在节点处执行
本命令。集成约定：

- **触发节点（develop V1）**：Phase 2 计划确认等待前 → `decision.required`；
  Phase 4 完成宣告后 → `task.completed`。节点为**唯一触发点**（每任务每事件
  至多一次，靠节点唯一性 + Agent 纪律保证，**非机器级幂等**）。
- **覆盖缺口（V1 登记）**：Plan Gate 分支暂停、Contradiction Stop、
  Post-Implementation Confirmation 三个暂停点**未接入** `decision.required`；
  `task.failed` 在 develop **无接入点**（失败路径收敛为交由用户裁决 =
  decision.required 语义）——不得由 Gate 失败、执行器异常退出或会话中止推断
  任务失败通知。
- **失败隔离**：通知失败或非零退出**不得**改变任务退出码、Completion Report
  或任何 Gate 结果——调用后无论结果，继续工作流收尾。
- **事件语义正本**：本 README 上方「接口契约」节（事件/退出码/语义边界）；
  runtime-base 的 @keep 纪律节引用本节，不复制契约。
- **部署前提**：Agent 的 shell 须能解析 `ai-notify`（见上方 WSL/Linux 部署）；
  未部署时节点命令执行失败，按失败隔离约定静默继续。

## 平台行为

| 平台 | 后端 | 事件映射权威 |
|---|---|---|
| WSL | `pwsh.exe` → `windows/notify.ps1`（BurntToast，Background 激活，点击不开新终端） | `notify.ps1` |
| 纯 Windows | `ai-notify.cmd` → 同上 | `notify.ps1` |
| Linux | `linux/notify.sh` → `notify-send` | `notify.sh` |

- 后端缺失语义：BurntToast 缺失 / notify-send 缺失 / 无桌面会话 → exit `1` +
  指引；**不自动安装**任何依赖。
- 后端选择：`pwsh.exe` 可用 → Windows 家族；否则 `notify-send` 可用 → Linux；
  两者皆无 → exit `1`。

## 卸载

删除符号链接（`rm ~/.local/bin/ai-notify`）/ 移除 PATH 条目或 `.cmd` / 删除
`tools/ai-notify/` 目录。工具无常驻进程、无持久化状态。

## 已知边界（V1 不做）

通知中心与历史、交互按钮与点击跳转、跨设备推送、重试/去重/聚合、多用户路由、
macOS。`exit 0` 只表示后端成功提交，不保证用户已看到通知。

## 换行符说明

按仓库既有 `.gitattributes` 换行策略（P23：仓库规范 LF）：`.ps1` / `.cmd` 在
Windows 检出为 CRLF（Windows 原生惯例，PowerShell/cmd 均兼容），bash 脚本保持
LF；仓库内 blob 一律 LF。新增 `*.cmd text eol=crlf`（与既有 `*.bat` 同规）。
本目录脚本无 `goto/label`，行结束符差异不影响行为。
