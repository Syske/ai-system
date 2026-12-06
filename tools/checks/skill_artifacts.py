"""P116：技能产出声明（`produces`）的一致性与接线校验。

契约见 `reports/proposals/P116-SKILL-ARTIFACT-CONTRACT.md` §3。本检查只回答四个
**可机械判定**的问题，不猜测"这个技能该不该有产物"：

1. `produces` 取值是否合法（`report` / `code` / `none`）；
2. `report` 是否带合法的 `artifact_target`（缺目标 = 声明了产物却没说是哪种落点）；
3. `code` / `none` 是否被误加了 `artifact_target`（自相矛盾：无产物根却声明了根）；
4. `report` + `artifacts` 的文件里是否出现 `tools/artifacts.py`（目录来源必须收口，
   否则又回到"AI 现场拼路径"）。

未声明 `produces` 的技能**不计 ERROR**：缺省即 `none`（迁移未完成 ≠ 缺陷）。
但会在输出里打印已声明/未声明计数，否则"迁移推进到哪"无从观察。

扫描范围限 `<repo>/skills/`——用户级 global 技能不属本仓契约面。
"""

from pathlib import Path

from .base import ROOT, load_yaml

SKILLS_DIR = ROOT / "skills"
PRODUCES = ("report", "code", "none")
TARGETS = ("artifacts", "reports", "project", "repo", "knowledge")
ARTIFACT_WIRING = "tools/artifacts.py"


def _frontmatter(path):
    """取首个 `---` 块并解析为 dict；无 frontmatter 返回 {}。"""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return {}
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end < 0:
        return {}
    return load_yaml_text(text[3:end])


def load_yaml_text(block):
    import yaml

    try:
        data = yaml.safe_load(block) or {}
    except Exception as exc:  # 结构错误由 frontmatter 相关检查负责，这里不重复报
        return {"__error__": str(exc)}
    return data if isinstance(data, dict) else {}


def _skill_files():
    return sorted(SKILLS_DIR.rglob("SKILL.md")) if SKILLS_DIR.is_dir() else []


def check_skill_artifacts(checker):
    files = _skill_files()
    declared = []
    undeclared = []

    for path in files:
        rel = path.parent.relative_to(ROOT).as_posix()
        meta = _frontmatter(path)
        if "__error__" in meta:
            continue

        produces = meta.get("produces")
        target = meta.get("artifact_target")

        if produces is None:
            undeclared.append(rel)
            continue

        declared.append(rel)

        if produces not in PRODUCES:
            checker.error(
                "skill-artifacts: %s produces=%r 非法（合法值 %s）"
                % (rel, produces, " / ".join(PRODUCES)))
            continue

        if produces == "report":
            if target is None:
                checker.error(
                    "skill-artifacts: %s 声明 produces=report 但缺 artifact_target" % rel)
                continue
            if target not in TARGETS:
                checker.error(
                    "skill-artifacts: %s artifact_target=%r 非法（合法值 %s）"
                    % (rel, target, " / ".join(TARGETS)))
                continue
            if target == "artifacts" and ARTIFACT_WIRING not in path.read_text(encoding="utf-8"):
                checker.error(
                    "skill-artifacts: %s 的产物落 artifacts/，但未引用 %s "
                    "——目录来源必须收口，不得自行拼路径" % (rel, ARTIFACT_WIRING))
            continue

        # code / none：不该有落点
        if target is not None:
            checker.error(
                "skill-artifacts: %s produces=%s 不应声明 artifact_target（实得 %r）"
                % (rel, produces, target))

    total = len(files)
    if undeclared:
        preview = ", ".join(undeclared[:5])
        more = "" if len(undeclared) <= 5 else " …"
        print("  [INFO] skill-artifacts: declared %d/%d, undeclared %d (%s%s)"
              % (len(declared), total, len(undeclared), preview, more))
    else:
        print("  [INFO] skill-artifacts: declared %d/%d" % (len(declared), total))
