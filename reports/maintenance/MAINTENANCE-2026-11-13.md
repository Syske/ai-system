# AIC Capability & Resource System（CRS）现状调查 — 2026-11-13

- 类型：维护专项调查（P0）
- 模式：on-demand
- 范围：AIC 能力、执行入口、发现入口及近期运行失败案例
- 调查原则：只读；未修改源码、配置、模板、契约或工作流。报告由维护命令生成的当日骨架补全。

---

## 决策简报

1. **结论**：AIC 已有大量可复用能力，尤其是检查工具、门禁、契约评估、工作流、技能与治理资源；但发现机制分散在注册表、索引、散文文档和裸名引用之间。工具能力缺少统一机器可读目录，运行侧往往需要记住具体文件名和参数。
2. **证据范围**：检查本会话 quick-check 与 delta 输出，并定向检索近期 `logs/` 中的发现失败和历史维护观察；本报告列 10 个有记录的案例。它们是代表性案例，不是全量发生率统计。
3. **关键风险**：runtime 模板仍有 5 处引用不存在的 skill 名；`tools/` 没有机器可枚举的能力清单；至少一类资源（`rules/`）没有运行时注入通道；曾发生未注册 gate 静默返回 pass。
4. **建议**：CRS MVP 优先建立统一、只读、可机器查询的能力/资源目录，先覆盖工具检查、工作流、技能、契约/gate、模板与治理资料；对每项记录稳定 ID、入口、参数/输出、依赖/适用范围、权限和当前可发现方式。优先把引用完整性和未注册入口拒绝作为目录消费方的验证要求。
5. **成本**：MVP 需梳理并维护跨多个现存清单的元数据，且需避免复制现有 SSOT；可分阶段只索引指针与入口，不迁移能力实现。
6. **不决策的代价**：运行侧继续依赖记忆与人工猜测入口；死引用、字段误读、未注册名称和资料适用范围不明仍会重复造成失败或假通过。
7. **待架构评审**：决定 MVP 的资源模型与 SSOT 边界、是否把 prompt/runtime 的裸名引用纳入引用校验，以及是否将 DSH/Pi 作为目录消费者接入。此报告不启动 P1 实施。

---

## 一、工具校验结果

| 项目 | 本次结果 |
|---|---|
| 资格考试 | PASS，5/5；E1–E5 均通过。记录：`metrics/maintenance-exam-20261113-115036-e41d1a80.json` |
| quick-check | 0 blocker、0 error、185 warning（基线 199，新 warning 0）；路径依赖检查无 broken path。快照：`metrics/quick-check-2026-11-13.json` |
| quick-check 历史 | 最近 10 个历史快照均为 OK、0 findings；本次生成的 11-13 快照亦 OK |
| maintain-delta | `NO_CHANGES`；自 2026-11-12 完整巡检后 ai-system 无提交变化，建议 quick-check + 状态卫生子集 |
| repo-lint / repo-metrics / path-audit | 未运行：delta 建议缩小子集，且本任务限定为 CRS 定向只读调查；本报告不据此宣称全量门禁通过 |

本调查没有测算 15 维 repository health score；该评分需要完整 Stage 2–11 数据，不应用定向取样结果代替。

## 二、AIC 现有能力分类清单

