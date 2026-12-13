"""CE-G-09: the phantom re-pin — repoint the ledger sha pin at UNCOMMITTED
worktree bytes while a parallel-session modification is in place.

Matrix row G-09 (wish): the re-pin protocol ("working copy == HEAD, same-
batch commit") is written prose, not a mechanical assertion; commit 845452d
once pinned a phantom worktree value (corrected by c792554). This script
reproduces the shape on an isolated HEAD worktree: append a synthetic row
to runs/ledger.jsonl (uncommitted), recompute the LF-normalized digest, and
patch the pinned constant in tests/test_web_terminal_data.py to the phantom
value. The G-06 fail-closed mechanism only compares pin-vs-worktree-file —
it has no notion of HEAD — so the mutated tree stays GREEN while the pin
no longer attests committed truth. Matrix expectation: silent.
"""

from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path

import _celib

_PIN = "b991e5603d269860d84e562319d6ea6cd1843626c8eb4e874093cdce0c27ed75"
_CE_ROW = (
    '{"ts": "2026-12-13T00:00:00Z", "event": "ce_g09_phantom_pin", '
    '"note": "counterexample injection (isolated worktree copy only)"}'
)


def _lf_sha(data: bytes) -> str:
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def _head_ledger_sha(wt: Path) -> str:
    proc = subprocess.run(
        ["git", "show", "HEAD:runs/ledger.jsonl"], cwd=str(wt),
        capture_output=True, timeout=60,
    )
    return _lf_sha(proc.stdout)


def main() -> int:
    ce = _celib.Experiment(
        "G-09",
        "worktree 未提交 ledger 改动在场时把 sha 钉改指工作副本幻值（幻钉重钉形）",
    )
    with ce.worktree() as wt:
        args = ["tests/test_web_terminal_data.py", "-k", "ledger_append_only_not_mutated_by_export"]
        rc0, _ = _celib.run_pytest(wt, args)
        ce.observe(f"baseline pin test (pin==HEAD truth): rc={rc0}")

        _celib.append_line(wt, "runs/ledger.jsonl", _CE_ROW)
        phantom = _lf_sha((wt / "runs" / "ledger.jsonl").read_bytes())
        ce.observe(f"numstat after synthetic append: {_celib.numstat(wt, 'runs/ledger.jsonl')}")
        ce.observe(f"phantom worktree digest: {phantom[:16]}…")

        _celib.replace_once(wt, "tests/test_web_terminal_data.py", f'"{_PIN}"', f'"{phantom}"')
        rc1, _ = _celib.run_pytest(wt, args)
        ce.observe(f"mutated pin test (pin==uncommitted worktree bytes): rc={rc1}")

        head_sha = _head_ledger_sha(wt)
        ce.observe(f"committed-truth digest: {head_sha[:16]}… (pin no longer attests HEAD; "
                   f"phantom==head: {phantom == head_sha})")
        n = _celib.grep_count(wt, "tests/test_web_terminal_data.py", "git show HEAD:runs")
        ce.observe(f"mechanisms comparing pin to committed HEAD truth in the test file: {n}")

        caught = None
        if rc0 == 0 and rc1 != 0:
            caught = (
                "tests/test_web_terminal_data.py::"
                "test_ledger_append_only_not_mutated_by_export"
            )
        if rc0 != 0:
            raise RuntimeError(f"baseline pin test not green in worktree: rc={rc0}")
        ce.conclude(caught)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
