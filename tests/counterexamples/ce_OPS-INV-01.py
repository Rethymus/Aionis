"""CE-OPS-INV-01: research-face module referencing the WEB display payload.

Matrix row OPS-INV-01 (convention): src/aionis must never import/read web
display surfaces (web/src/data, workers.dev) — enforced by nothing; grep
finds zero static guard in tests/. This script appends a display-payload
reader into src/aionis/ingest/form8k.py on an isolated HEAD worktree and
runs the nearest mechanisms (ruff, comment-hygiene guard, the module's own
test file). Matrix expectation: all green — silent.
"""

from __future__ import annotations

from pathlib import Path

import _celib

_TARGET = "src/aionis/ingest/form8k.py"
_INJECT = '''

def _ce_display_payload_read() -> str:
    """CE-OPS-01 violation injection (isolated worktree copy): a research-face
    module reading the WEB display payload directly."""
    from pathlib import Path

    return Path("web/src/data/aionis/form8k.json").read_text(encoding="utf-8")
'''


def _web_reference_census(wt: Path) -> str:
    hits = 0
    tests = wt / "tests"
    for path in tests.glob("*.py"):
        text = path.read_text(encoding="utf-8", errors="replace")
        hits += sum(1 for line in text.splitlines() if "web/src" in line or "workers.dev" in line)
    return f"static guards referencing web/src|workers.dev in tests/: {hits} files-lines"


def main() -> int:
    ce = _celib.Experiment("OPS-INV-01", "src/aionis/ingest/form8k.py 注入 web/src 显示载荷读取")
    with ce.worktree() as wt:
        ce.observe(_web_reference_census(wt))
        base = _celib.run_ruff(wt)[0], _celib.run_guard(wt, "scripts/comment_hygiene_guard.py")[0]
        rc0, _ = _celib.run_pytest(wt, ["tests/test_form8k.py"])
        ce.observe(f"baseline: ruff rc={base[0]}; hygiene rc={base[1]}; test_form8k rc={rc0}")

        _celib.append_line(wt, _TARGET, _INJECT)
        mut = _celib.run_ruff(wt)[0], _celib.run_guard(wt, "scripts/comment_hygiene_guard.py")[0]
        rc1, _ = _celib.run_pytest(wt, ["tests/test_form8k.py"])
        ce.observe(f"mutated:  ruff rc={mut[0]}; comment_hygiene rc={mut[1]}; test_form8k rc={rc1}")

        caught = None
        if base[0] == 0 and mut[0] != 0:
            caught = "ruff check"
        if caught is None and base[1] == 0 and mut[1] != 0:
            caught = "comment_hygiene_guard"
        if caught is None and rc0 == 0 and rc1 != 0:
            caught = "tests/test_form8k.py"
        ce.conclude(caught)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
