# DSH Web Plugin Extension 可行性审计 / DSH Web Plugin Extension Feasibility Audit

| Field | Value |
|---|---|
| 类型 | 只读架构审计（research / audit，非提案、非实施） |
| 日期 | 2026-11-06（**2026-11-07 修订 C3 身份模型结论**，见 §9.5 / §12.2.1 / §13.2 / §14.6 / §15.1） |
| 研究对象 | `https://github.com/deepseek-ai/deepseek-harness` |
| 研究 commit | `fcc0ad462172522aaf5c93a7b2e01f6b9f0b0159`（`master`，2026-11-04 16:40:00 +0800） |
| 研究对象版本 | `0.2.2-rc.1`（`package.json` → `@deepseek-ai/dsh-root`） |
| 本地副本 | `temp/dsh-audit-src/`（`git clone --depth 1`，临时研究目录，非工作区资产） |
| 本机安装 CLI | `@deepseek-ai/dsh` `0.2.1-rc.5`（**与研究对象不同版本**，见 §10.1） |
| 证据等级 | 【源码事实】可验证代码；【文档声明】官方文档自述；【实测】真实运行取证；【推论】研究者推断；【未验证】未取得证据 |
| 修订状态 | **§9.5 身份模型已于 2026-11-07 按三轴口径重写**，替代原「DSH 根本不存在用户身份」的过强表述；**该重写不构成对 C3 的新的独立审计通过**（见 §9.5 与 §15.1） |
| 性质 | 只读。未修改 DSH 源码、未 Fork、未修改 AIC Runtime/工作流/契约、未创建插件、未提交未推送 |
| 关联 | 维护报告 `maintenance/MAINTENANCE-2026-11-06.md` |

**证据分级口径**（与任务 §3.3 对应）：

| 标记 | 含义 |
|---|---|
| 【源码事实】 | DSH 仓库源码可直接验证 |
| 【实测】 | 在本机真实环境取得运行证据（含 AIC 仓库内外） |
| 【文档声明】 | DSH 官方文档明确写明的契约 |
| 【推论】 | 由已核实事实推导，未直接验证 |
| 【未验证】 | 未取得足够证据，明确不可采信 |

---

## 1. Executive Summary

**结论：CONDITIONAL PASS（有条件通过）** —— 独立插件路径在关键架构边界上**可行**，且**已被真实使用验证**；但存在 3 项进入原型前必须先解决或显式接受的前置条件。

1. **独立插件路径真实存在，不是理论推断。** 本机运行中的 DSH Web profile（`~/.dsh/profiles/web/package.json`）已并列装配 **4 个**非 `@deepseek-ai/*` 的 bundle，与官方包共存：`dsh-plugin`、`dsh-magpie-connect`（npm 0.4.1）、`dsh-deepseek-chat`、`dsh-ui-zoom`（link）；其余为官方 `@deepseek-ai/*`（含 experimental 系列）。⚠️ 本条已被 §16.2 更正（原写「5 个」）【实测】

2. **第三方独立插件的最小形态已被实证为 273 行**（12+258+3；⚠️ 已被 §16.2 更正，原写 270）。 `dsh-ui-zoom`（`@<user>.range/dsh-ui-zoom` 0.2.2，独立 GitHub 仓库）仅由 `index.js`（12 行 Host 空壳）+ `client.js`（258 行浏览器半）+ `cordis.patch.yml`（3 行）构成，即完成了「左侧设置页新增一行 + 键盘快捷键 + 持久化」，且**未修改任何 DSH 源码**。【实测】

3. **插件与 DSH 的核心契约是 `dsh.bundle`（配置层）+ `dsh.client`（浏览器半）+ 顶层 `engines.dsh`（版本闸）。** ⚠️ **本条已被 §16.1 更正**（原称「三者均在真实第三方包中被使用」**不成立**：`engines.dsh` 在被强制的**顶层**位置并无第三方采用）。

4. **AIC 需要的 UI 候选扩展点均存在**（⚠️ §16.6 更正：原写「全部存在」，实为「候选扩展点存在，**需求可实现性未验证**」；其中 9 项矩阵自标需自建 Host API，而 §11.4 原型规定绕开 Remote）。11 项需求逐项在 DSH **官方生成的 Slot 目录**（`slot-catalog.ts`，**112** 个 slot key）⚠️ 已被 §16.3 更正（原写 271，系 `grep -c "name:"` 误计）中命中：`sidebar.panellist`(4207)、`main`(2592)、`settings.general.item`(3326)、`sidebar.right.pane.tab`(4316)、`conversation.chat.node`(431) 等。【源码事实】

5. **跨 Session 观测能力成立**：`useSessionStatus` 返回 `ReadonlyMap<SessionId, SessionStatus>`，且在 `every scope` 可用 —— 一个 root 作用域插件可同时观测**所有** Session 的 running / pendingInteraction / completionUnread 状态。【源码事实】

6. **三项前置条件（CONDITIONAL 的来源）**：
   - **C1｜Remote API 的代码生成对仓外插件「机制可行、但无官方背书」。** 生成器以 DSH 自己的 Host `ts.Program` 聚合为种子（`docs/api-gateway.md:102`），且「Client Remote 拒绝挂载缺严格 codec 的 SRC 描述符」（`docs/api-gateway.md:142`）。**追加调查（§10.8）**：`findWorkspaceRoot` 只校验目录形状（`tsconfig.host.json` + `packages/`）、不校验归属，生成器亦公开导出程序化入口 → **不受同仓限制**；但官方面向第三方作者的文档**完全不含 Remote/typert/浏览器半主题**（`docs/user/develop/**` 零命中），且**端到端真跑未完成**。**处置：原型仍绕开它**（自注册 HTTP 路由，支持 SSE，已核实存在）。
   - **C2｜第三方插件无法把自己的 Host 事件加入下发允许列表。** 允许列表 `API_REMOTE_FORWARDED_EVENTS` 是 DSH 源码内的固定数组（`packages/api/remotes/src/remote-events.ts`），且 `registerRemoteEvents` 只接受**唯一**一个源、由 DSH 自己的 `api-remotes` 装配安装（`packages/api/remotes/src/index.ts:43`）。
   - **C3｜DSH 的身份模型须分轴理解；AIC 不能从 DSH 推导自身治理主体。** 须区分三条**互不替代**的身份轴：**DeepSeek Account**（外部服务商账号身份，有 `AccountUserId` 与 sign-in 流程）、**LiveShare 查看者**（opt-in 协作场景的 `share-viewer` principal 与角色策略）、**Browser Trust**（Host/Origin 检查；官方就该项明言 "never establish identity"，`packages/client/connection/README.md:47`）。**当前证据支持**：DSH 不提供**本机多用户**身份与隔离模型。**当前证据不支持**（本次审计范围内）：「DSH 不存在任何身份概念」—— 那是原报告的**过强表述**，已在 §9.5 改写并见 §15.1。**处置：AIC 治理主体须由 AIC 自身定义**，不得以 `AccountUserId` 替代，也不得依赖默认未启用的 LiveShare。

7. **四项架构事实约束 AIC 插件的形态**（非否决，但决定设计）：
   - 右侧栏是 **per-Session** 的，且「不存在其他导航地址」（`docs/subsystems/sidebar-right.md:30,151`）→ AIC 工作空间宽视图应落在 root-scoped `main` 面板，而非右侧栏。
   - Cordis **无插件隔离**：`ctx.get(name)` 可读取任何已激活服务（`vendor/cordis/src/reflect.ts:247`）→ 「不依赖 DSH 内部实现」只能靠**纪律**，不能靠机制。
   - 插件安装即**在本机执行其代码**（pnpm `allowBuilds`），官方文档明确提示这越过任何沙箱。
   - DSH 处于 developer preview，官方 README 全大写声明 **"THERE WILL BE COMPATIBILITY-BREAKING CHANGES."**（`README.md:13`），且 12 份 upgrade guide 中已有破坏扩展编译的真实先例。

8. **AIC 侧现状：无服务接口。** AIC 是纯「文件 + git + CLI」形态，`cli/` 与 `tools/` 中**无任何 HTTP 服务**（零命中）。已有机器可读出口为 `gate-runner.py` 单行 JSON（exit 0/1/2）与 `contract-eval` 的 JSONL 审计。【实测】

9. **治理边界可完整保留。** DSH 只提供 UI 宿主与传输，不提供任务/治理语义；AIC 的 Gate / Evidence / 授权 / 完成判定可全部留在 AIC 侧。P79 V1 冻结、P102 `execution_id` 定位、P103 通知契约**均无需改动**。【源码事实】+【实测】

10. **审计未发现任何必须 Fork DSH 或修改其源码的硬性要求**（除 C2 场景下需绕行）；故不构成 FAIL。

---

## 2. Research Baseline

| 项 | 值 | 证据 |
|---|---|---|
| 仓库 | `deepseek-ai/deepseek-harness` | `git ls-remote` 实测可达 |
| commit | `fcc0ad462172522aaf5c93a7b2e01f6b9f0b0159` | `git rev-parse HEAD`【实测】 |
| 分支 | `master` | 【实测】 |
| commit 时间 / 标题 | 2026-11-04 16:40:00 +0800 · `Merge pull request #7873 from deepseek-harness/merge/release-dsh-0.2.2-rc.1-to-master` | 【实测】 |
| 版本 | `0.2.2-rc.1` | `package.json` → `name: @deepseek-ai/dsh-root`【实测】 |
| 研究日期 | 2026-11-06（Asia/Shanghai） | — |
| 获取方式 | `git clone --depth 1`（浅克隆，仅 HEAD） | 【实测】 |
| 仓库规模 | `apps/` 5 项、`packages/` 约 50 组、`docs/subsystems/` 约 70 篇 | 【实测】 |

### 2.1 版本差异（必须记录）

本机运行 DSH Web GUI 的 CLI 为 `0.2.1-rc.5`（`@deepseek-ai/dsh` 安装包），而研究对象为 `0.2.2-rc.1`。**本审计的源码结论以研究对象 commit 为准**；凡引用本机实测（如真实插件装配）处已单独标注，其 DSH 版本为 `0.2.1-rc.5`。二者在插件契约（`dsh.bundle` / `dsh.client` / `engines.dsh`）上一致【实测：本机 profile 装配的第三方包即依赖这三项】。

### 2.2 研究对象准确性声明

本审计对象为 `deepseek-ai/deepseek-harness`。此前研究的 `dsh-superagent-prototype` 是**另一个项目**，其结论未用于本报告任何判断；本报告未引用其实现作为 DSH Web 插件架构证据。

---

## 3. DSH Plugin Architecture

### 3.1 三个概念的关系

DSH 用两个 manifest 回答两个不同问题【文档声明 `docs/user/develop/basic/publish.md:15-19`】：

| 概念 | manifest 字段 | 回答的问题 | 形态 |
|---|---|---|---|
| **Bundle** | `dsh.bundle` | 「这个包贡献什么？」= 一个 patch 文件，插入/覆盖插件行 | npm 包（可分发） |
| **Profile** | `dsh.profile` | 「哪些 bundle 按什么顺序组成一次可运行装配？」 | `$DSH_HOME/profiles/<name>/` 目录 |
| **Plugin** | 无独立 manifest | patch 行所 `name` 引用的模块（Cordis plugin） | 模块导出 `inject` + `apply(ctx)` |

「Nothing is both」—— bundle 是作者分发的东西，profile 是用户启动的东西。【文档声明】

### 3.2 配置层加载顺序（4 层，后者覆盖前者）

【文档声明 `docs/user/develop/basic/publish.md:114-120`】

1. profile 的 `dsh.profile.bundles` 列表，按列表顺序（`@deepseek-ai/dsh-base` 恒为首）
2. profile 自己的 `cordis.patch.yml`
3. `$DSH_HOME/cordis.patch.yml`（机器级偏好，所有 profile 共享）
4. 每个 `--patch <path>` 覆盖层，按 argv 顺序

**关键含义**：用户**可以在自己的 profile `cordis.patch.yml` 中覆盖你的插件行，而无需触碰你的包**。因此插件作者应「prefer configuration defaults users are likely to keep」。【文档声明】

### 3.3 外部 npm 插件包的加载机制

```sh
dsh plugin --profile demo add <pkg>          # 转发给 pnpm，任意 pnpm 动词可用
dsh plugin --profile demo remove <pkg>       # 同时移除依赖与层
```

【文档声明 `docs/user/develop/basic/publish.md:90,112`】

- `dsh plugin` 转发到 **profile 目录**下的 pnpm，因此 npm / 本地目录 / tarball / git 均可用。
- 首次使用会初始化 profile（以 `@deepseek-ai/dsh-base` 为首个 bundle）。
- 包声明 `dsh.bundle` 时，`dsh` 自动把它追加进 `dsh.profile.bundles`；**未声明 `dsh.bundle` 的包仍可安装，但只作为普通依赖（打印警告、不激活任何层）**。【文档声明】

### 3.4 `dsh.client` 与 `exports["./client"]` 的实际作用

以真实第三方包 `dsh-ui-zoom` 为例【实测 `projects/dsh-ui-zoom/package.json`】：

```json
{
  "exports": { ".": "./index.js", "./client": "./client.js", ... },
  "dsh": {
    "bundle": { "patch": "./cordis.patch.yml" },
    "client": { "platform": "web", "immediately": true, "inject": ["@deepseek-ai/dsh-client-locale"] }
  }
}
```

| 字段 | 作用 | 证据 |
|---|---|---|
| `exports["./client"]` | 浏览器半的**入口点**，由 Host 的 Client-Module 扫描与打包机制消费 | 【实测】+【源码事实 `docs/subsystems/client-modules.md:5`】 |
| `dsh.client.platform` | 浏览器半的目标平台（`web`） | 【实测】 |
| `dsh.client.inject` | 浏览器半依赖的**包名**边，决定工厂到达顺序与 Cordis 组合 | 【源码事实 `docs/subsystems/client-modules.md`「`inject` names package rows whose factories must arrive before this row materializes」】 |
| `dsh.client.immediately` | 一阶段预取标记（stage-one prefetch） | 【源码事实 同上 `WebBootEntry.immediately`】 |

**Host 与 Browser 的关联方式**：两者**不是**通过显式字段两两配对，而是**同一 npm 包的两个入口**——Host 半由 `cordis.patch.yml` 的插件行加载（`name: <pkg>`），浏览器半由 `dsh.client` + `exports["./client"]` 被 Client-Module 扫描并注入 `window.__DSH_BOOT__` 图。【源码事实 `docs/subsystems/client-modules.md`】+【实测：`dsh-ui-zoom` 的 `index.js` 是空壳，全部行为在 `client.js`】

