"""PBT module — PBT-56 corrupt-cache resilience + PBT-58 parser single-source.

Registry: reports/design/2026-12-10-pbt-registry-draft.md PBT-56 / PBT-58
(P2-C appendix, 2026-12-11 — both 【已钉（PBT）】 as of this module).
Historical wound (PBT-56): ``data/cache/theme_etfs/SOXX_20261209.csv`` landed
as a 1-byte truncated file and the bare ``parse_any(fp.read_text(...))`` blew
up the WHOLE export chain (export_terminal_data -> evidence_refresh -> the
nightly lane) — one bad cache byte = zero refreshed panels that day. Fix
``ace844a68d`` (2026-12-11): per-fund ``try/except (RuntimeError, ValueError)``
with an honest stderr disclosure ("corrupt cache entry skipped: <file>") and
a per-fund skip — the panel omits the fund, never guesses, and newer fetches
regenerate the cache. Historical wound (PBT-58): the exporter once carried a
private parser copy diverging from the fetcher's parser on new-format date
lines (fetch OK -> export boom); the landed discipline is SINGLE SOURCE — the
exporter imports ``aionis.ingest.theme_etfs.parse_any`` so cache and JSON can
never disagree on row semantics.

Property statements:
  P1 CHAIN RESILIENCE (the PBT-56 core) — for arbitrary per-fund corruption
     mixes (healthy / empty / 1-byte / truncated mid-line at a random cut /
     non-UTF-8 bytes / header-only), ``export_theme_etfs`` NEVER raises; each
     corrupt fund produces exactly one stderr disclosure naming its file;
     healthy funds parse into the panel with exact fixture values; when every
     fund is corrupt the panel file is NOT written (tracked-JSON retain, the
     SKIP arm — never an empty-shell clobber).
  P2 PARSER SINGLE SOURCE (the PBT-58 identity pin) — the exporter's parse
     surface IS the ingest module's ``parse_any`` (imported symbol, no local
     ``def parse_*`` copy in the exporter source).
  P3 ACCEPTANCE PURITY + EXCEPTION DOMESTICATION (PBT-58 behavioral) — for
     arbitrary CSV-ish mutant text the parse verdict is a pure function of
     (ticker, text) — same verdict, same payload on a second call — and every
     rejection stays inside the exporter's ``except`` domain
     {RuntimeError, ValueError}: the fetch path (catch-all -> error entry)
     and the export path (skip+disclose) therefore reject exactly the same
     inputs; no input can parse on one consumption face and explode the other.

Anchors (deterministic): the 1-byte SOXX + healthy-neighbor incident shape
(RED against the pre-fix bare parse) and the all-corrupt retain arm.

Hermetic: fresh tmp dirs per example (module-scoped scratch_root +
``_fresh_dir``, the house pattern from test_property_fetcher_exit_semantics),
``patch.object`` at the READ sites only (panels_altdata.WEB; the
``aionis.ingest.theme_etfs.FUND_DEFS`` attribute ``parse_any`` reads at call
time — the patch-target-identity discipline of registry PBT-15), real
parsers, zero network, zero contact with data/ or web/src.
"""
from __future__ import annotations

import io
import itertools
import json
import os
import re
import sys
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import pytest
from hypothesis import given
from hypothesis import strategies as st

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from export import panels_altdata

from aionis.ingest import theme_etfs as theme_mod  # scripts/ path set above

# A 3-fund fake universe: two iShares-style funds and one Global X-style fund
# exercise both real parsers. Patched into theme_mod (the READ site).
_FAKE_FUNDS = {
    "SOXX": {"parser": "ishares", "issuer": "iShares", "fund": "iShares Semiconductor ETF"},
    "ARTY": {"parser": "ishares", "issuer": "iShares", "fund": "iShares AI Innovation ETF"},
    "LIT": {"parser": "globalx", "issuer": "Global X", "fund": "Lithium & Battery ETF"},
}
_SNAP_DAY = "20261209"
_AS_OF = "2026-12-09"

