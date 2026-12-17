"""第 51 项 workflow_gen —— workflow 生成物必须与 config/workflow-nodes.yaml 一致（drift ERROR）。

背景
----
`config/workflow-nodes.yaml` 是 16 个 workflow 机器契约（description / runtime /
inputs / next / outputs / loops / phases）的唯一来源。`tools/workflow-gen.py --write`
生成三份产物：

  * `workflows/<id>.md` 的 **frontmatter**（body（9 段正文）手写，不生成）
  * `config/workflows/<id>.yaml`（4 行指针）
  * `config/workflow-registry.yaml`（整份 registry）

之前这 5 个同步点靠人手改 + 4 个 checker 事后互相挽救（改漏一处要等一堆
WARN/ERROR 拼起来才知道）。本项把「生成物 = 源的函数」变成一条 **ERROR**：
`tools/workflow-gen.py --check` 按源重新渲染，与磁盘**逐字节**比对，不一致即 stale。

判定（只读，不写盘、不生成）：
  * 一致 → 静默，只打一条 INFO 汇总；
  * 不一致 → ERROR，逐文件点名并给出修复命令
    `stale: <file> (source: config/workflow-nodes.yaml) — run: python3 tools/workflow-gen.py --write`；
  * 源缺失 / 无法解析 / 结构非法 → ERROR（fail-loud，不静默通过）；
  * 归属（哪个文件由哪个源决定）写在 config/workflow-nodes.yaml，
    **不靠生成物里的 header comment 推断**。

复用 `tools/workflow-gen.py` 的 `drift` / `REPAIR_COMMAND`（同一实现，避免生成与
检查两套渲染口径）。
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

from .base import ROOT

INFO_NAME = "workflow_gen"

_GEN = None


def _load_generator():
    """按文件路径加载 tools/workflow-gen.py（含连字符，无法直接 import）。"""
    global _GEN
    if _GEN is None:
        path = Path(ROOT) / "tools" / "workflow-gen.py"
        spec = importlib.util.spec_from_file_location("_workflow_gen_mod", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _GEN = mod
    return _GEN


def _emit_info(c, message):
    """打印并记录一条 INFO（沿用 contract_yaml / openspec_validate 的 INFO 口径）。"""
    if not hasattr(c, "infos"):
        c.infos = []
    c.infos.append(message)
    print(f"  [INFO] {message}")


def check_workflow_gen(c, root=None):
    """workflow 生成物 vs config/workflow-nodes.yaml 的一致性（repo scope）。"""
    gen = _load_generator()
    r = Path(root or ROOT)
    stale, problem = gen.drift(r)
    if problem:
        c.error(f"workflow_gen: {problem}")
        return
    for rel in stale:
        c.error(
            f"workflow_gen: stale: {rel} (source: config/workflow-nodes.yaml) — "
            f"run: {gen.REPAIR_COMMAND}"
        )
    _emit_info(
        c,
        f"{INFO_NAME}: source=config/workflow-nodes.yaml drift={len(stale)}",
    )