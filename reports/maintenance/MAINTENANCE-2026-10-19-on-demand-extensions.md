# 系统巡检报告 — 2026-10-19（on-demand / Scope: extensions）

- 类型: 系统巡检（MAINTENANCE）
- 模式: on-demand（临时专项）
- 范围: `extensions` —— 专项评估 `coolcollege-skills/skills/beisen-hotfix-onepage-creater`
  接入 extensions 的可行性，并将其中的 MCP 依赖对齐到本工作区已有能力
- 日期: 2026-10-19
- 资格考: `metrics/maintenance-exam-20261019-185145.json`（5/5，E1–E5 全过，本会话内完成）

---

## 一、工具校验结果（自动生成，AI 核对补充）

| 检查 | 结果 |
|---|---|
| quick-check | verdict **OK**（findings 0；Skills 39 / Files 39 / BLOCKERS 0 / ERRORS 0 / WARNINGS 199＝baseline，new 0） |
| lint（repo-lint） | Skills 39 \| Files 39 \| BLOCKERS 0 \| ERRORS 0 \| WARNINGS **199**（baseline 199，new 0） |
| path（path-audit） | files=271 refs=1059 placeholders=136 known_debt=3；**BROKEN 0**，无越界绝对路径 |
| extensions（extensions-lint） | **0 errors, 0 warnings**（本轮 M3 修复后；修复前为 `1 warning: yapi-openapi missing SKILL.md`） |
| check.py（门禁） | **PASS**（2 warnings：15 个 open proposal + 4 个 open action item，均为既有存量） |
| maintain-delta --check | verdict=**NO_CHANGES**（自 2026-10-19 完整巡检后 ai-system 无提交变化） |

### 指标对比（vs 上期快照 `2026-10-18T22:10:23`）

| 指标 | 上期 | 本期 | 变化 | 说明 |
|---|---|---|---|---|
| Skills | 39 | 39 | = | 均 492→494 行（bugfix/review/repository-maintainer 微增，属 10-19 巡检修复） |
| Workflows | 16 | 16 | = | — |
| RFC | 14 | 14 | = | — |
| Governance | 74 | 68 | **-6** | **已解释**：非删除。指标口径今日变更（`bc782ff`「指标噪声」修复）新增 `exclude=memory/drafts`，把 P71 Experience Inbox 草稿排除；10-18 快照计入的 6 份草稿于 10-18 晋升后已删。governance/ 无文件被删（`git log --diff-filter=D` 无记录） |
| Templates | 27 | 27 | = | — |
| Frontmatter | 32 有效 / 1 缺失 | 32 有效 / 1 缺失 | = | 既有 |

---

## 二、巡检发现（按严重度分级）

### 高（High）

- **H1｜能力重叠：`beisen-hotfix-onepage-creater` 与既有 `extensions/hotfix-test-doc` 同为「HotFix 一页纸」**
  证据（同源事实）：二者目标页**同一模板**（Confluence pageId `595684344`）、同一目录层级
  （`02 HotFix 一页纸 → YY.MM Hotfix一页纸 → YY.MM 姓名`）、同一触发词（"生成一页纸"/"更新一页纸"）。
  `hotfix-test-doc` 已是一个**自包含**扩展（`skills/create` + `skills/update` + 校验/验证脚本 + 模板副本）。
  → 若以**独立平铺扩展**接入 creater，将形成同一能力的两套实现与两条维护线（双写、易漂移）。
  **接入前必须先裁定：并入既有（对齐收敛）还是并列独立。**

- **H2｜MCP 依赖在本工作区不存在，直接接入即运行期失效**
  creater 全程依赖两个 MCP：`wiki-jira`（Confluence）与**云效/Yunxiao**（Codeup）。
  本工作区未登记这两个 MCP，其能力由**本地脚本扩展**提供：
  `extensions/confluence-markdown-publisher`（+ `hotfix-test-doc/scripts`）与 `extensions/codeup-submit-mr`。
  → 必须按下文 §2.2 映射表把 MCP 调用替换为既有能力（这正是本次 Scope 的「切换已有能力 + 对齐」）。

### 中（Medium）

