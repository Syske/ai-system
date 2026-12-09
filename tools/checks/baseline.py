#!/usr/bin/env python3
"""基线 / 棘轮（ratchet）纯函数库（t45 / check.py 只拦「新增」）。

职责（全部为无副作用纯函数，供 tools/check.py 与 tools/checks/__init__.py 接线）：
  * fingerprint(finding)          —— finding 的稳定指纹（rule + 文件 + 行 + 规范化 message）
  * normalize_message(text, roots) —— 去掉时间戳/绝对路径与易变空白，保证跨机稳定
  * extract_file(text, roots)     —— 从自由文本 message 中尽力抽出仓库相对文件路径
  * partition(findings, baseline) —— 把 findings 分为 (新增, 已知) 两组
  * filter_findings(findings, changed_files) —— 只保留落在变更文件（或无法定位）的 finding
  * load_baseline(path) / save_baseline(path, findings) —— 基线读写（YAML/JSON 自适应）

设计取舍：
  * 指纹**不含时间戳、绝对路径**，也不会因换机器/换工作区根而变；message 的规范化
    只折叠空白、替换时间戳与已知根路径，不改语义文本（计数数字保留，见下）。
  * 现有 checker 产出的只是自由字符串（warning/error message），没有结构化 file/line；
    因此本模块用 extract_file 尽力从 message 里抽文件路径，抽不到则 file=None。
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

# 指纹版本：改变规范化口径时同步 +1，避免旧基线误配
FINGERPRINT_VERSION = 1
_HEX_LEN = 16

# 时间戳 / 日期（报告与日志名里常见），规范化为占位，避免同一问题每天指纹不同
_TS_PATTERNS = [
    re.compile(r"\d{8}-\d{6}"),            # 20261209-193120
    re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}"),  # ISO 时间
    re.compile(r"\d{4}-\d{2}-\d{2}"),      # 日期
]
# 路径令牌：用于从 message 里抽文件；只认常见源码/文档后缀，降低误抽
_FILE_RE = re.compile(
    r"(?:\./)?(?:[\w.@+-]+/)*[\w.@+-]+\.(?:md|py|ya?ml|json|txt|sh|toml|cfg|ini|java|go)"
)


def normalize_message(text, roots=None):
    """规范化 message：折叠空白、替换时间戳与已知根路径（去掉绝对路径与时钟噪声）。"""
    s = str(text or "")
    for pat in _TS_PATTERNS:
        s = pat.sub("<ts>", s)
    for root in roots or ():
        if not root:
            continue
        r = str(root).rstrip("/")
        if r:
            s = s.replace(r + "/", "").replace(r, "")
    # 兜底：把仍残留的家目录/临时绝对路径前缀替换成 <path>
    s = re.sub(r"/(?:home|Users|tmp|var/folders)/[^\s'\"()]+", "<path>", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def extract_file(text, roots=None):
    """尽力从 message 中抽出仓库相对文件路径；抽不到返回 None。"""
    m = _FILE_RE.search(str(text or ""))
    if not m:
        return None
    raw = m.group(0).replace("\\", "/")
    if raw.startswith("./"):
        raw = raw[2:]
    for root in roots or ():
        if not root:
            continue
        r = str(root).rstrip("/")
        for cand in (r, r.lstrip("/")):
            if raw == cand:
                raw = ""
                break
            if raw.startswith(cand + "/"):
                raw = raw[len(cand) + 1:]
                break
    return raw


def make_finding(rule, level, message, file=None, line=None, roots=None):
    """构造统一 finding 字典（供 check.py 收集；纯数据）。"""
    return {
        "rule": str(rule),
        "level": "error" if level == "error" else "warning",
        "message": str(message),
        "file": file if file is not None else extract_file(message, roots),
        "line": line,
    }


def fingerprint(finding, roots=None):
    """finding → 稳定指纹（sha256 前 16 hex）。只依赖 rule/file/line/规范化 message。"""
    message = finding.get("message", "")
    payload = {
        "v": FINGERPRINT_VERSION,
        "rule": str(finding.get("rule", "")),
        "file": str(finding.get("file") or ""),
        "line": finding.get("line"),
        "message": normalize_message(message, roots),
    }
    blob = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:_HEX_LEN]


def _baseline_fingerprints(baseline):
    """把多种基线表示统一成指纹集合。"""
    if not baseline:
        return set()
    if isinstance(baseline, dict):
        items = baseline.get("fingerprints", [])
    else:
        items = baseline
    out = set()
    for it in items:
        if isinstance(it, str):
            out.add(it)
        elif isinstance(it, dict):
            if it.get("fingerprint"):
                out.add(it["fingerprint"])
            elif it.get("fp"):
                out.add(it["fp"])
    return out


def partition(findings, baseline, roots=None):
    """把 findings 分为 (新增, 已知) 两组；已知 = 指纹命中基线。顺序保持。"""
    known_fps = _baseline_fingerprints(baseline)
    new, known = [], []
    for f in findings:
        if fingerprint(f, roots) in known_fps:
            known.append(f)
        else:
            new.append(f)
    return new, known


def filter_findings(findings, changed_files):
    """只保留落在 changed_files（仓库相对）的 finding；file 无法定位（None）时保守保留。"""
    if changed_files is None:
        return list(findings)
    changed = {str(p).replace("\\", "/") for p in changed_files}
    out = []
    for f in findings:
        path = f.get("file")
        if path is None or str(path).replace("\\", "/") in changed:
            out.append(f)
    return out


def load_baseline(path):
    """读取基线文件，返回 {"fingerprints": set, "raw": obj}。YAML/JSON 自适应。"""
    p = Path(path)
    text = p.read_text(encoding="utf-8")
    obj = None
    if p.suffix.lower() == ".json":
        obj = json.loads(text)
    else:
        try:
            import yaml
            obj = yaml.safe_load(text)
        except Exception:
            obj = json.loads(text)
    if obj is None:
        obj = {}
    return {"fingerprints": _baseline_fingerprints(obj), "raw": obj}


def save_baseline(path, findings, roots=None):
    """把 findings 的指纹快照写入基线文件（.yaml/.yml → YAML，否则 JSON）。返回条数。"""
    records = []
    seen = set()
    for f in findings:
        fp = fingerprint(f, roots)
        if fp in seen:
            continue
        seen.add(fp)
        records.append({
            "fingerprint": fp,
            "rule": f.get("rule", ""),
            "file": f.get("file") or "",
            "line": f.get("line"),
            "message": normalize_message(f.get("message", ""), roots),
        })
    data = {"version": FINGERPRINT_VERSION, "count": len(records), "fingerprints": records}
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.suffix.lower() in (".yaml", ".yml"):
        try:
            import yaml
            text = yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=1000)
        except Exception:
            text = json.dumps(data, ensure_ascii=False, indent=2)
    else:
        text = json.dumps(data, ensure_ascii=False, indent=2)
    p.write_text(text, encoding="utf-8")
    return len(records)
