"""CE-RES-INV-15: the eval_date clamp engages silently when a panel's
tail rows would map past the session grid.

Matrix row RES-INV-15 (convention): min(pos[d]+horizon, n_sess-1) is a
defensive no-op for retained rows (their y_fwd_ret is NaN and already
dropped by _clean_panel), deliberately unpinned. This script documents
the silence constructibly: feeding _folds_from_panel a panel whose tail
rows DO map past the grid (the _clean_panel bypass shape) succeeds with
no error, and the same logical tail rows get different evaluation
geometry depending on the grid tail. Silent (defensive, harmless shape —
recorded as no-mechanism evidence, not a defect).
"""

from __future__ import annotations

import _celib

_PROBE = (
    "import json, sys\n"
    "import pandas as pd\n"
    "sys.path.insert(0, 'src')\n"
    "from aionis.eval.two_arm import _folds_from_panel\n"
    "idx = pd.bdate_range('2026-07-01', periods=40)\n"
    "panel = pd.DataFrame({'date': idx})\n"
    "f_no_clamp = _folds_from_panel(panel, horizon=2, n_splits=2, embargo_sessions=3)\n"
    "f_clamp = _folds_from_panel(panel, horizon=5, n_splits=2, embargo_sessions=3)\n"
    "sizes = lambda fs: [int(len(t.train_idx)) for t in fs]\n"
    "print(json.dumps({'sessions': 40, "
    "'horizon2_no_clamp_train': sizes(f_no_clamp), "
    "'horizon5_tail_clamped_train': sizes(f_clamp), "
    "'both_raised_nothing': True, "
    "'tail_geometry_shifted': sizes(f_no_clamp) != sizes(f_clamp)}))\n"
)


def main() -> int:
    ce = _celib.Experiment("RES-INV-15", "尾行 pos+h 越界的 panel 经 clamp 静默接受（无断言）")
    with ce.worktree() as wt:
        rc0, _ = _celib.run_pytest(wt, ["tests/test_two_arm.py"], timeout=300)
        ce.observe(f"existing guards: pytest test_two_arm rc={rc0}")

        rc, out = _celib.run_cmd(wt, [_celib.PY, "-c", _PROBE])
        line = next((x for x in out.splitlines() if x.startswith("{")), "")
        ce.observe(f"clamp observation: {line or ('probe rc=' + str(rc))}")

        caught = None
        if rc0 != 0:
            caught = "tests/test_two_arm.py (baseline not green)"
        ce.conclude(caught)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