| 能力类别 | 代表性实现/资源 | 执行入口与输入输出形态 | 发现入口与暴露程度 |
|---|---|---|---|
| 仓库质量检查 | `tools/check.py`、`tools/checks/*.py`、`repo-lint.py`、`path-audit.py`、`format-check.py`、`comment-lint.py`、`format-jdt-gate.py`、`pre_commit_gate.py` | Python CLI；部分按 `--scope`/`--lane` 选择范围，返回退出码及文本或 JSON 结果；git hook 可触发 pre-commit gate | `tools/README.md` 主要为人工说明；`check.py` 没有机器枚举的 `--list` 接口。实现可执行，但发现需要读 README 或记住脚本名 |
| 测试与质量门禁 | 项目/CLI 测试、`tools/gate-runner.py`、`gate-invoke.py`、`gate-template.py`、`config/main-chain-capabilities.yaml` | 测试由各自 runner 执行；gate 接受 JSON 配置并输出 JSON/退出码；`gate-invoke.py` 可在 spawn 前检查已注册 gate set | gate registry 是该子系统机器入口；历史上直接走旧 runner 可绕过注册校验并静默 pass，调用路径不是处处强制 |
| 契约评估 | `tools/check-contract.py`、`tools/contract-eval.py`、`governance/contracts/`、`governance/policies/phase-contract.md`、`skills/contract-maintainer/` | CLI；支持 `artifact-exists`、`card-complete`、`gate-set-clean` 等 criterion，结果为 `completed / not-satisfied / undetermined`，另有 JSONL 审计 | workflow frontmatter 和 `checks/phase_contract.py` 提供部分机器可读定义；并非所有跨层资源引用均由契约覆盖 |
| 工作流 | `workflows/*.md`（16 个，不含 README）、`config/workflow-registry.yaml`、`config/workflows/*.yaml` | 工作流 Markdown 编排，runtime 模板承载阶段执行指令 | registry 提供机器可发现入口；菜单另控制用户可见/隐藏。skill 绑定未统一写入 registry |
| 技能 | `skills/*/SKILL.md`（quick-check 统计 Skills 40）及 `skills/README.md`、`tools/skill_index.py`、`config/skill-groups.yaml` | Skill 文档定义可复用过程；由 workflow/runtime 或 Agent 按名调用 | `skill_index.py` 和人工 README 可枚举技能，但 runtime 中的裸名 `Invoke` 引用没有统一存在性校验 |
| Prompt 与报告模板 | `templates/prompts/`、`templates/runtime/`、报告模板及各 skill 模板 | Markdown 片段/运行步骤，供调用方读取并填充 | 多为散文链接或 runtime 内引用，缺少统一适用范围、输入输出与调用者索引 |
| 项目规范与系统规则 | `governance/standards/`、`governance/*.md`、`loaders/standards-loader.md`、项目上下文资源 | 规则文本由 runtime/skill 加载或人工遵循；`language-gate.py` 等把部分规则转为程序检查 | 部分有 loader、README 和执行门禁；多数需要知道规则路径及其适用范围 |
| 决策、提案与经验 | `reports/decisions/`、`reports/proposals/`、`reports/ISSUES.md`、`governance/memory/`、`MEMORY_GUIDELINES.md` | Markdown 记录；`proposal-audit.py` 可审计提案索引/状态，memory-capture 提供经验整理能力 | `reports/README.md` 和 memory 指南提供人工发现入口；历史经验适用范围不一定能机器判定 |
| 仓库与环境管理 | `tools/repo-ensure.py`、`setup.py`、`dev-setup-audit.py`、`repositories/*.yaml` | CLI 子命令（ensure/check/list/validate 等）与 YAML 服务元数据 | 服务元数据是入口；已有审计工具注明不验证某些映射目标路径存在，文件存在与资源可用并不等价 |
| 知识生命周期与维护 | `tools/knowledge-metric.py`、`tools/maintain-report.py`、`maintain-delta.py`、`maintenance-exam.py`、repository-maintainer skill | CLI；维护报告 Markdown、指标 JSON/JSONL、资格考试结果 | `aic-maintain` 命令与维护 skill 是运行入口；机器状态和维护报告分属 workspace metrics 与 ai-system reports |

### 暴露程度归纳

- **机器可发现且可执行**：工作流 registry、菜单命令定义、skill index、gate registry、部分契约 evaluator、repository metadata。
- **可执行但难枚举**：`tools/` 检查脚本及部分质量能力；参数、依赖、适用项目、权限条件分散在 README/脚本帮助/实现中。
- **可读但未必可调用**：规范、经验、决策、prompt 模板和运行模板；其内容存在不代表当前 Agent 会加载，也不说明适用范围。
- **当前明确缺口**：skill 名称在 runtime 中作为裸字符串引用；`rules/` 在已记录的运行侧实验中没有自动注入机制；工具类别未形成机器可读目录。

