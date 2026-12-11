"""PBT module — PBT-41 numeric re-pin semantic preservation (G-02).

Registry: reports/design/2026-12-10-pbt-registry-draft.md PBT-41 (class J,
pin status 【已钉（L1/L2 段）】 as of 2026-12-11 — was 【半钉】; ranked #4
in section 15). Historical wounds: round 172 (iterate 28) — a +28-line
monthly_review insertion shifted 57 runbook anchors, the guard correctly
reported 42 as no-longer-hit, and the repair was an ANCHOR_RE-driven
PURE-NUMERIC re-pin (only the ``:N`` token moved, 33c1e875e6-family
shape). G-02 additionally logged three counterexamples where the v2
substring-in-window hint check mis-judges (F1b bfd3ea6b26 left them as
design input).

G-02 CLOSURE (2026-12-11, design reports/design/2026-12-11-guard-semantics-
hardening.md): the v3 judge in anchor_guard.py (L1 word-boundary
uniqueness + L2 tokenize/AST token-class binding with monotonic multi-hint
order) now DETECTS the three counterexamples. The P1-P4 narrow proposition
is kept verbatim as the regression face; the P5-P8 properties below pin
the widened claims (P5 comment shadow / P6 span swap / P7 duplicate
lexeme each downgrade to semantic; P8 numeric re-pin preserves verdicts
under the full criteria).

RESIDUAL BLIND SPOTS (declared, narrowed from the pre-L list; NOT pinned
— L3 domain or by-design boundary):
  (1) identifier-shaped hint shadowed by a STRING literal elsewhere in
      the window still judges hit (STRING class must count — 17 honest
      string-literal hints in the live ledger depend on it);
  (2) docstring mentions count (docstrings are STRING-class);
  (3) cross-line lexeme splits (implicit concatenation / backslash
      continuation — design R1; generator never produces them);
  (4) G-03-6 same-shape whole-file rewrite (content baseline = the
      owner-gated, currently suspended L3);
  (5) the pre-existing v1/v2 boundaries (bare :N counted-not-verified,
      CJK path glue, two-ledger scan face, single SEMANTIC_SCOPE pair).

Property statements held under random shift x insertion-form x hint-window
matrices (synthetic tmp target files; the real ``anchor_guard.verify_anchor``
kernel with the REAL SEMANTIC_SCOPE pair):
  P1 PRE-STATE — on the original file the anchor judges exactly as its
     hint regime dictates: correct hint (a real word-boundary code-class
     occurrence on the anchored line) → hit; wrong hint (a lexeme living
     only in filler prose) → semantic inside the scoped pair, hit outside
     it (the hint check is SEMANTIC_SCOPE-gated).
  P2 RE-PIN PRESERVATION (the core) — after growing the file by 1..50
     hint-free inserted lines placed directly ahead of the anchored line
     (blank / code / comment fillers), the numerically re-pinned anchor
     (start/end shifted by the same amount) judges IDENTICALLY to the
     original anchor on the original file: numeric re-pins never flip a
     verdict.
  P3 DRIFT-SIDE TRUTH — the STALE (pre-shift numbers) anchor on the grown
     file reports the guard's honest state: outside the scoped pair it
     stays hit (the documented v1 in-bounds blind spot — number-only drift
     is invisible there), and inside the scoped pair it reports semantic
     exactly when the moved line has left the old hint window (the
     span + shift==1 overlap keeps the hint inside the window → still hit).
  P4 PARSE ROUND-TRIP — both the original and the re-pinned ledger text
     re-parse through ANCHOR_RE to exactly the constructed (start, end,
     hints), and the re-pinned TEXT verifies to the same verdict as the
     re-pinned Anchor (the round-172 repair ran through this text path).
  P5 SHADOW DETECTABLE (L2 acceptance) — a stale window holding only a
     COMMENT line with the hint lexeme judges semantic (COMMENT never
     counts); the STRING contrast arm (same lexeme in a string literal)
     judges hit (the 17-honest-anchor no-mis-kill regression).
  P6 SWAP DETECTABLE (L2 acceptance) — exchanging two def entities
     between the lines of a hinted span breaks the monotonic binding and
     judges semantic; the order-preserving displacement + numeric re-pin
     contrast arm judges hit (P2 generalized to v3).
  P7 UNIQUENESS DOWNGRADE (L1 acceptance) — a second same-lexeme code
     occurrence inside the window downgrades to semantic with an
     ``ambiguous`` detail (distinct from the absent-kind); removing the
     duplicate restores hit.
  P8 RE-PIN PRESERVATION, FULL CRITERIA — with the P5/P7 operator forms
     applied inside the span window (and the P2 family outside it),
     numeric re-pins keep verdicts identical (and equal to the operator's
     expected state): the round-172 repair shape stays clear under v3.

Mechanics: fresh per-example synthetic repo (module-scoped tmp root +
counted leaf); target files are synthetic — no real ledger, no repo file
is read or written. H6-compatible via the deterministic profile in
tests/conftest.py (derandomize=True).
"""
from __future__ import annotations

