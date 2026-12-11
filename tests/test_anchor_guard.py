"""Hermetic tests for the anchor guard (scripts/anchor_guard.py).

anchor-guard 拦截钉 (iterate 轮 13, handoff 轮 147 批): ledger file:line
anchors were chased by hand across rounds (round 12 alone re-pointed 92);
this locks the deterministic guard that flips that debt to interception.

Fixtures are tmp_path anchor-list COPIES — zero network, zero repo mutation.
One live pin (test_repo_anchor_baseline) runs the REAL guard against the
REAL ledgers and freezes the known-bad set: the two stale anchors below
live in the append-only handoff (旧条目零回改 red line) so they are frozen
as reported debt, never edited away. Any NEW drifted/lost anchor — or a
baseline anchor changing state — fails the pin: that is the contract
「新提交移动行号时测试红」. Hard-gating beyond this pin stays an owner
decision (fail-soft red line); --fix refusing to write is pinned too.

G-02 hardening (2026-12-11, design reports/design/2026-12-11-guard-semantics-
hardening.md): the v3 judge (L1 uniqueness + L2 token-class binding) adds the
P5-P8 pins below — the three G-02 counterexamples (prose shadow / span swap /
same-lexical mis-pin) become DETECTABLE (red under the pre-L substring judge,
green under v3), P8 pins numeric-repin verdict preservation under the full
criteria (round-172 repair shape stays clear).
"""
from __future__ import annotations

import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(_SCRIPTS))

import anchor_guard as ag

_REPO = Path(__file__).resolve().parents[1]

# (src, src_line, target, start, end, status) — append-only handoff debt,
# frozen 2026-11-14: prompts.py exists nowhere in the tree (renamed away
# before the ledger entry); iterate-round-2.md is a shorthand for
# reports/audits/2026-11-12-iterate-round-2.md (basename mismatch).
KNOWN_BAD = (
    ("state/handoff.md", 2922, "prompts.py", 113, None, "lost"),
    ("state/handoff.md", 2936, "iterate-round-2.md", 79, 83, "lost"),
)


def _mini_repo(tmp_path: Path) -> Path:
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "tool.py").write_text("\n" * 30, encoding="utf-8")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "note.md").write_text("l1\nl2\nl3\n", encoding="utf-8")
    src = tmp_path / "ledger.md"
    src.write_text(
        "ok `scripts/tool.py:10` exact\n"
        "bare-filename tool.py:31 drifted\n"
        "range scripts/tool.py:1-3 ok\n"
        "missing nope.py:5 lost\n"
        "external PATCHES.md:28 skip\n"
        "url https://host/x.py:99 not-an-anchor\n"
        "cjk-glue ④docs/note.md:2 resolves\n"
        "bare :77 token counted not verified\n",
        encoding="utf-8",
    )
    return src


def _statuses(rows: list[ag.Row]) -> dict[str, str]:
    return {r.anchor.span: r.status for r in rows}


def test_parse_and_verdicts(tmp_path: Path) -> None:
    src = _mini_repo(tmp_path)
    summary, rows = ag.run((str(src),), tmp_path)
    st = _statuses(rows)
    assert st["scripts/tool.py:10"] == ag.STATUS_HIT
    assert st["tool.py:31"] == ag.STATUS_DRIFTED  # basename->scripts/tool.py, 31>30
    assert st["scripts/tool.py:1-3"] == ag.STATUS_HIT
    assert st["nope.py:5"] == ag.STATUS_LOST
    assert st["PATCHES.md:28"] == ag.STATUS_EXTERNAL
    assert st["docs/note.md:2"] == ag.STATUS_HIT  # ④ glue not in path
    assert "x.py:99" not in st  # URL tail never an anchor
    assert summary["anchors"] == 6
    assert summary[ag.STATUS_HIT] == 3
    assert summary[ag.STATUS_DRIFTED] == 1
    assert summary[ag.STATUS_LOST] == 1
    assert summary[ag.STATUS_EXTERNAL] == 1
    assert summary[ag.STATUS_SEMANTIC] == 0  # v2 fifth state, fixture hint-free
    assert summary["bare"] == 1  # ':77' counted, never verified


