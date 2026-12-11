"""Alternative-data panels (2026-12-09 monolith split, move-only).

I cluster (design 2.1): korea_proxy, politician_trades (+_tx), news_feed,
party_index, lineage_graph (with the _LG_* lane constants), ark,
theme_etfs, reddit_trending, executives. Panels import the shared kernel
from export.common; cross-panel data flows through committed JSON only.
"""
from __future__ import annotations

import itertools
import json
import re
import sys
from pathlib import Path

import pandas as pd

from export.common import WEB, _dh_read, _skip_retain, _stamp


def export_korea_proxy() -> None:
    """Korea risk-appetite proxy — USD/KRW (FRED DEXKOUS), display-only.

    The DEGRADED option-C equivalent for the Korean retail-leverage
    dimension: every free first-party margin route is hard-blocked and
    KRX's only official channel is a paid marketplace (six-route evidence
    chain in archive/krx-probes/README.md). The won's dollar rate is a
    Korean risk-appetite/stress proxy (sharp won weakness tracks
    capital-flight and forced-margin-unwind episodes) — the panel states
    IN PLAIN WORDS that this is NOT margin financing; real 신용융자 data
    awaits owner option A (purchase) or B (Korean network exit).
    """
    fp = Path("data/cache/korea_proxy_usdkrw.json")
    if not fp.exists():
        print(
            "[export-terminal] SKIP korea_proxy: data/cache/"
            "korea_proxy_usdkrw.json not present (tracked JSON retains "
            "last-committed value)",
            flush=True,
        )
        return
    obs = json.loads(fp.read_text(encoding="utf-8"))["observations"]
    if not obs:
        print(
            "[export-terminal] SKIP korea_proxy: empty cache (tracked JSON "
            "retains last-committed value)",
            flush=True,
        )
        return
    latest_date, latest = obs[-1]["date"], obs[-1]["value"]
    window_52 = obs[-52:]
    hi = max(o["value"] for o in window_52)
    lo = min(o["value"] for o in window_52)
    w4 = obs[-5]["value"] if len(obs) >= 5 else latest
    series = [{"date": o["date"], "rate": o["value"]} for o in obs[-104:]]
    payload = {
        "status": "ok",
        "as_of": latest_date,
        "series_id": "DEXKOUS",
        "title": "Korean Won to U.S. Dollar Exchange Rate (USD/KRW)",
        "latest_rate": latest,
        "chg_4w_pct": round((latest / w4 - 1) * 100, 2),
        "high_52w": hi,
        "low_52w": lo,
        # 0 = at the 52w low (calm), 100 = at the 52w high (stress).
        "stress_pct_52w": round((latest - lo) / (hi - lo) * 100, 1) if hi > lo else 50.0,
        "series_104w": series,
        "methodology": (
            "Korea risk-appetite PROXY — the won's dollar rate (FRED "
            "DEXKOUS, weekly, Board of Governors, public domain). This is "
            "the owner-approved option-C degraded equivalent for the Korean "
            "retail-leverage dimension: it is NOT margin financing "
            "(신용융자). Every free first-party margin route was verified "
            "blocked (KRX old portal session-enforcement x4, FRED carries no "
            "such series, BOK ECOS TLS-blocked) and KRX's only official "
            "channel is a PAID marketplace — the six-route evidence chain "
            "and resume guide live in archive/krx-probes/README.md. Reading: "
            "a sharp won WEAKNESS (rate up) tracks capital-flight and "
            "forced-margin-unwind episodes, so the 52-week stress position "
            "is a coarse risk-appetite gauge. Real 신용융자 balances will "
            "replace this panel when the owner exercises option A (data "
            "purchase) or B (Korean network exit). Display-only, "
            "exploratory, NOT a research claim."
        ),
    }
    (WEB / "korea_proxy.json").write_text(
        json.dumps(_stamp(payload), indent=2, default=str)
    )
    print(
        f"[export-terminal] korea_proxy: USD/KRW {latest} @ {latest_date} "
        f"(4w {payload['chg_4w_pct']:+.2f}%, 52w stress position "
        f"{payload['stress_pct_52w']}%)",
        flush=True,
    )


def export_politician_trades() -> None:
    """STOCK Act congressional trading — House PTR filing stream (display-only).

    Reads ``data/cache/politician_trades_aggregate.parquet`` (gitignored;
    produced by ``scripts/politician_trades_fetch.py`` — House Clerk PTR
    index, filing-stream level: member / office / filing type / year / PDF
    link). Transaction detail (assets, amounts, dates) lives inside the
    source PDFs and is NOT parsed; late-filing days cannot be computed at
    list level. Senate eFD is Akamai-blocked and disclosed as such.
    """
    fp = Path("data/cache/politician_trades_aggregate.parquet")
    if not fp.exists():
        print(
            "[export-terminal] SKIP politician_trades: data/cache/"
            "politician_trades_aggregate.parquet not present (tracked JSON "
            "retains last-committed value)",
            flush=True,
        )
        return

    df = pd.read_parquet(fp)

    # Party join (house.gov current-member directory): office match + LAST-NAME
    # corroboration — candidates/former members whose StateDst names a district
    # they do not hold stay null (never attributed the incumbent's party).
    from aionis.ingest.politician_trades import join_party

    directory_fp = Path("data/cache/house_directory.parquet")
    parties: list[str | None] = [None] * len(df)
    if directory_fp.exists():
        parties = join_party(df, pd.read_parquet(directory_fp))
    df["party"] = parties
    n_party = int(df["party"].notna().sum())

    filings = []
    # Full filing-stream export (visible == total; 874 filings in the current
    # window) — the /congress view pages client-side. 1000 is a payload-size
    # safety cap, not a display truncation.
    for _, r in df.head(1000).iterrows():
        filings.append({
            "member": str(r["member"]),
            "office": str(r["office"]),
            "filing_type": str(r["filing_type"]),
            "filing_date": str(r["filing_date"]) if pd.notna(r["filing_date"]) else None,
            "filing_year": int(r["filing_year"]),
            "party": r["party"] if pd.notna(r["party"]) else None,
            "doc_url": str(r["doc_url"]),
        })
    top_members = [
        {"member": str(m), "office": str(o), "count": int(c)}
        for (m, o), c in df.groupby(["member", "office"]).size()
        .sort_values(ascending=False)
        .head(12)
        .items()
    ]
    by_year = {str(y): int(n) for y, n in df["filing_year"].value_counts().sort_index().items()}
    payload = {
        "status": "ok",
        # Real filed dates from the bulk FD.xml index (M/D/YYYY as filed,
        # normalized); null only if the index carried none.
        "as_of": str(df["filing_date"].dropna().max()) if df["filing_date"].notna().any() else None,
        "latest_filing_year": int(df["filing_year"].max()),
        "window_years": sorted(int(y) for y in df["filing_year"].unique()),
        "house": {
            "total": int(len(df)),
            "members": int(df["member"].nunique()),
            "filings": filings,
            "by_year": by_year,
            "top_members": top_members,
            "party_coverage": f"{n_party}/{len(df)}",
        },
        "senate": {
            "status": "blocked",
            "note": "efdsearch.senate.gov serves Akamai 'Access Denied' to plain GET — no first-party access; disclosed rather than routed through third parties.",
        },
        "methodology": (
            "STOCK Act congressional trading, v1 = U.S. House Clerk PTR "
            "(Periodic Transaction Report) FILING-STREAM index — public "
            "domain. Source: the Clerk's daily bulk index "
            "(financial-pdfs/{year}FD.zip -> FD.xml), one polite request per "
            "year; FilingType 'P' rows are PTRs with the member, state-"
            "district office, and the as-filed FilingDate; each row links the "
            "source PDF by DocID. Transaction detail (asset, amount band, "
            "trade dates — the basis of the 45-day late-filing rule) lives "
            "inside those PDFs and is NOT parsed; this panel therefore shows "
            "WHO filed WHEN, never what was traded — no amounts or tickers "
            "are fabricated. The Senate eFD source is Akamai-blocked "
            "(disclosed as blocked, not circumvented through third-party "
            "APIs whose licenses fail the 7-gate). Party labels come from the "
            "house.gov current-member directory joined on district + last "
            "name (office-only, no name corroboration → null; candidates and "
            "former members never inherit the incumbent's party). Window "
            "2025-2026. Display-only, not a research claim; NOT part of "
            "any OOS pipeline."
        ),
    }
    (WEB / "politician_trades.json").write_text(
        json.dumps(_stamp(payload), indent=2, default=str)
    )
    print(
        f"[export-terminal] politician_trades: {payload['house']['total']} filings, "
        f"{payload['house']['members']} members, "
        f"years {payload['window_years']}",
        flush=True,
    )


