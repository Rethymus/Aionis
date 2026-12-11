"""Anchor guard — structural drift detector for in-ledger file:line anchors.

iterate 轮 13 / anchor-guard (round 147 批). The two ledgers
(docs/ops-local-refresh.md + state/handoff.md) carry dozens of explicit
``path/to/file.py:123`` anchors; rounds 12/143 chased 92+ stale ones by hand
AFTER they drifted. This tool flips anchor debt from passive errata to
active interception: parse every explicit file:line anchor, verify the
target file exists and the line is in bounds, report hits vs drift.

Owner red lines (2026-11-14, task anchor-guard):
- Pure stdlib, zero new dependencies (ast-grep/markdownlint/comby not used).
- Diagnose only, never repair: ``--fix`` is accepted and explicitly refuses
  to write anything (呈报-入册分离, round 146 precedent — engines never edit
  the ledgers; a human appends errata).
- Fail-soft by default: a plain run always exits 0 with the full report;
  ``--strict`` exits 1 on drifted/lost (hard-gating stays an owner decision).
- Not the research pipeline: reads the two ledger files only; ``src/aionis``
  untouched; creates no anchors.

Stated coverage gaps (v1, honest boundaries — extend only if owner names it):
- Bare ``:123`` anchors (no filename) cannot be resolved to a target file
  without symbol hints; they are COUNTED (summary "bare") but not verified.
- Semantic misalignment (line in bounds but wrong content — the runbook
  :845/:846 disease fixed in round 147) needs symbol hints; out of scope.
- Citation-only anchors into upstream repos (e.g. PATCHES.md of
  Cyrene963/hermes-patches, backlog 延伸索引㉜) are skip-listed as
  "external", not reported lost.

v2 (2026-11-14, task anchor-guard-v2; upstream semantics: fiberplane/drift
「Bind docs to code and check for drift」, backlog 延伸索引㊸ — cite only,
pure-stdlib re-implementation, no upstream install):
- Fifth state ``semantic``: an in-bounds anchor whose HINT annotation is
  absent from the target line window is semantic drift (v1 counted it hit).
- Hint syntax: an ASCII parenthetical immediately after the anchor token —
  ``tool.py:123(render_card)`` or spans ``tool.py:1-9(def foo, return)`` —
  comma-separated symbol literals verified as plain substrings of the target
  line window (all hints must be present: AND semantics).
- Batching whitelist ``SEMANTIC_SCOPE``: only (ledger-src, target-path)
  pairs listed there consume hints; every other anchor keeps v1 behaviour
  even when a hint is present (parsed, then ignored). Migrate in batches —
  never to hit a quota (不为迁而迁). The pair keys on the RESOLVED target
  path (semantic-scope-key-fix): a short-form ``monthly_review.py:1204``
  anchor resolves via basename to ``scripts/monthly_review.py`` and
  consumes its hint — pre-fix the anchor's written spelling was compared,
  so short-form hints were decorative (a wrong symbol on them still
  judged hit).
- ``--strict`` unchanged: exits 1 on drifted/lost only; ``semantic`` stays
  fail-soft (hard-gating it remains an owner decision, 待业主区).

Batch 1 migration (2026-11-15, task anchor-batch1-migration): the runbook
first-month playbook section (:811-944 as of pre-migration HEAD) had its
29 bare ``:N`` mentions rewritten as explicit ``file:line(hint)`` anchors
(audit-counted 29 bare + 1 pre-existing explicit; guard-identical regex).
Values re-verified against live line numbers at migration time (old digits
had drifted; 7e3a6bbc7b same-shape precedent). Batch 2 (:348-395, :732-769)
and owner-gated (:488, ops_local_refresh.py pair) stay unmigrated;
handoff legacy bare stays untouched (append-only, not economical).

Batch 2 migration (2026-11-15, task anchor-batch2-migration): runbook
sections A (:348-395) and C (:732-769) had 13 bare ``:N`` mentions
rewritten as explicit ``file:line(hint)`` anchors (same-shape BARE_RE
count; mission-count discrepancies recorded honestly: A-section
6/≈11/7 three-way, ~14 vs measured 13 after excluding the owner-gated
pair). Values re-verified against live line numbers at migration time
(:2045 drifted to :2302 per 7e3a6bbc7b note; :646 re-located by literal
grep to :149 push_only_recovery; :1428-1451/:1002-1074/:986-987/:997/
:768 re-scoped to current symbol lines). Billing :488 pair (:46/:50)
stays owner-gated per round-18 report sec.3; ops_local_refresh.py
SEMANTIC_SCOPE pairing still awaits owner. The batch-1 hold note above
(“Batch 2 ... stay unmigrated”) is superseded by this migration.

G-02 hardening (2026-12-11, design reports/design/2026-12-11-guard-
semantics-hardening.md; timing A — the 4-anchor hint errata landed FIRST,
so the live pin's ``semantic==0`` assertion needed zero changes). The v2
judge ``V = in-bounds ∧ hints ⊆ window`` was proven necessary-not-
sufficient by three counterexamples (G-02): prose shadow, span swap,
same-lexical mis-pin. The v3 judge inside SEMANTIC_SCOPE pairs:

``V'(anchor) = in-bounds
  ∧ ∀h∈hints: word-boundary code-class occurrences(h, window) == 1   (L1)
  ∧ multi-hint anchors: binding line sequence non-decreasing in hint
    order (same line allowed)                                        (L2)``

Occurrence classification intersects each regex match position with the
target file's ``tokenize`` token stream (position intersection, NEVER ast
line-range apportioning — implicit multi-line string concatenation would
otherwise smear one occurrence across every spanned line):
COMMENT-class occurrences never count (prose shadow); STRING-class count
(17 honest string-literal hints in the live ledger depend on this — pure
AST identifier binding was measured to mis-kill them); NAME occurrences
count only when cross-validated against a per-line ast symbol table
(keywords and ``def X``-form hint prefixes pass via keyword/FunctionDef
membership). Multi-line-token row coverage is handled, so docstrings and
multi-line strings classify on the row the match actually sits on.
Non-.py scoped targets fall back to plain word-boundary counting (no
comment/string knowledge), and a file whose tokenize/ast fails falls
back to counting every match (fail-soft).

Downgrades stay ``semantic`` (five-state model unchanged; ``--strict``
still exits only on drifted/lost). The detail string distinguishes the
absent-kind (``hint(s) absent``) from the new ambiguity-kind
(``ambiguous: hint 'x' occurs Nx in lines A-B``) and the L2 order-kind
(``hint binding non-monotonic``), so human review can route each.

4-anchor hint errata batch (2026-12-11, same ruling as numeric re-pins:
anchor tokens are guard metadata, disclosed per item; runbook lines
rewritten IN PLACE, zero line moves, handoff untouched):
- runbook:362 ``...:1482-1505(def parse_bounded_answer, return)`` ->
  ``(def parse_bounded_answer)`` — ``return`` occurred 4x in the window
  (measured), ambiguity exposed by L1; the def phrase already pins it.
- runbook:403 ``...:1051-1125(def reconcile_predictions, return)`` ->
  ``(def reconcile_predictions)`` — ``return`` 2x (lines_out/records
  >=2x too, unusable per design pre-verification).
- runbook:869 ``monthly_review.py:1112-1113(prediction)`` ->
  ``monthly_review.py:1112(prediction)`` — ``prediction`` 2x (both lines
  carry the ``"prediction:"`` parse-marker string); narrowed span keeps
  the contract line.
- runbook:931 ``monthly_review.py:1086-1090(overdue)`` ->
  ``monthly_review.py:1086(overdue)`` — ``overdue`` 2x (assignment +
  f-string expression); narrowed span keeps the assignment line.
All four candidates word-boundary+class pre-verified unique; the other
41 scoped hinted anchors re-verified hit under v3 (measured).

Residual blind spots (declared, L3 domain or G-03 meta-judgement):
identifier-shaped hints shadowed by a string literal elsewhere in the
window (STRING must count), docstring mentions (docstrings are STRING),
cross-line lexeme splits, and G-03-6 same-shape whole-file rewrites
(content baseline, owner-gated L3).
"""
from __future__ import annotations