- **M1｜对齐存在 2 处能力缺口（G1/G2）** —— 详见 §2.2 标注：
  - **G1**：无「按 `parent_id` 列子页」CLI。`get_confluence_page_tree.py` 只支持按**标题子串**搜索（CQL `title ~`），
    creater 的 `confluence_get_page_children(parent_id=...)`（已知父页 ID 直接列子页）无等价项。
  - **G2**：无「用 **storage HTML** 建页」CLI。`publish_markdown_to_confluence.py` 只接受 Markdown；
    `republish_storage.py` 只**更新已存在的页**（入参 page_id）。creater 的
    `confluence_create_page(content_format="storage")`（直接以 storage HTML 建页）需回落到库函数
    `upload_confluence_image.create_page(...)`。
  → 两缺口都可在 `confluence-markdown-publisher` 内补齐（加 `--parent-id` / 加 create-from-storage 入口），**属结构改动，仅建议**。
  - **G3｜create 主路径不携带模板样式（2026-10-19 追加，用户追问后核实）**：`template_content.md` 是 **Markdown** 副本
    （管道表格），create 经 `markdown` 库渲染（实测输出 `<table><thead><tbody>`，**无 `class` / 无 `<colgroup>` 宽度**）；
    而模板页 `595684344` 实测 storage 含 `colgroup`×16 / `fixed-table`×5 / `relative-table`×2 / `style="width`×26。
    → **走 Markdown 路径建出的页，表格样式与模板不一致**（`WIKI-TABLES.md` 第 1 节即警告「缺 `<col>` 宽度会挤窄」）。
    因此本次 B1 只是「把规范与工具备齐」，**并未保证 create 输出保留模板样式**（update 路径读回现页做定点替换，未触碰章节的样式天然保留）。
    → **用户裁定方案 ① 后已闭合**（见下方「决策与实施记录 · G3 批」）：create 改为以模板 storage 为底。

- **M2｜用户身份/Review 人来源不统一**
  creater 用**本地配置** `~/.beisen-hotfix-onepage.json`（`user_name`/`repo_root`/`reviewer`），
  并在「十、方案Review记录」「闭环六、Review人最终确认」**预填 Review 人**；
  `hotfix-test-doc` 用 **git author → Confluence 显示名映射**，Review 人留待发布后填写。
  → 对齐需统一「身份 / Review 人」单一来源（两处各持一套是漂移隐患）。
  → **用户裁定「原 skill 即需求、无条件吸收」后已吸收**（A2）：优先读 `~/.beisen-hotfix-onepage.json`，缺失回退 git author 映射；Review 人预填 `{reviewer}`。

- **M3｜`extensions-lint` 既有告警：`yapi-openapi` 缺 SKILL.md**
  该目录是**符号链接**，指向 `coolcollege-skills/yapi-openapi`（**旧的顶层布局**）；
  同仓现已迁移到 `skills/yapi-openapi`（新布局）。属既有债，但**与本次同源**（coolcollege-skills 接入）。
  → **已治理（方案 B）**：`extensions/yapi-openapi` 由「指向**未跟踪**旧布局的绝对路径软链」改为**复制的真实目录**（自包含）。
  核实依据：软链目标 `coolcollege-skills/yapi-openapi` **未被 git 跟踪**（杂散目录、无 SKILL.md）；受跟踪的是 `skills/yapi-openapi`。
  结果：`extensions-lint` **0 errors 0 warnings**（原告警消除）。

### 低 / 信息（Low / Info）

- **L1｜coolcollege-skills 余下技能与本扩展仓存在重复/近似**，同源接入应统一决策：
  `codeup-submit-mr`（≈ `extensions/codeup-submit-mr`）、`yapi-openapi`（已软链）、
  `codeup-create-merge-request`（云效 MCP 版）、`beisen-confluence-wiki`/`jira-hotfix-wiki`（MCP 版一页纸）、
  `beisen-hotfix-onepage-audit`（一页纸审计，本仓**无**对应能力，属增量价值）。
- **I1｜denominator**：本次 P71 5.9 计数 0/0/0/0/0；快照见
  `metrics/by-machine/<machine-id>/knowledge-runs.jsonl`（末行，ts 2026-10-19T18:55）。

