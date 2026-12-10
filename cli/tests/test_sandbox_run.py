"""tools/sandbox-run 的验收测试（P2-5①）。

纯 stdlib + pytest/unittest；真实 bwrap 用例在缺少 bubblewrap 或
非特权 user namespace 不可用时自动 skip，dry-run 用例始终运行。
"""

from __future__ import annotations

import io
import os
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "tools" / "sandbox-run"
DEFAULT_POLICY = REPO_ROOT / "config" / "sandbox-policy.yaml"
sys.path.insert(0, str(REPO_ROOT))


def _bwrap_probe() -> bool:
    """检测 bwrap 与非特权 user namespace 是否可用（只需一次）。"""
    bwrap = shutil.which("bwrap")
    if bwrap is None:
        return False
    argv = [bwrap]
    for directory in ("/usr", "/bin", "/lib", "/lib64", "/sbin"):
        if Path(directory).exists():
            argv += ["--ro-bind", directory, directory]
    argv += ["--proc", "/proc", "--dev", "/dev", "--", "/bin/true"]
    try:
        return subprocess.run(argv, capture_output=True, check=False).returncode == 0
    except OSError:
        return False


HAVE_BWRAP = _bwrap_probe()


def _run(
    args: list[str], *, env: dict[str, str] | None = None, cwd: Path | None = None
) -> subprocess.CompletedProcess:
    merged_env = dict(os.environ)
    if env:
        merged_env.update(env)
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        env=merged_env,
        cwd=str(cwd) if cwd else None,
        check=False,
    )


def _argv(result: subprocess.CompletedProcess) -> list[str]:
    return [line for line in result.stdout.splitlines() if line]


def _has_pair(argv: list[str], flag: str, value: str) -> bool:
    return any(
        argv[index] == flag and argv[index + 1] == value
        for index in range(len(argv) - 1)
    )


def _write_policy(
    directory: Path,
    *,
    net: str = "none",
    mask_paths: tuple[str, ...] = (),
    env_scrub: tuple[str, ...] = ("SSH_AUTH_SOCK",),
    proxy_endpoint: str = "",
    proxy_env_vars: tuple[str, ...] | None = None,
    agent_config_ro: tuple[str, ...] = (),
    agent_config_rw: tuple[str, ...] = (),
) -> Path:
    lines = [
        "default_net: " + net,
    ]
    if proxy_endpoint:
        lines.append("default_proxy_endpoint: " + proxy_endpoint)
    if proxy_env_vars is not None:
        lines.append("proxy_env_vars:")
        lines.extend(["  - " + item for item in proxy_env_vars])
    lines += [
        "ro_dirs:",
        "  - /usr",
        "  - /bin",
        "  - /lib",
        "  - /lib64",
        "  - /etc",
        "mask_paths:",
    ]
    lines.extend(["  - " + item for item in mask_paths])
    if agent_config_ro:
        lines.append("agent_config_ro:")
        lines.extend(["  - " + item for item in agent_config_ro])
    if agent_config_rw:
        lines.append("agent_config_rw:")
        lines.extend(["  - " + item for item in agent_config_rw])
    lines.append("env_scrub:")
    lines.extend(["  - " + item for item in env_scrub])
    path = directory / "policy.yaml"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


