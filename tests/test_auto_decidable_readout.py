"""AJ-1 golden tests — auto-decidable@risk offline readout
(scripts/auto_decidable_readout.py, backlog 92 AnyJev port slice per
reports/audits/2026-12-09-backlog-92-96-deepdive.md §三(c)).

Acceptance pins (report §三(c) ②-⑥): ② golden fixtures — empty records ->
empty readout, all-defer -> share 0, perfect separation -> in-domain
error rate 0; ③ same-input rerun bit-identical (H6 口径, pure functions);
④ zero network / zero LLM / zero new dependencies (this file imports
nothing beyond stdlib + the two modules under test); ⑤ facts-only
display, defer gate untouched (DOMAIN_NOTE + prohibition line rendered,
monthly_review {answer,p} contract byte-pinned); ⑥ AUTO_DECIDABLE_NO_LEDGER=1
mode gates every run and the ledger is never written (the only write face
is the explicit --out target).
"""
from __future__ import annotations

import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(_SCRIPTS))

import auto_decidable_readout as adr
import monthly_review as mr


def _rec(p, y, due="2026-11"):
    return {"claim": "x", "p": p, "due": due, "y": y}


def _backlog_text() -> str:
    """Backlog-shaped text in the exact reconcile_predictions 记法 (the
    ONE parser both modules consume)."""
    return (
        "- prop:demo prediction: 高带样例 A（p=1.0, due=2026-10）\n"
        "  outcome: y=1 (2026-10-30)\n"
        "- prop:demo prediction: 高带样例 B（p=0.95, due=2026-10）\n"
        "  outcome: y=0 (2026-11-02)\n"
        "- prop:demo prediction: 低带样例 C（p=0.50, due=2026-11）\n"
        "  outcome: y=0 (2026-11-20)\n"
        "- prop:demo prediction: 待对账样例 D（p=0.99, due=2026-12）\n"
    )


# --- ② golden fixtures ---------------------------------------------------------


def test_empty_records_empty_readout() -> None:
    assert adr.auto_decidable_rows([]) == []
    out = adr.render_readout([], {"n_records": 0, "n_eligible": 0,
                                  "n_resolved": 0, "n_pending": 0,
                                  "n_missing_p": 0},
                             "state/backlog.md",
                             {"text": "全量（无 --from/--to）", "excluded": 0})
    assert "none yet" in out and "零记录" in out


def test_all_defer_share_zero() -> None:
    # Every spoken p below the lowest threshold (0.9) -> the auto set is
    # empty at EVERY r: share pins to 0.0 and no error facts are scoreable.
    recs = [_rec(0.5, 0), _rec(0.5, 1), _rec(0.89, 0)]
    rows = adr.auto_decidable_rows(recs)
    assert [r["risk_pct"] for r in rows] == [1, 5, 10]
    for row in rows:
        assert row["n_eligible"] == 3
        assert row["n_auto"] == 0
        assert row["share"] == 0.0
        assert row["n_scored"] == 0
        assert row["error_rate"] is None
        assert row["ci_low"] is None and row["ci_high"] is None


def test_perfect_separation_in_domain_error_rate_zero() -> None:
    # Auto set (p=1.0) is all-correct, deferred rows carry the misses:
    # share 1/3 at r=10%, error rate exactly 0.0, Wilson (0, 1) golden.
    recs = [_rec(1.0, 1), _rec(0.2, 0), _rec(0.1, 1)]
    rows = adr.auto_decidable_rows(recs)
    r10 = rows[2]
    assert r10["risk_pct"] == 10 and r10["n_auto"] == 1
    assert abs(r10["share"] - 1 / 3) < 1e-12
    assert r10["error_rate"] == 0.0
    lo, hi = mr.wilson_interval(0, 1)  # oracle estimator (round-28 pin)
    assert r10["ci_low"] == lo and r10["ci_high"] == hi
    assert r10["ci_low"] == 0.0
    assert abs(r10["ci_high"] - 0.7934506856227626) < 1e-12


def test_wilson_ci_golden_literals() -> None:
    # 4 scored auto rows, 1 wrong -> error rate 0.25; the CI literals are
    # the round-28 pure-math Wilson values (cross-checked against
    # statsmodels in tests/test_monthly_review_propose.py).
    recs = [_rec(1.0, 1), _rec(1.0, 1), _rec(0.95, 1), _rec(0.95, 0),
            _rec(0.5, 0)]  # last row: eligible but never auto at any r
    rows = adr.auto_decidable_rows(recs)
    r10 = rows[2]
    assert r10["n_eligible"] == 5 and r10["n_auto"] == 4
    assert abs(r10["share"] - 0.8) < 1e-12
    assert r10["n_errors"] == 1 and r10["error_rate"] == 0.25
    assert r10["ci_low"] == 0.04558726080970055
    assert r10["ci_high"] == 0.6993581574175981


def test_fixed_thresholds_and_hit_rule() -> None:
    assert adr.RISK_PCTS == (1, 5, 10)  # report-fixed constants
    rows = adr.auto_decidable_rows([_rec(1.0, 1)])
    assert [row["threshold"] for row in rows] == [0.99, 0.95, 0.9]
    # the wrongness rule is the negation of reconcile_predictions' hit rule
    assert adr._is_wrong(0.9, 0) is True
    assert adr._is_wrong(0.9, 1) is False
    assert adr._is_wrong(0.4, 0) is False  # spoken low, y=0: a hit
    assert adr._is_wrong(0.4, 1) is True  # spoken low, y=1: a miss


# --- same-source parser + window ------------------------------------------------


