"""PBT module — PBT-46 code-identity mutation sensitivity (INV-03, class K).

Registry: reports/design/2026-12-10-pbt-registry-draft.md PBT-46 (class K,
pin status 【无钉】 at registration; the record-once mechanism fe820b4835 +
D7 freeze 7a25133ef9 has landed, so the surface under test is the LIVE
L1 interface ``aionis.reporting.code_identity``), section 15 Top10 rank #1
-> ``tests/test_property_sig_code_identity.py``.

Historical wound: the confirmatory sig was sha256(config) over data hashes +
lib versions only — NOT the code computing the result. Editing one line of
``rank_ic`` and rerunning under NO_LEDGER reproduced the SAME sig and
silently overwrote the frozen artifacts in ``runs/results/<sig>/`` with zero
errors (ledger numbers diverged from disk, undetected). Remediation L1 pins
the computation-path bytes into every schema-2 config as ``code_identity``;
the properties below are that fix's acceptance criteria, held under random
file-mutation families (add/edit/delete x in-scope / excluded /
out-of-scope / untracked) on a throwaway git repo (pilot-(1) shape):

  P0 IDENTITY (H6) — with zero workspace drift, ``code_identity(root)`` is
     bit-stable across repeated calls: same ``git_tree_sha256``, same dict,
     and the seed commit is clean (``code_dirty`` False).
  P1 MUTATION SENSITIVITY (iff) — a tracked, in-scope, NON-excluded file
     edit / delete / add-tracked CHANGES ``git_tree_sha256``; conversely,
     when no such file changed, the hash is IDENTICAL: edits to the excluded
     ``frozen_sigs.py`` (the constructive-self-reference carve-out), to
     out-of-scope paths (``docs/``), and untracked in-scope adds never move
     the hash (the frozen_sigs hash-exclusion contract of
     ``code_identity.py``'s module docstring).
  P2 DIRTY GATE — ``code_dirty`` flips exactly with tracked drift under the
     scope dirs (src/aionis + scripts): tracked edit/delete/add-tracked and
     the excluded-file edit all set it; untracked adds (``??`` lines) and
     out-of-scope edits never do; committing the drift clears it again.
  P3 DIRTY FLIP => SIG CHANGE — embedding the identity into a config and
     hashing with THE sig formula
     (``ledger_anchor.canonical_config_sha256``): when only ``code_dirty``
     flips while the tree bytes are unchanged (the excluded-file edit
     committed), the config sig STILL changes — a dirty workspace can never
     masquerade as the committed identity, even at equal tree hash.
  P4 SELF-DESCRIBING — ``scope`` / ``excluded_paths`` are echoed verbatim
     into the identity block (a scope change is a sig-epoch event, visible
     in every config produced).

Fail-closed injections (deterministic tests): git binary unavailable
(subprocess.run -> FileNotFoundError), non-repo root, and zero in-scope
files all raise RuntimeError — a degraded identity is never produced.

Mechanics: module-scoped throwaway git repo (tmp_path_factory; git init +
``core.autocrlf false`` + one seed commit), per-example ``reset --hard`` +
``clean -fdq`` back to the seed; commits use ``--amend`` so HEAD always
points at exactly the current example's tree (pilot shape). Zero network;
the REAL repo (and real ``runs/``) is never touched — ``repo_root`` is
always injected. H6-compatible via the deterministic profile in
tests/conftest.py (derandomize=True).
"""
from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aionis.eval.ledger_anchor import canonical_config_sha256
from aionis.reporting import code_identity as ci

# Seed tree: one tracked file per scope class. ``frozen_sigs.py`` sits in the
# hash scope (src/aionis/**) but is EXCLUDED from the hash by contract.
SEED_FILES: dict[str, bytes] = {
    "src/aionis/reporting/core.py": b"# probe core\nVALUE = 1\n",
    "scripts/probe.py": b"print('probe seed')\n",
    "src/aionis/eval/frozen_sigs.py": b"FROZEN_PROBE = 'seed'\n",
    "docs/note.md": b"# out-of-scope notes\n",
}
EXISTING_TARGETS = ("src/aionis/reporting/core.py", "scripts/probe.py")
NEW_TARGETS = ("src/aionis/reporting/new_mod.py", "scripts/new_script.py")


