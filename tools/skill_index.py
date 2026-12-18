"""Skill 枚举的单一来源（R1：容器目录口径统一；P117：共享递归发现）。

**背景**（2026-09-21 盲检 R1 项）：`skills/architecture/` 这类**容器目录**
（自身无 `SKILL.md`，其下才是技能）曾同时被三个工具用三种口径处理：

| 工具 | 原口径 | 后果 |
|---|---|---|
| `repo-lint.py` | 无入口且有子目录 → **整棵跳过** | `architecture/` 下 **7 个技能永不进入 lint 视野** |
| `repo-metrics.py` | 顶层目录计数 | 把容器**多计为 1 个技能**（33 vs 32，口径分裂） |
| `dependency-graph.py` | 顶层目录计数 | 容器被记为"无入口的技能" |

本模块给出**唯一定义**：**技能 = 含 `SKILL.md`（或 `skill.md`）的目录，递归展开容器目录**；
容器目录本身**不是**技能。三个工具一律在此取值，避免口径漂移再现。

P117 起：`discover_skill_dirs(root)` 提供**任意深度、遇入口不停止下钻**的共享
递归发现函数（忽略隐藏目录），供 `cli/services/skill_scan.py` 与
`cli/services/skill_catalog.py` 复用 —— 嵌套于技能目录之下的子技能
（如 `extensions/hotfix-test-doc/skills/create/`）同样计入技能。
"""

from pathlib import Path

SKILLS_SUBDIR = "skills"


def resolve_root(root):
    """返回 ai-system 根目录（`--repo-root` 可能指向工作区或其下的 ai-system）。"""

    root = Path(root)

    if (root / "ai-system").is_dir():
        return root / "ai-system"

    return root


def find_entrypoint(skill_dir):
    """技能入口文件（大写优先，兼容历史小写）。"""

    for name in ("SKILL.md", "skill.md"):
        path = Path(skill_dir) / name
        if path.exists():
            return path

    return None


def discover_skill_dirs(root):
    """递归发现 `root` 下所有含入口文件的技能目录（P117 共享发现函数）。

    - **任意深度**：遇 `SKILL.md`/`skill.md` 不停止下钻，嵌套于技能目录之下
      的子技能（如 `extensions/hotfix-test-doc/skills/create/`）同样计入。
    - 忽略隐藏目录（`.` 开头）；`root` 不存在时返回 `[]`（缺源 SKIP）。
    - 返回按路径排序的目录列表（只含叶子技能目录，不含容器目录）。
    """

    root = Path(root)

    if not root.is_dir():
        return []

    skills = []
    seen = set()

    def walk(directory):

        try:
            real = directory.resolve()
        except OSError:  # pragma: no cover - 极端文件系统错误
            return

        if real in seen:
            return

        seen.add(real)

        try:
            children = sorted(directory.iterdir())
        except OSError:  # pragma: no cover - 无权限目录按不可读跳过
            return

        for path in children:
            if not path.is_dir() or path.name.startswith("."):
                continue
            if find_entrypoint(path) is not None:
                skills.append(path)
            walk(path)

    walk(root)

    return sorted(skills)


def _container_dirs(root):
    """容器目录：`root` 顶层下自身无入口、且含子目录的目录（隐藏目录忽略）。

    P117 O1：不递归进入技能目录（技能自身的 `scripts/` 等子目录不是容器）。
    """

    root = Path(root)

    if not root.is_dir():
        return []

    containers = []

    try:
        children = sorted(root.iterdir())
    except OSError:  # pragma: no cover
        return []

    for path in children:
        if not path.is_dir() or path.name.startswith("."):
            continue
        try:
            if find_entrypoint(path) is None and any(
                p.is_dir() for p in path.iterdir()
            ):
                containers.append(path)
        except OSError:  # pragma: no cover
            continue

    return sorted(containers)


def skill_dirs(root):
    """返回 `(skills, containers)`，均按路径排序。

    - `skills`：**叶子技能**目录（含容器目录下的嵌套技能；复用共享递归发现）
    - `containers`：容器目录（自身无入口，仅承载子技能）

    隐藏目录（`.` 开头）一律忽略。`root` 为 ai-system 根或其下的 `skills/`
    均按 `resolve_root(root)/skills` 解析。
    """

    skills_dir = resolve_root(root) / SKILLS_SUBDIR

    if not skills_dir.exists():
        return [], []

    return discover_skill_dirs(skills_dir), _container_dirs(skills_dir)
