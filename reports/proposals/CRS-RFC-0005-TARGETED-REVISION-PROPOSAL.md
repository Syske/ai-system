# RFC-0005 定向修订提案

**状态：** Proposed Amendment — pending independent final review  
**适用基线：** RFC-0005 v0.2.2 (Accepted)  
**范围：** §3.1 稳定身份持久化；§7 JSON 状态聚合与 exit code；§12 对应 open decisions。  
**非授权：** 本提案不修改 Accepted RFC，不创建 identity mapping，不分配 CRS ID，不实施 P1-A。

## 执行摘要

建议对 RFC-0005 做一次定向修订，采用**混合身份机制**：来源 SSOT 有 Owner 保证稳定的 native ID 时直接使用；没有时，只允许经来源 Owner 和架构评审明确批准、由该来源 Owner 持久维护的 source-scoped identity map。CRS 只消费 ID，不分配或维护身份。Source Authority ID 的分配规则、跨已准入 authority 的唯一性边界及冲突处理由 Architecture/RFC Governance 定义；Source Owner 只在获批规则下维护其来源身份。Adapter 不得创建、推断或分配 Authority ID。此规则不创建 Authority Registry，也不表示现有 Owner 已完成登记。无明确 Owner 或治理责任的来源不具备 stable-ID 准入条件。

映射只保存身份与当前来源 locator 的 crosswalk，不复制 Capability/Resource 的描述、命令、依赖或状态；它是特定 source authority 的身份依据，不是 CRS 全局注册表。Native ID 与 mapping ID 的切换必须审查和留存旧/新身份载体、实体连续性证据、原因及来源版本；已确认同一实体时 CRS stable identity 不变；连续性无法证明时阻止解析并交由 Owner 决定。

JSON 状态建议在 §7 增加完整的 required-condition 聚合顺序和 `source_coverage` 的 complete/partial/failed 语义。尤其是：未请求 availability 与已请求但结果未知分开；任一 required condition 为 `not_checked` 时 verdict 必为 `inconclusive`；空/未定义 required 集合不 vacuous-pass；resolution 阶段来源失败为 `resolution_status:error`，但 availability 阶段单独失败不覆盖已经成功的 `resolved`。CLI exit code 0/2/3 沿用 RFC §7.4 建议，明确 `not_found`、ambiguity 和业务 verdict 不决定进程退出码；incomplete source coverage 按 exit 3 标示。

## 1. 当前规范问题定位

### §3.1：稳定身份分配和持久化未闭环

当前 §3.1 规定 ID 是 CRS stable mapping identifier，优先 source-native stable ID，否则可以分配 CRS mapping key；同时说不要求修改 SSOT，路径不是 ID，重命名时尽可能保留 ID，但 migration policy 留待评审。它没有规定谁分配、mapping 持久化在哪里、谁审阅变化，也没有定义删除、恢复、冲突和审计规则。§12.2 第 3 项把“path-derived 或 assigned mapping ID”及“如何不成为 another SSOT”留作 open decision。

现有 [CRS-P1A-DESIGN-FREEZE.md](../assessments/CRS-P1A-DESIGN-FREEZE-ASSESSMENT.md) 的定向矩阵检查了 Skill Index、Runtime Prompt、Gate Registry、Tool、Workflow：目前没有来源类别显示出跨 rename/move 稳定的实体 ID 合约。现有 `name == directory`、Gate self-reported name 相等和 Workflow 路径绑定都是一致性/引用规则，不是 ID 迁移保证。P79 记录的 Gate 命名不一致导致无法执行，是名称不能被当作持久身份的具体证据。

### §7：聚合结果和边界情况未完全确定

§7.1 已区分 unknown/not_checked/unsupported，并规定任一 required `not_checked` 时 verdict 为 `inconclusive`。但尚未定义：空/未定义 required 集合；not_checked 与确认失败共存时整体 availability_status；检查期间的 source read failure；source read failure 出现在 resolve 阶段还是 availability 阶段；各 condition 与聚合 verdict 的关系。§7.4 的 exit 0/2/3 目前仍写作 proposed mapping，且 exact mapping 留待评审。

## 2. 核心议题一：身份持久化机制比较

| 方案 | 身份连续性 | SSOT 修改成本 | Owner/责任边界 | 迁移、兼容与审计 | 对现有来源侵入 | 判断 |
|---|---|---|---|---|---|---|
| **A. 原生 ID** | 若来源定义 immutable ID 且测试/治理禁止重用，跨 rename/move 最直接可靠。Adapter 仅读取该 ID。 | 需要各来源分别增加/维护字段；已有冻结格式（如 Gate contract）需单独批准变更。 | 最清晰：source SSOT Owner 分配和维护；CRS 不持有身份。当前若无 ID owner 则仍不可准入。 | 来源自身变更历史可审计；删除/恢复/重建规则仍需统一规范。跨来源引用/迁移由来源 owner 管理。 | 对现有 schema、文档、registry 的侵入可能较大，且治理/发布周期分散。 | 作为首选。已有 durable native ID 时复杂度最低；无 ID 时不得假定它存在。 |
| **B. 来源级显式持久化映射** | 可以在来源名称/路径变化时保留已分配 ID，前提是 Owner 明确更新 crosswalk 并通过变更审查。 | 无需把字段插入每个来源格式，但要新建/维护一个 source-scoped identity artifact。 | 映射由对应 SSOT Owner 管理；CRS adapter 只读消费。需要指定 source authority Owner 和 mapping reviewer。 | 可在源代码版本控制中记录旧/新 locator、原因、review 和 tombstone；需增加 collision、重复和迁移验证。 | 中等：来源内容格式不变，但每个来源多一份受控身份文件。可能与来源解析同时维护。 | 对无法改原生 schema 的旧来源有用。若无 owner、审计或明确边界，会变成隐式 side registry，不能采用。 |
| **C. 混合：A 优先、B 受控兜底** | native ID 对应连续性最好；无 ID 时，由 source-scoped mapping 显式维持同等稳定性。 | 仅无 native ID 的来源承担 sidecar 治理成本；可逐个来源决定是否值得接入。 | Architecture/RFC Governance 定义 Source Authority ID 分配/CRS-admitted authority set 内唯一性/冲突规则；Source Owner 在获批规则下维护实体身份；CRS/Adapter 不分配身份。 | 两种机制共享同一生命周期、墓碑、collision、native↔mapping migration 和 audit 规则；切换须证明实体连续且保留原 CRS stable identity。 | 渐进式，不要求一次改完全部 SSOT；但确实增加少量 source-scoped identity 元数据。 | **推荐。** 在不建 Authority Registry 或 CRS 全局 Registry 的条件下兼顾原生权威和遗留来源接入；未有 owner/治理证据的来源仍不准入。 |

### 推荐机制及非目标

**推荐方案 C（混合）。** CRS 不成为身份 Owner。Architecture/RFC Governance 定义 Source Authority ID 的分配格式、唯一性边界和冲突处理；Source Owner 不自行创建 authority ID，只在获批规则下维护其来源实体身份。唯一性以所有获准 CRS source authorities 的身份为边界；治理通过已审阅的 source admission/identity records 核对，不在本提案中创建 Authority Registry。若标识冲突或治理无法确认唯一性，来源不得准入，不能由 Adapter 自动加后缀或重命名解决。对每个 source authority：

