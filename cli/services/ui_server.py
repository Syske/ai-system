"""本地单人 `aic ui`：只用标准库 http.server，仅绑定 loopback。

界面只做「选择目标 → 填写字段 → 预览提示词 → 一键复制」，并补齐终端菜单
原有的「看与配」能力：技能清单与链路入口。所有数据都来自既有配置
（config/menu.yaml、config/i18n、config/skill-groups.yaml、config/chains.yaml），
预览直接调用现有 PromptBuilder。

本版按「agent 一律走 CLI」的决定，不提供任何拉起本地 agent 的入口：
没有 /api/launch，没有 pty，也没有子进程执行面。
"""

from __future__ import annotations

import argparse
import errno
import html
import json
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import urlopen

from cli.services.menu_model import MenuModel
from cli.services.prompt_builder import PromptBuilder
from cli.services import ui_actions

# 仅本机来源：绑定固定 127.0.0.1，Origin/Host 也只放行这些主机名。
_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
_MAX_BODY = 1024 * 1024


def _json_for_script(value):
    """把菜单模型安全嵌入 <script type="application/json">。

    除标准 JSON 转义外，额外转义 < > &，防止配置文案中的 `</script>`
    提前闭合脚本块；页面读取时仍按 JSON.parse 还原。
    """

    text = json.dumps(value, ensure_ascii=False)

    return (
        text.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
    )


def _escape_html(value):
    """页面中任何服务端文本都经过 HTML 转义。"""

    return html.escape(str(value), quote=True)


def _host_only(value):
    """从 Host / Origin 里取出主机名（去端口、去 IPv6 方括号）。"""

    if not value:

        return ""

    value = str(value).strip()

    if value.startswith("["):

        end = value.find("]")

        return value[1:end] if end > 0 else ""

    return value.split(":", 1)[0]


def _is_local_host(value):
    """主机名是否属于本机（用于 Host 校验）。"""

    return _host_only(value).lower() in _LOOPBACK_HOSTS


def _is_local_origin(value):
    """Origin 是否来自本机页面；缺省 Origin（curl/测试）视为本机。"""

    if not value:

        return True

    parsed = urlparse(str(value))

    if parsed.scheme not in ("http", "https"):

        return False

    return (parsed.hostname or "").lower() in _LOOPBACK_HOSTS


