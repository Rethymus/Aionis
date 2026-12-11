"""Record-once mechanism test matrix (T1-T12) — INV-03/INV-01/INV-04 remediation.

Design spec: ``reports/design/2026-12-10-record-once-mechanism.md`` §6. Every test
is hermetic: ``results_base=tmp_path``, injected configs/sigs, synthetic panels;
the real ``runs/`` surface is touched ONLY by T8, which is deliberately READ-ONLY
(it reconciles the hard-coded frozen sigs against the append-only ledger — the
anti-rot test for ``aionis.eval.frozen_sigs``).

Matrix (design §6):
    T1  same-code rerun -> idempotent pass (W2), zero rewrite, meta ts kept
    T2  tampered value on rerun -> ResultsOverwriteRefused (W3), disk byte-frozen
    T3  legacy-sig rerun with drift -> refused + legacy epoch guidance in message
    T4  changed code_identity -> new sig -> new dir -> normal write (L1)
    T5  sig != sha256(config) -> SigConfigMismatch, never disclosable
    T6  empty ledger + ledger_path -> LedgerAnchorMissing, zero artifacts written
    T7  ledger_path=None default refuses; allow_unrecorded opt-in discloses
    T8  frozen-sig hardcodes == latest config_committed ledger row (read-only)
    T9  artifacts-only guard: dirty tree aborts; sig drift aborts; clean passes
    T10 epoch annotation: sig_schema stamped in meta; list_runs marks legacy as 1
    T11 W4 forced-disclosure row schema; ledger-less W4 still refused
    T12 python/numeric env fingerprint changes the sig (INV-04 regression)
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from aionis.eval import frozen_sigs, phase_c
from aionis.eval.ledger_anchor import (
    LedgerAnchorMissing,
    SigConfigMismatch,
    assert_artifacts_only_anchor,
    assert_ledger_anchor,
    canonical_config_sha256,
)
from aionis.features.alignment import nyse_sessions
from aionis.reporting import results as R
from aionis.reporting.results import ResultsOverwriteRefused

PROJECT_ROOT = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------------------
# hermetic fixtures
# ---------------------------------------------------------------------------


def _ic(seed: int = 0, n: int = 12) -> pd.Series:
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2017-01-31", periods=n, freq="ME")
    s = pd.Series(rng.normal(0.02, 0.05, n), index=idx, name="ic")
    s.index.name = "date"
    return s


def _schema2_config(**overrides) -> dict:
    cfg = {
        "phase": "B",
        "sig_schema": 2,
        "code_identity": {
            "git_tree_sha256": "a" * 64,
            "code_dirty": False,
            "scope": ["src/aionis/**", "scripts/**"],
            "excluded_paths": ["src/aionis/eval/frozen_sigs.py"],
        },
        "versions": {
            "python_full_version": "3.12.4",
            "numpy": "2.5.1", "pandas": "3.0.5", "scipy": "1.16.1",
            "statsmodels": "0.14.4",
        },
    }
    cfg.update(overrides)
    return cfg


def _payload(**overrides) -> dict:
    payload = dict(
        ic_state=_ic(0),
        ic_base=_ic(1),
        summary_state={"mean_ic": 0.021, "ci_half": 0.014, "n": 12},
        summary_base={"mean_ic": 0.008, "ci_half": 0.020, "n": 12},
        differential={"mean_diff": 0.013, "ci_lo": -0.002, "ci_hi": 0.028, "n": 12},
        controls={"lag_shift": {"mean_diff": 0.001}, "placebo": {"mean_diff": 0.0}},
        config=_schema2_config(),
        h6_deterministic=True,
    )
    payload.update(overrides)
    return payload


def _snapshot(root: Path) -> dict[str, tuple[bytes, int]]:
    """{relative posix path: (bytes, mtime_ns)} — proves ZERO disk movement."""
    out: dict[str, tuple[bytes, int]] = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            st = p.stat()
            out[p.relative_to(root).as_posix()] = (p.read_bytes(), st.st_mtime_ns)
    return out


def _sig(config: dict) -> str:
    return canonical_config_sha256(config)


# --- T1: same-code rerun -> idempotent (W2) ----------------------------------


def test_t1_idempotent_rerun_writes_nothing_keeps_meta_ts(tmp_path: Path) -> None:
    sig = _sig(_payload()["config"])
    d1 = R.save_run(sig, base=tmp_path, **_payload())
    before = _snapshot(d1)
    meta_ts_before = json.loads((d1 / "meta.json").read_text())["ts"]

    d2 = R.save_run(sig, base=tmp_path, **_payload())  # identical rerun

    assert d2 == d1
    assert _snapshot(d1) == before, "W2 idempotent pass must not touch the disk"
    assert json.loads((d1 / "meta.json").read_text())["ts"] == meta_ts_before, (
        "W2 must NOT refresh meta.json (its ts is the first-write record)"
    )
    assert not (d1 / "disclosure.json").exists()
    # no ledger was involved anywhere in the tmp base
    assert not (tmp_path / "ledger.jsonl").exists()


# --- T2: tampered value -> W3 refuse, disk byte-frozen -----------------------


def test_t2_tampered_value_refused_and_disk_frozen(tmp_path: Path) -> None:
    cfg = _schema2_config()
    sig = _sig(cfg)
    R.save_run(sig, base=tmp_path, **_payload(config=cfg))
    before = _snapshot(tmp_path)

    tampered = _payload(config=cfg)
    tampered["ic_state"] = _ic(0)
    tampered["ic_state"].iloc[0] += 1.0  # one IC value drifts

    with pytest.raises(ResultsOverwriteRefused) as exc:
        R.save_run(sig, base=tmp_path, **tampered)
    assert exc.value.detail["mismatches"], "refusal must carry per-artifact detail"
    assert _snapshot(tmp_path) == before, "W3 refusal must leave ZERO disk change"


# --- T3: legacy-sig rerun with drift -> refusal + epoch guidance --------------


def test_t3_legacy_sig_drift_refused_with_epoch_guidance(tmp_path: Path) -> None:
    legacy_cfg = {"horizon": 21}  # no sig_schema -> legacy (epoch-predating) sig
    legacy_sig = "f" * 64
    R.save_run(legacy_sig, base=tmp_path, **_payload(config=legacy_cfg))
    before = _snapshot(tmp_path)

    drifted = _payload(config=legacy_cfg)
    drifted["differential"] = {"mean_diff": 0.999, "n": 12}

    with pytest.raises(ResultsOverwriteRefused) as exc:
        R.save_run(legacy_sig, base=tmp_path, **drifted)
    msg = str(exc.value)
    assert "legacy" in msg and "sig_schema" in msg and "METRIC VALUES" in msg, (
        "refusal on a legacy-sig dir must carry the epoch (断代) guidance: "
        "reconcile by metric values, never sig equality"
    )
    assert _snapshot(tmp_path) == before


# --- T4: changed code_identity -> new sig -> new dir -> allowed (L1) ----------


def test_t4_code_identity_change_yields_new_sig_and_dir(tmp_path: Path) -> None:
    cfg_a = _schema2_config()
    cfg_b = _schema2_config(
        code_identity={**_schema2_config()["code_identity"],
                       "git_tree_sha256": "b" * 64},
    )
    sig_a, sig_b = _sig(cfg_a), _sig(cfg_b)
    assert sig_a != sig_b, "a changed tree MUST flip the sig (INV-03 L1)"

    d_a = R.save_run(sig_a, base=tmp_path, **_payload(config=cfg_a))
    d_b = R.save_run(sig_b, base=tmp_path, **_payload(config=cfg_b))
    assert d_a != d_b
    assert d_a.exists() and d_b.exists()
    assert R.load_run(sig_a, base=tmp_path)["config"] == cfg_a
    assert R.load_run(sig_b, base=tmp_path)["config"] == cfg_b


# --- T5: sig != sha256(config) -> programming error, never disclosable -------


def test_t5_sig_config_mismatch_never_disclosable(tmp_path: Path) -> None:
    cfg = _schema2_config()
    ledger = tmp_path / "ledger.jsonl"
    ledger.write_text("")  # even a populated ledger must not save a bad sig

    with pytest.raises(SigConfigMismatch):
        assert_ledger_anchor("0" * 64, cfg, ledger, phase="T")
    # the bypass does NOT excuse a broken sig/config pair
    with pytest.raises(SigConfigMismatch):
        assert_ledger_anchor("0" * 64, cfg, None, phase="T",
                             allow_unrecorded=True, unrecorded_reason="why not")


# --- T6: empty ledger + provided path -> refuse, zero artifacts ---------------


def _c_fixtures(seed: int = 0, n_sess: int = 200,
                tickers: tuple[str, ...] = ("A", "B", "C", "D", "E", "F")):
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2023-01-02", periods=n_sess)
    px = pd.DataFrame(
        100 + np.cumsum(rng.normal(size=(n_sess, len(tickers))), axis=0),
        index=dates, columns=list(tickers),
    )
    months = pd.date_range(dates[0], dates[-1], freq="MS")
    mem = pd.DataFrame(
        [(m, t) for m in months for t in tickers], columns=["date", "ticker"],
    )
    sessions = nyse_sessions(px.index.min(), px.index.max())
    return px, mem, sessions


def _c_bundle(sessions: pd.DatetimeIndex, tickers: list[str], seed: int = 1):
    rng = np.random.default_rng(seed)
    bundle_broadcast = pd.DataFrame(
        rng.normal(size=(len(sessions), 3)), index=sessions,
        columns=["macro_cpi_surprise", "macro_nfp_surprise", "vix_surprise"],
    )
    bundle_broadcast.iloc[:5, :] = np.nan
    rows = [
        (d, t, float(rng.normal()))
        for i, d in enumerate(sessions) for t in tickers
    ]
    earnings_long = pd.DataFrame(rows, columns=["date", "ticker", "earnings_surprise"])
    sanity_broadcast = pd.DataFrame(
        {"ff_mkt_rf": rng.normal(size=len(sessions))}, index=sessions,
    )
    return bundle_broadcast, earnings_long, sanity_broadcast


def _c_run_kwargs(px, mem, sessions, tickers, config):
    bundle_broadcast, earnings_long, sanity_broadcast = _c_bundle(sessions, tickers)
    return dict(
        fund=pd.DataFrame(), px=px, mem=mem,
        bundle_broadcast=bundle_broadcast, earnings_long=earnings_long,
        sanity_broadcast=sanity_broadcast, config=config,
        sig=_sig(config), feature_cols=["close"], horizon=5, n_splits=3,
        embargo=3, params={"n_estimators": 40},
    )


def test_t6_empty_ledger_refused_before_any_artifact(tmp_path: Path) -> None:
    px, mem, sessions = _c_fixtures()
    tickers = list(px.columns)
    config = _schema2_config(phase="C")
    ledger = tmp_path / "ledger.jsonl"
    ledger.write_text("")  # exists but carries NO config_committed row
    results_base = tmp_path / "res"

    with pytest.raises(LedgerAnchorMissing):
        phase_c.run_confirmatory(
            ledger_path=ledger, results_base=results_base,
            **_c_run_kwargs(px, mem, sessions, tickers, config),
        )

    assert not results_base.exists() or not (results_base / "results").exists(), (
        "the anchor fires BEFORE any compute/artifact write (INV-01)"
    )
    assert ledger.read_text() == "", "no confirmatory row may follow a failed anchor"


# --- T7: default refuses; explicit opt-in discloses ---------------------------


def test_t7_default_ledger_none_refuses(tmp_path: Path) -> None:
    px, mem, sessions = _c_fixtures()
    config = _schema2_config(phase="C")
    with pytest.raises(LedgerAnchorMissing):
        phase_c.run_confirmatory(
            ledger_path=None, results_base=tmp_path,
            **_c_run_kwargs(px, mem, sessions, list(px.columns), config),
        )
    # helper-level: the default flip + the reasonless bypass both refuse
    with pytest.raises(LedgerAnchorMissing):
        assert_ledger_anchor(_sig(config), config, None, phase="C")
    with pytest.raises(LedgerAnchorMissing):
        assert_ledger_anchor(_sig(config), config, None, phase="C",
                             allow_unrecorded=True, unrecorded_reason="   ")


def test_t7_allow_unrecorded_discloses_in_run_dir(tmp_path: Path) -> None:
    px, mem, sessions = _c_fixtures()
    tickers = list(px.columns)
    config = _schema2_config(phase="C")
    reason = "hermetic T7 rerun: disclosed unrecorded path"
    results_base = tmp_path / "res"

    result = phase_c.run_confirmatory(
        ledger_path=None, results_base=results_base,
        allow_unrecorded=True, unrecorded_reason=reason,
        **_c_run_kwargs(px, mem, sessions, tickers, config),
    )

    assert result["ledger_recorded"] is False
    assert result["ledger_commit_ts"] is None
    d = R.run_dir(_sig(config), base=results_base)
    disclosure = json.loads((d / "disclosure.json").read_text())
    assert disclosure["recorded"] is False
    assert disclosure["reason"] == reason
    assert disclosure["sig"] == _sig(config)
    assert disclosure["phase"] == "C"
    meta = json.loads((d / "meta.json").read_text())
    assert meta["ledger_recorded"] is False
    # zero ledger writes anywhere (the NO_LEDGER contract)
    assert not (tmp_path / "ledger.jsonl").exists()
    assert list(results_base.glob("*.jsonl")) == []


# --- T8: frozen-sig hardcodes reconcile with the ledger (READ-ONLY) -----------


def test_t8_frozen_sigs_reconcile_with_latest_ledger_rows() -> None:
    """READ-ONLY anti-rot test: each phase's hard-coded frozen sig must equal the
    sig of that phase's LATEST config_committed row in the real append-only
    ledger. Hardcode drift, tampering with frozen_sigs, or a newer frozen row
    landing without a re-pin all trip here. The ledger is never written."""
    ledger = PROJECT_ROOT / "runs" / "ledger.jsonl"
    assert ledger.exists(), "the tracked ledger must exist in the repo"
    rows = [
        json.loads(line)
        for line in ledger.read_text(encoding="utf-8").splitlines() if line.strip()
    ]
    for phase, frozen in (
        ("B", frozen_sigs.FROZEN_B), ("C", frozen_sigs.FROZEN_C),
        ("D", frozen_sigs.FROZEN_D), ("E1", frozen_sigs.FROZEN_E1),
    ):
        committed = [
            r for r in rows
            if r.get("event") == "config_committed" and r.get("phase") == phase
        ]
        assert committed, f"[{phase}] no config_committed row in the ledger"
        latest = max(committed, key=lambda r: r.get("ts", ""))
        assert latest["config_sig"] == frozen, (
            f"[{phase}] frozen_sigs.FROZEN_{phase} does not match the latest "
            f"config_committed ledger row sig {latest['config_sig']} — the "
            "hardcode drifted (or a newer frozen row landed without a re-pin). "
            "Re-freeze via a canonical rerun sig + a NEW ledger row (append-only)."
        )
        assert latest["config"]["sig_schema"] == 2, (
            f"[{phase}] the latest frozen row must be a schema-2 (post-epoch) row"
        )


# --- T9: artifacts-only guard (dirty / drift / clean) -------------------------


def _guard_config(dirty: bool) -> dict:
    return _schema2_config(
        code_identity={**_schema2_config()["code_identity"], "code_dirty": dirty},
    )


def test_t9_dirty_tree_aborts_artifacts_only_rerun() -> None:
    cfg = _guard_config(dirty=True)
    sig = _sig(cfg)
    with pytest.raises(SystemExit) as exc:
        assert_artifacts_only_anchor(sig, cfg, sig, phase="T")
    assert "dirty" in str(exc.value)


def test_t9_sig_drift_aborts_artifacts_only_rerun() -> None:
    cfg = _guard_config(dirty=False)
    sig = _sig(cfg)
    with pytest.raises(SystemExit) as exc:
        assert_artifacts_only_anchor(sig, cfg, "deadbeef" * 8, phase="T")
    assert "frozen ledger sig" in str(exc.value)


def test_t9_clean_matching_rerun_passes_guard() -> None:
    cfg = _guard_config(dirty=False)
    sig = _sig(cfg)
    assert assert_artifacts_only_anchor(sig, cfg, sig, phase="T") is None


# --- T10: epoch annotation (sig_schema stamps + legacy read default) ----------


def test_t10_meta_stamps_sig_schema_and_list_runs_marks_legacy(tmp_path: Path) -> None:
    legacy_cfg = {"horizon": 21}  # pre-epoch config: no sig_schema key
    legacy_sig = "1" * 64
    R.save_run(legacy_sig, base=tmp_path, **_payload(config=legacy_cfg))
    schema2_cfg = _schema2_config()
    schema2_sig = _sig(schema2_cfg)
    R.save_run(schema2_sig, base=tmp_path, **_payload(config=schema2_cfg))

    meta_legacy = json.loads(
        (tmp_path / "results" / legacy_sig / "meta.json").read_text())
    meta_s2 = json.loads(
        (tmp_path / "results" / schema2_sig / "meta.json").read_text())
    assert meta_legacy["sig_schema"] == 1, "missing sig_schema reads as legacy 1"
    assert meta_s2["sig_schema"] == 2

    before = _snapshot(tmp_path)
    runs = {r["config_sig"]: r for r in R.list_runs(base=tmp_path)}
    assert runs[legacy_sig]["sig_schema"] == 1
    assert runs[schema2_sig]["sig_schema"] == 2
    assert _snapshot(tmp_path) == before, "list_runs is read-only (零触碰)"


# --- T11: W4 forced-disclosure row --------------------------------------------


def test_t11_w4_rewrite_appends_disclosure_row(tmp_path: Path) -> None:
    cfg = _schema2_config()
    sig = _sig(cfg)
    R.save_run(sig, base=tmp_path, **_payload(config=cfg))
    # pin an unmistakably-old meta ts (same-second saves would otherwise make a
    # ts-inequality assertion flaky); W4's meta rewrite must move it forward.
    meta_path = tmp_path / "results" / sig / "meta.json"
    meta = json.loads(meta_path.read_text())
    meta["ts"] = "2000-01-01T00:00:00+00:00"
    meta_path.write_text(json.dumps(meta))

    ledger = tmp_path / "ledger.jsonl"
    rewritten = _payload(config=cfg)
    rewritten["ic_state"] = _ic(0)
    rewritten["ic_state"].iloc[0] += 1.0
    d = R.save_run(
        sig, base=tmp_path, ledger_path=ledger,
        overwrite_disclosure={
            "reason": "audit r23 artifact-regeneration (disclosed)",
            "requested_by": "test_record_once",
        },
        **rewritten,
    )

    loaded = R.load_run(sig, base=tmp_path)
    assert float(loaded["ic_state"].iloc[0]) == pytest.approx(
        float(_ic(0).iloc[0] + 1.0)), "W4 rewrite must actually land the new values"
    assert json.loads((d / "meta.json").read_text())["ts"] != "2000-01-01T00:00:00+00:00"

    rows = [json.loads(line) for line in ledger.read_text().splitlines() if line.strip()]
    assert len(rows) == 1
    row = rows[0]
    assert row["event"] == "results_rewrite_disclosed"
    assert row["config_sig"] == sig
    assert row["sig_schema"] == 2
    assert row["phase"] == "B"
    assert row["reason"] == "audit r23 artifact-regeneration (disclosed)"
    assert row["requested_by"] == "test_record_once"
    assert row["old_artifacts"]["ic_state.parquet"] != (
        row["new_artifacts"]["ic_state.parquet"])
    assert all(len(v) == 64 for v in row["old_artifacts"].values())
    assert all(len(v) == 64 for v in row["new_artifacts"].values())


def test_t11_w4_without_ledger_still_refused(tmp_path: Path) -> None:
    cfg = _schema2_config()
    sig = _sig(cfg)
    R.save_run(sig, base=tmp_path, **_payload(config=cfg))
    before = _snapshot(tmp_path)

    drifted = _payload(config=cfg)
    drifted["ic_state"] = _ic(0)
    drifted["ic_state"].iloc[0] += 1.0

    with pytest.raises(ResultsOverwriteRefused):
        R.save_run(
            sig, base=tmp_path,
            overwrite_disclosure={"reason": "disclosed but nowhere to land"},
            **drifted,
        )
    assert _snapshot(tmp_path) == before, (
        "disclosure without a ledger path = no overwrite permission"
    )

    with pytest.raises(ResultsOverwriteRefused):
        R.save_run(sig, base=tmp_path, ledger_path=tmp_path / "l.jsonl",
                   overwrite_disclosure={"reason": "   "}, **drifted)
    assert _snapshot(tmp_path) == before


# --- T12: python/numeric env fingerprint flips the sig (INV-04) ---------------


def test_t12_python_env_fingerprint_changes_sig() -> None:
    base = _schema2_config()
    other_pandas = _schema2_config(
        versions={**base["versions"], "pandas": "3.0.6"},
    )
    other_python = _schema2_config(
        versions={**base["versions"], "python_full_version": "3.11.9"},
    )
    assert _sig(base) != _sig(other_pandas), "pandas micro-version flip -> new sig"
    assert _sig(base) != _sig(other_python), "python minor flip -> new sig (INV-04)"


# --- real-code_identity determinism (supporting, outside the matrix) ----------


def test_code_identity_deterministic_and_self_describing() -> None:
    from aionis.reporting.code_identity import (
        CODE_IDENTITY_EXCLUDED,
        CODE_IDENTITY_SCOPE,
        code_identity,
    )

    ci1 = code_identity()
    ci2 = code_identity()
    assert ci1 == ci2, "same workspace bytes -> same identity (H6-compatible)"
    assert len(ci1["git_tree_sha256"]) == 64
    assert int(ci1["git_tree_sha256"], 16) >= 0
    assert isinstance(ci1["code_dirty"], bool)
    assert ci1["scope"] == list(CODE_IDENTITY_SCOPE)
    assert ci1["excluded_paths"] == list(CODE_IDENTITY_EXCLUDED)
    # the exclusion that breaks the frozen-sig self-reference is really excluded
    assert "src/aionis/eval/frozen_sigs.py" in CODE_IDENTITY_EXCLUDED