1. 先确认 SSOT 是否已有具备稳定性合同的原生 ID。仅存在名称/key 不足以认定为稳定 ID。
2. 若没有原生 ID，来源 Owner 可提出 source-scoped mapping；需架构评审批准该来源 authority、映射存放位置和 schema，Owner 负责后续变更。
3. Mapping 只承载：canonical entity ID、当前及历史 Carrier ID/native key/locator、显式旧 locator/alias（需要时）、lifecycle/tombstone、变更记录 reference，以及其所属的 approved Source Authority ID reference。不得复制 source 的 capability/resource 属性。
4. Adapter 版本/名称只进入 provenance，不进入 stable ID 或映射 key。
5. Source Authority ID 由 Architecture/RFC Governance 按定义规则分配并在获批 Source Admission Identity Record 中留痕；该 record 不存储 entity identity。Native-ID 路径由 Source SSOT 维护实体 Carrier ID 及稳定性；fallback 路径由 Identity Map 维护 canonical entity ID 与 Carrier ID crosswalk。Adapter 只读取获批身份载体，不得自行创建、推断、补齐或分配 authority/entity ID。
6. Native ID 与 mapping ID 切换前，Source Owner 和 Architecture Owner 必须共同审查。迁移记录至少列旧 Carrier ID、旧 Canonical CRS ID、新 Carrier ID、保持相同实体的证据、迁移原因、来源版本/修订和批准者。若是同一逻辑实体，既有 Canonical CRS ID 保持不变，由新载体 Owner 维护新 Carrier ID 到该 canonical identity 的 crosswalk；若无法证明连续性，拒绝解析并返回 identity migration ambiguity/error，等待 Owner 决定。Adapter 重构不得触发新的 Canonical CRS ID。
7. 未明确 Source Owner、authority ID 治理责任或持久化依据的来源不准入；不得因 P1-A 排期而降低门槛。

**同一 Source Authority 内的实体身份唯一性：** canonical entity ID 的唯一性检查覆盖该 Authority 下所有已准入 Carrier，不按 carrier type 分开。Native/native、mapping/mapping、native/mapping 中同一 canonical entity ID 若绑定到不同实体或关系无法确认，均阻止准入或解析；Adapter 不得改名、追加后缀或按优先级选择来消除冲突。多个 Carrier ID 仅可在 R6 审批与连续性证据确认它们指向同一逻辑实体时共享一个 canonical entity identity；这是合法跨载体迁移/alias，不是 distinct-entity collision。Retired/tombstoned canonical entity ID 不得分配给不同的新实体。

B 不是普通 CRS Registry 的改名版本：它是**按 source authority 隔离、由源 Owner 管理、只保存身份 crosswalk 的持久化对象**。来源 SSOT 继续独占内容/行为字段；identity map 仅回答“这个来源实体对应哪个稳定身份”。但这仍是身份数据的权威来源，必须在 RFC 中明确批准，不能仅凭实现者判断“不是第二 SSOT”。

### 四类身份职责与 ID 术语

- **Source SSOT** owns Capability/Resource business content. On the native-ID path, it also owns entity identity and the stability contract for its native ID. A qualifying native ID remains native; the adapter MUST NOT convert it to a mapping merely to normalize implementation.
- **Source-scoped Identity Map** is used only on the explicitly approved fallback path when the SSOT has no qualifying durable native ID. It maintains the canonical entity identity and the crosswalk to current/previous carrier IDs and locators. It MUST NOT copy Capability/Resource business attributes or act as a CRS-wide business registry.
- **Source Admission Identity Record** records the governed Source Authority ID, Source Owner, admission status, and governance decisions. It MUST NOT maintain or replace per-entity identity; that remains with the Source SSOT or, on fallback, the Identity Map.
- **CRS Adapter** reads the approved carrier and its owner-governed canonical identity relationship. It MUST NOT infer, allocate, rewrite, repair, or silently substitute identity values.

**Carrier ID** means the current source-native ID or approved mapping-carrier ID used by the adapter to identify an entity in its source. **Canonical CRS ID** means the externally returned stable identifier, formed as `<Source Authority ID>/<canonical entity ID>`. On first admission, the canonical entity ID comes from the qualifying native ID or the approved fallback map. On a later carrier change, the new Carrier ID is cross-referenced to the existing Canonical CRS ID under the applicable identity owner; it MUST NOT mint a replacement Canonical CRS ID. The Authority ID is governed separately and is not an entity Carrier ID.

### 推荐 ID 形状（提案，不是真实分配）

建议 Canonical CRS ID 使用两个身份部分：`<stable-authority-id>/<canonical-entity-id>`。native-ID 路径中，Source SSOT 提供并保证 canonical entity ID 的稳定性；fallback 路径中，获批 Identity Map 维护 canonical entity ID 及 Carrier ID crosswalk。CRS 只做协议规定的确定性编码，不分配任何身份。每个身份部分由其相应责任方按治理规则持久保存并禁止重用；最终字符串编码、大小写和转义规则应在 protocol contract review 中固定。**显示名称、路径、filename、Adapter name/version 均不是 ID 组成部分。** 本提案不创建 authority 清单、map 或实际 ID。

### ID 生命周期责任模型

| 事件 | 推荐处理 | 责任/审计 |
|---|---|---|
| 新实体创建 | Native-ID 路径由 Source SSOT 建立并维护稳定 native Carrier ID；fallback 路径由获批 Identity Map 建立 canonical entity ID。Canonical CRS ID 由该 entity identity 与 approved Source Authority ID 组合确定，CRS/Adapter 不分配。 | Source Owner 留存分配依据；fallback map 变更需 review。 |
| rename / move / reparent（authority 不变、实体连续） | 保留 Canonical CRS ID 和 owner-governed Carrier ID；更新当前 locator，旧引用可保留为有生命周期的 alias。 | Native 路径由 Source SSOT 记录；fallback 路径由 Identity Map 记录。Source Owner 留存旧/新值、原因和版本。 |
| source refactor / Adapter 替换或升级 | Carrier ID 与 Canonical CRS ID 不变；若使用 fallback map，其 identity crosswalk 不因 Adapter 变更而改变。 | Contract evidence 以相同 SSOT 身份运行不同 Adapter 版本，确认 ID 不因 Adapter refactor 而重建。 |
| Source Authority ID 分配/冲突 | Architecture/RFC Governance 定义唯一性边界和分配规则，并在获批的 source-admission identity record 留痕；不得在本轮创建 Authority Registry。Source Owner 只维护本 authority 下的实体身份。 | 架构治理审阅 ID 冲突；冲突或无法证实唯一性时拒绝准入，不允许 Adapter 改写/加后缀消歧。 |
| Native ID ↔ mapping ID 切换（同一实体） | Source Owner 与 Architecture Owner 审批；记录旧 Carrier ID、旧 Canonical CRS ID、新 Carrier ID、连续性证据、原因和来源版本。Canonical CRS ID 保持不变；crosswalk 由新载体的治理 Owner 维护（native 路径为 Source SSOT，fallback 路径为 Identity Map）。 | Migration record 可回溯审批与来源版本。 |
| Native ID ↔ mapping ID 切换（无法证明连续） | 阻止解析/迁移，不自动继承旧 ID；返回 identity migration ambiguity/error，等待 Owner 决策。 | 记录失败判断和所缺证据；不得先产生新 ID 再静默切换。 |
| 删除/退役 | 标记 retired/tombstone，保留 ID 与最少审计记录；不立即释放可重用。 | Owner 确认退役；保留期限和隐私政策需由 governance 定义。 |
| 同一逻辑实体恢复 | 只有 Owner 审核确认身份连续才恢复原 ID。 | 记录 restore decision 和 prior tombstone reference。 |
| 删除后新建的不同实体 | 分配新 ID；不因同名、同路径或复用 native name 而复活旧 ID。 | Owner 审核新旧实体关系。 |
| identity 冲突/重复映射/跨载体冲突 | 同一 Authority 内 canonical entity ID 对不同实体重复，或无法区分重复与合法迁移时，Adapter 报 identity conflict，返回 error/ambiguous；不得 last-write-wins、改名、加后缀或选择任一 ID。已退役 ID 不得复用。 | Owner 修复 SSOT/map；留存冲突诊断和审计记录。冲突准入证据包括 native/native、mapping/mapping、native/mapping collision 与 retired-ID non-reuse 检查；R6 证明连续的同实体迁移应通过并保留 canonical ID。 | |
| authority 本身实质变更/转移 | 默认保留既有身份 authority；只有经过架构评审认定身份责任已实质迁移时才做显式迁移，旧 ID 保留 tombstone/redirect。 | 原/新 source Owner 与架构 Owner 共同审批；映射迁移可审计、可回溯。 |