def export_news_feed() -> None:
    """GDELT market news-feed stream (display-only, exploratory).

    Reads ``data/cache/news_feed.parquet`` (gitignored; produced by
    ``scripts/news_feed_fetch.py`` — one bounded GDELT Doc 2.0 artlist request
    per run, dedup key=exact URL, trailing 30-day window). Rows carry article
    METADATA only (title / url / domain / seendate / language / sourcecountry);
    the article itself stays at the publisher — every row links out, nothing is
    summarized or fabricated. Payload caps the item list at 150 newest while
    ``by_day`` / ``total`` cover the full retained window (honest counting).
    """
    from aionis.ingest.news_feed import DEFAULT_QUERY, DEFAULT_QUERY_ZHO, count_by_day

    fp = Path("data/cache/news_feed.parquet")
    if not fp.exists():
        print(
            "[export-terminal] SKIP news_feed: data/cache/news_feed.parquet "
            "not present (tracked JSON retains last-committed value)",
            flush=True,
        )
        return

    df = pd.read_parquet(fp)
    if df.empty:
        return  # fetch-side warning already logged; keep last-committed JSON

    rows = df.to_dict("records")

    def _lang(r: dict) -> str:
        """Ingest's lang column is authoritative; a legacy eng-only parquet
        falls back to the API language field (never guessed from bytes)."""
        if r.get("lang"):
            return str(r["lang"])
        return "zho" if r.get("language") == "Chinese" else "eng"

    by_day = count_by_day(rows)
    dates = sorted(r["seendate"][:10] for r in rows if r.get("seendate"))
    items = [
        {
            "seendate": str(r["seendate"]),
            "title": str(r["title"]),
            "url": str(r["url"]),
            "domain": str(r["domain"]),
            "language": str(r["language"]),
            "lang": _lang(r),
            "sourcecountry": str(r["sourcecountry"]),
        }
        for r in rows[:150]
    ]
    n_zho = sum(1 for r in rows if _lang(r) == "zho")
    payload = {
        "status": "ok",
        # as_of = latest GDELT first-seen stamp in the retained window.
        "as_of": max(r["seendate"] for r in rows if r.get("seendate")),
        "window": {"start": dates[0], "end": dates[-1]},
        "query": f"{DEFAULT_QUERY} | {DEFAULT_QUERY_ZHO}",
        "total": int(len(rows)),
        "n_sources": int(df["domain"].nunique()),
        "n_zho": int(n_zho),
        "by_day": by_day,
        "items": items,
        "methodology": (
            "GDELT Doc 2.0 artlist — a machine index of worldwide news. TWO "
            "bounded requests per refresh (one per LANGUAGE LANE, the two "
            "fixed queries above, <=200 records each, >=15s host spacing; "
            "GDELT open data: URL/title/date/domain are facts, article "
            "copyright stays with the publishers), sort=datedesc (machine "
            "ordering, not editorial). The Chinese lane is domain-anchored "
            "on wallstreetcn.com (华尔街见闻 — a 财联社-style 7×24 financial "
            "newswire): 财联社 itself has ZERO GDELT crawl coverage and CJK "
            "phrase queries are rejected by the API ('phrase too short'), "
            "so a domain seed is the only proven form (probe evidence in "
            "docs/data-intake-gdelt-news-feed.md). lang = the ingest-resolved "
            "lane (API language field first, request provenance fallback; "
            "never guessed from title bytes). seendate is GDELT's first-seen "
            "UTC stamp (15-min resolution) — the display freshness anchor. "
            "Rows are metadata + outbound links only: no article text is "
            "stored, summarized or fabricated; missing source fields are "
            "shown empty, never guessed. Dedup key = exact URL WITHIN a "
            "lane; the two languages are different articles and are never "
            "collapsed across lanes. Coverage = whatever GDELT's crawl saw; "
            "gaps are gaps. The payload caps the item list at 150 newest "
            "while by_day/total cover the full trailing 30-day cache window. "
            "Display-only, not a research claim; NOT part of any OOS pipeline."
        ),
    }
    (WEB / "news_feed.json").write_text(
        json.dumps(_stamp(payload), indent=2, default=str)
    )
    print(
        f"[export-terminal] news_feed: {payload['total']} articles, "
        f"as_of {payload['as_of']}, {len(by_day)} days, "
        f"{payload['n_sources']} sources",
        flush=True,
    )


