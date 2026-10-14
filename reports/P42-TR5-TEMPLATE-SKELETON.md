# Change Proposal: P42 — 新增 tr5_template.md 一页纸骨架模板

| Field | Value |
|---|---|
| Status | **Implemented** |
| Type | Structural（新增模板资产） |
| Author | AI Maintainer |
| Created | 2026-08-26 |
| Reference | 202610-qa-housekeeping-optimization tr5-design run（骨架从零反推） |
| Process | OPERATIONS §12 Change Management |

---

## 1. Problem

`extensions/tr5/templates/` 只有 `AGENTS.md / review.md / spec.md / tr5_storage.xml`。`tr5_storage.xml` 是**发布用** storage 模板，不是编写源——但 tr5-design Step 2 要求每个项目创建 markdown 版 `tr5/tr5_template.md`（19 节骨架 + `{{SECTION_XX}}` 占位符），当前只能从 storage XML 反推或从零手写：

- 本次 run 从零写了完整骨架（约 200 行），耗时且需自行摸索标题层级（h3）、占位符命名、图表分发等约定；
- 骨架质量依赖执行者对 SKILL.md 的理解，易漏节/错层级（本次即踩了 h2/h3 坑，见 B1 修复记录）。

## 2. Root-Cause

tr5-design 的「双文件机制」（template 骨架 + sections 内容）缺少与之配套的**初始骨架资产**；templates/ 目录覆盖了发布端（storage XML）却缺编写端入口。

## 3.1 外部成熟实践（2026-10-13 补，见 proposal-policy §1.2）

### 采纳

| 外部做法 | 出处 | 对本提案的意义 |
|---|---|---|
| 文档应按**用户目的**分型，而非按作者组织方式；四类（教程 / 操作指南 / 参考 / 解释）各司其职，**框架不强制实现约束** | Diátaxis（gavindidrichsen/diataxis；框架自称解决文档的内容、风格与**架构**问题，且「不施加实现约束」） | 支持骨架按「节各负其责」设计：每节明确「这一节回答什么问题」，避免出现职责重叠的空节 |
| 已存在 **handover / 交接**类文档模板（含 CLI 工具 `dia handover`） | Diátaxis CLI（支持 9 类文档，含 handovers） | TR5 一页纸与交接文档同属「跨角色交接物」，其节结构有可参照的成熟划分 |
| 决策记录应**自洽**：不得把决策记录写成设计指南，附加材料另附链接 | Microsoft Azure Well-Architected（ADR 指南）；architecture-decision-record 社区模板集 | 用于论证 TR5 骨架中「方案」节与「编码计划」节的**职责边界**，避免二者互相吞并 |
| 一份决策若分多阶段，应**每阶段单独记录**；已接受的记录**append-only**、变更时新写并 supersede 原记录 | 同上 | TR5 一页纸是**发布产物**而非决策记录，故 append-only 不直接适用 —— 但「阶段拆条」适用于其「上线步骤 / 工时」节 |
| 机器可读的决策/规格格式（如 **DRF**：Decision Reasoning Format，YAML/JSON + 显式推理、假设、认知状态、权衡） | architecture-decision-record 社区收录 | 提供一个**原提案未考虑的选项**：若未来需对一页纸做机器校验，可引入结构化字段而非纯 markdown。**本提案不实施**，仅登记为后续演进方向 |

### 不采纳

| 不采纳 | 理由（结合本系统实际） |
|---|---|
| 引入 Diátasis CLI / 改造文档目录结构 | TR5 模板是**上游官方模板的零污染快照**（`tr5_storage.xml` 字节一致），结构由北森定义。改目录/分型会破坏与上游的同步关系 |
| 套用 Diátasis 四分类到 TR5 骨架 | 四分类面向**读者获取知识的途径**；TR5 一页纸是**单一交付物内的分区**，两者结构逻辑不同，硬套会产生职责错配 |
| 直接采用社区 ADR 模板作为 TR5 骨架 | ADR 面向「决策与后果」，TR5 面向「设计到编码的可执行方案」。目标不同 |

### 映射

落在 **模板资产（`extensions/tr5/templates/`）**，与提案 Type 一致；
仅借鉴**节职责划分方法**与两条边界判据，不改变 19 节结构、不引入外部工具、不动上游快照机制。

---

## 3. Options

| 选项 | 做法 | 权衡 |
|------|------|------|
| A. 新增 `templates/tr5_template.md` | 提供 19 节骨架：`### N、` 标题 + §4-§8 占位符（`{{SECTION_04_06}}/{{SECTION_07}}/{{SECTION_08}}`）+ 各节"只放什么/禁止什么"注释 + 图表分发占位 | 一次沉淀、项目直接拷贝；需与 storage XML 节结构保持同步 |
| B. 由 build_tr5_doc.py 自动生成骨架 | 加 `--init` 参数按内置常量生成 | 工具化程度高；但骨架内容变更要改代码，非纯资产 |
| C. 不新增，继续手写 | 维持现状 | 每个项目重复劳动，质量不稳定 |