## 3. 核心议题二：JSON 状态与聚合规则

### 六个字段的独立语义

| 字段 | 规范定义（建议文本含义） |
|---|---|
| `resolution_status` | `resolved`、`not_found`、`ambiguous`、`invalid_reference`、`not_checked`、`error`。仅描述目标身份/引用解析。来源读取失败只有在它阻止当前解析时才令其为 `error`；解析已成功后发生的 availability-only 读取错误不得覆写 `resolved`。 |
| `availability_status` | 整体 required conditions 的 roll-up：`available`、`unavailable`、`incompatible`、`unknown`、`not_checked`、`unsupported`。不由 `resolution_status` 推导。没有请求检查时为 `not_checked`；请求过但信息不足时按聚合规则为 `unknown`/`unsupported`。 |
| `execution_status` | 对所有 CRS 查询为 `not_requested`。仅授权 executor 报告 `not_started`、`running`、`succeeded`、`failed`、`cancelled`、`unknown`。 |
| `verdict` | `pass`、`fail`、`inconclusive`、`not_run`。它回答本次是否完成并通过检查，不表示解析/CLI 成败。未请求 Availability 时 `not_run`。 |
| `evidence` | 一个结果或 condition 的证据：source authority/reference、实际检查类型、观察结果、观察时间；可用时包含 source revision/fingerprint。未做的检查不能有成功或失败证据。 |
| `diagnostics` | 错误/不完整/歧义的机器可读解释：稳定 code、severity、阶段、reference/source、message；诊断不能替代或隐式改写 outcome fields。 |

**Condition 状态：**每个 required condition 独立取 `available`、`unavailable`、`incompatible`、`unknown`、`unsupported`、`not_checked` 之一，并带本 condition 的 evidence/diagnostic。拒绝读取或确认资源缺失可以是 `unavailable`；环境/版本不适配是 `incompatible`。`unknown` = 执行了检查但仍无法确定；`unsupported` = 当前机制不能评估；`not_checked` = 此项未执行检查。它们不是彼此别名，也不等价于 `confirmed_false`。

### Availability aggregate status 规则

Availability status 描述已知条件 roll-up；verdict 另行按判定优先级计算。为保留“已知阻塞事实”和“检查是否完整”两类信息，建议 roll-up 顺序如下：

1. 未请求 Availability：`availability_status:not_checked`。
2. 检查已请求，但 required 集合为空、未定义或无法确认：`unknown`。
3. 否则，任一 condition=`unavailable` → `unavailable`。
4. 否则，任一 condition=`incompatible` → `incompatible`。
5. 否则，任一 condition=`unknown` 或 `not_checked` → `unknown`。
6. 否则，任一 condition=`unsupported` → `unsupported`。
7. 仅当集合非空且所有 required conditions=`available` → `available`。

这允许例如 `availability_status:unavailable` 与 `verdict:inconclusive` 同时出现：某项已有 confirmed blocker，但另一 required 条件是 `not_checked`，最终 verdict 依明确优先规则必须为 inconclusive。Condition-level 状态和证据仍完整保留，不能用 aggregate 覆盖它们。

### Verdict 判定优先级

从高到低，Availability 已被请求且目标可供检查时：

1. Required set 空、未定义或不能确定 → `inconclusive`，禁止 vacuous pass。
2. 任一 required condition=`not_checked` → **`inconclusive`，无条件优先**，即使另一个 condition 已确认 unavailable/incompatible。
3. 否则，任一 required condition 已确认 `unavailable` 或 `incompatible` → `fail`。
4. 否则，任一 required condition=`unknown` 或 `unsupported` → `inconclusive`。
5. 否则，至少一个 required condition 且全部=`available` → `pass`。

没有请求检查时固定 `verdict:not_run`；不能因为 `resolution_status:resolved` 而改变。`execution_status` 在所有这些查询中固定为 `not_requested`。

### 完整决策表

| 请求/条件情况 | `resolution_status` | 聚合 `availability_status` | `execution_status` | `verdict` | `source_coverage` | Exit |
|---|---|---|---|---|---|---:|
| 唯一解析成功；未请求检查 | `resolved` | `not_checked` | `not_requested` | `not_run` | `complete` | 0 |
| 引用不存在，且请求范围完整 | `not_found` | `not_checked` | `not_requested` | `not_run` | `complete` | 0 |
| 多个候选无法消歧，且请求范围完整 | `ambiguous` | `not_checked` | `not_requested` | `not_run` | `complete` | 0 |
| 检查已请求，全部 required conditions available | `resolved` | `available` | `not_requested` | `pass` | `complete` | 0 |
| 一项 confirmed unavailable，其余已检查且无其他未决项 | `resolved` | `unavailable` | `not_requested` | `fail` | `complete` | 0 |
| 一项 confirmed incompatible，其余已检查且无其他未决项 | `resolved` | `incompatible` | `not_requested` | `fail` | `complete` | 0 |
| 一项 unknown，检查已执行且来源覆盖完整 | `resolved` | `unknown` | `not_requested` | `inconclusive` | `complete` | 0 |
| 一项 unsupported，unsupported 结论已明确返回且来源覆盖完整 | `resolved` | `unsupported` | `not_requested` | `inconclusive` | `complete` | 0 |
| 一项 required not_checked，其他来源至少部分成功 | `resolved` | `unknown` | `not_requested` | `inconclusive` | `partial` | 3 |
| not_checked 与 confirmed unavailable 同时存在 | `resolved` | `unavailable` | `not_requested` | **`inconclusive`** | `partial` | 3 |
| required 集合空/未定义，但来源已完整读取并明确报告为空/未定义 | `resolved`（如身份已解析） | `unknown` | `not_requested` | `inconclusive` | `complete` | 0 |
| Source A/B reads/parses 成功，但 requested required check 未完成且无请求可用的可信领域观察（Availability-only，未请求 resolution） | `not_checked` | `unknown` | `not_requested` | `inconclusive` | `failed` | 3 |
| Source A 完成读取并确认无匹配，Source B 读取失败；Availability 未请求 | `error` | `not_checked` | `not_requested` | `not_run` | `partial` | 3 |
| Resolve 必需的所有来源读取失败且无可信观察；未请求 Availability | `error` | `not_checked` | `not_requested` | `not_run` | `failed` | 3 |
| Resolve 必需的所有来源读取失败且无可信观察；已请求 Availability | `error` | `unknown` | `not_requested` | `inconclusive` | `failed` | 3 |
| Resolve 来源失败但仍保留可信可用的部分观察；未请求 Availability | `error` | `not_checked` | `not_requested` | `not_run` | `partial` | 3 |
| Resolve 成功后，仅 Availability 来源读取失败 | `resolved` | `unknown` | `not_requested` | `inconclusive` | `partial` | 3 |

### Source failure 的阶段边界

“来源读取失败令 `resolution_status:error`”适用于**解析阶段必需来源无法读取，因此无法确认引用身份**的情况。若解析已从其权威来源成功、后续仅 availability probe 的来源读取失败，则 resolution 仍是 `resolved`；该 condition 记 `unknown` 并附 source-read diagnostic，aggregate 为 `unknown`，verdict 为 `inconclusive`。若 Resolve 期间一个来源成功返回可信观察、另一个来源失败，则 resolution 可为 `error`，但 coverage 必须为 `partial`；只有所有必要来源均失败且无可信可用观察时 coverage 才为 `failed`。

### Source failure 与 source_coverage 的阶段边界

`source_coverage.status` 的值为 `complete`、`partial` 或 `failed`，描述本次请求中 source/check 工作单元的完成与可信观察覆盖；不替代 resolution/availability/verdict。