def test_ambiguous_basename_is_lost(tmp_path: Path) -> None:
    for sub in ("a", "b"):
        (tmp_path / sub).mkdir()
        (tmp_path / sub / "dup.py").write_text("x\n", encoding="utf-8")
    src = tmp_path / "ledger.md"
    src.write_text("cite dup.py:1\n", encoding="utf-8")
    summary, rows = ag.run((str(src),), tmp_path)
    assert summary[ag.STATUS_LOST] == 1
    assert "ambiguous" in rows[0].detail


# ------------------------------------------------- v2 semantic-hint states

def test_semantic_hint_hit_and_drift(tmp_path: Path, monkeypatch) -> None:
    """v2 fifth state: in-bounds + hint absent from window = semantic."""
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "tool.py").write_text(
        "def render_card(card):\n"
        "    return card\n"
        "\n"
        "def run_propose():\n"
        "    return 1\n" + "\n" * 10,
        encoding="utf-8",
    )
    src = tmp_path / "ledger.md"
    src.write_text(
        "ok scripts/tool.py:1(render_card)\n"
        "ok-span scripts/tool.py:1-2(def render_card, return)\n"
        "miss scripts/tool.py:4(render_card)\n"
        "miss-span scripts/tool.py:1-3(def render_card, missing_sym)\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(
        ag, "SEMANTIC_SCOPE",
        frozenset({("ledger.md", "scripts/tool.py")}),
    )
    summary, rows = ag.run(("ledger.md",), tmp_path)  # relative src → scope key
    st = _statuses(rows)
    assert st["scripts/tool.py:1"] == ag.STATUS_HIT
    assert st["scripts/tool.py:1-2"] == ag.STATUS_HIT  # both symbols present
    assert st["scripts/tool.py:4"] == ag.STATUS_SEMANTIC  # other def lives here
    assert st["scripts/tool.py:1-3"] == ag.STATUS_SEMANTIC  # AND semantics
    assert summary[ag.STATUS_SEMANTIC] == 2
    assert summary[ag.STATUS_HIT] == 2


def test_hint_ignored_outside_scope(tmp_path: Path) -> None:
    """Batch whitelist: unscoped pair keeps v1 behaviour (hint ignored)."""
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "tool.py").write_text(
        "alpha\nbeta\n", encoding="utf-8")
    src = tmp_path / "ledger.md"
    src.write_text("cited scripts/tool.py:1(render_card)\n", encoding="utf-8")
    summary, rows = ag.run((str(src),), tmp_path)
    assert rows[0].status == ag.STATUS_HIT  # not semantic: pair not in scope
    assert summary[ag.STATUS_SEMANTIC] == 0
    assert summary[ag.STATUS_HIT] == 1


def test_scope_key_resolves_short_form_hints(tmp_path: Path, monkeypatch) -> None:
    """semantic-scope-key-fix: SEMANTIC_SCOPE matching keys on the RESOLVED
    target path (resolve_target basename resolution), so short-form anchors
    in a scoped pair consume hints — the auditor's decisive experiment: a
    wrong hint on a short-form anchor was silently judged hit (decorative
    hint); it must land semantic. Full-name anchors keep v1.5 verdicts."""
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "tool.py").write_text(
        "def render_card(card):\n"
        "    return card\n"
        "\n"
        "def run_propose():\n"
        "    return 1\n" + "\n" * 10,
        encoding="utf-8",
    )
    src = tmp_path / "ledger.md"
    src.write_text(
        "short-wrong tool.py:1(TOTALLY_WRONG_SYMBOL)\n"
        "short-good tool.py:2(return)\n"
        "full-wrong scripts/tool.py:1(TOTALLY_WRONG_SYMBOL)\n"
        "full-good scripts/tool.py:4(run_propose)\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(
        ag, "SEMANTIC_SCOPE",
        frozenset({("ledger.md", "scripts/tool.py")}),
    )
    summary, rows = ag.run(("ledger.md",), tmp_path)
    st = _statuses(rows)
    assert st["tool.py:1"] == ag.STATUS_SEMANTIC  # pre-fix: hit (the bug)
    assert st["tool.py:2"] == ag.STATUS_HIT  # short form verified, not blanket-failed
    assert st["scripts/tool.py:1"] == ag.STATUS_SEMANTIC  # full-name reproduction
    assert st["scripts/tool.py:4"] == ag.STATUS_HIT
    assert summary[ag.STATUS_SEMANTIC] == 2
    assert summary[ag.STATUS_HIT] == 2


