"""Frozen schema-2 confirmatory sigs for the artifacts-only rerun guards.

These constants pin, per phase, the ``config_sig`` of the LATEST
``config_committed`` ledger row whose config an artifacts-only
(``PHASE_*_NO_LEDGER=1``) rerun must reproduce bit-identically (H6). The guards
live in ``aionis.eval.ledger_anchor.assert_artifacts_only_anchor`` and are wired
into ``scripts/phase_{b,c,d,e1}_run.py``.

DELIBERATELY EXCLUDED from the ``code_identity`` workspace hash (see
``aionis.reporting.code_identity.CODE_IDENTITY_EXCLUDED`` and this repo's
``reports/design/2026-12-10-record-once-mechanism.md`` §3): a frozen sig cannot
hash the file containing the constant holding that very sig — writing the value
would change the hash would change the sig (constructive self-reference, no fixed
point). Excluding this one file breaks the loop; its integrity is anchored
instead by the READ-ONLY reconciliation test T8 (``tests/test_record_once.py``),
which asserts each constant equals the sig of the phase's LATEST
``config_committed`` row in the append-only ``runs/ledger.jsonl``. Any tampering
with these constants — or any newer frozen row landing without a re-pin — trips
T8 immediately.

sig_schema note (epoch boundary): these are schema-2 sigs
(``config["sig_schema"] == 2``, config embeds ``code_identity`` + the full
python/numeric env). They are NOT comparable to the pre-epoch (schema-1) rows in
the ledger — cross-epoch reconciliation compares METRIC VALUES, never sigs
(owner notification N1).
"""
from __future__ import annotations

# Schema-2 frozen sigs, measured 2026-12-11 by the record-once implementation
# batch (INV-03/01/04 remediation) via a canonical build_config() against the
# frozen caches; each value is the config_sig of the phase's LATEST
# config_committed ledger row (appended 2026-12-11, rows 72-75). workspace tree
# at freeze: af54a32e84abfc9eebad63e2441982611c5adf6885108505e8a3fc73b938cc45,
# code_dirty=True (the batch was uncommitted by dispatch order) — re-freeze
# discipline: after any commit that moves the tracked src/aionis+scripts bytes,
# re-measure and append a NEW config_committed row per phase, then update these
# constants (a frozen_sigs edit is hash-neutral, so no cascade). T8 (read-only)
# enforces hardcode == latest ledger row continuously.
FROZEN_B = "609c3dae496efa79f149fa3e7f7afded254063cdd1a510b7ec46cd806b37892c"
FROZEN_C = "0f574c9be80629edeb7980f98d2ed25017125040e643efc7dbc41cbb9d54394e"
FROZEN_D = "6ca5732f2af1f10a87de642240dda2c9caddffd6d1ed5da7117d16563ea08aa3"
FROZEN_E1 = "1a4c9d9cd48d24876136052d61abf118cca4f52bcb36ab1304329d1be798ec5f"