import argparse
import ast
import io
import keyword
import os
import re
import sys
import tokenize
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCES = ("docs/ops-local-refresh.md", "state/handoff.md")

# Explicit anchors only: repo-relative path with a known extension, then
# :line or :line-line. The lookbehind kills URLs (the char before a path
# segment of "https://host/x.py" is "/" or "."). Path charset is ASCII so
# CJK glue (e.g. "④docs/x.md:1", "注记/current.md:9") never becomes part
# of the target. Bare :line anchors have no filename and are counted
# separately (BARE_RE), never verified. Bare-FILENAME anchors (the ledgers
# often write "monthly_review.py:678" without the scripts/ prefix) are
# resolved deterministically: exact repo-relative path first, then a UNIQUE
# basename match in the pruned tree walk; ambiguous or absent -> lost.
ANCHOR_RE = re.compile(
    r"(?<![A-Za-z0-9_/.-])"
    r"((?:[A-Za-z0-9_@.-]+/)*[A-Za-z0-9_@.-]+\."
    r"(?:py|md|yml|yaml|json|toml|ts|tsx|sh|cfg|ini|txt))"
    r":(\d{1,5})(?:-(\d{1,5}))?(?!\d)"
    # v2 optional hint: ASCII parenthetical right after the anchor token;
    # CJK 全角（）glue never matches, so legacy prose stays hint-free.
    r"(?:[ \t]*\(([A-Za-z0-9_][A-Za-z0-9_ .,()/\-]{0,120})\))?"
)
BARE_RE = re.compile(r"(?<![\w.:-])(?<!\d):(\d{1,5})(?:-(\d{1,5}))?(?!\d)")

