#!/usr/bin/env python3
"""P115-P2：AIC 统一机器调用入口。

只接受 capability registry 中登记为 available 的能力；参数不足、ID 未知、
状态不可调用时一律在 spawn 前拒绝，并输出非成功的 machine envelope。

不落盘事件、不写 run 日志、不修改任务状态。底层仍调用 machine_calls，
不重新实现 gate-runner / contract-eval 的判定语义。
"""

import argparse
import json
import re
import sys
from pathlib import Path

AI_ROOT = Path(__file__).resolve().parents[1]
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))

from cli.services import capability_registry as registry  # noqa: E402
from cli.services import machine_calls  # noqa: E402

_STATUS_BY_CLASSIFICATION = {
    "passed": "completed",
    "blocked": "not-satisfied",
    "runner-error": "execution-failed",
    "spawn-failed": "execution-failed",
    "unparseable-output": "execution-failed",
    "rejected-pre-spawn": "rejected",
    "eval-completed": "completed",
    "eval-not-satisfied": "not-satisfied",
    "eval-undetermined": "undetermined",
    "eval-evidence-missing": "undetermined",
    "eval-evidence-corrupt": "execution-failed",
    "eval-evidence-mismatch": "execution-failed",
    "eval-evidence-ambiguous": "execution-failed",
    "artifact-found": "completed",
    "artifact-not-applicable": "completed",
    "no-artifact-produced": "not-satisfied",
    "no-required-section": "not-satisfied",
    "artifact-unreadable": "undetermined",
    "no-change-produced": "not-satisfied",
    "skill-unknown": "rejected",
    "missing-artifact-path": "rejected",
    "missing-workdir": "rejected",
}
_EXIT_BY_STATUS = {
    "completed": 0,
    "not-satisfied": 1,
    "undetermined": 1,
    "rejected": 2,
    "execution-failed": 2,
}


def _envelope(capability, status, classification, result=None, diagnostics=None,
              evidence_ref=None):
    result = result or {}
    return {
        "capability": capability,
        "status": status,
        "classification": classification,
        "exit_code": result.get("exit_code"),
        "certainty": "machine",
        "evidence_ref": evidence_ref,
        "result": result.get("parsed") or result.get("audit"),
        "diagnostics": diagnostics or result.get("diagnostics") or {},
    }


def _reject(capability, classification, diagnostics):
    return _envelope(capability, "rejected", classification, diagnostics=diagnostics)


def _artifact_text(path):
    """读产物文本：目录则拼接其下所有文件；任一读失败返回 (None, exc)。"""
    paths = sorted(p for p in path.rglob("*") if p.is_file()) if path.is_dir() else [path]
    chunks = []
    for child in paths:
        try:
            chunks.append(child.read_text(encoding="utf-8"))
        except (OSError, UnicodeError) as exc:
            return None, exc
    return "\n".join(chunks), None


def _contains_heading(text, heading):
    target = heading.strip().lstrip("#").strip()
    if not target:
        return False
    for line in text.splitlines():
        match = re.match(r"^\s{0,3}#{1,6}\s+(.*?)\s*#*\s*$", line)
        if match and match.group(1).strip() == target:
            return True
    return False


def _inspect_artifact_content(path, required_sections):
    """返回 (classification, diagnostics)；None 表示保持 artifact-found。"""
    text, error = _artifact_text(path)
    if error is not None:
        return "artifact-unreadable", {
            "evidence": "artifact-unreadable", "path": str(path),
            "reason": "artifact could not be read",
            "detail": "%s: %s" % (type(error).__name__, error)}
    if not text.strip():
        return "no-artifact-produced", {
            "evidence": "artifact-empty", "path": str(path),
            "reason": "artifact content is empty or whitespace-only"}
    for heading in required_sections:
        if not _contains_heading(text, heading):
            return "no-required-section", {
                "evidence": "artifact-missing-section", "path": str(path),
                "heading": heading,
                "reason": "required heading is absent"}
    return None, None