import sys
from itertools import count
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(_SCRIPTS))

import anchor_guard as ag

_EXAMPLE = count()

# The REAL scoped SEMANTIC_SCOPE pair (anchor_guard.py) rides the synthetic
# scripts/monthly_review.py; the unscoped arm rides pkg/widget.py.
_SCOPED_SRC = "docs/ops-local-refresh.md"
_SCOPED_TARGET = "scripts/monthly_review.py"
_SCOPED_ANCHOR_LINE = "def run_propose(rows):"
_UNSCOPED_SRC = "state/handoff.md"
_UNSCOPED_TARGET = "pkg/widget.py"
_UNSCOPED_ANCHOR_LINE = "def widget_main(rows):"

_CORRECT_HINTS = {
    _SCOPED_TARGET: (
        "run_propose", "def run_propose", "rows", "run_propose(rows)",
    ),
    _UNSCOPED_TARGET: (
        "widget_main", "def widget_main", "rows", "widget_main(rows)",
    ),
}
# lexemes that live ONLY in the filler prose (pre: filler_a_*; post: tail_note)
_WRONG_HINTS = ("filler_a_", "tail_note")

# insertion forms that never carry a hint lexeme (checked by construction
# against the hint alphabets above)
_INSERT_LINES = {
    "blank": lambda i: "",
    "code": lambda i: f"inserted_code_{i} = op({i})",
    "comment": lambda i: f"# inserted filler {i}",
}


@pytest.fixture(scope="module")
def scratch_root(tmp_path_factory) -> Path:
    return tmp_path_factory.mktemp("pbt41_anchor_repos")