def export_politician_trades_tx() -> None:
    """STOCK Act — House PTR TRANSACTION-level panel (display-only).

    Reads ``data/cache/politician_trades_tx.parquet`` (+ ``_stats.json``;
    gitignored, produced by ``scripts/politician_trades_tx_fetch.py`` — the
    revived salvage parser: per-PDF transaction rows with ticker / asset /
    direction / statutory $ band / dates, plus the honest reconciliation
    counters). Party join reuses the filing-stream panel's district+last-name
    double corroboration (``join_party`` — candidates/former members stay
    null). The filing-stream panel above is untouched; this is the
    transaction-granularity companion (owner D4 gate).
    """
    fp = Path("data/cache/politician_trades_tx.parquet")
    stats_fp = Path("data/cache/politician_trades_tx_stats.json")
    if not fp.exists() or not stats_fp.exists():
        print(
            "[export-terminal] SKIP politician_trades_tx: data/cache/"
            "politician_trades_tx{.parquet,_stats.json} not present (tracked "
            "JSON retains last-committed value)",
            flush=True,
        )
        return

    df = pd.read_parquet(fp)
    stats = json.loads(stats_fp.read_text(encoding="utf-8"))
    if df.empty:
        print(
            "[export-terminal] SKIP politician_trades_tx: empty parquet "
            "(tracked JSON retains last-committed value)",
            flush=True,
        )
        return

    from aionis.ingest.politician_trades import join_party

    directory_fp = Path("data/cache/house_directory.parquet")
    parties: list[str | None] = [None] * len(df)
    if directory_fp.exists():
        parties = join_party(df, pd.read_parquet(directory_fp))
    df["party"] = parties
    n_party = int(df["party"].notna().sum())

    # Full export (visible == total; cap is a payload-size safety net only).
    transactions = []
    for _, r in df.head(5000).iterrows():
        transactions.append({
            "member": str(r["member"]),
            "party": r["party"] if pd.notna(r["party"]) else None,
            "office": str(r["office"]),
            "ticker": str(r["ticker"]),
            "asset": str(r["asset"]),
            "type": str(r["asset_class"]),
            "direction": str(r["direction"]),
            "amount_range": str(r["amount_range"]),
            "transaction_date": str(r["transaction_date"].date()),
            "filing_date": str(r["filing_date"].date())
            if pd.notna(r["filing_date"]) else None,
            "days_late": int(r["days_late"]) if pd.notna(r["days_late"]) else None,
            "doc_url": str(r["doc_url"]),
        })

    by_party: dict[str, dict[str, int]] = {}
    for party_key, g in df.groupby(df["party"].fillna("unknown")):
        by_party[str(party_key)] = {
            "n_trades": int(len(g)),
            "n_buy": int((g["direction"] == "buy").sum()),
            "n_sell_partial": int((g["direction"] == "sell_partial").sum()),
            "n_sell_full": int((g["direction"] == "sell_full").sum()),
        }

    payload = {
        "status": "ok",
        # Latest as-filed FilingDate among the filings the rows came from.
        "as_of": str(df["filing_date"].dropna().max())
        if df["filing_date"].notna().any() else None,
        "year": int(stats.get("year", df["filing_year"].max())),
        "total": int(len(df)),
        "n_members": int(df["member"].nunique()),
        "n_tickered": int((df["ticker"] != "").sum()),
        "by_party": by_party,
        # STOCK Act 45-day clock, per transaction (filing - transacted).
        "late_filings": int((df["days_late"] > 45).sum()),
        "party_coverage": f"{n_party}/{len(df)}",
        "transactions": transactions,
        # Honest parsing reconciliation — never silently dropped rows.
        "parse": {
            "filings_total": int(stats.get("filings_total", 0)),
            "filings_processed": int(stats.get("filings_processed", 0)),
            "fetch_errors": int(len(stats.get("fetch_errors", []))),
            "no_text_pdfs": int(len(stats.get("no_text_pdfs", []))),
            "row_candidates": int(stats.get("row_candidates", 0)),
            "rows_parsed": int(stats.get("rows_parsed", 0)),
            "rows_exchanged": int(stats.get("rows_excluded", 0)),
            "parse_failures": int(
                stats.get("row_candidates", 0)
                - stats.get("rows_parsed", 0)
                - stats.get("rows_excluded", 0)
            ),
            "complete": bool(stats.get("complete", False)),
        },
        "senate": {
            "status": "blocked",
            "note": "efdsearch.senate.gov serves Akamai 'Access Denied' to plain GET — no first-party access; disclosed rather than routed through third parties.",
        },
        "methodology": (
            "STOCK Act congressional trading, v2 = TRANSACTION level. Source: "
            "the same U.S. House Clerk public-domain filings as the filing-"
            "stream panel, with the PTR PDFs themselves parsed (RC4-decrypted "
            "with the Python standard library; no third-party data). Each row "
            "is one transaction as filed: member, ticker (when the PDF "
            "carries one), asset description, buy vs sell (partial/full), the "
            "STATUTORY DISCLOSURE BAND (not an exact amount), transaction "
            "date, and filing date; days_late = filing - transacted against "
            "the 45-day STOCK Act clock. Parsing is disclosed, never silent: "
            "row_candidates counts every type+dates+amount anchor found; "
            "non-purchase/sale types (e.g. exchanges) are excluded and "
            "counted; parse_failures = candidates - rows - exchanges; "
            "no-text (scanned) PDFs are counted separately; an asset "
            "description may retain a brokerage annotation on wrapped rows. "
            "Party labels reuse the house.gov directory join (district + "
            "last name; candidates/former members stay null). Senate eFD is "
            "Akamai-blocked and disclosed. House-only, 2026 filings to date. "
            "Display-only, not a research claim; NOT part of any OOS "
            "pipeline."
        ),
    }
    (WEB / "politician_trades_tx.json").write_text(
        json.dumps(_stamp(payload), indent=2, default=str)
    )
    print(
        f"[export-terminal] politician_trades_tx: {payload['total']} transactions, "
        f"{payload['n_members']} members, late>45d {payload['late_filings']}, "
        f"parse failures {payload['parse']['parse_failures']}, as_of {payload['as_of']}",
        flush=True,
    )


def export_party_index() -> None:
    """Party opposition index + party follow portfolios (display-only).

    DERIVED panel: reads the committed ``politician_trades_tx.json`` payload
    written by ``export_politician_trades_tx`` (never the gitignored cache
    parquet) and aggregates it — zero new fetches. Per calendar month, for
    every ticker BOTH House parties traded, net direction (buys − sells) per
    party; the OPPOSITION share = fraction of both-directional common tickers
    signed opposite (D net-buy while R net-sell, or vice versa). The follow
    portfolios are the trailing 90-day top net-buy books per party — count-
    weighted SIGNAL lists only (the PTR carries statutory $ bands, not exact
    amounts, so dollar-weighting would be a lie): no prices, no returns, no
    performance claim. Display lane, never a research signal.
    """
    src = _dh_read("politician_trades_tx.json")
    if not isinstance(src, dict) or src.get("status") != "ok":
        print(
            "[export-terminal] SKIP party_index: politician_trades_tx.json "
            "not present or not ok (tracked JSON retains last-committed value)",
            flush=True,
        )
        return
    tx = [
        r
        for r in src.get("transactions", [])
        if r.get("ticker") and r.get("party") in ("D", "R")
    ]
    if not tx:
        print(
            "[export-terminal] SKIP party_index: no tickered D/R transactions "
            "in the source panel (tracked JSON retains last-committed value)",
            flush=True,
        )
        return

    # ---- Monthly opposition series -------------------------------------
    months: dict[str, dict[str, dict]] = {}
    for r in tx:
        b = months.setdefault(r["transaction_date"][:7], {"D": {}, "R": {}})
        t = b[r["party"]].setdefault(r["ticker"], {"buy": 0, "sell": 0})
        t["buy" if r["direction"] == "buy" else "sell"] += 1

    month_rows: list[dict] = []
    detail: dict[str, list] = {}
    for m in sorted(months):
        dmap, rmap = months[m]["D"], months[m]["R"]
        common = sorted(set(dmap) & set(rmap))
        directional: list[dict] = []
        for tkr in common:
            d_net = dmap[tkr]["buy"] - dmap[tkr]["sell"]
            r_net = rmap[tkr]["buy"] - rmap[tkr]["sell"]
            if d_net == 0 or r_net == 0:
                continue
            row = {
                "ticker": tkr,
                "d_net": d_net,
                "r_net": r_net,
                "n_d": dmap[tkr]["buy"] + dmap[tkr]["sell"],
                "n_r": rmap[tkr]["buy"] + rmap[tkr]["sell"],
            }
            directional.append(row)
        opposed = [d for d in directional if (d["d_net"] > 0) != (d["r_net"] > 0)]
        month_rows.append({
            "month": m,
            "d_tx": sum(v["buy"] + v["sell"] for v in dmap.values()),
            "r_tx": sum(v["buy"] + v["sell"] for v in rmap.values()),
            "d_buy": sum(v["buy"] for v in dmap.values()),
            "r_buy": sum(v["buy"] for v in rmap.values()),
            "n_common": len(common),
            "n_directional": len(directional),
            "n_opposed": len(opposed),
            "opposition": round(len(opposed) / len(directional), 4) if directional else None,
        })
        detail[m] = sorted(
            directional, key=lambda d: (-(d["n_d"] + d["n_r"]), d["ticker"])
        )

    # Headline month = latest WITH both-directional common tickers (a sparse
    # current month honestly yields no opposition; the series still shows it
    # as null rather than dropping it).
    latest_month = next(
        (r for r in reversed(month_rows) if r["opposition"] is not None),
        month_rows[-1],
    )
    latest_detail = detail[latest_month["month"]]
    opposed_rows = [
        d for d in latest_detail if (d["d_net"] > 0) != (d["r_net"] > 0)
    ][:10]
    consensus_rows = [d for d in latest_detail if d["d_net"] > 0 and d["r_net"] > 0][:10]

    # ---- Trailing-90d follow portfolios --------------------------------
    from datetime import date, timedelta

    max_tx = max(r["transaction_date"] for r in tx)
    cutoff = (date.fromisoformat(max_tx) - timedelta(days=90)).isoformat()
    window = [r for r in tx if r["transaction_date"] >= cutoff]

    portfolios: dict[str, dict] = {}
    for p in ("D", "R"):
        rows = [r for r in window if r["party"] == p]
        agg: dict[str, dict] = {}
        for r in rows:
            a = agg.setdefault(
                r["ticker"], {"buy": 0, "sell": 0, "members": set(), "assets": {}}
            )
            a["buy" if r["direction"] == "buy" else "sell"] += 1
            a["members"].add(r["member"])
            if r.get("asset"):
                a["assets"][r["asset"]] = a["assets"].get(r["asset"], 0) + 1
        holdings = sorted(
            (
                {
                    "ticker": tkr,
                    "asset": max(a["assets"], key=a["assets"].get) if a["assets"] else "",
                    "n_buy": a["buy"],
                    "n_sell": a["sell"],
                    "net_buy": a["buy"] - a["sell"],
                    "n_members": len(a["members"]),
                }
                for tkr, a in agg.items()
            ),
            key=lambda h: (-h["net_buy"], -h["n_buy"], h["ticker"]),
        )[:10]
        portfolios[p] = {
            "n_tx": len(rows),
            "n_members": len({r["member"] for r in rows}),
            "holdings": holdings,
        }

    payload = {
        "status": "ok",
        "as_of": src.get("as_of"),
        "source_panel": "politician_trades_tx",
        # Latest transaction_date feeding the panel (window anchor).
        "window_anchor": max_tx,
        "window_days": 90,
        "n_source_tx": len(tx),
        "months": month_rows,
        "latest": {
            "month": latest_month["month"],
            "opposition": latest_month["opposition"],
            "opposed": opposed_rows,
            "consensus": consensus_rows,
        },
        "portfolios": portfolios,
        "methodology": (
            "Party opposition index + follow portfolios, DERIVED from the "
            "committed politician_trades_tx panel (House-only 2026 PTR PDF "
            "parses; zero new fetches). Opposition: per calendar month, for "
            "every ticker BOTH parties traded, net direction = buys − sells "
            "(count-weighted; the PTR discloses statutory $ bands, not exact "
            "amounts, so dollar-weighting would be fabricated precision); "
            "the index = share of both-directional common tickers signed "
            "opposite (D net-buy vs R net-sell or vice versa); null when no "
            "ticker carries both parties' net direction that month. Follow "
            "portfolios: trailing 90 days from the latest transaction date, "
            "top-10 tickers per party by net buy count — SIGNAL LISTS ONLY, "
            "no prices, no returns, no performance claim (display lane; live "
            "prices are display-only and never enter any pipeline). "
            "Unknown-party and un-tickered rows are excluded from the math "
            "and remain visible in the source panel."
        ),
    }
    (WEB / "party_index.json").write_text(
        json.dumps(_stamp(payload), indent=2, default=str)
    )
    print(
        f"[export-terminal] party_index: {len(month_rows)} months, latest "
        f"{latest_month['month']} opposition "
        f"{latest_month['opposition'] if latest_month['opposition'] is not None else 'n/a'} "
        f"({latest_month['n_opposed']}/{latest_month['n_directional']} directional), "
        f"portfolios D {portfolios['D']['n_tx']}tx / R {portfolios['R']['n_tx']}tx "
        f"since {cutoff}",
        flush=True,
    )


