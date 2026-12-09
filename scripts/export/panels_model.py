"""Frozen-research-artifact / ledger-lineage panels (2026-12-09 monolith
split, move-only).

E+F clusters + headline provenance (design 2.1): model_card,
model_inventory (genealogy reconciliation), provider_vintage,
ic_deciles, horizon_robustness, headline_provenance. Read-only over
runs/results/ + runs/ledger.jsonl; panels import the shared kernel from
export.common.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path

import pandas as pd

from export.common import (
    WEB,
    _find_climax_row,
    _read_ledger_rows,
    _stamp,
)

# --- model card (machine-readable card of the frozen confirmatory model) ------
#
# TASK-H4: the frozen modeling metadata (feature table, hyperparameters, seeds,
# CV scheme, library versions, input hashes, ledger chain) is scattered across
# gitignored runs/results/<sig>/ artifacts; the card lifts it into ONE
# machine-readable, hash-pinned, browser-renderable document aligned with the
# model-card / datasheets reporting tradition (design:
# reports/design/2026-08-29-model-card-design.md).

MODEL_CARD_VERSION = "v1"

# Where the card's frozen artifacts live (the confirmatory run dirs, named by
# their own config_sig — never hardcoded, always resolved via the ledger).
_CARD_RESULTS_ROOT = Path("runs/results")
# The pre-registered claim document the intended_use section cites (content
# sha — the doc itself is the claim source of record).
_CARD_PREREG_DOC = "docs/track-c-preregistration.md"
# Headline fields embedded VERBATIM from metrics.json (byte-identical values;
# the card never recomputes a result).
_CARD_RESULT_FIELDS = (
    "combined_ic",
    "ci_lo",
    "ci_hi",
    "p",
    "n_months",
    "verdict",
    "sesoi",
    "config_sig_short",
    "ledger_row",
)
# Determinism-relevant frozen_params lifted into model.determinism (H6: all
# seeds pinned, single-threaded). Absent keys are honest nulls.
_CARD_DETERMINISM_KEYS = (
    "random_state",
    "bagging_seed",
    "feature_fraction_seed",
    "drop_seed",
    "n_jobs",
)


def _sha256_file_raw(path: Path) -> str:
    """sha256 over the file's raw bytes (run artifacts, written once)."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _sha256_file_lf(path: Path) -> str:
    """sha256 over the file's canonical LF bytes (git-blob form).

    Tracked text files can be re-checked-out with CRLF on Windows worktrees
    (the same false-positive class as the ledger sha pins); normalizing to LF
    compares against the blob form every freeze-time hash was computed on.
    """
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _sha256_line(line: str) -> str:
    """sha256 over one raw ledger line's text (export_research_dossier convention)."""
    return hashlib.sha256(line.encode("utf-8")).hexdigest()