---

## 二.2 MCP → 已有能力 对齐映射表（本次核心交付）

### A. Confluence（`wiki-jira` MCP → `extensions/confluence-markdown-publisher` + `hotfix-test-doc/scripts`）

| creater 中的 MCP 调用 | 本工作区已有能力 | 状态 |
|---|---|---|
| `confluence_get_page(page_id, convert_to_markdown=false, include_metadata=true)` | `confluence-markdown-publisher/scripts/get_confluence_page.py --page-id <id> --output <f> --json`（返回 storage 正文 + version） | ✅ 等价 |
| `confluence_get_page_children(parent_id=...)` | `get_confluence_page_tree.py --page-title "<已知标题>" --space-key CoolAcademy --view tree` | ⚠️ **G1**：仅按标题，无 `--parent-id` |
| `confluence_search(query='title ~ "..."')` | 同上 `get_confluence_page_tree.py --page-title <子串>`（CQL `title ~`） | ✅ 等价 |
| `confluence_get_page` 取 `space.key` | `load_config_from_env()` → `CONFLUENCE_SPACE_KEY`（env `~/.ai-env/confluence.env`） | ✅ 等价（改用环境配置，不再硬编码） |
| `confluence_create_page(space_key, parent_id, title, content, content_format="storage")` | 库函数 `upload_confluence_image.create_page(...)`（storage 正文）；`publish_markdown_to_confluence.py --exact-title`（**Markdown** 入口） | ⚠️ **G2**：无 storage 建页 CLI |
| `confluence_update_page(page_id, title, content, content_format="storage")` | `update_confluence_page.py --page-id <id> --html-file <f>`（整页写回）／`--old-text/--new-text --dry-run`（定点改）；库函数 `update_page_storage(...)`（version+1，带 409 重试） | ✅ 等价 |
| `confluence_upload_attachment(content_id, file_path, comment)` | `confluence-markdown-publisher/scripts/upload_confluence_image.py`／`hotfix-test-doc/scripts/upload_attachment.py` | ✅ 等价 |

### B. Codeup/云效（Yunxiao MCP → `extensions/codeup-submit-mr`）

| creater 中的 MCP 调用 | 本工作区已有能力 | 状态 |
|---|---|---|
| `get_current_organization_info` → organizationId | `codeup-mr.py` 凭据（`-o` / `ORG_ID` / `~/.codeup/credentials.json`） | ✅ 等价（配置化，不写进 skill） |
| `list_repositories(search=...)` → repositoryId | `codeup-mr.py search-repos -q <关键词>` | ✅ 等价 |
| `list_change_requests(projectIds, state="opened"/"merged", search=...)` | `codeup-mr.py -r <projectId> list -s opened\|merged -q <关键词>` | ✅ 等价（含 `-q` 标题搜索） |
| `create_change_request(organizationId, repositoryId, title, sourceBranch, targetBranch, description)` | `codeup-mr.py -r <projectId> create --source-branch <> --target-branch <> --title <> --description-file <f>` | ✅ 等价 |

> 结论：Codeup 侧 **100% 可对齐**；Confluence 侧除 **G1/G2** 两处需补工具外均可对齐。

### C. 差异对比表（creater vs 既有 `hotfix-test-doc`）

