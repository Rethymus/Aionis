"""CE-RES-INV-08: abandoned intermediate configs — observation-before-ness
is intrinsically unverifiable.

Matrix row RES-INV-08 (convention): whether an abandoned config ever saw
a metric cannot be proven retroactively; the ledger guarantees only that
the DECLARED claim's config row precedes its result row. HONEST LIMIT:
there is NO violation operation to run here — the predicate is
unobservable by construction, so this script is an absence-of-mechanism
scan, not a violation experiment. It reads the committed ledger
(READ-ONLY) inside an isolated HEAD worktree, counts config rows that
never produced a result row (observed abandoned-claim facts), and greps
for any mechanism auditing abandoned configs (expected: zero). Silent.
"""

from __future__ import annotations

import _celib

_PROBE = (
    "import json, sys\n"
    "sys.path.insert(0, 'src')\n"
    "from aionis.reporting.results import read_ledger\n"
    "rows = read_ledger('runs/ledger.jsonl')\n"
    "commits = {}\n"
    "results = set()\n"
    "for r in rows:\n"
    "    if r.get('event') == 'config_committed':\n"
    "        commits[r.get('config_sig')] = r.get('ts')\n"
    "    if r.get('event') == 'confirmatory:first':\n"
    "        results.add(r.get('config_sig'))\n"
    "abandoned = sorted(set(commits) - results)\n"
    "print(json.dumps({'commit_rows': len(commits), 'result_rows': len(results), "
    "'abandoned_never_observed': len(abandoned), 'samples': abandoned[:3]}))\n"
)


def main() -> int:
    ce = _celib.Experiment(
        "RES-INV-08",
        "（非违反实验）被弃中间 config 的不可观测性——机制缺席扫描 + 账本既证事实读取",
    )
    with ce.worktree() as wt:
        rc, out = _celib.run_cmd(wt, [_celib.PY, "-c", _PROBE])
        line = next((x for x in out.splitlines() if x.startswith("{")), "")
        ce.observe(f"committed-ledger observation (read-only): {line or ('probe rc=' + str(rc))}")

        census = 0
        for root in ("src", "scripts", "tests"):
            for path in (wt / root).rglob("*.py"):
                text = path.read_text(encoding="utf-8", errors="replace")
                census += sum(
                    1 for line_found in text.splitlines()
                    if "abandoned" in line_found.lower() and ("audit" in line_found.lower()
                                                              or "detect" in line_found.lower())
                )
        ce.observe(
            f"mechanisms auditing abandoned/unobserved configs (src+scripts+tests): {census} lines"
        )

        base = _celib.run_ruff(wt)[0]
        hyg = _celib.run_guard(wt, "scripts/comment_hygiene_guard.py")[0]
        ce.observe(f"battery: ruff rc={base}; comment_hygiene rc={hyg}")

        caught = None
        if base != 0:
            caught = "ruff check"
        if caught is None and hyg != 0:
            caught = "comment_hygiene_guard"
        ce.conclude(caught)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
