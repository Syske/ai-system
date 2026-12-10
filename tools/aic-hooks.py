#!/usr/bin/env python3
"""P2-6：agent 原生 PreToolUse 钩子安装与守卫（stdlib，可执行）。

本工具是「agent 原生配置」侧的薄层：

- ``install --agent claude`` 把一条 PreToolUse matcher 合并进 Claude
  ``settings.json``（保留既有 hooks 与其他键，幂等，写前 ``.bak``）；
- ``install --agent codex`` 只写 deny 列表（Codex 原生配置没有 allow 语义，
  因此绝不写 allow 白名单；生成 ``config/hooks.codex.yaml``）；
- ``guard --agent claude|codex`` 从 stdin 读 hook JSON，按
  ``config/hooks.yaml`` 单一真源给出 ALLOW / DENY / PASSTHROUGH 三态；
  默认 PASSTHROUGH，坏输入 fail-open（stderr 一行说明）；
- ``status`` / ``uninstall`` 查看或移除本工具写入的条目，不碰其他 hook。

它刻意不实现网络/沙箱，也不改 ``cli/services/pre_tool_hooks.py`` 与
``config/pre-tool-hooks.yaml`` 的既有内部 pre_launch 守卫行为：那一个是
「调用前 skill-artifact 开关」，本工具是「agent 原生 PreToolUse 规则」。
"""

from __future__ import annotations

import argparse
import copy
import fnmatch
import json
import os
import re
import shlex
import sys
from pathlib import Path

try:  # PyYAML 是 ai-system 既有依赖；无新依赖。
    import yaml
except ImportError:  # pragma: no cover - 环境异常时给出可操作错误
    yaml = None

AI_ROOT = Path(__file__).resolve().parents[1]
TOOL_PATH = Path(__file__).resolve()
DEFAULT_RULES = AI_ROOT / "config" / "hooks.yaml"
DEFAULT_CODEX = AI_ROOT / "config" / "hooks.codex.yaml"

ALLOW = "ALLOW"
DENY = "DENY"
PASSTHROUGH = "PASSTHROUGH"
DECISIONS = (ALLOW, DENY, PASSTHROUGH)


# ---------------------------------------------------------------------------
# rules
# ---------------------------------------------------------------------------