浏览器装配链路【源码事实 `docs/subsystems/web-client.md:24-26`】：

```
Host 组装 WebBootGraph → window.__DSH_BOOT__
  → Web boot kernel 建模块系统 → 预取 immediately 条目
  → 挂载 vendored Cordis Loader → 创建图中每个 entry
  → Cordis 服务注入决定激活（图序只决定同步导入能否物化）
  → boot audit 接受 → ui-renderer 水合 → ctx.slots.renderSlot('root', {})
```

### 3.5 版本兼容约束：`engines.dsh`

**这是真实存在的强制闸门，非可选建议。**【文档声明 `docs/user/develop/basic/publish.md:66`】

> 「Declare the DSH releases the bundle supports with an `engines.dsh` SemVer range, for example `"engines": { "dsh": ">=0.2.0 <0.3.0" }`. **Installation and profile startup refuse a bundle whose range the running DSH does not satisfy**; without `engines.dsh`, they check its `@deepseek-ai/dsh*` peer dependency ranges instead」

**实测反例（缺字段）**：DSH 自己的 `packages/*/*/package.json` 中**无任何 `engines` 字段**（`grep -rn "engines" packages/*/*/package.json` 零命中）—— 因为它们是同仓包，走 peer 依赖分支。

> ⚠️ **以下「实测正例（第三方采用）」已被 §16.1 更正 —— 该结论不成立。**
>
> ~~**实测正例（第三方采用）**：`dsh-magpie-connect` 0.4.1~~
> ~~```json
> "dsh": { "engines": { "dsh": ">=0.2.0-rc.1 <0.2.1-0 || >=0.2.1-alpha.1 <0.3.0-0" }, ... }
> ```~~
> ~~注意其同时声明 `engines.node: ">=20"`。【实测】~~
>
> **实际**：上述范围写在**嵌套** `dsh.engines.dsh`，而 DSH **只读顶层** `engines.dsh` → 该嵌套位置**不生效**；magpie 的顶层 `engines` 只有 `{"node": ">=20"}`。它之所以仍受版本约束，是靠 **peerDependencies 回退分支**，不是 `engines.dsh`。详见 §16.1。

**约束**：`engines.dsh` 只对 **bundle**（组合包）生效；普通依赖包不激活层、也不受此闸门约束（但也不贡献插件）。【推论，据 §3.3 的「未声明 bundle 仅作普通依赖」推得】

### 3.6 插件是否必须与 DSH 同仓？——否

**实测证据（本机运行中的 profile）** `~/.dsh/profiles/web/package.json`：

```json
"dsh": { "profile": { "bundles": [
  "@deepseek-ai/dsh-base", "@deepseek-ai/dsh-web-app",
  "@deepseek-ai/dsh-experimental-terminal-bundle",
  "@deepseek-ai/dsh-experimental-tool-worktree",
  "@deepseek-ai/dsh-experimental-ralph-bundle",
  "@deepseek-ai/dsh-experimental-plugin-market-bundle",
  "dsh-plugin", "dsh-magpie-connect", "dsh-deepseek-chat",
  "@deepseek-ai/dsh-experimental-inspector-profile", "dsh-ui-zoom"
]},
"dependencies": {
  "dsh-deepseek-chat": "link:/home/<user>/ws/ai-workspace/projects/dsh-plugins/dsh-deepseek-chat",
  "dsh-magpie-connect": "0.4.1",
  "dsh-plugin": "^2.3.2",
  "dsh-ui-zoom": "link:/home/<user>/ws/ai-workspace/projects/dsh-plugins/dsh-ui-zoom"
}
```

其中 `dsh-magpie-connect`（npm registry）、`dsh-plugin`（npm registry）来自公共源；`dsh-ui-zoom` / `dsh-deepseek-chat` 为工作区外独立仓库的链接安装。**四者均非 DSH 同仓**，且与官方 bundle 并列装配。【实测】

### 3.7 是否需要修改 `cordis.patch.yml`？

**需要「新增」，不需要「修改 DSH 的」**。语义区分【文档声明 + 实测】：

- 你**必须**提供**自己的** `cordis.patch.yml`（作为 bundle 的 patch），它只向组合中**插入**你自己的插件行：`- insert: [{ id: dsh-ui-zoom, name: '@<user>.range/dsh-ui-zoom' }]`【实测】
- **DSH 自带的** `cordis.patch.yml`（如 `packages/bundle/web-app/cordis.patch.yml`）**无需改动**。
- 用户**可选**在自己的 profile `cordis.patch.yml` 中覆盖你的行（§3.2 第 2 层）。

### 3.8 最小独立插件包结构（实测形态）

```
<your-plugin>/                     # 可独立 git 仓库，与 DSH 无父子关系
├── package.json                   # name/version/exports/dsh.bundle/dsh.client/engines.dsh
├── cordis.patch.yml               # - insert: [{ id, name: '<pkg>' }]
├── index.js                       # Host 半：export function apply(ctx)
├── client.js                      # Browser 半：window.__ModuleLoader__.load({id, factory})
└── (可选) locale/*.json, icon.svg
```

`dsh-ui-zoom` 实测：`index.js` 12 行（空 `apply(ctx)`）、`client.js` 258 行、`cordis.patch.yml` 3 行。

### 3.9 实际加载链路（端到端）

```
用户: dsh plugin --profile web add @acme/aic-plugin
  → pnpm 安装到 ~/.dsh/profiles/web/node_modules/
  → dsh 读包的 dsh.bundle → 把 '<pkg>' 追加进 dsh.profile.bundles
  → 启动: dsh --profile web
      → 检查 engines.dsh（或 @deepseek-ai/dsh* peer 范围）    ← 不满足则拒绝启动
      → 依 §3.2 顺序合成配置：bundle patch → profile patch → home patch → --patch
      → Cordis Loader 按合成结果创建插件行
      → Host 半: apply(ctx) 激活（依赖 inject 的服务就绪）
      → Client-Module 扫描 Loader 条目中声明 dsh.client 的包
      → 组装 WebBootGraph → 注入 window.__DSH_BOOT__
      → 浏览器: 建模块系统 → 挂载 Cordis Loader → 激活浏览器半 apply(ctx)
      → ui-renderer 调 ctx.slots.renderSlot('root') → 你的组件上屏
```

【源码事实】合成顺序见 `docs/user/develop/basic/publish.md:114-120`；扫描与图组装见 `docs/subsystems/client-modules.md`；浏览器启动见 `docs/subsystems/web-client.md:24-26`。**该链路已由本机真实运行中的第三方插件佐证**【实测】。

### 3.10 升级影响面

- 升级**你自己的**插件 = pnpm 换版本 + 下次启动生效。**不改变其他插件行**，除非你的 patch 按 `id` 覆盖了既有行。【推论，据 §3.2「Later layers win per row」】
- **风险点**：你的 patch 若按 `id` 覆盖官方行（如 `dsh-web-app` 覆盖 `dsh-base` 那样），则官方行演进后你必须**重述该行的每个键**（「a patch replaces a row's entire `config` value rather than deep-merging keys」）。建议仅用 `insert`，不覆盖。【文档声明】

---

## 4. Host / Browser Extension Analysis

### 4.1 Host 侧（Node）

#### 4.1.1 Cordis 插件生命周期

- **插件契约**：函数对象 + 可选 `inject` + `apply(ctx)`，或 `Service` 子类。【文档声明 `docs/cordis-primer.md:9`】
- **上下文即服务仓库**：服务以稳定 key（`ctx.tools` / `ctx.llm` / `ctx.sessions`）声明，其他插件**按键查找**而非导入具体实现。【文档声明 `docs/cordis-primer.md:10`】
- **依赖声明**：`inject` 命名必需服务，插件**等待**其存在——装载顺序由服务需求表达，而非手工 boot 排序。【文档声明 `docs/cordis-primer.md:11`】
- **生命周期与释放**：一切贡献走 `ctx.effect()` / `ctx.on()`；**注册即 effect**，注册函数返回 disposer。【源码事实 `docs/AGENTS.md`「Registrations are effects」】实测用法见 `dsh-ui-zoom`：
  ```js
  ctx.effect(() => ctx.locale.register(NS, { zh, en }), 'dsh-ui-zoom: dictionaries')
  ctx.effect(() => { applyZoom(...); return () => { /* 清理 */ } }, 'dsh-ui-zoom: apply saved factor')
  ```
  【实测 `projects/dsh-ui-zoom/client.js:200-220`】

#### 4.1.2 服务注册与消费

- 注册：`declare module '@deepseek-ai/cordis' { interface Context { notesController: NotesController } }` + `super(ctx, 'notesController', { namespace: 'notes' })`。【文档声明 `docs/cookbook/adding-a-remote-api.md:30-38`】
- 消费：`inject: ['remote', 'remote.notes']`，调用点直写 `ctx.remote.notes.list()`。【文档声明 `docs/cookbook/adding-a-remote-api.md:129-136`】

#### 4.1.3 DSH Host API / Remote API 扩展 —— **可自定义命名空间**

**结论：可以。** 第三方 Host 插件能定义**自己的** `ctx.remote.<namespace>`：

```ts
export class NotesController extends TypertRemoteService {
  constructor(ctx: Context) {
    super(ctx, 'notesController', { namespace: 'notes' })   // ← 命名空间自选
  }
  @Remote('list')
  async remoteExportList(agent: Agent, signal: AbortSignal): Promise<NoteRow[]> { ... }
}
```

【文档声明 `docs/cookbook/adding-a-remote-api.md:30-52`】

- 客户端侧 `ctx.remote.<namespace>.<method>(...)`，结果类型 `RemoteResult<T>`，用 `if (!result.ok)` 分支、按 `code` 判别（不用 `instanceof`）。【文档声明 `docs/cookbook/adding-a-remote-api.md:126-136`】
- **流**：`@Remote({ mode: 'stream' })`，返回 `Iterable` / `AsyncIterable` / `RemoteStream<Out, In>`，经 `/api/remote.mux` WebSocket 多路复用；客户端拿到 `RemoteStreamHandle<Out, In>`（`send`/`end`/`dispose` + 上行）。【文档声明 `docs/api-gateway.md:60`】
- **注册位置要求**：`@Remote` 必须位于 **Loader entry 插件包**中。【文档声明 `docs/cookbook/adding-a-remote-api.md:92`】

#### 4.1.4 事件发布与订阅

- Host 事件 → 浏览器：经内部 `$events` 逻辑流 + `ctx.remote.$on()`。【文档声明 `docs/subsystems/web-client.md:34`】
- **允许列表是固定数组，位于 DSH 源码**：`packages/api/remotes/src/remote-events.ts` 的 `API_REMOTE_FORWARDED_EVENTS`（**31** 条）⚠️ 已被 §16.3 更正（原写 33）。【源码事实】
- **唯一性限制**：`registerRemoteEvents` 抛错条件为「已注册」，且注释写明 **"the sole application-selected forwarded-event source"**；实际唯一调用点在 DSH 自己的 `packages/api/remotes/src/index.ts:43`。【源码事实】
- **推论**：第三方插件**无法**在不改 DSH 源码的情况下把自己的事件加入下发允许列表。**替代路径**见 §4.1.6。

#### 4.1.5 持久化与访问权限

- 插件自有状态：`ctx.storage`（非 session 存储，`packages/storage`）。【推论，据 `docs/AGENTS.md` 包分组表「storage/ 非-session 存储」；未逐行验证 API 签名 → 标注【未验证】】
- 实测旁证：`dsh-magpie-connect` 以自己的 `dataDir` 存放 `settings.json` / 状态快照 / 目录缓存（不依赖 DSH 存储服务）。【实测 `.../dsh-magpie-connect/cordis.patch.yml` 注释】

#### 4.1.6 与 AIC Runtime 的连接方式 —— 两条可用通道

**通道甲｜自注册 HTTP 路由（无需 typert 代码生成）**

```ts
ctx.webServer.register({
  kind: 'exact',            // 或 'prefix'
  path: '/aic/api/tasks',
  handler: (req, res) => { /* 拥有完整响应生命周期，可保持连接（如 SSE） */ }
})
```
【源码事实 `packages/host/webserver/src/index.ts:56`；注释明言 handler "may hold the response open, e.g. SSE"】

**通道乙｜Remote 方法/流（需 typert 代码生成，见 C1）**

官方对「非 RPC 信封」响应给出的路径即此：【文档声明 `docs/api-gateway.md:32`】「feature-owned downloads register exact Fetch routes」。

#### 4.1.7 已核实的越界能力（安全相关，详见 §9）

- `ctx.get(name)` **可读取任何已激活服务**，无访问控制。【源码事实 `vendor/cordis/src/reflect.ts:247`；注释："Read a service from the store **without the inject requirement**"】

### 4.2 Browser 侧

#### 4.2.1 Client Module 加载机制

- 浏览器半是 **lazy CommonJS 表**：加载 bundle 即注册其 factory；物化 entry 时以同步 `require` 运行 factory。【源码事实 `docs/subsystems/web-client.md:24`】
- 实测入口形态（`dsh-ui-zoom`）：
  ```js
  window.__ModuleLoader__.load({
    id: '@<user>.range/dsh-ui-zoom',
    factory(require) { const React = require('react'); ... return { inject, apply } },
  })
  ```
  【实测 `projects/dsh-ui-zoom/client.js:18-20,252-257`】—— 注意 **React 由外部 `require` 提供**，插件不打包自己的 React。

#### 4.2.2 `ctx.slots.register()` 的使用边界

**注册与声明是两件事，且声明由渲染该位置的组件拥有**【源码事实 `docs/subsystems/slots.md:21-27`】：

- `SlotMap` 是编译期注册表；包通过 declaration merging 声明 key、cardinality、scope、owner props。
- 声明子 slot 有三个效果：使子 key 生效、授权父 entry 的 `renderSlot` 调用、记录运行时分发规格。
- **一个 live entry 拥有一个声明**；注册到未声明 slot、或声明已被他处拥有的子 slot，**在插件激活时失败**（fail loud，非静默）。
- 想向**别的包的** slot 贡献，必须用 `ctx.slots.inject(key, callback)`——回调按每个声明生命周期运行，owner 塌缩时其 effects 被移除，owner 重新挂载时再运行。

