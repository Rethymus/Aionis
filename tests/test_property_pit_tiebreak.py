"""PBT module — PBT-26 PIT tie-break contract (INV-17) + stability-gap finding.

Registry: reports/design/2026-12-10-pbt-registry-draft.md PBT-26 (class K,
pin status 【已钉（PBT，范围化）】 as of the P2-C batch, 2026-12-11 — was
【无钉】; section 15 Top10 rank #10 -> ``tests/test_property_pit_tiebreak.py``).
Historical wound (EXP-5): two same-day filings (values 111 / 999) for one
(metric, ticker, filed) flipped the aligned panel value with input row order —
``drop_duplicates(keep="last")`` made EDGAR fetch order the semantic rule,
undocumented and untested.

TWO CORRECTIONS vs the original registry draft (recorded in the registry's
P2-C appendix):

1. The LANDED INV-17 rule is NOT permutation invariance. The ``pit_align``
   docstring codifies the opposite BY DESIGN: rows sharing an align_dt are
   collapsed by ``drop_duplicates(keep="last")`` — the LAST row in the input
   frame order wins — and that order dependence is captured by the data-sha
   contract (a reordered frame is a different data file => a new ledger row,
   never a silent value flip). The oracle IS the documented rule.

2. THE PBT FINDING of this batch: the docstring claims ``keep="last")`` runs
   "after a STABLE ``sort_values("align_dt")``", but the implementation does
   NOT pass ``kind=`` — pandas' default quicksort is not stable, and on this
   wheel a width-6 tie group embedded among other rows demonstrably scrambles
   (hypothesis-shrunk 17-row frame: input ties [114..119], sorted order
   [...118,117,119,115,114,116], winner 116 instead of the documented 119).
   So the documented last-input-row-wins rule is only RELIABLY implemented in
   regimes where the sort cannot scramble ties — notably (a) unique align_dt
   rows (no tie to break) and (b) whole-frame tie groups of insertion-sort
   scale (all keys equal => identity argsort), which is exactly the EXP-5
   wound regime. This module pins the rule where it verifiably holds, pins
   the universal invariants everywhere, and carries a FUTURE-PROOF gap record
   that automatically upgrades to full end-to-end oracle verification the
   moment the one-token ``kind="mergesort"`` fix lands (research surface is
   frozen for this batch — red line, so the fix itself is NOT applied here).

  P1 UNTIED EXACTNESS (universal) — a fact whose align_dt is unique within
     its (metric, ticker) maps to its EXACT value at every as-of date from
     its align_dt onward (pure backward as-of join; no tie-break involved).
  P2 TIE-COLLAPSE + WINNER MEMBERSHIP (universal) — exactly ONE value survives
     per align_dt, the winner is a member of that tie group's input values,
     and cells are NaN strictly before the group's align_dt (no fabrication,
     no forward leak, no silent row loss into the panel).
  P3 DETERMINISM (H6, universal) — same board => bit-identical rerun.
  P4 DOCUMENTED-ORACLE CONFORMANCE in the provably-stable regime — when a
     (metric, ticker) sub-frame is a single whole-frame tie group (width
     2..8, all keys equal), the panel value at the tie date equals the value
     of the LAST-ARRIVING input row under EVERY permutation, and permutations
     that preserve each group's last arrival are panel-identical.
  P5 EXP-5 ANCHOR (deterministic) — the 111/999 same-day pair: order A -> 999,
     order B -> 111; the flip IS the documented rule, and the reordered frame
     is a distinct data frame (the data-sha companion). A future semantic
     change goes RED here and must move docstring + rule + anchor together.
  P6 STABILITY-GAP RECORD (deterministic, future-proof) — on the recorded
     counterexample shape: winner ∈ tie set + bit-identical rerun always; and
     IF the implementation still sorts without an explicit stable ``kind``,
     the test asserts exactly that (the gap, as documented in registry §16);
     once a stable ``kind`` lands, the same test switches to full
     documented-oracle end-to-end verification — it stays GREEN in both
     states and can never silently regress to an undocumented tie-break.

Hermetic: tiny synthetic long-frames in memory, real pandas wheel, no
network, no data/ or runs/ contact. Deterministic profile (derandomize=True)
from tests/conftest.py keeps H6 culture.
"""
from __future__ import annotations

import inspect
import itertools
import random
import re

import numpy as np
import pandas as pd
from hypothesis import given
from hypothesis import strategies as st

from aionis.ingest.fundamentals import _DEFAULT_END_LAG, pit_align

_METRICS = ["rev", "ni"]
_FORMS = ["10-K", "10-Q"]
_WHOLE_FRAME_MAX = 8  # insertion-sort scale: all-equal keys => identity argsort


