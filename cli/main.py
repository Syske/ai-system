import argparse
import hashlib
import os
import sys
import subprocess
import time
from pathlib import Path

from cli.services.agent_detect import resolve_launch_command
from cli.services.agent_picker import NonInteractiveInputRequired
from cli.services.prompt_builder import PromptBuilder
from cli.services.wizard import Wizard
from cli.utils.clipboard import copy
from cli.utils.file import write_text
from cli.utils.yaml import load_yaml


def _config_files():
    """两份关键配置路径：workspace 层 + 机器层（P36 触发层 T-b）。"""
    import os
    root = Path(__file__).resolve().parents[1]
    ws_cfg = root / "config" / "environments" / "local.yaml"
    home_cfg = Path(
        os.environ.get("AI_HOME_CONFIG")
        or Path.home() / ".config" / "ai-system" / "env.yaml"
    )
    return ws_cfg, home_cfg


def _env_uninitialized():
    """只读检测：机器层 env.yaml 是否缺失（P29 权威位置）。

    workspace 层 config/environments/{env}.yaml 是**可选兜底**（仓库内、被
    gitignore、仓库级清理会删），其缺失不构成「未初始化」——否则每次 aic
    都会误报（2026-09-28 巡检发现）。见 reports/proposals/P29-HOME-ENV-CONFIG.md。
    """
    return not _config_files()[1].exists()


def _offer_env_init(allow_prompt=True):
    """P36 T-b：未初始化 + TTY → 中文提示确认后执行 env-init；非交互 stderr 一行指引。

    allow_prompt=False（未显式 --interactive/--tui 或 --no-input）时即使 stdin 是
    TTY 也只输出指引，绝不读取 stdin。
    """
    missing = [str(_config_files()[1])] if _env_uninitialized() else []

    if not allow_prompt or not sys.stdin.isatty():
        print(
            f"[aic] 环境未初始化（缺: {', '.join(missing)}）。请运行: python tools/setup.py --env-init",
            file=sys.stderr,
        )
        return

    print(
        "⚠️  环境未初始化（配置缺失）："
    )
    for p in missing:
        print(f"   - {p}")
    ans = input("是否现在初始化环境？(y/N): ").strip()
    if ans.lower() in ("y", "yes"):
        try:
            import tools.setup as setup
            setup.env_init(
                Path(__file__).resolve().parents[1],
                "local",
                interactive=True,
            )
        except Exception as exc:  # pragma: no cover
            print(f"初始化失败: {exc}")
    else:
        print("跳过（可稍后运行: python tools/setup.py --env-init）")


def _run_project_id(context):
    """从 wizard context 取运行归属（Workspace ID 优先，兼容旧 Project ID）。"""
    if not isinstance(context, dict):
        return None
    for key in ("Workspace ID", "Project ID"):
        value = context.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _launch_task_scope(builder, context):
    from cli.services import providers, run_log

    context = context if isinstance(context, dict) else {}
    project = _run_project_id(context)
    task = context.get("Task ID")
    task = (task.strip() or None) if isinstance(task, str) else None
    scope = {}
    if run_log.task_key(project, None, task):
        change = context.get("Change ID")
        if not change:
            changes = providers.task_card_changes(builder.root.parent / "workspaces", project, task)
            if len(changes) != 1:
                return project, task, scope
            change = changes.pop()
        if run_log.task_key(project, change, task):
            scope["change_id"] = change
    return project, task, scope


def _start_launch_run(builder, name, context, kind="workflow"):
    """在启动外部 agent 前建立本次 run（P0-3 运行期接线）。"""
    from cli.services import run_log

    project, task, scope = _launch_task_scope(builder, context)
    return run_log.start_run(
        kind,
        name,
        workspace_root=builder.root.parent,
        ai_system_root=builder.root,
        project_id=project,
        cwd=builder.root.parent,
        task_id=task,
        **scope,
    )


def _wizard_workflow_prompt(builder, name, context, run):
    prompt = builder.build(name, context, run=run)
    if run is not None:
        scope = run.task_scope
    else:
        project, task, change = _launch_task_scope(builder, context)
        scope = (project, change["change_id"], task) if change else None
    if scope is None:
        return prompt
    project, change, task = scope
    location = f"openspec/changes/{change}/tasks/cards/" if change is not None else "tasks/cards/"
    return (
        f"{prompt.rstrip()}\n\n# Task Scope\n\n"
        f"Use task `{task}` only in `workspaces/{project}/{location}`. "
        "Do not substitute a same-numbered task from another directory.\n"
    )


_SNAPSHOT_IGNORE_DIRS = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".venv",
        "venv",
        "node_modules",
        "runs",
        "logs",
    }
)

_ARTIFACT_SNAPSHOT_LIMIT = 500