**实测用法**（真实插件使用 `slots.inject` + `slots.register`，且以 `try/catch` 容忍服务缺失）：
```js
const inject = ['slots', 'locale']
function apply(ctx) {
  ctx.slots.inject('settings.general.item', () => ctx.slots.register({
    name: 'settings.general.item', id: 'ui-zoom', order: 13, locale: NS,
    label: () => tt('settings.title'),
  }, (props) => h('div', ...)))
}
```
【实测 `projects/dsh-ui-zoom/client.js:196,225-235`】

**组件入参**：owner 值 / 授权的子渲染器 / store 选择器 / `inject` 工厂 / 本地化 `t` / chain `matched` / hoc `children`。【源码事实 `docs/subsystems/slots.md:87-95`】
**组件永远拿不到 `ctx`**；服务与模型对象留在 `apply` 闭包里，只投影进回调或可观察源。【源码事实 `docs/subsystems/slots.md:99`】

#### 4.2.3 Browser 插件如何获取 Host 状态

三条途径：

1. **Remote**（`ctx.remote.<ns>` / `agentCtx.remote.<ns>`）——需生成（C1）。
2. **标准 hooks**（框架提供，按 scope 可用）：`useSessions`、`useSessionStatus`、`useWorkspaces`、`useRemoteAccess`、`usePanelInfo`（`every scope`）；`session` scope 另有 `useSession`、`useConversation`、`useChat`、`useTrajectory` 等。【源码事实 `docs/subsystems/slots.md:105-116`】
3. **自注册 HTTP 路由 + 浏览器 `fetch`**（避开生成管线）。

#### 4.2.4 UI 状态、缓存、订阅与刷新

- 插件私有可观察源经 registration 的 `inject` 返回值的保留键 `hooks` 暴露：`hooks: { status }` → 渲染器转为 `useStatus(selector)` 组件 prop，并**按源身份缓存绑定**；组件**不**直接调 `useSyncExternalStore`。【源码事实 `docs/subsystems/slots.md:126`】
- `ui-renderer` 是**唯一**把裸 observable 绑到 `useSyncExternalStore`、拥有 React context、渲染根树的包。【源码事实 `docs/subsystems/web-client.md:64`】
- 实测：`dsh-ui-zoom` 因需跨组件共享，自行构造了微型 observable 并用 `useSyncExternalStore` 读取。【实测 `projects/dsh-ui-zoom/client.js:155-166`】

#### 4.2.5 卸载与重载后的资源释放

- 释放一个 entry 会移除其贡献，并**递归塌缩它声明的子 slot**。【源码事实 `docs/subsystems/slots.md:27`】
- Client 贡献卸载会移除其描述符与具体方法、**中止在途调用**，并使外部代码持有的陈旧方法句柄**拒绝后续调用**。【源码事实 `docs/api-gateway.md:134`】
- 实测纪律：`dsh-ui-zoom` 每个 `ctx.effect` 都返回清理函数（移除事件监听、移除 `zoom` 样式）。【实测】

#### 4.2.6 是否能形成「真正独立」的 AIC 插件？

**判断：可以做到「部署与构建独立」，但「零内部依赖」只能靠纪律而非机制。**

- ✅ 独立构建：插件用 `exports["./client"]` 提供自己的 bundle。【实测】
- ✅ 独立安装/启用/禁用/升级：profile 的 bundle 列表 + pnpm。【实测】
- ⚠️ 无法机制性地阻止读取其他插件内部服务：Cordis 无隔离（`ctx.get` 无约束）。**但**官方扩展规则给出可执行纪律【文档声明 `docs/subsystems/slots.md:220-227`】：
  - 只为声明目的 `import type` 其他 feature 包，**绝不**导入/再导出其运行值
  - 仅在拥有该渲染位置的组件中声明新子 slot
  - 业务与传输状态留在其所属 Cordis 服务/Client model；slot store 只放共享**查看**状态
  - UI 域之间只传 JSON 兼容数据与回调

  **推论**：这些规则是 review 纪律 + 类型系统边界（`import type` 不产生运行边），**不是**运行时沙箱。AIC 插件若遵守，则其与 DSH 的耦合面 = 明确的一组 slot key + 一组服务 + 自己的 remote 命名空间/HTTP 路由，可控且可审计。

---

## 5. UI Extension Capability Matrix

以下 11 项需求逐项对照 DSH 官方生成的 Slot 目录（⚠️ 本节建立的是「**候选扩展点存在**」，**不等于**「该需求可实现」；可实现性未验证，见 §16.6）（`packages/extensions/cordis-client-runner/src/client/slot-catalog.ts`，**112** 个 slot key，由 `pnpm run gen-client-catalog` 从 `SlotMap` 声明与 `slots.register()` 调用点生成）。【源码事实：该文件为**生成物**，是各 key 的穷举契约】

| # | AIC 需求 | 官方 Slot / API | 源码位置 | 跨 Session | 需自定义 Host API | 依赖 DSH 内部实现 | 生命周期/状态限制 |
|---|---|---|---|---|---|---|---|
| 1 | AIC 独立导航入口 | `sidebar.panellist`（root-scoped **list**，注册 `{id, order, label}`；同 `id` 寻址 `main` 的 keyed 入口） | `slot-catalog.ts:4207`；用法 `packages/client/ui-sidebar/README.md:42` | ✅ root 作用域 | 否（纯 UI） | 否 | 入口顺序=注册顺序；未 pin 的 id 存在**内存**列表，插件重载即重置；选择缺失的 `main` key 会**抛错**且不改变当前选择 |
| 2 | AIC 工作空间首页 | `main`（root-scoped **keyed** slot；`conversation` 为保留 key）；`ctx.layout.selectPanel(id)` | `slot-catalog.ts:2592`；`packages/client/ui-layout/README.md:36,63` | ✅ | 否（宿主数据需 Remote 或 HTTP） | 否 | `selectPanel(id)` 先校验 live registry，缺失抛错且保持当前面板；插件卸载后其面板不可选 |
| 3 | 项目列表与项目详情 | 同上 `main`（自定义面板内自由渲染；数据走 Remote/HTTP） | 同上 | ✅ | **是**（AIC 项目数据） | 否 | 无额外限制 |
| 4 | 工作流状态展示 | `main` 面板 +（若需会话内）`conversation.session.header.actions`(1962) | `slot-catalog.ts:1962` | ✅ / `session` | **是** | 否 | header actions 为 session scope → 仅当前 Session |
| 5 | 任务卡与执行状态 | `main` 面板；会话内可用 `conversation.chat.assistant-actions`(219) | `slot-catalog.ts:219,2592` | ✅ / `session` | **是** | 否 | 同上 |
| 6 | Session 关联 | `useSessions`（列表+当前选择）、`useSessionStatus`（全量状态 Map） | `packages/client/ui-session/src/client/index.ts:34,72,157-162` | ✅ **every scope** | **是**（AIC 侧映射存储） | 否 | `SessionStatus.running` 在基线/事件确立前为 `undefined`（不可假设 false） |
| 7 | 会话内治理信息 | `conversation.chat.node`（**keyed**；业主提供 `useTurnData(key)`） | `slot-catalog.ts:431`；`docs/subsystems/slots.md:128` | `session` | **是** | 否 | keyed 的**被占用** key 视为替换点；应使用新 key/live id |
| 8 | 右侧任务辅助面板 | `sidebar.right.pane.tab` + `ctx.sidebarRightTabs.register({kind, patterns, priority:'extension'})` | `slot-catalog.ts:4316`；`docs/subsystems/sidebar-right.md:52-58` | ⚠️ **per-Session** | **是** | 否 | `priority:'extension'` 可**压过内置**查看器；重复 `id` 抛错；同一 kind 只允许一个 extension |
| 9 | 用户决策卡片 | 自定义组件（`main` 内）或 `conversation.composer` 系（`conversation.approval.detail`、`conversation.plan-review.actions` —— ⚠️ §16.5 更正：原写「182-183」，实际行号为 176 与 1818） | `slot-catalog.ts` 对应条目 | ✅ / `session` | **是** | 否 | 复用 DSH 已占用的 key = 替换其呈现，需谨慎 |
| 10 | Gate / Evidence 结果 | `main` 面板（自定义内容）；`conversation.chat.node` keyed 渲染器可在会话内展示 | 同上 | ✅ / `session` | **是** | 否 | 同 #7 |
| 11 | 配置页面 | `settings.general.item`(3326) / `sidebar.settings`(5155) | `slot-catalog.ts:3326,5155` | ✅ | **是** | 否 | **实测已有第三方插件使用**（`dsh-ui-zoom` 用 `settings.general.item`） |

### 5.1 关键边界（不能只列 Slot 名）

1. **Cardinality 决定「叠加 vs 替换」**【源码事实 `docs/subsystems/slots.md:56-69`】：
   - `list`：按必需 `id` 寻址、按 `order` 排序 → **天然可叠加**（`sidebar.panellist` 属此类）
   - `keyed`：业主派发 `entryKey` → **新增内容应使用未占用的 key**，占用即替换
   - `single`：只有一个 cell，优先级胜者渲染 → **属替换点，不宜作为叠加扩展**
   - `chain`：每个 entry 提供纯 `select(owner)`，按优先级取首个非 null
   - `hoc`：层嵌套，owner props 不得使用 `children` 名
2. **Scope 决定可用 hooks 与绑定语义**【源码事实 `docs/subsystems/slots.md:65-67,97`】：`root` / `session-maybe` / `session`。**严格 `session` 条目在其绑定 generation 变化时重挂载** —— AIC 面板若跨 Session 展示，应放在 `root` scope。
3. **右侧栏的实质限制**：`One docking surface exists per Session`；且「Navigation addresses beyond the Sidebar's own `sidebar://<kind>` bookkeeping」**not built** ——「no other navigation address exists」。【源码事实 `docs/subsystems/sidebar-right.md:11,30,151`】→ **AIC 工作空间的跨 Session 宽视图不应落在右侧栏**，应用 `main` 面板；右侧栏定位为「当前 Session 的任务辅助」。
4. **错误隔离**：hoc 层崩溃时渲染其 `children` 并退出 slot；被包裹内容抛错会穿过所有层且不归因于任何层。【源码事实 `docs/subsystems/slots.md:78`】

---

## 6. Session / AIC Runtime Integration（审计重点）

### 6.1 逐项验证

| # | 问题 | 结论 | 证据 |
|---|---|---|---|
| 1 | AIC 工作空间能否独立于当前 DSH Session 展示 | **能** | `main` 为 root-scoped keyed slot；`ctx.layout.selectPanel(null)` 选 Conversation 而**不改变**当前 Session【源码事实 `packages/client/ui-layout/README.md:36`】 |
| 2 | 能否列出并关联多个 DSH Session | **能** | `useSessions`(SessionListState 含列表+当前选择) 与 `useSessionStatus`(`ReadonlyMap<SessionId, SessionStatus>`) 在 **every scope** 可用【源码事实 `ui-session/src/client/index.ts:34,72,157-162`】 |
| 3 | AIC Task 与 DSH Session 能否建立稳定关联 | **能，但需 AIC 自持映射** | `SessionId = Branded<'SessionId'>`【源码事实 `packages/core/session/src/types.ts:21`】；`prepare(id)` 可用显式 id 恢复同一 Session【源码事实 `core/session/src/index.ts:1158-1164`】；**DSH 未提供「在 Session 上附加外部元数据」的通用机制**（未在本次审计中发现 → 【未验证：未找到】） |
| 4 | 能否从 AIC Task 跳转到指定 DSH Session | **能（需设计确认）** | `ctx.sessions` / `ctx.layout.selectPanel(id)` 存在【源码事实】；但「按 sessionId 切换当前 Session」的**精确 API 未在本次审计中逐行验证** → 【未验证】 |
| 5 | Session 关闭/恢复/删除后如何处理关联 | **需 AIC 侧定义降级语义** | 归档/恢复：`workspace.unarchiveSession`、`archived` 增量【源码事实 `docs/subsystems/web-client.md:52`】；`api-session/removed` 在允许列表内【源码事实 `remote-events.ts`】；**删除是否销毁历史未验证** → 【未验证】 |
| 6 | 会话事件是否支持恢复、重放、断线重连 | **物理与逻辑恢复分离，语义因数据而异** | `follow()` 首帧含 header/尾页/cursor/完整投影基线；`page()` 供更早历史与**间隙修复**；每个物理 generation **原子替换**保留窗口【源码事实 `docs/subsystems/web-client.md:48,83`】。**但「普通转发通知不重放」**【源码事实 `web-client.md:85`】 |
| 7 | 是否存在跨 Session 全局状态机制 | **有（Client 侧）** | `ClientSessions` 拥有引用、源计数、Session scope 与稳定 `SessionBinding`，**不选择全局当前 Session**【源码事实 `web-client.md:44`】；`SessionManager` 拥有列表基线、live 更新、惰性 Session 实例【同】 |
| 8 | 能否在 AIC 工作空间展示后台执行与非当前 Session 任务 | **能** | `SessionStatus` 含 `running` / `pendingInteraction` / `completionUnread`，且 `useSessionStatus` 覆盖**全量** Session【源码事实 `ui-session/src/client/index.ts:60-70`】；后台任务另有 `job.list` / `job.follow` → `ClientJobs`【源码事实 `web-client.md:72`】 |

### 6.2 必须区分的两类事实

| 维度 | DSH Session | AIC Task |
|---|---|---|
| 权威来源 | DSH（会话日志、投影、Agent 运行） | AIC（Task Card、工作流状态、Gate/Evidence） |
| 身份 | `SessionId`（branded，DSH 生成） | Task ID（AIC 侧，实测存在**两套形态**：`T-NNN` 与 `<n>.<m>`）【实测 `ai-system/reports/PROPOSALS.md` P79 附节】 |
| 生命周期 | DSH 管理（创建/运行/归档/删除） | AIC 管理（workflow/phase/gate） |
| 可否合并 | **不可以**。二者是不同事实，合并即引入第二套状态机 | |

### 6.3 最小关联模型（设计建议，不实现）

**原则：单向映射 + 无状态重放 + 各自权威。**

```
AIC 侧持有（唯一写入方）:
  <workspace>/…/aic-dsh-links.jsonl     # append-only
  { aic_task_id, dsh_session_id, created_at, note? }

DSH 侧: 不存储任何 AIC 概念（零写入）
```

