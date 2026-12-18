# Change Proposal: P117 — 技能目录与按需加载入口（Skill Catalog & On-Demand Loading）

| Field | Value |
|---|---|
| Status | **Implemented**（Phase 1，2026-12-18） |
| Type | Structural（抽出共享递归发现函数 + 在既有 Capability Router 上新增 `capabilities skill` 投影查询面 + `aic` 指针；不新建扫描器、不新增根配置、不改既有 `capabilities list/query/verify` v1 契约、不改既有技能执行语义） |
| Author | AI Maintainer |
| Created | 2026-12-18 |
| Reference | 用户 2026-12-18 提出：通过 `aic` skill 暴露获取 skill 的能力，skill 列表通过配置文件集中配置、支持跨目录，返回列表/description/路径，由 AI 自行加载或由系统能力在会话内加载；用户 2026-12-18 裁定「先记录方案和想法，做好调研确认」；独立 review 四轮 2026-12-18（round 1–3 Needs revision；round 4 Approved，可实施 Phase 1；报告 `workspaces/_artifacts/review/261218-P117-proposal-review/review.md`）；P115（可信调用链收口，Implemented）；P116（Skill 产出契约，Implemented）；RFC-0005（CRS，Accepted 未实现）；RFC-0002（Skill 规范） |
| Process | OPERATIONS §12 Change Management |

---

## 1. Problem

「有哪些 skill、在哪、什么时候用」在机器可调用面上不完整，且跨目录目录存在身份、递归与契约缺口。实测证据：

| 事实 | 位置 |
|---|---|
| `cli/services/skill_scan.py:scan()` 已能跨目录扫描，返回 73 条 `{name, description, usage, trigger, path, source}`：core 41 / extensions 10 / coolcollege 21 / global 1 | 本机实测 `skill_scan.scan()` |
| extensions 根下实际有 16 个 `SKILL.md`，`skill_scan` 对其他根保持 depth-1，漏掉 6 个嵌套子技能（`extensions/hotfix-test-doc/skills/*` 2 个、`extensions/tr5/skills/*` 4 个）；递归口径下总数为 **79**（core 41 / extensions 16 / coolcollege 21 / global 1） | 目录实测 `find ... -name SKILL.md`、`skill_scan.py:_skill_entrypoints` |
| `tools/skill_index.py:skill_dirs(root)` 只扫描 `<root>/skills` 且遇到含 `SKILL.md` 的目录停止下钻（`skill_dirs` 内 `if find_entrypoint(path): skills.append(path) else: ... walk(path)`），对 `extensions` 返回 0，无法发现 `hotfix-test-doc/`、`tr5/` 下嵌套技能 | `tools/skill_index.py:49-83` |
| 现网重名：跨路径同名 3 组 —— `k8s-logs`（core / coolcollege）、`codeup-submit-mr`（extensions / coolcollege）、`yapi-openapi`（extensions / coolcollege）；另有 5 个 `main-chain:` 条目指向 extensions 下同一 `SKILL.md`：`confluence-markdown-publisher`、`tr5`、`archive-ipd-workspace`、`release-env-matrix`、`codeup-submit-mr`。若不按 realpath 规范化，同一 SKILL.md 会双份并产生 **7 组** alias 冲突（3 组跨路径 + 4 组 main-chain 与 extensions 同路径，`codeup-submit-mr` 已计入前 3 组） | 本机实测 `capabilities list --json` 与递归扫描 |
| `aic capabilities list --kind skill --json` 只从 `skill_index` 派生 41 个 core skill，信封 `{version:1, base, count, items}`，条目字段 `id/kind/entrypoint/path/status/aliases/evidence_level/verified_at`，path 为相对 ai-system 根的路径；无 description / source / triggers，不含 extensions / coolcollege / global；模块 docstring 明写「只存指针」，`cli/tests/test_capabilities.py:69-77` 断言条目字段集合恰等于 `REQUIRED_FIELDS` 且不含 `description`，`:212-222` 断言 `count == len(items)` | `cli/services/capabilities.py`、`cli/tests/test_capabilities.py` |
| `aic skill` 现有路由到 `skill_launcher`（交互选择 → 薄触发 prompt），不输出目录 JSON，也不加载 `SKILL.md` 正文 | `cli/main.py:511-513`、`cli/services/skill_launcher.py` |
| 跨 kind 同名 1 组：`hotfix-test-doc` 既是 `workflow:hotfix-test-doc`（`capabilities query hotfix-test-doc` 今天 exit 0）又是 `extensions/hotfix-test-doc/SKILL.md` 的 name；catalog 接入后裸名会同时命中 workflow 与 skill 两个条目，按 §5.2 必须 exit 2 | 本机实测 `capabilities query hotfix-test-doc`、`extensions/hotfix-test-doc/SKILL.md` |
| `config/skill-groups.yaml:11` 的 `skill_roots` 已是唯一根配置（core / extensions / coolcollege + builtin global/local）；`skills/aic/SKILL.md:51` 明确「能力不枚举：要列就 `capabilities list`，要详情就 `capabilities query`」 | `config/skill-groups.yaml`、`skills/aic/SKILL.md` |
| core 41 个 skill 的 frontmatter 无 `triggers`（extensions 1 个、coolcollege 9 个有）；`repo-lint.py:270-330` 未强制 RFC-0002 的 ≥3 触发短语与 "Does NOT" 反触发声明 | `skills/**/SKILL.md`、`tools/repo-lint.py`、RFC-0002 |
| `workflow-nodes.yaml` 6 个 skill 绑定 + `main-chain-capabilities.yaml` 6 个，去重后 12 个 distinct（`chains.yaml` 另有引用） | `config/workflow-nodes.yaml`、`config/main-chain-capabilities.yaml`、`config/chains.yaml` |
| `tools/checks/capability_refs.py:110-130` 名字池已由 `derive_registry` 派生（skill 池 = kind ∈ {skill, main-chain} 的 id 后缀 ∪ alias），目前只覆盖 core 41 个与 5 个 main-chain；extensions / coolcollege 引用无法解析 | `tools/checks/capability_refs.py` |