def export_model_card(*, allow_uv_lock_drift: bool = False) -> None:
    """Export ``model_card.json`` — the frozen confirmatory model's card.

    Byte-stable, zero-clock panel (no ``snapshot_ts``, no ``now()``): every
    value is machine-read verbatim from pinned artifacts, so consecutive
    exports of unchanged artifacts are byte-identical. Output is LF.

    Run resolution (no hardcoded directory name): scan the tracked ledger's
    ``confirmatory:first`` rows in chronological order and take the first whose
    ``config_sig`` resolves to a local ``runs/results/<sig>/meta.json`` whose
    own ``config_sig`` equals the ledger sig (mismatch = wrong/corrupted dir →
    raise). Locally absent artifacts (fresh CI) → ``FileNotFoundError`` so
    ``_safe_export`` skips and the tracked JSON retains its last committed
    value. The results section always embeds the tracked headline
    ``metrics.json`` verbatim — its own ``config_sig_short``/``ledger_row``
    fields are the embedded values' trace labels.

    Self-checks: (a) ledger sig vs ``meta.json.config_sig`` — raise on
    mismatch; (b) frozen ``uv_lock_sha256`` vs the repo ``uv.lock`` recomputed
    sha — raise on drift unless ``allow_uv_lock_drift=True`` (a deliberate,
    disclosed regeneration; the card then carries both hashes + a drift note).
    Regenerate via the canonical one-liner (see provenance.regen_command in
    the committed card for the exact string).
    """
    rows = _read_ledger_rows()
    if not rows:
        raise FileNotFoundError(
            "runs/ledger.jsonl (tracked ledger absent; tracked JSON retains "
            "last-committed value)"
        )
    ledger_lines = Path("runs/ledger.jsonl").read_text(encoding="utf-8").splitlines()

    # --- resolve the confirmatory run: first result row with local artifacts --
    result_lineno: int | None = None
    result_rec: dict | None = None
    sig: str | None = None
    run_dir: Path | None = None
    for lineno, rec in rows:
        if rec.get("event") != "confirmatory:first":
            continue
        cand_sig = str(rec.get("config_sig") or "")
        if not cand_sig:
            continue
        cand_dir = _CARD_RESULTS_ROOT / cand_sig
        if not (cand_dir / "meta.json").exists():
            continue  # artifacts not present locally — keep scanning
        result_lineno, result_rec, sig, run_dir = lineno, rec, cand_sig, cand_dir
        break
    if sig is None or run_dir is None or result_rec is None or result_lineno is None:
        raise FileNotFoundError(
            f"{_CARD_RESULTS_ROOT}/<confirmatory config_sig>/ (no confirmatory "
            "ledger row's frozen artifacts present locally; tracked JSON "
            "retains last-committed value)"
        )

    # --- self-check (a): the directory must BE this sig's run -----------------
    meta_path = run_dir / "meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    if meta.get("config_sig") != sig:
        raise ValueError(
            f"model card: {meta_path} config_sig={meta.get('config_sig')!r} != "
            f"ledger confirmatory sig {sig!r} — wrong/corrupted run directory"
        )
    cfg_path = run_dir / "config.json"
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))  # missing → SKIP

    # --- results: verbatim headline embed (its own trace labels ride along) ---
    metrics_path = WEB / "metrics.json"
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    results = {field: metrics.get(field) for field in _CARD_RESULT_FIELDS}

    # --- self-check (b): frozen uv_lock sha vs the repo's current lock -------
    frozen_uv = cfg.get("uv_lock_sha256")
    uv_current = _sha256_file_lf(Path("uv.lock"))
    uv_match = frozen_uv == uv_current if isinstance(frozen_uv, str) else None
    if uv_match is False and not allow_uv_lock_drift:
        raise ValueError(
            f"model card: uv.lock recomputed sha256 {uv_current} != frozen "
            f"config uv_lock_sha256 {frozen_uv} — dependency lock drifted since "
            "the freeze; regenerate with allow_uv_lock_drift=True to disclose "
            "the drift explicitly"
        )

    prereg_sha = _sha256_file_lf(Path(_CARD_PREREG_DOC))

    # --- governance: the freeze→result ledger chain of THIS card's sig --------
    freeze: tuple[int, dict] | None = None
    for lineno, rec in rows:
        if (
            lineno < result_lineno
            and rec.get("event") == "config_committed"
            and (rec.get("config_sig") or "") == sig
        ):
            freeze = (lineno, rec)  # last freeze row before its result (append-only)
    versions = cfg.get("versions") if isinstance(cfg.get("versions"), dict) else None
    frozen_params = (
        cfg.get("frozen_params")
        if isinstance(cfg.get("frozen_params"), dict)
        else None
    )
    feature_cols = cfg.get("feature_cols") if isinstance(cfg.get("feature_cols"), list) else None

    payload = {
        "model_card_version": MODEL_CARD_VERSION,
        "identity": {
            "phase": result_rec.get("phase"),
            "config_sig": sig,
            "config_sig_short": sig[:8],
            "results_dir": f"{_CARD_RESULTS_ROOT.as_posix()}/{sig}",
            "aionis_version": meta.get("aionis_version"),
            "schema": meta.get("schema"),
            "h6_deterministic": (
                meta.get("h6_deterministic")
                if isinstance(meta.get("h6_deterministic"), bool)
                else None
            ),
            "run_ts": meta.get("ts"),
        },
        "intended_use": {
            "primary_use": (
                "Display-layer documentation of the frozen confirmatory model: "
                "a pre-registered, two-tailed, null-expected rank-IC claim whose "
                "config was committed to the append-only ledger before any "
                "out-of-sample metric was observed. The card exists for "
                "transparency and reproducibility inspection, not for "
                "performance advertisement."
            ),
            "display_only": True,
            "not_investment_advice": True,
            "out_of_scope": (
                "Not a trading signal and not investment advice; null results "
                "with tight confidence intervals are the intended outcome of "
                "the protocol, and a null verdict must never be re-run toward "
                "significance."
            ),
            "prereg": {
                "path": _CARD_PREREG_DOC,
                "sha256": prereg_sha,
                "sid": "S6",
            },
        },
        "data": {
            "fund_sha256": cfg.get("fund_sha256"),
            "prices_sha256": cfg.get("prices_sha256"),
            "membership_sha256": cfg.get("membership_sha256"),
            "end_lag_months": cfg.get("end_lag_months"),
            "feature_cols": feature_cols,
            "feature_cols_n": len(feature_cols) if feature_cols is not None else None,
            "universe_note": (
                "Universe membership is point-in-time (resolved as-of each "
                "historical panel date, never a today snapshot); fundamentals "
                "enter via filing dates. The input sha256 pins identify the "
                "exact frozen data artifacts behind the feature table."
            ),
        },
        "model": {
            "learner": "lightgbm" if isinstance(versions, dict) and "lightgbm" in versions else None,
            "learner_version": versions.get("lightgbm") if isinstance(versions, dict) else None,
            "versions": versions,
            "frozen_params": frozen_params,
            "determinism": (
                {k: (frozen_params or {}).get(k) for k in _CARD_DETERMINISM_KEYS}
                if frozen_params is not None
                else None
            ),
        },
        "evaluation_protocol": {
            "cv_scheme": cfg.get("cv_scheme"),
            "horizon": cfg.get("horizon"),
            "n_splits": cfg.get("n_splits"),
            "embargo_sessions": cfg.get("embargo_sessions"),
        },
        "results": {
            "source": "web/src/data/aionis/metrics.json",
            "note": (
                "Headline values embedded verbatim from metrics.json (the "
                "site's live projection of the confirmatory climax ledger row); "
                "config_sig_short and ledger_row are the embedded values' own "
                "trace labels and may reference a newer confirmatory run than "
                "this card's frozen model artifacts."
            ),
            **results,
        },
        "governance": {
            "ledger_freeze_row": (
                {
                    "row": freeze[0],
                    "ts": freeze[1].get("ts"),
                    "line_sha256": _sha256_line(ledger_lines[freeze[0] - 1]),
                    "sid": "S3",
                }
                if freeze is not None
                else None
            ),
            "ledger_result_row": {"row": result_lineno, "sid": "S4"},
            "contract_note": (
                "The config_committed row precedes the result row sharing its "
                "sha256 — the anti-leakage ordering, verifiable against "
                "runs/ledger.jsonl."
            ),
            "uv_lock_sha256": frozen_uv,
            "uv_lock_recomputed_sha256": uv_current,
            "uv_lock_match": uv_match,
            # Note only on a MEASURED drift (False); match=True and a missing
            # frozen value (None → nothing to compare) both stay honestly null.
            "uv_lock_note": (
                (
                    "Dependency lock drifted since the freeze (later repo lanes "
                    "added dependencies); the frozen training environment stays "
                    "pinned by uv_lock_sha256 and versions. The current lock "
                    "hash is embedded beside it for honest comparison."
                )
                if uv_match is False
                else None
            ),
        },
        "provenance": {
            "generated_by": (
                "scripts/export_terminal_data.py::export_model_card "
                f"(model_card_version {MODEL_CARD_VERSION})"
            ),
            "regen_command": (
                "uv run python -c \"import sys; sys.path.insert(0,'scripts'); "
                "import export_terminal_data as m; m._safe_export('model_card', "
                'm.export_model_card)"'
            ),
            "byte_stability": (
                "Zero-clock panel: no snapshot timestamp and no wall-clock "
                "reads; every value is machine-read verbatim from the pinned "
                "artifacts, so consecutive exports of unchanged artifacts are "
                "byte-identical. Output is LF."
            ),
            "sources": [
                {
                    "sid": "S1",
                    "type": "frozen artifact",
                    "locator": f"{run_dir.as_posix()}/config.json",
                    "integrity": f"sha256:{_sha256_file_raw(cfg_path)} (file bytes)",
                    "role": (
                        "frozen model configuration: feature table, "
                        "hyperparameters, CV scheme, library versions, input "
                        "hashes"
                    ),
                },
                {
                    "sid": "S2",
                    "type": "frozen artifact",
                    "locator": f"{run_dir.as_posix()}/meta.json",
                    "integrity": f"sha256:{_sha256_file_raw(meta_path)} (file bytes)",
                    "role": "run identity (config_sig / schema / H6 / version / ts)",
                },
                {
                    "sid": "S3",
                    "type": "ledger row",
                    "locator": (
                        f"runs/ledger.jsonl line {freeze[0]}"
                        if freeze is not None
                        else "runs/ledger.jsonl (freeze row absent locally)"
                    ),
                    "integrity": (
                        f"sha256:{_sha256_line(ledger_lines[freeze[0] - 1])} "
                        "(line text)"
                        if freeze is not None
                        else None
                    ),
                    "role": "config_committed freeze row (ts + line sha + line number)",
                },
                {
                    "sid": "S4",
                    "type": "ledger row",
                    "locator": f"runs/ledger.jsonl line {result_lineno}",
                    "integrity": (
                        f"sha256:{_sha256_line(ledger_lines[result_lineno - 1])} "
                        "(line text)"
                    ),
                    "role": "confirmatory:first result row for this card's config_sig",
                },
                {
                    "sid": "S5",
                    "type": "panel",
                    "locator": "web/src/data/aionis/metrics.json",
                    "integrity": (
                        "verbatim value embed (results section); the source "
                        "file carries a snapshot_ts clock, so no file hash is "
                        "pinned"
                    ),
                    "role": "headline results (IC / CI / p / n / verdict / SESOI / sig / row)",
                },
                {
                    "sid": "S6",
                    "type": "repo doc",
                    "locator": _CARD_PREREG_DOC,
                    "integrity": f"sha256:{prereg_sha} (LF bytes)",
                    "role": "pre-registered claim cited by intended_use",
                },
                {
                    "sid": "S7",
                    "type": "repo file",
                    "locator": "uv.lock",
                    "integrity": f"sha256:{uv_current} (LF bytes)",
                    "role": (
                        "current dependency lock hash, compared against the "
                        "frozen uv_lock_sha256"
                    ),
                },
            ],
        },
    }
    (WEB / "model_card.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
        newline="\n",
    )


