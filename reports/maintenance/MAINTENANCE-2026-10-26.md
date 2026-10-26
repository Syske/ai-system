# 系统巡检报告 — 2026-10-26（weekly）

- 类型: 系统巡检（MAINTENANCE）
- 模式: weekly（本次 Scope：最近一次运维与外部评审的收尾确认，证据链重建 + 收尾建议）
- 日期: 2026-10-26

## 决策简报

1. **问题**: 2026-10-25 运维线程（A+ 治理线程）与 2026-10-26 外部盲检是否已妥善收尾？遗留什么？
2. **收益**: 采纳收尾建议后，check.py 恢复全绿、release 与 prepare 会话提示词回到预算内；外部盲检 30 项 KEEP 进入常规变更路由，不再悬空。
3. **风险**: ① P105-A2 注入使 release 与 prepare 提示词超预算且单测红——不修则后续每个会话带超预算提示词运行，预算纪律失守；② main 领先 origin 1 个提交（盲检报告落库），跨机可见性滞后、丢失风险窗口延长。
4. **建议**: 授权本 run 顺带修复红灯（方案 A：压缩 runtime-base 注入文本为等义短句，按 P99 纪律同 commit 更新 golden，全量单测复核），随后授权推送该 1 提交。
5. **权衡**: 红灯处置——方案 A 压缩文本（推荐：保语义、保预算纪律、改动最小）；方案 B 上调测试上限 9000 → 9800（有 P103 先例，但放松预算且 prepare 9764 已近新限）；方案 C 不修、路由独立会话（红灯期间所有会话持续超预算）。
6. **待决**: ① ~~红灯修复方案~~ **已实施**（用户裁定路径：先取证评估 → 方案 A′ 定稿；修复记录见 §二 H1 与 P105 提案补充 Implementation Record）；② 推送授权（含本修复提交；成本约 1 分钟，含惯例秘密扫描与运行时态核对；不决定 = 滞后窗口延长）。其余排队项见 §四（外部盲检 §六 路由、两项存量小修、转义陷阱记忆捕获），本轮不并问。
7. **未核实**: 盲检长尾约 220 条 WARN 与 INFO 未逐条核验（其报告 §五显式声明）；qwen doc 层 11 条双源冲突仅抽验 2 条；本报告一致性结论部分沿用 10-25 晚间周检（今日新增改动面已补查，见 §三）。

---

## 一、工具校验结果（自动生成，AI 核对补充说明）

| quick-check | verdict **OK**（findings 0） |
| lint | Skills: 40 \| Files: 40 \| BLOCKERS: 0 \| ERRORS: 0 \| WARNINGS: 199 (baseline 199, new 0) |
| path | OK: no broken path dependencies |
| extensions | Summary: 0 errors, 0 warnings |

### 指标对比（自动生成，需 AI 核对变化原因）

| 指标 | 上期 | 本期 | 变化 |
|---|---|---|---|
| Skills | 40 | 40 | = |
| Workflows | 16 | 16 | = |
| RFC | 14 | 14 | = |
| Governance | 68 | 68 | = |
| Templates | 27 | 28 | +1 |

（上期快照 timestamp: 2026-10-25T17:59:24.187558）

变化归因：Templates 增 1 = P105-A1 决策简报契约模板入库（提交 7eedeb9，templates 目录新增 decision-brief 契约文件），其余指标零漂移。

补充校验（本 run 实测）：
- check.py：**FAIL（1406 测试中 1 失败）** —— `test_workflow_prompt_skeletonized`（release 断言小于 9000，实测 9403）。详见 §二 H1。
- workflow-command-audit：0 blocker、0 error、0 warning（16 工作流、14 命令全部在限内；P105 给 aic-propose 增 5 行、maintain 99 行均在 100 限内）。
- 依赖图：0 真实依赖环（3 个 doc-only 环，与 2026-10-14 基线一致，无回归）。
- prompt-metrics：workflows 16、commands 14、前缀稳定 16、16。
- proposal-audit --refresh-index：索引 100 条，0 gate error、0 warn。

---

## 二、巡检发现（按严重度分级）

### 高

- **H1 check.py 红灯（P105-A2 提示词预算超限，收尾会话漏检）→ 已修复（用户裁定 A′）**
  根因链（证据在案）：提交 169529d（P105-A2，10-25 23:17）在 runtime-base Complete 段注入 3 行 @keep 决策纪律（注入面 15 个工作流）→ 全量单测实测 release 骨架提示词 9403 字符，超出 9000 上限（上限为 P103-T3 批准裁定，注释明确「非漂移豁免」）；同批实测 **prepare 9764 同超**（注入前已 9065，无测试钉住）。已终止会话的收尾核验仅跑 quick-check（lint 加 path 加 extensions），未跑全量单测 → 红灯漏网。
  **修复（等义压缩，全部逐字断言保留）**：决策纪律三行 → 一行（+执法句）；ai-notify 三行形态保留、行内压缩（P103「恰三行」计数契约未动，合并方案经证据评估否决——收益相同且零契约改动）；P45 行开头与 Reflection「Do NOT modify code」原文按测试断言保留；capabilities 描述与生成样板文本压缩；预算测试改 release+prepare 双钉；golden 同 commit 更新（P99）。**实测：1406 单测全绿、check.py PASS、16 工作流全部 ≤9000（release 8881 / prepare 8976）、prompt 总量 −8,056 字符（−4.2%）、决策纪律行 174 → ~93 tok/任务**。残余：prepare 余量 ~24c（99.7% 占用），系统性治理归口 P75（建议提级）。
