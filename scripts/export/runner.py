"""Safe-export runner for the terminal export panels (2026-12-09 split).

The _safe_export guard (HEAD-fingerprint + input-mtime pass-2 skip), the
what-changed delta registry, and the panel_changes writer. Depends one-way
on common (WEB/_stamp/_skip_retain) and gitio (HEAD fingerprints); panel
functions arrive as arguments — runner never imports panels_* (design 2.2).
Move-only cut from export_terminal_data.py."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from export.common import WEB, _skip_retain, _stamp
from export.gitio import _committed_fingerprint, _panel_fingerprint, _panel_fname

# Round 213: per-panel OLD->NEW capture for the "what changed last night"
# view. Every exporter funnels through _safe_export — the wrapper snapshots
# the committed panel's (sha, as_of) before the run and the new one after,
# so the delta strip reflects the REAL committed transition, never a guess.
_EXPORT_DELTAS: list[dict] = []


# B3: pass-2 incremental mode (opt-in via --pass2; --full restores the
# unconditional export). The evening lane runs the exporter TWICE; pass 2
# exists only to pick up caches that finished parsing after pass 1. In
# pass-2 mode an exporter whose on-disk panel ALREADY equals its committed
# HEAD fingerprint AND whose input artifacts (data/cache, runs) are all
# OLDER than the on-disk panel is skipped: nothing has fed it since its
# last write, so a rerun can only reproduce the same bytes. Any input newer
# than the panel (the pct-parse case) forces a real rerun. --full disables
# the skip entirely (the CI default is and stays a full export).
_PASS2_SKIP_UNCHANGED = False
_NEWEST_INPUT_MTIME: float | None = None


def _newest_input_mtime() -> float:
    """Newest mtime across the exporters' input artifact roots (data/cache,
    runs) — computed once per run. 0.0 when the roots are absent (fresh CI
    checkout; irrelevant there, CI never enters pass-2 mode)."""
    global _NEWEST_INPUT_MTIME
    if _NEWEST_INPUT_MTIME is not None:
        return _NEWEST_INPUT_MTIME
    newest = 0.0
    for root in (Path("data/cache"), Path("runs")):
        if not root.is_dir():
            continue
        for p in root.rglob("*"):
            try:
                m = p.stat().st_mtime
            except OSError:
                continue
            if m > newest:
                newest = m
    _NEWEST_INPUT_MTIME = newest
    return newest


def _safe_export(name: str, fn, /, *args, **kwargs):
    """Best-effort guard for the daily CI refresh.

    ``refresh-terminal-data`` runs on a fresh checkout where the gitignored
    research artifacts (``runs/*.parquet`` OOS scores + feature panels and
    ``runs/*.json`` surveys) and some ``data/cache/*.parquet`` caches are absent
    — they regenerate on research cadence, not daily. An exporter whose source is
    missing skips with a log, leaving the tracked ``web/src/data/aionis/*.json``
    at its last committed value. Only ``FileNotFoundError`` is swallowed, so
    genuine bugs still surface. Returns the wrapped call's value, or ``None``.

    Pass-2 mode (``--pass2``): an exporter whose on-disk panel already equals
    its committed HEAD fingerprint and has not been fed by any newer input
    artifact is skipped WITHOUT running (zero-change), while still appearing
    in the what-changed registry (round-214 honesty). ``--full`` wins over
    ``--pass2``."""
    before_sha, before_as_of = _committed_fingerprint(name)
    if _PASS2_SKIP_UNCHANGED:
        cur_sha, cur_as_of = _panel_fingerprint(name)
        fp = WEB / _panel_fname(name)
        if cur_sha and cur_sha == before_sha:
            try:
                panel_mtime = fp.stat().st_mtime
            except OSError:
                panel_mtime = 0.0
            if panel_mtime >= _newest_input_mtime():
                _EXPORT_DELTAS.append({
                    "file": name,
                    "changed": False,
                    "skipped": True,
                    "skip_reason": "pass2-unchanged",
                    "as_of_before": cur_as_of,
                    "as_of_after": cur_as_of,
                    "sha_before": cur_sha,
                    "sha_after": cur_sha,
                })
                print(
                    f"[export-terminal] PASS2-SKIP {name}: on-disk panel == HEAD "
                    f"and no newer input artifact; exporter not run",
                    flush=True,
                )
                return None
    try:
        out = fn(*args, **kwargs)
    except FileNotFoundError as e:
        print(
            f"[export-terminal] SKIP {name}: {e.filename or e} not present "
            f"(research/cache artifact absent on fresh CI checkout; tracked "
            f"JSON retains last-committed value)",
            flush=True,
        )
        # Round 214: a skipped exporter must still appear in the what-changed
        # registry (honest absent-entry — the panel was retained, not ran);
        # otherwise n_tracked undercounts and retained panels are invisible.
        _EXPORT_DELTAS.append({
            "file": name,
            "changed": False,
            "skipped": True,
            "as_of_before": before_as_of,
            "as_of_after": before_as_of,
            "sha_before": before_sha or None,
            "sha_after": before_sha or None,
        })
        return None
    after_sha, after_as_of = _panel_fingerprint(name)
    _EXPORT_DELTAS.append({
        "file": name,
        "changed": before_sha != after_sha,
        "as_of_before": before_as_of,
        "as_of_after": after_as_of,
        "sha_before": before_sha or None,
        "sha_after": after_sha or None,
    })
    return out


def export_panel_changes() -> None:
    """Round 213 — the "what changed last night" registry (display-only).

    Persists the per-panel OLD->NEW transitions captured by _safe_export
    during this run: which panels changed, as_of before/after, short shas.
    Written AFTER every exporter (registered last in main()); regenerated
    wholesale each run (idempotent — a re-run with unchanged panels records
    changed=false everywhere, honestly). Consumers render the delta strip;
    the ledger-of-record stays runs/ + git history — this is the human view.
    """
    if not _EXPORT_DELTAS:
        _skip_retain("panel_changes", "no exporter ran (fresh checkout?)")
        return
    changed = [d for d in _EXPORT_DELTAS if d["changed"]]
    advanced = [
        d for d in changed if d["as_of_after"] and d["as_of_after"] != d["as_of_before"]
    ]
    payload = {
        "status": "ok",
        "as_of": datetime.now().date().isoformat(),
        "n_tracked": len(_EXPORT_DELTAS),
        "n_changed": len(changed),
        "n_as_of_advanced": len(advanced),
        "changes": _EXPORT_DELTAS,
        "methodology": (
            "Per-panel committed-transition registry captured by the export "
            "wrapper (sha256[:12] + as_of before/after each exporter run). "
            "changed=false means byte-identical this run (honest no-op). "
            "Display-only view over git history; the audit trail of record "
            "is runs/ + the repository itself."
        ),
    }
    (WEB / "panel_changes.json").write_text(
        json.dumps(_stamp(payload), indent=2, allow_nan=False)
    )
    print(
        f"[export-terminal] panel_changes: {len(changed)}/{len(_EXPORT_DELTAS)} "
        f"panels changed this run ({len(advanced)} as_of advanced)",
        flush=True,
    )