MODEL_INVENTORY_VERSION = "v3"

# TASK-H6 genealogy parsing: the pre-registered explicit-supersede regex
# (case-insensitive, verbatim per the task spec) and the generic ledger-row
# reference used for the honest ledger-sequence kind.
_SUPERSEDE_RE = re.compile(r"Supersedes\s+#(\d+)", re.IGNORECASE)
_LEDGER_ROW_REF_RE = re.compile(r"#(\d+)")
# Hard-coded excerpt truncation (~200 chars of verbatim ledger text; never
# paraphrased — a truncated quote stays the ledger's own words).
_GENEALOGY_EXCERPT_CHARS = 200


def _inv_amendment_decl(rec: dict) -> str | None:
    """A config_committed row's row-level amendment declaration, or None.

    Two ledger shapes carry one: the top-level ``amends`` string (the
    ledger-row-level amendment record — track_c #47/#48 pattern) and
    ``config.amendment`` (the config-level amendment note carrying the
    explicit Supersedes declaration — track_adaptive #52/#53 pattern). A
    ``amends`` string nested inside the frozen config BODY (track_b #41/#42
    — provenance narration bound to the config payload, alongside numeric
    ``amends_row``/``companion_to_row`` pointers) is config bookkeeping, not
    a row-level replacement declaration, and never makes a row a chain link.
    """
    config = rec.get("config")
    for candidate in (
        rec.get("amends"),
        config.get("amendment") if isinstance(config, dict) else None,
    ):
        if isinstance(candidate, str) and candidate.strip():
            return candidate
    return None


def _inv_result_digest(
    sig: str, rows: list[tuple[int, dict]]
) -> dict | None:
    """Inventory v3: a resulted link's outcome digest, from the first honest
    source available — the frozen run's differential.json (source=
    ``"differential"``) when the directory is local, else the ledger
    ``confirmatory:first`` result row itself (source=``"ledger_row"``;
    track_c climax keeps its numbers in the flat row payload, not a
    differential.json). Only fields that verbatim-exist are filled; the
    rest are honest nulls. Unresulted sig → None.
    """
    diff = _inv_read_diff(_CARD_RESULTS_ROOT / sig) if sig else None
    if diff is not None:
        return {"source": "differential", **diff}
    for _lineno, rec in rows:
        if rec.get("event") == "confirmatory:first" and str(
            rec.get("config_sig") or ""
        ) == sig:
            cic = rec.get("combined_ic")
            if isinstance(cic, dict):
                return {
                    "source": "ledger_row",
                    "mean_diff": _inv_round6(cic.get("mean")),
                    "ci_lo": None,
                    "ci_hi": None,
                    "dm_p_mbb": _inv_round6(cic.get("p_hac")),
                    "null_holds": None,
                }
            return None
    return None