## 三、近期真实失败案例

以下案例均来自工作区既有运行日志，作为代表样本，不推断其总体频率。类别可重叠：一个失败可能同时涉及发现入口与能力/接口契约。

| ID | 需求与失败表现 | 已有能力/资源及当前机制 | 失败原因与证据 | CRS 应补足 | 优先级 |
|---|---|---|---|---|---|
| C1 | Prepare 阶段需要执行 repository / architecture 分析，但无法找到调用技能 | 有 architecture 相关技能；runtime 通过裸名 `Invoke` 指派 | `logs/prepare-20261029-181518.md` 记录 `repository-analysis`、`architecture-analysis` 不存在；本次复核 `templates/runtime/runtime-prepare.md` 仍引用这些名字，skills 下没有同名入口 | 注册可调用技能 ID，做引用解析与失效报告；区分别名、实现和职责 | P0 |
| C2 | Spec 阶段需要场景生成与一致性审查，但调用名找不到 | spec skills 在 `skills/README.md` 有绑定说明；runtime 以名称调用 | `logs/spec-20260929-142308.md` 记录 `scenario-generation`、`consistency-review` 不存在；本次复核 runtime-spec 中仍有相关裸名。worker 盘点为 runtime 中合计 5 个失效引用 | 同 C1；让发现端提供实际可用的替代技能/兼容映射，避免 Agent 自行猜名 | P0 |
| C3 | 工具/维护扫描把旧布局当成当前资产，产生错误引用或无法扫描 | 已存在 repository-maintainer workflow、目录扫描和工具 | `logs/maintain-20261018-221839.md` 记录 `.opencode` 引用 36 处及 playbooks/checklists/knowledge 目录不存在；当时扫描口径与仓库真实布局不符。该历史问题已有修订，当前只作生命周期案例 | 资源索引应表达目录是否适用、已退役路径与状态，并避免把历史布局当现状 | P2 |
| C4 | Agent 想调用 `aic check --scope=...`，但无法执行 | 等价能力存在于 `tools/check.py --scope=...` | `logs/proposal-20261031-003347.md` 记录仓库没有 `aic check` 子命令，需改用 Python 脚本名 | 提供能力到真实入口的解析/搜索，并将别名和调用语法明确列出 | P1 |
| C5 | 维护/开发需要读取 workspace 状态，却因路径错误得到文件不存在 | 状态文件实际位于 workspace 根目录 | `logs/maintain-20261013-162105.md` 记录把路径误判为 `ai-system/workspaces/.aic-state.yaml`；实际在根 `workspaces/.aic-state.yaml`。`logs/develop-20261008-000000.md` 也记录过同类 `No such file` | 资源条目给出 workspace 锚点、解析规则及上下文要求；发现结果需区分相对路径基准 | P1 |
| C6 | 后续阶段需要项目代码目录，但 workspace 映射指向不存在的路径 | 项目元数据、`dev-setup-audit.py` 均存在 | `logs/change-impact-20261013-102853.md` 记录 `workspace.yaml` 声明 `projects/qa_manage` 但目录不存在、实际代码仅在 worktree；现有 audit 明确不检查目标路径存在 | 对资源路径记录存在性/解析状态/所需工作区，不能仅把 YAML 声明视作可用能力 | P1 |
| C7 | Review 读取工具 findings 时得到空结果 | 工具结果本身包含 findings | `logs/review-20261010-175543.md` 记录 findings 实际在 `diagnostics.findings`，调用方误读 `facts.findings`，导致结果恒为空 | 给每个机器接口提供 schema、版本和字段语义；接口调用方据 schema 校验，而非凭印象读取 | P0 |
| C8 | 对未注册 gate set 的请求应失败关闭 | `gate-runner.py` 与新 `gate-invoke.py` 都存在，但约束不一致 | `logs/develop-live-verify-20261102-145344.md` 记录未注册 `develop-v2` 走旧路径可返回 `decision=pass`、空 gates、exit 0；新入口返回 `rejected-pre-spawn`、exit 2。`logs/maintain-20261029-203331.md` 亦记录此问题 | 目录需标记规范入口与弃用/旁路状态；消费者不应在未知 ID 上给出成功结果 | P0 |
| C9 | Runtime 需要自动获得 rules 资源，但观察到内容未注入 | rules 文件存在，且部分资源可通过按需 Read 定位 | `logs/investigate-20261111-135500.md` 记录受控实验中 `source:"rules"` 命中 0，rules 关键词命中 0；结论更正为“skills/agents 正常注入，rules 无加载机制” | 区分资源存在、可查询、可读和自动注入；记录运行端能力及权限/加载限制 | P0 |
| C10 | 调查者根据错误信号误判资源整体未注入 | 运行侧实际上存在部分注入能力 | 同一 `logs/investigate-20261111-135500.md` 的偏差记录称首轮把 `user/zcode` 当注入判据，随后依据受控实验更正 | 目录/资源元数据需标注证据来源与观察方法，运行诊断应区分“未发现”与“未加载” | P1 |

