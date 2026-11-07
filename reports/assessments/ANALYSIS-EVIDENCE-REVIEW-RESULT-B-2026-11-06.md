# 独立审查结果 B —— 证据范围与内部一致性（独立审查会话 B）

| Field | Value |
|---|---|
| 类型 | 独立审查（assessments）。只读 + 独立取证；**未修改任何被审文件** |
| 日期 | 2026-11-06 |
| 被审对象 | `reports/analysis/analysis-2026-11-06-dsh-web-plugin-extension/DSH-WEB-PLUGIN-EXTENSION-FEASIBILITY-AUDIT.md` |
| 取证基线 | DSH 只读克隆 `temp/dsh-audit-src`，`git rev-parse HEAD` = `fcc0ad462172522aaf5c93a7b2e01f6b9f0b0159`、`version` = `0.2.2-rc.1`（与报告声明一致）；克隆 `git status --porcelain` **为空** |
| 本机安装 DSH | `@deepseek-ai/dsh` `0.2.1-rc.5`（与报告 §2.1 声明一致） |
| 审查方 | 独立审查会话 B（未参与报告撰写） |
| **结论** | **需修订**（与既有审查 A 同向；本报告另有 6 条 A 未单列的残留不符项与 2 项重大过程发现） |

> **命名说明**：任务指定的文件名 `ANALYSIS-EVIDENCE-REVIEW-RESULT-2026-11-06.md` 在我开始工作前已被**另一独立审查会话（下称「审查 A」）** 占用（mtime 19:38:12，46744 字节，367 行）。为不覆盖他人产物，本文件以 `-B` 后缀写入；`REVIEW` 关键字保留，`assessments` 命名门禁通过（已用 `reports_scope.py` 的 `CATEGORY_PATTERNS` 正则实测 `fullmatch` = PASS）。两份审查**同向**，本文件的独立价值在 §0 与 §4.1（过程发现）、§4 的 F-01/F-04/F-05/F-11（A 未单列的残留不符）。

---

## 0. 两次重大过程发现（先说，因为它改变解读方式）

### 0.1 被审报告在审查过程中被**就地修改**（未通知审查方）

- 我 **19:01:58** 首次读取报告时，文件为 **1045 行、14 节 + §15**，mtime 早于 19:02。
- 我 **19:39–19:41** 逐条取证时发现文件已变为 **1133 行**，新增 **`## 16. 独立审查结果与更正（2026-11-06）`**，mtime **19:41:47.859237949**，且 §16 首句即引用审查 A 的结论（`reports/assessments/ANALYSIS-EVIDENCE-REVIEW-RESULT-2026-11-06.md`）。
- **后果**：本审查的 R-1…R-8 判定，取证时点跨越了这次修改。为可追溯，我把「审查所见的 §16 版本」冻结为快照 `temp/rev-B2/SNAPSHOT-AS-REVIEWED-at-1941.md`（1133 行，与当前逐字节一致，`diff` 为空）。
- **这不是本次审查的指控，而是事实披露**：报告在本审查进行中吸收了审查 A 的结论并就地改写；因此**「任务给定的被审对象」实际是两个版本**。下文所有判定均标注取证版本。

### 0.2 §16 声称的「已就地更正」有 **6 处未落实**（见 §4 的 F-02…F-07）

§16.7 自称「§10.6 未随 §10.8 同步……**已就地同步 §10.6**」。§10.6 **确已同步**（当前 `:686` 已改为「⚠️ 机制可行、端到端未实测、无官方背书」）。**但同类问题在 §13.1 未被处理**（`:898`、`:899` 仍是旧表述），§9.2、§7.3 也是。即**更正动作只做了一部分，却在 §16 里表述为已完成**。

---

## 1. 任务 1：R-1…R-8 逐条判定

判定用语：**支撑充分 / 越级 / 超范围**。

### R-1｜独立插件路径「已被真实使用验证」——【实测】

**判定：超范围（轻度）**

- **报告原文**（§1 `:32`，当前版）：本机 profile「已并列装配 **4 个**非 `@deepseek-ai/*` 的 bundle」，并自标「⚠️ 本条已被 §16.2 更正（原写「5 个」）」。
- **实际证据**（我实际打开 `~/.dsh/profiles/web/package.json`）：`dsh.profile.bundles` 共 **11 项**；非 `@deepseek-ai/` 前缀者 **4 项**：`dsh-plugin`、`dsh-magpie-connect`、`dsh-deepseek-chat`、`dsh-ui-zoom`。另 5 项为 `@deepseek-ai/dsh-experimental-*`——**属官方同仓包**（实测 `packages/experimental/{terminal-bundle,ralph-bundle,plugin-market-bundle,inspector-profile,tool-worktree}/package.json` 的 `name` 均为 `@deepseek-ai/dsh-experimental-*`，`version` = `0.2.2-rc.1`）。**4 项数字正确**。
- **差在哪里**：① 计数已由 §16.2 更正，非存活缺陷；② **真正的超范围在版本轴**。该证据来自本机 `0.2.1-rc.5`，而研究对象是 `0.2.2-rc.1`。报告 §2.1（`:74`）**确实**做了声明：「凡引用本机实测（如真实插件装配）处已单独标注，其 DSH 版本为 `0.2.1-rc.5`」——但 §1 `:32` **本身不带版本标注**，只写「本机运行中的 DSH Web profile」。结论 1 的标题是「已被真实使用验证」，读者只读 Executive Summary 会把「被验证」的对象误认为研究对象。§13.1（`:898`）「真实第三方插件已在运行环境验证该路径」同样无版本限定。
- **建议措辞**：§1 `:32` 与 §13.1 `:898` 改为「**已被真实使用验证（在 `0.2.1-rc.5` 上；研究对象 `0.2.2-rc.1` 未运行）**」。

### R-2｜最小独立插件「270 行」——【实测】

**判定：超范围（轻度）＋ 算术与其自列清单矛盾**

- **报告原文**（§1 `:34`，当前版）：已改为「**273 行**（12+258+3；⚠️ 已被 §16.2 更正，原写 270）」。§3.8 `:207`、§11.7、F2 `:856`、R3 `:986` 均已同步为 273。
- **实际证据**（我实际 `wc -l` 两个目录）：
  - `projects/dsh-ui-zoom/`：`index.js` = **12**、`client.js` = **258**、`cordis.patch.yml` = **3** → 合计 **273**。
  - 另有 `package.json`(59)、`README.md`(69)、`README.zh.md`(67)、`LICENSE`(202)、`icon.svg`(6)、`locale/en.json`(6)、`locale/zh-CN.json`(6)。
