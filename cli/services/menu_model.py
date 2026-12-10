"""把 config/menu.yaml 与 config/i18n 转成 UI 可直接消费的只读模型。

本模块只负责「读配置、按 key 取文案、按配置展开字段」，不复制任何
菜单/命令逻辑，也不写状态。新增命令或字段只改配置即可在 UI 出现。
"""

from pathlib import Path

from cli.services import environment as environment_module
from cli.services.menu_config import MenuConfig
from cli.services.state_store import StateStore


class MenuModel:
    """配置驱动的菜单模型（sections → items → fields）。"""

    def __init__(self, root=None, config=None, store=None):

        self.root = (
            Path(root).resolve()
            if root
            else Path(__file__).resolve().parents[2]
        )

        self.config = config or MenuConfig(self.root)

        # 工作区根目录只解析一次：既供 state_store 读取，也供 Workspace ID 候选。
        try:

            self.workspaces_root = environment_module.paths(
                self.root
            )["workspaces_root"]

        except Exception:

            self.workspaces_root = None

        # 复用既有 state_store 读取最近工作区；只读，不产生第二状态源。
        if store is not None:

            self.store = store

        elif self.workspaces_root is not None:

            try:

                self.store = StateStore(
                    self.workspaces_root
                    / ".aic-state.yaml"
                )

            except Exception:

                self.store = None

        else:

            self.store = None

    def _text(self, key, default=None):
        """从 i18n 取文案；缺失时回退到 key 本身。"""

        value = self.config.t(
            key
        )

        return value if value not in (None, "") else default

    def _target_label(self, name):
        """目标标题优先取 i18n；未配置时回退到配置里的 name。"""

        for prefix in (
            "targets",
            "commands",
            "workflows",
        ):

            value = self._text(
                f"{prefix}.{name}"
            )

            if value:

                return value

        return name

    def _field_label(self, field):
        """字段标题优先取 i18n 的 field_labels；否则用字段名（配置 key）。"""

        return self._text(
            f"field_labels.{field}",
            field,
        )

    def _options(self, field):
        """选项来自 field_choices；描述来自 i18n option_descriptions。

        静态 choices 优先。仅当字段是 `Workspace ID` 且静态 choices 为空时，
        回退到工作区目录候选（单一来源：WizardOutput._workspace_candidates，
        已排除 archived/_artifacts 与隐藏目录）。任何读取失败都返回 []，
        保证菜单永远可渲染。
        """

        choices = self.config.field_choices(
            field
        ) or []

        if not choices and field == "Workspace ID":

            choices = self._workspace_options()

        described = self.config.option_descriptions(
            field
        ) or {}

        options = []

        for value in choices:

            label = described.get(
                value,
                value,
            ) if isinstance(described, dict) else value

            options.append(
                {
                    "value": value,
                    "label": label,
                }
            )

        return options

    def _workspace_options(self):
        """工作区目录名候选；目录缺失/不可读一律返回 []（不抛异常）。"""

        if self.workspaces_root is None:

            return []

        try:

            from cli.services.wizard.output import WizardOutput

            return list(
                WizardOutput._workspace_candidates(
                    Path(self.workspaces_root)
                )
            )

        except Exception:

            return []

    def fields_for(self, name):
        """按 command_fields / default_command_fields 展开目标字段。"""

        multi = self.config.multi_select_fields()

        auto = self.config.auto_fields()

        fields = []

        for field, required in self.config.command_fields(name):

            fields.append(
                {
                    "name": field,
                    "label": self._field_label(field),
                    "required": bool(required),
                    "icon": self.config.field_icon(field),
                    "note": self.config.field_note(field) or "",
                    "choices": self._options(field),
                    "multi_select": field in multi,
                    "auto": field in auto,
                }
            )

        return fields

    def state(self):
        """只读暴露既有 state_store 的少量偏好；不写回。"""

        if self.store is None:

            return {}

        return {
            "last_project": self.store.get(
                "last_project",
                default=None,
            )
        }

    def to_dict(self):
        """完整菜单模型：section 数量与 menu.yaml 的 sections 完全一致。"""

        sections = []

        for section in self.config.get("sections") or []:

            key = section.get(
                "title",
                "",
            )

            items = []

            for item in section.get("items") or []:

                name = item.get(
                    "name"
                )

                if not name:

                    continue

                items.append(
                    {
                        "name": name,
                        "kind": item.get("kind", ""),
                        "icon": item.get("icon", ""),
                        "label": self._target_label(name),
                        "fields": self.fields_for(name),
                    }
                )

            sections.append(
                {
                    "key": key,
                    "label": self._text(
                        f"sections.{key}",
                        key,
                    ),
                    "items": items,
                }
            )

        return {
            "locale": self.config.get(
                "locale",
                "zh",
            ),
            "sections": sections,
            "state": self.state(),
        }
