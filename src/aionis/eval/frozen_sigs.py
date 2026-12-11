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
T8 immediately. (Note: the file is NOT excluded from the ``code_dirty`` flag, so
between a constants edit and the commit that lands it, the tree reads dirty and
the artifacts-only guards fail closed — the disclosed stage-freeze window.)

sig_schema note (epoch boundary): these are schema-2 sigs
(``config["sig_schema"] == 2``, config embeds ``code_identity`` + the full
python/numeric env). They are NOT comparable to the pre-epoch (schema-1) rows in
the ledger — cross-epoch reconciliation compares METRIC VALUES, never sigs
(owner notification N1).
"""
from __future__ import annotations

# STAGE-2 clean freeze (D7 completion), measured 2026-12-11 on the post-fe820b4835
# PRISTINE tree (code_dirty=False; workspace tree
# 22b465b757b54c2138fb77fdd49afe4aaa4fa0f2b7bcaadc9b860d3878369c04) via canonical
# build_config() per phase; each value is the config_sig of the phase's LATEST
# config_committed ledger row (appended 2026-12-11, rows 76-79; the batch-1
# dirty-epoch rows 72-75 remain valid history). Re-freeze discipline: after any
# commit that moves the tracked src/aionis+scripts bytes (code edits OR an
# autocrlf smudge from git restore/checkout), re-measure on the pristine tree and
# append a NEW config_committed row per phase, then update these constants (a
# frozen_sigs edit is hash-neutral — no cascade; it dirties the tree only until
# the landing commit). T8 (read-only) enforces hardcode == latest ledger row.
FROZEN_B = "47cfe30829618f2d9b23777a009f846276ba31959389edc113d4540c759358a9"
FROZEN_C = "f90c6b94cd6e4e8406152845c050995031e75f8474dec8b33900abf1c25adc18"
FROZEN_D = "db481662e69350a7d4aa5165039babed622c99b1be554ec4801314fb7e03f625"
FROZEN_E1 = "d5056971fc9266130defcc98c2107484b96e064b3ab2f0c60c14da24360c6fb7"
