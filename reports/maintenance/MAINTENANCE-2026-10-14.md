# 系统巡检报告 — 2026-10-14（on-demand）

- 类型: 系统巡检（MAINTENANCE）
- 模式: on-demand（Scope：收尾上次运维遗留项 + 异常检查）
- 日期: 2026-10-14
- 范围: 盘面核验（P87 在途批 + 10-13 §四 六项建议）+ delta 触发工具门禁全量子集（cli, config, templates, tools 域）+ 一致性抽查 + P71 强制计数；深度架构项（依赖图 / 生命周期 / 季度议题）不在本次范围

---

## 一、工具校验结果（自动生成，AI 核对补充说明）

| quick-check | verdict **OK**（findings 0） |
| lint | Skills: 39 | Files: 39 | BLOCKERS: 0 | ERRORS: 0 | WARNINGS: 220 |
| path | OK: no broken path dependencies |
| extensions | Summary: 0 errors, 0 warnings |

### 指标对比（自动生成，需 AI 核对变化原因）

| 指标 | 上期 | 本期 | 变化 |
|---|---|---|---|
| Skills | 39 | 39 | = |
| Workflows | 16 | 16 | = |
| RFC | 14 | 14 | = |
| Governance | 67 | 67 | = |
| Templates | 27 | 27 | = |

（上期快照 timestamp: 2026-10-13T16:58:48.131938）

---

## 二、巡检发现（AI 填写，按严重度分级）

### 高

（无）

### 中

- **M1：P87 §5.4 实施批在途未收尾**（本次核心发现）。时间线：今日 09:46 `a58f9d5`（三项裁定 + §8 实施清单落档）→ 10:08 `b6f8525`（步骤 1：门禁 `tools/checks/runtime_attribution.py` C1/C2/C3 全 ERROR + N5/N6 + 11 单测）→ 10:08–10:25 步骤 2–7 全部落于工作树（22 文件修改，未提交）。**步骤 8（全量验证）与步骤 9（收尾登记）未执行，且该批无任何运行日志**。本 run 已代跑只读验证：check.py PASS · 全量单测 **1190 OK**（+33，含新增门禁测试）· V1/V8 grep 全部归零 —— 在途批处于「验证前的健康中间态」，**无阻塞项**；风险仅在未提交 + 无日志 + 归属未落档。收尾归属见 §四建议 7。
- **M2：并发会话重叠再现（10-13 M2 同形态）**。本 run 期间另有 3 个 opencode 进程存活（**追加核验 2026-10-14：非该会话本体**——P87 实施会话由 **zcode 发起**，据用户 share 页 + 本机 zcode 日志溯源）；P87 实施会话最后写入 10:25:40，与本 run（约 10:26 起）构成重叠窗口，重叠期内其实测静默 ≥18 分钟（空闲/等待中，无写入）。10-13 已登记「并发写同批索引文件存在丢失更新窗口」流程注意项——本 run 沿用其纪律：写入前核对 `git status` + mtime、避让其实施批修改行（`config/maintenance.yaml` 携带其未提交措辞校正，已保全）；写入后复查归属（见诊断日志「并发会话时间线」勘误节）。追加核验：该会话实施动作止于「重跑全量 check.py」——未提交、无日志，其重跑实质已由本 run 独立覆盖为 PASS。

### 低

