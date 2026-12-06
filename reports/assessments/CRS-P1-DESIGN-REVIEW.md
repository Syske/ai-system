# CRS P1 补充评审报告：成熟方案对标与实施设计冻结

## 评审结论

**结论：继续 CRS，但不应另建一套独立目录引擎。** RFC-0005 的边界仍然合适：CRS 统一发现、解析和报告；现有 SSOT 保持权威；执行和授权留在现有所有者。最合适的实现路径是：**采用方案 B 作为实现底座，保留方案 A 的 CRS 协议与边界，并选择性借鉴方案 C 的身份、协议和职责分离模式。**

AIC 已具备相当多的底层能力：Skill 索引、Workflow 注册检查、Workspace 路径解析、Gate 调用前校验、部分工具 JSON 合约，以及大量针对它们的回归测试。真正缺失的是跨来源统一的身份/来源 envelope、Resource 运行状态模型，以及一致的 JSON 查询入口。`cli/main.py` 不是 JSON CLI；现存 JSON 输出是不同工具各自实现的。因此不应声称 AIC 已有通用 CRS，也不应再造一套 Skill/Gate/路径解析逻辑。

P1-A 可以先行独立交付，P1-B 随后复用同一协议和状态/evidence 公共模型。进入代码实施前，仍需冻结稳定 CRS ID 在无原生 ID 来源中的持久化归属、JSON verdict 混合状态优先级，以及 C7/C8 的外部所有者。特别是 **C8 不能由 CRS 单独关闭**：CRS 可以拒绝未知 Gate Set，但旧 `gate-runner.py` 的直接调用仍存在静默 pass 路径。

## 1. 范围与前置核对

- [RFC-0005 v0.2.2](../../rfc/RFC-0005-capability-resource-system.md) 的状态为 **Accepted**。RFC 索引 [rfc/README.md](../../rfc/README.md) 中只有一条 RFC-0005 登记，状态和版本一致。
- P0 证据来自 [MAINTENANCE-2026-11-13.md](../maintenance/MAINTENANCE-2026-11-13.md)，包含 C1–C10。P0 报告说明这 10 项是代表案例，不是全体失败的分母。
- 上一轮 P1 实施准备评审报告存在于本会话对话中；在指定 maintenance 目录未找到独立报告文件。此次按用户指定位置创建本补充报告，不创建替代版的旧报告。
- 内部实现检查由定向读取报告及引用的 Registry、Index、Resolver、Gate、CLI 和对应测试完成；未做全仓扫描，未运行测试或真实工具。

### P0 案例在本轮冻结设计中的定位

| P0 | 本轮设计处理 | 判断/限制 |
|---|---|---|
| C1、C2：不存在的 Skill 引用 | 复用 `skill_index` 精确发现；对显式输入引用解析，未匹配就返回明确 `not_found`/`invalid_reference`。 | CRS 不创建缺失 Skill、不替 Runtime 改引用，也不自动选相似名称。 |
| C3：旧目录布局误报 | P1 不做历史目录全量扫描；历史状态须标为历史证据。 | P0 报告称原问题已修订，广泛生命周期/漂移审计暂缓。 |
| C4：`aic check` 不存在 | 复用已存在的脚本接口元数据，显示 `python3 tools/check.py --scope ...`。 | 不自动将 `aic check` 映射成该脚本；不执行脚本。 |
| C5：Workspace 路径锚点误读 | 复用现有 `environment.paths()`/`resolve_environment()`，Resource 结果补充锚点和存在性观察。 | 路径声明和路径存在是不同事实。 |
| C6：声明目录缺失 | 声明可成功解析，同时报告目标 `confirmed_absent`；Availability 根据明确的必需条件结论判断。 | 原案例目前不可直接重现，验收使用 fixture。 |
| C7：调用方误读输出字段 | 明确展示来源和 `schema_status`；未有正式 schema 时为 `undocumented`，要求合约验证时不能报告通过。 | CRS 不能替工具 owner 发布 schema，也不能约束任意消费者代码。 |
| C8：未知 Gate Set 静默 pass | 复用既有 Gate registry 与调用前验证方式；CRS 查询未登记 ID 必须明确失败关闭。 | 直接调用旧 `gate-runner.py` 的旁路仍待 Gate 执行器/合约 owner 处置。 |
| C9、C10：存在、可读、注入混淆 | Resource 各状态分别表示，附来源、观察方式和时间；没有可信 Runtime 证据不返回 `confirmed_loaded`。 | P1 不接 DSH/Pi，不声称解决运行端自动注入。 |

## 2. AIC 内部实现复用清单

依据实现检查（不是按文件名推断），可复用能力如下。

### 可直接复用

