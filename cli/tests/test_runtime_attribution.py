#!/usr/bin/env python3
"""tools/checks/runtime_attribution.py 的 C1/C2/C3 门禁测试（P87 §5.4）。

含失效证明（gate-self-verification 纪律，2026-09-29）：把 ENV_FIELDS 退化为
永不匹配后，C3 用例必须不再报错——证明报错确实来自该判据，而非巧合。

Run:
    python -m unittest cli/tests/test_runtime_attribution.py
"""

import re
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "tools"))

from checks import Checker                     # noqa: E402
from checks import runtime_attribution as ra   # noqa: E402


ENV_SRC = '''\
def paths(root, name="local"):
    return {
        "environment": name,
        "workspace_root": workspace_root,
        "repository_root": repository_root,
        "workspaces_root": workspace_root / "workspaces",
    }


def workspaces_root(root, name="local"):
    return paths(root, name)["workspaces_root"]
'''


class TestRuntimeAttribution(unittest.TestCase):

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)
        (self.root / "templates" / "runtime").mkdir(parents=True)
        (self.root / "config").mkdir()
        (self.root / "cli" / "services").mkdir(parents=True)

        (self.root / "config" / "workflow-registry.yaml").write_text(
            "workflows:\n  bootstrap: config/workflows/bootstrap.yaml\n"
            "  spec: config/workflows/spec.yaml\n",
            encoding="utf-8",
        )
        (self.root / "cli" / "services" / "environment.py").write_text(
            ENV_SRC, encoding="utf-8"
        )

        # base 特例 + 一个在册 runtime，供合法引用
        (self.root / "templates" / "runtime" / "runtime-base.md").write_text(
            "# Runtime: Base\n", encoding="utf-8"
        )
        (self.root / "templates" / "runtime" / "runtime-spec.md").write_text(
            "# Runtime: Spec\n", encoding="utf-8"
        )

        self._old_root = ra.ROOT
        ra.ROOT = self.root

    def tearDown(self):
        ra.ROOT = self._old_root
        self._td.cleanup()

    def _write(self, name, body):
        (self.root / "templates" / "runtime" / name).write_text(
            body, encoding="utf-8"
        )

    def _errors(self):
        c = Checker()
        ra.check_runtime_attribution(c)
        return c.errors

    def test_clean_tree_passes(self):
        self._write(
            "runtime-spec.md",
            "# Runtime: Spec\n\nProvided by Runtime Base:\n\n"
            "- Runtime Configuration\n\n"
            "Environment Context (repository_root, workspaces_root) —\n"
            "computed by cli/services/environment.py.\n",
        )
        self._write(
            "runtime-bootstrap.md",
            "# Runtime: Bootstrap\n\nProvided by Runtime Base:\n"
            "- Operating Rules\n",
        )
        self.assertEqual(self._errors(), [])

    def test_c1_dangling_runtime_name(self):
        self._write(
            "runtime-spec.md",
            "Provided by NotA Runtime:\n- Something\n",
        )
        errors = self._errors()
        self.assertTrue(
            any("C1" in e and "runtime-nota.md" in e for e in errors),
            f"应当报 C1 悬空命名，实际 errors={errors}",
        )

    def test_c1_specification_naming_drift(self):
        # N5 回归：他处均称 Spec Runtime，此形态解析不到 runtime-specification.md
        self._write(
            "runtime-verify.md",
            "Provided by Specification Runtime:\n- Specification Reference\n",
        )
        errors = self._errors()
        self.assertTrue(
            any(
                "C1" in e and "runtime-specification.md" in e
                for e in errors
            ),
            f"应当报 C1 命名漂移，实际 errors={errors}",
        )

    def test_c2_unregistered_runtime(self):
        # 文件存在但不在注册表 → C2（区别于 C1 的文件不存在）
        self._write("runtime-ghost.md", "# Runtime: Ghost\n")
        self._write(
            "runtime-spec.md",
            "## Provided by Ghost Runtime\n- Ghost Output\n",
        )
        errors = self._errors()
        self.assertTrue(
            any("C2" in e and "ghost" in e for e in errors),
            f"应当报 C2 未注册，实际 errors={errors}",
        )

    def test_c2_base_is_exempt(self):
        # runtime-base.md 是共同底座、非 workflow —— 不在注册表也不报 C2
        self._write(
            "runtime-spec.md",
            "Provided by Runtime Base:\n- Operating Rules\n",
        )
        self.assertEqual(self._errors(), [])

    def test_qualifier_suffix_is_stripped(self):
        # 2026-10-14 首跑实测：`BugFix Runtime (hotfix mode)` 限定词形态
        (self.root / "templates" / "runtime" / "runtime-bugfix.md").write_text(
            "# Runtime: Bugfix\n", encoding="utf-8"
        )
        (self.root / "config" / "workflow-registry.yaml").write_text(
            "workflows:\n  bugfix: config/workflows/bugfix.yaml\n",
            encoding="utf-8",
        )
        self._write(
            "runtime-hotfix.md",
            "Provided by BugFix Runtime (hotfix mode):\n- Branch Name\n",
        )
        self.assertEqual(self._errors(), [])

    def test_workspace_env_context_prefix_is_out_of_scope(self):
        # 「Workspace Environment Context (服务清单)」是 dev-setup Phase 7 的
        # 另一产物，非 environment.paths() 字段声明（2026-10-14 首跑实测）
        self._write(
            "runtime-dev-setup.md",
            "- Workspace Environment Context (available / unavailable"
            " service list)\n",
        )
        self.assertEqual(self._errors(), [])

    def test_c3_unknown_environment_field(self):
        self._write(
            "runtime-spec.md",
            "Environment Context (repository_root, made_up_field)\n",
        )
        errors = self._errors()
        self.assertTrue(
            any("C3" in e and "made_up_field" in e for e in errors),
            f"应当报 C3 未知字段，实际 errors={errors}",
        )

    def test_c3_workspace_metadata_is_out_of_scope(self):
        # 裁定③：Workspace Metadata 由 .aic-state.yaml 承载，不属 C3 判定范围
        self._write(
            "runtime-dev-setup.md",
            "Workspace Metadata (workspace ID, workspace path) — carried by\n"
            "workspaces/.aic-state.yaml.\n",
        )
        self.assertEqual(self._errors(), [])

    def test_failure_proof_env_fields_regression(self):
        # 失效证明：把 ENV_FIELDS 退化为永不匹配 → C3 必须失明；
        # 若退化后仍报错，说明报错并非来自该判据（判据空转或巧合）。
        self._write(
            "runtime-spec.md",
            "Environment Context (repository_root, made_up_field)\n",
        )
        self.assertTrue(self._errors())  # 前提：判据正常时确实报错

        inert = re.compile(r"(?!x)x")
        original = ra.ENV_FIELDS
        ra.ENV_FIELDS = inert
        try:
            self.assertEqual(
                self._errors(),
                [],
                "ENV_FIELDS 退化后仍报错 —— 报错并非来自该判据",
            )
        finally:
            ra.ENV_FIELDS = original

    def test_missing_paths_keys_is_loud(self):
        (self.root / "cli" / "services" / "environment.py").write_text(
            "def paths(root):\n    return compute()\n", encoding="utf-8"
        )
        errors = self._errors()
        self.assertTrue(
            any("C3 无从核验" in e for e in errors),
            f"paths() 键提取失败必须显式报错，实际 errors={errors}",
        )


if __name__ == "__main__":
    unittest.main()
