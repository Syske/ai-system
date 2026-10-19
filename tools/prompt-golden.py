#!/usr/bin/env python3
r"""prompt-golden.py — 提示词 golden 基线：归一化比对 + 基线更新（P99）。

背景：提示词是「大量结构化文本」，子串断言抓不到整段丢失/重复/顺序错；
本工具把「回放答案 → 渲染提示词」的完整结果入库，任何变化都必须显式批准。

基线集（6 条高频命令/工作流）：
    scan / trace / propose        （命令）
    prepare / develop / code-review（工作流）

用法：
    python tools/prompt-golden.py            # 校验（默认）：有差异即失败，打印可读 diff
    python tools/prompt-golden.py --update   # 重写基线（必须与代码改动同一 commit，并在提交信息说明理由）
    python tools/prompt-golden.py --list     # 只列出基线与答案文件

归一化（只去易变项，不动形状）：AI System 根 / Workspace 根 / HOME → 占位符；
CRLF→LF；去掉首尾空白。空行与段落顺序属于被测形状，不压缩。

注意：基线以本机默认配置采集。若本机注册了外部扩展（`extensions/`），
「Bound Skills / Optional External Capabilities」段会进入提示词并改变基线 ——
那时先人工确认该段内容，再 `--update`。

判据：exit 0 = 全部一致；exit 1 = 有差异或基线缺失。
"""

import argparse
import difflib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

from cli.services.prompt_builder import PromptBuilder  # noqa: E402
from cli.utils.yaml import load_yaml  # noqa: E402

ANSWERS_DIR = ROOT / "cli" / "tests" / "fixtures" / "answers"
GOLDEN_DIR = ROOT / "cli" / "tests" / "golden" / "prompts"

CASES = ["scan", "trace", "propose", "prepare", "develop", "code-review"]


def normalize(text: str) -> str:
    """把机器相关路径换成占位符，其余保持原样（形状即被测对象）。"""

    out = text.replace("\r\n", "\n")
    # 先替换更长的前缀（ai-system 在 workspace 之内）
    out = out.replace(str(ROOT), "<AI_SYSTEM_ROOT>")
    out = out.replace(str(ROOT.parent), "<WORKSPACE_ROOT>")
    out = out.replace(str(Path.home()), "<HOME>")
    return out.rstrip("\n") + "\n"


def render(case: str, builder: PromptBuilder) -> str:
    """按回放答案渲染一条提示词（不含 --answers 的链部分，保持单一基线）。"""

    spec = load_yaml(ANSWERS_DIR / f"{case}.yaml")

    return normalize(builder.build(spec["workflow"], spec.get("context") or {}))


def main() -> int:

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--check", action="store_true",
        help="校验（默认行为；显式写法便于 CI 与文档对齐）",
    )
    parser.add_argument("--update", action="store_true", help="重写基线文件")

    parser.add_argument("--list", action="store_true", help="列出基线与答案文件")

    args = parser.parse_args()

    builder = PromptBuilder()

    if args.list:

        for case in CASES:

            golden = GOLDEN_DIR / f"{case}.txt"

            print(f"{case}\tanswers={ (ANSWERS_DIR / f'{case}.yaml').exists() }"
                  f"\tgolden={ golden.exists() }")

        return 0

    missing = [c for c in CASES if not (ANSWERS_DIR / f"{c}.yaml").exists()]

    if missing:

        print(f"FAIL: 缺少回放答案文件: {', '.join(missing)}")

        return 1

    changed = []

    for case in CASES:

        want = render(case, builder)

        golden = GOLDEN_DIR / f"{case}.txt"

        if args.update:

            golden.parent.mkdir(parents=True, exist_ok=True)

            golden.write_text(want, encoding="utf-8")

            print(f"updated  {golden.relative_to(ROOT)}")

            continue

        if not golden.exists():

            print(f"MISSING  {golden.relative_to(ROOT)}（用 --update 生成）")

            changed.append(case)

            continue

        got = golden.read_text(encoding="utf-8").replace("\r\n", "\n")

        if got != want:

            changed.append(case)

            diff = difflib.unified_diff(
                got.splitlines(), want.splitlines(),
                fromfile=f"golden/{case}.txt", tofile=f"rendered/{case}.txt",
                lineterm="", n=2,
            )

            print(f"DIFF  {case}")

            for line in list(diff)[:60]:

                print("  " + line)

    if args.update:

        return 0

    if changed:

        print(f"\nFAIL: {len(changed)}/{len(CASES)} 条基线不一致 —— "
              f"确认变化符合预期后再运行 python tools/prompt-golden.py --update")

        return 1

    print(f"OK: {len(CASES)}/{len(CASES)} 条提示词基线与当前渲染一致")

    return 0


if __name__ == "__main__":

    sys.exit(main())