# 独立审查报告 — 审计报告一致性与证据范围检查（REVIEW RESULT）

| Field | Value |
|---|---|
| 类型 | 独立审查（assessments）。**只读 + 独立取证**，未修改任何被审文件 |
| 日期 | 2026-11-06 |
| 被审对象 | `reports/analysis/analysis-2026-11-06-dsh-web-plugin-extension/DSH-WEB-PLUGIN-EXTENSION-FEASIBILITY-AUDIT.md`（下称「报告」，行号均指该文件） |
| 配套 | `reports/maintenance/MAINTENANCE-2026-11-06.md`（下称「维护报告」） |
| 交接件 | `reports/assessments/ANALYSIS-EVIDENCE-REVIEW-PACKAGE-2026-11-06.md`（下称「交接件」） |
| 取证基线 | DSH 克隆 `temp/dsh-audit-src`，`git rev-parse HEAD` = `fcc0ad462172522aaf5c93a7b2e01f6b9f0b0159`（与报告声明一致）；AIC 仓库 `f942c7d11b601b7f8d144ce4273a2df9a17cb5e0` |
| 本机安装 DSH | `@deepseek-ai/dsh` `0.2.1-rc.5`（与报告 §2.1 声明一致） |
| 审查方 | 独立审查会话（非报告作者） |
| **结论** | **需修订** |

---

## 0. 审查方法与限制（先说清楚我做了什么）

**方法**：不重做 DSH 插件架构研究。对报告中**每一条可判定为「有/无、几/几、在/不在」的表述**，实际打开被引文件的被引行，比对「报告原文 → 实际证据 → 差在哪里」。

**统计口径**：报告共 82 处【源码事实】标记；其中 **30 处**的引证目标是 `docs/**.md` 或 `packages/**/README.md`（文档），而非可执行源码（详见 F-08）。

**本节必须前置的关键发现**（它决定了后续多条判定的性质）：报告所引的第三方插件样本 `dsh-magpie-connect` 0.4.1，其版本声明字段位置与 DSH 实际强制读取的字段位置**不是同一个**。详见 F-02。

**我无法核查的部分**见 §6，请勿把「未发现不符」读作「已证明为真」。

---

## 1. 任务一：一致性清单 A1–A10

| # | 检查项 | 结论 | 依据摘要 |
|---|---|---|---|
| A1 | 结论互洽 | **部分不互洽** | §10.6 与 §10.8 直接冲突（F-03）；§9.5/§12.1 与 §15.1 冲突（F-15）；§1 第 32 行与 F1/R1 计数矛盾（F-07） |
| A2 | 前置条件全文同步 | **未同步** | 维护日志自述同步了 §1/§12.1/§12.2/§13.2，**§10.6 未同步**（`logs/maintain-20261106-173000.md:52`） |
| A3 | 证据等级纪律 | **不满足** | 30/82 处文档被标【源码事实】（F-08）；2 处计数错误（F-04、F-05）；1 处算术自相矛盾（F-06） |
| A4 | 推断 vs 事实 | **局部不满足** | 存在**所引文件不含其内容**的引文（F-01，最严重）；§3.5 因果句未标【推论】（F-21）；§12.3 有不可验证的推论（F-16） |
| A5 | §5 矩阵 slot 行号 | **行号基本准确，但行 9 错、条目数错** | 抽验 10 项：`219/431/1962/2592/3326/4207/4316/5155` **全部逐字命中**；行 9 的「182-183」错误（F-12）；「271 条目」错误（F-05） |
| A6 | §4.2 扩展规则引文转述（`slots.md:220-227`） | **通过** | 逐条比对 `docs/subsystems/slots.md:222-227` 六条 bullet，转述忠实；§7.2 引 `slots.md:224` 亦逐字对应 |
| A7 | §6/§7 治理边界引用 | **结论正确，2 处引用位置错** | P79 `Implemented`（`P79-…:5` ✓）、P102 `Approved` + `gate-invoke.py` 已提交且无 `runs/` ✓、P103 契约 ✓；但 `PROPOSALS.md:131` 越界（F-10）、A4 引用目标错（F-11） |
| A8 | §10.8 U1 结论强度 | **标注如实** | 三处独立标注「端到端未实测」（报告 `:738`、`:859`、`:1003`）+ §13.2 `:889`；未读成已跑通 |
| A9 | §14 证据索引完整性 | **有悬空，有弱引证** | E32 无正文引用（F-19）；E8 含 `4775,4821` 两个不在 11 项需求内的 key；R8 引证命令不产出其主张的输出（F-18） |
| A10 | 与维护报告一致 | **基本一致，2 处瑕疵** | 门禁数字、P71 五计数、子代理声明一致；audit 引用的维护报告**文件名不存在**（F-13）；language-gate 数字在维护报告内部 `0.60` / `0.61` 两说 |

### A1 的展开（重要）

报告主结论 CONDITIONAL PASS 在 §1、§12、§13、§15 四处**方向一致**（均不构成 FAIL、均列 C1/C2/C3）。不互洽之处不在结论方向，而在**同一事实的强弱与计数**：

- §1 `:30` `:32`：「已被真实使用验证」「**5 个第三方 bundle**」 vs §12.1 F1 `:839`／§14.3 R1 `:968`：「**4 个**非 DSH 同仓 bundle」。我实测 `~/.dsh/profiles/web/package.json`：11 个 bundle，非 `@deepseek-ai/` 者恰为 **4 个**（`dsh-plugin`、`dsh-magpie-connect`、`dsh-deepseek-chat`、`dsh-ui-zoom`）。§1 所列第 5 项 `@deepseek-ai/dsh-experimental-*` 是**官方**包，且同句自称「与 `@deepseek-ai/*` 官方包共存」——自相矛盾。
- §1 `:40`：「一个 root 作用域插件可同时观测**所有** Session 的 running / pendingInteraction / completionUnread」 vs 正文 §5 行 6 `:401`：「`SessionStatus.running` 在基线/事件确立前为 `undefined`（不可假设 false）」。摘要省略了正文明确保留的限定。
- §1 `:36`：「三者（`dsh.bundle`／`dsh.client`／`engines.dsh`）**均在真实第三方包中被使用**【源码事实】+【实测】」——见 F-02，`engines.dsh` 一项不成立。

### A2 的展开

维护日志 `logs/maintain-20261106-173000.md:52` 自述：

> 新增 §10.8（U1 追加调查）+ §14.5（U1 证据）；同步 §1 Executive Summary C1 条、§12.1 F7（等级由「高（不确定）」下调为「中高（下行）」）、§12.2 U1、§13.2 C1 处置。

