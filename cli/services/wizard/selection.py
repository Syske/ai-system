"""Wizard mixin: header, project/target selection, workflow recommendation.

Split from wizard.py (P0).
"""

import re

from cli.services import workflow_reader
from cli.utils.file import read_text
from cli.utils.menu import BACK, Section, e as _e, choose, is_tty
from cli.utils.yaml import load_yaml


class WizardSelection:

    def _header(
        self,
        project,
        target,
        fields,
        values
    ):

        lines = [
                f"{_e('🚀 ')}AI Prompt Generator"
        ]

        lines.append(
            f"{_e('🌍 ')}environment: {self.environment_name}"
        )

        if self.environment_missing:

            lines.append(
                f"{_e('⚠️ ')}config/environments/{self.environment_name}.yaml "
                "missing — run `aic env-init` to provision it (backed by tools/setup.py)"
            )

        if self.project is not None or project:

            shown = project or self.project

            if shown:

                lines.append(
                    f"{_e(self._menu_option('project', 'item'))}"
                    f"project: {shown}"
                )

        if target:

            name, kind = target

            lines.append(
                f"{_e('✅ ')}{kind}: {name}"
            )

            for field, _ in fields:

                if field in values:

                    lines.append(
                        f"{_e('✅ ')}{field}: {values[field]}"
                    )

        return lines

    def _select_project(
        self,
        header
    ):

        # 列出全部工作区项目——包括 projects/ 下无业务仓库的项目
        # （它们是合法工作区上下文，如 pywechat-live-2608）。
        # P16 的 _project_exists 守卫作用于 _save_state（防止陈旧
        # last_project），不作用于此处列表。
        projects = self._dirs(
            self.workspaces,
            exclude={"archived"}
        )

        from cli.services.providers import project_repos

        # 置顶两个无工作区入口：💻 system（无工作区）/ 🤖 AI 引导（无工作区任务），
        # 其后才是项目列表（用户要求置顶，2026-09-11）。
        options = []

        options.append(
            f"{_e(self._menu_option('project', 'system'))}"
            "system (no workspace)"
        )

        options.append(
            f"{_e('🤖 ')}AI 引导（无工作区任务）"
        )

        for p in projects:

            repos = project_repos(self, p)

            available = repos.get("available") or []

            if available:

                services = ", ".join(
                    r.get("service", "?")
                    for r in available[:3]
                )

                suffix = f" — {services}"

            else:

                suffix = " (no repo mapped)"

            options.append(
                f"{_e(self._menu_option('project', 'item'))}{p}{suffix}"
            )

        # 默认停在最近项目（index 偏移 2，因前两项为无项目入口）；无则第一个项目。
        default = 2 if projects else 0

        last = self.state.get("last_project")

        if last in projects:
            default = projects.index(last) + 2

        options[default] = (
            f"{_e(self._menu_option('project', 'default_mark'))}"
            f"{options[default]}"
        )

        # 20 而不是 10：工作区目录已达 13 个（+2 个固定入口 = 15 项），10 会把
        # 排序靠后的真实项目（pywechat-live-2608 / syskedown）挤出首屏；交互菜单
        # 只渲染 visible 子集，用户无从得知后面还有项目（2026-10-30 实测）。
        idx = choose(
            "Project — select the working project",
            options,
            default,
            header=header,
            max_visible=20
        )

        if idx is BACK:
            return BACK

        if idx == 0:
            return None

        if idx == 1:
            return "__AI_GUIDE__"

        return projects[idx - 2]

    def _select_target(
        self,
        header,
        project
    ):

        registry = load_yaml(
            self.root
            / "config"
            / "workflow-registry.yaml"
        )

        workflows = list(
            registry["workflows"].keys()
        )

        commands = sorted(
            p.stem.replace("aic-", "")
            for p in (
                self.root
                / "cli"
                / "commands"
            ).glob("*.md")
        )

        targets = []
        labels = []

        def add(
            name,
            kind,
            icon,
            number=None
        ):

            targets.append((name, kind))

            if kind == "workflow":

                desc = self._workflow_purpose(name)

            else:

                desc = self._command_description(name)

            if number is not None and is_tty():

                label = f"{_e(icon)}{number}. {name}"

            else:

                label = f"{_e(icon)}{name}"

            if kind == "command":
                label += " (command)"

            if desc:
                label += f" — {self._short(desc)}"

            labels.append(label)

        def section(text):

            targets.append(None)

            labels.append(Section(text))

        configured = {
            "workflow": set(),
            "command": set()
        }

        # 开发主链目标：未选定工作区时隐藏（仅保留 prepare 作为创建入口）
        req_wf, req_cmd = (
            self.config.workspace_required()
            if hasattr(self.config, "workspace_required")
            else (set(), set())
        )

        # P90-E3：系统级目标与工作区容器无关，选定工作区后隐藏（对称过滤）
        exc_wf, exc_cmd = (
            self.config.workspace_excluded()
            if hasattr(self.config, "workspace_excluded")
            else (set(), set())
        )

        no_project = project is None
        excluded_hidden = False

        for sec in self._menu("sections"):

            present = []

            for item in sec.get("items") or []:

                name = item.get("name")
                kind = item.get("kind", "workflow")

                if no_project and kind == "workflow" and name in req_wf:
                    continue

                if no_project and kind == "command" and name in req_cmd:
                    continue

                if (
                    not no_project
                    and kind == "workflow"
                    and name in exc_wf
                ):
                    excluded_hidden = True
                    continue

                if (
                    not no_project
                    and kind == "command"
                    and name in exc_cmd
                ):
                    excluded_hidden = True
                    continue

                if (
                    kind == "workflow"
                    and name in workflows
                ) or (
                    kind == "command"
                    and name in commands
                ):

                    present.append(item)

                    configured[kind].add(name)

            if not present:
                continue

            section(
                self._t(
                    f"sections.{sec['title']}",
                    sec["title"]
                )
            )

            for item in present:

                add(
                    item["name"],
                    item["kind"],
                    item.get("icon", ""),
                    item.get("number")
                )

        remaining = [
            w
            for w in workflows
            if w not in configured["workflow"]
            and w not in self.hidden_workflows()
            and not (no_project and w in req_wf)
            and (no_project or w not in exc_wf)
        ]

        if remaining:

            section(
                self._t(
                    "sections.flow_other",
                    "其他流程"
                )
            )

            for name in remaining:
                add(name, "workflow", "🚀 ")

        remaining_commands = [
            c
            for c in commands
            if c not in configured["command"]
            and c not in self.hidden_commands()
            and not (no_project and c in req_cmd)
            and (no_project or c not in exc_cmd)
        ]

        if remaining_commands:

            section(
                self._t(
                    "sections.commands_other",
                    "其他命令"
                )
            )

            for c in remaining_commands:
                add(c, "command", "⚡ ")

        default = 0

        recommended = self._recommend_workflow(
            project,
            workflows
        )

        # 无项目：last_target 提供 recency 默认（🕘），与有项目的
        # projects[p].last_* 对称；command 目标可用配置驱动 command_next
        # 推导下一步推荐（当无项目且有明确后继时）。
        last_target = None

        if not project:
            last_target = self.state.get("last_target")

            if last_target:

                key = (
                    last_target.get("name"),
                    last_target.get("kind")
                )

                if key in targets:
                    default = targets.index(key)

        if recommended in workflows:

            try:

                default = targets.index(
                    (recommended, "workflow")
                )

            except ValueError:

                default = 0

            labels[default] = (
                f"{_e('⭐ ')}{labels[default]}"
            )

        elif last_target and recommended is None:

            # 无项目且无 Next 推荐时，用 🕘 标记上次目标（recency）
            # 🕘 与 ⭐（Next 链推荐）语义区分：⭐=系统建议，🕘=用户最近使用
            key = (
                last_target.get("name"),
                last_target.get("kind")
            )

            if key in targets:
                labels[default] = (
                    f"{_e('🕘 ')}{labels[default]}"
                )

        # P90-E3/Q5：系统级目标被隐藏时给一行可发现性提示（取消选择工作区即恢复）
        note = (
            self._t(
                "menu.workspace_excluded_note",
                "已选定工作区：系统级目标已隐藏（取消选择工作区可恢复）"
            )
            if excluded_hidden
            else None
        )

        idx = choose(
            "Select a workflow or command",
            labels,
            default,
            header=header,
            note=note
        )

        if idx is BACK:
            return BACK

        return targets[idx]

    def _recommend_workflow(
        self,
        project,
        workflows
    ):

        if not project:
            return None

        pstate = (
            self.state
            .get("projects", {})
            .get(project, {})
        )

        last_action = pstate.get("last_action")

        if last_action:

            if last_action.get("kind") == "command":

                recommended = self._command_next(
                    last_action.get("name")
                )

                if recommended in workflows:
                    return recommended

            else:

                recommended = self._parse_next(
                    last_action.get("name"),
                    workflows
                )

                if recommended:
                    return recommended

                return "prepare"

        last = pstate.get("last_workflow")

        if last:

            recommended = self._parse_next(
                last,
                workflows
            )

            if recommended:
                return recommended

            return "prepare"

        changes = self._dirs(
            self.workspaces
            / project
            / "openspec"
            / "changes",
            exclude={"archive"}
        )

        if changes:
            return "develop"

        return "prepare"

    def _parse_next(
        self,
        name,
        workflows
    ):

        try:

            text = read_text(
                self.root
                / "workflows"
                / f"{name}.md"
            )

        except OSError:

            return None

        section = None

        for line in text.splitlines():

            stripped = line.strip()

            if stripped.startswith("## "):
                section = stripped[3:]
                continue

            if section != "Next":
                continue

            if not stripped.startswith("- "):
                continue

            lowered = stripped.lower()

            # `- None` 明确表示无下游
            if lowered.startswith("- none"):
                return None

            tokens = re.findall(
                r"[a-z][a-z0-9-]*",
                lowered
            )

            # 遍历全部 token（不只首 token）：`- run prepare`、
            # `- 下一步：develop`、`- then change-impact` 均能命中
            for token in tokens:

                if (
                    token in workflows
                    and token != name
                ):
                    return token

        return None
