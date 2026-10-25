# Change Proposal: P106 — 待决聚合只读视图(proposal-audit 聚合输出 + 仓外快照)

| Field | Value |
|---|---|
| Status | **Proposed** |
| Type | Structural(工具层只读增强;零提示词/零模板/零新状态机) |
| Author | AI Maintainer |
| Created | 2026-10-25 |
| Reference | 用户 Q-B2′ 裁定(2026-10-25 批准独立立项,**不授权实施**);`outputs/proposal/261025-aplus-decision-mechanism/B-EVALUATION-20261025.md`(比较)与 `L2-BOUNDARY-SPEC.md`(设计边界,本提案 §5 主体);D-丙触发事实(2026-10-25 终核成立) |
| Process | OPERATIONS §12 Change Management |

---

## 1. Problem

D-丙触发已成立(开放提案连续 ≥6 个观察点 >10 项、最老 54 天),但待决事项**分散三处且无聚合视图**:开放提案在 `PROPOSALS.md` 索引、子决策埋在各提案正文「待裁定」标记(实测 P92-P95 = 2/6/9/2)、action items 与 open issues 各自独立。后果:①每轮维护需人工 grep 聚合(L1 过渡惯例,口径漂移风险);②无年龄/趋势 → V7(决策债关闭时长)无基线;③D-丙后续周期判定无可审计数据源。

## 2. Root-Cause

缺口全部在**读侧聚合**(B-EVALUATION §2.1 能力 a-d:跨源队列/年龄/趋势/关闭计量),不在登记结构——PROPOSALS.md 作为唯一写面现状健康,缺的是只读投影。

## 3.1 外部成熟实践

**采纳**(有出处):

