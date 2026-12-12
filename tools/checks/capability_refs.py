"""第 46 项检查：capability_refs —— 文档里的 skill / gate / tool 引用名可解析。

语义（report-only，仅 change 档执行，绝不 error）：
  * 扫描面（相对 ai-system 根）：`workflows/*.md`、`templates/prompts/*.md`、
    `cli/commands/*.md`。
  * 引用形态（4 类；只判「名字」，路径与占位符不算引用）：
      1) 显式前缀 `skill:<name>` / `gate:<name>` / `tool:<name>`；
      2) 技能旗标 `--skill <name>` / `--skill=<name>`；
      3) 清单 `skills: [a, b]` 与块清单 `skills:` + `- a`；
      4) 反引号裸技能名 + skill 词：`` `review` skill ``。
  * 名字池一律取自 t1 的 Capability Router 派生注册表（`derive_registry`），
    不复制派生逻辑、不维护第二份清单：
      - skill 池 = kind ∈ {skill, main-chain} 的 id 后缀 ∪ alias；
      - gate  池 = kind == gate 的 id 后缀 ∪ alias；
      - tool  池 = 注册表里 `tools/` 开头的 entrypoint 脚本名 ∪ 磁盘
        `tools/*.py`、`tools/checks/*.py` 的文件名 / 词干。
  * 未知名 → 1 条 WARN（同一 (kind, name) 去重，报首个 `文件:行` 与总处数），
    不刷屏；本检查绝不 error。
  * 安全跳过（SKIP/INFO，0 WARN 0 error，绝不崩）：无扫描目录、注册表派生失败、
    `config/main-chain-capabilities.yaml` 缺失或坏（gate 腿跳过）、`skills/` 或
    `tools/` 缺失（对应腿跳过）、单个 md 读不出。

约束：只读——不写盘、不改被检文件、零新依赖、不缓存结果。
"""

from __future__ import annotations

import re
from pathlib import Path

from .base import ROOT, load_yaml

# 扫描面：workflow / prompt / 命令文档（相对 ai-system 根）。
SCAN_GLOBS = ("workflows/*.md", "templates/prompts/*.md", "cli/commands/*.md")

# 形态 1：显式前缀。左侧不得是标识符字符，避免 `checkstyle-gate:` 之类误命中。
_PREFIXED = re.compile(r"(?<![A-Za-z0-9_-])(skill|gate|tool):([A-Za-z0-9][A-Za-z0-9_.:/-]*)")
# 形态 2：`--skill <name>` / `--skill=<name>`（`--skill-artifact` 不会被命中）。
_SKILL_FLAG = re.compile(r"--skill[= ]+([A-Za-z0-9][A-Za-z0-9_.:/-]*)")
# 形态 3a：行内清单 `skills: [a, b]`。
_INLINE_LIST = re.compile(r"^\s*skills:\s*\[([^\]]*)\]")
# 形态 3b：块清单起始行 `skills:`。
_BLOCK_START = re.compile(r"^\s*skills:\s*$")
# 形态 3b：块清单条目 `- a`。
_BLOCK_ITEM = re.compile(r"^\s*-\s*([A-Za-z0-9][A-Za-z0-9_.:-]*)")
# 形态 4：反引号裸技能名 + skill 词（`` `review` skill ``）。
_TICKED_SKILL = re.compile(r"`([^`\s]+)`\s+skill\b")

# 引用名尾部的标点，归一化时剥掉。
_TRAILING = ".,;:!?)]}>\"'，。；：、）】》"


def _norm(token):
    """归一化候选引用名；返回 None 表示不是名字引用（空/路径/占位符）。"""
    name = str(token or "").strip().strip("`'\"").strip()
    name = name.rstrip(_TRAILING)
    if not name or "/" in name:
        return None
    if name.startswith("<") or name.startswith("{{"):  # 占位符
        return None
    return name


def _scan_text(text):
    """抽取一段文本里的引用 → [(kind, name, lineno)]（行号从 1 起）。"""
    refs = []
    in_block = False
    for lineno, line in enumerate(text.splitlines(), 1):
        found = []
        for match in _PREFIXED.finditer(line):
            found.append((match.group(1), _norm(match.group(2))))
        for match in _SKILL_FLAG.finditer(line):
            found.append(("skill", _norm(match.group(1))))
        inline = _INLINE_LIST.match(line)
        if inline:
            for item in inline.group(1).split(","):
                found.append(("skill", _norm(item)))
            in_block = False
        elif _BLOCK_START.match(line):
            in_block = True
        elif in_block:
            item = _BLOCK_ITEM.match(line)
            if item:
                found.append(("skill", _norm(item.group(1))))
            elif line.strip():
                in_block = False
        for match in _TICKED_SKILL.finditer(line):
            found.append(("skill", _norm(match.group(1))))
        refs.extend((kind, name, lineno) for kind, name in found if name)
    return refs


