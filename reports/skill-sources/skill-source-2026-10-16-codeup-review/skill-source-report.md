# Skill 来源评估报告: 阿里云云效 Codeup 代码评审能力（CLI / OpenAPI / MCP）

- 日期 / Date: 2026-10-16
- 来源 / Source: 阿里云云效（Alibaba Cloud DevOps）官方开发者资源
  - 云效 CLI（`aliyun devops` 插件）：https://help.aliyun.com/zh/yunxiao/developer-reference/how-to-install-initialize-and-use-the-apsara-devops-cli
  - 云效 OpenAPI（新版 API参考）：https://help.aliyun.com/zh/yunxiao/developer-reference/api-reference-standard-proprietary/
  - 云效 OpenAPI（旧版 devops 2021-06-25，**不推荐**）：https://help.aliyun.com/zh/yunxiao/developer-reference/api-reference/
  - 云效 MCP Server：https://help.aliyun.com/zh/yunxiao/developer-reference/cloud-effect-mcp-tool-instructions ｜ https://github.com/aliyun/alibabacloud-devops-mcp-server
- 评估目标 / Target: 为「在现有 Codeup MR 管理之上，增加云效代码评审能力（读评论 / 发评论 / 评审动作）」判断能力来源与落地形态；并回答「是否用阿里云 CLI 替换现有 codeup 工具、是否新建基于 codeup 的 skill」
- 报告名称 / Report Name: aliyun-codeup-review
- 分类框架 / Framework: `reports/assessments/THIRD-PARTY-SKILL-ASSESSMENT-2026-08-01.md`（高价值 / 中价值 / 低·无价值；以原生资产重写，不复制三方文件）
- 参照先例 / Precedent: `reports/skill-sources/skill-source-2026-08-20-discernment-nudge/`

> **性质说明**：本次「来源」不是第三方 skill 仓库，而是**官方平台能力源**（CLI / OpenAPI / MCP）。因此下文以「能力项」而非「skill 文件」为单位做参考价值分类，吸收判断同样遵循 Evolution Principle 与 skill-policy（原生重写，不复制三方文件）。

---

## 一、创建前搜索（Step 0，避免重复）

### 本地资产扫描（`skills/`, `governance/`, `templates/`, `config/`）

- `grep -ril "codeup|changeRequest|merge_request|云效" ai-system/skills` → **零命中**：ai-system 核心 `skills/` 中**无** Codeup / MR 相关技能。
- 现有最接近资产在 **extensions** 域，不在 skills 域：
  - `extensions/codeup-submit-mr/`（`codeup-mr.py`，零依赖 Python，`x-yunxiao-token` + `oapi/v1/codeup/...`）——覆盖 MR `create` / `list` / `get` / `update` / `search-repos`，**不含评论/评审能力**。
  - 该扩展同时实现 bugfix hotfix 的 MR provider 契约（`config/workflows/bugfix-modes.yaml` 的 `mr.provider`，契约见 `templates/runtime/runtime-bugfix.md` Phase 6.6），并注册于 `config/skill-groups.yaml`。
- 与评审相关的**内部**技能 `skills/review` / `skills/review-changes`：审查**本地 diff 的工程质量**（Design/Code/Standards/Quality），是**内部质量门禁**，与「在 Codeup MR 上读/发评审评论」**分层不同**（一个审本地改动，一个操作平台侧 MR 会话）。
- 结论：**「Codeup MR 评审评论（读评论 + 发评论）」为真实缺口**；MR 提交部分已有局部覆盖（属「派生扩展」而非「新建」的候选）。

### 远端搜索

- GitHub / Web 检索该能力：
  - 云效官方 **MCP Server**（`alibabacloud-devops-mcp-server`）已提供 `list_change_request_comments` / `create_change_request_comment` / `create_change_request` 等 code-management 工具，并支持官方托管接入 —— 属**官方平台能力**，非「可原样吸收的三方 skill」。
  - 未见「Codeup/云效 MR 评论」的现成可移植三方 skill；社区同类（GitHub PR `--comment`、GitLab `glab` 评论）均为**平台特定**（GitHub/GitLab），不适用于 Codeup。
- 结论：本地无接近匹配，远端无**可原样吸收**的现成 skill；能力须以原生资产落到本地 Codeup 访问层。

---

## 二、来源能力与分类统计

| 价值 | 数量 | 能力项 |
|---|---|---|
| **高价值**（填补真实缺口，方法论/能力可直接吸收） | 1 | **Codeup MR 评审评论能力**（读评论 / 发评论 / 行内评论 / 评审动作） |
| **中价值**（方法论可借鉴，非直接复制） | 2 | **云效 MCP Server**（agent 原生、官方托管）；**`aliyun devops` CLI**（官方维护的命令行访问面） |
| **低 / 无价值**（本场景不吸收） | 3 | 整体替换为 aliyun CLI；以 MCP 作为主接入；`git-repo` AGit-Flow 推送评审模式 |

