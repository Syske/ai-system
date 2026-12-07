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


# --------------------------------------------------------------------------
# 产出校验（P116 M4 的运行时那半）：声明说"该有产物"，这里回答"这次到底有没有"
# -------------------------------------------------------------------------


def _skill_meta(skill, root):
    """按技能名找 SKILL.md 并解析 frontmatter；找不到返回 None，无 frontmatter 返回 {}。"""
    skills_dir = Path(root) / "skills"
    if not skills_dir.is_dir():
        return None
    for candidate in sorted(skills_dir.rglob("SKILL.md")):
        if candidate.parent.name != skill:
            continue
        text = candidate.read_text(encoding="utf-8", errors="replace")
        if not text.startswith("---"):
            return {}
        end = text.find("\n---", 3)
        if end < 0:
            return {}
        return load_yaml_text(text[3:end])
    return None


def load_yaml_text(block):
    import yaml

    try:
        data = yaml.safe_load(block) or {}
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def _empty_dir(path):
    for child in path.rglob("*"):
        if child.is_file() and child.stat().st_size > 0:
            return False
    return True


def verify_skill_artifact(skill, path=None, workdir=None, root=None):
    """校验一次技能运行是否产出了它声明的产物。

    返回 `{classification, diagnostics}`——分类是**闭合集合**，由调用方映射状态：

        artifact-found          产物存在且非空        → completed
        artifact-not-applicable 声明为 none / 未声明  → completed
        no-artifact-produced    report 类但无产物     → not-satisfied
        no-change-produced      code 类但工作树干净   → not-satisfied
        skill-unknown           技能不存在            → rejected
        missing-artifact-path   report 类未给 --path  → rejected
        missing-workdir         code 类未给 --workdir → rejected

    只判"有没有"，不判"对不对"：产物质量属于 review，不属于本函数。
    """
    ai_root = Path(root) if root is not None else env_service.ai_system_root()
    meta = _skill_meta(skill, ai_root)
    if meta is None:
        return {"classification": "skill-unknown",
                "diagnostics": {"skill": skill, "reason": "no SKILL.md found"}}

    produces = meta.get("produces")
    target = meta.get("artifact_target")

    if produces in (None, "none"):
        return {"classification": "artifact-not-applicable",
                "diagnostics": {"skill": skill, "produces": produces,
                                "reason": "undeclared" if produces is None else "none"}}

    if produces == "code":
        if not workdir:
            return {"classification": "missing-workdir",
                    "diagnostics": {"skill": skill, "produces": "code",
                                    "reason": "code skills need --workdir"}}
        wd = Path(workdir)
        if not wd.is_dir():
            return {"classification": "missing-workdir",
                    "diagnostics": {"skill": skill, "workdir": str(wd),
                                    "reason": "not a directory"}}
        import subprocess

        proc = subprocess.run(["git", "-C", str(wd), "status", "--porcelain"],
                              capture_output=True, text=True)
        if proc.returncode != 0:
            return {"classification": "missing-workdir",
                    "diagnostics": {"skill": skill, "workdir": str(wd),
                                    "reason": "not a git working tree",
                                    "detail": (proc.stderr or "")[-300:]}}
        changed = [ln for ln in proc.stdout.splitlines() if ln.strip()]
        if not changed:
            return {"classification": "no-change-produced",
                    "diagnostics": {"skill": skill, "workdir": str(wd),
                                    "reason": "git status is clean"}}
        return {"classification": "artifact-found",
                "diagnostics": {"skill": skill, "produces": "code",
                                "changed_paths": len(changed)}}

    # report
    if not path:
        return {"classification": "missing-artifact-path",
                "diagnostics": {"skill": skill, "produces": "report",
                                "artifact_target": target,
                                "reason": "report skills need --path"}}
    target_path = Path(path)
    if not target_path.exists():
        return {"classification": "no-artifact-produced",
                "diagnostics": {"skill": skill, "path": str(target_path),
                                "reason": "path does not exist"}}
    if target_path.is_dir():
        if _empty_dir(target_path):
            return {"classification": "no-artifact-produced",
                    "diagnostics": {"skill": skill, "path": str(target_path),
                                    "reason": "directory holds no non-empty file"}}
    elif target_path.stat().st_size == 0:
        return {"classification": "no-artifact-produced",
                "diagnostics": {"skill": skill, "path": str(target_path),
                                "reason": "file is empty"}}

    return {"classification": "artifact-found",
            "diagnostics": {"skill": skill, "produces": "report",
                            "artifact_target": target, "path": str(target_path)}}
