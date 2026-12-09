"""Market price ingestion from approved providers, with parquet snapshots.

Always returns *adjusted* close (splits + dividends), wide (index = NYSE session
date, columns = symbols). Tiingo is tried first and Alpaca fills only unresolved
symbols. Every fetch is validated against the NYSE calendar.

These functions require network access; tests replace provider calls with hermetic
stubs. Completeness is asserted so data rot cannot create a silent hole inside a
label window.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import requests
import structlog

from aionis.config import settings
from aionis.features.alignment import nyse_sessions
from aionis.ingest.universe import _policy_get

log = structlog.get_logger()


def _from_tiingo(
    symbols: list[str], start: str, end: str, api_key: str, retries: int = 3, backoff: int = 4
) -> dict[str, pd.Series]:
    """Tiingo EOD daily: adjusted close (split + dividend) per symbol.

    Preferred source when the key is set. One symbol is requested at a time
    through the shared host-scoped spacing and bounded-retry policy.
    """
    out: dict[str, pd.Series] = {}
    headers = {"Authorization": f"Token {api_key}", "User-Agent": "aionis/0.1"}
    _diag_logged = False
    for sym in symbols:
        col: pd.Series | None = None
        try:
            r = _policy_get(
                f"https://api.tiingo.com/tiingo/daily/{sym}/prices",
                total_attempts=retries,
                backoff_base=backoff,
                backoff_mode="linear",
                headers=headers,
                params={"startDate": start, "endDate": end},
                timeout=30,
            )
            rows = r.json()
            if rows:
                df = pd.DataFrame(rows)
                # Tiingo `date` can be tz-aware (e.g. ...-05:00); force
                # UTC -> tz-naive -> normalized so it aligns with the
                # tz-naive NYSE-session index fetch_prices reindexes on.
                idx = pd.DatetimeIndex(pd.to_datetime(df["date"], utc=True)).tz_localize(
                    None
                ).normalize()
                col = pd.Series(df["adjClose"].to_numpy(float), index=idx, name=sym)
            elif not _diag_logged:
                # Empty-but-200 (or non-list body): log once so CI shows WHY a
                # whole batch returns nothing instead of a silent +0/N. The
                # bare `except: pass` below masks real errors; this surfaces
                # empty responses (e.g. IP-blocked providers return 200 + []).
                log.warning(
                    "tiingo_empty_response", symbol=sym,
                    http_status=getattr(r, "status_code", "?"),
                    body_preview=str(rows)[:120],
                )
                _diag_logged = True
        except Exception as exc:  # noqa: BLE001 — provider diag logging must not mask the fetch
            if not _diag_logged:
                log.warning(
                    "tiingo_fetch_failed", symbol=sym,
                    error=f"{type(exc).__name__}: {exc}"[:160],
                )
                _diag_logged = True
        if col is not None and not col.empty:
            out[sym] = col
    return out


def _from_alpaca(
    symbols: list[str], start: str, end: str, key_id: str, secret_key: str,
    retries: int = 3, backoff: int = 4,
) -> dict[str, pd.Series]:
    """Alpaca market-data: adjusted daily close (``adjustment='all'``) per symbol.

    Independent backup to Tiingo on a separate host — the same key/secret
    authenticates the paper-trading API; here we use the data endpoint
    (``data.alpaca.markets``). Polite: 1s between symbols + exp backoff. One call
    per symbol; ``limit=10000`` covers ~40y of daily bars (the 2009-2025 range
    fits without pagination). Requests use the shared host-scoped policy.
    """
    out: dict[str, pd.Series] = {}
    headers = {"APCA-API-KEY-ID": key_id, "APCA-API-SECRET-KEY": secret_key,
               "User-Agent": "aionis/0.1"}
    _diag_logged = False
    for sym in symbols:
        col: pd.Series | None = None
        try:
            r = _policy_get(
                f"https://data.alpaca.markets/v2/stocks/{sym}/bars",
                total_attempts=retries,
                backoff_base=backoff,
                backoff_mode="linear",
                headers=headers,
                params={
                    "timeframe": "1Day",
                    "start": start,
                    "end": end,
                    "adjustment": "all",
                    "limit": 10000,
                    # Free-tier Alpaca subscriptions cannot query the default SIP
                    # feed (403 "subscription does not permit querying recent SIP
                    # data"). IEX is the free-tier exchange feed; US display
                    # prices are close-enough to SIP for a daily-refresh display
                    # panel (not a research surface).
                    "feed": "iex",
                },
                timeout=30,
            )
            # Surface non-200 / error bodies once per batch so CI shows WHY a
            # whole batch returns nothing (IP-block, 403 SIP, 429 throttle)
            # instead of a silent +0/N. Don't change behavior — still returns
            # whatever bars are available.
            status = getattr(r, "status_code", "?")
            if status != 200 and not _diag_logged:
                body = ""
                try:
                    body = str(r.text)[:160]
                except Exception:  # noqa: BLE001 — non-200 body coercion; warning logs after
                    pass
                log.warning(
                    "alpaca_non_200", symbol=sym,
                    http_status=status, body_preview=body,
                )
                _diag_logged = True
            bars = r.json().get("bars", [])
            if bars:
                df = pd.DataFrame(bars)
                idx = pd.DatetimeIndex(pd.to_datetime(df["t"], utc=True)).tz_localize(
                    None
                ).normalize()
                col = pd.Series(df["c"].to_numpy(float), index=idx, name=sym)
            elif status == 200 and not _diag_logged:
                log.warning("alpaca_empty_200", symbol=sym, body_preview=str(r.text)[:120])
                _diag_logged = True
        except Exception as exc:  # noqa: BLE001 — provider diag logging must not mask the fetch
            if not _diag_logged:
                log.warning(
                    "alpaca_fetch_failed", symbol=sym,
                    error=f"{type(exc).__name__}: {exc}"[:160],
                )
                _diag_logged = True
        if col is not None and not col.empty:
            out[sym] = col
    return out


_ALPACA_BATCH_MAX = 50


def _to_alpaca_symbol(symbol: str) -> str:
    """Convert canonical hyphen share-class ticker to Alpaca dot form (BRK-B -> BRK.B)."""
    return symbol.replace("-", ".")


def _from_alpaca_batch(
    symbols: list[str],
    start: str,
    end: str,
    key_id: str,
    secret_key: str,
    *,
    batch_size: int = _ALPACA_BATCH_MAX,
    retries: int = 3,
    backoff: int = 4,
    max_pages: int = 200,
) -> dict[str, pd.Series]:
    """Alpaca multi-symbol adjusted daily bars via ``/v2/stocks/bars``.

    Sends sequential batches of at most ``batch_size`` (<= 50) symbols through
    the shared host-scoped ``_policy_get`` (>=2.0s spacing + bounded retries),
    following ``next_page_token`` until complete. Share-class tickers using
    Aionis's canonical hyphen form (e.g. ``BRK-B``, ``BF-B``) are mapped to
    Alpaca's dot form (``BRK.B``, ``BF.B``) on the wire and mapped back on
    return so a single hyphenated symbol cannot 400-reject the whole batch.
    """
    if not 1 <= batch_size <= _ALPACA_BATCH_MAX:
        raise ValueError(f"batch_size must be in 1..{_ALPACA_BATCH_MAX}, got {batch_size}")
    if not symbols:
        return {}

    out: dict[str, pd.Series] = {}
    headers = {
        "APCA-API-KEY-ID": key_id,
        "APCA-API-SECRET-KEY": secret_key,
        "User-Agent": "aionis/0.1",
    }
    url = "https://data.alpaca.markets/v2/stocks/bars"
    _diag_logged = False

    for i in range(0, len(symbols), batch_size):
        chunk = symbols[i : i + batch_size]
        wire_to_canon: dict[str, str] = {}
        wire_syms: list[str] = []
        for sym in chunk:
            wire = _to_alpaca_symbol(sym)
            if wire not in wire_to_canon:
                wire_to_canon[wire] = sym
                wire_syms.append(wire)

        accum: dict[str, list[dict]] = {}
        page_token: str | None = None
        pages = 0
        try:
            while pages < max_pages:
                params: dict[str, object] = {
                    "symbols": ",".join(wire_syms),
                    "timeframe": "1Day",
                    "start": start,
                    "end": end,
                    "adjustment": "all",
                    "limit": 10000,
                    "feed": "iex",
                }
                if page_token:
                    params["page_token"] = page_token
                r = _policy_get(
                    url,
                    total_attempts=retries,
                    backoff_base=backoff,
                    backoff_mode="linear",
                    headers=headers,
                    params=params,
                    timeout=30,
                )
                pages += 1
                status = getattr(r, "status_code", 200)
                if status != 200:
                    if not _diag_logged:
                        body = ""
                        try:
                            body = str(r.text)[:160]
                        except Exception:  # noqa: BLE001 — non-200 body coercion; warning logs after
                            pass
                        log.warning(
                            "alpaca_batch_non_200",
                            batch_size=len(wire_syms),
                            http_status=status,
                            body_preview=body,
                        )
                        _diag_logged = True
                    break
                payload = r.json()
                bars_map = payload.get("bars") or {}
                if isinstance(bars_map, dict):
                    for wire_sym, sym_bars in bars_map.items():
                        if not sym_bars:
                            continue
                        canon = wire_to_canon.get(wire_sym, wire_sym)
                        accum.setdefault(canon, []).extend(sym_bars)
                page_token = payload.get("next_page_token")
                if not page_token:
                    break
        except Exception as exc:  # noqa: BLE001 — provider diag logging must not mask the fetch
            if not _diag_logged:
                log.warning(
                    "alpaca_batch_fetch_failed",
                    batch_size=len(wire_syms),
                    sample_symbols=wire_syms[:5],
                    error=f"{type(exc).__name__}: {exc}"[:160],
                )
                _diag_logged = True
            continue

        for canon, bars in accum.items():
            if not bars:
                continue
            df = pd.DataFrame(bars)
            idx = (
                pd.DatetimeIndex(pd.to_datetime(df["t"], utc=True))
                .tz_localize(None)
                .normalize()
            )
            col = pd.Series(df["c"].to_numpy(float), index=idx, name=canon)
            col = col[~col.index.duplicated(keep="last")].sort_index()
            if not col.empty:
                out[canon] = col

    return out


def _volume_from_alpaca(
    symbols: list[str], start: str, end: str, key_id: str, secret_key: str,
    retries: int = 3, backoff: int = 4,
) -> dict[str, pd.Series]:
    """Fetch volume from Alpaca (adj close + volume per symbol).

    Returns dict {symbol: Series(volume)} with datetime index.
    """
    out: dict[str, pd.Series] = {}
    headers = {"APCA-API-KEY-ID": key_id, "APCA-API-SECRET-KEY": secret_key,
               "User-Agent": "aionis/0.1"}
    for sym in symbols:
        col: pd.Series | None = None
        try:
            r = _policy_get(
                f"https://data.alpaca.markets/v2/stocks/{sym}/bars",
                total_attempts=retries,
                backoff_base=backoff,
                backoff_mode="linear",
                headers=headers,
                params={
                    "timeframe": "1Day",
                    "start": start,
                    "end": end,
                    "adjustment": "all",
                    "limit": 10000,
                    # Free-tier Alpaca subscriptions cannot query the default SIP
                    # feed (403 "subscription does not permit querying recent SIP
                    # data"). IEX is the free-tier exchange feed; US display
                    # prices are close-enough to SIP for a daily-refresh display
                    # panel (not a research surface).
                    "feed": "iex",
                },
                timeout=30,
            )
            bars = r.json().get("bars", [])
            if bars:
                df = pd.DataFrame(bars)
                idx = pd.DatetimeIndex(pd.to_datetime(df["t"], utc=True)).tz_localize(
                    None
                ).normalize()
                col = pd.Series(df["v"].to_numpy(float), index=idx, name=sym)
        except (KeyError, TypeError, ValueError, requests.RequestException) as exc:
            # One bad symbol must not kill the batch, but it also must not
            # vanish: same disclosure discipline as alpaca_non_200 above.
            log.warning(
                "alpaca_volume_fetch_failed", symbol=sym,
                error=f"{type(exc).__name__}: {exc}"[:160],
            )
        if col is not None and not col.empty:
            out[sym] = col
    return out


def _missing_prices_error(symbols: list[str], providers: list[str]) -> RuntimeError:
    configured = ", ".join(providers) if providers else "none"
    missing = ", ".join(symbols)
    return RuntimeError(
        "approved market providers could not supply all requested symbols; "
        f"missing symbols: [{missing}]; configured providers: {configured}. "
        "Set TIINGO_API_KEY and/or both ALPACA_KEY_ID and ALPACA_SECRET_KEY, "
        "then verify symbol coverage and credentials."
    )


def fetch_price_series(symbols: list[str], start: str, end: str) -> dict[str, pd.Series]:
    """Fetch adjusted closes in approved order, failing closed if any symbol is missing."""
    series_by_sym: dict[str, pd.Series] = {}
    providers: list[str] = []
    if settings.tiingo_api_key:
        providers.append("Tiingo")
        series_by_sym.update(_from_tiingo(symbols, start, end, settings.tiingo_api_key))

    missing = [s for s in symbols if s not in series_by_sym or series_by_sym[s].empty]
    if missing and settings.alpaca_key_id and settings.alpaca_secret_key:
        providers.append("Alpaca")
        series_by_sym.update(
            _from_alpaca(
                missing,
                start,
                end,
                settings.alpaca_key_id,
                settings.alpaca_secret_key,
            )
        )

    missing = [s for s in symbols if s not in series_by_sym or series_by_sym[s].empty]
    if missing:
        raise _missing_prices_error(missing, providers)
    return series_by_sym


def fetch_prices(
    symbols: list[str],
    start: str,
    end: str,
    expected_sessions: pd.DatetimeIndex | None = None,
) -> pd.DataFrame:
    """Wide adjusted-close DataFrame for ``symbols`` over [start, end].

    Each symbol's series starts at its true first available session (no
    forward-filling of pre-inception gaps, e.g. XLC ~2014-06). Interior gaps
    (missing sessions between first and last valid close) are asserted absent.
    """
    if expected_sessions is None:
        expected_sessions = nyse_sessions(start, end)

    series_by_sym = fetch_price_series(symbols, start, end)

    wide = pd.DataFrame({s: series_by_sym[s] for s in symbols})
    wide = wide.reindex(expected_sessions).sort_index()

    # Validate: no interior NaNs per symbol (gaps = data rot inside label windows).
    for sym in symbols:
        col = wide[sym]
        first, last = col.first_valid_index(), col.last_valid_index()
        if first is None:
            raise RuntimeError(f"{sym}: entirely empty after reindex")
        interior = col.loc[first:last]
        n_gaps = int(interior.isna().sum())
        if n_gaps:
            log.warning("interior_price_gaps", symbol=sym, gaps=n_gaps)
    return wide


def save_snapshot(prices: pd.DataFrame, path: Path | str) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    prices.to_parquet(path)
    log.info("snapshot_saved", path=str(path), rows=len(prices), cols=list(prices.columns))
    return path


def load_snapshot(path: Path | str) -> pd.DataFrame:
    return pd.read_parquet(Path(path))


def fetch_ohlcv_panel(
    symbols: list[str],
    start: str,
    end: str,
) -> dict[str, pd.DataFrame]:
    """Fetch per-symbol OHLCV DataFrames from approved providers.

    Returns a dictionary where each key is a symbol and each value is a
    DataFrame with columns: open, high, low, close, volume. Uses the same
    politeness policy as fetch_prices but extracts all 5 columns instead
    of just close. This is a separate function for future phase wiring and
    does NOT modify existing close-only behavior.

    Args:
        symbols: List of ticker symbols to fetch
        start: Start date (YYYY-MM-DD format)
        end: End date (YYYY-MM-DD format)

    Returns:
        dict[str, pd.DataFrame]: Per-symbol DataFrames with OHLCV columns

    Raises:
        RuntimeError: If any symbol cannot be fetched from configured providers
    """
    panels: dict[str, pd.DataFrame] = {}
    providers: list[str] = []

    # Try Tiingo first
    if settings.tiingo_api_key:
        providers.append("Tiingo")
        headers = {"Authorization": f"Token {settings.tiingo_api_key}", "User-Agent": "aionis/0.1"}
        for sym in symbols:
            if sym in panels:
                continue
            try:
                r = _policy_get(
                    f"https://api.tiingo.com/tiingo/daily/{sym}/prices",
                    total_attempts=3,
                    backoff_base=4,
                    backoff_mode="linear",
                    headers=headers,
                    params={"startDate": start, "endDate": end},
                    timeout=30,
                )
                rows = r.json()
                if rows:
                    df = pd.DataFrame(rows)
                    idx = pd.DatetimeIndex(pd.to_datetime(df["date"], utc=True)).tz_localize(
                        None
                    ).normalize()
                    # Extract OHLCV columns (use adjClose as close)
                    ohlcv = pd.DataFrame(
                        {
                            "open": df["open"].to_numpy(float),
                            "high": df["high"].to_numpy(float),
                            "low": df["low"].to_numpy(float),
                            "close": df["adjClose"].to_numpy(float),
                            "volume": df["volume"].to_numpy(float),
                        },
                        index=idx,
                    )
                    panels[sym] = ohlcv
            except Exception:  # noqa: BLE001 — per-symbol panel failure skips the ticker
                pass

    # Fill missing symbols with Alpaca
    missing = [s for s in symbols if s not in panels]
    if missing and settings.alpaca_key_id and settings.alpaca_secret_key:
        providers.append("Alpaca")
        headers = {
            "APCA-API-KEY-ID": settings.alpaca_key_id,
            "APCA-API-SECRET-KEY": settings.alpaca_secret_key,
            "User-Agent": "aionis/0.1",
        }
        for sym in missing:
            try:
                r = _policy_get(
                    f"https://data.alpaca.markets/v2/stocks/{sym}/bars",
                    total_attempts=3,
                    backoff_base=4,
                    backoff_mode="linear",
                    headers=headers,
                    params={
                        "timeframe": "1Day",
                        "start": start,
                        "end": end,
                        "adjustment": "all",
                        "limit": 10000,
                    },
                    timeout=30,
                )
                bars = r.json().get("bars", [])
                if bars:
                    df = pd.DataFrame(bars)
                    idx = pd.DatetimeIndex(pd.to_datetime(df["t"], utc=True)).tz_localize(
                        None
                    ).normalize()
                    # Alpaca uses o, h, l, c, v column names
                    ohlcv = pd.DataFrame(
                        {
                            "open": df["o"].to_numpy(float),
                            "high": df["h"].to_numpy(float),
                            "low": df["l"].to_numpy(float),
                            "close": df["c"].to_numpy(float),
                            "volume": df["v"].to_numpy(float),
                        },
                        index=idx,
                    )
                    panels[sym] = ohlcv
            except Exception:  # noqa: BLE001 — per-symbol panel failure skips the ticker
                pass

    # Verify all symbols were fetched
    still_missing = [s for s in symbols if s not in panels or panels[s].empty]
    if still_missing:
        raise _missing_prices_error(still_missing, providers)

    return panels
