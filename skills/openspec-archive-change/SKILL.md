---
name: openspec-archive-change
description: 归档实验性工作流中已完成的变更。当用户想要在实现完成后最终确定并归档变更时使用。
license: MIT
compatibility: 需要 openspec-cn CLI。
metadata:
  author: openspec
  version: "1.0"
  generatedBy: "1.3.1"
produces: report
artifact_target: project
---

归档实验性工作流中已完成的变更。

**输入**：可选指定变更名称。如果省略，检查是否可以从对话上下文中推断。如果模糊或不明确，你**必须**提示获取可用变更。

**步骤**

1. **如果没有提供变更名称，提示选择**

   运行 `openspec-cn list --json` 获取可用变更。使用 **AskUserQuestion tool** 让用户选择。

   仅显示活动变更（未归档的）。
   如果可用，包括每个变更使用的 Schema。

   **重要提示**：不要猜测或自动选择变更。始终让用户选择。

2. **检查产出物完成状态**

   运行 `openspec-cn status --change "<name>" --json` 检查产出物完成情况。

   解析 JSON 以了解：
   - `schemaName`：正在使用的工作流 Schema
   - `artifacts`：产出物列表及其状态（`done` 或其他状态值）

   **如果有任何产出物不是 `done`：**
   - 显示列出未完成产出物的警告
   - 使用 **AskUserQuestion tool** 确认用户是否要继续
   - 如果用户确认，则继续

3. **检查任务完成状态**

   阅读任务文件（通常是 `tasks.md`）以检查未完成的任务。

   统计标记为 `- [ ]`（未完成）与 `- [x]`（已完成）的任务。

   **如果发现未完成的任务：**
   - 显示警告，显示未完成任务的数量
   - 使用 **AskUserQuestion tool** 确认用户是否要继续
   - 如果用户确认，则继续

   **如果没有任务文件存在：** 继续，无需任务相关警告。

4. **评估增量规范同步状态**

   检查 `openspec/changes/<name>/specs/` 中的增量规范。如果不存在，则在没有同步提示的情况下继续。

   **如果存在增量规范：**
   - 将每个增量规范与其在 `openspec/specs/<capability>/spec.md` 对应的各主规范进行比较
   - 确定将应用哪些更改（添加、修改、移除、重命名）
   - 在提示前显示综合摘要

   **提示选项：**
   - 如果需要更改："立即同步（推荐）"、"归档而不同步"
   - 如果已同步："立即归档"、"仍然同步"、"取消"

   如果用户选择同步，使用 Task tool（subagent_type: "general-purpose", prompt: "Use Skill tool to invoke openspec-sync-specs for change '<name>'. Delta spec analysis: <include the analyzed delta spec summary>"）。无论选择如何，都继续归档。

5. **执行归档（用 CLI，不用 `mv`）**

   在含 `openspec/` 的目录（workspace 根）运行：

   ```bash
   openspec-cn archive "<name>" -y --json
   ```

   CLI 自己建 `openspec/changes/archive/YYYY-MM-DD-<name>/`，并把 delta 合并进
   `openspec/specs/<capability>/spec.md`（主 spec 的唯一合法合并路径；主 spec 不存在时
   自动新建并写 `## Purpose TBD` 占位，归档后需补）。解析返回 JSON 的 `archivedAs` /
   `specsUpdated` 等字段回报。

   - 用户选「归档而不同步」→ 加 `--skip-specs`（不合并主 spec）
   - 归档目标已存在 → CLI 报错：换日期或先处理已存在归档
   - `--no-validate` 只在用户明确要求时使用（默认先 validate）

   > 注：上游已把 CLI 的确定性 spec 合并标为 maintenance mode
   > （Fission-AI/OpenSpec#2033）；flag/行为变化时以 `openspec-cn archive --help` 为准。

6. **显示摘要**

   显示归档完成摘要，包括：
   - 变更名称
   - 使用的 Schema
   - 归档位置
   - 规范是否已同步（如果适用）
   - 关于任何警告的说明（未完成的产出物/任务）

**成功时的输出**

```
## 归档完成

**变更：** <change-name>
**Schema：** <schema-name>
**归档至：** openspec/changes/archive/YYYY-MM-DD-<name>/
**规范：** ✓ 已同步到主规范（或 "无增量规范" 或 "同步已跳过"）

所有产出物已完成。所有任务已完成。
```

**防护措施**
- 如果未提供变更，始终提示选择
- 使用产出物图（openspec-cn status --json）进行完成度检查
- 不要在警告时阻止归档 - 只需告知并确认
- 归档用 `openspec-cn archive`（不用 `mv`），delta → 主 spec 的合并由 CLI 完成
- `openspec-sync-specs` 只作辅助（CLI 已合并时跳过）
- 如果存在增量规格说明，始终运行同步评估并在提示前显示综合摘要
