"""PBT module — PBT-01 UTF-8 export contract under hostile locales (round 97).

Registry: reports/design/2026-12-10-pbt-registry-draft.md PBT-01 (class A,
pin status 【半钉→强化钉】 as of the P2-C batch, 2026-12-11). Historical
wound (round 97, commit 064a9d885e): on a zh-CN Windows runner the nightly
lane crashed three ways in one night — ``UnicodeDecodeError: 'gbk' codec`` on
panel curly quotes/emoji — because bare ``open()``/``print()``/subprocess
pipes fall back to the platform ANSI locale (cp936), and one layer of the
export chain without an explicit encoding lets non-ASCII bytes be decoded at
the locale boundary. The GBK output then polluted downstream consumers and
broke the lane's self-heal chain.

Two defenses exist today, and this module pins BOTH:

  P1 THE ASCII-JSON INVARIANT (locale-independence, property) — for an
     arbitrary Unicode payload, ``json.dumps`` (``ensure_ascii=True`` is the
     Python default AND the load-bearing invariant behind the ~167 bare
     ``write_text(json.dumps(...))`` sites in the export chain) produces
     PURE-ASCII text: encoding it under utf-8, gbk, or cp1252 yields
     byte-IDENTICAL output, so those sites are locale-safe BY CONSTRUCTION.
     The JSON roundtrip preserves the payload exactly (with the ``_stamp``
     snapshot_ts added), whatever the payload's CJK/curly-quote/emoji/
     zero-width content. A companion deterministic pin freezes
     ``json.dumps``' default (``ensure_ascii=True``): a future Python that
     flips this default turns this test RED and forces a chain-wide
     re-audit — exactly the tripwire the round-97 class needs.
  P2 THE EXPLICIT-UTF-8 FILE ROUNDTRIP (property) — arbitrary text written
     as ``write_bytes(text.encode("utf-8"))`` and read back via
     ``read_text(encoding="utf-8")`` is byte-and-char identical (the lane
     contract since 064a9d885e: every explicit layer pins UTF-8; bytes never
     pass through a locale boundary).
  P3 LOUD-FAILURE DISCIPLINE (property + anchor) — text NOT representable in
     GBK (emoji, Latin-Extended, ...) MUST fail loudly (``UnicodeEncodeError``)
     if ever routed through a GBK codec — silent replacement bytes are
     forbidden — while the JSON path never needs GBK at all (P1). The
     deterministic anchor shows why the explicit encoding is load-bearing:
     the same UTF-8 bytes decoded as GBK mojibake-or-crash, never roundtrip.
  P4 ZERO-NEW BARE-OPEN GREP PIN (static, the 全仓零新增 tripwire) — an AST
     scan over src/aionis + scripts + dashboard counts call sites of
     ``open(...)``/``Path(...).open(...)`` WITHOUT an explicit ``encoding=``
     keyword; the per-file counts are FROZEN at the 11 sites current at
     pinning (2026-12-11). Any new site turns the suite RED and forces a
     conscious re-pin with justification (the anchors/KNOWN_BAD culture);
     fixing a site requires updating the frozen list the same way. Bare
     ``read_text``/``write_text`` sites are deliberately NOT in this pin:
     their running defense is the P1 ASCII-JSON invariant (plus the P2
     explicit-UTF-8 contract where bytes are non-JSON), not a per-site
     encoding keyword.

Hermetic: pure functions + tmp files under a scratch root (fresh names per
example, house pattern), no network, no data/ or runs/ contact, no locale
mutation (the properties are locale-INDEPENDENT by construction — that IS
the point).
"""
from __future__ import annotations

import ast
import itertools
import json
import sys
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from export.common import _stamp  # scripts/ path set above

_EXAMPLE = itertools.count()

# Non-GBK-representable seed chars (verified: .encode("gbk") raises for each)
# — composed with ASCII so hypothesis explores mixed hostile payloads.
_NON_GBK_SEEDS = ("\U0001f600", "\U0001f680", "\u1e00", "\u2139", "\U0001f4d8")

# ---------------------------------------------------------------------------
# P4 constants — the frozen bare-open census (11 sites / 10 files, 2026-12-11).
# Detector: ast.Call where callee is `open` (Name or Attribute `.open`) with
# NO `encoding` keyword. To re-pin consciously: update the counts here in the
# same commit that adds/removes a site, with the reason in the message.
# ---------------------------------------------------------------------------
_SCAN_ROOTS = ("src/aionis", "scripts", "dashboard")
_BARE_OPEN_CENSUS: dict[str, int] = {
    "src/aionis/eval/ff5_residual.py": 1,
    "src/aionis/eval/phase_c.py": 1,
    "src/aionis/ingest/ff5.py": 1,
    "src/aionis/ingest/universe.py": 1,
    "scripts/e3_forward_trigger.py": 2,
    "scripts/phase_b_run.py": 1,
    "scripts/probe_provider_cutoff.py": 1,
    "scripts/sensitivity_horizon.py": 1,
    "scripts/strategy_eval_run.py": 1,
    "scripts/track_b_materialize_panel.py": 1,
}