后果：AI 会话中想「按需发现并加载 skill」只能靠猜名字或人工读目录；跨目录 skill 无法通过现有 capability 面查询；同名 skill 解析不确定；extensions 嵌套技能不可见；新增 skill 或改描述后没有单一机器可读入口可供脚本与 agent 共同消费。

## 2. Root-Cause

- **目录层已存在，但未接入 capability 脊柱**：`skill_scan.scan()` 已有跨目录扫描与 description/source，但只服务交互式 launcher；Capability Router 只从 `skill_index` 派生 core skill 条目，缺 description/source/递归/机器契约。
- **递归发现语义不通用**：`skill_index.skill_dirs()` 硬编码 `<root>/skills` 且遇 `SKILL.md` 停止下钻，只适配 ai-system `skills/` 容器树；extensions 的嵌套技能（父目录自身有 SKILL.md 且下有 `skills/*`）需要「任意深度、遇入口不停止」的共享发现函数。
- **身份与跨 kind 冲突未定义**：既有 `main-chain:` 条目与 extensions 下同一 `SKILL.md` 重叠；裸名重名时 `find_capability` 只按 id→alias 匹配，没有显式歧义出口。
- **缺少加载契约**：AI 自己 Read `SKILL.md` 与系统侧注入（MCP tool / 扩展工具）两条路径都没有统一入口；`capabilities query` 不返回正文。
- **不能另开第二套路由/根配置**：`skills/aic/SKILL.md:51` 已规定能力查询走 `capabilities`；`config/skill-groups.yaml` 已是根配置 SSOT，再建 `skill-catalog.yaml` 会重复权威（RFC-0005 §5.1）。

## 3. Options

### 3.1 外部成熟实践

> 调研日期 2026-12-18。外部文档通过搜索快照核对；部分站点直接抓取被网络策略拦截（SSRF 拦截），故仅采用可检索到的官方文档片段与本地已安装 pi 文档作为依据。

**采纳**

| 外部做法 | 可查出处 | 为什么适合本系统 |
|---|---|---|
| Agent Skills 三层渐进披露：Tier 1 会话开始只加载 name+description（~50–100 tokens/skill）；Tier 2 激活时加载 `SKILL.md` 正文（建议 <5000 tokens）；Tier 3 按需加载 scripts/references/assets | agentskills 规范 `docs/specification.mdx`、`docs/client-implementation/adding-skills-support.mdx`；Anthropic "Equipping agents with Agent Skills"（2025-10-16）；platform.claude.com/docs/en/agents-and-tools/agent-skills/overview | 对应 `capabilities skill` 条目返回元数据目录（Tier 1）+ `show --content` 按需加载正文（Tier 2）+ references 索引（Tier 3）；不把全文塞进上下文 |
| Skill 目录约定：`<dir>/SKILL.md` + YAML frontmatter（name/description 必填），按目录发现、支持 `disable-model-invocation`、同名冲突保留首个并告警 | pi 本地文档 `docs/skills.md`；opencode.ai/docs/skills/；code.claude.com/docs/en/skills | 沿用既有 frontmatter 读取规则；递归发现改为「任意深度、遇入口不停止」；同名冲突改为显式歧义出口而非静默取首个 |
| 协议化按需加载：MCP 标准工具/资源接口（`tools/list`、`resources/list`、`resources/templates/list`），agent 通过 tool 调用拉取所需内容 | modelcontextprotocol.io/specification/2025-11-25/server/tools；…/2026-07-28/server/resources；本机 `~/.config/opencode/opencode.jsonc` 已配置 code-review-graph MCP；pi `docs/extensions.md` 支持 MCP server 与 `pi.registerTool()` 自定义工具 | 系统侧「会话内加载」可作为 Phase 2 适配器暴露 `get_skill(id)` 工具，复用同一 catalog 投影，不改 agent 内核 |
| 外部权威枚举 + 展示层分离：不复制一份可编辑的目录条目，描述从源 frontmatter 派生，冲突显式报告 | RFC-0005 §5 / §5.1（Accepted）；P115 派生式 capability registry | 描述一律从 `SKILL.md` frontmatter 读取，不设可编辑副本；根目录只保留 `skill-groups.yaml` 一处；同一 realpath 只保留一个 canonical 条目 |

