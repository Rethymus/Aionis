"""PBT pilot — PBT-32 fingerprint dual-writer equivalence (INV-13 ops).

Registry: reports/design/2026-12-10-pbt-registry-draft.md PBT-32 (class H,
pin status 【无钉】): the panel fingerprint protocol is written TWICE —
``export.gitio._committed_fingerprint`` (HEAD blob) and
``export.gitio._panel_fingerprint`` (working-tree file) — each with its own
copy of the ``snapshot_ts`` pop + canonical re-serialization + sha256[:12]
pipeline. A single-sided edit to one copy's exempt set silently exempts real
changes (or, on the other side, fabricates diffs). Grep of tests/ at
registration time: zero hits.

Property statements held under random panel payloads:
  P1 EQUIVALENCE — when the working-tree file bytes equal the HEAD-committed
     blob bytes for the same panel name, both fingerprint functions return the
     IDENTICAL (sha, as_of) pair. The two writers are one protocol, not two.
  P2 VOLATILITY STABILITY — for dict-root payloads, altering ONLY snapshot_ts
     never changes the sha (it is the sole exempt key); as_of stays reported
     and unchanged. (List roots are covered by P4, where the raw-bytes
     fallback intentionally does move.)
  P3 INJECTIVITY — two dict payloads differing in any NON-exempt field yield
     DIFFERENT shas (no collision in the 12-hex truncation over the generated
     domain). This is also the single-sided pop-set tripwire: the generator
     plants ``as_of``/``generated_at``-class volatile keys, so an edit that
     pops such a key in one writer only breaks P1 for those payloads.
  P4 DICT-ONLY POP — a JSON root of type list has no ``pop``; both writers
     must take the IDENTICAL raw-bytes fallback (sha256(raw)[:12], as_of=None)
     — never crash, never diverge.
  P5 ABSENT PANEL — a name with neither a committed blob nor a file yields
     ("", None) from both writers, identically.

Mechanics: each hypothesis example runs against a REAL throwaway git repo
(module-scoped tmp_path_factory fixture) whose working tree is committed (and
amended per example) — no mocking of gitio internals; the long-lived
cat-file batch child is torn down per example for fresh HEAD resolution and
cache hygiene. H6-compatible via the deterministic profile registered in
tests/conftest.py (derandomize=True).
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
# Strategies: JSON-round-trippable panel payload families.
# ---------------------------------------------------------------------------
_JSON_VALUE = st.one_of(
    st.none(),
    st.booleans(),
    st.integers(min_value=-(10**9), max_value=10**9),
    st.floats(allow_nan=False, allow_infinity=False),
    # printable ASCII + CJK range, utf-8 encodable: exercises the
    # ensure_ascii=False / utf-8 round-trip path of both writers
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
# sampled_from keeps the volatile-candidate keys (as_of / generated_at) dense in
# the generated payloads — that density is what makes a single-sided pop-set
# edit (PBT-32's actual failure mode) detectable by P1.
_PANEL_DICTS = st.dictionaries(
    keys=st.one_of(
        st.sampled_from(["as_of", "generated_at", "value", "note", "level"]),
        st.text(alphabet="xyz_", min_size=1, max_size=6),
    ),
    values=_JSON_CONTAINER,
    max_size=6,
)
_SNAP_TS = st.text(alphabet="0123456789T:-+Z.abc", min_size=8, max_size=24)
_PANEL_NAME = st.text(alphabet="abcdefgh", min_size=1, max_size=6)


@pytest.fixture(scope="module")
def fp_repo_web(tmp_path_factory) -> Path:
    """One throwaway git repo per test module; yields its web/src/data/aionis."""
    root = tmp_path_factory.mktemp("pbt32_fp_repo")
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
    _git("config", "user.email", "pbt-fingerprint@example.invalid")
    _git("config", "user.name", "PBT Fingerprint Probe")
    yield web
    # the long-lived cat-file child must not hold a cwd that is about to vanish
    gitio._HEAD_READER.close()


def _git_head_exists(web: Path) -> bool:
    root = web.parent.parent.parent
    proc = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "--verify", "HEAD"],
        capture_output=True,
    )
    return proc.returncode == 0


def _write_and_commit(web: Path, files: dict[str, bytes]) -> None:
    """Stage ``files`` and commit — the initial commit, amended thereafter.

    Amending keeps HEAD pointing at exactly the current example's tree without
    growing history (the probe repo only ever needs one committed snapshot).
    The worktree is purged first so each example's commit contains ONLY that
    example's panels — an "absent" panel name is truly absent from HEAD."""
    root = web.parent.parent.parent
    for stale in web.glob("*.json"):
        stale.unlink()
    for rel, raw in files.items():
        (web / rel).write_bytes(raw)
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True, capture_output=True)
    args = ["commit", "-m", "pbt32 probe"]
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
    list_root=st.lists(_JSON_VALUE, max_size=4),
    snap_a=_SNAP_TS,
    snap_b=_SNAP_TS,
    written=_PANEL_NAME,
    absent=_PANEL_NAME,
)
def test_fingerprint_dual_writer_invariants(
    fp_repo_web: Path,
    payload: dict,
    list_root: list,
    snap_a: str,
    snap_b: str,
    written: str,
    absent: str,
) -> None:
    """PBT-32: P1 equivalence + P2 snapshot_ts stability + P3 injectivity +
    P4 dict-only pop + P5 absent-panel, under random panel payloads."""
    assume(snap_a != snap_b)
    assume(written.lower() != absent.lower())

    # suffixed names are disjoint from ``written`` (alphabet has no "_") and
    # from each other on any filesystem (all-lowercase)
    list_name = f"{written}_list"
    mut_name = f"{written}_mut"

    body_a = dict(payload)
    body_a["snapshot_ts"] = snap_a
    body_b = dict(payload)
    body_b["snapshot_ts"] = snap_b
    mut = dict(body_a)
    mut["__mut_probe__"] = True  # 13 chars > any generated text key -> unique key

    bytes_a = json.dumps(body_a, sort_keys=True, ensure_ascii=False).encode("utf-8")
    bytes_b = json.dumps(body_b, sort_keys=True, ensure_ascii=False).encode("utf-8")
    bytes_mut = json.dumps(mut, sort_keys=True, ensure_ascii=False).encode("utf-8")
    bytes_list = json.dumps(list_root, ensure_ascii=False).encode("utf-8")

    orig_web = gitio.WEB
    try:
        # ---- commit A: dict(snap_a) + mutated dict + list root -------------
        _reset_gitio_state(fp_repo_web)
        _write_and_commit(
            fp_repo_web,
            {
                f"{written}.json": bytes_a,
                f"{mut_name}.json": bytes_mut,
                f"{list_name}.json": bytes_list,
            },
        )

        # P1 + P5 at commit A
        sha_a_committed, as_of_c = gitio._committed_fingerprint(written)
        sha_a_panel, as_of_p = gitio._panel_fingerprint(written)
        assert sha_a_committed == sha_a_panel
        assert as_of_c == as_of_p
        assert len(sha_a_committed) == 12

        # P3 injectivity: mutated payload -> different sha, on BOTH writers
        sha_mut_c, as_of_mc = gitio._committed_fingerprint(mut_name)
        sha_mut_p, as_of_mp = gitio._panel_fingerprint(mut_name)
        assert sha_mut_c == sha_mut_p
        assert sha_mut_c != sha_a_committed
        assert as_of_mc == as_of_mp

        # P4 dict-only pop: list root -> identical raw-bytes fallback, no crash
        sha_list_c, as_of_lc = gitio._committed_fingerprint(list_name)
        sha_list_p, as_of_lp = gitio._panel_fingerprint(list_name)
        expected_raw = hashlib.sha256(bytes_list).hexdigest()[:12]
        assert sha_list_c == sha_list_p == expected_raw
        assert as_of_lc is None and as_of_lp is None

        # P5 absent panel: neither HEAD blob nor file
        assert gitio._committed_fingerprint(absent) == ("", None)
        assert gitio._panel_fingerprint(absent) == ("", None)

        # ---- commit B (amended): ONLY snapshot_ts moved --------------------
        _reset_gitio_state(fp_repo_web)
        _write_and_commit(fp_repo_web, {f"{written}.json": bytes_b})
        sha_b_committed, as_of_b_c = gitio._committed_fingerprint(written)
        sha_b_panel, as_of_b_p = gitio._panel_fingerprint(written)
        assert sha_b_committed == sha_b_panel  # P1 again on the amended tree
        assert as_of_b_c == as_of_b_p
        # P2: snapshot_ts volatility never moves the dict-root sha
        assert sha_b_committed == sha_a_committed
        assert as_of_b_c == as_of_c
    finally:
        gitio.WEB = orig_web
        gitio._COMMITTED_FP_CACHE.clear()
        gitio._HEAD_READER.close()
