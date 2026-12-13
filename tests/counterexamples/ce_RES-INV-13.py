"""CE-RES-INV-13: embargo "21 sessions" is really a fixed calendar
Timedelta — identical embargo_sessions, different real coverage, and no
mechanism compares either against 21 sessions.

Matrix row RES-INV-13 (convention): two_arm._folds_from_panel converts
embargo_sessions=21 into embargo_td = dates[21] - dates[0] (calendar
span; the code itself notes "standard trading-day approximation"). This
script builds two panels from REAL NYSE session grids (a January window
vs a Nov-Dec window with clustered holidays) on an isolated HEAD
worktree, feeds both through _folds_from_panel with the same
embargo_sessions=21, and shows the effective embargo Timedelta (and the
resulting fold shapes) differ — with no assertion anywhere. Silent.
"""

from __future__ import annotations

import _celib

_PROBE = (
    "import json, sys\n"
    "import pandas as pd\n"
    "sys.path.insert(0, 'src')\n"
    "from aionis.features.alignment import nyse_sessions\n"
    "from aionis.eval.two_arm import _folds_from_panel\n"
    "def panel(start):\n"
    "    end = pd.Timestamp(start) + pd.Timedelta(days=120)\n"
    "    idx = nyse_sessions(pd.Timestamp(start), end)[:45]\n"
    "    return pd.DataFrame({'date': idx}), idx\n"
    "pa, ia = panel('2026-01-02')\n"
    "pb, ib = panel('2026-11-02')\n"
    "sa = (ia[21] - ia[0])\n"
    "sb = (ib[21] - ib[0])\n"
    "fa = _folds_from_panel(pa, horizon=5, n_splits=3, embargo_sessions=21)\n"
    "fb = _folds_from_panel(pb, horizon=5, n_splits=3, embargo_sessions=21)\n"
    "sizes = lambda fs: [int(len(t.train_idx)) for t in fs]\n"
    "print(json.dumps({'same_embargo_sessions': 21, "
    "'jan_window_21session_calendar_span_days': int(sa.days), "
    "'novdec_window_21session_calendar_span_days': int(sb.days), "
    "'train_sizes_jan': sizes(fa), 'train_sizes_novdec': sizes(fb), "
    "'fold_shapes_differ': sizes(fa) != sizes(fb)}))\n"
)


def main() -> int:
    ce = _celib.Experiment(
        "RES-INV-13", "同一 embargo_sessions=21 在假日簇窗口下实际跨度漂移，无断言",
    )
    with ce.worktree() as wt:
        rc0, _ = _celib.run_pytest(wt, ["tests/test_two_arm.py"], timeout=300)
        ce.observe(f"existing guards: pytest test_two_arm rc={rc0}")

        rc, out = _celib.run_cmd(wt, [_celib.PY, "-c", _PROBE])
        line = next((x for x in out.splitlines() if x.startswith("{")), "")
        ce.observe(f"two-window observation: {line or ('probe rc=' + str(rc))}")

        caught = None
        if rc0 != 0:
            caught = "tests/test_two_arm.py (baseline not green)"
        ce.conclude(caught)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