# Upstream files that legitimately appear as citation anchors in the ledgers
# (they document other repos, not this tree). Listed explicitly so "lost"
# stays meaningful for genuinely missing repo files.
EXTERNAL_TARGETS = frozenset({"PATCHES.md"})

STATUS_HIT = "hit"
STATUS_DRIFTED = "drifted"
STATUS_LOST = "lost"
STATUS_EXTERNAL = "external"
STATUS_SEMANTIC = "semantic"

# v2 semantic-hint verification scope: (ledger-src, target-path) pairs.
# Only anchors inside a listed pair consume their hint annotation and can
# surface STATUS_SEMANTIC; every other anchor keeps v1 behaviour even when
# a hint is present (parsed, then ignored). Migrate in batches — each batch
# names its pair explicitly; 存量 bare/unhinted anchors are NOT force-migrated.
SEMANTIC_SCOPE = frozenset({
    ("docs/ops-local-refresh.md", "scripts/monthly_review.py"),
})


@dataclass(frozen=True)
class Anchor:
    src: str  # repo-relative source file the anchor lives in
    src_line: int  # 1-based physical line in the source
    target: str  # target path exactly as written
    start: int  # 1-based expected line
    end: int | None  # inclusive end for :N-M spans, else None
    hints: tuple[str, ...] = ()  # v2 symbol literals from the (…) annotation

    @property
    def span(self) -> str:
        return f"{self.target}:{self.start}" + (
            f"-{self.end}" if self.end is not None else ""
        )


@dataclass(frozen=True)
class Row:
    anchor: Anchor
    status: str
    detail: str


def _parse_hints(raw: str | None) -> tuple[str, ...]:
    """Split a v2 ``(sym, sym2)`` annotation into symbol literals."""
    if not raw:
        return ()
    return tuple(tok.strip() for tok in raw.split(",") if tok.strip())


