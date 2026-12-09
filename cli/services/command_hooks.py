"""Command lifecycle hooks.

Commands may register optional hooks invoked by the wizard's generic field
loop, so command-specific behavior does not live in wizard.py. Hooks receive
the wizard (for roots/i18n/state access) and the collected field values.
"""

import sys
from datetime import datetime
from pathlib import Path


class CommandHooks:
    """Base hook set. No-op by default."""

    def validate(self, wizard, values):
        """Return (ok, message). When ok is False the wizard prints
        message and re-asks only the field returned by fail_field()."""
        return True, None

    def after_field(self, wizard, values, field):
        """Derive values right after one field is answered.

        Returns {field: value} to prefill (and skip asking). Default: none.
        Used to turn a pasted MR URL into Projects/Branch Mapping/Base Branch
        *before* those fields are reached, which `prepare` (post-collection)
        cannot do.
        """
        return {}

    def fail_field(self, values):
        """Field to re-ask when validate fails (P57: targeted re-ask,
        no full re-collection loop). None = stay at the last field."""
        return None

    def prepare(self, wizard, values):
        """Mutate values (e.g. inject derived fields) before prompt build."""
        return None


_COMMAND_HOOKS = {}

# 进程接缝事件（P2-2）：_launch 在子进程前后发出，后续 PreToolUse 的挂载点。
HOOK_EVENTS = ("pre_launch", "post_launch")

_EVENT_HOOKS = {event: [] for event in HOOK_EVENTS}


def register(name, hooks):
    """注册 command 钩子或进程接缝钩子。

    name 为 HOOK_EVENTS 之一时追加为事件监听器（可多个），否则沿用原来的
    command 名 → hooks 映射（覆盖语义不变）。
    """

    if name in HOOK_EVENTS:

        _EVENT_HOOKS[name].append(hooks)

        return

    _COMMAND_HOOKS[name] = hooks


def get_hooks(name):
    return _COMMAND_HOOKS.get(name)


def emit(event, **context):
    """同步触发事件钩子；钩子异常只告警，绝不吞掉子进程结果。

    返回触发的钩子数量，便于测试和后续拦截层扩展。
    """

    if event not in HOOK_EVENTS:

        raise ValueError(
            f"unsupported hook event: {event!r}; expected {HOOK_EVENTS}"
        )

    fired = 0

    for hook in tuple(_EVENT_HOOKS.get(event, ())):

        fired += 1

        try:

            hook(context)

        except Exception as exc:  # noqa: BLE001 - 钩子不得影响宿主结果

            print(
                f"[aic] WARN: {event} hook failed: {exc}",
                file=sys.stderr
            )

    return fired


def clear(event=None):
    """清空事件钩子（测试隔离用）；不传则清空全部事件类型。"""

    if event is None:

        for listeners in _EVENT_HOOKS.values():

            listeners.clear()

        return

    if event not in HOOK_EVENTS:

        raise ValueError(f"unsupported hook event: {event!r}")

    _EVENT_HOOKS[event].clear()


class ScanHooks(CommandHooks):
    """Scan command: scope validation + result directory provisioning."""

    def validate(self, wizard, values):

        empty, reason = self._scope_empty(
            values,
            wizard.projects_root,
            wizard
        )

        if empty:

            if reason == "names":

                bad = self._unknown_names(
                    values,
                    wizard.projects_root,
                    wizard
                )

                return False, (
                    "\n⚠ 以下项目不存在或未映射（候选 = 已选容器 workspace.yaml "
                    "映射服务 / projects/ 目录 / 仓库绝对路径）：\n"
                    f"   {', '.join(bad)}\n"
                    "请从候选选择，或输入存在的仓库路径。"
                )

            return False, (
                "\n⚠ 无可搜索范围：未选 Workspace，"
                "且 projects/ 下没有可用项目。\n"
                "请选择 Workspace 或先运行 setup "
                "把代码仓库链接到 projects/。"
            )

        return True, None

    def fail_field(self, values):

        return "Projects"

    @staticmethod
    def _mapped_services(wizard):

        from cli.services import providers

        return set(
            providers.container_services(
                wizard,
                wizard.project
            )
        )

    @staticmethod
    def _unknown_names(values, projects_root, wizard):
        """不可解析的 Projects 名称。

        P58：有 repositories/<id>.yaml 元数据的服务视为可解析（可按需 clone），
        与候选来源（repositories 元数据 ∪ 本地克隆）保持一致——否则从候选选中的
        可 clone 服务会被误拒，fail_field 重问 → 循环。
        """

        from cli.services import providers

        mapped = ScanHooks._mapped_services(wizard)

        clonable = set(
            providers.repositories_services(wizard)
        )

        bad = []

        for name in ScanHooks._split_names(values):

            if name in mapped:
                continue

            if name in clonable:
                continue

            if (projects_root / name).is_dir():
                continue

            p = Path(name)

            if p.is_absolute() and p.is_dir():
                continue

            bad.append(name)

        return bad

    @staticmethod
    def _split_names(values):

        return [
            n.strip()
            for n in (values.get("Projects") or "").split(",")
            if n.strip()
        ]

    def prepare(self, wizard, values):

        scan_dir = self._result_dir(
            values,
            wizard.outputs_root
        )

        if scan_dir:
            values["Scan Directory"] = scan_dir

    @staticmethod
    def _scope_empty(values, projects_root, wizard):

        operation = values.get("Operation") or "search"

        if operation in ("diff", "manual"):
            return False, None

        if values.get("Workspace"):
            return False, None

        if values.get("Projects"):

            # P57：名称必须可解析（容器映射服务 / projects/ 目录 / 绝对路径），
            # 与 aic-scan.md Step 1 运行时语义对齐；假名不再假通过。
            if ScanHooks._unknown_names(
                values,
                projects_root,
                wizard
            ):
                return True, "names"

            return False, None

        if not projects_root.is_dir():
            return True, "empty"

        if any(
            p.is_dir()
            for p in projects_root.iterdir()
            if not p.name.startswith(".")
        ):
            return False, None

        return True, "empty"

    @staticmethod
    def _result_dir(values, outputs_root):

        if values.get("Keep Results") != "yes":
            return None

        # Projectess/system workspace dirs are no longer a scan target —
        # every saved scan lands under the configured outputs root, per the
        # outputs convention (outputs-convention.md). A timestamp dir keeps
        # naming deterministic (no agent-derived descriptor needed).
        # R2 修复：改用 outputs 约定形态 `{yyMMdd}-{descriptor}` ——
        # 原 `scan-YYYYMMDD-HHMMSS` 前缀正是 `check_outputs_convention` 判为
        # legacy 并禁止的形态（文档与实现不一致）。唯一性由 `-N` 保证。
        from cli.utils.file import unique_dir

        scan_dir = unique_dir(
            outputs_root
            / "scan"
            / f"{datetime.now().strftime('%y%m%d')}-scan"
        )

        scan_dir.mkdir(parents=True, exist_ok=True)

        return str(scan_dir)