def _inv_chains(
    rows: list[tuple[int, dict]], confirmed: set[str]
) -> tuple[list[dict], list[str]]:
    """Derive supersession chains from config_committed rows (pure ledger
    projection — TASK-H6).

    config_committed rows are grouped by phase in ledger order (first-row
    order groups the output). A group of ≥2 rows is a chain only when EVERY
    row after the first declares a backward reference resolving to an
    earlier row of the SAME group:

    - ``kind="explicit-supersede"`` — its declaration text matches the
      pre-registered ``Supersedes #NN`` regex (case-insensitive);
    - ``kind="ledger-sequence"`` — otherwise, the top-level ``amends``
      string references ``#NN``: honestly an inferred ledger-order
      evolution, NOT an explicit supersession claim.

    Groups whose later rows carry no row-level declaration (same-claim arm
    variants, single-row phases) are NOT chains and never appear here. Each
    link's ``amendment_excerpt`` is that row's own declaration text,
    verbatim-truncated (head rows declare nothing → honest null); ``resulted``
    is whether the sig has a confirmatory:first row or a local frozen
    directory. Returns ``(chains, chain_row_ts)`` — the ts values the chains
    cover, so ``as_of`` spans every row the inventory derives from.
    """
    by_phase: dict[str, list[tuple[int, dict]]] = {}
    for lineno, rec in rows:
        if rec.get("event") == "config_committed":
            by_phase.setdefault(str(rec.get("phase")), []).append((lineno, rec))

    chains: list[dict] = []
    chain_ts: list[str] = []
    for phase, group in by_phase.items():
        if len(group) < 2:
            continue  # single-row group: nothing to supersede — no chain
        member_rows = {lineno for lineno, _ in group}
        links: list[dict] = []
        kinds: list[str] = []
        for idx, (lineno, rec) in enumerate(group):
            explicit = False
            sequential = False
            if idx > 0:
                decl = _inv_amendment_decl(rec)
                if decl is not None:
                    match = _SUPERSEDE_RE.search(decl)
                    if match:
                        ref = int(match.group(1))
                        explicit = ref in member_rows and ref < lineno
                    if not explicit and isinstance(rec.get("amends"), str):
                        sequential = any(
                            int(m.group(1)) in member_rows and int(m.group(1)) < lineno
                            for m in _LEDGER_ROW_REF_RE.finditer(rec["amends"])
                        )
                if not (explicit or sequential):
                    links = []  # un-declared row: the group is not a chain
                    break
                kinds.append("explicit-supersede" if explicit else "ledger-sequence")
            excerpt = _inv_amendment_decl(rec)
            links.append({
                "row": lineno,
                "config_sig": str(rec.get("config_sig") or ""),
                "ts": rec.get("ts"),
                "amendment_excerpt": (
                    excerpt[:_GENEALOGY_EXCERPT_CHARS] if excerpt is not None else None
                ),
                "resulted": False,  # filled after the link exists (sig known)
            })
        if not links:
            continue
        for link in links:
            sig = link["config_sig"]
            link["resulted"] = sig in confirmed or (
                bool(sig) and _inv_read_meta(_CARD_RESULTS_ROOT / sig, sig) is not None
            )
            # Inventory v3 (genealogy result digests): a resulted link carries
            # its outcome digest — differential.json verbatim when local, else
            # the ledger confirmatory row's own numbers (source-tagged). The
            # decision chain now reads straight through to outcomes;
            # non-resulted (or unverifiable) links carry an honest null.
            link["result_digest"] = (
                _inv_result_digest(sig, rows) if link["resulted"] else None
            )
        chains.append({
            "phase": phase,
            # A single explicit declaration makes the chain explicit; a mixed
            # chain is reported by its strongest (declared) evidence.
            "kind": (
                "explicit-supersede"
                if "explicit-supersede" in kinds
                else "ledger-sequence"
            ),
            "links": links,
        })
        chain_ts.extend(str(link["ts"]) for link in links if link["ts"])
    return chains, chain_ts

# Diff fields lifted verbatim from each frozen run's differential.json (key
# names verified against the real artifacts: mean_diff/ci_lo/ci_hi/dm_p_mbb
# are present on all four frozen directories; null_holds is NOT — a missing
# key is an honest null, never guessed).
_INV_DIFF_FIELDS = ("mean_diff", "ci_lo", "ci_hi", "dm_p_mbb")


def _inv_round6(v: object) -> float | None:
    """6-dp rounded float, or an honest None (non-numeric / non-finite)."""
    if isinstance(v, bool) or not isinstance(v, int | float):
        return None
    return round(float(v), 6) if math.isfinite(v) else None


def _inv_read_meta(run_dir: Path, sig: str) -> dict | None:
    """Read a frozen run's meta.json (readable AND this sig's own) or None.

    ``None`` covers both "directory not on this machine" and "meta.json not
    readable" — honest unknown either way. A parseable meta whose config_sig
    disagrees with the ledger sig is a wrong/corrupted directory → raise
    (the model-card guard): never silently attach another run's identity to a
    ledger row.
    """
    meta_path = run_dir / "meta.json"
    if not meta_path.exists():
        return None
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(meta, dict):
        return None
    if meta.get("config_sig") != sig:
        raise ValueError(
            f"model inventory: {meta_path} config_sig={meta.get('config_sig')!r} "
            f"!= ledger sig {sig!r} — wrong/corrupted run directory"
        )
    return meta