| 维度 | beisen-hotfix-onepage-creater | 既有 hotfix-test-doc + 脚本 | 对齐结论 |
|---|---|---|---|
| 传输 | `wiki-jira` MCP + 云效 MCP | 本地脚本（Confluence REST / Codeup OpenAPI） | **替换**（§2.2） |
| 正文格式 | **storage HTML** 端到端（严格 XHTML） | Markdown → storage（publisher 渲染） | 需裁定：保留 storage 保真 vs 收敛到 Markdown |
| 表格规范 | `WIKI-TABLES.md`：8 表 class/`<col>` 宽度/`<thead>`·`<tbody>`/标签重叠坑/XML 良构预校验 | 模板 md + `<td></td>→<br/>` 空单元守卫 | creater **增量资产**，建议收编 |
| 模板来源 | 运行时抓取线上模板页 storage | 仓内 `template_content.md` canonical 副本 + 版本追踪 | creater 取线上、hotfix-test-doc 取仓内 → 二选一 |
| 标题格式 | `YYYYMMDD - 问题简述HotFix - 姓名` | `YYYYMMDD-概述-用户名` | 二者均「日期-概述-姓名」，仅分隔符不同 |
| 身份来源 | `~/.beisen-hotfix-onepage.json`（user_name/repo_root/reviewer） | git author→显示名映射 | 见 M2，需统一 |
| Review 人 | 预填 `{reviewer}`（十节 + 闭环六） | 留待发布后 | creater 增量，建议收编 |
| 代码比对 | 云效 MCP 建 PR，**禁止** Compare 地址 | git compare URL 兜底 / 会话内 MR 复用 | 对齐到 codeup-submit-mr（建/复用 MR） |
| 分支规范 | `cc{YYYYMMDD}_{desc}_{service}` | 自动识别 `cc(\d{8})` | 与 ai-system `plain` 预设一致，兼容 |
| 建页前质量门 | **5 维业务测试自检**（现象/根因/根因解/设计/影响点） | `validate_hotfix_doc.py`（占位符/章节） | 二者互补，建议合并 |
| 更新模式 | 「更新补充」U1–U6：读回为基线 → **禁改章节白名单**（九节测试环节/签字列/十节/底部流程）零触碰 → 章节级 diff 用户确认 → 整页写回 | fetch → 探测标题 → 正则替换章节 → 确认 → version 重试 | creater 的**白名单/零触碰**更严，建议收编 |
| 页面结构 | 一页纸八节 + 闭环 | 同（同一模板） | 一致 |

---

## 三、一致性抽查结论