**不采纳**

| 不采纳 | 理由 |
|---|---|
| 新增 `aic skill list/find/show` 第二套查询路由 | 与 `skills/aic/SKILL.md:51`「能力不枚举，用 capabilities」冲突，正是 P115 要消除的「靠记忆和散文」；缺的能力直接扩展 `capabilities` 实现（新增 `capabilities skill` 子面） |
| 新建 `config/skill-catalog.yaml` 再声明一遍 `skill_roots` | 违反 RFC-0005 §5.1 "Avoiding duplicate authority"；`config/skill-groups.yaml` 已是根配置 SSOT |
| 新建独立扫描器或第二套名字池 | `skill_scan.scan()` 与 `capability_refs._derive_pools` 已有职责；应做 `skill_scan` + 共享发现函数的薄投影，`capability_refs` 池由 `derive_registry` 自动扩展 |
| 配置里保留 `description_override` | 属于「可编辑副本」口子，违反 RFC-0005 §5.1 与 P115/P116 派生原则 |
| 把 41 个 core skill 全部软链或复制到 `~/.agents/skills` / `~/.claude/skills` | 每个 skill 目录都会进入 agent 系统提示（token 成本），与第三方自动发现 skill 产生命名冲突；且软链不是跨目录配置 |
| 以 agent 原生自动扫描作为唯一机制 | 只覆盖固定目录，无法统一暴露 extensions / coolcollege / 自定义路径，也没有脚本可消费的 JSON 输出 |
| 在 hook 中自动注入 `SKILL.md` 全文 | 每轮 token 成本高、破坏渐进披露、行为不可预测 |
| 直接实现 RFC-0005 CRS 全量能力/资源解析器 | P115 已裁定全量 CRS runtime 超范围；本提案只做 skill catalog 子集，后续可复用 CRS 的 resolution/availability 词表 |
| 引入数据库/索引服务/前端 | 当前规模 79 个 skill，纯文件扫描毫秒级完成；新增服务无消费者 |

**映射**

- 层级：全部落在 `ai-system`（`tools/skill_index.py`、`cli/services/skill_scan.py`、`cli/services/capabilities.py`、`cli/services/skill_catalog.py`、`cli/main.py`、`skills/aic/SKILL.md`、`cli/commands/aic-skill.md`），不改 Runtime 生命周期，不改工作流与技能执行语义。
- SSOT：根配置仍为 `config/skill-groups.yaml → skill_roots` 一处；技能发现规则统一由 `tools/skill_index.py` 的共享发现函数定义；`skill_catalog` 只是 `skill_scan.scan()` + `skill_index` 的只读投影；`derive_registry` 扩展 skill 条目但保持 pointer-only 契约；P115 `config/capability-registry.yaml` 不变。
- 约束：遵守 protected paths（仅新增与编辑，不删除/重命名）；遵守 P115 fail-loud 与 JSON 输出约定；`skills/aic/SKILL.md` 保持指针风格、不复制规则正文与清单；不新增常驻进程。
- 与既有契约的关系：读取 frontmatter 遵循 RFC-0002 的 name/description 字段；RFC-0002 触发短语/反触发声明检查缺口（`repo-lint.py` 未强制）不在本提案范围，仅记录为已知事实。

### 3.2 方案对比