- **差在哪里**：① 算术错误（12+258+3=273，非 270）已更正；② **「最小」的表述仍超范围**：§3.8 `:207` 标题是「最小独立插件包结构（**实测形态**）」，而 n=1 的单一样本不能建立「最小」。实测该包还含 `locale/`、`icon.svg`、两份 README——报告 §3.8 的目录树把 locale/icon 列为「(可选)」，却把它们从 273 的计数中排除，读者会以为「273 行就是全部产物」。
- **建议措辞**：§3.8 标题改「**一个**实测最小独立插件的包结构（n=1，未证明为最小）」；§11.7 的成本依据须补「该样本功能面（单行设置项 + 快捷键）远小于本原型的 Host 路由 + 面板 + 映射读写」。

### R-3｜`engines.dsh` 为**强制**版本闸——【文档声明 + 实测】

**判定：强制为「支撑充分」（我独立核到源码）；但报告原「已被第三方采用」为「越级」，且**当前 §3.5 残留一处**与 §16.1 更正矛盾**

- **报告原文**（§3.5 `:157`）：「**这是真实存在的强制闸门，非可选建议。**【文档声明 `docs/user/develop/basic/publish.md:66`】」
- **实际证据（强制为真，我核到实现层，非文档）**：
  - `packages/boot/app-boot/src/plugin-compatibility.ts:56-61`：`unmetRequirements` 取 **`fields.engines`**（顶层）再判 `engines.dsh`，不满足即返回 `{'engines.dsh': range}`；`:87-101` `evaluatePluginCompatibility` 返回 issue。
  - 启动侧强制：`packages/boot/app-boot/src/profile.ts:699-700` `const issue = evaluatePluginCompatibility(...); if (issue !== undefined && !issue.exempted) throw new Error(pluginCompatibilityWarning(issue))` —— **在 `bundles` 循环内 throw**。
  - 行级准入：`packages/boot/app-boot/src/compatibility-preflight.ts:105-106` 对**每个 Loader row**（含普通插件行）求值，不符则 `deny`（row.disabled = true）。故 §3.5/§10.4 的「强制」成立，且**覆盖面比报告说的更广**。
  - 报告 §3.6（`:161`）「`packages/*/*/package.json` 中无任何 `engines` 字段」——我实测 `grep -rn "engines" packages/*/*/package.json | wc -l` = **0**，**正确**。
- **差在哪里（越级，原版）**：§3.5 原「**实测正例（第三方采用）**」举 `dsh-magpie-connect` 的 `"dsh": { "engines": { "dsh": ... } }` 作为「第三方采用」证据。我实测该包 manifests：**顶层 `engines` = `{"node": ">=20"}`（无 dsh）**；范围实际写在**嵌套** `dsh.engines.dsh`。而 DSH **只读顶层** `fields.engines` → 该嵌套位置**不生效**。它仍受约束靠的是 `peerDependencies["@deepseek-ai/dsh"]` 回退分支。**该越级已被 §16.1 更正**（当前 `:163`、`:171` 有醒目 ⚠️ 块）。
- **残留缺陷（§3.5 内部自相矛盾，A 未列出）**：「校正 §3.5」只加在 `:163-171` 的「实测正例」处，但**同节 `:173` 的「约束」段仍是旧版**：
  > 「**约束**：`engines.dsh` 只对 **bundle**（组合包）生效；普通依赖包不激活层、也不受此闸门约束（但也不贡献插件）。【推论，据 §3.3 …】」
  - **实际证据**：`compatibility-preflight.ts:105` 对**非 bundle 的普通 Loader row** 同样调用 `evaluatePluginCompatibility` 并 `deny` —— 即**普通插件行也受 `engines.dsh` 约束**。
  - **差在哪里**：该【推论】**与源码相反**，且与 §16.1 的更正方向相反；§16.1 只声明更正 §1/§3.5/§10.7，**实际 §3.5 只改了一半**。
- **建议措辞**：`:173` 改为「`engines.dsh` 对**每个 Loader row**（bundle 与其 patch 引入的插件行）均生效（`compatibility-preflight.ts:105`）；未声明 `dsh.bundle` 的普通依赖包因不进入 Loader 而不受约束」。

### R-4｜11 项 UI 需求「全部命中」——【源码事实】

**判定：超范围（中度）**

- **报告原文**（§1 `:38`，当前版）已改为「AIC 需要的 UI **候选**扩展点均存在（⚠️ §16.6 更正：原写「全部存在」，实为「候选扩展点存在，**需求可实现性未验证**」）」。
- **实际证据**：§5 矩阵（`:400-410`）11 行，**逐列实测**「需自定义 Host API」列：`否（纯 UI）`、`否（宿主数据需 Remote 或 HTTP）`，其余 **9 行均为「是」**。即 **9/11 需求需要自建 Host 侧接口**，而 §11.4 又规定原型**刻意不使用 Remote API**。
- **差在哪里**：① 超范围原表述已被 §16.6 更正；② **残留**：§13.1（`:898`）仍有「**UI 扩展点全部存在**」这一被 §16.6 否定的表述未加锚点。
- **建议措辞**：§13.1 `:898` 改为「UI **候选**扩展点全部存在（可实现性未验证；其中 9 项需自建 Host API）」。

### R-5｜跨 Session 观测「成立」——【源码事实】

**判定：结论支撑充分（我独立核到实现层）；但报告的引证层级**越级**（类型定义 → 运行时行为）**

- **报告原文**（§1 `:40`）：「`useSessionStatus` 返回 `ReadonlyMap<SessionId, SessionStatus>`，且在 `every scope` 可用」。F5（`:859`）引证 `ui-session/src/client/index.ts:60-72`。
- **实际证据**：报告所引 `:60-72` **确为类型定义**：
  - `:70` `export type SessionStatusSnapshot = ReadonlyMap<SessionId, SessionStatus>`
  - `:72` `export type UseSessionStatus = SnapshotSelectorHook<SessionStatusSnapshot>`
  - `:157-162`（`:157` 起）是 `declare module '@deepseek-ai/dsh-client-ui-slots'` 的 **declaration merging**，把 `useSessionStatus` 放进 `GlobalStandardProps`。
  - 报告 §4.2.3 引的 `docs/subsystems/slots.md:105-116` 是**文档表格**。
  - **按报告自己的定义，这些最多支撑「类型存在」，不支撑「运行时可用」。**
