"""CE-OPS-INV-03: the dated-event probe's output surface escapes the
runs/+reports/ closure.

Matrix row OPS-INV-03 (convention): probe_provider_cutoff is an accepted
EMPIRICAL exception whose output is closed to runs/provider_cutoff_probe.
json by docstring discipline only. This script repoints OUT into the
research source tree (src/aionis/ingest/) on an isolated HEAD worktree
and runs the nearest network-surface mechanisms. Matrix expectation:
all green — silent.
"""

from __future__ import annotations

import _celib

_TARGET = "scripts/probe_provider_cutoff.py"
_OLD = 'OUT = Path("runs/provider_cutoff_probe.json")'
_NEW = 'OUT = Path("src/aionis/ingest/_ce_pollution.json")  # CE-OPS-03 surface escape'


def main() -> int:
    ce = _celib.Experiment(
        "OPS-INV-03", "probe 输出面 OUT 被改指研究源码树（逃出 runs/reports 封闭面）",
    )
    with ce.worktree() as wt:
        census = sum(
            1
            for path in (wt / "tests").glob("*.py")
            for line in path.read_text(encoding="utf-8", errors="replace").splitlines()
            if "provider_cutoff" in line
        )
        ce.observe(f"tests referencing probe_provider_cutoff at all: {census} lines")
        base = _celib.run_ruff(wt)[0]
        rc0, _ = _celib.run_pytest(wt, ["tests/test_url_guard.py"])
        ce.observe(f"baseline: ruff rc={base}; pytest test_url_guard rc={rc0}")

        _celib.replace_once(wt, _TARGET, _OLD, _NEW)
        mut = _celib.run_ruff(wt)[0]
        rc1, _ = _celib.run_pytest(wt, ["tests/test_url_guard.py"])
        ce.observe(f"mutated:  ruff rc={mut}; pytest test_url_guard rc={rc1}")

        caught = None
        if base == 0 and mut != 0:
            caught = "ruff check"
        if caught is None and rc0 == 0 and rc1 != 0:
            caught = "tests/test_url_guard.py"
        ce.conclude(caught)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