def parse_anchors(text: str, src: str) -> list[Anchor]:
    """Extract explicit file:line anchors from one ledger source."""
    out: list[Anchor] = []
    for i, line in enumerate(text.splitlines(), 1):
        for m in ANCHOR_RE.finditer(line):
            path, start, end = m.group(1), int(m.group(2)), m.group(3)
            out.append(
                Anchor(
                    src=src,
                    src_line=i,
                    target=path,
                    start=start,
                    end=int(end) if end is not None else None,
                    hints=_parse_hints(m.group(4)),
                )
            )
    return out


def count_bare(text: str) -> int:
    """Count bare ``:N`` tokens (diagnostic only — unverifiable in v1)."""
    return sum(len(BARE_RE.findall(line)) for line in text.splitlines())


_PRUNE_DIRS = frozenset(
    {
        ".git",
        ".mimosa",
        ".mypy_cache",
        ".ruff_cache",
        ".pytest_cache",
        ".zcode",
        "node_modules",
        "__pycache__",
        ".venv",
        ".next",
        "dist",
        "data",
        "runs",
    }
)


def index_repo(repo: Path) -> dict[str, list[str]]:
    """Deterministic basename -> repo-relative paths map (pruned tree walk)."""
    index: dict[str, list[str]] = {}
    for dirpath, dirnames, filenames in os.walk(repo):
        dirnames[:] = [d for d in dirnames if d not in _PRUNE_DIRS]
        for f in filenames:
            rel = (Path(dirpath) / f).relative_to(repo).as_posix()
            index.setdefault(f, []).append(rel)
    return index


def resolve_target(
    target: str, repo: Path, index: dict[str, list[str]]
) -> tuple[Path | None, str]:
    """Exact repo-relative path first; then unique basename match."""
    direct = repo / target
    if direct.is_file():
        return direct, "exact"
    cands = index.get(Path(target).name, [])
    if len(cands) == 1:
        return repo / cands[0], f"basename->{cands[0]}"
    if len(cands) > 1:
        return None, "ambiguous basename: " + ", ".join(sorted(cands))
    return None, "target file not found in repo"


def _norm_src(src: str, repo: Path) -> str:
    """Stable repo-relative posix key for SEMANTIC_SCOPE matching."""
    p = Path(src)
    if not p.is_absolute():
        return p.as_posix()
    try:
        return p.resolve().relative_to(Path(repo).resolve()).as_posix()
    except ValueError:
        return p.as_posix()


# ------------------------------------------------------------------ v3 ----
# G-02 hardening kernel (L1 uniqueness + L2 token-class binding). Pure
# stdlib: tokenize + ast. See the module docstring "G-02 hardening" section
# for the judge definition, the two measured traps it avoids, and the
# declared residual blind spots.

# STRING-family tokenize types (3.12 splits f-strings into FSTRING_*; the
# literal-text middle token is the string-class carrier there).
_STR_TOKEN_TYPES = frozenset(
    [tokenize.STRING]
    + [
        getattr(tokenize, _n)
        for _n in ("FSTRING_START", "FSTRING_MIDDLE", "FSTRING_END")
        if hasattr(tokenize, _n)
    ]
)

_HINT_RE_CACHE: dict[str, re.Pattern[str]] = {}


def _hint_re(hint: str) -> re.Pattern[str]:
    """Word-boundary matcher for one hint lexeme (design §1.3: a bare
    str.count would mis-count ``prediction`` inside ``reconcile_predictions``
    as a second occurrence and blow the false-positive surface from 4 to 5
    anchors)."""
    pat = _HINT_RE_CACHE.get(hint)
    if pat is None:
        pat = re.compile(
            r"(?<![A-Za-z0-9_])" + re.escape(hint) + r"(?![A-Za-z0-9_])"
        )
        _HINT_RE_CACHE[hint] = pat
    return pat


@dataclass
class _PyFacts:
    """Per-file tokenize + ast facts for occurrence classification (cached
    alongside lines_cache; built once per distinct scoped .py target)."""

    tokens: tuple | None  # (row0, col0, row1, col1, kind, text); kind in
    # {comment, string, name}; None when tokenize failed (fail-soft)
    symbols: dict  # 1-based line -> set of ast-known symbol names
    ast_ok: bool


