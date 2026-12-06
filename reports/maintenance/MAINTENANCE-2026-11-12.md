# 系统巡检报告 — 2026-11-12（on-demand）

- 类型：系统巡检（MAINTENANCE）
- 模式：on-demand；Scope：检查最近运行日志，发现高价值优化点和问题
- 日期：2026-11-12
- 仓库：`/home/<user>/ws/ai-workspace/ai-system`（WSL Ubuntu-24.04，HEAD `3f5c7ff`，工作树干净）
- 资格考：P98 **PASS 5/5**（E1–E5 全过，run-binding 有效）→ `metrics/maintenance-exam-20261112-175126-4812ede2.json`
- 维护状态：`last_run=2026-11-10`、`next_maintenance=2026-11-17`（未到期；本轮由用户明确授权重跑）
- 增量判定：`maintain-delta --check` = **CHANGED**（2 提交 / 55 文件变化，涉及 cli、governance、reports、skills、templates、tools、workflows），已按其建议跑定向子集

---

## 决策简报

1. **问题**：最近两天的运行日志里，哪些是反复出现却从未被固化的问题？本轮系统是否仍可交付？
2. **收益**：确认核心资产与门禁整体健康（quick-check OK、path 0 broken、workflows/命令审计 0/0/0、指标零漂移）；定位 1 项复发的红灯与 3 条未固化的反复经验，可直接转为下一轮修复清单。
3. **风险**（必填）：① D1 已于 18:05 按用户授权落地并验证（见第十节），全量门禁收口 `PASS 0 error / 2 warning`；② 三条反复经验未固化，日志已自述「第三次同类问题」，不处置会出现第四次；③ 资格考闸门的文档结论与当前实现并存矛盾（见 W-04），据此判断安全性会误判；④ 本轮在 WSL 内执行，`metrics/by-machine/` 分属两个机器标识，跨机趋势可比性未验证；⑤ 期间外部会话误登记 4 条 ISSUE 触发 3 个快照断言临时红灯，用户说明已安排处理，回退后复跑全绿（本轮不处置）。**最终状态以第十节为准**。
4. **建议**：D1 已按结构性断言落地并验证；下一步先裁定 D2（固化三条反复经验），D3（统一 Run-Binding 口径）并行。本轮未改动任何生产代码，仅测试契约、维护状态与本轮报告。
5. **权衡**：D1 曾有二选一（只改数字 / 改结构性断言），用户选择后者并已落地，验证见第十节。剩余权衡在 D2 的落地范围（先固化 1 条 vs 三条全上）。
6. **待决策**（3 项，均附建议 / 代价 / 不决策代价）：
   - **D1（已裁定并落地，18:05）**：`test_dev_setup_audit.test_baseline` 改为结构性断言 + 6 项回归；模块 29/29 OK、全量门禁 PASS 0 error。详见第十节。
   - **D2 固化三条反复经验**：建议先沉淀「改前先跑门禁建基线、改后再跑对比」到 `governance/standards/`（日志实证为第三次）。代价：新增 tracked 文档，属 L2 需确认。不决策代价：同类偏差继续靠个人记忆兜底。
   - **D3 裁定资格考 gate 的状态表述**：建议做一次独立复核后统一 `last_findings`、11-08 评估文档与当前实现的口径。代价：L2 文档裁决，需你拍板。不决策代价：报告中「不得作为有效安全保证」与「本轮 5/5 binding_ok=true」长期并存。
7. **未核实**：`env.yaml` 全仓 0 命中，推断机器级配置无事实源，但未核实是否已有替代机制；`issue-pointers unverifiable=5` 未逐条核实；11-08 评估文档的否定性结论沿用 11-10 报告 L2 判断，未独立复核；WSL 与 Windows 两侧快照跨机可比性未验证。以上均标为推断，不作为结论；外部会话写入 `reports/ISSUES.md` 的动机与最终处置由用户安排，未独立核实。

---

## 一、工具校验结果