- **H2 main 领先 origin 1 个提交**
  8f03723（外部盲检持久报告落库与登记，10-26 01:27 之后产生）未推送。10-25 push-sync 已推 84 提交（含自报修正：收尾报告误报 12，实为 84），此后仅新增该 1 提交。

### 中

- **M1 外部盲检 §六 路由未启动**：6 项小修候选（V1 脚手架 KeyError 两处、V6 setup 用法路径、V7 CREATED_LINE 去重、V15 剪贴板返回值、REAMDE 拼写、V23 注释与配置对齐）与 6 项提案候选（V2 .env 放行口径、V3 shell 约束、V9 与 V11 与 V12 fail-open 收敛族、V16 与 V17 与 V18 与 V29 声明对账、V21 git status 解析统一、V27 skills 层测试）等待用户裁定。本 run 静态复核 V1 属实（模板含 lower 占位符而 format 未传参）与 V7 属实（第 54 行完整版正则被第 82 行短版覆盖，捕获组退化为年份），与盲检报告一致。
- **M2 10-25 晚间周检遗留 2 项用户确认未执行**：① AGENTS.md 非规范目录表补 ai-external-memory 行（目录实测存在于工作区根）；② 清理工作区根级 err.txt 与 out.json（实测存在，9-30 生成，分别 0 字节与 801 字节）。

### 低

- **L1 转义与内联计数陷阱第 4 次复发且未捕获**：session-close 日志（10-25 23:25）自报「内联计数误显——转义陷阱第 4 次」，push-sync 同日再犯（12 误报为 84 的近亲成因）；记忆文件无对应条目。logs recycle 扫描判定：复发不少于 2 次且未入记忆，候选为 coding-memory 新增一条英文条目（待确认）。
- **L2 P71 分母口径差异已核销**：原始 grep 得 review 系 9 份 vs 记录 8 份，差 1 份为 .detail.md 附件（惯例排除）；分母快照 note 已更正说明，数值无变化。

### 信息

- 外部盲检运行本身收尾完备：诊断日志、持久报告（278 条发现，30 KEEP、2 误读驳回、2 降级、1 非缺陷）、README 登记、4 项 L1 偏差全部留痕；Pass C 未跑与长尾未逐条核验在其报告 §五 显式声明，非遗漏。
- 10-25 A+ 线程收尾完备：session-close 诊断日志含 8 项交接清单；推送已由 push-sync 补完（84 提交，双远端 7a085de 对齐）。

---

## 三、一致性抽查结论

沿用与补查并行：

| 项 | 结论 | 依据 |
|---|---|---|
| workflows 八节、注册表最小化、Runtime 引用、Next 链、状态卫生等 10 项 | 沿用 10-25 晚间周检 **全过** 结论 | 同日结构面；今日新增改动面见下行补查 |
| workflow-command-audit（P105 触及 propose 与 maintain） | **过**（0、0、0） | 本 run 实测 |
| 依赖环 | **过**（0 真实，3 doc-only 与基线一致） | 本 run 实测 |
| path-audit | **过**（0 broken） | 本 run 实测 |
| 提案索引一致性 | **过**（PROPOSALS.md 14 开放，与 proposal 文件计数一致） | 本 run 实测 |
| run-log 覆盖 | **过**（工作树干净，无未提交改动待归属） | 本 run 实测 |
| .aic-state 项目引用抽查（4 项） | **过**（全部存在） | 本 run 实测 |

## 四、修复动作与建议清单

本 run 零就地修改（read-first；唯一写入为报告、状态与分母快照类文件）。建议按序：

