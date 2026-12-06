# CRS P1-A 开发前设计冻结补充报告

## 评审结论

**本轮完成了设计核查，但 P1-A 尚不能冻结为可实施范围，也不建议进入 P1-A。** 按本任务要求，只有身份稳定性有 SSOT/契约证据的来源才能进入首批。定向检查的五类候选（Skill Index、Runtime Prompt、Gate Registry、Tool、Workflow）均未找到能证明实体 ID 跨改名、移动或来源重构稳定的契约；已有字段主要是名称、目录名和路径。名称相同约束、运行时自报名称校验或路径保护都不等于稳定身份保证。

因此：**P1-A 实体数据源白名单为空。** Runtime Prompt 可以作为用户显式指定的引用输入被解析，但不能作为有稳定 CRS ID 的目录实体；不得用它的文件路径伪造 ID。其余候选须由各 SSOT Owner 提供明确的稳定身份依据，或者由架构评审另行批准一种显式、来源级 ID 持久化机制。现有材料没有为全部来源指定这样的 Owner。

本报告冻结 JSON 字段语义、CLI 职责边界和 exit code 建议；不创建任何实现，不修改 RFC 或 SSOT。RFC-0005 §3.1 允许 CRS mapping key、同时不要求修改 SSOT；本任务又禁止隐式全局 ID 映射并排除无稳定身份的来源。三者之间缺少可执行的身份持久化规则。建议先作 RFC 定向澄清，再评估来源白名单和 P1-A 授权。

## 1. Source Identity Matrix

**核查原则：**“存在 key”不等于“稳定 ID”。只有来源契约、owner 声明或强制测试能说明跨 rename/move/refactor 的身份保持，才视为稳定。对目标 SSOT、现有校验实现、直接相关契约/测试做了定向检查；未用目录名或文件名推断稳定性，也未用少数 Git 历史记录代替身份契约。