def test_short_form_hint_outside_scope_still_ignored(tmp_path: Path) -> None:
    """v1 boundary preserved post-fix: outside the whitelist a hint stays
    ignored even for short-form targets (resolved pair not listed)."""
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "tool.py").write_text("alpha\nbeta\n", encoding="utf-8")
    src = tmp_path / "ledger.md"
    src.write_text("cited tool.py:1(render_card)\n", encoding="utf-8")
    summary, rows = ag.run((str(src),), tmp_path)  # real scope: docs/ops… pair only
    assert rows[0].status == ag.STATUS_HIT  # not semantic: pair not in scope
    assert summary[ag.STATUS_SEMANTIC] == 0
    assert summary[ag.STATUS_HIT] == 1


def test_hint_syntax_parsing() -> None:
    """Hint annotation grammar: ASCII parens after the token; 全角（） glue
    never becomes a hint; comma splits multi-symbol literals."""
    a = ag.parse_anchors(
        "x `scripts/tool.py:5(render_card)` in backticks\n", "s")[0]
    assert a.hints == ("render_card",)
    b = ag.parse_anchors("plain scripts/tool.py:5 no hint\n", "s")[0]
    assert b.hints == ()
    c = ag.parse_anchors("span scripts/tool.py:1-9(def foo, return)\n", "s")[0]
    assert c.hints == ("def foo", "return")
    d = ag.parse_anchors("cjk scripts/tool.py:5（全角括注不是 hint）\n", "s")[0]
    assert d.hints == ()
    e = ag.parse_anchors("spaced scripts/tool.py:5 (spaced hint)\n", "s")[0]
    assert e.hints == ("spaced hint",)
    f = ag.parse_anchors("multi scripts/tool.py:5(a, b, c)\n", "s")[0]
    assert f.hints == ("a", "b", "c")


def test_strict_ignores_semantic_state(tmp_path: Path, monkeypatch) -> None:
    """--strict unchanged: exits 1 on drifted/lost only — semantic stays
    fail-soft (hard-gating it is an owner decision, 待业主区)."""
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "tool.py").write_text(
        "alpha\nbeta\n", encoding="utf-8")
    src = tmp_path / "ledger.md"
    src.write_text("miss scripts/tool.py:1(gamma)\n", encoding="utf-8")
    monkeypatch.setattr(
        ag, "SEMANTIC_SCOPE",
        frozenset({("ledger.md", "scripts/tool.py")}),
    )
    assert ag.main(["--src", "ledger.md"], repo=tmp_path) == 0
    assert ag.main(["--strict", "--src", "ledger.md"], repo=tmp_path) == 0


def test_fix_diagnose_only_writes_nothing(tmp_path: Path, capsys) -> None:
    src = _mini_repo(tmp_path)
    before = src.read_bytes()
    rc = ag.main(["--fix", "--src", str(src)], repo=tmp_path)
    assert rc == 0  # fail-soft: --fix never escalates, never writes
    assert src.read_bytes() == before
    out = capsys.readouterr().out
    assert "diagnose-only" in out


def test_strict_exit_codes(tmp_path: Path) -> None:
    src = _mini_repo(tmp_path)
    assert ag.main(["--src", str(src)], repo=tmp_path) == 0  # drifted, soft
    assert ag.main(["--strict", "--src", str(src)], repo=tmp_path) == 1
    clean = tmp_path / "clean.md"
    clean.write_text("fine scripts/tool.py:5\n", encoding="utf-8")
    assert ag.main(["--strict", "--src", str(clean)], repo=tmp_path) == 0


