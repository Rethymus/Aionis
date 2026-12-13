"""CE-RES-INV-19: non-session date-keyed inputs silently NaN-degrade in
the selection-panel join.

Matrix row RES-INV-19 (convention): ff/macro/extra joins are
equality-joins against the session grid; an input whose dates miss the
grid entirely degrades to all-NaN feature columns that LightGBM natively
swallows — no NaN-rate threshold or warning exists. (Measured pitfall in
constructing this counterexample: a uniform one-day shift still overlaps
the grid's interior, so only a fully OFF-grid input — here Saturday +
Sunday dates — produces the pure degradation shape.) This script builds
a real build_selection_panel on an isolated HEAD worktree whose ff input
lands entirely off the session grid, and shows the ff feature column
comes out 100% NaN with zero warnings. Silent.
"""

from __future__ import annotations

import _celib

_PROBE = (
    "import json, sys, warnings\n"
    "import pandas as pd\n"
    "sys.path.insert(0, 'src')\n"
    "from aionis.features.selection_panel import build_selection_panel\n"
    "idx = pd.bdate_range('2026-07-13', periods=6)\n"
    "prices = pd.DataFrame({'A': [10.0, 10.1, 10.2, 10.3, 10.4, 10.5], "
    "'B': [20.0, 20.1, 20.2, 20.3, 20.4, 20.5]}, index=idx)\n"
    "empty_fund = pd.DataFrame(columns=['ticker', 'metric', 'value', 'filed', 'end', 'form'])\n"
    "ff = pd.DataFrame({'ff_mkt_rf': [0.1, 0.2]}, "
    "index=pd.DatetimeIndex(['2026-07-18', '2026-07-19']))  # Sat+Sun: zero grid overlap\n"
    "with warnings.catch_warnings(record=True) as caught:\n"
    "    warnings.simplefilter('always')\n"
    "    panel = build_selection_panel(prices, empty_fund, horizon=3, tickers=['A', 'B'], ff=ff)\n"
    "ff_cols = [c for c in panel.columns if c.startswith('ff_')]\n"
    "nan_rate = float(panel[ff_cols].isna().to_numpy().mean()) if ff_cols else None\n"
    "print(json.dumps({'ff_columns': ff_cols, 'ff_nan_rate': nan_rate, "
    "'warnings_emitted': len(caught), 'rows': int(len(panel))}))\n"
)


def main() -> int:
    ce = _celib.Experiment(
        "RES-INV-19", "ff 输入整体错位一天：join miss→全 NaN 静默降级，零警告",
    )
    with ce.worktree() as wt:
        rc0, _ = _celib.run_pytest(wt, ["tests/test_two_arm.py"], timeout=300)
        ce.observe(f"existing guards: pytest test_two_arm rc={rc0}")

        rc, out = _celib.run_cmd(wt, [_celib.PY, "-c", _PROBE])
        line = next((x for x in out.splitlines() if x.startswith("{")), "")
        ce.observe(f"off-grid join observation: {line or ('probe rc=' + str(rc))}")

        caught = None
        if rc0 != 0:
            caught = "tests/test_two_arm.py (baseline not green)"
        ce.conclude(caught)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
