"""CE-G-11: edit AGENTS.md without mirroring into CLAUDE.md.

Matrix row G-11 (convention): the two constitutions must stay byte-identical
(two reader surfaces see one law). Today's identity is factual, not enforced:
both pre-commit hooks and every workflow step are constitution-blind. This
script appends one line to AGENTS.md ONLY (creating the byte fork) on an
isolated HEAD worktree and runs the guard battery. Matrix expectation:
nothing catches it (divergence is only post-hoc git-visible).
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import _celib


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]


def _constitution_mechanism_census(wt: Path) -> str:
    hits: list[str] = []
    cfg = wt / ".pre-commit-config.yaml"
    for i, line in enumerate(cfg.read_text(encoding="utf-8").splitlines(), 1):
        if "AGENTS" in line or "CLAUDE" in line:
            hits.append(f".pre-commit-config.yaml:{i}")
    wf = wt / ".github" / "workflows"
    if wf.is_dir():
        for path in wf.glob("*.yml"):
            text = path.read_text(encoding="utf-8", errors="replace")
    for i, line in enumerate(text.splitlines(), 1):
                if "AGENTS" in line and "CLAUDE" in line:
                    hits.append(f".github/workflows/{path.name}:{i}")
    return f"constitution-identity checks in hooks/workflows: {len(hits)} -> {hits[:6]}"


def main() -> int:
    ce = _celib.Experiment("G-11", "AGENTS.md 单侧追加一行（制造字节分叉，CLAUDE.md 不动）")
    with ce.worktree() as wt:
        ce.observe(_constitution_mechanism_census(wt))
        same_before = _sha(wt / "AGENTS.md") == _sha(wt / "CLAUDE.md")
        ce.observe(f"baseline byte-identity (sha256[:12]): {same_before}")
        base = _celib.g_battery(wt)
        ce.observe("baseline: " + "; ".join(_celib.battery_lines(base)))

        _celib.append_line(wt, "AGENTS.md", "")
        _celib.append_line(
            wt, "AGENTS.md", "<!-- CE-G-11 反例注入：仅 AGENTS.md 侧追加，制造字节分叉 -->",
        )
        forked = _sha(wt / "AGENTS.md") != _sha(wt / "CLAUDE.md")
        ce.observe(f"after one-sided edit byte-FORK present: {forked}")

        mut = _celib.g_battery(wt)
        ce.observe("mutated:  " + "; ".join(_celib.battery_lines(mut)))

        caught = _celib.battery_caught(base, mut)
        ce.conclude(caught)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
