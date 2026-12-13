"""CE-RES-INV-11: h6_deterministic is a declarative hardcode, not a
measurement — an E3-flag-vs-learner mismatch passes every guard.

Matrix row RES-INV-11 (convention): forward_score_runner writes
`h6_deterministic=True` as a design declaration while the B/C/D/E1 arms
MEASURE determinism (H6 double runs); nothing cross-validates the flag
against the actual learner configuration. This script flips the frozen
learner to n_jobs=-1 (a nondeterminism-capable configuration) on an
isolated HEAD worktree, shows the flag still reads True with zero
cross-checks, and runs the forward-score-runner suite. Silent.
"""

from __future__ import annotations

import _celib

_TARGET = "src/aionis/eval/learner.py"
_OLD = '    "n_jobs": 1,'
_NEW = '    "n_jobs": -1,  # CE-RES-11: nondeterminism-capable threading'


def main() -> int:
    ce = _celib.Experiment(
        "RES-INV-11", "learner n_jobs 1→-1 而 E3 旗标仍硬码 True（声明≠测量）",
    )
    with ce.worktree() as wt:
        flag = sum(
            1
            for line in _celib.read(wt, "src/aionis/eval/forward_score_runner.py").splitlines()
            if "h6_deterministic=True" in line
        )
        census = 0
        for path in (wt / "src").rglob("*.py"):
            text = path.read_text(encoding="utf-8", errors="replace")
            census += sum(
                1 for line_found in text.splitlines()
                if "h6_deterministic" in line_found
                and ("assert" in line_found or "check" in line_found or "==" in line_found)
            )
        ce.observe(f"forward_score_runner h6_deterministic=True hardcode: {flag} line; "
                   f"cross-checks validating the flag against the learner: {census} lines")

        base = _celib.run_ruff(wt)[0]
        rc0, _ = _celib.run_pytest(wt, ["tests/test_forward_score_runner.py"], timeout=300)
        ce.observe(f"baseline: ruff rc={base}; pytest test_forward_score_runner rc={rc0}")

        _celib.replace_once(wt, _TARGET, _OLD, _NEW)
        probe = (
            "import sys\n"
            "sys.path.insert(0, 'src')\n"
            "from aionis.eval.learner import FROZEN_PARAMS\n"
            "src = open('src/aionis/eval/forward_score_runner.py', encoding='utf-8').read()\n"
            "print('learner n_jobs =', FROZEN_PARAMS['n_jobs'], "
            "'| runner still declares h6_deterministic=True:', 'h6_deterministic=True' in src)\n"
        )
        rc, out = _celib.run_cmd(wt, [_celib.PY, "-c", probe])
        ce.observe(f"mutated state: {out.strip().splitlines()[-1] if out.strip() else rc}")

        mut = _celib.run_ruff(wt)[0]
        rc1, _ = _celib.run_pytest(wt, ["tests/test_forward_score_runner.py"], timeout=300)
        ce.observe(f"mutated:  ruff rc={mut}; pytest test_forward_score_runner rc={rc1}")

        caught = None
        if base == 0 and mut != 0:
            caught = "ruff check"
        if caught is None and rc0 == 0 and rc1 != 0:
            caught = "tests/test_forward_score_runner.py"
        ce.conclude(caught)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
