"""PBT module — PBT-17 run_ts same-second collision (INV-19b, fix in F1a).

Registry: reports/design/2026-12-10-pbt-registry-draft.md PBT-17 (class F,
pin status 【无钉(HEAD)→in-flight】; ranked #5 in section 15). Historical
wound: ``run_ts = now(UTC).strftime(second-resolution)`` gave two concurrent
replay_blackbox processes (schtasks cadence + a manual catch-up run) the
SAME ``runs/<ts>-t1/`` directory, and the later ``_write_jsonl_header`` — a
whole-file ``write_text`` — silently DESTROYED the earlier process's month
records (LLM original replies, not regenerable; the month then vanished
from the cursor and got re-answered). Fix landed in 4795bffb2a: the new
``replay_blackbox._claim_run_dir`` claims the directory with a bare
``mkdir()`` (O_EXCL semantics — atomic at the OS layer), and on collision
the loser retries with a ``uuid4().hex[:8]`` tail; the suffixed name still
``endswith("-t1")`` so the t1_advance presence-cursor (scanning ``*-t1``
dirs) keeps counting it. The fixed manual pins live in
tests/test_replay_blackbox.py:446-469; THIS module stress-tests the claim
protocol under real thread races and at the retry-depth boundary.

Property statements held under random process counts, run timestamps and
base directories:
  P1 CONSERVATION + UNIQUENESS — N concurrent claimants (2..8 real threads,
    same run_ts) produce EXACTLY N directories: no directory lost (count
    conserved), no two claimants share one directory (an O_EXCL winner per
    name), every returned path exists.
  P2 NAME SHAPE — exactly ONE claim owns the plain ``<run_ts>-<tier>`` name;
    every other claimant holds ``<run_ts>-<8hex>-<tier>``; ALL names end
    with ``-<tier>`` (the t1_advance cursor contract).
  P3 SERIAL VERBATIM — the legal single-process path is unchanged: claims
    for distinct run_ts return exactly the predicted plain names (zero
    suffix), across tiers and across timestamps with no cross-clobber.
  P4 RETRY-DEPTH BOUNDARY / FAIL-CLOSED EXHAUSTION — the collision retry
    loop draws FRESH uuid4-hex names, so claims keep succeeding with a new
    distinct directory no matter how many same-second claimants went
    before (0..8 pre-claims swept); the exhaustion backstop itself — 8
    consecutive retry collisions — is exercised deterministically by
    forcing the uuid source to a fixed colliding value, and must raise
    ReplayError: never a duplicate return, never an overwrite, existing
    archives untouched.

Mechanics: real ``concurrent.futures`` threads against a fresh per-example
scratch base directory (module-scoped tmp root + per-example leaf); the
atomicity being pinned lives in the OS mkdir, so the race is genuine, yet
the property is interleaving-independent. Zero network, zero real
``runs/`` touches. H6-compatible via the deterministic profile in
tests/conftest.py (derandomize=True) — thread scheduling stays
nondeterministic by nature, but every property above holds under ANY
interleaving.
"""
from __future__ import annotations

import re
import sys
from concurrent.futures import ThreadPoolExecutor
from itertools import count
from pathlib import Path
from unittest.mock import patch

import pytest
from hypothesis import given
from hypothesis import strategies as st

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(_SCRIPTS))

import replay_blackbox as rb

_EXAMPLE = count()

_SUFFIXED_RE = r"^{ts}-[0-9a-f]{{8}}-{tier}$"


@pytest.fixture(scope="module")
def scratch_root(tmp_path_factory) -> Path:
    return tmp_path_factory.mktemp("pbt17_run_dirs")


def _fresh_base(root: Path, leaf: str) -> Path:
    d = root / f"base-{next(_EXAMPLE)}-{leaf}"
    d.mkdir(parents=True)
    return d


@st.composite
def _ts_case(draw) -> tuple:
    """A second-resolution UTC timestamp string, replay_blackbox's run_ts."""
    secs = draw(st.integers(min_value=0, max_value=86399))
    h, m, s = secs // 3600, (secs % 3600) // 60, secs % 60
    return f"20261210-{h:02d}{m:02d}{s:02d}"


