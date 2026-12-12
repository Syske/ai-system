"""证据 schema v1：证据条目校验 + 聚合规则（纯函数、零依赖）。

「完成」必须可机器复核：一条 `pass` 要能指向命令或产物，`undetermined` 不等于
`pass`。本模块只做两件事，不碰磁盘、不读卡、不依赖 yaml：

  * `validate(item)` —— 逐项报问题（空列表 = 合法）。条目字段：
      - `method`：run | read | diff | manual（必填，枚举）
      - `verdict`：pass | fail | undetermined（必填，枚举；也容忍同义的 `status`，
        因为卡片 `acceptance_results` 历史上用 `status` 承载同一语义；`pending`
        按 `undetermined` 处理，绝不升格成 pass）
      - `command` / `command` 列表、`artifact` / `artifacts` / `artifact_paths`：
        证据载体——`pass` 至少要有一个
      - `exit_code`（容忍 `exitCode`）：声明时 `pass` ⇒ 0、`fail` ⇒ ≠ 0
      - `missing` / `gaps`：非空时 `verdict` 不得为 `pass`
  * `aggregate(items)` —— 汇总：全 pass 且无 missing ⇒ `pass`；任一 `fail` ⇒
    `fail`；否则（含空列表、undetermined、缺字段、非法条目）⇒ `undetermined`。

判定口径刻意保守：拿不准就是 `undetermined`，绝不当成 `pass`——「没证据」和
「证据说失败」是两件事，前者不能冒充通过。

零第三方依赖；供 `tools/checks/completion_evidence.py` 复用其中的路径/退出码
辅助函数，避免第二套判定口径。
"""

METHODS = ("run", "read", "diff", "manual")
VERDICTS = ("pass", "fail", "undetermined")

# 卡片 `acceptance_results` / `commands_run` 历史上用「过去式」status 承载同一语义；
# pending 表示尚未判定，按 undetermined 处理（绝不升格成 pass）。
STATUS_TO_VERDICT = {
    "pass": "pass",
    "passed": "pass",
    "fail": "fail",
    "failed": "fail",
    "undetermined": "undetermined",
    "pending": "undetermined",
}


def _text(value):
    """把字段值折成去空白字符串；None/布尔等一律返回空串（不做字符串化猜测）。"""
    if value is None or isinstance(value, bool):
        return ""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (int, float)):
        return str(value).strip()
    return ""


def _as_text_list(value):
    """字段值可能是字符串或字符串列表：统一成去空白、去空的字符串列表。"""
    if isinstance(value, str):
        text = value.strip()
        return [text] if text else []
    if isinstance(value, (list, tuple)):
        out = []
        for item in value:
            text = _text(item)
            if text:
                out.append(text)
        return out
    return []


def commands(item):
    """条目声明的命令（`command` 或 `commands`）。"""
    if not isinstance(item, dict):
        return []
    out = _as_text_list(item.get("command"))
    out.extend(_as_text_list(item.get("commands")))
    return out


def artifacts(item):
    """条目声明的产物路径（`artifact` / `artifacts` / `artifact_paths`）。"""
    if not isinstance(item, dict):
        return []
    out = []
    for key in ("artifact", "artifacts", "artifact_paths"):
        out.extend(_as_text_list(item.get(key)))
    return out


def verdict_of(item):
    """条目的判定：优先 `verdict`，放宽到同义的 `status`；都不是枚举值时为 None。"""
    if not isinstance(item, dict):
        return None
    for key in ("verdict", "status"):
        value = _text(item.get(key))
        if value in STATUS_TO_VERDICT:
            return STATUS_TO_VERDICT[value]
    return None


def exit_code_of(item):
    """条目声明的退出码；未声明或无法解析为整数时返回 None。"""
    if not isinstance(item, dict):
        return None
    for key in ("exit_code", "exitCode"):
        if key not in item:
            continue
        value = item.get(key)
        if isinstance(value, bool) or value is None:
            continue
        if isinstance(value, int):
            return value
        text = _text(value)
        try:
            return int(text, 10)
        except (TypeError, ValueError):
            continue
    return None


def missing_of(item):
    """条目声明的缺口（`missing` / `gaps`）：返回非空字符串列表。"""
    if not isinstance(item, dict):
        return []
    out = _as_text_list(item.get("missing"))
    out.extend(_as_text_list(item.get("gaps")))
    return out


def is_artifact_path(value):
    """`value` 是否在声明一个产物路径（而不是命令或散文）。

    判据刻意窄：含路径分隔符、不含空白（含空白按「命令行」处理）、不是 URL
    （`://`）、不以 `-` 开头（那是选项）。窄判据的代价是漏判，收益是不把散文
    和命令行误当产物去查存在性——漏判只让检查少报，不制造假警告。
    """
    text = _text(value)
    if not text or "://" in text:
        return False
    if any(ch.isspace() for ch in text):
        return False
    if text.startswith("-"):
        return False
    return "/" in text or "\\" in text


def evidence_text(item):
    """条目自带的证据文本（`evidence`）：字符串或列表折成一段可读文本。"""
    if not isinstance(item, dict):
        return ""
    value = item.get("evidence")
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (list, tuple)):
        return "；".join(x for x in (_text(v) for v in value) if x)
    return ""


def validate(item):
    """校验单条证据，返回问题列表（空列表 = 合法）。绝不抛异常。"""
    if not isinstance(item, dict):
        return ["证据条目必须是对象（dict），实际是 %s" % type(item).__name__]

    problems = []
    method = _text(item.get("method"))
    if method not in METHODS:
        problems.append(
            "method 必须属于 %s（实际: %r）" % ("|".join(METHODS), item.get("method"))
        )

    verdict = verdict_of(item)
    if verdict is None:
        problems.append(
            "verdict 必须属于 %s（实际: %r）"
            % ("|".join(VERDICTS), item.get("verdict", item.get("status")))
        )

    code = exit_code_of(item)
    if verdict == "pass":
        if not commands(item) and not artifacts(item):
            problems.append("verdict=pass 缺少证据：需要 command 或 artifact 路径")
        if code is not None and code != 0:
            problems.append(
                "verdict=pass 与 exit_code=%d 矛盾（pass 要求 exit_code=0）" % code
            )
        if missing_of(item):
            problems.append(
                "verdict=pass 但仍有 %d 项 missing 未消除（先消除缺口或降级为 undetermined）"
                % len(missing_of(item))
            )
    elif verdict == "fail":
        if code == 0:
            problems.append(
                "verdict=fail 与 exit_code=0 矛盾（fail 要求 exit_code≠0）"
            )
    return problems


def aggregate(items):
    """把一组证据汇总成一个判定（pass / fail / undetermined）。"""
    entries = list(items or [])
    if not entries:
        return "undetermined"
    # 「任一 fail ⇒ fail」优先：失败证据不会被其他通过项掩盖
    for item in entries:
        if verdict_of(item) == "fail":
            return "fail"
    for item in entries:
        if verdict_of(item) != "pass" or missing_of(item):
            return "undetermined"
    return "pass"