- **工作单元类型：** `source` 表示一个来源读取或解析单元；`check` 表示一个具体 required condition，或一个明确请求的 capability-check 操作（例如建立/评估 Availability required-condition set）。一次请求可含多种单元，同一来源读取成功不等于其每项 check 都已执行。
- **`requested`：** 本次请求要求完成的全部 source/check units。每项须能辨别 `kind`（`source` 或 `check`）及单元 ID；check 项还应指明其条件/能力标识，必要时关联来源。
- **`succeeded`：** 已成功完成的 units；“成功”指读取/解析或执行检查操作已完成，不表示业务结果为正向。已执行并返回 `unknown`、`unavailable` 或明确 `unsupported` 的 check 仍属完成；有证据的 no-match 也算 source 单元完成。但 source unit 操作完成本身不自动构成可信、可用于本次请求的领域观察。
- **`incomplete`：** 未完成的 units；每项必须可辨别类型和单元 ID，并说明未完成原因。source 读取失败列为 source 单元；已读来源上跳过/未完成的检查列为 check 单元。具体序列化键及 JSON Schema 留待实现设计。
- **`complete`：** 所有 `requested` source/check units 均已完成。
- **`partial`：** 至少有一项与请求相关、可信且可用于支持本次请求的领域观察来自已完成单元，同时至少一项 requested unit 未完成。
- **`failed`：** 本次请求无法产生足以支持其 requested scope 的可信、可用观察，且没有这样的观察可供使用。包括所有必要 source reads/parses 失败；也包括 source reads/parses 成功，但 required checks 未执行或无法完成、且没有产生任何本次请求可用的可信领域观察。

未请求的 Availability 不产生 check unit，也不使 resolution-only 请求变成 partial。已请求但未执行的 required condition 必须作为 incomplete check unit；实际执行后得到 `unknown`/`unsupported` 则该 check unit 属于 succeeded。场景 A：Source A 完成读取并确认无匹配，Source B 读取失败；Source A 的 no-match 是可信局部观察，因此 coverage 必须为 `partial`，不得据此返回全局 `not_found`。场景 B：所有必要 source units 均读取/解析失败且无可信观察，coverage 必须为 `failed`。场景 C：Source A/B reads/parses 均成功，但 required check 未完成且没有任何可用于支持本次请求的可信领域观察；source units 虽列入 `succeeded`，coverage 仍必须为 `failed`，Exit 3。成功完成 source read/parse 不会自动把 `failed` 升为 `partial`。

只要至少有一个本次请求可用的可信领域观察，并且仍有 requested unit 未完成，即使其他 source/check units 均已成功，也必须标为 `partial`；不得把同一组观察在其他章节改判为 `failed`。

Resolve 阶段必需来源读取失败时，resolution 返回 `error`。Availability 未请求时保持 `availability_status:not_checked` / `verdict:not_run`；已请求但 required set 无法建立时，返回 `unknown` / `inconclusive`，不虚构 condition。coverage 按 source/check units 和可用观察判定：所有必要来源失败且无可信观察为 `failed`；source reads 成功但 required checks 未完成且没有请求可用观察也为 `failed`；若仍有已完成来源/检查提供可信可用观察则为 `partial`。Availability probe 阶段单独读取失败且 resolve 已成功时，resolution 必须保留 `resolved`；失败 source unit 与受影响的 check unit 分别列入 incomplete，condition 为 `unknown` 并附 source-error diagnostic，aggregate 为 `unknown`、verdict 为 `inconclusive`，coverage 为 `partial`。不得把任一阶段的读取失败降格成 `not_found`。

`not_found` 只有在本次相关查询范围内所有 source units 都完成、且 `source_coverage.status` 为 `complete` 时才是可信结论。若来源覆盖不全，也不得在未读来源可能改变唯一性结论时报告 `resolved`。`partial` 或 `failed` 表示未获得完整可信领域响应，进程 exit 3；诊断 envelope 必须列明各类 requested/succeeded/incomplete units。缓存、fingerprint 和 freshness 策略不在本提案范围内。


### JSON 语义示例

以下仅示意状态组合及 source/check unit 分类，不冻结 `source_coverage` 的完整 JSON Schema 或最终字段编码。

**A. Availability 未请求：**

```json
{
  "protocol_version": "crs.cli.v1",
  "request_id": "req-example-availability-not-requested",
  "resolution_status": "resolved",
  "availability_status": "not_checked",
  "execution_status": "not_requested",
  "verdict": "not_run",
  "result": {"id": "<stable-crs-id>"},
  "evidence": [{"source": "<authority-ref>", "kind": "exact-identity-match", "observed_at": "<RFC3339>"}],
  "diagnostics": [],
  "source_coverage": {"status": "complete", "requested": [{"kind": "source", "id": "<authority-ref>"}], "succeeded": [{"kind": "source", "id": "<authority-ref>"}], "incomplete": []},
  "observed_at": "<RFC3339>"
}
```

**B. 已确认 blocker 与未检查条件共存：**

```json
{
  "protocol_version": "crs.cli.v1",
  "request_id": "req-example-incomplete-check",
  "resolution_status": "resolved",
  "availability_status": "unavailable",
  "execution_status": "not_requested",
  "verdict": "inconclusive",
  "result": {"id": "<stable-crs-id>"},
  "conditions": [
    {"id": "target-exists", "status": "unavailable", "evidence": [{"source": "<workspace-root>", "kind": "filesystem-stat", "result": "confirmed-absent", "observed_at": "<RFC3339>"}]},
    {"id": "runtime-readable", "status": "not_checked", "evidence": []}
  ],
  "evidence": [],
  "diagnostics": [{"code": "REQUIRED_CONDITION_NOT_CHECKED", "severity": "warning", "reference": "runtime-readable"}],
  "source_coverage": {"status": "partial", "requested": [{"kind": "source", "id": "<workspace-root>"}, {"kind": "source", "id": "<runtime-observer>"}, {"kind": "check", "id": "target-exists", "source": "<workspace-root>"}, {"kind": "check", "id": "runtime-readable", "source": "<runtime-observer>"}], "succeeded": [{"kind": "source", "id": "<workspace-root>"}, {"kind": "source", "id": "<runtime-observer>"}, {"kind": "check", "id": "target-exists", "source": "<workspace-root>"}], "incomplete": [{"kind": "check", "id": "runtime-readable", "source": "<runtime-observer>", "reason": "required condition not checked"}]},
  "observed_at": "<RFC3339>"
}
```

**C. Resolve source error，未请求 Availability（Exit 3）：**

```json
{
  "protocol_version": "crs.cli.v1",
  "request_id": "req-example-resolve-error-not-requested",
  "resolution_status": "error",
  "availability_status": "not_checked",
  "execution_status": "not_requested",
  "verdict": "not_run",
  "result": null,
  "evidence": [],
  "diagnostics": [{"code": "SOURCE_READ_ERROR", "severity": "error", "stage": "resolution", "source": "<authority-ref>"}],
  "source_coverage": {"status": "failed", "requested": [{"kind": "source", "id": "<authority-ref>"}], "succeeded": [], "incomplete": [{"kind": "source", "id": "<authority-ref>", "reason": "resolution source read failed"}]},
  "observed_at": "<RFC3339>"
}
```

**D. Resolve source error，已请求 Availability（Exit 3）：**required set 无法建立，按空/未定义集合规则返回 unknown/inconclusive。

```json
{
  "protocol_version": "crs.cli.v1",
  "request_id": "req-example-resolve-error-check-requested",
  "resolution_status": "error",
  "availability_status": "unknown",
  "execution_status": "not_requested",
  "verdict": "inconclusive",
  "result": null,
  "conditions": [],
  "evidence": [],
  "diagnostics": [
    {"code": "SOURCE_READ_ERROR", "severity": "error", "stage": "resolution", "source": "<authority-ref>"},
    {"code": "REQUIRED_CONDITION_SET_UNAVAILABLE", "severity": "warning"}
  ],
  "source_coverage": {"status": "failed", "requested": [{"kind": "source", "id": "<authority-ref>"}, {"kind": "check", "id": "availability-required-condition-set"}], "succeeded": [], "incomplete": [{"kind": "source", "id": "<authority-ref>", "reason": "resolution source read failed"}, {"kind": "check", "id": "availability-required-condition-set", "reason": "required condition set could not be established"}]},
  "observed_at": "<RFC3339>"
}
```