def _render_page(menu):
    """返回静态页面；动态数据只经 JSON + textContent 注入，绝不拼 HTML。"""

    safe_menu = _json_for_script(menu)

    return f"""<!doctype html>
<html lang="zh">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_escape_html("aic ui")}</title>
<style>
  :root {{ color-scheme: light dark; font-family: ui-sans-serif, system-ui, sans-serif; }}
  body {{ margin: 0; height: 100vh; display: flex; flex-direction: column; }}
  header {{ padding: 10px 16px; border-bottom: 1px solid #8884; font-weight: 600; }}
  main {{ flex: 1; display: grid; grid-template-columns: 300px minmax(280px, 1fr) minmax(320px, 1.2fr); gap: 12px; padding: 12px; min-height: 0; }}
  aside, section {{ border: 1px solid #8884; border-radius: 8px; padding: 10px; overflow: auto; }}
  aside {{ display: flex; flex-direction: column; gap: 10px; }}
  details {{ border-top: 1px solid #8884; padding-top: 8px; }}
  summary {{ cursor: pointer; font-weight: 600; font-size: 13px; }}
  h2 {{ font-size: 16px; margin: 4px 0 10px; }}
  h3 {{ font-size: 13px; margin: 12px 0 6px; opacity: .75; }}
  .item {{ padding: 6px 8px; margin: 2px 0; border-radius: 5px; cursor: pointer; }}
  .item:hover, .item.active {{ background: #0af2; }}
  .meta {{ font-size: 12px; opacity: .72; margin: 2px 0 0; white-space: pre-wrap; }}
  label {{ display: block; margin: 8px 0 3px; font-size: 13px; }}
  input, select, textarea {{ width: 100%; box-sizing: border-box; padding: 6px; }}
  textarea {{ resize: vertical; min-height: 44px; }}
  .note {{ font-size: 12px; opacity: .7; margin: 2px 0 0; }}
  .row {{ display: flex; gap: 8px; align-items: center; margin-top: 10px; }}
  #prompt {{ width: 100%; height: 100%; min-height: 320px; box-sizing: border-box; }}
  #status {{ font-size: 12px; opacity: .8; white-space: pre-wrap; }}
  button {{ cursor: pointer; padding: 6px 10px; }}
</style>
</head>
<body>
<header>{_escape_html("aic ui")} <span id="locale" style="opacity:.6;font-weight:400"></span></header>
<main>
  <aside>
    <div id="sections" aria-label="目标选择"></div>
    <details id="skills-panel">
      <summary>技能清单</summary>
      <div id="skills"></div>
    </details>
    <details id="chains-panel">
      <summary>链路入口</summary>
      <div id="chains"></div>
    </details>
  </aside>
  <section>
    <h2 id="target-title">选择目标</h2>
    <form id="fields" onsubmit="return false"></form>
    <div class="row">
      <button id="preview" type="button">生成提示词</button>
      <span id="status"></span>
    </div>
  </section>
  <section>
    <h2>提示词预览</h2>
    <textarea id="prompt" readonly aria-label="提示词预览"></textarea>
    <div class="row">
      <button id="copy" type="button">一键复制</button>
    </div>
  </section>
</main>
<script id="initial-menu" type="application/json">{safe_menu}</script>
<script>
const initial = JSON.parse(document.getElementById('initial-menu').textContent);
let current = null;
const $ = (id) => document.getElementById(id);

function text(tag, value, cls) {{
  const node = document.createElement(tag);
  node.textContent = value == null ? '' : String(value);
  if (cls) node.className = cls;
  return node;
}}

function fieldControl(field) {{
  let control;
  if (field.choices && field.choices.length && field.auto) {{
    // 自动候选字段（如 Workspace ID）：保留自由输入（prepare 可新建工作区），
    // 候选通过同 id 的 <datalist> 提示。
    control = document.createElement('input');
    control.type = 'text';
    const list = document.createElement('datalist');
    list.id = 'choices-' + field.name;
    field.choices.forEach((opt) => {{
      const option = document.createElement('option');
      option.value = opt.value;
      option.textContent = opt.label;
      list.appendChild(option);
    }});
    control.setAttribute('list', list.id);
    control._datalist = list;
  }} else if (field.choices && field.choices.length) {{
    control = document.createElement('select');
    if (field.multi_select) control.multiple = true;
    if (!field.multi_select) {{
      const empty = document.createElement('option');
      empty.value = '';
      empty.textContent = '（未选择）';
      control.appendChild(empty);
    }}
    field.choices.forEach((opt) => {{
      const option = document.createElement('option');
      option.value = opt.value;
      option.textContent = opt.label;
      control.appendChild(option);
    }});
  }} else if (field.multi_select) {{
    control = document.createElement('textarea');
    control.rows = 2;
  }} else {{
    control = document.createElement('input');
    control.type = 'text';
  }}
  control.dataset.field = field.name;
  if (field.required) control.required = true;
  return control;
}}

function renderFields(fields) {{
  const form = $('fields');
  form.replaceChildren();
  const lastProject = (initial.state && initial.state.last_project) || '';
  fields.forEach((field, index) => {{
    // 控件与 <label> 必须是兄弟节点：把 <select> 嵌在 <label> 里时，点击会被浏览器
    // 同时当成「激活 label」处理，Firefox 等会因此刚展开就关闭下拉，表现为「点不开」。
    const wrap = document.createElement('div');
    wrap.className = 'field';
    const label = text('label', (field.icon || '') + field.label);
    const control = fieldControl(field);
    control.id = 'field-' + index;
    label.htmlFor = control.id;
    wrap.appendChild(label);
    wrap.appendChild(control);
    if (control._datalist) wrap.appendChild(control._datalist);
    if (field.auto && lastProject) {{
      const known = (field.choices || []).some((opt) => opt.value === lastProject);
      if (known && control.tagName === 'INPUT' && !control.value) {{
        control.value = lastProject;
      }}
    }}
    if (field.note) wrap.appendChild(text('p', field.note, 'note'));
    form.appendChild(wrap);
  }});
}}

function renderMenu(menu) {{
  $('locale').textContent = menu.locale || '';
  const wrap = $('sections');
  wrap.replaceChildren();
  (menu.sections || []).forEach((section) => {{
    wrap.appendChild(text('h3', section.label));
    (section.items || []).forEach((item) => {{
      const button = text('div', (item.icon || '') + item.label, 'item');
      button.addEventListener('click', () => {{
        current = item;
        document.querySelectorAll('.item').forEach((n) => n.classList.remove('active'));
        button.classList.add('active');
        $('target-title').textContent = (item.icon || '') + item.label;
        renderFields(item.fields || []);
        $('prompt').value = '';
        $('status').textContent = '';
      }});
      wrap.appendChild(button);
    }});
  }});
}}

function renderSkills(skills) {{
  const wrap = $('skills');
  wrap.replaceChildren();
  if (!skills.length) {{ wrap.appendChild(text('p', '没有可用技能', 'meta')); return; }}
  skills.forEach((skill) => {{
    const row = text('div', (skill.name || '') + (skill.source ? '  · ' + skill.source : ''), 'item');
    if (skill.description) row.appendChild(text('p', skill.description, 'meta'));
    wrap.appendChild(row);
  }});
}}

function renderChains(chains) {{
  const wrap = $('chains');
  wrap.replaceChildren();
  if (!chains.length) {{ wrap.appendChild(text('p', '没有配置链路', 'meta')); return; }}
  chains.forEach((chain) => {{
    const row = text('div', (chain.icon || '') + (chain.label || chain.name || ''), 'item');
    const detail = [];
    if (chain.scenario) detail.push(chain.scenario);
    if (chain.blocks && chain.blocks.length) {{
      detail.push('块：' + chain.blocks.map((b) => (b.type || '') + ':' + (b.name || '')).join(' → '));
    }}
    if (chain.project && chain.project !== 'none') detail.push('项目上下文：' + chain.project);
    if (detail.length) row.appendChild(text('p', detail.join('\\n'), 'meta'));
    wrap.appendChild(row);
  }});
}}

async function loadPanel(path, render) {{
  try {{
    const response = await fetch(path);
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || response.statusText);
    render(Array.isArray(data) ? data : []);
  }} catch (error) {{
    $('status').textContent = '加载失败：' + error.message;
  }}
}}

$('skills-panel').addEventListener('toggle', (event) => {{
  if (event.target.open) loadPanel('/api/skills', renderSkills);
}});
$('chains-panel').addEventListener('toggle', (event) => {{
  if (event.target.open) loadPanel('/api/chains', renderChains);
}});

function collectFields() {{
  const fields = {{}};
  document.querySelectorAll('#fields [data-field]').forEach((control) => {{
    const key = control.dataset.field;
    if (control.multiple) {{
      fields[key] = Array.from(control.selectedOptions).map((o) => o.value);
    }} else if (control.type === 'checkbox') {{
      fields[key] = control.checked;
    }} else {{
      fields[key] = control.value;
    }}
  }});
  return fields;
}}

async function requestPreview() {{
  if (!current) {{ $('status').textContent = '请先选择目标'; return; }}
  $('status').textContent = '生成中…';
  try {{
    const response = await fetch('/api/preview', {{
      method: 'POST',
      headers: {{'Content-Type': 'application/json'}},
      body: JSON.stringify({{target: current.name, fields: collectFields()}}),
    }});
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || response.statusText);
    $('prompt').value = data.prompt || '';
    $('status').textContent = '已生成';
  }} catch (error) {{
    $('status').textContent = '失败：' + error.message;
  }}
}}

$('preview').addEventListener('click', requestPreview);
$('copy').addEventListener('click', async () => {{
  try {{
    await navigator.clipboard.writeText($('prompt').value);
    $('status').textContent = '已复制';
  }} catch (error) {{
    $('prompt').select();
    document.execCommand('copy');
    $('status').textContent = '已复制';
  }}
}});

renderMenu(initial);
</script>
</body>
</html>
"""