def _dispatch(capability, args):
    if capability == "gate-set":
        if not args.request:
            return _reject(capability, "missing-request",
                           {"reason": "gate-set requires --request"})
        try:
            payload = json.loads(Path(args.request).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            return _reject(capability, "invalid-request",
                           {"reason": "request unreadable or unparseable",
                            "detail": "%s: %s" % (type(exc).__name__, exc)[:500]})
        if not isinstance(payload, dict):
            return _reject(capability, "invalid-request",
                           {"reason": "request must be a JSON object"})
        return machine_calls.invoke_gate_runner(
            gate_set=payload.get("gate_set"),
            inputs=payload.get("inputs"),
            options=payload.get("options"),
            not_participating=payload.get("not_participating"),
        )

    if capability == "contract-eval":
        missing = [name for name in ("project", "change", "task", "workflow", "phase")
                   if not getattr(args, name)]
        if missing:
            return _reject(capability, "missing-arguments",
                           {"reason": "required arguments missing", "missing": missing})
        return machine_calls.invoke_contract_eval(
            project=args.project,
            change=args.change,
            task=args.task,
            workflow=args.workflow,
            phase=args.phase,
            workspace=args.workspace,
            srcs=args.src,
        )

    if capability == "skill-artifact":
        if not args.skill:
            return _reject(capability, "missing-arguments",
                           {"reason": "skill-artifact requires --skill",
                            "missing": ["skill"]})
        from cli.services import artifacts as artifacts_service

        outcome = artifacts_service.verify_skill_artifact(
            args.skill, path=args.path, workdir=args.workdir)
        classification = outcome["classification"]
        diagnostics = dict(outcome["diagnostics"])
        if classification == "artifact-found" and args.path:
            inspected, extra = _inspect_artifact_content(
                Path(args.path), args.requires_section)
            if inspected is not None:
                classification = inspected
                diagnostics.update(extra)
        exit_code = _EXIT_BY_STATUS.get(
            _STATUS_BY_CLASSIFICATION.get(classification, "execution-failed"), 2)
        return {"classification": classification, "exit_code": exit_code,
                "diagnostics": diagnostics}

    return _reject(capability, "unknown-capability",
                   {"reason": "capability not implemented by this entrypoint"})


def _build_parser():
    parser = argparse.ArgumentParser(
        description="Invoke a registered AIC machine capability and print one JSON envelope.",
    )
    parser.add_argument("--capability", required=True, help="capability id")
    parser.add_argument("--request", help="gate-set request JSON path")
    parser.add_argument("--project")
    parser.add_argument("--change")
    parser.add_argument("--task")
    parser.add_argument("--workflow")
    parser.add_argument("--phase")
    parser.add_argument("--workspace")
    parser.add_argument("--src", action="append", default=[])
    parser.add_argument("--skill", help="skill-artifact: skill name under skills/")
    parser.add_argument("--path", help="skill-artifact: artifact path (dir or file)")
    parser.add_argument("--workdir", help="skill-artifact: git working tree for produces=code")
    parser.add_argument("--requires-section", action="append", default=[],
                        help="skill-artifact: required heading in the artifact; repeatable")
    return parser


def main(argv=None):
    parser = _build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit:
        return 2

    try:
        entry = registry.get_capability(args.capability)
    except registry.CapabilityRegistryError as exc:
        result = _reject(args.capability, "registry-invalid", {"errors": list(exc.errors)})
        print(json.dumps(result, ensure_ascii=False))
        return 2

    if entry is None:
        result = _reject(args.capability, "unknown-capability",
                         {"reason": "capability is not registered"})
    elif entry.get("status") != "available":
        result = _reject(args.capability, "capability-not-available",
                         {"reason": "status=%s" % entry.get("status")})
    else:
        raw = _dispatch(args.capability, args)
        if "status" in raw:
            # _dispatch 内的提前拒绝已返回完整信封，不得再按 classification 二次
            # 映射——否则 missing-arguments 会被兜底成 execution-failed，掩盖
            # 「spawn 前拒绝」语义（P115 §映射：拒绝→rejected）。
            result = raw
        else:
            classification = raw.get("classification", "execution-failed")
            status = _STATUS_BY_CLASSIFICATION.get(classification, "execution-failed")
            evidence_ref = (raw.get("diagnostics") or {}).get("audit_path")
            result = _envelope(args.capability, status, classification, result=raw,
                               evidence_ref=evidence_ref)

    print(json.dumps(result, ensure_ascii=False))
    return _EXIT_BY_STATUS.get(result["status"], 2)


if __name__ == "__main__":
    sys.exit(main())
