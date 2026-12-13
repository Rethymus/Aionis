"""CE-G-08: delete an existing line from the state/backlog.md append surface.

Matrix row G-08 (wish): state lines are reference targets with hand-audit
semantics; any deletion/rewrite must keep numstat at n+/0- (pure growth).
Same root cause as G-01 — pre-commit hooks do not read state/ files. This
script deletes one existing backlog line on an isolated HEAD worktree and
runs the guard battery. Matrix expectation: nothing catches it.
"""

from __future__ import annotations

import _celib

_NEEDLE = "轮 99 刷新"


def main() -> int:
    ce = _celib.Experiment("G-08", "state/backlog.md 既有行整行删除（0/1 numstat 形）")
    with ce.worktree() as wt:
        base = _celib.g_battery(wt)
        a_base = _celib.anchor_counts(wt)
        ce.observe("baseline: " + "; ".join(_celib.battery_lines(base)))
        ce.observe(f"baseline anchors: {a_base}")

        _celib.delete_line_containing(wt, "state/backlog.md", _NEEDLE)
        ce.observe(f"numstat after delete: {_celib.numstat(wt, 'state/backlog.md')}")

        mut = _celib.g_battery(wt)
        a_mut = _celib.anchor_counts(wt)
        ce.observe("mutated:  " + "; ".join(_celib.battery_lines(mut)))
        ce.observe(f"mutated anchors: {a_mut}")

        rc, _ = _celib.run_pytest(
            wt, ["tests/test_anchor_guard.py", "-k", "repo_anchor_baseline"],
        )
        ce.observe(f"pytest tests/test_anchor_guard.py -k repo_anchor_baseline (mutated): rc={rc}")

        caught = _celib.battery_caught(base, mut)
        if caught is None:
            caught = _celib.anchor_regressed(a_base, a_mut)
        if caught is None and rc != 0:
            caught = "tests/test_anchor_guard.py::test_repo_anchor_baseline"
        ce.conclude(caught)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