| 方案 | 内容 | 成本 | 风险 | 判定 |
|---|---|---|---|---|
| A. 仅文档 + 现有 capabilities | 只改 `aic` SKILL.md 指向 `capabilities list` | 低 | 无 description/source/递归、无按需加载入口；问题未解 | 否决 |
| B. 共享递归发现 + Capability Router 投影（推荐） | `skill_index` 抽出任意深度共享发现函数；`skill_scan` 全部 roots 复用；`skill_catalog.py` 只读投影；`capabilities skill list/find/show` 新子面（保留原 list/query/verify v1 契约）；根配置复用 `skill-groups.yaml`；`aic` 指针更新；Phase 2 可选 MCP/pi 适配器 | 中 | 身份/跨 kind 去重、JSON 预算、递归影响 launcher；均可控（见 §7） | **推荐** |
| C. 扩展交互式 `skill_launcher` | 给 `aic skill` 交互流加 extensions/跨目录展示 | 低 | 无机器可读输出、AI 无法自行查询与加载，仍需人工选择 | 否决 |
| D. 落地 RFC-0005 CRS 全量解析器 | 能力 + 资源 + 引用校验完整实现 | 高 | 超范围，P115 已否决；短期无消费者 | 否决 |

## 4. Recommendation

推荐 **方案 B，分阶段实施**：

- **Phase 1（本次实施范围）**：
  1. `tools/skill_index.py` 抽出共享递归发现函数（如 `discover_skills(root)`）：**任意深度收集含 `SKILL.md`/`skill.md` 的目录，遇入口不停止下钻**，忽略隐藏目录；同步更新模块 docstring 的「技能」定义契约（嵌套于技能目录之下的子技能同样计入）。
  2. `cli/services/skill_scan.py`：所有配置 roots（core / extensions / coolcollege）与 global/local 统一复用上述共享函数；extensions 由 10→16，递归后全量 79（41+16+21+1）；`scan()` 返回字段保持 `{name, description, usage, trigger, path, source}` 兼容，去重按 realpath；根配置不存在时该 source 跳过（SKIP）。
  3. `cli/services/skill_catalog.py`（新增，薄投影）：消费 `skill_scan.scan()` + 共享发现函数，输出稳定 id、name、description、path（相对 ai-system 根，沿用现有 `base` 约定）、source、aliases、triggers、produces、artifact_target；**跨 kind 去重**：同一 realpath 若已被 `main-chain:` 条目覆盖（5 个 extensions 路径），不生成第二份 `skill:` 条目，以 main-chain 为 canonical id 并在投影中补 description/source（`source` 取 `extensions`，计入 `--source extensions`）；`find(query)` 与 `show(id|name)`（裸名多命中返回候选列表）；输出条目按 id 排序，保证确定性。
  4. 扩展 `cli/services/capabilities.py` 与 `cli/main.py capabilities`：
     - **不改**既有 `list` / `query` / `verify` 的输出信封 `{version:1, base, count, items}`、相对 path、pointer-only 条目字段（`REQUIRED_FIELDS`）；
     - `derive_registry` 的 skill 条目扩展到 catalog（pointer-only、REQUIRED_FIELDS 不变），使 `capabilities query` / `capability_refs` 名字池自动覆盖 extensions / coolcollege / global；
     - 新增 `capabilities skill list|find|show` 子面（详情见 §5.1）承载 description/source/`--content`；
     - `verify` 对 catalog 条目校验路径/frontmatter；缺失的配置 source（干净克隆无 extensions/coolcollege）按 SKIP 处理，不产生 error。
  5. 身份与歧义语义（详见 §5.2）：稳定 id 规则覆盖全部 source；裸名重名时 `show` exit 2 并列出候选；经跨 kind 去重后裸名歧义为 4 组（`k8s-logs`、`codeup-submit-mr`、`yapi-openapi` 3 组 skill 间同名 + `hotfix-test-doc` 1 组 workflow 与 skill 同名）。
  6. `skills/aic/SKILL.md` 更新「能力不枚举」指针：说明 skill 查询走 `capabilities skill list/find/show`（含 `--content`），保持指针风格与行预算；`cli/commands/aic-skill.md` 同步说明裸 `aic skill` 仍为交互式 launcher，目录查询走 `aic capabilities skill`。
  7. `tools/checks/capability_refs.py` 不新增第二套池：仅随 `derive_registry` 扩展自动生效；补充用例验证 extensions / coolcollege 引用可解析。
  8. 单测（unittest）：`cli/tests/test_skill_catalog.py`；更新 `cli/tests/test_capabilities.py`、`cli/tests/test_skill_launcher.py` 以覆盖递归与契约保持。
- **Phase 2（另行裁定）**：系统侧会话内加载适配器——MCP server（`list_skills` / `search_skills` / `get_skill`）或 pi 扩展工具（`pi.registerTool`），复用同一 `skill_catalog` 投影；不默认注入全文。
- **Phase 3（按使用证据触发）**：加载留痕/触发匹配增强；在无实测证据前不做 hook 注入与自动触发。

