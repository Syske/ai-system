"""Resolve a Codeup MR URL into the inputs `code-review` needs (MVP-1c).

The review itself is unchanged: it still runs on `Projects` + `Branch Mapping`
+ `Base Branch`. This module only turns a pasted MR URL into those three values
(plus the patchset to record), so nobody has to hand-run `codeup-mr.py` and
copy branch names into the wizard.

Facts are read through the `codeup-submit-mr` extension (one CLI, one source of
credentials). `repoId` is always re-resolved from the URL via `search-repos`:
a cached `repo_id` in ~/.codeup/credentials.json can be stale and point at a
different repository.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

_TIMEOUT = 60


def extension_path():
    """Path to the Codeup extension CLI (workspace-root sibling of ai-system)."""

    return (
        Path(__file__).resolve().parents[3]
        / "extensions"
        / "codeup-submit-mr"
        / "codeup-mr.py"
    )


def parse_url(url):
    """Parse `…/<org>/<group…>/<repo>/change/<localId>`.

    Returns {repo_name, repo_path, local_id} or None when the URL is not a
    Codeup change URL.
    """

    text = (url or "").strip().rstrip("/")

    m = re.search(r"^https?://[^/]+/(.+?)/change/(\d+)$", text)

    if not m:

        return None

    segments = m.group(1).split("/")

    if len(segments) < 2:

        return None

    org = segments[0]

    return {
        "org_id": org,
        "repo_path": "/".join(segments[1:]),
        "repo_name": segments[-1],
        "local_id": m.group(2),
    }


def _run(args):
    """Run the extension CLI and return stdout."""

    result = subprocess.run(
        [sys.executable, str(extension_path()), *args],
        capture_output=True,
        text=True,
        timeout=_TIMEOUT,
    )

    if result.returncode != 0:

        detail = (result.stderr or result.stdout or "").strip()

        raise RuntimeError(
            detail.splitlines()[0] if detail else f"codeup-mr.py {args[0]} failed"
        )

    return result.stdout


def resolve_repo_id(facts):
    """Map the URL's repo path to a repoId via `search-repos` (never cached)."""

    output = _run([f"-o={facts['org_id']}", "search-repos", "-q", facts["repo_name"]])

    candidates = []

    for line in output.splitlines():

        parts = line.split("\t")

        if len(parts) < 3:

            continue

        repo_id, name, path = parts[0], parts[1], parts[2]

        if not repo_id.isdigit():

            continue

        candidates.append({"repo_id": repo_id, "name": name, "path": path})

    for candidate in candidates:

        if candidate["path"].rstrip("/") == facts["repo_path"]:

            return candidate["repo_id"]

    for candidate in candidates:

        if candidate["name"] == facts["repo_name"]:

            return candidate["repo_id"]

    raise RuntimeError(
        f"repoId not found for '{facts['repo_path']}' "
        f"({len(candidates)} search result(s))"
    )


def resolve_patchset(repo_id, local_id):
    """Latest source patchset: (versionNo, shortId, patchSetName)."""

    patches = json.loads(_run(["-r", repo_id, "patches", "-l", local_id]))

    sources = [
        p for p in patches
        if isinstance(p, dict) and p.get("relatedMergeItemType") == "MERGE_SOURCE"
    ]

    if not sources:

        return None

    latest = max(sources, key=lambda p: p.get("versionNo") or 0)

    return {
        "version_no": latest.get("versionNo"),
        "short_id": latest.get("shortId"),
        "name": latest.get("patchSetName"),
    }


def resolve(url):
    """Resolve an MR URL into review inputs.

    Returns dict: repo_id, repo_name, local_id, source_branch, target_branch,
    status, title, patchset. Raises RuntimeError with a user-facing message.
    """

    facts = parse_url(url)

    if facts is None:

        raise RuntimeError(
            "不是 Codeup MR 链接（应形如 "
            "https://codeup.aliyun.com/<org>/<group>/<repo>/change/<id>）"
        )

    repo_id = resolve_repo_id(facts)

    detail = json.loads(_run(["-r", repo_id, "get", "-l", facts["local_id"]]))

    source_branch = detail.get("sourceBranch")

    target_branch = detail.get("targetBranch")

    if not source_branch or not target_branch:

        raise RuntimeError("MR 响应缺少 sourceBranch/targetBranch")

    return {
        "repo_id": repo_id,
        "repo_name": facts["repo_name"],
        "local_id": facts["local_id"],
        "source_branch": source_branch,
        "target_branch": target_branch,
        "status": detail.get("status"),
        "title": detail.get("title"),
        "patchset": resolve_patchset(repo_id, facts["local_id"]),
    }


def summary(resolved, repo_dir_name=None):
    """One-line human/agent readable summary (goes into the `MR` field value)."""

    patchset = resolved.get("patchset") or {}

    parts = [
        f"!{resolved['local_id']}",
        resolved.get("status") or "",
        f"{resolved['source_branch']} → {resolved['target_branch']}",
    ]

    if patchset:

        parts.append(
            f"patchset {patchset.get('name') or ''} ({patchset.get('short_id') or ''})"
        )

    if repo_dir_name:

        parts.append(f"repo projects/{repo_dir_name}")

    return " · ".join(p for p in parts if p)