def preview_prompt(root, target, fields):
    """与 CLI 单一来源：直接调用 PromptBuilder.build，不重写任何拼装。"""

    if not isinstance(target, str) or not target.strip():

        raise ValueError("target is required")

    if not isinstance(fields, dict):

        raise ValueError("fields must be an object")

    return PromptBuilder(root=root).build(target, fields)


class _UiHandler(BaseHTTPRequestHandler):
    """只提供本机页面、只读清单与提示词预览；没有执行面。"""

    server_version = "aic-ui/1"

    def log_message(self, fmt, *args):
        """避免测试和正常使用被访问日志刷屏。"""

    def _local_request(self):
        """拒绝非本机 Host / Origin（防 DNS rebinding 与跨站调用）。"""

        if not _is_local_host(self.headers.get("Host", "")):

            self._json(403, {"error": "host not allowed"})

            return False

        if not _is_local_origin(self.headers.get("Origin", "")):

            self._json(403, {"error": "origin not allowed"})

            return False

        return True

    def _send(self, status, body, content_type):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def _json(self, status, payload):
        self._send(
            status,
            json.dumps(payload, ensure_ascii=False),
            "application/json; charset=utf-8",
        )

    def do_GET(self):
        if not self._local_request():

            return

        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            model = MenuModel(self.server.ui_root)
            self._send(
                200,
                _render_page(model.to_dict()),
                "text/html; charset=utf-8",
            )
            return
        if path == "/api/menu":
            model = MenuModel(self.server.ui_root)
            self._json(200, model.to_dict())
            return
        if path == "/api/skills":
            self._json(200, ui_actions.list_skills(self.server.ui_root))
            return
        if path == "/api/chains":
            self._json(200, ui_actions.list_chains(self.server.ui_root))
            return
        if path == "/api/health":
            self._json(200, {"ok": True})
            return
        self._json(404, {"error": "not found"})

    def do_POST(self):
        if not self._local_request():

            return

        path = urlparse(self.path).path
        if path != "/api/preview":
            self._json(404, {"error": "not found"})
            return

        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            self._json(400, {"error": "invalid content length"})
            return
        if length < 0 or length > _MAX_BODY:
            self._json(413, {"error": "request body too large"})
            return
        raw = self.rfile.read(length) if length else b""
        try:
            body = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._json(400, {"error": "invalid json"})
            return
        if not isinstance(body, dict):
            self._json(400, {"error": "body must be an object"})
            return
        target = body.get("target")
        fields = body.get("fields", {})
        try:
            prompt = preview_prompt(self.server.ui_root, target, fields)
        except (ValueError, RuntimeError, KeyError, OSError) as exc:
            self._json(400, {"error": str(exc)})
            return
        self._json(200, {"prompt": prompt})


