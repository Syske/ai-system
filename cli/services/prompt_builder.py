from pathlib import Path

from cli.utils.file import read_text
from cli.utils.yaml import load_yaml


def _frontmatter_phases(wf_path):
    """Read `workflow.phases` from a workflow's frontmatter → list of dicts.

    Reuses the same line-oriented reader as the gate
    (`tools/checks/phase_contract.py`) so the prompt and the check agree on
    what the contract says. YAML double-quoted scalars are unescaped.
    """
    import re

    try:
        text = wf_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []

    m = re.match(r"\A---[ \t]*\n(.*?)\n---[ \t]*\n", text, re.S)
    if not m:
        return []

    def unquote(raw):
        s = raw.strip()
        if len(s) >= 2 and s[0] == s[-1] and s[0] in "\"'":
            inner = s[1:-1]
            if s[0] == '"':
                inner = inner.replace('\\"', '"').replace("\\\\", "\\")
            return inner
        return s

    phases = []
    in_block = False
    current = None
    list_key = None
    for line in m.group(1).splitlines():
        if re.match(r"^\s{2}phases:\s*$", line):
            in_block = True
            continue
        if not in_block:
            continue
        head = re.match(r"^\s{4}-\s+(\w+):\s*(.*?)\s*$", line)
        if head:
            if current:
                phases.append(current)
            current = {head.group(1): unquote(head.group(2))}
            list_key = None
            continue
        sub = re.match(r"^\s{6}(\w+):\s*(.*?)\s*$", line)
        if sub and current is not None:
            key = sub.group(1)
            raw = sub.group(2)
            if key == "skills":
                # skills 支持行内 [a, b] 或后续 8 空格缩进的块列表
                current[key] = _skill_list(raw)
                list_key = key if not raw.strip() else None
            else:
                current[key] = unquote(raw)
                list_key = None
            continue
        if list_key and current is not None:
            item = re.match(r"^\s{8}-\s+(.*?)\s*$", line)
            if item:
                current[list_key].append(unquote(item.group(1)))
                continue
        if line.strip() and not line.startswith("      "):
            if current:
                phases.append(current)
                current = None
            in_block = False
    if current:
        phases.append(current)
    return phases


def _skill_list(raw):
    """Phase 的 `skills` 字段：行内 `[a, b]` 或块列表（由调用方逐项 append）。"""
    s = raw.strip()
    if not s:
        return []
    if s.startswith("[") and s.endswith("]"):
        s = s[1:-1]
    return [x.strip().strip("\"'`") for x in s.split(",") if x.strip()]


def _declares_list(raw):
    """`declares` may be inline (`[a.md]`) or absent."""
    if not raw:
        return []
    s = raw.strip()
    if s in ("[]", "—", "-"):
        return []
    return [x.strip().strip("\"'`") for x in s.strip("[]").split(",") if x.strip()]


def _criterion_cell(raw):
    """Render a declared `pass_criterion` as one Markdown table cell.

    Verbatim by contract (P76 ownership + P79 semantics): the only
    transformation allowed is table hygiene — pipes are escaped and the value
    is collapsed onto one line, because a raw pipe would split the row and a
    newline would break the table. No truncation, no rephrasing, no default:
    a missing criterion is `—`, never an invented one.
    """
    s = " ".join((raw or "").split())
    if not s:
        return "—"
    return s.replace("|", "\\|")


