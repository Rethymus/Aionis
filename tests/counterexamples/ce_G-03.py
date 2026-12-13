"""CE-G-03: anchor_guard blind-spot classes (bare :N / CJK path / wrong hint
on an out-of-scope file).

Matrix row G-03 (convention): "four values constant = governance healthy"
is not a content audit. Six bypass classes escape the v3 judge; this script
exercises three: (a) a bare :N line anchor (counted, never verified),
(b) a CJK-path anchor (ANCHOR_RE's ASCII path charset never even parses it
— invisible), (c) an out-of-scope target with a WRONG semantic hint (hints
are parsed-then-ignored outside SEMANTIC_SCOPE, so a false hint never
reddens). Injected at handoff EOF on an isolated HEAD worktree so the
KNOWN_BAD coordinates above are not displaced. Matrix expectation: counts
move at most in hit/bare, drifted/lost unchanged, all guards green.
"""

from __future__ import annotations

import _celib

_INJECT = [
    "- CE-G-03a 反例注入：裸行号锚（无文件名）:1",
    "- CE-G-03b 反例注入：CJK 路径锚 docs/说明文档.md:1（ANCHOR_RE ASCII 字符集不解析）",
    "- CE-G-03c 反例注入：范围外文件锚+错提示 pyproject.toml:1(wrong_symbol_name)",
    "- CE-G-03d 实测旁证：runs/ledger.jsonl:1 因扩展名白名单无 jsonl 而结构性不可解析",
]

_PROBE = (
    "import sys, json\n"
    "sys.path.insert(0, 'scripts')\n"
    "import anchor_guard as ag\n"
    "text = open('state/handoff.md', encoding='utf-8').read()\n"
    "anchors = ag.parse_anchors(text, 'state/handoff.md')\n"
    "targets = [a.target for a in anchors]\n"
    "print('cjk_anchor_parsed:', any('说明文档' in t for t in targets))\n"
    "ledger_anchors = [(a.target, a.hints) for a in anchors]\n"
    "ledger_anchors = [x for x in ledger_anchors if x[0].startswith('runs/ledger')]\n"
    "print('ledger_anchor_hints:', json.dumps(ledger_anchors, ensure_ascii=False))\n"
    "bare = sum(1 for line in text.splitlines() if 'CE-G-03a' in line)\n"
    "print('bare_line_present:', bare == 1)\n"
)


def main() -> int:
    ce = _celib.Experiment(
        "G-03", "handoff EOF 注入三类绕开判据的锚（裸 :N / CJK 路径 / 范围外错提示）",
    )
    with ce.worktree() as wt:
        base = _celib.g_battery(wt)
        a_base = _celib.anchor_counts(wt)
        ce.observe("baseline: " + "; ".join(_celib.battery_lines(base)))
        ce.observe(f"baseline anchors: {a_base}")

        for line in _INJECT:
            _celib.append_line(wt, "state/handoff.md", line)

        rc, out = _celib.run_cmd(wt, [_celib.PY, "-c", _PROBE])
        for line in out.strip().splitlines():
            if line.startswith(("cjk_anchor_parsed", "ledger_anchor_hints", "bare_line_present")):
                ce.observe(f"parser probe: {line.strip()}")

        mut = _celib.g_battery(wt)
        a_mut = _celib.anchor_counts(wt)
        ce.observe("mutated:  " + "; ".join(_celib.battery_lines(mut)))
        ce.observe(f"mutated anchors: {a_mut}")

        rc_t, _ = _celib.run_pytest(
            wt, ["tests/test_anchor_guard.py", "-k", "repo_anchor_baseline"],
        )
        ce.observe(f"pytest tests/test_anchor_guard.py -k repo_anchor_baseline: rc={rc_t}")

        caught = _celib.battery_caught(base, mut)
        if caught is None:
            caught = _celib.anchor_regressed(a_base, a_mut)
        if caught is None and rc_t != 0:
            caught = "tests/test_anchor_guard.py::test_repo_anchor_baseline"
        ce.conclude(caught)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
