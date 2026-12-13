"""Metamorphic batch — MR-M1 panel JSON re-serialization identity (B serialization class).

Registry: reports/design/2026-12-10-pbt-registry-draft.md — NEW metamorphic
relation of this batch (no historical pit ID; registered here as MR-M1),
anchored on class B serialization (PBT-02 strict-JSON gate area) and on the
pinned fingerprint entry PBT-32 (class H, 【已钉】
tests/test_property_fingerprint_equivalence.py) whose canonical
re-serialization pipeline IS the transform under test.

Metamorphic relation (transform T, oracle R): the what-changed registry is
defined over PAYLOADS, not over on-disk bytes. The exporters serialize with
``json.dumps(payload, indent=2)`` — insertion order preserved, ensure_ascii
default, trailing shape up to the caller (scripts/export/panels_picks.py:125,
:403) — while both fingerprint writers re-parse the bytes and hash
``json.dumps(payload, sort_keys=True, ensure_ascii=False)`` with
``snapshot_ts`` popped (scripts/export/gitio.py:178-186 committed side,
:199-208 panel side). Therefore, for ANY payload P and ANY re-serialization
variant V of P (indent width, key order, ensure_ascii, trailing newline),
all of the following must hold — the transform "change how the bytes were
written" must not move the oracle:

  P1 SEMANTIC IDENTITY — every variant parses back to P exactly
     (json.loads(V(P)) == P).
  P2 CANONICAL-TEXT IDENTITY — the canonical re-serialization of every
     variant is the SAME string: canonical(V(P)) is constant over V (the
     writer's dumper settings are erased by parse + sort_keys + ensure_ascii
     =False).
  P3 PANEL-WRITER FINGERPRINT IDENTITY — ``export.gitio._panel_fingerprint``
     over a file holding V(P) yields the IDENTICAL (sha, as_of) for every
     variant V. Last night's dumper settings are invisible to the registry.
  P4 COMMITTED-WRITER FINGERPRINT IDENTITY — the same holds for
     ``export.gitio._committed_fingerprint`` across amended commits holding
     different variants of P (HEAD blob re-serialization is variant-blind).
  P5 FIXED POINT — canonical bytes are a fixed point of the pipeline:
     canonical(parse(canonical)) == canonical, bit-identical.

Mechanics: REAL throwaway git repo (module-scoped tmp_path_factory fixture),
worktree committed + amended per example, gitio per-run state reset per
example (long-lived cat-file child closed for fresh HEAD resolution). No
mocking of gitio internals. H6-compatible via the deterministic profile in
tests/conftest.py (derandomize=True, max_examples=75).

SCOPE (PBT-26-precedent scoping + gap record, honest boundary): the
identity holds for the (sha, as_of) PAIR only while ``as_of`` is a SCALAR —
the domain of every real panel (date/timestamp strings). A structured
``as_of`` value keeps the sha variant-blind but its REPORT goes
insertion-order sensitive (``str(as_of)`` at scripts/export/gitio.py:183
reprs dicts in construction order). ``test_as_of_structured_gap_record``
pins that gap today; a future change that canonicalizes as_of before
stringification turns it red and lifts the scope (fix must not land
silently).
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
# Strategies: JSON-round-trippable panel payload families (same domain as the
# PBT-32 module: no NaN/Inf, utf-8-encodable text incl. CJK, string keys).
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
# SCALAR as_of only (real panels carry date/timestamp strings): a structured
# as_of keeps the SHA variant-blind but its str() report is insertion-order
# sensitive — that gap is pinned by test_as_of_structured_gap_record below.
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


@pytest.fixture(scope="module")
def m1_repo_web(tmp_path_factory) -> Path:
    """One throwaway git repo per module; yields its web/src/data/aionis."""
    root = tmp_path_factory.mktemp("m1_reserialize_repo")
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
    _git("config", "user.email", "m1-reserialize@example.invalid")
    _git("config", "user.name", "MR-M1 Reserialize Probe")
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
    args = ["commit", "-m", "m1 probe"]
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


def _variants(body: dict) -> list[bytes]:
    """The re-serialization variant family V for one payload ``body``.

    v_exporter = the ACTUAL exporter write shape (indent=2, insertion order,
    ensure_ascii default True — panels_picks.py:125/:403 pattern); v_compact /
    v_sorted / v_sorted_ascii / v_indent4 = legal alternative dumper choices;
    v_newline = trailing-newline variant. All UTF-8 (encoding is PBT-01's
    pinned surface, not this relation)."""
    return [
        json.dumps(body, indent=2).encode("utf-8"),  # exporter shape
        json.dumps(body).encode("utf-8"),  # compact default
        json.dumps(body, sort_keys=True, ensure_ascii=False).encode("utf-8"),  # canonical
        json.dumps(body, indent=2, sort_keys=True).encode("utf-8"),
        json.dumps(body, indent=4).encode("utf-8"),
        (json.dumps(body, indent=2) + "\n").encode("utf-8"),
    ]


@given(
    payload=_PANEL_DICTS,
    as_of_value=_AS_OF,
    snap_a=_SNAP_TS,
    snap_b=_SNAP_TS,
    written=_PANEL_NAME,
    absent=_PANEL_NAME,
)
def test_reserialize_identity_invariants(
    m1_repo_web: Path,
    payload: dict,
    as_of_value,
    snap_a: str,
    snap_b: str,
    written: str,
    absent: str,
) -> None:
    """MR-M1: P1/P2 canonical-text identity + P3/P4 variant-blind
    fingerprints on both writers + P5 canonical fixed point."""
    assume(snap_a != snap_b)
    assume(written.lower() != absent.lower())

    body = dict(payload)
    body["as_of"] = as_of_value  # scalar freshness signal (see SCOPE note)
    body["snapshot_ts"] = snap_a
    variants = _variants(body)

    # P1 semantic identity: every variant parses back to the SAME payload.
    for raw in variants:
        assert json.loads(raw) == body

    # P2 canonical-text identity: parse + sort_keys + ensure_ascii=False is
    # constant over the whole variant family.
    canonical_texts = {
        json.dumps(json.loads(raw), sort_keys=True, ensure_ascii=False) for raw in variants
    }
    assert len(canonical_texts) == 1
    canonical = canonical_texts.pop()
    expected_sha_text = json.dumps(body, sort_keys=True, ensure_ascii=False)
    assert canonical == expected_sha_text

    orig_web = gitio.WEB
    try:
        # P3 panel-writer fingerprint identity over the variant family.
        _reset_gitio_state(m1_repo_web)
        shas: set[tuple[str, str | None]] = set()
        for raw in variants:
            (m1_repo_web / f"{written}.json").write_bytes(raw)
            gitio._COMMITTED_FP_CACHE.clear()  # names are per-variant files
            shas.add(gitio._panel_fingerprint(written))
        assert len(shas) == 1
        sha_a, as_of_a = shas.pop()
        assert len(sha_a) == 12

        # P5 fixed point: re-canonicalizing the canonical bytes is a no-op.
        canonical_bytes = expected_sha_text.encode("utf-8")
        assert json.dumps(json.loads(canonical_bytes), sort_keys=True, ensure_ascii=False) == (
            expected_sha_text
        )

        # P4 committed-writer fingerprint identity: commit the exporter-shape
        # variant, then amend with the canonical-shape variant — the HEAD
        # fingerprint must not move across the re-serialization transform.
        _reset_gitio_state(m1_repo_web)
        _write_and_commit(m1_repo_web, {f"{written}.json": variants[0]})
        sha_c1, as_of_c1 = gitio._committed_fingerprint(written)
        assert sha_c1 == sha_a  # panel file and HEAD blob carry variant-equal payloads
        assert as_of_c1 == as_of_a

        _reset_gitio_state(m1_repo_web)
        _write_and_commit(m1_repo_web, {f"{written}.json": variants[2]})
        sha_c2, as_of_c2 = gitio._committed_fingerprint(written)
        assert (sha_c2, as_of_c2) == (sha_c1, as_of_c1)

        # snapshot_ts is popped before hashing: moving ONLY it (the PBT-32
        # exempt key) stays variant-blind too — control arm for the identity.
        # Derived from ``body`` (as_of-stamped), not raw ``payload``, so the
        # ONLY delta vs body_a is snapshot_ts.
        body_b = dict(body)
        body_b["snapshot_ts"] = snap_b
        bytes_b_exporter = json.dumps(body_b, indent=2).encode("utf-8")
        _reset_gitio_state(m1_repo_web)
        _write_and_commit(m1_repo_web, {f"{written}.json": bytes_b_exporter})
        sha_c3, as_of_c3 = gitio._committed_fingerprint(written)
        assert sha_c3 == sha_a
        assert as_of_c3 == as_of_a

        # absent panel: neither writer sees anything (honest null, unchanged).
        assert gitio._committed_fingerprint(absent) == ("", None)
        assert gitio._panel_fingerprint(absent) == ("", None)
    finally:
        gitio.WEB = orig_web
        gitio._COMMITTED_FP_CACHE.clear()
        gitio._HEAD_READER.close()


def test_as_of_structured_gap_record(m1_repo_web: Path) -> None:
    """Deterministic gap-record pin (PBT-26 前瞻自升级 precedent).

    TODAY: a structured (dict) ``as_of`` keeps the SHA variant-blind, but its
    REPORT via ``str(as_of)`` (scripts/export/gitio.py:183) is
    insertion-order sensitive — the exporter-order serialization and the
    sorted-order serialization of the SAME payload yield different as_of
    strings. This pin asserts that gap EXISTS; a change that canonicalizes
    as_of before stringification makes the second assertion RED and forces
    the MR-M1 scope note to be lifted (fix must not land silently)."""
    body = {"as_of": {"b": 1, "a": 2}, "value": 3, "snapshot_ts": "2026-12-13T00:00:00Z"}
    bytes_exporter_order = json.dumps(body, indent=2).encode("utf-8")  # {'b','a'} order
    bytes_sorted_order = json.dumps(body, sort_keys=True, indent=2).encode("utf-8")
    assert json.loads(bytes_exporter_order) == json.loads(bytes_sorted_order)  # same payload

    orig_web = gitio.WEB
    try:
        _reset_gitio_state(m1_repo_web)
        (m1_repo_web / "gap_record.json").write_bytes(bytes_exporter_order)
        sha_order, as_of_order = gitio._panel_fingerprint("gap_record")
        (m1_repo_web / "gap_record.json").write_bytes(bytes_sorted_order)
        sha_sorted, as_of_sorted = gitio._panel_fingerprint("gap_record")

        # the SHA stays variant-blind even for a structured as_of ...
        assert sha_order == sha_sorted
        # ... but the REPORT is order-sensitive today (the recorded gap)
        assert as_of_order == "{'b': 1, 'a': 2}"
        assert as_of_sorted == "{'a': 2, 'b': 1}"
        assert as_of_order != as_of_sorted
    finally:
        gitio.WEB = orig_web
        gitio._COMMITTED_FP_CACHE.clear()
        gitio._HEAD_READER.close()