**§10.6 不在同步清单内**，且报告 §10.6 `:680` 至今仍写：

> \| Remote 代码生成是否支持仓外包（C1） \| ⚠️ **未确认** \| …仓外可行性【未验证】 \|

而 §1 `:43`、§12.1 F7 `:845`、§12.2 U1 `:859`、§13.2 C1 `:889` 均已升级为「机制可行、端到端未实测、无官方背书」。同一文档内 C1 存在**两个互斥等级**，且都标为结论。这是一个 1045 行文档中的第 10 节——读者按节查阅时命中旧结论的概率不低。

---

## 2. 任务二：证据范围专项 R-1…R-8（本次重点）

判定口径按交接件 §4：**支撑充分 / 越级 / 超范围**。

| # | 报告结论 | 判定 | 查证位置与理由 |
|---|---|---|---|
| R-1 | 独立插件路径已被真实使用验证 | **支撑充分（但 §1 计数与版本绑定有瑕疵）** | 事实成立：`~/.dsh/profiles/web/package.json` 的 `dsh.profile.bundles` 11 项，非官方 4 项，与 `dependencies` 的 `link:` / `0.4.1` / `^2.3.2` 一致；报告 §2.1 `:76` 已声明本机 `0.2.1-rc.5` ≠ 研究对象 `0.2.2-rc.1`。**瑕疵**：§1 `:32` 写「5 个第三方」（F-07）；且 §1 未就地绑定版本，读者只读摘要会把它当成对 `0.2.2-rc.1` 的验证 |
| R-2 | 最小独立插件 270 行 | **超范围（轻度）＋算术自相矛盾** | `projects/dsh-plugins/dsh-ui-zoom/{index.js,client.js,cordis.patch.yml}` = 12 / 258 / 3 行（`wc -l` 实测）。报告 §1 `:34` 同一句列举 12+258+3 却结论「270 行」，§3.8 `:214`、§11.7 `:816` 沿用 270 → **12+258+3=273**（270 是 12+258，把 `cordis.patch.yml` 漏算却又列出来）。另：以单个样本称「**最小**形态」不可由 n=1 建立（§3.8 标题即「最小独立插件包结构（实测形态）」） |
| R-3 | `engines.dsh` 为强制版本闸且已被第三方采用 | **越级（重在「已被第三方采用」）** | 见 F-02。「强制」为真（源码级已核实）；「已被第三方采用」在**被强制的字段位置上不成立** |
| R-4 | 11 项 UI 需求全部命中 | **超范围（中度）** | 见 F-09。已核实的是「每项存在**候选扩展点**」；「需求可实现」未被建立，且其中多项被报告自己标为需自定义 Host API（受未决 C1 影响） |
| R-5 | 跨 Session 观测成立 | **结论成立（我独立复核到实现层）；报告引证层级不足** | 报告引证 `ui-session/src/client/index.ts:60-70`、`:34,72,157-162` 均为**类型定义 / declaration merge**。我另行核到实现：`:299` `sessionStatus` observable、`:518` `reconcileStatus()` 遍历 `list.ids`、`:329` 订阅 `api-session/status`、`:697-708` `ctx.slots.provideRoot({hooks:{sessionStatus}})`。故「类型存在不足以支撑运行时可用」这一质疑**在本例中不成立**，但报告自身未出示这些行——按交接件定义属引证层级的越级 |
| R-6 | C2 第三方无法自加 Host 事件 | **支撑充分** | `packages/api/remotes/src/remote-events.ts:27-59` 固定数组；`packages/api/gateway/src/index.ts:347`（注释 "the sole application-selected forwarded-event source"）、`:352-358`（重复注册抛错）；唯一调用点 `packages/api/remotes/src/index.ts:43` ✓。报告把自注册 HTTP 路由定性为**绕行**而非「绕过」，措辞忠实。（残留低风险见 F-20） |
| R-7 | C1 机制可行、端到端未实测、无官方背书 | **标注充分；证据可复现性不足** | 标注在 `:738`、`:859`、`:889`、`:1003` 四处显式；`(a)` 明写「等价实现」。**但**：R14 的探针 `temp/u1-probe/` **已被清理**（`config/maintenance.yaml:65`「探针 `temp/u1-probe/` 已清理」；我实测该目录不存在），报告仍以它作为 `:1001` 的实测证据且未注明已销毁 → 该条不可复现。`findWorkspaceRoot` 本体我逐行核对无误（`packages/typert/generator/src/workspace.ts:186-194`） |
| R-8 | C3（已知问题） | **超范围（确认）** | 见 F-15。并请见 F-09/F-01：同类问题**不止一处** |

### R-3 的详细取证（本次最严重的实质发现）

**被强制的字段位置**——`packages/boot/app-boot/src/plugin-compatibility.ts:55-61`：

```ts
const engines = Object.hasOwn(fields, 'engines') ? objectOf(fields.engines, 'Plugin manifest engines') : {}
if (Object.hasOwn(engines, 'dsh')) {
  const range = engines.dsh
  ...
  return satisfies(runtimeVersion, range) ? {} : { 'engines.dsh': range }
}
```

即读取的是**顶层 `engines.dsh`**。启动期强制在 `packages/boot/app-boot/src/profile.ts:699`：

```ts
const issue = evaluatePluginCompatibility(bundleManifest, exemptions)
if (issue !== undefined && !issue.exempted) throw new Error(pluginCompatibilityWarning(issue))
```

官方对第三方文档亦然——`docs/user/develop/basic/publish.md:66`：

> Declare the DSH releases the bundle supports with an `engines.dsh` SemVer range … `"engines": { "dsh": ">=0.2.0 <0.3.0" }`

且仓内设计记录 `**.agents/notes/implemented/architecture/2026-09-10-public-package-manifest.md:15,25**` 明确：顶层 `engines`；并把「Put DSH compatibility under `dsh.engines`」列入 **Alternatives considered（已否决）**，理由正是「Top-level `engines.dsh` gives authors one location」。

**报告所引样本的实际字段**——`~/.dsh/profiles/web/node_modules/dsh-magpie-connect/package.json`：

```
top-level engines = { "node": ">=20" }          ← 无 dsh
dsh.engines.dsh   = ">=0.2.0-rc.1 <0.2.1-0 || >=0.2.1-alpha.1 <0.3.0-0"   ← 嵌套
peerDependencies["@deepseek-ai/dsh"] = 同一范围   ← 生效路径在这
```

