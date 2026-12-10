"""Interactive skill launcher (as an InteractiveCommand).

Flow (uniform step state machine):
1. Pick skills (grouped multi-select, config-driven via skill-groups.yaml).
2. Preview the selected skills' details (frontmatter usage/trigger).
3. Pick an agent (opencode / pi / claude, per providers.yaml).
4. Enter the task (from presets or free text; combo default task pre-filled).
5. Render the thin-trigger prompt and echo a summary, then confirm.

Every step honors BACK (rolls back one step; first step → quit, so the
caller — e.g. the wizard — can re-select instead of hard-exiting).

The prompt references skills by name/location only — it does NOT embed the
full SKILL.md, keeping context cost ~0 until the agent loads them on demand.
"""

import os
from pathlib import Path

from cli.services import agent_picker, skill_scan
from cli.services.agent_picker import NonInteractiveInputRequired
from cli.services.interactive import BACK_, InteractiveCommand, NEXT, QUIT
from cli.services.wizard import Wizard
from cli.utils.menu import BACK, Section, ask_text, choose, choose_many, e
from cli.utils.file import read_text

_PROMPT_TEMPLATE = Path("templates") / "prompts" / "skill-launch.md"

# 菜单行描述截断长度（完整描述在选中后的预览步骤展示）
_DESC_MAX = 50


def _source_mark(source):

    marks = {
        "extensions": f"{e('🧩 ')}ext",
        "global": f"{e('🌍 ')}g",
        "local": f"{e('📁 ')}proj",
        "core": f"{e('🧬 ')}core",
    }

    return marks.get(source, source)


def _skill_label(skill):

    label = skill["name"]

    label += f" [{_source_mark(skill['source'])}]"

    desc = skill["description"]

    if desc:

        if len(desc) > _DESC_MAX:
            desc = desc[: _DESC_MAX - 1].rstrip() + "…"

        label += f" — {desc}"

    return label


def _group_skills(config, skills):
    """Group skills per config/skill-groups.yaml.

    Returns (options, skills_by_index):
    - options: list of Section headers + skill labels (for choose_many)
    - skills_by_index: mapping option index -> skill dict (selectable only)
    """

    groups = config.skill_groups()

    skills_by_index = {}

    options = []

    assigned = set()

    for group in groups:

        gtype = group.get("type")
        value = group.get("value")

        members = []

        if gtype == "source":

            for s in skills:

                if (
                    s["source"] == value
                    and s["name"] not in assigned
                ):
                    members.append(s)

        elif gtype == "list":

            names = set(group.get("skills") or [])

            for s in skills:

                if (
                    s["name"] in names
                    and s["name"] not in assigned
                ):
                    members.append(s)

        if not members:
            continue

        title = config.skill_group_title(group.get("title", ""))

        options.append(Section(title))

        for s in members:

            idx = len(options)

            options.append(_skill_label(s))

            skills_by_index[idx] = s

            assigned.add(s["name"])

    remaining = [
        s
        for s in skills
        if s["name"] not in assigned
    ]

    if remaining:

        title = config.skill_group_title("skill_group_other")

        options.append(Section(title))

        for s in remaining:

            idx = len(options)

            options.append(_skill_label(s))

            skills_by_index[idx] = s

    return options, skills_by_index


def _preview_skills(skills):
    """Print the selected skills' details (name, source, full description,
    usage, trigger)."""

    print()
    print(f"{e('🔍 ')}已选技能：")

    for s in skills:

        print(f"  • {s['name']} [{_source_mark(s['source'])}]")

        if s.get("description"):
            print(f"    描述：{s['description']}")

        if s.get("usage"):
            print(f"    用法：{s['usage']}")

        if s.get("trigger"):
            print(f"    触发：{s['trigger']}")

    print()


def _skill_block(skill):

    return (
        f"- {skill['name']} ({skill['path']}) [{skill['source']}]"
    )


def _render_prompt(wizard, skills, task, agent):

    template = read_text(
        wizard.root / _PROMPT_TEMPLATE
    )

    skills_md = "\n".join(
        _skill_block(s)
        for s in skills
    )

    values = {
        "skill_list": skills_md,
        "task": task,
        "agent": agent or "opencode",
    }

    result = template

    for k, v in values.items():
        result = result.replace("{{" + k + "}}", str(v))

    return result


