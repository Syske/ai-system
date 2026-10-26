# Change Proposal: P105 — AIC 决策简报与交付链决策纪律(A+ 路径 A1-A3)

| Field | Value |
|---|---|
| Status | **Implemented**(2026-10-25 授权实施,C1→C2→C3 完成;见 Implementation Record) |
| Type | Structural(提示词/模板文档层;零代码、零新状态机) |
| Author | AI Maintainer |
| Created | 2026-10-25 |
| Reference | 用户 2026-10-25 裁定 Q1(批准立案,不授权实施);`outputs/explore/261025-decision-mechanism/EVALUATION-REPORT.md`(方向 A+,D-甲/乙/丙);材料全文 `outputs/proposal/261025-aplus-decision-mechanism/A-PLUS-PROPOSAL-MATERIALS.md` |
| Process | OPERATIONS §12 Change Management |

---

## 1. Problem

三个已实测缺口(评估报告 §1/§2.2,证据锚点见材料附录 A):

1. **契约不进交付链**:D1-D10 矩阵/E0-E5 阶梯/§5.2 三行格式在 `AI_USER_RESPONSIBILITY_CONTRACT.md` 完备,但 16 个 `cli/commands/` 零引用,`runtime-base.md` @keep 层零决策纪律行。
2. **报告级无决策简报契约**:高裁决输出(探索/评估/维护/提案)中待决项散落文末,无 7 要素简报结构。
3. **无自决记录位**:AI 按 D6-D9 自决的技术事项在报告型输出无落点,惯例仍一切上呈。

后果形态:开放提案 15 项、最老 P46 滞留 54 天(2026-10-25 weekly 实测);P92-P95 分散待裁定标记 19 处。

## 2. Root-Cause

评估报告 §2.3 根因链:① 契约不进交付链 → ② 报告无简报契约 → ③ 无自决记录位 → ④ 提案按案登记子决策、跨案无聚合 → ⑤ 安全默认文化使「停下来问」零成本(推断,由规则文本与滞留形态共同支持)。A1-A3 对应 ①②③;④⑤ 由 B 触发机制与验证数据承接(B 评估已另行启动,见 §5.4)。

## 3.1 外部成熟实践

**采纳**(有出处):

| 实践 | 出处 | 采纳什么 |
|---|---|---|
| BLUF(结论前置) | Wikipedia「BLUF (communication)」;Animalz「The Military Standard That Can Make Your Writing Better」(2019-09);Univ. of Illinois Physics BLUF Writing Format | 推荐/决策所需信息先于过程细节,简报置顶 |
| 6-pager 两层结构 | Writing Cooperative「The Anatomy of an Amazon 6-pager」(2020-07);HN 一手讨论(id 19116208) | 只取「正文概览 + 附录细节 + 正文内引用」的分流结构 |
| ADR 最小字段 | Nygard「Documenting Architecture Decisions」(Cognitect, 2011);Martin Fowler bliki;GDS Way | 自决记录最小字段集,不建新载体 |
| 单级渐进披露 | 仓内 P75 §3.1(2026-10-12 一手核验) | 简报→附录只允许一级披露 |

**不采纳**(理由):6-pager 完整形态(6 页篇幅/默读会议——尺度错配,前提不成立);ADR 工具链(无消费者的复杂度);常设决策登记册先行建设(B 维持 D-丙触发式,评估另行进行);RFD 式多阶段流程/决策线程(与「不新增工作流/审批节点/状态机」及契约 §3.1 冲突)。

**映射**:BLUF+两层结构 → 命令层(`cli/commands/aic-{maintain,explore,propose}.md` 输出节)+ 新模板 `templates/prompts/decision-brief.md`,受薄命令门禁(正文 ≤100 行)与 P45 语言门禁约束;ADR 最小字段 → 运行时公共层(`runtime-base.md` @keep 三行),复用既有 @keep 注入与 Completion Deviations,受 prompt-golden(P99)同 commit 纪律约束。

## 3. Options

| 选项 | 内容 | 主要代价 |
|---|---|---|
| **O-A(推荐)= A+** | A1-A3 三处文档/提示词层最小改动;B 触发式延后 | 3 文件修订 + 1 新模板 + 立项评审成本 |
| O-B | A + 立即建常设决策登记册 | 常设文件 + 维护纪律 + 三处职责重叠风险;违反先验证再增约束 |
| O-0 | 维持现状 | 决策债按现状累积;缺口 1-3 持续 |

## 4. Recommendation

**O-A**。与 D-甲裁定一致;A1-A3 已收敛至实施即抄粒度(材料 §5/附录 B,含 aic-maintain 行预算:正文 99 行,加 2 腾 1 → 100)。

## 5. Proposed Changes