### 案例分类计数（按主因，允许交叉）

- **发现/定位失败**：C1、C2、C4、C5、C6、C9，共 6/10；其中 C1/C2 的具体子技能名实际不存在，兼具资源缺失。
- **能力或调用能力缺失**：C1、C2 的指定 skill 名不存在；C9 的 rules 自动注入机制缺失，共 3/10。
- **调用接口/契约不清或不一致**：C7、C8，共 2/10。
- **调查判据误用**：C10，共 1/10。

这些数值仅描述本次挑选的 10 个案例，不代表总体失败比例。证据足以说明发现问题占主导，但尚不足以估计“近期运行失败中”的总体占比。

## 四、现有机制与目标 CRS 的差距

1. **目录不统一**：命令、workflow、skill、gate、报告分别有不同注册/索引方式；工具脚本主要靠 README 和文件名发现。
2. **描述元数据不全**：没有跨类别一致记录入口参数、输出 schema、依赖版本、适用范围、权限要求、运行侧可见性与弃用状态的机器可读视图。
3. **实现与入口容易脱节**：runtime 裸名技能调用无完整性校验；存在实现不等于运行时知道如何调用。
4. **资源发现与运行加载混淆**：路径能搜索到不等于 Agent 自动注入；C9 的实验明确显示二者需独立描述。
5. **接口 schema 缺口**：C7 字段误读说明入口可运行仍不代表消费者正确理解输出结构。
6. **失败关闭不一致**：C8 的旧入口能对未知 gate set 静默成功；需要将注册状态、规范入口和无效名称行为都暴露出来。
7. **状态与范围信息不足**：workspace 锚点、路径基准、目录适用性、资源生命周期若未说明，运行侧会把声明误认为可用事实。
8. **证据链缺统计基线**：当前找到 10 个代表案例，但日志不是完整的失败事件数据库，无法给出全体失败的分母或准确发现失败率。

## 五、建议纳入 CRS MVP 的能力与优先级

| 优先级 | MVP 内容 | 解决的证据问题 |
|---|---|---|
| P0 | 只读统一目录/查询接口，至少可按类别、关键词、ID 查询 tools、skills、workflows、contracts/gates、templates、governance/resources | 工具脚本不可枚举；调用者依赖记忆和散文索引 |
| P0 | 每项记录稳定标识、实际实现路径、规范调用入口、输入参数、输出形态/schema、依赖与版本、适用范围、权限/环境、状态（可用/隐藏/弃用/仅人工） | C4、C7、C8；把“有文件”与“可调用”拆开 |
| P0 | 对 runtime/workflow/prompt 中显式引用做存在性与状态校验；未知名称返回明确拒绝/候选映射 | C1、C2、C8 |
| P0 | 将发现能力与加载/注入能力分开描述；记录 DSH/Pi 运行端是否可枚举、读取、自动加载或需授权 | C9、C10 |
| P1 | 路径资源包含解析基准、workspace/project 前置条件、存在性验证状态 | C5、C6 |
| P1 | 将文档索引、机器 registry 与实现的对账结果输出为可审阅报告，不复制实现本身 | C3 及索引漂移 |
| P1 | 记录目录数据来源与验证时间，标明“声明”“静态验证”“本机实测”证据等级 | 避免把文档断言当运行事实 |

