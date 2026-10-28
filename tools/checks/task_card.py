r"""Task Card 适用性判定（③ impl-b，task governance）。

## 判定模型（冻结，2026-10-01）

```text
Task Card
 ├─ Code Work            ← 「完成定义（Code Work 轴）」
 │   ├─ [x] ...
 │   └─ [ ] ...          ← 存在未完成项 → eligible
 │
 └─ External Work        ← 「外部动作（External Work 轴）」
     ├─ [x] ...
     └─ [ ] ...          ← **不影响** eligibility
```

> **Develop eligible = 存在未完成的 Code Work。**
> 而不是「有未勾选项 → develop」。

| Code Work | External Work | Develop |
|---|---|---|
| 未完成 | 无 | ✅ eligible |
| 未完成 | 未完成 | ✅ eligible |
| **已完成** | **未完成** | ❌ not eligible |
| 已完成 | 已完成 | ❌ not eligible |

## 边界（本模块刻意不做的事）

| 不做 | 原因 |
|---|---|
| **不识别任何关键词** | 不解析 Apollo/Nacos/上线/联调等词。③ 只读审查已证明关键词黑名单是错误抽象（19/20 例外动作卡片带代码类型章节）。判定**只依据 section 边界** |
| **不重新解析自然语言** | 轴由结构化标记（`（**Code Work 轴**）`）识别，不靠理解 `完成定义` 三个字的语义 |
| **不修改历史 Task Card** | 历史卡片无轴标记 → 返回 `undetermined`，**不自动补结构** |
| **不做 baseline 对账** | 「有没有代码工作」与「这份代码工作是否仍然有效」是两个问题；对账属 develop 的前置检查（③ impl-c），不在此 |

## 三态结果

| 结果 | 含义 |
|---|---|
| `eligible` | 存在未完成的 Code Work |
| `not_eligible` | Code Work 全部完成（无论 External Work 状态） |
| `undetermined` | 卡片无 Code Work 轴标记 —— **历史卡片**，不做自动判定 |

> `undetermined` 是**诚实的第三态**：把历史卡片静默判成 `not_eligible`
> 会让它们永久无法进入 develop；静默判成 `eligible` 则会重演 78/80 的误判。
> 两者都是错的，所以显式不判。

## 归类

**task governance**，不是 Gate Runtime。本模块不定义 develop 的执行语义，
只回答「这张卡是否具备 develop 资格」。调用方（workflow / 人）据此决策。
"""
import re

# ── 结构化标记（唯一事实来源）────────────────────────────────────────────
# 轴由**轴标签**识别，与字段名解耦：`任何字段名（**Code Work 轴**）：`
# 即为 Code Work 轴。这样重命名字段不会让判定失效，而判定也不依赖
# 「完成定义」三个字的语义（边界 2：不重新解析自然语言）。
CODE_WORK_MARK = "**完成定义**（**Code Work 轴**）"
EXTERNAL_MARK = "**外部动作**（**External Work 轴**）"

AXIS_FIELD = re.compile(
    r"^\*\*[^*\n]+\*\*（\*\*(?P<axis>Code Work|External Work) 轴\*\*）[：:]",
    re.M)

ELIGIBLE = "eligible"
NOT_ELIGIBLE = "not_eligible"
UNDETERMINED = "undetermined"

_ITEM = re.compile(r"^\s*-\s*\[( |x|X)\]", re.M)  # noqa: F841


def _axis_section(text, axis):
    """取某个轴小节的正文；轴不存在返回 None。

    边界 = 该轴字段行之后，到下一个字段行 / 标题 / **另一个轴字段**为止。
    纯结构：只看轴标签位置，不理解字段语义。
    """
    m = None
    for cand in AXIS_FIELD.finditer(text):
        if cand.group("axis") == axis:
            m = cand
            break
    if m is None:
        return None
    body = text[m.end():]
    nl = body.find("\n")
    body = body[nl:] if nl >= 0 else ""
    end = len(body)
    for stop in _stops(text):
        j = body.find(stop)
        if 0 <= j < end:
            end = j
    return body[:end]


def _stops(text):
    r"""终止边界：其它 `**字段**:` 行、Markdown 标题、以及**另一个轴字段**。

    另一个轴字段必须显式加入：形如 `**外部动作**（**External Work 轴**）：`
    的行有两个 `**` 组且中间有括号，**不会**被 `^\*\*[^*\n]+\*\*[：:]` 匹配到。
    若漏了它，External 的未完成项会泄漏进 Code Work
    （首版正因此把「Code 已完成 / External 未完成」误判为 eligible）。
    """
    stops = re.findall(r"^\*\*[^*\n]+\*\*[：:]", text, re.M)
    stops += re.findall(r"^#{1,6}\s", text, re.M)
    stops += [m.group(0) for m in AXIS_FIELD.finditer(text)]
    return stops


