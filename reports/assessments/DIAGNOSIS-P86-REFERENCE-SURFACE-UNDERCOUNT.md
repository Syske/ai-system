# Finding: P86 引用面估算方法失效（提案需重做）

| Field | Value |
|---|---|
| Status | **Open**（发现于 P86 实施阶段，实施已回退） |
| Type | 提案方法缺陷（Method Defect） |
| Found | 2026-10-13 |
| Subject | `reports/proposals/P86-ARCHIVE-KNOWLEDGE-BOOTSTRAP.md` |
| Impact | P86 §1.4 / §5.2 的核心前提不成立，**不可按现稿实施** |

---

## 1. 现象

P86 提案列出 **13 项引用改写**。实施前全量复扫得 **8 个文件约 30 行**，其中 4 个文件提案**完全未列**：

| 提案未列的文件 | 行数 |
|---|---|
| `workflows/README.md` | 6 |
| `README.md` | 3 |
| `governance/memory/MEMORY_GUIDELINES.md` | 3 |
| `skills/README.md`（提案列 2，实为 4） | 4 |

实施已按用户指令**完全回退**：工作树干净、`archived/` 恢复 106 文件、31 项测试通过。

---

## 2. 三个根因（按严重度）

### 根因 A（最严重）：误判 `runtime-bootstrap.md` 是孤立文件

P86 §1.4 把 `bootstrap` 的悬空引用认定为 **3 处**，全部是小事（一条文案、一条注释、一个测试）。实际上：

```
$ grep -rn "Provided by Bootstrap Runtime" templates/runtime/ | wc -l
8
```

**8 个 runtime 模板声明由 Bootstrap Runtime 提供 Environment Context**：

```
runtime-spec.md:51      runtime-dev-setup.md:51/64    runtime-develop.md:47
runtime-verify.md:50    runtime-release.md:51          runtime-bugfix.md:55
runtime-review.md:51    runtime-prepare.md:51
```

且**无任何机器校验**（`grep "Provided by" tools/checks/*.py` 零命中）。

→ **归档 `runtime-bootstrap.md` 会让 8 个 runtime 失去上游声明。** 这不是「清理引用」，是**切断 runtime 依赖链的上游**。P86 §5.1 把它与 `workflows/knowledge.md` 并列为普通 `git mv`，属**定性错误**。

同族还有 3 处在**工作流层**（非 runtime）：
`workflows/prepare.md:50,72` · `workflows/dev-setup.md:53,72` · `workflows/spec.md:70` —— 均写「Environment Context (from Bootstrap)」并列为 precondition。

### 根因 B：`knowledge` 工作流存在机器可读依赖，提案未查

| 依赖 | 出处 | 性质 |
|---|---|---|
| `next: [knowledge, prepare]` | `workflows/analysis.md:10`（frontmatter） | **机器可读路由边**，且**无校验**（`grep '"next"' tools/checks/workflow.py` 零命中） |
| `Knowledge Operation` 向导字段 | `cli/services/wizard/fields.py:593` · 默认值 `collect` | 归档后成为孤儿字段 |
| 该字段的测试 | `cli/tests/test_wizard_output.py:307-308` | 断言 `values.get("Knowledge Operation") == "collect"` |
| 字段的 i18n 选项 | `config/i18n/zh.yaml:38` — `collect=收集沉淀 update=更新 search=检索 review=审核去重 archive=归档过时` | **五操作的权威定义处** |

### 根因 C：混淆了「`Knowledge` 资产类型」与「`knowledge` 工作流」

全量扫描 233 处命中，其中大量属**同名不同物**：

- `Knowledge` 是**系统级资产类型**（与 Playbook 同级），见 `rfc/RFC-0001-repository-architecture.md:72-74`「A **Knowledge** document is a project-specific reference…」、`governance/repo-lint.md:15,30`、`governance/DIRECTORY-RESPONSIBILITY.md:33,91`
- 涉及 `skills/repository-maintainer/`、`skills/repository-governor/`、`skills/architecture/` 等约 **15 个文件**

提案用单词搜索找「工作流引用」，把这批**资产类型**用法与**工作流**用法混在一起，既造成漏检（根因 A/B 的表格式引用），也造成噪声。

---

## 3. 更正：P86 §5.5-2 的判断本身是错的

P86 写「`update` / `search` **无定义可引**，需按实践重构」。实测**证伪**：

```
config/i18n/zh.yaml:38
  "Knowledge Operation": "collect=收集沉淀 update=更新 search=检索 review=审核去重 archive=归档过时"
```

五个操作（含 `update`/`search`）的**权威定义在此**，且被向导字段消费。提案「按重构撰写并标注」的方案不仅多余，还会**覆盖掉已有的权威定义**。

---

## 4. 根因（方法层）：单口径 grep 无法枚举引用面

提案的取数方式是「搜 `knowledge workflow` 短语 → 再搜单词」，该口径对以下形态**结构性失效**：

| 形态 | 例 | 窄口径能否命中 |
|---|---|---|
| ① 指名引用 | 「per the `knowledge` workflow」 | ✅ |
| ② **以工作流名为数据值的表** | `runtime-*.md` 的 `Provided by Bootstrap Runtime:` | ❌ |
| ③ **以工作流名为触发条件的归属表** | `skills/README.md:19-22` 的 trigger 列 | ❌ |
| ④ **机器可读 frontmatter 边** | `next: [knowledge, prepare]` | ❌ |
| ⑤ **正典内的操作定义** | `MEMORY_GUIDELINES.md:884` | ❌ |

结论：**归档/删除类提案不能用单词搜索估算引用面。**

---

## 5. 建议的下一步（需用户裁定方向）

P86 不能按现稿实施。三个方向：

| | 方向 | 说明 |
|---|---|---|
| **A（推荐）** | **P86 重做为「能力迁移」提案** | 根因 A 表明 bootstrap 的 Environment Context 是**在用的上游能力**，不是死流程。真正的议题是「8 个 runtime 的环境上下文供给该由谁承担」，而非「归档两个文件」 |
| B | 缩到只归档 `knowledge` | 但需先处理 `next: [knowledge, …]` 路由边与向导孤儿字段 |
| C | 暂不动，先补**机器校验** | 给 `Provided by <Runtime>` 声明与 `next:` 边加门禁，让引用面可机械枚举，再谈归档 |

**AI 倾向 A + C**：C 使引用面枚举不再依赖人工（根因是方法，治本）；A 才是真正的议题。**B 是症状处理**。

---

## 6. 可复用的正确取数方法（本次已验证）

```python
# 四形态枚举，而非单词搜索
1. 表/图引用：grep "Provided by <Name>" / 拓扑表 / 归属表
2. 机器可读边：frontmatter 的 next / triggers / depends
3. 正典定义：governance/memory/ 内的操作定义
4. 消费者：CLI 向导字段、i18n 键、菜单配置、测试断言
```