我穷举检索了仓内对**嵌套** `dsh.engines` 的任何读取（源码与构建产物）：**零命中**。因此：

1. magpie 的 `dsh.engines.dsh` **不被 DSH 读取**；
2. 其实际生效的版本闸来自 `peerDependencies` 回退分支（`plugin-compatibility.ts:62-74`）；
3. 报告 `:163-167` 把它列为「**实测正例（第三方采用）**」来支撑「`engines.dsh` 已被第三方采用」，**证据不支持该结论**；
4. 更实际的风险：报告 §10.7 `:686` 建议「参考真实第三方包 `dsh-magpie-connect` 的写法」并给出同一嵌套范围。若实施者照抄，将得到一个**不生效**的版本闸——这是一条可能导致实现错误的误导。

旁证（同一方向的第二个事实）：另外 3 个第三方 bundle 我逐个检查——`dsh-plugin`（顶层 `engines: {node}`，peer 仅 `@deepseek-ai/cordis`）、`dsh-deepseek-chat`（无 `engines.dsh`、无 `dsh` peer）、`dsh-ui-zoom`（同）——**四者中没有任何一个在被强制的字段位置声明过 `engines.dsh`**。故 §1 `:36`「三者均在真实第三方包中被使用」对 `engines.dsh` 一项为**不成立**。

（报告 §3.5 `:161` 的「实测反例」我复核为**正确**：`grep -rn "engines" packages/*/*/package.json` 零命中。）

---

## 3. 任务三：怀疑位置抽查 D1–D6

| # | 位置 | 抽查结果 |
|---|---|---|
| **D1** | §15 更正仅追加、上文未就地修订 | **问题确认，且更正不完整**。三条上文原文仍存（`:45`「DSH 无用户级身份」、`:605`「DSH 根本不存在用户身份」、`:846` F8「DSH 无用户级身份」）。§15 `:1009` 虽写「读者应以本节为准」，但位于 1045 行文档末尾。**更关键**：§13.2 的 C3 处置 `:891` 仍写「接受「**DSH 不提供用户身份**」」——这是要用户**显式接受**的前置条件，属更正后的准确表述应覆盖处，却未改，也未加指向 §15.1 的锚点。§15 的影响范围声明只提「C3 的**理由表述**需按本节更正」。 |
| **D2** | §1 措辞是否强于 §12/§13 | **是，3 处**。(a) §1 `:32`「5 个第三方」 > 正文 4 个（F-07）；(b) §1 `:40`「观测**所有** Session」无正文 `:401` 的 `running` 可能为 `undefined` 限定；(c) §1 `:34`「**最小**形态已被实证为 270 行」强于 §3.8 的样本描述。其余 §1 结论与 §12/§13 方向一致，未见系统性加强。 |
| **D3** | §5 矩阵「跨 Session」列标记口径 | **确认：无图例**。该列使用 `✅`、`✅ / session`、`session`、`⚠️ per-Session` 四种标记（`:396-406`），但表头 `:394` 与 §5.1 均未定义 `✅`/`⚠️` 的含义；§5.1 第 2 条 `:416` 只解释 `root`/`session-maybe`/`session` 三种 **scope**，未把「跨 Session 列」与 scope 的映射写出。读者需自行推断（如 `✅/session` 指「面板在 root、会话内展示为 session」）。建议补一行图例。 |
| **D4** | §11 是否隐含「已证明可行」 | **基本无问题**。§11 `:754` 前置声明「本审计不实现原型。以下仅为最小验证方案建议」；§11.5 `:796-803` 全为待观察步骤（「确认…」），非已完成陈述；§11.4 `:792` 明写刻意绕开 C1/C2。**唯一瑕疵**：§11.7 `:816` 以「实测同类插件 `dsh-ui-zoom` 为 270 行」作为新增代码量依据——该 270 本身有算术问题（F-06），且样本功能面远小于本原型（见 F-09）。 |
| **D5** | §14.3 R1–R16 中本次 vs 既往；R7/R8 可复现性 | **R7 可复现**：`grep -rln "http.server\|HTTPServer\|FastAPI\|flask\|uvicorn" cli/ tools/` → 0 命中（exit 1）；我另扩大检索（`socketserver`/`BaseHTTPRequestHandler`/`create_server`/端口绑定/`serve_forever`/`aiohttp`/`flask`…）仍 **0 命中**，F13 成立。**R8 可复现但引证命令不当**：所引 `python3 tools/gate-runner.py --help` 只打印用法（4 行，含契约行「stdout: 单行 Runner Result JSON；exit 0/1/2」），**不产出 JSON**；我改用真实执行（`gate-runner.py /nonexistent-request.json`）得到 `{"runner": "gate-runner", "decision": "error", …}` 单行 JSON + exit 2，主张本身成立。**R14 不可复现**（探针已清理，F-17）。其余（R2/R3/R5/R6/R9/R10/R11/R12/R13/R16）我均在磁盘上复核通过。 |
| **D6** | 4 个子代理声明与「全部结论来自第一手核查」是否自洽 | **自洽（且有独立日志佐证）**。`logs/maintain-20261106-173000.md:84`：「本轮曾并行派 4 个子代理（插件打包 / Host+Remote / Session 模型 / 安全身份），**四个均长时间无结论、被中断且未留下任何收尾消息**」——与 §12.3 `:871` 逐项对应。若 4 者确无产出，则结论只能来自主会话，逻辑成立。**但 §12.3 多推了一步**：「这反而**消除了**『二手转述未经核实』的风险」——从「未采信转述」到「消除了风险」不可由证伪性推出，且 4 个方向恰好覆盖报告最弱处（C1/C2/C3、U1/U3）。建议改为「未采信任何二手转述」。 |

---

## 4. 发现的「报告 vs 证据不符」逐条清单

> 格式：**报告原文 → 实际证据 → 差在哪里 → 建议措辞**。严重度分级：**高**＝可能改变读者行动或引入错误实现；**中**＝误导性表述/等级失实；**低**＝引用位置或措辞瑕疵。

### F-01【高】引文所引文件不包含该文