| 候选类 | 当前 SSOT 与身份承载 | 稳定性实际证据 | 当前标识依赖 | Durable ID 的 SSOT Owner | P1-A 接入判断 |
|---|---|---|---|---|---|
| **Skill Index** | 枚举规则：`tools/skill_index.py`；实体元数据：`skills/<dir>/SKILL.md` 的 frontmatter `name`；辅助展示/路由：`config/skill-groups.yaml`、`skills/README.md`、`config/chains.yaml`、`config/main-chain-capabilities.yaml`。RFC-0005 指明 `skill_index.py` 是发现依据，README/group 配置不是完整库存 SSOT。 | `tools/repo-lint.py::check_frontmatter` 对 AI-system Skill 强制 `name == directory name`；这是同步约束，不是跨改名保持 ID 的规则。索引测试验证枚举/容器语义，不验证改名后的身份连续性。未发现稳定 `id` 字段或 alias/migration 契约。 | **是：**frontmatter name + 目录名/路径；其他引用也使用裸名称。扩展 Skill 的名称约束还不完全一致。 | Skill 内容由相应 Skill/目录职责维护；但单个 Skill 的身份 schema owner 未指定。改变 frontmatter/schema 属治理级决策，具体 owner 仍需用户/架构明确。 | **不满足，排除。** `skill_index` 可复用为发现算法，但当前不能把结果赋予稳定 CRS ID。 |
| **Runtime Prompt** | 文件：`templates/runtime/runtime-<workflow>.md`；绑定：`config/workflows/<name>.yaml: runtime:`；workflow contract 的 `## Runtime` 可与绑定交叉检查。 | Runtime Prompt 文件没有 frontmatter `id`；文件名和标题无稳定性契约。`phase-contract.md` 为 `phases[].id` 提供稳定约束，但只标识单个 Runtime 内的 phase，不标识 Prompt 文档，也不能保证文件移动时 ID 不变。 | **是：**Runtime 文件路径/文件名和 Workflow 名称绑定。phase ID 仅在其合同范围内稳定。 | `templates/` 是 Template library；具体 Runtime Prompt durable identity owner 未找到。Phase ID 的 owner 是 `governance/policies/phase-contract.md` 对应合约，不负责 Prompt 文档身份。 | **作为目录实体不满足，排除。** 允许作为调用者显式提供的文本/路径输入来提取引用；只报告 input locator，不分配 CRS ID，也不纳入 `list`。 |
| **Gate Registry** | Gate Set 定义位于 `config/main-chain-capabilities.yaml` 的 `gates.<gate_set>`；Gate 项含 `name`、`cmd` 等字段。Gate Result 行为由 Gate Runner 合约（P79 附四/相关合同）校验。 | Gate Set key 和 Gate `name` 是现有契约键，但没有跨改名 ID/alias 规则。相反，P79 报告记录 `format-check-a` 与 producer 自报 `format-check` 不一致导致 E5 无法运行，最终通过改名对齐；这证明名称是匹配契约，不证明 rename identity 保持。现有 tests 锁定当前名字/映射，没有迁移稳定性断言。 | **是：**Gate Set key、Gate name、`cmd` 路径。 | Gate Result 合约由 Gate Runner/Gate contract owner 维护；但 Gate Set/每个 Gate 的稳定身份 Owner 未明确。改变冻结合约需单独决策。 | **不满足，排除。** 注册 key 可用于源内匹配，当前不能当作已证明的 stable CRS ID。 |
| **Tool** | 实现：`tools/*.py`；人工目录：`tools/README.md`；部分命令参数来自 argparse/help。Gate invocation 还通过 Gate Registry 的 `cmd` 引用实现路径。 | README/路径校验检查顶层工具文件是否登记；没有稳定 `tool_id`、跨路径移动的 alias 或 ID 保留合同。`config/protected-paths.yaml` 对 `tools/` 的移动保护属于变更审批，不是实体身份保证。Tool filename 与 Gate self-reported name 也是不同命名空间。 | **是：**filename、README 中的 filename、命令路径；未发现 durable ID。 | `tools/` 有 Helper utilities 目录职责；逐个 Tool 的身份和 schema Owner 未登记。具体 owner 未知。 | **不满足，排除。** 路径/文件名不能冒充 stable ID。仅可作被某个已合格 SSOT 引用的 implementation locator。 |
| **Workflow** | 映射权威：`config/workflow-registry.yaml`；binding：`config/workflows/<name>.yaml`；正文：`workflows/<name>.md`（frontmatter/name）；Runtime 与 menu/chain 有关联引用。 | Registry key、binding `name`、文件 stem、workflow frontmatter/name 等多个 carrier 都是名称；没有稳定 Workflow ID/rename alias 契约。现有 checker 验证部分目标存在和一致性，不验证 rename 后身份保持；例如菜单隐藏项过去会留下 dangling reference。Phase ID 稳定规则不适用于 Workflow 本身。 | **是：**注册 key、多个 name carrier 和文件路径；部分 carrier 之间还未完全校验。 | Workflow/registry 的 directory responsibility 已有，但 workflow entity durable-ID lifecycle owner 未明确；需架构/用户决策。 | **不满足，排除。** 当前注册名虽是唯一查询键，证据不支持把它称为稳定 ID。 |

### 白名单及排除项

- **稳定实体 ID 的 P1-A 白名单：空。** 不给以上来源派发基于 name/path 的伪稳定 ID，也不在 CRS 内建立隐式全局映射表。
- **显式输入例外：**Runtime Prompt 可由用户传入路径供 reference parser 检查；它只是请求输入 locator，不是 CRS 实体，也不能出现在 stable-ID `list` 中。
- **条件性后备候选（尚未纳入）：**Skill、Gate Registry、Tool、Workflow 只有在各自 SSOT Owner 定义稳定 source-native ID、rename/move 处理规则及 alias 生命周期后，才重新评估入选。身份字段写入 SSOT 本身需要另行授权；本轮没有更改。