def _build_file(
    root: Path, scoped: bool, n_pre: int, n_post: int,
) -> tuple[Path, str, str, int]:
    """Write the synthetic target file; return (path, rel, anchor line text,
    the anchor line's 1-based number)."""
    rel = _SCOPED_TARGET if scoped else _UNSCOPED_TARGET
    anchor_line = _SCOPED_ANCHOR_LINE if scoped else _UNSCOPED_ANCHOR_LINE
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"filler_a_{i} = prep({i})" for i in range(n_pre)]
    lines.append(anchor_line)
    lines.append("    return total")
    lines += [f"# tail_note {i}" for i in range(n_post)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path, rel, anchor_line, n_pre + 1


def _grow_file(path: Path, shift: int, form: str, anchor_line: str) -> None:
    """Insert ``shift`` hint-free lines directly ahead of the anchor line."""
    lines = path.read_text(encoding="utf-8").splitlines()
    at = lines.index(anchor_line)  # 0-based index of the anchored line
    filler = [_INSERT_LINES[form](i) for i in range(shift)]
    path.write_text("\n".join(lines[:at] + filler + lines[at:]) + "\n", encoding="utf-8")


@st.composite
def _repin_case(draw) -> dict:
    return {
        "shift": draw(st.integers(min_value=1, max_value=50)),
        "form": draw(st.sampled_from(["blank", "code", "comment"])),
        "scoped": draw(st.booleans()),
        "span": draw(st.booleans()),
        "hint_regime": draw(st.sampled_from(["correct", "wrong"])),
        "hint_idx": draw(st.integers(min_value=0, max_value=3)),
        "n_pre": draw(st.integers(min_value=2, max_value=8)),
        "n_post": draw(st.integers(min_value=1, max_value=4)),
    }


@given(case=_repin_case())
def test_property_numeric_repin_preserves_verdict(
    scratch_root: Path, case: dict,
) -> None:
    """PBT-41 P1-P4: numeric re-pin keeps the guard verdict; the stale
    anchor reports the guard's honest drift-side state; the ANCHOR_RE text
    path round-trips."""
    shift = case["shift"]
    scoped = case["scoped"]
    span = case["span"]
    repo = scratch_root / f"it-{next(_EXAMPLE)}"
    repo.mkdir(parents=True)

    path, rel, anchor_line, line_no = _build_file(
        repo, scoped, case["n_pre"], case["n_post"],
    )
    src = _SCOPED_SRC if scoped else _UNSCOPED_SRC
    if case["hint_regime"] == "correct":
        hint = _CORRECT_HINTS[rel][case["hint_idx"]]
    else:
        hint = _WRONG_HINTS[case["hint_idx"] % len(_WRONG_HINTS)]
    end_old = line_no + 1 if span else None

    a_old = ag.Anchor(
        src=src, src_line=1, target=rel, start=line_no, end=end_old, hints=(hint,),
    )
    index = ag.index_repo(repo)
    cache_pre: dict[Path, list[str]] = {}

    # P1 — pre-state verdict per hint regime
    pre = ag.verify_anchor(a_old, repo, index, cache_pre).status
    expected_pre = (
        "hit"
        if case["hint_regime"] == "correct" or not scoped
        else "semantic"
    )
    assert pre == expected_pre

    # grow the file: `shift` hint-free lines land ahead of the anchor line
    _grow_file(path, shift, case["form"], anchor_line)
    a_new = ag.Anchor(
        src=src, src_line=1, target=rel, start=line_no + shift,
        end=end_old + shift if end_old is not None else None, hints=(hint,),
    )
    cache_grown: dict[Path, list[str]] = {}

    # P2 — CORE: the numeric re-pin preserves the verdict exactly
    post = ag.verify_anchor(a_new, repo, index, cache_grown).status
    assert post == pre, f"numeric re-pin flipped the verdict: {pre} -> {post}"

    # P3 — the STALE anchor on the grown file reports the honest state
    stale = ag.verify_anchor(a_old, repo, index, cache_grown).status
    if not scoped:
        expected_stale = "hit"  # documented v1 in-bounds blind spot
    elif case["hint_regime"] == "correct":
        # span + shift==1 keeps the moved line inside the old window
        expected_stale = "hit" if (span and shift == 1) else "semantic"
    else:
        expected_stale = "semantic"
    assert stale == expected_stale

    # P4 — ANCHOR_RE round-trip on the ledger TEXT path (both numbers)
    end_tok = f"-{end_old}" if end_old is not None else ""
    text_old = f"anchor {rel}:{line_no}{end_tok}({hint}) errata\n"
    parsed_old = ag.parse_anchors(text_old, src)[0]
    assert (parsed_old.start, parsed_old.end, parsed_old.hints) == (
        line_no, end_old, (hint,),
    )
    end_new_tok = f"-{end_old + shift}" if end_old is not None else ""
    text_new = f"anchor {rel}:{line_no + shift}{end_new_tok}({hint}) errata\n"
    parsed_new = ag.parse_anchors(text_new, src)[0]
    assert (parsed_new.start, parsed_new.end, parsed_new.hints) == (
        line_no + shift,
        end_old + shift if end_old is not None else None,
        (hint,),
    )
    via_text = ag.verify_anchor(parsed_new, repo, index, cache_grown).status
    assert via_text == post


def test_round172_analogue_numeric_repin_repairs_semantic(tmp_path: Path) -> None:
    """Round-172 minimal analogue (deterministic): a +28-line prose
    insertion pushes a scoped hinted anchor out of its window — the stale
    number reports semantic (guard correctly red), and the pure-numeric
    re-pin (+28, token-only change) restores hit. RED on a judge that lost
    either arm of the repair."""
    path, rel, anchor_line, line_no = _build_file(tmp_path, scoped=True, n_pre=3, n_post=2)
    src = _SCOPED_SRC
    a_old = ag.Anchor(
        src=src, src_line=1, target=rel, start=line_no, end=None,
        hints=("run_propose",),
    )
    index = ag.index_repo(tmp_path)
    cache: dict[Path, list[str]] = {}
    assert ag.verify_anchor(a_old, tmp_path, index, cache).status == "hit"

    _grow_file(path, 28, "comment", anchor_line)
    cache2: dict[Path, list[str]] = {}
    assert ag.verify_anchor(a_old, tmp_path, index, cache2).status == "semantic"

    a_new = ag.Anchor(
        src=src, src_line=1, target=rel, start=line_no + 28, end=None,
        hints=("run_propose",),
    )
    assert ag.verify_anchor(a_new, tmp_path, index, cache2).status == "hit"


# ----------------------- P5-P8: G-02 v3 judge (L1 uniqueness + L2 binding)

_SHADOW_LEX = "run_propose"  # rides the REAL scoped pair like P1-P4 do

_IN_OPS = {
    "in-comment": ("# see run_propose", "hit"),  # COMMENT never counts
    "in-string": ('note = "run_propose"', "semantic"),  # STRING counts -> 2
    "in-dup": ("    run_propose(rows)", "semantic"),  # 2nd code occurrence
}


def _write_scoped(root: Path, lines: list[str]) -> Path:
    path = root / _SCOPED_TARGET
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _verify_row(repo: Path, anchor: ag.Anchor) -> ag.Row:
    index = ag.index_repo(repo)
    cache: dict[Path, list[str]] = {}
    return ag.verify_anchor(anchor, repo, index, cache)


def _scoped_anchor(start: int, end: int | None, hints: tuple[str, ...]) -> ag.Anchor:
    return ag.Anchor(
        src=_SCOPED_SRC, src_line=1, target=_SCOPED_TARGET,
        start=start, end=end, hints=hints,
    )


@st.composite
def _shadow_case(draw) -> dict:
    return {
        "kind": draw(st.sampled_from(["comment", "string"])),
        "n_pre": draw(st.integers(min_value=1, max_value=6)),
        "n_post": draw(st.integers(min_value=1, max_value=4)),
    }


@given(case=_shadow_case())
def test_property_p5_comment_shadow_semantic_string_arm_hit(
    scratch_root: Path, case: dict,
) -> None:
    """P5 (L2): a window holding only a COMMENT line carrying the hint
    lexeme judges semantic (prose shadow detectable); the STRING contrast
    arm judges hit — the 17 honest string-literal ledger hints must not be
    mis-killed (pure-AST binding regression guard)."""
    repo = scratch_root / f"it-{next(_EXAMPLE)}"
    repo.mkdir(parents=True)
    shadow = (
        f"# see {_SHADOW_LEX}" if case["kind"] == "comment"
        else f'note = "{_SHADOW_LEX}"'
    )
    lines = [f"filler_a_{i} = prep({i})" for i in range(case["n_pre"])]
    lines.append(shadow)  # the stale row carries ONLY the shadow
    lines += [f"# tail_note {i}" for i in range(case["n_post"])]
    lines += [_SCOPED_ANCHOR_LINE, "    return total"]  # real symbol moved
    _write_scoped(repo, lines)
    stale = _scoped_anchor(case["n_pre"] + 1, None, (_SHADOW_LEX,))
    expected = "semantic" if case["kind"] == "comment" else "hit"
    assert _verify_row(repo, stale).status == expected, case


@st.composite
def _swap_case(draw) -> dict:
    return {
        "shift": draw(st.integers(min_value=1, max_value=10)),
        "n_pre": draw(st.integers(min_value=1, max_value=5)),
        "n_post": draw(st.integers(min_value=1, max_value=3)),
    }


@given(case=_swap_case())
def test_property_p6_span_swap_semantic_displacement_repin_hit(
    scratch_root: Path, case: dict,
) -> None:
    """P6 (L2): exchanging two def entities between the lines of a hinted
    span breaks the monotonic binding and judges semantic (a numeric
    re-pin cannot repair a swap); the order-preserving displacement +
    numeric re-pin contrast arm judges hit (P2 generalized to v3)."""
    repo = scratch_root / f"it-{next(_EXAMPLE)}"
    repo.mkdir(parents=True)
    k = case["n_pre"] + 1
    hints = ("def alpha", "def beta")
    base = [f"filler_b_{i} = prep({i})" for i in range(case["n_pre"])]
    base += ["def alpha():", "    return 1", "def beta():", "    return 2"]
    base += [f"# tail_b {i}" for i in range(case["n_post"])]
    a_ok = _scoped_anchor(k, k + 3, hints)

    _write_scoped(repo, base)
    assert _verify_row(repo, a_ok).status == "hit"  # bindings (k, k+2)

    swapped = list(base)
    swapped[k - 1], swapped[k + 1] = swapped[k + 1], swapped[k - 1]
    _write_scoped(repo, swapped)
    row = _verify_row(repo, a_ok)
    assert row.status == "semantic"  # bindings (k+2, k) non-monotone
    assert "non-monotonic" in row.detail

    d = case["shift"]
    displaced = base[: k - 1] + [f"# pad {i}" for i in range(d)] + base[k - 1:]
    _write_scoped(repo, displaced)
    a_re = _scoped_anchor(k + d, k + 3 + d, hints)
    assert _verify_row(repo, a_re).status == "hit"


@st.composite
def _dup_case(draw) -> dict:
    return {
        "dup_form": draw(st.sampled_from(["call", "assign"])),
        "n_pre": draw(st.integers(min_value=1, max_value=5)),
        "n_post": draw(st.integers(min_value=1, max_value=3)),
    }


@given(case=_dup_case())
def test_property_p7_duplicate_lexeme_semantic_unique_restores_hit(
    scratch_root: Path, case: dict,
) -> None:
    """P7 (L1): a second same-lexeme code occurrence inside the window
    (repeated call or new assignment line) downgrades the anchor to
    semantic with an ``ambiguous`` detail — distinct from the absent-kind;
    the unique control (hint-free second line) judges hit."""
    repo = scratch_root / f"it-{next(_EXAMPLE)}"
    repo.mkdir(parents=True)
    second = (
        "    run_propose(rows)" if case["dup_form"] == "call"
        else "    probe = run_propose(rows)"
    )
    k = case["n_pre"] + 1
    dup = [f"filler_c_{i} = prep({i})" for i in range(case["n_pre"])]
    dup += [_SCOPED_ANCHOR_LINE, second]
    dup += [f"# tail_c {i}" for i in range(case["n_post"])]
    _write_scoped(repo, dup)
    row = _verify_row(repo, _scoped_anchor(k, k + 1, (_SHADOW_LEX,)))
    assert row.status == "semantic"
    assert "ambiguous" in row.detail

    unique = [f"filler_c_{i} = prep({i})" for i in range(case["n_pre"])]
    unique += [_SCOPED_ANCHOR_LINE, "    return rows"]
    unique += [f"# tail_c {i}" for i in range(case["n_post"])]
    _write_scoped(repo, unique)
    assert _verify_row(repo, _scoped_anchor(k, k + 1, (_SHADOW_LEX,))).status == "hit"


@st.composite
def _p8_case(draw) -> dict:
    return {
        "shift": draw(st.integers(min_value=1, max_value=20)),
        "form": draw(st.sampled_from(["blank", "code", "comment"])),
        "op": draw(st.sampled_from(list(_IN_OPS))),
        "n_pre": draw(st.integers(min_value=1, max_value=5)),
        "n_post": draw(st.integers(min_value=1, max_value=3)),
    }


@given(case=_p8_case())
def test_property_p8_repin_preservation_full_criteria(
    scratch_root: Path, case: dict,
) -> None:
    """P8 (L1+L2): the P2 insertion family (hint-free, ahead of the
    window) composed with the P5/P7 operator forms inside the span window;
    the numeric re-pin keeps the verdict identical AND equal to the
    operator's expected state — the round-172 repair shape stays clear
    under the full v3 criteria."""
    repo = scratch_root / f"it-{next(_EXAMPLE)}"
    repo.mkdir(parents=True)
    k = case["n_pre"] + 1
    op_line, expected = _IN_OPS[case["op"]]
    base = [f"filler_d_{i} = prep({i})" for i in range(case["n_pre"])]
    base += [_SCOPED_ANCHOR_LINE, "    return total"]
    base += [f"# tail_d {i}" for i in range(case["n_post"])]
    opfile = base[:k] + [op_line] + base[k:]  # operator inside the span
    _write_scoped(repo, opfile)
    a_old = _scoped_anchor(k, k + 1, (_SHADOW_LEX,))
    pre = _verify_row(repo, a_old).status
    assert pre == expected, case

    s = case["shift"]
    filler = [_INSERT_LINES[case["form"]](i) for i in range(s)]
    grown = opfile[: k - 1] + filler + opfile[k - 1:]  # P2 family ahead
    _write_scoped(repo, grown)
    a_new = _scoped_anchor(k + s, k + s + 2, (_SHADOW_LEX,))
    post = _verify_row(repo, a_new).status
    assert post == pre, f"numeric re-pin flipped the verdict: {pre} -> {post}"