def _rel(path, root):
    """仓库相对路径（POSIX）；取不到相对路径时退回绝对路径。"""
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return str(path)


def _derive_pools(root):
    """从派生注册表建名字池 → (pools, problems)。

    `pools[kind]` 为集合，或 None 表示该腿不可用（对应引用按「跳过」计，
    不判未知）；`problems` 是各腿不可用的原因（逐条 SKIP，不 error）。
    注册表本身不可用时返回 `(None, [原因])`，由调用方整条 SKIP。
    """

    try:
        from cli.services.capabilities import derive_registry

        entries = derive_registry(root)
    except Exception as exc:  # 派生失败不崩：整条检查降级为 SKIP
        return None, [f"registry 派生失败: {exc}"]

    skills, gates, tools = set(), set(), set()
    for entry in entries:
        kind = entry.get("kind")
        names = {name for name in (entry.get("aliases") or []) if name}
        cid = str(entry.get("id") or "")
        if ":" in cid:
            names.add(cid.split(":", 1)[1])
        if kind in ("skill", "main-chain"):
            skills |= names
        elif kind == "gate":
            gates |= names
        entrypoint = str(entry.get("entrypoint") or "")
        if entrypoint.startswith("tools/"):
            tools.add(Path(entrypoint).stem)
            tools.add(Path(entrypoint).name)

    # tool 腿面向 tools/ 下的脚本本身（`tool:check.py` / `tool:check`）。
    for pattern in ("tools/*.py", "tools/checks/*.py"):
        for path in Path(root).glob(pattern):
            tools.add(path.stem)
            tools.add(path.name)

    problems = []
    if not (Path(root) / "skills").is_dir():
        skills = None
        problems.append("skills/ 缺失，skill 腿跳过")
    caps = Path(root) / "config" / "main-chain-capabilities.yaml"
    if not caps.is_file():
        gates = None
        problems.append("config/main-chain-capabilities.yaml 缺失，gate 腿跳过")
    elif "__error__" in load_yaml(caps):
        gates = None
        problems.append("config/main-chain-capabilities.yaml 解析失败，gate 腿跳过")
    if not (Path(root) / "tools").is_dir():
        tools = None
        problems.append("tools/ 缺失，tool 腿跳过")

    return {"skill": skills, "gate": gates, "tool": tools}, problems


def check_capability_refs(c, root=None, registry=None):
    """capability_refs：workflow / prompt / 命令文档里的引用名必须可解析。

    `root` 仅用于测试注入（fixture 目录）；`registry` 同理，缺省即从 SSOT 派生。
    生产调用不传任何参数。
    """

    root = Path(root or ROOT)

    targets = []
    for pattern in SCAN_GLOBS:
        targets.extend(sorted(root.glob(pattern)))
    if not targets:
        c.skip("capability_refs", f"{root} 下无扫描目标（{'、'.join(SCAN_GLOBS)}）")
        return

    if registry is None:
        pools, problems = _derive_pools(root)
        if pools is None:
            c.skip("capability_refs", problems[0])
            return
        for problem in problems:
            c.skip("capability_refs", problem)
    else:
        pools = registry
        problems = []

    unknown = {}  # (kind, name) -> ["文件:行", ...]
    scanned = 0
    unreadable = []
    counted = {"skill": 0, "gate": 0, "tool": 0}
    skipped_refs = 0

    for path in targets:
        try:
            text = path.read_text(encoding="utf-8")
        except Exception:
            unreadable.append(path)
            continue
        scanned += 1
        rel = _rel(path, root)
        for kind, name, lineno in _scan_text(text):
            pool = pools.get(kind)
            if pool is None:  # 该腿依赖缺失：按跳过计，不判未知
                skipped_refs += 1
                continue
            counted[kind] += 1
            if name not in pool:
                unknown.setdefault((kind, name), []).append(f"{rel}:{lineno}")

    for (kind, name), places in sorted(unknown.items()):
        extra = ""
        if len(places) > 1:
            extra = f"；另 {len(places) - 1} 处：{', '.join(places[1:4])}"
        c.warn(f"capability_refs: 未知 {kind} 引用 '{name}'（{places[0]}{extra}）")

    total = sum(counted.values())
    info = (
        f"capability_refs: 扫描 {scanned} 个文档，解析 {total} 条引用"
        f"（skill={counted['skill']} / gate={counted['gate']} / "
        f"tool={counted['tool']}）；未知 {len(unknown)} 个；"
        f"跳过 {skipped_refs} 条引用；{len(unreadable)} 个文档读不出"
    )
    if problems:
        info += f"（{len(problems)} 条腿依赖缺失）"
    c.infos = getattr(c, "infos", [])
    c.infos.append(info)
    print(f"  [INFO] {info}")