## 5. Proposed Changes

| 文件 | 变更 |
|---|---|
| `ai-system/tools/skill_index.py` | 新增共享递归发现函数（任意深度、遇 `SKILL.md`/`skill.md` 不停止下钻，忽略隐藏目录），返回所有含入口的目录；更新 docstring 的「技能」定义契约；`skill_dirs(root)` 既有行为保留给 `skills/` 树（或内部复用新函数，需核对 core 41 计数不变） |
| `ai-system/cli/services/skill_scan.py` | 所有 roots 复用共享递归发现函数（extensions 10→16，全量 79）；`scan()` 字段兼容；去重按 realpath；不存在的配置 root 跳过（SKIP）；`_skill_entrypoints` 不再仅对 ai-system skills root 用 `skill_index` |
| `ai-system/cli/services/skill_catalog.py`（新增） | 只读投影：稳定 id、name、description、path（相对 ai-system 根）、source、aliases、triggers、produces、artifact_target；跨 kind 去重（main-chain canonical 优先，同一 realpath 不双份）；`find(query)`、`show(id_or_name)`（歧义返回候选）；不自行扫描、不读第二份根配置 |
| `ai-system/cli/services/capabilities.py` | `derive_registry` 的 skill 条目接入 catalog（pointer-only、`REQUIRED_FIELDS` 与 v1 信封不变）；`verify` 校验 catalog 路径/frontmatter 且缺源 SKIP；`find_capability`/`query` 保持既有语义并覆盖新 id；新增 `capabilities skill` 子面实现（list/find/show/--content） |
| `ai-system/cli/main.py` | `capabilities` 新增 `skill` 子命令（list/find/show，参数与退出码见 §5.1）；既有 `list/query/verify` 行为不变；更新 usage/help |
| `ai-system/skills/aic/SKILL.md` | 更新「能力不枚举」指针：`capabilities skill list` / `find` / `show --content`；不列 skill 清单、不复述规则正文；保持行预算 |
| `ai-system/cli/commands/aic-skill.md` | 更新说明：裸 `aic skill` 仍为交互式 launcher；skill 目录查询与按需加载走 `aic capabilities skill`；不新增 `aic skill list/find/show` 子命令 |
| `ai-system/tools/checks/capability_refs.py` | 不建第二套池；仅随 `derive_registry` 扩展自动覆盖 extensions / coolcollege / global 的 name 与 alias，保持 report-only |
| `ai-system/cli/tests/test_skill_catalog.py`（新增） | unittest 覆盖：投影字段与 per-source 数量、递归嵌套（6 个）、4 组裸名歧义 exit 2（含 `hotfix-test-doc` 的 workflow vs skill 候选）、跨 kind 去重（5 个 main-chain 不双份）、find 空结果 exit 0、show --content JSON 形状、缺源 SKIP、JSON 契约与退出码、输出按 id 排序（`test_derivation_is_deterministic`） |
| `ai-system/cli/tests/test_capabilities.py` | 更新：skill 计数断言（≥40 仍成立，补 catalog 条目）、保持 pointer-only 与 v1 信封断言、覆盖 `capabilities skill` 新子面 |
| `ai-system/cli/tests/test_skill_launcher.py` | 更新：递归后 launcher 可见 extensions 嵌套技能（10→16）及既有交互行为兼容 |
| `ai-system/reports/PROPOSALS.md`、`ai-system/reports/README.md` | 登记本提案（已登记；内容随本修订更新） |

Phase 2 可选（不在 Phase 1 实施）：`ai-system/tools/` 下 MCP server 或 pi 扩展入口，暴露 `list_skills` / `search_skills` / `get_skill`。

### 5.1 JSON 契约与 CLI 行为（Phase 1）