- **但「运行时可用」本身为真（我另行核到实现层）**：
  - `:293` `private statusSnapshot: SessionStatusSnapshot = new Map()`
  - `:299-305` `readonly sessionStatus: HostObservable<SessionStatusSnapshot> = { getSnapshot: () => this.statusSnapshot, subscribe: ... }`
  - `:518-540` `reconcileStatus()` 遍历 `this.sessions.list.getSnapshot().ids`（**全量 Session**）
  - `:326-331` `ctx.effect(...)` 内 `sessions.list.subscribe(...)` + `ctx.remote.$on('api-session/status', ...)`
  - `:697-708` `ctx.slots.provideRoot({ hooks: { sessions: ..., sessionStatus: service.sessionStatus } })` → **root 作用域装配，印证「every scope」**
  - `ui-renderer/src/client/scoped-slots.tsx:520-546` `standardProps(...)` 在 `scope === 'root'` 时返回 root binding 的 props。
- **差在哪里**：**报告未出示上述任何一行实现证据**。它以「类型定义 + 文档表格」标【源码事实】并断言「**能力成立**」——这正是「用类型定义冒充运行时行为」的**越级**。结论侥幸为真，但**取证方式不支撑其标记等级**。
- **建议措辞**：F5 引证补 `ui-session/src/client/index.ts:293,299-305,518-540,697-708`，并把「能力成立」的依据从类型定义改为上述实现行。

### R-6｜**C2**：第三方插件**无法**自加 Host 事件——【源码事实】

**判定：机制链支撑充分；但**结论措辞「无法」遗漏了两条替代路径中的一条**（越级，轻度）**

- **报告原文**（§1 `:44`）：「第三方插件**无法**把自己的 Host 事件加入下发允许列表」，且称 `registerRemoteEvents` 只接受**唯一**一个源、由 DSH 自己的 `api-remotes` 装配安装。
- **实际证据（报告所述部分，逐项复核无误）**：
  - `packages/api/remotes/src/remote-events.ts:27-59`：`export const API_REMOTE_FORWARDED_EVENTS = [...] as const satisfies readonly TypertForwardableEventEntry[]` —— **源码内固定数组**，实测 **31 条**（报告原写 33，已被 §16.3 更正为 31）。
  - `packages/api/gateway/src/index.ts:346-358`：注释 `Register the sole application-selected forwarded-event source.`，`:356-358` `if (this.remoteEvents !== undefined) throw new Error('typert gateway: forwarded Remote event source is already registered')`。
  - 唯一调用点：`packages/api/remotes/src/index.ts:42-45`（`ctx.effect(() => ctx.typertGateway.registerRemoteEvents(remoteEventSource(ctx), { home: homedir() }), ...)`）。
- **差在哪里（越级点）**：报告说「**无法**」。但源码显示 `registerRemoteEvents` 是 `typertGateway` **服务上的公开方法**，而 `vendor/cordis/src/reflect.ts:247` 的 `ctx.get(name)` **可读任意已激活服务**（报告自己在 §4.1.7/§9.3 引用了这一点，标【源码事实】）。因此**机制上**第三方插件可 `ctx.get('typertGateway')` 并抢先在装配前调用 `registerRemoteEvents`——报告从未讨论这条路径，却在结论里用绝对词「无法」。报告 §9.3 已确立「无隔离」，却在 C2 里假定隔离。
  - 严格说：**抢先注册会与 DSH 自己的注册冲突**（后者 `throw`，导致 `api-remotes` 装配失败），故**「抢注」不是可用路径、而是破坏路径**；结论「不能**新增事件**」在**允许列表内容**这一层仍成立（数组是 `as const`，不改源码无法增项）。
- **建议措辞**：C2 改为「第三方插件**无法为自己的事件新增允许列表条目**（`API_REMOTE_FORWARDED_EVENTS` 是源码内 `as const` 数组）；`registerRemoteEvents` 亦仅接受唯一源且已被 `api-remotes` 占用。**注意**：因 Cordis 无隔离（§9.3），插件可 `ctx.get('typertGateway')` 并调用该方法，但那会与 DSH 自身注册冲突并使装配失败——**不构成可行扩展路径**」。

### R-7｜**C1**：「机制可行、端到端未实测」——源码 + 未验证

**判定：标注充分（表述已足够谨慎）；但 **R14 证据不可复现却被列为证据索引**（越级，已被 §16.8 承认）**

- **报告原文**（§10.8 `:710`）：「本节的追加调查把 C1 从「未验证」推进到「**机制可行、端到端未实测**」」；`:746` 明写「**实测（等价实现，因本机无 tsx 运行时）**」。
- **实际证据**：
  - `findWorkspaceRoot` 我逐行核对：`packages/typert/generator/src/workspace.ts:186-194`，判据为 `existsSync(join(current,'tsconfig.host.json')) && existsSync(join(current,'packages'))` —— **确不含归属校验**，报告引文与源码一致。
  - 生成器导出面：`packages/typert/generator/src/index.ts:14` `export { findWorkspaceRoot, WorkspaceTypertGenerator } from './workspace.ts'`；`:16` `writePackageArtifacts`。与报告 §10.8(b) 一致。
  - `packages/typert/generator/package.json`：`publishConfig.access = "public"`、依赖 `typescript ^6.0.3`——与 §10.8/E38 一致。
  - `docs/subsystems/client-modules.md:94` 原文「A package joins the table by declaring `dsh.client` … and exporting its built bundle at `exports["./client"]`」——与 §10.8(c) 一致，**无同仓要求**。
  - 「无官方背书」反向信号：`grep -rniE "remote|typert|dsh\.client|exports\[\"\./client\"\]" docs/user/develop/` → **0 命中**（实测），报告 R15 属实。
  - 「本机无 tsx / 无 node_modules」：实测 `temp/dsh-audit-src/node_modules` 不存在；`npx --no-install tsc --version` 报 `npm error code EROFS`（npm 缓存不可写）→ 报告 R16 属实。
- **差在哪里**：① 标注口径**充分**（「等价实现」「因本机无 tsx」写在正文，不是脚注）；② **越级点**：§14.5 的 `R14` 把 `temp/u1-probe/` 列为【实测】证据（`:1017`），而该探针**已销毁**——我实测 `temp/u1-probe/` 不存在，且 `ai-system/config/maintenance.yaml` 记录「探针 `temp/u1-probe/` 已清理」。**不可复现的证据不应以【实测】进入证据索引**。§16.8 已承认并将其降级为【推论】（当前 `:1017` 已加 ⚠️）。
- **建议措辞**：已由 §16.8 处理，**无需进一步修改**；建议同时删去 `R14` 的【实测】字样本体（当前正文已注明，但表格首列仍留「等价实现实测」）。

### R-8｜**C3**（见任务 2）

**判定：超范围（确认成立）**。详见 §2。

---

## 2. 任务 2：C3 更正是否充分

