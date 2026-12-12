"""PBT module — PBT-57 lane-order freshness chain (artifact self-consistency).

Registry: reports/design/2026-12-10-pbt-registry-draft.md PBT-57 (P2-C
appendix, 2026-12-11 — 【已钉（PBT）】 as of this module). Historical wounds:
the evidence chain is sha-interlocked (the research dossier embeds the atlas
file's sha256; the knowledge shelf + evidence matrix pin artifact sha256s) so
only a render in the CANONICAL LANE ORDER ends self-consistent — three
out-of-order incidents before it was named (2026-09-09 license cascade,
round 182, round 215; ``scripts/evidence_refresh.py`` docstring), and five
whack-a-mole rounds on 2026-12-11 where a panel refresh left evidence
HTML/matrix/shelf stale one artifact at a time until the full lane-order
re-render (``ace844a68d``).

``tests/test_evidence_refresh.py`` already pins the lane's STEP ORDER
statically and by mocked execution. This module pins the FRESHNESS-CHAIN
SEMANTICS those incidents were about, against the REAL manifest writer
(``export_evidence_html.export_evidence_matrix_manifest`` — fully
path-injectable), on a synthetic fixture tree:

  P1 IN-ORDER SELF-CONSISTENCY — render artifacts first, then re-pin:
     the manifest's artifact digests equal a fresh on-disk recompute for
     EVERY artifact (drift set empty), whatever subset of artifacts changed
     beforehand (including none and all).
  P2 OUT-OF-ORDER DETECTABILITY (the whack-a-mole core) — after a consistent
     pin, render an arbitrary subset S of artifacts WITHOUT re-pinning: the
     drift set is EXACTLY S. S non-empty => drift non-empty (a lane-tail
     artifact can never silently diverge); S empty => drift empty (the gate
     never cries wolf). Lane order is thereby the ONLY legal render order:
     any deviation is mechanically visible.
  P3 IDEMPOTENT RE-PIN — re-pinning twice with no artifact change is
     byte-identical (the nightly lane's second pass / interactive reruns
     must not churn the tracked manifest).
  P4 DETERMINISM (H6) — the same tree state pins to the same manifest.
  P5 LANE TIE-IN (static) — the freshness semantics are anchored to the
     lane: ``evidence_refresh.STEP_NAMES`` keeps ``shelf_matrix_repin`` LAST
     (it hashes everything above it).

Deterministic anchor: a single late-rendered artifact after a consistent pin
=> drift set of exactly that one artifact — the minimal whack-a-mole shape.

Hermetic: fresh tmp trees per example (module-scoped scratch_root +
``_fresh_dir``, house pattern), real manifest writer, zero network, zero
contact with runs/ ledger, reports/evidence, or web/src (all paths injected;
the WEB mirror write is skipped because out_path != the canonical
MATRIX_PATH — the exporter's own fixture-mode guard).
"""
from __future__ import annotations

import hashlib
import importlib.util
import itertools
import json
import sys
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import export_evidence_html as ex  # scripts/ path set above

_ARTIFACT_IDS = tuple(a.removesuffix(".html") for a in ex._MATRIX_ARTIFACTS)
_TRACK_C_ROW = 49  # hardcoded in the exporter (metrics.json ledger_row gate)

_EXAMPLE = itertools.count()


@pytest.fixture(scope="module")
def scratch_root(tmp_path_factory) -> Path:
    return tmp_path_factory.mktemp("pbt57_lane_scratch")


def _fresh_dir(root: Path, prefix: str) -> Path:
    d = root / f"{prefix}-{next(_EXAMPLE)}"
    d.mkdir(parents=True)
    return d


