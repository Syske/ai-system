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