@pytest.fixture(scope="module")
def scratch_root(tmp_path_factory) -> Path:
    return tmp_path_factory.mktemp("pbt01_utf8_scratch")


def _fresh_file(root: Path, prefix: str) -> Path:
    return root / f"{prefix}-{next(_EXAMPLE)}.bin"


# Arbitrary JSON-able payload: unicode strings, ints, finite floats, nulls,
# bools, and light nesting (NaN/Infinity serialization is PBT-02's face).
_payloads = st.dictionaries(
    st.text(min_size=1, max_size=12),
    st.recursive(
        st.one_of(
            st.text(max_size=40),
            st.integers(min_value=-(10**9), max_value=10**9),
            st.floats(allow_nan=False, allow_infinity=False, width=32),
            st.none(), st.booleans(),
        ),
        lambda child: st.one_of(
            st.lists(child, max_size=4), st.dictionaries(st.text(max_size=8), child, max_size=3),
        ),
        max_leaves=8,
    ),
    max_size=6,
)


@given(payload=_payloads)
def test_json_export_payload_is_locale_invariant(payload: dict):
    """P1: the export chain's JSON serialization is pure ASCII — hence byte-
    identical under ANY ANSI/UTF-8 codec — and preserves the payload
    exactly. This is the load-bearing invariant behind the chain's bare
    write_text(json.dumps(...)) sites (round-97 class, structural fix)."""
    stamped = _stamp(dict(payload))  # _stamp mutates; pass a copy
    dumped = json.dumps(stamped, default=str)

    assert dumped.isascii(), (
        "json.dumps emitted non-ASCII — the ASCII-JSON invariant is broken "
        "(ensure_ascii default flipped? see P1 in the module docstring)"
    )
    b_utf8 = dumped.encode("utf-8")
    assert b_utf8 == dumped.encode("gbk") == dumped.encode("cp1252"), (
        "ASCII payload must encode identically under every codec (locale "
        "independence is the whole point)"
    )
    roundtrip = json.loads(b_utf8.decode("utf-8"))
    assert roundtrip == stamped, "JSON roundtrip must preserve the payload exactly"
    assert roundtrip["snapshot_ts"] == stamped["snapshot_ts"]
    # the stamp OWNS the snapshot_ts key by export contract (INV-04/PBT-32
    # stamp family): a payload that itself carries that key is overwritten by
    # the fresh stamp — that is the documented behavior, never an alteration
    assert isinstance(stamped["snapshot_ts"], str) and stamped["snapshot_ts"].endswith("+00:00")
    # every NON-stamp field survives the stamp + roundtrip unchanged
    for k, v in payload.items():
        if k == "snapshot_ts":
            continue
        assert roundtrip[k] == v, f"field {k!r} altered by the export path"


def test_json_dumps_ensure_ascii_default_is_pinned() -> None:
    """P1 companion (deterministic): freeze ``json.dumps``' ensure_ascii
    default. A Python upgrade that flips it (the default has moved before)
    turns this RED and forces a chain-wide bare-write_text re-audit."""
    assert json.dumps("弯") == '"\\u5f2f"', (
        "json.dumps no longer defaults to ensure_ascii=True — every bare "
        "write_text(json.dumps(...)) site in the export chain just became "
        "locale-dependent (round-97 class). Re-audit before proceeding."
    )


@given(s=st.text(alphabet=st.characters(exclude_characters="\r"), max_size=200))
def test_explicit_utf8_file_roundtrip(scratch_root, s: str):
    """P2: the explicit-UTF-8 contract — write_bytes(utf-8) -> read_text(
    encoding='utf-8') is char-identical, and the bytes are exactly
    text.encode('utf-8') (no locale ever touches the boundary).

    Scoping note (honest boundary): the strategy excludes lone ``\\r`` —
    universal-newline TRANSLATION is a separate axis from ENCODING (Python
    text mode maps ``\\r``/``\\r\\n`` to ``\\n`` on read on every platform);
    the export chain's JSON panels are ``\\n``-only, and byte fidelity is
    asserted unconditionally below (write_bytes never translates)."""
    fp = _fresh_file(scratch_root, "utf8")
    fp.write_bytes(s.encode("utf-8"))
    assert fp.read_bytes() == s.encode("utf-8")
    assert fp.read_text(encoding="utf-8") == s