| 检查 | 结果 |
|---|---|
| `quick-check.py` | **OK / findings 0**；Skills 40 · BLOCKER 0 · ERROR 0 · WARN 185（基线 199，新增 0） |
| `repo-lint.py --repo-root .` | 0 BLOCKER / 0 ERROR / 185 WARN（新增 0），exit 0 |
| `repo-metrics.py --snapshot` | 快照 `metrics/maintain-2026-11-12.json`；Frontmatter 40 valid / 0 missing |
| `prompt-metrics.py` | 16 workflows / 14 commands / 189,065 字符（≈47,266 tok）/ prefix_stable **16/16** |
| `context-audit.py --recent` | 759 消息；ACTIVE ≈394,093 tok / 1,000,000 = **39.4% GREEN**（P70 趋势观察，不作 token 目标） |
| `path-audit.py` | files 275 / refs 1,131 / placeholders 175 / known_debt 3 / **BROKEN 0** |
| `check.py --scope repo`（delta 建议） | 修复前 **FAIL：1 error**（`test_baseline` 断言 `11 != 10`）；**D1 修复后 PASS 0 error / 2 warning**（1454 项测试，详见第十节） |
| `check.py --scope environment` | PASS：4/4 执行、0 error / 0 warning；INFO `issue-pointers unverifiable=5` |
| `workflow-command-audit.py` | 16 workflows / 14 commands：**0 blocker / 0 error / 0 warning** |
| `extensions-lint.py` | **0 errors / 0 warnings**（本次 Scope 非 extensions，未用 `--fix-missing-log`） |
| `proposal-audit.py --refresh-index` | 索引刷新：107 份提案；0 gate error / 0 warn |
| CLI 单测 | 由 `check.py` 内置 `unittest discover` 执行（1448 项）；直接 `-m unittest discover -s cli/tests -t .` 会因目录不可导入报 `ImportError`，属调用方式不适用，**非仓库缺陷** |

### 指标对比（vs 2026-11-10 上期快照）

| 指标 | 上期 | 本期 | 变化 |
|---|---|---|---|
| Skills | 40 | 40 | = |
| Workflows | 16 | 16 | = |
| RFC | 14 | 14 | = |
| Governance | 69 | 69 | = |
| Templates | 28 | 28 | = |

变化原因：两次提交涉及 63 个文件（892 增 / 133 删），均为**内容修订**（默认产物根迁移到 `workspaces/_artifacts`、内容门禁扫描未跟踪文件、11-10 两项红灯修复与报告收口），没有新增或删除资产类别，故计数持平。上期快照时间戳 `2026-11-10T16:03:01.237307`。

---

## 二、巡检发现（按严重度）

### 高

**E-01 `check.py --scope repo` 语料基线红灯（D1 已修复）**
- 证据：`python3 tools/check.py --scope repo` exit 1；单独复现 `python3 -m unittest cli.tests.test_dev_setup_audit.TestRealCorpus.test_baseline -v` → `AssertionError: 11 != 10 : in-scope 数变化需人工复核作用域规则`。
- 根因：`cli/tests/test_dev_setup_audit.py:260` 把本机参考语料的项目数硬编码为 10。11-10 周检刚因新增 `202612-api-v3-conversion` 把 9 改成 10 并宣布 `check.py` 恢复 0 error（见 `reports/maintenance/MAINTENANCE-2026-11-10.md` §四）；11-12 语料又新增一个 in-scope 项目 → 11。git 工作树干净，非本轮引入。
- 判定与处置：D-REPRO（已复现）。巡检时按命令只报告未修；用户于 18:05 授权 D1 后**已结构性修复**（第十节）。这是「硬编码条数断言」在 11-03（W3）、11-10、11-12 的第三次同类漂移，故改为校验结构不变量而非再改一次数字。

### 中