## 2. JSON Contract Decision Table

### 独立字段语义

| 字段 | 独立责任 | P1-A 要求 |
|---|---|---|
| `resolution_status` | 是否从指定权威来源唯一解析引用；不表示可用、获授权或执行通过。 | `resolved`、`not_found`、`ambiguous`、`invalid_reference`、`not_checked`、`error`。来源无法读取或解析时不能返回干净的 `not_found`。 |
| `availability_status` | 已解析对象满足当前明确前置条件的整体结论；不能从 resolution 推导。 | `available`、`unavailable`、`incompatible`、`unknown`、`not_checked`、`unsupported`。必须说明检查范围/conditions。 |
| `execution_status` | 执行器报告的执行生命周期。 | 对所有 CRS 查询固定为 `not_requested`；P1-A 不暴露执行操作。 |
| `verdict` | 本次 availability/check 的判定，不是 CLI 成败。 | `pass`、`fail`、`inconclusive`、`not_run`。未请求检查时为 `not_run`。 |
| `evidence` | 证明这次 resolution/state/check 做过什么及从何处观察。 | 至少含 source reference、检查 kind/method、结果和 `observed_at`；可用时带 source revision/fingerprint。没有运行的检查不能伪造 evidence。 |
| `diagnostics` | 解释 domain failure、source error、partial coverage 或 unsupported。 | 稳定 `code`、`severity`、reference/source 和简洁消息；错误在 JSON 响应中出现且不混进业务 verdict。 |

### 状态组合与 CLI exit code

以下 exit code 建议与 RFC-0005 §7.4 的 proposed mapping 对齐并在 implementation contract 中冻结。进程 exit code 只表示请求处理，不编码业务 verdict。

| 场景 | `resolution_status` | `availability_status` | `execution_status` | `verdict` | Exit | 解释/约束 |
|---|---|---|---|---|---:|---|
| 已解析，可用性本身未知且检查已请求 | `resolved` | `unknown` | `not_requested` | `inconclusive` | 0 | 引用存在；不能把未知推成可用。 |
| 引用不存在 | `not_found` | `not_checked` | `not_requested` | `not_run` | 0 | 合法领域结果、完整 JSON 响应，不是 CLI 请求执行失败。 |
| 引用存在但必需条件已确认不可用 | `resolved` | `unavailable` 或 `incompatible` | `not_requested` | `fail` | 0 | 解析成功不被 availability 失败覆盖。 |
| 任一必需条件为 `not_checked` | 通常 `resolved` | 若没有其他确认阻塞则 `unknown`；若存在确认阻塞可保留 `unavailable` | `not_requested` | **`inconclusive`** | 0 | `not_checked` 优先决定 verdict；不得 pass，也不等同于 `confirmed_false`。 |
| 必需条件全部已检查且可用 | `resolved` | `available` | `not_requested` | `pass` | 0 | 必须存在至少一项明确 required condition；不使用空集合 vacuous pass。 |
| 未请求 availability 检查 | 根据查询 | `not_checked` | `not_requested` | `not_run` | 0 | Resolution 不隐含触发 availability 检查。 |
| 多个候选无法消歧 | `ambiguous` | `not_checked` | `not_requested` | `not_run` | 0 | 不择一、不模糊绑定；候选仅作诊断。 |
| 指定权威源读取/解析失败 | `error` | `unknown`（若未请求检查则 `not_checked`） | `not_requested` | `inconclusive`（若 availability 被请求；否则 `not_run`） | 3 | Source failure 不能被解释成成功或干净 not_found；响应标记不完整。 |
| CLI 语法或 JSON 请求格式不合法 | `not_checked` | `not_checked` | `not_requested` | `not_run` | 2 | 无有效 domain 查询。若输出 envelope，diagnostics 明确为 request syntax/shape error。 |

### 判定顺序