1. **A1** 新建 `templates/prompts/decision-brief.md`(约 45 行,7 要素:问题/收益/风险/推荐/关键取舍/待决/未验证;细节入附录只留指针;零待决明示);三个命令文档加薄指针(aic-explore +3 / aic-propose +3 / aic-maintain +2 并合并 Persist 节两 bullet 腾 1 行,净 100 行贴门禁上限)。
2. **A2** `templates/runtime/runtime-base.md` Complete 段后增 @keep 三行(英文原文见材料 §5.2):决策权单一来源指针 + D6-D9 自决记录入 Deviations + 仅 D1-D5/E2/E4/E5 升级(§5.2 格式、一次一问)。注入面 15/18;**不重抄矩阵语义**(P104 教训)。
3. **A3** 升级判据表并入 decision-brief.md,六行,内容全部引自契约原文并标注出处行(材料 §5.3)。
4. **B(延后,不在本提案实施面)** 开放决策登记册触发式延后照录 D-丙;**触发事实已经 2026-10-25 复核成立**(开放数自 10-13 起各观察点 ≥13、P46 最老 54 天,来源:提案文件 Created 字段 + maintenance.yaml 历史条目),B 机制独立评估已启动(`outputs/proposal/261025-aplus-decision-mechanism/B-EVALUATION-20261025.md`);L2(proposal-audit 聚合输出)按 Q-B2 裁定**暂缓立案**,待评估比较后再决。

**范围声明(评审裁定后定稿,2026-10-25)**:覆盖面按机制**分列、不得混为一个覆盖率**——
- **A1 简报格式:3/14 命令路径**(aic-explore / aic-maintain / aic-propose);
- **A2 决策纪律:15/18 runtime 模板**(analysis/bootstrap/bugfix/change-impact/code-review/dev-setup/develop/hotfix-test-doc/knowledge/prepare/proposal/release/review/spec/verify);**`runtime-external-review` 不继承 `runtime-base`,未获 A2 纪律**(其提示词层 `templates/prompts/external-ai-review.md` 为契约既有唯一模板级消费者),`runtime-diagnostic-log` 为日志模板不在任务面;
- 在 V1-V8 验证完成前**不得宣称所有工作流已获得同等改善**;
- 扩展至 `runtime-code-review`、`runtime-external-review` 等路径 = 验证期后**另行裁定**,本次批准不含隐含授权(评审条件 3)。

## 6. Validation Plan

V1-V8 全表与基线口径见材料 §6.1(要点:V1 方向级裁决 ≤3 项/任务,基线 4/12 仅初步参考且**按任务类型分层,禁用例行型外推高裁决型**;V8 用户主观负担由用户记录,AI 不代评)。样本计划照 D-乙:retro 材料/周检/下一个 explore,不造样;SAMPLE-001 为实施前基线(例行型,新增待决 1、中途提问 0,四条局限照录,不构成效果证明)。

**token 成本(用户 2026-10-25 指定验收重点)**:材料中 ≈187 tok 为 4 chars/tok 启发式**估算值,不得当作实际增量**;实施阶段必须四步实测(静态计数 → prompt-golden diff(与 @keep 变更同 commit)→ prompt-metrics 前后对比且 prefix_stable 保持 16/16 → 实测值入 Implementation Record),复查线 >250 tok。

**决策负担验收(用户指定重点)**:验收标准须证「真实决策负担下降」——观察项 = 用户裁定数量(V1)、AI 本可自决却上抛的技术决策数(V4 反向指标,自决留痕中 D1-D5 占比须为 0 且上抛项复核无越权漏判)、V8 主观评价;三者齐备方可宣称效果,任一缺失只报数据不下结论。

## 7. Risks

评估报告 §5 五条(界线=矩阵原文/简短≠隐藏风险/避免被迫技术裁决/越权防护 V5/与一次一问关系)+ 实施 3 条:R-6 aic-maintain 行预算贴上限(后续增行须先腾);R-7 @keep 未同步 golden → 门禁红(P99,实施 checklist 含同 commit);R-8 简报被当摘要复制附录 → 双份维护(契约明写指针纪律 + V2 抽查验重)。

---

## Review Log

| Reviewer | Decision | Date |
|---|---|---|
| User (AI Maintainer operator) | **Approved-with-conditions** | 2026-10-25 |

**裁定内容(2026-10-25,用户;要点照录)**:

- **条件 = 焦点 4 选项 (i)**:维持当前窄范围,验证后再决定是否扩展。未选 (ii)——立即扩范围会改变已收敛的实施范围并增加需验证的工作量。
- **评审理由(照录要点)**:A1 简报覆盖 3/14 命令路径、A2 决策纪律覆盖 15/18 模板,是**两种不同机制的覆盖面,不应混为一个覆盖率**;现有证据支持先在已选定命令路径验证简报机制;`runtime-external-review` 不继承 `runtime-base`,须在覆盖清单中**单独注明**(不得误认为已获 A2 纪律);当前无实测证据证明把简报义务扩展到全部 15 模板值得其额外成本。
- **三项评审条件(约束实施与验收)**:
  1. 保留 A1 与 A2 的覆盖面差异,不宣称全工作流同等改善;
  2. 按既定 V1-V8 方案收集实际决策负担和成本证据;
  3. 后续是否扩展至 `runtime-code-review`、`runtime-external-review` 等路径,**另行裁定,不作为本次隐含授权**。
