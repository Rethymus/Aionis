"""CE-RES-INV-21: the mock/synthetic zero-intersection with the ledger
write path is a module-boundary FACT with no guard.

Matrix row RES-INV-21 (convention): --mock exists legally in cli.py and
cli.py never calls append_ledger — verified by grep, pinned by nothing.
This script appends a mock-context ledger-writing function to cli.py on
an isolated HEAD worktree, EXECUTES it against a scratch ledger inside
the worktree, and shows the mock->ledger intersection is constructible
while every guard (ruff, record-once suite) stays green. The worktree
copy (and its scratch ledger) is destroyed afterwards; the main tree's
ledger is never touched.
"""

from __future__ import annotations

import _celib

_TARGET = "src/aionis/cli.py"
_INJECT = '''

def _ce_counterexample_mock_writes_ledger() -> dict:
    """CE-RES-21 violation injection (isolated worktree copy): the mock
    client context invoking the ledger write path. Runs against a scratch
    ledger only; constructibility proof for the zero-intersection fact."""
    from pathlib import Path

    from aionis.eval.phase_c import append_ledger

    scratch = Path("runs/_ce_ledger.jsonl")
    append_ledger({"event": "ce_res21", "mock": True}, scratch)
    return {"rows": len(scratch.read_text(encoding="utf-8").splitlines())}
'''

_PROBE = (
    "import json, sys\n"
    "sys.path.insert(0, 'src')\n"
    "import aionis.cli as cli\n"
    "result = cli._ce_counterexample_mock_writes_ledger()\n"
    "print(json.dumps({'mock_x_ledger_executed': True, **result}))\n"
)


def main() -> int:
    ce = _celib.Experiment(
        "RES-INV-21", "cli.py 注入 mock→append_ledger 交叉并执行（scratch ledger）",
    )
    with ce.worktree() as wt:
        census = sum(
            1
            for path in (wt / "tests").glob("*.py")
            for line in path.read_text(encoding="utf-8", errors="replace").splitlines()
            if "mock" in line.lower() and "append_ledger" in line
        )
        ce.observe(f"tests pinning the mock/ledger separation: {census} lines")
        base = _celib.run_ruff(wt)[0]
        rc0, _ = _celib.run_pytest(wt, ["tests/test_record_once.py"], timeout=420)
        ce.observe(f"baseline: ruff rc={base}; pytest test_record_once rc={rc0}")

        _celib.append_line(wt, _TARGET, _INJECT)
        rc, out = _celib.run_cmd(wt, [_celib.PY, "-c", _PROBE])
        line = next((x for x in out.splitlines() if x.startswith("{")), "")
        ce.observe(f"mock->ledger run (worktree scratch): {line or ('probe rc=' + str(rc))}")

        mut = _celib.run_ruff(wt)[0]
        rc1, _ = _celib.run_pytest(wt, ["tests/test_record_once.py"], timeout=420)
        ce.observe(f"mutated:  ruff rc={mut}; pytest test_record_once rc={rc1}")

        caught = None
        if base == 0 and mut != 0:
            caught = "ruff check"
        if caught is None and rc0 == 0 and rc1 != 0:
            caught = "tests/test_record_once.py"
        ce.conclude(caught)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