def test_repo_anchor_baseline() -> None:
    """Live pin: real ledgers — no drift, lost set == frozen baseline."""
    summary, rows = ag.run(ag.DEFAULT_SOURCES, _REPO)
    bad = tuple(
        sorted(
            (
                r.anchor.src,
                r.anchor.src_line,
                r.anchor.target,
                r.anchor.start,
                r.anchor.end,
                r.status,
            )
            for r in rows
            if r.status in (ag.STATUS_DRIFTED, ag.STATUS_LOST)
        )
    )
    assert bad == KNOWN_BAD
    assert summary[ag.STATUS_DRIFTED] == 0
    assert summary[ag.STATUS_SEMANTIC] == 0  # v2 batch-1 hints all hit
    # measured 84 on 2026-11-14; 129 on 2026-11-15 after runbook batch-1
    # migration (29 bare -> explicit, all hit); 142 after batch-2 (13 more).
    assert summary["anchors"] >= len(KNOWN_BAD) + 138


# ------------------ G-02 hardening v3 (L1 uniqueness + L2 token binding) --
# Design: reports/design/2026-12-11-guard-semantics-hardening.md §5. The
# counterexample arms (P5 comment / P6 swap / P7 duplicate) were RED under
# the pre-L substring judge and are pinned green under v3; P8 pins verdict
# preservation across numeric re-pins under the full criteria.


def _tool_repo(tmp_path: Path, body: str) -> None:
    (tmp_path / "scripts").mkdir(exist_ok=True)
    (tmp_path / "scripts" / "tool.py").write_text(body, encoding="utf-8")


def test_p7_same_lexeme_multi_occurrence_downgrades(tmp_path, monkeypatch):
    """P7 (L1): a hint must occur exactly once (word-boundary-aware) in the
    window; a second same-lexeme code occurrence downgrades to semantic with
    an ``ambiguous`` detail (distinct from the absent-kind), and narrowing
    the window back to one occurrence restores hit."""
    _tool_repo(
        tmp_path,
        "def run_propose(rows):\n"
        "    run_propose(rows)\n" + "\n" * 10,
    )
    src = tmp_path / "ledger.md"
    src.write_text(
        "dup scripts/tool.py:1-2(run_propose)\n"
        "uniq scripts/tool.py:1(run_propose)\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(
        ag, "SEMANTIC_SCOPE", frozenset({("ledger.md", "scripts/tool.py")})
    )
    summary, rows = ag.run(("ledger.md",), tmp_path)
    by_span = {r.anchor.span: r for r in rows}
    dup = by_span["scripts/tool.py:1-2"]
    assert dup.status == ag.STATUS_SEMANTIC
    assert "ambiguous" in dup.detail
    assert by_span["scripts/tool.py:1"].status == ag.STATUS_HIT
    assert summary[ag.STATUS_SEMANTIC] == 1
    assert summary[ag.STATUS_HIT] == 1


def test_p5_comment_shadow_never_counts_string_counts(tmp_path, monkeypatch):
    """P5 (L2): a COMMENT-class occurrence of the hint lexeme never counts
    (prose shadow -> semantic even though the stale line carries the word);
    the STRING contrast arm still counts (the 17 honest string-literal
    anchors must not be mis-killed — pure-AST regression guard)."""
    _tool_repo(
        tmp_path,
        "# see run_propose\n"
        'tag = "run_propose"\n'
        "def run_propose(rows):\n"
        "    return rows\n" + "\n" * 8,
    )
    src = tmp_path / "ledger.md"
    src.write_text(
        "shadow scripts/tool.py:1(run_propose)\n"
        "string-arm scripts/tool.py:2(run_propose)\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(
        ag, "SEMANTIC_SCOPE", frozenset({("ledger.md", "scripts/tool.py")})
    )
    summary, rows = ag.run(("ledger.md",), tmp_path)
    by_span = {r.anchor.span: r for r in rows}
    assert by_span["scripts/tool.py:1"].status == ag.STATUS_SEMANTIC
    assert by_span["scripts/tool.py:2"].status == ag.STATUS_HIT  # STRING counts
    assert summary[ag.STATUS_SEMANTIC] == 1
    assert summary[ag.STATUS_HIT] == 1