### 官方能力清单（已核对）

- **新版 OpenAPI**（标准/专有版，文档更新 2026-07-07）「合并请求」模块含：
  - `CreateChangeRequestComment` 创建合并请求评论 ｜ `UpdateChangeRequestComment` 更新评论 ｜ `DeleteChangeRequestComment` 删除评论 ｜ `ListMergeRequestComments` 查询评论列表
  - `ReviewChangeRequest` 评审合并请求（通过/拒绝） ｜ `CreateChangeRequest` / `GetChangeRequest` / `ListChangeRequests` / `GetChangeRequestTree`（变更文件树）/ `ListChangeRequestPatchSets`（版本）/ `MergeChangeRequest` / `CloseChangeRequest` / `ReopenChangeRequest` / `ListChangeRequestCICheckList`
- **旧版 OpenAPI**（devops 2021-06-25，**标记「旧版-不推荐使用」**）：`CreateComment`、`ListMergeRequestComments`（`POST /api/v4/projects/...`）。
- **云效 CLI**：`aliyun devops <command>`（插件 `aliyun-cli-devops`），覆盖 `codeup-*` / `projex-*` / `flow-*` / `app-stack-*` / `packages-*` / `test-hub-*` / `base-*` / `insight-*`。认证走 PAT（`ALIBABA_CLOUD_YUNXIAO_ACCESS_TOKEN` + `ALIBABA_CLOUD_YUNXIAO_ORGANIZATION_ID`），**不用 AK/SK profile**。
- **云效 MCP Server**：194 个工具 / 8 大类，含 `create_change_request_comment`、`list_change_request_comments`、`create_change_request`、`update_change_request`、`list_change_request_patch_sets`、`get_compare`、`create_commit_comment`；支持**官方托管**（`https://openapi-rdc.aliyuncs.com/ai/mcp`，Bearer Token / OAuth）与本地 stdio（Node ≥18/20）。

---

## 三、高价值候选评估（vetting）

### 3.1 Codeup MR 评审评论能力

- **缺口确认**：现有 `codeup-mr.py` 无评论读写；`skills/review` 只审本地 diff。用户诉求「review 别人的代码 + 查看并修复别人 review 的代码」对应两类会话：
  1. **评审他人**：取 MR 变更（`GetChangeRequestTree` / `ListChangeRequestPatchSets` / compare）→ 读现有评论 → 发整体/行内评论（`CreateChangeRequestComment`，`commentType=GLOBAL_COMMENT|INLINE_COMMENT`）。
  2. **处理他人对我的评审**：读评论（`ListMergeRequestComments`）→ 定位 `filePath`/`lineNumber`/`patchSetBizId` → 修复并回复/解决评论。
- **能力可得性**：以上均在**新版 OpenAPI** 正式提供（文档 2026-07-07 更新），且 MCP / CLI 已封装，说明平台侧稳定可用。
- **危险行为扫描**：官方 HTTP API，无脚本安装、无第三方文件；但**涉及写操作**（发评论 / 评审动作）与**凭据（PAT）**——沿用现有 `~/.codeup/credentials.json` / 环境变量体系，**不新增凭据通道**，日志中不得回显 token（与现有 SKILL.md Guardrails 一致）。
- **维护度**：官方一手文档持续更新（新版 API 参考 2026-07-07；MCP 文档含托管/OAuth/toolsets 新特性），官方维护。
- **排序**（精确名 > 描述匹配 > 维护源 > 仅网页提及，上限 10）：唯一候选，精确匹配用户诉求（评论读写 + 评审），官方维护。**Rank 1/1**。
- ✅ **关键风险已实测闭环（2026-10-16，只读探测，证据优先）**：新版**标准 OpenAPI** 的评论接口与现有脚本**同源同鉴权**——基址同为 `/oapi/v1/codeup/organizations/{orgId}/repositories/{repoId}/changeRequests/{localId}/...`，鉴权同为 `x-yunxiao-token` Header（官方文档确认；实测 200）。**无需** `accessToken` 查询参数，**无需** AK/SK 签名。
  - **读评论**：`POST .../changeRequests/{localId}/comments/list` → **HTTP 200**（实测返回 `[]`，目标 MR 暂无评论）。
  - **发评论**：`POST .../changeRequests/{localId}/comments`（官方请求语法；**未实测写操作**，避免污染生产 MR）。
  - 反证记录：`GET .../comments` → 404（列表是 `POST .../comments/list`，非 GET）；`/api/v4/projects/merge_requests/comments/list_comments` → 307/302 重定向到帮助文档（旧产品路径已失效）；`GET /oapi/v1/devops/...` → 302。
  - **结论**：评论/评审能力**可作为增量直接加入现有 `codeup-mr.py`**，零新依赖、零鉴权改动；因此「整体替换为 aliyun CLI / MCP」更无必要（Verdict 维持：不替换，派生扩展）。