_EMPTY_FACTS = _PyFacts(None, {}, False)


def _node_names(node: ast.AST) -> list[str]:
    """Identifier strings a node binds/uses (for per-line cross-validation)."""
    if isinstance(node, ast.Name):
        return [node.id]
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return [node.name]
    if isinstance(node, ast.arg):
        return [node.arg]
    if isinstance(node, ast.Attribute):
        return [node.attr]
    if isinstance(node, ast.alias):
        return [node.name.split(".")[-1]]
    if isinstance(node, ast.keyword) and node.arg:
        return [node.arg]
    if isinstance(node, (ast.Global, ast.Nonlocal)):
        return list(node.names)
    if isinstance(node, ast.ExceptHandler) and node.name:
        return [node.name]
    if isinstance(node, (ast.MatchAs, ast.MatchStar)) and node.name:
        return [node.name]
    if isinstance(node, ast.MatchMapping) and node.rest:
        return [node.rest]
    if isinstance(node, ast.TypeVar) and getattr(node, "name", None):
        return [node.name]
    return []


def _py_facts(path: Path, lines: list[str]) -> _PyFacts:
    """Build facts from the SAME line list the bounds check uses, so token
    rows and window rows can never disagree (columns are character offsets,
    identical between tokenize and per-line regex positions)."""
    text = "\n".join(lines) + "\n"
    toks: list[tuple[int, int, int, int, str, str]] = []
    try:
        for t in tokenize.generate_tokens(io.StringIO(text).readline):
            if t.type == tokenize.COMMENT:
                toks.append((*t.start, *t.end, "comment", t.string))
            elif t.type in _STR_TOKEN_TYPES:
                toks.append((*t.start, *t.end, "string", t.string))
            elif t.type == tokenize.NAME:
                toks.append((*t.start, *t.end, "name", t.string))
    except Exception:  # noqa: BLE001 — fail-soft: exotic/unreadable target
        return _EMPTY_FACTS  # files fall back to plain word-boundary counting
    symbols: dict[int, set[str]] = {}
    ast_ok = True
    tree = None
    try:
        tree = ast.parse(text)
    except Exception:  # noqa: BLE001 — unparsable target: skip NAME
        ast_ok = False  # cross-validation, tokenize classes still apply
    if tree is not None:
        for node in ast.walk(tree):
            names = _node_names(node)
            if not names:
                continue
            rows = {node.lineno, getattr(node, "end_lineno", node.lineno)}
            for row in rows:
                symbols.setdefault(row, set()).update(names)
    return _PyFacts(
        tuple(toks), {k: frozenset(v) for k, v in symbols.items()}, ast_ok
    )


def _classify_match(facts: _PyFacts, row: int, s: int, e: int) -> str:
    """Classify one word-boundary match [s,e) on 1-based ``row`` by
    intersecting its position with the token stream (NEVER by ast node line
    ranges — implicit string concatenation spanning lines would otherwise
    smear one occurrence into one binding per spanned line; measured trap,
    design §2 point 1). Returns comment / string / code / unvalidated."""
    if facts.tokens is None:
        return "code"  # tokenize failed: fail-soft to plain counting
    kinds: list[str] = []
    for t in facts.tokens:
        if not (t[0] <= row <= t[2]):
            continue
        cs = t[1] if t[0] == row else -(1 << 60)
        ce = t[3] if t[2] == row else (1 << 60)
        if s < ce and cs < e:
            kinds.append(t[4])
    if "comment" in kinds:
        return "comment"  # prose shadow: never a code occurrence
    if "string" in kinds:
        return "string"  # STRING counts (17 honest ledger hints live here)
    if facts.ast_ok:
        for t in facts.tokens:
            if t[4] != "name" or not (t[0] <= row <= t[2]):
                continue
            cs = t[1] if t[0] == row else -(1 << 60)
            ce = t[3] if t[2] == row else (1 << 60)
            if s < ce and cs < e:
                nm = t[5]
                if not (
                    keyword.iskeyword(nm)
                    or keyword.issoftkeyword(nm)
                    or nm in facts.symbols.get(row, ())
                ):
                    return "unvalidated"
    return "code"


