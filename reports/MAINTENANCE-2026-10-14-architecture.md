# 架构专项巡检报告 — 2026-10-14（on-demand）

- 范围：ai-system 架构健康与相关工具检查。
- 状态：**完成。** 首轮门禁在沙箱中受只读权限影响，授权复跑通过；未发现需要代码修复的问题。

## 工具结果与指标

- `quick-check.py`：OK，0 findings；近期 8 个快照均 OK。
- `repo-lint.py`：39 skills / 39 files，0 BLOCKER、0 ERROR、220 WARN。
- `repo-metrics.py`：39 skills，16 workflows，14 RFC，68 governance，27 templates；32 valid / 1 missing frontmatter。缺项来自 `skills/architecture/` 分类容器（既有口径）。最大 skill 2453 行。
- `path-audit.py`：270 files、976 refs、0 broken。
- `workflow-command-audit.py`：16 workflows、14 commands，0 blocker/error/warning。
- 依赖图：0 real cycle；3 doc-only cycles；14 个 skill 的层级标为 unknown，当前输出不能完整映射 RFC 分层。
- `check.py`：最终授权复跑 **PASS，2 WARN**；12 项定向测试全通过。沙箱复现失败的根因是只读文件系统无法写入 `tools/jdt-format-gate/build/files-list.txt`，不是代码缺陷。2 WARN 为开放提案及待办。
- 当前指标快照：`../metrics/maintain-2026-10-14.json`。较 10-13 快照：skills 39、workflows 16、RFC 14、templates 27 持平；governance 67→68（新增治理文档）；prompt 总量 165638→165677 chars（+39）；lint WARN 220 持平。

### 发现分级

- **高：** 无。
- **中：** 无已确认的架构违规；首轮 `check.py` 的失败已证实为沙箱写权限误报，授权复跑通过。
- **低：** 依赖图层级启发式仍有 14 个技能未分类；技能生命周期状态未结构化，自动生命周期清单无法生成。

## 架构评估

- **层次职责**：AI Workspace `AGENTS.md` 与 `AI_DEVELOPMENT_CONTRACT.md` 的目录/层次模型一致；实际顶层目录职责与文档相符。未发现需移动职责的证据。
- **Workflow/registry**：16/16 workflow 的八节顺序正确、Runtime 引用存在；workflow-command-audit 0/0/0。顶层 registry 仅 `version/workflows`；16 个绑定 YAML 均为 `version/name/workflow/runtime`；`bugfix-modes.yaml` 是独立模式配置。
- **依赖**：0 个真实循环。3 个循环均由 `references` 文档提及构成（java-maven/idea-build、review/review-changes、explore/explore-codebase），没有 `delegates_to` / `invokes` / `orchestrates` 边，按工具定义属于 doc-only。
- **可观测性限制**：依赖图将 14 个技能列为 Unclassified；这是其按正文关键词推断层级的结果，不能据此认定架构违规。建议后续评估显式分类来源；本次不改工具或架构。
- **能力矩阵（组件级）**：CLI 负责入口与路由；Workflows 定义流程契约；Runtime 模板编排执行周期；Skills 承载可复用能力；Governance/Standards 约束行为与质量；Config 提供注册/参数；Tools 承载检查和辅助实现。抽查未发现重复 owner 或明确缺失 owner；技能级自动分层仍受上述 Unclassified 限制。
- **生命周期**：39 个技能入口均被 repo-lint 覆盖；repo-metrics 的 1 项 frontmatter missing 是 `skills/architecture/` 分类容器。未发现统一的生命周期状态元数据，故本次无法由机器生成完整 Draft/Experimental/Stable/Deprecated/Archived 清单；未据此建议资产迁移。
- **价值/负担**：最大技能 2453 行，未超过 >3000 行复核阈值。

## 一致性抽查

| 项目 | 结果 |
|---|---|
| Workflow 八节、Runtime 引用、Next 链门禁 | 通过；16 workflows / 14 commands，0 blocker/error/warning |
| `config/workflows/*.yaml` 最小性 | 通过；16/16 精确为 `version/name/workflow/runtime` |
| 引用路径 | 通过；path-audit 0 broken |
| AGENTS / AI_DEVELOPMENT_CONTRACT 与实际目录 | 通过；未见职责或目录偏差 |
| `.aic-state.yaml` 项目与 last_change | 通过；6 项目，0 个失效目标 |
| 未提交改动与运行日志归属 | 通过；本次报告及索引改动均由本运行日志归因；无游离改动 |
| 提案索引 / 门禁 | 通过；提案门禁 0 error / 0 warning |

## 提案及开放项处置建议

