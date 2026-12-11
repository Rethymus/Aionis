"""Code identity for confirmatory sigs (record-once L1 — INV-03 remediation).

A confirmatory config's ``sig`` used to depend only on data hashes + lib versions,
NOT on the code that computes the result: a code edit silently reran under the SAME
sig and (before the results record-once guard) could overwrite the official
artifacts. This module pins the code bytes into the config so that *any* change to
the computation path yields a NEW sig -> a new ledger row + a new run dir.

Contract (frozen into every schema-2 config as ``config["code_identity"]``):

* **scope** — ``git ls-files`` ∩ ``{"src/aionis/**", "scripts/**"}``, minus
  ``CODE_IDENTITY_EXCLUDED``. Docs / reports / tests / data / runs / dashboard are
  deliberately OUT of scope: a doc or report edit must not flip a confirmatory sig,
  and tests do not sit on the computation path. The scope list is written into the
  config block so the identity is self-describing.
* **hash** — over WORKSPACE BYTES (not index/HEAD), files sorted by posix relative
  path, ``h.update(rel_path.encode() + b"\\0" + raw_bytes + b"\\0")``. No newline
  normalization: the cross-platform contract is "raw bytes + posix path".
  Field name/semantics align with the RD-14 ``ReproducibilityCapsule``
  ``git_tree_sha256`` field (fail-closed REQUIRED 64-hex) so a future capsule
  migration needs zero translation.
* **code_dirty** — True iff any TRACKED in-scope file drifts from HEAD (worktree
  or index). Untracked files are ignored: they are not in ``git ls-files``, so they
  never enter the hash and a commit would not reproduce them either way.
  Semantics: False => the identity is reproducible from the commit; True => only
  from this workspace (the artifacts-only rerun guard refuses to claim bit-identity
  on a dirty tree — see ``aionis.eval.ledger_anchor.assert_artifacts_only_anchor``).
* **fail-closed** — if ``git`` is unavailable / the repo root is not a git repo /
  no in-scope files resolve, this raises rather than returning a degraded identity.

Why one file is excluded from its own hash
------------------------------------------
``src/aionis/eval/frozen_sigs.py`` pins the frozen sig constants used by the
artifacts-only guards. A frozen sig cannot hash the file that contains the constant
holding that very sig (constructive self-reference: writing the value would change
the hash would change the sig, forever). That file is therefore excluded from the
hash and its integrity is anchored by the READ-ONLY reconciliation test
(``tests/test_record_once.py`` T8) against the append-only ledger's latest
``config_committed`` rows — tampering with the constants trips T8, not the hash.
"""
from __future__ import annotations

import fnmatch
import hashlib
import subprocess
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parents[3]

# Frozen identity scope (self-describing: written verbatim into configs). Changing
# this list changes every future sig — that is a sig-epoch event, announce it.
CODE_IDENTITY_SCOPE: tuple[str, ...] = ("src/aionis/**", "scripts/**")

# Excluded from the hash (see module docstring "Why one file is excluded").
CODE_IDENTITY_EXCLUDED: tuple[str, ...] = ("src/aionis/eval/frozen_sigs.py",)

# pathspec dirs for `git status` (tracked-drift detection covers the same scope).
_SCOPE_DIRS: tuple[str, ...] = ("src/aionis", "scripts")

_GIT_TIMEOUT_S = 60


def _git(args: list[str], root: Path) -> str:
    """Run a read-only git command at ``root``; fail closed on any failure."""
    try:
        proc = subprocess.run(
            ["git", *args], cwd=str(root), capture_output=True, text=True,
            timeout=_GIT_TIMEOUT_S, check=True,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise RuntimeError(
            "code_identity: git "
            + " ".join(args[:2])
            + " failed — refusing to produce a degraded code identity (fail-closed): "
            + repr(exc)
        ) from exc
    return proc.stdout


def _in_scope(rel_posix: str) -> bool:
    if any(fnmatch.fnmatch(rel_posix, pat) for pat in CODE_IDENTITY_EXCLUDED):
        return False
    return any(fnmatch.fnmatch(rel_posix, pat) for pat in CODE_IDENTITY_SCOPE)


def code_dirty(repo_root: Path | None = None) -> bool:
    """True iff any TRACKED in-scope file drifts from HEAD (worktree or index).

    Untracked files (``??`` porcelain lines) are ignored — they are not in
    ``git ls-files`` so they cannot affect the workspace hash of tracked files.
    """
    root = Path(repo_root) if repo_root is not None else _PROJECT_ROOT
    out = _git(["status", "--porcelain", "--", *_SCOPE_DIRS], root)
    for line in out.splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("??"):
            return True
    return False


def code_identity(repo_root: Path | None = None) -> dict:
    """The schema-2 ``code_identity`` config block (deterministic, fail-closed).

    Returns ``{"git_tree_sha256": <64hex>, "code_dirty": bool,
    "scope": [...], "excluded_paths": [...]}``. The same workspace bytes always
    yield the same dict (H6-compatible; no timestamps, no environment noise).
    """
    root = Path(repo_root) if repo_root is not None else _PROJECT_ROOT
    tracked = [
        line.strip() for line in _git(["ls-files"], root).splitlines() if line.strip()
    ]
    scoped = sorted(rel for rel in tracked if _in_scope(rel) and (root / rel).is_file())
    if not scoped:
        raise RuntimeError(
            "code_identity: zero in-scope files under "
            f"{list(CODE_IDENTITY_SCOPE)} at {root} — refusing a degraded identity "
            "(fail-closed). Run from the project root / a materialized checkout."
        )
    digest = hashlib.sha256()
    for rel in scoped:
        digest.update(rel.encode("utf-8") + b"\0")
        digest.update((root / rel).read_bytes() + b"\0")
    return {
        "git_tree_sha256": digest.hexdigest(),
        "code_dirty": code_dirty(root),
        "scope": list(CODE_IDENTITY_SCOPE),
        "excluded_paths": list(CODE_IDENTITY_EXCLUDED),
    }