class SkillLauncher(InteractiveCommand):

    def __init__(self, wizard, agent=None):

        super().__init__(wizard)

        self.forced_agent = agent

    def _step_pick_skills(self):

        skills = skill_scan.scan(
            self.wizard.root,
            self.wizard.environment_name
        )

        if not skills:

            print("未找到技能。")

            return QUIT

        options, skills_by_index = _group_skills(
            self.wizard.config,
            skills
        )

        picked = choose_many(
            f"{e('🧩 ')}选择技能（空格选中/取消，Enter 确认，空 Enter = 当前项）",
            options,
            enter_selects_current=True,
            max_visible=20,
            selected_theme="selected_black"
        )

        if picked is BACK:
            return QUIT

        if not picked:
            return BACK_

        self.state["skills"] = [
            skills_by_index[i]
            for i in picked
        ]

        _preview_skills(self.state["skills"])

        return NEXT

    def _step_pick_agent(self):

        if self.forced_agent:

            self.state["agent"] = self.forced_agent

            return NEXT

        agent = agent_picker.pick_agent(
            self.wizard.config,
            title=f"{e('🤖 ')}Select an agent",
            default=self.wizard.config.default_provider(),
            usage=self.wizard.agent_usage(),
            record=self.wizard.record_agent_usage,
        )

        if agent is None:
            return BACK_

        self.state["agent"] = agent

        return NEXT

    def _step_pick_task(self):

        picked = self.state.get("skills", [])

        default_task = self.wizard.config.combo_task(
            {s["name"] for s in picked}
        )

        presets = []

        if default_task:
            presets.append(default_task)

        for group in self.wizard.config.skill_tasks():

            for item in group.get("items") or []:
                presets.append(item)

        if presets:

            options = list(dict.fromkeys(presets))

            options.append(f"{e('📝 ')}custom...")

            idx = choose(
                f"{e('📝 ')}选择任务",
                options,
                default=0
            )

            if idx is BACK:
                return BACK_

            if idx < len(options) - 1:

                self.state["task"] = options[idx]

                return NEXT

            task = ask_text(
                f"{e('📝 ')}任务 — 描述要执行的任务： "
            )

            if task is BACK:
                return BACK_

            self.state["task"] = task.strip()

            return NEXT

        task = ask_text(
            f"{e('📝 ')}任务 — 代理应如何使用所选技能？（留空 = 跳过）： "
        )

        if task is BACK:
            return BACK_

        self.state["task"] = task.strip()

        return NEXT

    def _step_confirm(self):

        skills = self.state.get("skills", [])
        agent = self.state.get("agent", "")
        task = self.state.get("task", "")

        prompt = _render_prompt(
            self.wizard,
            skills,
            task,
            agent
        )

        print()
        print(f"{e('📋 ')}提示词摘要：")
        print(f"  技能：{', '.join(s['name'] for s in skills)}")
        print(f"  代理：{agent}")
        print(f"  任务：{task or '(无)'}")
        print()

        confirm = ask_text(
            f"{e('🚀 ')}使用这些技能启动 {agent}？（Enter 确认，或输入 no）： "
        )

        if confirm is BACK:
            return BACK_

        if confirm and confirm.strip().lower() in ("no", "n", "cancel", "取消"):
            return BACK_

        # 落盘 Skill Launch Report（统一产物路径 outputs/skill/{yyMMdd}-{desc}/）
        self._write_launch_report(
            skills,
            agent,
            task
        )

        return ("done", prompt, agent)

    def _write_launch_report(self, skills, agent, task):
        """把 Skill Launch Report 落盘到统一路径。

        路径：outputs/skill/{yyMMdd}-{descriptor}/skill-launch-report.md
        descriptor 取首个 skill 名（≤30 字符），对齐其他一次性任务产物规范。
        """

        from datetime import datetime

        try:

            outputs_root = self.wizard.outputs_root

            if outputs_root is None:
                return

            now = datetime.now()

            descriptor = (
                skills[0]["name"]
                if skills
                else "skill"
            )[:30]

            report_dir = (
                outputs_root
                / "skill"
                / f"{now.strftime('%y%m%d')}-{descriptor}"
            )

            # R2：同日同描述不再覆写（追加 -N）
            from cli.utils.file import unique_dir

            report_dir = unique_dir(report_dir)

            report_dir.mkdir(parents=True, exist_ok=True)

            skill_lines = "\n".join(
                f"- {s['name']} ({s['path']}) [{s['source']}]"
                for s in skills
            )

            report = (
                f"# Skill Launch Report\n\n"
                f"- 日期: {now.isoformat(timespec='seconds')}\n"
                f"- Agent: {agent or '(none)'}\n"
                f"- 模式: launch\n\n"
                f"## Skills\n\n{skill_lines}\n\n"
                f"## Task\n\n{task or '(none)'}\n"
            )

            from cli.utils.file import write_text

            write_text(
                report_dir / "skill-launch-report.md",
                report
            )

            print()
            print(
                f"{e('💾 ')}技能启动报告已保存："
                f"{report_dir / 'skill-launch-report.md'}"
            )

        except Exception as exc:

            print(
                f"{e('⚠️ ')}技能启动报告落盘失败：{exc}"
            )

    steps = [
        _step_pick_skills,
        _step_pick_task,
        _step_pick_agent,
        _step_confirm,
    ]


def run(wizard, agent=None):
    """Convenience wrapper: run SkillLauncher, return (prompt, agent) or None."""

    if os.environ.get("AIC_NO_INPUT") == "1":

        raise NonInteractiveInputRequired(
            "skill launch requires interactive input"
        )

    result = SkillLauncher(
        wizard,
        agent=agent
    ).run()

    if result is None:
        return None

    return result


def run_skill_noninteractive(wizard, skill_names, task="", agent=None):
    """非交互 skill 启动：只按给定 skill 名渲染提示词，不提问、不读 stdin。"""

    names = [str(name).strip() for name in (skill_names or []) if str(name).strip()]

    if not names:

        raise NonInteractiveInputRequired("--skill is required")

    skills = skill_scan.scan(
        wizard.root,
        getattr(wizard, "environment_name", None),
    )

    by_name = {skill["name"]: skill for skill in skills}

    missing = [name for name in names if name not in by_name]

    if missing:

        raise NonInteractiveInputRequired(
            "unknown skill(s): " + ", ".join(missing)
        )

    selected = [by_name[name] for name in names]

    chosen_agent = (
        agent
        or (
            wizard.config.default_provider()
            if hasattr(wizard, "config")
            else None
        )
        or "opencode"
    )

    return _render_prompt(wizard, selected, task or "", chosen_agent), chosen_agent


def run_skill(wizard, agent=None, mode=None):
    """Unified /aic-skill entry: mode=launch (default)."""

    if mode and str(mode).strip().lower() not in ("launch", ""):

        print(
            f"{e('⚠️ ')}Unknown skill mode '{mode}' — defaulting to launch."
        )

    return run(wizard, agent)
