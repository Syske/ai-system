"""Environment config resolution (machine layer preferred).

Authoritative location — **machine layer**: `~/.config/ai-system/env.yaml`
(auto-generated on first run by `tools/setup.py`, per platform; holds
`build.*` such as java_home / maven_home / backend, `runtime.jdt.*`,
`workspace.root`, `k8s.*`, and machine-level switches such as `bugfix.mode`).

Optional — **workspace layer** `config/environments/{env}.yaml` (inside the repo, git-ignored):
legacy/optional overrides for workspace-shared items. It is **absent by default and its absence
is normal**; do not put machine-level keys here — and note that being inside the repo + ignored
makes it reachable by a repository-level cleanup (2026-09-24 incident).

Merge order: machine layer wins over the workspace layer; the default directory layout is derived
when neither provides a key. runtime-bootstrap.md documents the composition of these paths; this
module computes them (P87: the runtime describes, the code implements).
"""

import os
import sys
from pathlib import Path

from cli.utils.yaml import load_yaml

DEFAULT_ENV = "local"

# 保留名：**不是**工作区。`archived` 存放已退役工作区；`_artifacts` 是
# 无 Workspace 归属的一次性产物的默认根（2026-11-10 由顶级 `outputs/` 迁移）。
# 单一来源：工作区发现、项目选择器、状态写入与 tools/dev-setup-audit.py 同源
# 读取本集合。排除是强制的 —— 调用方只能增加排除项，不能重新放行。
RESERVED_WORKSPACE_NAMES = frozenset({"archived", "_artifacts"})


def home_config_path():
    """机器层环境配置：~/.config/ai-system/env.yaml。

    跨平台原生（Windows 下即 C:\\Users\\<user>\\.config\\...），
    首启由 setup.py 按系统检测生成，特殊情况（如 WSL 路径）用户自行编辑。
    可用环境变量 AI_HOME_CONFIG 覆盖（测试/多配置场景）。
    """

    override = os.environ.get("AI_HOME_CONFIG")

    if override:
        return Path(override)

    return (
        Path.home()
        / ".config"
        / "ai-system"
        / "env.yaml"
    )


def load_home_environment():

    try:

        data = load_yaml(
            home_config_path()
        ) or {}

    except Exception:

        data = {}

    return data


def _deep_merge(base, override):
    """递归合并，override 优先；仅 dict 键递归，其余直接覆盖。"""

    out = dict(base)

    for k, v in override.items():

        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v

    return out


def env_path(
    root,
    name=DEFAULT_ENV
):

    return (
        root
        / "config"
        / "environments"
        / f"{name}.yaml"
    )


def has_environment(
    root,
    name=DEFAULT_ENV
):

    return env_path(
        root,
        name
    ).exists()


def load_environment(
    root,
    name=DEFAULT_ENV
):

    try:

        data = load_yaml(
            env_path(
                root,
                name
            )
        ) or {}

    except Exception:

        data = {}

    return data


def _is_installed_root(root):
    """home 机器层只对「本机已安装的 ai-system 根」生效。

    测试/备用克隆会以任意 root 调用 paths()——此时跳过 home 合并保持隔离；
    生产路径（paths()/resolve_environment 的 root 即安装根）正常合并。
    """

    try:

        return (
            Path(root).resolve()
            == ai_system_root().resolve()
        )

    except Exception:

        return False


def load_merged_environment(
    root,
    name=DEFAULT_ENV
):
    """合并后的环境配置：home 机器层优先，workspace 层兜底。

    home（~/.config/ai-system/env.yaml，按平台生成/用户可改）覆盖
    workspace config/environments/{name}.yaml 的对应键；两者均缺失时
    由调用方回退到默认推导（见 paths()）。仅安装根应用 home 层。
    """

    env = load_environment(root, name)

    if _is_installed_root(root):

        env = _deep_merge(
            env,
            load_home_environment()
        )

    return env


def _normalize_path(value):
    """Windows 风格绝对路径归一化为 WSL 路径。

    单一来源：`cli.utils.paths.linux_path`（R2：#20 原与 providers._linux_path 双实现）。
    仅 Posix 平台生效；原生 Windows 上盘符路径原样返回（由 `.resolve()` 处理）。
    """

    import sys

    from cli.utils.paths import linux_path

    if sys.platform == "win32":
        return str(value)

    return linux_path(value)



