"""`aic ui` 的只读数据面：技能清单与链路入口。

Web 端只「看与配」——看有哪些技能、有哪些链路，配好字段后预览提示词并
复制；不拉起任何本地 agent，也不执行子进程。

数据全部来自既有来源，不新增状态源：

- 技能：`skill_scan.scan()`（config/skill-groups.yaml → skill_roots）；
- 链路：`chain.load_chains()`（config/chains.yaml）。

两个函数都只读、无副作用，返回可直接 JSON 序列化的普通结构。
"""

from pathlib import Path

from cli.services import chain as chain_module
from cli.services import skill_scan


def _root(root=None):
    """解析 ai-system 根目录；缺省用本文件推导，与其它 service 一致。"""

    if root:

        return Path(root).resolve()

    return Path(__file__).resolve().parents[2]


def list_skills(root=None, environment=None):
    """返回技能清单（按配置来源顺序，已按 name+realpath 去重）。

    字段：name / description / source / trigger / usage / path。
    path 保留原样字符串，便于页面提示「这个技能从哪来」。
    """

    entries = skill_scan.scan(_root(root), environment)

    skills = []

    for entry in entries:

        skills.append(
            {
                "name": entry.get("name", ""),
                "description": entry.get("description", ""),
                "source": entry.get("source", ""),
                "trigger": entry.get("trigger", ""),
                "usage": entry.get("usage", ""),
                "path": str(entry.get("path", "")),
            }
        )

    return skills


def list_chains(root=None):
    """返回链路入口（config/chains.yaml 原顺序）。

    字段：name / label / icon / scenario / project / blocks[]。
    blocks 只暴露 type + name，够页面展示「这条链由哪些块组成」，
    不暴露任何可执行参数。
    """

    chains = []

    for chain in chain_module.load_chains(_root(root)):

        if not isinstance(chain, dict):

            continue

        blocks = []

        for block in chain.get("blocks") or []:

            if not isinstance(block, dict):

                continue

            blocks.append(
                {
                    "type": block.get("type", ""),
                    "name": block.get("name", ""),
                }
            )

        chains.append(
            {
                "name": chain.get("name", ""),
                "label": chain.get("label", ""),
                "icon": chain.get("icon", ""),
                "scenario": chain.get("scenario", ""),
                "project": chain_module.project_requirement(chain),
                "blocks": blocks,
            }
        )

    return chains


def snapshot(root=None, environment=None):
    """页面初始化用的一次性只读快照（技能 + 链路）。"""

    return {
        "skills": list_skills(root, environment),
        "chains": list_chains(root),
    }