| 检查项 | 结论 |
|---|---|
| workflows/*.md 八节结构与术语 / Runtime 引用 / Preconditions→Next 链 | ✅ 通过（check.py 16 workflows / 14 commands；`check_registry`/`check_next_sections` 无报错） |
| config/workflows/*.yaml 注册表保持最小（name/workflow/runtime） | ✅ 通过（17 个 yaml 均 ≤130 字节，无 inputs/outputs/next 回涨） |
| 被引用路径存在（governance/standards、loaders、templates/prompts、cli/commands） | ✅ 通过（path-audit BROKEN 0；quick-check 无断链） |
| 文档-现实一致（AGENTS.md / CONTRACT 图 / OPERATIONS 章节 vs 实际布局） | ✅ 通过（quick-check：no broken path dependencies） |
| 状态卫生（workspaces/.aic-state.yaml 项目/变更引用仍存在） | ✅ 通过（6 个项目键均对应现存工作区） |
| 运行日志覆盖（未提交改动 vs logs/ 记录） | ✅ 通过（`git -C ai-system status` 与 `git -C extensions status` 均 clean，无未归属改动） |
| 提案遗留（`proposal-audit --refresh-index`） | ⚠️ 存量 94 项；check.py 报 **15 open proposal + 4 open action item**（既有，非本次引入），处置见 §四 |
| 知识生命周期（P71 5.9） | ✅ Inbox 为空，0/0/0/0/0；denominator 已快照（见 I1） |

---

## 四、修复动作与建议清单

> 结构性改动一律**仅建议**（OPERATIONS 11：Analyze → Propose → Review → Approve）；
> 需用户逐项确认后才落地。

### 建议（状态见「决策与实施记录」；第 1 项已裁定为方案 A 并执行，2–5 项部分随 B5 落地）

1. **【已裁定｜方案 A 并入 hotfix-test-doc，已执行 B1–B6】** `beisen-hotfix-onepage-creater` 的接入形态：
   - **方案 A（推荐）｜并入 `hotfix-test-doc`**：把 creater 的增量资产
     （`WIKI-TABLES.md` 表格/storage 规范、Review 人配置、更新模式禁改章节白名单、5 维自检）
     收编进既有扩展，MCP→脚本，**不新增平铺扩展**。理由：单实现、单维护线，符合「最小变更 / 不搬职责」。
   - **方案 B｜新建独立扩展**（如 `extensions/beisen-hotfix-onepage-creater`）：保留 skill 原结构，MCP→脚本。
     代价：与 `hotfix-test-doc` 双实现，长期漂移。
   - **方案 C｜仅登记为可选外部能力**（`config/main-chain-capabilities.yaml`）不做内容对齐 —— **不满足**「切换为已有能力」，仅列出备选。
2. **【先决｜两方案共性】** 补齐 Confluence 能力缺口 **G1（`--parent-id` 列子页）** 与 **G2（storage HTML 建页入口）**。
3. **【对齐规范】** 统一「身份/Review 人」单一来源（M2）；建议以配置（`~/.ai-env` 或 skill 配置）为单一源，两种技能共用。
4. **【同源治理｜部分已执行】** `extensions-lint` 告警 **M3 已修复**（方案 B：`yapi-openapi` 软链 → 复制的真实目录，lint 归零）。
   对 **L1** 列出的同源重复技能（`codeup-submit-mr` / `codeup-create-merge-request` / `beisen-confluence-wiki` / `jira-hotfix-wiki`）：
   经核查，`coolcollege-skills` 属**另一团队的仓**，我们**不擅自改动**——已产出**去留口径**（见下表），建议以「设计建议 / hand-over」形式交给对方；其中 `beisen-hotfix-onepage-audit` 为本仓**缺失的新能力**，列为后续**候选吸收**项。
5. **【提案处置】** 15 个 open proposal + 4 个 open action item 为存量（见 §三）；
   本次不逐项处置，建议在原属的 weekly/monthly 巡检中按 `reports/PROPOSALS.md` 逐条给出 approve/implement/reject/defer。

### 决策与实施记录（本轮）

**用户裁定**：**方案 A —— 并入 `hotfix-test-doc`**（2026-10-19，逐项确认「全量执行 B1–B6」）。授权后实施批次落于 `extensions` 仓（提交 **`33622c3`**，10 文件 +497/−11）：

| 批次 | 落点 | 说明 |
|---|---|---|
| B1 | `extensions/hotfix-test-doc/references/wiki-tables.md`（新） | 移植 creater 的 storage 表格/XHTML 规范（8 表 / `<col>` 宽度 / thead·tbody / 标签重叠坑 / XML 良构预校验） |
| B2 | `extensions/hotfix-test-doc/references/mcp-to-scripts.md`（新） | MCP → 本地脚本对齐映射（Confluence + Codeup）+ 未吸收项与理由 |
| B3 | `extensions/hotfix-test-doc/skills/update/SKILL.md` | 并入 §4.5 禁改章节白名单 + 变更类型映射 + 章节级 diff 确认 + 整页写回 |
| B4 | `extensions/hotfix-test-doc/skills/create/SKILL.md` | 并入 §5.5 5 维业务测试自检 + 表格前必读 wiki-tables |
| B5 | `extensions/confluence-markdown-publisher`（scripts + SKILL.md） | 补 **G1**（`get_confluence_page_tree.py --parent-id`）+ **G2**（新增 `create_confluence_page.py`，storage HTML 建页） |
| B6 | `hotfix-test-doc` / `confluence-markdown-publisher` 两处 `OPTIMIZATION_LOG.md` | 记录本次吸收/增强决策 |

**未做**：不改 `hotfix-test-doc` 标题格式（`verify_hotfix_page.py` 依赖既有正则）；**M2**（身份/Review 人来源统一）未吸收，另留一轮。

#### G3 批（用户追问「是否保留样式」后裁定方案 ①，已闭合，`extensions` 提交 `9f7dcd9`）

| 动作 | 落点 | 说明 |
|---|---|---|
| G3-1 | `extensions/hotfix-test-doc/scripts/fetch_hotfix_template.py`（新） | 取线上模板 storage（pageId 来自 `template_version.json`）+ XML 良构预校验 + 写「填充用 base」 |
| G3-2 | `extensions/hotfix-test-doc/scripts/create_confluence_page.py`（新，自包含副本） | 从 storage HTML 建页 |
| G3-3 | `extensions/hotfix-test-doc/scripts/get_confluence_page_tree.py`（改） | 同步 `--parent-id`，消除 B5 引入的**副本漂移** |
| G3-4 | `extensions/hotfix-test-doc/skills/create/SKILL.md`（改） | §4 增「**方式 A 以模板 storage 为底（推荐，保样式）**/ 方式 B Markdown（不保样式）」；§5/§6 按方式分支；guardrails 增样式首选 |
| G3-5 | `references/wiki-tables.md` §2 + `SKILL.md` + `OPTIMIZATION_LOG.md` | 补实测（线上 storage 已良构）、依赖路径、决策记录 |