def _path(value):

    if not value:
        return None

    return Path(_normalize_path(value))


def paths(
    root,
    name=DEFAULT_ENV
):
    """Resolve all base paths for the given environment.

    workspace_root / repository_root / workspaces_root / ai_system_root /
    outputs_root — each from local.yaml when present,
    otherwise derived from the default directory layout.
    """

    env = load_merged_environment(
        root,
        name
    )

    workspace = (
        env.get("workspace") or {}
    )

    layers = (
        env.get("layers") or {}
    )

    workspace_root = (
        _path(workspace.get("root"))
        or root.parent
    )

    repository_root = (
        _path(workspace.get("repository_root"))
        or workspace_root / "projects"
    )

    ai_system = (
        layers.get("ai_system") or {}
    )

    skills = (
        layers.get("skills") or {}
    )

    company_standards = (
        layers.get("company_standards") or {}
    )

    workspaces_root = workspace_root / "workspaces"

    outputs_root = (
        workspace.get("outputs_root")
        or workspaces_root / "_artifacts"
    )

    return {
        "environment": name,
        "workspace_root": workspace_root,
        "repository_root": repository_root,
        "workspaces_root": workspaces_root,
        "ai_system_root": (
            _path(ai_system.get("path"))
            or root
        ),
        "skills_root": (
            _path(skills.get("path"))
            or workspace_root / "extensions"
        ),
        "company_standards_root": (
            _path(company_standards.get("path"))
            or workspace_root / "extensions" / "company-standards"
        ),
        "outputs_root": _path(outputs_root),
    }


def workspaces_root(
    root,
    name=DEFAULT_ENV
):

    return paths(
        root,
        name
    )["workspaces_root"]


def projects_root(
    root,
    name=DEFAULT_ENV
):

    return paths(
        root,
        name
    )["repository_root"]


def skills_root(
    root,
    name=DEFAULT_ENV
):

    return paths(
        root,
        name
    )["skills_root"]


# --------------------------------------------------------------------------
# ai-system 根定位 + skill 环境上下文
# (2026-08-18) — skill 被独立调用时（agent 直接执行 SKILL.md，不经 aic 向导）
# 也必须能定位 ai-system 根并读取环境配置，而非硬编码路径或依赖 CWD。
# --------------------------------------------------------------------------


def ai_system_root(start=None):
    """Locate the ai-system root (directory holding config/environments/).

    Resolution priority:
      1. $AI_SYSTEM_ROOT — the machine/environment anchor, most reliable for
         standalone skill invocation (injected by the agent or shell).
      2. `start` (a file or dir inside the ai-system tree) walked upward to
         the first ancestor containing config/environments/local.yaml.
      3. Fallback to the default layout: the ai-system dir is the parent of
         the caller's package when running in-tree.

    Returns a Path, or None when unresolvable.
    """

    import os

    env_anchor = os.environ.get("AI_SYSTEM_ROOT")

    if env_anchor:

        p = Path(_normalize_path(env_anchor)).resolve()

        if p.is_dir() and (p / "config" / "environments").is_dir():
            return p

    if start is not None:

        cur = Path(start)

        if not cur.is_dir():
            cur = cur.parent

        for ancestor in [cur, *cur.parents]:

            if (
                (ancestor / "config" / "environments").is_dir()
                and (ancestor / "governance").is_dir()
            ):
                return ancestor

    # 最终兜底：包内位置（树内运行）
    return Path(__file__).resolve().parents[2]


def resolve_environment(start=None, environment=None):
    """Resolve a skill's runtime environment context.

    Returns a dict:

        {
          "root": ai-system root (Path or None),
          "environment": env name or None,
          "paths": paths() result or None,
          "config": raw environment config dict or None,
          "build": build config (java_home/maven_home/backend/...) or None,
        }

    Standalone skills should read paths/config from here — never hardcode
    machine-specific absolute paths (see outputs-convention / skill-author).
    """

    root = ai_system_root(start)

    if root is None:
        return {
            "root": None,
            "environment": None,
            "paths": None,
            "config": None,
            "build": None,
        }

    name = environment or DEFAULT_ENV

    config = load_merged_environment(root, name) or {}

    try:
        p = paths(root, name)
    except Exception:
        p = None

    return {
        "root": root,
        "environment": name,
        "paths": p,
        "config": config,
        "build": config.get("build"),
    }
