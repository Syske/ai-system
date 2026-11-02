# Change Proposal: P111 — 菜单长列表视口跟随（CLI 长列表可达性）

| Field | Value |
|---|---|
| Status | **Proposed** |
| Type | Structural（共享菜单核心 `cli/utils/menu/` 交互行为变更；零提示词 / 零模板 / 零门禁变更） |
| Author | AI Maintainer |
| Created | 2026-10-30 |
| Reference | 用户投诉「`aic` 看不见 syskedown」（2026-10-30）→ 立案调研 `reports/assessments/MENU-LONG-LIST-ASSESSMENT-2026-10-30.md`；pty 行为实证（见 §1） |
| Process | OPERATIONS §12 Change Management |

---

## 1. Problem

`aic` 的长列表菜单在「每屏上限 + 输入过滤」下，超出上限的选项**不可见、也不可达**。

实测（2026-10-30，pty 驱动真实菜单组件，15 项 / 上限 10）：

| 操作 | 期望 | 实测 |
|---|---|---|
| 连按 ↓ 12 次 + Enter | 选中第 13 项 | **index 2**（`12 % 10`，在可见 10 项内回绕） |
| 数字键 `1` `4` + Enter | 直达第 14 项 | **index 3**（"4" 被当作 `visible[3]`） |
| 非 TTY 同场景输 `14` | 第 14 项 | **index 13**（交互/非交互不对称） |

规模：技能菜单 **42** 项 / 上限 20（隐藏 22）；`Projects` 多选回退 **81** 项 / 上限 10（隐藏 71）。
技能菜单每次 `aic-skill` 都处于隐藏态，是本提案的主要影响面。

## 2. Root-Cause

三个机制缺陷叠加（均在本仓 `cli/utils/menu/`）：

1. **窗口不可移动**：`_visible_indices` 无过滤时返回 `selectable[:max_visible]`；键盘处理段以
   `visible[(pos±1) % len(visible)]` 在**可见子集内循环**，Home/End 亦取 `visible[0] / visible[-1]`，
   隐藏项永远出不去（`select.py`、`multi.py` 同名逻辑）。
2. **编号语义自相矛盾**：交互路径 `1 <= n <= len(visible)`，非 TTY fallback `1 <= n <= len(selectable)`。
3. **渲染不感知终端高度**：`_frame` 清屏 + 全量重绘，全仓 0 处 `get_terminal_size`；因此上限只能靠
   人工设定（实测 20 项 = 24 行帧高，而本机终端 24 行，已顶满）。

2026-08-18（`254cfe5`）与 2026-09-11（每屏 20「用户需求」）两次决策只解决**渲染体积**，
未涉及可达性，故不构成「过滤已足够」的证据。

## 3.1 外部成熟实践

**采纳**（均有可查出处）：