def _inv_read_diff(run_dir: Path) -> dict | None:
    """Lift a frozen run's differential.json (absent / unreadable → None)."""
    diff_path = run_dir / "differential.json"
    if not diff_path.exists():
        return None
    try:
        raw = json.loads(diff_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(raw, dict):
        return None
    null_holds = raw.get("null_holds")
    return {
        **{field: _inv_round6(raw.get(field)) for field in _INV_DIFF_FIELDS},
        "null_holds": null_holds if isinstance(null_holds, bool) else None,
    }


def export_model_inventory() -> None:
    """Export ``model_inventory.json`` — the SR 11-7 style model inventory.

    TASK-H5: H4's card documents THE confirmatory model; the inventory lists
    EVERY ``confirmatory:first`` run in the tracked ledger (B/C/D/E1/track_c),
    each reconciled against its frozen ``runs/results/<config_sig>/``
    directory: freeze row (the config_committed sharing the sig, before the
    result — the anti-leakage ordering), result row + ts, and — when the
    directory is on this machine — meta.json's H6 flag / aionis_version /
    run ts plus differential.json's diff fields. Config-committed rows whose
    sig has NO confirmatory:first run and NO local directory are listed
    honestly as ``config_only`` (superseded or directory not retained — the
    reason is never guessed).

    TASK-H6 (inventory v2): the payload also carries ``chains`` — the
    modeling-decision genealogy derived purely from the same ledger scan.
    config_committed rows grouped by phase form a supersession chain only
    when every row after the first declares a backward reference into its
    own group: an explicit ``Supersedes #NN`` (case-insensitive) in the
    amendment declaration → ``explicit-supersede``, otherwise a top-level
    ``amends`` row reference → the honestly-inferred ``ledger-sequence``.
    Groups without row-level declarations (arm variants, single-row phases)
    never appear. Excerpts are verbatim ledger text truncated at a fixed
    200 chars; ``resulted`` flags sigs with a confirmatory:first run or a
    local frozen directory.

    READ-ONLY over ``runs/``; zero-clock (every timestamp is machine-read
    from the ledger or meta.json — no ``now()``, no ``snapshot_ts``), so
    consecutive exports of unchanged artifacts are byte-identical. Output is
    LF. Numbers round to 6 dp; missing pieces are honest nulls. Absent a
    ledger (fresh CI) or any confirmatory row → ``FileNotFoundError`` so
    ``_safe_export`` skips and the tracked JSON retains its committed value.
    """
    rows = _read_ledger_rows()
    if not rows:
        raise FileNotFoundError(
            "runs/ledger.jsonl (tracked ledger absent; tracked JSON retains "
            "last-committed value)"
        )

    # --- confirmatory runs: every confirmatory:first row, ledger order -------
    runs: list[dict] = []
    relevant_ts: list[str] = []  # ledger ts of every row the inventory covers
    for lineno, rec in rows:
        if rec.get("event") != "confirmatory:first":
            continue
        sig = str(rec.get("config_sig") or "")
        freeze: tuple[int, dict] | None = None
        for flineno, frec in rows:
            if (
                flineno < lineno
                and frec.get("event") == "config_committed"
                and (frec.get("config_sig") or "") == sig
            ):
                freeze = (flineno, frec)  # append-only → last freeze before result
        meta = _inv_read_meta(_CARD_RESULTS_ROOT / sig, sig) if sig else None
        runs.append({
            "phase": rec.get("phase"),
            "config_sig": sig,
            "freeze_row": freeze[0] if freeze else None,
            "freeze_ts": freeze[1].get("ts") if freeze else None,
            "result_row": lineno,
            "result_ts": rec.get("ts"),
            "local_dir_present": meta is not None,
            "h6_deterministic": (
                meta.get("h6_deterministic")
                if meta is not None and isinstance(meta.get("h6_deterministic"), bool)
                else None
            ),
            "aionis_version": meta.get("aionis_version") if meta is not None else None,
            "run_ts": meta.get("ts") if meta is not None else None,
            "diff": _inv_read_diff(_CARD_RESULTS_ROOT / sig) if meta is not None else None,
        })
        for ts in (rec.get("ts"), freeze[1].get("ts") if freeze else None):
            if ts:
                relevant_ts.append(str(ts))
    if not runs:
        raise FileNotFoundError(
            "runs/ledger.jsonl: no confirmatory:first rows (tracked JSON "
            "retains last-committed value)"
        )

    # --- config-only commits: honest listing, reason never guessed -----------
    confirmed = {r["config_sig"] for r in runs if r["config_sig"]}
    config_only: list[dict] = []
    for lineno, rec in rows:
        if rec.get("event") != "config_committed":
            continue
        sig = str(rec.get("config_sig") or "")
        if sig in confirmed:
            continue  # this row IS a confirmatory run's freeze row
        if sig and _inv_read_meta(_CARD_RESULTS_ROOT / sig, sig) is not None:
            continue  # frozen artifacts exist locally — not "no local directory"
        config_only.append({
            "phase": rec.get("phase"),
            "config_sig": sig,
            "row": lineno,
            "ts": rec.get("ts"),
        })
        if rec.get("ts"):
            relevant_ts.append(str(rec["ts"]))

    # Three-valued aggregate over the diff null_holds actually carried: True
    # only when every present flag holds, False when any explicitly breaks,
    # null when no diff carries the flag (honest unknown — the current frozen
    # directories' differential.json files do not record null_holds).
    holds = [
        r["diff"]["null_holds"]
        for r in runs
        if r["diff"] is not None and r["diff"]["null_holds"] is not None
    ]
    if holds and all(holds):
        all_null_holds: bool | None = True
    elif any(h is False for h in holds):
        all_null_holds = False
    else:
        all_null_holds = None

    # --- decision genealogy: supersession chains over the same ledger --------
    chains, chain_ts = _inv_chains(rows, confirmed)
    relevant_ts.extend(chain_ts)

    payload = {
        "model_inventory_version": MODEL_INVENTORY_VERSION,
        "status": "ok",
        # Newest relevant LEDGER row ts (freeze/result/config-only rows the
        # inventory covers) — the registration as_of reads this field.
        "as_of": max(relevant_ts) if relevant_ts else None,
        "runs": runs,
        "config_only": config_only,
        "chains": chains,
        "summary": {
            "n_confirmatory_runs": len(runs),
            "n_local_dirs": sum(1 for r in runs if r["local_dir_present"]),
            "n_config_only": len(config_only),
            "all_null_holds": all_null_holds,
        },
        "notes": (
            "SR 11-7 style model inventory: every confirmatory:first run in "
            "the tracked ledger reconciled against its frozen run directory "
            "(freeze→result row chain, H6 flag, differential), with "
            "config-only commits listed honestly. runs/ is read-only; a "
            "missing local directory is honest unknown, not absence — the "
            "ledger row still proves the config was committed before any "
            "result was observed."
        ),
        "provenance": {
            "generated_by": (
                "scripts/export_terminal_data.py::export_model_inventory "
                f"(model_inventory_version {MODEL_INVENTORY_VERSION})"
            ),
            "regen_command": (
                "uv run python -c \"import sys; sys.path.insert(0,'scripts'); "
                "import export_terminal_data as m; m._safe_export("
                "'model_inventory', m.export_model_inventory)\""
            ),
            "byte_stability": (
                "Zero-clock panel: no snapshot timestamp and no wall-clock "
                "reads; every value is machine-read verbatim from the tracked "
                "ledger and the frozen run artifacts, so consecutive exports "
                "of unchanged artifacts are byte-identical. Output is LF."
            ),
        },
    }
    (WEB / "model_inventory.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
        newline="\n",
    )


def export_provider_vintage() -> None:
    """Export ``provider_vintage.json`` — the LLM provider's knowledge vintage.

    P1-5 (vintage discipline, CI-ized): machine-reads the FROZEN contracts
    config (provider_cutoff + policy + its provenance note), the committed
    probe artifact (the dual-blind boundary estimate the cutoff was derived
    from), and the latest COMMITTED drift-check verdict (a deliberate copy at
    reports/evidence/provider-cutoff-drift.json — absent until a conclusive
    check is committed, honestly null then). Zero-clock: every value is read
    verbatim from committed files, so unchanged inputs export byte-identical;
    the panel advances only on a deliberate probe/doc commit. Output is LF.
    """
    import re as _re

    contracts = Path("config/e3_live_contracts.yaml")
    txt = contracts.read_text(encoding="utf-8")
    m = _re.search(r'^\s*provider_cutoff:\s*"?(\d{4}-\d{2}-\d{2})"?', txt, _re.M)
    cutoff = m.group(1) if m else None
    m_block = _re.search(r'^\s*block_on_unknown:\s*(true|false)', txt, _re.M)
    block_on_unknown = m_block.group(1) == "true" if m_block else None

    probe = None
    probe_path = Path("reports/evidence/provider-cutoff-probe.json")
    if probe_path.exists():
        p = json.loads(probe_path.read_text(encoding="utf-8"))
        probe = {
            "model": p.get("model"),
            "boundary": p.get("boundary_estimate"),
            "method": p.get("method"),
        }

    drift = None
    drift_path = Path("reports/evidence/provider-cutoff-drift.json")
    if drift_path.exists():
        d = json.loads(drift_path.read_text(encoding="utf-8"))
        drift = {
            "status": d.get("status"),
            "note": d.get("note"),
            "frozen_cutoff_at_check": d.get("frozen_cutoff"),
            "method": d.get("method"),
        }

    payload = {
        "panel": "provider_vintage",
        "provider": "glm",
        "provider_cutoff": cutoff,
        "cutoff_provenance": (
            "empirical-probe-v1 (dual-blind dated-event ladder; NOT a vendor "
            "declaration) — frozen in config/e3_live_contracts.yaml"
            if cutoff else None
        ),
        "block_on_unknown": block_on_unknown,
        "probe_artifact": probe,
        "latest_drift_check": drift,
        "drift_discipline": (
            "Monthly 3-call drift alarm in .github/workflows/vintage-probe.yml "
            "(anchor forgotten / control fabricated / inconclusive -> red; "
            "post-cutoff learned -> green + amend note). A safe-drift result "
            "must be followed by an EXPLICIT contracts amendment, never a "
            "silent value change."
        ),
        "leakage_note": (
            "The pinned LLM never produces signal inside frozen OOS phases "
            "(all four claims are zero-LLM); the vintage gate exists for the "
            "E2/E3 causal-edge lanes where provider knowledge could leak "
            "into backtests."
        ),
    }
    (WEB / "provider_vintage.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
        newline="\n",
    )


_DECILE_SCORES = Path("runs/track_c_confirmatory_oos_scores.parquet")
_DECILE_PANELS: dict[str, Path] = {
    "us": Path("data/cache/track_b_panel.parquet"),
    "cn": Path("data/cache/cn_price_panel.parquet"),
}


def export_ic_deciles() -> None:
    """Export ``ic_deciles.json`` — R1-full decile monotonicity (display-only).

    P1-6 (adjudicated GO 2026-09-02). For each frozen (month, region) OOS
    score cross-section: rank scores into ten equal-count deciles (D1 = lowest
    scores … D10 = highest) and report each decile's mean realized forward
    return over the NEXT h=21 sessions — the SAME frozen close-to-close
    convention as the training label ``y_fwd_ret``
    (``aionis.features.selection_panel.forward_returns``, close[t+21]/close[t]
    − 1), computed from the SAME research price panels the frozen run read
    (``data/cache/track_b_panel.parquet`` US / ``cn_price_panel.parquet`` CN).
    This is the alignment engineering the P1-6 gate demanded: no new return
    path, no next-open, no re-derivation — the monotonicity readout is
    arithmetically comparable to the frozen IC the headline aggregates.

    Honesty guards: a (month, region) whose forward-return window is not yet
    fully realized at the panel's edge, or with < 30 names (deciles of < 3),
    or a degenerate (all-equal) score cross-section, is reported with
    ``realized: false`` and per-decile returns honestly null — never dropped
    (the display shows the frozen surface's true extent). Per (month, region)
    the row also carries a Spearman-style monotonicity summary: mean(D10) −
    mean(D1) and the count of adjacent-decile increases (out of 9). Rows sort
    by month ascending then region lexicographic; floats round to 6 decimals
    for byte-stable output. Zero-clock; no snapshot timestamp.
    """
    from aionis.features.selection_panel import forward_returns

    H = 21
    MIN_NAMES = 30
    scores_path = _DECILE_SCORES
    df = pd.read_parquet(scores_path)
    df["date"] = pd.to_datetime(df["date"])

    region_panels = dict(_DECILE_PANELS)
    fwd_wide: dict[str, pd.DataFrame] = {}
    for region, pp in region_panels.items():
        if not pp.exists():
            continue
        panel = pd.read_parquet(pp)
        if "close" in panel.columns:
            # US research panel: rebuild the wide close matrix on the panel's
            # session grid, then apply the FROZEN forward-return function
            # verbatim (alignment guarantee).
            close = panel.pivot_table(index="date", columns="ticker",
                                      values="close", aggfunc="last")
            fwd_wide[region] = forward_returns(close, H)
        elif "forward_return_h" in panel.columns:
            # CN research panel: the builder already computed the label with
            # the SAME frozen forward_returns function (see
            # scripts/build_cn_price_panel.py) — consuming the frozen column
            # verbatim is the same convention with one less re-derivation.
            fwd_wide[region] = panel.pivot_table(
                index="date", columns="ticker",
                values="forward_return_h", aggfunc="last",
            )

    rows: list[dict] = []
    for (date, region), g in df.groupby(["date", "region"], sort=True):
        scores = g.set_index("ticker")["score"].astype(float)
        fw = fwd_wide.get(region)
        realized = False
        decile_rets: list[float | None] = [None] * 10
        if fw is not None and date in fw.index:
            # forward_returns row t IS the h-session return from t
            # (close[t+h]/close[t]-1), so the score date's OWN row is the
            # label-convention window. Realizability is the VALUE rule: row t
            # is non-null exactly when the h-session window is covered — by
            # shift(-h) tail-NaNs on the US daily grid, and by builder daily
            # coverage on the CN snapshot grid (whose MONTHLY index makes any
            # positional +h guard meaningless). Per-ticker gaps then drop out
            # of the join and the MIN_NAMES floor keeps honesty.
            fr = fw.iloc[fw.index.get_loc(date)]
            joined = pd.concat(
                [scores.rename("score"), fr.rename("fwd")], axis=1, join="inner"
            ).dropna()
            if len(joined) >= MIN_NAMES and joined["score"].nunique() > 1:
                realized = True
                try:
                    joined["decile"] = pd.qcut(
                        joined["score"], 10, labels=False, duplicates="drop"
                    )
                except ValueError:
                    realized = False
                if realized:
                    for d in range(10):
                        sel = joined.loc[joined["decile"] == d, "fwd"]
                        decile_rets[d] = (
                            round(float(sel.mean()), 6) if len(sel) else None
                        )
        top = decile_rets[9]
        bottom = decile_rets[0]
        spread = (
            round(top - bottom, 6)
            if realized and top is not None and bottom is not None
            else None
        )
        rows.append({
            "month": str(date.date()),
            "region": str(region),
            "n": int(len(g)),
            "realized": bool(realized),
            "decile_mean_fwd_ret": decile_rets,
            "d10_minus_d1": spread,
        })

    (WEB / "ic_deciles.json").write_text(
        json.dumps(rows, indent=2, allow_nan=False),
        encoding="utf-8",
        newline="\n",
    )


def export_horizon_robustness() -> None:
    """Export the horizon-robustness sweep summary (READ-ONLY ledger projection).

    TASK-H1: the horizon sweep (h=10/h=42 re-estimation of the frozen h=21
    Phase B/C/D/E1 differentials) already ran and its verdict — every null
    holds at BOTH non-frozen horizons — only lived in gitignored logs. This
    export lifts the LATEST ``event=="exploratory" and phase=="sensitivity_
    horizon"`` ledger row into a browser-renderable summary. It never mutates
    the ledger and adds no confirmatory claim: h≠21 is a changed config, the
    row is exploratory by construction (``null_criterion``/``notes`` are
    carried verbatim from the row).

    Missing pieces are honest nulls, never guessed: a phase absent from a
    horizon's ``results`` bucket yields a null cell for that horizon and a
    null ``null_holds_both``; ``horizon_robust_all`` is three-valued (True
    only when EVERY phase held at both horizons, False when any explicitly
    broke, null when coverage is incomplete). Absent any sweep row the export
    raises FileNotFoundError so ``_safe_export`` skips (tracked JSON retains
    its last committed value) instead of fabricating a panel.
    """
    rows = _read_ledger_rows()
    sweep = None
    for _, row in rows:
        if row.get("event") == "exploratory" and row.get("phase") == "sensitivity_horizon":
            sweep = row  # rows are appended chronologically → keep the LAST match
    if sweep is None:
        raise FileNotFoundError(
            "runs/ledger.jsonl: no exploratory sensitivity_horizon row "
            "(tracked JSON retains last-committed value)"
        )

    def _num(v) -> float | None:
        if isinstance(v, bool) or not isinstance(v, int | float):
            return None
        return round(float(v), 6) if math.isfinite(v) else None

    def _holds(v) -> bool | None:
        return v if isinstance(v, bool) else None

    horizons = [int(h) for h in (sweep.get("horizons") or []) if isinstance(h, int | float)]
    results = sweep.get("results") if isinstance(sweep.get("results"), dict) else {}
    # Phase list = the union the row itself carries (no hardcoded whitelist);
    # insertion order of the row is preserved (B, C, D, E1 in the real row).
    phase_names: list[str] = []
    for h in horizons:
        bucket = results.get(str(h)) if isinstance(results.get(str(h)), dict) else {}
        for ph in bucket:
            if ph not in phase_names:
                phase_names.append(ph)

    phases: dict[str, dict] = {}
    holds_flags: list[bool | None] = []
    for ph in phase_names:
        entry: dict = {"arm_enhanced": None, "arm_base": None}
        h_flags: list[bool | None] = []
        for h in horizons:
            cell = results.get(str(h), {}).get(ph) if isinstance(results.get(str(h)), dict) else None
            if not isinstance(cell, dict):
                entry[f"h{h}"] = None
                h_flags.append(None)
                continue
            if entry["arm_enhanced"] is None:
                entry["arm_enhanced"] = cell.get("arm_enhanced")
            if entry["arm_base"] is None and "arm_base" in cell:
                # E1's differential base is arm_base_self (propagation beyond
                # SELF) — kept only when the row carries it (B/C/D do not).
                entry["arm_base"] = cell.get("arm_base")
            holds = _holds(cell.get("null_holds"))
            entry[f"h{h}"] = {
                "enhanced_mean_ic": _num(cell.get("enhanced_mean_ic")),
                "base_mean_ic": _num(cell.get("base_mean_ic")),
                "mean_diff": _num(cell.get("mean_diff")),
                "ci_lo": _num(cell.get("ci_lo")),
                "ci_hi": _num(cell.get("ci_hi")),
                "dm_p_mbb": _num(cell.get("dm_p_mbb")),
                "null_holds": holds,
            }
            h_flags.append(holds)
        if h_flags and all(f is True for f in h_flags):
            both: bool | None = True
        elif any(f is False for f in h_flags):
            both = False
        else:
            both = None
        entry["null_holds_both"] = both
        if entry["arm_base"] is None:
            del entry["arm_base"]  # B/C/D share the plain arm_base — not per-phase
        phases[ph] = entry
        holds_flags.append(both)

    if holds_flags and all(f is True for f in holds_flags):
        robust_all: bool | None = True
    elif any(f is False for f in holds_flags):
        robust_all = False
    else:
        robust_all = None

    frozen_h = sweep.get("frozen_confirmatory_horizon")
    payload = {
        "status": "ok",
        "source_ts": sweep.get("ts"),
        "frozen_confirmatory_horizon": int(frozen_h) if isinstance(frozen_h, int | float) else None,
        "horizons": horizons,
        "phases": phases,
        "horizon_robust_all": robust_all,
        "null_criterion": sweep.get("null_criterion"),
        "notes": str(sweep.get("notes") or "")[:500],
    }
    (WEB / "horizon_robustness.json").write_text(json.dumps(_stamp(payload), indent=2, default=str))


def export_headline_provenance() -> None:
    """Export the birth certificate of the headline claim (READ-ONLY).

    The terminal's hero number is ``combined rank-IC = -0.0088`` (ledger #49).
    Surfacing that number without its provenance leaves it un-anchored — a
    visitor cannot tell *which* frozen config produced it, *whether* the config
    was committed before the result, or *whether* H6 determinism holds. This
    export ties the hero metric to its exact ledger row, its freezing row (the
    config_committed that precedes it with the same sha256), and the empirical
    ts ordering that proves ``config_committed BEFORE result``. It never mutates
    the ledger; it only projects existing rows into a browser-renderable bundle.

    Resilient: scans for the first ``confirmatory:first`` row (does not hardcode
    a row number — those drift as the ledger grows), then pairs it with the last
    ``config_committed`` row sharing its sha256. Absent any confirmatory row, it
    emits a ``status: "awaiting_confirmatory"`` bundle so the hero degrades
    honestly rather than rendering a stale/hardcoded certificate.
    """
    rows = _read_ledger_rows()
    if not rows:
        return

    def _find(sig: str, event: str, *, before_row: int | None = None) -> tuple[int, dict] | None:
        candidates = [(r, d) for r, d in rows if d.get("event") == event]
        if sig:
            candidates = [(r, d) for r, d in candidates if (d.get("config_sig") or "").startswith(sig)]
        if before_row is not None:
            candidates = [(r, d) for r, d in candidates if r < before_row]
        return candidates[-1] if candidates else None

    result = _find_climax_row()
    if result is None:
        # No confirmatory claim yet — degrade honestly.
        (WEB / "headline_provenance.json").write_text(
            json.dumps(_stamp({"status": "awaiting_confirmatory"}), indent=2, default=str)
        )
        return
    result_row, result_d = result
    sig_full = result_d.get("config_sig") or ""
    freeze = _find(sig_full, "config_committed", before_row=result_row)
    cic = result_d.get("combined_ic")
    jt = result_d.get("jt_gate") or {}

    def _num(v: object) -> float | None:
        return float(v) if isinstance(v, int | float) else None

    payload = {
        "status": "ok",
        "ledger_row": result_row,
        "phase": result_d.get("phase", ""),
        "config_sig_short": sig_full[:8] if sig_full else "",
        "config_sig_source": result_d.get("config_sig_source", ""),
        "result_ts": result_d.get("ts", ""),
        "result_event": result_d.get("event", ""),
        "freeze": None,
        "headline": {
            "combined_ic": _num(cic.get("mean")) if isinstance(cic, dict) else None,
            "p_hac": _num(cic.get("p_hac")) if isinstance(cic, dict) else None,
            "ci_lo": _num(cic.get("ci_95_half") and cic["mean"] - cic["ci_95_half"]) if isinstance(cic, dict) else None,
            "ci_hi": _num(cic.get("ci_95_half") and cic["mean"] + cic["ci_95_half"]) if isinstance(cic, dict) else None,
            "n_months": _num(result_d.get("n_months_ic") or (cic.get("n") if isinstance(cic, dict) else None)),
            "jt_look1": jt.get("look1_verdict", ""),
            "h6_deterministic": bool(result_d.get("H6_deterministic")),
        },
        # The contract in numbers: freeze ts precedes result ts. We surface the
        # raw ts so the terminal can render the gap explicitly.
        "contract": {"freeze_before_result": False, "note": ""},
    }
    if freeze is not None:
        freeze_row, freeze_d = freeze
        payload["freeze"] = {
            "ledger_row": freeze_row,
            "ts": freeze_d.get("ts", ""),
            "event": freeze_d.get("event", ""),
            "config_sig_short": (freeze_d.get("config_sig") or "")[:8],
        }
        # Same sha256 + earlier ts = the contract proven on THIS headline.
        same_sig = bool(sig_full) and (freeze_d.get("config_sig") or "").startswith(sig_full[:8])
        earlier = freeze_d.get("ts", "") <= result_d.get("ts", "")
        payload["contract"] = {
            "freeze_before_result": bool(same_sig and earlier),
            "note": (
                "freeze sha256 == result sha256, and freeze ts precedes result ts"
                if same_sig and earlier
                else "ordering could not be verified"
            ),
        }
    (WEB / "headline_provenance.json").write_text(json.dumps(_stamp(payload), indent=2, default=str))