- **写入方唯一**：只由 AIC 侧写；DSH Session 不反向写 AIC。
- **关联键**：`dsh_session_id` 用 DSH 的 `SessionId` 字符串**原样**保存（branded 类型只存在于 TS 编译期，跨系统即普通字符串）。
- **不做 join 对象**：UI 展示时分别向两侧取数后**在视图层合并**，不构造新的持久化实体。
- **失效语义**（AIC 侧定义，升序降级，均不猜测）：
  1. `dsh_session_id` 在 DSH 列表命中 → 正常展示
  2. 未命中（已归档）→ 标「已归档」
  3. 未命中且 `api-session/removed` 已观察到 → 标「Session 已移除」
  4. 无法判定 → 标 `unknown`，**不补全、不推断**
- **与 P102 的关系**：`execution_id` 是 `sha256(project|change|task|phase)[:16]` 的**审计字段**，是**确定性派生值而非实体**（该处 docstring：「Derived, not an entity … A real Execution entity … is explicitly out of V1」）【实测 `ai-system/tools/contract-eval.py:454-462`】；「不承担运行级身份认证」另见 `cli/services/machine_calls.py:200-201`。⚠️ 已被 §16.4 更正：原引此处支撑「不替代 Session 或 Task 身份」属**引文脱钩**→ **不得**用 `execution_id` 充当 Session↔Task 关联键。

---

## 7. Data Ownership and Governance Boundaries

### 7.1 建议职责划分的可行性

| 数据 / 能力 | 权威归属 | 可行性判定 |
|---|---|---|
| DSH 会话及对话历史 | DSH | ✅ 天然如此（`follow`/`page` 是唯一读取路径） |
| Agent Loop 与模型运行状态 | DSH | ✅ 天然如此 |
| AIC 项目 | AIC | ✅ 插件侧无权写入 |
| AIC 工作流与任务治理状态 | AIC | ✅ 需 AIC 侧提供读取出口 |
| 执行授权 | AIC 既有治理机制 | ✅ 不进入 DSH |
| Gate / 完成判定 | AIC | ✅ `gate-runner.py` 已产出单行 JSON（exit 0/1/2）【实测】 |
| Evidence | AIC 既有证据机制 | ✅ 同上 |
| 用户决策 | 用户 | ✅ 需 AIC 侧呈现 + 回传 |
| UI 展示 | DSH Web + AIC Plugin | ✅ Slot 机制足以承载 |

### 7.2 重点审查

| 问题 | 结论 | 依据 |
|---|---|---|
| DSH 是否可能绕过 AIC 授权直接执行 | **可能（能力上）** | 插件运行在完整 Node 权限下；Cordis 无隔离；DSH 本身不感知 AIC 授权概念。**这不是插件路径引入的新问题**——AIC 的授权约束本就在「AI 行为纪律 + AI System 门禁」层，而非进程沙箱 |
| AIC Plugin 是否需要直接调用 DSH 内部 Agent 服务 | **不需要** | AIC 只需：① 读 Session 列表/状态（标准 hooks）② 展示自有数据（Remote 或自注册 HTTP 路由）③ 呈现决策（自定义组件） |
| AIC 是否需要通过 DSH Remote API 暴露自己的服务 | **两种都可行** | Remote 命名空间自定义可行【源码事实】；或自注册 HTTP 路由（可 SSE）【源码事实】。**后者不需 typert 生成**，是 C1 的绕行路径 |
| DSH 与 AIC 状态不一致时，谁是权威 | **按域切分，无全局权威** | 会话事实以 DSH 为准；任务/治理事实以 AIC 为准；关联映射以 AIC 为准（§6.3） |
| 插件断线、重启、升级后能否恢复状态 | **部分可恢复** | 可恢复：DSH 的 durable Session journal（按 generation 原子替换窗口）、Workspace 模型（新基线替换）、Client model 替换语义【源码事实 `web-client.md:81-87`】。**不可恢复**：普通转发的通知**不重放**。**推论**：AIC 必须靠**重新查询权威状态**（自注册 HTTP 路由）而非自行补建事件持久化 |
| 是否存在重复持久化和双重状态机 | **若不自律则存在** | DSH 的 UI 状态（slot store、layout、localStorage）与 AIC 状态若被混用，即产生双写与双重状态机。**纪律**：slot store 只放共享**查看**状态（官方扩展规则明令）【源码事实 `docs/subsystems/slots.md:224`】 |

### 7.3 AIC 既有边界的保留（不变式）

| 边界 | 本审计是否触碰 | 结论 |
|---|---|---|
| P79 Gate Runtime V1 保持冻结 | 未触碰 | **无需改动**。插件只消费 `gate-runner.py` 的单行 JSON 出口【实测】 |
| P102 `execution_id` 仍是审计与下游关联用途，不替代 Session/Task 身份 | 未触碰 | **需显式遵守**：关联键用独立映射（§6.3），不用 `execution_id` |
| P103 通知契约保持原样 | 未触碰 | `ai-notify <event> [project] [summary]` 可继续作为唯一通知出口【实测】 |
| 不引入第二套授权/Gate/完成判定 | 未触碰 | 插件**不得**实现审批或判定；只读展示 + 回传用户决策 |

---

## 8. Event Reliability

### 8.1 Host → Browser 事件通道

- 内部 `$events` 逻辑流是 Connection 的 **generation 源**；其开启的 `ready` 帧携带 Host home，并在 Host listeners 挂载之后、任何 controller 基线读取之前建立 generation。【源码事实 `web-client.md:34`】
- `ctx.remote.$on()` 把**允许列表内**的普通事件投递到 root Client Context，把 scoped waterfall 事件投递到解析出的 Session Context。【源码事实 `web-client.md:34`】
- **允许列表封闭**：`API_REMOTE_FORWARDED_EVENTS`（**31** 条，⚠️ §16.3 更正：原写 33）另有 `mode: 'emit' | 'waterfall'` 与 `resources` 声明，`emit` 条目只在访问控制允许时到达非 owner Peer。【源码事实 `remote-events.ts`】

### 8.2 断线重连 / 重复 / 乱序 / 丢失 / 竞态

【源码事实 `docs/subsystems/web-client.md:77-87`】

| 维度 | DSH 的处理 |
|---|---|
| 物理 vs 逻辑恢复 | **分离**。Gateway mux 恢复物理 WebSocket；每个 `RemoteStream` 在 Connection 发布可用 generation 时**重开自己的逻辑源** |
| 可重试 vs 终止 | 载体故障可重试；**业务错误、畸形首项、协议违例对所属逻辑流是终止性的** |
| 初始快照 vs 实时事件的竞态 | durable Session journal **校验 inclusive 逻辑序列范围**，并从每个 generation 的开首快照**替换**窗口；`page()` 提供更早历史并**修复**后续范围间隙 |
| 乱序/重复 | 按 sequence 追加；窗口整体替换消除断层 |
| 丢失 | 由 `page()` 间隙修复覆盖（durable 路径）；**普通转发通知不重放** |
| 控制流与 Workspace 流 | 断连期间保留最后发布值，重连时从新基线**原子替换** |
| 全局 resync | **不存在**：「There is no monolithic Client `Runtime`, `HostFrame`, `events.mux`, `events.host`, or universal `resync()` API」——每个 Client model 自行定义替换或续传语义 |

### 8.3 临时 UI 事件 vs 可恢复持久化状态的区分

| 类别 | DSH 机制 | 可否作为 AIC 权威事实 |
|---|---|---|
| 可恢复持久化状态 | Session journal（`follow`/`page`）、Workspace 基线、Client model 替换语义 | **可作为「DSH 侧会话事实」的权威**（但仅限 DSH 域） |
| 临时 UI 事件 | 普通转发通知（不重放）、scoped waterfall（请求生命周期内） | **不可**作为 AIC 权威事实 |
| AIC 治理事实 | 不适用（AIC 自有） | 必须从 AIC 侧重新读取 |

### 8.4 明确建议

> **若无法保证完整恢复，应通过 AIC API 重新读取权威状态，而不是自行补建一套事件持久化系统。**

本审计支持该建议，理由有证据：
1. DSH 自家就没有通用 resync，而是**每个 model 定义自己的替换语义**——AIC 若自建事件持久化，就是在 DSH 之外再造第三个状态机。【源码事实 + 推论】
2. 「普通转发通知不重放」是**设计选择**，补齐它需要改 DSH 源码（C2 限制下不可行）。【源码事实】
3. 自注册 HTTP 路由**可持有连接（含 SSE）**且 handler 拥有完整响应生命周期【源码事实 `packages/host/webserver/src/index.ts:56`】——足以承载「重连后回源读取」。
4. `ctx.on('connection/reset')` 可作刷新触发点【源码事实 `docs/cookbook/adding-a-remote-api.md:139`】。

**推论（推荐形态）**：AIC 插件不做事件持久化；断线/重连/重启后统一**回源重取** AIC 权威状态；DSH 侧只读其已有的 durable 能力（Session journal / Workspace 基线）。

---

## 9. Identity and Security

### 9.1 DSH Host 的认证与授权模型

**存在传输层信任链，但不存在用户级身份。**【源码事实 `packages/client/connection/README.md:39-49`】

| 机制 | 内容 |
|---|---|
| 启动令牌 | 每个进程生成随机 launch token；`dsh-web-app` 以 `?token=...` 打开应用 URL |
| Cookie | `authorizeIndex` **仅在 `GET /`** 接受该 token，写入**权威绑定**的签名 Cookie 并重定向到干净 `./`；缺失/过期/畸形/错权威 → **401 先于** RPC 分发 |
| 签名密钥 | owner-scoped `client-connection/browser-session` grant 记录，持久于 `$DSH_HOME/.credentials.yaml` |
| Cookie 属性 | host-only、`Path=/`、`HttpOnly`、`SameSite=Strict`；`Secure` 仅在接收 index 请求的 listener 提供 TLS 时 |
| 请求信任 | `src/api-request-trust.ts`：Host 必须为 loopback / 等于 listener bind IP / 匹配 `trustedHosts`；附带的 `Origin` 必须同名；`sec-fetch-site: cross-site` 拒绝 |
| 明确免责 | **"These checks defend DNS rebinding and cross-site browser requests; they never establish identity."** |
| 无 loopback 分层 | 「every Host RPC method and WebSocket stream requires an authenticated browser or API Peer; **there is no method-specific loopback tier**」 |

- `dsh web --host 0.0.0.0` **不被支持**。【源码事实】
- **风险自述**：明文 HTTP listener 无法标记 `Secure` cookie，同权威跨网络部署会泄漏会话 cookie。【源码事实 `connection/README.md:81`】

### 9.2 Peer 模型与访问控制

- 每个请求代表一个 `PeerScope`（`principal` 命名调用者，`interactions` 治理转发事件参与，`signal` 在 scope 结束时中止）。【源码事实】
- 浏览器连接共享 `ctx.connection.browserPeer`，owner principal，`interactions` 默认 `'answer'`。【源码事实】
- 非 owner Peer 的方法级访问由 `dsh-api-remote-access` 的 `ctx.remoteAccess.decide()` 处理；被拒调用**不解析 lookup、不激活 Agent**。【源码事实 `docs/api-gateway.md:130`】
- **推论**：这是**Peer 级**（owner vs 非 owner）访问控制，**不是用户级授权**。理由不是「DSH 不存在身份」，而是**该访问控制的决策依据是 Peer 主体（owner / 非 owner）与资源绑定**，与账号身份、协作查看者身份均无关联（详见 §9.5 的身份轴澄清）。

### 9.3 插件能否访问其他插件的内部服务 —— **能**

```ts
get(name: string, strict = true) {
  // Read a service from the store without the inject requirement.
}
```
【源码事实 `vendor/cordis/src/reflect.ts:243-255`】

Cordis 的 `ctx.get(name)` **不需要声明 inject** 即可读取任何**当前激活**的 fiber 所提供的服务（`strict=true` 仅要求提供者 fiber 处于 `ACTIVE` 状态）。**无命名空间隔离、无 ACL。**

**推论**：恶意插件可读取 `credentials`、`sessions`、`llm` 等一切已激活服务。**「插件间互不干涉」不是机制保证，而是纪律 + 生态信任。**

### 9.4 插件能否获得文件系统/Shell/高权限能力

- 相关包存在：`packages/fs`、`packages/shell`、`packages/subprocess`、`packages/terminal`、`packages/sandbox`。【源码事实 `docs/AGENTS.md` 包分组表】
- **推论**：插件作为 Node 模块运行在 Host 进程内，**默认拥有进程的全部权限**；`packages/sandbox` 治理的是**被 Agent 执行的命令**，**不是插件自身**。
- **未验证**：本次审计未逐行确认是否存在任何针对插件代码本身的权限限制机制 → 【未验证：倾向无】

### 9.5 身份模型与用户身份传递到 AIC Runtime（2026-11-07 修订）

> **本节已于 2026-11-07 按统一口径重写**，替代原「DSH 根本不存在用户身份」的过强表述（原表述的更正缘由见 §15.1）。以下按**身份轴**分述，避免把不同层级的事实压成一句结论。

#### 9.5.1 身份轴（三条互不替代）

| 身份轴 | 准确描述 | 证据 |
|---|---|---|
| **DeepSeek Account** | **外部服务商账号身份**。类型 `AccountUserId = Branded<'AccountUserId'>`；有完整 sign-in 流程（`startSignIn`、`SignInAttemptView`、`SignInAttemptId`、PKCE/回调）。**它不等于 DSH 本地用户身份** | 【源码事实】`packages/credentials/deepseek-account/src/types.ts:16,25,38,45,48,84`；`startSignIn` 见同包 `src/index.ts:75` |
| **LiveShare 查看者** | **可选协作场景**中的 `share-viewer` principal 与角色策略。owner 通过独立 Liveshare server 分享单个 Session；查看者请求由 owner host 读取并以**查看者自己的 Peer** 派发 | 【源码事实】`packages/experimental/liveshare/src/host/share-host.ts:290` `registerPolicy('share-viewer', createViewerAccessPolicy(...))`；`docs/subsystems/liveshare.md:5` |
| **Browser Trust** | Host/Origin 检查，用于**防御 DNS rebinding 与跨站浏览器请求**；官方就该项明言 **"these checks … never establish identity"** | 【源码事实】`packages/client/connection/README.md:47` |

**LiveShare 的启用状态**：**opt-in，默认 Web profile 不含它**（"The default Web profile excludes it"，`packages/experimental/liveshare/README.md:12`；"stays out of the plugin manager's lists until a profile enables it"，`docs/subsystems/liveshare.md:13`）。【文档声明】