- **既有契约保持**：`capabilities list` / `query` / `verify` 的输出信封 `{version: 1, base, count, items}`、相对 path、pointer-only 条目字段（`REQUIRED_FIELDS`）不变；不新增字段、不删字段。
- **新增 `capabilities skill` 子面**：
  - `capabilities skill list [--source SOURCE] [--detail] --json`：信封沿用 `{version: 1, base, count, items}`；path 保持相对 ai-system 根（`base` 同现有约定）；默认紧凑条目 `{id, kind, name, source, path}`，`--detail` 追加 `{description, aliases, triggers, produces, artifact_target}`；递归全量 79 条（74 条 `skill:` + 5 条 `main-chain:` canonical）完整详情体积约 52KB，默认紧凑输出控制预算；支持 `--source` 过滤。**计数口径**：`capabilities skill list` 总数 79 = core 41 + extensions 16（11 条 `skill:extensions:*` + 5 条 `main-chain:*` canonical，`source` 均为 `extensions`）+ coolcollege 21 + global 1（local 存在则计入）；`capabilities list --kind skill` 为 74 条（41→74 是刻意扩张），`main-chain` 仍为 5 条不变。
  - **triggers 形状**：`triggers` 为字符串数组；由 frontmatter `triggers`（列表）或 `trigger`（单行/多行字符串，按行或逗号拆分）规范化而来，缺失或无法解析时为空数组；不改 `skill_scan` 现有 `trigger` 字段（保持单行字符串）。
  - `capabilities skill find <query> [--source SOURCE] --json`：按 name/description/alias 子串匹配；**未找到 exit 0 + `items: []`**（搜索语义，非错误）；仅用法错误 exit 2。
  - `capabilities skill show <id|name> [--content] --json`：按 id 精确命中优先，其次裸名；裸名多命中 → **exit 2** 并列出 `candidates`；未找到 → exit 2。`--content --json` 输出 `{"version": 1, "base": ..., "item": {...}, "content": "<完整 SKILL.md 文本>"}`（stdout 仍为纯 JSON）；不带 `--json` 时输出人类可读文本（`--content` 直接打印正文）。
  - 退出码统一：`0` 成功；`2` 用法错误 / 未找到（show）/ 歧义；`1` 运行错误（扫描失败等）。`--json` 模式下错误也输出 JSON 对象（含 `error` 与可选 `candidates`）；非 JSON 模式错误信息走 stderr。
- **体积预算**：`aic capabilities skill list --json` 默认紧凑（无 description）；完整详情仅在 `--detail` 输出；预算与示例写入 `cli/commands/aic-skill.md`。
- **不设 `description_override`**；description 一律来自 `SKILL.md` frontmatter。

### 5.2 身份、去重与歧义语义

- **稳定 id**：
  - core（`skills/`）：沿用既有 `skill:<相对 skills/ 的路径各部分用 : 连接>`（如 `skill:agent-browser`、`skill:architecture:design-review`），保持与既有 capabilities/tests 兼容；
  - extensions / coolcollege / global / local：`skill:<source>:<相对 source root 的路径各部分用 : 连接>`（如 `skill:extensions:hotfix-test-doc:skills:create`、`skill:coolcollege:k8s-logs`、`skill:global:evidence-driven-collaboration`）；
  - 已被 `main-chain:` 覆盖的同一 realpath 保留 canonical id `main-chain:<name>`（5 个：`confluence-markdown-publisher`、`tr5`、`archive-ipd-workspace`、`release-env-matrix`、`codeup-submit-mr`），不生成第二份 `skill:` 条目。
- **跨 kind 去重**：以 realpath 为键；main-chain canonical 优先；投影中 main-chain 条目补 description/source 供 `capabilities skill` 展示，`source` 取 `extensions` 并计入 `--source extensions` 过滤（因此 extensions 计数为 16：11 条 `skill:extensions:*` + 5 条 `main-chain:*` canonical）；不重复计入 79 个条目（5 个 main-chain 条目复用同一路径）。
- **歧义**：裸名命中多个 canonical 条目时 `show`/`query` exit 2 并列出候选 id；去重后裸名歧义 4 组：`k8s-logs`（core vs coolcollege）、`codeup-submit-mr`（extensions main-chain vs coolcollege）、`yapi-openapi`（extensions vs coolcollege）、`hotfix-test-doc`（`workflow:hotfix-test-doc` vs `skill:extensions:hotfix-test-doc`，跨 kind）。若不按 realpath 规范化，会出现 7 组 alias 冲突（另 4 组为 main-chain 与 extensions 同路径：`confluence-markdown-publisher`、`tr5`、`archive-ipd-workspace`、`release-env-matrix`），本提案通过 canonical 去重消除。`hotfix-test-doc` 属既有行为变化：`capabilities query hotfix-test-doc` 从 exit 0 变为 exit 2（候选含两个 id），全仓无直接调用。

## 6. Validation Plan