1. **CLI 请求层：**语法/JSON 无效 → exit 2；生成的 envelope（若有）标明未解析。合法请求继续。
2. **解析层：**只读取请求所需的权威来源。指定权威源错误 → `resolution_status:error`，不能把源缺失当 `not_found`。多匹配 → `ambiguous`；无匹配 → `not_found`；唯一精确匹配才是 `resolved`。以上 domain 结果完整处理时均 exit 0。
3. **Availability 层：**只有显式请求且 resolution 可用于检查时才评估；不请求 → `availability_status:not_checked`, `verdict:not_run`。
4. **Required set 无效/空：**`unknown` 或未定义时 `inconclusive`，不允许空集合 pass。
5. **检查条件：**任一 required `not_checked` 时 verdict **优先固定为 `inconclusive`**，即使其他条件已确认失败；否则有确认阻塞为 `fail`；无确认阻塞但有 `unknown`/`unsupported` 为 `inconclusive`；只有所有 required 均已检查且确认可用才 `pass`。
6. **执行层：**CRS 查询始终 `execution_status:not_requested`。不存在通过读取工具描述来暗中执行能力的路径。

### JSON 示例：not_found 与 source error

未知引用是完整领域结果，exit 0：

```json
{
  "protocol_version": "crs.cli.v1",
  "request_id": "req-001",
  "entity_type": "capability",
  "resolution_status": "not_found",
  "availability_status": "not_checked",
  "execution_status": "not_requested",
  "verdict": "not_run",
  "result": null,
  "evidence": [{"source": "skill-index", "kind": "enumeration", "observed_at": "<RFC3339>"}],
  "diagnostics": [{"code": "REFERENCE_NOT_FOUND", "severity": "error", "reference": "missing-skill"}],
  "source_coverage": {"queried": ["skill-index"], "complete": true},
  "observed_at": "<RFC3339>"
}
```

指定来源读取失败时不能将结果降格为 `not_found`（exit 3）：

```json
{
  "protocol_version": "crs.cli.v1",
  "request_id": "req-002",
  "entity_type": "capability",
  "resolution_status": "error",
  "availability_status": "unknown",
  "execution_status": "not_requested",
  "verdict": "not_run",
  "result": null,
  "evidence": [],
  "diagnostics": [{"code": "SOURCE_READ_ERROR", "severity": "error", "source": "<authority-id>"}],
  "source_coverage": {"queried": ["<authority-id>"], "failed": ["<authority-id>"], "complete": false},
  "observed_at": "<RFC3339>"
}
```

诊断项不自动改写 `resolution_status`/`verdict`；这些字段按上述决策独立计算。示例中的 authority 和 diagnostic names 是协议草案值，不代表当前已登记来源或实现。

## 3. CLI Interface Specification

### 所有权冻结

- **唯一命令入口是 AIC CLI。** CRS 是 AIC 内部服务，不另建 `crs` 二进制，不另建 HTTP Server，不与 DSH/Pi 或执行器绑定。
- `cli/main.py` 只需要识别一个 `crs` top-level route 并委派；保留已有 workflow dispatcher，不做无关重构。新增协议/adapter 代码归 AIC CLI service 子模块（拟 `cli/services/crs/`）；source-specific readers 分模块，但复用现存 reader。模块名尚非既有文件。
- CLI owner 是 AIC CLI/dispatcher owner；目前具体责任人需确认。此职责不等于各 SSOT 的 ID Owner。
- JSON 是 machine command 的唯一 stdout 数据格式：有效 CRS 命令 stdout 一个 JSON envelope，stderr 用于非协议诊断。当前还没有这些命令。

### 最小命令