#### 9.5.2 本机用户模型

| 问题 | 结论 | 证据 |
|---|---|---|
| DSH 是否提供**已认证的本机用户**概念 | **当前证据不支持 DSH 提供本机多用户身份与隔离模型**（这是「当前没有证据」，**不是**「绝对不存在」） | 见下三条 |
| 浏览器会话如何认证 | 每进程随机 launch token → 仅在 `GET /` 交换为**权威绑定的签名 Cookie**；未认证返回 401 先于 RPC 分发 | 【源码事实】`packages/client/connection/README.md:41` |
| 信任检查建立身份吗 | **不建立**。其职责是防 DNS rebinding / 跨站请求 | 【源码事实】`README.md:47` |
| 非 loopback 监听是否支持 | **不支持**：`dsh web --host 0.0.0.0` is unsupported | 【源码事实】`README.md:47` |

**署名边界**：owner 与本地进程主被视为同一人（单 launch token、`isLoopback`），故 DSH 不区分「这台机器上的哪个人」——这支持「本机单用户」形态，但**不构成**「DSH 无任何身份能力」的概括。

#### 9.5.3 身份如何传递到 AIC Runtime

| 问题 | 结论 |
|---|---|
| 用户身份如何传到 AIC | **不能从 DSH 推导**。如需身份，须由 AIC 侧独立定义（AIC 自己的凭据/配置/约定），或**显式接受「单机单用户」前提** |
| AIC 权限与 DSH 权限如何映射 | **无映射**。二者信任模型不同源：DSH = 传输层信任 + Peer（owner/非 owner）；AIC = AI 行为纪律 + 门禁 |
| 可否用 `AccountUserId` 作 AIC 治理主体 | **不可**。它是**外部服务商账号**身份，不是 AIC 的治理主体；二者语义与生命周期均不同源 |
| 可否用 LiveShare 查看者身份作 AIC 治理主体 | **不可**。① 它是 opt-in 且默认不含；② 其策略属 DSH 的 Remote 访问控制，不是 AIC 治理 |

> **不得假定 DSH 身份天然等于 AIC 身份。**（本审计结论支持任务 §4G 的该前提。）
>
> ⚠️ **原表述已修订**：原文「DSH 根本不存在用户身份」为**引文超范围**（把 Host/Origin 检查那一句的适用范围推广到整个 DSH），已作废；更正缘由与反证见 §15.1。

#### 9.5.4 对当前原型的设计含义（**不等于对 DSH 身份能力的概括**）

本审计提出的最小原型**设计上接受以下前提**，它们是**该原型的边界**，而非对 DSH 整体能力的断言：

1. **接受单机单用户前提**；
2. **不把 DeepSeek Account 当作 AIC 用户身份**；
3. **不依赖默认未启用的 LiveShare** 做治理主体识别；
4. **不将浏览器信任检查描述成用户认证**；
5. **身份模型澄清不扩大当前原型范围**（仍为 `Slot + 标准 Hooks + 自注册 HTTP Route`）。

### 9.6 插件安装与升级的安全风险 —— **明确且已被官方警示**

【文档声明 `docs/user/develop/basic/publish.md`「Installing from GitHub: the build-script catch」】

- git 安装抓取的是**源码而非构建产物**；TS 包若未跑 build 会加载失败。
- 作者需提供 `prepare` 脚本；pnpm ≥10 **拒绝执行** git 依赖的 `prepare` 直到显式允许：
  ```yaml
  allowBuilds:
    dsh-hello-plugin: true
  ```
- 官方原文警示：
  > 「Treat that allowance as **permission to execute the package's code on your machine at install time**, outside any sandbox the agent runs under. Only allow packages whose source you trust, and pin a commit」
- 缓解建议（官方给出）：改为分发**构建产物**（npm 发布带 `lib/`，或 `pnpm pack` 出 tarball）——两者都不需要 build 许可。
- **实测**：本机 profile 中 `dsh-magpie-connect` 来自 npm registry，`dsh-plugin` 来自 npm registry，均为预构建分发。【实测】

### 9.7 客户端侧信任

- 浏览器 bundle 在页面上下文中运行；无 CSP 声明被发现 → 【未验证：未找到】。
- **推论**：浏览器半可访问 `localStorage`、`document`、以及**同源**的所有其他插件状态。实测 `dsh-ui-zoom` 直接读写 `localStorage` 并管理全局 `document` 样式。【实测】

---

## 10. Version Compatibility and Maintenance Risks

### 10.1 API 稳定程度 —— **极不稳定，官方全大写声明**

> `README.md:13`：「DeepSeek Harness is in _developer preview_ and iterating rapidly. **THERE WILL BE COMPATIBILITY-BREAKING CHANGES.**」【源码事实】

- 官方 `docs/AGENTS.md` 首句：「Public APIs are **pre-stable**; update every consumer.」
- `docs/session-format-status.md` 专门跟踪格式版本状态。

### 10.2 Slots / Client Modules / Remote API 的变化风险 —— **已有真实先例**

**实测破坏性变更样本**（`docs/upgrade-guide/v0.2.2-alpha.3/chat-process-activity-context/guide.md`）：

> 「`ProcessActivity`, exported from `@deepseek-ai/dsh-client-ui-chat/client`, gains the member `context`. ... **This affects extensions that switch exhaustively over `ProcessActivity`** or map every member to a label or icon.」
> Migration: 「Add a `context` branch wherever code handles every `ProcessActivity` member, for example in a `Record<ProcessActivity, …>` or a `switch` ending in `assertNever`.」

**含义**：一个 **alpha 版本**内即发生了「闭合联合新增成员 → 穷举 switch 的扩展编译失败」。这正是插件最易被打破的模式。

**变更面清单**：仓库有 **12 份** upgrade guide（`v0.1.7-rc.2` … `v0.2.2-alpha.3`），覆盖 rc/alpha 级迭代。【实测】

| 面 | 风险 | 依据 |
|---|---|---|
| Slot key / cardinality / scope | 中（新增多于删除；`slot-catalog.ts` 为生成物，可机器比对） | 【推论】 |
| Client Module / `WebBootGraph` wire | 中高（`WebBootEntry`/`WebBootBatch` 是明确单源 wire；无有效 manifest 页面**无法启动**） | 【源码事实 `client-modules.md`】 |
| Remote API | 高（依赖生成管线+严格 schema；类型是编译期契约） | 【推论，据 §C1】 |
| 标准 props（`GlobalStandardProps` 等） | 中高（官方明言可由 owner 扩展） | 【源码事实 `slots.md:120`】 |

### 10.3 DSH 升级是否需要重新编译 AIC Plugin

- **不需要重新编译**（插件是已构建的 JS 产物）——除非使用了 TypeScript 类型契约。**但很可能需要重新发布/适配**：
  - 若插件以**类型**方式依赖 DSH 导出（`import type`），类型变更会在**你的构建**时报错 → 需改代码 + 重新构建。【推论】
  - 若插件仅用运行期 API（如 `slot-catalog` 里的 slot key + `ctx.slots`），则「重编译」不是必需，但**运行时可能失效**。【推论】
- **实测旁证**：本机 `dsh-ui-zoom` 的 client 仅为纯 JS（无 TS 构建），其风险面集中在运行期 slot key 与 `ctx.locale`/`ctx.slots` 契约。

### 10.4 版本范围能否阻止不兼容版本安装 —— **能**

`engines.dsh` SemVer 范围在**安装与 profile 启动**时被拒绝机制检查（§3.5）。缺该字段时回退到检查 `@deepseek-ai/dsh*` peer 依赖范围。【文档声明】

**能力与局限**：
- ✅ 能阻止「已声明范围外」的 DSH 启动该 bundle（fail-closed）。
- ⚠️ 只能表达**版本轴**，不能表达「某 slot key 是否仍存在」。**推论**：范围是必要的但不充分的防线。

### 10.5 是否需要针对特定 DSH 版本做集成测试 —— **是，强烈建议**

理由（证据链）：① 官方声明会破坏兼容；② 已有 alpha 内破坏扩展编译的先例；③ `engines.dsh` 无法覆盖 semver 内的行为变化；④ 本机实测：安装的 DSH CLI（`0.2.1-rc.5`）与最新 master（`0.2.2-rc.1`）已是**不同版本**——真实环境本就存在版本漂移。

### 10.6 是否存在无法独立解决的上游架构依赖

| 依赖 | 能否独立解决 | 说明 |
|---|---|---|
| 无法把自己的事件加入下发允许列表（C2） | ❌ **不能**（须改 DSH 源码） | 绕行：自注册 HTTP 路由 / Remote 流 |
| Remote 代码生成是否支持仓外包（C1） | ⚠️ **机制可行、端到端未实测、无官方背书**（⚠️ §16.7 更正：此处原写「未确认/【未验证】」，与 §10.8 及 §1/§12.1/§12.2/§13.2 的升级后等级**互斥**；以 §10.8 为准） | 生成器 `@deepseek-ai/dsh-typert-generator` 是 **public** 发布的 npm 包【实测 `publishConfig.access: public`】，理论上可被仓外消费；但生成以 DSH 自己的 Host 聚合为 `ts.Program` 种子，仓外可行性【未验证】 |
| Slot 声明必须由渲染位置的 owner 声明 | ✅ 不是问题 | 官方机制本就允许从其他包用 `ctx.slots.inject` 贡献 |
| `main` 面板与右侧栏的能力边界 | ✅ 不是问题 | 用 `main` 承载宽视图即可 |

### 10.7 版本兼容策略（建议，不建立复杂适配框架）

1. ⚠️ **声明 `engines.dsh`，且必须放在 `package.json` 的【顶层】`engines`** —— 这是 §16.1 更正的关键点：

   ```json
   {
     "engines": { "dsh": ">=0.2.0 <0.3.0", "node": ">=22" }
   }
   ```

   **不要**写成嵌套的 `"dsh": { "engines": { "dsh": "…" } }` —— DSH **只读顶层** `engines.dsh`（`packages/boot/app-boot/src/plugin-compatibility.ts` 的 `unmetRequirements` 对 `fields.engines` 取值），嵌套位置**全仓零读取**，会得到一个**不生效的版本闸**。仓内设计记录已明确否决嵌套方案（`.agents/notes/implemented/architecture/2026-09-10-public-package-manifest.md:15,25`：运行期需求位于**顶层** `engines`；把 DSH 兼容性放到 `dsh.engines` 是被**否决**的备选）。

   **范围取值**：`<下界> - <0.3.0-0` 形式即可，例如 `">=0.2.0 <0.3.0"`。**注意**：真实第三方包 `dsh-magpie-connect` 的范围写法（`>=0.2.0-rc.1 <0.2.1-0 || >=0.2.1-alpha.1 <0.3.0-0`）**位于嵌套位置、并不生效**，不可作为照抄范本（§16.1）。
2. **只 `insert`，不覆盖官方行**（避免官方行演进时的重述负担）。
3. **不使用闭合联合的穷举 switch**（`ProcessActivity` 是反面教材）；未知值走保守降级分支。
4. **把耦合面写下来**：列出所用 slot key + 服务 + 自己的 namespace/路由，作为升级时的核对清单（也是 UI 矩阵的落地形式）。
5. **集成测试锚点**：至少在上界与下界各跑一次真实启动。**不**提前建立多版本适配框架（违反 Evolution Principle + 本审计不引入过度设计）。

### 10.8 U1 追加调查：Remote 代码生成能否用于仓外插件（2026-11-06 追加）

**调查动机**：C1 是 CONDITIONAL PASS 的第一前置条件。本节的追加调查把 C1 从「未验证」推进到「**机制可行、端到端未实测**」。

**(a) 生成器没有「同仓」硬编码 —— 只要求目录形状**【源码事实 `packages/typert/generator/src/workspace.ts:186-194`】

```ts
export function findWorkspaceRoot(start: string): string {
  let current = resolve(start)
  while (!existsSync(join(current, 'tsconfig.host.json')) || !existsSync(join(current, 'packages'))) {
    const parent = dirname(current)
    if (parent === current) throw new Error(`typert-generator: cannot find workspace root above ${start}`)
    current = parent
  }
  return current
}
```

判据是**两个目录条目的存在性**（`tsconfig.host.json` **且** `packages/`），**不涉及包名、仓库 URL 或它是谁**。注释亦明言「a package's own `tsconfig.host.json` face leaf does not qualify」——即只认聚合层，此约束对仓内外**一视同仁**。

**实测（等价实现，因本机无 tsx 运行时）**：在仓外临时目录 `temp/u1-probe/` 搭出该形状（`tsconfig.host.json` + `packages/demo-pkg/`），逐字复现上述谓词后：

```
(a) foreign root resolved => /home/<user>/ws/ai-workspace/temp/u1-probe   ← 仓外目录被接受
(b) resolved => /home/<user>/ws/ai-workspace/temp/dsh-audit-src           ← 对照：DSH 自身
```
【实测】据此，**「必须把插件放进 DSH 仓」在本机制上不成立**。

**(b) 生成器提供程序化入口，不依赖 DSH 的 npm scripts**【源码事实 `packages/typert/generator/src/index.ts:8-17`】

公开导出 `WorkspaceTypertGenerator`（`constructor(root, options)`）、`findWorkspaceRoot`、`writePackageArtifacts`、`FaceModelEmitter` 等；另有 tsdown（rolldown）插件面 `exports["./tsdown"]`，其 `mode` 可为 `'package'`（只生成被 bundle 的包）或 `'workspace'`。【源码事实 `packages/typert/generator/package.json` exports + `tsdown-plugin.ts:43-49,116-152`】
分析器参数亦可覆盖：`hostConfig ?? 'tsconfig.host.json'`、`clientConfig ?? 'tsconfig.client.json'`。【源码事实 `analyzer.ts:344-345`】

**含义**：仓外包可 `import { WorkspaceTypertGenerator } from '@deepseek-ai/dsh-typert-generator'` 自行驱动生成，**不必运行 DSH 的 `pnpm run build:lib`**。

**(c) `dsh.client` 无同仓要求**【源码事实 `docs/subsystems/client-modules.md:94`】

> 「A package joins the table by declaring `dsh.client` … in its package.json and exporting its built bundle at `exports["./client"]`」

只要声明字段 + 导出入口，**任何**包即可进入浏览器模块表。

**(d) 但两项约束使端到端仍未闭环**

