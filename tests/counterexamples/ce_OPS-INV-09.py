"""CE-OPS-INV-09: a FIFTH bare network call site that never wires the
SSRF/politeness guards.

Matrix row OPS-INV-09 (wish): four historical call sites (health_check
three probes + universe_ext) were added unwired and patched after the
fact (f736e4a37f, ff852a4e24); today's census is closed, but the ONLY
mechanism (test_url_guard's wired-URL allowlist walk) pins already-wired
sites — nothing forces a NEW call site to wire the guards. This script
adds a fifth unwired call site on an isolated HEAD worktree and runs the
guard suites. The HTTP verb is an injectable stub so this corpus performs
ZERO network I/O; the counterexample proves the call-site shape survives
every guard, not that a request is made. Matrix expectation: silent.
"""

from __future__ import annotations

import _celib

_TARGET = "scripts/health_check.py"
_INJECT = '''

def probe_ce_unwired(_fetch=None) -> dict:
    """CE-OPS-09 violation injection (isolated worktree copy): a fifth bare
    network call site — no assert_safe_url, no HostSpacingPolicy around it.
    The verb is injected so the corpus never performs network I/O."""
    if _fetch is None:
        def _fetch(url: str) -> dict:
            return {"url": url, "status": None}

    return {
        "name": "CE-OPS-09",
        "kind": "http",
        "target": _fetch("https://api.tiingo.com/tiingo/daily/SPY/prices"),
    }
'''


def main() -> int:
    ce = _celib.Experiment(
        "OPS-INV-09", "health_check.py 追加第五处未接线网络调用点（惰性动词占位）",
    )
    with ce.worktree() as wt:
        census = sum(
            1
            for line in _celib.read(wt, "tests/test_url_guard.py").splitlines()
            if "requests.get" in line or "wired" in line.lower()
        )
        ce.observe(f"test_url_guard mentions of wired sites/requests.get: {census} lines")
        base = _celib.run_ruff(wt)[0]
        rc0a, _ = _celib.run_pytest(wt, ["tests/test_http_policy.py"])
        rc0b, _ = _celib.run_pytest(wt, ["tests/test_url_guard.py"])
        ce.observe(f"baseline: ruff rc={base}; http_policy rc={rc0a}; url_guard rc={rc0b}")

        _celib.append_line(wt, _TARGET, _INJECT)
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