| 命令 | 用途 | 必需输入 | 输出 | 领域错误 | 模块归属建议 |
|---|---|---|---|---|---|
| `aic crs list` | 列出一个明确 source/kind 范围内的实体，不能暗示全目录完整。 | `--kind capability|resource` 与 `--source <authority-id>`；选定数据源后执行。 | JSON entity records + `source_coverage`。 | 一个来源失败时报告 partial/error coverage；不能返回 complete clean list。 | `cli/main.py` 单 route → CRS query service → source adapter。 |
| `aic crs inspect <crs-id>` | 按 stable CRS ID 取唯一记录及证据。 | `<crs-id>`；不得接受路径冒充 ID。 | JSON entity、identity、source reference、evidence、diagnostics。 | 未知 ID 是 `not_found`；碰撞为 `ambiguous`；exit 0。 | CRS query service / identity resolver。 |
| `aic crs resolve <reference>` | 对显式引用做精确解析。 | reference；跨类别不唯一时必须给 `--kind`，若 source authority 冲突则给 `--source`。 | JSON status 和唯一匹配/候选/证据。 | `not_found`、`ambiguous`、`invalid_reference` 均是有效 JSON domain outcomes，exit 0；不猜 alias。 | CRS reference resolver，复用各 domain reader。 |

P1-A 不提供 `execute`、权限变更、Resource content dump 或 Runtime loaded 查询。为支持 JSON-only contract，machine 子命令不另加人类输出模式；是否接受 CLI arguments 或 stdin JSON 的唯一规范由 AIC CLI owner在实施前决定，不能出现双输入形状但无版本约束。

### Exit code 冻结建议

| Code | 定义 |
|---:|---|
| 0 | 合法 CRS 请求已处理并返回完整 JSON；包括 `not_found`、`ambiguous`、`invalid_reference` 以及 availability `verdict:fail`。 |
| 2 | 命令行语法或请求 JSON 无效；没有有效 domain 请求。若产生 JSON，它须标明未进行 resolver 操作。 |
| 3 | 内部/adapter/source 错误阻止可信、完整结果；如有 envelope，必须标注 `resolution_status:error` 或 partial coverage。 |

Exit code 不等价于 `verdict`：例如完整 `not_found` exit 0；可用性 `fail` 也 exit 0；执行器不在此查询中运行。此 mapping 与 RFC-0005 §7.4 当前 proposed values 一致，具体语义由本设计记录提出冻结，须独立评审接受后再实施。

## 4. C7 / C8 Responsibility Record

| 问题 | CRS 职责 | SSOT/执行器责任 | 当前证据和风险 | 后续事项 |
|---|---|---|---|---|
| **P0-C7：工具输出契约被误读** | 暴露输出契约来源、版本和 `schema_status`。没有 Owner 确认的正式 schema 时必须为 `undocumented`；不可从一次日志、工具源码的偶然字段或消费方预期推测 schema。若调用者要求 schema 合规检查但 schema 未知，结论为 `inconclusive`，不能声称通过。 | 每个 Tool Owner 维护工具输出契约；Gate Result 属 Gate Runner/Gate contract owner 的冻结 key set。 | `tools/check.py` 无正式 JSON schema，当前为 print-oriented 输出；Gate Runner 子集已有 frozen result keys/validator。每个工具的具体 schema owner 除上述合约范围外并未统一登记。 | 各工具逐项登记 owner；先由 owner 决定 `tools/check.py` 是否发布 machine contract。该工作独立于 CRS，不得算作 CRS P1-A 产出。 |
| **P0-C8：未知 Gate Set 经旧 Gate Runner 静默 pass** | 从 Gate Registry 精确解析；未知/空/非字符串 Gate Set 以 `not_found` 或 `invalid_reference` + error diagnostic 返回，不调用 runner，绝不产生 `verdict:pass`。 | 已有调用前检查路径由 `cli/services/machine_calls.py::_validate_gate_set`、`tools/gate-invoke.py` 承担。旧 `tools/gate-runner.py` 的 direct invocation 行为属于 Gate Runner/Registry contract owner 和使用该入口的 caller owner，不归 CRS。 | 当前实现证据显示旧 runner 对 unknown set 使用空列表默认值，可能把空 Gate 集合聚合成 pass。`gate-invoke.py` 路径的拒绝不等于所有调用入口都受到强制保护。 | 独立登记 legacy bypass 风险，要求 Gate contract/runner owner 决定是否变更冻结执行契约、封锁直接入口或继续以治理约束处置；需独立授权和验收。**不描述为 CRS 已解决。** |

