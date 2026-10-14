# Change Proposal: P85 — 规格校验工具抽象层（配置化 provider + 约束前置校验）

| Field | Value |
|---|---|
| Status | **Proposed** |
| Type | Structural（新增配置 + 适配层 + 改造 1 个脚本 + 8 处文档表述） |
| Author | AI Maintainer |
| Created | 2026-10-13 |
| Reference | P84 实施前置复核时实测发现（见 §1.2）；`reports/proposals/P40-OPENSPEC-CHANGE-NAME-NAMING.md`（约束裁定，2026-08-26 已实施）；`skills/spec-updater/scripts/spec_updater.py` |
| Process | OPERATIONS §12 Change Management |

---

## 1. Problem

### 1.1 硬编码集中但真实

`openspec-cn` 字面量出现在 **1 个 Python 文件的 7 处**（`spec_updater.py`：`_capture(["openspec-cn", ...])` ×4、
`--version` 探测 ×1、提示文本 ×2）与 **8 个文档**（skills 5 / workflows/README / 等）。
换工具需改代码 + 改文档。

### 1.2 工具层约束泄漏进我们的运行路径（实测）

`openspec-cn` 对变更名的约束**按子命令不同**（2026-10-13 在真实项目实测）：

| 子命令 | `202610-…`（数字开头） | 说明 |
|---|---|---|
| `validate` | ✅ 通过 | **不校验命名** |
| `status --change` | ❌ 报错「变更名称必须以字母开头」 | 强制 |
| `instructions <artifact> --change` | ❌ 同上 | 强制 |

即「规范校验」在 `validate` 下可用、在 `status`/`instructions` 下不可用 ——
**同一 provider 内部能力不一致**，且差异只在运行时以错误信息暴露，静态不可查。

### 1.3 P40 合规回归

`P40`（2026-08-26 已实施，方案 A）裁定 `openspec/changes/` 目录名**必须字母开头**，
并要求在 `proposal.md` 头部注明映射。当前 **16 个变更集中 6 个违规**，含正在使用的
`202610-public-security-storage-no-ai-parse-optimization`、`pywechat-live-2608` 的 3 个、
`202609-error-log-reduction`、`202609-rpc_log-graceful_shutdown`、`20260901-cool-test`、
`202610-cool-italent-sync-plus`。

**P40 把规则写进了提案的 Implementation Record，但没有落到任何机器可执行的位置** ——
规则随提案关闭而失去执行载体，半年后新项目重新违反。这与本轮反复出现的
「纪律已声明、无机器强制、于是漂移」同构。

### 1.4 后果

- 任何 schema 驱动能力（`instructions`）在违规项目上**不可用** → P84 的迁移方案被阻断
- 违规只能靠人从工具错误信息里发现；`spec-updater` 的 `validate` 步骤**照样通过**，不报警

---

## 2. Root-Cause

**根因一：领域与工具之间没有 port。** 我们直接以子命令名调用外部二进制，
于是工具的语法差异、命名约束、能力差异全部渗透进调用点。

**根因二：约束的载体选错了。** P40 把命名约定写进提案文档（叙事载体），
而非配置（执行载体）。文档不参与判定，因此无人能违反它「而不被发现」。

**根因三：能力差异不可声明。** `instructions` 是否可用、`schema` 是否实验性，
目前只能靠人知道；换 provider 时更无从判断。

---

## 3.1 外部成熟实践（proposal-policy §1.2）

### 采纳

| 外部做法 | 出处 | 对本提案的意义 |
|---|---|---|
| **Toolchains：工具实例在配置中声明（含 `provides` 标识与 `configuration` 位置），项目只声明需求，由构建工具匹配**；「instead of being stuck with the JDK used to run Maven, all plugins can use the same other JDK instance **without hardcoding absolute paths** and without configuring every plugin」 | Apache Maven Toolchains（`~/.m2/toolchains.xml`；Maven Core / Maven 4 API 文档） | 本提案的骨架：`config/spec-tool.yaml` 声明 provider 的**命令与子命令映射**，消费方只表达「我要 validate/status」，不写工具语法 |
| **「Each toolchain defines its own properties names and semantics」**（provider 特有细节归 provider 自己） | 同上 | provider 的命名约束、能力差异属 provider 配置项，**不进消费方代码** → §3 根因一的直接解法 |
| **「Gradle detects locally installed toolchains. Gradle chooses a toolchain matching the requirements. **If no matching toolchain is found**, Gradle can automatically download a matching one」** | Gradle Toolchains（docs.gradle.org/userguide/toolchains.html） | **能力/工具不可用必须是显式状态**，且可配置替代获取路径 → 我们的 `preflight` 显式失败 + `capabilities` 声明 |
| **Toolchain Resolver Plugins** —— 解析工具链的逻辑本身可插拔 | Gradle Toolchain Resolver Plugins | 长期方向：将来加第二个 provider 无需改适配层 |
| 配置化工具版本管理（`.tool-versions` / toolchain 文件） | 广泛实践（asdf/mise 生态） | 佐证「工具选择属配置、不属代码」在本仓 `config/branch-formats.yaml` 已同构采用 |