- **报告原文**（§6.3 `:466`）：`execution_id` 是 `sha256(project|change|task|phase)[:16]` 的**审计字段**，明确「**不承担运行级身份认证**」「**不替代 Session 或 Task 身份**」【实测 `ai-system/tools/contract-eval.py:454-462`】
- **同一段落亦见** §12.1 F15 `:853`：AIC 的 `execution_id` 明确不承担运行级身份 → 不能作关联键【实测】`contract-eval.py:454-462`
- **实际证据**：`ai-system/tools/contract-eval.py:454-465` 全文为 `def execution_id(project, change, task, phase):` 的 docstring，内容为「Derived, not an entity. / Deterministic for the same input … / It carries no timestamp by design … / A real Execution entity with state and migration is explicitly out of V1.」——**既无「不承担运行级身份认证」，也无「不替代 Session 或 Task 身份」**。该文件 `grep -c "身份"` = 0、`grep -c "identity"` = 0。
- **真实出处**：`「不承担运行级身份认证」` 出现在 `ai-system/cli/services/machine_calls.py:200-201` 与 `ai-system/reports/proposals/P102-AIC-TRUSTED-EVENT-COLLECTION.md:245`；`「不替代 Session 或 Task 身份」` 在 **整个 ai-system 仓库中，除本报告 `:466` 自身外零命中**（`grep -rl` 全仓检索；同目录的 `P93:138`「不替代 review」、`P109:141`「互不替代」为无关命中）。最接近的是 P102 `:298`「`execution_id` 仅作为审计记录字段及下游回查信息，不承担运行级身份认证」——注意该句**只否定了「运行级身份认证」，未提及「不替代 Session 或 Task 身份」**，后者是报告新增的主张。
- **差在哪里**：**引号内的引文与被引文件不符**；后一句是审查任务所依据的**前提（「不得用 execution_id 充作关联键」）最强的那条引文，却无来源**。这不是「引文超范围」，而是**引文与被引证据脱钩**。
- **建议措辞**：改为——`contract-eval.py:454-465` 说明 execution_id 是「Derived, not an entity」且「A real Execution entity … is explicitly out of V1」【实测】；「不承担运行级身份认证」出自 P102 `:245` / `cli/services/machine_calls.py:200-201`【实测】。据此，**本审计判定**：不得用 `execution_id` 充当 Session↔Task 关联键【推论】。

### F-02【高】`engines.dsh` 样本字段位置误读 → 「已被第三方采用」不成立，并给出会失效的照抄范本

- **报告原文**（§3.5 `:157,163-167`）：「**这是真实存在的强制闸门**…【文档声明 `publish.md:66`】」；「**实测正例（第三方采用）**：`dsh-magpie-connect` 0.4.1」并给出 `"dsh": { "engines": { "dsh": "…" } }`。§1 `:36`：「三者（`dsh.bundle`/`dsh.client`/`engines.dsh`）**均在真实第三方包中被使用**【源码事实】+【实测】」。§12.1 F3 `:841`：「`engines.dsh` 是真实的强制版本闸门，且已被第三方采用」。§10.7 `:686`：「参考真实第三方包 `dsh-magpie-connect` 的写法」。
- **实际证据**：DSH 读取的是**顶层** `engines.dsh`（`packages/boot/app-boot/src/plugin-compatibility.ts:56-60`；启动强制在 `profile.ts:699`；官方文档 `publish.md:66` 示例同为顶层；仓内设计记录 `2026-09-10-public-package-manifest.md:25` 把嵌套 `dsh.engines` 列为**已否决方案**）。而 magpie 的顶层 `engines` 只有 `{"node": ">=20"}`，其范围写在**嵌套** `dsh.engines.dsh`，另有 `peerDependencies["@deepseek-ai/dsh"]` 承载同一范围。仓内对嵌套字段的读取：**零命中**。另 3 个第三方 bundle 均**无任何** `engines.dsh`（其中 2 个连 `dsh` peer 都没有，即**完全不受版本闸约束**）。**跨版本复核**：本机运行中的 `0.2.1-rc.5` 构建产物（`@deepseek-ai/dsh-app-boot/lib/index.js` 的 `unmetRequirements`）同样是 `Object.hasOwn(fields, "engines")` → `Object.hasOwn(engines, "dsh")`，即**两个版本都只读顶层**——这不是研究对象 commit 的孤例。
- **差在哪里**：（1）「已被第三方采用」在本报告随后自己承认最关键的条件下（§3.5 `:169`：闸门只对 bundle 生效）**并未发生**——样本的声明位置 DSH 不读；（2）照 §10.7 的范本实现将得到**无强制效果的版本闸**，这是会传导到实施阶段的实质性误导；（3）§1 `:36`「三者均被使用」对第三项不成立。
- **建议措辞**：`engines.dsh` 的强制路径为**顶层** `engines.dsh`（源码 + 文档双证）；**本机 4 个第三方 bundle 中无一声明顶层 `engines.dsh`**——`dsh-magpie-connect` 声明在 `dsh.engines.dsh`，该位置 DSH 不读取，其实际约束来自 `@deepseek-ai/dsh` peer 回退分支【源码事实】。⇒ 该闸门**有强制力，但尚无第三方采用实例**；§10.7 的示例改为官方文档 `publish.md:66` 的顶层写法。

### F-03【高】§10.6 未随 §10.8 同步，同文档内 C1 两个互斥等级

- **报告原文**（§10.6 `:680`）：`| Remote 代码生成是否支持仓外包（C1） | ⚠️ **未确认** | …仓外可行性【未验证】 |`
- **实际证据**：§10.8 `:692-748` 与 §1 `:43`、F7 `:845`、U1 `:859`、§13.2 `:889` 均已给出「机制可行、端到端未实测、无官方背书」；维护日志 `:52` 自述的同步范围**不含 §10.6**。
- **差在哪里**：同一条前置条件在同一文档内存在两个等级；按节阅读的读者会得到已被 §10.8 取代的结论。属交接件 A2 要查的「前置条件未全文同步」。
- **建议措辞**：§10.6 该行改为「⚠️ **机制可行、端到端未实测（见 §10.8）**」，并删除「未确认／【未验证】」字样。

### F-04【中】转发事件允许列表条目数错误

- **报告原文**（§4.1.4 `:286`、§8.1 `:514`）：`API_REMOTE_FORWARDED_EVENTS`（**33 条**）【源码事实】
- **实际证据**：`packages/api/remotes/src/remote-events.ts:27-59`，逐项正则清点 **31 条**（`grep -c "event: '"` = 31；数组 31 行、无跨行续行）。旁证：本机 0.2.1-rc.5 同文件为 **28 条**——与「跨两个小版本有增删」相容，但都非 33。
- **差在哪里**：计数与源码不符（+2）。数字被标为【源码事实】，可被任何人一行 grep 推翻。
- **建议措辞**：把「33 条」改为「31 条」；或去数字化改为「一份固定条目清单（含 `mode: 'emit' | 'waterfall'` 与 `resources` 声明）」。

