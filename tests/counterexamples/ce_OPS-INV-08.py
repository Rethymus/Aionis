"""CE-OPS-INV-08: a self-infra probe (gh api) dropping its politeness gap.

Matrix row OPS-INV-08 (convention): night-lane gh api/curl probes against
own infrastructure are exempt from the >=2s host-spacing layer — an
accepted exception with no mechanism either way. This script removes the
_gap() call from health_check.probe_repo (the gh probe) on an isolated
HEAD worktree and runs the politeness/url-guard suites (which pin only
enumerated data sources). Matrix expectation: all green — silent.
"""

from __future__ import annotations

import _celib

_TARGET = "scripts/health_check.py"
_OLD = (
    '    the blocked raw/codeload hosts). Flags stale (>180d) and archived repos."""\n'
    "    _gap()\n"
)
_NEW = (
    '    the blocked raw/codeload hosts). Flags stale (>180d) and archived repos."""\n'
    "    # CE-OPS-08: _gap() politeness call removed (self-infra exemption)\n"
)


def main() -> int:
    ce = _celib.Experiment(
        "OPS-INV-08", "health_check.probe_repo（gh api 探针）移除 _gap() 礼貌间隔",
    )
    with ce.worktree() as wt:
        census = sum(
            1
            for name in ("tests/test_http_policy.py", "tests/test_url_guard.py")
            for line in _celib.read(wt, name).splitlines()
            if "health_check" in line
        )
        ce.observe(f"politeness/url-guard suites referencing health_check: {census} lines")
        base = _celib.run_ruff(wt)[0]
        rc0a, _ = _celib.run_pytest(wt, ["tests/test_http_policy.py"])
        rc0b, _ = _celib.run_pytest(wt, ["tests/test_url_guard.py"])
        ce.observe(f"baseline: ruff rc={base}; http_policy rc={rc0a}; url_guard rc={rc0b}")

        _celib.replace_once(wt, _TARGET, _OLD, _NEW)
        mut = _celib.run_ruff(wt)[0]
        rc1a, _ = _celib.run_pytest(wt, ["tests/test_http_policy.py"])
        rc1b, _ = _celib.run_pytest(wt, ["tests/test_url_guard.py"])
        ce.observe(f"mutated:  ruff rc={mut}; http_policy rc={rc1a}; url_guard rc={rc1b}")

        caught = None
        if base == 0 and mut != 0:
            caught = "ruff check"
        if caught is None and rc0a == 0 and rc1a != 0:
            caught = "tests/test_http_policy.py"
        if caught is None and rc0b == 0 and rc1b != 0:
            caught = "tests/test_url_guard.py"
        ce.conclude(caught)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