### 3.2 （中价值，登记）云效 MCP Server

- 优点：**agent 原生**，工具名与用户诉求一一对应（`create_change_request_comment` / `list_change_request_comments`）；官方托管免安装；只取 `code-management` toolset 可压制 194 工具面。
- 未直接吸收原因：引入 **Node/npx 依赖**（本地 stdio）或**外发网络到托管端点**（凭据托管）；属三方/平台文件，禁止复制入 ai-system，须以原生方式另接；与既有零依赖 Python 方案**重复**。→ 保留为**备用接入**（触发条件见第六节）。

### 3.3 （中价值，登记）`aliyun devops` CLI

- 优点：官方维护，覆盖面广（不止 MR），`--cli-query` JMESPath 输出便于脚本化。
- 未直接吸收原因：需**安装 aliyun CLI + `aliyun-cli-devops` 插件**（重型外部依赖，每台机器/CI 都要装）；其 `codeup-*` 子命令对**变更请求评论**的覆盖需 `aliyun devops --help` 实测确认；现有脚本已**零依赖**可用，且承载**工作流逻辑**（去重、身份修正、标题生成）——CLI 只是 API 通道，替换不了工作流层。→ 保留为**备用访问面**。

---

## 四、可借鉴项（中价值，默认不吸收）

| 能力项 | 借鉴点 | 未吸收原因 |
|---|---|---|
| 云效 MCP Server | agent 原生工具（评论/评审/仓库/分支一键调用）；托管 OAuth 免令牌 | Node/npx 依赖或外发网络；三方文件不可复制；与现有零依赖方案重复 |
| `aliyun devops` CLI | 官方维护通道；`--cli-query` 结构化输出；跨产品统一入口 | 重型外部依赖；评论子命令覆盖待实测；替换不了本地工作流层 |
| AGit-Flow 推送评审（`git pr`） | 「push 即建评审」的工作流理念 | 依赖外部工具 `git-repo`；与现有「显式创建 MR」流程语义不同 |

---

## 五、不吸收项及原因

| 类别 | 项 | 原因 |
|---|---|---|
| 整体替换 | 用 `aliyun` CLI 取代 `codeup-mr.py` | 引入重型外部依赖（CLI+插件）；丢失 MR provider 契约（`runtime-bugfix.md` 6.6）与既有工作流逻辑（去重/身份修正/标题生成/Windows 编码）；且评论接口已实测**同源同鉴权**（`oapi/v1/codeup/...` + `x-yunxiao-token`），无迁移必要；属对既有可用资产的**净负担增加**，非缺口驱动 |
| 主接入 | 以 MCP Server 作为 Codeup 主通道 | 平台/运行时耦合（Node 或外发托管端点）；194 工具面需裁剪；三方文件禁止入 ai-system；保持 Python 零依赖为主 |
| 已废弃 | 旧版 devops 2021-06-25 API | 官方明确「旧版-不推荐使用」，评论接口已被新版取代 |
| 平台特定 | GitHub PR `--comment` / GitLab `glab` 评论类社区方案 | 非 Codeup 平台，不可移植 |

---

## 六、后续触发条件（Evolution Principle：不预先引入）

| 项 | 触发条件 |
|---|---|
| **吸收 Codeup 评论/评审能力** | **本次用户决策**（直接吸收 / 派生扩展 / 新建）。接口可用性已于 2026-10-16 只读实测闭环（见 3.1）；决策后按 skill-policy 原生化落地 |
| 接入 MCP Server | 出现「需要 agent 原生、跨 Codeup/Projex/Flow 多类操作用自然语言驱动」的真实场景，且可接受 Node/npx 或官方托管端点 |
| 采用 `aliyun devops` CLI 为唯一通道 | 当需要大量**跨产品** DevOps 运维、且无法继续维护自建脚本时；此时先 `aliyun devops --help` 实测评论子命令覆盖 |
| 迁移到新版标准 OpenAPI | 当 `oapi/v1`（console 未公开接口）出现不稳定/被下线时 |
| `ReviewChangeRequest`（评审通过/拒绝） | 当需要在流程内**程序化提交评审结论**（而非仅评论）时 |

---

## 七、吸收决策选项（已决策：派生扩展）