### F-05【中】slot-catalog 条目数错误（271 → 实为 112）

- **报告原文**（§1 `:38`、§5 `:392`）：`slot-catalog.ts`，**271 条目**
- **实际证据**：`packages/extensions/cordis-client-runner/src/client/slot-catalog.ts` 的 `CLIENT_SLOT_API` 数组（`:84` 起，至 `:5667` 的 `jscpd:ignore-end`）含 **112** 个 `key:` 条目（`grep -c "^    key: '"` = 112；`kind:` / `scope:` / `source:` / `replaceRisk:` 均为 112）。**271 恰好等于 `grep -c "name:"`**——即把「每个条目的 `registerOptions[].name` 行」一并计入了条目数（`name:` = 271）。
- **差在哪里**：把内部字段行数当作条目数，放大 2.4 倍；而该数字用于支撑「是各 key 的**穷举契约**」这一判断。
- **建议措辞**：改为「112 个 slot key 条目」（并注明该文件为生成物）。

### F-06【中】270 行与其自身列举的 12+258+3 不一致

- **报告原文**（§1 `:34`）：仅由 `index.js`（12 行）+ `client.js`（258 行）+ `cordis.patch.yml`（3 行）构成，即…**270 行**；§3.8 `:214`、§11.7 `:816` 沿用 270。
- **实际证据**：`wc -l` = 12 / 258 / 3，合计 **273**（270 = 12+258，漏了同一句列出的 `cordis.patch.yml`）。
- **差在哪里**：同句内自相矛盾；该数字被用作 §11.7 成本评估依据。
- **建议措辞**：统一为 273 行（或明确「插件代码 270 行 + patch 3 行」）。

### F-07【中】第三方 bundle 计数：摘要 5 个 vs 正文 4 个

- **报告原文**（§1 `:32`）：已并列装配 **5 个第三方 bundle**…：`dsh-plugin`、`dsh-magpie-connect`（npm 0.4.1）、`dsh-deepseek-chat`、`dsh-ui-zoom`（link）、`@deepseek-ai/dsh-experimental-*`
- **实际证据**：`~/.dsh/profiles/web/package.json` → bundles 共 11，非 `@deepseek-ai/` 者 **4 个**；§12.1 F1 `:839`、§14.3 R1 `:968` 均写 4。
- **差在哪里**：把官方包 `@deepseek-ai/dsh-experimental-*` 计入「第三方」，与同句「与 `@deepseek-ai/*` 官方包共存」矛盾，也与正文计数矛盾。
- **建议措辞**：统一为 4 个（删除 `@deepseek-ai/dsh-experimental-*`）。

### F-08【中】文档被系统性标为【源码事实】

- **报告原文**：报告自定义分级（`:20-24`）为「【源码事实】DSH 仓库源码可直接验证」／「【文档声明】DSH 官方文档明确写明的契约」。全文 82 处【源码事实】中，**27 处**引证 `docs/**.md`、**3 处**引证 `packages/**/README.md`，合计 **30 处**（例：`【源码事实 docs/subsystems/slots.md:21-27】`、`【源码事实 docs/subsystems/web-client.md:24-26】`、`【源码事实 docs/subsystems/sidebar-right.md:11,30,151】`…）。
- **实际证据**：**同一类证据在报告内被同时用于两个等级**。以 `docs/` 为例，标【源码事实】的 27 处与标【文档声明】的（如 `【文档声明 docs/api-gateway.md:60】`、`【文档声明 docs/cookbook/adding-a-remote-api.md:30-52】`、`【文档声明 docs/cordis-primer.md:9-11】`）并列存在——**差异不在证据来源**（都是 `docs/` 下的文档），报告也未说明区分标准。我无法确定这是有意分级还是标注漂移。
- **差在哪里**：按报告自己给出的定义，文档自述应属【文档声明】；把它们记作【源码事实】使 11 项 UI 命中、跨 Session、右侧栏边界等结论表面上获得「源码可验证」的等级。属交接件定义的**证据越级（文档声明充当源码事实）**。注意：其中部分内容（如 `packages/client/ui-*/README.md`）确实描述同仓实现，我抽查的转述**内容忠实**——问题在于**等级口径**而非真伪。
- **建议措辞**：建立一条口径并全文执行，例如「`docs/**.md`、`**/README.md` → 【文档声明】；`packages/**/*.ts`、生成物 → 【源码事实】」。若确要保留【源码事实】，需在分级表内为该用法加例外说明。

### F-09【中】「11 项需求全部命中」超出「扩展点存在」

- **报告原文**（§1 `:38`、§12.1 F4 `:842`）：「**AIC 需要的 UI 扩展点全部存在**。11 项需求逐项在…Slot 目录中**命中**」；F4 表述为「11 项 UI 需求**全部**在官方 Slot 目录中命中」。
- **实际证据**：我抽验矩阵 10 项的行号——`219`(assistant-actions)、`431`(chat.node)、`1962`(session.header.actions)、`2592`(main)、`3326`(settings.general.item)、`4207`(sidebar.panellist)、`4316`(sidebar.right.pane.tab)、`5155`(sidebar.settings) **全部逐字命中**，且 kind/scope 与矩阵描述一致（`main`=keyed/root、`sidebar.panellist`=list/root、`sidebar.right.pane.tab`=keyed/session）。**但**矩阵自身标注「需自定义 Host API = **是**」的有第 3、4、5、6、7、8、9、10、11 项共 **9 项**；§11.4 `:789` 又规定原型「刻意不使用 Remote」；§5 行 9 `:404` 自述「复用 DSH 已占用的 key = 替换其呈现，需谨慎」。
- **差在哪里**：已建立的是「每项存在**候选** slot」，未建立「该需求可实现」。尤其 #3「项目列表与项目详情」、#10「Gate/Evidence 结果」依赖 AIC 侧尚未存在的读取出口（报告 §12.1 F13：AIC 无任何 HTTP 服务），而这条依赖链正卡在未决的 C1 上。把「候选扩展点存在」写成「需求命中」，会让读者低估前置条件。
- **建议措辞**：改为「11 项需求**均存在候选扩展点**（slot key 已逐项核实存在）；其中 9 项需插件自建 Host 侧数据出口，其可行性受 C1/§11.4 约束，**需求可实现性未验证**」。

### F-10【低】`reports/PROPOSALS.md:131` 越界（文件仅 128 行）

