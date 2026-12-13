"""CE-G-13: bare "轮 N" cross-lane reference without lane/date context.

Matrix row G-13 (convention): at least two round-number series coexist
(web lane 248b@2026-10-10 predates ops lane 165@2026-11-16), so a bare
"轮 N" needs lane context; errata culture absorbs the cost, and no
correctness-breaking silent path exists — but no mechanism requires the
context either. This script injects a context-free round reference at
handoff EOF on an isolated HEAD worktree (below the KNOWN_BAD coordinates,
so the G-10 pin is not displaced) and runs the guard battery. Matrix
expectation: nothing catches it.
"""

from __future__ import annotations

import _celib


def main() -> int:
    ce = _celib.Experiment("G-13", "handoff EOF 注入无 lane/日期语境的裸「轮 999」跨 lane 引用")
    with ce.worktree() as wt:
        base = _celib.g_battery(wt)
        a_base = _celib.anchor_counts(wt)
        ce.observe("baseline: " + "; ".join(_celib.battery_lines(base)))
        ce.observe(f"baseline anchors: {a_base}")

        _celib.append_line(
            wt, "state/handoff.md",
            "- 轮 999 反例注入：裸轮号引用，无 lane 前缀/无日期锚（CE-G-13，隔离副本实验）",
        )
        ce.observe(f"numstat after injection: {_celib.numstat(wt, 'state/handoff.md')}")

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
