"""Metamorphic batch — MR-M5 new-vs-legacy differential oracle (H monitoring class).

Registry: reports/design/2026-12-10-pbt-registry-draft.md — NEW metamorphic
relation of this batch (no historical pit ID; registered here as MR-M5),
anchored on pinned PBT-32 (【已钉】
tests/test_property_fingerprint_equivalence.py) and on the round-28 perf
batch it protects: commit 71941f279e replaced the per-panel ``git show``
subprocess of ``_committed_fingerprint`` with the shared
``git cat-file --batch`` child + per-run memo (A6 split carried both
verbatim into scripts/export/gitio.py:74-152, design invariant I8), and its
own acceptance evidence was a single spot-check ("picks.json sha 实测相等").
A differential oracle generalizes that spot-check from ONE payload to the
whole generated payload domain.

LEGACY SOURCE (provenance): the two fingerprint writers below are extracted
VERBATIM from the pre-round-28 tree — ``git show
267dd1b4e2:scripts/export_terminal_data.py`` (blob lines 7668-7729), i.e.
the parent of perf commit 71941f279e. Only the docstrings are condensed to
provenance notes (executable bodies byte-verbatim) and audit ``# noqa``
comments added; zero semantic edits. The legacy functions read the
module-global ``WEB`` exactly as the monolith did; the test rebinds that
global per example to the throwaway repo (legacy behavior preserved:
``git show`` runs with ``cwd=WEB.parent.parent`` and repo discovery walks up).

Metamorphic relation (transform T, oracle R): T = the round-28 MECHANISM
swap (one ``git show`` subprocess per read -> one shared cat-file child +
memo); R = the fingerprint OUTPUT is invariant to the mechanism:
for ANY payload in the generated domain and ALL THREE branches —

  P1 JSON BRANCH PARITY — legacy == current ``_committed_fingerprint`` and
     legacy == current ``_panel_fingerprint`` for a committed/worktree dict
     payload (sha AND as_of identical pair-wise).
  P2 RAW-FALLBACK BRANCH PARITY — non-JSON bytes hash identically on both
     generations, both writers ((sha256(raw)[:12], None)).
  P3 ABSENT-BRANCH PARITY — a name with no HEAD blob and no file yields
     ("", None) from both generations, both writers.
  P4 HEAD-STATE SENSITIVITY PARITY — after an amended commit that swaps the
     payload, the DELTA seen by legacy and current is identical (both
     generations move from the same old pair to the same new pair), so the
     mechanism swap cannot have changed what the registry notices.

Mechanics: REAL throwaway git repo (module-scoped tmp_path_factory fixture),
worktree committed + amended per example; the CURRENT side's per-run memo is
cleared between legacy and current reads so the differential compares fresh
reads, and the fresh cat-file child is closed per example (cache hygiene).
H6-compatible via the deterministic default profile (derandomize=True,
max_examples=75).
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

_SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import export.gitio as gitio

# ---------------------------------------------------------------------------
# Strategies: JSON-round-trippable panel payload families (PBT-32 domain).
# ---------------------------------------------------------------------------
_JSON_VALUE = st.one_of(
    st.none(),
    st.booleans(),
    st.integers(min_value=-(10**9), max_value=10**9),
    st.floats(allow_nan=False, allow_infinity=False),
    st.text(
        alphabet=st.characters(codec="utf-8", min_codepoint=32, max_codepoint=0x4FFF),
        max_size=12,
    ),
)
_JSON_CONTAINER = st.one_of(
    _JSON_VALUE,
    st.lists(_JSON_VALUE, max_size=3),
    st.dictionaries(st.text(alphabet="abc_", max_size=6), _JSON_VALUE, max_size=3),
)
_PANEL_DICTS = st.dictionaries(
    keys=st.one_of(
        st.sampled_from(["as_of", "generated_at", "value", "note", "level"]),
        st.text(alphabet="xyz_", min_size=1, max_size=6),
    ),
    values=_JSON_CONTAINER,
    min_size=1,
    max_size=6,
)
_SNAP_TS = st.text(alphabet="0123456789T:-+Z.abc", min_size=8, max_size=24)
_PANEL_NAME = st.text(alphabet="abcdefgh", min_size=1, max_size=6)


def _is_non_json(raw: bytes) -> bool:
    """Filter predicate: keep only bytes that take the raw-hash fallback."""
    try:
        json.loads(raw)
    except Exception:  # noqa: BLE001 — probe IS the point: want the fallback branch
        return True
    return False


_RAW_BYTES = st.binary(min_size=1, max_size=48).filter(_is_non_json)

# Legacy namespace anchor: the pre-split monolith resolved the panel dir from
# this module global at call time; the test rebinds it per example (verbatim
# legacy behavior kept — see MR-M5 provenance above).
WEB = Path("web/src/data/aionis")


# ---------------------------------------------------------------------------
# LEGACY WRITERS — extracted verbatim from
# git show 267dd1b4e2:scripts/export_terminal_data.py  (lines 7668-7729).
# Docstrings condensed to provenance notes; executable bodies byte-verbatim.
# ---------------------------------------------------------------------------
def _legacy_panel_fname(name: str) -> str:
    """(legacy) Registration names are bare keys; files are '<key>.json'."""
    return name if name.endswith(".json") else f"{name}.json"


def _legacy_committed_fingerprint(name: str) -> tuple[str, str | None]:
    """(legacy, pre-round-28) HEAD fingerprint via one `git show` per read."""
    import subprocess  # verbatim legacy body keeps the in-function import
    try:
        out = subprocess.run(
            ["git", "show", f"HEAD:web/src/data/aionis/{_legacy_panel_fname(name)}"],
            capture_output=True, cwd=WEB.parent.parent, timeout=15,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ("", None)
    if out.returncode != 0:
        return ("", None)
    raw = out.stdout
    try:
        payload = json.loads(raw)
        as_of = payload.get("as_of")
        payload.pop("snapshot_ts", None)
        content = json.dumps(payload, sort_keys=True, ensure_ascii=False)
        sha = hashlib.sha256(content.encode("utf-8")).hexdigest()[:12]
        return (sha, str(as_of) if as_of is not None else None)
    except Exception:  # noqa: BLE001 — verbatim legacy fallback (raw-hash)
        return (hashlib.sha256(raw).hexdigest()[:12], None)


def _legacy_panel_fingerprint(name: str) -> tuple[str, str | None]:
    """(legacy, pre-round-28) worktree fingerprint, snapshot_ts exempted."""
    fp = WEB / _legacy_panel_fname(name)
    if not fp.exists():
        return ("", None)
    raw = fp.read_bytes()
    try:
        payload = json.loads(raw)
        as_of = payload.get("as_of")
        payload.pop("snapshot_ts", None)
        content = json.dumps(payload, sort_keys=True, ensure_ascii=False)
        sha = hashlib.sha256(content.encode("utf-8")).hexdigest()[:12]
        return (sha, str(as_of) if as_of is not None else None)
    except Exception:  # noqa: BLE001 — verbatim legacy fallback (raw-hash)
        sha = hashlib.sha256(raw).hexdigest()[:12]
        return (sha, None)


# ---------------------------------------------------------------------------
# Throwaway repo fixture + hygiene (same shape as the PBT-32 module).
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def m5_repo_web(tmp_path_factory) -> Path:
    """One throwaway git repo per module; yields its web/src/data/aionis."""
    root = tmp_path_factory.mktemp("m5_legacy_differential_repo")
    web = root / "web" / "src" / "data" / "aionis"
    web.mkdir(parents=True)

    def _git(*args: str) -> None:
        subprocess.run(
            ["git", "-C", str(root), "-c", "commit.gpgsign=false", *args],
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

    _git("-c", "init.defaultBranch=main", "init")
    _git("config", "user.email", "m5-differential@example.invalid")
    _git("config", "user.name", "MR-M5 Differential Probe")
    # Byte-exact blobs (same quarantine as the MR-M4 fixture): the host
    # gitconfig may carry core.autocrlf=true, rewriting CRLF -> LF on
    # `git add` and breaking the P2 raw-fallback parity assertion (HEAD
    # blob raw-hash vs in-memory raw_bytes). Repo-local opt-out plus
    # $GIT_DIR/info/attributes `* -text` (highest attribute precedence)
    # isolate this throwaway repo from every host EOL policy.
    _git("config", "core.autocrlf", "false")
    (root / ".git" / "info" / "attributes").write_text("* -text\n", encoding="utf-8")
    yield web
    gitio._HEAD_READER.close()


def _git_head_exists(web: Path) -> bool:
    root = web.parent.parent.parent
    proc = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "--verify", "HEAD"],
        capture_output=True,
    )
    return proc.returncode == 0


def _write_and_commit(web: Path, files: dict[str, bytes]) -> None:
    """Stage ``files`` and commit — the initial commit, amended thereafter."""
    root = web.parent.parent.parent
    for stale in web.glob("*.json"):
        stale.unlink()
    for rel, raw in files.items():
        (web / rel).write_bytes(raw)
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True, capture_output=True)
    args = ["commit", "-m", "m5 probe"]
    if _git_head_exists(web):
        args += ["--amend", "--no-edit"]
    subprocess.run(
        ["git", "-C", str(root), "-c", "commit.gpgsign=false", *args],
        check=True,
        capture_output=True,
    )


def _reset_gitio_state(web: Path) -> None:
    """Per-example hygiene: fresh cat-file child + empty per-run memo."""
    gitio.WEB = web
    gitio._COMMITTED_FP_CACHE.clear()
    gitio._HEAD_READER.close()


@given(
    payload=_PANEL_DICTS,
    payload_b=_PANEL_DICTS,
    snap=_SNAP_TS,
    raw_bytes=_RAW_BYTES,
    written=_PANEL_NAME,
    raw_name=_PANEL_NAME,
    absent=_PANEL_NAME,
)
def test_legacy_differential_invariants(
    m5_repo_web: Path,
    payload: dict,
    payload_b: dict,
    snap: str,
    raw_bytes: bytes,
    written: str,
    raw_name: str,
    absent: str,
) -> None:
    """MR-M5: P1/P2/P3 branch parity + P4 HEAD-state sensitivity parity
    between the pre-round-28 legacy writers and scripts/export/gitio.py."""
    assume(written.lower() != raw_name.lower())
    assume(written.lower() != absent.lower())
    assume(raw_name.lower() != absent.lower())

    body_a = dict(payload)
    body_a["snapshot_ts"] = snap
    body_b = dict(payload_b)
    body_b["snapshot_ts"] = snap
    bytes_a = json.dumps(body_a, indent=2).encode("utf-8")  # exporter write shape
    bytes_b = json.dumps(body_b, sort_keys=True, ensure_ascii=False).encode("utf-8")

    global WEB  # legacy functions read this global at call time (verbatim)
    orig_web, orig_gitio_web = WEB, gitio.WEB
    WEB = m5_repo_web
    try:
        # ---- HEAD state 1: dict payload + non-JSON file -------------------
        _reset_gitio_state(m5_repo_web)
        _write_and_commit(
            m5_repo_web, {f"{written}.json": bytes_a, f"{raw_name}.json": raw_bytes}
        )

        # P1 JSON branch parity, committed writer (fresh reads each side)
        legacy_c = _legacy_committed_fingerprint(written)
        gitio._COMMITTED_FP_CACHE.clear()
        current_c = gitio._committed_fingerprint(written)
        assert legacy_c == current_c
        assert len(current_c[0]) == 12

        # P1 JSON branch parity, panel writer (identical worktree bytes)
        assert _legacy_panel_fingerprint(written) == gitio._panel_fingerprint(written)

        # P2 raw-fallback branch parity, both writers
        assert _legacy_committed_fingerprint(raw_name) == (
            hashlib.sha256(raw_bytes).hexdigest()[:12],
            None,
        )
        assert _legacy_panel_fingerprint(raw_name) == gitio._panel_fingerprint(raw_name)

        # P3 absent branch parity, both writers
        assert _legacy_committed_fingerprint(absent) == ("", None)
        assert _legacy_panel_fingerprint(absent) == ("", None)
        assert gitio._committed_fingerprint(absent) == ("", None)
        assert gitio._panel_fingerprint(absent) == ("", None)

        # P4 HEAD-state sensitivity parity: swap the payload at HEAD — both
        # generations must move to the SAME new pair (same noticed delta).
        _reset_gitio_state(m5_repo_web)
        _write_and_commit(m5_repo_web, {f"{written}.json": bytes_b})
        legacy_c2 = _legacy_committed_fingerprint(written)
        gitio._COMMITTED_FP_CACHE.clear()
        current_c2 = gitio._committed_fingerprint(written)
        assert legacy_c2 == current_c2
        assert (_legacy_panel_fingerprint(written) == gitio._panel_fingerprint(written))
    finally:
        WEB = orig_web
        gitio.WEB = orig_gitio_web
        gitio._COMMITTED_FP_CACHE.clear()
        gitio._HEAD_READER.close()
