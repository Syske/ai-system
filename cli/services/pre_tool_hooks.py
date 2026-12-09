"""P2-6 PreToolUse 事前拒绝层。

「跳过 skill」过去只能事后由 run-log check 在 phase 出口发现；本模块在 t32 的
command_hooks `pre_launch` 接缝上挂一个最小守卫，把发现提前到 skill-artifact
调用**之前**：当 phase 声明了 ``skills``、但本次 run 的 run log 里没有对应的
``agent_launched`` 事件时，守卫拒绝并抛 ``PreToolDeny``（SystemExit，退出码 2）。

设计边界：
- 默认关闭（``config/pre-tool-hooks.yaml`` 的 ``enabled: false``）。关闭时守卫
  直接返回，行为与既有流程完全一致。
- 「phase 声明了什么」与「run log 记录了哪些 skill」都复用既有实现
  （``prompt_builder._frontmatter_phases`` 与 ``run_log.recorded_skills``），
  守卫只做一次求差集判定，不重新定义日志语义。
- 拒绝通过在 ``pre_launch`` 监听器里抛 ``SystemExit`` 实现：``command_hooks.emit``
  只捕获 ``Exception``，``SystemExit`` 属于 ``BaseException``，会穿透 emit 回到
  ``cli/main.py::_launch``，在 ``subprocess`` 启动前中止本次调用。
"""

import sys
from pathlib import Path

from cli.services import run_log
from cli.services.prompt_builder import _frontmatter_phases
from cli.utils.yaml import load_yaml

CONFIG_REL = Path("config") / "pre-tool-hooks.yaml"

# 守卫项：phase 声明的 skill 必须能在本次 run 的 agent_launched 事件里找到
GUARD_SKILL_ARTIFACT = "skill_artifact_requires_launch"


class PreToolDeny(SystemExit):
    """守卫拒绝：退出码 2（非 0），在子进程启动前抛出。"""

    def __init__(self, message):
        super().__init__(2)
        self.message = message


def default_config_path(root=None):
    """默认配置路径：<ai-system>/config/pre-tool-hooks.yaml。"""
    base = Path(root) if root is not None else Path(__file__).resolve().parents[2]
    return base / CONFIG_REL


def load_config(path=None, root=None):
    """读取开关配置。

    fail-safe：文件缺失或解析失败一律视为**关闭**，绝不因配置坏掉而打断既有流程
    （配置是否合法由 config_yaml 门禁单独负责）。
    """
    target = Path(path) if path is not None else default_config_path(root)
    data = {}
    try:
        if target.is_file():
            data = load_yaml(target) or {}
    except Exception:  # noqa: BLE001 - 配置坏了按关闭处理
        data = {}
    if not isinstance(data, dict):
        data = {}
    guard = data.get("guard")
    if not isinstance(guard, dict):
        guard = {}
    return {
        "enabled": bool(data.get("enabled", False)),
        "guard": {GUARD_SKILL_ARTIFACT: bool(guard.get(GUARD_SKILL_ARTIFACT, True))},
    }


def _workflow_path(value, ai_root):
    """workflow 名或路径 → 存在的 workflow 文件，找不到返回 None。"""
    path = Path(value)
    if path.is_file():
        return path
    candidate = Path(ai_root) / "workflows" / f"{value}.md"
    if candidate.is_file():
        return candidate
    return None


def _run_name(events):
    """从 run_started 事件取本次 run 的名字（用于定位 workflow）。"""
    for event in events:
        if event.get("type") == "run_started":
            payload = event.get("payload") or {}
            name = payload.get("name")
            if isinstance(name, str) and name:
                return name
    return None