**W-01 本地门禁不覆盖 Confluence storage XHTML 合法性**
`tr5-publish-20261111-213029.md` 记录：Markdown 表格里 `状态 ∈ {0, 1}` 被 pandoc 风格属性解析器误判，生成非法 `<td 0_="0," 1="1">`，Confluence 服务端报 `Error parsing xhtml`；而本地 `check_tr5` / `validate_tr5` **全部通过**。日志原话「本地门禁不校验 storage XHTML 合法性，只有 Confluence 服务端能发现」。这是门禁覆盖缺口，且是「本地全绿 ≠ 发布可用」的可复现证据。

**W-02 「改完才跑门禁、未先建基线」第三次复发且未固化**
`reg-source-pscode-20261111-204421.md` 自述：「本轮又一次『改完才跑门禁』，未先建基线。这是**第三次同类问题**，应固化为『改前先跑、改后再跑、对比差异』」。全仓检索 `governance/memory/` 与 `reports/proposals/`：`改前先跑` 0 命中、`建基线` 0 命中 → **确认未被 capture / machine-config / proposal 任一形式固化**。按 P71 logs recycle 属应分诊项。

**W-03 「新增产物未触发既有结论复核」未固化**
`db-change-accuracy-20261111-201020.md` 记录：上一轮把 DML 写进 §17 上线步骤，却没回头修 §4.4/§10/§15 的「数据库无变更」结论，造成同一文档自相矛盾；日志明确提炼「典型的『新增产物未触发既有结论复核』——应在新增 SQL 时就同步扫描」。全仓检索 `既有结论复核` / `新增产物` 在 memory 与 proposals 中 0 命中 → 未固化。

**W-04 资格考闸门的状态文档与现实并存矛盾**
`config/maintenance.yaml` 的 11-06 条 `last_findings` 写明「Run-Binding 机制已被独立审查判定 FAIL（B1）……当前资格考 gate 机制待重新修复，**不得作为有效安全保证**」；而仓库已有 `6be3891 feat(maintenance-exam): run-binding`，当前实现把 `run_id` 与私有 `seed` 分离、fixture 由 seed 派生并用 `_fixture_consistent` 校验，本轮考试亦 `5/5 binding_ok=true`。11-10 报告 L2 已记录 `RUN-BINDING-CLOSURE-ASSESSMENT-2026-11-08.md` 正文「未获独立复核 / 不提供真实性保证」与放行依据自相矛盾，**标为未修、仅记录**。结论：文档状态滞后于实现，需一次独立复核后统一口径；本轮不擅自宣布 gate 已「安全有效」。

**W-05 提案池积压持续**
`proposal-audit --json`：107 份 = 86 Implemented / 3 Approved / 18 Proposed → **21 份未闭合**，另 4 个 open action items、17 个 issues。11-10 报告决策简报已警示「18 个开放提案长期悬挂，提案池正在失去分诊价值」，两天后数字未变。逐项处置见第六节。

### 低 / 信息

- **W-06** `check.py --scope environment` 报 `issue-pointers[reachability]: unverifiable=5`（INFO 级，0 error），未逐条核实，记为观察项。
- **W-07** context-audit ACTIVE **39.4%**，距 GREEN 上限 40% 仅 0.6 个百分点；759 条消息、无 compaction。仅为 P70 趋势观察，不作 token 目标。
- **W-08** `logs/` 共 441 份，11-10 周检时 408 份，两天 +33 份；季度归档压力上升（本轮不归档）。
- **I-01** `AGENTS.md` 与 `projects/` 位于 **workspace root** 而非 ai-system 内，按命令 Path Anchor 解析正常，不是缺失；`env.yaml` 全仓 0 命中，是否已由其他机制替代未核实（推断，不作为结论）。

---

## 三、一致性抽查结论（逐项）

