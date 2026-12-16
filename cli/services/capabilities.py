"""只读 Capability Router：`aic capabilities list|query|verify`。

**设计约束（本模块的全部硬规则）**

- **派生，不复制**：注册表在每次调用时从既有 SSOT 现算，不落盘、不新建第二份
  清单文件。SSOT 来源：
  `skills/*/SKILL.md`（经 `tools/skill_index.py` 的唯一定义）、
  `config/workflow-registry.yaml` + `config/workflows/*.yaml`、
  `tools/checks` 注册表（`checks._entries`）、
  `cli/commands/*.md`、
  `config/hooks.yaml`、
  `config/main-chain-capabilities.yaml`（外部技能 + 门禁）、
  `config/capability-registry.yaml`（机器能力：gate-set / contract-eval / skill-artifact），
  以及 `config/menu.yaml`（仅用于 status：hidden_* → internal）。
- **只存指针**：每个条目只有 id / kind / entrypoint / path / status / aliases /
  evidence_level / verified_at，不复制任何说明、描述或正文。
- **路径解析基准显式**：所有 `path` / `entrypoint` 都是**相对 ai-system 根**
  的 POSIX 相对路径；ai-system 之外的资产显式写成 `../extensions/...`。
  基准由 `_root()` 给出（`cli/services/capabilities.py` 的上两级目录）。
- **未知 ID 精确拒绝**：`query` 只做精确匹配（id 优先，其次 alias 全等），
  零命中即 exit 2，绝不输出「最接近猜测」；多命中（如 `review` 同时是 skill
  与 workflow）同样 exit 2 并列出候选，让调用方用限定 id 消歧。
- **deprecated 不静默映射**：status=deprecated 的条目按原 id 返回自身，绝不
  自动改写成替代条目的 entrypoint；CLI 会在 stderr 显式提示已废弃。
- **只读、零状态写**：除 `stat` 读 mtime 外不触碰文件系统；无网络、无缓存、
  无新依赖（仅标准库 + 既有 `cli.utils.yaml`）。

用法：
  aic capabilities list [--kind KIND] [--json]
  aic capabilities query <id|alias> [--json]
  aic capabilities verify [--json]
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

KINDS = (
    "skill",
    "workflow",
    "command",
    "check",
    "hook",
    "gate",
    "main-chain",
    "machine",
)

#: 每个条目必须携带的字段（验收口径）。
REQUIRED_FIELDS = (
    "id",
    "kind",
    "entrypoint",
    "path",
    "status",
    "aliases",
    "evidence_level",
    "verified_at",
)

STATUS_AVAILABLE = "available"
STATUS_INTERNAL = "internal"
STATUS_DISABLED = "disabled"
STATUS_DEPRECATED = "deprecated"

#: 派生条目都是「SSOT 已声明」层级；verify 负责把声明升级为可解析证据。
EVIDENCE_DECLARED = "declared"

EXIT_OK = 0
EXIT_VERIFY_FAILED = 1
EXIT_USAGE = 2


class CapabilityError(Exception):
    """能力查询的基类错误（CLI 统一转成 exit 2）。"""


class UnknownCapability(CapabilityError):
    """未知 id/alias：精确拒绝，不做模糊匹配。"""

    def __init__(self, token):
        super().__init__(token)
        self.token = token


class AmbiguousCapability(CapabilityError):
    """一个 token 命中多个能力（例如 `review` 同时是 skill 与 workflow）。"""

    def __init__(self, token, matches):
        super().__init__(token)
        self.token = token
        self.matches = matches


# ---------------------------------------------------------------------------
# 基础工具
# ---------------------------------------------------------------------------


def _root():
    """ai-system 根目录（所有 path/entrypoint 的解析基准）。"""

    return Path(__file__).resolve().parents[2]


def _load_yaml(path):
    """读取 YAML；文件缺失时返回空 dict（只读派生不应因缺文件崩溃）。"""

    try:
        from cli.utils.yaml import load_yaml
    except ImportError:  # pragma: no cover - 仅在极端环境缺失依赖时
        return {}

    try:
        data = load_yaml(path)
    except OSError:
        return {}

    return data if isinstance(data, dict) else {}


def _iso_from_mtime(path):
    """文件 mtime → ISO8601(UTC, 秒)；不存在返回 None。"""

    try:
        mtime = path.stat().st_mtime
    except OSError:
        return None

    return datetime.fromtimestamp(mtime, tz=timezone.utc).isoformat(timespec="seconds")


def _posix(path):
    return Path(path).as_posix()


def _entry(cid, kind, entrypoint, path, status, aliases, root):
    """构造一个只含指针的注册表条目。"""

    cleaned = []
    for alias in aliases:
        if alias and alias not in cleaned:
            cleaned.append(alias)

    entry = {
        "id": cid,
        "kind": kind,
        "entrypoint": _posix(entrypoint),
        "path": _posix(path),
        "status": status,
        "aliases": cleaned,
        "evidence_level": EVIDENCE_DECLARED,
        "verified_at": _iso_from_mtime(root / entrypoint),
    }

    if entry["verified_at"] is None:
        entry["verified_at"] = _iso_from_mtime(root / path)

    return entry


def _hidden_names(root):
    """从 menu.yaml 读 hidden_workflows / hidden_commands（仅用于 status）。"""

    menu = _load_yaml(root / "config" / "menu.yaml")

    hidden_workflows = set(menu.get("hidden_workflows") or [])
    hidden_commands = set(menu.get("hidden_commands") or [])

    return hidden_workflows, hidden_commands


# ---------------------------------------------------------------------------
# SSOT 派生：skills
# ---------------------------------------------------------------------------


def _load_skill_index(root):
    """按路径加载 `tools/skill_index.py`（tools 不是可 import 的包）。"""

    path = root / "tools" / "skill_index.py"

    spec = importlib.util.spec_from_file_location("_aic_skill_index", path)

    if spec is None or spec.loader is None:
        raise CapabilityError(f"cannot load {path}")

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    return module


def _derive_skills(root):
    skill_index = _load_skill_index(root)

    skills_dir = root / "skills"

    entries = []

    for skill_dir in skill_index.skill_dirs(root)[0]:
        entrypoint = skill_index.find_entrypoint(skill_dir)

        if entrypoint is None:  # pragma: no cover - skill_dirs 保证有入口
            continue

        relative = skill_dir.relative_to(skills_dir)

        # id 用 skills/ 下的相对路径（`/`→`:`），保证全局唯一；
        # alias 用目录名，便于 `query implement` 这类人类输入。
        cid = "skill:" + "/".join(relative.parts).replace("/", ":")

        entries.append(
            _entry(
                cid,
                "skill",
                entrypoint.relative_to(root),
                entrypoint.relative_to(root),
                STATUS_AVAILABLE,
                [skill_dir.name],
                root,
            )
        )

    return entries


# ---------------------------------------------------------------------------
# SSOT 派生：workflows
# ---------------------------------------------------------------------------


def _derive_workflows(root):
    hidden_workflows, _ = _hidden_names(root)

    registry = _load_yaml(root / "config" / "workflow-registry.yaml")
    registered = registry.get("workflows") or {}

    entries = []
    seen = set()

    for name in sorted(registered):
        doc = root / "workflows" / f"{name}.md"
        config = root / "config" / "workflows" / f"{name}.yaml"

        # 入口优先取 workflow 文档；文档缺失时退回它的声明式配置。
        entrypoint = doc if doc.is_file() else config
        path = doc if doc.is_file() else config

        entries.append(
            _entry(
                f"workflow:{name}",
                "workflow",
                entrypoint.relative_to(root),
                path.relative_to(root),
                STATUS_INTERNAL if name in hidden_workflows else STATUS_AVAILABLE,
                [name],
                root,
            )
        )
        seen.add(name)

    # registry 之外、但 config/workflows/*.yaml 里声明的运行模式
    # （当前仅 bugfix-modes：bugfix workflow 的模式配置，无独立 workflow 文档）。
    workflows_config_dir = root / "config" / "workflows"

    for config in sorted(workflows_config_dir.glob("*.yaml")):
        name = config.stem

        if name in seen:
            continue

        doc = root / "workflows" / f"{name}.md"
        entrypoint = doc if doc.is_file() else config

        entries.append(
            _entry(
                f"workflow:{name}",
                "workflow",
                entrypoint.relative_to(root),
                config.relative_to(root),
                STATUS_INTERNAL,
                [name],
                root,
            )
        )

    return entries


# ---------------------------------------------------------------------------
# SSOT 派生：commands
# ---------------------------------------------------------------------------


def _derive_commands(root):
    _, hidden_commands = _hidden_names(root)

    commands_dir = root / "cli" / "commands"

    entries = []

    for doc in sorted(commands_dir.glob("aic-*.md")):
        name = doc.stem[len("aic-"):]

        entries.append(
            _entry(
                f"command:{name}",
                "command",
                doc.relative_to(root),
                doc.relative_to(root),
                STATUS_INTERNAL if name in hidden_commands else STATUS_AVAILABLE,
                [name],
                root,
            )
        )

    return entries


# ---------------------------------------------------------------------------
# SSOT 派生：checks（tools/checks 注册表）
# ---------------------------------------------------------------------------


def _load_checks_module(root):
    """导入 `tools/checks` 包（父目录 `tools` 临时入 sys.path）。"""

    tools_dir = str(root / "tools")

    inserted = tools_dir not in sys.path

    if inserted:
        sys.path.insert(0, tools_dir)

    try:
        import checks  # noqa: PLC0415 - 延迟导入，避免影响 cli 启动
    finally:
        if inserted and tools_dir in sys.path:
            sys.path.remove(tools_dir)

    return checks


def _check_target(fn):
    """从 lambda 的 co_names 找回它调用的 check 函数（用于定位模块文件）。"""

    checks = sys.modules.get("checks")

    if checks is None:  # pragma: no cover - 调用前已导入
        return None

    for name in fn.__code__.co_names:
        candidate = getattr(checks, name, None)

        if callable(candidate) and getattr(candidate, "__module__", "").startswith("checks"):
            return candidate

    return None


def _derive_checks(root):
    checks = _load_checks_module(root)

    entries = []

    for name, legs in checks._entries({}, {}):
        fn = next(iter(legs.values()))
        target = _check_target(fn)

        if target is None:  # pragma: no cover - 注册表形态变化时兜底
            module_path = "tools/checks/__init__.py"
        else:
            module_file = sys.modules[target.__module__].__file__
            module_path = _posix(Path(module_file).resolve().relative_to(root))

        entries.append(
            _entry(
                f"check:{name}",
                "check",
                module_path,
                module_path,
                STATUS_AVAILABLE,
                [name],
                root,
            )
        )

    return entries


# ---------------------------------------------------------------------------
# SSOT 派生：hooks
# ---------------------------------------------------------------------------


def _derive_hooks(root):
    hooks = _load_yaml(root / "config" / "hooks.yaml")

    entrypoint = "tools/aic-hooks.py"

    entries = []

    for rule in hooks.get("rules") or []:
        rule_id = rule.get("id")

        if not rule_id:
            continue

        entries.append(
            _entry(
                f"hook:{rule_id}",
                "hook",
                entrypoint,
                entrypoint,
                STATUS_AVAILABLE,
                [rule_id],
                root,
            )
        )

    return entries


# ---------------------------------------------------------------------------
# SSOT 派生：gates + main-chain 外部能力
# ---------------------------------------------------------------------------


def _first_script(cmd, workspace_root):
    """从 gate 命令里取第一个真实存在的 `.py` 脚本（相对 ai-system 输出）。"""

    for token in (cmd or "").split():
        token = token.strip("'\"")

        if not token.endswith(".py"):
            continue

        candidate = workspace_root / token

        if not candidate.is_file():
            continue

        try:
            return _posix(candidate.resolve().relative_to(workspace_root / "ai-system"))
        except ValueError:
            return None

    return None


def _derive_gates(root):
    data = _load_yaml(root / "config" / "main-chain-capabilities.yaml")

    gates = (data.get("gates") or {}).get("develop") or []

    entries = []

    for gate in gates:
        name = gate.get("name")

        if not name:
            continue

        entrypoint = _first_script(gate.get("cmd"), root.parent)

        if entrypoint is None:
            # 没有可解析脚本的 gate（如 checkstyle 走外部 jar）只指向声明处。
            entrypoint = "config/main-chain-capabilities.yaml"

        entries.append(
            _entry(
                f"gate:{name}",
                "gate",
                entrypoint,
                "config/main-chain-capabilities.yaml",
                STATUS_AVAILABLE if gate.get("enabled", True) else STATUS_DISABLED,
                [name],
                root,
            )
        )

    return entries


def _derive_main_chain(root):
    """主链可选外部能力（`extensions/` 下的技能）。

    与核心 skills 重复的条目（如 wayfinder 已在 skills/ 内）跳过，避免同一
    能力两个 id / alias 冲突；同一 skill 在多个阶段出现只登记一次。
    """

    data = _load_yaml(root / "config" / "main-chain-capabilities.yaml")

    capabilities = data.get("capabilities") or {}

    entries = []
    seen = set()

    for phase in sorted(capabilities):
        for item in capabilities[phase] or []:
            skill = item.get("skill")

            if not skill or skill in seen:
                continue

            declared = (item.get("path") or "").rstrip("/")

            if declared.startswith("skills/"):
                # 核心技能已由 skills/ 派生覆盖，不重复登记。
                seen.add(skill)
                continue

            skill_dir = declared if declared else f"extensions/{skill}"

            # 统一到「相对 ai-system 根」的显式基准。
            base = skill_dir
            if not base.startswith("../") and not (root / base).is_dir():
                base = f"../{base}"

            entrypoint = f"{base}/SKILL.md"

            entries.append(
                _entry(
                    f"main-chain:{skill}",
                    "main-chain",
                    entrypoint,
                    entrypoint,
                    STATUS_AVAILABLE if item.get("enabled", True) else STATUS_DISABLED,
                    [skill],
                    root,
                )
            )
            seen.add(skill)

    return entries


def _derive_machine(root):
    """机器能力（`config/capability-registry.yaml`，即 `aic-invoke.py --capability <id>`）。

    与 `tools/aic-invoke.py` 共用同一份清单（只存指针）；id 前缀 `machine:`，
    别名保留裸 id（如 `gate-set`），让 `aic capabilities query gate-set` 可命中。
    """

    data = _load_yaml(root / "config" / "capability-registry.yaml")

    entries = []

    for item in data.get("capabilities") or []:
        cid = item.get("id")

        if not cid:
            continue

        entries.append(
            _entry(
                f"machine:{cid}",
                "machine",
                item.get("entrypoint") or "tools/aic-invoke.py",
                "config/capability-registry.yaml",
                item.get("status") or STATUS_AVAILABLE,
                [cid],
                root,
            )
        )

    return entries


# ---------------------------------------------------------------------------
# 公共 API
# ---------------------------------------------------------------------------


def derive_registry(ai_root=None):
    """从既有 SSOT 现算完整注册表（不落盘、不缓存）。"""

    root = Path(ai_root) if ai_root is not None else _root()

    entries = []
    entries.extend(_derive_skills(root))
    entries.extend(_derive_workflows(root))
    entries.extend(_derive_commands(root))
    entries.extend(_derive_checks(root))
    entries.extend(_derive_hooks(root))
    entries.extend(_derive_gates(root))
    entries.extend(_derive_main_chain(root))
    entries.extend(_derive_machine(root))

    return entries


def list_capabilities(kind=None, ai_root=None):
    """按 kind 过滤后的注册表（kind=None 返回全部）。"""

    entries = derive_registry(ai_root)

    if kind is None:
        return entries

    if kind not in KINDS:
        raise ValueError(f"unknown kind: {kind!r} (expected one of {KINDS})")

    return [entry for entry in entries if entry["kind"] == kind]


def find_capability(token, ai_root=None, entries=None):
    """精确匹配 id（优先）或 alias；零命中 → UnknownCapability，多命中 → Ambiguous。"""

    pool = derive_registry(ai_root) if entries is None else list(entries)

    by_id = [entry for entry in pool if entry["id"] == token]

    if by_id:
        matches = by_id
    else:
        matches = [entry for entry in pool if token in entry["aliases"]]

    if not matches:
        raise UnknownCapability(token)

    if len(matches) > 1:
        raise AmbiguousCapability(token, matches)

    return matches[0]


def verify(entries=None, ai_root=None):
    """校验注册表：id 唯一、必填字段齐全、entrypoint/path 存在且可读。

    返回错误字符串列表；空列表表示通过。`entries` 仅用于测试注入坏条目。
    """

    root = Path(ai_root) if ai_root is not None else _root()

    pool = derive_registry(root) if entries is None else list(entries)

    errors = []
    seen = {}

    for entry in pool:
        cid = entry.get("id")

        if not cid:
            errors.append("entry without id")
            continue

        if cid in seen:
            errors.append(f"duplicate id: {cid}")
        seen[cid] = entry

        for field in REQUIRED_FIELDS:
            if field not in entry:
                errors.append(f"{cid}: missing field: {field}")

        entrypoint = entry.get("entrypoint")

        if not entrypoint:
            errors.append(f"{cid}: missing entrypoint")
        else:
            target = root / entrypoint

            if not target.is_file():
                errors.append(f"{cid}: entrypoint not found: {entrypoint}")
            elif not os.access(str(target), os.R_OK):
                errors.append(f"{cid}: entrypoint not readable: {entrypoint}")

        path = entry.get("path")

        if not path:
            errors.append(f"{cid}: missing path")
        elif not (root / path).exists():
            errors.append(f"{cid}: path not found: {path}")

    return errors


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _emit(payload):
    sys.stdout.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")


def _print_list(entries):
    if not entries:
        sys.stdout.write("(no capabilities)\n")
        return

    width = max(len(entry["id"]) for entry in entries)

    for entry in entries:
        sys.stdout.write(
            f"{entry['id']:<{width}}  {entry['kind']:<10}  "
            f"{entry['status']:<10}  {entry['entrypoint']}\n"
        )


def _print_query(entry):
    sys.stdout.write(f"id:         {entry['id']}\n")
    sys.stdout.write(f"kind:       {entry['kind']}\n")
    sys.stdout.write(f"status:     {entry['status']}\n")
    sys.stdout.write(f"entrypoint: {entry['entrypoint']}\n")
    sys.stdout.write(f"path:       {entry['path']}\n")


def build_parser():
    parser = argparse.ArgumentParser(
        prog="aic capabilities",
        description=(
            "只读能力路由：从既有 SSOT 派生统一注册表；"
            "list 列出、query 精确解析唯一入口、verify 校验指针可解析。"
        ),
    )

    sub = parser.add_subparsers(dest="command", required=True)

    list_parser = sub.add_parser("list", help="列出全部能力（可按 kind 过滤）")
    list_parser.add_argument("--kind", choices=KINDS, help="只列某一类能力")
    list_parser.add_argument("--json", action="store_true", help="输出 JSON")

    query_parser = sub.add_parser("query", help="按 id 或 alias 精确解析唯一能力")
    query_parser.add_argument("token", metavar="<id|alias>", help="能力 id（推荐）或唯一别名")
    query_parser.add_argument("--json", action="store_true", help="输出 JSON")

    verify_parser = sub.add_parser("verify", help="校验 entrypoint/path 可解析、id 唯一")
    verify_parser.add_argument("--json", action="store_true", help="输出 JSON")

    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)

    root = _root()

    try:
        if args.command == "list":
            entries = list_capabilities(kind=args.kind, ai_root=root)

            if args.json:
                _emit(
                    {
                        "version": 1,
                        "base": _posix(root),
                        "count": len(entries),
                        "items": entries,
                    }
                )
            else:
                _print_list(entries)

            return EXIT_OK

        if args.command == "query":
            entry = find_capability(args.token, ai_root=root)

            if entry["status"] == STATUS_DEPRECATED:
                # 不静默映射：返回条目本身，但把废弃状态显式喊出来。
                print(
                    f"[aic capabilities] WARNING: {entry['id']} is deprecated "
                    f"(not redirected; inspect its entrypoint before use)",
                    file=sys.stderr,
                )

            if args.json:
                _emit({"item": entry})
            else:
                _print_query(entry)

            return EXIT_OK

        if args.command == "verify":
            errors = verify(ai_root=root)

            if args.json:
                _emit({"ok": not errors, "errors": errors})

            if errors:
                for error in errors:
                    print(f"[aic capabilities] FAIL: {error}", file=sys.stderr)
                return EXIT_VERIFY_FAILED

            count = len(derive_registry(root))

            sys.stdout.write(
                f"OK: {count} capabilities verified "
                f"(ids unique; entrypoint/path resolvable)\n"
            )
            return EXIT_OK

    except UnknownCapability as exc:
        print(
            f"[aic capabilities] ERROR: unknown capability id: {exc.token} "
            f"(exact match required; no nearest-match guessing — "
            f"run `aic capabilities list` for valid ids)",
            file=sys.stderr,
        )
        return EXIT_USAGE

    except AmbiguousCapability as exc:
        candidates = ", ".join(entry["id"] for entry in exc.matches)
        print(
            f"[aic capabilities] ERROR: ambiguous capability token: {exc.token} "
            f"(matches {len(exc.matches)}: {candidates}; "
            f"use a qualified id instead)",
            file=sys.stderr,
        )
        return EXIT_USAGE

    except (OSError, ValueError) as exc:
        print(f"[aic capabilities] ERROR: {exc}", file=sys.stderr)
        return EXIT_USAGE

    parser.error("unknown capabilities command")
    return EXIT_USAGE


if __name__ == "__main__":
    sys.exit(main())