### 不采纳

| 不采纳 | 理由（结合本系统实际） |
|---|---|
| 自动下载/供应缺失的工具 | Gradle 的 auto-provisioning 依赖制品库与许可。本仓工具为**人工安装**的外部 CLI；`preflight` 显式失败并给出安装指引即可，不引入供应机制 |
| Toolchain Resolver 插件式的**可插拔解析逻辑** | 本提案只声明**数据**（映射/约束/能力），解析逻辑只有一个实现。现在就做插件框架属投机抽象（Evolution Principle）—— 待真的出现第二个 provider 再评估 |
| 把 `openspec-cn` 的 `schema`（实验性）纳入本提案 | 自标实验性；本提案只把它记为 `capabilities.custom_schema: false`，**不使用** |
| 迁移存量 6 个违规变更集 | 改动面波及 19 张卡 + 16 份完成报告 + review/verify 目录的引用。本提案定为**存量告警**，迁移另议（§5.4） |

### 映射

落在 **配置（`config/spec-tool.yaml`）+ 工具层（`tools/spec-tool.py`）+ 既有脚本（`spec_updater.py`）**。
**不改 Workflow / Runtime / Standards / Skills 分层**，不引入实验能力。
形态与既有 `config/branch-formats.yaml`（分支格式预设）同构 —— 同一模式第二次使用。

---

## 3. Options

| 选项 | 内容 | 评价 |
|---|---|---|
| **A（推荐）** | 配置化 provider + 适配层 + `preflight` 约束前置（存量告警 / 新变更阻断） | 修根因；provider 可换；P40 约束获得执行载体 |
| B | 只加门禁（检查变更集命名），不抽象工具 | P40 获得执行载体，但换工具仍需改代码；能力差异仍不可声明 |
| C | 只写 wrapper 脚本，不做配置 | 换工具仍需改 wrapper；约束无法按 provider 声明 |
| D | 自建 spec 工具 | 与 OpenSpec 重复；违背 `rfc/ADR-0001` 已定的集成方向 |

---

## 4. Recommendation

**采纳 A。B/C 各缺一半（一个只补门禁、一个只补包装），D 与既有 ADR 相悖。**

1. **B 不够**：本提案的起因是 §1.1 硬编码 + §1.2 能力不一致；只加门禁不动依赖形态，
   下次换工具仍要改 7 处代码。
2. **C 不够**：wrapper 若不含配置，provider 差异仍写死在 wrapper 内 —— 只是把硬编码挪了位置。
3. **D 与 ADR-0001 相悖**：我们已裁定集成 OpenSpec，自建重复工具是逆向。
4. **A 的成本可控**：实测依赖面 = 1 个 py 文件 + 8 个文档；不碰分层，风险低。
5. **A 顺带解掉 P84 的阻断**：schema 驱动能力需 `instructions`；能力由 `capabilities` 声明后，
   「当前 provider 不支持」是**可声明的事实**而非隐式假设。

---

## 5. Proposed Changes

### 5.1 `config/spec-tool.yaml`（新增，**仓库级**）

**位置裁定（2026-10-13）**：放**仓库级** `config/spec-tool.yaml`，**不进** `config/environments/`。
依据：spec 工具的选择与操作语法是**项目事实**（全机器同一份），而
`config/environments/`（`.gitignore` 第 22 行排除，仓内仅有 `.template`）承载的是
**机器事实**（`workspace:` / `build:` / `bugfix:` / `layers:` 全为路径与环境事实）。
现有同类先例均为仓库级：`branch-formats.yaml`（分支格式预设）、`providers.yaml`（agent 提供者）、
`protected-paths.yaml`、`comment-lint.yaml`。

**不做按机器 override 层**：目前只有一个 provider，override 属投机抽象
（Evolution Principle）。若将来真出现第二 provider 且需按机器区分，
届时加**可选覆盖字段**，不把整个配置搬进 `environments`。