**E. Resolve 成功，仅 Availability probe source error（Exit 3）：**

```json
{
  "protocol_version": "crs.cli.v1",
  "request_id": "req-example-availability-probe-error",
  "resolution_status": "resolved",
  "availability_status": "unknown",
  "execution_status": "not_requested",
  "verdict": "inconclusive",
  "result": {"id": "<stable-crs-id>"},
  "conditions": [
    {"id": "runtime-readable", "status": "unknown", "evidence": [{"source": "<availability-source>", "kind": "source-read-error", "observed_at": "<RFC3339>"}]}
  ],
  "evidence": [{"source": "<identity-source>", "kind": "exact-identity-match", "observed_at": "<RFC3339>"}],
  "diagnostics": [{"code": "SOURCE_READ_ERROR", "severity": "error", "stage": "availability", "source": "<availability-source>"}],
  "source_coverage": {"status": "partial", "requested": [{"kind": "source", "id": "<identity-source>"}, {"kind": "source", "id": "<availability-source>"}, {"kind": "check", "id": "runtime-readable", "source": "<availability-source>"}], "succeeded": [{"kind": "source", "id": "<identity-source>"}], "incomplete": [{"kind": "source", "id": "<availability-source>", "reason": "availability probe source read failed"}, {"kind": "check", "id": "runtime-readable", "source": "<availability-source>", "reason": "check could not run because its source read failed"}]},
  "observed_at": "<RFC3339>"
}
```

**F. Source reads 成功但 requested check 未完成，且无本次请求可用观察（Exit 3）：**这是 Availability-only 请求；本次不请求 resolution。source unit 操作成功，但没有完成 required check，也没有产生足以支持该请求的可信领域观察，因此 coverage 为 `failed`，不是 `partial`。

```json
{
  "protocol_version": "crs.cli.v1",
  "request_id": "req-example-check-failed-no-observation",
  "resolution_status": "not_checked",
  "availability_status": "unknown",
  "execution_status": "not_requested",
  "verdict": "inconclusive",
  "result": null,
  "conditions": [{"id": "runtime-readable", "status": "not_checked", "evidence": []}],
  "evidence": [],
  "diagnostics": [{"code": "REQUIRED_CONDITION_CHECK_INCOMPLETE", "severity": "error", "reference": "runtime-readable"}],
  "source_coverage": {"status": "failed", "requested": [{"kind": "source", "id": "<source-a>"}, {"kind": "source", "id": "<source-b>"}, {"kind": "check", "id": "runtime-readable", "source": "<source-a>"}], "succeeded": [{"kind": "source", "id": "<source-a>"}, {"kind": "source", "id": "<source-b>"}], "incomplete": [{"kind": "check", "id": "runtime-readable", "source": "<source-a>", "reason": "required check could not complete and yielded no usable observation"}]},
  "observed_at": "<RFC3339>"
}
```

三个 source-error 场景的字段组合必须保持一致：Resolve error + 未请求检查为 `error/not_checked/not_run`；Resolve error + 已请求检查为 `error/unknown/inconclusive`；Resolve 成功 + Availability probe error 为 `resolved/unknown/inconclusive`。三个场景的 `execution_status` 均为 `not_requested`。示例 F 是额外的 coverage 失败场景，不改变上述阶段化 source-error 组合。

## 4. Exit Code 语义（§7.4 建议文本）

| Exit code | 建议规范含义 | 不代表什么 |
|---:|---|---|
| `0` | 合法 CRS 请求已处理并返回完整、可信的领域响应；包括 coverage complete 的 `not_found`、`ambiguous`、`invalid_reference`、availability `fail` 或 `inconclusive`。 | 不表示实体一定解析成功或 verdict pass。 |
| `2` | CLI 语法、参数或请求 JSON 格式无效，未形成有效领域查询。 | 不表示工具/业务检查 fail。 |
| `3` | Source/Adapter/internal error 或请求范围未完成时返回 `source_coverage:partial`/`failed`；包括 source reads 成功但 required checks 未完成、且无请求可用可信观察的 `failed`。即使附有部分诊断 envelope 仍返回 3。envelope 必须标明 status 及各类 unit 的完成/未完成情况。 | 不编码 verdict；业务 verdict 独立放在 JSON。 |

不新增 exit code。`source_coverage:complete` 且请求得到完整可信领域响应时 exit 0；CLI 语法/格式无效且未形成查询时 exit 2。`source_coverage:partial` 或 `failed` 时 exit 3，包括 source reads/parses 虽然成功，但 required checks 未完成且没有本次请求可用可信观察的情况。Exit codes 不编码 verdict。

## 5. 三种身份机制对现有来源的准入影响

以下基于当前 [P1-A Identity Matrix](../assessments/CRS-P1A-DESIGN-FREEZE-ASSESSMENT.md)；未假设来源已有稳定 ID。采用混合方案后，当前均**不自动准入**。各来源还需有由 Architecture/RFC Governance 按批准规则分配的 Source Authority ID；本报告不声称该 ID 已分配，也不创建 Authority Registry。来源 Owner 只对其来源下的实体 native ID/mapping 负责。

| 来源 | 当前证据 | 原生 ID 路径（A）重新申请条件 | Source-scoped mapping 路径（B fallback）重新申请条件 | 当前准入 |
|---|---|---|---|---|
| Skill Index | `skill_index.py` 枚举路径；Skill `name` 与目录名关联，未发现跨改名 stable ID 合约。 | Skill/Skills SSOT Owner 为每个 Skill 定义 immutable ID，并提供唯一性/rename/retire 测试。Owner 当前未知，需治理指定。 | Skills Owner 在其负责的 source domain 持久维护受控 mapping；声明 Skill path/name 只是当前 locator。 | **排除**，待 Owner 与证据。 |
| Runtime Prompt | 文件本身无 ID frontmatter；Workflow binding 通过 `runtime:` path 指向；phase IDs 只标识内部阶段。 | Template/Runtime Owner 在权威 binding/SSOT 定义 Runtime document ID 及移动规则。具体 owner 未知。 | Template Owner 维护仅含 runtime identity 和 locator 的 sidecar；不得以文件名作为 ID。 | **作为实体排除**；继续允许作为显式 input locator。 |
| Gate Registry | `gates.<gate_set>` 和 Gate `name` 是 key/name；P79 已记录名称不一致导致执行失败，无迁移 ID。 | Gate Registry/Contract Owner 在批准的 Gate SSOT schema 中加入 stable `gate_set_id`/`gate_id`，验证兼容性。合同改变需单独批准。 | Gate Registry Owner 管理与 gate registry source-scoped identity map；保留 ID 并更新 gate name/cmd locator。 | **排除**，需合约 Owner/审计规则。 |
| Tool | `tools/*.py` 文件名、README 文件名、Gate `cmd` 路径；无 per-tool durable ID/Owner。 | 每个 Tool Owner 在其权威 tool metadata 里定义稳定 ID，并维护其 lifecycle/output contract。Owner 需先被登记。 | 指定 tool catalog Owner 为每个明确纳入的 Tool 维护 scoped map；mapping 不复制 invocation/schema。 | **排除**，无具体身份 Owner。 |
| Workflow | Registry key、binding name/path、Workflow frontmatter/name 等多个 name carrier；无 workflow durable ID。 | Workflow Registry/Workflow Owner 在 registry/binding SSOT 定义 immutable workflow ID，且验证各 carrier 对齐。 | Workflow Registry Owner 管理 source-scoped map；重命名更新 path/name aliases，保留 ID。 | **排除**，身份 Owner 未指定。 |