def _pending(body):
    """未完成项的原始行（`[ ]`）。`[x]`/`[X]` 不计入。"""
    if body is None:
        return []
    return [ln for ln in body.splitlines() if re.match(r"^\s*-\s*\[ \]", ln)]


def _done(body):
    if body is None:
        return 0
    return len([ln for ln in body.splitlines() if re.match(r"^\s*-\s*\[[xX]\]", ln)])


def classify(text):
    """判定一张 Task Card 是否具备 develop 资格。

    返回 dict：`eligibility` / `reason` / `code_work` / `external_work`
    """
    stops = _stops(text)
    code = _axis_section(text, "Code Work")
    ext = _axis_section(text, "External Work")

    cw = {"pending": len(_pending(code)), "done": _done(code),
          "present": code is not None}
    ew = {"pending": len(_pending(ext)), "done": _done(ext),
          "present": ext is not None}

    if code is None:
        return {
            "eligibility": UNDETERMINED,
            "reason": "卡片无 Code Work 轴标记 —— 历史卡片，不做自动判定",
            "code_work": cw, "external_work": ew,
        }
    if cw["pending"] > 0:
        return {
            "eligibility": ELIGIBLE,
            "reason": f"存在 {cw['pending']} 项未完成的 Code Work",
            "code_work": cw, "external_work": ew,
        }
    return {
        "eligibility": NOT_ELIGIBLE,
        "reason": ("Code Work 已全部完成（External Work "
                   f"未完成 {ew['pending']} 项，不影响 develop 资格）"),
        "code_work": cw, "external_work": ew,
    }


def classify_file(path):
    from pathlib import Path
    return classify(Path(path).read_text(encoding="utf-8"))

# ════════════════════════════════════════════════════════════════════════
# 起点提交（branch point）记录校验（③ impl-c）
# ════════════════════════════════════════════════════════════════════════
#
# 「起点提交」= 本任务分叉出去的基线点，用于日后机械完成 baseline 对账
# （「这份代码工作是否仍然有效」）。
#
# 刻意**不叫「基线」**：该词在既有卡片中已被三义复用 ——
#   ① `### 基线清单（引用，不逐项展开）`      质量检查清单（治理）
#   ② `单测与基线一致`                       测试对比口径
#   ③ `**Date**: 2026-09-04（基线 9e29c9c1）`  **评审时点的 HEAD**
#   ④ proposal 头部 `**基线**: master @ …`     分叉点
# 实测：卡片级含 SHA 的有 80 张，**其中 0 张是分叉点**（全部是 ③）。
# 同名不同义使机械对账不可能。

BASELINE_MARK = "**起点提交（branch point）**"
BASELINE_OK = "recorded"
BASELINE_MISSING = "missing"
BASELINE_MALFORMED = "malformed"

_SHA40 = re.compile(r"^[0-9a-f]{40}$")
# 非 SHA 的替代写法 —— 尤其「当前 HEAD」，它冒充起点会使对账失效
_NOT_A_SHA = re.compile(r"HEAD|head|latest|current|最新|当前|master|main|分支名",
                        re.I)

# 注意：键名必须与 out 的键一致（recorded_at），否则 out.get() 恒为 None
# -> 任何记录都被判「缺要素」。首版即踩此坑。
_REQUIRED = ("repository", "ref", "commit", "recorded_at")


def _baseline_field(text, key):
    # 只用水平空白 [ \t] —— `\s` 会匹配换行，使 `[：:]` 后的空白能跨行，
    # 于是 `(.*?)` 把**下一行**当成了本字段的值
    #（`- repository: ` -> '- ref: master'，首版即踩此坑）。
    m = re.search(r"^[ \t]*-[ \t]*" + re.escape(key) + r"[ \t]*[：:][^\S\n]*([^\n]*?)[ \t]*$",
                  text, re.M)
    return m.group(1).strip() if m else ""


def _strip_md(s):
    """去掉行内代码标记与强调，得到裸值。"""
    return s.replace("`", "").replace("**", "").strip()


