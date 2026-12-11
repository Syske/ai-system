#!/usr/bin/env python3
r"""运行时语言门禁（P45）——校验面向用户文本是否按系统语言输出。

启发式判定文本语言是否匹配 config/menu.yaml → locale（当前 zh → 简体中文）。
用于 Runtime Complete 阶段（见 templates/runtime/runtime-base.md「语言自检」步骤）：
AI 生成 Completion Report 后、呈现给用户前运行本工具。

四态判定（exit code）：PASS=0 / WARN=1 / FAIL=2 / SKIP=0。
- locale=zh：去掉代码块与双语标题白名单后，面向用户正文 CJK 占比
  ≥ 20% → PASS；< 10% → FAIL；之间 → WARN。
- 双语标题（`## 实现总结 / Implementation Summary`）与技术标识符不计分。
- 非散文文件（yaml/json/代码等按扩展名识别，或内容以 frontmatter/键值为主）
  → SKIP reason=non-prose-file；不做 CJK 判定。
- 非 zh locale → PASS + untested_locale=true（该 locale 无判定基线，不伪装成已判定）。

用法：
    python3 tools/language-gate.py <report-file> [--locale zh] [--list-suspicious] [--json]
    cat report.md | python3 tools/language-gate.py --stdin --json
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import text_metrics as tm  # noqa: E402

# 单一实现（t98）：CJK / 非散文口径统一由 tools/text_metrics.py 提供，避免多处副本分叉。
CJK_RE = tm.CJK_RE
ASCII_LETTER_RE = tm.ASCII_LETTER_RE
BILINGUAL_HEADING_RE = tm.BILINGUAL_HEADING_RE
SEPARATOR_RE = tm.SEPARATOR_RE
TOKEN_RE = tm.TOKEN_RE
KEY_VALUE_RE = tm.KEY_VALUE_RE
FRONTMATTER_FENCE = tm.FRONTMATTER_FENCE
MACHINE_EXTENSIONS = tm.MACHINE_EXTENSIONS
PROSE_EXTENSIONS = tm.PROSE_EXTENSIONS

ROOT = Path(__file__).resolve().parent.parent
THRESHOLD_PASS = tm.PASS_THRESHOLD  # CJK 占比 ≥ 20% → PASS
THRESHOLD_FAIL = tm.FAIL_THRESHOLD  # CJK 占比 < 10% → FAIL；之间 → WARN


def resolve_locale(override):
    """取系统语言唯一事实源：config/menu.yaml → locale（解析失败兜底 zh）。"""
    if override:
        return override
    try:
        import yaml
        menu = yaml.safe_load((ROOT / "config/menu.yaml").read_text(encoding="utf-8"))
        return (menu or {}).get("locale", "zh")
    except Exception:
        return "zh"


def strip_code_blocks(text):
    """移除围栏代码块与行内代码段；实现委托 text_metrics（单一来源）。"""
    return tm.strip_code_blocks(text)


def _strip_frontmatter(lines):
    """去掉 YAML frontmatter（若存在），返回正文行（委托 text_metrics）。"""
    return tm._strip_frontmatter(lines)


def _looks_like_machine_content(text):
    """内容级启发式：frontmatter/键值行占绝对多数 → 机器文件（委托 text_metrics）。"""
    return tm.is_non_prose_text(text)


def skip_reason(text, file_path=None):
    """返回非散文跳过原因（non-prose-file）；散文返回 None。委托 text_metrics。"""
    return tm.skip_reason(text, file_path)


def _suspicious_lines(text, locale):
    """疑似非系统语言的行（面向用户正文里英文为主、足够长、非标识符形态）。"""
    suspicious = []
    for raw in tm.strip_code_blocks(text).splitlines():
        line = raw.strip()
        if not line or SEPARATOR_RE.match(line) or BILINGUAL_HEADING_RE.match(line):
            continue
        cjk_cnt = len(CJK_RE.findall(line))
        letter_cnt = len(ASCII_LETTER_RE.findall(line))
        if locale == "zh" and cjk_cnt == 0 and letter_cnt > 24:
            stripped = TOKEN_RE.sub("", line).strip()
            if len(stripped) > 12:  # 去掉标识符后仍剩较长英文 → 疑似英文正文
                suspicious.append(line)
    return suspicious


def analyze(text, locale):
    """返回 (verdict, cjk_ratio, suspicious_lines)。CJK 计数与三态判定委托 text_metrics。"""
    ratio = tm.cjk_ratio(text)
    suspicious = _suspicious_lines(text, locale)
    if locale == "zh":
        return tm.classify(ratio, THRESHOLD_PASS, THRESHOLD_FAIL), ratio, suspicious
    # 非 zh locale 暂不判 FAIL（其他语言无约定），保守 PASS
    return "PASS", ratio, suspicious


def main(argv=None):
    ap = argparse.ArgumentParser(description="运行时语言门禁（P45）：校验面向用户文本语言")
    ap.add_argument("file", nargs="?", help="报告文件路径；缺省读 stdin")
    ap.add_argument("--stdin", action="store_true", help="从 stdin 读取文本")
    ap.add_argument("--locale", default=None, help="覆盖系统语言（默认读 config/menu.yaml）")
    ap.add_argument("--list-suspicious", action="store_true", help="列出疑似非系统语言的行")
    ap.add_argument("--json", action="store_true", help="输出单行机器 JSON 判定")
    args = ap.parse_args(argv)

    locale = resolve_locale(args.locale)
    if args.file:
        path = Path(args.file)
        text = path.read_text(encoding="utf-8")
        display_file = str(path)
    else:
        text = sys.stdin.read()
        display_file = "<stdin>"

    reason = skip_reason(text, args.file)
    if reason:
        verdict, ratio, suspicious = "SKIP", 0.0, []
    else:
        verdict, ratio, suspicious = analyze(text, locale)
    untested_locale = locale != "zh" and verdict != "SKIP"
    if untested_locale:
        verdict, ratio, suspicious = "PASS", ratio, suspicious
        reason = "untested-locale"

    if args.json:
        result = {
            "file": display_file,
            "locale": locale,
            "verdict": verdict,
            "cjk_ratio": round(ratio, 4),
            "suspicious_count": len(suspicious),
            "skipped": verdict == "SKIP",
            "reason": reason or "",
        }
        if untested_locale:
            result["untested_locale"] = True
        print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
    else:
        suffix = f" reason={reason}" if reason else ""
        print(f"language-gate: locale={locale} verdict={verdict} cjk_ratio={ratio:.2f}{suffix}")
        if untested_locale:
            print("  → 非 zh locale：无判定基线，untested_locale=true（不伪装成已判定）")
        elif verdict == "SKIP":
            print("  → 非散文文件，跳过 CJK 判定")
        elif verdict == "FAIL":
            print("  → 面向用户文本未按系统语言输出：请重写后再呈现（runtime-base 语言自检步骤）")
        elif verdict == "WARN":
            print("  → 语言混合，建议人工复核可疑行")
        if args.list_suspicious and not untested_locale and verdict != "SKIP":
            for ln in suspicious[:10]:
                print(f"  [suspicious] {ln[:100]}")
            if not suspicious:
                print("  [suspicious] (无)")
    return 0 if verdict in ("PASS", "SKIP") else (1 if verdict == "WARN" else 2)


if __name__ == "__main__":
    sys.exit(main())