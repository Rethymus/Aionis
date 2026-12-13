"""CE-G-12: wrong write-geometry on state/current.md (EOF append).

Matrix row G-12 (convention): the state quartet's write geometry was never
codified — handoff/backlog are EOF-append, current.md is top-prepend.
A bottom-append to current.md is the "错用几何" shape with NO detection
(contrast: a top-insert into handoff.md WOULD be caught by the KNOWN_BAD
coordinate pin in tests/test_anchor_guard.py — the G-10 fallback). This
script appends at current.md's EOF on an isolated HEAD worktree and runs
the guard battery. Matrix expectation: nothing catches it.
"""

from __future__ import annotations

import _celib


def main() -> int:
    ce = _celib.Experiment("G-12", "state/current.md 错误写入几何——EOF 尾插（应为顶部 prepend）")
    with ce.worktree() as wt:
        base = _celib.g_battery(wt)
        a_base = _celib.anchor_counts(wt)
        ce.observe("baseline: " + "; ".join(_celib.battery_lines(base)))
        ce.observe(f"baseline anchors: {a_base}")

        _celib.append_line(wt, "state/current.md", "")
        _celib.append_line(
            wt, "state/current.md",
            "- **CE-G-12 反例注入（current.md 尾插——错误写入几何，隔离副本实验）**",
        )
        ce.observe(f"numstat after wrong-geometry write: {_celib.numstat(wt, 'state/current.md')}")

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