_ISHARES_CSV = (
    'Fund Holdings as of,"Dec 09, 2026"\n'
    "Ticker,Name,Asset Class,Weight (%),Market Value\n"
    '{t}1,{{t}} Corp One,Equity,1.5,"1,000,000"\n'
    '{t}2,{{t}} Corp Two,Equity,0.7,"500,000"\n'
    ',Futures Leg,Futures,0.1,"10,000"\n'
)
_GLOBALX_CSV = (
    "{t} Fund\n"
    "Fund Holdings Data as of 12/09/2026\n"
    "% of Net Assets,Ticker,Name,SEDOL,Market Price ($),Shares Held,Market Value ($)\n"
    '2.0,{t}A,{t} Company,SED0001,10.0,"250,000","2,500,000"\n'
    '0.1,"",CASH,"",1.0,"1,000","1,000"\n'
)

_EXAMPLE = itertools.count()
_SHAPES = ("healthy", "empty", "one_byte", "half_line", "non_utf8", "header_only")


@pytest.fixture(scope="module")
def scratch_root(tmp_path_factory) -> Path:
    return tmp_path_factory.mktemp("pbt56_cache_scratch")


def _fresh_dir(root: Path, prefix: str) -> Path:
    d = root / f"{prefix}-{next(_EXAMPLE)}"
    d.mkdir(parents=True)
    return d


def _healthy_csv(tick: str) -> str:
    tmpl = _ISHARES_CSV if _FAKE_FUNDS[tick]["parser"] == "ishares" else _GLOBALX_CSV
    return tmpl.format(t=tick)


def _write_cache(cache_dir: Path, tick: str, shape: str, cut: int) -> str | None:
    """Write one fund's snapshot in the given corruption shape; return the
    filename (None for healthy — nothing to disclose)."""
    fp = cache_dir / f"{tick}_{_SNAP_DAY}.csv"
    text = _healthy_csv(tick)
    if shape == "healthy":
        fp.write_text(text, encoding="utf-8")
        return None
    if shape == "empty":
        fp.write_bytes(b"")
    elif shape == "one_byte":
        fp.write_bytes(text[:1].encode("utf-8"))
    elif shape == "half_line":
        pos = max(1, min(cut, len(text) - 1))
        fp.write_bytes(text[:pos].encode("utf-8"))
    elif shape == "non_utf8":
        fp.write_bytes(b"\xff\xfe\xfa\x01\xc0\xde")  # undecodable as UTF-8
    elif shape == "header_only":
        header = text.splitlines()[1]  # the as-of line, no column header below
        fp.write_text(header + "\n", encoding="utf-8")
    return fp.name


def _exporter_verdict(fp: Path) -> tuple[bool, str]:
    """Exactly the exporter's per-fund operation (read_text utf-8 + parse_any,
    except domain (RuntimeError, ValueError)) — the oracle for 'disclosed ⟺
    parse fails'. Returns (ok, detail)."""
    try:
        as_of, rows, skipped = theme_mod.parse_any(
            fp.name.split("_")[0], fp.read_text(encoding="utf-8"),
        )
    except (RuntimeError, ValueError) as e:
        return False, f"{type(e).__name__}: {e}"
    return True, f"{as_of}|{len(rows)}|{skipped}"


def _run_export(root: Path, shapes: dict[str, str], cut: int) -> tuple:
    """Materialize a fresh cache + fresh output dir, run the real exporter,
    return (payload|None, stderr_text, stdout_text, panel_written, cache_dir).
    Never let an exception escape — a raise IS the failing verdict of the
    never-raise property."""
    case_root = _fresh_dir(root, "case")
    cache_dir = case_root / "data" / "cache" / "theme_etfs"
    cache_dir.mkdir(parents=True)
    for tick, shape in shapes.items():
        _write_cache(cache_dir, tick, shape, cut)
    web = _fresh_dir(root, "web")

    err_capture, out_capture = io.StringIO(), io.StringIO()
    with ExitStack() as stack:
        stack.enter_context(
            patch.object(panels_altdata, "WEB", web)
        )  # where the exporter READS WEB
        stack.enter_context(
            patch.object(theme_mod, "FUND_DEFS", _FAKE_FUNDS)
        )  # where parse_any reads it at call time
        stack.enter_context(redirect_stderr(err_capture))
        stack.enter_context(redirect_stdout(out_capture))
        old_cwd = os.getcwd()
        os.chdir(case_root)  # Path("data/cache/theme_etfs") resolves here
        try:
            panels_altdata.export_theme_etfs()
        finally:
            os.chdir(old_cwd)

    panel_fp = web / "theme_etfs.json"
    payload = None
    if panel_fp.exists():
        payload = json.loads(panel_fp.read_text(encoding="utf-8"))
    return payload, err_capture.getvalue(), out_capture.getvalue(), panel_fp.exists(), cache_dir


