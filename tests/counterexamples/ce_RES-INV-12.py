"""CE-RES-INV-12: feeding the CV main path row-shuffled input (group
first-appearance != chronological order).

Matrix row RES-INV-12 (convention): two_arm._clean_panel's
sort_values(["date","ticker"]) structurally guarantees first-appearance
order, and the matrix states the CV main path has no group-monotonic
assertion. This script feeds the real purged_group_kfold_splits API a
deliberately row-REVERSED input on an isolated HEAD worktree and records
what actually happens. HONEST REFINEMENT: the experiment is expected to
turn RED — purgedcv's own validate_times rejects non-monotonic
prediction_times at construction — meaning the hazard the matrix worried
about is unreachable through the documented API. The verdict below is
whatever the run shows, no preferencing.
"""

from __future__ import annotations

import _celib

_PROBE = (
    "import json, sys\n"
    "import pandas as pd\n"
    "sys.path.insert(0, 'src')\n"
    "from aionis.eval.cv import purged_group_kfold_splits\n"
    "dates = pd.bdate_range('2026-03-02', periods=30)\n"
    "pt = pd.Series(dates)\n"
    "et = pd.Series(dates + pd.Timedelta(days=3))\n"
    "gr = pd.Series(dates.to_period('M').astype(str))\n"
    "out = {}\n"
    "s = purged_group_kfold_splits(pt, et, gr, n_splits=2)\n"
    "out['sorted_call_folds'] = len(s)\n"
    "perm = list(range(29, -1, -1))\n"
    "try:\n"
    "    purged_group_kfold_splits(pt[perm].reset_index(drop=True), "
    "et[perm].reset_index(drop=True), gr[perm].reset_index(drop=True), n_splits=2)\n"
    "    out['unsorted_input'] = 'accepted silently'\n"
    "except ValueError as exc:\n"
    "    out['unsorted_input'] = 'REJECTED: ' + str(exc)\n"
    "print(json.dumps(out))\n"
)


def main() -> int:
    ce = _celib.Experiment("RES-INV-12", "cv 主路径喂入乱序行：first-appearance≠时序能否静默通过")
    with ce.worktree() as wt:
        rc0, _ = _celib.run_pytest(wt, ["tests/test_cv.py"], timeout=300)
        ce.observe(f"existing guards: pytest test_cv rc={rc0}")

        rc, out = _celib.run_cmd(wt, [_celib.PY, "-c", _PROBE])
        line = next((x for x in out.splitlines() if x.startswith("{")), "")
        ce.observe(f"unsorted-input call: {line or ('probe rc=' + str(rc))}")

        caught = None
        if rc0 != 0:
            caught = "tests/test_cv.py (baseline not green)"
        if caught is None and "REJECTED" in line:
            caught = "purgedcv PurgedGroupKFold.validate_times (ValueError at construction)"
        ce.conclude(caught)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