| # | 抽查项 | 结论 | 证据 |
|---|---|---|---|
| 1 | `workflows/*.md` 九节顺序与术语 | **通过** | 16 份均为 `Purpose→Runtime→Phases→Preconditions→Inputs→Context→Outputs→Exit Criteria→Next`；`review.md` 的 `When to Use` 是 `workflows/README.md:148-150` 明确允许的可选节（插在 Purpose 后、不打乱必选节） |
| 2 | `config/workflows/*.yaml` 最小注册表 | **通过** | 17 个 yaml 均为 `name/workflow/runtime` 三键；`inputs/outputs/next` 回胖 grep **0 命中**，A1 未复发 |
| 3 | 引用路径与 junction/symlink | **通过** | `governance/standards/`、`loaders/`、`templates/prompts/`、`cli/commands/`、`governance/memory/drafts/` 均存在；`AGENTS.md`、`projects/` 在 workspace root 解析正常 |
| 4 | 文档对照现实 | **部分** | `OPERATIONS.md` 章节（1.7 / 1.8 / 9.1–9.4）与实际布局一致；但 W-04 的状态文档矛盾未闭合 |
| 5 | `.aic-state.yaml` 状态卫生 | **通过** | 10 个项目引用 + `last_project=202612-agent-mcp-optimize` 目录全部存在 |
| 6 | run-log coverage | **通过（含历史遗留）** | 当前 `git status --short` = 0 条未提交变更，无需归属标注；但 11-10 报告 §84 记录 `6be3891` / `65d3b44` 两提交在 `logs/` 无 11-08 当日记录，属历史缺口，本轮不补写 |
| 7 | 提案遗留 | **见第六节** | `proposal-audit --refresh-index` 已跑，0 error / 0 warn；21 份未闭合 + 4 个 `- [ ]` 逐项给出处置 |
| 8 | Runtime 引用与 Preconditions/Next 链 | **通过** | `workflow-command-audit` 16 workflows / 14 commands → 0 blocker / 0 error / 0 warning；`check.py` workflow 相关项 0 error |
| 9 | 扩展仓健康 | **通过** | `extensions-lint.py` 0 errors / 0 warnings；本次 Scope 非 extensions，未做 `--fix-missing-log` |

---

## 四、修复动作与建议清单

**本轮修复 1 项（D1，用户 18:05 授权）**，另有 2 项就地收口（报告脱敏、索引登记）。巡检阶段按命令只报告；用户授权后实施 S1。以下其余条目仍为**建议**，未落地。

| 编号 | 建议 | 级别 | 证据 | 是否需确认 |
|---|---|---|---|---|
| S1 | 将 `test_dev_setup_audit` 的语料数量硬编码改为结构性断言（必备项集合 + 三态封闭 + 数量下限），并加 6 项回归用例 | L1 | E-01；11-03 W3、11-10、11-12 三次同类漂移 | **已落地（D1）** |
| S2 | `check_tr5` / `validate_tr5` 增加 storage XHTML 良构校验（至少拦 `{a, b}` 形态的属性误解析） | L2 | W-01；11-11 线上发布失败 | 是 |
| S3 | 把「改前先跑门禁建基线、改后再跑对比差异」写入 `governance/standards/` | L2 | W-02；日志自述第三次 | 是（D2） |
| S4 | 把「新增产物触发既有结论复核」写入报告写作检查表 | L2 | W-03 | 是 |
| S5 | 独立复核 run-binding 后统一 `last_findings` / 11-08 评估文档 / 实现的口径 | L2 | W-04 | 是（D3） |
| S6 | 对 18 个 Proposed 做一次季度分诊（defer / reject / implement 三选一） | L2 | W-05 | 是 |
| S7 | 季度归档 `logs/`（441 份，两天 +33） | L2 | W-08 | 是 |

---

## 五、quick-check 趋势

22 份快照，自 2026-09-24 至 2026-11-12 **全部 `OK / findings 0`**；近 10 次（10-22、10-25、10-26、10-29、11-02、11-03、11-06、11-07、11-10、11-12）连续 OK。趋势无劣化；`repo-lint` WARN 185（基线 199，新增 0）同样无新增。

---

## 六、提案状态与逐项处置

`proposal-audit.py --json`：107 份 = **86 Implemented / 3 Approved / 18 Proposed**；4 个 open action items；17 issues；0 gate error / 0 warn。

