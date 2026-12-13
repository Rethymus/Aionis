"""CE-RES-INV-18: the membership cache read path performs zero validation
— duplicated (date, ticker) rows pass through and inflate the panel.

Matrix row RES-INV-18 (convention): dedup happens only at BUILD time;
cache hits return read_parquet() unchecked, and mask_panel_to_pit's
inner join then duplicates panel rows (both arms inflate identically, so
even the layout assertion cannot see it). This script plants a
hand-crafted duplicated-cache parquet in an isolated HEAD worktree,
reads it through the real loader (force=False -> cache hit), and runs
mask_panel_to_pit with duplicated membership — rows inflate silently.
Silent.
"""

from __future__ import annotations

import _celib

_PROBE = (
    "import json, sys\n"
    "import pandas as pd\n"
    "sys.path.insert(0, 'src')\n"
    "from aionis.ingest.universe import load_pierrebrunelle_membership, mask_panel_to_pit\n"
    "from pathlib import Path\n"
    "cdir = Path('data/cache'); cdir.mkdir(parents=True, exist_ok=True)\n"
    "d1, d2 = pd.Timestamp('2026-01-02'), pd.Timestamp('2026-01-05')\n"
    "dup = pd.DataFrame({'date': [d1, d1, d2], 'ticker': ['A', 'A', 'A']})\n"
    "dup.to_parquet(cdir / 'universe_pierrebrunelle.parquet')\n"
    "mem = load_pierrebrunelle_membership(cache_dir=cdir, force=False)\n"
    "panel = pd.DataFrame({'date': [d1, d2], 'ticker': ['A', 'A'], 'score': [1.0, 2.0]})\n"
    "out = mask_panel_to_pit(panel, mem)\n"
    "print(json.dumps({'cache_rows_returned': int(len(mem)), "
    "'unique_pairs': int(len(mem.drop_duplicates(['date', 'ticker']))), "
    "'panel_rows_in': int(len(panel)), 'panel_rows_out': int(len(out)), "
    "'inflated': len(out) > len(panel), 'exception': None}))\n"
)


def main() -> int:
    ce = _celib.Experiment(
        "RES-INV-18", "伪造含重复 (date,ticker) 的 cache：读端零复检、mask 膨胀静默",
    )
    with ce.worktree() as wt:
        rc0, _ = _celib.run_pytest(wt, ["tests/test_universe.py"], timeout=300)
        ce.observe(f"existing guards: pytest test_universe rc={rc0}")

        rc, out = _celib.run_cmd(wt, [_celib.PY, "-c", _PROBE])
        line = next((x for x in out.splitlines() if x.startswith("{")), "")
        ce.observe(f"cache-read + mask observation: {line or ('probe rc=' + str(rc))}")

        caught = None
        if rc0 != 0:
            caught = "tests/test_universe.py (baseline not green)"
        ce.conclude(caught)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