class ChangeImpactHooks(CommandHooks):
    """Change-impact workflow: requires at least one reviewable repo.

    Projects is Required: from the workspace.yaml mapping (project context)
    or directly supplied by the user as repo path/URL (one-time task,
    no project container needed). This hook enforces a non-empty Projects
    at the CLI so a run without any repo cannot start.
    """

    def validate(self, wizard, values):

        projects = values.get("Projects")

        if not projects:

            return False, (
                "\n⚠ change-impact 需要至少一个代码仓库（Projects）。\n"
                "有项目容器时从 workspace.yaml 映射选择（候选已列出）；"
                "无工作区时请直接提供仓库路径/URL（逗号分隔）。\n"
                "可返回上一字段选择，或按 Esc 退出。"
            )

        return True, None

    def fail_field(self, values):

        return "Projects"


class CodeReviewHooks(CommandHooks):
    """code-review: materialize metadata-only `Projects` selections (MVP-1)
    and turn a pasted Codeup MR URL into review inputs (MVP-1c).

    Candidates for `Projects` include services that only have
    `repositories/<id>.yaml` metadata — clonable on demand (P58). Picking one
    used to leave the value pointing at a directory that does not exist, while
    the runtime requires every declared project to resolve under `projects/`.
    Clone logic stays in tools/repo-ensure.py; this hook only wires it in.
    """

    def after_field(self, wizard, values, field):
        """MR URL → Projects / Branch Mapping / Base Branch + fetched branch."""

        if field != "MR" or not values.get("MR"):

            return {}

        from cli.services import mr_target, repo_target

        url = str(values["MR"]).strip()

        try:

            resolved = mr_target.resolve(url)

        except Exception as error:  # noqa: BLE001 - wizard must not crash

            print(f"\n⚠ MR 解析失败：{error}\n  请手动填写 Projects / Branch Mapping / Base Branch。")

            return {}

        name = resolved["repo_name"]

        ok, message, name = repo_target.ensure_one(wizard, name)

        if not ok:

            print(f"\n⚠ {message}\n  请先手工 clone 后再试。MR 已解析：{mr_target.summary(resolved)}")

            return {}

        fetched_ok, fetched_msg = repo_target.fetch_branch(
            wizard,
            name,
            resolved["source_branch"],
        )

        print(f"  🌿 {fetched_msg}")

        if not fetched_ok:

            print("\n⚠ 源分支未能取回，评审可能在 Phase 1 停止（分支不存在）。")

        return {
            "Projects": name,
            "Branch Mapping": f"{name}:{resolved['source_branch']}",
            "Base Branch": resolved["target_branch"],
            "MR": mr_target.summary(resolved, name),
        }

    def prepare(self, wizard, values):

        value = values.get("Projects")

        if not value:

            return None

        from cli.services import repo_target

        ok, messages, unresolved = repo_target.ensure_many(
            wizard,
            value
        )

        for message in messages:

            print(f"  📦 {message}")

        if not ok:

            print(
                "\n⚠ 以下仓库未能落地，code-review 需要目录存在才能审查："
                f"{', '.join(unresolved)}\n"
                "  请先 clone 到 projects/（或补充 repositories/<id>.yaml 元数据）。"
            )

        return None


register("scan", ScanHooks())
register("change-impact", ChangeImpactHooks())
register("code-review", CodeReviewHooks())
