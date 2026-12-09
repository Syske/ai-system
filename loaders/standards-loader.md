### Standards Loader

Purpose

根据当前 Runtime、技术栈和任务类型，动态加载最相关的研发规范。

目标：

* 减少 Prompt 长度

* 提高规则命中率

* 避免无关规范干扰

* 支持多语言、多框架、多领域扩展

### Loading Order

标准加载顺序（优先级从高到低）

1. AI Operating Rules

2. Source of Truth (governance/SOURCE_OF_TRUTH.md)

3. Context Loading (governance/CONTEXT_LOADING.md)

4. Repository First (governance/REPOSITORY_FIRST.md)

5. Reflection Rules (governance/REFLECTION_RULES.md)

6. AI Coding Rules

7. Karpathy Guidelines — **reference only, not loaded** (binding rules: ai-coding-rules)

8. Runtime Required Standards

9. Language Standards

10. Framework Standards

11. Domain Standards

12. Task-Type Standards

13. Project Memory / Historical Rules

### Runtime Required Standards

### Always Load

* governance/AI_OPERATING_RULES.md

* governance/SOURCE_OF_TRUTH.md

* governance/CONTEXT_LOADING.md

* governance/standards/common/ai-coding-rules.md

* governance/standards/common/output-discipline.md

* governance/standards/common/artifact-hygiene.md

### On Demand (reference only)

The three files below left the always-load set in P1-6. They remain single sources but are loaded on demand instead of every turn.

* `governance/REPOSITORY_FIRST.md` — load before creating a new asset, or when a search-before-create question arises.
* `governance/REFLECTION_RULES.md` — load at workflow completion when a reflection is due.
* `governance/LANGUAGE_CONVENTION.md` — load when authoring user-facing (system-language) text or touching the language rules.

### For runtime-develop

* governance/standards/common/clean-code.md

* governance/standards/common/task-quality-checklist.md

### For runtime-release

* governance/standards/common/cross-project-sync.md

* governance/standards/common/copy-review.md

### For runtime-spec

* governance/standards/common/chinese-documentation.md

### For runtime-bugfix

Loaded by the bugfix path (skill `bugfix` → Fix & Validate). Scoped: the method-length
ceiling applies to methods the fix already **touches** — it never licenses opportunistic
refactoring (`runtime-bugfix.md` "Avoid unrelated refactoring").

* governance/standards/common/clean-code.md

* governance/standards/common/documentation.md

### Language Standards

### Java Project

* governance/standards/java/java-alibaba.md

* governance/standards/common/documentation.md

### Python Project

* governance/standards/common/documentation.md

### Go Project

* governance/standards/common/documentation.md

### Framework Standards

### Spring Boot

* governance/standards/java/spring.md

### MyBatis

> Extension placeholder removed (2026-12-09): no dedicated MyBatis standard yet — the Java standards above apply.

### Domain Standards

### MQ Related Task

> Extension placeholder removed (2026-12-09): no dedicated MQ standard yet — project-memory MQ rules apply.

### REST API Task

> Extension placeholder removed (2026-12-09): no dedicated REST API standard yet — fall back to `governance/standards/common/documentation.md`.

### Database Task

> Extension placeholder removed (2026-12-09): no dedicated database standard yet — the Java standards above apply.

### Cool College Project

* {company_standards_root}/cool/enum-naming.md
* {company_standards_root}/cool/i18n.md
* {company_standards_root}/cool/enum-dml.md

> 公司特有规范根（P31）：`company_standards_root` 由环境配置
> `layers.company_standards.path` 解析（缺省 `{workspace_root}/extensions/company-standards`）；
> 缺 extensions 仓时该组规范不加载（可选）。

### Task-Type Standards

### Unit Test Task

* governance/standards/common/testing.md

### Review Task

* governance/standards/common/review-checklist.md

* governance/standards/common/task-quality-checklist.md

### Documentation Task

* governance/standards/common/documentation.md

### Code-Graph Tool Task

* governance/standards/common/code-graph-tools.md

### Project Memory

### Load Only Relevant Rules

从 coding-memory.md 中只加载与当前任务相关的规则。

例如：

* MQ 任务 → MQ 相关规则

* VO 改造 → VO/Javadoc 相关规则

* 企微接口 → 官方文档优先规则

禁止：

每次加载全部历史规则。

### Example: Java + Spring + MQ Task

Loaded Standards

* AI_OPERATING_RULES.md

* SOURCE_OF_TRUTH.md

* CONTEXT_LOADING.md

* REPOSITORY_FIRST.md

* REFLECTION_RULES.md

* ai-coding-rules.md

* clean-code.md

* java-alibaba.md

* documentation.md

* spring.md

* testing.md

* review-checklist.md

* coding-memory.md（仅 MQ 部分）

### Loading Principle

### Must

* 只加载当前任务真正需要的标准

* 优先加载高优先级规则

* 保持 Runtime Prompt 简洁

### Never

* 一次性加载所有规范

* 将历史经验全部注入 Context

* 在 Runtime 中硬编码大量规则

### 如何在 runtime-develop.md 中使用

然后你的 runtime-develop.md 只需要一句：

Runtime Initialization

Load standards according to loaders/standards-loader.md.

### UX 视角的关键收益

* 主 Prompt 变短：Agent 更容易关注核心任务。

* 规则更可发现：开发者能快速找到对应标准。

* 扩展成本低：新增 redis.md、kafka.md 不需要修改 Runtime。

* 多语言友好：Java、Go、Python 可以共用同一套 Workflow。

* 历史经验不会污染所有任务：只在相关场景加载。
