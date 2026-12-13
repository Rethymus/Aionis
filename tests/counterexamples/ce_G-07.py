"""CE-G-07: comment_hygiene whitelist positional entries are content-blind.

Matrix row G-07 (wish): whitelist keys are 'path:line' positional exemptions
checked with NO line-content semantics; tests only verify the FILE exists,
so entries can rot into permanent backdoors ("re-verify before removing" is
unenforceable). Live instance at HEAD: the key scripts/export_terminal_data.
py:7798 points past EOF (the file has 445 lines since the monolith split)
and stays green. This script (isolated HEAD worktree): (op1) injects an
innocent-line backdoor entry, (op2) replaces a real entry's reason value
with arbitrary text — the guard never reads values. Matrix expectation:
guard + tests stay green throughout.
"""

from __future__ import annotations

import json
from pathlib import Path

import _celib

_WL = "scripts/comment_hygiene_whitelist.json"
_STALE_KEY = "scripts/export_terminal_data.py:7798"
_BACKDOOR_KEY = "scripts/export/cli.py:1"
_WL_TEST = ["tests/test_comment_hygiene_guard.py", "-k", "whitelist_anchors_exist"]


def _write_whitelist(wt: Path, data: dict) -> None:
    _celib.write(wt, _WL, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def main() -> int:
    ce = _celib.Experiment(
        "G-07",
        "comment_hygiene 白名单：(op1) 塞入无辜行位置豁免条目；(op2) 篡改既有条目 reason 值",
    )
    with ce.worktree() as wt:
        data = json.loads(_celib.read(wt, _WL))
        n_lines_exporter = len(_celib.read(wt, "scripts/export_terminal_data.py").splitlines())
        ce.observe(
            f"live-stale observation: whitelist key {_STALE_KEY} vs file lines={n_lines_exporter} "
            "(key points past EOF since the monolith split; nothing reds)"
        )
        base = _celib.g_battery(wt)
        ce.observe("baseline: " + "; ".join(_celib.battery_lines(base)))
        rc0, _ = _celib.run_pytest(wt, _WL_TEST)
        ce.observe(f"baseline test_repo_whitelist_anchors_exist: rc={rc0}")

        # op1: backdoor entry on an innocent line (file exists -> test stays green)
        data["r2_bare_pass"][_BACKDOOR_KEY] = "CE-G-07 反例注入：innocent line, no violation here"
        _write_whitelist(wt, data)
        m1 = _celib.g_battery(wt)
        rc1, _ = _celib.run_pytest(wt, _WL_TEST)
        ce.observe(f"after op1 (backdoor entry): {'; '.join(_celib.battery_lines(m1))}; "
                   f"whitelist_anchors_exist rc={rc1}")

        # op2: entry VALUES are never validated — replace a real reason with noise
        data["r2_bare_pass"][_STALE_KEY] = "CE-G-07 反例注入：reason 值换成任意文本（守卫不读值）"
        _write_whitelist(wt, data)
        m2 = _celib.g_battery(wt)
        rc2, _ = _celib.run_pytest(wt, _WL_TEST)
        ce.observe(f"after op2 (value tampering): {'; '.join(_celib.battery_lines(m2))}; "
                   f"whitelist_anchors_exist rc={rc2}")

        caught = _celib.battery_caught(base, m1) or _celib.battery_caught(base, m2)
        if caught is None and (rc1 != 0 or rc2 != 0):
            caught = "tests/test_comment_hygiene_guard.py::test_repo_whitelist_anchors_exist"
        ce.conclude(caught)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