def _build_claim_inputs(root: Path) -> dict:
    """Ledger + results + metrics fixture tree shaped exactly as the
    exporter's export-time gate requires (reusing the exporter's own _CLAIMS
    constants — no duplicated sigs). Values are synthetic unit-test fixture
    numbers, labeled as such, never research data."""
    results = _fresh_dir(root, "results")
    ledger_lines: list[str] = []
    for c in ex._CLAIMS:
        row, sig = c["ledger_row"], c["sig"]
        diff = {
            "mean_diff": -0.001, "ci_lo": -0.01, "ci_hi": 0.01,
            "dm_p_mbb": 0.5, "n_months": 125,
            "mean_ic_diff_state_minus_base": -0.001,
        }
        d = results / sig
        d.mkdir(parents=True, exist_ok=True)
        (d / "differential.json").write_text(json.dumps(diff), encoding="utf-8")
        while len(ledger_lines) < row - 1:
            ledger_lines.append("{}")
        ledger_lines.append(json.dumps({"config_sig": sig}))
    last_claim_row = ex._CLAIMS[-1]["ledger_row"]
    while len(ledger_lines) < last_claim_row:
        ledger_lines.append("{}")
    # track_c line (49): sig read verbatim by the exporter, no pin to match
    while len(ledger_lines) < _TRACK_C_ROW - 1:
        ledger_lines.append("{}")
    ledger_lines.append(json.dumps({"config_sig": "e14b9d44" + "0" * 56}))
    ledger = root / f"ledger-{next(_EXAMPLE)}.jsonl"
    ledger.write_text("\n".join(ledger_lines) + "\n", encoding="utf-8")

    metrics = {
        "combined_ic": -0.0088, "p": 0.484, "n_months": 71,
        "ci_lo": -0.0336, "ci_hi": 0.0159, "verdict": "NULL",
        "jt_look1": "NOT_EQUIVALENT", "h6": "PASS", "sesoi": 0.01,
        "ledger_row": _TRACK_C_ROW,
    }
    metrics_path = root / f"metrics-{next(_EXAMPLE)}.json"
    metrics_path.write_text(json.dumps(metrics), encoding="utf-8")
    return {
        "results_dir": results, "ledger_path": ledger, "metrics_path": metrics_path,
    }


def _render(artifacts_dir: Path, versions: dict[str, int]) -> None:
    """The lane's render steps, abstracted: every artifact's bytes derive
    from its content version (a changed panel => new version => new bytes)."""
    for aid in _ARTIFACT_IDS:
        (artifacts_dir / f"{aid}.html").write_text(
            f"<html>{aid} fixture content v{versions[aid]}</html>", encoding="utf-8",
        )


def _pin(root: Path, fx: dict, artifacts_dir: Path) -> tuple[dict, bytes]:
    out = _fresh_dir(root, "out") / "evidence-matrix-v1.json"
    manifest = ex.export_evidence_matrix_manifest(
        artifacts_dir=artifacts_dir, out_path=out,
        archive_dir=_fresh_dir(root, "archive"), **fx,
    )
    return manifest, out.read_bytes()


def _drift(manifest: dict, artifacts_dir: Path) -> set[str]:
    """The freshness predicate the evidence gates run: manifest digest vs a
    fresh LF-normalized recompute of the on-disk artifact."""
    stale: set[str] = set()
    for a in manifest["artifacts"]:
        raw = (artifacts_dir / f"{a['id']}.html").read_bytes().replace(b"\r\n", b"\n")
        if a["sha256"] != hashlib.sha256(raw).hexdigest():
            stale.add(a["id"])
    return stale


def _apply_changes(artifacts_dir: Path, versions: dict[str, int], subset: set[str]) -> None:
    for aid in subset:
        versions[aid] += 1
    _render(artifacts_dir, versions)


@st.composite
def _subsets(draw: st.DrawFn) -> tuple[set[str], set[str]]:
    flags1 = draw(st.lists(st.booleans(), min_size=5, max_size=5))
    flags2 = draw(st.lists(st.booleans(), min_size=5, max_size=5))
    s1 = {a for a, keep in zip(_ARTIFACT_IDS, flags1, strict=True) if keep}
    s2 = {a for a, keep in zip(_ARTIFACT_IDS, flags2, strict=True) if keep}
    return s1, s2


