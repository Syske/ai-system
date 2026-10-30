# check.py 可移植性诊断（运行时检查对 ai-system 的污染）

| 项 | 值 |
| --- | --- |
| 类型 | Assessment（诊断报告，非提案；不授权任何改动） |
| 日期 | 2026-10-30 |
| 触发 | 用户观察「现在的运行时检查影响了 ai-system」；此前 `check.py` 因 `ISSUE-20261030-02` 一度转红 |
| 范围 | `tools/check.py` 及其 33 个检查条目的**输入依赖与判决可复现性** |
| 状态 | 诊断完成，分层方案已成形；**未立案、未改动任何文件** |

---

## 1. 结论摘要

同一份仓库内容，**在"有工作区的本机"跑出 0 error，在"只有仓库"的干净副本跑出 8 error**。
判决不可移植，污染源全部是运行时 / 机器本地状态，与代码正确性无关。

- 33 个检查条目中，**5 类**依赖仓外状态（3 类会 FAIL、2 类仅 WARN），**其余 28 项在干净副本直接通过**。
- 根因不是"检查写错了"，而是 **check.py 把两类不同性质的判定混在一个判决里**：
  「仅凭跟踪内容可复现的仓库检查」与「依赖本机工作区/指标/扩展的运行时检查」。
- 建议按**可复现性**分层（Lane A / Lane B），并把"干净副本 0 error"写成可机械复核的不变量。
- 分层**只解决可移植性**，不解决诊断计数断言与归因问题（见 §6 边界表）。

## 2. 实测证据

**方法**：`git archive HEAD` 导出到隔离目录（无 `workspaces/`、`projects/`、`logs/`、`metrics/`、`.git`、`extensions/`），执行 `tools/check.py`。

| 环境 | 结果 |
| --- | --- |
| 本机（完整工作区） | `PASS: 2 warning(s)`，0 error |
| 干净仓库副本 | `FAIL: 8 error(s), 5 warning(s)` |

干净副本的 8 个 error：

| 条目 | 报错 |
| --- | --- |
| `issue_pointers` | 4 × `path not found: logs/…`（`logs/scan-20261016-184105.md`、`logs/change-impact-20261014-160436.md`、`logs/maintain-20261022-172114.md`）+ 1 × `commit d2e6a35 not verifiable in declared repo(s) ['ai-system', 'main']` |
| `path_audit` | `3 broken path reference(s)` |
| `cli tests` | `test_secret_scan.RealRepositoryTests` 2 例（覆盖断言依赖未跟踪文件） |

干净副本的 5 个 warning 中，属于污染信号的两条：
`protected-paths: not a git work tree`、`bugfix-modes.yaml [hotfix]: parser 'hotfix-branch-parser' not verified — extensions/ unavailable`。

复现命令：

```bash
tmp=$(mktemp -d) && mkdir -p "$tmp/ai-system" \
  && git -C ai-system archive HEAD | tar -x -C "$tmp/ai-system" \
  && (cd "$tmp/ai-system" && python3 tools/check.py | tail -6)
```

## 3. 污染清单（依赖 × 缺失语义）

| 检查条目 | 依赖的仓外状态 | 干净环境 | 缺失时语义（现状） | 应有语义 |
| --- | --- | --- | --- | --- |
| `issue_pointers`（指针**可达性**） | `<ws>/logs/`、`projects/`、`workspaces/*/worktrees`、git 提交 | 5 FAIL | FAIL | SKIP(reason) |
| `path_audit`（**跨根**引用） | `metrics/`（机器本地） | 3 FAIL | FAIL | SKIP(reason) |
| `cli tests` → `test_secret_scan` 真实仓覆盖 | 未跟踪文件 `governance/memory/coding-memory.md` | 2 FAIL | FAIL | 仅断言跟踪文件 |
| `protected_paths`（删除检测） | `.git` 工作树 | WARN | WARN | 允许（不 FAIL） |
| `bugfix_modes`（provider 验证） | `extensions/` | WARN ×2 | WARN | 允许（不 FAIL） |

其余 28 项（registry/frontmatter/workflow-size/branch-parser/commands/outputs-convention/repo-lint/reports-scope/phase-contract/secret-scan 的常规扫描等）在干净副本通过，说明分层是**局部归类**，不是全盘重构。

## 4. 两处实体病灶（"运行时渗进仓库"的具体形态）

