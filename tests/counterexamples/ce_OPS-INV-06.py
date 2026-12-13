"""CE-OPS-INV-06: a DAILY-class health panel's as_of forced to null.

Matrix row OPS-INV-06 (convention): the manifest-level "daily/cadence
as_of must not be null" contract has no pin (null is a legal value; the
coverage-contract tests pin table sync and atlas dating, not this). This
script adds an early `return None` for the daily-class "taco" key inside
_dh_as_of on an isolated HEAD worktree, observes the real extraction go
null, and runs the coverage-contract suite. Matrix expectation: all
green — silent.
"""

from __future__ import annotations

import _celib

_TARGET = "scripts/export/panels_health.py"
_ANCHOR = '    p = _dh_read(fname)\n'
_INJECT = (
    '    p = _dh_read(fname)\n'
    '    if key == "taco":\n'
    '        return None  # CE-OPS-06: daily-class as_of forced null\n'
)

_PROBE = (
    "import sys\n"
    "sys.path.insert(0, 'scripts')\n"
    "from export.panels_health import _dh_as_of\n"
    "print('taco_as_of:', _dh_as_of('taco', 'taco.json'))\n"
)


def main() -> int:
    ce = _celib.Experiment("OPS-INV-06", "_dh_as_of 对 daily 类面板（taco）注入恒 None 分支")
    with ce.worktree() as wt:
        rc, out = _celib.run_cmd(wt, [_celib.PY, "-c", _PROBE])
        ce.observe(f"baseline extraction: {out.strip().splitlines()[-1] if out.strip() else rc}")
        base = _celib.run_ruff(wt)[0]
        rc0, _ = _celib.run_pytest(wt, ["tests/test_data_health_coverage_contract.py"])
        ce.observe(f"baseline: ruff rc={base}; pytest test_data_health_coverage_contract rc={rc0}")

        _celib.replace_once(wt, _TARGET, _ANCHOR, _INJECT)
        rc, out = _celib.run_cmd(wt, [_celib.PY, "-c", _PROBE])
        ce.observe(f"mutated extraction:  {out.strip().splitlines()[-1] if out.strip() else rc}")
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