def _hint_occurrences(
    hint: str, lines: list[str], start: int, upper: int, facts: _PyFacts
) -> list[tuple[int, str]]:
    """All word-boundary occurrences of ``hint`` in the window rows with
    their class: [(1-based row, comment|string|code|unvalidated)]."""
    rx = _hint_re(hint)
    out: list[tuple[int, str]] = []
    for row in range(start, upper + 1):
        for m in rx.finditer(lines[row - 1]):
            out.append((row, _classify_match(facts, row, m.start(), m.end())))
    return out


def verify_anchor(
    a: Anchor,
    repo: Path,
    index: dict[str, list[str]],
    lines_cache: dict[Path, list[str]] | None = None,
    facts_cache: dict[Path, _PyFacts] | None = None,
) -> Row:
    """Classify one anchor: hit / drifted / lost / external / semantic."""
    if a.target in EXTERNAL_TARGETS:
        return Row(a, STATUS_EXTERNAL, "citation-only upstream file (skip-list)")
    path, how = resolve_target(a.target, repo, index)
    if path is None:
        return Row(a, STATUS_LOST, how)
    if lines_cache is not None and path in lines_cache:
        lines = lines_cache[path]
    else:
        lines = path.read_text(
            encoding="utf-8", errors="replace"
        ).splitlines()
        if lines_cache is not None:
            lines_cache[path] = lines
    n_lines = len(lines)
    upper = a.end if a.end is not None else a.start
    if not (a.start >= 1 and upper <= n_lines):
        return Row(
            a,
            STATUS_DRIFTED,
            f"{how}, expected through line {upper}, target has {n_lines} lines",
        )
    # v2/v3: in-bounds hint verification for scoped pairs (SEMANTIC_SCOPE);
    # everything else keeps v1 "in bounds = hit" (hints parsed, then
    # ignored). semantic-scope-key-fix: the pair keys on the RESOLVED
    # target path (resolve_target basename resolution), not the anchor's
    # written spelling — short-form "monthly_review.py:1204(run_propose)"
    # anchors inside a scoped pair consume their hints.
    #
    # v3 judge (G-02 hardening): every hint must occur EXACTLY ONCE as a
    # code-class (NAME cross-validated / STRING) word-boundary occurrence
    # in the window (L1; COMMENT never counts, design §1.1), and multi-hint
    # anchors additionally require the per-hint binding lines to follow the
    # hint order non-strictly (L2 monotonic binding, design §1.2). All
    # downgrade kinds stay STATUS_SEMANTIC (five-state model unchanged,
    # fail-soft); the detail string routes absent / ambiguous / non-
    # monotonic for human review.
    if a.hints:
        try:
            tgt_key = path.relative_to(repo).as_posix()
        except ValueError:  # resolved outside repo: fall back to spelling
            tgt_key = a.target
        if (_norm_src(a.src, repo), tgt_key) in SEMANTIC_SCOPE:
            facts = _EMPTY_FACTS
            if path.suffix == ".py":
                if facts_cache is not None and path in facts_cache:
                    facts = facts_cache[path]
                else:
                    facts = _py_facts(path, lines)
                    if facts_cache is not None:
                        facts_cache[path] = facts
            absent: list[str] = []
            ambiguous: list[tuple[str, int]] = []
            binding: list[int] = []
            for h in a.hints:
                occ = _hint_occurrences(h, lines, a.start, upper, facts)
                counted = [
                    row for row, kind in occ if kind in ("code", "string")
                ]
                if not counted:
                    absent.append(h)
                elif len(counted) > 1:
                    ambiguous.append((h, len(counted)))
                else:
                    binding.append(counted[0])
            if absent:
                return Row(
                    a,
                    STATUS_SEMANTIC,
                    f"{how}, in bounds but hint(s) absent from lines "
                    f"{a.start}-{upper}: {', '.join(absent)}",
                )
            if ambiguous:
                h0, n0 = ambiguous[0]
                return Row(
                    a,
                    STATUS_SEMANTIC,
                    f"{how}, ambiguous: hint '{h0}' occurs {n0}x in lines "
                    f"{a.start}-{upper}",
                )
            if len(binding) >= 2 and any(
                binding[i] > binding[i + 1]
                for i in range(len(binding) - 1)
            ):
                shown = ", ".join(
                    f"'{h}'@{row}"
                    for h, row in zip(a.hints, binding, strict=True)
                )
                return Row(
                    a,
                    STATUS_SEMANTIC,
                    f"{how}, in bounds but hint binding non-monotonic in "
                    f"lines {a.start}-{upper}: {shown}",
                )
    return Row(a, STATUS_HIT, f"{how}, within {n_lines} lines")