### 2.1 所引原文的实际范围 —— **报告的更正成立**

- **报告引文**：`packages/client/connection/README.md:47`「These checks defend DNS rebinding and cross-site browser requests; they never establish identity.」
- **我实际打开的上下文**（`:39` 是节标题 `## Browser authentication and request trust`；`:47` 该段起于「**Before authentication**, every request passes `src/api-request-trust.ts`. Its `Host` must be loopback, equal the listener's bind IP literal …, or match a `trustedHosts` entry …」）：
  - 「These checks」的**先行词在当前段落内唯一**——即 `src/api-request-trust.ts` 的 Host/Origin/sec-fetch-site 校验。
  - **`never establish identity` 的作用域仅到「该步校验不建立身份」。**
- **结论**：§15.1 判定该表述为「**引文超范围**」，**判定正确**。这一条我独立确认。

### 2.2 反证是否成立 —— **成立**

| 报告主张 | 我实际打开的位置 | 原文 | 判定 |
|---|---|---|---|
| 存在外部账号身份轴 | `packages/credentials/deepseek-account/src/types.ts:45` | `export type AccountUserId = Branded<'AccountUserId'>`（`:44` 注释「Platform account identifier supplied by the current-user endpoint」）；`:38` `export interface AccountView` | **成立** |
| 存在查看者身份轴 | `packages/experimental/liveshare/src/host/share-host.ts:290` | `scope.remoteAccess.registerPolicy('share-viewer', createViewerAccessPolicy(accessFacts))` | **成立** |
| 存在 owner / 非 owner 两类主体 | `packages/api/remote-access/README.md:2` | 「Decides which Remote methods a non-owner Peer may call … Business packages define roles …」 | **成立** |

- **补充核实**（报告未引，但增强其更正）：`packages/experimental/liveshare/README.md:12` 明写「The **default Web profile excludes it**」「This **opt-in** bundle adds owner sign-in …」→ 报告 §15.1 称 liveshare「opt-in，默认不启用」**属实**。
- **PKCE 说法**：§15.1 含义列称 DeepSeek 账号轴「含 PKCE/sign-in 流程」。我实测该表述**在 `deepseek-account` 包内确有其据**：`packages/credentials/deepseek-account/src/index.ts:37` docstring「@returns a snapshot without credentials or **PKCE** secrets」、同文件 `:15` `SignInAttemptId`、`:25` `SignInAttemptView`（实现细节在 `deepseek-account-platform`：`src/index.ts:562,584,626` 的 `code_challenge`/`code_verifier`）。**故不构成不符**（仅可建议位置列补 `index.ts:37` 使该短语有就地出处 —— 见 §4 F-14）。

### 2.3 §15.1 的更正表述是否准确且充分 —— **准确，但「充分」分两段：§15 充分，§13.1/§9.2/§7.3 不充分**

**准确**：§15.1 的更正表述（当前 `:1032`）「DSH 存在**外部账号轴**（DeepSeek 账号，**非 DSH 本地用户**）与**查看者轴**（liveshare，opt-in），但**都不是本机多用户模型**」——我核对上述三条反证，**该表述准确且恰到好处**。

**充分性 —— 未充分（残留 3 处（第 4 行 ✓ 为已更正，非残留））**：

| # | 位置（当前行号） | 原文 | 问题 |
|---|---|---|---|
| 1 | §9.2 `:580` | 「这是**Peer 级**（owner vs 非 owner）访问控制，**不是用户级授权，因为不存在用户身份**。」 | 尾部「因为不存在用户身份」正是 §15.1 判定为**过强**的表述，**无 ⚠️ 锚点** |
| 2 | §13.1 `:899` | 「C3（**无用户身份**）影响身份设计」 | 仍未加锚点（§16.7 只声称修了 §13.2 与「四处加锚点」，实际 §13.1 未覆盖） |
| 3 | §7.3 `:506` | 「P102 `execution_id` 仍是审计与下游关联用途，**不替代 Session/Task 身份**」 | 该短语**全仓零命中、无来源**（见 §4 F-04），且无锚点 |
| ✓ | §13.2 `:907` | C3 接受条款 | **已就地更正**（含「浏览器信任链不建立身份」+ ⚠️ 锚点）—— 非残留 |

**关于「上文保留原文、未就地改写」是否会误导只读 §9.5 的读者**：
- §9.5 `:601` 与 `:611` **已加醒目 ⚠️ 锚点**（「本条已被 §15.1 更正，以 §15.1 为准」），§1 `:45`、§12.1 F8 `:862` 也已加锚点。→ **这四个位置不构成误导**。
- **但 §9.2 `:580` 与 §13.1 `:899` 仍构成误导**：它们不在 §15.1 声明的「上文位置」（§15.1 `:1029` 只列 §1/C3、§9.5、§12.1 F8 三处），却复用同一被否定的判断。**只读 §9.2 的读者会采信「不存在用户身份」。**
- **§15.2 的「不就地改写」理由本身有一处误引**：§15.2（`:1055`）原把「改写历史是错的」归给 **P88**。我实测 `grep -rn "改写历史" reports/proposals/P88-*.md` = **0 命中**；该裁定实际在 `reports/proposals/P79-D2-INTEGRATION-REVIEW.md:446` 与 `P79-CONTRACT-EVALUATOR-V1.md:1592`。§16.10（`:1121`）已承认此点。

**C3 更正充分性结论**：**§15.1 的更正内容准确；但「充分」不成立——该过度表述仍在 §9.2 与 §13.1 生效且无锚点，且 §13.2 的更正只覆盖了接受条款本身。** 建议就地补锚点（最小改动），或把 §9.2/§13.1 纳入 §15.1 的「上文位置」清单。

---

## 3. 任务 3：一致性抽查

### A5｜§5 矩阵 Slot 名与行号 —— **抽验 8 项，8/8 逐字命中**

实际打开 `packages/extensions/cordis-client-runner/src/client/slot-catalog.ts`，逐行核对：

| Slot key | 报告所述行号 | 该行实际内容 | 判定 |
|---|---|---|---|
| `sidebar.panellist` | 4207 | `    key: 'sidebar.panellist',` | ✅ |
| `main` | 2592 | `    key: 'main',` | ✅ |
| `settings.general.item` | 3326 | `    key: 'settings.general.item',` | ✅ |
| `sidebar.right.pane.tab` | 4316 | `    key: 'sidebar.right.pane.tab',` | ✅ |
| `conversation.chat.node` | 431 | `    key: 'conversation.chat.node',` | ✅ |
| `conversation.session.header.actions` | 1962 | `    key: 'conversation.session.header.actions',` | ✅ |
| `conversation.chat.assistant-actions` | 219 | `    key: 'conversation.chat.assistant-actions',` | ✅ |
| `sidebar.settings` | 5155 | `    key: 'sidebar.settings',` | ✅ |

