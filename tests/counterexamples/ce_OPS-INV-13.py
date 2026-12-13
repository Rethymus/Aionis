"""CE-OPS-INV-13: the gitio 59-sha equivalence (two pop-sets kept in
double-write sync) drifting silently.

Matrix row OPS-INV-13 (convention): _committed_fingerprint and
_panel_fingerprint each pop the exemption set {snapshot_ts} — a double
write with no cross-function consistency pin (grep: zero hits). If the
sets drift, byte-identical content fingerprints differently across the
two functions (the round-30 false-diff class, failure direction = noise).
This script (isolated HEAD worktree, fake HEAD-blob reader isolating the
git side): phase A proves equivalence on identical bytes; then mutates
ONLY the committed-side pop set (also drop as_of) and shows identical
bytes now fingerprint differently, with every guard green. Silent.
"""

from __future__ import annotations

import _celib

_TARGET = "scripts/export/gitio.py"
_OLD = (
    '        payload.pop("snapshot_ts", None)\n'
    '        content = json.dumps(payload, sort_keys=True, ensure_ascii=False)\n'
    '        sha = hashlib.sha256(content.encode("utf-8")).hexdigest()[:12]\n'
    '        out = (sha, str(as_of) if as_of is not None else None)\n'
)
_NEW = (
    '        payload.pop("snapshot_ts", None)\n'
    '        payload.pop("as_of", None)  # CE-OPS-13: committed-side pop-set drift\n'
    '        content = json.dumps(payload, sort_keys=True, ensure_ascii=False)\n'
    '        sha = hashlib.sha256(content.encode("utf-8")).hexdigest()[:12]\n'
    '        out = (sha, str(as_of) if as_of is not None else None)\n'
)

_PROBE = (
    "import json, sys\n"
    "sys.path.insert(0, 'scripts')\n"
    "import export.gitio as gitio\n"
    "from pathlib import Path\n"
    "class _FakeHead:\n"
    "    def __init__(self, blob): self._b = blob\n"
    "    def get(self, _name): return self._b\n"
    "payload = {'as_of': '2026-06-30', 'series': [1, 2, 3], 'snapshot_ts': 'S1'}\n"
    "blob = json.dumps(payload).encode('utf-8')\n"
    "Path('web/src/data/aionis').mkdir(parents=True, exist_ok=True)\n"
    "Path('web/src/data/aionis/ce_panel.json').write_bytes(blob)\n"
    "gitio._HEAD_READER = _FakeHead(blob)\n"
    "gitio._COMMITTED_FP_CACHE.clear()\n"
    "c = gitio._committed_fingerprint('ce_panel')\n"
    "p = gitio._panel_fingerprint('ce_panel')\n"
    "print(json.dumps({'committed_sha': c[0], 'panel_sha': p[0], 'equivalent': c[0] == p[0]}))\n"
)


def main() -> int:
    ce = _celib.Experiment(
        "OPS-INV-13",
        "gitio _committed_fingerprint 豁免集单侧扩 drifting（同字节双指纹失配）",
    )
    with ce.worktree() as wt:
        rc, out = _celib.run_cmd(wt, [_celib.PY, "-c", _PROBE])
        line = next((x for x in out.splitlines() if x.startswith("{")), "")
        ce.observe(f"phase A (unmutated, identical bytes): {line or rc}")

        _celib.replace_once(wt, _TARGET, _OLD, _NEW)
        rc, out = _celib.run_cmd(wt, [_celib.PY, "-c", _PROBE])
        line = next((x for x in out.splitlines() if x.startswith("{")), "")
        ce.observe(f"phase B (committed-side pop-set drifted): {line or rc}")

        census = sum(
            1
            for path in (wt / "tests").glob("*.py")
            for line_found in path.read_text(encoding="utf-8", errors="replace").splitlines()
            if "_committed_fingerprint" in line_found
        )
        ce.observe(f"tests pinning the cross-function equivalence: {census} lines")

        mut_ruff = _celib.run_ruff(wt)[0]
        mut_hyg = _celib.run_guard(wt, "scripts/comment_hygiene_guard.py")[0]
        ce.observe(f"mutated guards: ruff rc={mut_ruff}; comment_hygiene rc={mut_hyg}")

        caught = None
        if mut_ruff != 0:
            caught = "ruff check"
        if caught is None and mut_hyg != 0:
            caught = "comment_hygiene_guard"
        ce.conclude(caught)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
