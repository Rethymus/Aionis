"""Metamorphic batch — MR-M2 dict insertion-order insensitivity (B serialization class).

Registry: reports/design/2026-12-10-pbt-registry-draft.md — NEW metamorphic
relation of this batch (no historical pit ID; registered here as MR-M2),
anchored on class B serialization and on the pinned PBT-32 dual-writer entry
(【已钉】 tests/test_property_fingerprint_equivalence.py) whose
``sort_keys=True`` canonical re-serialization
(scripts/export/gitio.py:181-182, :203-204) is the mechanism this relation
holds accountable. Contrast with PBT-26: THERE row order was semantic
BY DESIGN (last-row-wins tie-break); HERE key insertion order is semantic
NOISE that the fingerprint protocol exists to erase.

Metamorphic relation (transform T, oracle R): rebuild the SAME payload under
a DIFFERENT dict key-insertion order — permuted at the top level AND inside
every nested dict (list order is NEVER touched: JSON arrays are ordered, so
element permutation would change the payload, not its serialization). The
exporter write path does NOT sort (``json.dumps(payload, indent=2)``,
scripts/export/panels_picks.py:125/:403), so construction order is
byte-visible in the artifact; the registry pipeline (parse + pop
snapshot_ts + dumps(sort_keys=True, ensure_ascii=False) + sha256[:12]) must
make it invisible:

  P1 CANONICAL-TEXT INVARIANCE — canonical text of the permuted construction
     is IDENTICAL to the original construction's (the permutation changes
     bytes, never the canonical text).
  P2 PANEL-WRITER INVARIANCE — ``export.gitio._panel_fingerprint`` over
     order-A bytes and order-B bytes yields the IDENTICAL (sha, as_of): two
     export runs that differ only in dict construction order must never
     register a phantom "changed" row (the as_of/snapshot_ts freshness
     signals stay byte-honest separately).
  P3 COMMITTED-WRITER INVARIANCE — the same holds for
     ``export.gitio._committed_fingerprint`` across an amended commit that
     swaps order-A bytes for order-B bytes (HEAD-history rewrites of
     construction order cannot fabricate or erase registry deltas).

Mechanics: REAL throwaway git repo (module-scoped tmp_path_factory fixture),
worktree committed + amended per example, gitio per-run state reset per
example (fresh cat-file child). Deterministic deep-shuffle via a
hypothesis-drawn seed + random.Random (H6-compatible under the
derandomize=True default profile, max_examples=75).

SCOPE (PBT-26-precedent scoping, honest boundary): the (sha, as_of)-pair
invariance holds while ``as_of`` is a SCALAR — the domain of every real
panel (date/timestamp strings). A structured ``as_of`` keeps the sha
permutation-blind but its REPORT goes insertion-order sensitive
(``str(as_of)`` at scripts/export/gitio.py:183 reprs dicts in construction
order). The gap is pinned by ``test_as_of_structured_gap_record`` in
tests/test_property_metamorphic_json_reserialize_identity.py (MR-M1); a
future as_of canonicalization turns that pin red and lifts this scope.
"""
from __future__ import annotations

import json
import random
import subprocess
import sys
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

_SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import export.gitio as gitio

# ---------------------------------------------------------------------------
# Strategies: JSON-round-trippable panel payload families (string-keyed dicts,
# nested dicts included so the permutation hits deep levels too).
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
# nested containers via st.recursive — the deep shuffle needs nested dicts
_JSON_CONTAINER = st.recursive(
    _JSON_VALUE,
    lambda child: st.one_of(
        st.lists(child, max_size=3),
        st.dictionaries(st.text(alphabet="abc_", max_size=6), child, max_size=3),
    ),
    max_leaves=12,
)
_PANEL_DICTS = st.dictionaries(
    keys=st.one_of(
        st.sampled_from(["as_of", "generated_at", "value", "note", "level"]),
        st.text(alphabet="xyz_", min_size=2, max_size=6),
    ),
    values=_JSON_CONTAINER,
    min_size=2,  # >=2 keys so the permutation transform is non-trivial
    max_size=6,
)
_SNAP_TS = st.text(alphabet="0123456789T:-+Z.abc", min_size=8, max_size=24)
_PANEL_NAME = st.text(alphabet="abcdefgh", min_size=1, max_size=6)
# SCALAR as_of only (real panels carry date/timestamp strings); structured
# as_of report sensitivity is MR-M1's gap-record pin, not re-proven here.
_AS_OF = st.one_of(
    st.none(),
    st.booleans(),
    st.integers(min_value=-(10**9), max_value=10**9),
    st.floats(allow_nan=False, allow_infinity=False),
    st.text(
        alphabet=st.characters(codec="utf-8", min_codepoint=32, max_codepoint=0x4FFF),
        max_size=24,
    ),
)