1. 【已实施】红灯修复（方案 A′，用户裁定）：等义压缩 + prepare 减重 + 双钉测试 + golden 同 commit；全量单测与 check.py 复核通过（实测数据见 §二 H1）。
2. 【待授权，待决②】推送 8f03723（推送前按惯例秘密扫描加运行时态核对）。
3. 【排队】外部盲检 §六：6 项小修批量确认（每处数行以内）加 6 项提案候选按 proposal-policy 立案。
4. 【排队】10-25 遗留 2 项小修（AGENTS.md 补行、根级 err.txt 与 out.json 清理）。
5. 【排队】转义陷阱捕获：coding-memory 新增 1 条英文条目（来源 session-close 与 push-sync 日志，已核）。
6. 【已归档】prepare 超预算无测试钉住（已随 H1 修复双钉）；系统性预算余量与收尾核验分级 → **用户 2026-10-26 裁定收口**：三层根因链（变更影响面 / 测试覆盖 / 收尾核验）完整记录，证据与四项评估建议已作为评审输入带入 **P75**（见其 Review Log 2026-10-26 行，非范围扩展、无实施授权），不立即启动额外实施。
7. 11-01 周检照排（含 D-丙 第二周期数据与既有交接清单指令语句）。

---

## 五、quick-check 趋势（自动生成）

| 日期 | verdict | findings |
|---|---|---|
| 2026-09-24 | OK | 0 |
| 2026-09-28 | OK | 0 |
| 2026-09-29 | OK | 0 |
| 2026-09-30 | OK | 0 |
| 2026-10-10 | OK | 0 |
| 2026-10-12 | OK | 0 |
| 2026-10-13 | OK | 0 |
| 2026-10-14 | OK | 0 |
| 2026-10-15 | OK | 0 |
| 2026-10-16 | OK | 0 |
| 2026-10-18 | OK | 0 |
| 2026-10-19 | OK | 0 |
| 2026-10-22 | OK | 0 |
| 2026-10-25 | OK | 0 |
| 2026-10-26 | OK | 0 |

## 六、提案状态（自动生成）

- proposal-audit: 0 gate error / 0 warn / 14 开放提案 / 4 open action items
  - 开放: proposals/P67-STRUCTURAL-SMELL-CAPABILITY.md
  - 开放: proposals/P68-WORKQUEUE-HANDOVER.md
  - 开放: proposals/P73-CODE-REVIEW-HISTORY-REENTRY.md
  - 开放: proposals/P75-RUNTIME-TEMPLATE-SIZE-GOVERNANCE.md
  - 开放: proposals/P77-HINDSIGHT-EVALUATION.md
  - 开放: proposals/P83-RELEASE-REPORT-COVERAGE-GATE.md
  - 开放: proposals/P84-ARCHIVE-PROPOSE-LITE-FULL-TIER.md
  - 开放: proposals/P85-SPEC-TOOL-ABSTRACTION-LAYER.md
  - 开放: proposals/P86-ARCHIVE-KNOWLEDGE-BOOTSTRAP.md
  - 开放: proposals/P89-REGISTRY-GOVERNANCE-V1.md
  - 开放: proposals/P92-CODE-REVIEW-REQUIREMENT-BRANCH-DEFAULT.md
  - 开放: proposals/P93-SESSION-HANDOFF-GOVERNANCE.md
  - 开放: proposals/P94-KNOWLEDGE-CLASSIFICATION-IDENTIFIER-SCOPE.md
  - 开放: proposals/P95-TRIAGE-GOVERNANCE-LANES.md
  - proposals/P22-WSL-ENVIRONMENT-INTEGRATION.md:144 `contexts/project.yaml` 与 `workspace.yaml` 两处 repo 路径来源统一（`repo_path_for` 仍只读 project.yaml，实际数据在 workspace.yaml）→ 仍开（季度候选 C；P58 已使 workspace.yaml 成为容器映射权威源，剩余为 `repo_path_for` 收口）。
  - proposals/P26-MAIN-CHAIN-BRANCH-RULE.md:52 分支扩展 provider（extensions/ 提供者，按需；契约已预留）
  - proposals/P28-CHANGE-ID-GENERATION.md:46 D：AI 可选生成（skill 层落点）——触发条件未到（不引入 wizard LLM，Evolution Principle）
  - proposals/P65-C2-PROFILE-SEMANTICS.md:298 C2（按需）：若业务侧提出「门禁须与 IDE 行为同源」，按 CI/批处理形态引入 IDEA 引擎基线（`format.sh`/`format.bat`，需解析 stdout 取代退出码、并处理单实例互斥与冷启动成本）—— 见 §C2 二审

## 七、知识生命周期（P71）

- 五计数：generated 0、triaged 0、promoted 0、redirected 0、discarded 0（Inbox 实测为空；本 run 无 discard，无候选被引用为知识）。
- 分母快照：已追加至工作区 metrics（仓外，by-machine 分目录 knowledge-runs 流水）；仪表化运行增量 0，累计 develop 12、review 8、bugfix 0、change-impact 4；口径差异（.detail.md 附件排除）已在快照 note 说明。
- logs recycle 扫描：新增 4 份日志（p105-impl-exec、session-close-aplus、push-sync、external-review）逐一复核，唯一 ≥2 次复发且未捕获项 = 转义与内联计数陷阱（L1，候选 capture 待确认）；其余为一次性事件或已闭环（推送完成、盲检报告落库）。