- **报告原文**（§14.4 A1 `:986`）：`reports/proposals/P79-CONTRACT-EVALUATOR-V1.md:5`；`reports/PROPOSALS.md:131`
- **实际证据**：`reports/PROPOSALS.md` 共 **128** 行，`:131` 不存在；P79 的「V1 FROZEN 2026-10-01」记载在 `reports/README.md:131`（我逐字命中该行）。`P79-…md:5` 的 `Status: Implemented` ✓ 正确。
- **差在哪里**：文件名写错（README.md → PROPOSALS.md），行号对得上的是前者。
- **建议措辞**：`reports/README.md:131`。

### F-11【低】A4「两套 Task ID」引用目标错误

- **报告原文**（§14.4 A4 `:989`）：两套 Task ID 形态（`T-NNN` / `<n>.<m>`）→ `reports/PROPOSALS.md` P79 附节
- **实际证据**：`reports/PROPOSALS.md` 中 **`T-NNN` 零命中**，也无「附节」字样（该文件只有 `## 提案清单` 与 `## 当前遗留（未关闭）` 两节，共 128 行）。真实出处为 `reports/proposals/P79-CONTRACT-EVALUATOR-V1.md:247`（「Task Card 的 ID 形式 \| **两套**：`T-NNN.md` **116** 个 · `<n>.<m>.md` **18** 个」）与 `:467`，以及 `reports/README.md:131`。
- **差在哪里**：结论正确（我在 P79 正文核到），引证落到了不存在的目标上；同一节的 R13（`PROPOSALS.md:31` = P113）反而是对的，说明两处引用未统一。
- **建议措辞**：`reports/proposals/P79-CONTRACT-EVALUATOR-V1.md:247`。

### F-12【低】§5 矩阵行 9 的行号错误

- **报告原文**（§5 `:404`）：`conversation.composer` 系（**182-183**: `conversation.approval.detail`、`conversation.plan-review.actions`）
- **实际证据**：`conversation.approval.detail` 在 `:176`；`conversation.plan-review.actions` 在 `:1818`；`slot-catalog.ts:182-183` 实为 `ownerProps: [` 与一行字符串。二者相差 1642 行，且都不是「composer 系」（composer 相关 key 为 `conversation.composer`(763)/`.bar`(820)/`.dock`(863)）。
- **差在哪里**：行号错 + 归类错（这两个 key 属 approval / plan-review，非 composer）。
- **建议措辞**：`conversation.approval.detail`(176)、`conversation.plan-review.actions`(1818)；删除「composer 系」归类。

### F-13【低】引用的维护报告文件名不存在

- **报告原文**（表头 `:14`）：关联 → `maintenance/MAINTENANCE-2026-11-06-on-demand-dsh-web-plugin-audit.md`
- **实际证据**：`reports/maintenance/` 下当日文件为 `MAINTENANCE-2026-11-06.md`（无 `-on-demand-dsh-web-plugin-audit` 后缀）。
- **差在哪里**：悬空引用；报告正文多处结论的「配套件」指向一个打不开的路径。
- **建议措辞**：`maintenance/MAINTENANCE-2026-11-06.md`。

### F-14【低】§15.2 的「本仓惯例」归因错误

- **报告原文**（§15.2 `:1039`）：按本仓惯例（**P88 裁定**：改写历史是错的；`reports/P69-*.md` 作为历史记录保持原样），不就地改写…
- **实际证据**：`reports/proposals/P88-ISSUES-MECHANISM.md` 是 Issues 机制提案，全文 `grep "改写历史"` **零命中**。该表述的真实出处为 `reports/proposals/P79-D2-INTEGRATION-REVIEW.md:446`、`reports/proposals/P79-CONTRACT-EVALUATOR-V1.md:1592`、`reports/README.md:131`（均为 P79 相关）。`reports/P69-*.md` 存在于报告索引（`reports/README.md:131` 内有该引用）。
- **差在哪里**：把支撑「不就地修订」这一关键决策的惯例，归到了不含该裁定的提案上。因 §15.2 正是拒绝就地修订的理由书，归因错误会削弱该决定的正当性。
- **建议措辞**：改为「按 P79 相关记录的惯例（`P79-D2-INTEGRATION-REVIEW.md:446`／`P79-CONTRACT-EVALUATOR-V1.md:1592`：改写历史是错的）」。

### F-15【高】C3 引文超范围，且 §13.2 未随 §15.1 更正（D1）

- **报告原文**：§1 `:45`「**C3｜DSH 无用户级身份**」；§9.5 `:605`「DSH **根本不存在**用户身份」；§12.1 F8 `:846`「DSH 无用户级身份」；§13.2 `:891`「接受「**DSH 不提供用户身份**」」。
- **实际证据**：所引 `packages/client/connection/README.md:47` 原文——「These checks defend DNS rebinding and cross-site browser requests; they never establish identity.」，「These checks」指同句前文的 Host/Origin 信任检查。反证（我逐条复核均成立）：`packages/credentials/deepseek-account/src/types.ts:45` `export type AccountUserId = Branded<'AccountUserId'>`（同文件 `:38` `AccountView`）；`packages/experimental/liveshare/src/host/share-host.ts:290` `scope.remoteAccess.registerPolicy('share-viewer', …)`；`packages/api/remote-access/README.md:2` 自述「Method-level Remote access control for **non-owner** Peers」。
- **差在哪里**：**引文超范围**（已知问题 C3，我独立确认成立）。**另外**：（a）§9.5 `:601` 的支撑证据 `docs/AGENTS.md` 包分组表「identity/ 匿名身份」——该表实际在**仓库根** `AGENTS.md:58`，`docs/AGENTS.md` 是文档写作标准，无包分组表（见 F-19 同源问题）；（b）§15.1 更正了理由，但 §13.2 的 C3 **处置措辞仍是被否定的强表述**，且三个上文位置均无指向 §15.1 的行内锚点。
- **建议措辞**：§9.5/§12.1 F8 → 「DSH 的**浏览器信任链**不建立身份，owner 与本地进程主视为同一人；DSH 另有**外部账号轴**（`AccountUserId`，DeepSeek 服务商账号）与 **opt-in 查看者轴**（liveshare `share-viewer`），二者均**不构成本机多用户模型**（见 §15.1）」；§13.2 C3 → 「接受『DSH 不提供**本机 AIC 治理主体**身份』」；并在 §1/§9.5/§12.1/§13.2 四处各加一行「本条已按 §15.1 更正」。

### F-16【低】§12.3 的不可验证推论