def baseline(text):
    """校验起点提交记录。

    返回 `{status, reason, repository, ref, commit, recorded_at, change, branch}`。

    `status` 三态：

    | 值          | 含义                                   |
    |-------------|----------------------------------------|
    | `recorded`  | 五项要素齐备且 commit 为完整 40 位 SHA   |
    | `missing`   | 无该字段，或显式写 `未记录`              |
    | `malformed` | 字段在但不合规（SHA 非 40 位 / 缺项 / 用 HEAD 冒充） |
    """
    empty = {"status": BASELINE_MISSING,
             "reason": "无起点提交记录",
             "repository": "", "ref": "", "commit": "",
             "recorded_at": "", "change": "", "branch": ""}
    i = text.find(BASELINE_MARK)
    if i < 0:
        return empty
    body = text[i + len(BASELINE_MARK):]
    nl = body.find("\n")
    body = body[nl:] if nl >= 0 else ""
    # 边界：下一个 `**字段**:` 行 / 标题 / 轴字段
    end = len(body)
    for stop in _stops(text):
        j = body.find(stop)
        if 0 <= j < end:
            end = j
    body = body[:end]

    out = {"repository": _strip_md(_baseline_field(body, "repository")),
           "ref": _strip_md(_baseline_field(body, "ref")),
           "commit": _strip_md(_baseline_field(body, "commit")),
           "recorded_at": _strip_md(_baseline_field(body, "记录时间"))}
    own = _baseline_field(body, "归属")
    m = re.search(r"change\s+(\S+)", own)
    out["change"] = m.group(1) if m else ""
    m = re.search(r"branch\s+(\S+)", own)
    out["branch"] = m.group(1) if m else ""

    # 显式「未记录」—— 保留事实，不伪造。
    # 但若同时填了合规 SHA，则记录**自相矛盾**：声称未记录却又给出了起点。
    # 这属于 malformed（记录不可信），而不是 missing（真的没有）。
    if re.search(r"未记录", body):
        if _SHA40.match(out["commit"]):
            return dict(out, status=BASELINE_MALFORMED,
                        reason="状态标记「未记录」却填了 commit —— 自相矛盾，"
                               "记录不可信")
        return dict(out, status=BASELINE_MISSING,
                    reason="显式标记为未记录（保留事实，不伪造）")

    missing = [k for k in _REQUIRED if not out.get(k)]
    if missing:
        return dict(out, status=BASELINE_MALFORMED,
                    reason=f"缺要素：{', '.join(missing)}")

    if not _SHA40.match(out["commit"]):
        if _NOT_A_SHA.search(out["commit"]):
            return dict(out, status=BASELINE_MALFORMED,
                        reason=f"commit 为「{out['commit']}」而非 SHA —— "
                               f"当前 HEAD 是验证点，不是起点，不得冒充")
        return dict(out, status=BASELINE_MALFORMED,
                    reason=f"commit 非完整 40 位 SHA：{out['commit']}")

    if not (out["change"] and out["branch"]):
        return dict(out, status=BASELINE_MALFORMED,
                    reason="归属不完整（需 change 与 branch）")

    return dict(out, status=BASELINE_OK, reason="起点提交记录完整")


# ── 任务项 ID 契约检查（ids 旁路，P109 S4 / Task Item Contract v0.13 Approved）──
#
# 只读、WARN 级诊断；不接 check.py 硬门禁、不进 P79 Registry、不改退出码契约。
# 规则 SSOT：templates/prompts/tasks-template.md 冻结块（P109 附录 A / SPEC v0.13）。
#
# 扫描面 = checkbox 候选行（`- [ ]` / `- [x]`；`[X]` 历史变体计入候选但不满足
# L2 规范形）。散文 / 示例 / 引用中的 ID token 不在扫描面（v0.13 §5 排除规则）。
# 疑似畸形 = ID-like token（半/全角括号、大小写不限、数字串无位数上限）但 L1
# 语法非法——判定完全服从 L1，不以位数上限代替合法性判断。
#
# 「报告引用悬空」检查（已知项级引用 → 存在的任务项）未在本段实现：需要先
# 盘点完成报告的引用分布，另行评估（P109 §10.3 同款留白，Evolution Principle）。

ITEM_STATES = ("conforming", "nonconforming", "suspect-malformed",
               "unnumbered", "no-items")

_ID_NUM = r"(?:0[1-9]|[1-9]\d+)"
_ID_LEGAL = re.compile(r"\(C-(?:0[1-9]|[1-9]\d+)\)")
_ID_TOKEN = re.compile(r"[(（][cC]-\d+[)）]")
_CANDIDATE = re.compile(r"^\s*-\s*\[(?: |x|X)\]")
_DEF_LINE = re.compile(
    r"^\s*-\s*\[(?: |x)\] .*\(C-(?:0[1-9]|[1-9]\d+)\) "
    r"\[(implementation|verification|external-action|approval)\]\s*$")


