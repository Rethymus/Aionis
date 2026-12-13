"""Metamorphic batch — MR-M3 fingerprint sensitivity directionality (H monitoring class).

Registry: reports/design/2026-12-10-pbt-registry-draft.md — NEW metamorphic
relation of this batch (no historical pit ID; registered here as MR-M3). It
is the DIRECTIONAL REINFORCEMENT of pinned PBT-32 (【已钉】
tests/test_property_fingerprint_equivalence.py): PBT-32's P2/P3 pin the
exempt arm (snapshot_ts alone never moves the sha) and an add-hoc-key
injectivity arm; MR-M3 closes the converse over RANDOM key sets — the
fingerprint must be sensitive to EXACTLY the non-exempt payload content, in
both directions, so a silent pop-set edit on one writer
(scripts/export/gitio.py:180 committed pop, :202 panel pop) can neither
fabricate deltas nor exempt real ones.

Metamorphic relation (transform T, oracle R): flip ONE key's value in the
payload — the exempt key ``snapshot_ts`` in the control arm, a random
non-exempt key in the treatment arm (value drawn canonically-different from
the old one) — and hold:

  P1 EXEMPT ARM (control) — flipping ONLY snapshot_ts keeps BOTH writers'
     sha AND the reported as_of unchanged (the volatility channel stays
     registry-invisible).
  P2 NON-EXEMPT ARM (treatment) — flipping ANY non-exempt key of a random
     key set MUST move the sha on BOTH writers
     (``export.gitio._panel_fingerprint`` and
     ``export.gitio._committed_fingerprint``): no payload content outside
     the exempt set can change silently. (sha256 truncation to 12 hex makes
     a collision-over-the-domain event negligible; PBT-32 P3 accepts the
     same framing.)
  P3 DUAL-WRITER SYMMETRY — in both arms, mutated and unmutated payloads
     fingerprint IDENTICALLY across the two writers: the exempt set is
     either exempt on both sides or exempt on neither.

Mechanics: REAL throwaway git repo (module-scoped tmp_path_factory fixture),
both the unmutated and the mutated panel committed in the SAME tree so the
treatment sha is compared at identical HEAD; state reset per example (fresh
cat-file child + cleared memo). Canonical-difference assumption
(``assume``) guarantees the flip changes the canonical text — json.dumps is
injective over the generated string-keyed, NaN/Inf-free domain, so a
text-level change forces a sha-level change. H6-compatible via the
deterministic default profile (derandomize=True, max_examples=75).
"""
from __future__ import annotations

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
# Strategies: JSON-round-trippable panel payload families, snapshot_ts kept
# dense via sampled_from (the exempt-key control arm needs it present often).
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
        st.text(alphabet="xyz_", min_size=2, max_size=6),
    ),
    values=_JSON_CONTAINER,
    min_size=2,  # >=1 non-exempt key must exist for the treatment arm
    max_size=6,
)
_SNAP_TS = st.text(alphabet="0123456789T:-+Z.abc", min_size=8, max_size=24)
_PANEL_NAME = st.text(alphabet="abcdefgh", min_size=1, max_size=6)


@pytest.fixture(scope="module")
def m3_repo_web(tmp_path_factory) -> Path:
    """One throwaway git repo per module; yields its web/src/data/aionis."""
    root = tmp_path_factory.mktemp("m3_sensitivity_repo")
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
    _git("config", "user.email", "m3-sensitivity@example.invalid")
    _git("config", "user.name", "MR-M3 Sensitivity Probe")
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
    args = ["commit", "-m", "m3 probe"]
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


def _canon(value) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False)


@given(
    payload=_PANEL_DICTS,
    snap_a=_SNAP_TS,
    snap_b=_SNAP_TS,
    new_value=_JSON_CONTAINER,
    written=_PANEL_NAME,
)
def test_fingerprint_sensitivity_invariants(
    m3_repo_web: Path,
    payload: dict,
    snap_a: str,
    snap_b: str,
    new_value,
    written: str,
) -> None:
    """MR-M3: P1 exempt arm + P2 non-exempt arm + P3 dual-writer symmetry."""
    assume(snap_a != snap_b)

    body_a = dict(payload)
    body_a["snapshot_ts"] = snap_a

    # ---- treatment arm input: a random NON-exempt key flip --------------
    non_exempt = [k for k in body_a if k != "snapshot_ts"]
    assume(non_exempt)  # payload must carry >=1 non-exempt key
    target = min(non_exempt)  # deterministic pick from the RANDOM key set
    old_value = body_a[target]
    # canonical-difference guard: the flip must change the canonical text
    # (json.dumps injectivity over this domain then forces a sha change)
    assume(_canon(new_value) != _canon(old_value))
    body_mut = dict(body_a)
    body_mut[target] = new_value

    bytes_a = json.dumps(body_a, sort_keys=True, ensure_ascii=False).encode("utf-8")
    bytes_mut = json.dumps(body_mut, sort_keys=True, ensure_ascii=False).encode("utf-8")
    bytes_snapflip = json.dumps(
        {**payload, "snapshot_ts": snap_b}, sort_keys=True, ensure_ascii=False
    ).encode("utf-8")

    # transform sanity: the two arms flip disjoint things
    assert _canon(body_a) != _canon(body_mut)  # treatment changes the text
    assert json.loads(bytes_snapflip) == {**payload, "snapshot_ts": snap_b}

    orig_web = gitio.WEB
    try:
        # ---- tree 1: unmutated + mutated committed side by side -----------
        _reset_gitio_state(m3_repo_web)
        _write_and_commit(
            m3_repo_web,
            {f"{written}.json": bytes_a, "mutprobe.json": bytes_mut},
        )
        sha_a_c, as_of_a_c = gitio._committed_fingerprint(written)
        sha_mut_c, _ = gitio._committed_fingerprint("mutprobe")
        sha_a_p, as_of_a_p = gitio._panel_fingerprint(written)
        sha_mut_p, _ = gitio._panel_fingerprint("mutprobe")

        # P3 dual-writer symmetry on both payloads
        assert sha_a_c == sha_a_p
        assert as_of_a_c == as_of_a_p
        assert sha_mut_c == sha_mut_p

        # P2 treatment: a non-exempt flip MUST move the sha, on both writers
        assert sha_mut_c != sha_a_c
        assert sha_mut_p != sha_a_p

        # P1 control: move ONLY snapshot_ts -> sha AND as_of frozen
        _reset_gitio_state(m3_repo_web)
        _write_and_commit(m3_repo_web, {f"{written}.json": bytes_snapflip})
        sha_b_c, as_of_b_c = gitio._committed_fingerprint(written)
        sha_b_p, as_of_b_p = gitio._panel_fingerprint(written)
        assert sha_b_c == sha_b_p == sha_a_c
        assert as_of_b_c == as_of_b_p == as_of_a_c
    finally:
        gitio.WEB = orig_web
        gitio._COMMITTED_FP_CACHE.clear()
        gitio._HEAD_READER.close()
