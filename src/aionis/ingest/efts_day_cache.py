"""Single-day shard cache keys for the whole-market EFTS lanes (B2).

The audited sliding-window keys (``efts_..._{start}_{end}.json``) re-fetch the
entire window whenever any single date inside it advances, and a re-anchored
window never hits an older cache — the whole-market display lanes re-paid the
full 14-day query set on every daily refresh. Each lane now queries and caches
ONE immutable day per shard:

* A filed day is immutable (EDGAR ``file_date`` never changes) -> the shard is
  a permanent hit on every later run.
* The unclosed day (== the machine's today; filings keep arriving until
  midnight ET) is fetched live and NEVER written — a cached half-closed day
  would silently freeze the stream's freshest rows.
* Old sliding-window cache files are DEPRECATED, not migrated: a day-shard key
  can never collide with a ``{start}_{end}`` window key, the files are
  gitignored regenerable display caches, and a fresh day-shard build is
  bounded — so the old files simply stop being read (they stay on disk until
  the normal cache hygiene removes them; no code path re-reads them).

Pure functions only (no HTTP, no policy): the pagination/persistence shape
stays in each lane module.
"""
from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

__all__ = ["day_shards", "day_is_closed", "day_shard_path"]


def day_shards(start: str, end: str) -> list[str]:
    """Inclusive single-day list (YYYY-MM-DD ascending) covering [start, end].

    A reversed or empty range returns [] (the callers then fetch nothing —
    same graceful behavior as a window query over a negative range)."""
    d0, d1 = date.fromisoformat(start), date.fromisoformat(end)
    if d1 < d0:
        return []
    n = (d1 - d0).days + 1
    return [(d0 + timedelta(days=i)).isoformat() for i in range(n)]


def day_is_closed(day: str, today: str | None = None) -> bool:
    """True iff ``day`` is strictly before the (default: machine's) today.

    Only closed days are cacheable — today keeps receiving filings."""
    if today is None:
        today = date.today().isoformat()
    return day < today


def day_shard_path(prefix: str, day: str, cache_dir: Path) -> Path:
    """``{cache_dir}/{prefix}_{YYYY-MM-DD}.json`` — one immutable day shard.

    The single-day key is intentionally shape-incompatible with the retired
    ``{prefix}_{start}_{end}`` window keys (a window key always contains an
    underscore between two date literals, a shard key exactly one date)."""
    return cache_dir / f"{prefix}_{day}.json"