Source admission evidence and contract-test acceptance criteria MUST include Owner declarations, persistence rules, uniqueness negative cases, rename/move/reparent lifecycle cases, Adapter replacement invariance, deletion/restoration/conflict handling, and these collision/non-reuse categories: native/native, mapping/mapping, native/mapping, and retired-ID non-reuse. A valid R6 carrier migration with continuity evidence and approval MUST preserve the existing Canonical CRS ID and MUST NOT be misclassified as a distinct-entity collision. 某类 owner 当前标记 unknown 时，须先由治理明确责任方；CRS 开发者不能代替其承担身份责任。

## 6. RFC-0005 建议修改文本

以下为定向替换/新增文本供独立评审。未触及其他章节，不是直接写入 Accepted RFC 的变更。

### §3.1 建议替换 `id, identity, name...` 行并新增生命周期段落

以下提案文字分别落实 **R5（Source Authority ID governance）**、**R6（native/mapping identity-carrier migration）** 和 **B2（同一 Authority 内 canonical entity ID 跨载体唯一性）**；责任缺失时的准入阻止条件保留为强约束。

> **Stable identity and persistence.** A Canonical CRS ID MUST be based on an approved Source Authority ID and a stable canonical entity ID. It MUST NOT be generated from display name, path, filename, Adapter name, or Adapter version. Architecture/RFC Governance MUST define Source Authority ID allocation, uniqueness across CRS-admitted authorities, and collision handling. The Source Admission Identity Record MUST record the Source Authority ID, Source Owner, admission status, and governance approvals; it MUST NOT store per-entity identity. A collision, or inability to verify authority uniqueness, blocks source admission and MUST NOT be repaired by an Adapter inventing a suffix or alternate ID. Adapters MUST NOT create, infer, allocate, or repair Source Authority IDs or entity IDs.
>
> On the native-ID path, the Source SSOT MUST own the entity Carrier ID and its stability contract; this path MUST NOT be converted to a Mapping path solely to normalize CRS processing. On the fallback path only, a Source Owner maintained and explicitly approved Source-scoped Identity Map MUST maintain the canonical entity ID and crosswalk to current/previous Carrier IDs and locators. The map MUST NOT duplicate Capability or Resource attributes and MUST NOT be a CRS-wide business registry. If neither a durable native identity nor an approved fallback map and responsible Owner exists, the entity is not eligible for CRS stable-ID listing or resolution.
>
> Within a Source Authority, canonical entity IDs MUST be unique across all admitted identity carriers, including native-ID and fallback-mapping paths. A source MUST NOT assign the same canonical entity ID to distinct logical entities, regardless of carrier type. Native/native, mapping/mapping, and native/mapping duplicates that bind or may bind a canonical entity ID to distinct entities MUST block admission or resolution; unresolved carrier relationships remain blocked until the Owner establishes identity. Cross-carrier collisions MUST block admission or resolution and MUST NOT be repaired by Adapter-side renaming, suffix generation, or precedence rules. Multiple Carrier IDs may reference the same canonical entity identity only when the R6 migration review and continuity evidence establish that they represent the same logical entity; this is a valid migration alias, not a collision. Retired/tombstoned canonical entity IDs MUST NOT be assigned to different new entities, and the identity owner MUST retain enough lifecycle evidence to reject reuse across native and mapping carriers.
>
> The Canonical CRS ID is the externally returned `<Source Authority ID>/<canonical entity ID>` and is not independently allocated by CRS. On first admission, the canonical entity ID is the stable native ID or the approved map's canonical entity ID. Rename, move, reparent, or Carrier ID change MUST preserve the Canonical CRS ID when the Owner verifies continuity. Deleted identities retain a tombstone and MUST NOT be reused; restoration requires Owner confirmation, and a distinct newly created entity receives a new entity identity. Reuse or duplicate binding of a canonical entity ID to distinct entities is an identity error and MUST block admission/resolution; an approved same-entity R6 alias is not a collision. Conflicts MUST NOT be resolved by overwrite or precedence. Adapter refactoring/replacement/version changes MUST NOT change a Carrier ID or mint a new Canonical CRS ID.
>
> **Native-ID/mapping migration.** Switching the identity Carrier between native ID and mapping ID requires review by both the Source Owner and Architecture Owner. The migration record MUST include the old Carrier ID, old Canonical CRS ID, new Carrier ID, continuity evidence, migration reason, source revision/version, and approvers. When continuity is confirmed, the old Canonical CRS ID MUST remain; the new Carrier ID is cross-referenced to it in the governing identity source (Source SSOT on the native path, approved Identity Map on the fallback path). If continuity cannot be proven, resolution MUST stop with an identity-migration ambiguity/error diagnostic pending an Owner decision. The decision and carrier crosswalk change MUST be auditable. Adapter refactoring alone is not a carrier migration and MUST NOT mint a new Canonical CRS ID.
>
> Each identity assignment or change MUST be reviewable in the governing entity identity source with actor/reason/revision or equivalent audit evidence. The Source Admission Identity Record provides authority and governance data only; it MUST NOT substitute for the Source SSOT or Identity Map. A CRS response preserves source Carrier IDs, names, aliases, and locators as provenance/reference data distinct from the Canonical CRS ID. CRS only consumes the approved identity carrier and its owner-governed canonical crosswalk.


### §7.1 建议在 availability rules 后新增 `Condition aggregation`

以下新增 `source_coverage` 三态为 **R7**；它描述请求来源范围的完整程度，不替代 condition、availability 或 verdict。

> Each required availability condition is evaluated independently as `available`, `unavailable`, `incompatible`, `unknown`, `unsupported`, or `not_checked`, with condition-specific evidence and diagnostics. If no Availability check was requested, return `availability_status: "not_checked"` and `verdict: "not_run"`. If a check was requested but the required condition set is empty, undefined, or cannot be established, return aggregate `availability_status: "unknown"` and `verdict: "inconclusive"`; an empty set MUST NOT pass.
>
> Aggregate `availability_status` is computed in this order: no check requested → `not_checked`; empty/undefined required set → `unknown`; any required `unavailable` → `unavailable`; otherwise any `incompatible` → `incompatible`; otherwise any `unknown` or `not_checked` → `unknown`; otherwise any `unsupported` → `unsupported`; otherwise, when the non-empty set is entirely `available` → `available`. The aggregate status MUST NOT replace condition-level states.
>
> Verdict is computed independently: no check requested → `not_run`; empty/undefined required set → `inconclusive`; any required `not_checked` → `inconclusive` regardless of other conditions; otherwise any confirmed `unavailable` or `incompatible` → `fail`; otherwise any `unknown` or `unsupported` → `inconclusive`; otherwise a non-empty set whose required conditions are all `available` → `pass`.
>
> A source read failure during resolution returns `resolution_status: "error"`; it MUST NOT be represented as `not_found`. If Availability was not requested, retain `availability_status: "not_checked"` and `verdict: "not_run"`. If requested and a resolution-stage source failure prevents condition evaluation, report each condition whose identity is known as `unknown` with source-error evidence; if the required set itself cannot be established, do not fabricate conditions, return aggregate `availability_status: "unknown"` and `verdict: "inconclusive"`, and emit a required-condition-set diagnostic. A source failure confined to an Availability probe after successful resolution MUST NOT overwrite `resolution_status: "resolved"`; it affects that condition and produces a diagnostic. Partial source coverage MUST be explicit.
>
> `source_coverage.status` MUST be `complete`, `partial`, or `failed`. A source unit is one requested source read/parse operation; a check unit is one specific required condition or capability-check operation. `requested` MUST identify all requested units, `succeeded` MUST identify units whose read/parse/check operation completed, and `incomplete` MUST identify each unfinished unit by type and ID with its reason. An incomplete unit for a read/parse failure is a source unit; an unexecuted check is a check unit. Exact JSON Schema and field encoding may be specified in implementation design.
>
> A relevant trustworthy usable domain observation is a result from a completed requested unit that can support the requested domain response. A source read/parse operation completing successfully is not, by itself, such an observation. `complete` means every requested source/check unit completed. A performed check returning `unknown`, `unavailable`, or explicit `unsupported`, and a completed source query returning no match, are completed observations. `partial` means at least one relevant trustworthy usable observation was obtained from a completed unit and at least one requested unit remains incomplete. `failed` means the requested scope cannot produce a sufficient trustworthy usable observation and no such observation is available for use. This includes both all necessary source reads/parses failing and source reads/parses succeeding while required checks remain incomplete with no usable domain observation. If Source A completes with no match while requested Source B fails, coverage MUST be `partial`; that local no-match MUST NOT be returned as global `not_found`. If Source A/B reads succeed but required checks do not complete and yield no usable observation, coverage MUST be `failed`.
>
> Availability not requested creates no check unit. A requested but skipped required condition is an incomplete check unit; a source read failure is separately recorded as an incomplete source unit and any dependent check unit that could not run is also incomplete. `not_found` MUST only be returned as a trustworthy result when all relevant source units completed and `source_coverage.status` is `complete`; partial coverage MUST NOT imply absence in an unread source. Any `partial` or `failed` coverage MUST use exit code `3`, even if a diagnostic JSON envelope is returned. Cache, fingerprint, and freshness policies are specified separately and are not implied by this rule.
>
> For every CRS query, `execution_status` is `"not_requested"`. Resolution, availability, execution, and verdict MUST NOT be inferred from one another.