def test_p6_span_swap_breaks_monotonic_binding(tmp_path, monkeypatch):
    """P6 (L2): within a hinted span, binding lines must follow hint order
    (non-decreasing, same-line allowed); swapping the two entities between
    lines downgrades to semantic — a numeric re-pin CANNOT repair a swap.
    Order-preserving displacement + numeric re-pin stays hit (P2 under v3)."""
    ordered = (
        "def alpha():\n    return 1\ndef beta():\n    return 2\n" + "\n" * 8
    )
    swapped = (
        "def beta():\n    return 1\ndef alpha():\n    return 2\n" + "\n" * 8
    )
    displaced = (
        "# pad\n"
        "def alpha():\n    return 1\ndef beta():\n    return 2\n" + "\n" * 8
    )
    src = tmp_path / "ledger.md"
    monkeypatch.setattr(
        ag, "SEMANTIC_SCOPE", frozenset({("ledger.md", "scripts/tool.py")})
    )

    _tool_repo(tmp_path, ordered)
    src.write_text("ok scripts/tool.py:1-4(def alpha, def beta)\n", encoding="utf-8")
    _, rows = ag.run(("ledger.md",), tmp_path)
    assert rows[0].status == ag.STATUS_HIT  # bindings (1, 3) monotone

    _tool_repo(tmp_path, swapped)
    src.write_text("swap scripts/tool.py:1-4(def alpha, def beta)\n", encoding="utf-8")
    _, rows = ag.run(("ledger.md",), tmp_path)
    assert rows[0].status == ag.STATUS_SEMANTIC  # bindings (3, 1) non-monotone
    assert "non-monotonic" in rows[0].detail

    _tool_repo(tmp_path, displaced)
    src.write_text(
        "repinned scripts/tool.py:2-5(def alpha, def beta)\n", encoding="utf-8"
    )
    _, rows = ag.run(("ledger.md",), tmp_path)
    assert rows[0].status == ag.STATUS_HIT  # order kept, numbers re-pinned


def test_p8_numeric_repin_preserves_verdict_full_criteria(tmp_path, monkeypatch):
    """P8 (L1+L2): numeric re-pin preserves the verdict under the full v3
    criteria. In-window operator insertions (comment shadow / string literal
    / duplicate call) leave old vs re-pinned windows content-identical, so
    verdicts are equal per operator; hint-free padding ahead of the window
    keeps the round-172 repair shape: stale -> semantic, re-pin -> hit."""
    src = tmp_path / "ledger.md"
    monkeypatch.setattr(
        ag, "SEMANTIC_SCOPE", frozenset({("ledger.md", "scripts/tool.py")})
    )
    base = "def run_propose(rows):\n    return total\n" + "\n" * 8
    operators = [
        ("# see run_propose", ag.STATUS_HIT),  # COMMENT never counts
        ('note = "run_propose"', ag.STATUS_SEMANTIC),  # STRING counts -> 2
        ("    run_propose(rows)", ag.STATUS_SEMANTIC),  # 2nd code occurrence
    ]
    for op_line, expected in operators:
        _tool_repo(tmp_path, base)
        lines = base.splitlines()
        grown = "\n".join(lines[:1] + [op_line] + lines[1:]) + "\n"
        _tool_repo(tmp_path, grown)
        src.write_text(
            "old scripts/tool.py:1-2(run_propose)\n"
            "repin scripts/tool.py:1-3(run_propose)\n",
            encoding="utf-8",
        )
        _, rows = ag.run(("ledger.md",), tmp_path)
        by_span = {r.anchor.span: r for r in rows}
        assert by_span["scripts/tool.py:1-2"].status == expected, op_line
        assert by_span["scripts/tool.py:1-3"].status == expected, op_line

    # repair shape: hint-free padding ahead of the window, numbers move only
    _tool_repo(
        tmp_path,
        "# padding\n# padding\ndef run_propose(rows):\n    return total\n" + "\n" * 8,
    )
    src.write_text(
        "stale scripts/tool.py:1-2(run_propose)\n"
        "repaired scripts/tool.py:3-4(run_propose)\n",
        encoding="utf-8",
    )
    _, rows = ag.run(("ledger.md",), tmp_path)
    by_span = {r.anchor.span: r for r in rows}
    assert by_span["scripts/tool.py:1-2"].status == ag.STATUS_SEMANTIC
    assert by_span["scripts/tool.py:3-4"].status == ag.STATUS_HIT
