"""PBT module — PBT-49 commit-before-result anchoring (INV-01, class K).

Registry: reports/design/2026-12-10-pbt-registry-draft.md PBT-49 (class K,
pin status 【无钉】 at registration; the L3 remediation landed with the
record-once batch fe820b4835, so the surfaces under test are the LIVE
``aionis.eval.ledger_anchor.assert_ledger_anchor`` and the four W-branches
of ``aionis.reporting.results.save_run``), section 15 Top10 rank #9 ->
``tests/test_property_commit_before_result.py``.

Historical wound: ``run_confirmatory`` treated sig/config as trusted
injections and ``ledger_path=None`` as "silently skip the ledger" — nothing
mechanically tied a result to a ``config_committed`` row, so a REPL/notebook
caller could observe out-of-sample metrics from a config that was never
committed (the commit-before-result anchor was aspirational at the API
layer), and the results face had a silent-overwrite path. The properties
below are the four-clause contract, held under random sig/config families:

  A1 NO ANCHOR => REFUSE — a provided ledger without a matching
     ``config_committed`` row (empty / other-sig row / same-sig-but-different
     config — full config equality, not sig-collision-only) raises
     ``LedgerAnchorMissing`` BEFORE any artifact exists (zero run dirs), and
     the anchor is READ-ONLY on every path (ledger bytes never move).
  A2 SIG SELF-CONSISTENCY — ``sig != sha256(canonical config)`` raises
     ``SigConfigMismatch`` (a programming error, never disclosable), even
     when the ledger already carries a matching row.
  A3 DISCLOSED BYPASS — ``ledger_path=None`` refuses by default and refuses
     again with an empty reason; the ONLY bypass is ``allow_unrecorded=True``
     + non-empty ``unrecorded_reason`` -> ``AnchorResult(recorded=False)``
     with ZERO ledger writes (the PHASE_*_NO_LEDGER contract).
  B1-B4 save_run four branches — W1 first write lands ``meta.ledger_recorded``
     faithfully; W2 same-value rerun is IDEMPOTENT (zero disk movement —
     bytes AND mtimes — meta ts not refreshed); W3 differing-value rerun is
     REFUSED with ``ResultsOverwriteRefused`` and zero writes; W4 refused
     without a ledger path, and WITH ledger path + explicit disclosure the
     rewrite happens and exactly one ``results_rewrite_disclosed`` row lands.
     The companion unrecorded first write stamps ``meta.ledger_recorded:
     false`` + ``disclosure.json`` with zero ledger writes.

Mechanics: module-scoped tmp base (tmp_path_factory), wiped to empty at the
head of EVERY example — hypothesis examples never leak state into each
other, and the REAL ``runs/`` surface is never touched (``base`` is always
injected; no default-path call anywhere). Synthetic IC series from a seeded
rng (per-example drawn seed — H6-stable under derandomize). Zero network.
Deterministic profile in tests/conftest.py (derandomize=True).
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from hypothesis import given
from hypothesis import strategies as st

from aionis.eval.ledger_anchor import (
    LedgerAnchorMissing,
    SigConfigMismatch,
    assert_ledger_anchor,
    canonical_config_sha256,
)
from aionis.reporting import results as R
from aionis.reporting.results import ResultsOverwriteRefused

TS = "2026-12-11T00:00:00+00:00"

# ---------------------------------------------------------------------------
# strategies: random JSON-round-trippable sig/config families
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
_CFG_KEYS = st.one_of(
    st.sampled_from(["horizon", "embargo_sessions", "lag_months", "note", "arm"]),
    st.text(alphabet="cfgxyz_", min_size=1, max_size=6),
)


@st.composite
def _configs(draw) -> dict:
    """Schema-2-shaped random config: drawn payload + record-once epoch block."""
    payload = draw(st.dictionaries(_CFG_KEYS, _JSON_CONTAINER, min_size=1, max_size=8))
    return {
        "sig_schema": 2,
        "phase": draw(st.sampled_from(["B", "C", "D", "E1"])),
        "code_identity": {
            "git_tree_sha256": draw(
                st.text(alphabet="0123456789abcdef", min_size=64, max_size=64)
            ),
            "code_dirty": draw(st.booleans()),
            "scope": ["src/aionis/**", "scripts/**"],
            "excluded_paths": ["src/aionis/eval/frozen_sigs.py"],
        },
        **payload,
    }


_REASONS = st.text(
    alphabet=st.characters(codec="utf-8", min_codepoint=32, max_codepoint=0x4FFF),
    min_size=5,
    max_size=40,
).filter(str.strip)


def _perturb(sig: str) -> str:
    """A deterministic DIFFERENT 64-hex string (sig-mismatch probe)."""
    return ("0" if sig[-1] != "0" else "1") + sig[:-1]


# ---------------------------------------------------------------------------
# hermetic fixtures / helpers
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def results_base(tmp_path_factory) -> Path:
    return tmp_path_factory.mktemp("pbt49_results_base")


def _wipe(base: Path) -> None:
    """Per-example hygiene: the tmp base starts empty (no cross-example leak)."""
    for child in base.iterdir():
        if child.is_dir():
            shutil.rmtree(child)
        else:
            child.unlink()


def _snapshot(root: Path) -> dict[str, tuple[bytes, int]]:
    """{rel posix path: (bytes, mtime_ns)} — proves ZERO disk movement."""
    out: dict[str, tuple[bytes, int]] = {}
    for path in sorted(root.rglob("*")):
        if path.is_file():
            out[path.relative_to(root).as_posix()] = (
                path.read_bytes(),
                path.stat().st_mtime_ns,
            )
    return out


def _write_ledger(path: Path, rows: list[dict]) -> None:
    path.write_text(
        "".join(json.dumps(row, sort_keys=True, default=str) + "\n" for row in rows),
        encoding="utf-8",
    )


def _committed_row(sig: str, cfg: dict, phase: str = "B") -> dict:
    return {
        "ts": TS,
        "event": "config_committed",
        "phase": phase,
        "config_sig": sig,
        "config": cfg,
    }


def _payload(cfg: dict, n: int, seed: int, base_mean: float) -> dict:
    rng = np.random.default_rng(seed % (2**32))
    idx = pd.date_range("2017-01-31", periods=n, freq="ME")
    ic_state = pd.Series(rng.normal(0.02, 0.05, n), index=idx, name="ic")
    ic_state.index.name = "date"
    ic_base = pd.Series(rng.normal(0.005, 0.05, n), index=idx, name="ic")
    ic_base.index.name = "date"
    return dict(
        ic_state=ic_state,
        ic_base=ic_base,
        summary_state={"mean_ic": float(ic_state.mean()), "ci_half": 0.014, "n": n},
        summary_base={"mean_ic": float(ic_base.mean()), "ci_half": 0.02, "n": n},
        differential={
            "mean_diff": base_mean,
            "ci_lo": base_mean - 0.02,
            "ci_hi": base_mean + 0.02,
            "n": n,
        },
        controls={
            "lag_shift": {"mean_diff": base_mean / 10},
            "placebo": {"mean_diff": 0.0},
        },
        config=cfg,
        h6_deterministic=True,
    )


def _tamper(payload: dict, key: str, delta: float) -> dict:
    """A differing-value rerun: exactly one compared artifact's value moves."""
    out = dict(payload)
    if key == "differential":
        out["differential"] = {
            **payload["differential"],
            "mean_diff": payload["differential"]["mean_diff"] + delta,
        }
    elif key == "summary_state":
        out["summary_state"] = {
            **payload["summary_state"],
            "mean_ic": payload["summary_state"]["mean_ic"] + delta,
        }
    elif key == "summary_base":
        out["summary_base"] = {
            **payload["summary_base"],
            "mean_ic": payload["summary_base"]["mean_ic"] + delta,
        }
    else:  # controls
        out["controls"] = {
            **payload["controls"],
            "lag_shift": {
                "mean_diff": payload["controls"]["lag_shift"]["mean_diff"] + delta
            },
        }
    return out