### §7.4 建议替换 Exit Codes 表后说明

> Exit code `0` means a valid request was processed and a complete, trustworthy domain response was produced, including complete-coverage `not_found`, `ambiguous`, `invalid_reference`, Availability `fail`, and complete-coverage `inconclusive`. Exit code `2` means CLI syntax or request format was invalid and no valid domain request was formed. Exit code `3` means requested source/check scope was not completed or a source, Adapter, or internal failure prevented a trustworthy complete response; `source_coverage: partial` or `failed` for the requested scope therefore uses `3`, even when a diagnostic envelope with partial observations is returned. Any emitted envelope MUST identify the coverage status and each requested, succeeded, and incomplete source/check unit; every incomplete unit MUST include its type and reason. Exit codes describe request processing only and MUST NOT encode `verdict` or execution outcome. No additional exit codes are defined by this contract.

### §12.2 建议关闭/保留项

- **Item 3 (Normalized identity):** 本提案仅定义 native path 与 approved fallback map 的责任边界、Source Admission Identity Record 的用途、Carrier ID 与 Canonical CRS ID 的区别、同一 Authority 内跨载体 canonical entity ID 唯一性/退休 ID 禁重用，以及 R6 迁移审查语义。若采纳，可只将这些子决策标为已解决；Item 3 整体仍开放，直至治理另行确定 Source Authority ID 的具体格式/生成及唯一性核查流程、逐源 Owner 指派和 source-admission records。本文定义分配责任、唯一性范围与冲突阻断原则，但不虚构具体登记或执行安排。
- **Item 8 (Freshness and caching):** 本提案仅定义 source/check unit、complete/partial/failed 的语义（包括 reads succeed/check incomplete/no usable observation → failed）、partial/failed 与 exit 3 的关系，以及 Resolve/Availability 阶段错误处理。若采纳，只能关闭来源覆盖与阶段错误处理这些语义子项；Item 8 整体仍开放。Fingerprint 算法、cache TTL、文件系统重新验证、freshness policy 及 `source_coverage` 的完整 JSON Schema/字段编码仍待决定。
- **Item 2 (CLI namespace):** 本提案提出 0/2/3 exit-code semantics；须经评审采纳后才能视为决定。command namespace/dispatcher ownership remains open.
- **Item 5 (Schema ownership):** remains open for individual tool schemas; `undocumented` rule remains in force.

## 7. 修改前后语义对照

| 议题 | v0.2.2 当前语义 | 建议修订语义 |
|---|---|---|
| 谁负责身份 | RFC 只允许 source-native ID 或 CRS mapping ID，但载体与 CRS 对外 ID、负责者未分清。 | Native 路径由 Source SSOT 维护 Carrier ID 与稳定性；fallback 才使用 Source Owner 维护的 Identity Map。Canonical CRS ID 是 authority + canonical entity identity 的对外标识；Admission Record 只治理 authority/Owner/准入，Adapter 只读。 |
| Map 是否 Registry | 只说不能成为另一个 SSOT，未定义身份 crosswalk 与实体 metadata 的边界。 | 明确 map 只存 ID、当前 locator、生命周期/审计；不存 Capability/Resource 字段，不是 CRS-wide catalog。 |
| rename/delete/restore/collision | rename 尽可能保留 ID；migration policy open；删除、冲突、复活无规则。 | ID 不复用；rename/move 保留 ID；delete 留 tombstone；恢复要 owner 证明连续；collision 显式 error；跨 authority 迁移经审计审批。 |
| Source Authority ID 治理 | 分配者、唯一性边界和冲突处理未定义。 | Architecture/RFC Governance 分配并治理；Source Admission Identity Record 记载 authority、Source Owner、准入状态和审批，不管理实体身份；Adapter 不得分配。 |
| Native ID ↔ mapping ID 切换 | 身份载体切换及原 ID 保留未规定。 | 审查并记录旧 Carrier ID、旧 Canonical CRS ID、新 Carrier ID、连续性证据、原因和版本；连续则保留 canonical，不连续则阻止解析。 |
| 同一 Authority 内 canonical entity ID 冲突 | native 与 mapping 的唯一性分开/未定义。 | 跨所有 admitted carriers 唯一；三种碰撞均阻止准入/解析，tombstoned ID 不得分配给不同实体；只有经 R6 证明的同实体 Carrier alias 例外。 |
| `source_coverage` 统计单位与状态 | source/check 单位混用；complete/partial/failed 边界及 JSON/exit 对应未定义。 | 明确区分 source 与 check units；定义三态、局部 no-match 只能得 partial、`not_found` 要求 complete，以及 incomplete scope exit 3。具体 JSON Schema/字段编码仍开放。 |
| 未请求 vs 未知 | 字段值定义部分存在，但聚合语义未完整闭合。 | 未请求 `not_checked/not_run`；请求后未知 `unknown/inconclusive`。 |
| not_checked 与 confirmed failure 同时出现 | `not_checked` 必须 inconclusive，但 aggregate availability status 没有规则。 | condition-level 保留 confirmed failure 与 not_checked；aggregate 可为 unavailable，verdict 按 not_checked 优先为 inconclusive。 |
| 空/未定义 required set | 未明确。 | `unknown/inconclusive`，永不 vacuous pass。 |
| Resolve source error 与 Availability request | §6 有一般 error 语义，§7 不区分解析阶段与 availability probe 阶段。 | Resolve error + 未请求检查=`error/not_checked/not_run`；Resolve error + 已请求=`error/unknown/inconclusive`；probe-only error=`resolved/unknown/inconclusive`。 |
| source_coverage | complete/partial/failed 未定义，partial not_found 可能被误报完整。 | `complete` 覆盖所有 units；`partial` 要有请求可用观察且仍有未完成 unit；`failed` 表示无请求可用观察，即使 source reads 成功但 required check 未完成也适用。partial/failed 对应 exit 3。 |
| exit code | 0/2/3 是 proposed，仍需评审。 | 完整范围 0、无效请求 2、不完整/失败覆盖 3；与 verdict 分离。 |

## 8. 兼容性、风险与新增约束

### 兼容性