def declared_skills(events, workflow=None, phase=None, explicit=None, ai_root=None):
    """解析某 phase（或整条 workflow）声明的 skill 列表。

    与 ``tools/run-log.py`` 的事后检查同源：显式 ``explicit`` 优先；否则用
    ``workflow`` 名或 run 名定位 workflow 文件，读 ``workflow.phases[]``，
    再按 phase 的 id/name 过滤，取各 phase ``skills`` 的并集（去重保序）。
    """
    if explicit:
        return list(explicit)
    name = workflow or _run_name(events)
    if not name:
        return []
    root = Path(ai_root) if ai_root is not None else Path(__file__).resolve().parents[2]
    path = _workflow_path(name, root)
    if path is None:
        return []
    phases = _frontmatter_phases(path)
    if phase:
        matched = [
            item for item in phases
            if item.get("id") == phase or item.get("name") == phase
        ]
        if not matched:
            raise ValueError(f"phase not found in {path}: {phase}")
        phases = matched
    out = []
    for item in phases:
        for skill in item.get("skills") or []:
            if skill not in out:
                out.append(skill)
    return out


def evaluate(declared, recorded):
    """纯判定：返回 ``(allow, missing)``。declared 非空且缺事件才拒绝。"""
    recorded = list(recorded or [])
    missing = [skill for skill in (declared or []) if skill not in recorded]
    return (not missing, missing)


def _events_from_context(context):
    """从 hook 上下文取本次 run 的事件（run.jsonl_path 或 run_log_path）。"""
    run = context.get("run")
    jsonl_path = getattr(run, "jsonl_path", None) if run is not None else None
    if jsonl_path:
        return run_log.read_events(jsonl_path)
    path = context.get("run_log_path")
    if path:
        return run_log.read_events(path)
    return []


def _recorded_from_context(context):
    if context.get("recorded_skills") is not None:
        return list(context["recorded_skills"])
    return run_log.recorded_skills(_events_from_context(context))


def _declared_from_context(context):
    if context.get("declared_skills") is not None:
        return list(context["declared_skills"])
    events = _events_from_context(context)
    return declared_skills(
        events,
        workflow=context.get("workflow"),
        phase=context.get("phase"),
        explicit=context.get("explicit_skills"),
    )


def make_hook(config=None, config_path=None, root=None):
    """构造一个可注册到 command_hooks ``pre_launch`` 的监听器。"""
    cfg = config if config is not None else load_config(config_path, root)

    def pre_launch(context):
        if not cfg.get("enabled"):
            return
        if not cfg.get("guard", {}).get(GUARD_SKILL_ARTIFACT, True):
            return
        try:
            declared = _declared_from_context(context)
        except Exception:  # noqa: BLE001 - 解析不了声明就放行，避免误伤
            return
        if not declared:
            return
        recorded = _recorded_from_context(context)
        allow, missing = evaluate(declared, recorded)
        if allow:
            return
        message = (
            "DENY (pre-tool-hook): phase 声明的 skill 缺少 agent_launched 事件："
            + ", ".join(missing)
            + "（已记录：%s）" % (", ".join(recorded) or "无")
        )
        print("[aic] " + message, file=sys.stderr)
        raise PreToolDeny(message)

    return pre_launch


# 幂等安装哨兵：生产 CLI 启动可能多次进入，重复 install 不得重复注册 hook。
_INSTALLED_HOOK = None


def reset_install_state():
    """测试辅助：清除幂等哨兵（不清理 command_hooks 注册表本身）。"""
    global _INSTALLED_HOOK
    _INSTALLED_HOOK = None


def install(config=None, config_path=None, root=None):
    """把守卫注册到 t32 command_hooks 的 ``pre_launch`` 接缝（幂等）。

    生产接线只需在 CLI 启动时调用；重复调用返回同一监听器且不重复注册。
    因默认 ``enabled: false``，即使注册了也完全等同现状。
    """
    global _INSTALLED_HOOK
    from cli.services import command_hooks

    # 幂等：哨兵仍存在且确实还挂在 pre_launch 注册表里才跳过；否则重装。
    # （command_hooks.clear() 会清空注册表但不碰哨兵，故必须校验实际注册状态。）
    registered = command_hooks._EVENT_HOOKS.get("pre_launch", ())
    if _INSTALLED_HOOK is not None and _INSTALLED_HOOK in registered:
        return _INSTALLED_HOOK
    hook = make_hook(config, config_path, root)
    command_hooks.register("pre_launch", hook)
    _INSTALLED_HOOK = hook
    return hook
