"""CE-RES-INV-20: an all-NaN month-end silently vanishes from the monthly
IC series.

Matrix row RES-INV-20 (convention): rank_ic_monthly keeps month-end rows
via transform("max") AFTER dropna, and rank_ic_by_date drops sub-min_rows
dates; a month whose month-end is NaN shrinks n_months with no warning.
This script feeds the real rank_ic_monthly a three-month panel whose
middle month is entirely NaN on an isolated HEAD worktree: the month
disappears from the IC index with zero warnings. Silent.
"""

from __future__ import annotations

import _celib

_PROBE = (
    "import json, sys, warnings\n"
    "import numpy as np\n"
    "import pandas as pd\n"
    "sys.path.insert(0, 'src')\n"
    "from aionis.eval.rank_ic import rank_ic_monthly\n"
    "rows = []\n"
    "for month, sessions in (('2026-01', 3), ('2026-02', 3), ('2026-03', 3)):\n"
    "    for d in range(sessions):\n"
    "        day = pd.Timestamp(f'{month}-{d + 1:02d}')\n"
    "        for t in 'ABCDEF':\n"
    "            dead = month == '2026-02'\n"
    "            rows.append({'date': day, 'ticker': t, "
    "'score': np.nan if dead else float(np.random.default_rng(d * 7 + ord(t)).normal()), "
    "'y': float(np.random.default_rng(d * 11 + ord(t)).normal())})\n"
    "panel = pd.DataFrame(rows)\n"
    "with warnings.catch_warnings(record=True) as caught:\n"
    "    warnings.simplefilter('always')\n"
    "    ic = rank_ic_monthly(panel, 'score', 'y', min_rows=3)\n"
    "months_out = sorted({str(ts.period) if hasattr(ts, 'period') else str(ts)[:7] "
    "for ts in ic.index})\n"
    "print(json.dumps({'months_in_panel': ['2026-01', '2026-02', '2026-03'], "
    "'months_in_ic': months_out, 'vanished': '2026-02' not in months_out, "
    "'warnings_emitted': len(caught)}))\n"
)


def main() -> int:
    ce = _celib.Experiment("RES-INV-20", "整月 NaN 月末：该月 IC 静默消失，n_months 缩小无警告")
    with ce.worktree() as wt:
        rc0, _ = _celib.run_pytest(wt, ["tests/test_rank_ic.py"], timeout=300)
        ce.observe(f"existing guards: pytest test_rank_ic rc={rc0}")

        rc, out = _celib.run_cmd(wt, [_celib.PY, "-c", _PROBE])
        line = next((x for x in out.splitlines() if x.startswith("{")), "")
        ce.observe(f"vanished-month observation: {line or ('probe rc=' + str(rc))}")

        caught = None
        if rc0 != 0:
            caught = "tests/test_rank_ic.py (baseline not green)"
        ce.conclude(caught)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