| 项 | 方法 | 通过标准 |
|---|---|---|
| V1 目录完整性（per-source） | `aic capabilities skill list --json`（递归语义） | core 41 / extensions 16 / coolcollege 21 固定断言；global 与 local 采用「存在则验证」（存在时断言条目字段与 path 可解析，不存在则 SKIP，不硬编码 1）；总数 = 实际各源之和（本机 79） |
| V2 递归嵌套 | 按 id 查询 `skill:extensions:hotfix-test-doc:skills:create`、`skill:extensions:hotfix-test-doc:skills:update` 与 `skill:extensions:tr5:skills:tr5-*` | 6 个嵌套技能均可见（extensions 10→16） |
| V3 查询与按需加载 | `aic capabilities skill find maven --json`、`aic capabilities skill show skill:java-maven --json`、`--content --json` | find 命中；show 返回 description/source/path/aliases；`--content --json` 的 `content` 字段为完整 `SKILL.md` 文本 |
| V4 歧义出口（裸名） | `aic capabilities skill show k8s-logs`、`codeup-submit-mr`、`yapi-openapi`、`hotfix-test-doc` | exit 2 并列出候选 id，不静默取首个（`hotfix-test-doc` 候选含 `workflow:hotfix-test-doc` 与 `skill:extensions:hotfix-test-doc`）；`show skill:java-maven`（id 精确）exit 0 |
| V5 跨 kind 去重 | `aic capabilities skill list --detail --json` 中检查 5 个 main-chain 路径；核对总数 79 = 74 `skill:` + 5 `main-chain:`，`--source extensions` = 16 | 同一 realpath 仅出现一次（canonical `main-chain:`，`source=extensions`），不出现双份 `skill:` 条目 |
| V6 既有契约保持 | 跑 `python3 -m unittest cli.tests.test_capabilities cli.tests.test_skill_catalog cli.tests.test_skill_launcher`；对比 `capabilities list --json` 输出 | 既有 v1 信封、相对 path、`REQUIRED_FIELDS` pointer-only 断言通过；`verify` 通过 |
| V7 引用池 | 在命令/工作流文档中引用 extensions / coolcollege skill 名，跑 `capability_refs` | 可解析（随 `derive_registry` 自动覆盖，无第二套池） |
| V8 缺源降级 | 在无 `extensions/`、无 `projects/coolcollege-skills/` 的干净副本运行 `capabilities verify` / `aic capabilities skill list --json` | 缺源 SKIP，0 error；不因缺目录变红 |
| V9 交互兼容 | `aic skill`（无子命令） | 仍进入原 skill_launcher 流程；`cli/commands/aic-skill.md` 已同步 |
| V10 指针与预算 | 检查 `skills/aic/SKILL.md` 行预算与内容；检查 `aic capabilities skill list --json` 紧凑输出体积 | 只含命令指针、无规则正文/skill 清单；默认输出不含 description 且体积受控 |
| V11 门禁 | `python3 tools/check.py --profile=change --scope=repo` | 0 error（WARN 逐条说明） |

## 7. Risks

| 风险 | 缓解 |
|---|---|
| 配置/描述漂移 | description 派生自 frontmatter；无 override 口子；`capabilities verify` 与单测校验；根配置只在 `skill-groups.yaml` |
| 递归变更影响 launcher | 共享发现函数统一语义后 launcher 会看到嵌套技能（10→16）；在变更说明与命令文档中标注，`test_skill_launcher.py` 覆盖原/新行为 |
| 递归误收非技能目录 | 共享函数只收「目录下存在 `SKILL.md`/`skill.md`」的目录，忽略隐藏目录；与现有 `find_entrypoint` 规则一致；core 41 计数回归断言不变 |
| 重名/跨 kind 歧义破坏既有调用 | 5 个 main-chain 路径按 realpath canonical 去重；裸名歧义 exit 2 并给候选；id 精确解析优先；保留 alias 兼容路径 |
| `hotfix-test-doc` 裸名从可解析变歧义（既有 alias 行为变化） | 已列明：`capabilities query hotfix-test-doc` 由 exit 0 变 exit 2（候选 `workflow:hotfix-test-doc` 与 `skill:extensions:hotfix-test-doc`）；全仓无直接调用；按 N1 方案① 接受该行为变化并加用例；若后续发现调用方改用精确 id |
| 上下文膨胀（catalog 过大） | 默认紧凑输出（无 description）；`--detail` / `--content` 显式调用；支持 `--source` 过滤；不默认注入、不接 hook |
| 既有 capabilities 契约被破坏 | 既有 `list/query/verify` 信封、相对 path、`REQUIRED_FIELDS` 不变；详情只在 `capabilities skill` 子面；`test_capabilities.py` 同步更新并保留原断言 |
| capability_refs 池扩张引入误报 | 名字池由 `derive_registry` 单一来源自动扩展，保持 report-only；同名歧义按候选集合判定 |
| core skill 无 `triggers` 字段 | Phase 1 只用 name/description/alias 匹配，不批量补 triggers；RFC-0002 触发短语检查缺口另案登记 |
| 与 P115/P116 契约冲突 | 不改 capability registry 语义、不改 skill frontmatter `produces`；仅扩展派生查询面 |

---

## Review Log

