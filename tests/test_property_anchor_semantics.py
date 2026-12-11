"""PBT module — PBT-41 numeric re-pin semantic preservation (G-02).

Registry: reports/design/2026-12-10-pbt-registry-draft.md PBT-41 (class J,
pin status 【半钉】; ranked #4 in section 15). Historical wounds: round 172
(iterate 28) — a +28-line monthly_review insertion shifted 57 runbook
anchors, the guard correctly reported 42 as no-longer-hit, and the repair
was an ANCHOR_RE-driven PURE-NUMERIC re-pin (only the ``:N`` token moved,
33c1e875e6-family shape). G-02 additionally logged three counterexamples
where the verifier's substring-in-window hint check mis-judges (F1b
bfd3ea6b26 left them as design input, guard semantics unchanged).

HONEST BLIND SPOTS (declared per the registry; NOT pinned here): the three
G-02 counterexamples remain INDISTINGUISHABLE under the current judge and
stay by-design out of this module's claim —
  (1) prose shadow  — a comment/prose line inside the window that merely
      MENTIONS the hint symbol still judges hit;
  (2) span swap     — within a :N-M window, entities exchanged between
      lines keep every hint present and still judge hit;
  (3) same-lexical mis-pin — when the hint lexeme occurs several times in
      the window, re-pinning onto the wrong occurrence is undetected.
This module pins the NARROWER proposition those episodes actually relied
on: a PURE-NUMERIC re-pin preserves the guard's verdict.

Property statements held under random shift x insertion-form x hint-window
matrices (synthetic tmp target files; the real ``anchor_guard.verify_anchor``
kernel with the REAL SEMANTIC_SCOPE pair):
  P1 PRE-STATE — on the original file the anchor judges exactly as its
     hint regime dictates: correct hint (a real substring of the anchored
     line) → hit; wrong hint (a lexeme living only in filler prose) →
     semantic inside the scoped pair, hit outside it (the v2 hint check is
     SEMANTIC_SCOPE-gated).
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