def create_server(root=None, host="127.0.0.1", port=0):
    """创建仅 loopback 的服务器；非本机地址直接拒绝。"""

    if host == "localhost":

        host = "127.0.0.1"

    if host != "127.0.0.1":

        raise ValueError(
            f"refusing to bind non-loopback host: {host!r}; aic ui only listens on 127.0.0.1"
        )

    server = ThreadingHTTPServer((host, int(port)), _UiHandler)
    server.daemon_threads = True
    server.ui_root = (
        Path(root).resolve()
        if root
        else Path(__file__).resolve().parents[2]
    )
    return server


_DEFAULT_PORT = 8765


def _probe_running_ui(port, timeout=1.0):
    """端口上是否已经有一个正常应答的 aic ui（只认本机 127.0.0.1）。"""

    try:

        with urlopen(f"http://127.0.0.1:{int(port)}/api/menu", timeout=timeout) as response:

            if response.status != 200:

                return False

            payload = json.loads(response.read().decode("utf-8"))

            # 只认 aic ui 自己的菜单结构，避免把别的服务误判成「已在运行」。
            return isinstance(payload, dict) and isinstance(payload.get("sections"), list)

    except Exception:

        return False


def _bind_server(port, allow_fallback=True):
    """绑定端口；返回 (server, existing_port)。

    默认端口被别的进程占用时（裸 `aic` 的常见情形），优先复用已在运行的
    aic ui；否则退到随机端口，避免直接报 Address already in use。
    显式 --port 时不静默换端口，交给调用方报错。
    """

    try:

        return create_server(port=port), None

    except OSError as exc:

        if getattr(exc, "errno", None) != errno.EADDRINUSE or not port:

            raise

        if _probe_running_ui(port):

            return None, int(port)

        if not allow_fallback:

            raise

        return create_server(port=0), None


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="aic ui",
        description="本地单人图形界面（只监听 127.0.0.1；标准库实现；不拉起 agent）",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="监听端口（缺省 8765；0 = 随机可用端口；显式指定时被占用会直接报错）",
    )
    parser.add_argument("--no-browser", action="store_true", help="不自动打开浏览器")
    args = parser.parse_args(argv)

    requested = _DEFAULT_PORT if args.port is None else args.port

    try:

        server, existing = _bind_server(requested, allow_fallback=args.port is None)

    except OSError as exc:

        print(f"[aic ui] 启动失败：{exc}", file=sys.stderr)

        if getattr(exc, "errno", None) == errno.EADDRINUSE:

            print(f"[aic ui] 端口 {requested} 已被占用；换端口：aic --port 0（随机）或 aic --port <port>", file=sys.stderr)

        return 1

    except ValueError as exc:

        print(f"[aic ui] 启动失败：{exc}", file=sys.stderr)

        return 1

    if existing is not None:

        url = f"http://127.0.0.1:{existing}/"

        print(f"[aic ui] 已有实例在运行，直接复用：{url}", file=sys.stderr)

        print(url, flush=True)

        if not args.no_browser:

            try:

                webbrowser.open(url)

            except Exception:

                pass

        return 0

    host, actual_port = server.server_address[:2]
    url = f"http://{host}:{actual_port}/"
    if args.port is None and actual_port != requested:

        print(f"[aic ui] 默认端口 {requested} 被占用，已改用 {url}", file=sys.stderr)

    print(url, flush=True)
    if not args.no_browser:
        try:
            webbrowser.open(url)
        except Exception:
            pass

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()

    return 0