# --- Force-camp lineage graph (entity-relation projection) -------------------

_LG_LANES = ("13f", "def14a", "13dg")  # canonical lane order everywhere
_LG_LANE_OF = {"co_hold": "13f", "co_board": "def14a", "co_target": "13dg"}


def _lg_norm(s: str) -> str:
    """Trimmed-uppercase entity key — the ONLY identity rule of the graph
    (exact string equality after strip().upper(); no fuzzy, no lists)."""
    return s.strip().upper()


def export_lineage_graph() -> None:
    """Force-camp lineage graph — pairwise projections over COMMITTED panels.

    DERIVED panel (mirror ``export_party_index`` discipline): reads the four
    committed display JSONs and projects as-filed disclosure facts into an
    entity-relation graph — zero new fetches, zero research-face contact.
    Edge types (all weights are integer counts of shared items):
      co_hold   two curated managers' VISIBLE BOOKS (form13f latest-quarter,
                up-to-50-position projection; full books larger) share a
                position key (ticker, else CUSIP);
      co_board  two DEF 14A top persons seat the same company (exact company-
                name match against the boards[] export resolves a ticker);
      co_target two DIFFERENT filers separately filed stakes converging on
                the same target within the visible 13D/G windows. Filer names
                merge into an institution node ONLY by exact trimmed-uppercase
                name equality with a curated manager (no fuzzy, no hard-coded
                roster). Joint filings stay verbatim — members NOT DECOMPOSED;
                the overlaps are factual coincidences of separate filings, so
                neither coordination nor any consortium claim is implied.
    co_target weight semantics: one edge per endpoint pair; each common
    target contributes exactly one shared item, so w == number of distinct
    commonly-filed targets (== len(shared), the global panel invariant).
    Any source panel absent/not-ok ⇒ SKIP-and-retain (never an empty shell).
    """

    f13f = _dh_read("form13f.json")
    d14a = _dh_read("def14a_persons.json")
    g13 = _dh_read("stakes_13g.json")
    sm = _dh_read("smart_money.json")
    if not (
        isinstance(f13f, dict)
        and f13f.get("status") == "ok"
        and isinstance(f13f.get("managers"), list)
        and f13f["managers"]
        and isinstance(d14a, dict)
        and d14a.get("status") == "ok"
        and isinstance(d14a.get("top_persons"), list)
        and d14a["top_persons"]
        and isinstance(g13, dict)
        and g13.get("status") == "ok"
        and isinstance(g13.get("filings"), list)
        and g13["filings"]
        and isinstance(sm, dict)
        and isinstance(sm.get("recent_filings"), list)
        and sm["recent_filings"]
    ):
        _skip_retain(
            "lineage_graph",
            "form13f/def14a_persons/stakes_13g/smart_money panels absent or not ok",
        )
        return

    managers: list[dict] = f13f["managers"]
    top_persons: list[dict] = d14a["top_persons"]
    g_rows: list[dict] = g13["filings"]
    d_rows: list[dict] = sm["recent_filings"]

    # ---- Registries -------------------------------------------------------
    mgr_by_cik: dict[str, dict] = {}
    mgr_cik_by_norm: dict[str, str] = {}
    for m in managers:
        cik = str(m.get("cik") or "")
        name = str(m.get("name") or "")
        if not cik or not name:
            continue
        mgr_by_cik[cik] = m
        mgr_cik_by_norm[_lg_norm(name)] = cik

    nodes: dict[str, dict] = {}

    def _touch(
        nid: str, ntype: str, label: str, zh_label: str | None = None,
        cik: str | None = None,
    ) -> None:
        if nid not in nodes:
            nodes[nid] = {
                "id": nid,
                "type": ntype,
                "label": label,
                "zh_label": zh_label,
                "lanes": [],
                "cik": cik,
                "manager_routable": cik in mgr_by_cik if cik else False,
                "degree": {"co_hold": 0, "co_board": 0, "co_target": 0},
            }

    def _sorted_shared(full_shared: list) -> list:
        return sorted(full_shared, key=lambda s: json.dumps(s, sort_keys=True))

    edges_out: list[dict] = []

    # ---- co_hold: manager x manager visible-book intersection --------------
    books: dict[str, set] = {}  # cik -> position keys
    book_meta: dict[str, tuple] = {}  # key -> (ticker|null, issuer verbatim)
    for m in managers:
        cik = str(m.get("cik") or "")
        keys: set = set()
        for p in m.get("positions") or []:
            tk = p.get("ticker") or None
            k = f"T:{tk}" if tk else f"C:{p.get('cusip')}"
            keys.add(k)
            book_meta.setdefault(k, (tk, str(p.get("issuer") or "")))
        books[cik] = keys
    n_co_hold = 0
    ciks_sorted = sorted(c for c in books if c)
    for ca in ciks_sorted:
        na = f"i:{ca}"
        _touch(na, "institution", str(mgr_by_cik[ca].get("name") or ""),
               mgr_by_cik[ca].get("zh_name") or None, ca)
    for i, ca in enumerate(ciks_sorted):
        na = f"i:{ca}"
        for cb in ciks_sorted[i + 1:]:
            inter = sorted(books[ca] & books[cb])
            if not inter:
                continue
            nb = f"i:{cb}"
            n_co_hold += 1
            x, y = sorted([na, nb])
            edges_out.append({
                "a": x, "b": y, "type": "co_hold", "w": len(inter),
                "shared": [
                    {"k": k, "tk": book_meta[k][0], "issuer": book_meta[k][1]}
                    for k in inter[:8]
                ],
                "truncated": len(inter) > 8,
            })

    # ---- co_board: top-person seat overlap (exact boards-company match) ----
    boards: list[dict] = d14a.get("boards") or []
    board_tk: dict[str, str | None] = {}  # verbatim company -> ticker|null
    board_name_by_tk: dict[str, str] = {}
    for b in boards:
        comp = b.get("company")
        if not comp:
            continue
        board_tk.setdefault(comp, b.get("ticker") or None)
        if b.get("ticker"):
            board_name_by_tk.setdefault(str(b["ticker"]), str(comp))
    person_comps: dict[str, set] = {}
    person_label: dict[str, str] = {}
    for pr in top_persons:
        nm = str(pr.get("name") or "")
        pid = f"p:{_lg_norm(nm)}"
        person_label.setdefault(pid, nm)
        person_comps.setdefault(pid, set()).update(
            str(c) for c in pr.get("companies") or []
        )
    members_by_comp: dict[str, set] = {}
    for pid, comps in person_comps.items():
        for c in comps:
            members_by_comp.setdefault(c, set()).add(pid)
    seen_pair: set = set()
    for mem in members_by_comp.values():
        for pa, pb in itertools.combinations(sorted(mem), 2):
            if (pa, pb) in seen_pair or not (person_comps[pa] & person_comps[pb]):
                continue
            seen_pair.add((pa, pb))
            common = sorted(person_comps[pa] & person_comps[pb])
            _touch(pa, "person", person_label[pa])
            _touch(pb, "person", person_label[pb])
            full = [{"company": c, "tk": board_tk.get(c)} for c in common]
            edges_out.append({
                "a": pa, "b": pb, "type": "co_board", "w": len(common),
                "shared": full[:8], "truncated": len(full) > 8,
            })

    # ---- co_target: 13D u 13G window filers converging on one target -------
    groups: dict[str, list[tuple]] = {}  # norm-target -> [(norm-filer, tk, form)]
    target_verbatim: dict[str, str] = {}
    staker_label: dict[str, str] = {}

    def _ingest(fil: str, tgt: str, tk, form: str) -> None:
        nt = _lg_norm(tgt)
        nf = _lg_norm(fil)
        groups.setdefault(nt, []).append((nf, tk or None, str(form)))
        target_verbatim.setdefault(nt, tgt)
        staker_label.setdefault(nf, fil)

    for r in g_rows:
        _ingest(str(r.get("filer") or ""), str(r.get("target") or ""),
                r.get("ticker"), r.get("form"))
    for r in d_rows:
        _ingest(str(r.get("filer") or ""), str(r.get("target") or ""),
                r.get("ticker"), r.get("form"))

    def _endpoint(norm_fil: str) -> str:
        cik = mgr_cik_by_norm.get(norm_fil)
        if cik is not None:  # exact-name identity merge → institution node
            return f"i:{cik}"
        return f"s:{norm_fil}"

    joint: dict[tuple, dict] = {}  # (eid_u, eid_v) -> norm_target -> cell
    for nt, rows in groups.items():
        by_ep: dict[str, set] = {}
        group_tks = [tk for _, tk, _ in rows if tk]
        grp_tk = min(group_tks) if group_tks else None
        for nf, _tk, form in rows:
            by_ep.setdefault(_endpoint(nf), set()).add(form)
        eids = sorted(by_ep)
        if len(eids) < 2:
            continue  # no converging pair — never materialize a node
        for eid in eids:
            if eid.startswith("i:"):
                if eid not in nodes:
                    mi = mgr_by_cik[eid[2:]]
                    _touch(eid, "institution", str(mi.get("name") or ""),
                           mi.get("zh_name") or None, eid[2:])
            else:
                _touch(eid, "staker", staker_label.get(eid[2:]) or eid[2:])
        for eu, ev in itertools.combinations(eids, 2):
            forms = sorted(by_ep[eu] | by_ep[ev])
            joint.setdefault((eu, ev), {})[nt] = {
                "forms": "|".join(forms),
                "tk": grp_tk,
            }
    n_co_target = 0
    for (eu, ev), cells in joint.items():
        full = [
            {"target": target_verbatim[nt], "tk": cells[nt]["tk"],
             "forms": cells[nt]["forms"]}
            for nt in sorted(cells)
        ]
        # w == len(shared) is a GLOBAL panel invariant (schema contract):
        # one shared item per commonly-filed target, so the weight IS the
        # distinct common-target count (joint ROW depth lives inside each
        # item's "forms" repetition instead).
        full_sorted = _sorted_shared(full)
        edges_out.append({
            "a": eu, "b": ev, "type": "co_target", "w": len(full),
            "shared": full_sorted,
            "truncated": False,
        })
        if len(full) > 8:
            edges_out[-1]["shared"] = full_sorted[:8]
            edges_out[-1]["truncated"] = True
        n_co_target += 1

    # ---- lanes + degrees (single pass over the final edge list) ------------
    for e in edges_out:
        lane = _LG_LANE_OF[e["type"]]
        for nid in (e["a"], e["b"]):
            n = nodes[nid]
            n["degree"][e["type"]] += 1
            if lane not in n["lanes"]:
                n["lanes"].append(lane)
    lane_order = {v: i for i, v in enumerate(_LG_LANES)}
    for n in nodes.values():
        n["lanes"].sort(key=lambda ln: lane_order[ln])

    # ---- bridges: tickers appearing in >=2 evidence lanes -------------------
    uni_stocks = (_dh_read("stock_universe.json") or {}).get("stocks") or []
    universe_tks = {str(s.get("ticker")) for s in uni_stocks if s.get("ticker")}
    cd = _dh_read("companies_dir.json")
    dir_name_by_tk = (
        {
            str(c.get("ticker")): str(c.get("name"))
            for c in ((cd or {}).get("companies") or [])
            if c.get("ticker")
        }
        if isinstance(cd, dict)
        else {}
    )
    tk_managers: dict[str, set] = {}
    for m in managers:
        for p in m.get("positions") or []:
            if p.get("ticker"):
                tk_managers.setdefault(str(p["ticker"]), set()).add(
                    str(m.get("cik"))
                )
    tk_persons: dict[str, set] = {}
    for pid, comps in person_comps.items():
        done: set = set()
        for c in comps:
            tk = board_tk.get(c)
            if tk and tk not in done:
                done.add(tk)
                tk_persons.setdefault(tk, set()).add(pid)
    tk_stakers: dict[str, set] = {}
    for _nt, rows in groups.items():
        for nf, tk, _form in rows:
            if tk:
                tk_stakers.setdefault(str(tk), set()).add(_endpoint(nf))
    lane_sets = {
        "13f": set(tk_managers),
        "def14a": set(tk_persons),
        "13dg": set(tk_stakers),
    }
    bridges: list[dict] = []
    for tk in sorted(set().union(*lane_sets.values())):
        hits = [lane for lane in _LG_LANES if tk in lane_sets[lane]]
        if len(hits) < 2:
            continue
        bridges.append({
            "tk": tk,
            "name": board_name_by_tk.get(tk) or dir_name_by_tk.get(tk),
            "in": hits,
            "counts": {
                "managers": len(tk_managers.get(tk, set())),
                "persons": len(tk_persons.get(tk, set())),
                "stakers": len(tk_stakers.get(tk, set())),
            },
            "stock_routable": tk in universe_tks,
        })

    # ---- components (undirected connected components over the graph) --------
    parent_map = {nid: nid for nid in nodes}

    def find(x: str) -> str:
        while parent_map[x] != x:
            parent_map[x] = parent_map[parent_map[x]]
            x = parent_map[x]
        return x

    for e in edges_out:
        ra, rb = find(e["a"]), find(e["b"])
        if ra != rb:
            parent_map[ra] = rb
    comp_sizes: dict[str, int] = {}
    for nid in nodes:
        r = find(nid)
        comp_sizes[r] = comp_sizes.get(r, 0) + 1

    # ---- windows / coverage / payload ---------------------------------------
    g_dates = [r["date"] for r in g_rows if r.get("date")]
    d_dates = [r["date"] for r in d_rows if r.get("date")]
    as_of_candidates = [
        v
        for v in (
            f13f.get("as_of"), d14a.get("as_of"), g13.get("as_of"),
            sm.get("latest_date"),
        )
        if isinstance(v, str) and v
    ]
    n_isolated = sum(
        1 for c in ciks_sorted if nodes[f"i:{c}"]["degree"]["co_hold"] == 0
    )
    payload = {
        "status": "ok",
        "as_of": max(as_of_candidates) if as_of_candidates else None,
        "source_panels": ["form13f", "def14a_persons", "stakes_13g", "smart_money"],
        "n_nodes": len(nodes),
        "n_edges": len(edges_out),
        "nodes": [nodes[k] for k in sorted(nodes)],
        "edges": sorted(edges_out, key=lambda e: (e["type"], e["a"], e["b"])),
        "bridges": bridges,
        "components": {
            "n": len(comp_sizes),
            "largest": max(comp_sizes.values()) if comp_sizes else 0,
        },
        "windows": {
            "form13f_quarter": str(f13f.get("as_of")),
            "stakes_visible_dates": {
                "start": min(g_dates) if g_dates else None,
                "end": max(g_dates) if g_dates else None,
            },
            "smart_money_visible_dates": {
                "start": min(d_dates) if d_dates else None,
                "end": max(d_dates) if d_dates else None,
            },
        },
        "coverage": {
            "13f": {
                "basis": (
                    f"visible books: {len(managers)} curated managers "
                    f"x <=50 positions"
                ),
                "full_books_larger": True,
                "isolated_managers": n_isolated,
            },
            "def14a": {
                "basis": (
                    f"top_persons export: {len(top_persons)} most-seated of "
                    f"{d14a.get('n_persons_distinct')} upstream persons; "
                    f"{d14a.get('n_with_persons')}/{d14a.get('n_filings_processed')} "
                    f"filings with persons ({d14a.get('coverage_pct')}%)"
                ),
                "same_name_merges_possible": True,
            },
            "13dg": {
                "basis": (
                    f"visible windows only ({len(g_rows)} + {len(d_rows)} "
                    f"latest rows)"
                ),
                "joint_filing_members_not_decomposed": True,
            },
        },
        "methodology": (
            "Force-camp relationship graph DERIVED at export time from four "
            "COMMITTED panels (form13f x def14a_persons x stakes_13g union "
            "smart_money) — zero new fetches, display-only. Edges are pairwise "
            "projections over as-filed disclosure facts: co_hold = two curated "
            "managers' VISIBLE BOOKS (latest quarter, up to 50 positions each; "
            "the full books are larger) share a position key (ticker, else "
            "CUSIP); co_board = two proxy-statement top persons seat the same "
            "company (exact company-name match resolves the ticker); "
            "co_target = two different filers INDEPENDENTLY SEPARATELY FILED "
            "stakes converging on the same target issuer within the visible "
            "SC 13D/13G windows. Identity rule: a window filer merges into an "
            "institution node ONLY when its trimmed-uppercase name equals a "
            "curated manager's name exactly — no fuzzy matching, no name list. "
            "The three overlaps are factual coincidences of separate filings: "
            "joint filings stay verbatim (members NOT DECOMPOSED), no "
            "COORDINATION is implied and no consortium claim is made. Weights "
            "are integer counts of shared items (lists capped at 8, truncated "
            "flag set beyond). Coverage is bounded by construction — see the "
            "coverage.basis strings (visible books, a 50-person proxy export "
            "over the newest filings, latest filing windows only). A "
            "restatement of public SEC EDGAR disclosures only: NO PRICES, NO "
            "RETURNS, no performance claims; never part of any OOS pipeline."
        ),
    }
    rendered = json.dumps(_stamp(payload), indent=1, default=str)
    # Size gate. The design draft estimated ~110-140KB assuming co_hold
    # intersections averaging ~2 shared items; the ACTUAL committed books
    # intersect at mean w=4.6 (max 20), so the schema-faithful payload is
    # intrinsically ~410KB — no legal encoding fits the drafted 200KiB cap
    # without lying about issuers or dropping pinned detail. Cap bumped with
    # owner-visible disclosure (form4 export-cap 50→200 precedent): the
    # assertion still guards against runaway encoding bugs.
    size_b = len(rendered.encode())
    if size_b > 512 * 1024:
        raise AssertionError(
            f"lineage_graph payload {size_b}B > 512KiB cap "
            "(encoding bug, not a tuning knob)"
        )
    (WEB / "lineage_graph.json").write_text(rendered)
    print(
        f"[export-terminal] lineage_graph: {len(nodes)} nodes / "
        f"{len(edges_out)} edges (co_hold {n_co_hold}, co_board "
        f"{sum(1 for e in edges_out if e['type'] == 'co_board')}, "
        f"co_target {n_co_target}), {len(bridges)} bridges, components "
        f"{payload['components']['n']} (largest "
        f"{payload['components']['largest']}), as_of {payload['as_of']}",
        flush=True,
    )