**G3 验证（证据）**：`fetch_hotfix_template.py` 真实拉取模板 → `{"title":"HotFix后端一页纸模板","version":20,"tables":8,"colgroups":8}`，**XML 良构 PASS**，`exit 0`；本地 base 8 `colgroup` / 5 `fixed-table`；两处脚本副本 `diff` 一致；`py_compile` OK；extensions pre-commit 全绿。

**关键结论**：模板页 storage 实测含 `colgroup`×16 / `fixed-table`×5 / `relative-table`×2，而 Markdown 渲染输出为 **0** —— 故 create 默认路径改为「以模板 storage 为底填充」，可**保留模板表格样式**（列宽/class 不丢）。
**连带小修**：`confluence-markdown-publisher/SKILL.md` 环境示例占位 `CONFLUENCE_PERSONAL_TOKEN=<token>` 被 extensions 脱敏门禁误判 HIGH → 改 `${CONFLUENCE_PERSONAL_TOKEN}` 形式（仅占位示例，非真实凭据）。

#### 实施验证（证据）

- `python3 -m py_compile get_confluence_page_tree.py create_confluence_page.py` → **OK**
- `get_confluence_page_tree.py --help` → `(--page-title X | --parent-id Y)` 互斥必选（既有 `--page-title` 用法不变）
- **真实 wiki 只读冒烟**：`--parent-id 595667278` → 返回 4 个子页（`HotFix归档` / `26.08` / `26.09` / `26.10 Hotfix 一页纸`），exit 0；`--page-title "26.10 Hotfix"` → 返回 `693662928 26.10 Hotfix 一页纸`（既有路径**无回归**）
- `python3 ai-system/tools/extensions-lint.py` → `0 errors, 1 warnings`（既有 `yapi-openapi`，未新增）
- `extensions` pre-commit 全绿（extensions-lint + 脱敏扫描 `staged files clean`）

#### 吸收批次（A1/A2/A4/A5，原则「原 skill 即需求、唯一改造=MCP→本地脚本」，`extensions` 提交 `60c06a0` + `6348a9f`）

用户纠正：应**无条件吸收**原 skill，只把 MCP 换成本地脚本；此前把身份/Review 人/标题格式当差异项搁置是错的。补齐吸收：

| 项 | 落点 |
|---|---|
| 原 skill 头部（triggers / 核心原则 / 关键 Wiki 地址含根目录 `595667278` / 本地配置 §0 / 模式判断） | `hotfix-test-doc/SKILL.md` |
| 信息收集三轮（分析来源/服务分支/修复细节）· 标题格式 `YYYYMMDD - 问题简述HotFix - 姓名` · **Review 人预填** + 「Review 人≠Jira 评论人」· §8 上传附件 · 核心规则速查表 · 建页后记录 pageId | `skills/create/SKILL.md` |
| **代码 / 分支 / PR 委派**（A4）：分支走 `plain` 预设、代码走 bugfix hotfix、PR 走 `codeup-submit-mr`（不重实现） | `skills/create/SKILL.md` §1.5 |
| U1 页面定位优先级 · §4.6 取变更事实（不信记忆信仓库）· §4.7 更新自检 2 条 · 「不加更新记录行」 | `skills/update/SKILL.md` |
| 标题**双格式兼容**（不破坏既有页与校验） | `scripts/verify_hotfix_page.py` |
| 硬编码人名 → `{user_name}`；描述去外部扩展引用 | `skills/create/SKILL.md`、`README.md` |