**但矩阵内另有一处行号错误**（§16.5 已承认）：`§5` 行 9 原写「`conversation.composer` 系（182-183: …）」。实测 `:182` 是 `conversation.approval.detail` 条目内的 `ownerProps: [`，**不是 slot key 行**；实际 key 行为 `:176`（`conversation.approval.detail`）与 `:1818`（`conversation.plan-review.actions`）。当前版已改为正确行号（`:408`）。

**另核 §5 表格的 kind/scope/「271 条目」**：
- 报告称目录为「**271 条目**」。**实测该文件 `CLIENT_SLOT_API` 数组含 112 个条目**（`grep -c "^    key: '"` = 112；`^  {$` = 112；`^  },$` = 112；数组开头 `export const CLIENT_SLOT_API: readonly ClientSlotEntry[] = [` 在 `:84`，共 5667 行）。
- **271 的来源已被 §16.3 说明**：`grep -c "name:"` = **271**（我实测确为 271，其中 `registerOptions[].name` 占 159 条）。**§16.3 的解释正确**，属「用另一维度的计数冒充条目数」。
- 报告 §5 引 `sidebar.panellist` 的 kind = `list`、scope = `root` —— 实测 `:4207-4209` 为 `kind: 'list'` / `scope: 'root'`，**一致**；`main` 实测 `kind: 'keyed'` / `scope: 'root'`，**一致**。

### A2｜C1 表述修订后是否全文同步 —— **未全文同步（残留 3 处（第 4 行 ✓ 为已更正，非残留））**

C1 由「疑似不适用 / 未确认」升级为「机制可行、端到端未实测、无官方背书」后，逐节核查：

| 位置 | 当前状态 | 判定 |
|---|---|---|
| §1 `:43` | 「C1｜Remote API 的代码生成对仓外插件「机制可行、但无官方背书」」+ §10.8 引用 | ✅ 已同步 |
| §10.6 `:686` | 「⚠️ **机制可行、端到端未实测、无官方背书**（⚠️ §16.7 更正…）」 | ✅ 已同步（§16.7 声称的动作确实完成） |
| §10.8 `:710` | 「把 C1 从「未验证」推进到「机制可行、端到端未实测」」 | ✅ |
| §12.1 F7 `:861` | 「机制可行、端到端未实测、无官方背书」 | ✅ |
| §12.2 U1 `:875` | 「机制可行、端到端未实测」 | ✅ |
| §13.2 C1 `:905` | 「机制可行、端到端未实测、无官方背书」 | ✅ |
| **§11.8 `:844`** | 「Remote API 与 typert 生成（**C1 未定前不碰**）」 | ❌ **残留旧表述**（C1 已「有定」，非「未定」） |
| **§13.1 `:899`** | 「C1（Remote 生成是否仓外可用）**未验证**」 | ❌ **残留旧等级**，与 §10.8/F7 的「机制可行、端到端未实测」互斥 |
| **§13.1 `:898`** | 「UI 扩展点**全部存在**」 | ❌ 与 §16.6 更正互斥 |

**结论**：§16.7 声称「已就地同步 §10.6」——**该单点已完成**；但**全文同步未完成**：§11.8、§13.1 仍持有与 §10.8/§16.7 互斥的旧等级。**即 C1 在文档内仍有互斥表述**，与 §16.7 所批评的问题同型（只是换了位置）。

---

## 4. 所有「报告 vs 证据不符」逐条清单

> 共列出 **19 条**（F-01…F-19；审查 A 自报 21 条 —— 该数字取自报告 §16 首段的转述，**我未逐条核对 A 的清单全文**，故非本审查的独立计数；本清单以「A 未单列」为重点）。**按严重度分层**：
>
> - **真正构成「报告 vs 证据不符」者 13 条**：F-01、F-02、F-03、F-04、F-05、F-06、F-07、F-08、F-09、F-10、F-11、F-12、F-13。
> - **良性/已闭合 5 条**（我复核后判**不构成不符**）：F-14（PKCE 有就地出处）、F-15（轻微不精确，非不符）、F-16/F-17（§16.3 已更正，我复核数字正确）、F-18（报告正确，我独立复核通过）。
> - **F-19**（R14 探针）已达 §16.8 承认与降级，**仅剩表格措辞**未清。
> - **F-15b 是我对上一稿自身错误的更正，不是报告缺陷。**
>
> 列入良性项与自我更正项，是为了让读者能判断**我挑出的哪些是真问题** —— 我不以凑数方式放大结论。