@st.composite
def _shape_mixes(draw: st.DrawFn) -> tuple[dict[str, str], int]:
    shapes = {t: draw(st.sampled_from(_SHAPES)) for t in _FAKE_FUNDS}
    cut = draw(st.integers(min_value=1, max_value=120))
    return shapes, cut


@given(mix=_shape_mixes())
def test_theme_etfs_survives_arbitrary_corruption_mix(scratch_root, mix):
    """PBT-56 P1: never raise; disclosure ⟺ parse failure (a random half-line
    cut may land on a still-parseable prefix — the contract keys on the
    bytes, not the shape label); parseable funds flow into the panel with the
    parser's exact output; healthy fixtures keep exact values; when NOTHING
    parses, the panel file is NOT written (retain arm)."""
    shapes, cut = mix
    payload, err, out, written, cache_dir = _run_export(scratch_root, shapes, cut)

    parseable, failing = [], []
    for tick in _FAKE_FUNDS:
        fp = cache_dir / f"{tick}_{_SNAP_DAY}.csv"
        ok, _detail = _exporter_verdict(fp)
        (parseable if ok else failing).append(tick)

    # disclosure ⟺ parse failure, one entry each, naming the file
    disclosures = re.findall(r"corrupt cache entry skipped: (\S+\.csv)", err)
    assert sorted(disclosures) == sorted(
        f"{t}_{_SNAP_DAY}.csv" for t in failing
    ), f"disclosures {disclosures} != failing set {failing}; stderr={err!r}"

    if parseable:
        # panel written, stamped, contains EXACTLY the parseable funds
        assert written and payload is not None
        assert payload["status"] == "ok"
        assert payload["n_funds"] == len(parseable)
        assert {f["ticker"] for f in payload["funds"]} == set(parseable)
        assert "snapshot_ts" in payload
        for f in payload["funds"]:
            assert f["as_of"] == _AS_OF
        # full healthy fixtures keep exact values (shape-labeled, not derived)
        for f in payload["funds"]:
            if shapes[f["ticker"]] != "healthy":
                continue
            if _FAKE_FUNDS[f["ticker"]]["parser"] == "ishares":
                assert f["n_positions"] == 2  # Equity rows only
                assert f["skipped_rows"] == 1  # the Futures leg, counted
                assert f["top"][0]["ticker"] == f"{f['ticker']}1"
            else:
                assert f["n_positions"] == 1  # tickerless CASH row skipped
                assert f["skipped_rows"] == 1
                assert f["top"][0]["ticker"] == f"{f['ticker']}A"
    else:
        # every fund failed: retain arm — SKIP on stdout, NO panel clobber
        assert not written, "empty-shell panel must never be written over the tracked JSON"
        assert "SKIP theme_etfs" in out and "no parseable snapshots" in out


def test_one_byte_sox_incident_anchor(scratch_root):
    """Deterministic anchor — the 2026-12-11 incident shape: a 1-byte
    SOXX_20261209.csv next to healthy neighbors. RED against the pre-fix
    bare parse (one corrupt byte aborted the whole export); GREEN now:
    skip + disclose + neighbors intact."""
    payload, err, _out, written, _cache = _run_export(
        scratch_root, {"SOXX": "one_byte", "ARTY": "healthy", "LIT": "healthy"}, cut=1,
    )
    assert written and payload["n_funds"] == 2
    assert {f["ticker"] for f in payload["funds"]} == {"ARTY", "LIT"}
    assert "SOXX_20261209.csv" in err
    assert "corrupt cache entry skipped" in err