```yaml
provider: openspec

providers:
  openspec:
    command: openspec-cn
    operations:
      validate:     ["validate", "{change}"]
      status:       ["status", "--change", "{change}", "--json"]
      instructions: ["instructions", "{artifact}", "--change", "{change}"]
      show:         ["show", "{change}", "--json", "--deltas-only"]
      new_change:   ["new", "change", "{name}"]
      list:         ["list"]
    constraints:
      change_name_pattern: "^[A-Za-z]"
      reason: "变更名须以字母开头（P40，2026-08-26 裁定）"
    capabilities:
      validate: true
      status: true
      instructions: true
      show: true
      new_change: true
      custom_schema: false          # openspec-cn schema 自标实验性
    notes:
      validate: "实测不校验命名约束；status/instructions 强制"
```

### 5.2 `tools/spec-tool.py`（新增适配层）

稳定接口：`validate(change)` · `status(change)` · `instructions(artifact, change)` ·
`show(change)` · `new_change(name)` · `list_changes()` · **`preflight(change)`** · `capability(name)`

**硬规则**：provider 不可用 / 操作未声明 / 能力为 false 而被调用 → **显式非零退出**，
**绝不回落**到默认命令（今天 `path-audit` 静默忽略 `--repo-root` 的同型教训）。

`preflight` 在**调用工具前**校验 `constraints`，把 §1.2 的运行期报错变成前置判定。

### 5.3 改造 `spec_updater.py`（7 处 → 1 层）

`_capture(["openspec-cn", ...])` ×4 与 `--version` 探测 ×1 改调适配层；2 处提示文本改用 provider 名。

### 5.4 文档表述（8 处）

`openspec-cn` → 「规格校验（provider 见 `config/spec-tool.yaml`）」；命令示例保留为**默认 provider** 的示例。
`propose-openspec` 的 3 处引用随 P84 归档一并处理。

### 5.5 约束判定分级（用户 2026-10-13 裁定）

| 对象 | 违反 `constraints` 时 |
|---|---|
| **新建变更集** | **阻断** + 给出合规命名建议 |
| **存量变更集** | **告警**，不阻断（§5.6 迁移另议） |

存量当前 6 个违规 → 本提案落地后即由**告警可见**，而非继续隐身。

### 5.6 非目标

- 不迁移存量违规变更集（另议）
- 不引入 provider 插件框架
- 不使用 `openspec-cn schema`
- 不改 P84 的归档与 verify 降级范围

---

## 6. Validation Plan

| # | 项 | 判据 |
|---|---|---|
| V1 | 抽象生效 | `grep -rn '"openspec-cn"' cli/ tools/ skills/ --include=*.py`（除 `config/spec-tool.yaml`）**零命中** |
| V2 | 换 provider 生效 | 改配置指向一个假 provider → 适配层调用它并**显式失败**，不回落 openspec-cn |
| V3 | preflight 正确 | 数字开头变更集 → preflight 阻断；字母开头 → 通过；**存量模式仅告警** |
| V4 | 不误报 validate | 对 `202610-…` 跑 `validate` 仍成功（该子命令不校验命名，§1.2 实测事实） |
| V5 | 能力声明 | 调用 `capabilities.custom_schema` → 显式不可用，不尝试执行 |
| V6 | Failure-Proof | 把适配层改成「找不到配置就默认 openspec-cn」→ V2 必须失败 |

---

## 7. Risks

| # | 风险 | 缓解 |
|---|---|---|
| R1 | 抽象层成为空壳（只有一层转发，无实际价值） | V2/V5 必须证明它改变了行为（换 provider 生效、能力不可用可见），而非仅重命名 |
| R2 | 配置与实际 CLI 语法漂移（工具升级） | 适配层对每个 operation 做**存在性自检**（`--version` / 首次调用即报），失败显式 |
| R3 | 存量告警变成噪声而被忽略 | 告警文案带**处置建议**（改名方案）；纳入 `check.py` 但 WARN 级，与 P81/P83 分级一致 |
| R4 | 有人直接绕过适配层调用 `openspec-cn` | V1 机械校验 + `repo-lint` 可加规则 |
| R5 | 抽象层与 P84 归档重复劳动 | 归档只删 `propose` 资产，文档表述改造在本提案 §5.4 内，明确分工 |

---

## Review Log

| Reviewer | Decision | Date |
|---|---|---|
| User (AI Maintainer operator) | **Pending** | 2026-10-13 |

**裁定记录**

| 日期 | 裁定 | 说明 |
|---|---|---|
| 2026-10-13 | **§5.5 分级采纳「新建阻断 / 存量告警」** | 用户裁定。存量 6 个只告警不迁移 —— 波及 19 张卡 + 16 份完成报告，迁移另议 |
| 2026-10-13 | **配置落仓库级 `config/spec-tool.yaml`，不做 override 层** | 依据见 §5.1：spec 工具属项目事实而非机器事实；`config/environments/`（gitignore 第 22 行）承载的是路径与环境事实。override 属投机抽象，待真有第二 provider 再加 |