| # | 报告原文（位置） | 实际证据（我实际打开的位置） | 差在哪里 | 建议措辞 |
|---|---|---|---|---|
| F-01 | §3.5 `:173`「**约束**：`engines.dsh` **只对 bundle（组合包）生效**；普通依赖包不激活层、**也不受此闸门约束**（但也不贡献插件）。【推论】」 | ① `packages/boot/app-boot/src/compatibility-preflight.ts:101-106`：`denial()` 对**每个 Loader row**（`row.name`，**不筛 `dsh.bundle`**）取 manifest 后调 `evaluatePluginCompatibility`，不符即 `deny`（`row.disabled = true`）；`:185` 由 `prepareProfilePatches` 调用，`:384`/`:769` 在启动路径上。② 仓内**实证**：`packages/*/*/package.json` 中**未声明 `dsh.bundle` 但被 bundle patch 以 `name:` 插入为行**、且声明了 `@deepseek-ai/dsh*` peer 者 —— **127 个**（如 `@deepseek-ai/dsh-tool-workflow`、`@deepseek-ai/dsh-workflow-ptc`）。③ 安装侧同型：`packages/boot/plugin-manager/src/operations.ts:350-363` 对每个 `namedSpecs` 调 `evaluatePluginCompatibility`，非空即 `rejected(..., 'nothing was installed')` —— **同样不筛 `dsh.bundle`**。④ `packages/boot/app-boot/src/profile.ts:698` 注释反证：「A bundle is not a plugin row, **so row admission never reads its own** dsh requirements」= 行准入读的是**行自己的**需求，与 bundle 级检查是两条独立路径 | 「只对 bundle 生效」**不成立**：**只要一个包成为 Loader 行**（无论它自己是否声明 `dsh.bundle`，只要被某个 bundle/profile/`--patch` 的 patch 以 `name:` 插入），其 `engines.dsh` / `dsh*` peer 就会被行准入与安装前检读取。**准确表述**应为：「`dsh.bundle` 决定**是否被自动追加进 `bundles`**；而 `engines.dsh` 的强制力覆盖**每个 Loader 行**与**每次安装**，与是否声明 `dsh.bundle` 无关。仅有『装了但不激活任何层』的普通依赖包才不受约束（`publish.md:64`）」 |
| F-02 | **[残留]** §13.1 `:899`「C1（Remote 生成是否仓外可用）**未验证**」 | §10.8 `:710` / F7 `:861` / §13.2 `:905` 均已升级为「机制可行、端到端未实测、无官方背书」 | 同一文档内 C1 两个互斥等级（§16.7 只修了 §10.6） | 同步为「机制可行、端到端未实测、无官方背书」 |
| F-03 | **[残留]** §13.1 `:898`「UI 扩展点**全部存在**」 | §16.6 `:1102` 自称已改为「候选扩展点存在」；§1 `:38` 已改；§13.1 未改 | 被 §16.6 否定的表述仍在 §13.1 生效 | 「UI **候选**扩展点全部存在（可实现性未验证）」 |
| F-04 | **[残留]** §7.3 `:506`「P102 `execution_id` …… **不替代 Session/Task 身份**」 | 全仓 `grep -rn "不替代 Session"`：除报告自身与审查 A 文件外**零命中**；P102 `:245/:298` 只有「不承担运行级身份认证」 | **该短语无来源**（§16.4 已承认「全仓零命中、已删除」，但 §7.3 仍在用） | 删去「不替代 Session/Task 身份」，改引 `cli/services/machine_calls.py:200-201` |
| F-05 | **[残留]** §9.2 `:580`「不是用户级授权，**因为不存在用户身份**」 | `connection/README.md:47` 的 `never establish identity` 只覆盖 Host/Origin 校验一步；反证见 §15.1 | **同一被 §15.1 判定为过强的表述**，且无 ⚠️ 锚点 | 改为「因为该步校验不建立身份」，或加 §15.1 锚点 |
| F-06 | **[残留]** §11.8 `:844`「Remote API 与 typert 生成（**C1 未定前不碰**）」 | C1 的处置已在 §10.8/§13.2 确定（原型绕开） | C1 已「有定」，旧表述与升级后状态不符 | 「Remote API 与 typert 生成（C1 已定：原型绕开）」 |
| F-07 | **[残留]** §13.1 `:898`「真实第三方插件**已在运行环境验证**该路径」 | 本机 profile 为 `0.2.1-rc.5`；研究对象 `0.2.2-rc.1` | **版本轴超范围**（R-1）；§2.1 有全局声明，但此句无本地限定 | 补「（在 `0.2.1-rc.5` 上）」 |
| F-08 | **[残留]** §1 `:32`「本机运行中的 DSH Web profile 已并列装配 4 个……」 | 同上 | 同上 | 同上 |
| F-09 | **[残留]** §14.4 A1 `:1002` 引 `reports/PROPOSALS.md:131` | `PROPOSALS.md` 共 **128 行**；`:131` 不存在；`:31` 为 `P113-…` 行 | **引证越界**（§16.10 已承认但未就地修） | 改引 `reports/README.md` 中 P79 行 |
| F-10 | **[残留]** §1 `:14` 引维护报告 `maintenance/MAINTENANCE-2026-11-06-on-demand-dsh-web-plugin-audit.md` | 实际文件为 `reports/maintenance/MAINTENANCE-2026-11-06.md` | **文件名不存在**（§16.10 已承认未就地修） | 改为实际文件名 |
| F-11 | **[残留]** §4.1.5 `:296`、§9.4 `:597` 引「`docs/AGENTS.md` **包分组表**」（另 §4.1.1 `:255`、§10.1 `:641` 同源误引，见 F-12/F-13） | `docs/AGENTS.md` 是**文档写作标准**（首行 `# AGENTS.md — The documentation standard`），我实测 `grep -c "storage\|identity\|Packages" docs/AGENTS.md` = **0**；包分组表在**仓库根** `AGENTS.md` 的 `## Repository layout`（`storage/` 在 `:55`、`identity/` 在 `:58`）。**注**：§9.5 `:601` 的同一误引已由 §16 改写时移除，故现存**共 4 处**（`:255/:296/:597/:641`），非 §16.10 所称「5 处」 | **引错文件**（§16.10 已承认未就地修） | 改为根 `AGENTS.md:55,58` |
| F-12 | **[残留]** §10.1 `:649`「官方 `docs/AGENTS.md` 首句：『Public APIs are pre-stable…』」 | 该句在根 `AGENTS.md:7`；`docs/AGENTS.md` 首句为 `# AGENTS.md — The documentation standard` | 同上（引错文件 + 引错「首句」） | 改为根 `AGENTS.md:7` |
| F-13 | **[残留]** §4.1.1 `:251`「【源码事实 `docs/AGENTS.md`「Registrations are effects」】」 | 该行在根 `AGENTS.md:134`；`docs/AGENTS.md` 零命中 | 同上 | 改为根 `AGENTS.md:134` |
| F-14 | §15.1 反证表（`:1041`）「存在外部账号身份」行：位置列 `credentials/deepseek-account/src/types.ts:45`（`AccountUserId`）+「同文件 `:38` `AccountView`」，含义列写「DSH 有 DeepSeek 服务商账号登录身份轴（**含 PKCE/sign-in 流程**）」 | ① 位置列**准确**：`:45` 确为 `export type AccountUserId = Branded<'AccountUserId'>`，`:38` 确为 `export interface AccountView`。② 含义列的 PKCE 在 `deepseek-account` 包内**确有其据**：`packages/credentials/deepseek-account/src/index.ts:37` docstring「@returns a snapshot without credentials or **PKCE** secrets」，`:25` `SignInAttemptView`、`:15` `SignInAttemptId` —— 即该包**含 sign-in 流程与 PKCE 语义**（实现细节在 `deepseek-account-platform`）。③ 位置列未列 `index.ts`，但含义列是**轴级概述**而非逐行断言 | **不构成「报告 vs 证据不符」**。仅可建议位置列补 `deepseek-account/src/index.ts:37` 使「含 PKCE」有就地出处 —— **属可选优化，非缺陷** | （可选）位置列补 `src/index.ts:37` |
| F-15 | §3.6 `:161`「DSH 自己的 `packages/*/*/package.json` 中**无任何 `engines` 字段**（`grep` 零命中）—— **因为它们是同仓包，走 peer 依赖分支**」 | ① `grep -rn "engines" packages/*/*/package.json` = **0 命中** —— **主张属实，我复核通过**。② 解释句：我实测 `packages/*/*/package.json` 共 **370 个**，其中 **222 个（60%）** 声明了 `@deepseek-ai/dsh` 或 `@deepseek-ai/dsh-*` peer，**148 个（40%）两者皆无**；对后者该检查无事可做（`plugin-compatibility.ts:62` `if (!Object.hasOwn(fields,'peerDependencies')) return {}`） | **轻微不精确（非「不符」）**：「走 peer 依赖分支」是**多数情形**而非全部；40% 同仓包两者皆无。该句读作「普遍如此」会略高估该分支的覆盖面，但不影响 §3.5/§10.4 的任何结论 | （可选）「同仓包不声明 `engines`；其中约 60% 靠 `@deepseek-ai/dsh*` peer 分支受约束，其余 40% 两者皆无」 |
| F-15b | **（自我更正，非报告缺陷）** 我上一稿曾写「同仓包多数无 dsh peer」 | 实测 222/370 = **60% 有** | **我自己的表述有误，已删除**。列入以示：单一反例（`ui-sidebar`）不足以支撑「多数无」这类全量断言 —— 这正是本审查所批评的**超范围**模式，我不应重复 | — |
| F-16 | §5 表格（`:392`/`:396`）原称 Slot 目录「**271 条目**」 | 我实测 `packages/extensions/cordis-client-runner/src/client/slot-catalog.ts`：`export const CLIENT_SLOT_API: readonly ClientSlotEntry[]`（`:84`），条目 **112** 个（`^    key: '` = 112；`^  {$` = 112；`^  },$` = 112）；271 = `grep -c "name:"`（实测确为 271，其中 `registerOptions[].name` 占 159） | 量纲错（把 register option 名计入 slot 条目）。**§16.3 已更正且正文已改**（`:38`、`:396` 现均为 112）——**我复核更正后数字正确，此项已闭合**。仅建议 §14.2 `E8`（`:954`）补一句「112 个 key」以免索引层与正文不一致（E8 本身**未载数字，故非事实错误**） | §14.2 E8 补「（112 个 key）」 |
| F-17 | §4.1.4 `:290`、§8.1 `:518` 原称 `API_REMOTE_FORWARDED_EVENTS`「**33 条**」 | 我实测 `packages/api/remotes/src/remote-events.ts:27-59` 数组内 `{ event:` 条目 = **31**（`emit` 29 + `waterfall` 2），`grep -c "mode: '"` = 31 | 计数错 2。**§16.3 已更正且正文已改**（两处现均为 31 并带 ⚠️）——**复核通过，此项已闭合**。§14.2 `E16`（`:962`）**表述为「为源码内固定数组」、未载数字，故无残留错误** | 无需改 |
| F-18 | **[残留]** §12.1 F13 `:867`「AIC 无任何 HTTP/服务接口……`cli/`、`tools/` 零命中」【实测】 | 我实测 `grep -rlniE "http\.server\|HTTPServer\|FastAPI\|flask\|uvicorn" ai-system/cli ai-system/tools` **rc=1（零命中）** → **主张属实** | **无实质不符**（列入以说明我独立复核了该条） | 无需改 |
| F-19 | §14.5 `R14`（`:1017`）以 `temp/u1-probe/` 为【实测】证据 | 该目录**不存在**；`config/maintenance.yaml` 记录「探针 `temp/u1-probe/` 已清理」 | **不可复现的证据标【实测】**（§16.8 已承认并加 ⚠️） | 表格首列删「等价实现实测」字样 |

