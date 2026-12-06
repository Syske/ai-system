"""产物目录的唯一解析与创建入口（P115 后续：产物落盘机械化）。

产物根与命名规则见 `governance/outputs-convention.md`——那篇是**约定**，
本模块把它变成**可执行事实**：任何工具或技能要落产物，只调本模块，
不再自己拼 `_artifacts` 路径、不再自己判断目录在不在。

设计边界：
- 只解析与建目录，不写文件内容：产物内容由产出方决定。
- 根来源单一：`cli.services.environment.paths()`（含 `workspace.outputs_root`
  覆盖与机器层 env.yaml），本模块不读环境变量、不猜路径。
- 命名规则收在这里：`{yyMMdd}-{descriptor}[-N]`，同日同描述追加 `-N`（复用
  `unique_dir`，与 chain / skill 既有行为一致）。
- 不预建 domain 白名单：domain 由命令/技能名决定，建目录即登记，避免维护
  一份会漂移的清单。
"""

import re
from datetime import datetime
from pathlib import Path

from cli.services import environment as env_service
from cli.utils.file import unique_dir

# domain / descriptor 只允许小写 kebab-case：目录名就是索引，混入空格、大写或
# 中文会让 `ls`、shell 通配与人工核对都变脆。
_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
DESCRIPTOR_MAX = 30
FALLBACK_DESCRIPTOR = "artifact"


class ArtifactPathError(ValueError):
    """domain / descriptor 不合法；不静默纠正（纠正会让拼写错误变成既成事实）。"""


def _check_name(value, label, max_len=None):
    text = str(value or "").strip()
    if not text:
        raise ArtifactPathError("%s must not be empty" % label)
    if not _NAME_RE.match(text):
        raise ArtifactPathError(
            "%s must match ^[a-z0-9][a-z0-9-]*$ (got %r)" % (label, text))
    if max_len is not None and len(text) > max_len:
        raise ArtifactPathError(
            "%s must be <= %d chars (got %d)" % (label, max_len, len(text)))
    return text


def artifacts_root(root=None, environment=None):
    """产物根：默认 `{workspace_root}/workspaces/_artifacts`。

    `root` 缺省时按 `environment.ai_system_root()` 定位安装根；两者都没有
    回退到本包位置（树内运行）。根目录本身**不创建**——只解析路径。
    """
    ai_root = Path(root) if root is not None else env_service.ai_system_root()
    paths = env_service.paths(ai_root, environment or env_service.DEFAULT_ENV)
    return Path(paths["outputs_root"])


def session_name(descriptor=None, now=None):
    """`{yyMMdd}-{descriptor}`；描述缺省用 `artifact`（调用方应尽量给出主题）。"""
    stamp = (now or datetime.now()).strftime("%y%m%d")
    text = descriptor or FALLBACK_DESCRIPTOR
    return "%s-%s" % (stamp, _check_name(text, "descriptor", DESCRIPTOR_MAX))


def new_session(domain, descriptor=None, root=None, environment=None, create=True):
    """返回（并按需创建）本次运行的产物目录。

    目录形如 `<root>/<domain>/{yyMMdd}-{descriptor}[-N]/`；同日同 domain 同
    描述重跑追加 `-N`，不覆写上一次的产物。
    """
    domain = _check_name(domain, "domain")
    base = artifacts_root(root, environment) / domain
    target = unique_dir(base / session_name(descriptor))
    if create:
        target.mkdir(parents=True, exist_ok=True)
    return target