def test_records_from_same_parser_are_consumed() -> None:
    records = mr._collect_prediction_records(_backlog_text())
    assert len(records) == 4
    rows = adr.auto_decidable_rows(records)
    r10 = rows[2]
    # eligible = ALL four p-bearing rows (pending D counts: spoken p is
    # the decision surface); auto at r=10% = p>=0.9 rows A, B, D
    assert r10["n_eligible"] == 4
    assert r10["n_auto"] == 3
    assert r10["n_scored"] == 2  # pending D has no outcome facts
    assert r10["n_errors"] == 1  # p=0.95,y=0
    assert abs(r10["error_rate"] - 0.5) < 1e-12
    assert abs(r10["share"] - 0.75) < 1e-12


def test_window_filters_on_due_and_counts_excluded() -> None:
    records = mr._collect_prediction_records(_backlog_text())
    kept, window = adr._window_records(records, "2026-10", "2026-10")
    assert [r["claim"] for r in kept] == ["高带样例 A", "高带样例 B"]
    assert window["excluded"] == 2  # 2026-11 row + the no-outcome 2026-12 row
    assert "--from=2026-10 --to=2026-10" in window["text"]
    kept_all, window_all = adr._window_records(records, None, None)
    assert len(kept_all) == 4 and window_all["excluded"] == 0
    # a record with no due month is not windowable: excluded + counted
    no_due = [{"claim": "n", "p": 0.99, "due": None, "y": None}]
    kept_n, window_n = adr._window_records(no_due, "2026-01", "2026-12")
    assert kept_n == [] and window_n["excluded"] == 1


# --- ③ H6: bit-identical rerun ---------------------------------------------------


def test_same_input_bit_identical_rerun() -> None:
    records = mr._collect_prediction_records(_backlog_text())
    a = adr.auto_decidable_rows(records)
    b = adr.auto_decidable_rows(records)
    assert a == b and repr(a) == repr(b)


# --- ⑤ facts-only display + domain note + defer gate -----------------------------


def test_render_is_facts_only_with_domain_note() -> None:
    rows = adr.auto_decidable_rows(
        mr._collect_prediction_records(_backlog_text()))
    counts = {"n_records": 4, "n_eligible": 4, "n_resolved": 3,
              "n_pending": 1, "n_missing_p": 0}
    out = adr.render_readout(rows, counts, "state/backlog.md",
                             {"text": "全量（无 --from/--to）",
                              "excluded": 0})
    assert "auto-decidable 份额" in out and "域内经验错误率" in out
    assert str(mr._WILSON_Z) in out  # pinned z surfaced on the CI line
    assert "BANKING77" in out and "不外推" in out  # backlog 92 原判 note
    assert "defer 门语义零改动" in out
    assert "ledger 零写" in out
    assert "禁据此改判定门" in out  # prohibition line, never advice
    # pending p=0.99 row enters the auto share but NOT the error facts
    assert "（3/4）" in out


# --- ⑥ NO_LEDGER gate + CLI surfaces ----------------------------------------------


def _write_backlog(tmp_path: Path) -> Path:
    p = tmp_path / "backlog.md"
    p.write_text(_backlog_text(), encoding="utf-8")
    return p


def test_cli_refuses_without_no_ledger_env(tmp_path: Path,
                                           monkeypatch) -> None:
    backlog = _write_backlog(tmp_path)
    monkeypatch.delenv("AUTO_DECIDABLE_NO_LEDGER", raising=False)
    assert adr.main(["--backlog", str(backlog)]) == adr.EXIT_USAGE


def test_cli_runs_in_no_ledger_mode_and_writes_only_out(
        tmp_path: Path, monkeypatch, capsys) -> None:
    backlog = _write_backlog(tmp_path)
    monkeypatch.setenv("AUTO_DECIDABLE_NO_LEDGER", "1")
    out_path = tmp_path / "sub" / "readout.md"
    rc = adr.main(["--backlog", str(backlog), "--out", str(out_path)])
    assert rc == adr.EXIT_OK
    assert out_path.is_file()
    text = out_path.read_text(encoding="utf-8")
    assert "auto-decidable@risk offline readout" in text
    # the ONLY write face is the explicit --out target: nothing else was
    # created next to it (ledger zero-write by construction)
    created = sorted(x.name for x in tmp_path.iterdir())
    assert created == ["backlog.md", "sub"]
    captured = capsys.readouterr()
    assert "wrote" in captured.err


def test_cli_window_and_usage_refusals(tmp_path: Path, monkeypatch,
                                       capsys) -> None:
    backlog = _write_backlog(tmp_path)
    monkeypatch.setenv("AUTO_DECIDABLE_NO_LEDGER", "1")
    assert adr.main(["--backlog", str(backlog), "--from", "2026-10",
                     "--to", "2026-10"]) == adr.EXIT_OK
    out = capsys.readouterr().out
    assert "--from=2026-10 --to=2026-10" in out and "未入窗 2 条" in out
    # reversed window -> usage exit
    assert adr.main(["--backlog", str(backlog), "--from", "2026-10",
                     "--to", "2026-01"]) == adr.EXIT_USAGE
    # bad month format -> argparse usage exit (same EXIT_USAGE slot)
    try:
        adr.main(["--backlog", str(backlog), "--from", "2026-1"])
        raise AssertionError("argparse must reject a malformed month")
    except SystemExit as exc:
        assert exc.code == 2
    # missing backlog file -> usage exit
    assert adr.main(["--backlog", str(tmp_path / "absent.md")]) == \
        adr.EXIT_USAGE