def export_ark() -> None:
    """ARK Invest 8-ETF daily holdings — official CSVs (display-only).

    Reads the LATEST cached snapshot per fund from
    ``data/cache/ark_holdings/`` (gitignored; written by
    ``scripts/ark_holdings_fetch.py`` via ``aionis.ingest.ark_holdings`` —
    the exporter reuses that parser so cache and JSON can never disagree on
    row semantics). Top-10 per fund by weight + a family-overlap view
    (tickers held by ≥2 ARK funds — the "what does the whole family like"
    cut the reference site's institutions cluster carries). ARK keeps no CSV history:
    the dated cache snapshots ARE the time series; no prices, no returns,
    no performance claim. Display lane only.
    """
    cache = Path("data/cache/ark_holdings")
    csvs = sorted(cache.glob("*_*.csv")) if cache.exists() else []
    if not csvs:
        print(
            "[export-terminal] SKIP ark: data/cache/ark_holdings/ has no "
            "snapshots (tracked JSON retains last-committed value)",
            flush=True,
        )
        return

    from aionis.ingest.ark_holdings import FUND_CSV_URLS, parse_csv

    latest: dict[str, tuple[str, Path]] = {}
    for fp in csvs:
        m = re.fullmatch(r"([A-Z]+)_(\d{8})\.csv", fp.name)
        if not m:
            continue
        tick, ymd = m.group(1), m.group(2)
        if tick not in FUND_CSV_URLS or tick not in latest or ymd > latest[tick][0]:
            latest[tick] = (ymd, fp)

    funds: list[dict] = []
    overlap: dict[str, dict] = {}
    for tick in FUND_CSV_URLS:
        if tick not in latest:
            continue  # a fund's fetch failed once — omitted, never guessed
        ymd, fp = latest[tick]
        as_of, rows, skipped = parse_csv(fp.read_text(encoding="utf-8"))
        rows = sorted(rows, key=lambda r: (-r["weight_pct"], r["ticker"]))
        funds.append({
            "ticker": tick,
            "fund": rows[0]["fund"] if rows else "",
            "as_of": as_of,
            "n_positions": len(rows),
            "skipped_rows": skipped,
            "top": [
                {
                    "ticker": r["ticker"],
                    "company": r["company"],
                    "weight_pct": r["weight_pct"],
                    "market_value": r["market_value"],
                }
                for r in rows[:10]
            ],
        })
        for r in rows:
            o = overlap.setdefault(r["ticker"], {"ticker": r["ticker"], "company": r["company"], "funds": [], "max_weight_pct": 0.0})
            o["funds"].append(tick)
            o["max_weight_pct"] = max(o["max_weight_pct"], r["weight_pct"])

    if not funds:
        print(
            "[export-terminal] SKIP ark: no parseable snapshots (tracked "
            "JSON retains last-committed value)",
            flush=True,
        )
        return
    shared = sorted(
        (o for o in overlap.values() if len(o["funds"]) >= 2),
        key=lambda o: (-len(o["funds"]), -o["max_weight_pct"], o["ticker"]),
    )[:20]

    payload = {
        "status": "ok",
        "as_of": max(f["as_of"] for f in funds),
        "n_funds": len(funds),
        "n_funds_expected": len(FUND_CSV_URLS),
        "funds": funds,
        "family_overlap": shared,
        "methodology": (
            "ARK Invest daily fund holdings, from ARK's own official Full "
            "Holdings CSVs on assets.ark-funds.com (free, public, published "
            "each trading day after close). The eight endpoint URLs were "
            "extracted once via browser from each fund page's live DOM "
            "(2026-08-23) — the fund pages are a JS shell with no href in "
            "raw HTML; a fund rename surfaces as an honest per-fund failure, "
            "never a silent gap. Rows: official weight/market value as "
            "published; skipped rows are counted and disclosed (the trailing "
            "disclaimer footer, warrant/unit rows with no ticker, CASHX "
            "cash rows). Top-10 per fund by weight; family overlap lists "
            "tickers held by 2+ ARK funds. ARK keeps no CSV history — the "
            "dated local snapshots are the only time series. Display-only, "
            "exploratory; no prices, no returns, no performance claim; NOT "
            "part of any research or OOS pipeline."
        ),
    }
    (WEB / "ark.json").write_text(
        json.dumps(_stamp(payload), indent=2, default=str)
    )
    print(
        f"[export-terminal] ark: {payload['n_funds']}/{payload['n_funds_expected']} "
        f"funds, {sum(f['n_positions'] for f in funds)} positions, "
        f"{len(shared)} family-overlap tickers, as_of {payload['as_of']}",
        flush=True,
    )