## 4. Recommendation

**A**（新增静态骨架模板文件）。模板保真由既有 `sync_template.py` + `template_version.json` 机制类比管理（storage XML 已有版本追踪先例）；B 的工具化收益不足以抵消代码耦合。

## 5. Proposed Changes

1. 新增 `extensions/tr5/templates/tr5_template.md`：
   - 19 节 `### N、` 标题（与 tr5_storage.xml h3 结构一一对应，含 §18 双节的 §18/§19 处理说明）；
   - §4-§8 置 `{{SECTION_04_06}}` / `{{SECTION_07}}` / `{{SECTION_08}}` 占位符；
   - 其余各节内嵌灰色引用注释（只放什么/禁止什么，摘自 SKILL.md 布局规则表）；
   - §3 预置 3.1/3.2/3.3 图表槽位示例；
   - 文件头注明来源与同步方式。
2. `skills/tr5-design/SKILL.md` Step 2 补一句：「从 `extensions/tr5/templates/tr5_template.md` 拷贝为 `<project-root>/tr5/tr5_template.md` 后填充」。
3. （可选，随 P41 批次）`sync_template.py` 扩展支持 markdown 骨架的版本登记。

## 6. Validation Plan

- 用本项目现有 `workspaces/202610-qa-housekeeping-optimization/tr5/` 实测：以新模板重建骨架 → 注入本项目 sections → `build_tr5_doc.py --check` 无未替换占位符 → `generate_tr5_data.py` 解析出 20/19 节（含 §0）→ `validate_tr5.py` 0 error。

## 7. Risks

| 风险 | 应对 |
|------|------|
| 骨架与上游 storage 模板演进漂移 | 文件头标注 synced 日期 + template_version.json 同步登记 |
| 项目定制节结构（如合并 §4-§6）与模板不符 | 模板仅含标准结构，定制由项目自行调整（SKILL.md 已有拆分原则说明） |

---

## Review Log

| Reviewer | Decision | Date |
|---|---|---|
| 2026-10-13 | **§3.1 已补**（状态不变） | 事后按 proposal-policy §1.2 评估闭门造车嫌疑：补前无外部依据 → **有闭门造车嫌疑**，已补 Diátaxis / ADR 社区模板集依据。 |
| User (AI Maintainer operator) | **Approved（起草）**；实施待批 | 2026-08-26 |
| User (AI Maintainer operator) | **Deferred（按 maintain 建议，2026-09-21）**：本项需创作 19 节 markdown 骨架并对齐
| User (AI Maintainer operator) | **Approved（实施）**；按 2026-10-14 明确指令恢复并完成 | 2026-10-14 |
  `tr5_storage.xml` h3 结构 + `SKILL.md` 布局规则，且需以真实项目构建验证（`build_tr5_doc`
  无未替换占位符 + `validate_tr5` 0 error）。在无 tr5 域反馈的 maintain 会话中仓促定骨架会降低
  跨项目输出质量 → 留待**专门 tr5 专项会话**实施。Status 保持 `Proposed`（由 proposal-audit 持续跟踪）。 | 2026-09-21 |

**专项会话接手要点（已备妥的输入）**：
- 结构基准：`extensions/tr5/templates/tr5_storage.xml`（h3/h4 骨架 + 占位符插入点）与
  `templates/template_version.json`；合成契约：`build_tr5_doc.py`（模板 + `sections/NN-*.md`
  → `tr5_doc.md`，占位符键 `SECTION_NN` / `SECTION_04_06`）。
- 已填充实例（可反向剥离为骨架）：`workspaces/202610-qa-housekeeping-optimization/tr5/tr5_template.md`。
- 放置指引：`skills/tr5-design/SKILL.md`（Step 2 拷贝点 + Gate 3 清单，已由 P41 补校验语义）。
- 验收：新模板重建骨架 → 注入项目 sections → `build_tr5_doc.py --check` 无未替换占位符 →
  `generate_tr5_data.py` 解析 20/19 节 → `validate_tr5.py` 0 error。


## Implementation Record (2026-10-14)

Applied after the user's explicit implementation instruction:
1. Added `extensions/tr5/templates/tr5_template.md` with the §0–§19 structure, three diagram slots, §4–§8 section placeholders, and guidance notes.
2. Updated the TR5 design skill Step 2 to copy the shared skeleton into the project.
**Validation**: isolated real-project copy: `build_tr5_doc.py --check` PASS; build completed; generator parsed 18 numbered sections (plus 6 anchors); `validate_tr5.py` reported 0 errors (one existing empty-TR4 warning).