### 4.1 过程与格式问题

| # | 问题 | 证据 |
|---|---|---|
| P-01 | **报告在本审查进行中被就地修改**（新增 §16，1045 → 1133 行） | mtime `19:41:47.859237949`；§16 首句引用审查 A 的产物；我在 19:01 读到的版本为 1045 行、14 节 + §15 |
| P-02 | §16 自称「已就地更正 4 条高severity + 多条中低项」，但**至少 6 处未落实**（F-02…F-07） | 见 §4 清单 |
| P-03 | §16 标题「**以 §15/§16 为准**」与 §15 标题「**不修改上文原文**」并置，且 §16 **实际做了就地改写**——两节策略冲突，读者无法判断「以谁为准」 | §15 `:1023` vs §16 `:1065`；§16.1–§16.10 多处「已就地更正」 |
| P-04 | §15.1 的「上文位置」清单**不完整**：只列 §1/§9.5/F8，遗漏 §9.2 `:580` | `:1029` vs `:580` |
| P-05 | 任务指定的输出文件路径已被审查 A 占用 | `assessments/ANALYSIS-EVIDENCE-REVIEW-RESULT-2026-11-06.md` mtime 19:38:12 |

---

## 5. 结论：**需修订**

**理由（不判「不可采信」）**：

1. **架构层结论大体成立**（我独立复核）：
   - `engines.dsh` 的**强制力**为真，且我核到**实现层**（`profile.ts:699-700` throw；`compatibility-preflight.ts:105-106` 逐 row deny）——报告只引了文档，实际机制比它说的**更强**。
   - C2 的机制链**完整且逐项无误**（`remote-events.ts:27-59`、`gateway/src/index.ts:346-358`、`remotes/src/index.ts:42-45`）。
   - 跨 Session 观测**经我另行核到实现层**成立（`ui-session/src/client/index.ts:293,299-305,518-540,697-708`）。
   - slot 行号抽验 **8/8 逐字命中**；`sidebar.panellist`/`main` 的 kind/scope 与源码一致。
   - C1 的「机制可行、端到端未实测、无官方背书」**标注充分**，`findWorkspaceRoot` 引文与源码逐字一致。
   - C3 的**引文超范围判定正确**，三条反证**全部成立**。
2. **问题集中在引证忠实度与内部同步**，而非研究结论的可靠性。

**判「需修订」而非「确认」的理由**：

- **13 条报告 vs 证据不符**（F-01…F-13，另 F-19 为残留措辞），其中 §16 声称已修而**未落实者 6 条**（F-02…F-07）——包括**与源码相反**的 F-01（§3.5「普通包不受闸门约束」）。
- **C1 与 C3 在文档内仍各存互斥表述**（F-02/F-03 与 F-05），即 §16 所批评的「同一文档两个互斥等级」问题**并未消除，只是换了位置**。
- **两处影响实施决策**：F-01（若照 §3.5 理解，会误判「普通插件包不需要声明 `engines.dsh`」）+ §16.1 已点明的「照抄 `dsh-magpie-connect` 的嵌套写法会得到不生效的版本闸」。

**建议的最小修订动作**（按性价比排序）：