- **L1：`runtime-bootstrap.md` 重写后残留 3 处内部不一致**（均属 §8.3「保留」段，非清单遗漏；建议收尾时顺带核对）：① Phase 2「Derive Base Paths」推导块与新「Environment Context Composition」表为两套描述并存（前者含 `repositories_root` 与 `ai_system_root={workspace_root}/ai-system` 旧式推导，后者对齐 `paths()` 8 键）；② Phase 3「Build Environment Context — Generate:」措辞与文件自身「It does not produce or persist it」定位相抵；③ Phase 1 仍指路裸 `python3 tools/setup.py`，而 Responsibilities 段指 `aic env-init`。另文件尾部有双 `---` 与多余空行（P86 回退时遗留，无害）。
- **L2：`--refresh-index` 归一了 P87 索引行的手工注记**。本 run 刷新把 `a58f9d5` 手工扩写的「；dry-run 四形态枚举 + N1–N5 扩展已裁，实施清单见提案 §8」归回标题形态——经查工具实现（`refresh_index()` 从 H1/Status/Created 重建行），索引为**派生输出**、手工注记不保续属既有工具口径。本 run 按工具口径保留并记录；如希望索引承载此类指引，应写入提案正文（见 §四建议 9）。
- **L3：报告骨架模式行固定为 weekly**（生成器不接收 mode 参数）——已按实际 on-demand 手工校正（L1 记录，与 10-13 同源），属生成器文案受限，非行为缺陷。

### 信息

- **P87 实施进展快照**：步骤 1 门禁**首跑实测捕捉 4 处手工枚举漏网**（`release:69` 再一处 Specification Runtime、`release:75` Development Runtime → 新登记 N6、`hotfix-test-doc:52` 限定词形态、`dev-setup:321` Workspace 前缀异概念）—— P86 教训（手工 grep 不可靠）由门禁兑现价值。
- **工作树构成**：22 个未提交文件全部可归因于 P87 在途批（§5.1×7 runtime 消费方 + dev-setup + §5.2×5 workflow 行 + §5.3 bootstrap 重写 + §5.6×3 消费者 + §5.7 N1–N4 + N5/N6 文档侧 + registry N1），**无游离变更**；另有本 run 巡检产物（`PROPOSALS.md` 归一、本报告、`reports/README.md` 索引行、`config/maintenance.yaml`、诊断日志）。
- **未推送提交**：`origin/main` 落后本地 4 提交（`e9a6cec` 10-13 巡检 / `71c3840` 勘误 / `a58f9d5` P87 裁定 / `b6f8525` 步骤 1）。推送决策留用户，本 run 不执行 push。
- **P71 快照**：五计数 0/0/0/0/0（Inbox `governance/memory/drafts/` 为空，合法空结果）；运行分母 +1（`change-impact-20261013-181250`，PASS）；快照已追加 `metrics/by-machine/LAPTOP-PAUJ4QB5/knowledge-runs.jsonl`（共 4 行；watermark 20260929-170742 不变）。
- **指标与趋势**：五项与 10-13 逐字节持平（唯一 diff=timestamp）；prompt 总量 161562→165638 chars（+2.5%，约 +1019 tok est，源自 P87 在途文案重写；P70 观察项、无目标）；prefix_stable 16/16；context-audit 活跃上下文 47.8%（YELLOW 区间，P70 观察项）。

---

## 三、一致性抽查结论（on-demand 范围：在途批全量核验 + 治理一致性）

| # | 抽查项 | 结果 |
|---|---|---|
| 1 | workflow 八节序与 Next 链（P87 触及 4 份：bootstrap / prepare / dev-setup / spec） | **通过**：4 文件节头 9 段齐全且序一致；Next 链闭合（bootstrap→prepare / prepare→spec / spec→dev-setup / dev-setup→develop） |
| 2 | 注册表最小性（`config/workflow-registry.yaml`） | **通过**：仅 version + workflows 两键；16 条工作流路径全部有效；N1 孤儿键 `default: bootstrap` 已删 |
| 3 | 引用路径存在性 | **通过**：quick-check path-audit 0 broken / 0 absolute-outside（覆盖 P87 在途批引用面） |
| 4 | doc-vs-reality（N2–N4 校正 + bootstrap 重定位） | **基本通过**：OPERATIONS §1.1 冒领句已改述（N2）、`workflows/bootstrap.md` 死触发描述改按需（N3）、README 措辞已校正（N4）；残留 L1 三处内部不一致（§二低区，建议 8） |
| 5 | .aic-state 状态卫生 | **通过**：6 项目段结构完整；last_change 目录经正确解析（`workspaces/<project>/openspec/changes/<id>`）存在——首查误报已勘正（直接查 workspaces 根目录所致） |
| 6 | 运行日志覆盖（未提交变更 vs logs/ 归因） | **1 项失败**：22 个未提交文件为 P87 在途批（步骤 2–7），**无对应运行日志**——归因缺口已登记 M1；经逐文件比对无游离变更。本 run 自身写入已按纪律登记（报告 / README 索引 / maintenance.yaml / 诊断日志） |
| 7 | 提案遗留项承接（10-13 §四 六项） | **通过（逐项承接）**：状态见 §四下表；13 份开放提案处置建议见文末附表 |