@dataclass
class ProbeRepo:
    root: Path
    seed_sha: str
    seed_hash: str


def _git(root: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(root), "-c", "commit.gpgsign=false", *args],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return proc.stdout


@pytest.fixture(scope="module")
def probe_repo(tmp_path_factory) -> ProbeRepo:
    root = tmp_path_factory.mktemp("pbt46_ci_repo")
    for rel, raw in SEED_FILES.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    _git(root, "-c", "init.defaultBranch=main", "init")
    _git(root, "config", "user.email", "pbt46@example.invalid")
    _git(root, "config", "user.name", "PBT Code-Identity Probe")
    _git(root, "config", "core.autocrlf", "false")
    _git(root, "add", "-A")
    _git(root, "commit", "-m", "seed")
    seed_sha = _git(root, "rev-parse", "HEAD").strip()
    seed_hash = ci.code_identity(root)["git_tree_sha256"]
    return ProbeRepo(root=root, seed_sha=seed_sha, seed_hash=seed_hash)


def _reset(probe: ProbeRepo) -> None:
    """Per-example hygiene: back to the exact seed tree (untracked included)."""
    _git(probe.root, "reset", "--hard", probe.seed_sha)
    _git(probe.root, "clean", "-fdq")


def _distinct_edit(cur: bytes, payload: bytes) -> bytes:
    """An edit payload guaranteed to differ from the current bytes."""
    return payload if payload != cur else cur + b"\x01"


@st.composite
def _mutation(draw) -> dict:
    return {
        "existing_op": draw(st.sampled_from(["none", "none", "edit", "delete"])),
        "existing_target": draw(st.sampled_from(EXISTING_TARGETS)),
        "new_op": draw(st.sampled_from(["none", "none", "add_tracked", "add_untracked"])),
        "new_target": draw(st.sampled_from(NEW_TARGETS)),
        "excluded_edit": draw(st.booleans()),
        "outside_edit": draw(st.booleans()),
        "payload": draw(st.binary(min_size=1, max_size=24)),
    }