**验证**：标题正则实测两种格式均 PASS、无效格式 FAIL；`extensions-lint` 0 error/1 warning（未新增）；`py_compile` 无告警；`grep` 核对章节齐全、无新增硬编码人名。**A4 明确只委派不重实现**（分支格式与 ai-system `plain` 预设一致）。

#### 同源治理（M3 已执行；L1 口径见下，`extensions` 提交 `2bcdd32`）

**M3 已修复**：`extensions/yapi-openapi` 由「指向**未跟踪**旧布局的绝对路径软链」改为**复制的真实目录**（方案 B）。
验证：`extensions-lint` **0 errors 0 warnings**；`py_compile scripts/yapi.py` OK；未携带 `.yapi-token.env` / `__pycache__`；`SKILL.md` 两处 token 占位改为 `your_token_here`（原形态被脱敏门禁误判 HIGH）。

**L1 去留口径（跨仓，建议 hand-over；本仓不执行）**：

| 项 | 位置 | 处置口径 |
|---|---|---|
| `codeup-submit-mr` | 两边 | 我方版本更新更全（含 Code Review/评论段、`codeup_mr_test.py`；`codeup-mr.py` 亦不同）→ 建议对方同步我方为准 |
| `codeup-create-merge-request` | coolcollege | MCP（user-yunxiao）版建 MR，与 codeup-submit-mr 重复 → 建议废弃/合并 |
| `jira-hotfix-wiki` | coolcollege | MCP 版一页纸，**硬编码 26.06/韩朋/孟政国** → 已被 hotfix-test-doc 取代，建议废弃 |
| `beisen-confluence-wiki` | coolcollege | 776 行 MCP 版通用建页，与 confluence-markdown-publisher/tr5 重叠 → 建议评估收敛 |
| `beisen-hotfix-onepage-creater` | coolcollege | 已并入 hotfix-test-doc → 对方标 superseded |
| `beisen-hotfix-onepage-audit` | coolcollege | **本仓缺失的新能力**（一页纸↔代码 diff 双向对账 / 夹带 / 高危红灯）→ 列为后续**候选吸收** |
| `yapi-openapi` | 两边 | 本仓已自包含；对方旧顶层副本**未被 git 跟踪** → 建议清理 |

> `coolcollege-skills` 属**另一团队的仓**，本仓不擅自改动；上表除 M3 外均转为 hand-over 建议。

#### 颜色/样式保真门禁（追加：用户反馈「颜色未保留」后，`extensions` 提交 `b902227`）

**根因（取证，D-REPRO）**：用户页 `722728242` **v1 出生即** `color:` 25→**0**、表格为 `class="fixed-table" data-layout="default" style="width: 100.0%;"` → 正文**被重新生成**，非模板复用。
**证伪「MCP 兼容性更好」**：MCP 与 REST 同打 `/rest/api/content`，MCP 仅薄封装。**受控测试**（用户授权；测试页 `722728257`，用后即删 204→404）：以模板 storage 经 REST 建页 → 读回**逐字节 IDENTICAL**（colgroup 8/8、`relative-table` 2/2、颜色 4/4）；对照页 `722703899` 亦为模板原样。→ **通道等价，不是兼容性问题，是「正文怎么生成」**。

**实施**：新增 `check_hotfix_storage.py`（发布前签名校验：`data-layout`=重生成；模板**表头颜色**必填橙/红丢失）→ 建页**只走方式 A** → `verify_hotfix_page.py` 加同签名断言；**巡检服务改为「一个服务一行」**（create/update/wiki-tables）。
**验证**：check 正例 PASS / 反例（注入 `data-layout`+去色）**FAIL(exit1)**；verify `722728242` **FAIL**、`722703899`（模板一致）**PASS**（不误杀）。

**⏳ 并发会话归因**：本批与另一会话提交 `71c380b`（配置路径可配置化 `onepage_config.py`，闭合 M2）**同期且互补**（改不同文件/行），**未覆盖**；两批最终 lint 0/0、pre-commit 全绿。

