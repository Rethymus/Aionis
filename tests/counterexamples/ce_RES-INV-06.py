"""CE-RES-INV-06: a missing critical input file silently degrades to an
empty-string sha in the frozen-config provenance.

Matrix row RES-INV-06 (convention): scripts/phase_b_run.py::_sha keeps the
empty-string sentinel (`read_bytes() if path.exists() else ""`) — a
missing uv.lock never errors; the sha (and hence the sig) silently
degrades. This script imports the real _sha from an isolated HEAD
worktree, shows present-vs-missing behavior, then deletes the worktree's
uv.lock and shows the sentinel swallowed by everything (record-once suite
stays green). Matrix expectation: silent.
"""

from __future__ import annotations

import _celib

_PROBE = (
    "import sys\n"
    "sys.path.insert(0, 'scripts')\n"
    "from pathlib import Path\n"
    "import phase_b_run as p\n"
    "print('sha(uv.lock)[:12] =', repr(p._sha(Path('uv.lock'))[:12]))\n"
    "print('sha(missing)[:12]  =', repr(p._sha(Path('uv.lock.ce-missing'))[:12]))\n"
)


def main() -> int:
    ce = _celib.Experiment("RES-INV-06", "删除 uv.lock 后 _sha 静默返回空串哨兵（provenance 降级）")
    with ce.worktree() as wt:
        rc, out = _celib.run_cmd(wt, [_celib.PY, "-c", _PROBE])
        for line in out.strip().splitlines():
            if "sha(" in line:
                ce.observe(f"phase A (uv.lock present): {line.strip()}")

        base = _celib.run_ruff(wt)[0]
        rc0, _ = _celib.run_pytest(wt, ["tests/test_record_once.py"], timeout=420)
        ce.observe(f"baseline: ruff rc={base}; pytest test_record_once rc={rc0}")

        (wt / "uv.lock").unlink()
        rc, out = _celib.run_cmd(wt, [_celib.PY, "-c", _PROBE])
        for line in out.strip().splitlines():
            if "sha(uv.lock)" in line:
                ce.observe(f"phase B (uv.lock deleted):  {line.strip()}")

        rc1, _ = _celib.run_pytest(wt, ["tests/test_record_once.py"], timeout=420)
        ce.observe(f"mutated (uv.lock absent): pytest test_record_once rc={rc1}")

        caught = None
        if rc0 == 0 and rc1 != 0:
            caught = "tests/test_record_once.py"
        ce.conclude(caught)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