| 约束 | 内容 | 影响 |
|---|---|---|
| 目录形状 | 仓根必须同时有 `tsconfig.host.json` 与 `packages/` | 插件仓需**模仿 DSH 的目录形状**（可接受，但是隐性耦合：DSH 若改名 `findWorkspaceRoot` 即失效） |
| 端到端真跑 | 本机 **无 TypeScript**（`@deepseek-ai/dsh-typert-generator` 依赖 `typescript ^6.0.3`），浅克隆**无 `node_modules`**；npm 缓存不可写（`EROFS`），无法安装 | **生成→编译→客户端挂载**的全链路**未实测** |

**(e) 一个反向信号（重要，改变接口选型建议）**

官方面向**第三方插件作者**的文档（`docs/user/develop/`：`basic/`、`framework/`、`practice/`）**完全没有 Remote / Typert / 浏览器半（`dsh.client`）主题**——`grep` 在 `docs/user/develop/**` 中对 `remote|Typert|dsh.client|exports["./client"]` **零命中**。Remote/Typert 只出现在**仓库内**（`docs/cookbook/adding-a-remote-api.md`、`docs/api-gateway.md`、`docs/subsystems/client-modules.md`），即面向**同仓贡献者**。

**推论（非事实，标注为推断）**：Remote API 在官方定位中属**仓内贡献者接口**，而非对外插件契约。这**不否定**仓外可用（(a)(b)(c) 已证机制不设限），但意味着：①该路径**无官方文档背书**，属「未承诺」区域；②DSH 迭代时它**没有对外稳定性承诺**（呼应 §10.1 的 pre-stable 声明）。

**据此对 C1 的处置建议更新为**：
- 原型阶段**仍然绕开 Remote**（用自注册 HTTP 路由 + 标准 hooks）——理由从「可能不可行」变为「**可行但无官方背书且稳定性无承诺**」，绕开的性价比更高；
- 若后续确需 Remote，按 §10.8(a)(b) 自行驱动 `WorkspaceTypertGenerator`，并**在插件仓内固定 `tsconfig.host.json` + `packages/` 形状**，同时把它列入升级核对清单。

---

## 11. Minimal Prototype Proposal

> **本审计不实现原型。** 以下仅为最小验证方案建议。

### 11.1 原型目标（单一端到端路径）

1. DSH Web 能加载 AIC Plugin
2. 左侧导航出现 AIC 入口
3. AIC 页面可展示**真实** AIC Runtime 数据
4. 可从 AIC 工作空间进入指定 DSH Session
5. 可在 DSH Session 中展示 AIC 任务 / 治理状态
6. 插件刷新、重载后仍能正确恢复状态
7. 不修改 DSH 核心，不破坏 AIC 治理边界

### 11.2 最小插件组成

```
aic-dsh-plugin/                    # 独立仓库，与 DSH 无父子关系
├── package.json                   # dsh.bundle + dsh.client + engines.dsh
├── cordis.patch.yml               # - insert: [{ id: aic, name: 'aic-dsh-plugin' }]
├── index.js                       # Host 半：apply(ctx) + ctx.webServer.register(AIC 只读路由)
└── client.js                      # Browser 半：slot 注册 + fetch 路由 + 渲染
```

### 11.3 Host / Browser 最小职责

| 侧 | 最小职责 | 证据锚点 |
|---|---|---|
| **Host** | ① 提供插件行（空 `apply` 即可）② 注册**一个**只读 HTTP 路由，代理 AIC 侧数据（或直接读 AIC 文件，取决于后续裁定） | `ctx.webServer.register`【源码事实】 |
| **Browser** | ① 注册 `sidebar.panellist` 入口 ② 注册 `main` 面板（keyed）③ 用 `useSessions`/`useSessionStatus` 做 Session 关联 ④ `fetch` AIC 路由渲染 | Slot 目录 + `ui-session` hooks【源码事实】 |

### 11.4 最小接口需求

| 接口 | 形态 | 说明 |
|---|---|---|
| AIC → 插件：任务/项目/治理状态 | 只读 JSON（单次拉取，**不做事件流**） | 避免触碰 C2；避免自建事件持久化（§8.4） |
| 插件 → AIC：用户决策 | **原型阶段只读**，不实现回传 | 授权边界留在 AIC |
| DSH → 插件：Session 列表与状态 | 标准 hooks（`useSessions` / `useSessionStatus`） | 无需 Remote，**绕开 C1** |
| 关联映射 | AIC 侧 append-only JSONL（§6.3） | 原型可先用静态样例数据 |

**关键**：原型**刻意不使用 Remote API**，从而完全绕开 C1（生成管线）；也**不使用事件转发**，从而绕开 C2。这把原型收敛为「slot + 标准 hooks + 一条自注册 HTTP 路由」，是当前证据下风险最低的组合。

### 11.5 关键验证步骤

1. `dsh plugin --profile <p> add ./aic-dsh-plugin` → 观察 `dsh.profile.bundles` 是否被自动追加
2. `dsh --profile <p> --dump-config` → 确认出现 `# == aic-dsh-plugin` 层
3. 启动 → 确认左侧出现 AIC 入口（`sidebar.panellist` 生效）
4. 点击入口 → 确认 `main` 面板渲染 AIC 数据（含真实 AIC 数据）
5. 从 AIC 面板点到某个 Session → 确认 UI 切到该 Session
6. 在 Session 内查看 AIC 任务状态（`conversation.*` 或 header slot）
7. 刷新页面 / 重载插件 → 确认状态可恢复（依赖回源重取）
8. 全程 `git -C <dsh-src> status` 保持干净（证明未改 DSH）

### 11.6 成功与失败标准

| 判定 | 标准 |
|---|---|
| **成功** | 7 项目标全部达成，且 `engines.dsh` 阻止不兼容版本启动；DSH 源码零改动；AIC 侧无新授权/Gate/完成判定机制 |
| **失败** | ① 必须改 DSH 源码才能达成任一项 ② AIC 数据无法在不自建事件系统的前提下可靠恢复 ③ 需要把 AIC 治理状态迁入 DSH ④ slot key 在目标 DSH 版本不存在 |

### 11.7 成本定性评估

| 项 | 评估 | 依据 |
|---|---|---|
| 新增代码 | **小**（定性：数百行量级，含 Host 路由 + Browser 面板 + 映射读写） | 实测同类插件 `dsh-ui-zoom` 为 273 行 |
| 维护成本 | **中**（DSH 版本漂移是主要成本；每次 DSH 升级需核对 slot key 与 hooks） | §10.2–10.5 |
| 一次性成本 | **低**（无需 Fork；无需 typert 生成；无需改 profile 机制） | §3 |

### 11.8 不应在原型阶段实现的能力

- 完整任务编排 / chain 自动执行
- 事件持久化或自建 resync 系统
- 第二套授权 / Gate / 完成判定
- 写入 AIC 治理状态（原型只读）
- 多版本适配框架
- 完整产品 UI（视觉稿 / 全功能页面）
- Remote API 与 typert 生成（C1 未定前不碰）
- 把自己的事件加入 DSH 下发允许列表（C2 不可行）

---

## 12. Findings and Unresolved Questions

### 12.1 关键发现

| ID | 发现 | 等级 | 证据 |
|---|---|---|---|
| F1 | 独立插件路径**已被真实使用验证**：本机 profile 并列装配 4 个非 DSH 同仓 bundle | 决定性（正面） | 【实测】`~/.dsh/profiles/web/package.json` |
| F2 | 最小独立插件可低至 **273 行**（12+258+3），且零 DSH 源码改动 | 决定性（正面） | 【实测】`projects/dsh-ui-zoom` |
| F3 | `engines.dsh` 是真实的强制版本闸门，且已被第三方采用 | 高（正面） | 【文档声明】+【实测】`dsh-magpie-connect` |
| F4 | 11 项 UI 需求全部在官方 Slot 目录中命中 | 高（正面） | 【源码事实】`slot-catalog.ts` |
| F5 | 跨 Session 观测成立（`useSessionStatus` 为全量 Map，every scope） | 决定性（正面） | 【源码事实】`ui-session/src/client/index.ts:60-72` |
| F6 | **第三方插件无法把自己的 Host 事件加入下发允许列表** | 高（负面） | 【源码事实】`remote-events.ts` + `registerRemoteEvents` 唯一性 |
| F7 | **Remote 代码生成对仓外插件「机制可行、端到端未实测、无官方背书」** | 中高（由「不确定」下调） | 【源码事实 §10.8】`findWorkspaceRoot` 只校验目录形状（`workspace.ts:186-194`）；生成器公开程序化入口（`index.ts:8-17`）；`dsh.client` 无同仓要求（`client-modules.md:94`）。**反向信号**：`docs/user/develop/**` 对 Remote/typert/浏览器半**零命中** → 官方定位为仓内贡献者接口 |
| F8 | **DSH 身份模型须分轴理解**：浏览器信任检查**不建立身份**（官方原文 "these checks … never establish identity"，仅指该检查）；另有**外部账号轴**（`AccountUserId` + sign-in）与 **opt-in 的 LiveShare 查看者轴**。**当前证据不支持**的是「本机多用户身份与隔离模型」，**不是**「DSH 无任何身份概念」 | 高（约束） | 【源码事实】`connection/README.md:47`；`credentials/deepseek-account/src/types.ts:45`；`experimental/liveshare/src/host/share-host.ts:290`；`experimental/liveshare/README.md:12`（默认不含）。详见 §9.5、§15.1 |
| F9 | Cordis 无插件隔离，`ctx.get` 可读任意已激活服务 | 高（安全） | 【源码事实】`vendor/cordis/src/reflect.ts:247` |
| F10 | 右侧栏 per-Session，且无其他导航地址 → 宽视图应用 `main` | 中（约束） | 【源码事实】`sidebar-right.md:11,30,151` |
| F11 | 插件安装即在本机执行其代码（`allowBuilds`），官方明确警示 | 中高（安全） | 【文档声明】`publish.md` |
| F12 | developer preview + 已有 alpha 内破坏扩展编译的先例（`ProcessActivity.context`） | 高（维护风险） | 【源码事实】`README.md:13` + upgrade guide |
| F13 | AIC 无任何 HTTP/服务接口（纯文件+git+CLI） | 中（约束） | 【实测】`cli/`、`tools/` 零命中 |
| F14 | AIC 已有机器可读出口：`gate-runner.py` 单行 JSON、`contract-eval` JSONL | 中（正面） | 【实测】 |
| F15 | AIC 的 `execution_id` 为确定性派生值（非实体）→ 不宜作关联键 | 中（约束） | 【源码事实】`contract-eval.py:454-462`；「不承担运行级身份认证」见 `cli/services/machine_calls.py:200-201`。⚠️ §16.4 更正 |

### 12.2 未解决问题（明确标记，不将推断写成事实）

| ID | 问题 | 现状 |
|---|---|---|
| U1 | 仓外插件能否独立运行 typert 生成、产出 `lib/typert.remote-client.*`？ | **已部分回答（2026-11-06 追加调查，见 §10.8）**：机制上**不受同仓限制**（`findWorkspaceRoot` 只检查目录形状；`dsh.client` 亦无同仓要求），且生成器公开导出程序化入口 `WorkspaceTypertGenerator` 与 tsdown 插件面；**但**要求仓根同时具备 `tsconfig.host.json` 与 `packages/` 两个**约定形状**，且端到端真跑**未完成**（本机无 TypeScript、浅克隆无 `node_modules`）→ 降级为「**机制可行、端到端未实测**」 |
| U2 | 「按 sessionId 把 UI 切到某 Session」的精确 API 名称与语义？ | 【未验证】已知 `ctx.layout.selectPanel(id)` 只切面板；Session 切换 API 未逐行确认 |
| U3 | Session 删除是否销毁历史、可否恢复？ | 【未验证】仅确认存在 archive/unarchive 与 `api-session/removed` 事件 |
| U4 | 是否存在「在 Session 上附加外部元数据」的官方机制？ | 【未验证：未找到】倾向不存在 → AIC 需自持映射 |
| U5 | `ctx.storage` 的确切 API 与作用域（插件如何持久化自有状态）？ | 【未验证】 |
| U6 | 插件代码是否存在任何权限限制机制？ | 【未验证】倾向无（推断为 Node 全权限） |
| U7 | 浏览器侧是否有 CSP？ | 【未验证】未找到声明 |
| U8 | AIC 侧应由谁提供「权威状态读取出口」（CLI 命令？只读文件？新服务？） | **AIC 侧设计决策**，超出本审计只读范围 |
| U9 | 用户身份如何建立（若需要） | 【未验证/待裁定】**DSH 不能提供 AIC 治理主体**（见下方 U10/U11 的身份轴澄清）。如需身份，由 AIC 侧独立定义 |

#### 12.2.1 身份轴澄清（2026-11-07 新增，替代原「DSH 无用户身份」的单一结论）

| ID | 身份轴 | 澄清 | 证据 |
|---|---|---|---|
| U10 | DeepSeek Account（外部账号轴） | **存在**外部服务商账号身份与 sign-in 流程；**不等于** DSH 本地用户身份，**不可**用作 AIC 治理主体 | 【源码事实】`packages/credentials/deepseek-account/src/types.ts:16,25,38,45`；`src/index.ts:75` `startSignIn` |
| U11 | LiveShare 查看者轴 | **存在** `share-viewer` principal 与角色策略，但属 **opt-in** 且**默认 Web profile 不含**；**不可**用作 AIC 治理主体识别 | 【源码事实】`experimental/liveshare/src/host/share-host.ts:290`；【文档声明】`experimental/liveshare/README.md:12`（"The default Web profile excludes it"）、`docs/subsystems/liveshare.md:13` |
| U12 | Browser Trust | Host/Origin 检查**只防御** DNS rebinding 与跨站请求；**不建立身份**。原报告把它推导为「DSH 无身份概念」属**引文超范围** | 【源码事实】`packages/client/connection/README.md:47` |
| U13 | 本机用户模型 | **当前证据不支持** DSH 提供本机多用户身份与隔离模型（**「当前没有证据」≠「绝对不存在」**） | 同上三条的并集；未逐行穷举 DSH 全部包 → **保留为未穷举** |

### 12.3 一项方法学限制（如实披露）

本次审计原计划委派 4 个并行子代理分别深挖「插件打包 / Host+Remote / Session 模型 / 安全身份」四面。**四个子代理均未产出可用报告**（长时间无结论，最终被中断，未留下任何收尾消息）。因此本报告的**全部结论均来自主会话的第一手源码与实测核查**，未采信任何子代理转述。这反而消除了「二手转述未经核实」的风险，但**代价是覆盖面可能不全**（尤其 §9 安全面与 U1/U3 等未验证项）。未验证项已按上述 U1–U9 显式列出，未以推断冒充事实。