def test_gbk_boundary_is_loud_not_silent() -> None:
    """P3 anchor (deterministic): the round-97 wound shape. UTF-8 bytes of a
    curly-quote/emoji payload routed through the GBK codec either CRASH
    loudly or mojibake — they never roundtrip — which is why every layer
    must pin its encoding explicitly (064a9d885e)."""
    s = '面板弯引号"科学" café \U0001f600'
    raw = s.encode("utf-8")
    try:
        decoded_as_gbk = raw.decode("gbk", errors="strict")
    except UnicodeDecodeError:
        pass  # the loud failure — exactly what the discipline wants
    else:
        assert decoded_as_gbk != s, "utf-8 bytes must not survive a GBK decode"
    # and the reverse direction is loud, never replacement-silent
    try:
        s.encode("gbk")
    except UnicodeEncodeError:
        pass  # the honest loud failure
    else:
        raise AssertionError("payload unexpectedly GBK-clean; anchor needs refreshing")
    # the disciplined path roundtrips identically
    assert raw.decode("utf-8") == s


_alphabet = st.one_of(
    st.characters(codec="ascii"), st.sampled_from(_NON_GBK_SEEDS),
)


@given(s=st.text(alphabet=_alphabet, max_size=60))
def test_hostile_payloads_fail_loud_and_json_stays_safe(s: str):
    """P3 (property): payloads that GBK cannot represent fail LOUDLY under a
    GBK codec — encode() either succeeds or raises UnicodeEncodeError, never
    silently substitutes replacement bytes (that loudness IS the discipline;
    mojibake-on-decode is the anchor above) — while the JSON path needs no
    GBK at all: pure ASCII, identical under every codec, exact roundtrip."""
    try:
        s.encode("gbk")  # succeeds for the ASCII part; UnicodeEncodeError = the
        # loud failure the discipline wants — never a silent substitution
    except UnicodeEncodeError:
        pass

    dumped = json.dumps({"panel": s, "note": "fixture"}, default=str)
    assert dumped.isascii(), "JSON path must stay ASCII even for hostile payloads"
    assert dumped.encode("utf-8") == dumped.encode("gbk")
    assert json.loads(dumped)["panel"] == s


# ---------------------------------------------------------------------------
# P4 — the zero-new bare-open tripwire (static AST property)
# ---------------------------------------------------------------------------

def _bare_open_census() -> dict[str, int]:
    """AST census of open()/Path.open() call sites WITHOUT an explicit
    `encoding` keyword, per file (posix relative paths), over the Python
    faces of the repo."""
    repo = Path(__file__).resolve().parents[1]
    census: dict[str, int] = {}
    for root_text in _SCAN_ROOTS:
        root = repo / root_text
        for fp in sorted(root.rglob("*.py")):
            try:
                tree = ast.parse(fp.read_text(encoding="utf-8"))
            except SyntaxError as e:  # a syntax-broken tree must be loud too
                raise AssertionError(f"unparseable source under scan: {fp}: {e}") from e
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                fn = node.func
                name = fn.id if isinstance(fn, ast.Name) else (
                    fn.attr if isinstance(fn, ast.Attribute) else None
                )
                if name != "open":
                    continue
                if any(kw.arg == "encoding" for kw in node.keywords):
                    continue
                key = fp.relative_to(repo).as_posix()
                census[key] = census.get(key, 0) + 1
    return census


def test_no_new_bare_open_sites() -> None:
    """P4: the bare-open census is frozen at the 2026-12-11 state (11 sites
    across 10 files). ANY new site => RED => conscious re-pin with
    justification in the same commit (or better: add the explicit
    ``encoding=``). Shrinking (fixing a site) is an improvement and stays
    green — update the census consciously to keep the frozen picture true."""
    actual = _bare_open_census()
    expected = dict(_BARE_OPEN_CENSUS)
    new_sites = {k: v for k, v in actual.items() if k not in expected}
    grown_sites = {
        k: (expected[k], v) for k, v in actual.items()
        if k in expected and v > expected[k]
    }
    assert not new_sites and not grown_sites, (
        "NEW bare open() site(s) without encoding= — the round-97 GBK class "
        f"(registry PBT-01/P4 pin). New: {new_sites}; grown: {grown_sites}. "
        "Fix the site (add encoding='utf-8') or consciously re-pin "
        "tests/test_property_utf8_export_contract.py::_BARE_OPEN_CENSUS "
        "with the reason in the commit message."
    )