| 实践 | 出处 | 采纳什么 |
|---|---|---|
| CQRS 读模型(读写分离,读侧=派生投影) | [Fowler bliki: CQRS](https://martinfowler.com/bliki/CQRS.html)(2011-07;读侧为写侧数据的 projection,**永不成为第二写面**) | 聚合输出 = PROPOSALS.md/提案文件/ISSUES.md 的只读投影;快照可随时由输入重算 |
| 派生指标先行、不预置提醒 | P100 §3.1 已验证的 SonarQube Clean-as-You-Code / golangci-lint `new-from-rev`(2026-10-19 一手核验,经 P100 提案留档) | 指标视图与判断/告警分离:本提案只出数,不出「应否触发」结论 |

**不采纳**(理由):

| 不采纳 | 理由 |
|---|---|
| Issue-tracker 看板/工作流(Jira 类:状态流转+提醒) | 引入第二写面 + 提醒语义,双重违反 Q-B2′ 红线;且与提案 Review Log 状态机重叠 |
| 带告警的仪表盘(Grafana alert rules 类阈值判断) | 红线:不引入阈值判断/提醒;D-丙触发判定是用户决策,不是机器断言 |
| 双向同步登记表(写回 PROPOSALS.md 或自动开/关提案) | 红线:不自动创建/关闭/修改提案;P103 先例已证双写面漂移形态 |
| 结构化子决策字段(提案 frontmatter 增 sub-decisions 块) | 触碰提案模板 + 全量存量文件改造,超出本次只读增强;启发式 grep 在 2/6/9/2 人工核数下口径成立,**复核条件**:若 heuristic 与人工复核出现 ≥2 次偏差,再评估升级为结构化字段(独立提案) |

**映射**:落 **tools 层**(`tools/proposal-audit.py` 内增聚合函数,无新文件/新 CLI);输入 = 6 个既有源只读;输出 = stdout 聚合表 + 仓外 `<workspace>/metrics/pending-snapshots.jsonl`(P72 运行时态,不进仓库);约束 = check.py 既有接线、失败行为 fail-loud 分级(见 §5)、**红线四条原文入档**(见 §5 末)。

## 3. Options

| 选项 | 内容 | 判定 |
|---|---|---|
| **O-L2(推荐)** | proposal-audit 只读聚合输出 + 仓外快照 | 覆盖能力 a-d 全缺口,零第二写面,60-100 行级成本 |
| O-L1 | 维护 run 人工聚合表(现为过渡惯例) | 零工程但口径漂移、无趋势留痕;仅作 L2 落地前过渡 |
| O-L3 | 常设决策登记册 | 三处职责重叠 + 新门禁负担;B-EVALUATION §3 已定「不建,再评估条件 = V7 不达且归因可见性/提醒缺失」 |

## 4. Recommendation

**O-L2**。已获用户 Q-B2′ 批准独立立项;本提案即该立项的正式载体,**未获实施授权**。

## 5. Proposed Changes(设计边界 = L2-BOUNDARY-SPEC,用户已接受的约束照录)

1. **输入**(只读,零新增字段):`PROPOSALS.md` 清单表、各 `P*.md` 的 `Created`/`Status`/Review Log 日期、正文字面「待裁定」标记(**永久标 heuristic**)、未勾选 `- [ ]`、`ISSUES.md` 状态行、上期快照。
2. **输出**(可重算投影):①聚合表(分源小计/最老项与天数/超 21 天项数/较上期 Δ)随 audit 打印;②快照行 append 至仓外 `pending-snapshots.jsonl`。
3. **失败行为**:缺 `Created` → 该项年龄 `unknown` + WARN,**不猜日期**;快照写失败 → WARN 不阻断主流程;ISSUES 缺失 → 该源 `n/a` 不连坐;heuristic 计数零值明示口径。
4. **维护成本(初步估算,验收核实)**:约 60-100 行 + 8-10 测试;golden 零涉;唯一持续依赖 = 「待裁定」字面惯例。
5. **红线(用户 Q-B2′ 原文,不可突破)**:不引入阈值判断;不引入提醒或通知语义;不自动创建、关闭或修改提案;不把聚合结果当作权威状态源。

## 6. Validation Plan(实测验收——纸面比较不当作已证实效果,用户裁定要求)

| # | 验收标准(可观察) |
|---|---|
| W1 | 聚合表在 **≥2 次维护 run 中被实际引用**(替代人工 grep;维护报告引用为证) |
| W2 | 快照趋势产出 **V7 首期基线**(2026-11-01 或 11-08 周检) |
| W3 | heuristic 计数与人工复核**一致 ≥1 次**(样本 = P92-P95 全量) |
| W4 | 失败路径测试(缺 Created/快照失败/空 ISSUES)全过;check.py 集成绿 |
| W5 | 成本核实:实现 ≤150 行、测试 ≤12 条(超出即回评审重估) |
| W6 | 红线核验:输出无阈值/提醒/写操作(实施评审 + 代码审查双核) |

失败处置:W3 首次复核即偏差 → 触发 §3.1 的结构化字段再评估;W6 任一红线突破 → 回退评审。

## 7. Risks

| 风险 | 缓解 |
|---|---|
| 「待裁定」字面惯例漂移 → 聚合失真 | W3 每周期人工抽核;≥2 次偏差升级结构化字段 |
| 快照 jsonl 无限增长 | 仓外运行时态,retention 随维护周期归档(与 quick-check 快照同政策) |
| 仅维护期可见(非维护期无查询面) | 已知限制(B-EVALUATION §2.1-e):无实测需求;需要时属 L3 再评估条件 |
| 与 P105 并行推进的评审混淆 | 两提案独立评审独立授权(用户原则),本提案不依赖 P105 任一阶段 |

---

## Review Log

| Reviewer | Decision | Date |
|---|---|---|
| User (AI Maintainer operator) | **Pending** | 2026-10-25 |

评审提示:用户 Q-B2′ 已接受的设计边界 = §5 全部 + 红线四条;评审焦点宜落在 W1-W6 可观察性与 §3.1 再评估条件是否充分。

---

## Implementation Record (待实施授权后追加)

未开始。实施授权须在 Review Log Approved 后单独授予(四段纪律同 P105)。