| Reviewer | Decision | Date |
|---|---|---|
| User (AI Maintainer operator) | **Approved**（评审侧 v4 通过并转达，可实施 Phase 1；待实施授权） | 2026-12-18 |
| Independent review round 1（2026-12-18，报告 `workspaces/_artifacts/review/261218-P117-proposal-review/review.md`） | **Needs revision**（F1–F5；已修订） | 2026-12-18 |
| Independent review round 2（2026-12-18，复核追加于 review.md §9） | **Needs revision**（B1 递归机制 / B2 身份歧义与跨 kind 去重 / B3 capabilities 契约兼容；本修订已处理 B1–B3 与 M1–M3） | 2026-12-18 |
| Independent review round 3（2026-12-18，追加于 review.md §10） | **Needs revision**（B1/B2/B3 已闭合；N1 `hotfix-test-doc` 歧义组、N2 canonical source 与计数口径、N3 细节；本修订已处理 N1–N3） | 2026-12-18 |
| Independent review round 4（2026-12-18，追加于 review.md §11） | **Approved**（v4 通过，可实施 Phase 1；无阻断项） | 2026-12-18 |
| Independent implementation review（2026-12-18，追加于 review.md §12） | **通过**（V1–V11 全部实测通过，无阻断项；O1/O2 已随收尾小修，O3 记 follow-up） | 2026-12-18 |

---

## Implementation Record

### Phase 1 — 技能目录投影与 `capabilities skill` 查询面（2026-12-18，已实施）

- **授权**：评审侧 2026-12-18「开始实施 P117 Phase 1」（四轮评审闭合，Approved，门禁 0e/0w）。
- **独立复核**：`workspaces/_artifacts/review/261218-P117-proposal-review/review.md` §12（V1–V11 判定表 + 命令实测），验收通过、无阻断项。
- **改动文件**：
  - 新增 `cli/services/skill_catalog.py`（薄投影：稳定 id、realpath 跨 kind 去重、按 id 排序、pointer-only 条目、find/show/read_content）
  - 新增 `cli/tests/test_skill_catalog.py`（投影与 CLI 契约，含 V1–V11 覆盖）
  - 修改 `tools/skill_index.py`（共享 `discover_skill_dirs` 任意深度递归；`skill_dirs` 容器口径保持顶层容器）
  - 修改 `cli/services/skill_scan.py`（`_skill_entrypoints` 全 roots 复用递归发现；extensions 10→16、总数 79）
  - 修改 `cli/services/capabilities.py`（`_derive_skills` 接入 catalog；新增 `capabilities skill list/find/show --content`；缺源 SKIP；裸名歧义 exit 2 + candidates；`--json` 错误 JSON）
  - 修改 `skills/aic/SKILL.md`、`cli/commands/aic-skill.md`（指针与命令说明；无规则正文/清单复制）
  - 修改 `cli/tests/test_capabilities.py`、`cli/tests/test_skill_launcher.py`（catalog 覆盖、嵌套发现、extensions 16 条）
  - 修改 `reports/PROPOSALS.md`、`reports/README.md`（索引同步）
- **实测验证**：
  - `python3 cli/main.py capabilities verify` → `OK: 173 capabilities verified`（rc=0）
  - `python3 -m unittest cli.tests.test_capabilities cli.tests.test_skill_catalog cli.tests.test_skill_launcher` → 59 tests OK
  - `python3 tools/check.py --profile=change --scope=repo` → `PASS: 0 error(s), 38 warning(s), 17 skipped`（WARN 均为既有项，无本次改动新增）
  - `python3 tools/proposal-audit.py` → `GATE ERRORS (0)` / `GATE WARNINGS (0)`
  - `capabilities skill list --json` → 79 条（core 41 / extensions 16 = 11 skill + 5 main-chain canonical / coolcollege 21 / global 1）；4 组裸名歧义 exit 2；`query hotfix-test-doc` 由 exit 0 变 exit 2（§5.2 已列明行为变化）
- **复核观察处置**：
  - O1（低）：`tools/skill_index.py` 的 `_container_dirs` 恢复顶层容器口径（不再递归进入技能目录），`skill_dirs(root)[1]` 回到 `['architecture']`，新增回归测试。
  - O2（低）：`skill_catalog.build_catalog` 对「不同 path 映射同一 id」显式抛 `SkillCatalogError`（不再静默丢弃），新增 `.opencode`/`.claude` 同名 local 测试。
  - O3（信息级）：catalog 固定 `DEFAULT_ENV` 与 launcher `--environment` 的潜在视图差异留作后续一致性改进（当前根配置显式登记时无差异）。
- **未做**：Phase 2（MCP/pi 扩展工具按需加载）仍为可选，未启动。
