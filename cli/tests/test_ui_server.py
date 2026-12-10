"""aic ui 的本地 HTTP 测试：真起服务，验证只读菜单、清单与提示词逐字预览。"""

import json
import threading
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from cli.services.prompt_builder import PromptBuilder
from cli.services.ui_server import (
    _bind_server,
    _is_local_host,
    _is_local_origin,
    _json_for_script,
    _probe_running_ui,
    _render_page,
    create_server,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


class UiServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = create_server(root=REPO_ROOT, port=0)
        cls.thread = threading.Thread(
            target=cls.server.serve_forever,
            daemon=True,
        )
        cls.thread.start()
        host, port = cls.server.server_address[:2]
        cls.base = f"http://{host}:{port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=3)

    def _get(self, path, headers=None):
        request = Request(self.base + path, headers=headers or {})
        try:
            with urlopen(request, timeout=10) as response:
                return response.status, response.headers, response.read()
        except HTTPError as error:
            return error.code, error.headers, error.read()

    def _post(self, path, payload, headers=None):
        raw = (
            payload
            if isinstance(payload, bytes)
            else json.dumps(payload).encode("utf-8")
        )
        merged = {"Content-Type": "application/json"}
        merged.update(headers or {})
        request = Request(
            self.base + path,
            data=raw,
            headers=merged,
            method="POST",
        )
        try:
            with urlopen(request, timeout=10) as response:
                return response.status, response.read()
        except HTTPError as error:
            return error.code, error.read()

    def test_root_serves_html(self):
        status, headers, body = self._get("/")
        self.assertEqual(status, 200)
        self.assertEqual(headers.get_content_type(), "text/html")
        self.assertIn(b"aic ui", body)

    def test_page_covers_target_fields_preview_and_copy(self):
        status, _, body = self._get("/")
        self.assertEqual(status, 200)
        page = body.decode("utf-8")
        # 目标选择 → 填写字段 → 预览 → 一键复制，四段都在页面上。
        self.assertIn('id="sections"', page)
        self.assertIn('id="fields"', page)
        self.assertIn('id="preview"', page)
        self.assertIn("一键复制", page)
        self.assertIn('id="skills-panel"', page)
        self.assertIn('id="chains-panel"', page)
        # 字段与菜单一律来自 JSON 数据，不硬编码任何命令名。
        self.assertNotIn("develop", page.split('<script id="initial-menu"')[0])

    def test_menu_is_derived_from_config(self):
        status, headers, body = self._get("/api/menu")
        self.assertEqual(status, 200)
        self.assertEqual(headers.get_content_type(), "application/json")
        data = json.loads(body)
        self.assertEqual(len(data["sections"]), 6)
        names = [
            item["name"]
            for section in data["sections"]
            for item in section["items"]
        ]
        self.assertIn("develop", names)
        self.assertIn("scan", names)

    def test_develop_workspace_choices_come_from_workspace_dirs(self):
        """P-C：Workspace ID 在真实仓里应有候选，且与工作区目录同源。"""

        from cli.services.environment import paths
        from cli.services.wizard.output import WizardOutput

        status, _, body = self._get("/api/menu")
        self.assertEqual(status, 200)
        data = json.loads(body)
        develop = [
            item
            for section in data["sections"]
            for item in section["items"]
            if item["name"] == "develop"
        ][0]
        field = [
            f for f in develop["fields"] if f["name"] == "Workspace ID"
        ][0]
        self.assertTrue(field["auto"])
        self.assertTrue(field["choices"])
        expected = list(
            WizardOutput._workspace_candidates(
                paths(REPO_ROOT)["workspaces_root"]
            )
        )
        self.assertEqual([c["value"] for c in field["choices"]], expected)
        self.assertIn("last_project", data.get("state") or {})

    def test_skills_endpoint_lists_config_skills(self):
        status, headers, body = self._get("/api/skills")
        self.assertEqual(status, 200)
        self.assertEqual(headers.get_content_type(), "application/json")
        data = json.loads(body)
        self.assertIsInstance(data, list)
        self.assertTrue(data)
        names = [skill["name"] for skill in data]
        self.assertIn("implement", names)
        first = data[0]
        for key in ("name", "description", "source", "path"):
            self.assertIn(key, first)

    def test_chains_endpoint_lists_config_chains(self):
        status, headers, body = self._get("/api/chains")
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertIsInstance(data, list)
        self.assertTrue(data)
        first = data[0]
        for key in ("name", "label", "project", "blocks"):
            self.assertIn(key, first)
        self.assertIsInstance(first["blocks"], list)
        for block in first["blocks"]:
            self.assertEqual(set(block), {"type", "name"})

    def test_preview_matches_prompt_builder_exactly(self):
        target = "develop"
        fields = {}
        status, body = self._post(
            "/api/preview",
            {"target": target, "fields": fields},
        )
        self.assertEqual(status, 200)
        data = json.loads(body)
        expected = PromptBuilder(root=REPO_ROOT).build(target, fields)
        self.assertEqual(data["prompt"], expected)

    def test_invalid_json_gets_4xx(self):
        status, body = self._post("/api/preview", b"{not-json")
        self.assertEqual(status, 400)
        self.assertIn("invalid json", body.decode("utf-8"))

    def test_non_object_body_gets_400(self):
        status, body = self._post("/api/preview", b"[1, 2, 3]")
        self.assertEqual(status, 400)
        self.assertIn("body must be an object", body.decode("utf-8"))

    def test_launch_endpoint_is_absent(self):
        status, body = self._post("/api/launch", {})
        self.assertEqual(status, 404)
        self.assertIn("not found", body.decode("utf-8"))

    def test_foreign_origin_is_rejected(self):
        status, body = self._post(
            "/api/preview",
            {"target": "develop", "fields": {}},
            headers={"Origin": "http://evil.example.com"},
        )
        self.assertEqual(status, 403)
        self.assertIn("origin not allowed", body.decode("utf-8"))

    def test_foreign_host_is_rejected(self):
        status, _, body = self._get(
            "/api/menu",
            headers={"Host": "evil.example.com"},
        )
        self.assertEqual(status, 403)
        self.assertIn("host not allowed", body.decode("utf-8"))

    def test_local_host_and_origin_helpers(self):
        self.assertTrue(_is_local_host("127.0.0.1:8080"))
        self.assertTrue(_is_local_host("localhost"))
        self.assertTrue(_is_local_host("[::1]:8080"))
        self.assertFalse(_is_local_host("evil.example.com"))
        self.assertTrue(_is_local_origin(""))
        self.assertTrue(_is_local_origin("http://127.0.0.1:8765"))
        self.assertTrue(_is_local_origin("http://localhost:8765"))
        self.assertFalse(_is_local_origin("http://evil.example.com"))
        self.assertFalse(_is_local_origin("file:///etc/passwd"))

    def test_default_port_busy_falls_back_to_random_port(self):
        import socket

        blocker = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        blocker.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        blocker.bind(("127.0.0.1", 0))
        blocker.listen(1)
        busy = blocker.getsockname()[1]
        try:
            server, existing = _bind_server(busy, allow_fallback=True)
            self.assertIsNone(existing)
            self.assertNotEqual(server.server_address[1], busy)
            server.server_close()
        finally:
            blocker.close()

    def test_explicit_port_busy_still_raises(self):
        import socket

        blocker = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        blocker.bind(("127.0.0.1", 0))
        blocker.listen(1)
        busy = blocker.getsockname()[1]
        try:
            with self.assertRaises(OSError):
                _bind_server(busy, allow_fallback=False)
        finally:
            blocker.close()

    def test_running_ui_on_default_port_is_reused(self):
        port = self.server.server_address[1]
        self.assertTrue(_probe_running_ui(port))
        self.assertFalse(_probe_running_ui(1))  # 未监听端口
        server, existing = _bind_server(port, allow_fallback=True)
        self.assertIsNone(server)
        self.assertEqual(existing, port)

    def test_non_loopback_bind_is_refused(self):
        with self.assertRaises(ValueError):
            create_server(root=REPO_ROOT, host="0.0.0.0", port=0)
        with self.assertRaises(ValueError):
            create_server(root=REPO_ROOT, host="192.168.1.10", port=0)

    def test_auto_field_with_choices_renders_input_and_datalist(self):
        """auto + choices → input + datalist（保留自由输入）；其余 choices 仍 select。"""
        page = _render_page({"sections": []})
        self.assertIn("field.choices && field.choices.length && field.auto", page)
        self.assertIn("document.createElement('datalist')", page)
        self.assertIn("control.setAttribute('list', list.id)", page)
        self.assertIn("list.id = 'choices-' + field.name", page)
        # 非 auto 的 choices 分支仍是 select，空首项文案不变。
        self.assertIn("} else if (field.choices && field.choices.length) {", page)
        self.assertIn("control = document.createElement('select')", page)

    def test_last_project_prefills_only_known_auto_values(self):
        page = _render_page({"sections": []})
        self.assertIn("initial.state && initial.state.last_project", page)
        self.assertIn("(field.choices || []).some((opt) => opt.value === lastProject)", page)
        self.assertIn("field.auto && lastProject", page)
        # 未知值不预填：命中判断不成立时保持控件原值。
        self.assertIn("if (known && control.tagName === 'INPUT' && !control.value)", page)

    def test_fields_render_control_as_sibling_of_label(self):
        """控件不能嵌在 <label> 里，否则 Firefox 点击会被当成两次激活而立刻关闭下拉。"""
        page = _render_page({"sections": []})
        self.assertNotIn("label.appendChild(control)", page)
        self.assertIn("label.htmlFor = control.id", page)
        self.assertIn("wrap.appendChild(label)", page)
        self.assertIn("wrap.appendChild(control)", page)
        # 控件自身必须保留 data-field，预览取数依赖它。
        self.assertIn("control.dataset.field = field.name", page)
        # 单选下拉的空首项要有可见文案，避免被当成「没有选项」。
        self.assertIn("empty.textContent = '（未选择）'", page)

    def test_page_and_json_escape_script_injection(self):
        payload = {"sections": [{"label": "</script><script>alert(1)</script>"}]}
        encoded = _json_for_script(payload)
        self.assertNotIn("</script>", encoded)
        self.assertNotIn("<script>", encoded)
        page = _render_page(payload)
        self.assertNotIn("<script>alert(1)</script>", page)


class UiServerMissingWorkspacesTest(unittest.TestCase):
    """workspaces 目录缺失时 /api/menu 仍 200，页面仍可渲染。"""

    def test_menu_and_page_survive_missing_workspaces_dir(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name) / "ai-system"
        (root / "config").mkdir(parents=True)
        (root / "config" / "menu.yaml").write_text(
            "version: 1\n"
            "locale: zh\n"
            "sections:\n"
            "  - title: flow_main\n"
            "    items:\n"
            "      - name: develop\n"
            "        kind: workflow\n"
            "        icon: 'D '\n"
            "command_fields:\n"
            "  develop:\n"
            "    - [Workspace ID, true]\n"
            "default_command_fields:\n"
            "  - [Workspace ID, false]\n"
            "auto_fields:\n"
            "  - Workspace ID\n",
            encoding="utf-8",
        )
        server = create_server(root=root, port=0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        host, port = server.server_address[:2]
        base = f"http://{host}:{port}"
        try:
            with urlopen(base + "/api/menu", timeout=5) as response:
                self.assertEqual(response.status, 200)
                data = json.loads(response.read().decode("utf-8"))
            field = data["sections"][0]["items"][0]["fields"][0]
            self.assertEqual(field["name"], "Workspace ID")
            self.assertEqual(field["choices"], [])
            with urlopen(base + "/", timeout=5) as response:
                self.assertEqual(response.status, 200)
                page = response.read().decode("utf-8")
            self.assertIn("fieldControl", page)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)


if __name__ == "__main__":
    unittest.main()