- 不改变 D1–D4 的 CRS 分层原则；细化 D1 身份治理和 D4/§7 状态聚合。
- JSON 顶层字段名与既有 outcome enum 保持不变；`source_coverage` 的统计语义及 source/check unit 分类在本提案中明确，示例以带 `kind`/`id` 的对象表达 units，最终数组对象结构/Schema 留待 implementation design。其他新增 condition-level 结果与 mapping lifecycle 属于 `crs.cli.v1` 设计定型前的协议细化。RFC 说明尚无运行中的 CRS CLI，故目前没有已知生产 consumer 可受影响；若评审时已有未登记 prototype，应重新核对，不能仅凭 RFC 声明断言不存在。
- exit codes 沿用 RFC 既有 0/2/3 候选，不扩大编号；规范只澄清边界。
- source-scoped map 增加一个受控持久化 artifact，是明确的身份依据。若架构评审认为任何新身份 artifact 都构成不可接受的第二 SSOT，则不能使用 fallback，所有缺 native ID 来源继续排除。

### 风险与缓解

- **Mapping shadow-SSOT 风险：**若 map 开始复制描述、invocation、schema、availability，就成为平行 Registry。通过字段白名单限制其只保存 identity crosswalk 和 lifecycle/audit。
- **双处维护风险：**owner 更新 source key 与 locator 时必须同一审阅变更同步更新映射；contract tests 检查孤儿映射、重复 ID 和 stale locators。
- **误判身份连续风险：**同名重建不能自动继承旧 ID；恢复需 owner 证据。新旧 authority 迁移需双 owner/架构审批。
- **隐式分配风险：**禁止基于 path/name/hash 自动 mint；无 identity 时阻止登记，可能减慢初始覆盖，但保持证据门槛。
- **状态聚合差异风险：**not_checked 优先于 fail 会让已知 blocker + 未检查组合得到 inconclusive verdict；condition details 必须保留 confirmed blocker，避免消费者把 inconclusive 读成“没有已知问题”。
- **Coverage sufficiency risk：**a completed source read is an operationally succeeded unit, not automatically a usable domain observation. If required checks remain incomplete and no observation supports the requested scope, classify coverage as failed and exit 3; if a trustworthy partial observation exists, classify it as partial. Keep this observation test aligned in the decision table, examples, and normative §7.1 text.
- **Cross-carrier identity collision risk：**within one Source Authority, canonical entity IDs must be checked across native and mapping carriers together. Block distinct-entity native/native, mapping/mapping, and native/mapping collisions and retired-ID reuse; allow multiple Carrier IDs for one entity only with R6 continuity evidence and approval. Contract acceptance must cover these four cases without Adapter-side repair.
- **source error phase ambiguity：**通过明确区分 resolution adapter 与 availability probe；测试分别注入两个阶段故障。
- **owner 缺失：**五类当前来源没有完整 identity Owner 证据；治理需先指派，再审批字段/mapping schema。CRS team 不代替 owner。

## 9. 尚未解决的问题与责任方

| 未决问题 | 责任方 | 阻塞/处理要求 |
|---|---|---|
| Source Authority ID 如何分配、在 CRS admitted authority 范围内谁保证唯一 | Architecture/RFC Owner + 各 Source Owner | 在采纳混合机制前确定分配与冲突检查方式；不得由 Adapter 暗定。 |
| Source-scoped identity map 的允许存储位置和 schema owner | 每个 source authority 的 SSOT Owner；架构评审批准边界 | 若不批准，fallback 不可用；无 native ID 来源不得接入。 |
| tombstone、mapping 历史的保留时长 | Governance/audit owner | 提案规定不得 ID 重用，但具体保留周期受现有 audit/privacy policy 控制，当前 unknown。 |
| authority 迁移审批者和 redirect 存续策略 | 原/新 Source Owner + Architecture Owner | 只有 source authority 实质变化时触发；当前需补责任表。 |
| 空 required set 和 mixed status aggregation | RFC-0005 Owner / Architecture Review | 接受 §7 文本并做 table-driven contract tests。 |
| `source_coverage` 的规范语义与 JSON Schema | JSON protocol owner | 本提案建议定义 source/check 单位、complete/partial/failed 及 exit 3 边界；若接受，可关闭这些语义子项。数组对象的最终字段编码/schema，以及 freshness/cache 仍开放。 |
| Tool output schemas (P0-C7) | 对应 Tool Owner；`tools/check.py` 具体 owner unknown | schema 缺失继续 `undocumented`，不影响身份修订，但不能声称 consumer contract 已验证。 |
| Legacy `gate-runner.py` bypass (P0-C8) | Gate Runner/Registry contract owner 与直调入口 owner | 独立治理事项；不由本 RFC amendment 或 CRS resolver 关闭。 |
| 五类来源的具体 durable-ID Owner | Skill/Template/Gate/Tool/Workflow source governance | 逐源登记；未登记前继续不准入。 |

## 10. 建议评审决议

1. 原则接受混合方案 C，优先 source-native ID；fallback 仅为 Owner 管理、authority-scoped、reviewed identity map。并采纳同一 Authority 内 canonical entity ID 跨所有 admitted carriers 唯一、distinct-entity collision 阻止准入/解析、retired ID 不复用的约束；R6 证明连续性的同实体 alias 属合法迁移。
2. 明确该 mapping 是受限身份 crosswalk，不是 CRS-wide Registry；若不接受此身份专属 SSOT 例外，则全部无 native stable ID 来源保持排除。
3. 采纳 §7 的 condition-level 与 aggregate/verdict 两层规则，包括 not_checked 最高 verdict 优先级、空集合 inconclusive，以及阶段化 source error。
4. 将 exit code 0/2/3 按本提案冻结；仍保持它们与 JSON business verdict 独立。
5. RFC Owner 接受后另行修改 RFC-0005 §3.1、§7、§12；当前 Accepted 文档本轮未改。
6. 只有后续至少一个来源提供 Owner、stable identity contract 和可重复迁移证据，才重新申请 P1-A 授权。

## 证据与执行记录

- [RFC-0005 v0.2.2](../../rfc/RFC-0005-capability-resource-system.md) §§3.1、6.2、7.1–7.5、12.2、15.2。
- [CRS P1 成熟方案与实施评审](../assessments/CRS-P1-DESIGN-REVIEW.md)。
- [CRS P1-A Source Identity Matrix 与设计冻结补充报告](../assessments/CRS-P1A-DESIGN-FREEZE-ASSESSMENT.md)。
- [P0 调查报告 C1–C10](../maintenance/MAINTENANCE-2026-11-13.md)。
- 所有身份结论按现有 SSOT/检查器/契约证据限定；Owner 未在材料中明确之处标为 unknown。没有为 identity、source authority 或 adapter 分配真实 ID。

本轮评审修订记录：按 B1 收紧 `source_coverage.failed` 为“无请求可用可信观察”，覆盖 all-source failure 以及 source reads 成功但 required checks 未完成且无可用观察两种情形；保留局部可信观察为 partial，补入决策表和 JSON 示例。按 B2 明确同一 Source Authority 内 canonical entity ID 在所有 admitted native/mapping carriers 间唯一，三类不同实体冲突均阻断，retired ID 不复用，并规定经 R6 连续性证据与审批确认的同实体迁移 alias 不算冲突；补充四类 contract-test 验收要求。此前身份职责、状态聚合、阶段化 source error 和 §12.2 局部关闭范围保持不变。状态为 Proposed Amendment — pending independent final review。

本轮仅修改本 Proposed Amendment 报告；未修改 Accepted RFC、其他 RFC 或索引，未创建 Identity Map，未分配 Source Authority ID 或 Canonical CRS ID，未修改代码/配置/注册表/测试，未实施 P1-A/P1-B，未提交或推送 Git。未运行代码或测试。

---

## 创建归属说明（2026-12-06 补充）

本报告原始创建过程没有对应持久化 run-log；原评审依据部分来自当时会话上下文，未形成独立运行日志。2026-11-20 的维护 run-log `~/ws/ai-workspace/logs/maintain-20261120-182826.md` 记录了本报告归位、脱敏、链接修复与索引登记；Project Owner 于 2026-12-06 授权按“保留在 `reports/` + 接受创建归属缺口”处置，并以本说明作为缺口披露。上述正文描述原始创作时点；本次归属补充与提交单独记录于 D5-03 run-log，不追溯修改历史评审结论。