def load_rules(path: str | None = None) -> dict:
    """读取并规范化 hooks.yaml；返回 {default, rules}。"""
    if yaml is None:  # pragma: no cover
        raise RuntimeError("PyYAML 不可用（ai-system 既有依赖缺失）")
    rules_path = Path(path) if path else DEFAULT_RULES
    with open(rules_path, "r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    if not isinstance(data, dict):
        raise ValueError(f"hooks 配置必须是映射：{rules_path}")
    default = str(data.get("default", "passthrough")).lower()
    if default not in ("allow", "deny", "passthrough"):
        default = "passthrough"
    rules = data.get("rules") or []
    if not isinstance(rules, list):
        raise ValueError(f"hooks.rules 必须是列表：{rules_path}")
    normalized = []
    for index, rule in enumerate(rules):
        if not isinstance(rule, dict):
            raise ValueError(f"hooks.rules[{index}] 必须是映射")
        normalized.append({
            "id": str(rule.get("id") or f"rule-{index + 1}"),
            "tool": str(rule.get("tool") or "*"),
            "match": rule.get("match") or {},
            "decision": str(rule.get("decision") or "deny").lower(),
            "reason": str(rule.get("reason") or ""),
        })
    return {"default": default, "rules": normalized}


def _decision_of(value: str) -> str:
    value = (value or "").lower()
    return {"allow": ALLOW, "deny": DENY, "passthrough": PASSTHROUGH}.get(value, PASSTHROUGH)


def _tool_matches(pattern: str, tool_name: str) -> bool:
    pattern = (pattern or "*").strip()
    if pattern == "*":
        return True
    names = {part.strip().lower() for part in pattern.split("|") if part.strip()}
    return (tool_name or "").lower() in names


def _candidate_paths(tool_input: dict) -> list[str]:
    paths: list[str] = []
    for key in ("file_path", "path", "notebook_path", "target_file", "target"):
        value = tool_input.get(key)
        if isinstance(value, str) and value:
            paths.append(value)
    edits = tool_input.get("edits")
    if isinstance(edits, list):
        for edit in edits:
            if isinstance(edit, dict):
                value = edit.get("file_path") or edit.get("path")
                if isinstance(value, str) and value:
                    paths.append(value)
    return paths


def _as_path(value: str, workspace_root: Path) -> Path:
    expanded = os.path.expanduser(value)
    path = Path(expanded)
    if not path.is_absolute():
        path = workspace_root / path
    return path.resolve()


def _path_glob_matches(value: str, pattern: str, workspace_root: Path) -> bool:
    expanded = os.path.expanduser(pattern)
    pattern_path = Path(expanded)
    if not pattern_path.is_absolute():
        pattern_path = workspace_root / pattern_path
    return fnmatch.fnmatch(str(_as_path(value, workspace_root)), str(pattern_path))


def _outside_workspace(value: str, workspace_root: Path) -> bool:
    path = _as_path(value, workspace_root)
    root = workspace_root.resolve()
    try:
        return os.path.commonpath([str(path), str(root)]) != str(root)
    except ValueError:
        return True


def evaluate_rule(rule: dict, tool_name: str, tool_input: dict, workspace_root: Path) -> bool:
    """判断单条规则是否命中（match 中多个键为 AND 语义）。"""
    if not _tool_matches(str(rule.get("tool") or "*"), tool_name):
        return False
    match = rule.get("match") or {}
    if not isinstance(match, dict):
        return False

    candidates = _candidate_paths(tool_input)
    command = tool_input.get("command")
    command = command if isinstance(command, str) else ""

    known = False
    if "path" in match:
        known = True
        pattern = str(match.get("path") or "")
        if not pattern or not any(_path_glob_matches(item, pattern, workspace_root) for item in candidates):
            return False
    if match.get("path_outside_workspace"):
        known = True
        if not candidates or not any(_outside_workspace(item, workspace_root) for item in candidates):
            return False
    if "command" in match:
        known = True
        pattern = str(match.get("command") or "")
        if not pattern or not command:
            return False
        try:
            if not re.search(pattern, command):
                return False
        except re.error:
            return False
    return known


# ---------------------------------------------------------------------------
# guard
# ---------------------------------------------------------------------------

def _read_hook_payload() -> tuple[dict | None, str | None]:
    raw = sys.stdin.read()
    if not raw.strip():
        return None, "empty stdin"
    try:
        payload = json.loads(raw)
    except (TypeError, ValueError) as exc:
        return None, f"invalid JSON: {exc}"
    if not isinstance(payload, dict):
        return None, "hook payload is not a JSON object"
    return payload, None


def _reason_text(rule: dict) -> str:
    reason = rule.get("reason") or ""
    return f"{rule.get('id')}: {reason}".rstrip(": ")


def _emit_deny(rule: dict, agent: str) -> int:
    reason = _reason_text(rule)
    payload = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }
    print(json.dumps(payload, ensure_ascii=False))
    print(f"DENY: {reason}", file=sys.stderr)
    return 2


def guard(args) -> int:
    payload, error = _read_hook_payload()
    if error:
        print(f"WARN: {error}; failing open (PASSTHROUGH)", file=sys.stderr)
        return 0

    tool_name = (
        payload.get("tool_name")
        or payload.get("tool")
        or payload.get("name")
        or ""
    )
    tool_input = payload.get("tool_input") or payload.get("input") or {}
    if not isinstance(tool_input, dict):
        print("WARN: hook tool_input is not an object; failing open (PASSTHROUGH)", file=sys.stderr)
        return 0

    try:
        config = load_rules(args.config)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"WARN: cannot load hooks rules: {exc}; failing open (PASSTHROUGH)", file=sys.stderr)
        return 0

    workspace_root = Path(args.workspace).resolve() if getattr(args, "workspace", None) else Path.cwd().resolve()
    for rule in config["rules"]:
        if not evaluate_rule(rule, str(tool_name), tool_input, workspace_root):
            continue
        decision = _decision_of(rule["decision"])
        if decision == DENY:
            return _emit_deny(rule, args.agent)
        if decision == ALLOW:
            return 0
        # passthrough 规则显式命中：继续看后续规则，最终仍默认放行。
    return 0


# ---------------------------------------------------------------------------
# Claude install / status / uninstall（安装、状态与卸载）
# ---------------------------------------------------------------------------

def _claude_target(args) -> Path:
    if getattr(args, "target", None):
        return Path(args.target).expanduser().resolve()
    if getattr(args, "scope", "project") == "user":
        return Path("~/.claude/settings.json").expanduser().resolve()
    return (Path.cwd() / ".claude" / "settings.json").resolve()


def _guard_command(agent: str) -> str:
    python = sys.executable or "python3"
    return f"{shlex.quote(python)} {shlex.quote(str(TOOL_PATH))} guard --agent {agent}"


