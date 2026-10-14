# 系统巡检报告 — 2026-10-13（on-demand）

- 类型: 系统巡检（MAINTENANCE）
- 模式: on-demand（范围：未完成提案盘面 + 近期运维历史）
- 日期: 2026-10-13

---

## 一、工具校验结果（自动生成，AI 核对补充说明）

| quick-check | verdict **OK**（findings 0） |
| lint | Skills: 39 | Files: 39 | BLOCKERS: 0 | ERRORS: 0 | WARNINGS: 220 |
| path | OK: no broken path dependencies |
| extensions | Summary: 0 errors, 0 warnings |

核对说明：

- **0 BLOCKER / 0 ERROR**，未触发「存在阻断即停止后续步骤」条件；220 WARN 与上期持平（全部为 Rule 2 英文代码注释存量，预防机制由 P81 承载，存量不清洗——沿用 2026-10-12 周检结论）。
- maintain-delta 判定 **CHANGED**：自 2026-10-12 起 10 提交 / 27 文件（区域 cli, config, reports, templates），建议子集含 proposal-audit——与本次 on-demand 范围一致，已执行。其余子集（check.py / repo-lint / CLI 单测 / workflow-command-audit）：今日 16:21 提案批次会话已跑 check.py PASS（2 已知 warn），其后仅 2 个 docs-only 提交（`96cc255` P86 证伪诊断、`132529d` P87 登记），不影响门禁结论；建议下周检（2026-10-19）按 delta 子集全量复核 cli/templates 区域。
- 本次运行开始时的索引刷新（`proposal-audit --refresh-index`）产生的 2 行索引变更，已被并发的 P87 登记提交（`132529d`）收编入库——见 §二 M2 归因说明。

### 指标对比（自动生成，需 AI 核对变化原因）

- 五项指标与 2026-10-12 快照**逐字节持平**：Skills 39 / Workflows 16 / RFC 14 / Governance 67 / Templates 27（平均 492 行 / 最大 implement 2453 行）。变化原因：无——今日 15 个提交均为 docs（提案/诊断/索引）与点状 fix，未增删资产。
- 快照已存 `metrics/maintain-2026-10-13.json`（仓外）。

---

## 二、巡检发现（按严重度分级）

### 高

无（零 blocker / 零 error / 零 broken path / 门禁 0 错 0 警）。

### 中

**M1 — P86 实施阶段证伪：引用面估算方法失效（已回退，议题由 P87 承接）**

- 事实：P86（归档 `knowledge` + `bootstrap`）实施前全量复扫发现其「13 项引用改写」实际为 **8 文件约 30 行**，其中 4 个文件（workflows/README.md、README.md、MEMORY_GUIDELINES.md、skills/README.md）提案完全未列；根因 A 最严重——把 `runtime-bootstrap.md` 误判为孤立文件（`grep "Provided by Bootstrap Runtime" templates/runtime/` 实际 8 处，提案按 3 处悬空引用估算）。实施已按用户指令完全回退（工作树干净、archived/ 恢复 106 文件、31 项测试通过），证伪记录见 `reports/assessments/DIAGNOSIS-P86-REFERENCE-SURFACE-UNDERCOUNT.md`（`96cc255`）。
- 影响：P86 现稿不可实施；P86 核心议题（Environment Context 供给归属）已由 P87 取代（`132529d`，含 8 个 runtime 模板错误供给声明 + 3 处 workflow precondition 的实证清单）。
- 运维视角：这是继 09-24 INCIDENT（`git clean -fdx` 提交信息事故）、10-12 M3（path-audit 假验证）之后，本系统「**估算/抽查性结论被当作实施依据**」族的第三例。共性根因：机器可复核的清单（grep 全量输出）被人工汇总数字替代。缓解建议：P87 审阅时要求其引用面清单附全量 grep 原始输出（可审计），勿接受计数型结论。

**M2 — 并发会话操作同一仓（运维过程观察）**

