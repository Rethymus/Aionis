"""Bounded fetch of ApeWisdom's trending-stocks board (free public JSON API).

Thin runner over ``aionis.ingest.ape_wisdom``: every page of the
``filter/stocks`` ranking (≥2s spacing), plus an honest coverage probe of
the sibling filters. Output: ``data/cache/ape_wisdom_stocks.json``
(gitignored, regenerable) — a TODAY snapshot (ApeWisdom keeps no history;
repeat runs overwrite with the live board). Display lane ONLY.

Usage::

    uv run python scripts/ape_wisdom_fetch.py
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from aionis.ingest.ape_wisdom import fetch_trending_stocks

OUT = Path("data/cache/ape_wisdom_stocks.json")


def main() -> int:
    try:
        data = fetch_trending_stocks()
    except Exception as e:  # noqa: BLE001 — transport failure = total failure
        print(
            f"[ape-wisdom] TOTAL-FAILURE: board fetch raised "
            f"{type(e).__name__}: {e} — exiting nonzero so the lane records "
            "a soft-fail (INV-05); the prior payload file is retained.",
            file=sys.stderr,
            flush=True,
        )
        return 1
    if not data["rows"]:
        # INV-05 (2026-12-10 hidden-invariants ops audit): the stocks board of
        # a live site is structurally non-empty — an empty envelope is the
        # same silent-migration/degradation signature as the Oct-2026
        # theme_etfs outage, so exit nonzero (the honest-zero precedent is
        # the SIBLING filter probes, not this board). Prior payload retained.
        print(
            "[ape-wisdom] TOTAL-FAILURE: 0 rows on the trending-stocks board "
            "(empty envelope — API degraded or silently migrated). Exiting "
            "nonzero so the lane records a soft-fail; the prior payload "
            "file is retained.",
            file=sys.stderr,
            flush=True,
        )
        return 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "count": data["count"],
        "pages": data["pages"],
        "served_pages": data["served_pages"],
        "pagination_ok": data["pagination_ok"],
        "probe": data["probe"],
        "rows": data["rows"],
    }
    OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    top = data["rows"][0] if data["rows"] else {}
    print(
        f"[ape-wisdom] {len(data['rows'])} tickers ({data['count']} declared, "
        f"{data['pages']} pages, served {data['served_pages']}, "
        f"pagination_ok={data['pagination_ok']}) -> {OUT}; top: "
        f"{top.get('ticker')} ({top.get('mentions')} mentions); "
        f"sibling filters: {data['probe']}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:  # one-line honest attribution (INV-05)
        print(
            f"[ape-wisdom] FAIL: {type(e).__name__}: {e}",
            file=sys.stderr,
            flush=True,
        )
        raise SystemExit(1) from e