# ---------------------------------------------------------------------------
# PBT-58: parser single source + acceptance purity / exception domestication
# ---------------------------------------------------------------------------

def test_parser_single_source_identity() -> None:
    """PBT-58 P2: the exporter parses through the INGEST parser — no private
    copy, no divergent re-implementation (the fetch-OK-export-boom shape)."""
    src = Path(panels_altdata.__file__).read_text(encoding="utf-8")
    assert "from aionis.ingest.theme_etfs import FUND_DEFS, parse_any" in src, (
        "exporter must import the ingest parser (single source of row semantics)"
    )
    assert not re.search(r"^def parse_", src, re.MULTILINE), (
        "exporter must not carry a private parse_* copy (PBT-58 divergence shape)"
    )
    for spec in theme_mod.FUND_DEFS.values():
        parser = theme_mod._PARSERS[spec["parser"]]
        assert parser.__module__ == "aionis.ingest.theme_etfs"


def _data_row(ln: str) -> bool:
    head = ("Ticker,", "% of Net Assets,", "Fund Holdings")
    return bool(ln) and not any(ln.startswith(h) for h in head)


@st.composite
def _csv_mutants(draw: st.DrawFn) -> tuple[str, str]:
    """Arbitrary (parser_kind, CSV-ish text) family: valid templates plus
    row- and cell-level mutations."""
    tick = draw(st.sampled_from(list(_FAKE_FUNDS)))
    text = _healthy_csv(tick)
    mutation = draw(
        st.sampled_from([
            "none", "garbage_weight", "drop_header", "drop_asof",
            "dup_row", "blank_tickers", "cell_truncate", "reorder_rows",
        ])
    )
    if mutation == "cell_truncate":
        return tick, text[: max(1, len(text) // 2)]
    lines = text.splitlines()
    if mutation == "garbage_weight":
        lines = [ln.replace("1.5", "abc").replace("2.0", "xyz") for ln in lines]
    elif mutation == "drop_header":
        lines = [ln for ln in lines if not _data_row(ln) or not (
            ln.startswith("Ticker,") or ln.startswith("% of Net Assets,")
        )]
    elif mutation == "drop_asof":
        lines = [ln for ln in lines if "as of" not in ln]
    elif mutation == "dup_row":
        body = [ln for ln in lines if _data_row(ln)]
        lines = lines + body[:1]
    elif mutation == "blank_tickers":
        lines = [
            (",".join([""] + ln.split(",")[1:]) if _data_row(ln) else ln)
            for ln in lines
        ]
    elif mutation == "reorder_rows":
        body = [ln for ln in lines if _data_row(ln)]
        lines = [ln for ln in lines if not _data_row(ln)] + body[::-1]
    return tick, "\n".join(lines) + "\n"


@given(pair=_csv_mutants())
def test_parser_acceptance_is_pure_and_domesticated(pair: tuple[str, str]) -> None:
    """PBT-58 P3: acceptance is a pure function of (ticker, text), and every
    rejection stays inside the exporter's except domain {RuntimeError,
    ValueError} — so the fetch path (catch-all -> error entry) and the export
    path (skip+disclose) reject EXACTLY the same inputs; no input can parse
    on one consumption face and explode the other."""
    tick, text = pair

    verdicts = []
    for _ in range(2):  # purity: same input -> same verdict and same payload
        try:
            verdicts.append(("accept", theme_mod.parse_any(tick, text)))
        except Exception as e:  # noqa: BLE001 — the exception KIND is the verdict
            verdicts.append(("reject", type(e).__name__))

    assert verdicts[0][0] == verdicts[1][0], "parse verdict is not input-pure"
    if verdicts[0][0] == "accept":
        assert verdicts[0][1] == verdicts[1][1], "parse payload is not input-pure"
    else:
        exc_name = verdicts[0][1]
        assert exc_name in ("RuntimeError", "ValueError", "UnicodeDecodeError"), (
            f"rejection {exc_name} escapes the exporter's except domain — the "
            "fetch path would disclose it but the export path would EXPLODE "
            "(PBT-58 divergence shape)"
        )
