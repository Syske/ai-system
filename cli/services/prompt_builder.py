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
            continue
        sub = re.match(r"^\s{6}(\w+):\s*(.*?)\s*$", line)
        if sub and current is not None:
            current[sub.group(1)] = unquote(sub.group(2))
            continue
        if line.strip() and not line.startswith("      "):
            if current:
                phases.append(current)
                current = None
            in_block = False
    if current:
        phases.append(current)
    return phases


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
        context: dict
    ) -> str:

        registry = load_yaml(
            self.registry
        )

        workflows = registry["workflows"]

        if workflow in workflows:

            return self._build_workflow(
                workflows[workflow],
                workflow,
                context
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
        context: dict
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
                    self._capabilities_section(workflow_name),
                "language_discipline":
                    self._language_discipline_section(),
                "inputs":
                    self._inputs(context, declared),
                "ai_system_root":
                    str(self.root),
                "workspace_root":
                    str(self.root.parent),
            }
        )

        return self._resolve_root_placeholders(prompt)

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

    def _language_discipline_section(self) -> str:
        """Language discipline reminder (LANGUAGE_CONVENTION) injected into every
        workflow prompt. AI flow control and English-discipline-zone files
        (templates/runtime/, workflows/, governance/) must be English; CJK only as
        inline-code literals / term references / user-facing cells. User-facing
        text follows the system locale (config/menu.yaml → locale, default zh).
        repo-lint Rule 4 is the static gate backing this up.
        """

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

    def _capabilities_section(
        self,
        workflow_name: str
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

    def _merge_runtime_base(self, runtime_md: str, runtime_path: str) -> str:
        """Resolve `Extends:` refs and append the base content for skeletoning.

        P45 缺陷修复 R1 (2026-09-01): `Extends: - runtime-base.md` 之前只是
        文档声明,无加载器合并 → 骨架化只处理 runtime-<name>.md 自身, base 的
        `@keep` 级机制（P45 语言门禁、On Complete 约束）对 AI 不可见。
        将 base 全文追加为骨架化输入后, base 的 `@keep` 行会像本文件一样
        幸存并进入 prompt（非 @keep 内容仍被骨架逻辑丢弃, 不增体积）。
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
        merged = runtime_md
        for ref in refs:
            p = self.root / "templates" / "runtime" / ref
            if p.exists() and p.name != Path(runtime_path).name:
                merged += "\n\n<!-- extends: " + ref + " -->\n"
                merged += p.read_text(encoding="utf-8")
        return merged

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

        # P45 缺陷修复 R1: 先解析 Extends 引用、合并 base 内容（基类的
        # @keep 机制约束与 On Complete 步骤才能进入骨架/提示词）。
        runtime_md = self._merge_runtime_base(runtime_md, runtime_path)

        if os.environ.get("AIC_FULL_RUNTIME") == "1":
            return runtime_md

        import re
        lines = runtime_md.splitlines()
        skeleton = []
        current_phase = None
        last_phase = None
        intro_seen = False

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

            if keep_marker in line:

                kept = line.split(keep_marker)[0].rstrip()

                if kept:

                    if last_phase:
                        skeleton.append(f"  {kept}")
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
                # 会丢失宾语；尝试合并首个列表项，否则取原文。
                snippet = f"  {s[:120]}"

                # `lines.index(line)` 取的是**首次出现**位置；同一行文本在模板中
                # 重复时取到错误后续行（2026-09-21 外部盲检 T5）。
                for nxt in lines[idx + 1:]:

                    ns = nxt.strip()

                    if ns.startswith("-") and ns[1:].strip():
                        snippet += f"\n    {ns[:120]}"
                        break

                    if ns and not ns.startswith(("-", "#", "|", "`", ":")):
                        break

                skeleton.append(snippet)

                current_phase = None  # 只取每阶段第一句要求

        skeleton.append(
            f""
        )
        skeleton.append(
            f"Full runtime template: {self.root / runtime_path} "
            "(read a phase's section there when executing it; the Phase "
            "Contract above lists which phases run)"
        )

        body = "\n".join(skeleton)

        return (
            "## Runtime Skeleton\n\n"
            "Phase headings of the runtime (read the referenced file "
            "when executing a phase):\n\n"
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