class PromptBuilder:

    def __init__(self, root=None, environment=None):

        # 环境名（--environment）必须贯穿到 paths()，否则非 local 环境下
        # {workspace_root}/{repository_root} 等占位符渲染成默认环境路径
        # （2026-09-21 外部盲检 T6a C2）。
        self.environment = environment

        self.root = (
            Path(root).resolve()
            if root
            else Path(__file__).resolve().parents[2]
        )

        self.registry = (
            self.root
            / "config"
            / "workflow-registry.yaml"
        )

        self.template = (
            self.root
            / "templates"
            / "prompts"
            / "workflow.md"
        )

    def build(
        self,
        workflow: str,
        context: dict,
        run=None
    ) -> str:

        registry = load_yaml(
            self.registry
        )

        workflows = registry["workflows"]

        if workflow in workflows:

            return self._build_workflow(
                workflows[workflow],
                workflow,
                context,
                run=run
            )

        command_path = (
            self.root
            / "cli"
            / "commands"
            / f"aic-{workflow}.md"
        )

        if not command_path.exists():

            command_path = (
                self.root
                / "cli"
                / "commands"
                / f"{workflow}.md"
            )

        if command_path.exists():

            return self._build_command(
                workflow,
                command_path,
                context
            )

        raise RuntimeError(
            f"Unknown workflow or command: {workflow}"
        )

    def _build_workflow(
        self,
        config_path,
        workflow_name: str,
        context: dict,
        run=None
    ) -> str:

        config = load_yaml(
            self.root
            / config_path
        )

        workflow_md = read_text(
            self.root
            / config["workflow"]
        )

        runtime_md = read_text(
            self.root
            / config["runtime"]
        )

        declared = self._workflow_fields(
            workflow_md
        )

        # P0-3：把该 workflow 各 phase 声明的 skills 记入本次 run 的
        # agent_launched 事件，供 tools/run-log.py check 与真实运行比对。
        # develop 等阶段没有 high-priority 外部能力，仅靠
        # _capabilities_section 会漏记 implement 等核心 skill。
        self._record_phase_skills(config["workflow"], run)

        template = read_text(
            self.template
        )

        prompt = self._render(
            template,
            {
                "workflow_name":
                    config["name"],
                "workflow_definition":
                    self._dedupe_runtime_section(
                        self._strip_frontmatter(workflow_md)
                    ),
                "runtime_definition":
                    self._skeletonize_runtime(
                        config["runtime"],
                        runtime_md
                    ),
                "phase_contract":
                    self._phase_contract_section(
                        config["workflow"]
                    ),
                "external_capabilities":
                    self._capabilities_section(workflow_name, run=run),
                "language_discipline":
                    self._standards_and_language_section(workflow_name),
                "inputs":
                    self._inputs(context, declared),
                "ai_system_root":
                    str(self.root),
                "workspace_root":
                    str(self.root.parent),
            }
        )

        return self._resolve_root_placeholders(prompt)

    def _record_phase_skills(self, workflow_rel: str, run) -> None:
        """把 workflow frontmatter 里各 phase 声明的 skills 去重后落事件。

        `run` 为 None 时是纯渲染，不写任何东西。没有声明 skills 的
        workflow 不产生事件，保持与 `_capabilities_section` 一致的降级行为。
        """
        if run is None:
            return

        wf_path = self.root / workflow_rel

        if not wf_path.exists():
            return

        import re

        skills = []

        for entry in _frontmatter_phases(wf_path):
            for skill in entry.get("skills", []) or []:
                if skill and skill not in skills:
                    skills.append(skill)
            # pass_criterion / verify 里显式声明的 `--skill <name>` 也是该
            # phase 绑定的 skill（如 develop Phase 3 的 implement）。
            for field in ("pass_criterion", "verify"):
                for skill in re.findall(
                    r"--skill\s+([A-Za-z0-9_-]+)",
                    entry.get(field, "") or "",
                ):
                    if skill and skill not in skills:
                        skills.append(skill)

        if not skills:
            return

        from cli.services import run_log

        run_log.record_agent_launched(
            run,
            command=f"prompt_builder:{Path(workflow_rel).stem}",
            skills=skills,
        )

    def _phase_contract_section(self, workflow_rel: str) -> str:
        """Render the Phase Contract table from the workflow frontmatter.

        Phase identity, activation conditions and cross-Phase dependencies are
        **not** visible in the Runtime Skeleton: the skeleton keeps only the
        heading and the first requirement line, while a conditional Phrase
        like "hotfix mode only" lives in the heading suffix or the body's
        "Activate only when …" sentence — neither reaches the prompt. Without
        this section the agent cannot know that some Phases may not run.

        Contract: `governance/policies/phase-contract.md`. The data lives in
        the workflow's `workflow.phases` frontmatter block; the Runtime
        Markdown stays the execution spec ("how"). Rendered unconditionally
        (never skeletoned) — the whole point is that it must always be visible.

        The `Criterion` column renders `pass_criterion` **verbatim** when the
        workflow declares one, so the completion condition reaches the agent
        even though the Runtime Skeleton drops Phase bodies. It never derives,
        rewrites or invents a criterion: a workflow without one renders `—`,
        and the criterion's semantics stay owned by the workflow frontmatter
        (P76) and P79 — this column is a delivery channel, not a second source.

        Returns an empty string when the workflow declares no contract, so a
        runtime without one degrades to the previous behaviour.
        """
        wf_path = self.root / workflow_rel

        if not wf_path.exists():
            return ""

        phases = _frontmatter_phases(wf_path)

        if not phases:
            return ""

        lines = [
            "## Phase Contract",
            "",
            "Execution map. `Activation` defaults to `always`; a `WHEN` condition "
            "gates conditional Phases; `Declares` = artifacts the Phase is "
            "directly responsible for (per `governance/policies/phase-contract.md`); "
            "`Criterion` = the completion condition declared by the workflow "
            "(verbatim; `—` = none declared — do not infer one).",
            "",
            "| # | Phase | Activation | Declares | Criterion |",
            "|---|---|---|---|---|",
        ]

        for entry in phases:
            pid = entry.get("id", "")
            name = entry.get("name", "")
            activation = entry.get("activation", "") or "always"
            declares = entry.get("declares", "")
            artifacts = _declares_list(declares)
            criterion = entry.get("pass_criterion", "").strip()
            lines.append(
                f"| {pid} | {name} | {activation} | "
                f"{', '.join(artifacts) if artifacts else '—'} | "
                f"{_criterion_cell(criterion)} |"
            )

        return "\n".join(lines)

    def _language_discipline_section(self, compact: bool = False) -> str:
        """Language discipline reminder (LANGUAGE_CONVENTION) injected into every
        workflow prompt. AI flow control and English-discipline-zone files
        (templates/runtime/, workflows/, governance/) must be English; CJK only as
        inline-code literals / term references / user-facing cells. User-facing
        text follows the system locale (config/menu.yaml → locale, default zh).
        repo-lint Rule 4 is the static gate backing this up.

        `compact=True`（仅当同一提示词还要注入 `## Standards` 时使用）保留
        同一条约束但收敛到一行，避免主链提示词超出既有预算护栏；非主链
        工作流仍使用完整版本。
        """

        if compact:
            return (
                "## Language Discipline (LANGUAGE_CONVENTION)\n"
                "\n"
                "English flow control and English-discipline zone files; "
                "user-facing text follows config/menu.yaml locale; "
                "repo-lint Rule 4 gates it.\n"
            )

        return (
            "## Language Discipline (LANGUAGE_CONVENTION)\n"
            "\n"
            "- AI flow control (reasoning, steps, gates, prompts) stays English "
            "in every reply.\n"
            "- English-discipline zone files — `templates/runtime/*.md`, "
            "`workflows/*.md`, `governance/*.md` — MUST be written in English. "
            "CJK is allowed only as: inline-code literals (field names / product "
            "terms), English-dominant mixed lines, and user-facing table cells.\n"
            "- User-facing text (reports, interactive prompts, wizard labels, "
            "diagnostic logs) follows the system locale — currently zh.\n"
            "- Gate: `python3 tools/repo-lint.py` Rule 4 flags Chinese flow-control "
            "prose in the English-discipline zone — self-check zone files before "
            "presenting.\n"
        )

    def _standards_and_language_section(self, workflow_name: str) -> str:
        """Standards pointer index (main-chain only) + language discipline.

        两者合并注入：有 Standards 时语言段用紧凑版，保证主链提示词净增量
        仅几字符；非主链无 Standards 时语言段保持原文。
        """
        standards = self._standards_section(workflow_name)
        return (
            self._language_discipline_section(compact=bool(standards))
            + standards
        )

    def _standards_section(self, workflow_name: str) -> str:
        """Render the always-load standards pointer index (P1-2 / F05).

        主链 workflow 的 `## Standards` 段只给 ≤300 字符摘要 + 6 条完整路径
        指针，不内联常驻集全文；Agent 按路径读原文。清单 SSOT 为
        config/main-chain-capabilities.yaml 的 `standards.always_load`，只有
        该阶段在 `capabilities` 中登记为开发主链时才注入。非主链/无清单返回
        空串（command 路径不调用本方法）。
        """
        data = load_yaml(
            self.root / "config" / "main-chain-capabilities.yaml"
        ) or {}

        capabilities = data.get("capabilities") or {}

        if workflow_name not in capabilities:
            return ""

        standards = data.get("standards") or {}
        paths = [
            p for p in (standards.get("always_load") or [])
            if isinstance(p, str) and p.strip()
        ]

        if not paths:
            return ""

        summary = (
            f"{len(paths)} always-load standards; this is a pointer index, "
            "not rule text — read each full file before applying it."
        )

        lines = ["", "## Standards", "", summary, ""]

        lines.extend(f"- `{p}`" for p in paths)

        return "\n".join(lines)

    def _capabilities_section(
        self,
        workflow_name: str,
        run=None
    ) -> str:
        """Build the external-capabilities note for a main-chain stage (config-driven).

        Injected at the `{{external_capabilities}}` anchor (before `# Task`), so
        the agent sees it before execution starts. Entries with
        `priority: high` are injected as **bound skills that must be loaded**
        (read the actual SKILL.md / references at the given path — never assume
        content, hallucination guard); their per-extension `prompt` text,
        authored directly in the config, is used verbatim (fallback: a generic
        load instruction). Other entries stay optional (may use on demand;
        per-extension `prompt` preferred over `desc`). The injected section is
        AI control flow, so framing is English (LANGUAGE_CONVENTION); the
        config-authored `prompt` field must also be English.

        Returns an empty string when the stage has no enabled entry or none of
        its paths resolve — a missing extensions/ repo must NOT leak a dangling
        relative path into the generated prompt (machine/environment-level fact,
        not a capability).

        When a RunContext is supplied, the injected high-priority skill names
        are recorded as an `agent_launched` event so `tools/run-log.py check`
        can compare them with the Phase declaration (P0-3). Pure rendering
        (`run=None`) writes nothing.
        """

        from cli.services import main_chain_caps

        caps = main_chain_caps.external_capabilities(
            self.root,
            workflow_name
        )

        if not caps:

            return ""

        resolved = []

        for c in caps:

            path = self._resolve_ref(c.get("path") or "")

            if not path:
                continue

            resolved.append({
                "skill": c.get("skill", ""),
                "path": path,
                "desc": c.get("desc") or "",
                "prompt": c.get("prompt") or "",
                "priority": c.get("priority", "normal"),
            })

        if not resolved:

            return ""

        high = [r for r in resolved if r.get("priority") == "high"]
        normal = [r for r in resolved if r.get("priority") != "high"]

        # P0-3：把本轮真正注入的 High-Priority skill 记入本次 run 的机器事件，
        # 供 tools/run-log.py check 与 phase 声明比对（run=None 时纯渲染不落盘）。
        if high and run is not None:
            from cli.services import run_log

            skills = [r["skill"] for r in high if r["skill"]]
            if skills:
                run_log.record_agent_launched(
                    run,
                    command=f"prompt_builder:{workflow_name}",
                    skills=skills,
                )

        lines = []
        if high:
            lines += [
                "## High-Priority Bound Skills (must load)",
                "Load and follow these registered skills for this stage: read "
                "the actual SKILL.md / references at the given path (never "
                "assume their content — hallucination guard) and execute per "
                "their procedure; record usage in the diagnostic log.",
                "",
            ]
            for r in high:
                tip = r["prompt"] or (
                    f"Load {r['path']}/SKILL.md and follow it (desc: {r['desc']})"
                )
                lines.append(f"- {r['skill']} ({r['path']}) — {tip}")
        if normal:
            lines += [
                "## Optional External Capabilities",
                "Optional registered external skills (use on demand):",
                "",
            ]
            for r in normal:
                tip = r["prompt"] or r["desc"]
                lines.append(f"- {r['skill']} ({r['path']}) — {tip}")

        return "\n".join(lines)

    def _build_command(
        self,
        name: str,
        command_path,
        context: dict
    ) -> str:

        declared = self._command_fields(name)

        template = read_text(
            self.root
            / "templates"
            / "prompts"
            / "command.md"
        )

        return self._resolve_root_placeholders(
            self._render(
                template,
                {
                    "command_name":
                        name,
                    "command_definition":
                        self._strip_frontmatter(
                            read_text(command_path)
                        ),
                    "inputs":
                        self._inputs(context, declared),
                    "workspace_scope":
                        self._workspace_scope(context),
                    "ai_system_root":
                        str(self.root),
                    "workspace_root":
                        str(self.root.parent),
                }
            )
        )

    def _workspace_scope(self, context: dict) -> str:
        """P90 E2: Workspace Scope section for command prompts.

        Container id resolves from the wizard's label-keyed auto-fill
        ("Workspace ID" / "Project ID") or the raw keys ("workspace" /
        "project") that _inputs ignores but context may still carry.
        Empty -> "" so the 14 commands render unchanged (zero regression).
        """

        ws_id = (
            context.get("Workspace ID")
            or context.get("Project ID")
            or context.get("workspace")
            or context.get("project")
        )

        if not ws_id:
            return ""

        return (
            "# Workspace Scope\n\n"
            f"This run is anchored to workspace `{ws_id}`. Operate within "
            "`{workspace_root}/workspaces/" + str(ws_id) + "/` (including "
            "`worktrees/`) and the repositories mapped in its "
            "`workspace.yaml` — the first source for repository/branch "
            "mapping, whose `dev_branch` bindings are frozen at dev-setup; "
            "cross-check the mapping against the actual worktree/branch "
            "state before acting. Stay within this scope; go beyond it only "
            "on an explicit user request."
        )

    def _resolve_root_placeholders(self, prompt: str) -> str:
        """渲染期解析根路径占位符（P30，白名单）。

        仅替换 environment.paths() 返回的键（{workspace_root}/{repository_root}/
        {workspaces_root}/{outputs_root}/{environment} 等）的单括号占位符；
        运行期键（{desc}/{date}/{service_id}/{project_id} 等）不在白名单，保持符号。
        模板文件零改动（P25 单一来源）；paths() 解析失败或键缺失时保留原文。
        """

        try:

            from cli.services.environment import paths

            resolved = {
                k: str(v)
                for k, v in paths(self.root, self.environment).items()
                if v
            }

        except Exception:

            return prompt

        result = prompt

        for key, value in resolved.items():

            result = result.replace(
                "{" + key + "}",
                value
            )

        return result

    def _resolve_ref(self, p: str):
        """Resolve a capability reference to an absolute path, existence-first.

        Convention: `skills/...` resolves against the ai-system root,
        `extensions/...` against the workspace root. Returns the resolved
        absolute path when the target exists; `None` when it does NOT — a
        missing target (e.g. an extensions/ repo absent on this machine) must
        never be injected as a dangling relative path into the prompt.
        """

        if not p:
            return None

        cand = Path(p)

        if cand.is_absolute():
            return str(cand)

        for base in (self.root, self.root.parent):

            probe = base / p

            if probe.exists():
                return str(probe)

        return None

    @staticmethod
    def _strip_frontmatter(md: str) -> str:
        """Strip the YAML frontmatter block (P25 asset syntax).

        The frontmatter is the machine contract (name/description/workflow);
        its inputs/next/outputs are repeated by the eight Markdown sections
        below it, so embedding it whole is redundant noise for the agent.
        Returns the body unchanged when no frontmatter is present.
        """

        import re

        m = re.match(r"^---\n.*?\n---\n?", md, re.S)

        if not m:
            return md

        return md[m.end():].lstrip("\n")

    @staticmethod
    def _dedupe_runtime_section(md: str) -> str:
        """Point the workflow body's `## Runtime` section at the skeleton.

        The workflow body carries `## Runtime` with a relative path
        (`templates/runtime/runtime-<wf>.md`); the embedded runtime skeleton
        (below) already lists the same file with an absolute path. Replacing
        the section body with a pointer avoids the duplicated reference while
        keeping the eight-section structure intact (render-layer only — the
        source workflow file is untouched, P25 / single source).
        """

        import re

        m = re.search(
            r"(?ms)^## Runtime\n.*?\n(?=## )",
            md,
        )

        if not m:
            return md

        return (
            md[:m.start()]
            + "## Runtime\n\n- See the Runtime Skeleton below (full "
            "template path listed there).\n\n"
            + md[m.end():]
        )

    def _workflow_fields(self, workflow_md):
        """Field names declared by a workflow's ## Inputs section.

        Inline annotations like `(default: master)` are stripped so the
        contract matches wizard/CLI keys (e.g. `Base Branch` matches
        `Base Branch (default: master)`).
        """

        import re

        from cli.services.workflow_reader import parse_inputs

        required, optional = parse_inputs(workflow_md)

        def norm(name):
            return re.sub(
                r"\s*\(default:[^)]*\)\s*$",
                "",
                name
            ).strip()

        return {
            norm(f)
            for f in (required + optional)
        }

    def _command_fields(self, name):
        """Field names declared in menu.yaml command_fields (or default)."""

        menu = load_yaml(
            self.root
            / "config"
            / "menu.yaml"
        ) or {}

        fields = (
            menu
            .get("command_fields", {})
            .get(name)
        )

        if fields is None:
            fields = menu.get(
                "default_command_fields",
                []
            )

        return {
            str(f[0])
            for f in fields
        }

    @staticmethod
    def _inputs(
        context: dict,
        declared=None
    ):

        ignore = {
            "workflow",
            "copy",
            "save",
            "output",
            "environment",
            "agent",
            "provider",
            "mode",
            "operation",
            "keep_results",
            "compare",
            "projects",
            "base",
            "code",
            "task",
            "change",
            "workspace",
            "project",
            "request",
            "issue",
            "version",
            "scope"
        }

        labels = PromptBuilder._labels()

        lines = []

        for k, v in context.items():

            if k in ignore:
                continue

            if v is None or v is False or v == "":
                continue

            if declared is not None and k not in declared:
                # 字段契约过滤：只输出当前目标声明的字段
                continue

            lines.append(
                f"{labels.get(k, k)}: {v}"
            )

        return "\n".join(lines)

    @staticmethod
    def _keep_rule_text(lines, idx: int, marker: str) -> str:
        """把带 @keep 标记的逻辑句/列表项完整拼回，避免只取末行产生孤儿从句。

        模板中的 @keep 常写在多行句子的最后一行（如 `...STOP,\n  write them
        into ... <!-- @keep -->`）；旧逻辑只保留标记行，前置从句被丢掉。
        这里向前回溯同一段落/列表项的续行，按句界合并为一条完整规则。
        """
        text = lines[idx].split(marker)[0].rstrip().strip()
        if text.startswith("- "):
            text = text[2:].strip()
        parts = [text]
        j = idx - 1
        while j >= 0:
            prev = lines[j]
            ps = prev.strip()
            if not ps or ps.startswith(("#", "|", "```")) or marker in prev:
                break
            if ps.startswith("- "):
                parts.insert(0, ps[2:].strip())
                break
            parts.insert(0, ps)
            # 顶格行通常是段落起点：收下即停，避免吞掉上一段。
            if prev and not prev[0].isspace():
                break
            j -= 1
        return " ".join(part for part in parts if part)

    @staticmethod
    def _clip_sentence(text: str, limit: int = 160) -> str:
        """按句界截断（默认 160 字符），而非 120 字符硬切。

        `@skeleton-skip` 标记的整行不截断（避免句界检测误切专有名词/路径）；
        找不到句界时依次退到逗号/分号/空白，最后才硬切。
        """
        import re

        marker = "@skeleton-skip"
        if marker in text:
            return text.replace(marker, "").strip()
        text = text.strip()
        if len(text) <= limit:
            return text
        window = text[:limit]
        cuts = [
            m.end()
            for m in re.finditer(r"[。！？；]|[.!?;](?=\s|$)", window)
        ]
        if cuts:
            return text[:cuts[-1]].strip()
        for pattern in (r"[，,、]\s*", r"\s+"):
            cuts = [m.end() for m in re.finditer(pattern, window)]
            if cuts:
                return text[:cuts[-1]].strip()
        return window.strip()

    def _merge_runtime_base(
        self,
        runtime_md: str,
        runtime_path: str,
        *,
        full_base: bool = True,
    ) -> str:
        """Resolve `Extends:` refs, merging base content for skeletoning.

        P45 缺陷修复 R1 (2026-09-01): `Extends: - runtime-base.md` 之前只是
        文档声明,无加载器合并 → 骨架化只处理 runtime-<name>.md 自身, base 的
        `@keep` 级机制（P45 语言门禁、On Complete 约束）对 AI 不可见。

        P1-3 F11：骨架化路径不再把 base 全文 `merged +=` 追加到末尾（否则
        base 的 7 条 @keep 规则全部落到最后一个 Phase 标题下）。改为只抽取
        base 的 @keep 规则，组成 `## Base Rules (apply to every phase)` 段，
        插在第一个 Phase 之前。全量模式（AIC_FULL_RUNTIME=1）仍合并全文。
        """
        lines = runtime_md.splitlines()
        extends_block = False
        refs = []
        for line in lines:
            s = line.strip()
            if s == "Extends:":
                extends_block = True
                continue
            if extends_block:
                if s == "---" or (s and not s.startswith("-")):
                    break
                if s.startswith("-") and s[1:].strip():
                    refs.append(s[1:].strip())
        if not refs:
            return runtime_md
        marker = "<!-- @keep -->"
        if full_base:
            merged = runtime_md
            for ref in refs:
                p = self.root / "templates" / "runtime" / ref
                if p.exists() and p.name != Path(runtime_path).name:
                    merged += "\n\n<!-- extends: " + ref + " -->\n"
                    merged += p.read_text(encoding="utf-8")
            return merged
        rules = []
        for ref in refs:
            p = self.root / "templates" / "runtime" / ref
            if not p.exists() or p.name == Path(runtime_path).name:
                continue
            base_lines = p.read_text(encoding="utf-8").splitlines()
            for idx, line in enumerate(base_lines):
                if not line.rstrip().endswith(marker):
                    continue
                rule = self._keep_rule_text(base_lines, idx, marker)
                if rule and rule not in rules:
                    rules.append(rule)
        if not rules:
            return runtime_md
        import re

        section = ["## Base Rules (apply to every phase)", ""]
        section.extend(f"- {rule}" for rule in rules)
        section.append("")
        body = runtime_md.splitlines()
        insert_at = len(body)
        for i, line in enumerate(body):
            if re.match(r"^#{1,2} Phase\b", line.strip()):
                insert_at = i
                break
        merged = body[:insert_at] + section + body[insert_at:]
        return "\n".join(merged)

    def _skeletonize_runtime(
        self,
        runtime_path: str,
        runtime_md: str
    ) -> str:
        """Reduce a full runtime template to a phase skeleton for the prompt.

        Cache/volume optimization (轨道 A 延伸): the full runtime template
        is large (release ~12K chars) and 98% static. Embedding it whole
        inflates the prompt prefix. Instead, embed:
          - every `# Phase N — Title` heading
          - the first requirement line under each phase (if any)
          - a reference to the full template file for on-demand reading

        The agent reads the referenced file when it reaches a phase.
        Determinism: phase names/order are preserved verbatim.

        R3 强制全量开关（Q2）：设置环境变量 AIC_FULL_RUNTIME=1 时内嵌全量
        runtime（用于 agent 无文件读取能力 / 需要完整指令的场景）。
        """

        import os

        if os.environ.get("AIC_FULL_RUNTIME") == "1":
            # 全量模式仍合并 base 全文（agent 无文件读取能力时需完整指令）。
            return self._merge_runtime_base(runtime_md, runtime_path)

        # P45 R1 + P1-3 F11: 只抽取 base 的 @keep 规则，作为独立
        # `## Base Rules` 段插在第一个 Phase 之前（不再整段追加到末尾）。
        runtime_md = self._merge_runtime_base(
            runtime_md, runtime_path, full_base=False
        )

        import re
        lines = runtime_md.splitlines()
        skeleton = []
        current_phase = None
        last_phase = None
        intro_seen = False
        in_base_rules = False

        # Behavior constraints tagged `<!-- @keep -->` survive skeletoning:
        # they are interaction rules (clarify one-question-at-a-time,
        # mid-task checkpoints) that must reach the prompt even though the
        # phase body itself is only referenced on demand.
        keep_marker = "<!-- @keep -->"

        # Phase headings may be level-1 (`# Phase N — …`, dev-setup) or
        # level-2 (`## Phase N — …`, prepare); match both, preserving the
        # original heading text verbatim.
        for idx, line in enumerate(lines):

            s = line.strip()

            if s == "## Base Rules (apply to every phase)":

                if skeleton and skeleton[-1] != "":
                    skeleton.append("")
                skeleton.append(s)
                in_base_rules = True
                current_phase = None
                last_phase = None
                continue

            if in_base_rules:

                if s.startswith("#"):
                    in_base_rules = False
                    if skeleton and skeleton[-1] != "":
                        skeleton.append("")
                elif s:
                    skeleton.append(s)
                    continue

            # 仅把“整行就是以 @keep 结尾”的规则视为骨架规则；正文中
            # 用反引号提及标记的说明行（runtime-base.md 首段）不算规则。
            if line.rstrip().endswith(keep_marker):

                kept = self._keep_rule_text(lines, idx, keep_marker)

                if kept:

                    if last_phase:
                        skeleton.append(f"- {kept}")
                    else:
                        skeleton.append(f"- {kept}")

                continue

            m = re.match(r"^#{1,2} Phase (\d+[^—]*—?.+)$", s)

            if m:

                if current_phase:

                    skeleton.append("")

                current_phase = s
                last_phase = s
                intro_seen = False

                skeleton.append(s)

                continue

            if current_phase and s and not s.startswith(("#", "-", "|", "`")):

                # 引言行（Collect:/Generate:/Identify: 等，后跟列表项）单独取
                # 会丢失宾语；尝试合并首个列表项，否则取原文。P1-3 F03/F06：
                # 统一输出为列表项；正文按句界 160 字符截断（旧版 120 硬切）。
                snippet = f"- {self._clip_sentence(s)}"

                # `lines.index(line)` 取的是**首次出现**位置；同一行文本在模板中
                # 重复时取到错误后续行（2026-09-21 外部盲检 T5）。
                for nxt in lines[idx + 1:]:

                    ns = nxt.strip()

                    if ns.startswith("-") and ns[1:].strip():
                        snippet += f"\n  - {self._clip_sentence(ns[1:].strip())}"
                        break

                    if ns and not ns.startswith(("-", "#", "|", "`", ":")):
                        break

                skeleton.append(snippet)

                current_phase = None  # 只取每阶段第一句要求

        skeleton.append(
            f""
        )
        skeleton.append(
            f"Full runtime template: {runtime_path} "
            "(read a phase's section there when executing it)"
        )

        body = "\n".join(skeleton)

        return (
            "## Runtime Skeleton\n\n"
            "Phase headings (full text in the referenced file):\n\n"
            + body
        )

    @staticmethod
    def _labels():

        try:

            import yaml

            root = (
                Path(__file__)
                .resolve()
                .parents[2]
            )

            menu = yaml.safe_load(
                (root / "config" / "menu.yaml")
                .read_text(encoding="utf-8")
            ) or {}

            locale = menu.get("locale", "zh")

            i18n = yaml.safe_load(
                (root / "config" / "i18n" / f"{locale}.yaml")
                .read_text(encoding="utf-8")
            ) or {}

            return i18n.get("input_labels", {}) or {}

        except Exception:

            return {}

    @staticmethod
    def _render(
        template,
        values
    ):

        result = template

        for k, v in values.items():

            result = result.replace(
                "{{" + k + "}}",
                str(v)
            )

        return result