def _deep_shuffle(obj, rng: random.Random):
    """Rebuild ``obj`` with every dict's key-insertion order permuted.

    ``random.Random`` here is a test-local DETERMINISTIC shuffler seeded by a
    hypothesis-drawn integer (H6-reproducible under the derandomize profile)
    — no cryptographic use (Mimosa weak-random note is a false positive for
    this surface). Dicts are unordered in JSON, so the permutation is a
    semantic no-op by construction; lists keep their element order and all
    scalars pass through untouched."""
    if isinstance(obj, dict):
        keys = list(obj.keys())
        rng.shuffle(keys)
        return {k: _deep_shuffle(obj[k], rng) for k in keys}
    if isinstance(obj, list):
        return [_deep_shuffle(v, rng) for v in obj]
    return obj


@pytest.fixture(scope="module")
def m2_repo_web(tmp_path_factory) -> Path:
    """One throwaway git repo per module; yields its web/src/data/aionis."""
    root = tmp_path_factory.mktemp("m2_insertion_order_repo")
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
    _git("config", "user.email", "m2-insertion-order@example.invalid")
    _git("config", "user.name", "MR-M2 Insertion-Order Probe")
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
    args = ["commit", "-m", "m2 probe"]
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
    as_of_value=_AS_OF,
    snap=_SNAP_TS,
    seed=st.integers(min_value=0, max_value=2**32 - 1),
    written=_PANEL_NAME,
)
def test_insertion_order_invariance_invariants(
    m2_repo_web: Path,
    payload: dict,
    as_of_value,
    snap: str,
    seed: int,
    written: str,
) -> None:
    """MR-M2: P1 canonical-text invariance + P2 panel-writer invariance +
    P3 committed-writer invariance under deep key-insertion permutation."""
    body_a = dict(payload)
    body_a["as_of"] = as_of_value  # scalar freshness signal (see SCOPE note)
    body_a["snapshot_ts"] = snap
    body_b = _deep_shuffle(body_a, random.Random(seed))

    # transform sanity: same payload, candidate-different construction order
    # (equal canonical text asserted below is the ORACLE, not an assumption;
    # the shuffle is deterministic per seed so this example is reproducible).
    assert body_b == body_a  # dict __eq__ is order-blind: semantic identity

    text_a = json.dumps(body_a, indent=2)  # exporter shape: order visible
    text_b = json.dumps(body_b, indent=2)
    bytes_a = text_a.encode("utf-8")
    bytes_b = text_b.encode("utf-8")

    # P1 canonical-text invariance
    canon_a = json.dumps(json.loads(bytes_a), sort_keys=True, ensure_ascii=False)
    canon_b = json.dumps(json.loads(bytes_b), sort_keys=True, ensure_ascii=False)
    assert canon_a == canon_b

    orig_web = gitio.WEB
    try:
        # P2 panel-writer invariance across the two construction orders
        _reset_gitio_state(m2_repo_web)
        (m2_repo_web / f"{written}.json").write_bytes(bytes_a)
        fp_a = gitio._panel_fingerprint(written)
        assert len(fp_a[0]) == 12

        _reset_gitio_state(m2_repo_web)
        (m2_repo_web / f"{written}.json").write_bytes(bytes_b)
        fp_b = gitio._panel_fingerprint(written)
        assert fp_a == fp_b

        # P3 committed-writer invariance: commit order A, amend to order B —
        # the HEAD fingerprint must be untouched by the permutation.
        _reset_gitio_state(m2_repo_web)
        _write_and_commit(m2_repo_web, {f"{written}.json": bytes_a})
        cfp_a = gitio._committed_fingerprint(written)
        assert cfp_a == fp_a  # panel vs committed dual-writer identity (PBT-32 P1)

        _reset_gitio_state(m2_repo_web)
        _write_and_commit(m2_repo_web, {f"{written}.json": bytes_b})
        cfp_b = gitio._committed_fingerprint(written)
        assert cfp_a == cfp_b
    finally:
        gitio.WEB = orig_web
        gitio._COMMITTED_FP_CACHE.clear()
        gitio._HEAD_READER.close()