---

## 四、修复动作与建议清单

本次**零修复动作**（检查先行；未发现「轻微可确认修复项」；以下均为需裁定的建议，按 OPERATIONS §11 仅建议不擅改）。

**本 run 写入产物**（巡检自身产物，已在诊断日志登记归属）：本报告、`reports/README.md` 索引行、`config/maintenance.yaml` last_findings、`PROPOSALS.md` 索引归一（工具口径）、`knowledge-runs.jsonl` 分母快照、诊断日志 `logs/maintain-20261014-*.md`。

### 10-13 §四 六项建议承接状态

| # | 10-13 建议 | 本次核验状态 |
|---|---|---|
| 1 | P86 改记 Superseded-by-P87 | **未执行，且口径冲突待明确**：P86 状态仍为 Proposed（需重做）；10-13 建议标 Superseded-by-P87，而 P87 §R4 裁定「维持 Proposed 但标注需重做」，二者不并行——待用户择一 |
| 2 | P71 → Implemented | **未执行**：状态仍 Approved（机制已运行、本 run 已按 5.9 快照）；建议不变 |
| 3 | P74 S2（存量报告迁移）授权或搁置 | **未裁定**（10-13 起延续） |
| 4 | P42 / P46 与 tr5 批次合并或搁置 | **未裁定**；老化至 49 / 43 天 |
| 5 | P87 审阅要求引用面全量 grep 原始输出 | **已兑现**：P87 §8.1 四形态枚举 + DIAGNOSIS 文档；且门禁首跑另捕获 4 处手工漏网（§二信息），方法论闭环 |
| 6 | 10-19 周检对 cli 与 templates 域跑 delta 子集 | **本 run 已覆盖大部**：在途批触及 cli, config, templates, tools 域，本 run 已代跑全量单测 + check.py + workflow-command-audit + repo-lint + proposal-audit（证据并入 M1）；周检可减负为增量复核 |

### 新增建议

| # | 建议 | 类型 | 归属 |
|---|---|---|---|
| 7 | **P87 在途批收尾**：步骤 8 验证证据本 run 已备（check.py PASS / 1190 单测 OK / V1·V8 grep 归零），实施会话补足 V2 失效证明等剩余项 + 步骤 9 登记后提交；提交时为 22 文件补运行日志或引用本报告作归属凭据（10-13 M1 纪律） | 排期 | P87 实施会话 / 用户 |
| 8 | `runtime-bootstrap.md` 残留三处内部不一致（L1：Phase 2 双套推导 / Phase 3 Generate 措辞 / Phase 1 裸 setup.py）收尾时顺带核对 | 轻微修正 | P87 实施会话 |
| 9 | 提案索引行不承载手工注记（L2 工具口径）：如需保留指引语，应写入提案正文，或扩展 refresh-index 保留策略 | 工具口径 | 待用户裁定 |

### P71 知识生命周期（内部步骤，强制计数）