class SandboxRunTest(unittest.TestCase):
    def test_script_is_executable(self) -> None:
        """入口必须可直接执行，便于 agent 直接调用。"""
        self.assertTrue(os.access(SCRIPT, os.X_OK))

    def test_help_documents_network_and_env_policy(self) -> None:
        """help 必须说明双档网络、WARNING、env 擦除与退出码。"""
        result = _run(["--help"])
        self.assertEqual(result.returncode, 0)
        for needle in (
            "--net none",
            "--net host",
            "WARNING",
            "env_scrub",
            "API key",
            "127",
        ):
            self.assertIn(needle, result.stdout)

    def test_dry_run_argv_assembly_and_no_root_bind(self) -> None:
        """dry-run 输出固定顺序 argv，且绝不出现 --ro-bind / /。"""
        result = _run(["--dry-run", "echo", "hello"])
        self.assertEqual(result.returncode, 0, result.stderr)
        argv = _argv(result)
        for flag, value in (
            ("--proc", "/proc"),
            ("--dev", "/dev"),
            ("--tmpfs", "/tmp"),
            ("--chdir", str(Path.cwd().resolve())),
        ):
            self.assertTrue(_has_pair(argv, flag, value), (flag, value))
        for flag in ("--unshare-pid", "--die-with-parent", "--new-session", "--unshare-net"):
            self.assertIn(flag, argv)
        self.assertEqual(argv[-3:], ["--", "echo", "hello"])
        for index in range(len(argv) - 2):
            self.assertFalse(
                argv[index] == "--ro-bind"
                and argv[index + 1] == "/"
                and argv[index + 2] == "/"
            )

    def test_existing_mask_paths_are_tmpfs(self) -> None:
        """策略中存在的 mask 路径必须以空 tmpfs 遮蔽，而不是 RO bind。"""
        result = _run(["--dry-run", "true"])
        self.assertEqual(result.returncode, 0, result.stderr)
        argv = _argv(result)
        ssh_dir = (Path.home() / ".ssh").resolve()
        if ssh_dir.exists():
            self.assertTrue(_has_pair(argv, "--tmpfs", str(ssh_dir)))
            self.assertFalse(_has_pair(argv, "--ro-bind", str(ssh_dir)))

    def test_missing_mask_path_is_skipped(self) -> None:
        """不存在的 mask 路径不应生成 tmpfs 参数。"""
        missing = "/definitely/not/here/aic-sandbox-mask"
        result = _run(["--dry-run", "--mask", missing, "true"])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(_has_pair(_argv(result), "--tmpfs", missing))

    def test_mask_mount_comes_after_rw_bind(self) -> None:
        """mask 的 tmpfs 必须排在 rw bind 之后，避免被可写 bind 覆盖。"""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            secret = root / "secret"
            secret.mkdir()
            result = _run(
                ["--dry-run", "--rw", str(root), "--mask", str(secret), "--cwd", str(root), "true"]
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            argv = _argv(result)
            bind_index = next(
                index for index in range(len(argv) - 2)
                if argv[index] == "--bind" and argv[index + 1] == str(root)
            )
            mask_index = next(
                index for index in range(len(argv) - 1)
                if argv[index] == "--tmpfs" and argv[index + 1] == str(secret)
            )
            self.assertGreater(mask_index, bind_index, argv)

    @unittest.skipUnless(HAVE_BWRAP, "bubblewrap 或非特权 user namespace 不可用")
    def test_mask_after_rw_hides_secret(self) -> None:
        """--rw BASE --mask BASE/secret 时 secret 必须不可见（t65 F1 回归）。"""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            secret = root / "secret"
            secret.mkdir()
            (secret / "ghost.txt").write_text("TOPSECRET-CANARY", encoding="utf-8")
            ls_result = _run(
                [
                    "--quiet", "--rw", str(root), "--mask", str(secret),
                    "--cwd", str(root), "sh", "-c", "ls -A secret",
                ]
            )
            self.assertEqual(ls_result.returncode, 0, ls_result.stderr)
            self.assertEqual(ls_result.stdout.strip(), "")
            cat_result = _run(
                [
                    "--quiet", "--rw", str(root), "--mask", str(secret),
                    "--cwd", str(root), "sh", "-c", "cat secret/ghost.txt",
                ]
            )
            self.assertNotEqual(cat_result.returncode, 0)
            self.assertNotIn("TOPSECRET-CANARY", cat_result.stdout)

    def test_resolv_conf_real_target_is_read_only_bind(self) -> None:
        """ro_files 解析 /etc/resolv.conf 的真实目标并挂入，避免悬空软链。"""
        target = Path("/etc/resolv.conf")
        if not target.exists():
            self.skipTest("当前环境没有 /etc/resolv.conf")
        real = target.resolve()
        result = _run(["--dry-run", "true"])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(_has_pair(_argv(result), "--ro-bind", str(real)))

    @unittest.skipUnless(HAVE_BWRAP, "bubblewrap 或非特权 user namespace 不可用")
    def test_resolv_conf_is_readable_inside_sandbox(self) -> None:
        """默认策略下 /etc/resolv.conf 在沙箱内可读（DNS 配置不再悬空）。"""
        if not Path("/etc/resolv.conf").exists():
            self.skipTest("当前环境没有 /etc/resolv.conf")
        result = _run(["--quiet", "sh", "-c", "cat /etc/resolv.conf"])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(result.stdout.strip())

    def test_net_none_is_default_and_host_warns(self) -> None:
        """默认 none 加 --unshare-net；host 不加 flag 但必须 WARNING 含 net=host。"""
        default = _run(["--dry-run", "true"])
        self.assertEqual(default.returncode, 0)
        self.assertIn("--unshare-net", _argv(default))
        self.assertIn("net=none", default.stderr)

        host = _run(["--dry-run", "--net", "host", "true"])
        self.assertEqual(host.returncode, 0)
        self.assertNotIn("--unshare-net", _argv(host))
        self.assertIn("WARNING", host.stderr)
        self.assertIn("net=host", host.stderr)

        quiet_host = _run(["--dry-run", "--quiet", "--net", "host", "true"])
        self.assertEqual(quiet_host.returncode, 0)
        self.assertIn("WARNING", quiet_host.stderr)
        self.assertIn("net=host", quiet_host.stderr)

    def test_proxy_mode_documents_in_help(self) -> None:
        """--help 必须说明 proxy 模式与端点参数。"""
        result = _run(["--help"])
        self.assertEqual(result.returncode, 0)
        for needle in ("--net proxy", "--proxy-endpoint", "default_proxy_endpoint"):
            self.assertIn(needle, result.stdout)

    def test_net_proxy_dry_run_injects_cli_endpoint(self) -> None:
        """proxy dry-run 不 unshare net，并打印大小写变量注入行。"""
        result = _run(
            ["--dry-run", "--net", "proxy", "--proxy-endpoint", "http://127.0.0.1:7897", "true"]
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        argv = _argv(result)
        self.assertNotIn("--unshare-net", argv)
        self.assertIn("net=proxy", result.stderr)
        for key in ("HTTPS_PROXY", "HTTP_PROXY", "ALL_PROXY", "https_proxy", "http_proxy", "all_proxy"):
            self.assertIn(f"env: set {key}=http://127.0.0.1:7897", result.stderr)

    def test_proxy_endpoint_falls_back_to_policy(self) -> None:
        """CLI 未给端点时取 policy default_proxy_endpoint。"""
        with tempfile.TemporaryDirectory() as tmp:
            policy = _write_policy(Path(tmp), net="proxy", proxy_endpoint="http://127.0.0.1:7897")
            result = _run(["--dry-run", "--net", "proxy", "--policy", str(policy), "true"])
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("env: set HTTPS_PROXY=http://127.0.0.1:7897", result.stderr)

    def test_proxy_endpoint_cli_overrides_policy(self) -> None:
        """端点优先级：--proxy-endpoint > policy。"""
        with tempfile.TemporaryDirectory() as tmp:
            policy = _write_policy(Path(tmp), net="proxy", proxy_endpoint="http://policy:7897")
            result = _run(
                [
                    "--dry-run", "--net", "proxy", "--policy", str(policy),
                    "--proxy-endpoint", "http://cli:7897", "true",
                ]
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("env: set HTTPS_PROXY=http://cli:7897", result.stderr)
            self.assertNotIn("env: set HTTPS_PROXY=http://policy:7897", result.stderr)

    def test_proxy_mode_without_endpoint_exits_2(self) -> None:
        """三者都空且 net=proxy → exit 2 且提示配置端点。"""
        with tempfile.TemporaryDirectory() as tmp:
            policy = _write_policy(Path(tmp), net="proxy")
            result = _run(["--dry-run", "--net", "proxy", "--policy", str(policy), "true"])
            self.assertEqual(result.returncode, 2)
            self.assertIn("--net proxy 需要代理端点", result.stderr)
            self.assertIn("--proxy-endpoint", result.stderr)

    def test_net_none_dry_run_clears_proxy_vars(self) -> None:
        """none dry-run 打印清除继承 proxy 变量行。"""
        result = _run(["--dry-run", "true"])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("env: unset HTTPS_PROXY", result.stderr)
        self.assertIn("env: unset https_proxy", result.stderr)

    def test_net_host_dry_run_keeps_proxy_vars(self) -> None:
        """host dry-run 明确保留继承 proxy 变量、不注入。"""
        result = _run(["--dry-run", "--net", "host", "true"])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("env: keep inherited proxy vars (net=host)", result.stderr)
        self.assertNotIn("env: set HTTPS_PROXY", result.stderr)

    @unittest.skipUnless(HAVE_BWRAP, "bubblewrap 或非特权 user namespace 不可用")
    def test_net_none_clears_inherited_proxy_in_child(self) -> None:
        """真实子进程在 none 模式下看不到继承的 proxy 变量。"""
        result = _run(
            ["--quiet", "sh", "-c", 'printf "%s|%s" "${HTTP_PROXY-unset}" "${https_proxy-unset}"'],
            env={"HTTP_PROXY": "http://inherited:1", "https_proxy": "http://inherited:1"},
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "unset|unset")

    @unittest.skipUnless(HAVE_BWRAP, "bubblewrap 或非特权 user namespace 不可用")
    def test_net_host_preserves_inherited_proxy_in_child(self) -> None:
        """真实子进程在 host 模式下原样看到继承 proxy 值。"""
        result = _run(
            ["--quiet", "--net", "host", "sh", "-c", 'printf "%s" "${HTTP_PROXY-unset}"'],
            env={"HTTP_PROXY": "http://inherited:1"},
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "http://inherited:1")

    @unittest.skipUnless(HAVE_BWRAP, "bubblewrap 或非特权 user namespace 不可用")
    def test_net_proxy_injects_endpoint_in_child(self) -> None:
        """真实子进程在 proxy 模式下得到唯一配置端点（覆盖继承值）。"""
        result = _run(
            [
                "--quiet", "--net", "proxy", "--proxy-endpoint", "http://127.0.0.1:7897",
                "sh", "-c", 'printf "%s|%s" "${HTTP_PROXY-unset}" "${https_proxy-unset}"',
            ],
            env={"HTTP_PROXY": "http://inherited:1", "https_proxy": "http://inherited:1"},
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "http://127.0.0.1:7897|http://127.0.0.1:7897")

    def test_root_mount_is_rejected(self) -> None:
        """--ro / 与 --rw / 会暴露或放开整个文件系统，必须拒绝。"""
        for flag in ("--ro", "--rw"):
            result = _run(["--dry-run", flag, "/", "true"])
            self.assertEqual(result.returncode, 2)
            self.assertIn("根目录", result.stderr)

    def test_policy_file_drives_mask_list(self) -> None:
        """mask 列表来自 --policy 指向的文件，而不是脚本内硬编码。"""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hidden = root / "hidden"
            hidden.mkdir()
            policy = _write_policy(root, mask_paths=(str(hidden),))
            result = _run(["--dry-run", "--policy", str(policy), "true"])
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(_has_pair(_argv(result), "--tmpfs", str(hidden.resolve())))

    def test_invalid_policy_exits_2(self) -> None:
        """default_net 非法时以参数错误退出 2，并指出字段。"""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            policy = _write_policy(root, net="bridge")
            result = _run(["--dry-run", "--policy", str(policy), "true"])
            self.assertEqual(result.returncode, 2)
            self.assertIn("default_net", result.stderr)

    def test_dry_run_does_not_need_bwrap(self) -> None:
        """--dry-run 只打印 argv，PATH 中没有 bwrap 也可用。"""
        with tempfile.TemporaryDirectory() as tmp:
            result = _run(["--dry-run", "true"], env={"PATH": tmp})
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("bwrap", result.stdout)

    def test_bwrap_missing_returns_127(self) -> None:
        """真实执行且 PATH 无 bwrap 时退出 127，错误信息可诊断。"""
        with tempfile.TemporaryDirectory() as tmp:
            result = _run(["--quiet", "true"], env={"PATH": tmp})
            self.assertEqual(result.returncode, 127)
            self.assertIn("bwrap", result.stderr)

    @unittest.skipUnless(HAVE_BWRAP, "bubblewrap 或非特权 user namespace 不可用")
    def test_command_exit_code_is_passed_through(self) -> None:
        """被包命令的退出码必须原样透传（包括非 0）。"""
        result = _run(["--quiet", "sh", "-c", "exit 7"])
        self.assertEqual(result.returncode, 7)

    @unittest.skipUnless(HAVE_BWRAP, "bubblewrap 或非特权 user namespace 不可用")
    def test_system_directories_are_read_only(self) -> None:
        """/etc 以 ro-bind 进入，写入必须失败。"""
        result = _run(["--quiet", "sh", "-c", "touch /etc/aic-sandbox-test"])
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(Path("/etc/aic-sandbox-test").exists())

    @unittest.skipUnless(HAVE_BWRAP, "bubblewrap 或非特权 user namespace 不可用")
    def test_repo_root_is_writable(self) -> None:
        """显式 --rw 的目录在沙箱内可写。"""
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "ok.txt"
            result = _run(
                ["--quiet", "--rw", tmp, "--cwd", tmp, "sh", "-c", f"printf ok > {target}"],
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(target.read_text(encoding="utf-8"), "ok")

    @unittest.skipUnless(HAVE_BWRAP, "bubblewrap 或非特权 user namespace 不可用")
    def test_ssh_directory_is_masked_empty(self) -> None:
        """~/.ssh 存在时，沙箱内看到的是空目录。"""
        ssh_dir = Path.home() / ".ssh"
        if not ssh_dir.exists():
            self.skipTest("当前环境没有 ~/.ssh")
        result = _run(["--quiet", "sh", "-c", 'ls -A "$HOME/.ssh" | wc -l'])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "0")

    @unittest.skipUnless(HAVE_BWRAP, "bubblewrap 或非特权 user namespace 不可用")
    def test_network_none_blocks_dns(self) -> None:
        """--net none 下 DNS 解析必须失败。"""
        result = _run(["--quiet", "sh", "-c", "getent hosts example.com"])
        self.assertNotEqual(result.returncode, 0)

    @unittest.skipUnless(HAVE_BWRAP, "bubblewrap 或非特权 user namespace 不可用")
    def test_env_scrubs_credentials_but_keeps_api_keys(self) -> None:
        """默认擦除 SSH/GPG 凭据，但保留 API key，避免 agent 无法调模型。"""
        result = _run(
            [
                "--quiet",
                "sh",
                "-c",
                'printf "%s|%s|%s" "${SSH_AUTH_SOCK-unset}" '
                '"${GPG_AGENT_INFO-unset}" "$ANTHROPIC_API_KEY"',
            ],
            env={
                "SSH_AUTH_SOCK": "/tmp/secret.sock",
                "GPG_AGENT_INFO": "secret",
                "ANTHROPIC_API_KEY": "keep",
            },
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "unset|unset|keep")

    @unittest.skipUnless(HAVE_BWRAP, "bubblewrap 或非特权 user namespace 不可用")
    def test_policy_env_scrub_glob_is_applied(self) -> None:
        """策略 env_scrub 支持 glob，追加项可擦除自定义变量。"""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            policy = _write_policy(root, env_scrub=("MY_*_SECRET",))
            result = _run(
                [
                    "--quiet",
                    "--policy",
                    str(policy),
                    "--rw",
                    tmp,
                    "--cwd",
                    tmp,
                    "sh",
                    "-c",
                    'printf "%s" "${MY_TEST_SECRET-unset}"',
                ],
                env={"MY_TEST_SECRET": "gone"},
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, "unset")


class AgentConfigMountTest(unittest.TestCase):
    """P2-5②b：agent 配置白名单 ro/rw 挂载与 policy 解析。"""

    def test_default_policy_has_agent_config_keys(self) -> None:
        namespace = runpy.run_path(str(SCRIPT))
        policy = namespace["load_policy"](DEFAULT_POLICY)
        self.assertEqual(
            policy["agent_config_ro"],
            ["~/.claude", "~/.codex", "~/.config/opencode", "~/.config/pi"],
        )
        self.assertEqual(policy["agent_config_rw"], [])

    def test_agent_config_ro_existing_path_is_ro_bind(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            policy = _write_policy(Path(tmp), agent_config_ro=(tmp,))
            result = _run(["--dry-run", "--policy", str(policy), "true"])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(_has_pair(_argv(result), "--ro-bind", tmp))

    def test_agent_config_ro_missing_path_is_skipped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = str(Path(tmp) / "missing-agent-config")
            policy = _write_policy(Path(tmp), agent_config_ro=(missing,))
            result = _run(["--dry-run", "--policy", str(policy), "true"])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(_has_pair(_argv(result), "--ro-bind", missing))

    def test_agent_config_rw_existing_path_is_bind(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            policy = _write_policy(Path(tmp), agent_config_rw=(tmp,))
            result = _run(["--dry-run", "--policy", str(policy), "true"])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(_has_pair(_argv(result), "--bind", tmp))

    def test_agent_config_ro_and_rw_together_and_mask_last(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ro = root / "ro-config"
            rw = root / "rw-config"
            secret = root / "secret"
            ro.mkdir()
            rw.mkdir()
            secret.mkdir()
            policy = _write_policy(
                root,
                mask_paths=(str(secret),),
                agent_config_ro=(str(ro),),
                agent_config_rw=(str(rw),),
            )
            result = _run(["--dry-run", "--policy", str(policy), "true"])
        self.assertEqual(result.returncode, 0, result.stderr)
        argv = _argv(result)
        self.assertTrue(_has_pair(argv, "--ro-bind", str(ro)))
        self.assertTrue(_has_pair(argv, "--bind", str(rw)))
        ro_index = next(i for i in range(len(argv) - 1) if argv[i] == "--ro-bind" and argv[i + 1] == str(ro))
        rw_index = next(i for i in range(len(argv) - 1) if argv[i] == "--bind" and argv[i + 1] == str(rw))
        mask_index = next(i for i in range(len(argv) - 1) if argv[i] == "--tmpfs" and argv[i + 1] == str(secret))
        self.assertGreater(rw_index, ro_index)
        self.assertGreater(mask_index, rw_index)

    def test_agent_config_dry_run_is_visible_and_no_mount_executes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / "agent-config"
            config.mkdir()
            marker = root / "marker"
            policy = _write_policy(root, agent_config_ro=(str(config),))
            result = _run(
                [
                    "--dry-run", "--policy", str(policy), "--rw", str(root),
                    "--cwd", str(root), "sh", "-c", f"touch {marker}",
                ]
            )
            self.assertFalse(marker.exists())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--ro-bind", result.stdout)
        self.assertIn(str(config), result.stdout)

    def test_custom_policy_parses_agent_config_lists(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            policy_path = _write_policy(
                Path(tmp),
                agent_config_ro=("~/.claude", "/tmp/agent-ro"),
                agent_config_rw=("/tmp/agent-rw",),
            )
            namespace = runpy.run_path(str(SCRIPT))
            policy = namespace["load_policy"](policy_path)
        self.assertEqual(policy["agent_config_ro"], ["~/.claude", "/tmp/agent-ro"])
        self.assertEqual(policy["agent_config_rw"], ["/tmp/agent-rw"])


class LaunchSandboxWiringTest(unittest.TestCase):
    """P2-5②：cli.main._launch 的 provider.sandbox / --sandbox 接线。"""

    def _cfg(self, *, enabled=False, net="none", endpoint=""):
        return type(
            "Cfg",
            (),
            {
                "provider_config": {
                    "providers": {
                        "fake": {
                            "sandbox": {
                                "enabled": enabled,
                                "net": net,
                                "proxy_endpoint": endpoint,
                            }
                        }
                    }
                }
            },
        )()

    def _run_launch(self, tmp, **kwargs):
        from cli.main import _launch

        stderr = io.StringIO()
        with redirect_stderr(stderr):
            with mock.patch("cli.main.subprocess.call", return_value=0) as call:
                code = _launch(
                    "fake-agent",
                    tmp,
                    name="sandbox-wiring",
                    ai_system_root=REPO_ROOT,
                    **kwargs,
                )
        self.assertEqual(code, 0)
        return call.call_args.args[0], stderr.getvalue()

    def test_launch_default_is_byte_for_byte_unchanged(self) -> None:
        """provider.sandbox 缺失/关闭时仍直接 subprocess.call 原命令。"""
        with tempfile.TemporaryDirectory() as tmp:
            command, stderr = self._run_launch(Path(tmp), provider="fake", config=self._cfg(enabled=False))
        self.assertEqual(command, "fake-agent")
        self.assertNotIn("sandbox: on", stderr)

    def test_launch_provider_sandbox_wraps_sandbox_run(self) -> None:
        """provider.enabled + proxy 端点 → 命令包成 sandbox-run 并打印 stderr。"""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            command, stderr = self._run_launch(
                root,
                provider="fake",
                config=self._cfg(enabled=True, net="proxy", endpoint="http://provider:7897"),
            )
        self.assertIn(str(SCRIPT), command)
        self.assertIn("--net proxy", command)
        self.assertIn("--proxy-endpoint http://provider:7897", command)
        self.assertIn(f"--rw {root}", command)
        self.assertIn(f"--cwd {root}", command)
        self.assertTrue(command.endswith("-- fake-agent"))
        self.assertIn("sandbox: on (net=proxy, proxy=http://provider:7897)", stderr)

    def test_launch_explicit_sandbox_opt_in(self) -> None:
        """无 provider.sandbox 配置时 --sandbox 仍可显式包裹（net 默认 none）。"""
        with tempfile.TemporaryDirectory() as tmp:
            command, stderr = self._run_launch(Path(tmp), provider="fake", config=self._cfg(), sandbox=True)
        self.assertIn("--net none", command)
        self.assertIn("sandbox: on (net=none, proxy=-)", stderr)

    def test_launch_no_sandbox_overrides_provider(self) -> None:
        """--no-sandbox 必须压过 provider.sandbox.enabled。"""
        with tempfile.TemporaryDirectory() as tmp:
            command, stderr = self._run_launch(
                Path(tmp),
                provider="fake",
                config=self._cfg(enabled=True, net="proxy", endpoint="http://provider:7897"),
                no_sandbox=True,
            )
        self.assertEqual(command, "fake-agent")
        self.assertNotIn("sandbox: on", stderr)

    def test_launch_proxy_endpoint_falls_back_to_policy(self) -> None:
        """provider 端点为空的 proxy 模式取 policy 默认端点。"""
        with tempfile.TemporaryDirectory() as tmp:
            command, stderr = self._run_launch(
                Path(tmp),
                provider="fake",
                config=self._cfg(enabled=True, net="proxy", endpoint=""),
            )
        self.assertIn("--proxy-endpoint http://127.0.0.1:7897", command)
        self.assertIn("sandbox: on (net=proxy, proxy=http://127.0.0.1:7897)", stderr)

    def test_launch_cli_proxy_endpoint_overrides_provider(self) -> None:
        """--proxy-endpoint 的优先级高于 provider.sandbox.proxy_endpoint。"""
        with tempfile.TemporaryDirectory() as tmp:
            command, stderr = self._run_launch(
                Path(tmp),
                provider="fake",
                config=self._cfg(enabled=True, net="proxy", endpoint="http://provider:7897"),
                proxy_endpoint="http://cli:7897",
            )
        self.assertIn("--proxy-endpoint http://cli:7897", command)
        self.assertNotIn("http://provider:7897", command)
        self.assertIn("sandbox: on (net=proxy, proxy=http://cli:7897)", stderr)


if __name__ == "__main__":
    unittest.main()