# ---------------------------------------------------------------------------
# A. the anchor property: commit-before-result at the API layer
# ---------------------------------------------------------------------------
@given(
    cfg=_configs(),
    row_arm=st.sampled_from(
        ["none", "empty", "other_sig", "same_sig_other_cfg"]
    ),
    reason=_REASONS,
)
def test_anchor_commit_before_result_semantics(
    results_base: Path, cfg: dict, row_arm: str, reason: str
) -> None:
    """PBT-49 A1-A3: no anchor -> refuse (zero artifacts, read-only ledger);
    sig must self-hash; the ONLY unrecorded path is the disclosed bypass."""
    _wipe(results_base)
    sig = canonical_config_sha256(cfg)
    ledger = results_base / "ledger.jsonl"

    # A3 default: ledger_path=None refuses — no unrecorded confirmatory run
    with pytest.raises(LedgerAnchorMissing, match="ledger_path=None"):
        assert_ledger_anchor(sig, cfg, None, phase="C")
    # A3: a bypass without a reason is not a disclosure
    with pytest.raises(LedgerAnchorMissing, match="non-empty"):
        assert_ledger_anchor(
            sig, cfg, None, phase="C", allow_unrecorded=True, unrecorded_reason="   "
        )
    # A3: the disclosed bypass records nothing anywhere
    res = assert_ledger_anchor(
        sig, cfg, None, phase="C", allow_unrecorded=True, unrecorded_reason=reason
    )
    assert res.recorded is False
    assert res.commit_ts is None
    assert not ledger.exists()  # the bypass never touches any ledger

    # A1: a provided ledger WITHOUT a matching row refuses, with zero writes
    # and zero artifacts — sig-collision-only rows are not anchors either
    if row_arm == "empty":
        _write_ledger(ledger, [])
    elif row_arm == "other_sig":
        _write_ledger(ledger, [_committed_row(_perturb(sig), cfg)])
    elif row_arm == "same_sig_other_cfg":
        _write_ledger(
            ledger,
            [_committed_row(sig, {"tampered": "not-this-config"})],
        )
    if row_arm != "none":
        before = ledger.read_bytes()
        with pytest.raises(LedgerAnchorMissing, match="commit-before-result"):
            assert_ledger_anchor(sig, cfg, ledger, phase="C")
        assert ledger.read_bytes() == before  # the anchor is read-only, always
        assert not R.run_dir(sig, base=results_base).exists()  # zero artifacts

    # A1: the recorded path — a full-equality row anchors the run
    _write_ledger(ledger, [_committed_row(sig, cfg)])
    committed_bytes = ledger.read_bytes()
    res = assert_ledger_anchor(sig, cfg, ledger, phase="C")
    assert res.recorded is True
    assert res.commit_ts == TS
    assert ledger.read_bytes() == committed_bytes

    # A2: sig must self-verify against the config — a programming error, never
    # disclosable, even when the ledger already carries the matching row
    with pytest.raises(SigConfigMismatch):
        assert_ledger_anchor(_perturb(sig), cfg, ledger, phase="C")
    with pytest.raises(SigConfigMismatch):
        assert_ledger_anchor(_perturb(sig), cfg, None, phase="C")
    assert ledger.read_bytes() == committed_bytes