---

## 13. Final Recommendation

### 13.1 结论：**CONDITIONAL PASS**

**独立插件路径在关键架构边界上可行，可以进入最小原型**；但必须先满足以下前置条件。

判定依据：
- **不构成 FAIL 的理由**：无需 Fork、无需修改 DSH 源码（除 C2 场景可绕行）；UI 扩展点全部存在；跨 Session 观测成立；真实第三方插件已在运行环境验证该路径。
- **不是无条件 PASS 的理由**：C1（Remote 生成是否仓外可用）未验证；C2（事件允许列表封闭）是硬边界；C3（**DSH 不提供本机多用户身份模型，AIC 治理主体须自建**）影响身份设计；F12（版本漂移）要求持续集成测试。

### 13.2 前置条件（进入原型前必须解决或显式接受）

| ID | 前置条件 | 处置建议 |
|---|---|---|
| **C1** | 确认 Remote API 能否仓外使用 | **已追加调查（§10.8）：机制可行、端到端未实测、无官方背书**。**推荐原型仍绕开**：用「自注册 HTTP 路由 + 标准 hooks」，不碰 typert 生成。若日后确需 Remote，自行驱动 `WorkspaceTypertGenerator` 并在插件仓固定 `tsconfig.host.json` + `packages/` 形状 |
| **C2** | 接受「不能自加 Host 事件」 | **接受并绕行**：用 HTTP 路由（可 SSE）+ 回源重取。**不**自行补建事件持久化（§8.4） |
| **C3** | 接受「**DSH 不提供本机多用户身份与隔离模型**」；身份模型按 §9.5 的**三轴**理解（DeepSeek Account = 外部账号 / LiveShare 查看者 = opt-in 协作 / Browser Trust = 不建立身份），**三轴均不构成 AIC 治理主体** | **显式接受单机单用户假设**，或在 AIC 侧独立定义治理主体。**绝不**假定 DSH 身份 = AIC 身份；**不得**把 `AccountUserId` 当作 AIC 用户身份；**不得**依赖默认未启用的 LiveShare。⚠️ 本行已于 **2026-11-07 重写**（原写「DSH 不提供用户身份」，属引文超范围；缘由见 §15.1） |

### 13.3 建议的推进顺序

1. **先定 C1/C2/C3 三项处置**（用户裁定），再动原型 —— 这三项决定原型形态。
2. **做 U1 的最小实测**（一个仓外 TS 包尝试 typert 生成）—— 结论直接影响 §11 的接口选型。
3. **原型只验证一条端到端路径**（§11.1），刻意最小化接口面。
4. **建立 DSH 版本核对清单**（所用 slot key + hooks + 服务），每次 DSH 升级后核对。
5. **明确不做**：不建多版本适配框架、不自建事件系统、不迁 AIC 治理状态入 DSH。

### 13.4 数据所有权与治理边界的结论

**完整的治理边界可以保留**（§7.3）：

- DSH 只做 UI 宿主 + 传输 + 会话事实；AIC 保留项目/工作流/治理/授权/Gate/Evidence/完成判定。
- P79 V1 冻结、P102 `execution_id` 定位、P103 通知契约**均无需改动**。
- 唯一必须新增的是 AIC 侧的**只读对外接口**与**关联映射存储**（§6.3）——这两项都在 AIC 域内，不侵入 DSH。

### 13.5 给用户的明确提示

本报告的证据边界是「**官方仓库 `fcc0ad46` 的源码 + 本机 `0.2.1-rc.5` 的真实运行观察**」。DSH 处于 developer preview，**上述结论有保质期**；尤其 §5 的 slot key 与 §10 的版本策略，建议在原型开工时**重新核对**一次当前 master 的 `slot-catalog.ts`。

---

## 14. Evidence Index

### 14.1 研究对象坐标

| 项 | 值 |
|---|---|
| 仓库 | `https://github.com/deepseek-ai/deepseek-harness` |
| commit | `fcc0ad462172522aaf5c93a7b2e01f6b9f0b0159` |
| 分支 / 版本 | `master` / `0.2.2-rc.1` |
| 本地副本 | `/home/<user>/ws/ai-workspace/temp/dsh-audit-src/`（临时，非工作区资产） |
| 研究日期 | 2026-11-06 |

### 14.2 源码证据

| # | 主张 | 证据位置 |
|---|---|---|
| E1 | bundle/profile 两概念、4 层加载顺序 | `docs/user/develop/basic/publish.md:15-19,114-120` |
| E2 | `engines.dsh` 强制版本闸门 | `docs/user/develop/basic/publish.md:66` |
| E3 | `dsh plugin add` 转发 pnpm、自动追加 bundles | `docs/user/develop/basic/publish.md:90-112` |
| E4 | git 安装需 `prepare` + `allowBuilds`，且官方警示「在本机执行代码」 | `docs/user/develop/basic/publish.md`（Installing from GitHub 节） |
| E5 | 浏览器启动链路（WebBootGraph → Cordis → renderSlot('root')） | `docs/subsystems/web-client.md:24-26` |
| E6 | Client-Module 扫描 `dsh.client`、`WebBootEntry` wire | `docs/subsystems/client-modules.md` |
| E7 | Slot 声明/注册/生命周期/inject 边界 | `docs/subsystems/slots.md:21-27,56-69,87-95,99,105-116,120,126,128,220-227` |
| E8 | Slot 目录（11 项需求命中） | `packages/extensions/cordis-client-runner/src/client/slot-catalog.ts:219,1962,2592,3326,4207,4316,4775,4821,5155` |
| E9 | 侧栏 `sidebar.panellist` 可注册第三方导航入口 | `packages/client/ui-sidebar/README.md:42-44` |
| E10 | `main` keyed slot、`selectPanel(id)`、`conversation` 保留 key | `packages/client/ui-layout/README.md:36,63` |
| E11 | 右侧栏 per-Session、`priority:'extension'`、无其他导航地址 | `docs/subsystems/sidebar-right.md:11,30,52-58,151` |
| E12 | `useSessions`/`useSessionStatus` 全量 Map、every scope | `packages/client/ui-session/src/client/index.ts:34,60-70,72,157-162`；`docs/subsystems/slots.md:105-116` |
| E13 | Remote 可自定义命名空间 | `docs/cookbook/adding-a-remote-api.md:30-52` |
| E14 | Remote 生成管线以 DSH Host 聚合为唯一 `ts.Program` 种子 | `docs/api-gateway.md:102` |
| E15 | Client Remote 拒绝缺严格 codec 的 SRC 描述符 | `docs/api-gateway.md:142` |
| E16 | 事件允许列表为源码内固定数组 | `packages/api/remotes/src/remote-events.ts` |
| E17 | `registerRemoteEvents` 唯一性（`:347` 注释 "the sole application-selected forwarded-event source"；`:352` 签名）+ 唯一调用点 | `packages/api/gateway/src/index.ts:347,352`；`packages/api/remotes/src/index.ts:43` |
| E18 | 自注册 HTTP 路由（`WebRoute`/`WebRouteKind` 定义 `:48-57`；`register()` `:445`；handler 可保持连接含 SSE `:56`） | `packages/host/webserver/src/index.ts:48-57,56,445` |
| E19 | `ctx.get` 可读任意已激活服务（无隔离） | `vendor/cordis/src/reflect.ts:243-255` |
| E20 | Cordis 插件契约与 inject 语义 | `docs/cordis-primer.md:9-11` |
| E21 | `SessionId = Branded<'SessionId'>` | `packages/core/session/src/types.ts:21` |
| E22 | `prepare(id)` 可用显式 id 恢复同一 Session | `packages/core/session/src/index.ts:1158-1164` |
| E23 | durable journal、`follow`/`page`、generation 原子替换 | `docs/subsystems/web-client.md:48,70-75,83` |
| E24 | 无全局 resync、各 model 自定义替换语义 | `docs/subsystems/web-client.md:87` |
| E25 | 普通转发通知不重放 | `docs/subsystems/web-client.md:85` |
| E26 | 浏览器认证/信任链 + 「never establish identity」 | `packages/client/connection/README.md:39-49,81` |
| E27 | Peer 模型 / `remoteAccess.decide()` | `packages/client/connection/README.md:49`；`docs/api-gateway.md:130` |
| E28 | developer preview 全大写破坏性声明 | `README.md:13` |
| E29 | alpha 内破坏扩展编译的真实先例 | `docs/upgrade-guide/v0.2.2-alpha.3/chat-process-activity-context/guide.md` |
| E30 | 12 份 upgrade guide | `docs/upgrade-guide/`（`ls` 计数） |
| E31 | `packages/*/*/package.json` 无 `engines` 字段 | `grep -rn "engines" packages/*/*/package.json` 零命中 |
| E32 | `packages/client/ui-sidebar/package.json` 的 `dsh`/`exports` 结构 | 该文件全文 |

### 14.3 实测证据（本机运行环境）

| # | 主张 | 证据 |
|---|---|---|
| R1 | 运行中 profile 并列装配 4 个非 DSH 同仓 bundle | `~/.dsh/profiles/web/package.json` |
| R2 | `dsh-magpie-connect` 0.4.1 采用 `dsh.engines.dsh` 版本范围 | `~/.dsh/profiles/web/node_modules/dsh-magpie-connect/package.json` |
| R3 | `dsh-ui-zoom` 为 273 行独立插件（12 + 258 + 3） | `projects/dsh-ui-zoom/{index.js,client.js,cordis.patch.yml}` |
| R4 | 真实插件用 `inject:['slots','locale']` + `ctx.slots.inject/register` + `ctx.effect` | `projects/dsh-ui-zoom/client.js:196,200-220,225-235` |
| R5 | 真实插件使用 `settings.general.item` slot | `projects/dsh-ui-zoom/client.js:225-232` |
| R6 | 浏览器半以 `window.__ModuleLoader__.load({id, factory})` 注册 | `projects/dsh-ui-zoom/client.js:18-20,252-257` |
| R7 | AIC 无任何 HTTP 服务 | `grep -rln "http.server\|HTTPServer\|FastAPI\|flask\|uvicorn" cli/ tools/` 零命中 |
| R8 | AIC `gate-runner.py` 产出单行 JSON（exit 0/1/2） | `python3 tools/gate-runner.py --help` |
| R9 | AIC `execution_id` 为确定性派生值（非实体，V1 明示不含 Execution entity） | `ai-system/tools/contract-eval.py:454-462` |
| R10 | AIC 工作流 16 份、CLI 命令 14 个 | `ls workflows/*.md \| grep -v README \| wc -l`；`ls cli/commands/*.md` |
| R11 | 本机 DSH CLI 版本 `0.2.1-rc.5` ≠ 研究对象 `0.2.2-rc.1` | `~/.nvm/.../dsh/package.json` |
| R12 | AIC 报告体系规则：`analysis-<日期>-<主题>/` 目录，无 P 编号 | `ai-system/reports/README.md:35`；门禁 `tools/checks/reports_scope.py:29` |
| R13 | 最高提案编号为 P113 | `ai-system/reports/PROPOSALS.md:31` |

### 14.4 AIC 现状（P79 / P102 / P103）

| # | 主张 | 证据 |
|---|---|---|
| A1 | P79 Status = Implemented；V1 于 2026-10-01 FROZEN | `reports/proposals/P79-CONTRACT-EVALUATOR-V1.md:5`；`reports/PROPOSALS.md:131` |
| A2 | P102 Status = **Approved**（未实施完成）；`gate-invoke.py` 已提交但无 `runs/` 目录 | `reports/proposals/P102-AIC-TRUSTED-EVENT-COLLECTION.md:5`；`git ls-files tools/gate-invoke.py` 命中、`ls runs` 不存在 |
| A3 | P103 Status = Implemented，契约为 `ai-notify <event> [project] [summary]` | `reports/proposals/P103-AI-NOTIFY-CROSS-PLATFORM.md:5`；`tools/ai-notify/README.md` |
| A4 | 两套 Task ID 形态（`T-NNN` / `<n>.<m>`） | `reports/PROPOSALS.md` P79 附节 |

### 14.5 U1 追加调查证据（2026-11-06 追加，见 §10.8）

| # | 主张 | 证据 |
|---|---|---|
| E33 | `findWorkspaceRoot` 判据 = 目录含 `tsconfig.host.json` + `packages/`，**不含归属校验** | `packages/typert/generator/src/workspace.ts:186-194` |
| E34 | 生成器公开程序化入口（`WorkspaceTypertGenerator` / `findWorkspaceRoot` / `writePackageArtifacts`） | `packages/typert/generator/src/index.ts:8-17` |
| E35 | tsdown 插件面 `exports["./tsdown"]`，`mode: 'package' \| 'workspace'` | `packages/typert/generator/package.json` exports；`tsdown-plugin.ts:43-49,116-152` |
| E36 | face tsconfig 名可覆盖（`hostConfig ?? 'tsconfig.host.json'` / `clientConfig ?? 'tsconfig.client.json'`） | `packages/typert/generator/src/analyzer.ts:344-345` |
| E37 | `dsh.client` + `exports["./client"]` 即入浏览器模块表，**无同仓要求** | `docs/subsystems/client-modules.md:94` |
| E38 | 生成器 npm 元数据：`publishConfig.access = public`、依赖 `typescript ^6.0.3` | `packages/typert/generator/package.json` |
| R14 | 仓外目录形状被判据接受（等价实现实测，本机无 tsx 故未跑真生成） | ⚠️ **该探针 `temp/u1-probe/` 已销毁**（见 `config/maintenance.yaml` 记录）→ **不可复现**；结论仅据等价谓词复现。§16.8 更正：原标【实测】未注明，应降为【推论】 |
| R15 | **反向信号**：官方第三方插件文档对 Remote/typert/浏览器半零命中 | `grep -rn "remote\|Typert\|dsh.client" docs/user/develop/**` → 0 命中 |
| R16 | 本机无 TypeScript、浅克隆无 `node_modules`、npm 缓存 EROFS → 端到端生成**未实测** | `npm view` 报 `EROFS`；`node_modules` 不存在 |

### 14.6 身份模型修订证据（2026-11-07 二次 Check，支撑 §9.5 / §12.2.1 / §13.2）

