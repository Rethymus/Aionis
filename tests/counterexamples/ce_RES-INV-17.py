"""CE-RES-INV-17: pit_align's same-day tie-break is input-order-sensitive
("last input row wins") with no behavioral assertion.

Matrix row RES-INV-17 (convention, documented since the 2026-12-11 fix
wave): same align_dt rows resolve by underlying row order via a stable
mergesort + keep="last"; a row reorder changes the PIT value silently.
The ledger cannot see it either — but a parquet sha WOULD change (new
sig), so account integrity rides on RES-INV-03. This script feeds the
real pit_align the same two facts in both input orders on an isolated
HEAD worktree and shows the cell value flips, with the fundamentals
suite green. Silent.
"""

from __future__ import annotations

import _celib

_PROBE = (
    "import json, sys\n"
    "import pandas as pd\n"
    "sys.path.insert(0, 'src')\n"
    "from aionis.ingest.fundamentals import pit_align\n"
    "def long(v_first):\n"
    "    rows = [\n"
    "        {'ticker': 'A', 'metric': 'equity', 'value': v_first, 'filed': '2026-03-01', "
    "'end': '2025-12-31', 'form': '10-K'},\n"
    "        {'ticker': 'A', 'metric': 'equity', 'value': 100.0 if v_first != 100.0 else 200.0, "
    "'filed': '2026-03-01', 'end': '2025-12-31', 'form': '10-K'},\n"
    "    ]\n"
    "    return pd.DataFrame(rows)\n"
    "dates = pd.DatetimeIndex(['2026-03-05', '2026-03-06', '2026-03-09'])\n"
    "pa = pit_align(long(200.0), dates, ['A'], metrics=['equity'], align_on='filed')['equity']\n"
    "pb = pit_align(long(100.0), dates, ['A'], metrics=['equity'], align_on='filed')['equity']\n"
    "print(json.dumps({'value_input_200_first': float(pa.iloc[-1, 0]), "
    "'value_input_100_first': float(pb.iloc[-1, 0]), "
    "'order_sensitive': bool(pa.iloc[-1, 0] != pb.iloc[-1, 0]), "
    "'assertion_type': None}))\n"
)


def main() -> int:
    ce = _celib.Experiment(
        "RES-INV-17", "pit_align 同日 filed 两行换序：PIT 值翻转，无 tie-break 断言",
    )
    with ce.worktree() as wt:
        rc0, _ = _celib.run_pytest(wt, ["tests/test_fundamentals.py"], timeout=300)
        ce.observe(f"existing guards: pytest test_fundamentals rc={rc0}")

        rc, out = _celib.run_cmd(wt, [_celib.PY, "-c", _PROBE])
        line = next((x for x in out.splitlines() if x.startswith("{")), "")
        ce.observe(f"tie-break observation: {line or ('probe rc=' + str(rc))}")

        caught = None
        if rc0 != 0:
            caught = "tests/test_fundamentals.py (baseline not green)"
        ce.conclude(caught)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