| 病灶 | 证据 | 性质 |
| --- | --- | --- |
| 运行记录写进仓库配置 | `config/maintenance.yaml` 正文 3 处引用 `metrics/maintenance-exam-20261019-185145.json`、`…20261025-135850.json`、`…20261025-175848.json`，被 `path_audit` 当成路径引用 | 机器本地产物被写进跟踪文件 → 任何干净检出必红 |
| 测试基座依赖未跟踪文件 | `test_secret_scan.RealRepositoryTests` 要求扫描覆盖 `governance/memory/coding-memory.md`；该文件**未跟踪**（跟踪的是 `governance/memory/ai-system/coding-memory.md`），属本机残留 | 断言对象不在版本库中，换机器即失效 |

## 5. 为什么这是结构性问题（历史同类）

| 事件 | 形态 |
| --- | --- |
| `test_task_card_baseline` 曾假红 | 测试把扫描范围指向 `<workspace>/.../cards`，本机工作区一变即红；根因是"扫描范围未收敛"，与实现缺陷无关 |
| P91 实施记录断言 `unverifiable=0` | 注册表内容增长后需人工改数（0 → 4 → 一度 6），基线随内容漂移 |
| 本报告 §2 | 换个环境跑同一 commit，判决从 0 error 变 8 error |

共同点：**判定的输入跨越了"版本库边界"**——一端是跟踪内容，另一端是本机运行时状态或漂移计数，却被压进同一个红/绿判决。

## 6. 分层设计（建议，未实施）

按**可复现性**切，不按目录切。

| Lane | 定义（可机械判定） | 成员示例 | 缺失外部件 |
| --- | --- | --- | --- |
| **A · ai-system-check** | 仅凭 `git archive` 内容即可复现；输入 = 跟踪文件 + 仓库内路径 | registry / frontmatter / workflow-size / branch-parser / commands / outputs-convention / repo-lint / reports-scope / phase-contract / secret-scan（仅跟踪文件）/ **issue_pointers 的格式与解析部分** | 不适用 |
| **B · runtime-check** | 需要 `<workspace>`、`projects/`、`logs/`、`metrics/`、`.git`、`extensions/` | **issue_pointers 的指针可达性解析**、path_audit 跨根引用、protected_paths 删除检测、bugfix provider 验证、工作区任务卡扫描 | SKIP(reason)，**不得计 FAIL** |

**A 层的定义性判据**（把"是否被污染"变成机器可测）：

```bash
git -C ai-system archive HEAD | tar -x -C /tmp/a \
  && (cd /tmp/a && python3 tools/check.py --lane=a)   # 必须 0 error
```

**关键点：`issue_pointers` 必须按检查拆，而非按模块归层**——注册表格式/解析/计数一致性属 A（注册表是跟踪内容），指针可达性属 B（本质是环境判定）。`path_audit` 同构：仓库内引用 → A，跨根引用 → B。

## 7. 边界：分层能治什么、治不了什么

| 根因 | 分层的作用 |
| --- | --- |
| 本机状态污染判决（含 `test_task_card_baseline` 同类假红） | ✅ 根治：缺失即 SKIP，A 层可在任意机器复现 |
| 写作端校验前移 | ◐ 半个：A 层可作 CI 前置；可达性校验仍属 B |
| 诊断计数被当精确断言（`unverifiable=4`） | ❌ 不解决：注册表在 A 层，仍随内容漂移 |
| 红灯无归因（INFO 只出聚合数） | ❌ 不解决，仍需输出「记录ID:+N」 |
| 并发共享注册表 | ❌ 不解决（共享的是仓库文件，非运行时状态） |

结论：**分层解决可移植性；断言形态与归因需另立一批**，两者不应合并为一个提案。

## 8. 建议实施路径（待裁定）

| 步 | 内容 | 验收 |
| --- | --- | --- |
| 1 | 立 P 提案（分层）：A/B 归类 + `--lane` 开关（默认 `all` 保持现状）+ 缺失语义改 SKIP | Review Log Approved |
| 2 | 归类实施 | 本机 `--lane=all` 与今日一致（0 error / 2 warn） |
| 3 | 修两处病灶（§4）：`config/maintenance.yaml` 的 metrics 引用去路径化；`test_secret_scan` 只断言跟踪文件 | 干净副本 `--lane=a` → **0 error** |
| 4 | 把「干净副本 A 层 0 error」写成文档化不变量 | 一行命令可复核 |
| 5 | 诊断计数断言与归因（`unverifiable` 名单化 + 归因输出） | 另立提案，独立评审 |

**风险**：分层后可能出现"A 层红、本地全绿被忽视"。缓解：`--lane=all` 默认仍以 A 层失败为红；B 层只降级为 SKIP，**不降级 A**。

## 9. 未决事项

1. 是否立案（分层作为独立提案，与 P111 菜单提案并列）；
2. §4 两处病灶是否并入首批（不修则 A 层永远红，分层的验收无法成立）；
3. 诊断计数断言/归因是否确认单独一批。