编号始终使用 `P0-C7`/`P0-C8`，避免与内部 phase-contract 自己的 C7/C8 检查编号混淆。

## 5. P1-A Scope and Acceptance Criteria

### 当前冻结结论与条件范围

- **可冻结的语义/接口范围：**只读、AIC CLI 唯一入口、JSON contract、精确 resolve、source evidence、未知引用 fail-closed、无 execution；上面已逐项定义。
- **可冻结的实体 source whitelist：空。** 五类候选都缺 durable identity evidence，因此本轮没有 adapter entity 有资格进首批。
- **不得把空白名单包装成可实施 P1-A。** 可以另行批准仅建协议骨架的工作，但它不满足 CRS 首批数据源目标，也不应称为 P1-A 数据发现交付。

每个来源重新申请进入前须提供：

1. SSOT 中稳定 ID 字段/稳定 source-native key 的权威定义，覆盖 rename/move/reparent 场景；
2. 同一来源内 key 唯一性的验证规则和负例测试；
3. 明确的 SSOT Owner 负责 ID 生命周期、alias/deprecation 和 migration；
4. Adapter 升级/替换的测试证明 ID 不变；adapter name/version 不进入 ID；
5. 允许查询的路径/字段白名单及 source coverage 声明。

### 条件式验收标准（身份决策满足后才适用）

| 用例 | 可重复的测试输入 | 通过标准 |
|---|---|---|
| Source key 唯一且稳定 | 同一 fixture 下更换 Adapter module/name/version；在 SSOT 中改变展示名/文件 locator 但保持 approved native ID。 | CRS ID 字节级不变；source locator更新；mapping evidence可追溯。 |
| 缺失身份拒绝登记 | 去掉/不提供 stable key，只留名称和路径。 | entity 不进入 stable-ID list/inspect，不派发基于 path/name 的“永久 ID”；报 `IDENTITY_NOT_STABLE` 等待 owner。 |
| Key 冲突 | 两实体在同一 authority 中复用相同 native key。 | `ambiguous` 或来源数据 `error`，诊断冲突；不静默覆盖。 |
| 未知引用 | 提供无匹配 reference。 | JSON `not_found`，execution `not_requested`，无候选隐式绑定；有效请求 exit 0。 |
| 多候选 | 两个权威匹配，缺 kind/source 消歧。 | `ambiguous`；不返回 resolved；候选保留各自 source evidence。 |
| SSOT 读取错误 | adapter 注入 parse/read error。 | `resolution_status:error` 或明确 partial coverage；不得 `not_found`/pass；exit 3。 |
| Availability 组合 | Required 状态的 table-driven fixtures，包括空集合、unknown、unsupported、not_checked、confirmed absent。 | not_checked 优先 inconclusive；空集合不 pass；confirmed failure、unknown及全通过均按决策表；CRS execution 始终 not_requested。 |
| C7 未知 schema | Tool fixture 没有 owner schema。 | `schema_status:undocumented`；不得生成字段 schema；schema-required consumer verdict 不得 pass。 |
| P0-C8 未知 Gate Set | Gate registry fixture 不含被请求 set。 | Resolve 明确 not_found/invalid_reference，不调用任何 Gate，不产出 pass；注意仅验证 CRS 路径，不代表旧 runner direct path 已修复。 |

上述只是建议的未来 acceptance tests；本轮没有创建或运行它们。

### 明确不纳入 P1-A