**3 份 Approved → implement（待排期）**：`P102-AIC-TRUSTED-EVENT-COLLECTION`、`P106-PENDING-DECISION-AGGREGATE-VIEW`、`P110-USER-SUGGESTION-EVALUATION`。

**18 份 Proposed → defer（季度回顾，逐项）**：

| 提案 | 处置 | 提案 | 处置 |
|---|---|---|---|
| P107-RETRO-ABSORPTION | defer | P108-WRITING-LEVERS-ABSORPTION | defer |
| P111-MENU-LONG-LIST-VIEWPORT | defer | P113-SKILL-CONTENT-QUALITY-DIMENSIONS | defer |
| P67-STRUCTURAL-SMELL-CAPABILITY | defer | P68-WORKQUEUE-HANDOVER | defer |
| P73-CODE-REVIEW-HISTORY-REENTRY | defer | P75-RUNTIME-TEMPLATE-SIZE-GOVERNANCE | defer |
| P77-HINDSIGHT-EVALUATION | defer | P83-RELEASE-REPORT-COVERAGE-GATE | defer |
| P84-ARCHIVE-PROPOSE-LITE-FULL-TIER | defer | P85-SPEC-TOOL-ABSTRACTION-LAYER | defer |
| P86-ARCHIVE-KNOWLEDGE-BOOTSTRAP | defer | P89-REGISTRY-GOVERNANCE-V1 | defer |
| P92-CODE-REVIEW-REQUIREMENT-BRANCH-DEFAULT | defer | P93-SESSION-HANDOFF-GOVERNANCE | defer |
| P94-KNOWLEDGE-CLASSIFICATION-IDENTIFIER-SCOPE | defer | P95-TRIAGE-GOVERNANCE-LANES | defer |

**4 个 `- [ ]` 逐项处置**：
- `P22-WSL-ENVIRONMENT-INTEGRATION.md:144`（`repo_path_for` 收口）→ **defer**：已标注季度候选 C，P58 后剩余为收口工作，触发条件未到。
- `P26-MAIN-CHAIN-BRANCH-RULE.md:52`（分支扩展 provider）→ **defer**：按需、契约已预留，无当前需求。
- `P28-CHANGE-ID-GENERATION.md:46`（D：AI 可选生成）→ **defer**：原文已注明触发条件未到（不引入 wizard LLM）。
- `P65-C2-PROFILE-SEMANTICS.md:298`（C2 按需引入 IDEA 引擎基线）→ **defer**：条件为「业务侧提出门禁须与 IDE 行为同源」，未发生。

**86 份 Implemented** → 无需动作。

---

## 七、P71 5.9 计数与运行分母

| 计数 | 值 | 说明 |
|---|---|---|
| generated | 0 | `governance/memory/drafts/` 为空（0 个候选） |
| triaged | 0 | 无候选可分诊（分诊流程仍已执行） |
| promoted | 0 | 无来源核验通过的候选；未把任何 Inbox 内容当作知识引用 |
| redirected | 0 | 无 |
| discarded | 0 | 逐条丢弃理由：**none**（无候选，故无丢弃） |
| `<machine>` | `<machine-id>` | WSL 内 hostname；历史快照在 `<machine-id>` |

**运行分母快照**：`metrics/by-machine/<machine-id>/knowledge-runs.jsonl`（本轮 append）。水位 `20260929-170742`，仅计水位之后、按 family 规则归类的四类被埋点日志：**develop 34 / review 16 / bugfix 0 / change-impact 5 = 55**，较 11-10 的 51 增 4（`change-impact-20261111-190450.md`、`develop-20261110-201500.md`、`develop-20261112-165853.md`、`review-20261112-175302.md`）。`files` 字段逐字保留 55 个文件名以便审计。