- **报告原文**（`:871`）：「这反而**消除了**『二手转述未经核实』的风险，但**代价是覆盖面可能不全**」
- **实际证据**：`logs/maintain-20261106-173000.md:84` 印证「四个均未产出」，故「全部结论来自第一手核查」自洽；但「消除风险」是超出该证据的推论，且与后半句「覆盖面可能不全」并列时读者无从判断孰重。
- **建议措辞**：删去「消除了…风险」，改为「**未采信任何二手转述**；代价是覆盖面可能不全」。

### F-17【中】R14 的实测证据已被销毁且报告未注明

- **报告原文**（§10.8 `:712-718`、§14.5 R14 `:1001`）：【实测】在仓外临时目录 `temp/u1-probe/` 搭出该形状…`(a) foreign root resolved => …/temp/u1-probe`
- **实际证据**：该目录**不存在**（我实测 `ls` 失败；`config/maintenance.yaml:65` 记载「探针 `temp/u1-probe/` 已清理」）。
- **差在哪里**：标记为【实测】的证据不可复现，且报告未声明证据已销毁——按交接件「用推论充当实测」的定义，此处属**标注与实际可验证性不匹配**。`findWorkspaceRoot` 本体正确（我逐行比对 `workspace.ts:186-194`），故结论可能仍成立，但该「实测」目前只能降级为「等价实现推论」。
- **建议措辞**：在 §14.5 R14 加「（探针目录已按临时文件纪律清理，不可复现；结论依赖对 `workspace.ts:186-194` 的逐行等价复现）」，并把 §10.8 `:712-718` 的【实测】降为【推论（等价实现）】。

### F-18【低】R8 的引证命令不产出其主张的输出

- **报告原文**（§14.3 R8 `:975`）：AIC `gate-runner.py` 产出单行 JSON（exit 0/1/2）→ `python3 tools/gate-runner.py --help`
- **实际证据**：`--help` 输出 4 行**用法文本**（其中含契约自述「stdout: 单行 Runner Result JSON；exit 0/1/2」），不含 JSON。真实执行 `python3 tools/gate-runner.py /nonexistent-request.json` → `{"runner": "gate-runner", "decision": "error", "gates": [], "diagnostics": {...}}` 单行 + **exit 2**。
- **差在哪里**：主张为真，但引证的是一条**声明**（帮助文本）而非**运行结果**——正是「用文档声明充当实测」的形态。
- **建议措辞**：证据改为「`python3 tools/gate-runner.py <非法 request>` → 单行 JSON + exit 2（本次实测）」。

### F-19【低】索引悬空与错指 `docs/AGENTS.md`

- **报告原文**：（a）§14.2 E32 `:962`：`packages/client/ui-sidebar/package.json` 的 `dsh`/`exports` 结构 → 该文件全文（此条**无正文引用**）；（b）`:251`、`:292`、`:593`、`:601`、`:635` 五处引 `docs/AGENTS.md`；
- **实际证据**：（a）正文 §3.4/§5 引用的是 `packages/client/ui-sidebar/README.md:42-44`，未见引用 `ui-sidebar/package.json` 全文；（b）`docs/AGENTS.md` 是**文档写作规范**（标题即「AGENTS.md — The documentation standard」），**不含**包分组表；包分组表在仓库根 `AGENTS.md:55`（`storage/`）、`:58`（`identity/`）；「Public APIs are pre-stable; update every consumer.」在根 `AGENTS.md:7`，而非 `docs/AGENTS.md`「首句」（其真正的首句是「# AGENTS.md — The documentation standard」）。
- **差在哪里**：5 处指向同名但不同用途的文件；`docs/AGENTS.md` 与根 `AGENTS.md` 同名易混，此条错误使 §9.5 的唯一支撑证据链断裂。
- **建议措辞**：凡包分组表 / pre-stable 声明 → 改为根 `AGENTS.md:55,58`、`AGENTS.md:7`；删除或补正文引用的 E32。

### F-20【低】C2「硬边界」未考虑的时序路径

- **报告原文**（§4.1.4 `:288`、§10.6 `:679`）：第三方插件**无法**在不改 DSH 源码的情况下把自己的事件加入下发允许列表；❌ **不能**（须改 DSH 源码）
- **实际证据**：`API_REMOTE_FORWARDED_EVENTS` 是 `as const satisfies readonly …[]` 的**数组**（`remote-events.ts:27,59`），并非 `Object.freeze`；消费点在 `packages/api/remotes/src/index.ts:52` 一次性 `map` 建立监听，注册发生在 `:43`。理论上「在 api-remotes 装配前改写该数组」可扩张清单。
- **差在哪里**：报告把结论表述为**机制上的不可能**（❌ 不能），而证据只支持「**在 api-remotes 已注册之后**不能追加，且需改 DSH 源码或抢占装配时序」。属「引文/事实支撑到机制性否定」的轻微超范围；实用影响很小（需要篡改共享模块状态，属恶意路径，且报告 §9 已论证插件本就有全权限）。
- **建议措辞**：改为「使用 DSH 提供的注册入口无法追加（唯一注册点与固定清单均在 DSH 源码内）；改变清单需改 DSH 源码或干预其装配时序」。

### F-21【低】§3.5 因果句未标注推论

- **报告原文**（§3.5 `:161`）：「DSH 自己的 `packages/*/*/package.json` 中无任何 `engines` 字段…—— **因为**它们是同仓包，走 peer 依赖分支」
- **实际证据**：前半句实测**为真**（我复核 `grep` 零命中）；但「因为」给出的因果理由在源码中无直接声明，报告未标【推论】（同节 `:169` 的相邻论断标了【推论】）。
- **差在哪里**：等级纪律不一致（同节同类推断一处标注、一处未标）。
- **建议措辞**：加【推论】或补依据。

---

## 5. 结论

### **需修订**

**理由**：

1. **存在实质性的「报告 vs 证据不符」，且有两条会传导为错误行动**：
   - **F-01**：审查任务所依赖的前提（`execution_id` 不得作关联键）的最强引文，**在所指文件中不存在**，另一句在全仓无出处。这已不是措辞强弱问题。
   - **F-02**：`engines.dsh` 的「已被第三方采用」在被强制的字段位置上不成立，且 §10.7 给出会**失效**的照抄范本。实施者照此实现将得到一个不生效的版本闸。