| 现有能力 | 证据与可复用职责 | CRS 处理方式 |
|---|---|---|
| Skill 枚举 | `tools/skill_index.py::skill_dirs()` 发现带 `SKILL.md`/`skill.md` 的 leaf Skill；已有 `cli/tests/test_skills_contracts.py` 等测试目录和容器语义。 | 调用此枚举作为 Skill 库存来源，不实现第二个扫描算法。它目前主要给路径；CRS 若需要 frontmatter/入口详情，薄扩展返回结构化 entry。 |
| Workflow 注册完整性 | `tools/checks/workflow.py::check_registry()` 检查 registry 格式、binding/runtime 目标存在和若干一致性；相关测试在 `cli/tests/test_checks_workflow_registry.py`。 | 复用已有校验结果或其底层解析，不复制第二套 `## Outputs` 解析。 |
| Workspace/环境解析 | `cli/services/environment.py::paths()`、`resolve_environment()`、路径归一化和安装根检测；`cli/tests/test_environment_paths.py` 等使用隔离临时根验证。 | 复用路径基准和配置合并规则。它返回路径但不证明目标存在，CRS 另加显式、带证据的 stat/read 状态。 |
| Repository reference | `cli/services/repo_target.py` 有严格的 reference 形态解析；`tools/repo-ensure.py` 提供 repository metadata validate。 | 首批只需要 workspace/project path 部分；Repository 能力后续扩展时复用。 |
| Gate Set 调用前校验 | `cli/services/machine_calls.py::_validate_gate_set` 在 spawn 前拒绝空/未知/非法 Gate Set；`tools/gate-invoke.py` 提供对应拒绝 envelope。相关测试有 `test_machine_calls.py`、`test_gate_invoke.py`。 | 复用作为当前“规范调用路径”事实来源和行为模式；CRS 只解析/报告，不调用 Gate。 |
| Gate 结果合约 | `tools/gate-runner.py` 校验冻结的 Result key 和枚举，`tools/format-check.py` 输出相同约定的 JSON；`test_gate_runner_faults.py` 有 fault/contract 用例。 | 对这个已存在的 Gate 子域引用现有契约，不再定义替代字段集。此契约不能泛化为所有工具的合约。 |
| 基础 checker | `tools/checks/base.py` 有 YAML 读取错误哨兵及 `Checker` 的 error/warn/skip 结果类别。 | 可沿用概念或函数；不得将 `skip` 混成 PASS。 |

### 需要轻量适配

- **Skill inventory 记录：**`skill_index` 返回路径，不是完整 CRS entity。增加一个只读转换层，把 canonical name/entrypoint/source path/显式别名映射到统一 envelope；不要复制 Skill 正文。
- **Gate registry：**`config/main-chain-capabilities.yaml` 由多个现有 reader 读取。CRS 应选一个既有解析接口或小型只读 accessor，避免第四份独立 YAML 解释；source reference 仍回指该配置。
- **Workflow binding：**`tools/checks/workflow.py::discover()` 能发现名目，但 CRS list/inspect 还需提供 binding path 和 provenance。应扩展其结果而不是新增一个通用 Workflow catalog。
- **工具入口：**`tools/check.py` 有 argparse/help/README 信息但无 JSON output contract；`tools/format-check.py` 有自己的 `--json` 输出约定。为少量工具维护显式来源映射，未知字段不推测。
- **JSON writer：**`format-check.py::finish()` 可参考 stdout/stderr 分流与单对象 JSON 输出；不要把它未经审核地提取成共享 writer，因为 Gate Runner 对 exact result keys 有现有约束。

### 明确缺失

- `cli/main.py` 当前是扁平 argparse 分发，无通用 JSON envelope、统一错误码/退出码约定；其部分失败以 stdout 中文文本或异常呈现。因此独立 CRS JSON CLI 确有缺口，但必须作为一次性 CLI，而非常驻服务。
- 没有通用 `reference validate` 命令。现有检查是 domain-specific：Workflow registry、Phase contract、path audit、workflow command audit 等。
- 没有稳定 CRS ID/别名映射层，也没有实体身份冲突策略。
- `config/skill-groups.yaml` 没有 validator；一些 group 成员可能被 `skill_launcher` 静默丢弃。`main_chain_caps.external_capabilities()` 对声明 path 也未做存在性校验。
- 没有通用 Resource 状态及其 observation/evidence envelope；现有 `environment.paths()` 不检查实际存在性。
- 没有 JSON golden/fixture 用来跨工具保护统一 CLI 协议。现有 goldens 主要是 rendered prompts；但已有大量组件级负例测试，可复用其临时目录和 fault injection 写法。

### 不应重复实现

- 不重写 `tools/skill_index.py`、`cli/services/environment.py`、`machine_calls._validate_gate_set`、Gate Result validator、repo-target 解析。
- 不再实现第三个 Workflow `## Outputs` 解析器（现有 workflow checker 与 phase-contract 已各有一个）。
- 不新增第二份全局 YAML loader、第二个 workflow route table 或一份可编辑 CRS Registry。
- 不创建模糊/“closest match”别名；未知引用要明确失败，候选只能是诊断。
- 不将独立工具输出字段组合成一个假定的全局 JSON schema。

**额外注意：**内部代码中另有 `phase-contract` 自己的 C1–C8 编号，与本任务所指 P0 报告 C1–C10 无关。测试名、报告和追踪矩阵应写成 `P0-C8` 与 `phase-contract-C8` 等，避免编号碰撞。