# ---------------------------------------------------------------------------
# B. the results face: save_run W1-W4 + the disclosed unrecorded write
# ---------------------------------------------------------------------------
@given(
    cfg=_configs(),
    reason=_REASONS,
    n_months=st.integers(min_value=4, max_value=12),
    seed=st.integers(min_value=0, max_value=2**31 - 1),
    base_mean=st.floats(min_value=-0.05, max_value=0.05, allow_nan=False),
    tamper_key=st.sampled_from(
        ["summary_state", "summary_base", "differential", "controls"]
    ),
    tamper_k=st.integers(min_value=1, max_value=100),
    who=st.sampled_from(["pbt-operator", "verifier-lane"]),
)
def test_save_run_record_once_four_branches(
    results_base: Path,
    cfg: dict,
    reason: str,
    n_months: int,
    seed: int,
    base_mean: float,
    tamper_key: str,
    tamper_k: int,
    who: str,
) -> None:
    """PBT-49 B1-B4: anchor first, then W1 faithful write / W2 idempotent
    zero-write / W3 refuse zero-write / W4 disclosed-rewrite-only-with-ledger;
    the unrecorded companion path stamps ledger_recorded:false + disclosure
    with zero ledger writes."""
    _wipe(results_base)
    sig = canonical_config_sha256(cfg)
    payload = _payload(cfg, n_months, seed, base_mean)
    delta = tamper_k / 100

    # the anchor runs BEFORE any artifact is written (commit-before-result)
    ledger = results_base / "ledger.jsonl"
    _write_ledger(ledger, [_committed_row(sig, cfg)])
    assert assert_ledger_anchor(sig, cfg, ledger, phase="B").recorded is True
    committed_rows = len(R.read_ledger(ledger))

    # W1 first write: a faithful, fully stamped run dir
    d = R.save_run(sig, base=results_base, ledger_path=ledger, **payload)
    assert d == R.run_dir(sig, base=results_base)
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    assert meta["config_sig"] == sig
    assert meta["ledger_recorded"] is True
    assert meta["sig_schema"] == cfg["sig_schema"]
    assert not (d / "disclosure.json").exists()
    assert R.load_run(sig, base=results_base)["differential"] == payload["differential"]
    snap1 = _snapshot(d)
    meta_ts = meta["ts"]

    # W2 same-value rerun: idempotent pass — zero writes, meta ts NOT refreshed
    assert R.save_run(sig, base=results_base, ledger_path=ledger, **payload) == d
    assert _snapshot(d) == snap1
    assert json.loads((d / "meta.json").read_text(encoding="utf-8"))["ts"] == meta_ts
    assert len(R.read_ledger(ledger)) == committed_rows

    # W3 differing-value rerun: ResultsOverwriteRefused, disk byte-frozen
    tampered = _tamper(payload, tamper_key, delta)
    with pytest.raises(ResultsOverwriteRefused, match="W3"):
        R.save_run(sig, base=results_base, ledger_path=ledger, **tampered)
    assert _snapshot(d) == snap1
    assert len(R.read_ledger(ledger)) == committed_rows

    # W4 without a ledger path: the forced row has nowhere to land -> refused
    with pytest.raises(ResultsOverwriteRefused, match="ledger_path was not"):
        R.save_run(
            sig,
            base=results_base,
            ledger_path=None,
            overwrite_disclosure={"reason": reason, "requested_by": who},
            **tampered,
        )
    assert _snapshot(d) == snap1

    # W4 with ledger + explicit disclosure: the ONLY ledger write of the module
    R.save_run(
        sig,
        base=results_base,
        ledger_path=ledger,
        overwrite_disclosure={"reason": reason, "requested_by": who},
        **tampered,
    )
    rows = R.read_ledger(ledger)
    assert len(rows) == committed_rows + 1
    w4 = rows[-1]
    assert w4["event"] == "results_rewrite_disclosed"
    assert w4["config_sig"] == sig
    assert w4["reason"] == reason.strip()
    assert w4["requested_by"] == who
    assert _snapshot(d) != snap1  # the disclosed rewrite DID move the disk

    # companion unrecorded first write (the allow_unrecorded artifacts path):
    # save-side fail-closed on an empty reason, then the disclosed write
    cfg2 = {**cfg, "variant": "unrecorded-probe"}
    sig2 = canonical_config_sha256(cfg2)
    payload2 = _payload(cfg2, n_months, seed + 1, base_mean)
    with pytest.raises(ValueError, match="unrecorded_reason"):
        R.save_run(
            sig2,
            base=results_base,
            ledger_path=None,
            ledger_recorded=False,
            unrecorded_reason="   ",
            **payload2,
        )
    assert not R.run_dir(sig2, base=results_base).exists()
    d2u = R.save_run(
        sig2,
        base=results_base,
        ledger_path=None,
        ledger_recorded=False,
        unrecorded_reason=reason,
        **payload2,
    )
    disc = json.loads((d2u / "disclosure.json").read_text(encoding="utf-8"))
    assert disc["recorded"] is False
    assert disc["reason"] == reason.strip()
    assert disc["sig"] == sig2
    meta2 = json.loads((d2u / "meta.json").read_text(encoding="utf-8"))
    assert meta2["ledger_recorded"] is False
    # zero ledger writes across the whole unrecorded path
    assert len(R.read_ledger(ledger)) == committed_rows + 1
    # ...and the anchor would refuse sig2 against that ledger (no matching row)
    with pytest.raises(LedgerAnchorMissing, match="commit-before-result"):
        assert_ledger_anchor(sig2, cfg2, ledger, phase="B")