def _artifact_snapshot(root, limit=_ARTIFACT_SNAPSHOT_LIMIT):
    """生成产物最小快照：相对路径 + 字节数 + sha256。

    跳过运行时目录/版本库/依赖缓存；按路径排序并设上限，保证真实 workspace
    上也不会无界扫描。仅记录机器事实，不判断产物是否合格。
    """

    root = Path(root).resolve()

    if not root.is_dir():
        return []

    artifacts = []

    for dirpath, dirnames, filenames in os.walk(root):

        dirnames[:] = sorted(
            name
            for name in dirnames
            if name not in _SNAPSHOT_IGNORE_DIRS
        )

        for filename in sorted(filenames):

            path = Path(dirpath) / filename

            try:
                stat = path.stat()
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
            except OSError:
                continue

            artifacts.append(
                {
                    "path": str(path.relative_to(root)),
                    "size": stat.st_size,
                    "sha256": digest,
                }
            )

            if len(artifacts) >= limit:
                return artifacts

    return artifacts


def _provider_sandbox(config, provider):
    """返回 provider.sandbox 配置（dict）；缺失/非法一律视为未启用。"""
    if config is None or not provider:
        return {}
    provider_config = getattr(config, "provider_config", None)
    if not isinstance(provider_config, dict):
        provider_config = config if isinstance(config, dict) else {}
    providers = provider_config.get("providers", {})
    if not isinstance(providers, dict):
        return {}
    entry = providers.get(provider)
    if not isinstance(entry, dict):
        return {}
    sandbox = entry.get("sandbox") or {}
    return sandbox if isinstance(sandbox, dict) else {}


def _policy_default_proxy_endpoint(ai_system_root):
    """从扁平 sandbox-policy.yaml 读 default_proxy_endpoint（CLI 已依赖 PyYAML）。"""
    root = Path(ai_system_root).resolve() if ai_system_root is not None else Path(__file__).resolve().parents[1]
    try:
        policy = load_yaml(root / "config" / "sandbox-policy.yaml") or {}
    except Exception:  # noqa: BLE001 - 配置缺失不应阻断默认关闭的启动
        return ""
    value = policy.get("default_proxy_endpoint") if isinstance(policy, dict) else ""
    return str(value or "").strip()


def _build_sandbox_command(tool, cwd, net, proxy_endpoint, ai_system_root):
    """把原 agent 启动命令包成 tools/sandbox-run 调用（shell=True 字符串）。"""
    import shlex

    root = Path(ai_system_root).resolve() if ai_system_root is not None else Path(__file__).resolve().parents[1]
    script = root / "tools" / "sandbox-run"
    if not script.is_file():
        script = Path(__file__).resolve().parents[1] / "tools" / "sandbox-run"
    cwd_text = str(Path(cwd).resolve())
    parts = ["python3", str(script), "--net", net]
    if proxy_endpoint:
        parts += ["--proxy-endpoint", proxy_endpoint]
    parts += ["--rw", cwd_text, "--cwd", cwd_text, "--"]
    return " ".join(shlex.quote(part) for part in parts) + " " + tool


def _launch_env(run):
    """子进程专用环境：注入本次 run 身份，绝不修改全局 os.environ。

    run 为 None 时返回 None（不注入），保持 `_launch` 的既有继承环境行为。
    """
    if run is None:
        return None
    env = dict(os.environ)
    env["AIC_RUN_JSONL"] = str(run.jsonl_path)
    env["AIC_RUN_ID"] = run.run_id
    return env


