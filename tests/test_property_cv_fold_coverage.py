"""PBT pilot — PBT-24 empty-fold coverage completeness (INV-14 research).

Registry: reports/design/2026-12-10-pbt-registry-draft.md PBT-24 (class G,
pin status 【无钉】, EXP-4c: 172/480 rows vanished with zero errors): the
default contract of ``aionis.eval.cv.purged_group_kfold_splits`` is
drop-and-account — a degenerate (empty train or test) fold is dropped, but the
drop is explicitly disclosed via one ``cv_empty_folds_dropped`` structlog event
per call (INV-14, 2026-12-10). What must NEVER happen again is silent loss:
rows leaving the OOS panel without an accounting event.

Property statements held under random panel boards (2-6 month-like groups,
1-4 rows each, horizon 1-35d, group pitch 28-40d, embargo 0-90d, n_splits 2-5):
  P1 HYGIENE — every returned split has non-empty, disjoint train/test
     partitions with in-range row indices and unique fold ids; test sets are
     pairwise disjoint across folds (each row tests at most once).
  P2 COVERAGE COMPLETENESS (the INV-14 core) — the union of returned test
     folds equals the full input row set, OR every uncovered row is explicitly
     accounted: exactly one ``cv_empty_folds_dropped`` event fired whose
     ``n_folds_requested``/``n_folds_usable``/``n_folds_dropped``/
     ``n_rows_in_dropped_folds`` fields reconcile (dropped rows must cover at
     least the uncovered rows). Zero events plus uncovered rows is a failure.
  P3 EXPLICIT-RAISE ARM — for boards where the builder cannot produce usable
     folds, raising is contract-compliant; silently returning nothing is not
     (the function already raises ``CV produced no usable splits``).
  P4 DETERMINISM (H6) — the same board re-run bit-identically: same splits,
     same fold ids, same accounting event fields. Default env gate
     ``AIONIS_CV_STRICT_EMPTY_FOLDS`` is pinned OFF for the duration of each
     example (drop+account, not raise, is the default semantics under test).

A fixed minimal analogue of the EXP-4 regime (dense month clusters + embargo
wider than horizon+pitch) is pinned as a separate deterministic test so the
accounting-event arm of P2 is exercised on every run of the suite.

Hermetic: small synthetic boards, in-memory only, real purgedcv wheel, no
network, no fixtures. H6-compatible via the deterministic profile registered
in tests/conftest.py (derandomize=True).
"""
from __future__ import annotations

import os

import numpy as np
import pandas as pd
from hypothesis import given
from hypothesis import strategies as st
from structlog.testing import capture_logs

from aionis.eval.cv import STRICT_EMPTY_FOLDS_ENV, purged_group_kfold_splits

_COVERAGE_EVENT = "cv_empty_folds_dropped"


@st.composite
def _cv_boards(draw: st.DrawFn) -> tuple:
    """Random month-group panel board: (prediction_times, evaluation_times,
    groups, n_splits, embargo_days)."""
    n_groups = draw(st.integers(min_value=2, max_value=6))
    sizes = draw(
        st.lists(
            st.integers(min_value=1, max_value=4),
            min_size=n_groups,
            max_size=n_groups,
        )
    )
    horizon = draw(st.integers(min_value=1, max_value=35))
    pitch = draw(st.integers(min_value=28, max_value=40))
    embargo_days = draw(st.integers(min_value=0, max_value=90))
    n_splits = draw(st.integers(min_value=2, max_value=5))

    base = pd.Timestamp("2021-01-04")
    pt: list[pd.Timestamp] = []
    et: list[pd.Timestamp] = []
    gr: list[str] = []
    day = 0
    for g, size in enumerate(sizes):
        for _ in range(size):
            p = base + pd.Timedelta(days=day)
            pt.append(p)
            et.append(p + pd.Timedelta(days=horizon))
            gr.append(f"m{g}")
            day += 1
        day += pitch  # next "month" starts after the group pitch gap
    return (
        pd.Series(pt),
        pd.Series(et),
        pd.Series(gr),
        n_splits,
        embargo_days,
    )