## 3. 外部成熟方案对标

外部结论基于官方规范/文档，不安装工具、不克隆仓库。MCP 使用官方带日期规范版本；Backstage 在线文档为 unpinned upstream/master 页面，不能声称核对了某个发布版本。

| 方案 / 官方证据 | 实际机制 | 可借鉴 | 不适合直接引入 AIC 的部分 | 复杂度判断 |
|---|---|---|---|---|
| **MCP，2026-07-28 Specification**：[Tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools)、[Resources](https://modelcontextprotocol.io/specification/2026-07-28/server/resources) | Tools 使用 `tools/list` 发现、`tools/call` 调用；Resource 使用 URI 标识、`resources/list` 发现、`resources/read` 读取。Server 声明 capabilities；list 可受请求授权影响。Tool 的 `inputSchema` 是 JSON Schema，输出可选 `outputSchema`。规范把输入验证、访问控制和限流责任放在 Server；敏感操作确认/调用控制也涉及 Client。 | **适配** list/inspect/read 与 call/execute 分离；显式声明资源来源/URI；工具 schema 仅在确有权威 schema 时声明；把 Server 可见性与 Client/Runtime 加载事实区分。未来有 MCP 端时可做外部 adapter/projection。 | MCP 是 Runtime 与 Server 之间的互操作协议，`tools/call` 是执行通道；它不是跨 AIC SSOT 的治理目录，也不解决 source authority 与 rename-stable CRS ID。URI 本身是资源定位符，不能作为 rename/location 稳定性的保证。P1 不需要 MCP server 或 SDK。 | 只借字段/职责边界，几乎无运行依赖；完整 MCP Server/Client 增加会话、能力协商、授权与兼容成本，不进 P1。 |
| **Backstage Software Catalog**：[Catalog overview](https://backstage.io/docs/features/software-catalog/)、[external integrations](https://backstage.io/docs/features/software-catalog/external-integrations/)、[entity references](https://github.com/backstage/backstage/blob/master/docs/features/software-catalog/references.md)、[descriptor format](https://github.com/backstage/backstage/blob/master/docs/features/software-catalog/descriptor-format.md)（GitHub master 文档，未固定 commit） | 官方文档把 source-controlled descriptor 当作实体 metadata source of truth；实体引用用 `kind + namespace + name` 三元组，namespace 可有 default。外部来源通过 provider/processor 被持续 ingest 到 catalog DB；可做校验/转换/增量分页。 | **适配**三元组的显式区分（类别、authority/namespace、native key）、引用需完整可解析、source-owned metadata 不在 catalog 中复制；学习 provider/adapter 要保留来源 provenance。 | Backstage identity 的 name 是人类/机器引用名且可删除后复用，文档没有承诺 rename/location 变更时 ID 自动稳定；三元组不能单独解决 CRS stable ID。其 DB、持续 ingest、processors、前端/API 与平台目标超出 AIC 的按需本地只读查询需求。 | 只借 identity decomposition 和 source adapters；引入完整 Catalog 会新增服务/DB、processor 生命周期、插件和运维面，明显高于 P1 所需。 |
| **JSON Schema Draft 2020-12**：[Core](https://json-schema.org/draft/2020-12/json-schema-core.html)、[Validation](https://json-schema.org/draft/2020-12/json-schema-validation.html)（官方 2020-12 草案，validation 文档为 2022-06 Internet-Draft） | 描述并校验 JSON instance 的结构和断言约束；format 可依词汇配置为 annotation/assertion。 | **直接用于** CRS envelope 的结构契约测试/校验；正式 tool schema 存在时由 capability 指向其 owner 和版本。 | JSON Schema 不能证明 path 当前存在、当前调用者有权限、运行时已经加载、也不能证明工具已执行或 check 通过；不能为无 schema 的 `tools/check.py` 推导 schema。 | 适合轻量协议契约。为 CRS envelope 使用标准验证器是低复杂度；新增通用 schema registry 则不需要。RFC v0.2.2 的 P1/P2 对机器 schema 的范围需遵守，CRS 自身 schema 与第三方工具 schema 应分开决策。 |
| **OPA**：[Integration](https://www.openpolicyagent.org/docs/latest/integration)（官网当前文档，版本未由页面固定） | 应用向 OPA 查询 policy decision，再由调用应用解释并执行 enforcement；OPA 提供策略决策，不替应用执行动作。 | **参考职责分离**：CRS discovery/availability 不授予权限，policy/调用者仍负责授权，executor 执行。 | AIC 目前没有已验证需求要在 CRS P1 引入通用策略引擎；OPA 不能替 CRS 发现源对象或解析引用。引入引擎会增加策略语言、部署和治理成本。 | 只作职责划界参考；不引入 OPA、Rego 或网络服务。 |

**外部方案结论：**未发现一个成熟外部方案可直接替代 CRS 且同时满足“多个现有 SSOT、单进程只读查询、不执行、不持久复制注册表、不同 Resource 状态”的全部条件。MCP 与 Backstage 值得借鉴局部模型，不值得作为 P1 依赖或平台。JSON Schema 是最成熟、最简单的协议结构验证机制；OPA 只佐证授权/执行分离。

## 4. A/B/C 方案横向比较

| 维度 | A. RFC 独立 CRS + adapters | B. 扩展现有 AIC 实现 | C. 直接引入/仿造外部目录协议 |
|---|---|---|---|
| SSOT | 可以保留现有来源，但独立实现容易做出第二份 index/解析逻辑。 | 保留 SSOT 并调用现有 readers，是最自然实现路径。 | MCP 没有 AIC registry authority；Backstage 有 ingest/catalog store，可能产生第二个权威投影。 |
| 身份 | 协议能定义 ID，但持久跨 rename 映射未定。 | 复用原生键，再增加稳定 authority 维度；无原生 ID 情况仍需决策。 | Backstage `kind/namespace/name` 清楚，但不保证 rename 稳定；MCP URI/name 各自服务于协议定位，不等于 AIC 稳定 ID。 |
| 发现/解析 | 完整可以做到按需发现/精确解析，需防止组件重复。 | 可复用 skill_index、workflow checks、repo/environment resolvers、machine_calls gate validation；补 thin façade。 | MCP list/read/call 区分清楚；Backstage 偏持续聚合/平台 catalog，规模和生命周期更重。 |
| 状态/evidence | RFC 能表达各维度，但需用当前观察产生证据。 | 当前基础设施没有完整状态模型；薄层新增五个 Resource 状态及证据，不重复路径/注册解析。 | MCP 描述可用资源/工具，但未定义 CRS 的 `loadable/loaded` 多层状态；Backstage也不是 Runtime 加载证明。 |
| 安全、授权、执行 | 可明确发现≠授权≠执行，RFC 已定义。 | 利用 machine_calls / 现存 executor 边界，继续分离；Ops 另设 policy。 | MCP 有 server/client 安全职责；OPA 只作决策由应用 enforcement；均不应把 CRS 变成执行器。 |
| Runtime / Operations | 协议可由不同消费者共享，同时隔离授权策略。 | 一个只读 JSON façade 可由 Runtime/Operations 调用；Operations policy 不共享成执行能力。 | MCP 倾向特定 client-server runtime 接入；Backstage倾向服务平台；都引入额外运行面。 |
| CLI | 独立 JSON CLI 适合 shell/CI，但当前 dispatcher 尚无子命令/JSON 规范。 | 复用现有 AIC entrypoint 做薄分发或专用一次性命令；命令设计需明确 owner。 | MCP 需要 server/client transport；Backstage有 service API；偏离独立 CLI 目标。 |
| 测试 | 需要新增 protocol/fixture/golden。 | 可复用当前 temp-root、fault-injection 和 registry alignment 测试；补 JSON golden/contract tests。 | 新平台/SDK/transport 增加集成测试和版本兼容面。 |
| 复杂度/演进 | 中等；若复制 registry/resolver 则偏高。 | **最低且可渐进演进**；可以先 Skill/Gate/Tool，再加 Resource。 | 全量 Backstage/OPA/MCP server 复杂度最高；只借协议形状/模型复杂度低。 |

**推荐：B 实现，A 定边界，C 选型借鉴。** 即保留 CRS 为统一语义层，但内部使用 AIC 的现有模块作为 adapters/readers；不实现第二套领域规则。首批运行期 projection 按请求生成，不落库、不维护 CRS-owned inventory。

## 5. P1 设计冻结建议：D1–D4

### D1. CRS ID 与映射策略

**建议冻结的生成原则**：

```text
crs:<entity-type>:<stable-source-authority-id>:<source-native-stable-key>
```

- `stable-source-authority-id` 是治理上长期不变的来源 ID，例如将来登记为 `aic.skill-index`、`aic.main-chain-gates`、`aic.workflow-registry`；命名代表权威来源，不得使用 adapter 模块名、实现路径或版本。
- 有稳定 source-native ID 时直接使用；例如 Workflow registry key、Gate Set ID、Repository ID（仅当来源 owner 确认这些 key 作为身份稳定）。保留原始值在 `source_identity.native_id`。
- 无原生稳定 ID 时不得用 Adapter 版本、易移动路径或模糊名称生成“看似永久”的 ID。需由来源 owner 在该 SSOT 中提供稳定 key，或在现有 SSOT 的受控映射中维护 key。**不新增 CRS 全局平行 Registry。** 如果当前来源不能提供稳定键，则该来源还未达到 stable ID 冻结条件，不应先暗中派发永久 ID。
- canonical key 采用 authority 内唯一、不区分显示名称的来源 key；外部字符串采用可无损编码/解析的规范形式。具体大小写、字符编码和保留字符测试须与 JSON contract tests 一起固定。不得静默 lower-case 造成碰撞。
- name/path/location 是可更新的 display/locator 属性；变化时保留 stable key 并更新映射。alias 是显式、方向明确、有生命周期的来源字段，不参与生成 canonical ID。
- Adapter 升级/替换只改变独立 provenance 的 adapter build/version，不改变 authority ID 或 canonical key。

**必须在实施前解决的缺口：** RFC 要求路径/名称变化时尽可能保留 ID，但部分现有来源只有名称/路径键，未发现通用稳定 ID 字段或 crosswalk。把映射放在来源 SSOT 的哪个字段/owner 下需明确；放到新 CRS Registry 会违反 D1。建议决定“来源 owner 的持久 stable key”是 P1 必须条件，并逐个来源确认是否已有或需另行授权添加。Backstage 的 kind/namespace/name 三元组可借来避免不同 authority/kind 的名称碰撞，但不能替代这项稳定性决策。

### D2. JSON 状态与 Verdict 契约

**字段与枚举建议**（CRS 查询不执行任何能力）：

| 字段 | 允许值/含义 |
|---|---|
| `resolution_status` | `resolved`：唯一目标已识别；`not_found`：权威来源中没有候选；`ambiguous`：多个匹配且上下文未消歧；`invalid_reference`：格式/声明/关系无效；`not_checked`：明确未解析；`error`：adapter/source 失败，不能给可信解析结果。 |
| `availability_status` | `available`、`unavailable`、`incompatible`、`unknown`、`not_checked`、`unsupported`。必须说明它是针对哪些 required conditions 得出的。 |
| `execution_status` | CRS 本身固定 `not_requested`；只有独立授权执行器可给 `not_started`、`running`、`succeeded`、`failed`、`cancelled`、`unknown`。 |
| `verdict` | `pass`、`fail`、`inconclusive`、`not_run`。Resolve/inspect 未运行 availability check 时为 `not_run`；执行成功本身不代表 verdict pass。 |
| Resource `states.<dimension>` | 对 `discovered`、`resolvable`、`readable`、`loadable`、`loaded` 每项返回 `{value,evidence}`。值为适用于该维度的 `confirmed_true/false`、`confirmed_present/absent`、`confirmed_loaded/not_loaded` 或 epistemic `unknown/not_checked/unsupported`。每项独立，无隐含推导。 |
| `evidence[]` | 至少含 `source`/reference、`kind`/检查方法、`observed_at`；可用时带 source revision/fingerprint、检查结果。不能为跳过的检查伪造证据。 |
| `diagnostics[]` | 稳定 `code`、`severity`、引用、来源、消息；错误用同一 JSON envelope 表达。 |

Verdict 决策表：

| 条件（只针对明确列出的必需条件） | Verdict |
|---|---|
| Resolve/inspect 没有请求 availability check | `not_run` |
| 任一 required 条件为 `not_checked` | **`inconclusive`，优先于其他状态**，包括其他条件已确认失败的组合 |
| 无 `not_checked`，但存在已确认的 required unavailable/incompatible/denied | `fail` |
| 无确认失败，但存在 required `unknown` 或 `unsupported` | `inconclusive` |
| required 条件集合为空或未声明 | 建议 `inconclusive`，不得以空集合 vacuous-pass；这点 v0.2.2 未明写，实施前应明确写入协议/contract test |
| 至少一个 required 条件，且全部已检查并确认 available | `pass` |

以下示例表示查询成功解析了 Resource，但 required readability 条件未检查；本例因此为 `inconclusive`。本地 CLI 没有 Runtime Adapter，故不宣称 loadable/loaded：

```json
{
  "protocol_version": "crs.cli.v1",
  "request_id": "req-example-002",
  "entity_type": "resource",
  "resolution_status": "resolved",
  "availability_status": "unknown",
  "execution_status": "not_requested",
  "verdict": "inconclusive",
  "result": {
    "id": "crs:resource:workspace-config:project-config",
    "source_identity": {
      "authority": "workspace-config",
      "native_id": "project-config",
      "aliases": []
    },
    "source_reference": {
      "path": "projects/example/workspace.yaml",
      "base": "workspace-root"
    },
    "states": {
      "discovered": {
        "value": "confirmed_true",
        "evidence": [{"kind": "source-enumeration", "observed_at": "<RFC3339>"}]
      },
      "resolvable": {
        "value": "confirmed_true",
        "evidence": [{"kind": "path-resolution", "observed_at": "<RFC3339>"}]
      },
      "readable": {
        "value": "not_checked",
        "evidence": [{"kind": "check-skipped", "reason": "read check not requested"}]
      },
      "loadable": {
        "value": "unsupported",
        "evidence": [{"kind": "runtime-adapter-unavailable"}]
      },
      "loaded": {
        "value": "unsupported",
        "evidence": [{"kind": "runtime-adapter-unavailable"}]
      }
    }
  },
  "diagnostics": [{"code": "AVAILABILITY_INCOMPLETE", "severity": "warning"}],
  "source_coverage": {"queried": ["workspace-config"], "skipped": []},
  "observed_at": "<RFC3339>"
}
```

`source_coverage` is a proposed P1 field to prevent a partial catalog from looking complete; it should be optional or explicitly versioned if adopted. `AVAILABILITY_INCOMPLETE` is an illustrative diagnostic code pending contract freeze.

`not_found` 是**成功处理的 JSON domain result**，不是请求处理失败：envelope 的 `resolution_status` 为 `not_found`，诊断说明缺失；按 RFC 当前提案，完整响应可用进程 exit 0。CLI exit code 表示请求处理，不可代替 verdict。

**Contract tests 建议：**覆盖所有 resolution enum；ambiguous 不自动择一；not_found 返回完整 envelope；CRS exit code 和业务 verdict 独立；not_checked 覆盖 fail 与 pass 的混合情形且必须 inconclusive；unknown/unsupported 不可 pass；无 required condition 不可空集合 pass；五个 Resource 状态彼此不推导；loadable/loaded 必须有匹配来源证据；unknown optional JSON 字段可容忍、未知 protocol major 拒绝。

### D3. 首批数据源与读取白名单

**P1-A Capability allowlist：**

1. Skill 索引：`tools/skill_index.py`；Skill 入口只读取索引列出的 `SKILL.md`/`skill.md` 元数据，不读取全量正文。
2. C1/C2 引用文件：`templates/runtime/runtime-prepare.md`、`templates/runtime/runtime-spec.md`，及请求显式给出的 Workflow/Prompt 文件；不递归搜全仓。
3. Gate registry：`config/main-chain-capabilities.yaml` 中 `gates` 区域；读取 Gate Set 定义和 registry key，不调用其 command。
4. 工具入口限量 catalog：`tools/check.py`、`tools/format-check.py`、`tools/gate-invoke.py` 与它们直接引用的 README/参数解析器。不得枚举所有 `tools/` 并推断每个都是可调用 capability。
5. 可选 workflow identity/binding：`config/workflow-registry.yaml` 与对应 `config/workflows/<registered-name>.yaml`，只为解析上述引用需要的目标；完整 16-workflow inventory 不作为 P1-A 首要目标。

**P1-B Resource allowlist：**

1. 全局状态 `workspaces/.aic-state.yaml`、请求指定的 `workspaces/<id>/workspace.yaml`。
2. `cli/services/environment.py` 所定义的 path roots/config layers；复用解析，不读取无关用户配置。
3. 仅检查请求显式引用或白名单根中的具体 Resource 文件。涉及 `skills/`、`templates/`、`governance/` 时，默认解析路径/元数据，不递归读取全文。
4. 用户明确提供的外部 rules path 可以按当前进程访问能力检查；不默认枚举 `~/.zcode` 或任意项目目录。
5. Runtime diagnostic logs 和 metrics 不作为 P1 live Resource SSOT；它们是 P0/测试历史证据。

**递归发现：**默认不允许。Skill index 自身已有受控递归语义，可直接复用；其他根只检查用户/现有注册明确列出的目标。每个 list/search 响应都必须返回 `sources_queried`、`sources_skipped/unavailable` 或等价 coverage 字段，使局部查询不会冒充全目录。

**明确不纳入 P1：**全量 repository metadata/remote availability、所有 templates/governance 外部目录、全量日志和 artifact 生命周期、任意外部工具/extensions、DSH/Pi Runtime 资源和自动注入状态、Operations 专属动作目录。

### D4. C7 / C8 外部治理边界

- **C7 output contract owner：**各工具的 owner 维护其输出约定。Gate Result 的 frozen key-set 由 Gate Runner/对应 Gate contract owner维护；每个 Gate producer 需符合该约定。`tools/check.py` 当前无 JSON 输出或正式机器 schema，必须保持 `schema_status: undocumented`。CRS 不从日志或一段代码的偶然字段推导通用 schema。未指定具体 owner 的工具，在获得 owner/schema 前，依赖字段结构的 availability 只能是 `inconclusive`。
- **C8 Gate ownership：**CRS 的责任止于从 registry 解析 Gate Set；未知 ID 返回 `not_found`/`invalid_reference` 和诊断，永不返回 `pass`，也不调用执行器。`machine_calls._validate_gate_set` 与 `gate-invoke.py` 是目前调用前拒绝路径的实现证据。
- **独立后续治理事项：**内部复核确认 `tools/gate-runner.py` 仍以 `registry.get(..., [])` 处理 unknown Gate Set，空 Gate 列表可汇总为 pass；direct caller 绕过 `gate-invoke.py` 时仍可能触发。修复/冻结该 legacy 入口属于 Gate Runner/Registry contract owner 与调用方/治理 owner，不属于 CRS P1；须作为独立的 fail-closed 风险/后续授权项登记。CRS 的测试不能声称已关闭此执行旁路。

## 6. P1-A / P1-B 实施拆分

**拆分合理，推荐先 A 后 B。** 两批的公共依赖应只有一个小型 JSON envelope、source identity/evidence primitive、稳定的 `crs.cli.v1` outcome fields。不要先建完整抽象框架或持久服务。

### P1-A：Capability Discovery（可独立交付）

- 复用 Skill index；加入少量 Tool/Gate 数据源 adapter。
- 精确解析给定 Skill/Tool/Gate ID/名称，返回 source refs、显式 aliases 和状态。
- 未知引用 JSON 明确返回 not_found/invalid_reference；它是完整 JSON domain result，不靠 exit 1 伪装业务失败。
- 不执行工具或 Gate，不提供授权，不对所有 Runtime 文件做全量引用扫描。
- 增加 protocol contract tests、固定 JSON fixtures/goldens、C1/C2/C4/C8 resolver fixtures，并验证 C7 的 undocumented 行为。

**P1-A 验收：**真实 SSOT adapter 的输出与直接 reader 对齐；不存在的 Skill 与 Gate Set 不可能被报告为 resolved/pass；`aic check` 不自动等价于脚本；命令/参数及 output schema 状态有 source evidence；查询结果列明来源覆盖；运行时没有任何能力执行副作用。

### P1-B：Resource Resolution（复用 A 的公共协议）

- 复用 A 的 entity identity、诊断、source evidence 和 JSON envelope；Resource 自己拥有五个独立 status 维度，不继承 Capability 的调用/执行语义。
- 复用 `environment.paths()` 与路径规范化；增加带观察时间的存在性/readability 检查。
- local CLI 只报告当前进程的可读状态。P1 没 Runtime Adapter 时 `loaded`/`loadable` 为 `unsupported`；若某个 Runtime 检查故意跳过则 `not_checked`，有 Adapter 但证据未知则 `unknown`。
- 以 workspace 锚点、target 缺失、权限拒绝和无 Runtime loaded evidence fixtures 验收。

**P1-B 验收：**正确路径锚点可重复；声明缺失与目标存在不混淆；readable 只反映真实的当前进程检查；不出现无证据 `confirmed_loaded`；required not_checked 绝不 verdict pass；无不同来源的错误 fallback。

### 两批依赖关系

P1-A 可在 P1-B 之前单独发布，不应因为 Runtime loaded 尚未观测而阻塞 Capability 目录。P1-B 依赖公共协议和 ID 策略，但不依赖 A 的 Capability adapter 实现；若共享层先定好，两者可分支开发。Operations、Runtime Adapter、DSH/Pi 接入各自独立阶段并需单独授权。

## 7. RFC-0005 兼容性、风险和未决决策

### 兼容性检查

本建议保留 RFC-0005 D1–D4 的边界：原 SSOT 继续权威；CRS 不执行；未知引用不静默成功；Resource 五状态独立；local process 不代表 Runtime identity。现有 AIC reader 作为 adapter，不把其结果复制进另一个 Registry。P1-A/P1-B 与 RFC 的 P1 read-only discovery/query 一致；广泛 reference validation 与 tool schema 验证保留为后续阶段。

**建议在实施前作一处有限的 RFC 澄清，而不是改写架构：**D2 增加上述 availability 混合状态优先级，尤其是 `not_checked` 与其他 confirmed failure 同现时保持 inconclusive，以及 required condition 集合未定义/为空时不 vacuous-pass。另应把 C8 旧 Gate Runner 旁路明确登记为外部执行器治理风险。原因是契约测试需要完全确定的结果；影响仅限状态决策表/风险责任说明，不改变层次、SSOT、CLI 或路线。按用户要求本轮没有修改 RFC。

### 实施前用户决策

1. 是否接受“方案 B 作实现底座、RFC CRS 作边界”的推荐，并先批准 P1-A，再单独批 P1-B？
2. 无 native stable ID 时，是否要求来源 owner 在原 SSOT 提供 immutable ID；不建立 CRS 全局映射表？这决定 P1 可覆盖的实体。
3. 是否接受本报告的 verdict priority 和空 required 条件 `inconclusive` 建议，之后通过 RFC 澄清记录？
4. 谁是 `tools/check.py`/其他非-Gate 工具 output schema owner？没有 owner 时接受 P1 标为 `undocumented` 且不能验证消费者契约吗？
5. C8 旧直接执行入口旁路由哪个 Gate/Registry owner另行处理？是否将其作为独立 follow-up，而不计作 CRS P1 完成项？
6. CLI dispatcher 的架构 owner 和命令注册位置由谁确认？

### 主要风险

- **身份不稳定：**没有持久 source key 时，改名/移动后无法证明 ID 连续；临时从 path/name 派发稳定 ID 会违反目标。
- **假完整目录：**局部 adapter 查询可能被消费者误认为所有能力；必须输出 queried sources 和遗漏来源。
- **检查与事实错位：**配置路径存在不代表目标存在；本地进程权限也不是 Runtime 的权限。所有动态事实附检查方式和时间。
- **C7 契约空缺：**未发布的工具 schema 不可被 adapter 补造；消费端字段误读仍需各工具 owner 处理。
- **C8 bypass：**CRS reference failure 无法约束跳过 CRS 的调用路径；独立执行器整改不可被算作 CRS 验收通过。
- **JSON 生态碎片：**现有工具有独立 JSON writer 和 stdout/exit 习惯；应只在 CRS namespace 内先稳定 envelope，避免全局重构。

## 8. 不纳入 P1 的内容

- 新建 CRS 平行 Registry、数据库、持续同步平台或 catalog server。
- MCP server/client、Backstage Catalog、OPA/Rego 依赖；只借鉴其边界与建模经验。
- 全量工具/Skill/Workflow/项目/用户目录扫描，或复制来源内容。
- 未经 owner 确认的 Tool output schemas、对 `tools/check.py` 的臆造 schema。
- 修改旧 Gate Runner、强制所有直接入口经过 CRS、自动执行 Gate/工具/Skill。
- 任何 install、权限授予、Runtime 自动加载、DSH/Pi 接入、常驻 HTTP 服务。
- Operations 特有能力/授权扩展；Operations 的权限和策略保持隔离、默认只读。

## 9. 是否具备进入实施阶段的条件

**架构方向具备条件；设计细节尚不宜无条件冻结并开工。** 可冻结的是：薄 CRS façade、现有 SSOT readers、无持久 catalog、Capability/Resource 共用协议但分开状态、one-shot JSON CLI、P1-A 先于 P1-B 的批次顺序。进入 P1-A 编码前须先确认：stable ID 的持久来源策略、CLI dispatcher 所有者、D2 完整 verdict 决策表、C7 schema 所有权/unknown 策略。P1-B 另需确认读取根白名单和 permission-test 运行模型。C8 legacy bypass 作为独立治理事项分开授权。

**因此建议：先通过上述 D1–D4 决策冻结评审，再仅授权 P1-A；P1-B、Runtime Adapter、DSH/Pi、Operations 后续分别审批。** 本报告是准备评审结论，不是实施授权。

## 10. 证据与执行记录

### AIC 内部来源

- [RFC-0005 v0.2.2](../../rfc/RFC-0005-capability-resource-system.md) §§3–12。
- [P0 调查报告](../maintenance/MAINTENANCE-2026-11-13.md) C1–C10。
- `tools/skill_index.py`、`tools/checks/workflow.py`、`tools/checks/phase_contract.py`、`tools/checks/base.py`。
- `config/workflow-registry.yaml`、`config/workflows/*.yaml`、`config/skill-groups.yaml`、`config/main-chain-capabilities.yaml`。
- `cli/services/environment.py`、`cli/services/repo_target.py`、`cli/services/machine_calls.py`。
- `cli/main.py`、`tools/gate-runner.py`、`tools/gate-invoke.py`、`tools/format-check.py`、`tools/check.py`。
- 直接相关测试：`cli/tests/test_skills_contracts.py`、`test_checks_workflow_registry.py`、`test_environment_paths.py`、`test_machine_calls.py`、`test_gate_invoke.py`、`test_gate_runner_faults.py`、`test_phase_contract.py` 等。现有测试可复用，但目前没有 CRS JSON golden。

### 外部官方资料

- MCP Protocol, **2026-07-28**：[Tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools)，[Resources](https://modelcontextprotocol.io/specification/2026-07-28/server/resources)。协议明确 list/call 与 list/read 分离；此处对标的是规范职责，不表示 AIC 应实现 MCP server。
- Backstage 官方在线目录文档（网页未固定版本/commit）：[Software Catalog](https://backstage.io/docs/features/software-catalog/)、[External integrations](https://backstage.io/docs/features/software-catalog/external-integrations/)；上游 `master` 文档：[Descriptor format](https://github.com/backstage/backstage/blob/master/docs/features/software-catalog/descriptor-format.md)、[Entity references](https://github.com/backstage/backstage/blob/master/docs/features/software-catalog/references.md)。文档给出的 identity 是 kind/namespace/name；没有确认自动跨改名保持 identity 的保证。
- JSON Schema **Draft 2020-12**：[Core](https://json-schema.org/draft/2020-12/json-schema-core.html)，[Validation](https://json-schema.org/draft/2020-12/json-schema-validation.html)。Validation 页面标注 2022-06 Internet-Draft；这里只借用 instance 结构验证，不用于推导运行事实。
- Open Policy Agent 官方 [Integration](https://www.openpolicyagent.org/docs/latest/integration)：调用应用查询 policy decision，并由应用解释/执行 enforcement；未引入 OPA。

本轮是只读评审：未运行测试或真实工具，未安装/克隆外部项目，未接入 Runtime，未修改 RFC 或现有实现。按用户授权仅创建本报告。

---

## 创建归属说明（2026-12-06 补充）

本报告原始创建过程没有对应持久化 run-log；原评审依据部分来自当时会话上下文，未形成独立运行日志。2026-11-20 的维护 run-log `~/ws/ai-workspace/logs/maintain-20261120-182826.md` 记录了本报告归位、改名、脱敏、链接修复与索引登记；Project Owner 于 2026-12-06 授权按“保留在 `reports/` + 接受创建归属缺口”处置，并以本说明作为缺口披露。上述正文描述原始创作时点；本次归属补充与提交单独记录于 D5-03 run-log，不追溯修改历史评审结论。
