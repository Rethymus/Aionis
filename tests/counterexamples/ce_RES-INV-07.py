"""CE-RES-INV-07: the ledger reader silently skipping a torn half-line.

Matrix row RES-INV-07 (convention): read_ledger warns (ledger_skip_
malformed_line) and skips malformed lines; a torn write shrinks the row
count with no reader-level detection (no lock, no fsync, no count check;
the FILE-level sha pin is the only tripwire and only fires on the tracked
path itself). This script crafts a torn copy of the committed ledger in
an isolated HEAD worktree, runs the real reader over both, and shows the
missing row vanishes with a warning and zero exceptions. Silent.
"""

from __future__ import annotations

import _celib

_PROBE = (
    "import json, sys\n"
    "from pathlib import Path\n"
    "sys.path.insert(0, 'src')\n"
    "from aionis.reporting.results import read_ledger\n"
    "src = Path('runs/ledger.jsonl')\n"
    "torn = Path('runs/_ce_torn_ledger.jsonl')\n"
    "lines = src.read_text(encoding='utf-8').splitlines(keepends=True)\n"
    "lines[-1] = lines[-1][:-25]  # torn write: the FINAL row is destroyed mid-append\n"
    "torn.write_text(''.join(lines), encoding='utf-8', newline='')\n"
    "full = read_ledger(src)\n"
    "rows = read_ledger(torn)\n"
    "print(json.dumps({'rows_full': len(full), 'rows_torn': len(rows), "
    "'missing_rows': len(full) - len(rows), 'exception': None}))\n"
)


def main() -> int:
    ce = _celib.Experiment(
        "RES-INV-07", "ledger 半行撕裂副本：读端 warning 后静默跳过、无计数完整性信号",
    )
    with ce.worktree() as wt:
        rc0, _ = _celib.run_pytest(wt, ["tests/test_record_once.py"], timeout=420)
        ce.observe(f"baseline: pytest test_record_once rc={rc0}")

        rc, out = _celib.run_cmd(wt, [_celib.PY, "-c", _PROBE])
        line = next((x for x in out.splitlines() if x.startswith("{")), "")
        ce.observe(f"torn-copy read: {line or ('probe rc=' + str(rc))}")
        if "missing_rows" in line and '"missing_rows": 0' not in line:
            ce.observe(
                "reader surfaced a warning only — no exception, no row-count integrity signal"
            )

        rc1, _ = _celib.run_pytest(wt, ["tests/test_record_once.py"], timeout=420)
        ce.observe(f"after torn copy (tracked ledger untouched): pytest rc={rc1}")

        caught = None
        if rc0 == 0 and rc1 != 0:
            caught = "tests/test_record_once.py"
        ce.conclude(caught)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
