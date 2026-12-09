import argparse
import hashlib
import os
import sys
import subprocess
import time
from pathlib import Path

from cli.services.agent_detect import resolve_launch_command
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


def _offer_env_init():
    """P36 T-b：未初始化 + TTY → 中文提示确认后执行 env-init；非交互 stderr 一行指引。"""
    missing = [str(_config_files()[1])] if _env_uninitialized() else []

    if not sys.stdin.isatty():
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


def _start_launch_run(builder, name, context, kind="workflow"):
    """在启动外部 agent 前建立本次 run（P0-3 运行期接线）。"""
    from cli.services import run_log

    return run_log.start_run(
        kind,
        name,
        workspace_root=builder.root.parent,
        ai_system_root=builder.root,
        project_id=_run_project_id(context),
        cwd=builder.root.parent,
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


def _launch(
    tool,
    cwd,
    run=None,
    name=None,
    ai_system_root=None
):
    """启动外部 agent，并在进程接缝记录产物快照/退出码/工具观测。"""
    from cli.services import command_hooks, run_log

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
    close_reason = "exited"
    call_started = False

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

        code = subprocess.call(
            tool,
            cwd=str(cwd),
            shell=True
        )

        if code != 0:

            print(
                f"{tool} exited with code {code}."
            )

        return code

    except KeyboardInterrupt:

        close_reason = "interrupted"
        raise

    except OSError as exc:

        close_reason = "launch-failed"
        run_log.record_agent_launch_failed(run, tool, exc)
        raise

    finally:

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


def main():

    # P2-3′：`aic card` 是 JSON 原生子命令，独立 argparse；必须在主 parser 前分流，
    # 否则 card/new 等会被当成未知位置参数。
    if len(sys.argv) > 1 and sys.argv[1] == "card":
        from cli.services import card_cli
        raise SystemExit(card_cli.main(sys.argv[2:]))

    parser = argparse.ArgumentParser(
        description="aic workflow/command 启动器；另有子命令 `aic card new|edit|show|list` 用 JSON 原生管理任务卡片。"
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

    # P2-6 F1：在 CLI 启动路径注册 PreToolUse 守卫（幂等；受 config 的 enabled 控制，
    # 默认 enabled:false → 不注册任何拦截行为，完全等价现状）。
    from cli.services import pre_tool_hooks

    pre_tool_hooks.install()

    # 答案回放优先：无副作用、无环境自检噪声，输出即提示词本身（测试/CI 用）
    if args.answers:

        _render_answers(args)

        return

    # P36 触发层 T-b：首启环境只读检测 + 交互确认（非交互 stderr 指引）
    # --print-prompt 是纯渲染（测试/CI），跳过自检以免产生任何交互副作用
    if not args.print_prompt and _env_uninitialized():
        _offer_env_init()

    builder = PromptBuilder(environment=getattr(args, "environment", None))

    if args.workflow in _INTERACTIVE_COMMANDS:

        result = _run_interactive(
            builder,
            args,
            args.workflow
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
        )

        print(
            f"🚀 {agent} launched — paste with Ctrl+V."
        )

        return

    if not args.workflow:

        run = None

        while True:

            try:

                name, context, output, launch, chain = (
                    Wizard(
                        builder.root,
                        args.environment
                    ).run()
                )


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

                    prompt = builder.build(
                        name,
                        context,
                        run=run
                    )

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