- 未提供稳定 ID 的 Skill、Runtime Prompt、Gate Registry、Tool、Workflow 实体；
- 工具安装/授权、能力执行、Runtime 自动加载、DSH/Pi/Operations 接入；
- MCP Server/Client、Backstage Catalog、OPA/Rego、常驻服务；
- 全仓递归扫描、所有 extension/repository/tools 的广域 catalog；
- 修改/封堵旧 Gate Runner、修改任何 SSOT 以补 ID；
- 任何在 CRS 内维护的隐式或全局 ID crosswalk。

## 6. RFC-0005 v0.2.2 一致性与建议修订

### 一致之处

- 不改变 D1：现有 Registry/Index/Contract 是 SSOT；不建平行 Registry。
- 不改变 D2：发现、解析和执行分离；CRS 查询固定 `execution_status:not_requested`。
- 不改变 D3：未知引用明确返回领域错误，别名需显式声明。
- 不改变 D4：Resource 五状态独立、各自携带 evidence；local CLI 不伪造 Runtime loaded/identity。
- JSON exit 建议与 §7.4 提出的 0/2/3 形状一致；`not_checked` 的 verdict 优先级保留。

### 需要 RFC 澄清（不在本轮修改）

1. **Identity persistence 是规范冲突/缺口。** §3.1 说优先用 source-native stable ID，否则可分配 CRS mapping key、但不要求修改 SSOT；§12.2 又把 ID 如何跨 rename/move 且不成为另一 SSOT 列为 open decision。本轮更严格的接受条件禁止 implicit CRS-wide mapping，且五类现有来源均无稳定 ID 证据。需要 RFC owner 在下列两条中明确一条：
   - 允许 SSOT Owner 在其来源内增加/管理 durable ID 字段（需要调整“不要求改变 SSOT”的表述）；或
   - 允许显式、版本可审阅、按 source authority 隔离的 identity mapping（并明定 owner、持久化位置和为何它不成为平行 SSOT）。
   影响：在选定前，稳定身份来源无法准入，P1-A source whitelist 为空。
2. **Availability 完整决策表。** v0.2.2 已规定任意 required `not_checked` → inconclusive，但未明定空/未声明 required set，也未定义 `not_checked` 与已确认失败并存时聚合 availability status。本报告提出的处理规则需 RFC owner 确认；若采纳，应以局部 RFC 修订记录，避免实现各自解释。
3. **Exit mapping。** 本报告把 RFC §7.4 的 proposed 0/2/3 语义整理为可验收的契约；需记录架构接受这一冻结决定，再实现。

RFC 当前为 Accepted；上述内容是修订建议和实施前门槛，本轮未编辑它。

## 7. 尚未解决的问题及责任方

| 未决项 | 当前状态 | 责任方/决策者 | 阻塞影响 |
|---|---|---|---|
| 五类来源 stable ID 与 rename/move migration | 没有找到字段或合同；具体实体 Owner 未登记。 | 架构决策者确定 identity model；之后每个 Skill/Template/Gate/Tool/Workflow SSOT Owner 管生命周期。 | **硬阻塞：P1-A whitelist 为空。** |
| identity 持久化属于来源 SSOT 还是显式 scoped map | RFC §3.1/§12.2 留有选择，本任务禁止自行实施。 | RFC owner/Architecture Review；不能由 Adapter 作者暗定。 | **硬阻塞：无法在合规情况下派发稳定 ID。** |
| CLI dispatcher 归属及 route | 现有 `cli/main.py` 是 flat dispatcher，没有通用 JSON CLI。 | AIC CLI/dispatcher owner；具体 owner unknown。 | P1-A CLI 不应另建可执行入口；需一处最小 route 决策。 |
| 空 required condition 集合及混合 availability 规则 | RFC 有 not_checked 优先，完整聚合尚未规定。 | RFC owner/Architecture Review。 | Contract tests 无法唯一断言前需冻结。 |
| C7 非 Gate 工具 schema owner | 各 Tool Owner 原则明确，但 `tools/check.py` 未发现正式 schema/具体 owner。 | 对应 Tool Owner；未指派时由维护治理者指定。 | Schema-dependent verdict 只能 unknown/inconclusive。 |
| C8 legacy bypass 处置 | CRS 无权控制直调旧 runner。 | Gate Runner/Registry contract owner及绕过路径 caller owner；具名责任人需确认。 | 独立安全/正确性风险；不可计入 CRS P1 关闭。 |
| Runtime Prompt ID | 文件 identity owner 未知；phase ID 合约只适用于 phase。 | Template/Workflow contract owner；需要明确职责归属。 | Prompt 不能作为 P1-A stable entity；仅作为 caller input locator。 |

