"""Runtime 归属门禁（P87 §5.4）。

三条规则（每条附「为何存在」，防全绿空转——R2）：

- C1（结构）：`Provided by X Runtime` 必须解析到存在的
  `templates/runtime/runtime-<x>.md`。跨 runtime 归属声明指向真实模板是
  文档层的最小诚实；悬空命名 = 消费方在给一个不存在的运行时记账。
- C2（在册）：X 为工作流 runtime 时（Base 豁免——runtime-base.md 是共同
  底座、非 workflow，本就不在注册表），X 必须是
  `config/workflow-registry.yaml` 的活跃 workflow 键。指向注册表外 /
  已归档 runtime 会让退役流程以文档形式复活（P86/P87：bootstrap 归属
  声明比 bootstrap 的真实角色活得久）。
- C3（字段）：runtime 内 `Environment Context (a, b)` 声明的每个字段必须
  是 `cli/services/environment.py` `paths()` 返回 dict 的键。
  Environment Context 由 `environment.paths()` 计算、`PromptBuilder`
  渲染；runtime 是消费方不是供给方——声明一个无人计算的字段即契约
  无供给方（P87 §1：8 处消费方声明曾冒领归属）。

诚实边界：C1/C2 守结构（悬空 / 未注册）；本次 Bootstrap 漂移在册且文件
存在，靠内容校正修复，门禁防复发（提案 §8.2）。

Run: python3 tools/check.py（经 tools/checks/__init__.py run_all 装配）
"""

import re
from pathlib import Path

from .base import ROOT, load_yaml

RUNTIME_DIR = Path("templates") / "runtime"
REGISTRY_REL = Path("config") / "workflow-registry.yaml"
ENV_REL = Path("cli") / "services" / "environment.py"

# 两种声明形态：`Provided by X Runtime[:…]` 与特例 `Provided by Runtime Base`；
# 允许尾部限定词（如 `Provided by BugFix Runtime (hotfix mode):`）
REF_LINE = re.compile(r"^#{0,6}\s*Provided by\s+(.+?)(?::)?\s*$")
QUALIFIER = re.compile(r"\s*\([^)]*\)\s*$")
# C3 判定限定 Environment Context 声明行（Workspace Metadata 由
# workspaces/.aic-state.yaml 承载，不属 paths() 范围——P87 裁定③）。
# 行首锚定（可带 "- " 列表前缀）：「Workspace Environment Context (服务清单)」
# 是另一概念，不得混入（2026-10-14 首跑实测）。
ENV_FIELDS = re.compile(
    r"(?m)^(?:- )?Environment Context\s*\(([^)]+)\)"
)


def _slug(name):
    return re.sub(r"\s+", "-", name.strip().lower())


def _iter_refs(text):
    """yield (line_no, name, slug, is_base) —— 归属声明的统一解析。"""

    for idx, line in enumerate(text.splitlines(), start=1):
        m = REF_LINE.match(line)
        if not m:
            continue
        name = QUALIFIER.sub("", m.group(1).strip())
        if name == "Runtime Base":
            yield idx, name, "base", True
        elif name.endswith(" Runtime"):
            x = name[: -len(" Runtime")].strip()
            yield idx, name, _slug(x), False
        else:
            # 无法归类的 Provided by 形态 → 原样报 C1（fail loud）
            yield idx, name, _slug(name), False


def _paths_keys(src):
    """从 environment.py 源文本提取 paths() 返回 dict 的键（字面解析）。

    解析不到 → None（调用方按 error 处理：无法核验即失败，不静默通过）。
    """

    m = re.search(
        r"def paths\([^)]*\).*?\n(.*?)(?=\ndef |\nclass |\Z)",
        src,
        re.S,
    )
    if not m:
        return None
    r = re.search(r"return\s*\{(.*?)\n\s*\}", m.group(1), re.S)
    if not r:
        return None
    return set(re.findall(r'"(\w+)"\s*:', r.group(1)))


def check_runtime_attribution(c):
    """C1/C2/C3 全 ERROR（P87 裁定③：摸底零噪声，不留 WARN 档）。"""

    runtime_root = ROOT / RUNTIME_DIR
    if not runtime_root.is_dir():
        c.error(f"{RUNTIME_DIR}/ 不存在 —— C1/C2 无从校验")
        return

    registry = load_yaml(ROOT / REGISTRY_REL)
    active = set(
        (registry.get("workflows") or {}).keys()
    ) if isinstance(registry, dict) and "__error__" not in registry else None
    if active is None:
        c.error(f"{REGISTRY_REL} 不可读 —— C2 无从校验")
        return

    env_src = (ROOT / ENV_REL).read_text(encoding="utf-8")
    paths_keys = _paths_keys(env_src)
    if not paths_keys:
        c.error(
            f"{ENV_REL}: 无法从 paths() 提取返回键 —— C3 无从核验"
            "（解析失败按失败处理，不静默通过）"
        )
        return

    for path in sorted(runtime_root.glob("*.md")):
        rel = f"{RUNTIME_DIR.as_posix()}/{path.name}"
        text = path.read_text(encoding="utf-8")

        for ln, name, slug, is_base in _iter_refs(text):
            target = f"runtime-{slug}.md"
            if not (runtime_root / target).exists():
                c.error(
                    f"{rel}:{ln}: 'Provided by {name}' 指向不存在的"
                    f" {RUNTIME_DIR.as_posix()}/{target} —— C1：归属声明必须"
                    "解析到真实 runtime 模板；悬空命名即给不存在的运行时记账（P87）"
                )
                continue
            if is_base:
                continue  # runtime-base.md 为共同底座，非 workflow，C2 豁免
            if slug not in active:
                c.error(
                    f"{rel}:{ln}: 'Provided by {name}' 指向注册表外的"
                    f" workflow runtime '{slug}' —— C2：归属指向未注册/已归档"
                    " runtime 会让退役流程以文档形式复活（P86/P87）"
                )

        for m in ENV_FIELDS.finditer(text):
            ln = text[: m.start()].count("\n") + 1
            for field in (f.strip() for f in m.group(1).split(",")):
                if field and field not in paths_keys:
                    c.error(
                        f"{rel}:{ln}: Environment Context 字段 '{field}'"
                        " 不在 environment.paths() 返回键中 —— C3：Environment"
                        " Context 由 cli/services/environment.py 计算、"
                        "PromptBuilder 渲染；声明无人计算的字段即契约无供给方（P87 §1）"
                    )