**追加（结构宏层，`a60c0d5`）**：样式其实是多层次；除「表格结构 / 行内颜色」外，**结构宏**（`ac:structured-macro`）也是样式。用户指出模板「上线变更完成后…」行有样式效果 → 实为 **`tip` 宏提示面板**（模板宏集合 `['tip']`，页面为空）。→ 签名校验**新增「宏名集合必保留」**；并修复用户页 `722728242` 补回 `tip` 宏（**v3→v4**，文字零改动）。至此门禁覆盖三层：表格结构（INFO）/ 行内颜色 / 结构宏（+ 无 `data-layout`）。

#### 模板处理重构：令牌化 storage + 字段填充器（方案 1，`extensions` 提交 `7e65dc1`）

**背景**：保真（取模板 storage）与高效填充（Markdown 渲染）长期对立；用户要求「既保效果、又高效替换、且省略 md 模板」，并声明 **模板非我们可控、不可修改**。

**方案（本地派生，线上模板只读）**：
- `sync_template.py`：拉线上模板 → 按**锚点**注入 16 令牌 + 捕获**行原型** → `templates/*.tokens.html`；`--check` **漂移检测**；锚点缺失 / XML 良构失败 → **硬失败**。
- `fill_hotfix_storage.py`：字段 JSON → 替换令牌；`services`/`impacts`/`monitor` **生成表格行**（克隆模板行原型、`rowspan` 随服务数调整）；**自动跑签名校验**；残留 `{{}}` → 失败。
- **删除 `template_content.md`**（Markdown 模板彻底移除）；`create` SKILL / `SKILL.md` / `README.md` 改「填字段」语义；`check_hotfix_storage.py` 增「残留令牌」拦截。

**实测**：填充产物 8 表 / 8 `colgroup` / `relative-table`×2、表头颜色齐全、宏 `tip` 保留、**监控表 `rowspan="3"` 每服务一行**、残留令牌 0、`data-layout` 0 → **签名校验 PASS**；`sync_template.py --check` → 模板未变。

**影响**：保真 ✅✅ / 填充 ✅✅ / 去 md ✅；模板漂移由 `--check` + 锚点断言兜底（模板被他人改 → 报警或硬失败，**不产出坏页**）。

**页面收尾（`722728242` v4→v8）**：监控表**按服务各一行**（每环境 3 行）；补回「2、问题地址」模板必填标记；闭环 5 处标题由段落改回模板 **`<h2>`** 级别、分隔 `<h3>` 补红；补回九节表头**红色签字提示**（表格内字体颜色）；七.1 **PR 地址改为可点击链接**（裸 URL → `<a href>`）。**未改**：闭环标题/五/六 的「无↔日志分级」（疑为有意的变更描述替换）。`verify` 仍仅报 `data-layout`（表格保持现状，用户裁定）。

**重生成评估（已停，未执行）**：工具保真内核经测试页验证（仅 Confluence 自动补 `<tbody>`）；但**令牌覆盖不全** → 重生成会丢「八节 2、潜在风险」正文 → 判**不安全**，改为打补丁。待补全槽位后再评估重生成。

### 已执行（ai-system 侧，非结构性）

- 本报告 + `reports/README.md` 索引登记 + `config/maintenance.yaml` last_findings + 资格考记录 + P71 5.9 快照（均为 sanctioned 输出）。

---

## 五、quick-check 趋势（自动生成）

| 日期 | verdict | findings |
|---|---|---|
| 2026-10-12 | OK | 0 |
| 2026-10-13 | OK | 0 |
| 2026-10-14 | OK | 0 |
| 2026-10-15 | OK | 0 |
| 2026-10-16 | OK | 0 |
| 2026-10-18 | OK | 0 |
| 2026-10-19 | OK | 0 |

---

## 附：本次报告字段纪律

- P71 5.9 计数：generated 0 / triaged 0 / promoted 0 / redirected 0 / discarded 0（无丢弃，无需理由；无候选被当知识引用）。
- 机器: `<machine-id>`。
- 运行 denominator 快照: `metrics/by-machine/<machine-id>/knowledge-runs.jsonl`（末行）。
- 指标快照: `metrics/maintain-2026-10-19.json`。
- 资格考: `metrics/maintenance-exam-20261019-185145.json`（5/5）。