## 六、暂不纳入 MVP 的能力

- **实现新的 Capability Registry/Resource Registry 服务或存储层**：本任务只做现状调查；应由架构评审决定数据源与消费协议。
- **迁移/重写现有 tools、workflow、skill、prompt**：现阶段缺少需要迁移的证据，且会跨越本调查只读边界。
- **自动安装、注册或赋权外部工具**：涉及环境/权限决定，现有案例不能证明普遍需要自动化。
- **全面扫描所有外部项目能力与依赖**：本次按用户要求以 AIC 自身能力和运行记录为主，不扩大到全仓或全部外部工具。
- **自动把所有 governance 文档注入 Agent 上下文**：C9 证明存在加载缺口，但是否采用注入、按需读取或其他消费机制需架构评审决定。
- **自动修复缺失资源或静默回退**：名称映射和缺失能力的处理属于兼容/治理设计；MVP 应先显式报告和失败关闭。

## 七、知识生命周期与分母快照

- Experience Inbox：`governance/memory/drafts/` 本次为 0 候选；未推广、未改写、未删除草稿。
- 五项计数：generated **0** / triaged **0** / promoted **0** / redirected **0** / discarded **0**；无 discard 项，因此无逐项 discard 原因。machine：`<machine-id>`。
- logs recycle：既有记录中曾标识的重复经验包括报告写入保护、workspace 路径锚点等；定向查看未发现足以支持本次新增 memory/proposal 的候选。单次瞬时项不提升为经验。
- 分母快照已追加：`metrics/by-machine/<machine-id>/knowledge-runs.jsonl`。watermark=`20260929-170742`；develop=36、review=17、bugfix=0、change-impact=5；`files` 保留 58 个符合口径的日志文件名。此处按 watermark 对日志文件名重新计数，不能解读为全量历史失败事件数。

## 八、一致性抽查与变更边界

- 只读任务边界：遵守；除本报告、维护工具生成的当日报告骨架、资格考试临时文件、quick-check 快照与要求的分母 JSONL 外，没有修改源码、配置、模板、契约或工作流。
- 预检：quick-check OK；delta `NO_CHANGES`，因此未执行全量 repo-lint / repo-metrics / path-audit。没有据此宣称这些检查通过。
- 报告状态字段：未更新 `config/maintenance.yaml`（用户明示配置只读）；`next_maintenance` 当前值为 2026-11-17，本次 on-demand 调查不改变它。
- 维护提案审计：当日报告骨架内现有索引显示 18 个开放提案和 4 个开放 action items；未运行 `proposal-audit.py --refresh-index`，因为它会改索引，超出只读授权。报告未逐项裁定这些开放项，本专项交付不是提案清理审计。
- 完整健康评分、全量资产引用审计、扩展仓同步、完整 workflow 九节一致性检查未执行；这些不属于本次 CRS 定向范围。

## 九、建议下一步

进入架构评审，先裁定 MVP 的元数据单一来源与查询协议、技能/工具引用验证覆盖面，以及运行端发现与加载状态的表达方式。评审确认前不进入 P1 实施。

## 十、验证

- quick-check 输出：0 blocker、0 error、185 warnings（new 0）；本次快照记录 verdict OK、0 findings。
- quick-check --history：最近 10 个快照均 OK、0 findings。
- maintain-delta --check：`NO_CHANGES`。
- `python3 tools/language-gate.py reports/maintenance/MAINTENANCE-2026-11-13.md`：待执行，执行结果写入本次运行诊断。