| 实践 | 出处 | 采纳什么 |
|---|---|---|
| 视口高度上限 + 窗口跟随光标 | [charmbracelet/huh `field_select.go`](https://github.com/charmbracelet/huh/blob/main/field_select.go)（`minHeight=1 / defaultHeight=10`、`viewport.Model`、`ensureCursorVisible()`）、[PR#749](https://github.com/charmbracelet/huh/pull/749) | 窗口尺寸与「选择移动带动窗口」的语义；本仓 `visible` 由"前 N 项"改为"以 `idx` 为中心的窗口" |
| 页大小默认 7–10、可配置 | [go survey README](https://github.com/AlecAivazis/survey/blob/master/README.md)（"limited to showing 7 options at a time"）、[@inquirer/select](https://github.com/SBoudrias/Inquirer.js/blob/main/packages/select/src/index.ts)（`pageSize=7`、`usePagination`） | 默认窗口取 10（本仓中文标签行宽偏大，取上限档而非 7） |
| 视口滚动优于页号导航 | [prompt_toolkit #1065](https://github.com/prompt-toolkit/python-prompt-toolkit/issues/1065)（`ScrollablePane` + `ScrollOffsets`）、[#1973](https://github.com/prompt-toolkit/python-prompt-toolkit/issues/1973)（Up/Down/PageUp/PageDown 滚动） | 只引入窗口跟随；PageUp/PageDown 作为可选加速，不进本期 |
| 非滚动选择器的失效形态（反例） | [hermes-agent #11583](https://github.com/NousResearch/hermes-agent/issues/11583)（光标落到可见区外 → 无法导航、无法选中） | 用作本问题的同型反证，说明「有上限但窗口不动」是已知失败模式 |

**不采纳**（逐条给理由）：

| 不采纳 | 理由 |
|---|---|
| fzf 式「过滤优先」交互重写（[fzf Reference](https://junegunn.github.io/fzf/reference/)） | 前提不成立：本仓最大菜单 42 项，远低于"过滤优先"的适用规模（数百项以上）；重写交互模型会取代现有 type-to-filter + 非 TTY 降级两套已测能力，成本与风险显著高于收益 |
| 页码跳转（输入第 N 页 / 页码留痕） | 检索到的 7 个主流实现均无此交互（分页仅指页大小）；本仓无审计场景需要"分页留痕"，属引入无消费者的复杂度 |
| 抬高每屏上限 | 与实测冲突：20 项 = 24 行帧高 = 本机终端高度；抬高即溢出，`_frame` 清屏重绘会把标题滚出屏幕 |
| 上限写入 `config/` 配置 | `config/` 属受保护路径；一个尚无第二种取值的参数不值得开口子（最小改动原则） |
| 替换菜单技术栈（改 questionary/textual） | 2026-08-08 已评估：prompt_toolkit 手写层功能达标、且已有非 TTY 降级（questionary/textual 无等价物），`reports/assessments/CLI-STANDARDIZATION-ASSESSMENT.md` §8 结论为"不推荐替换" |

**映射**（落到哪一层、复用什么、受何约束）：

- 落在 **CLI 表现层**（`cli/utils/menu/select.py` + `multi.py`），不触碰 Runtime / Workflow / Standards；
- 复用既有 `max_visible` 参数语义（窗口长度）、既有 `_visible_indices` 过滤路径、既有 pty 测试手段；
- 受既有约束：①单选/多选必须对称（P90「菜单对称过滤」）；②非 TTY fallback 行为不变；③不新增按键识别（`keys.py` 不动）；④语言门禁（用户可见文案中文）。

## 3. Options

| 方案 | 内容 | 成本 | 风险 | 判定 |
|---|---|---|---|---|
| **A 视口跟随 + 全量编号** | `visible` = 以 `idx` 为中心的窗口；箭头/Home/End 遍历全表；数字键按全量编号 | 中（两文件对称，各 ~30–40 行） | 动共享核心，需 pty 回归 | **推荐** |
| B 页码式分页 | 新增 PageUp/PageDown + 页码指示 + 页状态 | 中高 | 需扩 `keys.py` 按键面；可发现性差；与过滤态交互复杂 | 不采纳 |
| C 抬高上限 / 按活跃度排序 | 上限 20→50；或按 `.aic-state.yaml` 最近使用排序 | 低 | 24 行终端已顶满；只推迟问题 | 不采纳 |
| D 过滤优先重写 | 边输边收敛，结果即选项 | 高 | 取代已测能力；当前规模不需要 | 不采纳 |
| E 仅保留截断提示（现状） | 有上限 + 提示 + 过滤 | 0 | 可达性缺陷仍在（§1 实测） | 不足 |

## 4. Recommendation

采纳 **A**（视口跟随 + 全量编号），分两步落地：

- **P1**：`multi.py` 先行（技能 42/20 每次必遇），随后 `select.py` 对称；帧高恒定 = 窗口长度。
- **P2**：窗口长度由 `shutil.get_terminal_size()` 推导（默认 10 / 下限 8 / 上限 20），并把项目菜单
  权宜值回落——**P2 必须在 P1 之后**：P1 未落地时下调上限会重新隐藏且不可达。

## 5. Proposed Changes

| 项 | 内容 |
|---|---|
| 改动文件 | `cli/utils/menu/select.py`、`cli/utils/menu/multi.py`、`cli/tests/test_menu_package.py`（或新增测试文件） |
| 不改动 | `keys.py`、`config/`、`tools/`、workflow/runtime 契约、`check.py` |
| 行为变更 | ①窗口随选中项移动，遍历全 `selectable`；②箭头/Home/End 全表可达；③数字键全量编号；④帧高恒定；⑤过滤与非 TTY 路径不变；⑥过滤态不显示截断提示 |
| 不实施 | 页键、页码、配置化上限、菜单栈替换 |

## 6. Validation Plan

| 项 | 判据 |
|---|---|
| 可达性 | 42 项菜单连按 ↓ 41 次到达末项且始终可见；`1..42` 数字直达 |
| 对称性 | `select` 与 `multi` 行为一致（同场景同结果） |
| 不变式 | 帧高 = 窗口长度（与列表总长无关）；过滤态无截断提示 |
| 回归 | 全量单测（现 1463）+ 新增约 8 例；`check.py` PASS；`repo-lint` new=0 |
| 端到端 | pty 驱动真实 `aic` 首屏与 `aic-skill` 菜单，验证隐藏项可达 |

## 7. Risks

| 风险 | 缓解 |
|---|---|
| 动共享菜单核心影响 14 个 `choose` 调用点 | 只改窗口计算与导航边界，不改签名/返回值；两个文件对称改并共用同一测试 |
| 过滤态与窗口态切换处出现游标丢失 | 新增"过滤→清空→窗口复位"用例；pty 演练覆盖 |
| 大终端下窗口过大导致菜单过长 | P2 上限 20 兜底；如需更大另立提案 |

---

## Review Log

| Reviewer | Decision | Date |
|---|---|---|
| User (AI Maintainer operator) | **Pending** | 2026-10-30 |

---

## 附 A. 立案前工作树状态（诚实披露）

立案时尚有**未提交**改动存于工作树，均未纳入本提案的实施声明：

```text
 M cli/utils/menu/select.py                  截断提示 + 过滤态守卫（P111 §5 行为变更⑥的前置）
 M cli/services/wizard/selection.py          项目菜单上限 10→20（P1 未落地时的权宜值）
?? cli/tests/test_project_menu_visibility.py 5 例可见性守卫
 M reports/assessments/MENU-LONG-LIST-ASSESSMENT-2026-10-30.md  立案调研（含 F1 数据更正、F4 实证）
 M reports/README.md                          索引登记
 M cli/tests/test_dev_setup_audit.py          更早的独立事项（D1-γ 基线）
 M reports/ISSUES.md                          更早的独立事项（ISSUE-20261030-01）
```

处置口径（待用户裁定）：(a) 保留为「立案前最小修正」，在实施记录中追溯申报；或
(b) `git stash` 暂存至本提案批准后再落地。二者择一，不并存。