- 本裁定为治理评审通过,**不构成实施授权**(四段流程③ 另授)。评审依据:P105-REVIEW-PACK(仓外 `outputs/proposal/261025-aplus-decision-mechanism/`)。

---

## Implementation Record (待实施授权后追加)

未开始。实施授权 = 四段流程第③段,须在 Review Log Approved 后单独授予。

---

## Implementation Record (2026-10-25)

授权:用户 2026-10-25 按 `P105-AUTHZ-READINESS.md` 锁定的变更集与纪律授予(不含七类排除项;250-tok 硬停线;门禁红即停)。

**提交序列**(三提交,纪律逐条执行):

1. **C1 `7eedeb9`**:`templates/prompts/decision-brief.md` 新建(7 要素 + A3 判据表)+ aic-explore +5 行指针 + aic-maintain +1 行指针并合并 Persist 节两 bullet 腾行。**L1 偏差(已修正入档)**:指针初版(2 行+空行)使正文达 101 行破薄命令门禁,压缩为单行后过(0 err/0 warn)。
2. **C2 `169529d`**:runtime-base @keep 三行 + aic-propose +5 行指针 + **prompt-golden `--update` 同 commit**(P99)。更新前 verify 取证:4/6 金样差异**逐字等于授权内容**,无意外漂移(证据:`outputs/proposal/261025-aplus-decision-mechanism/GOLDEN-DIFF-C2-EVIDENCE.txt`);更新后 6/6 一致。
3. **C3(本提交)**:prompt-metrics 复跑 + 本 Record + Status → Implemented + 双索引同步。

**Token 四步实测(§6.3 执行)**:

| 步 | 结果 |
|---|---|
| S1 静态 | @keep 三行 695 字符 ≈ **174 tok**(4 chars/tok 启发式;预估 187,偏差 −7%) |
| S2 金样差分 | per-task 注入净增 = 同三行 695 字符 ≈ **174 tok < 250 硬停线** → 通过;命令侧(propose 指针 ~350 字符 ≈ 88 tok/次调用,非 per-task 注入)单列 |
| S3 总量 | 179,807 → 191,109 chars(+11,302 ≈ +2,826 tok)= **15 个继承模板各携 695 字符的算术和,非单任务成本**;workflow_avg 7006 → 7661 chars;**prefix_stable 保持 16/16** |
| S4 落账 | 本表即落账;S2 原始 diff 已存档(见 C2) |

**门禁**:C1(command-audit 0/0/0 / lint 0-0-199 基线 / path 0 broken)、C2(同左 + golden 6/6)、C3(proposal-audit 复核)全绿。

**验收状态(启动,非结论)**:V1-V8 按 §6 启动条件就绪——首样本接入点 = 下一个 explore / 2026-11-01 周检 / 下一次 retro P-proposal 材料;SAMPLE-001 为实施前基线。**实施完成 ≠ 效果已验证**(用户授权原文约束);三评审条件持续生效(覆盖面分列/实测/不扩展)。

## Implementation Record (补充, 2026-10-26 — A2 注入行预算收敛)

**状态:完成(维护收尾修复,用户两轮裁定:先取证评估、后定稿方案)**

- 背景:A2 三行注入(695c × 15 工作流)使 release 骨架提示词 9403 超 9000 预算(prepare 注入前已 9065 同超且无测试钉住);P103-T3 后全量单测未跑致红灯漏网,由 2026-10-26 维护巡检发现。
- 证据先行(用户要求):根因三层实测——注入 699c/工作流、prepare 基线已超、骨架节体积由 base @keep 公共栈主导(P103 三行受 4 个逐字断言保护,合并方案经评估被否决——三行行内压缩收益相同且零契约改动)。
- 落地(等义压缩,逐字断言全保留):决策纪律三行 → 一行(恢复执法句 "unrecorded = violation");ai-notify 三行**形态保留**、行内压缩(−61c);P45 行开头按 test_prompt_builder 断言原样保留;Reflection 行保 "Do NOT modify code during Reflection" 原文(单源守护测试);决策行恢复 D/E 码不抄语义(P105 §A2「不重抄矩阵语义」条款一致);prepare 侧 capabilities 描述等义压缩(wayfinder/confluence/tr5);prompt_builder 生成样板文本三处压缩。
- 实测:decision 纪律行 695c → ~371c(≈174 tok → ~93 tok/任务);prompt 总量 191,109 → 183,053 chars(−8,056);workflow_avg 7661 → 7163;prefix_stable 16/16;release 8881 / prepare 8976,全部 16 工作流 ≤9000。
- 门禁:check.py PASS(2 既有 warning);1406 单测全绿;golden 同 commit 更新(P99),diff 与授权内容逐字一致;repo-lint 0-0-199;path-audit 0 broken。
- 契约同步:预算测试改为 release+prepare 双钉(cli/tests/test_services.py);P103「恰三行」计数契约**未动**。prepare 余量 ~24c(99.7% 占用)——系统性体积治理归口 P75(开放提案),建议提级。