def _verify_card_commands(run, wizard, sandboxed):
    from shutil import which

    from cli.services import card_store, providers, run_log

    label = f"[aic] 卡片命令验证（{run.run_id}）"
    try:
        card, commands = card_store.scoped_verification_commands(run.workspace_root, run.task_scope)
    except (OSError, ValueError) as exc:
        print(f"{label}: 未核验（{exc}）")
        return
    if run_log.card_verification_exit_codes(run, commands) is None:
        print(f"{label}: 未核验（运行身份与日志不符）")
        return

    cwd = None
    if sandboxed:
        print("[aic] 本次启用了隔离；不在隔离外执行卡片命令。")
    elif wizard is not None:
        repositories = providers.project_repos(wizard, run.project_id)
        if repositories:
            paths = {Path(repo["path"]).resolve() for repo in repositories.get("available") or []
                     if isinstance(repo, dict) and repo.get("path")}
            if len(paths) == 1 and not repositories.get("unavailable"):
                cwd = paths.pop()
        else:
            repo = providers.repo_path_for(wizard, run.project_id)
            if repo is not None:
                cwd = Path(repo).resolve()
        if cwd is None or not cwd.is_dir():
            cwd = None
            print("[aic] 无法确定唯一可用的业务仓库，不执行卡片命令。")

    bash = which("bash") if cwd is not None else None
    if cwd is not None and not bash:
        print("[aic] 找不到 Bash，不执行卡片命令。")
    if bash:
        bash = Path(bash).resolve()
        print(f"[aic] 卡片：{str(card)!r}\n[aic] 执行目录：{str(cwd)!r}")
        for command in commands:
            print(f"  {command!r}")
        try:
            approved = input("使用 Bash 原样执行以上卡片命令？[y/N] ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            approved = ""
        if approved in ("y", "yes"):
            env = dict(os.environ)
            for key in ("AIC_RUN_ID", "AIC_RUN_JSONL", "BASH_ENV"):
                env.pop(key, None)
            for command in commands:
                started = time.monotonic()
                try:
                    result = subprocess.run(
                        [bash, "-c", command], cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                    )
                    run_log.record_tool_observed(
                        run, command, result.returncode, int((time.monotonic() - started) * 1000),
                        source=run_log.CARD_VERIFY_SOURCE,
                    )
                except OSError as exc:
                    print(f"[aic] 未取得验证证据：{exc}", file=sys.stderr)
                except KeyboardInterrupt:
                    print()
                    break

    codes = run_log.card_verification_exit_codes(run, commands)
    if codes is None:
        print(f"{label}: 未核验（运行身份与日志不符）")
        return
    overall = "失败" if any(code not in (0, None) for code in codes.values()) else (
        "未核验" if None in codes.values() else "成功"
    )
    print(f"{label}: {overall}")
    for command, code in codes.items():
        status = "未核验" if code is None else f"{'成功' if code == 0 else '失败'}（退出码 {code}）"
        print(f"  {status}: {command!r}")


def _launch(
    tool,
    cwd,
    run=None,
    name=None,
    ai_system_root=None,
    *,
    provider=None,
    config=None,
    sandbox=False,
    no_sandbox=False,
    proxy_endpoint=None,
    verify_wizard=None,
):
    """启动外部 agent，并在进程接缝记录产物快照/退出码/工具观测。

    P2-5②：provider.sandbox.enabled 或显式 --sandbox 时，把命令包成
    tools/sandbox-run；--no-sandbox 强制关闭。默认不包裹，行为与今天一致。
    """
    from cli.services import command_hooks, run_log

    launch_env = _launch_env(run)

    if run is None:

        workspace = Path(cwd).resolve()
        ai_root = (
            Path(ai_system_root).resolve()
            if ai_system_root is not None
            else workspace / "ai-system"
        )
        run = run_log.start_run(
            "command",
            name or "launch",
            workspace_root=workspace,
            ai_system_root=ai_root,
            cwd=workspace,
        )

    artifact_root = Path(cwd).resolve()
    artifacts_before = _artifact_snapshot(artifact_root)

    run_log.record_artifact_snapshot(run, "before", artifacts_before)

    command_hooks.emit(
        "pre_launch",
        tool=tool,
        cwd=str(artifact_root),
        run=run,
        artifacts_before=artifacts_before,
    )

    started = time.monotonic()
    code = None
    duration_ms = None
    close_reason = "exited"
    call_started = False

    sandbox_cfg = _provider_sandbox(config, provider)
    use_sandbox = bool(sandbox) or bool(sandbox_cfg.get("enabled", False))
    if no_sandbox:
        use_sandbox = False
    launch_command = tool
    if use_sandbox:
        net = str(sandbox_cfg.get("net") or "none")
        endpoint = ""
        if net == "proxy":
            endpoint = str(
                proxy_endpoint
                or sandbox_cfg.get("proxy_endpoint")
                or _policy_default_proxy_endpoint(ai_system_root)
                or ""
            ).strip()
        launch_command = _build_sandbox_command(
            tool, cwd, net, endpoint, ai_system_root
        )
        print(
            f"sandbox: on (net={net}, proxy={endpoint or '-'})",
            file=sys.stderr,
        )

    try:

        run_log.record_agent_launched(
            run,
            tool,
            launcher_pid=os.getpid(),
        )

        print(
            f"Launching {tool} in {cwd} ..."
        )

        call_started = True

        call_kwargs = {"cwd": str(cwd), "shell": True}
        if launch_env is not None:
            call_kwargs["env"] = launch_env
        code = subprocess.call(launch_command, **call_kwargs)
        duration_ms = int((time.monotonic() - started) * 1000)

        if code != 0:

            print(
                f"{tool} exited with code {code}."
            )

        if verify_wizard is not None and (run.kind, run.name) == ("workflow", "verify"):
            _verify_card_commands(run, verify_wizard, use_sandbox)
        return code

    except KeyboardInterrupt:

        close_reason = "interrupted"
        raise

    except OSError as exc:

        close_reason = "launch-failed"
        run_log.record_agent_launch_failed(run, tool, exc)
        raise

    finally:

        if duration_ms is None:
            duration_ms = int((time.monotonic() - started) * 1000)
        artifacts_after = _artifact_snapshot(artifact_root)

        try:
            run_log.record_artifact_snapshot(
                run,
                "after",
                artifacts_after,
            )
        except Exception as exc:  # noqa: BLE001 - 快照失败不得阻断收尾
            print(f"[aic] WARN: 写入产物快照失败: {exc}", file=sys.stderr)

        if call_started:

            try:
                run_log.record_tool_observed(
                    run,
                    tool,
                    code,
                    duration_ms,
                )
            except Exception as exc:  # noqa: BLE001
                print(f"[aic] WARN: 写入工具观测失败: {exc}", file=sys.stderr)

        command_hooks.emit(
            "post_launch",
            tool=tool,
            cwd=str(artifact_root),
            run=run,
            exit_code=code,
            duration_ms=duration_ms,
            artifacts_before=artifacts_before,
            artifacts_after=artifacts_after,
        )

        run_log.record_session_closed(
            run,
            exit_code=code,
            duration_ms=duration_ms,
            close_reason=close_reason,
        )


_INTERACTIVE_COMMANDS = {
    "skill": "skill_launcher",
    "skill-launch": "skill_launcher",
    "chain": "chain_launcher",
    "chain-launch": "chain_launcher",
}


# 输入字段 → CLI flag。只登记可非交互传入的字段；找不到映射的字段保守地
# 视为「无法非交互满足」，直接进入 usage，而不是偷偷退回 ask_text。
_INPUT_FLAGS = {
    "Project ID": ("--project", "project"),
    "Workspace ID": ("--project", "project"),
    "Project": ("--project", "project"),
    "Workspace": ("--workspace", "workspace"),
    "Change ID": ("--change", "change"),
    "Task ID": ("--task", "task"),
    "Base Branch": ("--base", "base"),
    "Code Reference": ("--code", "code"),
    "Change Request": ("--request", "request"),
    "Request": ("--request", "request"),
    "Related Issue": ("--issue", "issue"),
    "Issue": ("--issue", "issue"),
    "Release Version": ("--version", "version"),
    "Version": ("--version", "version"),
    "Environment": ("--environment", "environment"),
    "Mode": ("--mode", "mode"),
    "Workflow Name": ("--workflow-name", "workflow_name"),
    "Command Name": ("--command-name", "command_name"),
    "Skill Source URL": ("--skill-source-url", "skill_source_url"),
    "Skill": ("--skill", "skill"),
}


def _non_interactive(parser, target, flags, reason=None):
    """统一非交互缺参出口：usage + 所需 flag + exit 2，绝不读 stdin。"""
    usage = parser.format_usage().strip()
    print(usage, file=sys.stderr)
    print(
        f"aic: error: {target} 在非交互模式下缺少必填参数"
        + (f"（{reason}）" if reason else ""),
        file=sys.stderr,
    )
    if flags:
        print(
            "所需参数: " + " ".join(f"{flag} <value>" for flag in flags),
            file=sys.stderr,
        )
        print(
            f"用法: python3 -m cli.main {target} "
            + " ".join(f"{flag} <value>" for flag in flags),
            file=sys.stderr,
        )
    print(
        "非交互模式不会提问或读取 stdin；如需问答路径请显式加 "
        "--interactive/--tui 并在 TTY 下运行。",
        file=sys.stderr,
    )
    raise SystemExit(2)


def _norm_input_name(name):
    import re

    return re.sub(
        r"\s*\(default:[^)]*\)\s*$",
        "",
        str(name),
    ).strip()


def _required_fields_for_target(root, name):
    """返回目标在非交互模式下必须提供的输入字段名列表。

    - workflow：`## Inputs` 的 Required 字段；另若 frontmatter/outputs 使用
      `<project-id>`/`<project>` 产物路径，则 Project ID 也是硬依赖。
    - command：menu.yaml `command_fields` 中 required=True 的字段。
    - 其他（未知目标）：返回 None，由调用方决定是否报错。
    """
    from pathlib import Path as _Path

    workflow_path = _Path(root) / "workflows" / f"{name}.md"

    if workflow_path.exists():
        from cli.services.workflow_reader import parse_inputs

        text = workflow_path.read_text(encoding="utf-8")
        required, _optional = parse_inputs(text)
        fields = [_norm_input_name(f) for f in required]
        head = text[:1200]
        if (
            "<project-id>" in head
            or "workspaces/<project" in text
            or "workspaces/<project-id>" in text
        ) and "Project ID" not in fields:
            fields.insert(0, "Project ID")
        return fields

    command_paths = [
        _Path(root) / "cli" / "commands" / f"aic-{name}.md",
        _Path(root) / "cli" / "commands" / f"{name}.md",
    ]

    if any(path.exists() for path in command_paths):
        menu = load_yaml(_Path(root) / "config" / "menu.yaml") or {}
        fields = menu.get("command_fields", {}).get(name)
        if fields is None:
            fields = menu.get("default_command_fields", [])
        return [
            _norm_input_name(item[0])
            for item in fields
            if len(item) > 1 and item[1]
        ]

    return None


def _missing_flags(args, fields):
    missing = []
    for field in fields:
        spec = _INPUT_FLAGS.get(field)
        if spec is None:
            # 无法映射到 flag 的必填项：保守报缺，避免静默退回交互。
            missing.append(field)
            continue
        flag, attr = spec
        value = getattr(args, attr, None)
        if value is None or value is False or value == "":
            missing.append(flag)
    # 去重且保持顺序
    return list(dict.fromkeys(missing))


def _run_interactive(builder, args, name, mode=None, project=None):
    """Run an interactive command (skill / chain).

    Returns (prompt, agent) or None (cancelled/quit).
    mode is the wizard-collected Mode field for /aic-skill;
    project is the wizard-collected Project ID for /aic-chain.
    """

    import importlib

    module = importlib.import_module(
        f"cli.services.{_INTERACTIVE_COMMANDS[name]}"
    )

    wizard = Wizard(
        builder.root,
        args.environment
    )

    try:

        if name == "skill":

            return module.run_skill(
                wizard,
                args.agent,
                mode or args.mode
            )

        if name == "chain":

            return module.run(
                wizard,
                args.agent,
                project=project
            )

        return module.run(
            wizard,
            args.agent
        )

    except (EOFError, KeyboardInterrupt):

        return None


def _run_noninteractive(builder, args, name):
    """非交互执行 skill/chain（参数来自 flags，绝不读 stdin）。"""

    import importlib

    module = importlib.import_module(
        f"cli.services.{_INTERACTIVE_COMMANDS[name]}"
    )

    wizard = Wizard(
        builder.root,
        args.environment
    )

    previous = os.environ.get("AIC_NO_INPUT")

    os.environ["AIC_NO_INPUT"] = "1"

    try:

        if name.startswith("skill"):

            return module.run_skill_noninteractive(
                wizard,
                args.skill or [],
                args.task or "",
                agent=args.agent,
            )

        if name.startswith("chain"):

            return module.run_chain_noninteractive(
                wizard,
                args.chain_name,
                task=args.task or "",
                agent=args.agent,
                project=args.project,
            )

        return None

    finally:

        if previous is None:
            os.environ.pop("AIC_NO_INPUT", None)
        else:
            os.environ["AIC_NO_INPUT"] = previous


def _validate_non_interactive(parser, args):
    """在进入任何问答前校验缺参；缺参即 usage + exit 2。"""

    target = args.workflow

    if not target:

        _non_interactive(
            parser,
            "wizard",
            ["--interactive/--tui"],
            "未指定 workflow/command",
        )

    if target in _INTERACTIVE_COMMANDS:

        if target.startswith("skill") and not args.skill:

            _non_interactive(parser, target, ["--skill"])

        if target.startswith("chain") and not args.chain_name:

            _non_interactive(parser, target, ["--chain-name"])

        return

    # 纯渲染（--print-prompt）不启动 agent：提示词本身可含待补字段，故只对
    # skill/chain 这类必须在渲染前确定目标的情况做硬校验。
    if args.print_prompt:

        return

    fields = _required_fields_for_target(
        Path(__file__).resolve().parents[1],
        target,
    )

    if fields is None:

        _non_interactive(
            parser,
            target,
            [],
            f"未知 workflow/command: {target}",
        )

    missing = _missing_flags(args, fields)

    if missing:

        _non_interactive(parser, target, missing)


def _render_answers(args):
    """Answer replay: render prompts from a YAML file without any interaction.

    File shape:
        workflow: <workflow or command name>
        context:  {<Field Label>: <value>, ...}
        chain:    [<name>, ...]        # optional

    Side-effect free by design (no clipboard / save / agent launch) so tests and
    CI can call the real entrypoint and diff the output.
    """

    spec = load_yaml(Path(args.answers))

    if not isinstance(spec, dict) or not spec.get("workflow"):

        print("⚠ --answers 需要 YAML 且含 workflow 字段")

        return

    builder = PromptBuilder(environment=getattr(args, "environment", None))

    name = spec["workflow"]

    context = spec.get("context") or {}

    print(builder.build(name, context))

    for cmd in (spec.get("chain") or []):

        print()
        print("═" * 40)
        print(f"链命令提示词: {cmd}")
        print("═" * 40)
        print()
        print(builder.build(cmd, context))


def _is_default_web_invocation(argv):
    """裸 `aic` 默认起 Web：仅允许 `--no-browser` / `--port`。

    `--tui` / `--interactive`、帮助/版本、任何 workflow 或业务 flag 都走原
    主 parser；缺参仍由非交互校验 exit 2。返回 True 时调用方直接把参数交给
    `cli.services.ui_server.main`，不进入 Wizard/终端菜单。
    """
    rest = list(argv[1:])

    if not rest:
        return True

    if any(token in ("-h", "--help", "--version") for token in rest):
        return False

    if any(token in ("--tui", "--interactive") for token in rest):
        return False

    index = 0

    while index < len(rest):

        token = rest[index]

        if token == "--no-browser":
            index += 1
            continue

        if token == "--port":
            if index + 1 >= len(rest):
                return False
            index += 2
            continue

        if token.startswith("--port="):
            index += 1
            continue

        return False

    return True


def main():

    # P-C：默认人类入口是本地 Web UI；裸 `aic`（可带 --no-browser/--port）在
    # 主 parser 前分流，避免进入 Wizard。`aic --tui` 是显式回退入口。
    if _is_default_web_invocation(sys.argv):
        from cli.services import ui_server
        raise SystemExit(ui_server.main(sys.argv[1:]))

    # P2-3′：`aic card` 是 JSON 原生子命令，独立 argparse；必须在主 parser 前分流，
    # 否则 card/new 等会被当成未知位置参数。
    if len(sys.argv) > 1 and sys.argv[1] == "card":
        from cli.services import card_cli
        raise SystemExit(card_cli.main(sys.argv[2:]))

    # P119 W1：`aic run-log draft` 生成诊断日志骨架，独立 argparse；必须在主
    # parser 前分流，否则 `draft` 会被当成未知位置参数。
    if len(sys.argv) > 1 and sys.argv[1] == "run-log":
        from cli.services import run_log_cli
        raise SystemExit(run_log_cli.main(sys.argv[2:]))

    # P102 P2：`aic run record|confirm` 是 agent/user 事件的写入入口，certainty 由
    # 写入路径固定（record→agent，confirm→user）。独立 argparse，必须在主 parser
    # 前分流（工作流列表里没有名为 run 的 workflow）。
    if len(sys.argv) > 1 and sys.argv[1] == "run":
        from cli.services import run_cli
        raise SystemExit(run_cli.main(sys.argv[2:]))

    # P119 W3：`aic evidence-pin show|checkout|cleanup` 固定证据到指定 commit。
    # 工具是 tools/evidence-pin.py（带连字符，不能直接 import 包名），用 importlib
    # 按文件加载，保持 `aic evidence-pin ...` 与直接运行完全等价。
    if len(sys.argv) > 1 and sys.argv[1] == "evidence-pin":
        import importlib.util
        pin_path = Path(__file__).resolve().parents[1] / "tools" / "evidence-pin.py"
        pin_spec = importlib.util.spec_from_file_location("evidence_pin", pin_path)
        if pin_spec is None or pin_spec.loader is None:
            raise SystemExit(f"cannot load {pin_path}")
        pin_module = importlib.util.module_from_spec(pin_spec)
        pin_spec.loader.exec_module(pin_module)
        raise SystemExit(pin_module.main(sys.argv[2:]))

    # `aic ui` 是本地单人图形界面，独立 argparse 与 HTTP 生命周期；同样
    # 必须在主 parser 前分流，避免 --port/--no-browser 被当成未知参数。
    if len(sys.argv) > 1 and sys.argv[1] == "ui":
        from cli.services import ui_server
        raise SystemExit(ui_server.main(sys.argv[2:]))

    # `aic hooks` 是 P2-6 agent 原生 PreToolUse 配置入口（install/guard/status/
    # uninstall）。工具是 tools/aic-hooks.py（带连字符，不能直接 import 包名），
    # 用 importlib 按文件加载，保持 `aic hooks ...` 与直接运行完全等价。
    if len(sys.argv) > 1 and sys.argv[1] == "hooks":
        import importlib.util
        hooks_path = Path(__file__).resolve().parents[1] / "tools" / "aic-hooks.py"
        spec = importlib.util.spec_from_file_location("aic_hooks", hooks_path)
        if spec is None or spec.loader is None:
            raise SystemExit(f"cannot load {hooks_path}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        raise SystemExit(module.main(sys.argv[2:]))

    # `aic capabilities list|query|verify` 是只读能力路由（从既有 SSOT 派生）。
    # 独立 argparse、无 Wizard 语义，必须在主 parser 前分流；否则 `query <id>`
    # 会被当成未知位置参数。
    if len(sys.argv) > 1 and sys.argv[1] == "capabilities":
        from cli.services import capabilities
        raise SystemExit(capabilities.main(sys.argv[2:]))

    # `aic prompt subagent` 生成子代理任务书（只读 stdout，不派发、不写文件）。
    # 独立 argparse，必须在主 parser 前分流；否则 `subagent` 会被当成未知位置参数。
    if len(sys.argv) > 1 and sys.argv[1] == "prompt":
        from cli.services import subagent_prompt
        raise SystemExit(subagent_prompt.main(sys.argv[2:]))

    # `aic workflow <name>` 是面向脚本/agent 的别名：`workflow` 本身也是维护命令，
    # 仅当第二个 token 不是 flag 时才归一化为目标 workflow（如 workflow develop）。
    if (
        len(sys.argv) > 2
        and sys.argv[1] == "workflow"
        and not sys.argv[2].startswith("-")
    ):
        sys.argv = [sys.argv[0], sys.argv[2]] + sys.argv[3:]

    parser = argparse.ArgumentParser(
        prog="aic",
        description="aic workflow/command 启动器；裸 `aic` 默认启动本地 Web UI（人走 Web），`aic --tui` 进入旧终端菜单；另有子命令 `aic card new|edit|show|list` 用 JSON 原生管理任务卡片。"
    )

    parser.add_argument(
        "workflow",
        nargs="?"
    )

    parser.add_argument(
        "--agent",
        help="Agent to launch for skill-launch (opencode / pi / claude; defaults to interactive pick)"
    )

    parser.add_argument(
        "--project"
    )

    parser.add_argument(
        "--environment",
        help="Environment name; resolves the machine layer ~/.config/ai-system/env.yaml over the optional workspace layer config/environments/{environment}.yaml (default: local). Pre-fills the wizard Environment field when given"
    )

    parser.add_argument(
        "--workspace"
    )

    parser.add_argument(
        "--task"
    )

    parser.add_argument(
        "--change",
        help="Change ID: change set directory name under workspaces/{project_id}/openspec/changes/"
    )

    parser.add_argument(
        "--issue"
    )

    parser.add_argument(
        "--version"
    )

    parser.add_argument(
        "--request",
        help="Change Request: requirement description or change point statement"
    )

    parser.add_argument(
        "--code",
        help="Code Reference: file path / class / method / API path to trace"
    )

    parser.add_argument(
        "--base",
        help="Base Branch for trace diff (default: master)"
    )

    parser.add_argument(
        "--mode",
        choices=[
            "re-entry",
            "weekly",
            "monthly",
            "quarterly",
            "on-demand",
            "launch",
        ],
        help="Execution modifier. re-entry = L3 change re-entry (prepare/spec); weekly/monthly/quarterly/on-demand = maintenance modes (maintain); launch = skill mode (/aic-skill)"
    )

    parser.add_argument(
        "--operation",
        choices=[
            "search",
            "diff",
            "chain",
            "manual"
        ],
        help="Scan operation type: search/diff/chain/manual"
    )

    parser.add_argument(
        "--projects",
        help="Scan Projects (comma separated); empty = all projects"
    )

    parser.add_argument(
        "--compare",
        help="Scan Compare With: second code block for diff"
    )

    parser.add_argument(
        "--keep-results",
        action="store_true",
        help="Scan: keep results to scans/ directory"
    )

    parser.add_argument(
        "--copy",
        action="store_true"
    )

    parser.add_argument(
        "--print-prompt",
        action="store_true",
        help="Render the prompt to stdout only (skip clipboard / save / agent launch); used by tests and CI"
    )

    parser.add_argument(
        "--no-input",
        action="store_true",
        help="Non-interactive: never prompt or read stdin; missing input exits 2"
    )

    parser.add_argument(
        "--sandbox",
        action="store_true",
        help="P2-5②：显式用 tools/sandbox-run 包裹本次 agent 启动（provider.sandbox.enabled 的 opt-in 覆盖）"
    )

    parser.add_argument(
        "--no-sandbox",
        action="store_true",
        help="P2-5②：强制关闭 sandbox 包裹（覆盖 provider.sandbox.enabled）"
    )

    parser.add_argument(
        "--proxy-endpoint",
        default=None,
        metavar="URL",
        help="P2-5②：sandbox --net proxy 的代理端点（优先级高于 provider/policy）"
    )

    parser.add_argument(
        "--interactive",
        "--tui",
        dest="interactive",
        action="store_true",
        help="Allow the original terminal Q&A path (only when stdin is a TTY)"
    )

    parser.add_argument(
        "--skill",
        action="append",
        default=None,
        help="Skill name for non-interactive skill launch (repeatable)"
    )

    parser.add_argument(
        "--chain-name",
        dest="chain_name",
        help="Chain name/label for non-interactive chain launch"
    )

    parser.add_argument(
        "--workflow-name",
        dest="workflow_name",
        help="Workflow Name input for the `workflow` command"
    )

    parser.add_argument(
        "--command-name",
        dest="command_name",
        help="Command Name input for the `command` command"
    )

    parser.add_argument(
        "--skill-source-url",
        dest="skill_source_url",
        help="Skill Source URL input for the `skill-source` command"
    )

    parser.add_argument(
        "--answers",
        metavar="FILE",
        help="Non-interactive prompt render from a YAML replay file: {workflow, context, chain?}. Implies --print-prompt (no side effects)"
    )

    parser.add_argument(
        "--save",
        action="store_true"
    )

    parser.add_argument(
        "-o",
        "--output"
    )

    args = parser.parse_args()

    # 非交互判定：显式 --interactive/--tui 且 stdin 为 TTY 才允许原问答路径；
    # 其余情况（包括 --no-input 与所有管道/重定向调用）一律禁止提问/读 stdin。
    interactive_allowed = bool(
        args.interactive
        and sys.stdin.isatty()
        and not args.no_input
    )

    # P2-6 F1：在 CLI 启动路径注册 PreToolUse 守卫（幂等；受 config 的 enabled 控制，
    # 默认 enabled:false → 不注册任何拦截行为，完全等价现状）。
    from cli.services import pre_tool_hooks

    pre_tool_hooks.install()

    # 答案回放优先：无副作用、无环境自检噪声，输出即提示词本身（测试/CI 用）
    if args.answers:

        _render_answers(args)

        return

    # 非交互缺参：在环境自检与任何 Wizard/ask_text/choose 之前 usage + exit 2。
    if not interactive_allowed:

        _validate_non_interactive(parser, args)

    # P36 触发层 T-b：首启环境只读检测 + 交互确认（非交互 stderr 指引）
    # --print-prompt 是纯渲染（测试/CI），跳过自检以免产生任何交互副作用
    if not args.print_prompt and _env_uninitialized():
        _offer_env_init(allow_prompt=interactive_allowed)

    builder = PromptBuilder(environment=getattr(args, "environment", None))

    if args.workflow in _INTERACTIVE_COMMANDS:

        if interactive_allowed:

            result = _run_interactive(
                builder,
                args,
                args.workflow
            )

        else:

            try:

                result = _run_noninteractive(
                    builder,
                    args,
                    args.workflow
                )

            except NonInteractiveInputRequired as exc:

                _non_interactive(
                    parser,
                    args.workflow,
                    [],
                    str(exc),
                )

        if result is None:
            return

        prompt, agent = result

        if args.print_prompt:

            print(prompt)

            return

        copied = copy(prompt)

        print()
        if copied:
            print("✓ Prompt copied.")
        else:
            print("⚠ 剪贴板不可用，提示词未复制（已在上方输出，可手动复制）")

        wizard = Wizard(
            builder.root,
            args.environment
        )

        run = _start_launch_run(
            builder,
            args.workflow,
            None,
            kind="command",
        )

        _launch(
            resolve_launch_command(
                wizard.config,
                agent,
            ),
            builder.root.parent,
            run=run,
            name=args.workflow,
            ai_system_root=builder.root,
            provider=agent,
            config=wizard.config,
            sandbox=args.sandbox,
            no_sandbox=args.no_sandbox,
            proxy_endpoint=args.proxy_endpoint,
        )

        print(
            f"🚀 {agent} launched — paste with Ctrl+V."
        )

        return

    if not args.workflow:

        run = None

        while True:

            try:

                wizard = Wizard(
                    builder.root,
                    args.environment
                )
                name, context, output, launch, chain = wizard.run()


            except (EOFError, KeyboardInterrupt):

                print()
                print("Cancelled.")

                return

            if name in _INTERACTIVE_COMMANDS:

                mode = None

                if isinstance(context, dict):
                    mode = context.get("Mode")
                    # P90-E4：声明面切换 Workspace ID；消费链双键兼容（Project ID 旧键保留一个版本）
                    project = (
                        context.get("Workspace ID")
                        or context.get("Project ID")
                    )

                result = _run_interactive(
                    builder,
                    args,
                    name,
                    mode=mode,
                    project=project
                )

                if result is None:

                    print()
                    print("Cancelled — back to the wizard.")

                    continue

                prompt, agent = result

                wizard = Wizard(
                    builder.root,
                    args.environment
                )

                launch = resolve_launch_command(
                    wizard.config,
                    agent,
                )

                if not args.print_prompt and launch:

                    run = _start_launch_run(
                        builder,
                        name,
                        context,
                        kind="command",
                    )

            else:

                if not args.print_prompt and launch:

                    run = _start_launch_run(
                        builder,
                        name,
                        context,
                    )

                try:

                    prompt = _wizard_workflow_prompt(builder, name, context, run)

                except BaseException as exc:

                    if run is not None:

                        from cli.services import run_log

                        run_log.record_agent_launch_failed(
                            run,
                            "prompt_builder",
                            exc,
                        )
                        run_log.record_session_closed(
                            run,
                            exit_code=None,
                            duration_ms=0,
                            close_reason="exited",
                        )

                    raise

            break

        if args.print_prompt:

            output = "print"
            launch = None

        # 意图链：主命令 prompt 构建后，为链上后续命令构建 prompt
        # （透传已收集的 context，字段按各链命令契约自动过滤填充，如 project；
        #   剩余缺项由 AI 依各命令 ## Inputs 在对话中向用户收集）
        chain_prompts = []

        if chain:

            print()
            print(
                f"▶ 意图链后续命令: {', '.join(chain)}"
            )

            for cmd in chain:

                try:

                    chain_prompts.append(
                        builder.build(cmd, context, run=run)
                    )

                except Exception as exc:

                    print(
                        f"  ⚠ 链命令 {cmd} 构建失败: {exc}"
                    )

        if output == "copy":

            copy(prompt)

            print(
                "✓ Prompt copied."
            )

        elif output == "save":

            from cli.services import environment as env

            outputs_root = env.paths(
                builder.root,
                args.environment
            )["outputs_root"]

            path = (
                outputs_root
                / "generated"
                / f"{name}.md"
            )

            write_text(
                path,
                prompt
            )

            print(
                f"✓ Saved: {path}"
            )

        else:

            print(prompt)

        # 链 prompt：逐一输出（多命令意图的后续命令提示词）
        if chain_prompts:

            print()
            print("═" * 40)
            print("意图链后续命令提示词:")
            print("═" * 40)

            for i, cp in enumerate(chain_prompts):

                print()
                print(f"--- 链命令 {i + 1}/{len(chain_prompts)} ---")
                print()
                print(cp)

            if output == "copy":

                print(
                    "\n（链提示词已在上方输出；如需复制请分别复制）"
                )

        if launch:

            if output == "copy":

                print(
                    "Prompt is in the clipboard — paste it into the session."
                )

            _launch(
                launch,
                builder.root.parent,
                run=run,
                name=name,
                ai_system_root=builder.root,
                provider=launch,
                config=wizard.config,
                sandbox=args.sandbox,
                no_sandbox=args.no_sandbox,
                proxy_endpoint=args.proxy_endpoint,
                verify_wizard=wizard if interactive_allowed and name == "verify" else None,
            )

        return

    prompt = builder.build(
        args.workflow,
        vars(args)
    )

    if args.print_prompt:

        print(prompt)

        return

    if args.copy:

        copy(prompt)

        print(
            "✓ Prompt copied."
        )

    if args.save:

        from cli.services import environment as env

        outputs_root = env.paths(
            builder.root,
            args.environment
        )["outputs_root"]

        path = (
            outputs_root
            / "generated"
            / f"{args.workflow}.md"
        )

        write_text(
            path,
            prompt
        )

        print(
            f"✓ Saved: {path}"
        )

    if args.output:

        write_text(
            Path(args.output),
            prompt
        )

        print(
            f"✓ Output: {args.output}"
        )

    if (
        not args.copy
        and not args.save
        and not args.output
    ):

        print(prompt)


if __name__ == "__main__":

    main()