- 事实（2026-10-13 交接勘误后）：本次运行起始阶段与**上一会话的收尾**在时间上重叠——该会话 16:21 写下中途检查点日志（`logs/maintain-20261013-162105.md`，P82–P86 立案 + 4 项缺陷修复），其后继续完成 P86 证伪回退与 P87 立案登记（`96cc255` / `132529d`，提交时间 16:52，与本运行的 git 状态检查仅隔数秒），随后交接收工（交接书确认 16:21 与 16:52 为同一会话）；`governance/memory/drafts/` 目录 mtime 16:50 的触碰亦属该会话。本报告初稿误判为「两个会话」，已按交接书更正。
- 结果：未发生损坏（提交串行、工作树当前干净），且本次运行产生的 2 行索引变更恰被 P87 提交收编——归因链完整、无游离变更。
- 风险：并发会话各自「读-改-提交」同批索引文件（PROPOSALS.md / README.md / maintenance.yaml）存在丢失更新窗口。建议（流程，不涉结构）：多会话并行时，维护类写入前先 `git status` + 最近提交核对，登记报告时注明会话时间窗。详细时间线记入本次运行诊断日志（logs/maintain-20261013-*.md）。

### 低

**L1 — P71 状态滞后**：Experience Inbox 机制已实际落地运行（maintain 命令 2.6 步引用 P71 4.10/5.9、`governance/memory/MEMORY_GUIDELINES.md` 已收录规程、`governance/memory/drafts/` 队列在用），但提案状态仍为 **Approved**（2026-09-29 批）。建议状态同步为 Implemented（状态行变更，属确认后小修）。

**L2 — P74 半开放**：reports/ 目录治理 S1 已实施（2026-09-29，9 类子目录），S2（存量报告迁移）**待授权**。需用户裁定：授权 S2，或以「S1 已止血」关闭提案。

**L3 — 老化提案**：P42（2026-08-26，48 天）、P46（2026-09-01，42 天）两份 tr5 域提案悬置未裁。二者同域（tr5 发布链），建议与下一次 tr5 项目批次合并收口，或明确搁置。

### 信息

- 今日提案批次会话修复 4 项用户可见缺陷：wizard BACK 导航死循环（`6065030`）、Reflection 禁令 14/14 不可见（`7068902`）、测试硬编码本机路径（`e6133f0`）、**path-audit `--repo-root` 静默失效（`570d9d8`，即 10-12 周检 M3 遗留——已闭环）**。
- 项目侧运维窗口（`logs/ops-handover-20261013.md`）：`202610-public-security-storage-no-ai-parse-optimization` 迁移 T-022/T-023，**DDL v4 为应用发布硬前置**；其暴露的报告缺口（T-021/T-023 缺 review/verify 报告）已立案 P83，变异验证缺口已立案 P82。
- 今日 change-impact 工作流成功运行 1 次（`nlp_chunk_max_length` 影响分析，语言门禁 PASS，产物 `outputs/change-impact/261013-nlp-chunk-max-length/`）。

---

## 三、一致性抽查结论（on-demand 范围裁剪：提案域 + 运行日志覆盖 + 路径）

| # | 抽查项 | 结果 |
|---|---|---|
| 1 | 提案索引一致性（P87 登记后复跑 proposal-audit） | **通过**：0 gate error / 0 gate warn；142 文件扫描；14 开放提案 Status 与索引行一致 |
| 2 | P86 状态行与 Supersede 链 | **通过**：P86 状态行含「⚠ 实施阶段证伪，需重做后再实施」并指向 DIAGNOSIS 文档；P87 `Supersedes: P86` 成立 |
| 3 | 运行日志覆盖（未提交变更 vs logs/ 归因） | **通过**：报告写入时工作树干净；本次运行的索引行变更已随 `132529d` 入库并归因（见 M2） |
| 4 | 引用路径存在性 | **通过**：quick-check path-audit 0 broken（覆盖提案/治理引用路径抽查） |
| 5 | 提案遗留项清单（4 open action items） | **通过**：P22:144（季度候选 C）/ P26:52（按需）/ P28:46（触发未到）/ P65:298（按需）——均有归属裁定，无新增失主 |
| — | workflow 八节序 / 注册表键集 / doc-vs-reality / .aic-state 状态卫生 | **本次未执行**（on-demand 范围裁剪）。上期 2026-10-12 全过；期间 27 文件变更集中在 cli/config/reports/templates——config/reports 域即本次提案域已覆盖，**cli/templates 域变更建议 2026-10-19 周检全量复核** |

