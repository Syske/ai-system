"""P115-P1：最小机器能力目录的加载与结构校验。

本模块只回答「有哪些可调用的机器能力、规范入口在哪里、需要什么参数」。
它不执行能力、不解析判定结果、不落盘状态；这些属于 P2 统一调用入口。

设计边界：
- registry 只存指针。gate set 的 SSOT 仍是 main-chain-capabilities.yaml，
  criterion 的 SSOT 仍是 workflow frontmatter。
- 目录中的 `entrypoint` 必须真实存在；P1 使用当前直调工具，P2 再切换为
  统一入口。
- 任何结构错误都 fail-loud：加载失败抛 CapabilityRegistryError，不返回
  半份目录，也不静默忽略坏条目。
"""

import re
from pathlib import Path

from cli.utils.yaml import load_yaml

REGISTRY = Path("config") / "capability-registry.yaml"
REQUIRED_FIELDS = (
    "id",
    "status",
    "entrypoint",
    "parameters",
    "result_shape",
    "canonical_sources",
    "deprecated_entries",
    "certainty",
)
VALID_STATUS = frozenset({"available", "hidden", "deprecated", "manual-only"})
VALID_CERTAINTY = frozenset({"machine"})
VALID_RESULT_SHAPES = frozenset({"tool-native", "machine-envelope-v1"})
_ID_RE = re.compile(r"^[a-z][a-z0-9-]*$")


class CapabilityRegistryError(ValueError):
    """registry 结构不合法；errors 为逐条可读原因。"""

    def __init__(self, errors):
        self.errors = tuple(errors)
        super().__init__("; ".join(self.errors))


def _root(ai_root=None):
    if ai_root is None:
        return Path(__file__).resolve().parents[2]
    return Path(ai_root)


def _is_safe_relative(value):
    path = Path(value)
    return bool(value) and not path.is_absolute() and ".." not in path.parts


def _validate_entry(entry, index, seen_ids, ai_root, errors):
    if not isinstance(entry, dict):
        errors.append("capabilities[%d]: must be a mapping" % index)
        return

    missing = [field for field in REQUIRED_FIELDS if field not in entry]
    if missing:
        errors.append("capabilities[%d]: missing fields %s" % (index, ", ".join(missing)))
        return

    capability_id = entry["id"]
    if not isinstance(capability_id, str) or not _ID_RE.match(capability_id):
        errors.append("capabilities[%d].id: must match ^[a-z][a-z0-9-]*$" % index)
    elif capability_id in seen_ids:
        errors.append("capabilities[%d].id: duplicate %s" % (index, capability_id))
    else:
        seen_ids.add(capability_id)

    if not isinstance(entry["status"], str) or entry["status"] not in VALID_STATUS:
        errors.append("capabilities[%d].status: invalid %r" % (index, entry["status"]))
    if not isinstance(entry["certainty"], str) or entry["certainty"] not in VALID_CERTAINTY:
        errors.append("capabilities[%d].certainty: invalid %r" % (index, entry["certainty"]))
    if not isinstance(entry["result_shape"], str) or entry["result_shape"] not in VALID_RESULT_SHAPES:
        errors.append(
            "capabilities[%d].result_shape: invalid %r" % (index, entry["result_shape"])
        )

    entrypoint = entry["entrypoint"]
    if not isinstance(entrypoint, str) or not _is_safe_relative(entrypoint):
        errors.append("capabilities[%d].entrypoint: must be a safe relative path" % index)
    elif not (ai_root / entrypoint).is_file():
        errors.append("capabilities[%d].entrypoint: not found: %s" % (index, entrypoint))

    parameters = entry["parameters"]
    if not isinstance(parameters, dict):
        errors.append("capabilities[%d].parameters: must be a mapping" % index)
    else:
        required = parameters.get("required")
        optional = parameters.get("optional", [])
        if not isinstance(required, list) or not required:
            errors.append("capabilities[%d].parameters.required: non-empty list required" % index)
        if not isinstance(optional, list):
            errors.append("capabilities[%d].parameters.optional: must be a list" % index)

    sources = entry["canonical_sources"]
    if not isinstance(sources, list) or not sources:
        errors.append("capabilities[%d].canonical_sources: non-empty list required" % index)
    else:
        for source in sources:
            if not isinstance(source, str) or not _is_safe_relative(source):
                errors.append(
                    "capabilities[%d].canonical_sources: unsafe path %r" % (index, source)
                )
            elif not (ai_root / source).is_file():
                errors.append(
                    "capabilities[%d].canonical_sources: not found: %s" % (index, source)
                )

    deprecated = entry["deprecated_entries"]
    if not isinstance(deprecated, list):
        errors.append("capabilities[%d].deprecated_entries: must be a list" % index)
    else:
        for legacy in deprecated:
            if not isinstance(legacy, str) or not _is_safe_relative(legacy):
                errors.append(
                    "capabilities[%d].deprecated_entries: unsafe path %r" % (index, legacy)
                )


def validate_registry(data, ai_root=None):
    """返回结构错误列表；空列表表示 registry 可用。"""
    errors = []
    root = _root(ai_root) if ai_root is not None else _root()
    if not isinstance(data, dict):
        return ["registry: top level must be a mapping"]
    if data.get("version") != 1:
        errors.append("registry.version: must be 1")
    capabilities = data.get("capabilities")
    if not isinstance(capabilities, list) or not capabilities:
        return errors + ["registry.capabilities: non-empty list required"]

    seen_ids = set()
    for index, entry in enumerate(capabilities):
        _validate_entry(entry, index, seen_ids, root, errors)
    return errors


def load_registry(ai_root=None):
    """加载并校验 registry；结构错误时抛 CapabilityRegistryError。"""
    root = _root(ai_root) if ai_root is not None else _root()
    path = root / REGISTRY
    try:
        data = load_yaml(path)
    except OSError as exc:
        raise CapabilityRegistryError(["registry unreadable: %s" % exc]) from exc

    errors = validate_registry(data or {}, root)
    if errors:
        raise CapabilityRegistryError(errors)
    return data


def list_capabilities(ai_root=None):
    """返回按 registry 顺序排列的能力条目。"""
    return list(load_registry(ai_root).get("capabilities") or [])


def get_capability(capability_id, ai_root=None):
    """按稳定 ID 查询能力；不存在返回 None，不做近似匹配。"""
    for entry in list_capabilities(ai_root):
        if entry.get("id") == capability_id:
            return entry
    return None