## 8. 最终判断

- **是否完成设计冻结：**状态/CLI/C7/C8 边界已形成可供评审的冻结建议；整体 P1-A 设计**未达到可实施冻结**，因为 stable identity 的来源与归属未决。
- **哪些来源具备 P1-A 条件：**严格白名单为空。五类候选当前均不合格。Runtime Prompt 仅能作为显式校验输入，不能登记成实体。
- **哪些问题阻塞 P1-A：**RFC identity persistence 决策；各 SSOT stable ID 与 Owner；CLI route owner；空 required set/availability 聚合契约。其中特别是前两项使任何实体 adapter 都不符合本轮规则。
- **是否需要 RFC 修订：**建议需要。至少澄清“无 source-native ID 时 CRS key 的持久化归属”及 availability edge-case；不修订、不重写其他架构。
- **是否建议进入 P1-A：****否。**先完成独立评审，解决 identity 规则并由来源 Owner 证明至少一个首批 SSOT 满足稳定性要求，再单独授权实施。若决策后仍无合格来源，应继续保持不实施。

## 证据索引与执行记录

- [RFC-0005 v0.2.2](../../rfc/RFC-0005-capability-resource-system.md)：状态/协议 §1.4、ID §3.1、SSOT Adapter §5、resolver §6、CLI §7、P0 mapping §10、open identity decision §12.2。
- [P0 调查报告 C1–C10](../maintenance/MAINTENANCE-2026-11-13.md)。
- 上一轮 [CRS P1 成熟方案与实施评审](CRS-P1-DESIGN-REVIEW.md)。
- Skill：`tools/skill_index.py`、`skills/*/SKILL.md`、`tools/repo-lint.py`、`config/skill-groups.yaml`。
- Runtime/Workflow：`templates/runtime/runtime-*.md`、`config/workflow-registry.yaml`、`config/workflows/*.yaml`、`workflows/*.md`、`tools/checks/workflow.py`、`tools/checks/phase_contract.py`、`governance/policies/phase-contract.md`。
- Gate/Tool：`config/main-chain-capabilities.yaml`、`tools/gate-runner.py`、`tools/gate-invoke.py`、`cli/services/machine_calls.py`、`tools/check.py`、`tools/format-check.py`、`tools/README.md`、`reports/proposals/P79-CONTRACT-EVALUATOR-V1.md`。
- 相关测试：`cli/tests/test_skills_contracts.py`、`test_gate_registry_alignment.py`、`test_gate_runner_faults.py`、`test_gate_invoke.py`、`test_checks_workflow_registry.py`、`test_phase_contract.py`。

本轮只读核查；未修改 RFC、代码、配置、测试或 SSOT，未运行任何工具/能力或测试，未启动 P1-A。仅创建本补充报告，等待独立评审。

---

## 创建归属说明（2026-12-06 补充）

本报告原始创建过程没有对应持久化 run-log；原评审依据部分来自当时会话上下文，未形成独立运行日志。2026-11-20 的维护 run-log `~/ws/ai-workspace/logs/maintain-20261120-182826.md` 记录了本报告归位、改名、脱敏、链接修复与索引登记；Project Owner 于 2026-12-06 授权按“保留在 `reports/` + 接受创建归属缺口”处置，并以本说明作为缺口披露。上述正文描述原始创作时点；本次归属补充与提交单独记录于 D5-03 run-log，不追溯修改历史评审结论。