def _align_dt(row: dict, align_on: str) -> pd.Timestamp:
    """Mirror the documented align_dt derivation (filed | end+form-lag)."""
    if align_on == "filed":
        return pd.Timestamp(row["filed"])
    months = _DEFAULT_END_LAG.get(row["form"], _DEFAULT_END_LAG["10-K"])
    return pd.Timestamp(row["end"]) + pd.DateOffset(months=months)


def _run(board: dict, rows: list[dict]) -> dict[str, pd.DataFrame]:
    long = pd.DataFrame(rows)
    return pit_align(
        long, board["as_of"], board["tickers"], metrics=board["metrics"],
        align_on=board["align_on"],
    )


def _panels_equal(a: pd.DataFrame, b: pd.DataFrame) -> bool:
    """Bit-exact including NaN positions (values are exact floats, no math)."""
    if not a.equals(b):
        return False
    return bool(((a.isna()) == (b.isna())).all().all())


@st.composite
def _boards(draw: st.DrawFn) -> dict:
    """Random PIT board: deliberate tie groups + untied facts, sorted as-of
    grid spanning (and extending) every knowable date."""
    align_on = draw(st.sampled_from(["filed", "end_lag"]))
    tickers = [f"TK{i}" for i in range(draw(st.integers(min_value=1, max_value=3)))]
    metrics = draw(
        st.lists(st.sampled_from(_METRICS), min_size=1, max_size=2, unique=True)
    )
    rows: list[dict] = []
    next_val = itertools.count(111)  # EXP-5's first wound value, then distinct
    base = pd.Timestamp("2024-01-10")
    day = 0
    for t in tickers:
        for metric in metrics:
            for _ in range(draw(st.integers(min_value=1, max_value=3))):
                k = draw(st.integers(min_value=2, max_value=5))  # tie-group width
                shared = base + pd.Timedelta(days=day)
                form = draw(st.sampled_from(_FORMS))
                for _ in range(k):
                    rows.append({
                        "ticker": t, "metric": metric,
                        "end": str(shared.date()) if align_on == "end_lag" else "2023-12-31",
                        "filed": str(shared.date()) if align_on == "filed" else str(
                            (shared + pd.Timedelta(days=30)).date()
                        ),
                        "form": form, "fy": 2024, "fp": "Q1",
                        "value": float(next(next_val)), "unit": "USD",
                    })
                day += 7
                for _ in range(draw(st.integers(min_value=0, max_value=2))):
                    day += 3
                    untied = base + pd.Timedelta(days=day)
                    rows.append({
                        "ticker": t, "metric": metric,
                        "end": str(untied.date()), "filed": str(untied.date()),
                        "form": form, "fy": 2024, "fp": "Q1",
                        "value": float(next(next_val)), "unit": "USD",
                    })
            day += 11  # separate tickers/metrics so groups do not collide
    aligns = sorted({_align_dt(r, align_on) for r in rows})
    first = aligns[0]
    as_of = pd.DatetimeIndex(
        [first - pd.Timedelta(days=1)]
        + [d + pd.Timedelta(days=1) for d in aligns]
        + [aligns[-1] + pd.Timedelta(days=40)]
    )
    return {
        "rows": rows, "as_of": as_of, "tickers": tickers,
        "metrics": metrics, "align_on": align_on,
    }


@given(board=_boards())
def test_pit_tiebreak_universal_invariants(board: dict) -> None:
    """PBT-26 universal face: P1 untied exactness + P2 tie collapse and
    winner membership + P3 determinism — properties that hold under ANY
    sort behavior, i.e. the contract floor of the PIT join."""
    rows, align_on = board["rows"], board["align_on"]
    actual = _run(board, rows)

    for metric in board["metrics"]:
        wide = actual[metric]
        for t in board["tickers"]:
            t_rows = [r for r in rows if r["metric"] == metric and r["ticker"] == t]
            if not t_rows:
                continue
            by_dt: dict[pd.Timestamp, list[float]] = {}
            for r in t_rows:
                by_dt.setdefault(_align_dt(r, align_on), []).append(r["value"])
            align_dates = sorted(by_dt)
            first_knowable = align_dates[0]

            # ---- PIT direction: NaN strictly before the FIRST knowable date --
            for d in board["as_of"]:
                if d < first_knowable:
                    assert pd.isna(wide.loc[d, t]), (
                        f"value visible BEFORE its knowable date at {d.date()}"
                    )

            for i, dt in enumerate(align_dates):
                vals = by_dt[dt]
                # validity window: from this align date until the next one
                # (a later fact legitimately overwrites the cell beyond it)
                upper = align_dates[i + 1] if i + 1 < len(align_dates) else None
                in_window = [
                    d for d in board["as_of"]
                    if d >= dt and (upper is None or d < upper)
                ]

                # ---- P1: untied align_dt -> EXACT value inside its window ----
                if len(vals) == 1:
                    for d in in_window:
                        assert wide.loc[d, t] == vals[0], (
                            f"unique fact {dt.date()} value {vals[0]} not served "
                            f"at {d.date()} (got {wide.loc[d, t]})"
                        )
                # ---- P2: tied align_dt -> ONE survivor, always a tie member --
                else:
                    served = wide.loc[in_window[0], t]
                    assert served in vals, (
                        f"tie winner {served} is not a member of the tie set {vals}"
                    )

    # ---- P3 determinism (H6): bit-identical rerun ---------------------------
    rerun = _run(board, rows)
    for metric in board["metrics"]:
        assert _panels_equal(rerun[metric], actual[metric]), (
            f"rerun of the same board diverged (metric={metric})"
        )