def _load_settings(target: Path) -> dict:
    if not target.exists():
        return {}
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"无法解析已有 settings.json：{target}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"settings.json 顶层必须是对象：{target}")
    return data


def _ensure_pre_tool_use(settings: dict) -> list:
    hooks = settings.setdefault("hooks", {})
    if not isinstance(hooks, dict):
        raise ValueError("settings.json 的 hooks 必须是对象")
    pre = hooks.setdefault("PreToolUse", [])
    if not isinstance(pre, list):
        raise ValueError("settings.json 的 hooks.PreToolUse 必须是数组")
    return pre


def _has_command(pre: list, command: str) -> bool:
    for entry in pre:
        if not isinstance(entry, dict):
            continue
        for hook in entry.get("hooks") or []:
            if isinstance(hook, dict) and hook.get("command") == command:
                return True
    return False


def _write_json(target: Path, settings: dict, *, backup: bool) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    if backup and target.exists():
        backup_path = target.with_name(target.name + ".bak")
        backup_path.write_text(target.read_text(encoding="utf-8"), encoding="utf-8")
    target.write_text(
        json.dumps(settings, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def install_claude(args) -> int:
    target = _claude_target(args)
    settings = _load_settings(target)
    updated = copy.deepcopy(settings)
    pre = _ensure_pre_tool_use(updated)
    command = _guard_command("claude")
    changed = False
    if not _has_command(pre, command):
        pre.append({
            "matcher": args.matcher,
            "hooks": [{"type": "command", "command": command}],
        })
        changed = True

    if args.dry_run:
        print(json.dumps(updated, ensure_ascii=False, indent=2))
        return 0

    if changed:
        _write_json(target, updated, backup=True)
        print(f"installed: {target}")
    else:
        print(f"already installed: {target}")
    return 0


def uninstall_claude(args) -> int:
    target = _claude_target(args)
    if not target.exists():
        print(f"not installed: {target}")
        return 0
    settings = _load_settings(target)
    updated = copy.deepcopy(settings)
    hooks = updated.get("hooks") or {}
    pre = hooks.get("PreToolUse") if isinstance(hooks, dict) else None
    if not isinstance(pre, list):
        print(f"not installed: {target}")
        return 0

    marker = str(TOOL_PATH)
    kept = []
    removed = False
    for entry in pre:
        if not isinstance(entry, dict):
            kept.append(entry)
            continue
        remaining = []
        for hook in entry.get("hooks") or []:
            command = hook.get("command") if isinstance(hook, dict) else None
            if isinstance(command, str) and marker in command and "guard --agent claude" in command:
                removed = True
                continue
            remaining.append(hook)
        if remaining:
            new_entry = dict(entry)
            new_entry["hooks"] = remaining
            kept.append(new_entry)
        elif entry.get("hooks"):
            # 该条目的所有 hook 都是本工具写入的：整条移除，避免空 matcher。
            removed = True
        else:
            kept.append(entry)

    if not removed:
        print(f"not installed: {target}")
        return 0
    updated["hooks"]["PreToolUse"] = kept
    _write_json(target, updated, backup=True)
    print(f"uninstalled: {target}")
    return 0


def status_claude(target: Path) -> tuple[bool, int]:
    if not target.exists():
        return False, 0
    try:
        settings = _load_settings(target)
    except ValueError:
        return False, 0
    pre = (settings.get("hooks") or {}).get("PreToolUse") if isinstance(settings.get("hooks"), dict) else None
    count = 0
    if isinstance(pre, list):
        for entry in pre:
            if not isinstance(entry, dict):
                continue
            for hook in entry.get("hooks") or []:
                command = hook.get("command") if isinstance(hook, dict) else None
                if isinstance(command, str) and str(TOOL_PATH) in command and "guard --agent claude" in command:
                    count += 1
    return count > 0, count


# ---------------------------------------------------------------------------
# Codex install / status / uninstall（安装、状态与卸载）
# ---------------------------------------------------------------------------

def _codex_target(args) -> Path:
    return Path(args.target).expanduser().resolve() if getattr(args, "target", None) else DEFAULT_CODEX


def codex_payload() -> dict:
    config = load_rules()
    deny_rules = []
    for rule in config["rules"]:
        if rule["decision"] == "deny":
            deny_rules.append({
                "id": rule["id"],
                "tool": rule["tool"],
                "match": rule["match"],
                "reason": rule["reason"],
            })
    return {
        "version": 1,
        "default": "passthrough",
        "deny": deny_rules,
        "source": "config/hooks.yaml",
    }


def _dump_yaml(data: dict) -> str:
    if yaml is None:  # pragma: no cover
        return json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    return yaml.safe_dump(data, allow_unicode=True, sort_keys=False)


def install_codex(args) -> int:
    target = _codex_target(args)
    text = _dump_yaml(codex_payload())
    if args.dry_run:
        sys.stdout.write(text)
        return 0
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        target.with_name(target.name + ".bak").write_text(
            target.read_text(encoding="utf-8"), encoding="utf-8"
        )
    target.write_text(text, encoding="utf-8")
    print(f"installed: {target}")
    return 0


def uninstall_codex(args) -> int:
    target = _codex_target(args)
    if not target.exists():
        print(f"not installed: {target}")
        return 0
    backup = target.with_name(target.name + ".bak")
    backup.write_text(target.read_text(encoding="utf-8"), encoding="utf-8")
    target.unlink()
    print(f"uninstalled: {target}")
    return 0


def status_codex(target: Path) -> tuple[bool, int]:
    if not target.exists():
        return False, 0
    try:
        with open(target, "r", encoding="utf-8") as handle:
            data = yaml.safe_load(handle) if yaml else {}
        return True, len((data or {}).get("deny") or [])
    except (OSError, ValueError):
        return True, 0


# ---------------------------------------------------------------------------
# cli
# ---------------------------------------------------------------------------

def _add_target_options(parser):
    parser.add_argument("--scope", choices=("project", "user"), default="project",
                        help="claude 安装作用域：project=<cwd>/.claude/settings.json，user=~/.claude/settings.json")
    parser.add_argument("--target", default=None,
                        help="显式 settings.json（Claude）或 hooks.codex.yaml（Codex）路径，优先于 --scope")
    parser.add_argument("--dry-run", action="store_true",
                        help="只打印将要写入的内容，不落盘")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="aic-hooks.py",
        description="P2-6 agent 原生 PreToolUse 钩子：install/guard/status/uninstall。"
                    " 规则单一真源是 config/hooks.yaml。",
        epilog="Codex 原生配置没有 allow 语义，所以 install --agent codex 只写 deny 列表"
               "（生成 config/hooks.codex.yaml），绝不写 allow 白名单。",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    install = sub.add_parser("install", help="安装 agent 原生 hook 配置")
    install.add_argument("--agent", required=True, choices=("claude", "codex"))
    install.add_argument("--matcher", default="*", help="Claude PreToolUse matcher（默认 *）")
    _add_target_options(install)

    uninstall = sub.add_parser("uninstall", help="移除本工具写入的 hook 条目")
    uninstall.add_argument("--agent", required=True, choices=("claude", "codex"))
    uninstall.add_argument("--scope", choices=("project", "user"), default="project")
    uninstall.add_argument("--target", default=None)

    status = sub.add_parser("status", help="查看本工具安装状态")
    status.add_argument("--agent", choices=("claude", "codex"), default=None,
                        help="不传则同时检查 claude 与 codex")
    status.add_argument("--scope", choices=("project", "user"), default="project")
    status.add_argument("--target", default=None)
    status.add_argument("--json", action="store_true", help="以 JSON 输出")

    guard_parser = sub.add_parser("guard", help="从 stdin 读 agent hook JSON 并给出三态判定")
    guard_parser.add_argument("--agent", required=True, choices=("claude", "codex"))
    guard_parser.add_argument("--config", default=None, help="规则文件（默认 config/hooks.yaml）")
    guard_parser.add_argument("--workspace", default=None,
                              help="workspace 根（默认 cwd；用于 path_outside_workspace）")

    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "guard":
        return guard(args)
    if args.command == "install":
        return install_claude(args) if args.agent == "claude" else install_codex(args)
    if args.command == "uninstall":
        return uninstall_claude(args) if args.agent == "claude" else uninstall_codex(args)
    if args.command == "status":
        results = {}
        if args.agent in (None, "claude"):
            installed, count = status_claude(_claude_target(args))
            results["claude"] = {"installed": installed, "count": count, "target": str(_claude_target(args))}
        if args.agent in (None, "codex"):
            installed, count = status_codex(_codex_target(args))
            results["codex"] = {"installed": installed, "count": count, "target": str(_codex_target(args))}
        if args.json:
            print(json.dumps(results, ensure_ascii=False))
        else:
            for name, item in results.items():
                state = "installed" if item["installed"] else "not-installed"
                print(f"{name}: {state} ({item['count']} rule hook(s)) {item['target']}")
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