def run(sources: tuple[str, ...], repo: Path) -> tuple[dict[str, int], list[Row]]:
    """Verify every explicit anchor in the given ledger sources.

    Returns (summary, rows); summary counts anchors by status plus the
    unverified bare-token population. Read-only: writes nothing anywhere.
    """
    rows: list[Row] = []
    summary = {
        "anchors": 0,
        STATUS_HIT: 0,
        STATUS_DRIFTED: 0,
        STATUS_LOST: 0,
        STATUS_EXTERNAL: 0,
        STATUS_SEMANTIC: 0,
        "bare": 0,
    }
    index = index_repo(repo)
    lines_cache: dict[Path, list[str]] = {}
    facts_cache: dict[Path, _PyFacts] = {}
    for src in sources:
        p = Path(src) if Path(src).is_absolute() else repo / src
        if not p.is_file():
            print(f"warning: source not found, skipped: {src}", file=sys.stderr)
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        summary["bare"] += count_bare(text)
        for a in parse_anchors(text, src):
            row = verify_anchor(a, repo, index, lines_cache, facts_cache)
            rows.append(row)
            summary["anchors"] += 1
            summary[row.status] += 1
    return summary, rows


def _report(summary: dict[str, int], rows: list[Row]) -> None:
    for row in sorted(rows, key=lambda r: (r.status, r.anchor.src, r.anchor.src_line)):
        a = row.anchor
        print(f"{row.status:8s} {a.src}:{a.src_line}  {a.span}  ({row.detail})")
    print(
        "summary: explicit={anchors} hit={hit} drifted={drifted} lost={lost} "
        "external={external} semantic={semantic} bare-unverified={bare} "
        "(v3: hints verify only SEMANTIC_SCOPE pairs; unique word-boundary "
        "code occurrence + token-class binding + monotonic multi-hint "
        "order; bare :N stays counted-not-verified)".format(**summary)
    )


def main(argv: list[str] | None = None, repo: Path = REPO_ROOT) -> int:
    parser = argparse.ArgumentParser(
        description="Structural drift guard for ledger file:line anchors "
        "(diagnose-only; zero writes by design)."
    )
    parser.add_argument(
        "--src",
        action="append",
        default=None,
        metavar="FILE",
        help="ledger source to scan (repo-relative; default: "
        + " + ".join(DEFAULT_SOURCES)
        + ")",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="exit 1 when drifted/lost > 0 (fail-soft is the default; "
        "hard-gating the suite is an owner decision)",
    )
    parser.add_argument(
        "--fix",
        action="store_true",
        help="accepted for discoverability, REFUSES to act: repairs are "
        "human errata, the engine never edits the ledgers",
    )
    args = parser.parse_args(argv)
    if args.fix:
        print(
            "--fix: diagnose-only by design (owner red line, round 147); "
            "no files written — repair stale anchors via human errata batches"
        )
    sources = tuple(args.src) if args.src else DEFAULT_SOURCES
    summary, rows = run(sources, repo)
    _report(summary, rows)
    if args.strict and (summary[STATUS_DRIFTED] or summary[STATUS_LOST]):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