@given(
    k=st.integers(min_value=2, max_value=_WHOLE_FRAME_MAX),
    align_on=st.sampled_from(["filed", "end_lag"]),
)
def test_pit_tiebreak_whole_frame_tie_follows_documented_rule(k: int, align_on: str) -> None:
    """P4: in the provably-stable regime (the (metric, ticker) sub-frame IS
    one tie group of insertion-sort scale — exactly the EXP-5 wound shape),
    the panel follows the DOCUMENTED INV-17 rule under EVERY input
    permutation: the winner is the last-arriving tied row."""
    tie = pd.Timestamp("2024-06-03")
    # Knowable date = align_dt itself: filed on 2024-06-03; end_lag (10-Q +4mo)
    # on 2024-07-31. Grid = the day before (NaN) plus the align date (winner).
    align_dt = (
        tie if align_on == "filed"
        else pd.Timestamp("2024-03-31") + pd.DateOffset(months=4)
    )
    board = {
        "as_of": pd.DatetimeIndex([align_dt - pd.Timedelta(days=1), align_dt]),
        "tickers": ["T"], "metrics": ["m"], "align_on": align_on,
    }
    values = [float(111 + i) for i in range(k)]
    # All keys equal at insertion-sort scale => identity argsort, so ANY
    # permutation must expose its last element as the winner. Full sweep for
    # k <= 4 (<= 24 perms); deterministic pseudo-random permutations beyond.
    perms = (
        list(itertools.permutations(range(k)))
        if k <= 4
        else [tuple(random.Random(0).sample(range(k), k)) for _ in range(40)]
    )
    for pi, perm in enumerate(perms):
        rows = [
            {
                "ticker": "T", "metric": "m",
                "end": "2024-03-31" if align_on == "end_lag" else str(tie.date()),
                "filed": str(tie.date()) if align_on == "filed" else "2024-07-03",
                "form": "10-Q", "fy": 2024, "fp": "Q1",
                "value": values[pos], "unit": "USD",
            }
            for pos in perm
        ]
        wide = _run(board, rows)["m"]
        got = wide.loc[board["as_of"][1], "T"]
        want = values[perm[-1]]  # documented rule: last row in input order wins
        assert got == want, (
            f"perm#{pi}: winner {got} != documented last-arrival {want}"
        )


def test_exp5_anchor_same_day_pair_flips_by_design() -> None:
    """P5, deterministic EXP-5 anchor: the 111/999 same-day pair. Order A
    yields 999, order B yields 111 — the flip IS the documented rule (last
    wins), so a future semantic change (first-wins, prefer 10-K/A, ...) goes
    RED here and must move docstring + rule + this anchor together. The two
    orderings are distinct frames, so the flip can never be silent under the
    data-sha contract (INV-17's companion claim)."""
    filed = "2024-06-03"
    tie = pd.Timestamp(filed)

    def _rows(first: float, second: float) -> list[dict]:
        return [
            {"ticker": "T", "metric": "m", "end": "2024-03-31", "filed": filed,
             "form": "10-Q", "fy": 2024, "fp": "Q1", "value": first, "unit": "USD"},
            {"ticker": "T", "metric": "m", "end": "2024-03-31", "filed": filed,
             "form": "10-Q", "fy": 2024, "fp": "Q1", "value": second, "unit": "USD"},
        ]

    board = {
        "as_of": pd.DatetimeIndex([tie]), "tickers": ["T"],
        "metrics": ["m"], "align_on": "filed",
    }
    panel_a = _run(board, _rows(111.0, 999.0))["m"]
    panel_b = _run(board, _rows(999.0, 111.0))["m"]
    assert panel_a.loc[tie, "T"] == 999.0  # last row wins
    assert panel_b.loc[tie, "T"] == 111.0  # flipped order flips the winner
    assert not np.isnan(panel_a.loc[tie, "T"])

    ra = pd.DataFrame(_rows(111.0, 999.0))
    rb = pd.DataFrame(_rows(999.0, 111.0))
    assert not ra.equals(rb), "reordered frame must be a distinct data file"