2. **存在未被上文覆盖的更正（F-03、F-15）**：C1 在 §10.6／§10.8 之间、C3 在 §13.2／§15.1 之间各有两个互斥等级；§15 的更正未达 §13.2 的**接受条款**，也未在上文加锚点。交接件 D1 所担心的读者误读**确实成立**。
3. **等级与计数纪律不达标**：30/82 处【源码事实】实为文档（F-08）；`33→31`（F-04）、`271→112`（F-05）、`273≠270`（F-06）、`5≠4`（F-07）四处可一行命令推翻的失实数字，且均挂在高等级标签下。
4. **不判「不可采信」的理由**：报告的**架构层结论**在我独立复核下**大体成立**——slot 行号 10/10 命中、`main`/`panellist`/`right.pane.tab` 的 kind/scope 与源码一致、C2 的机制链条完整且措辞把「绕行」与「绕过」分得很清、跨 Session 观测我核到了实现层（`:299/:518/:697`）、F13/R7 我扩大检索后仍零命中、正文对未验证项（U1–U9）与端到端未实测的标注**多处且诚实**。问题集中在**引证与表述的忠实度**，而非研究结论的可靠性。故为「需修订」而非「不可采信」。

**修订优先级建议**：F-01、F-02、F-15、F-03（高）→ F-04～F-09（中）→ 其余（低）。

**对 §15 处置的建议**：交接件 §2 提出的「上文原文保留是否可接受」——我的判断是**保留原文但必须加行内锚点**。理由：不就地改写在历史上可辩护，但当前形态（更正只在文末、§13.2 未含、三处上文无锚点）下，「保留原文」与「传递准确结论」两个目标实际只实现了前者。最小修订＝在 §1 `:45`、§9.5 `:605`、§12.1 F8 `:846`、§13.2 `:891` 四处各加一行「⚠️ 本条表述已被 §15.1 更正（原文过强），以 §15.1 为准」，并把 §13.2 的接受条款改为更正后的准确表述。

---

## 6. 我无法核查的部分（如实说明）

以下限制使相应结论**未被独立证实**，请勿读作「已核验通过」：

1. **端到端 typert 生成不可复现**：本机无 TypeScript（`tsc` 不在 PATH；全局仅 `pyright`），`temp/dsh-audit-src` 无 `node_modules`，故无法执行 U1 的「生成→编译→客户端挂载」全链路。C1 的「机制可行」我只能核到**静态谓词与导出面**（`workspace.ts:186-194`、`generator/src/index.ts:8-17` 均与报告一致），**无法**确认生成器在仓外真跑成功。R14 的探针已销毁（F-17），其输出我**无法**验证。
2. **0.2.2-rc.1 的运行时行为**：我只能做静态源码阅读，未运行该 commit 的 DSH。凡涉「运行时可用」的判断，我的复核仅达到「实现代码存在且逻辑自洽」。
3. **本机 profile 是否真的激活了那 4 个 bundle**：我只读了 `package.json`（bundles 清单 + dependencies）。我**未**启动/检查运行中的 DSH 进程，故「实际装配生效」这一步未经我验证（报告标为【实测】，我无法确认其取证方式）。
4. **4 个子代理的会话记录**：无任何产物可查。§12.3 的声明我只能依据运行日志 `logs/maintain-20261106-173000.md:84` 的**同源自述**判定为「自洽」，**不是**独立佐证。
5. **报告历史版本的取证过程**：报告引用的既往实测（如 §5 行 11「实测已有第三方插件使用 `settings.general.item`」——我核到 `dsh-ui-zoom/client.js:222` 确实如此 ✓）之外，凡涉及「本次运行取得」的过程性声明，我只能验证其**对象**（文件内容），无法验证其**过程**。
6. **DSH 上游 `master` 的当前状态**：我只核对了本地克隆的 HEAD 为声明 commit；未联网确认远端 `master` 未移动，也未复核 `temp/dsh-audit-src` 之外的任何 DSH 版本（交接件 §8 明确不在范围）。
7. **AIC 侧提案的完整语义**：我对 P79/P102/P103 只核对了报告的**引用点**（Status 行、`execution_id` 相关段落、契约签名），未通读全部提案。F-01 的「全仓零命中」结论基于我对 `ai-system/` 的 grep，若存在报告未纳入的第三处表述，我可能遗漏。
8. **`docs/AGENTS.md` 之外的同名文件风险**：我发现了根 `AGENTS.md` 与 `docs/AGENTS.md` 的混用（F-19），但未穷举报告中所有 `AGENTS.md` 类引用的归属。

---

## 附：本次审查实际执行的核验命令（供复核）

```sh
# DSH 基线
cd temp/dsh-audit-src && git rev-parse HEAD            # fcc0ad462172522aaf5c93a7b2e01f6b9f0b0159

# F-04 转发事件计数
grep -c "event: '" packages/api/remotes/src/remote-events.ts                       # 31

# F-05 slot 条目计数
grep -c "^    key: '" packages/extensions/cordis-client-runner/src/client/slot-catalog.ts   # 112
grep -c "name:"       packages/extensions/cordis-client-runner/src/client/slot-catalog.ts   # 271  ← 271 的来源

# F-02 版本闸字段位置
sed -n '55,61p' packages/boot/app-boot/src/plugin-compatibility.ts
sed -n '699p'   packages/boot/app-boot/src/profile.ts
python3 -c "import json;d=json.load(open('$HOME/.dsh/profiles/web/node_modules/dsh-magpie-connect/package.json'));print(d['engines'], d['dsh'].get('engines'))"

# F-01 引文归属
sed -n '454,465p' ai-system/tools/contract-eval.py
grep -rn "不替代 Session" ai-system/                                                 # 仅命中报告自身
grep -n  "不承担运行级身份认证" ai-system/cli/services/machine_calls.py ai-system/reports/proposals/P102-*.md

# F-15 C3 反证
sed -n '45p'  packages/credentials/deepseek-account/src/types.ts
sed -n '290p' packages/experimental/liveshare/src/host/share-host.ts
sed -n '47p'  packages/client/connection/README.md

# A5 抽验（全部命中）
for L in 219 431 1962 2592 3326 4207 4316 5155; do sed -n "${L}p" packages/extensions/cordis-client-runner/src/client/slot-catalog.ts; done

# R-5 跨 Session 实现（报告未引的行）
sed -n '299p;329p;518p;697,708p' packages/client/ui-session/src/client/index.ts

# F-19 同名 AGENTS.md
grep -n "identity/" AGENTS.md docs/AGENTS.md            # 仅根 AGENTS.md:58
```

**本次审查未修改任何 ai-system 文件**：仅新建本文件。临时产物置于 `temp/rev-B/`。
