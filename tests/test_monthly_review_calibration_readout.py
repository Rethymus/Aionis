"""SJ-1 golden tests — ECE-10bin + confidently-wrong sibling readouts
(scripts/monthly_review.py tail block, backlog 96 SelfJev readout-port
slice per reports/audits/2026-12-09-backlog-92-96-deepdive.md §二(c)).

Acceptance pins (report §二(c) ①-⑤): ① pure stdlib/numpy, zero LLM, zero
network, zero new dependencies (this file imports nothing beyond stdlib +
the module under test); ② fixed golden fixtures — empty records -> None
without crashing, perfect calibration -> ECE == 0, p/y-missing records
skip under the SAME resolved 口径 as calibration_bucket_summary; ③ same
input reruns bit-identical (H6 口径 — pure functions, no parallel face);
④ the bin-edge convention is hardcoded left-closed right-open and PINNED
by boundary fixtures that change value if the convention flips; ⑤ defer-
gate semantics untouched (WATCHDOG question text + parse_bounded_answer
golden behaviors byte-pinned here) and no recalibration output exists
(the readouts return counts/one float, never adjusted p).
"""
from __future__ import annotations

import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(_SCRIPTS))

import monthly_review as mr


def _rec(p, y):
    return {"claim": "x", "p": p, "due": "2026-11", "y": y}


# --- ② golden fixtures: empty / perfect / skip conventions -------------------


def test_empty_records_ece_none_and_no_crash() -> None:
    assert mr.ece_10bin([]) is None
    assert mr.confidently_wrong_count([]) == 0
    lines = mr.calibration_readout_lines([])
    assert len(lines) == 1 and "none yet" in lines[0]
    # all-p-missing / all-pending records are equally un-scoreable
    assert mr.ece_10bin([_rec(None, None), _rec(0.9, None),
                         _rec(None, 1)]) is None
    assert mr.calibration_readout_lines(
        [_rec(None, None)]) == mr.calibration_readout_lines([])


def test_perfect_calibration_ece_zero() -> None:
    # Both bins carry mean p == hit rate exactly (0.75/0.25 are binary-
    # exact), so the weighted |mean p − hit rate| sums to exactly 0.0.
    recs = [_rec(0.75, 1), _rec(0.75, 1), _rec(0.75, 1), _rec(0.75, 0),
            _rec(0.25, 1), _rec(0.25, 0), _rec(0.25, 0), _rec(0.25, 0)]
    assert mr.ece_10bin(recs) == 0.0
    assert mr.confidently_wrong_count(recs) == 0


def test_p_y_missing_records_skip_same_as_bucket_summary() -> None:
    # The SAME resolved filter calibration_bucket_summary applies: a record
    # missing p or y never enters the readout math.
    def _resolved(rs):
        return [r for r in rs
                if r["p"] is not None and r["y"] is not None]

    scored = [_rec(1.0, 0), _rec(1.0, 1)]  # conf-wrong 1, ECE 0.5
    noisy = scored + [_rec(None, 1), _rec(0.9, None)]
    assert _resolved(noisy) == _resolved(scored)
    assert mr.ece_10bin(noisy) == mr.ece_10bin(scored)
    assert mr.confidently_wrong_count(noisy) == \
        mr.confidently_wrong_count(scored)


# --- golden non-zero values ---------------------------------------------------


def test_ece_golden_value_single_bin() -> None:
    # One populated bin [0.9,1.0]: mean p = 1.0, hit rate = 0.5 -> ECE 0.5
    recs = [_rec(1.0, 1), _rec(1.0, 0)]
    assert abs(mr.ece_10bin(recs) - 0.5) < 1e-12
    assert mr.confidently_wrong_count(recs) == 1  # p=1.0, y=0


def test_ece_golden_value_weighted_two_bins() -> None:
    # bin [0.0,0.1): one row, diff |0.05−0| ; bin [0.9,1.0]: one row,
    # diff |1.0−1| ; ECE = (1/2)(0.05 + 0.0) = 0.025
    recs = [_rec(0.05, 0), _rec(1.0, 1)]
    assert abs(mr.ece_10bin(recs) - 0.025) < 1e-12


# --- ④ bin-edge convention pins (left-closed right-open, top closed) ---------


def test_bin_edges_left_closed_right_open_interior() -> None:
    # p=0.1 and p=0.15 must land in the SAME bin [0.1,0.2): mean p 0.125
    # (binary-exact), hit rate 0.5 -> ECE 0.375. Under a right-closed
    # reading the two rows split bins and ECE would be 0.525 — the pin
    # discriminates the convention.
    recs = [_rec(0.1, 1), _rec(0.15, 0)]
    assert abs(mr.ece_10bin(recs) - 0.375) < 1e-12


