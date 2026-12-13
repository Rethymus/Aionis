"""CE-OPS-INV-02: a FROZEN-class health panel silently consuming a DAILY-
refresh input source.

Matrix row OPS-INV-02 (convention): the frozen/daily classification is a
hand-maintained table (panels_health._DATA_HEALTH_MANIFEST); nothing
cross-checks "classification <-> input source". This script flips the
filings panel's US input from the frozen research panel (track_b_panel)
to the daily display panel on an isolated HEAD worktree and runs the
coverage-contract suite (which pins three-table sync but not source-
class alignment). Matrix expectation: all green — silent.
"""

from __future__ import annotations

import _celib

_TARGET = "scripts/export/panels_filings.py"
_OLD = 'us_panel = _load_long_panel("data/cache/track_b_panel.parquet")'
_NEW = 'us_panel = _load_long_panel("data/cache/display_panel.parquet")  # CE-OPS-02'


def main() -> int:
    ce = _celib.Experiment(
        "OPS-INV-02", "frozen 类面板（filings）输入源被换成每日刷新 display_panel",
    )
    with ce.worktree() as wt:
        test_text = _celib.read(wt, "tests/test_data_health_coverage_contract.py")
        census = sum(
            1 for line in test_text.splitlines()
            if "display_panel" in line or "track_b_panel" in line
        )
        ce.observe(f"input-source cross-checks inside the coverage-contract test: {census}")
        base = _celib.run_ruff(wt)[0]
        rc0, _ = _celib.run_pytest(wt, ["tests/test_data_health_coverage_contract.py"])
        ce.observe(f"baseline: ruff rc={base}; pytest test_data_health_coverage_contract rc={rc0}")

        _celib.replace_once(wt, _TARGET, _OLD, _NEW)
        mut = _celib.run_ruff(wt)[0]
        rc1, _ = _celib.run_pytest(wt, ["tests/test_data_health_coverage_contract.py"])
        ce.observe(f"mutated:  ruff rc={mut}; pytest test_data_health_coverage_contract rc={rc1}")

        caught = None
        if base == 0 and mut != 0:
            caught = "ruff check"
        if caught is None and rc0 == 0 and rc1 != 0:
            caught = "tests/test_data_health_coverage_contract.py"
        ce.conclude(caught)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