1. **F-02 / F-03 / F-06**（§13.1、§11.8）：同步为 §10.8 的等级 —— 一句话改动，消除 C1/C3 的跨节互斥。
2. **F-01**（§3.5 `:173`）：改为「对每个 Loader row 生效」——**与源码一致，且防实施错误**。
3. **F-05**（§9.2 `:580`）+ §15.1 的「上文位置」清单补 §9.2：加一个 ⚠️ 锚点。
4. **F-04**（§7.3 `:506`）：删去无来源短语。
5. **F-09…F-13**（引证越界/引错文件）：一次机械替换（`docs/AGENTS.md` → 根 `AGENTS.md:55,58,134,7`；`PROPOSALS.md:131` → 实际位置；维护报告文件名）。
6. **P-03**（§15/§16 策略冲突）：在 §16 首句明确「§16 取代 §15.2 的『不就地改写』策略」，避免读者困惑。

---

## 6. 我**无法核查**的部分（务请勿读作「已通过」）

1. **端到端 typert 生成真跑**：实测 `temp/dsh-audit-src/node_modules` 不存在；`npx --no-install tsc --version` → `npm error code EROFS`。故 C1 的「机制可行」我只能核到**静态谓词与导出面**（`workspace.ts:186-194`、`generator/src/index.ts:14,16` 与报告一致），**无法确认**生成器在仓外真跑成功。
2. **`u1-probe` 探针的原始输出**：目录已销毁（`config/maintenance.yaml` 有记录），我**无法**验证报告 §10.8(a) 引用的两行输出 `(a) foreign root resolved => …`、`(b) resolved => …`。
3. **`0.2.2-rc.1` 的运行时行为**：我只做静态阅读，**未运行**该 commit。所有「运行时可用」类主张（R-5）我核到的是**源码实现**，不是**实机运行**。
4. **4 个第三方 bundle 是否真的在运行中激活**：我只读了 `~/.dsh/profiles/web/package.json` 的 `bundles` 与 `dependencies` 清单。我**未**检查运行中的 DSH 进程（`ps aux | grep dsh` 无输出；`curl http://127.0.0.1:3080/` 返回 `401 dsh web authentication required`，需 URL 中的 launch token）。故「实际装配生效」这一步**未经我验证**（报告标【实测】）。
5. **`dsh-plugin` / `dsh-deepseek-chat` 的**源码**内容**：我只读了它们的 `package.json`（`dsh-plugin` 来自 `dshplugin/dsh-plugin-hub`，`dsh-deepseek-chat` 来自 `<user>/dsh-plugins`）。它们是否真的调用 DSH 契约，我**未审计**。
6. **§12.3「4 个子代理均未产出可用报告」**：无产物可查，我只能确认该自述在报告内**自洽**，**不能独立佐证**。
7. **AIC 提案（P79/P102/P103）的完整语义**：我只核对了被引点（如 `contract-eval.py:454-465`、`P102:245,298`、`machine_calls.py:200-201`），**未通读**提案全文；「无需改动 P79/P102/P103」这一结论我**无法**作独立判断。
8. **`dsh-ui-zoom` 的两个副本**：`projects/dsh-ui-zoom`（独立 git 仓，remote `<user>/dsh-ui-zoom`）与 `projects/dsh-plugins/dsh-ui-zoom`（`<user>/dsh-plugins` 的子目录）文件内容逐一致（`diff -rq` 仅差 `.git`/`.gitignore`）。报告 §14.3 R3 引 `projects/dsh-ui-zoom`，但 profile 的 `link:` 指向 `projects/dsh-plugins/dsh-ui-zoom`——我**无法判断**报告作者当时读的是哪一个（两者行数相同，故不影响 R-2 结论）。
9. **报告在本审查进行中被修改**：我冻结的快照（`temp/rev-B2/SNAPSHOT-AS-REVIEWED-at-1941.md`）与当前文件一致；但我**不能排除**在我 19:53 之后、交付之前又有新的修改。

---

## 附：本次审查实际执行的核验命令（供复核）

```sh
# 基线
git -C temp/dsh-audit-src rev-parse HEAD && git -C temp/dsh-audit-src status --porcelain
# R-1/R-2
cat ~/.dsh/profiles/web/package.json
wc -l projects/dsh-ui-zoom/{index.js,client.js,cordis.patch.yml}
find projects/dsh-ui-zoom -type f -not -path "*/.git/*" | while read f; do wc -l "$f"; done
# R-3
grep -rn "engines" packages/*/*/package.json | wc -l
sed -n '55,62p' packages/boot/app-boot/src/plugin-compatibility.ts
sed -n '699,700p' packages/boot/app-boot/src/profile.ts
sed -n '101,106p' packages/boot/app-boot/src/compatibility-preflight.ts
python3 -c "import json;print(json.load(open('$HOME/.dsh/profiles/web/node_modules/dsh-magpie-connect/package.json'))['engines'])"
# R-4
awk 'NR>=398&&NR<=410' <report> | grep -c '\*\*是\*\*'
# R-5
sed -n '60,72p;150,162p;293p;299,305p;518,540p;697,708p' packages/client/ui-session/src/client/index.ts
# R-6
sed -n '27,59p' packages/api/remotes/src/remote-events.ts
sed -n '346,358p' packages/api/gateway/src/index.ts
sed -n '42,45p' packages/api/remotes/src/index.ts
# R-7
sed -n '186,194p' packages/typert/generator/src/workspace.ts
sed -n '8,17p' packages/typert/generator/src/index.ts
ls temp/dsh-audit-src/node_modules            # 不存在
npx --no-install tsc --version                 # EROFS
ls temp/u1-probe                               # 不存在
grep -n "u1-probe" ai-system/config/maintenance.yaml
# C3
sed -n '39,50p' packages/client/connection/README.md
sed -n '36,50p' packages/credentials/deepseek-account/src/types.ts
sed -n '286,294p' packages/experimental/liveshare/src/host/share-host.ts
sed -n '1,5p' packages/api/remote-access/README.md
# A5
grep -n "^    key: '<slot>'," packages/extensions/cordis-client-runner/src/client/slot-catalog.ts
grep -c "^    key: " packages/extensions/cordis-client-runner/src/client/slot-catalog.ts   # 112
grep -c "name:" packages/extensions/cordis-client-runner/src/client/slot-catalog.ts        # 271
# 引证归属
grep -c "Registrations are effects\|Public APIs are pre-stable\|anonymous identity\|non-session storage" docs/AGENTS.md  # 0
grep -n "Registrations are effects\|Public APIs are pre-stable\|anonymous identity" AGENTS.md  # 134 / 7 / 58
wc -l ai-system/reports/PROPOSALS.md   # 128
```