@given(
    n_procs=st.integers(min_value=2, max_value=8),
    run_ts=_ts_case(),
    tier=st.sampled_from(["t1", "t0"]),
    leaf=st.text(alphabet="abcdefgh", min_size=1, max_size=8),
)
def test_property_concurrent_claims_conserved(
    scratch_root: Path, n_procs: int, run_ts: str, tier: str, leaf: str,
) -> None:
    """PBT-17 P1+P2: N same-second concurrent claims → N distinct live
    directories, exactly one plain name, suffix shape preserved."""
    out_dir = _fresh_base(scratch_root, leaf)
    with ThreadPoolExecutor(max_workers=n_procs) as pool:
        claimed = list(pool.map(
            lambda _: rb._claim_run_dir(out_dir, run_ts, tier),
            range(n_procs),
        ))

    # P1 — count conserved, no collisions, everything exists
    assert len(claimed) == n_procs
    assert len(set(claimed)) == n_procs, "two processes shared one run dir"
    for d in claimed:
        assert d.is_dir()
    runs = out_dir / "runs"
    assert len(list(runs.iterdir())) == n_procs  # nothing lost, nothing extra

    # P2 — exactly one plain-name owner; losers hold uuid-suffixed dirs
    plain = runs / f"{run_ts}-{tier}"
    assert sum(1 for d in claimed if d == plain) == 1
    pattern = re.compile(_SUFFIXED_RE.format(ts=re.escape(run_ts), tier=tier))
    for d in claimed:
        assert d.name.endswith(f"-{tier}")  # t1_advance cursor contract
        if d != plain:
            assert pattern.match(d.name), f"unexpected suffix shape: {d.name}"


@given(
    run_ts_list=st.lists(_ts_case(), min_size=2, max_size=5, unique=True),
    tier=st.sampled_from(["t1", "t0"]),
    leaf=st.text(alphabet="abcdefgh", min_size=1, max_size=8),
)
def test_property_serial_claims_verbatim(
    scratch_root: Path, run_ts_list: list[str], tier: str, leaf: str,
) -> None:
    """PBT-17 P3: the legal single-process path keeps the historical
    predictable name — zero suffix — for every distinct run_ts."""
    out_dir = _fresh_base(scratch_root, leaf)
    for run_ts in run_ts_list:
        d = rb._claim_run_dir(out_dir, run_ts, tier)
        assert d == out_dir / "runs" / f"{run_ts}-{tier}"
        assert d.is_dir()
    # distinct seconds never interfere: every claimed dir survives verbatim
    names = {d.name for d in (out_dir / "runs").iterdir()}
    assert names == {f"{ts}-{tier}" for ts in run_ts_list}


@given(
    n_pre=st.integers(min_value=0, max_value=8),
    run_ts=_ts_case(),
    leaf=st.text(alphabet="abcdefgh", min_size=1, max_size=8),
)
def test_property_claim_retry_never_exhausts_at_realistic_depth(
    scratch_root: Path, n_pre: int, run_ts: str, leaf: str,
) -> None:
    """PBT-17 P4a: the retry loop draws FRESH random suffixes, so claimant
    #(n_pre+2) still wins a NEW distinct directory after 1 plain + n_pre
    suffixed same-second claims (sweep n_pre = 0..8) — the archive can only
    grow, never share or overwrite."""
    out_dir = _fresh_base(scratch_root, leaf)
    claimed = [rb._claim_run_dir(out_dir, run_ts, "t1") for _ in range(1 + n_pre)]
    assert len(set(claimed)) == 1 + n_pre
    extra = rb._claim_run_dir(out_dir, run_ts, "t1")
    assert extra not in claimed and extra.is_dir()
    assert extra.name.endswith("-t1")  # cursor contract survives retries too
    runs = out_dir / "runs"
    assert len(list(runs.iterdir())) == 2 + n_pre  # count conserved


def test_claim_exhaustion_backstop_fails_closed(tmp_path: Path) -> None:
    """PBT-17 P4b (deterministic): the pathological backstop — 8 consecutive
    retry collisions, forced by pinning the uuid source to a fixed value
    whose suffix is already claimed — must raise ReplayError (fail-closed):
    no duplicate returned, no directory created or destroyed."""
    run_ts = "20261210-120000"
    runs = tmp_path / "runs"
    (runs / f"{run_ts}-t1").mkdir(parents=True)  # the plain name, pre-claimed
    (runs / f"{run_ts}-deadbeef-t1").mkdir()    # the forced retry target

    class _FixedUuid:
        hex = "deadbeef" + "0" * 24  # .hex[:8] == "deadbeef" forever

    with patch.object(rb.uuid, "uuid4", return_value=_FixedUuid()):
        with pytest.raises(rb.ReplayError):
            rb._claim_run_dir(tmp_path, run_ts, "t1")
    assert len(list(runs.iterdir())) == 2  # fail-closed: no litter, no clobber
