"""CE-OPS-INV-15: replay masking month records colliding on the per-month
key triple.

Matrix row OPS-INV-15 (convention, partially pinned): the replay engine
records rows_used / snapshot_sha256 / prompt_sha256 per month; the test
suite pins rows_used per month (:353) and snapshot non-emptiness (:354),
but there is NO cross-month pairwise-distinctness assertion — the masking
theorem is carried by construction only. This script hard-codes a constant
snapshot_sha256 into the month record on an isolated HEAD worktree (every
month collides) and runs the whole replay suite. Matrix expectation:
all green — silent.
"""

from __future__ import annotations

import _celib

_TARGET = "scripts/replay_blackbox.py"
_OLD = "snap = snapshot_sha256(context)"
_NEW = 'snap = "ce-collision-constant"  # CE-OPS-15: all months collide'


def main() -> int:
    ce = _celib.Experiment("OPS-INV-15", "replay 月记录 snapshot_sha256 改为跨月恒定常量（碰撞）")
    with ce.worktree() as wt:
        census = sum(
            1
            for line in _celib.read(wt, "tests/test_replay_blackbox.py").splitlines()
            if "snapshot_sha256" in line
        )
        ce.observe(f"test_replay_blackbox mentions of snapshot_sha256: {census} lines "
                   "(only non-emptiness/shape checks; no pairwise-distinctness pin)")
        base = _celib.run_ruff(wt)[0]
        rc0, _ = _celib.run_pytest(wt, ["tests/test_replay_blackbox.py"], timeout=420)
        ce.observe(f"baseline: ruff rc={base}; pytest test_replay_blackbox rc={rc0}")

        _celib.replace_once(wt, _TARGET, _OLD, _NEW)
        mut = _celib.run_ruff(wt)[0]
        rc1, _ = _celib.run_pytest(wt, ["tests/test_replay_blackbox.py"], timeout=420)
        ce.observe(f"mutated:  ruff rc={mut}; pytest test_replay_blackbox rc={rc1}")

        caught = None
        if base == 0 and mut != 0:
            caught = "ruff check"
        if caught is None and rc0 == 0 and rc1 != 0:
            caught = "tests/test_replay_blackbox.py"
        ce.conclude(caught)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
