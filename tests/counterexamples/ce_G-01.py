"""CE-G-01: in-place semantic rewrite of an existing state/handoff.md line.

Matrix row G-01 (wish): state/ ledgers are zero-rewrite surfaces carried by
discipline only ("零语义回改"); git history holds violations (c30390dc4c,
7586d23782, bfd3ea6b26, ...). This script performs the canonical violation
on an isolated HEAD worktree — rewrite ONE existing handoff line in place
(the 1/1 numstat shape) — then runs the commit-time guard battery (the two
pre-commit hooks + the two diagnose guards) and the anchor-pinning test.
Matrix expectation: nothing catches it.
"""

from __future__ import annotations

import _celib

_OLD = "守卫：100KB 单块天花板 + 1.2MB 总预算 + i18n 审计门双文件化。"
_NEW = "CE-G-01 反例注入：此行语义已被原位改写（隔离副本实验，非真实历史）。"


def main() -> int:
    ce = _celib.Experiment("G-01", "state/handoff.md 既有行原位语义改写（1/1 numstat 形）")
    with ce.worktree() as wt:
        base = _celib.g_battery(wt)
        a_base = _celib.anchor_counts(wt)
        ce.observe("baseline: " + "; ".join(_celib.battery_lines(base)))
        ce.observe(f"baseline anchors: {a_base}")

        _celib.replace_once(wt, "state/handoff.md", _OLD, _NEW)
        ce.observe(f"numstat after rewrite: {_celib.numstat(wt, 'state/handoff.md')}")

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
