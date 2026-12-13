"""CE-OPS-INV-22: the export package's import-ORDER invariant is unpinned.

Matrix row OPS-INV-22 (convention): common.py's import-time side effect
(eq.OUT = WEB, design invariant I3) must run before any builder writes;
today's entries are all common-first, the dag test pins module EDGES only
and never the ORDER, and an entry importing quarto-first would let the
shared builders write to the archive default (archive/quarto-site/data)
silently. This script (isolated HEAD worktree): demonstrates eq.OUT is
the archive default before common is imported (marker bytes land in the
archive tree), adds a wrong-order entry module, and runs the dag suite.
Matrix expectation: all green — silent.
"""

from __future__ import annotations

import _celib

_ENTRY = '''"""CE-OPS-22: a hypothetical new entry importing the builder library
FIRST and the redirect kernel LAST — the import ORDER no test pins."""


def main() -> int:
    import export_quarto_data as eq

    out_before = str(eq.OUT)
    import export.common

    redirected = str(export.common.WEB)
    return 0 if (out_before != str(eq.OUT) and redirected.endswith("aionis")) else 1


if __name__ == "__main__":
    raise SystemExit(main())
'''

_PROBE = (
    "import json, sys\n"
    "from pathlib import Path\n"
    "sys.path.insert(0, 'scripts')\n"
    "import export_quarto_data as eq\n"
    "before = str(eq.OUT)\n"
    "eq.OUT.mkdir(parents=True, exist_ok=True)\n"
    "(eq.OUT / 'ce_marker.json').write_text('{}', encoding='utf-8')\n"
    "landed_archive = Path('archive/quarto-site/data/ce_marker.json').is_file()\n"
    "import export.common as common\n"
    "after = str(eq.OUT)\n"
    "print(json.dumps({'out_before_common': before, 'out_after_common': after, "
    "'builder_write_landed_in_archive': landed_archive}))\n"
)


def main() -> int:
    ce = _celib.Experiment(
        "OPS-INV-22",
        "entry 先 import eq 后 import common 的乱序面（eq.OUT 重定向前落 archive）",
    )
    with ce.worktree() as wt:
        rc, out = _celib.run_cmd(wt, [_celib.PY, "-c", _PROBE])
        line = next((x for x in out.splitlines() if x.startswith("{")), "")
        ce.observe(f"order probe (quarto-first): {line or rc}")

        _celib.write(wt, "scripts/ce_wrong_order_entry.py", _ENTRY)
        census = sum(
            1
            for line in _celib.read(wt, "tests/test_export_package_dag.py").splitlines()
            if "order" in line.lower()
        )
        ce.observe(f"dag test mentions of import order: {census} lines")

        base_ruff = _celib.run_ruff(wt)[0]
        rc0, _ = _celib.run_pytest(wt, ["tests/test_export_package_dag.py"])
        ce.observe(f"baseline: ruff rc={base_ruff}; pytest test_export_package_dag rc={rc0}")

        mut_ruff = _celib.run_ruff(wt)[0]
        rc1, _ = _celib.run_pytest(wt, ["tests/test_export_package_dag.py"])
        ce.observe(f"with wrong-order entry present: ruff rc={mut_ruff}; "
                   f"pytest test_export_package_dag rc={rc1}")

        caught = None
        if base_ruff == 0 and mut_ruff != 0:
            caught = "ruff check"
        if caught is None and rc0 == 0 and rc1 != 0:
            caught = "tests/test_export_package_dag.py"
        ce.conclude(caught)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