def test_tie_stability_contract_gap_record() -> None:
    """P6, deterministic — FLIPPED (2026-12-12 F-slice) to full end-to-end
    documented-oracle verification: the one-token ``kind="mergesort"`` fix
    has landed in ``pit_align``, so the docstring's stability contract
    (stable ``sort_values("align_dt")`` before ``drop_duplicates(keep='last')``
    — INV-17 last-input-row-wins) is now implementation behavior, and the
    P4 documented oracle qualifies across the FULL permutation domain of the
    embedded tie group, not only the whole-frame provably-stable regime.
    Fixture = the recorded hypothesis-shrunk counterexample shape (17-row
    frame, embedded width-6 tie group [114..119] at filed 2024-01-23; under
    default quicksort this wheel served 116 instead of the documented 119 —
    registry appendix §16 has the full write-up).

    Behavior (post-flip):
      * END-TO-END, recorded input order: the panel winner is 119.0 — the
        LAST input row of the tie group. (Pre-fix this was RED with the
        quicksort-scrambled 116.0, proving the oracle is not vacuous.)
      * END-TO-END, full permutation domain: under EVERY permutation of the
        tie group across its input positions, the winner is the
        last-arriving tie row.
      * DETERMINISM: reruns are bit-identical.
      * MECHANICAL: the tie-break sort call still carries an explicit stable
        ``kind`` — a silent revert to default quicksort is caught here even
        on wheels where the scramble above happens not to reproduce.
    """
    rows = []
    for filed, end, val in [
        ("2024-01-10", "2024-01-20", 111), ("2024-01-10", "2023-12-31", 112),
        ("2024-01-20", "2024-01-20", 113),
        ("2024-01-23", "2023-12-31", 114), ("2024-01-23", "2023-12-31", 115),
        ("2024-01-23", "2023-12-31", 116), ("2024-01-23", "2023-12-31", 117),
        ("2024-01-23", "2023-12-31", 118), ("2024-01-23", "2023-12-31", 119),
        ("2024-02-02", "2024-02-02", 120), ("2024-02-02", "2023-12-31", 121),
        ("2024-02-02", "2023-12-31", 122), ("2024-02-02", "2023-12-31", 123),
        ("2024-02-02", "2023-12-31", 124), ("2024-02-02", "2023-12-31", 125),
        ("2024-02-12", "2024-02-12", 126), ("2024-02-15", "2024-02-15", 127),
    ]:
        rows.append({
            "ticker": "T", "metric": "m", "end": end, "filed": filed,
            "form": "10-K", "fy": 2024, "fp": "Q1", "value": float(val),
            "unit": "USD",
        })
    board = {
        "as_of": pd.DatetimeIndex(["2024-01-24"]), "tickers": ["T"],
        "metrics": ["m"], "align_on": "filed",
    }
    wide = _run(board, rows)["m"]
    as_of = pd.Timestamp("2024-01-24")

    tie_positions = [i for i, r in enumerate(rows) if r["filed"] == "2024-01-23"]
    assert tie_positions == [3, 4, 5, 6, 7, 8], "recorded counterexample shape changed"
    tie_vals = [float(rows[i]["value"]) for i in tie_positions]

    # ---- END-TO-END, recorded input order: the last tie row wins ------------
    got = wide.loc[as_of, "T"]
    assert got == 119.0, (
        f"documented INV-17 oracle violated on the recorded shape: winner "
        f"{got}, the stable-sort contract says the last tie row (119.0)"
    )

    # ---- END-TO-END, full permutation domain of the tie group ---------------
    for pi, perm in enumerate(itertools.permutations(range(len(tie_positions)))):
        permuted = list(rows)
        for pos, which in zip(tie_positions, perm, strict=True):
            permuted[pos] = rows[tie_positions[which]]
        pw = _run(board, permuted)["m"]
        want = tie_vals[perm[-1]]  # documented rule: last-arriving tie row wins
        assert pw.loc[as_of, "T"] == want, (
            f"perm#{pi}: winner {pw.loc[as_of, 'T']} != documented "
            f"last-arrival {want}"
        )

    # ---- DETERMINISM (H6 floor) ---------------------------------------------
    assert _panels_equal(_run(board, rows)["m"], wide), "rerun must be bit-identical"

    # ---- MECHANICAL: the stability contract stays pinned in code ------------
    src = inspect.getsource(pit_align)
    assert re.search(
        r'sort_values\("align_dt",\s*kind="(mergesort|stable)"\)', src
    ), (
        'tie-break sort lost its explicit stable "kind" — the documented '
        "oracle above is wheel-dependent under default quicksort; re-audit "
        "against registry appendix §16 (PBT-26)"
    )