def _apply(probe: ProbeRepo, spec: dict) -> bool:
    """Apply the generated mutation family. Returns True iff a tracked
    in-scope NON-excluded file was edited/deleted/added-tracked (i.e. iff the
    workspace hash MUST move)."""
    root = probe.root
    touched = False
    if spec["excluded_edit"]:
        path = root / "src/aionis/eval/frozen_sigs.py"
        path.write_bytes(_distinct_edit(path.read_bytes(), spec["payload"]))
    if spec["outside_edit"]:
        path = root / "docs/note.md"
        path.write_bytes(_distinct_edit(path.read_bytes(), spec["payload"]))
    op, target = spec["existing_op"], spec["existing_target"]
    if op == "edit":
        path = root / target
        path.write_bytes(_distinct_edit(path.read_bytes(), spec["payload"]))
        touched = True
    elif op == "delete":
        (root / target).unlink()  # worktree deletion: is_file() drops it from the hash
        touched = True
    if spec["new_op"] == "add_tracked":
        path = root / spec["new_target"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(spec["payload"])
        _git(root, "add", "--", spec["new_target"])
        touched = True
    elif spec["new_op"] == "add_untracked":
        path = root / spec["new_target"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(spec["payload"])  # never staged: ls-files ignores it
    return touched


def _cfg_sig(identity: dict) -> str:
    """The config-embedded identity through THE sig formula."""
    return canonical_config_sha256({"sig_schema": 2, "code_identity": identity})


# ---------------------------------------------------------------------------
# A. the property
# ---------------------------------------------------------------------------
@given(spec=_mutation())
def test_code_identity_mutation_sensitivity(probe_repo: ProbeRepo, spec: dict) -> None:
    """PBT-46 P0-P4: the workspace hash iff-moves with tracked in-scope
    non-excluded bytes; excluded / out-of-scope / untracked edits never move
    it; code_dirty flips exactly with tracked scope drift, and its flip alone
    changes the config sig (same tree bytes, different sig)."""
    probe = probe_repo
    _reset(probe)

    # P0 identity: clean seed -> bit-stable dict across repeated calls
    id0 = ci.code_identity(probe.root)
    assert id0 == ci.code_identity(probe.root)
    assert id0["code_dirty"] is False
    assert id0["git_tree_sha256"] == probe.seed_hash
    # P4 self-describing scope block
    assert id0["scope"] == list(ci.CODE_IDENTITY_SCOPE)
    assert id0["excluded_paths"] == list(ci.CODE_IDENTITY_EXCLUDED)

    touched = _apply(probe, spec)

    id1 = ci.code_identity(probe.root)
    # P1 iff: the hash moves exactly when a tracked in-scope non-excluded
    # file was added/edited/deleted
    if touched:
        assert id1["git_tree_sha256"] != id0["git_tree_sha256"]
    else:
        assert id1["git_tree_sha256"] == id0["git_tree_sha256"], (
            "excluded / out-of-scope / untracked edits must never move the hash"
        )
    # P2 dirty gate: tracked drift under src/aionis + scripts only
    want_dirty = spec["excluded_edit"] or touched
    assert id1["code_dirty"] == want_dirty
    if not want_dirty:
        assert id1 == id0  # byte-identical workspace, byte-identical dict

    # P3 dirty flip => config sig change: commit the drift (amend keeps one
    # commit, like the pilots); ``add -u`` stages tracked drift only, so an
    # add_untracked probe stays untracked (its ?? line must stay ignored).
    _git(probe.root, "add", "-u")
    _git(probe.root, "commit", "--amend", "-m", "pbt46 probe")
    id2 = ci.code_identity(probe.root)
    assert id2["code_dirty"] is False
    assert id2 == ci.code_identity(probe.root)  # committed identity stable too
    if touched:
        assert id2["git_tree_sha256"] != probe.seed_hash
    else:
        assert id2["git_tree_sha256"] == probe.seed_hash
    if id1["code_dirty"]:
        assert id1 != id2  # the dirty flag alone separates the two identities
        assert _cfg_sig(id1) != _cfg_sig(id2)
    if not touched and spec["excluded_edit"]:
        # the tree hash is byte-stable yet the dirty vs committed sig differ —
        # a dirty workspace can never reproduce the committed config's sig
        assert id1["git_tree_sha256"] == id2["git_tree_sha256"] == probe.seed_hash
        assert _cfg_sig(id1) != _cfg_sig(id2)


# ---------------------------------------------------------------------------
# B. fail-closed injections (git unavailable / non-repo / zero in-scope)
# ---------------------------------------------------------------------------
def test_git_unavailable_is_fail_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """git binary unavailable -> RuntimeError, never a degraded identity."""

    def _no_git(*args: object, **kwargs: object) -> None:
        raise FileNotFoundError("git: binary unavailable (injected)")

    monkeypatch.setattr(ci.subprocess, "run", _no_git)
    with pytest.raises(RuntimeError, match="fail-closed"):
        ci.code_identity(tmp_path)
    with pytest.raises(RuntimeError, match="fail-closed"):
        ci.code_dirty(tmp_path)


def test_non_repo_root_is_fail_closed(tmp_path: Path) -> None:
    """A directory outside any git repo cannot yield a code identity."""
    plain = tmp_path / "plain"
    (plain / "src").mkdir(parents=True)
    with pytest.raises(RuntimeError, match="fail-closed"):
        ci.code_identity(plain)


def test_zero_in_scope_files_is_fail_closed(tmp_path: Path) -> None:
    """A repo with zero in-scope tracked files refuses a degraded identity."""
    root = tmp_path / "docs_only"
    (root / "docs").mkdir(parents=True)
    (root / "docs" / "note.md").write_bytes(b"# only docs\n")
    _git(root, "-c", "init.defaultBranch=main", "init")
    _git(root, "config", "user.email", "pbt46b@example.invalid")
    _git(root, "config", "user.name", "PBT Zero-Scope Probe")
    _git(root, "add", "-A")
    _git(root, "commit", "-m", "docs only")
    with pytest.raises(RuntimeError, match="zero in-scope"):
        ci.code_identity(root)