**logs recycle 分诊**：扫描 11-10 之后 31 份新日志，240 条观察标记行 / 212 个不同行。recurring（≥2）簇主要是同批 TR5 任务的模板行（`validate_tr5.py` errors/warnings/infos 全空 ×9、`check_tr5.py` 0 FAIL/0 WARN ×8、节标题 ×8/×4）→ 判为同日同项目重复叙述，**不 capture**。识别出 **3 条实质且未被固化的反复观察**（W-01 / W-02 / W-03）→ 按 OPERATIONS §11 仅给建议，**0 capture / 0 machine-config / 0 proposal 落地**，等待 D2 裁定。跳过所有单次瞬时项。

**2.5 AI 系统健康（内部阶段）**：`analysis` 工作流作为维护内部阶段执行，未开菜单入口。四个分析面由本轮实测覆盖——Context（delta CHANGED、2 提交 / 55 文件）、Structure（16 workflows / 40 skills / 69 governance、九节与注册表合规）、Dependency（path-audit 1,131 refs / 0 broken、workflow-command-audit 0/0/0）、Consistency（第三节 9 项）；Quality 与 Recommendations 并入第二、四节。

---

## 八、本次运行产生的文件与副作用

| 文件 | 说明 |
|---|---|
| `reports/maintenance/MAINTENANCE-2026-11-12.md` | 本报告（骨架由 `maintain-report.py --date` 生成，P98 gate 放行） |
| `logs/maintain-20261112-175822.md`（workspace root） | per-run 运行诊断记录 |
| `metrics/quick-check-2026-11-12.json` | 会话启动快照（仓库外，工具自动写） |
| `metrics/maintain-2026-11-12.json` | 本轮指标快照（仓库外） |
| `metrics/prompt-2026-11-12.json` | prompt-metrics 自动记录 |
| `metrics/maintenance-exam-20261112-175126-4812ede2.json` | 资格考通过记录（run-binding 指纹） |
| `metrics/by-machine/<machine-id>/knowledge-runs.jsonl` | P71 分母快照（append 一行） |
| `temp/maintain-exam/` | 资格考 fixture、run-id.json、answers.json（运行时状态） |
| `config/maintenance.yaml` | 按 health.md 更新 `last_run` / `mode` / `last_findings`；`next_maintenance` 保持 11-17（on-demand 不重置周检节奏，沿用 11-03 先例） |
| `reports/PROPOSALS.md` | `proposal-audit --refresh-index` 刷新索引（0 diff 类刷新） |
| `cli/tests/test_dev_setup_audit.py` | **D1 代码改动**：+103 行（结构性断言 + 6 项回归），唯一改动的代码文件 |
| `reports/README.md` | 补登本轮维护报告索引（消除 1 条 WARN） |

**未做**：未提交、未 push、未建分支、未删除任何既有文件、未修改任何生产代码。`maintain-delta.py --record` 已在 D1 修复、门禁收口后执行（`head=3f5c7ffad6b3`，复检 `NO_CHANGES`）；此前暂缓的原因已消除。

---

## 九、结论

核心资产与门禁整体健康；复发性红灯 E-01 已按用户授权结构性修复并验证收口（`check.py` 双 scope 均 0 error）。仍有 **3 条未固化的反复经验（W-01～W-03）** 与资格考状态口径矛盾（W-04）。本轮是 on-demand 只读巡检 + 报告 + 一次授权修复；待决策收敛为 D2 / D3 两项，均未落地。

*语言门禁（P45）：见文末验证附注。*

---

## 验证附注

- P45 语言门禁：`python3 tools/language-gate.py reports/maintenance/MAINTENANCE-2026-11-12.md` → `locale=zh verdict=PASS cjk_ratio=0.53`，exit 0。
- `config/maintenance.yaml`：`yaml.safe_load` 通过（89 条 findings），折叠块标量内容行 2 空格缩进；`python3 -m tools.checks.config_yaml` 无错误输出。
- 资格考 gate：`maintain-report.py --date 2026-11-12` 正常生成骨架，证明本轮 `passed=true` 且 run-binding 指纹可验证。
- 报告与诊断记录均已同步一份到当前会话工作区供查阅。
- D1 落地后复跑：`check.py --scope repo` **PASS 0 error / 2 warning**、`--scope all` **PASS 0 error**、`quick-check` OK；详见第十节。