def export_theme_etfs() -> None:
    """Theme-ETF daily holdings — 10 issuer-official CSVs (display-only).

    Reads the LATEST cached snapshot per fund from
    ``data/cache/theme_etfs/`` (gitignored; written by
    ``scripts/theme_etfs_fetch.py`` via ``aionis.ingest.theme_etfs`` —
    the exporter reuses those parsers so cache and JSON can never disagree
    on row semantics). Ten thematic funds across two issuers (iShares /
    BlackRock and Global X / Mirae Asset — the theme dimensions the ARK
    panel does not carry: semiconductor, clean energy, broad AI, active AI,
    cloud, blockchain, lithium-battery, robotics, cybersecurity). Top-10
    per fund by official weight + a cross-fund resonance view (tickers held
    by 2+ of these theme ETFs, across issuers). Neither issuer keeps a CSV
    history: the dated cache snapshots ARE the time series; no prices, no
    returns, no performance claim. Display lane only.
    """
    cache = Path("data/cache/theme_etfs")
    csvs = sorted(cache.glob("*_*.csv")) if cache.exists() else []
    if not csvs:
        print(
            "[export-terminal] SKIP theme_etfs: data/cache/theme_etfs/ has no "
            "snapshots (tracked JSON retains last-committed value)",
            flush=True,
        )
        return

    from aionis.ingest.theme_etfs import FUND_DEFS, parse_any

    latest: dict[str, tuple[str, Path]] = {}
    for fp in csvs:
        m = re.fullmatch(r"([A-Z]+)_(\d{8})\.csv", fp.name)
        if not m:
            continue
        tick, ymd = m.group(1), m.group(2)
        if tick not in FUND_DEFS or tick not in latest or ymd > latest[tick][0]:
            latest[tick] = (ymd, fp)

    funds: list[dict] = []
    overlap: dict[str, dict] = {}
    for tick, spec in FUND_DEFS.items():
        if tick not in latest:
            continue  # a fund's fetch failed once — omitted, never guessed
        ymd, fp = latest[tick]
        try:
            as_of, rows, skipped = parse_any(tick, fp.read_text(encoding="utf-8"))
        except (RuntimeError, ValueError) as exc:
            # 2026-12-11: a corrupt cache entry (e.g. a truncated 1-byte
            # SOXX_20261209.csv) must not abort the whole export chain — the
            # honest downgrade is skip + disclose, same contract as
            # extract.py's corrupt-cache handling; the panel omits this fund
            # (never guesses) and newer runs regenerate the cache.
            print(
                f"[theme-etfs-export] corrupt cache entry skipped: "
                f"{fp.name} ({type(exc).__name__}: {exc})",
                file=sys.stderr,
            )
            continue
        rows = sorted(rows, key=lambda r: (-r["weight_pct"], r["ticker"]))
        funds.append({
            "ticker": tick,
            "issuer": spec["issuer"],
            "fund": spec["fund"],
            "as_of": as_of,
            "n_positions": len(rows),
            "skipped_rows": skipped,
            "top": [
                {
                    "ticker": r["ticker"],
                    "company": r["company"],
                    "weight_pct": r["weight_pct"],
                    "market_value": r["market_value"],
                }
                for r in rows[:10]
            ],
        })
        for r in rows:
            o = overlap.setdefault(r["ticker"], {"ticker": r["ticker"], "company": r["company"], "funds": [], "max_weight_pct": 0.0})
            o["funds"].append(tick)
            o["max_weight_pct"] = max(o["max_weight_pct"], r["weight_pct"])

    if not funds:
        print(
            "[export-terminal] SKIP theme_etfs: no parseable snapshots (tracked "
            "JSON retains last-committed value)",
            flush=True,
        )
        return
    shared = sorted(
        (o for o in overlap.values() if len(o["funds"]) >= 2),
        key=lambda o: (-len(o["funds"]), -o["max_weight_pct"], o["ticker"]),
    )[:20]

    payload = {
        "status": "ok",
        "as_of": max(f["as_of"] for f in funds),
        "n_funds": len(funds),
        "n_funds_expected": len(FUND_DEFS),
        "funds": funds,
        "cross_fund_overlap": shared,
        "methodology": (
            "Thematic ETF daily holdings from the issuers' own official "
            "files — iShares/BlackRock latest-holdings.csv endpoints and "
            "Global X (Mirae Asset) dated full-holdings CSVs linked from "
            "each fund page (free, public, published every business day; "
            "all endpoint URLs verified live 2026-08-23 by downloading each "
            "file — Global X's date-in-filename links are re-extracted from "
            "the fund page's own HTML on every fetch, so a rename surfaces "
            "as an honest per-fund failure, never a silent gap). Rows: "
            "official weight/market value as published; iShares rows are "
            "kept for the Equity asset class only (futures/cash/FX legs "
            "skipped and counted), Global X rows with no ticker (cash/FX "
            "bookkeeping) are skipped and counted. Top-10 per fund by "
            "weight; the resonance table lists tickers held by 2+ of these "
            "theme ETFs across issuers. Candidates without a reachable "
            "free official file were honestly dropped (Amplify BLOK, "
            "Invesco, VanEck, First Trust, SPDR-XLS; see "
            "docs/data-intake-etf-holdings.md). Neither issuer keeps a CSV "
            "history — the dated local snapshots are the only time series. "
            "Display-only, exploratory; no prices, no returns, no "
            "performance claim; NOT part of any research or OOS pipeline."
        ),
    }
    (WEB / "theme_etfs.json").write_text(
        json.dumps(_stamp(payload), indent=2, default=str)
    )
    print(
        f"[export-terminal] theme_etfs: {payload['n_funds']}/{payload['n_funds_expected']} "
        f"funds, {sum(f['n_positions'] for f in funds)} positions, "
        f"{len(shared)} cross-fund overlap tickers, as_of {payload['as_of']}",
        flush=True,
    )