初始建议：P42、P46 **defer**（并入后续 TR5 收口批次）；本次后续用户明确授权实施 P42，已完成并经真实样例校验。P46 仍 defer；P67 **defer**（等待季度优先级）；P68、P73 **approve/schedule**（进入评审排期）；P75 **defer**（季度候选）；P77 **defer**（待 P71 观察数据）；P81、P83–P85 **approve for review**（已有 10-13/10-14 维护建议）；P82 按用户指令获批并实施规则与自查，但 V1 `check.py` 未通过，保持 Approved 待闭环；P86 **defer**（先解决与 P87 状态口径冲突）；P89 **defer**（待提案评审）。

4 个开放 checkbox/action items：P22 defer（路径权威源收口）；P26 defer（扩展 provider 按需）；P28 defer（触发条件未到）；P65 defer（待业务要求 IDE 行为同源）。另有 3 个 open issues：ISSUE-20261014-01/02/03，均已登记，当前未分诊。

## 修复动作与建议

首轮架构巡检未修改源代码。后续用户授权实施 P42 与 P82：P42 新增 TR5 骨架；P82 更新质量清单/实现验证流程，并补 tuple-return 门禁测试。后续仅建议评估技能分层/生命周期元数据的单一来源；是否新增元数据或改工具属于结构决策，本次不实施。

## 知识生命周期与日志回收

- **五计数**：generated 0 / triaged 0 / promoted 0 / redirected 0 / discarded 0。Experience Inbox 为空；未读取任何候选内容。discard 逐条理由：无候选，无丢弃。
- **运行分母快照**：machine=`LAPTOP-PAUJ4QB5`；自上次快照无新增 develop/review/bugfix/change-impact 运行（0/0/0/0），`files=[]`，watermark 保持 `20260929-170742`。已追加到 `../metrics/by-machine/LAPTOP-PAUJ4QB5/knowledge-runs.jsonl`。
- **logs recycle**：复核上次维护后新增的 P87/P88 运行日志；`test_home_env` 导入路径问题在多份日志出现，但已登记为 ISSUE-20261014-01；未发现其他重复两次以上且未捕获的观察。

## 建议

结构性建议仅供后续评审：若需要稳定的技能层级/生命周期报告，应先确定单一分类来源，再评估工具支持；当前没有实施必要。

## 偏差与限制

同日已有 `MAINTENANCE-2026-10-14.md`，其主题不同；本报告单独留档以避免覆盖。`next_maintenance` 保持 2026-10-19，on-demand 专项不重置周检节奏。


## 提案实施跟进（2026-10-14）

- **P42 — 已完成**：新增共享 TR5 Markdown 骨架并补 Step 2 复制指引。对真实样例的临时副本执行 `build_tr5_doc.py --check`、build、`generate_tr5_data.py` 和 `validate_tr5.py`；解析 18 个编号章节，校验 0 errors（1 条空 TR4 URL warning）。
- **P82 — 已闭环**：质量清单和 implement validation 已加入定向变异规则；本仓自查扩到当前 16 个 check 模块。首次发现 `misc.check_tuple_return_arity` 变异存活，新增三条正/反/嵌套 return 测试后，定向测试 240 OK（2 skipped），自查 16/16 变异均被捕获；独立副本 V1 `tools/check.py` 最终 PASS（1204 tests OK，4 skipped，2 个提案/待办 WARN），提案状态更新为 Implemented。
- **验证偏差与根因**：首轮副本通过符号链接解析回真实仓库，JDT 测试写入真实 `tools/jdt-format-gate/build/files-list.txt` 时遇只读拒绝，造成 E5；另一个特殊路径测试受 Git `core.quotePath` 默认值影响。新建完全独立副本、设置副本级 JDT build-dir、复制 machine metrics，并仅为验证进程设置 `core.quotePath=false` 后，完整 `tools/check.py` fresh PASS；未改真实机器配置。
- **处置**：未改动 Gate Runner、JDT 门禁或全局 Git 配置；仅调整隔离验证环境。P82 提案状态、索引与验证证据已同步。


## 提案跟进（2026-10-14）

- **P71 状态收尾**：必做机制与 §5.9 五项计数已在维护流程中运行；2026-10-10 快照 5/5/5/0/0，后续空 Inbox 均记录 0/0/0/0/0。12 项 Inbox 专项测试 PASS；仅 #9 告警与 #10 L3 持久化不在已批准必做范围（#10 待裁定）。P71 状态及索引同步为 Implemented。
- 本次没有运行 develop/review/bugfix/change-impact，因此不增加 knowledge-runs 分母；最近快照仍为 `metrics/by-machine/LAPTOP-PAUJ4QB5/knowledge-runs.jsonl`。