- **五计数**：generated **0** / triaged **0** / promoted **0** / redirected **0** / discarded **0** —— Experience Inbox（`governance/memory/drafts/`）为空，无候选可分类；逐候选丢弃理由：无（合法结果）。未引用任何候选为知识。
- **运行分母快照**（P71 5.9）：自上次快照（2026-10-13T16:57）新增仪表化运行 **1** 个：change-impact 1（`change-impact-20261013-181250.md`，成功，PASS），develop/review/bugfix 0。已追加 `metrics/by-machine/LAPTOP-PAUJ4QB5/knowledge-runs.jsonl`（watermark 20260929-170742 不变，files 原样保留）。
- **logs recycle**：扫描 10-13 回收扫描之后新增/更新的日志（10-13 maintain 追加裁定段、change-impact、ops-handover），无 **≥2 次复现且未捕获** 的新观察；无新增捕获 / machine-config / 提案待立。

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

## 六、提案状态（自动生成）

- proposal-audit: 0 gate error / 0 warn / 13 开放提案 / 4 open action items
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
  - P22-WSL-ENVIRONMENT-INTEGRATION.md:144 `contexts/project.yaml` 与 `workspace.yaml` 两处 repo 路径来源统一（`repo_path_for` 仍只读 project.yaml，实际数据在 workspace.yaml）→ 仍开（季度候选 C；P58 已使 workspace.yaml 成为容器映射权威源，剩余为 `repo_path_for` 收口）。
  - P26-MAIN-CHAIN-BRANCH-RULE.md:52 分支扩展 provider（extensions/ 提供者，按需；契约已预留）
  - P28-CHANGE-ID-GENERATION.md:46 D：AI 可选生成（skill 层落点）——触发条件未到（不引入 wizard LLM，Evolution Principle）
  - P65-C2-PROFILE-SEMANTICS.md:298 C2（按需）：若业务侧提出「门禁须与 IDE 行为同源」，按 CI/批处理形态引入 IDEA 引擎基线（`format.sh`/`format.bat`，需解析 stdout 取代退出码、并处理单实例互斥与冷启动成本）—— 见 §C2 二审

### 附：13 份开放提案处置建议（2026-10-14 刷新）

| 提案 | 立/更 | 一句话主题 | 处置建议 |
|---|---|---|---|
| P86 | 10-13 | 归档 knowledge + bootstrap | **口径待明确**：10-13 建议标 Superseded-by-P87 vs P87 §R4 裁定维持 Proposed+需重做——择一（见 §四承接表 #1） |
| P82 | 10-13 | 变异验证纳入质量纪律 | 审阅批准（承接 10-13；接线层零覆盖有生产实锤） |
| P83 | 10-13 | release 退出条件补报告覆盖门禁 | 审阅批准（承接；与 P82 同源） |
| P84 | 10-13 | 归档 `aic propose` + verify 契约维度显式降级 | 审阅批准（承接） |
| P85 | 10-13 | 规格校验工具抽象层 | 审阅批准（承接；P84 迁移前置，可同批） |
| P81 | 10-10 | 提交期注释语言门禁 | 审阅批准（承接） |
| P68 | 09-23 | 工作队列式交接契约 | 值得实施；排期待用户 |
| P73 | 09-24 | code-review 历史重入 | 值得实施；排期待用户 |
| P75 | 09-28 | runtime 模板体量治理 | 缓议（季度候选；R6 已裁与 P87 不合并） |
| P77 | 09-28 | Hindsight 评估（Experience Knowledge Layer） | 缓议（等 P71 运行分母积累） |
| P67 | 09-23 | 结构性坏味道检测/映射/劣化门 | 缓议（待用户排优先级） |
| P46 | 09-01 | tr5 发布债收口 + 验证标记检查 | 老化 43 天；与下次 tr5 批次合并或明确搁置 |
| P42 | 08-26 | tr5_template 一页纸骨架 | 老化 49 天；同上 |

- Approved 在办/待办（3）：**P87**（实施中——步骤 2–7 在途已核验健康，见 §二 M1）、**P71**（建议状态同步 Implemented）、**P74**（S2 待授权）。