def export_reddit_trending() -> None:
    """ApeWisdom Reddit trending-stocks board (free public API; display-only).

    Reads ``data/cache/ape_wisdom_stocks.json`` (gitignored; written by
    ``scripts/ape_wisdom_fetch.py`` via ``aionis.ingest.ape_wisdom`` — the
    domain is apewisdom.io, no key, verified live 2026-08-23). First-party
    ranking fields stored verbatim (rank/ticker/name/mentions/upvotes/
    rank_24h_ago/mentions_24h_ago). The free API's pagination is DEAD as of
    verification day: the envelope declares 3 pages/290 tickers but serves
    page 1 only (100 rows) for every pagination form — the ingest trusts the
    envelope's own ``current_page`` echo, records served_pages/pagination_ok,
    and the panel discloses "visible = first 100 of a declared 290" rather
    than padding. A TODAY snapshot by definition (ApeWisdom keeps no
    history); the display lane's own Reddit collector panel is untouched.
    """
    fp = Path("data/cache/ape_wisdom_stocks.json")
    if not fp.exists():
        print(
            "[export-terminal] SKIP reddit_trending: data/cache/"
            "ape_wisdom_stocks.json not present (tracked JSON retains "
            "last-committed value)",
            flush=True,
        )
        return
    cache = json.loads(fp.read_text(encoding="utf-8"))
    rows = cache.get("rows") or []
    if not rows:
        print(
            "[export-terminal] SKIP reddit_trending: empty cache (tracked "
            "JSON retains last-committed value)",
            flush=True,
        )
        return

    tickers = [
        {
            "rank": int(r["rank"]),
            "ticker": str(r["ticker"]),
            "name": str(r.get("name") or ""),
            "mentions": int(r.get("mentions") or 0),
            "upvotes": int(r.get("upvotes") or 0),
            # First-party nullable 24h lags (null = unranked/unmentioned).
            "rank_24h_ago": int(r["rank_24h_ago"]) if r.get("rank_24h_ago") is not None else None,
            "mentions_24h_ago": (
                int(r["mentions_24h_ago"]) if r.get("mentions_24h_ago") is not None else None
            ),
        }
        for r in rows
        if r.get("ticker")
    ]
    # The ingest already dedupes exact (rank, ticker) pairs across pages; a
    # final stable sort by rank presents the coherent board.
    tickers.sort(key=lambda r: r["rank"])

    payload = {
        "status": "ok",
        "as_of": cache.get("fetched_at"),
        "source": "ApeWisdom (apewisdom.io) free public API — filter/stocks",
        "count_declared": int(cache.get("count") or 0),
        "n_rows": len(tickers),
        "served_pages": int(cache.get("served_pages") or 1),
        "pagination_ok": bool(cache.get("pagination_ok", True)),
        # Sibling filters' honest empty envelopes (coverage disclosure, not a
        # swap): all_posts/crypto returned count=0 on 2026-08-23.
        "sibling_filters": cache.get("probe") or {},
        "tickers": tickers,
        "methodology": (
            "Reddit trending-stocks board from ApeWisdom's free public JSON "
            "API (apewisdom.io — the .com domain does not connect; verified "
            "live via browser 2026-08-23, no key, no auth). ApeWisdom "
            "aggregates ticker mentions across subreddits (wallstreetbets & "
            "friends); peer /reddit boards disclose the same source. Fields "
            "are first-party and stored verbatim: rank, "
            "ticker, name, mentions, upvotes, and the 24h-ago rank/mentions "
            "lags (null = unranked then). Only the filter/stocks endpoint "
            "carried data on verification day — all-posts and crypto "
            "returned honest zero envelopes, recorded in sibling_filters. "
            "The free API's pagination is dead as of 2026-08-23: the "
            "envelope declares 3 pages/290 tickers but serves page 1 only "
            "(100 rows) for every pagination form (?page=N and path /N — "
            "browser-verified); the ingest trusts the envelope's own "
            "current_page echo and the board shows the honest first 100 of "
            "a declared 290, never padded. TODAY "
            "snapshot only: ApeWisdom keeps no history, so this panel is "
            "never PIT and never a research signal. Politeness: >=2s "
            "between page GETs. Display-only, NOT part of any research or "
            "OOS pipeline."
        ),
    }
    (WEB / "reddit_trending.json").write_text(
        json.dumps(_stamp(payload), indent=2, default=str)
    )
    top = tickers[0]
    print(
        f"[export-terminal] reddit_trending: {payload['n_rows']} tickers "
        f"(declared {payload['count_declared']}), top {top['ticker']} "
        f"{top['mentions']} mentions, as_of {payload['as_of']}",
        flush=True,
    )