---

## 四、修复动作与建议清单

本次**零修复动作**（检查先行；未发现「轻微可确认修复项」，以下均为需裁定的建议，按 OPERATIONS 11 仅建议不擅改）：

| # | 建议 | 类型 | 归属 |
|---|---|---|---|
| 1 | P86 状态改记 **Superseded-by-P87**（议题已由 P87 承接，现稿不可实施） | 状态裁定 | 待用户确认 |
| 2 | P71 状态 Approved → **Implemented**（机制已落地：命令 2.6 / MEMORY_GUIDELINES / drafts 队列） | 状态同步 | 待用户确认 |
| 3 | P74 S2（存量报告迁移）授权或明确搁置 | 授权决策 | 待用户裁定 |
| 4 | P42 / P46 与下一次 tr5 批次合并收口，或明确搁置 | 排期 | 待用户裁定 |
| 5 | P87 审阅时要求引用面清单附**全量 grep 原始输出**（响应 M1 方法缺陷族） | 审阅纪律 | P87 审阅环节 |
| 6 | 2026-10-19 周检对 cli/templates 域变更跑 delta 全量子集（check.py + repo-lint + workflow-command-audit + CLI 单测） | 下期计划 | 下次周检 |

### P71 知识生命周期（内部步骤，强制计数）

- **五计数**：generated **0** / triaged **0** / promoted **0** / redirected **0** / discarded **0** —— Experience Inbox（`governance/memory/drafts/`）为空，无候选可分类；逐候选丢弃理由：无（合法结果）。未引用任何候选为知识。
- **运行分母快照**（P71 5.9）：自上次快照（2026-10-12T11:51）新增仪表化运行 **1** 个：change-impact 1（`change-impact-20261013-102853.md`，成功），develop/review/bugfix 0。已追加 `metrics/by-machine/LAPTOP-PAUJ4QB5/knowledge-runs.jsonl`（watermark 20260929-170742 不变，files 原样保留）。
- **logs recycle**：扫描 10-12 回收扫描之后新增的 7 份日志（maintain×2 / spec / prepare / change-impact / ops-handover / 本次），无**≥2 次复现且未捕获**的新观察——状态文件路径陷阱已由 P86/P87 文档承载，P86 方法缺陷已由 DIAGNOSIS 文档承载，无新增捕获/machine-config/提案待立。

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

## 六、提案状态（自动生成）