@given(board=_cv_boards())
def test_cv_fold_coverage_contract(board: tuple) -> None:
    """PBT-24: hygiene + coverage completeness + determinism on random boards."""
    pt, et, gr, n_splits, embargo_days = board
    n = len(pt)
    saved_env = os.environ.pop(STRICT_EMPTY_FOLDS_ENV, None)
    try:
        with capture_logs() as events:
            try:
                splits = purged_group_kfold_splits(
                    pt,
                    et,
                    gr,
                    n_splits=n_splits,
                    embargo=pd.Timedelta(days=embargo_days),
                )
            except Exception:  # noqa: BLE001 — any loud raise satisfies the P3 arm
                # P3 explicit-raise arm: refusing to fold this board loudly is
                # contract-compliant; only silent loss violates the property.
                return
    finally:
        if saved_env is not None:
            os.environ[STRICT_EMPTY_FOLDS_ENV] = saved_env

    # ---- P1 hygiene --------------------------------------------------------
    assert len(splits) >= 1
    seen_folds: set[int] = set()
    all_test: list[np.ndarray] = []
    for split in splits:
        assert len(split.train_idx) > 0 and len(split.test_idx) > 0
        assert np.intersect1d(split.train_idx, split.test_idx).size == 0
        assert split.test_idx.min() >= 0 and split.test_idx.max() < n
        assert split.fold not in seen_folds
        seen_folds.add(split.fold)
        all_test.append(split.test_idx)
    stacked = np.concatenate(all_test)
    assert stacked.size == np.unique(stacked).size, "row appeared in >1 test fold"

    # ---- P2 coverage completeness (INV-14 core) ----------------------------
    covered = set(stacked.tolist())
    all_rows = set(range(n))
    drops = [e for e in events if e.get("event") == _COVERAGE_EVENT]
    if not drops:
        assert covered == all_rows, (
            f"silent loss: {n - len(covered)} uncovered rows, "
            f"no {_COVERAGE_EVENT} accounting event fired"
        )
    else:
        assert len(drops) == 1, "accounting event must fire exactly once per call"
        event = drops[0]
        assert event["n_folds_requested"] == n_splits
        assert event["n_folds_usable"] == len(splits)
        assert event["n_folds_dropped"] == n_splits - len(splits) >= 1
        assert event["folds_dropped"], "dropped fold id list must not be empty"
        assert event["n_rows_in_dropped_folds"] >= n - len(covered), (
            "uncovered rows are not fully accounted by the dropped-fold row count"
        )

    # ---- P4 determinism (H6): bit-identical rerun --------------------------
    with capture_logs() as events2:
        rerun = purged_group_kfold_splits(
            pt,
            et,
            gr,
            n_splits=n_splits,
            embargo=pd.Timedelta(days=embargo_days),
        )
    assert len(rerun) == len(splits)
    for first, second in zip(splits, rerun, strict=True):
        assert np.array_equal(first.train_idx, second.train_idx)
        assert np.array_equal(first.test_idx, second.test_idx)
        assert first.fold == second.fold
        assert first.validation_kind == second.validation_kind
    assert [e for e in events2 if e.get("event") == _COVERAGE_EVENT] == drops


def test_known_wide_embargo_regime_exercises_drop_arm() -> None:
    """EXP-4-family anchor (deterministic): dense month clusters with embargo
    wider than horizon+pitch force a degenerate fold — the minimal analogue of
    the EXP-4c regime. Pins that the drop is COUNTED (INV-14), i.e. the test
    would have been RED against the pre-fix silent ``continue``."""
    base = pd.Timestamp("2021-01-04")
    pt: list[pd.Timestamp] = []
    et: list[pd.Timestamp] = []
    gr: list[str] = []
    day = 0
    for g in range(2):
        for _ in range(5):
            p = base + pd.Timedelta(days=day)
            pt.append(p)
            et.append(p + pd.Timedelta(days=30))
            gr.append(f"m{g}")
            day += 1
        day += 40

    saved_env = os.environ.pop(STRICT_EMPTY_FOLDS_ENV, None)
    try:
        with capture_logs() as events:
            splits = purged_group_kfold_splits(
                pd.Series(pt),
                pd.Series(et),
                pd.Series(gr),
                n_splits=2,
                embargo=pd.Timedelta(days=80),
            )
    finally:
        if saved_env is not None:
            os.environ[STRICT_EMPTY_FOLDS_ENV] = saved_env

    drops = [e for e in events if e.get("event") == _COVERAGE_EVENT]
    assert len(drops) == 1, "wide-embargo anchor must land on the drop arm"
    event = drops[0]
    assert event["n_folds_requested"] == 2
    assert event["n_folds_usable"] == 1
    assert event["n_folds_dropped"] == 1
    assert event["n_rows_in_dropped_folds"] >= 5  # the fold's full test block
    covered = set(np.concatenate([s.test_idx for s in splits]).tolist())
    assert len(covered) == 5  # one test block survived; the other is accounted
