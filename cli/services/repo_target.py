"""Materialize a `Projects` selection into a local checkout (MVP-1).

Wizard candidates for `Projects` include services that only have
`repositories/<id>.yaml` metadata (P58: clonable on demand). Selecting such a
service leaves the value pointing at a directory that does not exist yet, while
`code-review` requires every declared project to resolve to a directory under
`projects/` (runtime-code-review.md Phase 1).

This module closes that gap by reusing `tools/repo-ensure.py`
(`ensure_service`), so a review can run against a registered-but-not-cloned
service without the user leaving the wizard. It is deliberately the only new
piece: the clone logic, the metadata format and the error messages stay owned by
repo-ensure.

Accepted reference forms (one per comma-separated token):

- a directory name already present under `projects/`  → used as-is
- a metadata service id (`repositories/<id>.yaml`)    → cloned on demand
- a git URL (`git@host:group/repo.git` / `https://…`) → cloned read-only
"""

import importlib.util
import re
from pathlib import Path

_REPO_ENSURE = None


def load_repo_ensure():
    """Import tools/repo-ensure.py as a module (hyphenated name → importlib)."""

    global _REPO_ENSURE

    if _REPO_ENSURE is None:

        root = Path(__file__).resolve().parents[2]

        spec = importlib.util.spec_from_file_location(
            "repo_ensure",
            root / "tools" / "repo-ensure.py",
        )

        _REPO_ENSURE = importlib.util.module_from_spec(spec)

        spec.loader.exec_module(_REPO_ENSURE)

    return _REPO_ENSURE


def is_git_url(ref):
    """True for ssh/https git remotes (a bare `owner/repo` is NOT one)."""

    return bool(
        re.match(r"^(git@|ssh://|https?://|git://)", ref)
        and ref.endswith(".git")
    )


def url_target_name(ref):
    """Directory name implied by a git URL (`…/qa_manage.git` → `qa_manage`)."""

    return re.sub(r"\.git$", "", ref.rstrip("/").split("/")[-1].split(":")[-1])


def ensure_one(wizard, ref):
    """Resolve one reference to a local checkout.

    Returns (ok, message, name). `name` is the directory name under projects/
    (None when the reference cannot be resolved).
    """

    name = url_target_name(ref) if is_git_url(ref) else ref

    target = wizard.projects_root / name

    if target.is_dir():

        return True, f"{name}: already local", name

    if is_git_url(ref):

        import subprocess

        target.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        result = subprocess.run(
            ["git", "clone", "--depth", "1", ref, str(target)],
            capture_output=True,
            text=True,
        )

        if result.returncode != 0:

            detail = (result.stderr or result.stdout or "").strip()

            last = detail.splitlines()[-1] if detail else ""

            return (
                False,
                f"{name}: clone failed" + (f" — {last}" if last else ""),
                None,
            )

        return True, f"{name}: cloned (read-only shallow)", name

    ok, message = load_repo_ensure().ensure_service(
        wizard.root,
        wizard.projects_root,
        name,
    )

    return ok, message, (name if ok else None)


def fetch_branch(wizard, name, branch):
    """Make `branch` available locally in projects/<name>.

    A fresh clone only carries the default branch (repo-ensure uses
    `--branch <default>`; the URL path clones `--depth 1`), while
    code-review validates that both target and base exist in the repo
    (runtime-code-review.md Phase 1). Fetch the MR's source branch and create
    the local branch when missing.

    Returns (ok, message).
    """

    import subprocess

    target = wizard.projects_root / name

    if not (target / ".git").exists():

        return False, f"{name}: not a git checkout"

    def git(*args):

        return subprocess.run(
            ["git", "-C", str(target), *args],
            capture_output=True,
            text=True,
        )

    if git("rev-parse", "--verify", "--quiet", branch).returncode == 0:

        return True, f"{name}: branch {branch} already local"

    fetched = git(
        "fetch", "--depth", "1", "origin", f"{branch}:refs/remotes/origin/{branch}"
    )

    if fetched.returncode != 0:

        detail = (fetched.stderr or "").strip()

        last = detail.splitlines()[-1] if detail else ""

        return False, f"{name}: fetch {branch} failed" + (f" — {last}" if last else "")

    created = git("branch", branch, f"origin/{branch}")

    if created.returncode != 0:

        detail = (created.stderr or "").strip()

        last = detail.splitlines()[-1] if detail else ""

        return False, f"{name}: create {branch} failed" + (f" — {last}" if last else "")

    return True, f"{name}: fetched + created branch {branch}"


def ensure_many(wizard, value):
    """Resolve every comma-separated token of a `Projects` value in place.

    Returns (ok, messages, unresolved). Never raises: a failing reference is
    reported so the caller can ask the user, not crash the wizard.
    """

    refs = [
        r.strip()
        for r in str(value or "").split(",")
        if r.strip()
    ]

    messages = []
    unresolved = []

    for ref in refs:

        try:

            ok, message, _ = ensure_one(wizard, ref)

        except Exception as error:  # noqa: BLE001 - resolver must not crash

            ok, message = False, f"{ref}: {error}"

        messages.append(message)

        if not ok:

            unresolved.append(ref)

    return not unresolved, messages, unresolved