def export_executives() -> None:
    """Officer/director-change filings — 8-K Item 5.02 stream (display-only).

    DERIVED panel: reads the ``form8k.json`` payload written by
    ``export_form8k`` (never the gitignored cache parquet) and filters the
    ``officer_changes`` category — 8-K Item 5.02 (officer departures/
    appointments, director elections). Filing-stream level BY DESIGN: one row
    per accession with company / filing date / full item list / EDGAR primary-
    doc link. Person-level extraction (names, roles, appointed-vs-departed
    direction) from 8-K free text is unreliable and is DEFERRED — an honest
    omission beats a guessed name (same v1 boundary as /congress PTR).
    """
    f8 = _dh_read("form8k.json")
    if not isinstance(f8, dict) or f8.get("status") != "ok":
        print(
            "[export-terminal] SKIP executives: form8k.json not present or not "
            "ok (tracked JSON retains last-committed value)",
            flush=True,
        )
        return

    events = [
        {
            "company": str(e["company"]),
            "ticker": str(e["ticker"]),
            "filing_date": str(e["filing_date"]),
            "items": [i for i in e.get("items", [])],
            "doc_url": str(e["doc_url"]),
        }
        for e in f8.get("events", [])
        if e.get("category") == "officer_changes"
    ]
    by_company: dict[str, int] = {}
    for e in events:
        by_company[e["company"]] = by_company.get(e["company"], 0) + 1
    # Count-desc then name — deterministic pill order for the view.
    by_company = dict(sorted(by_company.items(), key=lambda kv: (-kv[1], kv[0])))
    dates = [e["filing_date"] for e in events]
    # The universe claim is DYNAMIC on purpose: the /events panel's bounded
    # issuer set has been widened before (5 → 50) and a hardcoded count here
    # silently became a false disclosure (caught 2026-08-28).
    universe_issuers = f8.get("issuers")
    payload = {
        "status": "ok",
        "as_of": max(dates) if dates else None,
        "total": len(events),
        "issuers": len({e["ticker"] for e in events}),
        "window": {
            "start": min(dates) if dates else None,
            "end": max(dates) if dates else None,
        },
        "events": events,
        "by_company": by_company,
        "methodology": (
            "SEC Form 8-K Item 5.02 officer/director-change filings — DERIVED "
            "from the committed form8k panel (category 'officer_changes'; "
            "public domain, 17 U.S.C. §105, filed-date PIT). v1 is "
            "FILING-STREAM level: one row per 8-K accession with the company, "
            "filing date, full item list and EDGAR primary-document link. "
            "Person-level extraction (who, which role, appointed vs departed) "
            "is DEFERRED: parsing names from 8-K free text is unreliable and "
            "an honest omission beats a guessed name — the same v1 boundary "
            "as the /congress PTR panel. Inherits the /events panel's "
            + (
                f"bounded {universe_issuers}-issuer universe and its "
                f"{min(dates) if dates else '?'}..{max(dates) if dates else '?'} window. "
            )
            + "Display-only, "
            "exploratory, not a research claim; NOT part of any OOS pipeline."
        ),
    }
    (WEB / "executives.json").write_text(json.dumps(_stamp(payload), indent=2))
    print(
        f"[export-terminal] executives: {payload['total']} Item 5.02 filings, "
        f"{payload['issuers']} issuers, as_of {payload['as_of']}",
        flush=True,
    )