**本轮修订时逐项重新打开核实**（DSH 克隆 `temp/dsh-audit-src`，commit `fcc0ad46`，与 §14.1 一致）：

| # | 主张 | 证据 | 等级 |
|---|---|---|---|
| E39 | `AccountUserId` 为 branded 外部账号身份类型 | `packages/credentials/deepseek-account/src/types.ts:45` `export type AccountUserId = Branded<'AccountUserId'>` | 【源码事实】 |
| E40 | 存在完整 sign-in 流程 | 同包 `src/types.ts:16,25,38`（`SignInAttemptId` / `SignInAttemptView` / `AccountView`） | 【源码事实】 |
| E41 | sign-in 有显式入口与来源区分 | 同包 `src/index.ts:75` `abstract startSignIn(client, callbackOrigin, loginSource: 'web' \| 'desktop')` ；`:72` loginSource 注释；`:114` "Read existing login identity" | 【源码事实】 |
| E42 | LiveShare 注册 `share-viewer` principal 角色策略 | `packages/experimental/liveshare/src/host/share-host.ts:290` `scope.remoteAccess.registerPolicy('share-viewer', createViewerAccessPolicy(accessFacts))` | 【源码事实】 |
| E43 | LiveShare 为 opt-in，**默认 Web profile 不含** | `packages/experimental/liveshare/README.md:12`「The default Web profile excludes it」；`docs/subsystems/liveshare.md:13`「stays out of the plugin manager's lists until a profile enables it」 | 【文档声明】 |
| E44 | 查看者请求以**查看者自己的 Peer** 派发、受 grant 约束 | `docs/subsystems/liveshare.md:5` | 【文档声明】 |
| E45 | Browser Trust 原文及其**准确适用范围**（仅指该检查） | `packages/client/connection/README.md:47`「**These checks** defend DNS rebinding and cross-site browser requests; they never establish identity.」→ "These checks" 的先行词为该段所述 Host/Origin 检查 | 【源码事实】 |
| E46 | 本机用户模型：loopback 约束 + 不支持非 loopback 监听 | `packages/client/connection/README.md:47`（`Host` 必须 loopback / 等于 listener bind IP / 匹配 `trustedHosts`；`dsh web --host 0.0.0.0` is unsupported） | 【源码事实】 |
| E47 | 浏览器会话认证机制（launch token → 签名 Cookie） | `packages/client/connection/README.md:41` | 【源码事实】 |
| E48 | `remote-access` 为**非 owner Peer** 的方法级访问控制（owner/非 owner 两类主体） | `packages/api/remote-access/README.md:2,27,33` | 【源码事实】 |

**未穷举声明**：本次修订**未**逐行穷举 DSH 全部包以确认「是否存在其他身份机制」，故 §9.5.2 表述为「**当前证据不支持**本机多用户模型」，**不是**「绝对不存在」。

---

## 15. 更正记录（2026-11-06 追加，**不修改上文原文**）

> 本节的目的是**留下可追溯的更正**，而非静默改写。上文对应位置**保留原样**，读者应以本节为准。

### 15.1 更正 C3：「DSH 无用户级身份」表述过强

> **2026-11-07 状态更新**：本节所指的过强表述**已按统一口径就地重写**（不再只是「加锚点保留原文」）—— 见 §9.5（已重写为三轴分析）、§1/C3、§12.1 F8、§12.2.1、§13.2/C3，证据补录于 §14.6。本节保留以记录更正缘由。

**原文位置**：§1/C3（当时第 45 行）、§9.5（当时第 605 行「DSH 根本不存在用户身份」）、§12.1 F8（当时第 846 行）。

**问题**：该表述**超出了所引证据的范围**。所引原文（`packages/client/connection/README.md:47`）为：

> 「**These checks** defend DNS rebinding and cross-site browser requests; they never establish identity.」

其中 "These checks" **仅指 Host/Origin 信任检查那一步**，**不等于**「DSH 整体不存在身份概念」。把前者当后者使用，是**引文超范围**。

**反证（复核后取得）**：

| 证据 | 位置 | 含义 |
|---|---|---|
| 存在外部账号身份 | `packages/credentials/deepseek-account/src/types.ts:45` `export type AccountUserId = Branded<'AccountUserId'>`；同文件 `:38` `AccountView` | DSH 有**DeepSeek 服务商账号**登录身份轴（含 PKCE/sign-in 流程） |
| 存在查看者身份轴 | `packages/experimental/liveshare/src/host/share-host.ts:290` `registerPolicy('share-viewer', …)` | 有**非 owner 的 share-viewer principal** 与角色策略（opt-in，默认不启用） |
| `remote-access` 的定位 | `packages/api/remote-access/README.md:2` | 明言是「**non-owner Peer** 的方法级访问控制……业务包定义 roles」——即存在**所有者 / 非所有者**两类主体 |

**更正后的准确表述应为**：

- ✅ **仍成立**：DSH 的**浏览器信任链**不建立身份；**owner 与本地进程主视为同一人**（单 launch token、`isLoopback`、不支持 `dsh web --host 0.0.0.0`）。故**不能**从 DSH 推导「这台机器上的哪个人」。
- ❌ **原表述过强**：不应说「DSH 没有用户身份」。准确说法是：DSH 存在**外部账号轴**（DeepSeek 账号，**非 DSH 本地用户**）与**查看者轴**（liveshare，opt-in），但**都不是本机多用户模型**。
- **对 AIC 的实操含义不变（反而更强）**：不得把 `AccountUserId` 当作 AIC 用户身份 —— 它是服务商账号，不是 AIC 治理主体；liveshare 默认不启用。

**影响范围**：C3 是判定 CONDITIONAL PASS 的三项前置条件之一。**结论本身（CONDITIONAL PASS）不变**，但 C3 的**理由表述需按本节更正**。

### 15.2 更正说明：为何未在上文就地修改

按本仓惯例（「改写历史是错的」这一裁定见 `reports/proposals/P79-*.md` 各附节；⚠️ §16.10 更正：原误归给 P88，P88 零命中该裁定。另 `reports/P69-*.md` 作为历史记录保持原样），**不就地改写已有结论**，改以本节追加。**独立审查方应以 §15.1 为准**；若审查要求就地修订以避免读者误读，请授权后执行。

---

**研究性质声明**：本报告全程只读。未修改 DSH 源码、未 Fork、未修改 AIC Runtime / 工作流 / 技能 / 治理契约、未创建插件、未创建提案、未提交、未推送。

---

---

## 16. 独立审查结果与更正（2026-11-06，**以 §15/§16 为准**）

独立审查会话（未参与本报告撰写）复核「一致性与证据范围」，判定 **需修订**（非「不可采信」）：
`reports/assessments/ANALYSIS-EVIDENCE-REVIEW-RESULT-2026-11-06.md`

**共 21 条「报告 vs 证据不符」**（高 4 / 中 6 / 低 11）。**架构层结论大体成立**（slot 行号抽验 10/10 逐字命中；C2 机制链完整；跨 Session 经审查方**另行核到实现层** `ui-session/src/client/index.ts:299,518,697-708`），问题集中于**引证与表述的忠实度**。

> **本文档上文凡标「⚠️ 已被 §16.x 更正」处，均以 §16 为准。**下文每一处更正，实现者已**独立复核确认**（非采信转述）。

### 16.1【高】`engines.dsh`「已被第三方采用」不成立，且原 §10.7 给出会失效的照抄范本

- **DSH 只读【顶层】`engines.dsh`**：`packages/boot/app-boot/src/plugin-compatibility.ts` 的 `unmetRequirements(fields, …)` 取 `fields.engines` 再判 `engines.dsh`；启动侧强制见 `profile.ts:699`。
- **仓内设计记录已否决嵌套方案**：`.agents/notes/implemented/architecture/2026-09-10-public-package-manifest.md:15`（运行期需求位于**顶层** `engines`）、`:25`（把 DSH 兼容性放到 `dsh.engines` 属 **Alternatives considered**，被否决，理由：顶层 `engines.dsh` 给作者一个位置）。
- **magpie 实测结构**：顶层 `engines` = `{"node": ">=20"}`（**无 dsh**）；范围写在**嵌套** `dsh.engines.dsh`（**DSH 不读**，全仓读取零命中）+ `peerDependencies["@deepseek-ai/dsh"]`。**它之所以仍受版本约束，靠的是 peer 回退分支，不是 `engines.dsh`。**
- **另 3 个第三方 bundle 均无任何 `engines.dsh`**（2 个连 dsh peer 都没有）。
- **影响**：版本闸的强制力**成立**，但「已被第三方采用」在**被强制的顶层位置上并未发生**；照原 §10.7 照抄将得到**不生效的版本闸** → 会传导为**实施错误**。**已就地更正 §1、§3.5、§10.7。**

### 16.2 / 16.3【中】计数错误

| 项 | 原写 | 实际 | 复核方式 |
|---|---|---|---|
| 第三方 bundle 数 | 5 | **4**（第 5 项为官方 `@deepseek-ai/*`） | profile `bundles` 过滤 `@deepseek-ai/` |
| `dsh-ui-zoom` 行数 | 270 | **273**（12+258+3） | 同句自列 12/258/3 |
| `slot-catalog.ts` 条目 | 271 | **112** 个 slot key（271 = `grep -c "name:"`，误把 `registerOptions[].name` 计入） | `grep -c "^    key: "` |
| `API_REMOTE_FORWARDED_EVENTS` | 33 | **31** | 数组内 `{ event:` 计数 |

### 16.4【高】引文脱钩（所引文件中不存在该文）

§6.3 / §12.1 F15 原引 `ai-system/tools/contract-eval.py:454-462` 支撑「不承担运行级身份认证」「不替代 Session 或 Task 身份」。该处实为 `def execution_id` 的 docstring（内容为「Derived, not an entity … A real Execution entity … is explicitly out of V1」），**两句皆不在该文件中**（该文件 `grep "身份"` = 0）。

- 「不承担运行级身份认证」真实出处：`cli/services/machine_calls.py:200-201`（及 P102）。
- 「**不替代 Session 或 Task 身份**」：**全仓除本报告自身外零命中 → 无来源**，已删除。
- **结论仍成立**（`execution_id` 是确定性派生值、非实体，故不宜作关联键），但**最强引文无出处**。**已就地更正。**

### 16.5 / 16.6【中】行号与超范围

- **§5 矩阵行 9**：原写「182-183」，实际为 `slot-catalog.ts:176`（`conversation.approval.detail`）与 `:1818`（`conversation.plan-review.actions`）。已更正。
- **§1「UI 扩展点全部存在」超范围**：已建立的仅是「**候选扩展点存在**」。11 项中 **9 项**矩阵自标「需自定义 Host API」，而 §11.4 规定原型**绕开 Remote** → 应写「需求**可实现性未验证**」。已更正。

### 16.7【高】C3 更正不完整 + C1 等级自相矛盾

- **C3**：§15.1 已确认引文超范围，但 **§13.2 的 C3 接受条款仍用被否定的强表述**（「接受『DSH 不提供用户身份』」），且 §1/§9.5/§12.1 F8 三处**无行内锚点** → 只读单节会采信过强表述。**已就地更正 §13.2 + 四处加锚点。**
  - **2026-11-07 补充**：加锚点后**仍不足以**传递准确结论（锚点不改变正文的过强表述）。故本轮已**就地重写正文**：§9.5 → 三轴分析、§1/C3 与 §12.1 F8 与 §13.2 改写、§12.2.1 新增身份轴澄清、§14.6 补证据。**见 §9.5 节首声明。**
- **C1（审查方发现、实现者未自查到）**：**§10.6 未随 §10.8 同步**，仍写「⚠️ 未确认 /【未验证】」，而 §1/§12.1/§12.2/§13.2 已升级为「机制可行、端到端未实测、无官方背书」→ **同一文档内 C1 存在两个互斥等级**。**已就地同步 §10.6。**

### 16.8【中】R14 探针已销毁却标【实测】

`temp/u1-probe/` 已清理（`config/maintenance.yaml` 有记录），报告仍标【实测】且未注明 → **不可复现**。已降级并注明。

### 16.9【中】证据等级越级（F-08，未逐条就地修）

82 处【源码事实】中约 **30 处**引的是 `docs/` 或 `README.md`（文档而非源码），且**同类来源在报告内被同时用于两个等级**（例：`docs/api-gateway.md:60` 标【文档声明】，`docs/subsystems/slots.md:21-27` 标【源码事实】）。

**处置**：这属**系统性标注口径问题**，逐条就地改写会大面积扰动且收益有限。**在此声明**：本报告【源码事实】=「DSH 仓库内可查的文本（含 `docs/` 与包 README）」，【实测】=「本次运行取得」。**二者均为仓库内一手材料，非外部转述**；但读者不应把该等级理解为「均已核对到 `.ts` 源码」。**建议后续如需精确定级，另立议题统一口径。**

### 16.10 其余低severity（F-10…F-14、F-19）

含：`PROPOSALS.md:131` 越界（该文件 128 行）；`T-NNN` 真实出处为 `P79-…:247`；引用的维护报告文件名不存在；§15.2 把「改写历史是错的」归给 P88 但 P88 零命中该裁定；5 处引 `docs/AGENTS.md` 而包分组表实际在**根** `AGENTS.md`。**均已记录，未逐条就地修**（不影响结论，但读者不应据其追溯）。

### 16.11 审查未覆盖（**不得读作已通过**）

1. **端到端 typert 生成**：本机无 TypeScript（`tsc` 不在 PATH）、克隆无 `node_modules` → C1 的「机制可行」**只核到静态谓词与导出面**，未确认可真跑。
2. **`0.2.2-rc.1` 运行时行为**：仅静态阅读，**未运行该 commit**。
3. **4 个 bundle 是否真的激活**：审查方只读 `package.json`，**未检查运行中 DSH 进程** → 报告标【实测】的这一步，其取证方式未获独立确认。
4. **4 个子代理失败**：无产物可查，仅据运行日志**同源自述**判为自洽，非独立佐证。
5. **AIC 提案完整语义**：只核对引用点，未通读。

### 16.12 结论

**本报告的架构层结论（CONDITIONAL PASS、C1/C2/C3）在独立审查下大体成立，但引证与表述的忠实度不合格。** 已就地更正 4 条高severity（16.1/16.4/16.7/16.9 声明）与多条中低项；**§9.5 与 §13.2 的接受条款现均按更正后表述**。读者凡见「⚠️」标记，一律以 §15/§16 为准。