def ids_check(text):
    """任务项 ID 契约检查（单卡，纯读）。

    返回 `{state, warnings, defects}`：

    | 键 | 含义 |
    |---|---|
    | `state` | ITEM_STATES 五态之一（判定优先级：先「有无合法 ID」后「完整性」，SPEC v0.13 §A.5） |
    | `warnings` | 人类可读诊断（`行号: 原因 —— 行摘录`）；**仅 suspect-malformed / nonconforming 产生**，历史卡零告警（V4） |
    | `defects` | 机器可读缺陷（`{line_no, reason, line}`），与 warnings 一一对应 |
    """
    lines = text.splitlines()
    cands = [(i + 1, ln) for i, ln in enumerate(lines) if _CANDIDATE.match(ln)]
    if not cands:
        return {"state": "no-items", "warnings": [], "defects": []}

    legal = [(n, ln) for n, ln in cands if _ID_LEGAL.search(ln)]
    if not legal:
        suspects = [(n, ln) for n, ln in cands if _ID_TOKEN.search(ln)]
        if suspects:
            warnings = ["%d: 疑似任务项 ID（L1 语法非法）—— %s"
                        % (n, ln.strip()[:80]) for n, ln in suspects]
            defects = [{"line_no": n,
                        "reason": "ID 语法非法（疑似编号尝试）",
                        "line": ln.strip()} for n, ln in suspects]
            return {"state": "suspect-malformed",
                    "warnings": warnings, "defects": defects}
        return {"state": "unnumbered", "warnings": [], "defects": []}

    # 存在合法 ID：全部候选行逐行 L2 完整性判定（畸形 ID 行本身即 L2 违规行）
    defects = []
    for n, ln in cands:
        if _DEF_LINE.match(ln):
            continue
        if re.match(r"^\s*-\s*\[X\]", ln):
            reason = "状态标记历史变体 [X]（规范形为小写 [x]）"
        elif _ID_LEGAL.search(ln):
            reason = "缺类型标注或行尾结构不完整"
        elif _ID_TOKEN.search(ln):
            reason = "ID 语法非法（L1）"
        else:
            reason = "缺 ID 标注"
        defects.append({"line_no": n, "reason": reason, "line": ln.strip()})

    id_map = {}
    for n, ln in legal:
        i = re.search(r"\(C-(\d+)\)", ln).group(1)
        id_map.setdefault(i, []).append(n)
    for i, ns in sorted(id_map.items()):
        if len(ns) > 1:
            defects.append({"line_no": ns[0],
                            "reason": "ID 重复（出现 %d 次：行 %s）" % (len(ns), ns),
                            "line": "(C-%s)" % i})

    if defects:
        warnings = ["%d: %s —— %s" % (d["line_no"], d["reason"], d["line"][:80])
                    for d in defects]
        return {"state": "nonconforming", "warnings": warnings, "defects": defects}
    return {"state": "conforming", "warnings": [], "defects": []}


def main(argv=None):
    """`--check-ids`：在册任务卡只读诊断（P109 S4）。

    WARN-only 契约：诊断写 stdout；**退出码恒 0**——不接硬门禁、不改既有
    退出码语义、不进 P79 Registry。历史未编号卡零告警（仅汇总行）。
    """
    import argparse
    from pathlib import Path
    ap = argparse.ArgumentParser(
        prog="task_card.py --check-ids",
        description="Task Card 任务项 ID 契约检查（只读、WARN-only、退出码恒 0）")
    ap.add_argument("--check-ids", action="store_true",
                    help="扫描 workspaces 下在册任务卡并输出 ID 契约诊断")
    ap.add_argument("--repo-root", default=None,
                    help="ai-system 根目录（默认按本文件位置推导）")
    args = ap.parse_args(argv)
    if not args.check_ids:
        ap.print_help()
        return 0
    root = Path(args.repo_root) if args.repo_root \
        else Path(__file__).resolve().parents[2]
    ws = root.parent / "workspaces"
    cards = sorted(ws.glob("*/openspec/changes/*/tasks/cards/*.md"))
    counts = {s: 0 for s in ITEM_STATES}
    for p in cards:
        rel = p.relative_to(ws).as_posix()
        r = ids_check(p.read_text(encoding="utf-8", errors="replace"))
        counts[r["state"]] += 1
        for w in r["warnings"]:
            print("WARN %s | %s" % (rel, w))
    print("汇总：在册卡 %d 张 = 合规 %d + 规范错误 %d + 疑似畸形 %d + "
          "历史未编号 %d + 零 checkbox %d"
          % (len(cards), counts["conforming"], counts["nonconforming"],
             counts["suspect-malformed"], counts["unnumbered"],
             counts["no-items"]))
    print("历史未编号卡 %d 张（不启用项级寻址）" % counts["unnumbered"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