- proposal-audit: 0 gate error / 0 warn / 14 开放提案 / 4 open action items
  - 开放: P42-TR5-TEMPLATE-SKELETON.md
  - 开放: P46-TR5-DEBT-VALIDATION-MARKER.md
  - 开放: P67-STRUCTURAL-SMELL-CAPABILITY.md
  - 开放: P68-WORKQUEUE-HANDOVER.md
  - 开放: P73-CODE-REVIEW-HISTORY-REENTRY.md
  - 开放: P75-RUNTIME-TEMPLATE-SIZE-GOVERNANCE.md
  - 开放: P77-HINDSIGHT-EVALUATION.md
  - 开放: P81-COMMENT-LANGUAGE-GATE.md
  - 开放: P82-MUTATION-VERIFICATION-DISCIPLINE.md
  - 开放: P83-RELEASE-REPORT-COVERAGE-GATE.md
  - 开放: P84-ARCHIVE-PROPOSE-LITE-FULL-TIER.md
  - 开放: P85-SPEC-TOOL-ABSTRACTION-LAYER.md
  - 开放: P86-ARCHIVE-KNOWLEDGE-BOOTSTRAP.md
  - 开放: P87-ENVIRONMENT-CONTEXT-ATTRIBUTION.md
  - P22-WSL-ENVIRONMENT-INTEGRATION.md:144 `contexts/project.yaml` 与 `workspace.yaml` 两处 repo 路径来源统一（`repo_path_for` 仍只读 project.yaml，实际数据在 workspace.yaml）→ 仍开（季度候选 C；P58 已使 workspace.yaml 成为容器映射权威源，剩余为 `repo_path_for` 收口）。
  - P26-MAIN-CHAIN-BRANCH-RULE.md:52 分支扩展 provider（extensions/ 提供者，按需；契约已预留）
  - P28-CHANGE-ID-GENERATION.md:46 D：AI 可选生成（skill 层落点）——触发条件未到（不引入 wizard LLM，Evolution Principle）
  - P65-C2-PROFILE-SEMANTICS.md:298 C2（按需）：若业务侧提出「门禁须与 IDE 行为同源」，按 CI/批处理形态引入 IDEA 引擎基线（`format.sh`/`format.bat`，需解析 stdout 取代退出码、并处理单实例互斥与冷启动成本）—— 见 §C2 二审

### 附：14 份开放提案处置建议（本次范围核心）

| 提案 | 立/更 | 一句话主题 | 处置建议 |
|---|---|---|---|
| P87 | 10-13 | Environment Context 供给归属校正（取代 P86 议题） | **优先审阅**：实证清单完整（8 runtime + 3 precondition），含架构门禁；审阅时核对引用面全量输出（见 §四建议 5） |
| P86 | 10-13 | 归档 knowledge + bootstrap | **标记 Superseded-by-P87**（实施证伪已回退） |
| P82 | 10-13 | 变异验证纳入质量纪律 | 审阅批准：接线层零覆盖有生产实锤（T-023），纪律增补成本低 |
| P83 | 10-13 | release 退出条件补报告覆盖门禁 | 审阅批准：与 P82 同源（ops-handover 实证），堵发布报告空洞 |
| P84 | 10-13 | 归档 `aic propose` + verify 契约维度显式降级 | 审阅批准：已收敛为两项、互相独立，裁定记录完整 |
| P85 | 10-13 | 规格校验工具抽象层 | 审阅批准：P84 迁移路径的前置（工具约束泄漏有实测），可与 P84 同批 |
| P81 | 10-10 | 提交期注释语言门禁 | 审阅批准：+122 条英文注释全绿穿透的预防机制，10-12 周检已背书 |
| P68 | 09-23 | 工作队列式交接契约 | 值得实施：R4 交接文档已验证三节价值；排期待用户 |
| P73 | 09-24 | code-review 历史重入 | 值得实施：用户 09-24 明确需求，F1–F7 实证完整；排期待用户 |
| P75 | 09-28 | runtime 模板体量治理 | 缓议：token 已证非问题，价值在结构完整性门禁；季度候选 |
| P77 | 09-28 | Hindsight 评估（Experience Knowledge Layer） | 缓议：评估类提案，等 P71 运行分母积累后再裁 |
| P67 | 09-23 | 结构性坏味道检测/映射/劣化门 | 缓议：能力完整但体量大（无强制触发需求）；待用户排优先级 |
| P46 | 09-01 | tr5 发布债收口 + 验证标记检查 | 与下次 tr5 批次合并收口（老化 42 天） |
| P42 | 08-26 | tr5_template 一页纸骨架 | 同上（老化 48 天） |

- Approved 待办（2）：**P71**（建议状态同步 Implemented，见 L1）、**P74**（S2 待授权，见 L2）。
