#!/usr/bin/env python3
"""Gate Template Interpreter V1（附七，frozen 2026-09-30）。

把 Registry 的 `cmd` 模板求值为 **argv 数组**。纯函数，不产生任何副作用。

    template + inputs + options  ->  argv[]

## 职责边界（冻结，最重要）

**只负责「模板 → argv」。** 以下一概不做：

| 不做 | 归属 |
|---|---|
| 启动进程 | Runner |
| 检查文件 / 目录是否存在 | Gate（由 Gate 自报 `stage=input`） |
| 判断 Gate 是否 enabled | Registry + Runner |
| 判断 `supports_json` | Registry |
| 读取 Result | Runner |
| 推导 outcome | Gate |
| 判断 block / continue | execution_policy + Runner |

因此 `{src}` 指向**不存在**的目录时，本模块**仍应正常产出 argv** ——
「目录不存在」是 Gate 的 `stage=input` 事实，不是解释器的错误。

## 冻结的 V1 语法

| 语法 | 语义 |
|---|---|
| `{name}` | 必填位置参数占位符，取值来自 `inputs` |
| `[--flag]` | 可选参数片段，由 `options` 决定展开或干净移除 |

**仅认下列名称**（V1 冻结集合）：

- 占位符：`src` · `repo` · `checkstyle_java` · `checkstyle_jar`
- 可选片段：`--skip` ← `options.skip` · `--check-commit` ← `options.check_commit`

**不猜测其他 `{xxx}` / `[xxx]` 语义**（规则 T1）。
**未识别的占位符必须失败**，不得原样执行（规则 T2）——
`{srcc}` 若被当字面量，命令会带着一个诡异参数执行，产生无法解释的结果。

**不做 shell 解释**（规则 T6）：产出 argv 数组，直接 `shell=False` 交给进程。
这同时保证了**值中的空格不会被拆成多个参数** —— 因为只有*模板*被分词，
替换进去的*值*整体留在同一个 argv 元素内。
"""
import re

# ---- V1 冻结语法集合（附七 §0 穷举 Registry 实际用法所得）----

PLACEHOLDERS = ("src", "repo", "checkstyle_java", "checkstyle_jar")

# 可选片段 -> request.options 中的键（附七 §3 裁定：由 options 显式控制）
OPTIONAL_FLAGS = {
    "--skip": "skip",
    "--check-commit": "check_commit",
}

_PH = re.compile(r"\{([^{}]*)\}")
_OPT = re.compile(r"\[([^\[\]]*)\]")


class TemplateSyntaxError(ValueError):
    """E2 template-invalid：语法非法、未知占位符、未知可选片段、括号未闭合。"""


class MissingInputError(ValueError):
    """E3 input-missing：模板用到的必填占位符在 inputs 中缺失。"""


def validate_syntax(template):
    """语法校验 —— **对全部 Registry Gate 适用**（含 disabled）。

    只判语法，不求值：故 disabled 的 checkstyle-gate 也必须能通过本函数。
    """
    if not isinstance(template, str) or not template.strip():
        raise TemplateSyntaxError("模板为空")

    if template.count("{") != template.count("}"):
        raise TemplateSyntaxError(f"占位符括号未闭合: {template!r}")
    if template.count("[") != template.count("]"):
        raise TemplateSyntaxError(f"可选片段括号未闭合: {template!r}")

    for name in _PH.findall(template):
        if name not in PLACEHOLDERS:
            raise TemplateSyntaxError(
                f"未知占位符 {{{name}}}；V1 只认 {list(PLACEHOLDERS)}（不猜测其他语义）")

    for frag in _OPT.findall(template):
        if frag not in OPTIONAL_FLAGS:
            raise TemplateSyntaxError(
                f"未知可选片段 [{frag}]；V1 只认 {sorted(OPTIONAL_FLAGS)}")

    # 可选片段必须是**独立 token**，不得嵌在更大 token 内
    for tok in template.split():
        if "[" in tok and tok not in (f"[{f}]" for f in OPTIONAL_FLAGS):
            raise TemplateSyntaxError(f"可选片段必须独立成 token，非法: {tok!r}")


def evaluate(template, inputs, options=None):
    """模板 + inputs + options -> argv[]（纯函数）。

    - 先语法校验（全部 gate 适用）
    - 再按 token 分词；可选片段按 options 决定保留或**干净移除**
      （移除后不留空 token —— 因为是按 token 丢弃，不做字符串切割）
    - 最后做 **token 内子串替换**，支持 `{repo}/checkstyle.xml` 这类
      占位符与后缀同处一个 token 的情形（规则 T5）
    """
    validate_syntax(template)

    options = options or {}
    inputs = inputs or {}

    argv = []
    for tok in template.split():
        m = _OPT.fullmatch(tok)
        if m:
            # 可选片段：仅当对应 option 显式为真才展开（附七 §3）
            if not options.get(OPTIONAL_FLAGS[m.group(1)], False):
                continue
            argv.append(m.group(1))
            continue
        argv.append(tok)

    needed = {n for n in _PH.findall(template)}
    missing = sorted(n for n in needed if inputs.get(n) in (None, ""))
    if missing:
        raise MissingInputError(f"缺少必需 inputs: {missing}（模板: {template!r}）")

    # token 内子串替换：{repo}/checkstyle.xml -> /abs/repo/checkstyle.xml
    return [_PH.sub(lambda m: str(inputs[m.group(1)]), tok) for tok in argv]


def syntax_ok(template):
    """便捷判定：语法是否通过（不抛异常）。供 Registry 校验工具使用。"""
    try:
        validate_syntax(template)
        return True
    except TemplateSyntaxError:
        return False
