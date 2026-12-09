"""Smart-money / market / macro / ledger-audit panels (2026-12-09 monolith
split, move-only).

C+D clusters (design 2.1): smart_money + stakes13g (13D/13G filings),
reddit_meta, market_context, macro_drivers (ALFRED as-of points),
ledger_audit (read-only ledger scan). Panels import the shared kernel
from export.common; cross-panel data flows through committed JSON only.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from export.common import WEB, _read_ledger_rows, _stamp

_SM_FILER_PLACEHOLDER = "(申报人见原文)"  # daily index may not name the reporting person


def _sm_norm_name(s: str) -> str:
    """Uppercase + collapsed-whitespace company name (EFTS/daily name join key)."""
    import re

    return re.sub(r"\s+", " ", s.strip().upper())


def _sm_ticker_maps() -> tuple[dict[int, str], dict[str, str]]:
    """Offline CIK→ticker + normalized-name→ticker maps for 13D display rows.

    Built from EXISTING local caches only (no network): (1) the SEC
    ``company_tickers`` snapshot cached by ``aionis.ingest.cik_resolver``
    (``data/cache/cik_resolver_raw.json``, falling back to the parsed
    ``cik_resolver_tickers.json``); (2) the frozen EFTS 13D historical
    (``data/cache/efts_13d_*.json`` display_names carry as-of-filing tickers).
    A CIK with several tickers (share classes / preferreds) resolves to its
    first plain ticker in snapshot order — deterministic, common-stock-first.

    Display caveat (honest): the SEC snapshot is CURRENT, not as-of-filing —
    fine for a display label + stock-page link, never a research input.
    """
    import glob
    import re

    cik2tk: dict[int, str] = {}
    raw_fp = Path("data/cache/cik_resolver_raw.json")
    if raw_fp.exists():
        by_cik: dict[int, list[str]] = {}
        try:
            for v in json.loads(raw_fp.read_text(encoding="utf-8")).values():
                if isinstance(v, dict) and v.get("cik_str") and v.get("ticker"):
                    by_cik.setdefault(int(v["cik_str"]), []).append(str(v["ticker"]))
        except (json.JSONDecodeError, AttributeError):
            by_cik = {}
    else:
        parsed_fp = Path("data/cache/cik_resolver_tickers.json")
        by_cik = {}
        if parsed_fp.exists():
            try:
                for tk, cik in json.loads(parsed_fp.read_text(encoding="utf-8")).items():
                    by_cik.setdefault(int(cik), []).append(str(tk))
            except (json.JSONDecodeError, ValueError, AttributeError):
                by_cik = {}
    for cik, tks in by_cik.items():
        plain = [t for t in tks if "-" not in t]
        cik2tk[cik] = (plain or tks)[0]

    name2tk: dict[str, str] = {}
    for f in glob.glob("data/cache/efts_13d_*.json"):
        try:
            for item in json.loads(Path(f).read_text(encoding="utf-8")):
                names = item.get("display_names") or []
                if len(names) >= 2 and item.get("file_date"):
                    m = re.search(r"\(([A-Z]{1,6})\)", names[0])
                    if m:
                        clean = re.sub(r"\s*\(CIK.*$", "", names[0]).strip()
                        name2tk.setdefault(_sm_norm_name(clean), m.group(1))
        except (json.JSONDecodeError, KeyError, AttributeError):
            continue
    return cik2tk, name2tk


def _sm_dedup_enrich(
    members: list[dict], cik2tk: dict[int, str], name2tk: dict[str, str]
) -> list[dict]:
    """One display row per 13D filing (accession), subject/filer resolved.

    The EDGAR daily crawler index lists a filing under EVERY covered company —
    the subject AND the filer entities with CIKs (e.g. accession
    0001213900-26-086686 appears under both ACRES Commercial Realty Corp.
    (subject) and ACRES Share Holdings, LLC (filer); the raw aggregate
    therefore double-lists ~40% of its rows and used to lose ticker + filer
    entirely). Resolution per accession group:

    - exactly ONE listed company (ticker resolvable) → it is the subject row
      (ticker filled); the other indexed names are its filers (joined " / ").
    - zero or multiple listed → keep EVERY member honestly (ticker where
      resolvable, placeholder filer): filings on unlisted targets (funds,
      LLCs, individuals) have no ticker at all, and a both-listed group
      (e.g. Gilead filing on Arcus) has no offline subject discriminator.
      Unresolved empties are counted in data_health ``source_health``.
    """
    def tk_of(m: dict) -> str:
        cik = m.get("target_cik")
        try:
            return cik2tk.get(int(cik), "") or name2tk.get(
                _sm_norm_name(str(m.get("target", ""))), ""
            )
        except (TypeError, ValueError):
            return name2tk.get(_sm_norm_name(str(m.get("target", ""))), "")

    def to_row(m: dict, ticker: str, filer: str) -> dict:
        return {
            "filer": filer,
            "target": str(m.get("target", "")).strip(),
            "ticker": ticker,
            "date": m["date"],
            "form": m.get("form", "SC 13D"),
            "is_amendment": bool(m.get("is_amendment")),
            "url": str(m.get("url", "")),
        }

    tk_members = [m for m in members if tk_of(m)]
    distinct = {tk_of(m) for m in tk_members}
    if len(distinct) == 1:
        subj = tk_members[0]
        others = [str(m.get("target", "")).strip() for m in members if m is not subj]
        return [to_row(subj, tk_of(subj), " / ".join(others[:2]) or _SM_FILER_PLACEHOLDER)]
    return [to_row(m, tk_of(m), _SM_FILER_PLACEHOLDER) for m in members]


def _pct_status(pct_now: float | None) -> str | None:
    """Derive the /stakes-style status FROM PARSED VALUES ONLY (never guessed).

    ``exited`` requires an explicitly parsed 0; ``below_5`` a parsed value
    below 5%; a null pct stays a null status — no parsing, no state machine,
    honestly. The active/passive axis is NOT here: it derives from the form
    type (13D active / 13G passive) in the frontend with zero parsing.
    """
    if pct_now is None:
        return None
    if pct_now == 0:
        return "exited"
    if pct_now < 5:
        return "below_5"
    return None


def _apply_pct(rows: list[dict]) -> list[dict]:
    """Merge parsed percent-of-class fields into display rows (null-tolerant).

    Join key: the accession parsed from the row's EDGAR archive url (rows
    without a url — EFTS-era — keep honest nulls). The cache
    (``data/cache/stakes_pct_parsed.json``, produced by the BOUNDED
    ``scripts/stakes_pct_parse.py`` walk over the visible rows) may be absent
    or partial: every row then carries null pct fields, never a guess.
    Export-layer contract enforcement: values clipped to [0, 100] or nulled;
    ``pct_prev`` only on /A amendments.
    """
    import re as _re

    from aionis.ingest.stakes_pct import load_pct_cache

    pct_cache = load_pct_cache()
    for r in rows:
        url = str(r.get("url") or r.get("doc_url") or "")
        tail = url.rstrip("/").rsplit("/", 1)[-1]
        acc = tail.removesuffix("-index.htm").removesuffix("-index.html")
        if not _re.fullmatch(r"\d{10}-\d{2}-\d{6}", acc):
            acc = ""
        e = pct_cache.get(acc) or {}
        now = e.get("pct_now")
        if now is not None and not (isinstance(now, int | float) and 0.0 <= now <= 100.0):
            now = None
        prev = e.get("pct_prev")
        is_amd = bool(r.get("is_amendment")) or str(r.get("form", "")).endswith("/A")
        if prev is not None and (
            not is_amd or not (isinstance(prev, int | float) and 0.0 <= prev <= 100.0)
        ):
            prev = None
        r["pct_now"] = now
        r["pct_prev"] = prev
        r["pct_status"] = _pct_status(now)
    return rows


def _rows_from_daily_aggregate(daily_path: Path) -> list[dict]:
    """Enriched, per-accession-deduped SC 13D rows from the daily aggregate.

    Shared by the full export and the retain-merge path so both produce
    identical row shapes and the same ticker/filer resolution.
    """
    try:
        raw = json.loads(daily_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []
    if not isinstance(raw, list):
        return []
    cik2tk, name2tk = _sm_ticker_maps()
    groups: dict[str, list[dict]] = {}
    for r in raw:
        acc = str(r.get("accession", "")).removesuffix("-index.htm")
        if acc:
            groups.setdefault(acc, []).append(r)
    rows: list[dict] = []
    for members in groups.values():
        rows.extend(_sm_dedup_enrich(members, cik2tk, name2tk))
    rows.sort(key=lambda r: r["date"], reverse=True)
    return rows


def _sm_committed_extra(
    fresh_accessions: set[str],
    cik2tk: dict[int, str],
    name2tk: dict[str, str],
    committed_path: Path | None = None,
) -> tuple[list[dict], list[dict]]:
    """Committed recent rows the LOCAL daily aggregate does not cover.

    The daily cron may run on a checkout with a fuller ``sc13d_daily_aggregate``
    than the local ``data/cache`` (observed: committed JSON at 2026-08-17 while
    the local aggregate topped at 2026-08-07). Those committed rows are real
    filings — re-enrich them offline (CIK parsed from the row url's
    ``/data/{cik}/`` path, ticker re-resolved, deduped per accession) so a
    regen never regresses the panel's freshness or reverts to empty tickers.

    Returns ``(extra, verbatim)``: url-bearing rows re-enriched per accession
    vs url-less (EFTS-era) rows kept verbatim — the latter are only meaningful
    when the EFTS cache itself is absent, else the full path re-derives them.
    """
    import re

    source = committed_path or (WEB / "smart_money.json")
    try:
        prev = json.loads(source.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return [], []
    groups: dict[str, list[dict]] = {}
    verbatim: list[dict] = []
    for r in prev.get("recent_filings", []):
        url = str(r.get("url", ""))
        acc = url.rsplit("/", 1)[-1].removesuffix("-index.htm") if url else ""
        m = re.search(r"/data/(\d+)/", url)
        if not acc or m is None:
            if not url:
                verbatim.append(r)
            continue
        if acc in fresh_accessions:
            continue
        groups.setdefault(acc, []).append({
            "target": r.get("target", ""),
            "target_cik": int(m.group(1)),
            "date": r["date"],
            "form": r.get("form", "SC 13D"),
            "is_amendment": bool(r.get("is_amendment")),
            "accession": acc,
            "url": url,
        })
    extra: list[dict] = []
    for members in groups.values():
        extra.extend(_sm_dedup_enrich(members, cik2tk, name2tk))
    extra.sort(key=lambda r: r["date"], reverse=True)
    return extra, verbatim


_SM_PCT_METHODOLOGY = (
    " Percent-of-class fields (pct_now / pct_prev) are regex-parsed from each"
    " filing's primary document for the VISIBLE rows only (bounded second"
    " stage: structured cover-page tag first, then the 'Percent of class'"
    " label, then the 'X.X% of the ... class' narrative; amendments carry"
    " pct_prev from 'previous X%'-style sentences only) — misses stay honest"
    " nulls, counted in data_health.source_health. pct_status is DERIVED"
    " from parsed values only: exited = an explicit parsed 0, below_5 = a"
    " parsed value < 5; a null pct never yields a status. Group filings show"
    " the FIRST reporting person's cover-page percentage."
)


def _refresh_smart_money_recent_only(committed_path: Path, daily_path: Path) -> dict | None:
    """Refresh smart_money's live window when only the daily index exists.

    The EFTS historical (2015→2024-12) is FINITE and closed (EFTS stopped
    indexing SC 13D; see aionis-edgar-efts-sc13d-frozen) and lives only in the
    committed JSON — regenerating it in CI would regress the 3754-filing set
    to a 25-CIK subset. Mirror :func:`_refresh_news_sentiment_only`: retain the
    committed historical aggregates (active_filers, pre-2025 yearly) and
    refresh only recent_filings, latest_date, and the post-cutoff (2025+)
    yearly counts, which come solely from the daily index (unioned with any
    committed rows the local aggregate does not cover — see
    :func:`_sm_committed_extra`).
    """
    if not committed_path.exists() or not daily_path.exists():
        return None
    try:
        prev = json.loads(committed_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    daily_rows = _rows_from_daily_aggregate(daily_path)
    if not daily_rows:
        return None
    try:
        fresh_accs = {
            str(r.get("accession", "")).removesuffix("-index.htm")
            for r in json.loads(daily_path.read_text(encoding="utf-8"))
        }
    except (json.JSONDecodeError, OSError):
        fresh_accs = set()
    cik2tk, name2tk = _sm_ticker_maps()
    extra, verbatim = _sm_committed_extra(fresh_accs, cik2tk, name2tk, committed_path)
    rows = daily_rows + extra + verbatim
    rows.sort(key=lambda r: r["date"], reverse=True)
    rows = _apply_pct(rows)  # parsed pct (visible rows only); null-tolerant

    prev["recent_filings"] = rows[:120]
    # Refresh the methodology's parse-boundary paragraph (idempotent append):
    # the committed JSON predates the pct second stage.
    if "Percent-of-class fields" not in str(prev.get("methodology", "")):
        prev["methodology"] = str(prev.get("methodology", "")) + _SM_PCT_METHODOLOGY
    prev["latest_date"] = max(
        str(prev.get("latest_date") or ""), str(rows[0]["date"])
    )

    by_year: dict[str, int] = {}
    for r in rows:
        by_year[r["date"][:4]] = by_year.get(r["date"][:4], 0) + 1
    yearly = [
        {**y, "filings": by_year.get(str(y["year"]), y["filings"])}
        if int(y["year"]) >= 2025
        else y
        for y in prev.get("yearly", [])
    ]
    for y in sorted(by_year):
        if not any(int(e["year"]) == int(y) for e in yearly):
            yearly.append({"year": int(y), "filings": by_year[y]})
    yearly.sort(key=lambda e: e["year"])
    prev["yearly"] = yearly
    prev["total_filings"] = sum(e["filings"] for e in yearly)

    prev = _stamp(prev)
    committed_path.write_text(json.dumps(prev, indent=2, ensure_ascii=False))
    return prev


def export_smart_money() -> None:
    """Recent SC 13D institutional stake filings (SEC EDGAR EFTS, filed-date PIT).

    Aggregated from the cached per-filer full-text-search pulls. Real public-domain
    data (SEC), permissive. NOT a research claim — descriptive display of recent
    smart-money stake disclosures.
    """
    import glob
    import re

    cache_files = glob.glob("data/cache/efts_13d_*.json")
    if not cache_files:
        # CI fresh checkout: the full 13D cache is gitignored (local-only), and
        # stakes_13d_fetch would produce only a 25-CIK SUBSET here that would
        # regress the committed 3754-filing set. Refresh ONLY the live window
        # (recent_filings / latest_date / post-cutoff yearly) from the daily
        # index and retain the committed historical aggregates — the EFTS
        # historical is a finite closed set (EFTS stopped indexing SC 13D after
        # 2024-12-17), so it never regrows and need not be re-pulled.
        if _refresh_smart_money_recent_only(
            WEB / "smart_money.json", Path("data/cache/sc13d_daily_aggregate.json")
        ) is not None:
            print(
                "[export-terminal] smart_money: EFTS historical absent — refreshed "
                "recent_filings/latest_date/post-2024 yearly from the daily index; "
                "committed historical aggregates retained",
                flush=True,
            )
        else:
            print(
                "[export-terminal] SKIP smart_money: no data/cache/efts_13d_*.json "
                "(tracked JSON retains last-committed value)",
                flush=True,
            )
        return
    rows: list[dict] = []
    for f in cache_files:
        try:
            for item in json.loads(Path(f).read_text(encoding="utf-8")):
                names = item.get("display_names") or []
                if len(names) < 2 or not item.get("file_date"):
                    continue
                # EDGAR 13D convention: display_names[0] = subject company (issuer/target);
                # display_names[1] = filer (reporting person / the smart-money entity).
                issuer = names[0]
                m = re.search(r"\(([A-Z]{1,6})\)", issuer)
                ticker = m.group(1) if m else ""
                target_clean = re.sub(r"\s*\(CIK.*$", "", issuer).strip()
                filer_clean = re.sub(r"\s*\(CIK.*$", "", names[1]).strip()
                form = item.get("form", "SC 13D")
                rows.append({
                    "filer": filer_clean,
                    "target": target_clean,
                    "ticker": ticker,
                    "date": item["file_date"],
                    "form": form,
                    "is_amendment": form.endswith("/A"),
                })
        except (json.JSONDecodeError, KeyError):
            continue
    # Merge recent SC 13D from the EDGAR daily crawler index — this unfreezes the
    # panel past the 2024-12-17 EFTS cutoff (see aionis-edgar-efts-sc13d-frozen).
    # The daily index lists a filing under EVERY covered company (subject AND
    # filer entities), so _rows_from_daily_aggregate dedups per accession,
    # resolves the subject (the listed company), backfills its ticker offline
    # (SEC snapshot CIK map + EFTS name map) and surfaces the co-indexed names
    # as the filer. Rows the LOCAL aggregate does not cover (a fresher cron
    # cache elsewhere) are unioned in re-enriched, so a regen never regresses.
    daily_path = Path("data/cache/sc13d_daily_aggregate.json")
    daily_rows: list[dict] = []
    if daily_path.exists():
        daily_rows = _rows_from_daily_aggregate(daily_path)
    if daily_rows:
        try:
            fresh_accs = {
                str(r.get("accession", "")).removesuffix("-index.htm")
                for r in json.loads(daily_path.read_text(encoding="utf-8"))
            }
        except (json.JSONDecodeError, OSError):
            fresh_accs = set()
        extra, _verbatim = _sm_committed_extra(
            fresh_accs, *_sm_ticker_maps()
        )
        rows.extend(daily_rows)
        rows.extend(extra)
    rows.sort(key=lambda r: r["date"], reverse=True)
    recent = _apply_pct(rows[:120])  # parsed pct (visible rows only); null-tolerant
    from collections import Counter
    # Rank real filers: EFTS rows name the reporting person; daily-index rows
    # surface the co-indexed filer entities for single-subject accessions. The
    # sentinel placeholder (ambiguous / no offline discriminator) is excluded.
    active = Counter(
        r["filer"] for r in rows if r["filer"] and not r["filer"].startswith("(")
    ).most_common(10)
    yearly = [
        {"year": int(y), "filings": sum(1 for r in rows if r["date"][:4] == y)}
        for y in sorted({r["date"][:4] for r in rows})
    ]
    payload = {
        "methodology": (
            "Recent SC 13D institutional stake filings (SEC EDGAR, filed-date "
            "point-in-time). Public domain, permissive. Two sources: EFTS full-"
            "text search for 2015→2024-12 (filer + target + ticker), and the EDGAR "
            "daily crawler index for 2024-12→today. The daily index lists a "
            "filing under EVERY covered company (subject AND filer entities), "
            "so rows are deduped per accession: the listed company is the "
            "subject (ticker backfilled OFFLINE from the cached SEC "
            "company_tickers snapshot — current-snapshot display label, not "
            "as-of-filing — plus the frozen EFTS name map), and the co-indexed "
            "names surface as the filer. Filings on unlisted targets (funds, "
            "LLCs, individuals) or with several listed candidates honestly "
            "keep an empty ticker / placeholder filer (counted in "
            "data_health.source_health). Real data; descriptive display, not "
            "an Aionis research claim." + _SM_PCT_METHODOLOGY
        ),
        "recent_filings": recent,
        "active_filers": [{"filer": filer, "count": count} for filer, count in active],
        "total_filings": len(rows),
        "n_filers": len({r["filer"] for r in rows}),
        "latest_date": rows[0]["date"] if rows else None,
        "yearly": yearly,
    }
    (WEB / "smart_money.json").write_text(json.dumps(_stamp(payload), indent=2))


# Parse-failure sentinel tickers that must never reach the display layer as a
# value: a failed offline ticker backfill leaked through as the literal
# "NONE." and rendered as junk text AND a dead /stock/NONE. deep link on
# smart-money + confirmation (audit 2026-08-28 P0-2). Cleansed to an honest
# null — the row still renders via its target name, and the miss is COUNTED
# in data_health.source_health.stakes_13g.ticker_null (which recomputes from
# the written JSON), so the parse failure stays visible, never papered over.
# Comparison is case/terminator-insensitive ("NONE." / "none" both hit); real
# tickers pass through untouched (US class shares use "-", never a sentinel
# word, and the universe gate in the view layer excludes everything not on a
# static /stock page anyway).
_TICKER_SENTINELS = {"", "NONE", "N/A", "NA", "NULL", "NIL", "UNKNOWN", "NAN"}


def _cleanse_ticker(raw: object) -> str | None:
    """Normalize a raw ticker to a display value or an honest None."""
    if raw is None:
        return None
    t = str(raw).strip()
    if t.upper().rstrip(". ") in _TICKER_SENTINELS:
        return None
    return t or None


def export_stakes13g() -> None:
    """SC 13G passive-stake filing stream — EDGAR daily index (display-only).

    Reads ``data/cache/sc13g_daily_aggregate.json`` (gitignored; produced by
    ``scripts/stakes13g_fetch.py`` over a trailing ~120-day window). EFTS froze
    on the Schedule 13 family after 2024-12-17 (live-verified 2026-08-22), so
    the daily crawler index is the source — it lists a filing under EVERY
    covered company, so rows are grouped per accession and resolved with the
    same offline heuristic as the 13D daily path (``_sm_dedup_enrich``): the
    one listed company is the subject, the co-indexed names surface as the
    filer; ambiguous groups keep every member honestly (placeholder filer).
    The percent-of-class fields (``pct_now`` / ``pct_prev`` / derived
    ``pct_status``) are merged from the bounded document-parse cache
    (``data/cache/stakes_pct_parsed.json``, produced by
    ``scripts/stakes_pct_parse.py`` over these VISIBLE rows); an absent or
    partial cache leaves honest nulls, never a guess.
    """
    fp = Path("data/cache/sc13g_daily_aggregate.json")
    if not fp.exists():
        print(
            "[export-terminal] SKIP stakes_13g: data/cache/sc13g_daily_aggregate.json "
            "not present (tracked JSON retains last-committed value)",
            flush=True,
        )
        return
    try:
        raw = json.loads(fp.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        print(
            "[export-terminal] SKIP stakes_13g: malformed sc13g_daily_aggregate.json "
            "(tracked JSON retains last-committed value)",
            flush=True,
        )
        return
    if not isinstance(raw, list):
        print(
            "[export-terminal] SKIP stakes_13g: unexpected aggregate shape "
            "(tracked JSON retains last-committed value)",
            flush=True,
        )
        return

    # Group per accession (the index lists subject AND filer entities), then
    # resolve subject/filer + offline ticker with the 13D daily-path heuristic.
    cik2tk, name2tk = _sm_ticker_maps()
    groups: dict[str, list[dict]] = {}
    for r in raw:
        acc = str(r.get("accession", ""))
        if acc:
            groups.setdefault(acc, []).append(r)
    rows: list[dict] = []
    for members in groups.values():
        rows.extend(_sm_dedup_enrich(members, cik2tk, name2tk))
    rows.sort(key=lambda r: r["date"], reverse=True)
    if not rows:
        print(
            "[export-terminal] SKIP stakes_13g: 0 filings in aggregate "
            "(tracked JSON retains last-committed value)",
            flush=True,
        )
        return

    by_form = {k: 0 for k in ("SC 13G", "SC 13G/A")}
    for r in rows:
        by_form[r["form"]] = by_form.get(r["form"], 0) + 1
    filings = []
    n_sentinel = 0
    for r in rows[:400]:
        # Normalize the daily index's http:// links to https:// (EDGAR serves
        # both; https is the terminal's link convention).
        url = str(r["url"])
        if url.startswith("http://www.sec.gov/"):
            url = "https://www.sec.gov/" + url[len("http://www.sec.gov/"):]
        tk = _cleanse_ticker(r.get("ticker"))
        # A cleansed NON-EMPTY raw value is a parse-failure sentinel — count
        # it so the export log shows the failure instead of absorbing it.
        if tk is None and str(r.get("ticker") or "").strip():
            n_sentinel += 1
        filings.append({
            "filer": str(r["filer"]),
            "target": str(r["target"]),
            "ticker": tk,  # unresolved / sentinel → honest null (counted)
            "date": str(r["date"]),
            "form": str(r["form"]),
            "doc_url": url,
            # Filled by _apply_pct from the bounded document-parse cache
            # (null-tolerant: absent/partial cache → honest nulls).
            "pct_now": None,
            "pct_prev": None,
            "pct_status": None,
        })
    filings = _apply_pct(filings)
    dates = [r["date"] for r in rows]
    payload = {
        "status": "ok",
        "as_of": max(dates),
        "window": {"start": min(dates), "end": max(dates)},
        "total": int(len(rows)),
        "by_form": {k: int(v) for k, v in by_form.items() if v},
        "filings": filings,
        "methodology": (
            "SC 13G passive-stake filing stream — SEC EDGAR daily crawler "
            "index (public domain, 17 U.S.C. §105), trailing ~120-day window, "
            "filed-date point-in-time; a SC 13G/A amendment is a new filing, "
            "never a silent overwrite. EFTS full-text search froze on the "
            "Schedule 13 family after 2024-12-17 (live-verified: forms=SC 13G "
            "returns 0 hits for 2025+ windows), so the daily index is the "
            "source. It lists a filing under EVERY covered company, so rows "
            "are DEDUPED per accession: the one listed company is the SUBJECT "
            "(ticker backfilled OFFLINE from the cached SEC company_tickers "
            "snapshot — a current-snapshot display label, not as-of-filing) "
            "and the co-indexed names surface as the FILER; ambiguous or "
            "unlisted groups honestly keep every member (placeholder filer / "
            "null ticker, counted in data_health.source_health), so the row "
            "count can slightly exceed the distinct-accession count. Honest "
            "v1 limits, disclosed not papered over: the share count and event "
            "date live INSIDE the filing documents and are NOT parsed here. "
            "The percent-of-class second stage IS bounded-parsed for the "
            "VISIBLE top-150 rows only (EDGAR index.json + primary document, "
            "≤2 polite requests per row; structured cover-page tag first, "
            "then the 'Percent of class' label, then the 'X.X% of the ... "
            "class' narrative; /A amendments carry pct_prev from 'previous "
            "X%'-style sentences only): rows beyond the visible window are "
            "NOT parsed, and every extraction miss stays an honest null "
            "(counted in data_health.source_health), never a guess or a "
            "default. pct_status is DERIVED from parsed values only: exited "
            "= an explicit parsed 0, below_5 = a parsed value < 5; a null "
            "pct never yields a status. Group filings show the FIRST "
            "reporting person's cover-page percentage. Each row links the "
            "filing's EDGAR index page, which lists every document and names "
            "the reporting person. Counts are FILING counts, not holder "
            "counts. Display-only, exploratory, not a research claim; NOT "
            "part of any OOS pipeline."
        ),
    }
    (WEB / "stakes_13g.json").write_text(json.dumps(_stamp(payload), indent=2))
    n_tk = sum(1 for f in filings if f["ticker"])
    n_pct = sum(1 for f in filings if f["pct_now"] is not None)
    print(
        f"[export-terminal] stakes_13g: {payload['total']} filings "
        f"{payload['by_form']}, as_of {payload['as_of']}, "
        f"ticker {n_tk}/{len(filings)} on top-{len(filings)}, "
        f"pct_now {n_pct}/{len(filings)}"
        + (f", sentinel-ticker-cleansed {n_sentinel}" if n_sentinel else ""),
        flush=True,
    )


def export_reddit_meta() -> None:
    """Reddit retail-sentiment — live if a forward snapshot exists, else honest 'awaiting_fetch'.

    Reads ``data/cache/reddit_snapshots.parquet`` (append-only cumulative) +
    ``reddit_last_run.json`` (status sidecar) written by
    ``scripts/reddit_fetch.py``. The collector runs zero-credential Atom RSS
    (Reddit blocked unauth ``.json`` + new OAuth via the Responsible Builder
    Policy, 2026). Forward-collection only -> no PIT history -> exploratory,
    display-only, NEVER an Aionis research claim. Matches the cot/form4
    'read-cache-or-await' pattern (no mock data).
    """
    pq = Path("data/cache/reddit_snapshots.parquet")
    status_path = Path("data/cache/reddit_last_run.json")
    methodology = (
        "Reddit retail-sentiment (mention volume + FinBERT sentiment) from "
        "r/wallstreetbets, r/stocks, r/investing. Forward-collection only "
        "(Pushshift dead 2023; no permissive historical corpus) -> no PIT history "
        "-> exploratory, display-only, NOT an Aionis research claim. Zero-credential "
        "Atom RSS transport (Reddit blocked unauth .json + new OAuth via the "
        "Responsible Builder Policy, 2026); upvote score available only when PRAW "
        "creds are present. Ticker extraction: $TICKER cashtags (any case) + bare "
        "UPPERCASE tokens >=4 chars (WSB ticker convention; lowercase = English prose)."
    )
    # Stable schema: EVERY key is present in both the live and awaiting branches so
    # the web's resolveJsonModule type (inferred from this file) is stable and the
    # build never breaks on a status transition.
    subreddits = ["wallstreetbets", "stocks", "investing"]
    if not pq.exists():
        # CI fresh checkout / fetch failed: preserve the tracked JSON (the last
        # accumulated snapshot), don't overwrite with an empty awaiting payload.
        print(
            "[export-terminal] SKIP reddit_meta: reddit snapshot cache not present "
            "(tracked JSON retains last-committed value)",
            flush=True,
        )
        return
    else:
        df = pd.read_parquet(pq)
        side = json.loads(status_path.read_text(encoding="utf-8")) if status_path.exists() else {}
        latest_ts = str(df["snapshot_ts"].max())
        latest = df[df["snapshot_ts"] == latest_ts].sort_values("mentions", ascending=False)
        picks = [
            {
                "ticker": r["ticker"],
                "mentions": int(r["mentions"]),
                "sentiment": round(float(r["sentiment_mean"]), 3),
                "bull_ratio": None if pd.isna(r["bull_ratio"]) else round(float(r["bull_ratio"]), 3),
                "score_sum": int(r["score_sum"]),
            }
            for _, r in latest.head(15).iterrows()
        ]
        latest_snapshot_ts = latest_ts
        n_snapshots = int(df["snapshot_ts"].nunique())
        transport = side.get("transport")
        score_available = bool(side.get("score_available", False))
        reddit_status = "live"
        # Retail pressure (GME-style velocity × crowding-z × sentiment) from the
        # FULL snapshot history. Forward-only; needs ≥14 days to grade — the daily
        # cron accumulates. Empty/accumulating until then (honest, not broken).
        from aionis.eval.retail_pressure import compute_pressure, pressure_summary_to_jsonable
        hist = pd.DataFrame({
            "date": pd.to_datetime(df["snapshot_ts"]).dt.strftime("%Y-%m-%d"),
            "ticker": df["ticker"],
            "mentions": df["mentions"].astype(int),
            "sentiment": df["sentiment_mean"].astype(float),
        })
        pressure_latest = str(pd.to_datetime(df["snapshot_ts"]).max().date())
        try:
            pres = compute_pressure(hist, pressure_latest, lookback_days=30)
        except ValueError:
            pres = {}
        pressure = {
            "status": "ok" if pres else ("accumulating" if n_snapshots > 0 else "awaiting"),
            "by_ticker": {tk: pressure_summary_to_jsonable(p) for tk, p in pres.items()},
            "n_snapshots": n_snapshots,
            "latest_date": pressure_latest,
            "note": "GME-style retail pressure (mention velocity × crowding-z × sentiment). Needs ≥14 days of snapshots to grade; the daily cron accumulates.",
        }
    payload = {
        "status": reddit_status,
        "methodology": methodology,
        "collector": "src/aionis/ingest/reddit_sentiment.py + scripts/reddit_fetch.py",
        "mode": "exploratory · forward-collection only · no backfill",
        "clearance": "7-gate (docs/data-intake-rubric.md): license / PIT / no-revision / selection-bias / politeness",
        "subreddits": subreddits,
        "how_to_activate": "uv run python scripts/reddit_fetch.py (zero-credential; no API key needed)",
        "latest_snapshot_ts": latest_snapshot_ts,
        "n_snapshots": n_snapshots,
        "transport": transport,
        "score_available": score_available,
        "score_note": None if score_available else "upvote score needs PRAW (OAuth); RSS path records 0",
        "picks": picks,
        "pressure": pressure,
    }
    (WEB / "reddit.json").write_text(json.dumps(_stamp(payload), indent=2, default=str))


def export_market_context() -> None:
    """Market context since 川普元年 (2016) — VIX + equal-weight market index + events.

    Provides the 'Trump Era' narrative anchor the terminal lacks: a 2016→today
    view of market stress (VIX) and broad-market growth (equal-weight US index),
    with curated event markers (elections, tariff wars, COVID, TACO). Uses panel
    data already covering 2016+ (no new fetch). Display-only, not a research claim.
    """
    # --- VIX monthly (FRED ALFRED, permissive, 2016+) ---
    vix_raw = json.loads(Path("data/cache/alfred_VIXCLS.json").read_text(encoding="utf-8"))
    vix_by_date = {
        o["date"]: float(o["value"])
        for o in vix_raw["observations"]
        if o.get("value") not in (None, ".", "")
    }
    # Resample to monthly mean.
    vix_monthly: dict[str, float] = {}
    for date_str, val in vix_by_date.items():
        month = date_str[:7]
        vix_monthly.setdefault(month, []).append(val)
    vix_series = [
        {"month": m, "vix": round(sum(v) / len(v), 2)}
        for m, v in sorted(vix_monthly.items())
        if m >= "2016-01"
    ]

    # --- US equal-weight market index (from panel close prices, 2016+) ---
    # Prefer the DISPLAY panel (phase_b_fetch --display, prices through TODAY)
    # so this market-context series refreshes daily — the frozen research panel
    # (track_b_panel) stops at the 2026-06-30 cutoff and would freeze the chart.
    # Fall back to the frozen panel only if the display panel is absent (fresh
    # CI before the display-fetch step populates it). Display-only either way.
    display_panel = Path("data/cache/display_panel.parquet")
    panel_path = display_panel if display_panel.exists() else Path("data/cache/track_b_panel.parquet")
    us = pd.read_parquet(panel_path)
    us["date"] = pd.to_datetime(us["date"])
    us = us[["date", "ticker", "close"]].dropna()
    # Month-end close per ticker.
    month_end = us.groupby([us["date"].dt.to_period("M"), "ticker"])["close"].last().reset_index()
    month_end["month"] = month_end["date"].astype(str)
    # Per-ticker monthly return, then equal-weight cross-sectional mean.
    pivoted = month_end.pivot(index="month", columns="ticker", values="close").sort_index()
    monthly_ret = pivoted.pct_change()
    ew_ret = monthly_ret.mean(axis=1).dropna()
    ew_ret = ew_ret[ew_ret.index >= "2016-02"]  # first return needs prior month
    # Cumulative index (2016-02 = 100).
    cum_index = (1 + ew_ret).cumprod() * 100
    market_series = [
        {"month": m, "ret": round(float(r), 4), "index": round(float(cum_index.loc[m]), 2)}
        for m, r in ew_ret.items()
    ]

    # --- Curated market events (publicly verifiable, 2016-2026) ---
    # The core structural axis of the US market since 2016 is the President
    # (tariffs/fiscal) ↔ Federal Reserve (rates/independence) tug-of-war — NOT
    # personal milestones (inaugurations/elections). The Fed hike/cut cycle drives
    # the dollar and all markets; presidential tariffs and interference with Fed
    # independence (e.g. Miran's 2025 Fed Board appointment) are policy shocks.
    # Event markers center on these three structural levers. All publicly verifiable.
    # China-market milestones (region "cn") enter the same table as GLOBAL-CONTEXT
    # disclosure: they annotate the world around the US-only index chart above,
    # not the plotted series itself (e.g. the 2026-08-19 A-share session).
    events = [
        {"date": "2018-03-22", "label": "US-China tariff war begins", "type": "trade", "region": "us"},
        {"date": "2020-03-23", "label": "COVID market bottom", "type": "crisis", "region": "global"},
        {"date": "2022-03-16", "label": "Fed liftoff (hike cycle begins from zero)", "type": "monetary", "region": "us"},
        {"date": "2023-07-26", "label": "Fed peak 5.25-5.50% (cycle top)", "type": "monetary", "region": "us"},
        {"date": "2024-09-18", "label": "Fed first cut 50bp (pivot)", "type": "monetary", "region": "us"},
        {"date": "2025-02-01", "label": "Canada/Mexico/China tariff hike", "type": "trade", "region": "us"},
        {"date": "2025-03-12", "label": "Miran confirmed CEA chair (Fed-rollback architect)", "type": "fed_pressure", "region": "us"},
        {"date": "2025-04-02", "label": "Reciprocal tariffs announced (Liberation Day)", "type": "trade", "region": "us"},
        {"date": "2025-04-09", "label": "Reciprocal tariffs suspended (TACO origin)", "type": "trade", "region": "us"},
        {"date": "2025-05-12", "label": "US-China Geneva truce", "type": "trade", "region": "us"},
        {"date": "2025-08-07", "label": "Trump nominates Miran to Fed Board (replacing Kugler)", "type": "fed_pressure", "region": "us"},
        {"date": "2025-09-16", "label": "Miran confirmed to Fed Board — independence concern", "type": "fed_pressure", "region": "us"},
        {"date": "2025-09-17", "label": "Fed cut to 4.00-4.25%", "type": "monetary", "region": "us"},
        # A股/中国宏观语境事件（region "cn"）——全球语境披露，非上图美国序列。
        {"date": "2025-10-23", "label": "二十届四中全会闭幕：「十五五」规划建议获通过", "type": "political", "region": "cn"},
        {"date": "2026-08-19", "label": "A股暴跌：沪指 -2.4% 失守 3900，创业板 -6.26%", "type": "crisis", "region": "cn"},
        {"date": "2026-08-19", "label": "宇树科技上市首日 +460%", "type": "ipo", "region": "cn"},
    ]

    # Market risk stats from the equal-weight monthly returns (display-only).
    from aionis.eval.portfolio_risk import (
        risk_summary_to_jsonable,
    )
    from aionis.eval.portfolio_risk import (
        summarize as risk_summarize,
    )
    _ew_returns = [m["ret"] for m in market_series if isinstance(m.get("ret"), int | float)]
    risk_json = (
        risk_summary_to_jsonable(risk_summarize(_ew_returns, periods_per_year=12))
        if len(_ew_returns) >= 12
        else None
    )

    payload = {
        "methodology": (
            "Market context since 2016. The structural axis is the President "
            "(tariffs/fiscal) ↔ Federal Reserve (rates/independence) tug-of-war: "
            "the Fed hike/cut cycle drives the dollar and all markets; presidential "
            "tariffs and Fed-independence interference (e.g. Miran's 2025 Fed Board "
            "appointment) are policy shocks. VIX = monthly mean of FRED VIXCLS "
            "(permissive, US-gov public domain). US index = equal-weight cross-"
            "sectional mean of monthly returns across the Track B panel (~566 S&P "
            "500 PIT constituents), rebased to 100 at 2016-02. Events are publicly "
            "verifiable milestones on the three structural levers (Fed cycle / "
            "trade / Fed-independence), not personal ceremonies. China-market "
            "milestones (region 'cn') enter the event table as global-context "
            "disclosure: they annotate the world around the US-only index chart, "
            "not the plotted series itself. Display-only."
        ),
        "start_label": "2016 → · President ↔ Fed",
        "vix_series": vix_series,
        "market_series": market_series,
        "risk": risk_json,
        "events": events,
        "n_months": len(market_series),
        "date_range": [market_series[0]["month"], market_series[-1]["month"]] if market_series else [],
    }
    (WEB / "market_context.json").write_text(json.dumps(_stamp(payload), indent=2, default=str))


def _alfred_latest_series(path: Path) -> pd.DataFrame:
    """Latest-vintage (fully revised) series from an ALFRED json → DataFrame[date, value].

    For each observation date, keeps the row with the MAX ``realtime_start`` (the
    most-recently-published revision = the current public value). Robust across
    vintage styles: works whether ``realtime_end`` is ``'9999-12-31'`` (CPI/PAYEMS)
    or a dated cutoff (DFF). DISPLAY ONLY — revised series, NOT PIT-as-of.
    """
    d = json.loads(path.read_text(encoding="utf-8"))
    rows = [
        {"date": pd.Timestamp(o["date"]), "rts": str(o.get("realtime_start", "")), "value": float(o["value"])}
        for o in d.get("observations", [])
        if o.get("value") not in (".", "", None)
    ]
    if not rows:
        return pd.DataFrame(columns=["date", "value"]).set_index("date")
    df = pd.DataFrame(rows).sort_values(["date", "rts"]).drop_duplicates("date", keep="last")
    return df[["date", "value"]].set_index("date").sort_index()


def _monthly_points(s: pd.Series, ndigits: int = 2) -> list[dict]:
    """Serialize a date-indexed monthly Series → ``[{month, value}]`` (NaN dropped).

    Used by ``export_macro_drivers`` for every series so the dataKey="month"/"value"
    shape is uniform across the macro sub-panel charts.
    """
    return [
        {"month": d.strftime("%Y-%m"), "value": round(float(v), ndigits)}
        for d, v in s.dropna().items()
    ]


def export_macro_drivers() -> None:
    """Macro-driver sub-panel: the objective functions of the President↔Fed game.

    CPI YoY (price-stability mandate), nonfarm-payrolls YoY (max-employment
    mandate), and the Fed funds rate (DFF monthly mean — the policy lever).
    Source = ALFRED latest-vintage (fully revised) series. DISPLAY ONLY: the
    revised public values for context, NOT the PIT-as-of vintages the research
    pipeline uses — explicitly labeled so in the methodology.
    """
    cache = _MACRO_CACHE
    series: dict[str, list] = {}
    # Retain monthly Series for the derived real_rate computation below.
    cpi_yoy_s: pd.Series | None = None
    dff_m_s: pd.Series | None = None

    cpi_path = cache / "alfred_CPIAUCSL.json"
    if cpi_path.exists():
        cpi = _alfred_latest_series(cpi_path)
        cpi = cpi[cpi.index >= "2016-01-01"]
        if len(cpi) > 12:
            cpi_yoy_s = (cpi["value"] / cpi["value"].shift(12) - 1) * 100
            series["cpi_yoy"] = _monthly_points(cpi_yoy_s)

    payems_path = cache / "alfred_PAYEMS.json"
    if payems_path.exists():
        pay = _alfred_latest_series(payems_path)
        pay = pay[pay.index >= "2016-01-01"]
        if len(pay) > 12:
            pay_yoy = (pay["value"] / pay["value"].shift(12) - 1) * 100
            series["payems_yoy"] = _monthly_points(pay_yoy)

    dff_path = cache / "alfred_DFF.json"
    if dff_path.exists():
        dff = _alfred_latest_series(dff_path)  # daily
        dff = dff[dff.index >= "2016-01-01"]
        if not dff.empty:
            dff_m_s = dff["value"].resample("MS").mean()  # monthly mean of the daily effective rate
            series["fedfunds"] = _monthly_points(dff_m_s)

    # --- Display-only additions (no research-pipeline owner; see macro_display) ---
    # Trade-weighted dollar (policy → dollar → market transmission channel).
    # Daily series → monthly mean.
    dxy_path = cache / "alfred_DTWEXBGS.json"
    if dxy_path.exists():
        dxy = _alfred_latest_series(dxy_path)
        dxy = dxy[dxy.index >= "2016-01-01"]
        if not dxy.empty:
            series["dxy"] = _monthly_points(dxy["value"].resample("MS").mean())

    # 10Y−2Y Treasury spread (yield-curve recession watch). Daily → monthly mean.
    t10y2y_path = cache / "alfred_T10Y2Y.json"
    if t10y2y_path.exists():
        spr = _alfred_latest_series(t10y2y_path)
        spr = spr[spr.index >= "2016-01-01"]
        if not spr.empty:
            series["t10y2y"] = _monthly_points(spr["value"].resample("MS").mean())

    # Unemployment rate (max-employment mandate STOCK, vs PAYEMS flow). Monthly.
    unrate_path = cache / "alfred_UNRATE.json"
    if unrate_path.exists():
        un = _alfred_latest_series(unrate_path)
        un = un[un.index >= "2016-01-01"]
        if not un.empty:
            series["unrate"] = _monthly_points(un["value"])

    # Real policy rate = Fed funds − CPI YoY (the true stance). Both %, month-aligned.
    if dff_m_s is not None and cpi_yoy_s is not None:
        real = (dff_m_s - cpi_yoy_s).dropna()
        if not real.empty:
            series["real_rate"] = _monthly_points(real)

    if not series:
        # All ALFRED caches absent (fresh CI checkout / worktree without the
        # gitignored caches): preserve the tracked JSON — mirroring the
        # cot/form4/ipo 'retain last-committed value' convention. Writing the
        # awaiting_fetch placeholder here would clobber the committed live
        # panel (7 series) and silently hide the /regime cards.
        print(
            "[export-terminal] SKIP macro_drivers: no data/cache/alfred_*.json "
            "present (tracked JSON retains last-committed value)",
            flush=True,
        )
        return
    missing = _MACRO_REQUIRED_SERIES - set(series)
    if missing:
        # PARTIAL cache set (e.g. alfred_DFF.json absent because the DFF
        # vintage fetch failed silently on the runner): shipping an "ok"
        # panel missing consumer-required series silently hides /regime
        # cards — refresh run 33818402659 died at the contract gate exactly
        # there. Retain the last-committed complete panel (per-panel
        # graceful degradation); the fresh series land on a run where the
        # fetch succeeds.
        print(
            "[export-terminal] SKIP macro_drivers: ALFRED cache set "
            f"incomplete, missing consumer-required series {sorted(missing)} "
            "(tracked JSON retains last-committed value)",
            flush=True,
        )
        return

    payload = {
        "status": "ok" if series else "awaiting_fetch",
        "series": series,
        "methodology": (
            "Macro drivers (display-only context). Latest-vintage (fully revised) "
            "ALFRED series — the standard public revised values, NOT the PIT-as-of "
            "vintages used in the research pipeline. CPI YoY = headline inflation "
            "(price-stability mandate); PAYEMS YoY = nonfarm payrolls growth "
            "(max-employment mandate flow); Fed funds = DFF monthly mean (policy "
            "lever); UNRATE = unemployment (max-employment mandate stock); DXY = "
            "trade-weighted dollar index (policy→dollar→market channel); T10Y2Y = "
            "10Y−2Y Treasury spread (yield-curve recession watch); real_rate = "
            "Fed funds − CPI YoY (the true policy stance). Visualizes the objective "
            "functions of the President↔Fed game. NOT a research claim."
        ),
    }
    (WEB / "macro_drivers.json").write_text(json.dumps(_stamp(payload), indent=2))


def export_ledger_audit() -> None:
    """Export a curated audit timeline of runs/ledger.jsonl (READ-ONLY).

    This surfaces Aionis's defining identity — ``config_committed BEFORE
    result`` — as a chronological, browser-renderable timeline on /discipline.
    It extracts only the claim-bearing rows (config_committed, confirmatory:first,
    oos_result, exploratory verdicts) and their minimal display fields; it never
    mutates the ledger (the append-only audit log is sacred). Non-claim rows
    (pre-run mocks, transient annotations) are skipped to keep the display honest
    and focused.
    """
    rows = _read_ledger_rows()
    if not rows:
        return
    # Events that carry a claim or a frozen-config commitment. Everything else
    # (prereg_reframe, universe_crosscheck, data_ingest, mock trials) is
    # scaffolding — omitting it keeps the timeline focused on what was frozen
    # and what the verdict was, not the bookkeeping.
    CLAIM_EVENTS = {
        "config_committed",
        "confirmatory:first",
        "oos_result",
        "exploratory",
        "phase_b_freeze",
    }
    entries: list[dict] = []
    for i, row in rows:
        event = row.get("event", "")
        if event not in CLAIM_EVENTS:
            continue
        sig = row.get("config_sig") or ""
        # Verdict/result extraction across the three real ledger shapes:
        #   (a) confirmatory:first — flat row with nested combined_ic.mean +
        #       jt_gate.look1_verdict (e.g. the climax #49 headline claim).
        #   (b) oos_result — a nested `result` dict with verdict + ic_diff_hac.
        #   (c) exploratory — flat top-level mean_diff / no verdict (notes only).
        # The prior version only handled (b) and a flat combined_ic scalar, which
        # is why the climax row #49 rendered with an empty metric: its IC is a
        # nested dict, not a scalar. Covering (a) makes the headline claim audible.
        verdict = ""
        metric = ""
        result = row.get("result")
        if isinstance(result, dict):
            verdict = str(result.get("verdict", ""))[:160]
            diff = result.get("ic_diff_hac")
            if isinstance(diff, dict) and "mean" in diff:
                metric = f"IC_diff={diff['mean']:.4f} (p={diff.get('p', '?')})"
        else:
            cic = row.get("combined_ic")
            if isinstance(cic, dict) and "mean" in cic:
                p_hac = cic.get("p_hac")
                p_str = f"{p_hac:.3f}" if isinstance(p_hac, int | float) else "?"
                metric = f"combined_IC={cic['mean']:.4f} (p={p_str})"
                jt = row.get("jt_gate") or {}
                look1 = jt.get("look1_verdict")
                verdict = look1 or verdict
            elif isinstance(cic, int | float):
                metric = f"combined_IC={cic:.4f}"
            elif isinstance(row.get("mean_diff"), int | float):
                metric = f"mean_diff={row['mean_diff']:.4f}"
        h6 = row.get("H6_deterministic")
        entries.append(
            {
                "row": i,
                "ts": row.get("ts", "")[:10],
                "event": event,
                "phase": row.get("phase", ""),
                "config_sig_short": sig[:8] if sig else "",
                "verdict": verdict,
                "metric": metric,
                "h6": bool(h6) if isinstance(h6, bool) else None,
                "frozen_before_result": event == "config_committed",
            }
        )
    payload = {
        "entries": entries,
        "n_total_rows": len(rows),
        "n_claim_rows": len(entries),
        "identity_note": (
            "config_committed rows always precede their matching result row in "
            "this timeline — that ordering is the anti-leakage contract: the "
            "frozen config's sha256 is logged before any OOS metric is observed."
        ),
    }
    (WEB / "ledger_audit.json").write_text(json.dumps(_stamp(payload), indent=2, default=str))


_MACRO_CACHE = Path("data/cache")
# The /regime cards read ALL seven series (macro-stagflation-read → fedfunds,
# macro-mandate-tension → real_rate); a panel missing any of them silently
# hides cards — ship complete or not at all.
_MACRO_REQUIRED_SERIES = {
    "cpi_yoy", "dxy", "payems_yoy", "t10y2y", "unrate", "fedfunds", "real_rate",
}
