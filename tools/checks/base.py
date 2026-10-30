"""Shared infrastructure for check submodules."""

from pathlib import Path

HERE = Path(__file__).resolve().parents[1]

ROOT = HERE.parent


class Checker:

    def __init__(self):
        self.errors = []
        self.warnings = []
        # P112：第三个桶——「没有执行」不得伪装成 PASS，也不得计作 FAIL。
        # 每条为 (阶段/条目, 原因)；原因必须指名缺失的依赖。
        self.skips = []

    def error(self, msg):
        self.errors.append(msg)

    def warn(self, msg):
        self.warnings.append(msg)

    def skip(self, item, reason):
        """记录一条未执行的检查腿及其缺失依赖（不计 error/warn）。"""
        self.skips.append((item, reason))


def load_yaml(path):
    import yaml

    try:
        with open(path, encoding="utf-8") as fh:
            return yaml.safe_load(fh) or {}
    except Exception as exc:
        return {"__error__": str(exc)}


def workspace_present(ws_root):
    """工作区形态判定（P112）：`workspaces/` 存在，或 `projects/` 与 `repositories/` 同时存在。

    只用单目录（如 `logs/`、`metrics/`）存在性会误判——`/tmp/logs` 这类无关目录
    就会让运行时段误以为环境齐备。
    """

    if (ws_root / "workspaces").is_dir():
        return True
    return (ws_root / "projects").is_dir() and (ws_root / "repositories").is_dir()