> **决策结果（2026-10-16 后续）**：用户选择 **派生扩展**。已在 `extensions/codeup-submit-mr` 原生化落地——
> `codeup-mr.py` 新增 `patches` / `comments` / `comment` / `comment-update` / `comment-delete` / `review` 子命令，
> `SKILL.md` 增「Code Review (comments)」工作流。读路径经真实 MR 只读实测；写路径已在真实 MR
> （`coolcollege/backend/third-ability` MR 18）验证：新建全局/行内评论、线程回复（自动继承父评论类型）、
> 标记已解决、删除评论均成功（`review` 结论未提交）。
> 详见该扩展 `OPTIMIZATION_LOG.md` 与运行诊断 `logs/skill-source-20261016-115156.md`（追加阶段）。

<!-- 以下为决策前的选项分析，保留作决策依据 -->

| 选项 | 含义 | 对「Codeup 评审评论」的建议 |
|---|---|---|
| **直接吸收** | 按匹配能力原样吸收（重写为原生资产） | **不适用**：无可原样吸收的三方 skill；官方 API 须以原生代码实现，MCP/CLI 为平台文件不可复制 |
| **派生扩展**（**推荐**） | 复制最接近的本地资产修改之 | 在**现有 `extensions/codeup-submit-mr`** 上扩展：`codeup-mr.py` 增 `comments` / `comment` / `review` 子命令（读评论 / 发整体+行内评论 / 评审动作），`SKILL.md` 增「评审会话」工作流段落。**保留** MR provider 契约、零依赖、统一 Codeup 访问点、Windows 编码处理 |
| **新建** | 确认无接近匹配后全新构建 | 若认为「提交 MR」与「评审 MR」应为**两个独立 on-demand 技能**，则新建 `skills/codeup-review/`（原生），复用同一凭据与基址约定；代价是 Codeup 访问层出现两处 |

**关于「是否用阿里云 CLI 替换现有 codeup 工具」**：建议 **否（不整体替换）**。保留自建零依赖脚本为主通道；`aliyun devops` CLI 与 MCP Server 作为**备用访问面**按第六节触发条件启用。理由：缺口是**评论/评审能力**（增量），不是**通道**（既有通道可用）；替换会引入依赖并丢失契约与工作流层，违背 Minimal Change 与 Value-Burden。

**关于「是否新建基于 codeup 的 skill」**：**建议派生扩展优先**（在既有扩展上加评论/评审能力）；仅当需要将二者拆分为独立按需技能时再「新建」。

---

## 附：能力项速览（供决策参考）

| 用户诉求 | 官方能力（新版 OpenAPI） | MCP 工具名 |
|---|---|---|
| 读评论 | `ListMergeRequestComments` | `list_change_request_comments` |
| 发评论（整体/行内） | `CreateChangeRequestComment`（`GLOBAL_COMMENT` / `INLINE_COMMENT`） | `create_change_request_comment` |
| 改/删评论 | `UpdateChangeRequestComment` / `DeleteChangeRequestComment` | — |
| 评审动作 | `ReviewChangeRequest` | — |
| 取 MR / 变更 | `GetChangeRequest` / `GetChangeRequestTree` / `ListChangeRequestPatchSets` | `get_change_request` / `list_change_request_patch_sets` / `get_compare` |
| 提交 MR | `CreateChangeRequest` / `UpdateChangeRequest` | `create_change_request` / `update_change_request` |

### 实测端点（2026-10-16，中心版，`{domain}=openapi-rdc.aliyuncs.com`）

| 操作 | 方法 + 路径 | 鉴权 | 实测 |
|---|---|---|---|
| 读评论 | `POST /oapi/v1/codeup/organizations/{orgId}/repositories/{repoId}/changeRequests/{localId}/comments/list` | `x-yunxiao-token` | ✅ 200（返回 `[]`） |
| 发评论 | `POST /oapi/v1/codeup/organizations/{orgId}/repositories/{repoId}/changeRequests/{localId}/comments` | `x-yunxiao-token` | 文档确认（未写测） |
| 改评论 | `PUT .../changeRequests/{localId}/comments/{commentBizId}`（UpdateChangeRequestComment） | `x-yunxiao-token` | 文档确认 |
| 删评论 | `DELETE .../changeRequests/{localId}/comments/{commentBizId}`（DeleteChangeRequestComment） | `x-yunxiao-token` | 文档确认 |

> Region 版路径去掉 `organizations/{orgId}` 段：`/oapi/v1/codeup/repositories/{repoId}/changeRequests/{localId}/comments...`（本报告未覆盖 Region 版）。
> 现有脚本 `extensions/codeup-submit-mr/codeup-mr.py` 的基址与鉴权**完全复用**，新增评论子命令为纯增量。