---

## 十、D1 落地补记（18:05–18:17，用户授权）

用户于 18:05 拍板「结构性修基线」。本节记录授权后的实际改动与验证；第一～九节保留 17:58 巡检时点状态。

### 10.1 改动内容（唯一代码文件）

`cli/tests/test_dev_setup_audit.py`（+103 行；`cli/tests/` 不在 `config/protected-paths.yaml` 保护清单内）：

- 删除 `self.assertEqual(len(results), 10, ...)` 数量硬编码。
- 新增模块级三态封闭集合（取值直接来自 `tools/dev-setup-audit.py` 的 `context_state` / `mapping_state` / `branch_state`）：`context {valid, missing, empty, malformed}`、`mapping {ok, missing, keys-missing, path-absolute}`、`branches {ok, legacy, unclassified, missing}`；新增 `corpus_violations(results)` 返回违规描述列表。
- `test_baseline` 改为 4 条结构断言：`corpus_violations(results) == []`、必备参考项 `reference <= set(by_id)`、`len(results) >= len(reference)`、skip reason 集合精确相等；**原有 7 条逐项断言一字未改**。
- 新增 `TestCorpusStructure` 共 6 项回归：任意语料规模（4/5/11/20）、真实临时语料从 2 项增至 3 项、全部合法状态、拒绝越界 context / mapping+branches / 零卡项目。
- **判定面只增不减**：原来只校验 4 个具体项目 + 总数，现在校验**每一个** in-scope 项目的三态合法性；新增项目不再触发红灯，但非法状态会被捕获。

### 10.2 验证（本轮新跑，带退出码）

| 命令 | 结果 |
|---|---|
| `python3 -m py_compile cli/tests/test_dev_setup_audit.py` | OK |
| `python3 -m unittest cli.tests.test_dev_setup_audit -q` | **Ran 29 tests OK**（原 23 + 新 6） |
| `python3 -m unittest cli.tests.test_desensitize -q` | Ran 9 tests OK |
| `python3 tools/check.py --scope repo` | **PASS 0 error / 2 warning**（1454 项测试，repo 33/33） |
| `python3 tools/check.py --scope all` | **PASS 0 error**（repo 33/33 + environment 4/4；索引补登前为 3 warning） |
| `python3 tools/quick-check.py` | `findings: 0 / verdict: OK` |
| `python3 tools/maintain-delta.py --record` | `head=3f5c7ffad6b3 date=2026-11-12`；复检 `verdict=NO_CHANGES` |
| `python3 tools/language-gate.py`（本报告） | PASS（locale=zh） |

### 10.3 两处就地收口

- **脱敏**：首版报告写入了本机用户名与机器名，`desensitize` 门禁报 4 处命中（`D1 local-hostname` / `D3 local-username`）→ 已替换为 `<machine-id>` / `<user>`，隔离验证 `test_desensitize` 9/9 OK。
- **索引**：新报告未在 `reports/README.md` 登记导致 1 条 WARN → 按 11-10 行格式补登，WARN 3→2（仅剩既有开放提案与 open action items）。

### 10.4 并发写入插曲（非本轮引入，本轮不处置）

18:09 前后另一会话向 `reports/ISSUES.md` 追加 4 条 ISSUE（registry 17→21、open 11→15），触发 `test_issue_pointers` / `test_proposal_audit_issues` 的 3 个硬编码快照断言失败，使 `check.py` 临时报 1 error。用户说明该登记属误操作并已安排处理；回退后 `grep -c ISSUE-20261112 reports/ISSUES.md` = 0，复跑全量门禁全绿。**本报告不把它列为本轮缺陷，也未改动该文件或那 3 个测试**；若后续仍复现，可另案按同族「结构性断言」思路处置。

### 10.5 最终状态

D1 已闭环；`--record` 已推进基线；待决策收敛为 **D2（固化三条反复经验）/ D3（统一 Run-Binding 口径）** 两项，均仍为建议、未落地。本轮未提交、未 push、未建分支。
