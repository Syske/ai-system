"""子代理任务书生成器：`aic prompt subagent`。

**设计约束（本模块的硬规则）**

- **只出子代理任务书，不出主链提示词**：内容是「看不到本会话的子代理」能独自开工的
  最小任务书 = 任务 + 上下文 + 输出契约 + 角色要求 + 规则指针；不调 PromptBuilder
  （主链提示词 ~21.5K tokens，含 phase / exit criteria，子代理用不上）。
- **只读渲染**：stdout 输出；不写文件、不读 stdin、不启动/派发子代理。
- **输出契约内联但现读**：`templates/prompts/worker-contract.md` 是 SSOT，构建时
  现读原文内联，不在本模块或模板里复制正文（否则改契约要改两处）。
- **角色要求按段取**：`templates/prompts/subagent-roles.md` 按 `## <role>` 分段，
  只取被选角色的那一段。
- **指针去重**：公共指针 3 条 + 角色指针 1 条，按绝对路径去重后输出；角色要求只写
  指针短名，避免同一路径在同一份任务书里出现两次。
- **未知角色 / 缺参 / 任务文件不存在 / 未知 skill → exit 2**。

用法：
  aic prompt subagent --role <reviewer|worker|verifier|researcher> \\
      (--task-file <path> | --task <text>) [--workspace ID] [--change ID] \\
      [--task-id T-NNN] [--scope <path> ...] [--skill <name> ...] \\
      [--repo <path>] [--commit <sha>] [--round N]
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

EXIT_OK = 0
EXIT_USAGE = 2

ROLES = ("reviewer", "worker", "verifier", "researcher")

#: 主链阶段名直接当别名（`review` / `develop` / `verify` / `research`）。
ROLE_ALIASES = {
    "review": "reviewer",
    "develop": "worker",
    "implement": "worker",
    "verify": "verifier",
    "research": "researcher",
    "explore": "researcher",
}

ROLE_STAGES = {
    "reviewer": "review",
    "worker": "develop",
    "verifier": "verify",
    "researcher": "research",
}

ROLE_POINTERS = {
    "reviewer": "templates/runtime/runtime-review.md",
    "worker": "templates/runtime/runtime-develop.md",
    "verifier": "templates/runtime/runtime-verify.md",
    "researcher": "governance/CONTEXT_LOADING.md",
}

COMMON_POINTERS = (
    "governance/SOURCE_OF_TRUTH.md",
    "governance/standards/common/output-discipline.md",
    "loaders/standards-loader.md",
)

PROMPTS_REL = Path("templates") / "prompts"
TEMPLATE_REL = PROMPTS_REL / "subagent.md"
ROLES_REL = PROMPTS_REL / "subagent-roles.md"
CONTRACT_REL = PROMPTS_REL / "worker-contract.md"

_PLACEHOLDER_RE = re.compile(r"\{\{([a-z_]+)\}\}")
_SECTION_RE = re.compile(r"^##\s+([A-Za-z][A-Za-z_-]*)\s*$", re.MULTILINE)


def _root():
    """ai-system 根（`cli/services` 的上两级）。"""
    return Path(__file__).resolve().parents[2]


def resolve_role(raw):
    """角色名或阶段别名 → 规范角色名；未知 → ValueError。"""
    token = (raw or "").strip().lower()
    if token in ROLES:
        return token
    alias = ROLE_ALIASES.get(token)
    if alias:
        return alias
    known = ", ".join(ROLES)
    aliases = ", ".join(sorted(ROLE_ALIASES))
    raise ValueError(f"unknown role: {raw!s} (roles: {known}; aliases: {aliases})")


def role_rules(root, role):
    """从 `subagent-roles.md` 取 `## <role>` 那一段正文。"""
    text = (Path(root) / ROLES_REL).read_text(encoding="utf-8")
    matches = list(_SECTION_RE.finditer(text))
    for index, match in enumerate(matches):
        if match.group(1).lower() != role:
            continue
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        body = text[start:end].strip()
        if not body:
            raise ValueError(f"empty role section: {role} in {ROLES_REL.as_posix()}")
        return body
    raise ValueError(f"missing role section: {role} in {ROLES_REL.as_posix()}")


def _pointer_paths(root, role):
    """公共指针 + 角色指针，按绝对路径去重（保序）。"""
    ordered = []
    seen = set()
    for rel in list(COMMON_POINTERS) + [ROLE_POINTERS[role]]:
        path = str((Path(root) / rel).resolve())
        if path in seen:
            continue
        seen.add(path)
        ordered.append(path)
    return ordered


def _skill_pointer(root, name):
    """`--skill` 项 → SKILL.md 绝对路径；未知 → ValueError。"""
    raw = (name or "").strip()
    if not raw:
        raise ValueError("empty skill name")
    candidate = Path(raw).expanduser()
    if candidate.is_absolute() and candidate.is_file():
        return str(candidate)
    if len(candidate.parts) > 1 or candidate.suffix:
        if candidate.is_file():
            return str(candidate.resolve())
        raise ValueError(f"skill file not found: {raw}")
    skill_md = Path(root) / "skills" / raw / "SKILL.md"
    if skill_md.is_file():
        return str(skill_md.resolve())
    raise ValueError(f"unknown skill: {raw} (see `aic capabilities list --kind skill`)")


def _context_lines(
    root,
    role,
    workspace,
    change,
    task_id,
    scope,
    skills,
    repo,
    commit,
    round_no,
):
    lines = []

    ws_dir = None
    if workspace:
        ws_dir = Path(root).parent / "workspaces" / workspace
        lines.append(f"- workspace: {ws_dir}")

    if change:
        if ws_dir is not None:
            lines.append(f"- change: {ws_dir / 'openspec' / 'changes' / change}")
        else:
            lines.append(f"- change: {change}")

    if task_id:
        if ws_dir is not None and change and "/" not in task_id and not task_id.endswith(".md"):
            card = (
                ws_dir / "openspec" / "changes" / change / "tasks" / "cards" / f"{task_id}.md"
            )
            lines.append(f"- 任务卡: {card}")
        else:
            lines.append(f"- 任务卡: {task_id}")

    if scope:
        lines.append("- 范围内: " + ", ".join(scope))

    if skills:
        lines.append("- 技能指针: " + ", ".join(_skill_pointer(root, item) for item in skills))

    if repo:
        lines.append(f"- 仓库: {Path(repo).expanduser().resolve()}")

    if commit:
        lines.append(f"- reviewed commit: {commit}")

    if round_no is not None:
        lines.append(f"- 轮次: {round_no}")
    elif role == "reviewer":
        lines.append("- 轮次: 0")

    return lines


def build(
    role,
    task,
    *,
    workspace=None,
    change=None,
    task_id=None,
    scope=(),
    skills=(),
    repo=None,
    commit=None,
    round_no=None,
    root=None,
):
    """渲染一份子代理任务书（纯函数，只读模板与契约文件）。"""
    base = Path(root) if root is not None else _root()
    canonical = resolve_role(role)

    task_text = (task or "").strip()
    if not task_text:
        raise ValueError("empty task text (use --task or --task-file)")

    template = (base / TEMPLATE_REL).read_text(encoding="utf-8")
    contract = (base / CONTRACT_REL).read_text(encoding="utf-8").strip()
    rules = role_rules(base, canonical)
    context = _context_lines(
        base,
        canonical,
        workspace,
        change,
        task_id,
        list(scope or ()),
        list(skills or ()),
        repo,
        commit,
        round_no,
    )
    pointers = _pointer_paths(base, canonical)

    values = {
        "role": canonical,
        "stage": ROLE_STAGES[canonical],
        "task": task_text,
        "context": "\n".join(context) if context else "- （未提供）",
        "worker_contract": contract,
        "rules": rules,
        "pointers": "\n".join(f"- {path}" for path in pointers),
    }

    # 只校验模板自身的占位符（task 正文里若有 {{x}} 原样保留，不报错）。
    unknown = sorted(
        {
            match.group(0)
            for match in _PLACEHOLDER_RE.finditer(template)
            if match.group(1) not in values
        }
    )
    if unknown:
        raise ValueError(f"unresolved template placeholder(s): {', '.join(unknown)}")

    return _PLACEHOLDER_RE.sub(
        lambda match: values.get(match.group(1), match.group(0)), template
    )


def build_parser():
    parser = argparse.ArgumentParser(
        prog="aic prompt",
        description=(
            "子代理任务书生成：把任务 + 上下文 + 输出契约 + 角色要求 + 规则指针渲染成"
            "一段自足的提示词（只写 stdout，不派发、不写文件）。"
        ),
    )

    sub = parser.add_subparsers(dest="kind", required=True)

    subagent = sub.add_parser(
        "subagent", help="生成一份子代理任务书（reviewer / worker / verifier / researcher）"
    )
    subagent.add_argument(
        "--role",
        required=True,
        help=(
            "reviewer | worker | verifier | researcher"
            "（别名 review / develop / verify / research）"
        ),
    )
    task_group = subagent.add_mutually_exclusive_group(required=True)
    task_group.add_argument("--task", help="任务正文（内联文本）")
    task_group.add_argument("--task-file", help="任务正文文件路径")
    subagent.add_argument("--workspace", help="workspace id（推导 <workspace_root>/workspaces/<id>）")
    subagent.add_argument("--change", help="change id（推导 openspec/changes/<id>）")
    subagent.add_argument(
        "--task-id", help="任务卡 id（T-NNN，推导 tasks/cards/<id>.md）或任务卡路径"
    )
    subagent.add_argument("--scope", action="append", default=[], help="范围内路径（可重复）")
    subagent.add_argument("--skill", action="append", default=[], help="SKILL.md 名称或路径（可重复）")
    subagent.add_argument("--repo", help="代码仓库根（scope 的相对基准）")
    subagent.add_argument("--commit", help="reviewed commit sha")
    subagent.add_argument("--round", type=int, help="评审轮次（仅 reviewer 用；默认 0）")

    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        role = resolve_role(args.role)
    except ValueError as exc:
        print(f"[aic prompt] ERROR: {exc}", file=sys.stderr)
        return EXIT_USAGE

    if args.task_file:
        task_path = Path(args.task_file).expanduser()
        if not task_path.is_file():
            print(f"[aic prompt] ERROR: task file not found: {args.task_file}", file=sys.stderr)
            return EXIT_USAGE
        try:
            task = task_path.read_text(encoding="utf-8")
        except OSError as exc:
            print(f"[aic prompt] ERROR: {exc}", file=sys.stderr)
            return EXIT_USAGE
    else:
        task = args.task

    try:
        text = build(
            role,
            task,
            workspace=args.workspace,
            change=args.change,
            task_id=args.task_id,
            scope=args.scope,
            skills=args.skill,
            repo=args.repo,
            commit=args.commit,
            round_no=args.round,
        )
    except (OSError, ValueError) as exc:
        print(f"[aic prompt] ERROR: {exc}", file=sys.stderr)
        return EXIT_USAGE

    sys.stdout.write(text if text.endswith("\n") else text + "\n")
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())