@given(subsets=_subsets())
def test_lane_order_freshness_chain(scratch_root, subsets):
    """PBT-57 P1/P2/P3/P4: in-order renders end self-consistent; out-of-order
    renders are detected on exactly the stale subset; re-pins are idempotent
    and deterministic — the lane order is the only legal render order."""
    s1, s2 = subsets
    root = _fresh_dir(scratch_root, "root")
    fx = _build_claim_inputs(root)
    artifacts_dir = _fresh_dir(root, "artifacts")
    versions = dict.fromkeys(_ARTIFACT_IDS, 0)

    # ---- P1a: lane order (render -> pin) => self-consistent at v0 -----------
    _render(artifacts_dir, versions)
    manifest, _raw = _pin(root, fx, artifacts_dir)
    assert _drift(manifest, artifacts_dir) == set(), "fresh pin must show zero drift"

    # ---- P1b: change subset S1, re-render THEN re-pin => still consistent ---
    _apply_changes(artifacts_dir, versions, s1)
    manifest, _raw = _pin(root, fx, artifacts_dir)
    assert _drift(manifest, artifacts_dir) == set(), (
        f"in-order re-render of {sorted(s1)} left drift — lane order broken"
    )

    # ---- P2: change subset S2 AFTER the pin (out-of-order whack-a-mole) -----
    _apply_changes(artifacts_dir, versions, s2)
    drift = _drift(manifest, artifacts_dir)
    assert drift == s2, (
        f"drift after out-of-order render must be EXACTLY the stale subset: "
        f"got {sorted(drift)}, changed {sorted(s2)}"
    )

    # ---- lane closure: re-pin AFTER the out-of-order render (the lane's fix
    #      for the whack-a-mole) => the chain returns to self-consistency ----
    manifest_post, raw_post = _pin(root, fx, artifacts_dir)
    assert _drift(manifest_post, artifacts_dir) == set(), (
        "re-pinning after the late renders must restore self-consistency"
    )

    # ---- P4: determinism — the SAME tree state pins identically -------------
    manifest_post2, raw_post2 = _pin(root, fx, artifacts_dir)
    assert manifest_post2 == manifest_post, "same tree must pin to the same manifest"

    # ---- P3: re-pinning with NO artifact change is byte-identical ------------
    assert raw_post2 == raw_post, "no-change re-pin must be byte-identical (idempotent)"


def test_single_artifact_whack_a_mole_anchor(scratch_root):
    """Deterministic anchor — the minimal 2026-12-11 whack-a-mole shape: one
    artifact rendered after the pin => drift of exactly that one artifact
    (never silent, never spilling onto unchanged neighbors)."""
    root = _fresh_dir(scratch_root, "root")
    fx = _build_claim_inputs(root)
    artifacts_dir = _fresh_dir(root, "artifacts")
    versions = dict.fromkeys(_ARTIFACT_IDS, 0)

    _render(artifacts_dir, versions)
    manifest, _raw = _pin(root, fx, artifacts_dir)
    assert _drift(manifest, artifacts_dir) == set()

    victim = _ARTIFACT_IDS[0]
    _apply_changes(artifacts_dir, versions, {victim})
    drift = _drift(manifest, artifacts_dir)
    assert drift == {victim}, f"minimal whack-a-mole must isolate the victim: got {drift}"


def _load_evidence_refresh():
    spec = importlib.util.spec_from_file_location(
        "evidence_refresh_pin", _SCRIPTS / "evidence_refresh.py",
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_lane_order_still_ends_with_the_repin() -> None:
    """P5 (static tie-in): the freshness semantics above are anchored to the
    lane definition — the re-pin step (which hashes every artifact rendered
    above it) must remain the LAST step, and the --check gate must keep the
    manifest contract test (order pinning itself lives in
    tests/test_evidence_refresh.py; here we pin what the freshness chain
    leans on)."""
    er = _load_evidence_refresh()
    assert er.STEP_NAMES[-1] == "shelf_matrix_repin", (
        "the re-pin must stay LAST — everything rendered after it drifts"
    )
    assert any("test_evidence_matrix_manifest" in t for t in er.GATE_TESTS), (
        "the lane gate must keep the manifest freshness contract"
    )
