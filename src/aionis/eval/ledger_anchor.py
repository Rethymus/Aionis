"""Ledger anchoring for confirmatory runs (record-once L3 — INV-01 remediation).

Before this module, ``run_confirmatory`` treated ``sig``/``config`` as trusted
injections and ``ledger_path=None`` as "silently skip the ledger": nothing
mechanically tied a result to a ``config_committed`` row, so a caller could
observe out-of-sample metrics from a config that was never committed (the
commit-before-result anchor was aspirational at the API layer).

Two helpers, both used by ``scripts/phase_{b,c,d,e1}_run.py``:

``assert_ledger_anchor``
    The commit-before-result assertion, called at the ENTRY of every confirmatory
    run (before shared folds, before any metric is observed, before any artifact
    is written — the per-phase isomorph of the E3 ``forward_commit`` ORDER rule):

    1. sig self-consistency: ``sig == sha256(json.dumps(config, sort_keys=True))``
       (the exact formula every ``commit_config`` uses). Mismatch is a PROGRAMMING
       error and is never disclosable.
    2. ledger must be consulted: ``ledger_path=None`` REFUSES by default. The only
       bypass is the explicit ``allow_unrecorded=True`` opt-in WITH a non-empty
       ``unrecorded_reason`` — the run is then disclosed in its own run dir
       (``disclosure.json`` + ``meta.ledger_recorded=false``), NOT in the ledger,
       preserving the ``PHASE_*_NO_LEDGER=1`` zero-ledger-write contract.
    3. commit-before-result: the ledger must already contain >=1
       ``config_committed`` row with the same ``config_sig`` AND a byte-equal
       canonical ``config`` (full-equality, not sig-collision-only). Timestamp
       ordering is guaranteed structurally: the anchor runs before any result,
       and the caller appends ``confirmatory:first`` only afterwards.

``assert_artifacts_only_anchor``
    The entrance gate for the ``PHASE_*_NO_LEDGER=1`` reproducibility reruns
    (the ``phase_b_run.py`` FROZEN-guard pattern, generalized): refuses on a
    dirty tree (cannot claim bit-identity to a frozen row) and on sig drift,
    both BEFORE any metric observation or artifact write.

Design basis: ``reports/design/2026-12-10-record-once-mechanism.md`` §4 / §3.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import structlog

from aionis.reporting import results as _results

log = structlog.get_logger()


class SigConfigMismatch(ValueError):
    """``sig`` != sha256(canonical ``config``) — a programming error, never disclosable."""


class LedgerAnchorMissing(RuntimeError):
    """No commit-before-result anchor: ledger missing, unconsultable, or row-absent."""


@dataclass(frozen=True)
class AnchorResult:
    """Outcome of the anchor check, carried into the result dict / logs verbatim."""

    recorded: bool
    commit_ts: str | None = None


def canonical_config_sha256(config: dict) -> str:
    """THE sig formula (identical to every ``commit_config`` — keep in lockstep)."""
    return hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()


def assert_ledger_anchor(
    sig: str,
    config: dict,
    ledger_path: str | Path | None,
    *,
    phase: str,
    allow_unrecorded: bool = False,
    unrecorded_reason: str = "",
) -> AnchorResult:
    """Commit-before-result assertion. Raises BEFORE any result may be observed.

    Args:
        sig: the claimed config signature.
        config: the frozen config the sig must hash to.
        ledger_path: the ledger to reconcile against. ``None`` refuses unless the
            explicit ``allow_unrecorded=True`` opt-in + non-empty reason is given
            (the artifacts-only disclosure path — zero ledger writes).
        phase: label for logs/messages ("B" / "C" / "D" / "E1").
        allow_unrecorded: the ONLY bypass for ``ledger_path=None``. Ignored when a
            real ``ledger_path`` is provided (a provided ledger without the row is
            precisely the INV-01 bug — refuse).
        unrecorded_reason: required non-empty when ``allow_unrecorded`` — a
            disclosure without a reason is not a disclosure.

    Returns:
        AnchorResult(recorded=True, commit_ts=<row ts>) on the recorded path;
        AnchorResult(recorded=False) on the disclosed unrecorded path.

    Raises:
        SigConfigMismatch: sig does not hash the config (programming error).
        LedgerAnchorMissing: default ``ledger_path=None`` without opt-in, opt-in
            without a reason, or a provided ledger lacking the matching row.
    """
    expected = canonical_config_sha256(config)
    if sig != expected:
        raise SigConfigMismatch(
            f"[{phase}] sig {sig} != sha256(config) {expected} — the injected sig "
            "does not match the injected config (programming error; not "
            "disclosable). Compute sig = sha256(json.dumps(config, sort_keys=True))."
        )
    if ledger_path is None:
        if not allow_unrecorded:
            raise LedgerAnchorMissing(
                f"[{phase}] ledger_path=None — refusing an UNRECORDED confirmatory "
                "run by default (INV-01 commit-before-result). Pass a ledger path "
                "that already carries this config's config_committed row, or "
                "explicitly opt out with allow_unrecorded=True + a non-empty "
                "unrecorded_reason (artifacts-only, disclosed in the run dir)."
            )
        if not str(unrecorded_reason).strip():
            raise LedgerAnchorMissing(
                f"[{phase}] allow_unrecorded=True requires a non-empty "
                "unrecorded_reason — a disclosure without a reason is not a "
                "disclosure (record-once discipline)."
            )
        log.warning(
            "ledger_anchor_unrecorded_disclosed",
            phase=phase, config_sig=sig, reason=unrecorded_reason,
        )
        return AnchorResult(recorded=False, commit_ts=None)

    # commit-before-result: the row must ALREADY be there (read-only scan).
    want = json.dumps(config, sort_keys=True, default=str)
    for row in _results.read_ledger(ledger_path):
        if row.get("event") != "config_committed" or row.get("config_sig") != sig:
            continue
        row_cfg = row.get("config")
        if row_cfg is None:
            continue
        if json.dumps(row_cfg, sort_keys=True, default=str) != want:
            continue
        log.info(
            "ledger_anchor_ok", phase=phase, config_sig=sig, commit_ts=row.get("ts"),
        )
        return AnchorResult(recorded=True, commit_ts=row.get("ts"))
    raise LedgerAnchorMissing(
        f"[{phase}] no config_committed ledger row matches sig {sig} (full config "
        f"equality) in {ledger_path} — commit-before-result violated (INV-01). "
        "Run the phase's commit_config(config, ledger) BEFORE observing any result."
    )


def assert_artifacts_only_anchor(
    sig: str, config: dict, frozen_sig: str, *, phase: str,
) -> None:
    """Entrance gate for ``PHASE_*_NO_LEDGER=1`` artifacts-only reruns.

    Fail-closed, in order, BEFORE any metric is observed or artifact written:

    1. ``code_identity.code_dirty`` — a dirty tree's identity is only
       workspace-reproducible, so the rerun cannot claim bit-identity (H6) to the
       frozen ledger row. Abort (audit F2 / design §2.2). With-ledger reruns do
       NOT abort on dirty (a new sig under a new row is itself compliant); only
       the artifacts-only claim is refused.
    2. sig drift — the freshly built config's sig must equal the frozen
       ``config_committed`` sig (``aionis.eval.frozen_sigs``). Under sig_schema 2
       the config embeds code_identity + the full python/numeric env, so any
       drift (data bytes, uv.lock, lib/python versions, code) lands here.

    Raises SystemExit (the script-level abort pattern of the original
    ``phase_b_run.py`` guard); returns None when the rerun may proceed.
    """
    ci = config.get("code_identity") or {}
    if ci.get("code_dirty"):
        raise SystemExit(
            f"[{phase}] ABORT: code_identity.code_dirty=True — tracked "
            "src/aionis+scripts bytes drift from HEAD, so this workspace cannot "
            "claim bit-identity (H6) to the frozen ledger row. Commit (or restore) "
            "the tree and re-freeze the sig before artifacts-only reruns. "
            "Do NOT write artifacts or a ledger row."
        )
    if sig != frozen_sig:
        raise SystemExit(
            f"[{phase}] ABORT: rerun sig {sig} != frozen ledger sig {frozen_sig} — "
            "data/fund bytes, uv.lock, lib/python versions, or code_identity "
            f"drifted (sig_schema 2; rerun workspace tree "
            f"{str(ci.get('git_tree_sha256', '-'))[:12]}..., "
            f"dirty={bool(ci.get('code_dirty'))}). A genuinely changed config is a "
            "NEW config_committed ledger row (never a silent overwrite). Do NOT "
            "write artifacts or a ledger row."
        )