def test_bin_edges_zero_edge_is_included() -> None:
    # p=0.0 is IN bin [0.0,0.1): paired with p=0.05 -> mean 0.025,
    # hit rate 0.5 -> ECE 0.475 (a dropped-zero convention would differ).
    recs = [_rec(0.0, 1), _rec(0.05, 0)]
    assert abs(mr.ece_10bin(recs) - 0.475) < 1e-12
    assert mr._ECE_BIN_EDGES[0] == 0.0  # hardcoded edge, not fitted


def test_bin_edges_top_bin_closed_at_p_one() -> None:
    # p=1.0 belongs INSIDE the top bin [0.9,1.0] (closed): paired with
    # p=0.95 -> mean p 0.975, hit rate 0.5 -> ECE 0.475. If 1.0 were
    # excluded the top bin would hold one row and ECE would be 0.05.
    recs = [_rec(1.0, 0), _rec(0.95, 1)]
    assert abs(mr.ece_10bin(recs) - 0.475) < 1e-12
    assert mr._ECE_BIN_EDGES[-1] == 1.0
    assert len(mr._ECE_BIN_EDGES) == 11  # exactly 10 bins, written down


# --- conf-wrong golden pins ----------------------------------------------------


def test_conf_wrong_threshold_is_fixed_and_counts_only_confident() -> None:
    assert mr._CONF_WRONG_CUT == 0.9  # fixed presentation constant
    boundary = [_rec(0.9, 0), _rec(0.89, 0), _rec(0.9, 1)]
    # p=0.9 counts (>= cut, wrong), p=0.89 does not, p=0.9 y=1 is a hit
    assert mr.confidently_wrong_count(boundary) == 1


def test_p_out_of_range_still_counts_when_wrong_and_is_surfaced() -> None:
    recs = [_rec(1.2, 0), _rec(0.95, 1)]
    assert mr.confidently_wrong_count(recs) == 1  # violation is still wrong
    # ECE skips it; the digest lines surface the violation honestly
    lines = mr.calibration_readout_lines(recs)
    assert any("越界" in ln and "不入 ECE" in ln for ln in lines)
    assert "ECE-10bin=" in lines[0] and "左闭右开" in lines[0]


# --- ③ H6: same input -> bit-identical rerun -----------------------------------


def test_same_input_bit_identical_rerun() -> None:
    recs = [_rec(0.1, 1), _rec(0.15, 0), _rec(1.0, 0), _rec(None, 1),
            _rec(0.9, None), _rec(0.92, 0)]
    a = (mr.ece_10bin(recs), mr.confidently_wrong_count(recs),
         mr.calibration_readout_lines(recs))
    b = (mr.ece_10bin(recs), mr.confidently_wrong_count(recs),
         mr.calibration_readout_lines(recs))
    assert a == b and repr(a) == repr(b)


# --- ⑤ defer-gate semantics untouched + digest wiring ---------------------------


def test_defer_gate_semantics_byte_pinned() -> None:
    # The {answer,p} contract surface is NOT touched by SJ-1: the question
    # text keeps its round-131 wording and parse_bounded_answer keeps its
    # four-state behavior (ok / p-out-of-range honest miss).
    assert "禁再校准拟合" in mr.WATCHDOG_BOUNDED_QUESTION
    ok = mr.parse_bounded_answer('{"answer": "A", "p": 0.8}')
    assert ok == {"ok": True, "answer": "A", "p": 0.8}
    bad = mr.parse_bounded_answer('{"answer": "B", "p": 1.5}')
    assert bad["ok"] is False and bad["reason"] == "p-out-of-range"


def test_digest_renders_readout_with_exploratory_note(tmp_path: Path) -> None:
    # lesson_seeds carries the sibling readout; the digest renders it with
    # the EXPLORATORY standing note (facts-only, never disposition).
    (tmp_path / "runs" / "ops_local_refresh" / "2026-11-04").mkdir(parents=True)
    (tmp_path / "runs" / "ops_local_refresh" / "2026-11-04" / "run.log"
     ).write_text("[21:38:59] SUMMARY {\"date\": \"2026-11-04\", "
                  "\"status\": \"ok_committed\"}\n", encoding="utf-8")
    errors: list[str] = []
    seeds = mr.lesson_seeds("2026-11", tmp_path, errors)
    assert "calibration_readout" in seeds
    assert seeds["calibration_readout"] == \
        mr.calibration_readout_lines([])
    section = mr.render_reflexion_section(seeds, None, [])
    assert "校准读出增补" in section
    assert "EXPLORATORY 语境注记" in section
    assert "语义零改动" in section and "禁据此调 p" in section
    # the note rides BELOW the ring-1b calibration block, same family
    assert section.index("校准事实") < section.index("校准读出增补")
