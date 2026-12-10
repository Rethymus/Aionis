"""EDGAR filings panels (2026-12-09 monolith split, move-only).

H cluster (design 2.1): stock_universe, form13f, form13f_stars, form8k,
form_ipo, form_d, form_def14a, def14a_persons, filing_stream, filers13f
(the per-stock universe view over the frozen OOS scores lives here too --
it reads the same EDGAR metadata caches). Panels import the shared kernel
from export.common; cross-panel data flows through committed JSON only.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from export.common import (
    WEB,
    _committed_json,
    _dh_read,
    _load_long_panel,
    _load_ticker_metadata,
    _skip_retain,
    _stamp,
)

_FORM_IPO_PARQUET = Path("data/cache/form_ipo_aggregate.parquet")


# --- stock universe (per-stock view over the frozen OOS scores) ---------------


def export_stock_universe() -> None:
    """Per-stock aggregates over the frozen confirmatory OOS scores (display-only).

    One row per ticker in each region's latest OOS month: latest score,
    Platt-calibrated prob_up (same contract as export_picks), rank within the
    region, rank change vs the previous month, trailing-12m score series
    (aligned on a shared month grid with nulls for the other region's calendar),
    and corroboration counts joined from the smart-money / insider / retail
    panels. Powers /stock/[ticker] drill-down pages. Recomputing from newer
    data is forbidden (rerun-to-significance): the panel is a frozen-readout
    view, refreshed only when the underlying research surface legitimately
    advances (new frozen phase or E3 forward-live).
    """
    from aionis.eval.score_calibration import calibrate_latest_month

    df = pd.read_parquet("runs/track_c_confirmatory_oos_scores.parquet")
    df["date"] = pd.to_datetime(df["date"])
    meta = _load_ticker_metadata()

    us_panel = _load_long_panel("data/cache/track_b_panel.parquet")
    cn_panel = _load_long_panel("data/cache/cn_price_panel.parquet")
    calibration = calibrate_latest_month(df, us_panel, cn_panel)

    prob_lookup: dict[tuple[str, str], float] = {}
    region_latest: dict[str, pd.Timestamp] = {}
    for r, payload in calibration["regions"].items():
        if "latest" not in payload:
            continue
        region_latest[r] = pd.Timestamp(payload["latest_date"])
        for _, row in payload["latest"].iterrows():
            prob_lookup[(r, row["ticker"])] = float(row["prob_up"])

    # Shared month grid: union of each region's trailing 12 OOS months.
    month_grid: list[str] = []
    region_months: dict[str, list[pd.Timestamp]] = {}
    for r in region_latest:
        rdates = sorted(d for d in df[df["region"] == r]["date"].unique())
        region_months[r] = rdates[-12:]
    for rdates in region_months.values():
        for d in rdates:
            label = pd.Timestamp(d).strftime("%Y-%m")
            if label not in month_grid:
                month_grid.append(label)
    month_grid.sort()

    # Corroboration joins (same committed panels /confirmation renders).
    sm = _dh_read("smart_money.json") or {}
    f4 = _dh_read("form4.json") or {}
    rd = _dh_read("reddit.json") or {}
    sm_by_ticker: dict[str, list[dict]] = {}
    for f in sm.get("recent_filings", []):
        t = f.get("ticker")
        if t:
            sm_by_ticker.setdefault(t, []).append(f)
    f4_by_ticker: dict[str, list[dict]] = {}
    for f in f4.get("recent", []):
        t = f.get("ticker")
        if t:
            f4_by_ticker.setdefault(t, []).append(f)
    rd_by_ticker: dict[str, dict] = {}
    for rk in rd.get("picks", []):
        rd_by_ticker[rk["ticker"]] = rk
    # Round 205: PTR corroboration pre-aggregation — the stock pages were
    # loading the ENTIRE ~1MB politician_trades_tx stream client-side to show
    # 8 rows + a count. Join per-ticker aggregates here instead (same
    # committed-panel join pattern as smart_money/form4 above), so the stock
    # chunk can drop the dedicated PTR module entirely.
    ptx = _dh_read("politician_trades_tx.json") or {}
    ptx_by_ticker: dict[str, list[dict]] = {}
    for f in ptx.get("transactions", []):
        t = f.get("ticker")
        if t:
            ptx_by_ticker.setdefault(t, []).append(f)

    meta_idx = {}
    if not meta.empty:
        meta_idx = {
            str(row["ticker"]): (row["name"], row["sector"])
            for _, row in meta.iterrows()
        }

    stocks: list[dict] = []
    for r, latest in region_latest.items():
        r_df = df[(df["region"] == r) & (df["date"] == latest)].copy()
        if r_df.empty:
            continue
        r_df["rank"] = r_df["score"].rank(ascending=False, method="first").astype(int)
        prev_idx = sorted(df[df["region"] == r]["date"].unique()).index(latest) - 1
        prev_rank = {}
        if prev_idx >= 0:
            prev_date = sorted(df[df["region"] == r]["date"].unique())[prev_idx]
            # Region-scoped: US/CN month-ends coincide often — an unscoped date
            # filter ranks a mixed-region frame (bug found via TROW rank_change
            # 829 > n_region 492).
            prev_df = df[(df["region"] == r) & (df["date"] == prev_date)].copy()
            prev_df["r"] = prev_df["score"].rank(ascending=False, method="first").astype(int)
            prev_rank = dict(zip(prev_df["ticker"], prev_df["r"], strict=True))
        # Trailing scores aligned to the shared month grid (null = month not in
        # this region's calendar / ticker absent that month).
        hist = df[(df["region"] == r) & (df["date"].isin(region_months[r]))]
        hist_map = {
            (t, pd.Timestamp(d).strftime("%Y-%m")): float(s)
            for t, d, s in zip(hist["ticker"], hist["date"], hist["score"], strict=True)
        }
        n_region = len(r_df)
        for _, row in r_df.iterrows():
            t = str(row["ticker"])
            name, sector = meta_idx.get(t, ("", ""))
            sm_hits = sm_by_ticker.get(t, [])
            f4_hits = f4_by_ticker.get(t, [])
            rd_hit = rd_by_ticker.get(t)
            ptx_hits = ptx_by_ticker.get(t, [])
            prev = prev_rank.get(t)
            stocks.append({
                "ticker": t,
                "region": r,
                "name": name,
                "sector": sector,
                "score": round(float(row["score"]), 3),
                "prob_up": round(prob_lookup.get((r, t), 0.5), 3),
                "rank": int(row["rank"]),
                "n_region": n_region,
                "rank_change": (int(prev) - int(row["rank"])) if prev is not None else None,
                "scores": [
                    round(hist_map[(t, m)], 3) if (t, m) in hist_map else None
                    for m in month_grid
                ],
                "smart_money_n": len(sm_hits) or None,
                "smart_money_latest": sm_hits[0]["date"] if sm_hits else None,
                "form4_n": len(f4_hits) or None,
                "form4_latest": f4_hits[0]["date"] if f4_hits else None,
                "reddit_mentions": int(rd_hit["mentions"]) if rd_hit else None,
                "politician_n": len(ptx_hits) or None,
                "politician_latest": (
                    ptx_hits[0].get("transaction_date") if ptx_hits else None
                ),
                # Newest-first sample (≤8) with exactly the fields the stock
                # card renders — the full stream stays on /congress.
                "politician_sample": [
                    {
                        "member": f.get("member"),
                        "party": f.get("party"),
                        "direction": f.get("direction"),
                        "amount_range": f.get("amount_range"),
                        "transaction_date": f.get("transaction_date"),
                        "days_late": f.get("days_late"),
                        "doc_url": f.get("doc_url"),
                    }
                    for f in ptx_hits[:8]
                ] or None,
            })
    stocks.sort(key=lambda s: (s["region"], -s["score"]))
    if not stocks:
        committed_su = _committed_json("stock_universe.json")
        if committed_su and committed_su.get("stocks"):
            # Degenerate calibration (price-panel caches absent locally) wrote
            # n_stocks=0 on 2026-08-22 and cost a restore — retain the frozen
            # universe instead (it only legitimately advances with a new
            # frozen phase / E3, never from cache availability).
            _skip_retain("stock_universe", "empty universe (calibration degenerate)")
            return
    payload = {
        "status": "ok",
        "as_of": {r: pd.Timestamp(d).strftime("%Y-%m-%d") for r, d in region_latest.items()},
        "n_stocks": len(stocks),
        "months": month_grid,
        # PTR panel year the corroboration sample derives from (round 205) —
        # carried here so stock pages never load the PTR stream for one int.
        "politician_year": ptx.get("year") if ptx.get("status") == "ok" else None,
        "stocks": stocks,
        "methodology": (
            "Per-stock view assembled from the frozen confirmatory OOS scores "
            "(ledger #49 lineage) — display-only. score / prob_up / rank are the "
            "frozen model readout for each region's latest OOS month (US and CN "
            "PIT calendars differ; see as_of per region). prob_up = "
            "Platt-calibrated P(forward month up) on realized OOS history — NOT "
            "investment advice; the research verdict is NULL (combined rank-IC "
            "−0.0088), so probabilities cluster near the base rate. The "
            "trailing series is the model's own monthly cross-sectional score "
            "for this ticker. Corroboration counts join the smart-money (13D), "
            "insider (Form 4), retail (Reddit) and politician-PTR panels by "
            "ticker (PTR as a ≤8-row newest sample + count, round 205 — the "
            "full stream stays on /congress). This panel "
            "must NOT be recomputed from newer data (rerun-to-significance): it "
            "advances only with a new frozen phase or E3 forward-live."
        ),
    }
    # Compact separators: 1,421 per-stock rows with trailing series would be
    # ~1MB pretty-printed; compact keeps the dedicated stock-page chunk lean.
    (WEB / "stock_universe.json").write_text(
        json.dumps(_stamp(payload), separators=(",", ":"), allow_nan=False)
    )


def export_form13f() -> None:
    """SEC 13F-HR star-manager quarterly holdings (display-only, exploratory).

    Reads ``data/cache/form13f_aggregate.parquet`` (gitignored; produced by
    ``scripts/form13f_fetch.py`` — the verified celebrity-manager registry ×
    the 2 most
    recent distinct report quarters). Public domain (17 U.S.C. §105);
    filing-date PIT; quarterly cadence; ``value`` as filed in the EDGAR 2014+
    XML (whole USD). Issuer→ticker links are EXACT normalized-name matches
    (case/punctuation/apostrophes/legal suffixes — see
    ``aionis.ingest.form13f.normalize_issuer_name``) against two offline
    sources: the terminal's committed US stock universe, then the SEC
    ``company_tickers.json`` snapshot cached by ``aionis.ingest.cik_resolver``
    (multi-CIK ambiguous names dropped — no fuzzy guessing). As-filed
    abbreviations ("BANK OF AMER CORP") and truncated 20-char legacy names
    stay unmatched and render as plain text (honest partial coverage).
    ``category`` (value/growth/activist/macro/quant/china_background/other) is
    editorial curation written in the fetch registry — NOT a SEC data-source
    field (disclosed in the methodology string).
    """
    from aionis.ingest.form13f import (
        build_issuer_ticker_map,
        compute_changes,
        normalize_issuer_name,
    )

    fp = Path("data/cache/form13f_aggregate.parquet")
    if not fp.exists():
        # CI fresh checkout / fetch failed: preserve the tracked JSON, don't
        # overwrite real data with an empty awaiting payload.
        print(
            "[export-terminal] SKIP form13f: data/cache/form13f_aggregate.parquet "
            "not present (tracked JSON retains last-committed value)",
            flush=True,
        )
        return

    df = pd.read_parquet(fp)

    # CUSIP→ticker is not available from EDGAR; link by normalized issuer NAME
    # instead. Layer 1 — the committed US stock universe (smallest ticker wins
    # a share-class collision, e.g. GOOG vs GOOGL — disclosed limitation).
    su = _dh_read("stock_universe.json") or {}
    name_to_ticker: dict[str, str] = {}
    for s in su.get("stocks", []):
        if s.get("region") != "us" or not s.get("name"):
            continue
        key = normalize_issuer_name(s["name"])
        if not key:
            continue
        if key not in name_to_ticker or str(s["ticker"]) < name_to_ticker[key]:
            name_to_ticker[key] = str(s["ticker"])

    # Layer 2 — the SEC company_tickers snapshot (current, NOT as-of-filing;
    # a display label + stock-page link only, never a research input). Names
    # claimed by 2+ CIKs are dropped as ambiguous by build_issuer_ticker_map.
    raw_fp = Path("data/cache/cik_resolver_raw.json")
    if raw_fp.exists():
        try:
            snap = json.loads(raw_fp.read_text(encoding="utf-8"))
            edgar_map = build_issuer_ticker_map(
                [
                    (str(v["title"]), int(v["cik_str"]), str(v["ticker"]))
                    for v in snap.values()
                    if isinstance(v, dict) and v.get("ticker") and v.get("title")
                ]
            )
        except (json.JSONDecodeError, AttributeError, ValueError):
            edgar_map = {}
    else:
        edgar_map = {}

    def _ticker_for(issuer: str) -> str | None:
        key = normalize_issuer_name(issuer)
        return name_to_ticker.get(key) or edgar_map.get(key)

    manager_payloads: list[dict] = []
    for cik, sub in df.groupby("cik"):
        quarters = sorted(sub["quarter"].unique(), reverse=True)
        cur_lines = sub[sub["quarter"] == quarters[0]]
        # One issuer may span several as-filed lines (multiple otherManager
        # tranches); merge same-(cusip, option) lines into one position so
        # top10 / n_positions count POSITIONS, not tranche rows. Keyed on
        # CUSIP+option (NOT title_class): the same CUSIP is the same security,
        # and filers' class-label strings drift across quarters.
        cur = (
            cur_lines.groupby(["cusip", "option_type"], as_index=False)
            .agg(
                issuer=("issuer", "first"),
                title_class=("title_class", "first"),
                value_usd=("value_usd", "sum"),
                shares=("shares", "sum"),
            )
        )
        prev = sub[sub["quarter"] == quarters[1]] if len(quarters) > 1 else pd.DataFrame()
        total_value = float(cur["value_usd"].sum())
        # Up to 50 positions (the whole book for most 13F filers) — the
        # reference-alignment visible-book granularity; concentration math and
        # the /stock holders reverse-lookup both consume the same list.
        positions = []
        for _, r in cur.nlargest(50, "value_usd").iterrows():
            positions.append({
                "issuer": str(r["issuer"]),
                "cusip": str(r["cusip"]),
                "title": str(r.get("title_class", "")),
                "option": str(r.get("option_type", "")),
                "value": round(float(r["value_usd"]), 0),
                "shares": round(float(r["shares"]), 0),
                "pct": round(float(r["value_usd"]) / total_value * 100.0, 2) if total_value else 0.0,
                "ticker": _ticker_for(str(r["issuer"])),
            })
        changes = []
        for ch in compute_changes(prev, cur)[:20]:
            changes.append({
                "issuer": ch["issuer"],
                "cusip": ch["cusip"],
                "title": ch["title"],
                "option": ch["option"],
                "direction": ch["direction"],
                "delta_pct": ch["delta_pct"],
                # Whole-USD value delta (cur − prev, both sides kept by the
                # frame diff): full position value for new/exited, plain
                # difference for increased/reduced (sign may oppose delta_pct
                # on price drift).
                "delta_value": round(float(ch["delta_value"]), 0),
                "ticker": _ticker_for(ch["issuer"]),
            })
        manager_payloads.append({
            "cik": f"{int(cik):010d}",
            "name": str(sub["manager_name"].iloc[0]),
            "zh_name": (
                zh if (zh := sub["zh_name"].iloc[0]) is not None and str(zh) != "nan" else None
            ) if "zh_name" in sub else None,
            "category": (
                str(cat) if pd.notna(cat := sub["category"].iloc[0]) else "other"
            ) if "category" in sub else "other",
            "quarter": str(quarters[0]),
            "filed": str(cur_lines["filing_date"].max()),
            "n_positions": int(len(cur)),
            "total_value": round(total_value, 0),
            "positions": positions,
            "changes": changes,
        })

    # Biggest portfolio first (display ordering; deterministic on ties).
    manager_payloads.sort(key=lambda m: (-m["total_value"], m["cik"]))
    n_linked = sum(
        1
        for m in manager_payloads
        for h in m["positions"]
        if h["ticker"]
    )
    n_top = sum(len(m["positions"]) for m in manager_payloads)
    cat_counts: dict[str, int] = {}
    for m in manager_payloads:
        cat_counts[m["category"]] = cat_counts.get(m["category"], 0) + 1
    payload = {
        "status": "ok",
        "as_of": str(df["quarter"].max()),
        "managers": manager_payloads,
        "ticker_coverage": f"{n_linked}/{n_top}",
        "category_counts": cat_counts,
        "methodology": (
            "SEC Form 13F-HR quarterly institutional holdings — the legally "
            "mandated public report (public domain, 17 U.S.C. §105) every "
            "institutional manager with >=US$100M discretion must file within "
            "45 days of quarter-end. Panel shows a bounded curated subset of "
            "star managers (CIKs verified against EDGAR submissions JSON; "
            "registry re-verified on each admission, latest 2026-08-28; "
            "candidates not verifiable as actively filing — e.g. "
            "Scion, Greenlight, Omega Advisors, Pabrai — were honestly "
            "dropped), latest quarter top-10 holdings plus "
            "quarter-over-quarter frame diff (new/increased/reduced/exited on "
            "share counts, with a whole-USD value delta = current − prior "
            "quarter as-filed value; full position value on new/exited, and "
            "on increased/reduced the value sign may oppose the share move — "
            "price drift). Values are as filed in the EDGAR 2014+ "
            "information-table XML (whole USD — the 'expressed in thousands' "
            "note is the legacy HTML rendering); same-(CUSIP, class, option) "
            "tranches merged into one position; shares as filed (SH lines; "
            "option lines flagged PUT/CALL). Filing-date point-in-time; "
            "amendments supersede (latest filing per report quarter wins). "
            "Issuer→ticker links are exact normalized-name matches "
            "(case/punctuation/apostrophes/legal suffixes) against the "
            "terminal's US stock universe and the SEC company_tickers "
            "snapshot (current, not as-of-filing; ambiguous multi-entity "
            "names dropped) — EDGAR infotables carry CUSIPs, not tickers, "
            "and as-filed abbreviations stay unmatched plain text. The "
            "value/growth/activist/macro/quant/china_background/other "
            "category tags are HUMAN-CURATED editorial metadata written in "
            "the fetch registry — they do NOT exist in any SEC data source. "
            "Display-only, not a research claim; NOT part of any OOS "
            "pipeline."
        ),
    }
    (WEB / "form13f.json").write_text(json.dumps(_stamp(payload), indent=2, default=str))
    print(
        f"[export-terminal] form13f: {len(manager_payloads)} managers, "
        f"as_of {payload['as_of']}, ticker link coverage {payload['ticker_coverage']}",
        flush=True,
    )


def export_form13f_stars() -> None:
    """Home-page star-investors DIGEST — top managers by book value.

    The full form13f panel is a dedicated heavy module (~650KB, loaded only by
    /institutions + /manager). The home 明星投资人 card needs six rows and a
    count, so this digest derives them from the COMMITTED form13f.json at
    export time (idempotent, zero network, zero parquet deps) — the landing
    page never pays for the full book. Fields mirror the panel verbatim; the
    count is the full manager roster so the card's header stays honest.
    """
    panel = _dh_read("form13f.json")
    if not panel or panel.get("status") != "ok" or not panel.get("managers"):
        print("[export-terminal] SKIP form13f_stars: form13f.json absent/empty", flush=True)
        return
    stars = []
    for m in sorted(panel["managers"], key=lambda x: -(x.get("total_value") or 0))[:8]:
        top = m.get("positions") or []
        stars.append(
            {
                "cik": m["cik"],
                "name": m["name"],
                "zh_name": m.get("zh_name"),
                "quarter": m.get("quarter"),
                "total_value": m.get("total_value"),
                "top_issuer": top[0].get("issuer") if top else None,
                "top_ticker": top[0].get("ticker") if top else None,
            }
        )
    payload = {
        "status": "ok",
        "as_of": panel.get("as_of"),
        "n_managers": len(panel["managers"]),
        "stars": stars,
        "methodology": "Top-manager digest for the home star-investors card — "
        "derived from the committed form13f panel (same SEC EDGAR public-domain "
        "13F-HR parses) at export time: top 8 by total book value, fields "
        "verbatim, count = the full curated roster. Display-only digest, not a "
        "separate data source; NOT part of any OOS pipeline.",
    }
    (WEB / "form13f-stars.json").write_text(json.dumps(_stamp(payload), default=str))
    print(f"[export-terminal] form13f_stars: top {len(stars)} of {payload['n_managers']}", flush=True)


def export_form8k() -> None:
    """SEC Form 8-K material-event stream (display-only, exploratory).

    Reads ``data/cache/form8k_aggregate.parquet`` (gitignored; produced by
    ``scripts/form8k_fetch.py`` — 25 large-cap issuers, fixed window from
    2026-05-01). Events carry the legally mandated 8-K item list
    (regex-extracted from the primary document, entity-spellings normalized)
    and ONE category via a rare-material-first precedence table. Docs the
    classifier cannot read are counted as ``unclassified`` — never guessed.
    """
    fp = Path("data/cache/form8k_aggregate.parquet")
    if not fp.exists():
        print(
            "[export-terminal] SKIP form8k: data/cache/form8k_aggregate.parquet "
            "not present (tracked JSON retains last-committed value)",
            flush=True,
        )
        return

    df = pd.read_parquet(fp)
    by_cat: dict[str, int] = df["category"].value_counts().to_dict()
    events = []
    # Bounded 50-issuer universe (~2.6k events/yr worst case); the cap is a
    # long-term growth guard, NOT a display slice — by_category/unclassified
    # count the full frame, so a cap hit desyncs counts vs the visible list
    # and the contract test (len(events) == total) fails LOUDLY rather than
    # silently truncating. It fired 2026-11-03..05 at 300 (frame hit 312);
    # maintainer action = raise the bound (600, ~6 months headroom), never
    # silently truncate.
    for _, r in df.head(600).iterrows():
        events.append({
            "ticker": str(r["ticker"]),
            "company": str(r["company"]),
            "filing_date": str(r["filing_date"]),
            "form": str(r["form"]),
            "items": [i for i in str(r["items"]).split(",") if i],
            "category": str(r["category"]),
            "doc_url": str(r["doc_url"]),
        })
    payload = {
        "status": "ok",
        "as_of": str(df["filing_date"].max()),
        "window": {"start": str(df["filing_date"].min()), "end": str(df["filing_date"].max())},
        "issuers": int(df["ticker"].nunique()),
        "total": int(len(df)),
        "unclassified": int(by_cat.get("unclassified", 0)),
        "by_category": {k: int(v) for k, v in sorted(by_cat.items())},
        "events": events,
        "methodology": (
            "SEC Form 8-K current reports — the legally mandated material-event "
            "disclosure (public domain, 17 U.S.C. §105), due within 4 business "
            "days of the event. Panel streams a bounded 50 large-cap issuer "
            "set (5 mega-cap seed + v2 20 + v3 25 across financials, payments, "
            "healthcare, staples, energy, industrials, tech/comm — breadth "
            "expansions 2026-08-22; still bounded, NOT full market; XOM "
            "carries both its pre-succession CIK and the 2026-07-01 8-K12B "
            "successor entity) "
            "since "
            "2026-05-01; each row links the EDGAR primary document. Items are "
            "regex-extracted from the primary doc (nbsp/thin-space entities "
            "normalized) and mapped to ONE category by a rare-material-first "
            "precedence (delisting > merger completion > control change > "
            "non-reliance > officer changes > ... > exhibits); the full item "
            "list is preserved per row. Documents whose items cannot be "
            "extracted are counted as unclassified — never guessed. "
            "Filing-date point-in-time; 8-K/A amendments are new accessions "
            "(immutable). Display-only, not a research claim; NOT part of "
            "any OOS pipeline."
        ),
    }
    (WEB / "form8k.json").write_text(json.dumps(_stamp(payload), indent=2, default=str))
    print(
        f"[export-terminal] form8k: {payload['total']} events, "
        f"as_of {payload['as_of']}, unclassified {payload['unclassified']}",
        flush=True,
    )


def export_form_ipo() -> None:
    """US IPO registration/pricing stream — EDGAR S-1 family + 424B4 (display-only).

    Reads ``data/cache/form_ipo_aggregate.parquet`` (gitignored; produced by
    ``scripts/form_ipo_fetch.py`` — whole-market EFTS form-level queries over a
    fixed ~120-day window). Status is derived from the immutable form type:
    S-1/S-1/A = ``filed`` (registration on file), 424B4 = ``priced`` (statutory
    final prospectus = pricing complete).

    Offer price comes from the BOUNDED second stage
    (``data/cache/form_ipo_price_parsed.json``, produced by
    ``scripts/form_ipo_price_parse.py`` — cover-page parse of the NEWEST ≤80
    priced 424B4 filings only). The cache may be absent or partial: every row
    then carries ``offer_price: null``, never a guess. Only exact-tier parses
    become values (draft/range wording and no-match stay honest nulls — see
    ``aionis.ingest.form_ipo_price``); this exporter re-validates every value
    into a sane envelope before it ships.
    """
    fp = _FORM_IPO_PARQUET
    if not fp.exists():
        print(
            "[export-terminal] SKIP form_ipo: data/cache/form_ipo_aggregate.parquet "
            "not present (tracked JSON retains last-committed value)",
            flush=True,
        )
        return

    from aionis.ingest.form_ipo_price import (
        load_cache_meta,
        load_price_cache,
        merge_offer_prices,
    )

    # On a fresh CI checkout the walk cache (form_ipo_price_cache.json) is
    # absent — the walker never ran here, so the requests ledger is empty and
    # the walk-derived offer prices are missing. The tracked ipo.json (with
    # its last-committed walk data) is more complete; skip rather than
    # overwrite with a degraded panel.
    if not load_cache_meta():
        print(
            "[export-terminal] SKIP form_ipo: walk cache absent on this "
            "machine (walker never ran; tracked JSON retains last-committed value)",
            flush=True,
        )
        return

    df = pd.read_parquet(fp)
    by_status = {
        k: int(v) for k, v in df["status"].value_counts().sort_index().items()
    }
    by_form = {k: int(v) for k, v in df["form"].value_counts().sort_index().items()}
    price_cache = load_price_cache()
    price_meta_src = load_cache_meta()

    filings = []
    # Full window export (every filing visible — the /ipo stream reads newest-
    # first with client-side paging); 1200 is a payload-size safety cap only.
    for _, r in df.head(1200).iterrows():
        filings.append({
            "company": str(r["company"]),
            "ticker": str(r["ticker"]),
            "filed_date": str(r["filed_date"]),
            "form": str(r["form"]),
            "status": str(r["status"]),
            "doc_url": str(r["doc_url"]),
        })
    merge_offer_prices(filings, price_cache)

    # Coverage math over the bounded target set (newest ≤80 priced 424B4) —
    # recomputed here from the SAME stable selection rule the walker uses so
    # the disclosed counts always reconcile with the visible rows.
    TARGET_CAP = 80
    n_priced = by_status.get("priced", 0)
    priced_newest = (
        df[df["status"] == "priced"]
        .sort_values("filed_date", ascending=False, kind="stable")
    )
    target_accs = priced_newest.head(TARGET_CAP)["accession"]
    conf = {"exact": 0, "low": 0, "none": 0}
    attempted = failed = 0
    errors: dict[str, int] = {}
    for acc in target_accs:
        e = price_cache.get(acc)
        if e is None:
            continue  # never walked yet (walk aborted before reaching this row)
        attempted += 1
        if e.get("ok") is False:
            failed += 1
            key = str(e.get("error") or "unknown").split(":")[0]
            errors[key] = errors.get(key, 0) + 1
        elif e.get("confidence") in conf:
            conf[e["confidence"]] += 1
    parsed_exact = sum(1 for f in filings if f.get("offer_price") is not None)
    coverage_pct = round(100.0 * parsed_exact / n_priced, 1) if n_priced else 0.0

    payload = {
        "status": "ok",
        "as_of": str(df["filed_date"].max()),
        "window": {"start": str(df["filed_date"].min()), "end": str(df["filed_date"].max())},
        "issuers": int(df["issuer_cik"].nunique()),
        "total": int(len(df)),
        "by_status": by_status,
        "by_form": by_form,
        # Rows carrying an exact-tier offer price (all other rows null).
        "offer_price_parsed": parsed_exact,
        "offer_price_meta": {
            "target_cap_docs": TARGET_CAP,
            "priced_filings": n_priced,
            "newest_targeted": min(n_priced, TARGET_CAP),
            "attempted": attempted,
            "fetch_failed": failed,
            "fetch_errors": errors,
            "confidence": conf,
            "coverage_pct_of_priced": coverage_pct,
            # Honest request ledger recorded by the bounded walk. When the
            # walker has never run on this machine (fresh CI checkout), the
            # meta is empty and the whole block is honestly null — the
            # tracked ipo.json retains its last-committed value instead.
            "requests": (
                {
                    "task_budget": price_meta_src.get("task_budget_requests", 170),
                    "cumulative_walk": price_meta_src.get("requests_cumulative", 0),
                    "walk_cap": price_meta_src.get("walk_cap_requests"),
                    "last_walk": price_meta_src.get("requests_this_walk", 0),
                }
                if price_meta_src
                else None
            ),
            "target_as_of": (
                # Newest TARGETED filed_date (the same stable selection as the
                # walker) — a DATE, not an accession.
                str(priced_newest.iloc[0]["filed_date"])
                if len(priced_newest) else None
            ),
        },
        "filings": filings,
        "methodology": (
            "US IPO registration/pricing stream — SEC EDGAR EFTS whole-market "
            "form-level queries (public domain, 17 U.S.C. §105), fixed ~120-day "
            "window, filed-date point-in-time, one row per accession (an S-1/A "
            "amendment is a new filing, never a silent overwrite). Status is "
            "derived from the immutable form type: S-1 / S-1/A = filed "
            "(registration statement on file); 424B4 = priced (the statutory "
            "final prospectus under Securities Act Rule 424(b)(4) is filed "
            "after pricing — its appearance marks a priced offering). Offer "
            "price is a BOUNDED second-stage extraction, not full coverage: "
            "only the newest ≤80 priced (424B4) filings are walked politely "
            "(≥2.1 s spacing, hard request budget disclosed in "
            "offer_price_meta.requests), their EDGAR index + primary document "
            "fetched, and the cover page regex-parsed with graded confidence — "
            "EXACT (single final printed price → exported), LOW (draft/range "
            "wording near the label → value withheld, counted, never guessed) "
            "and NO-MATCH; every unparsed row stays offer_price=null with its "
            "EDGAR index link. Share count, proceeds, and expected listing "
            "date are NOT extracted at any tier. Honest scope disclosures: "
            "(2) the 424B4 form-level catch includes priced follow-on "
            "offerings by already-listed issuers (e.g. S-3 shelf takedowns), "
            "not only first-day IPOs — this panel is the registration/pricing "
            "STREAM, not a curated IPO list; (3) no company-level state "
            "machine is applied (rows are filing-level). Ticker is parsed from "
            "the EDGAR display name where present; pre-symbol S-1 filers carry "
            "none (empty, never guessed). Counts are FILING counts, not "
            "company counts. Display-only, exploratory, not a research claim; "
            "NOT part of any OOS pipeline."
        ),
    }
    (WEB / "ipo.json").write_text(json.dumps(_stamp(payload), indent=2, default=str))
    print(
        f"[export-terminal] form_ipo: {payload['total']} filings "
        f"({payload['by_status']}), {payload['issuers']} issuers, "
        f"offer_price {parsed_exact}/{n_priced} priced ({coverage_pct}%), "
        f"as_of {payload['as_of']}",
        flush=True,
    )


def export_form_d() -> None:
    """US Form D exempt-offering stream — the primary-market (一级市场) panel.

    Reads ``data/cache/form_d_aggregate.parquet`` (gitignored; produced by
    ``scripts/form_d_fetch.py`` — whole-market EFTS form-level query,
    ``forms=D`` expands to D + D/A, fixed ~90-day window). Status from the
    immutable form type: D = ``new`` (a new exempt-offering notice),
    D/A = ``amendment`` (new accession). The offering amount / sold amount /
    industry live inside the filing's primary XML and are NOT parsed (honest
    v1 limit, disclosed — resolving one primary doc per filing would cost
    ~4,300 extra requests for the window). Filers are private companies by
    definition: ``ticker`` is almost always empty (honest, never guessed).
    """
    fp = Path("data/cache/form_d_aggregate.parquet")
    if not fp.exists():
        print(
            "[export-terminal] SKIP form_d: data/cache/form_d_aggregate.parquet "
            "not present (tracked JSON retains last-committed value)",
            flush=True,
        )
        return

    df = pd.read_parquet(fp)
    if df.empty:
        print(
            "[export-terminal] SKIP form_d: empty parquet (tracked JSON "
            "retains last-committed value)",
            flush=True,
        )
        return
    by_form = {k: int(v) for k, v in df["form"].value_counts().sort_index().items()}
    # ~145 notices/day → ~4,300/window; visible rows capped for payload size
    # (the stream reads newest-first with client-side paging).
    filings = []
    for _, r in df.head(600).iterrows():
        filings.append({
            "company": str(r["company"]),
            "ticker": str(r["ticker"]),
            "filed_date": str(r["filed_date"]),
            "form": str(r["form"]),
            "status": str(r["status"]),
            "doc_url": str(r["doc_url"]),
        })
    payload = {
        "status": "ok",
        "as_of": str(df["filed_date"].max()),
        "window": {"start": str(df["filed_date"].min()), "end": str(df["filed_date"].max())},
        "issuers": int(df["issuer_cik"].nunique()),
        "total": int(len(df)),
        "by_form": by_form,
        "filings": filings,
        "methodology": (
            "US Form D exempt-offering notices (一级市场) — SEC EDGAR EFTS "
            "whole-market form-level queries (public domain, 17 U.S.C. §105), "
            "fixed ~90-day window, filed-date point-in-time, one row per "
            "accession (a D/A amendment is a new filing, never a silent "
            "overwrite). forms=D expands to D + D/A (live-probed 2026-08-23; "
            "volume ~145 notices/day). Status from the immutable form type: "
            "D = new exempt-offering notice; D/A = amendment. Honest v1 "
            "limits, disclosed not papered over: (1) the offering amount, "
            "amount sold, industry, and related persons live INSIDE the "
            "filing's primary XML document and are not extracted here — each "
            "row links the filing's EDGAR index page, which lists every "
            "document; (2) Form D filers are typically private companies, so "
            "the ticker column is almost always empty (the EDGAR display "
            "name carries none) — honest, never guessed; (3) Form D covers "
            "Regulation D and other exemptions, including hedge-fund and "
            "fund notices — this panel is the exempt-offering STREAM, not a "
            "curated venture-round list; (4) EFTS serves at most 10,000 hits "
            "per query — the first 90-day probe (2026-08-23) hit the cap and "
            "received only the newest 41 days, so the fetch now queries a "
            "rolling 30-day window (~7,300 filings, under the cap) and the "
            "aggregate ACCUMULATES across runs (dedup by accession; the "
            "panel's window spans everything ever fetched). Visible rows "
            "capped at 600 newest for payload size (total/by_form count the "
            "full aggregate). Display-only, exploratory, NOT a research "
            "claim."
        ),
    }
    (WEB / "form_d.json").write_text(json.dumps(_stamp(payload), indent=2, default=str))
    print(
        f"[export-terminal] form_d: {payload['total']} filings "
        f"({payload['by_form']}), {payload['issuers']} issuers, "
        f"as_of {payload['as_of']}",
        flush=True,
    )


def export_form_def14a() -> None:
    """US DEF 14A proxy-statement stream — the governance panel on /executives.

    Reads ``data/cache/form_def14a_aggregate.parquet`` (gitignored; produced
    by ``scripts/def14a_fetch.py`` — whole-market EFTS form-level query,
    ``forms=DEF%2014A``; live probe 2026-08-23: 1,387 filings / 120-day
    window, all carrying form ``DEF 14A`` — proxy amendments are filed as
    DEFA14A, a separate root form out of v1 scope). Status from the immutable
    form type: DEF 14A = ``new``; DEF 14A/A = ``amendment`` (defense-in-depth
    arm — no such row exists today). The directors/executives, compensation,
    and ownership tables live INSIDE the proxy statement's primary HTML and
    are NOT parsed (honest v1 limit, disclosed — person-level parsing is
    deferred; resolving one primary document per filing would cost ~1,400
    extra requests for the window). Filers are public companies: ~75% of
    rows carry a ticker parsed from the EDGAR display name (honest, never
    guessed when absent)."""
    fp = Path("data/cache/form_def14a_aggregate.parquet")
    if not fp.exists():
        print(
            "[export-terminal] SKIP form_def14a: data/cache/form_def14a_aggregate.parquet "
            "not present (tracked JSON retains last-committed value)",
            flush=True,
        )
        return

    df = pd.read_parquet(fp)
    if df.empty:
        print(
            "[export-terminal] SKIP form_def14a: empty parquet (tracked JSON "
            "retains last-committed value)",
            flush=True,
        )
        return
    by_form = {k: int(v) for k, v in df["form"].value_counts().sort_index().items()}
    # ~12 filings/day off-season; visible rows capped for payload size (the
    # stream reads newest-first with client-side paging).
    filings = []
    for _, r in df.head(600).iterrows():
        filings.append({
            "company": str(r["company"]),
            "ticker": str(r["ticker"]),
            "filed_date": str(r["filed_date"]),
            "form": str(r["form"]),
            "status": str(r["status"]),
            "doc_url": str(r["doc_url"]),
        })
    payload = {
        "status": "ok",
        "as_of": str(df["filed_date"].max()),
        "window": {"start": str(df["filed_date"].min()), "end": str(df["filed_date"].max())},
        "issuers": int(df["issuer_cik"].nunique()),
        "total": int(len(df)),
        "by_form": by_form,
        "filings": filings,
        "methodology": (
            "US DEF 14A definitive proxy statements (代理委托书 — the "
            "board/executive governance stream) — SEC EDGAR EFTS whole-market "
            "form-level queries (public domain, 17 U.S.C. §105), fixed ~120-day "
            "window, filed-date point-in-time, one row per accession (an "
            "amendment would be a new filing, never a silent overwrite). "
            "forms=DEF%2014A (live-probed 2026-08-23: 1,387 filings, every "
            "row form DEF 14A; proxy amendments are in practice filed as "
            "DEFA14A additional materials — a separate root form outside this "
            "panel's scope, and the DEF 14A/A -> amendment arm is kept as "
            "defense-in-depth). Status from the immutable form type: "
            "DEF 14A = new definitive proxy statement. Honest v1 limits, "
            "disclosed not papered over: (1) director/executive names, "
            "compensation, and beneficial ownership live INSIDE the proxy "
            "statement's primary HTML document and are not parsed — person-"
            "level extraction is deferred (each filing is thousands of lines "
            "of HTML; resolving + parsing one per filing would cost ~1,400 "
            "extra requests for the window); the amounts are not extracted "
            "either — each row links the filing's EDGAR index page, which "
            "lists every document; (2) the ticker is parsed from the EDGAR "
            "display name and is empty for ~25% of filers (honest, never "
            "guessed); (3) DEF 14A volume is strongly seasonal (Jan-Apr "
            "proxy season), so the growing fixed-anchor window will "
            "eventually approach EFTS's 10,000-hit cap — the fetch splits "
            "adaptively near it (not triggered at the 2026-08-23 probe). "
            "Visible rows capped at 600 newest for payload size (total/by_form "
            "count the full aggregate). Display-only, exploratory, NOT a "
            "research claim."
        ),
    }
    (WEB / "def14a.json").write_text(json.dumps(_stamp(payload), indent=2, default=str))
    print(
        f"[export-terminal] form_def14a: {payload['total']} filings "
        f"({payload['by_form']}), {payload['issuers']} issuers, "
        f"as_of {payload['as_of']}",
        flush=True,
    )


def export_def14a_persons() -> None:
    """DEF 14A person-level panel — directors / executive officers.

    Reads ``data/cache/def14a_persons_parsed.json`` (gitignored; produced by
    ``scripts/def14a_persons_fetch.py`` via ``aionis.ingest.def14a_persons``
    — the BOUNDED v2 lane over the newest ~150 panel filings: one
    filing-index GET + one primary-doc GET per filing, idempotent per-
    accession caches, hard 45-minute wall-clock budget). Names/roles come
    from conservative tiered parsing ONLY (age-anchored roster rows or
    middle-initial names with a witnessed role word); a document the parser
    cannot read yields persons=[] and parsed=false — an honest null, never a
    guessed name (宁可 null 不猜测). Coverage is reported as-counted over the
    processed prefix; the top-persons "board-seat intersection" keys on
    normalized full names (same-name merges may join namesakes — disclosed,
    display-only). Cache rows parsed by the PRE-fix parser (the parse cache
    predates the structural-age-tail fix) are cleansed at assembly via
    ``cleanse_cached_person_rows`` — provably structural bare "Age" tails are
    stripped / re-merged before any row enters the panel."""
    from aionis.ingest.def14a_persons import (
        ROLE_ORDER,
        _norm_name,
        cleanse_cached_person_rows,
    )

    fp = Path("data/cache/def14a_persons_parsed.json")
    if not fp.exists():
        print(
            "[export-terminal] SKIP def14a_persons: data/cache/def14a_persons_parsed.json "
            "not present (tracked JSON retains last-committed value)",
            flush=True,
        )
        return
    parsed = json.loads(fp.read_text(encoding="utf-8"))
    results: dict = parsed.get("results", {})
    if not results:
        print(
            "[export-terminal] SKIP def14a_persons: empty parse cache "
            "(tracked JSON retains last-committed value)",
            flush=True,
        )
        return

    n_processed = len(results)
    n_with = sum(1 for r in results.values() if r.get("parsed"))
    # TASK-DISP-X: stale PRE-fix cache rows (bare "Age" tails) are cleansed
    # before assembly; the panel-wide name keys give every filing — including
    # filings whose roster rows are ALL dirty — the same clean-twin witness.
    panel_keys = {
        _norm_name(str(p.get("name") or ""))
        for r in results.values()
        if r.get("parsed")
        for p in (r.get("persons") or [])
    }
    boards: list[dict] = []
    # name-key -> {roles union, seats: [(company, roles-at-that-company)]}
    persons: dict[str, dict] = {}
    for _accession, rec in results.items():
        ps = rec.get("persons") or []
        if not (rec.get("parsed") and ps):
            continue
        ps = cleanse_cached_person_rows(ps, known_name_keys=panel_keys)
        n_directors = sum(1 for p in ps if p["roles"] and set(p["roles"]) & {"director", "chairman"})
        n_officers = sum(1 for p in ps if p["roles"] and set(p["roles"]) - {"director", "chairman"})
        boards.append({
            "company": str(rec.get("company", "")),
            "ticker": str(rec.get("ticker", "")),
            "issuer_cik": str(rec.get("issuer_cik", "")),
            "n_persons": len(ps),
            "n_directors": n_directors,
            "n_officers": n_officers,
            "filed_date": str(rec.get("filed_date", "")),
            "doc_url": str(rec.get("doc_url", "")),
        })
        company = str(rec.get("company", ""))
        for p in ps:
            key = _norm_name(p["name"])
            entry = persons.setdefault(
                key, {"name": p["name"], "roles": [], "seats": []},
            )
            entry["roles"] = [r for r in ROLE_ORDER if r in set(entry["roles"]) | set(p["roles"])]
            entry["seats"].append({"company": company, "roles": list(p["roles"])})

    # n_companies/n_director_seats are seat-count facts (per-company role
    # lists kept so a directorship is distinguishable from an officership).
    top_persons = sorted(
        persons.values(), key=lambda e: (-len(e["seats"]), e["name"]),
    )[:50]
    top_out = [{
        "name": e["name"],
        "roles": e["roles"],
        "n_companies": len(e["seats"]),
        "n_director_seats": sum(
            1 for s in e["seats"] if set(s["roles"]) & {"director", "chairman"}
        ),
        "companies": [s["company"] for s in e["seats"]][:10],
    } for e in top_persons]

    by_role = {
        role: sum(1 for e in persons.values() if role in e["roles"])
        for role in ROLE_ORDER
    }
    by_role = {k: v for k, v in by_role.items() if v}
    confidence = {
        "section_age_rows": sum(
            1 for r in results.values() if r.get("method") == "section_age_rows"
        ),
        "section_name_roles": sum(
            1 for r in results.values() if r.get("method") == "section_name_roles"
        ),
        "unparsed_no_persons": sum(
            1 for r in results.values()
            if not r.get("parsed") and not r.get("error")
        ),
        "fetch_or_doc_errors": sum(1 for r in results.values() if r.get("error")),
    }
    # Persons desc, then newest filed_date first (two stable passes).
    boards.sort(key=lambda b: b["filed_date"], reverse=True)
    boards.sort(key=lambda b: -b["n_persons"])
    filed_dates = [str(r.get("filed_date", "")) for r in results.values() if r.get("filed_date")]
    payload = {
        "status": "ok",
        "as_of": max(filed_dates) if filed_dates else None,
        "n_filings_target": int(parsed.get("n_target", 0)),
        "n_filings_processed": n_processed,
        "n_with_persons": n_with,
        "coverage_pct": round(100.0 * n_with / n_processed, 1) if n_processed else 0.0,
        "n_persons_distinct": len(persons),
        "by_role": by_role,
        "confidence": confidence,
        "boards": boards,
        "top_persons": top_out,
        "request_accounting": {
            "n_http_requests_last_fetch": int(parsed.get("n_requests", 0)),
            "budget_seconds": int(parsed.get("budget_seconds", 0)),
            "budget_hit": bool(parsed.get("budget_hit", False)),
            "fetched_at": parsed.get("fetched_at", ""),
        },
        "methodology": (
            "DEF 14A person-level panel (董事/高管人级档案) over the NEWEST "
            f"{int(parsed.get('n_target', 0))} proxy filings of the /executives "
            "DEF 14A stream — a bounded lane: each filing's primary document "
            "resolved from its EDGAR filing index (<= 2 GETs per filing, "
            "idempotent per-accession caches, >= 2.1s spacing, hard 45-minute "
            "wall-clock budget; the last fetch spent "
            f"{int(parsed.get('n_requests', 0))} HTTP requests and "
            f"{'HIT' if parsed.get('budget_hit') else 'did not hit'} the "
            "budget). Parsing is CONSERVATIVE and TIERED: (1) section_age_rows "
            "(HIGH) — the classic 'Name (Age) Title Since' roster row in any "
            "spelling, a 2-4 token capitalized name with a standalone age "
            "bounded 30-99 and a role word witnessed on the same row, also "
            "reconstructed from word-fragmented inline-XBRL layouts by "
            "anchor-delimiting the joined stream; (2) section_name_roles "
            "(MEDIUM) — 'First M. Last' (middle-initial) + a role word inside "
            "a located directors/executives section. Everything else yields "
            "persons=[] and parsed=false — an honest NULL, never a guessed "
            "name (宁可 null 不猜测); coverage below counts only what was "
            f"processed ({n_with}/{n_processed} filings with persons = "
            f"{round(100.0 * n_with / n_processed, 1) if n_processed else 0.0}%"
            "), never an extrapolation. Roles are canonical role WORDS "
            "witnessed near the person's row or bio — they may include past "
            "or external-company titles (e.g. a director who is CEO of "
            "another firm), displayed as text-witnessed hints not employment "
            "records; boards-card director/officer counts are independent "
            "sets (a CEO-director counts in both). Distinct-person identity "
            "keys on the normalized full name across filings — same-name "
            "merges may join namesakes and hyphenated/apostrophe/initials-"
            "first names (JW Roth) are conservatively MISSED, both disclosed. "
            "Display-only, exploratory, NOT a research claim."
        ),
    }
    (WEB / "def14a_persons.json").write_text(json.dumps(_stamp(payload), indent=2, default=str))
    print(
        f"[export-terminal] def14a_persons: {n_with}/{n_processed} filings with "
        f"persons ({payload['coverage_pct']}%), {len(persons)} distinct persons, "
        f"{len(boards)} boards, as_of {payload['as_of']}",
        flush=True,
    )


def export_filing_stream() -> None:
    """Unified cross-form SEC filing stream v2 (display-only, DIRECT).

    Reads ``data/cache/filing_stream_aggregate.parquet`` (gitignored; produced
    by ``scripts/filing_stream_fetch.py`` via ``aionis.ingest.filing_stream``
    — DIRECT whole-market EFTS queries, one root form at a time: 8-K / 10-K /
    10-Q / S-1 family / 4 / D / DEF 14A / DEFA14A / 424B4, each expanding to
    its /A amendments; SC 13D /
    SC 13G via the daily crawler index lanes because EFTS froze on Schedule
    13 after 2024-12-17). v1 (2026-08-23) DERIVED this feed by merging the
    terminal's six committed panels — coverage was bounded by each panel's
    visible cap and 10-K/10-Q were absent; v2 is the source query itself, so
    the by_form counts are the EDGAR window, not inherited panel caps.
    13F-HR stays excluded (quarterly manager filings, not company events —
    the /filers registry carries them). Form-family completion (2026-08-23):
    DEF 14A + DEFA14A (additional proxy soliciting material, a SEPARATE root
    form — proxy amendments in practice, not DEF 14A/A) and 424B4 (IPO
    pricing prospectus) joined the stream; the /executives panel keeps its
    own DEF 14A deep-dive lane.
    Visible cap 800 newest, unchanged from v1; the 10-K/10-Q families
    additionally ride dedicated deep-cut lists (cap 400 each) because the
    800-newest cap squeezes periodic-report depth in filing season.
    """
    fp = Path("data/cache/filing_stream_aggregate.parquet")
    if not fp.exists():
        print(
            "[export-terminal] SKIP filing_stream: data/cache/"
            "filing_stream_aggregate.parquet not present (tracked JSON "
            "retains last-committed value)",
            flush=True,
        )
        return
    df = pd.read_parquet(fp)
    if df.empty:
        print(
            "[export-terminal] SKIP filing_stream: empty parquet (tracked "
            "JSON retains last-committed value)",
            flush=True,
        )
        return
    stats: dict = {}
    stats_fp = Path("data/cache/filing_stream_stats.json")
    if stats_fp.exists():
        try:
            stats = json.loads(stats_fp.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            stats = {}

    rows: list[dict] = []
    for _, r in df.iterrows():
        who = str(r.get("who", "")).strip()
        url = str(r.get("doc_url", ""))
        d = str(r.get("filed_date", ""))
        if url.startswith("http://www.sec.gov"):
            url = "https" + url[len("http"):]
        ticker = str(r.get("ticker", ""))
        # v1 add() hygiene, re-applied defense-in-depth: a row needs a
        # subject, a date and an EDGAR link; tickers never leak str(None).
        if not (d and url.startswith("https://www.sec.gov/") and who and who != "—"):
            continue
        rows.append({
            "form": str(r.get("form", "")),
            "who": who,
            "ticker": ticker if ticker not in ("", "None", "nan") else "",
            "filed_date": d,
            "doc_url": url,
        })
    if not rows:
        print(
            "[export-terminal] SKIP filing_stream: 0 usable rows in parquet "
            "(tracked JSON retains last-committed value)",
            flush=True,
        )
        return
    rows.sort(key=lambda r: (r["filed_date"], r["form"]), reverse=True)
    visible = rows[:800]
    by_form: dict[str, int] = {}
    for r in visible:
        by_form[r["form"]] = by_form.get(r["form"], 0) + 1

    # Form-family deep cuts (the /annual + /quarterly routes): the 800-newest
    # visible cap squeezes 10-K/10-Q depth — filing season packs thousands of
    # 10-Qs beyond the newest days, so the visible stream can carry ZERO
    # periodic-report rows while total_merged counts them. Each family gets its
    # own newest-first slice from the SAME direct-query parquet (rows, not
    # visible), its own cap 400, and a FULL-window count (*_total) so the KPI
    # shows the window, not the payload cap.
    annual_forms = ("10-K", "10-K/A")
    quarterly_forms = ("10-Q", "10-Q/A")
    annual_filings = [r for r in rows if r["form"] in annual_forms][:400]
    quarterly_filings = [r for r in rows if r["form"] in quarterly_forms][:400]
    annual_total = sum(1 for r in rows if r["form"] in annual_forms)
    quarterly_total = sum(1 for r in rows if r["form"] in quarterly_forms)

    # Per-form request accounting from the fetcher's stats sidecar (the
    # honest ledger: declared window totals + page requests per root form).
    forms_stats = stats.get("forms", {}) if isinstance(stats, dict) else {}
    daily_lane = (
        stats.get("schedule13_daily_lane_rows")
        if isinstance(stats, dict)
        else None
    )
    accounting: list[str] = []
    for root, fs in forms_stats.items():
        reqs = sum(w.get("requests", 0) for w in fs.get("windows", []))
        tot = sum(w.get("total", 0) for w in fs.get("windows", []))
        note = ""
        if fs.get("split"):
            note = " (split into 2 half-windows at the 7-day midpoint)"
        elif fs.get("capped_kept"):
            note = " (capped at floor — newest-first 10k kept, disclosed)"
        if root == "SC 13D" and daily_lane is not None:
            note += (
                f"; EFTS frozen on Schedule 13 — shared SC 13D+13G daily-index "
                f"lane {daily_lane:,} rows"
            )
        elif root == "SC 13G":
            note += "; EFTS frozen (probed 0, same shared daily lane)"
        accounting.append(f"{root}: {tot:,} declared / {reqs} page requests{note}")
    accounting_txt = "; ".join(accounting) if accounting else "n/a (stats sidecar absent)"
    total_requests = sum(
        w.get("requests", 0) for fs in forms_stats.values() for w in fs.get("windows", [])
    )

    payload = {
        "status": "ok",
        "as_of": visible[0]["filed_date"],
        # The FULL aggregate's span (the trailing ~14-day query window) —
        # the 800 newest visible rows may all sit on the last dissemination
        # day, which would misrepresent the window as one day.
        "window": {
            "start": min(r["filed_date"] for r in rows),
            "end": max(r["filed_date"] for r in rows),
        },
        "total_merged": len(rows),
        "n_visible": len(visible),
        "by_form": dict(sorted(by_form.items(), key=lambda kv: -kv[1])),
        "filings": visible,
        "annual_filings": annual_filings,
        "quarterly_filings": quarterly_filings,
        "annual_total": annual_total,
        "quarterly_total": quarterly_total,
        "methodology": (
            "Unified cross-form SEC filing stream v2 — DIRECT EDGAR queries "
            "(public domain, 17 U.S.C. §105; filed-date PIT), one root form "
            "per EFTS query (never a comma list — efts mis-parses root+/A "
            "families): 8-K / 10-K / 10-Q / S-1 family / 4 / D / DEF 14A / "
            "DEFA14A / 424B4, each expanding to its /A amendments. v1→v2 "
            "migration: v1 (2026-08-23) "
            "derived this feed by merging six committed panels — coverage was "
            "bounded by each panel's visible cap (its window spanned only the "
            "panels' newest days) and 10-K/10-Q were absent; v2 IS the source "
            "query over a trailing 14-day window, so by_form counts the "
            "EDGAR window. Form-family completion (2026-08-23): DEF 14A "
            "(definitive proxy, space %20-encoded in the EFTS query) and "
            "DEFA14A (additional proxy soliciting material — a SEPARATE root "
            "form, the proxy-amendment vehicle in practice) joined the "
            "stream alongside 424B4 (the IPO pricing prospectus); measured "
            "window volumes 80 / 166 / 21, all far under the split threshold. "
            "Request accounting (declared totals / EFTS pages, "
            f"{total_requests} pages total): {accounting_txt}. Form 4 is "
            "split into two ~7-day half-windows unconditionally (busiest "
            "family — 10-15k/14d in filing season would exceed EFTS's "
            "10,000-hit cap); every other form splits adaptively when a "
            "declared window total reaches 9,500. SC 13D / SC 13G: EFTS froze "
            "on the Schedule 13 family after 2024-12-17 (machine-verified "
            "zero on each run), so those rows come from the EDGAR daily "
            "crawler index lanes (the same dissemination feed as the "
            "smart_money / stakes_13g panels), subject resolved offline by "
            "ticker. Honest limits: (1) 13F-HR is excluded (quarterly "
            "manager holdings, not company events — carried by the /filers "
            "registry); (2) DEF 14A / DEFA14A ride the stream as index-page "
            "rows — the /executives panel keeps its own DEF 14A deep-dive "
            "lane (person-level proxy parsing stays DEFERRED there); "
            "(3) Form 4 'who' is the reporting person (the first "
            "display_names entry), with the issuer carried as the ticker "
            "label from the CURRENT SEC company_tickers snapshot — a "
            "display label, never a research input; (4) the 800-newest "
            "visible cap is a payload-size cap (total_merged counts the full "
            "window); (5) the 10-K and 10-Q families each carry an OWN "
            "deep-cut list (annual_filings / quarterly_filings, newest-first, "
            "cap 400 each) sliced from the same parquet, with full-window "
            "counts in annual_total / quarterly_total. Display-only, "
            "exploratory, NOT a research claim."
        ),
    }
    (WEB / "filing_stream.json").write_text(
        json.dumps(_stamp(payload), indent=2, default=str)
    )
    print(
        f"[export-terminal] filing_stream: {len(visible)} visible of "
        f"{len(rows)} direct-query rows across {len(by_form)} forms, "
        f"as_of {payload['as_of']}; deep cuts 10-K {len(annual_filings)}/"
        f"{annual_total}, 10-Q {len(quarterly_filings)}/{quarterly_total}",
        flush=True,
    )


def export_form13f_dir() -> None:
    """13F filer DIRECTORY — every CIK that filed 13F-HR(/A) in ~a year.

    Reads ``data/cache/form13f_dir.parquet`` (gitignored; produced by
    ``scripts/form13f_dir_fetch.py`` via ``aionis.ingest.form13f_dir`` —
    EFTS form-level queries over trailing calendar quarters, adaptively
    split when a window nears the 10,000-hit cap; ``browse-edgar`` cannot
    enumerate a form type without a company, verified 2026-08-23). Directory
    FACTS only (name / CIK / filing+amendment counts / latest filed) — the
    holdings books stay in form13f; each row links the filer's EDGAR 13F
    history. Full list exported (the payload rides a DEDICATED web module,
    the form13f.ts precedent — never the shared barrel).
    """
    fp = Path("data/cache/form13f_dir.parquet")
    if not fp.exists():
        print(
            "[export-terminal] SKIP form13f_dir: data/cache/form13f_dir.parquet "
            "not present (tracked JSON retains last-committed value)",
            flush=True,
        )
        return
    df = pd.read_parquet(fp)
    if df.empty:
        print(
            "[export-terminal] SKIP form13f_dir: empty parquet (tracked "
            "JSON retains last-committed value)",
            flush=True,
        )
        return
    filers = [
        {
            "cik": str(int(r["cik"])).zfill(10),
            "name": str(r["name"]),
            "n_filings": int(r["n_filings"]),
            "n_amendments": int(r["n_amendments"]),
            "latest_filed": str(r["latest_filed"]),
        }
        for _, r in df.iterrows()
    ]
    payload = {
        "status": "ok",
        "as_of": str(df["latest_filed"].max()),
        "window": {
            "start": str(df["latest_filed"].min()),
            "end": str(df["latest_filed"].max()),
        },
        "n_filers": int(len(df)),
        "n_with_amendments": int((df["n_amendments"] > 0).sum()),
        "total_filings": int(df["n_filings"].sum() + df["n_amendments"].sum()),
        "filers": filers,
        "methodology": (
            "13F filer directory — every CIK that filed a 13F-HR or 13F-HR/A "
            "over the trailing annual cycle of calendar quarters (2025-09 "
            "through today), aggregated from EDGAR EFTS form-level queries "
            "(public domain, 17 U.S.C. §105; filed-date PIT). browse-edgar "
            "cannot enumerate a form type without a company (verified "
            "2026-08-23), so the directory rides the same EFTS machinery as "
            "the IPO/Form D streams, with quarter windows ADAPTIVELY SPLIT "
            "when a declared total nears EFTS's 10,000-hit cap (Q2-2026 "
            "observed at 9,625). Per-CIK facts only: name, filing and "
            "amendment counts (deduplicated by accession), latest filed "
            "date, and a link to the filer's EDGAR 13F history — holdings "
            "books stay in the form13f panel. 13F-NT notices are not "
            "queried (a no-holdings report is not a holdings filer row; "
            "13F-NT filers that also filed an HR appear via their HR). "
            "Sorted latest-filed first. Display-only, exploratory, NOT a "
            "research claim."
        ),
    }
    (WEB / "filers13f.json").write_text(
        json.dumps(_stamp(payload), indent=2, default=str)
    )
    print(
        f"[export-terminal] form13f_dir: {payload['n_filers']} filers, "
        f"{payload['total_filings']} filings, "
        f"{payload['n_with_amendments']} with amendments, "
        f"as_of {payload['as_of']}",
        flush=True,
    )
