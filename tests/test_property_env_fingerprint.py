"""PBT module — PBT-47 environment-fingerprint completeness x sensitivity
(INV-04, class K).

Registry: reports/design/2026-12-10-pbt-registry-draft.md PBT-47 (class K,
pin status 【无钉】 at registration; the INV-04 fingerprint fix landed with
the record-once batch fe820b4835, so the surface under test is the LIVE
``_versions()`` / ``config["versions"]`` interface), section 15 Top10
rank #6 -> ``tests/test_property_env_fingerprint.py``.

Historical wound: the config fingerprint pinned only lightgbm/purgedcv/arch
(the pre-reg said so in plain text) while uv.lock resolves numpy/pandas per
``python_full_version`` markers — numpy 2.2.6/2.4.6/2.5.1 and pandas
2.3.3/3.0.5 were simultaneously reachable WITHOUT a single uv.lock byte
changing. Two numeric environments therefore shared one sig, and via the
PBT-46 path a cross-environment rerun could silently harden under the old
sig's run dir. The remediation pins python_full_version + the full numeric
stack (numpy/pandas/scipy/statsmodels) + the three frozen learner libs into
every ``_versions()`` copy; the properties below are that closure held under
random version-string mutation families (historical counterexamples numpy /
pandas are densest in the sampled key set):

  P1 COMPLETENESS (INV-04 多解闭合) — the fingerprint covers EXACTLY the
     pinned axes: {lightgbm, purgedcv, arch, python_full_version, numpy,
     pandas, scipy, statsmodels} — python minor + all four numeric libs + the
     frozen learner stack, every value a non-empty string. A dropped key is
     a whole environment axis unsigged again.
  P2 SENSITIVITY (sig closure) — changing ANY ONE version string flows into
     ``_versions()`` output, changes ``config["versions"]``, and moves the
     config sig computed with THE sig formula
     (``ledger_anchor.canonical_config_sha256``) — cumulatively, one distinct
     sig per applied mutation step. No version drift is sig-silent.
  P3 IDENTITY (同环境双跑恒等) — an unchanged environment yields a
     bit-identical dict (and sig) across repeated calls, and after the
     injected fakes are restored the baseline fingerprint returns exactly.

Deterministic tripwire (drift guard): the fingerprint protocol is written
FOUR times (scripts/phase_b_run.py + phase_c/phase_d/phase_e1) — all four
copies must return the IDENTICAL dict on the live environment, so a
single-copy key drift cannot reopen the hole while the others stay green.

Mechanics: version fakes are injected at the attribute the production code
actually reads (module ``__version__`` attrs; ``platform.python_version``
for python_full_version) and restored in a finally block per example — no
network, no git, no disk; the real ``runs/`` surface is untouched.
H6-compatible via the deterministic profile in tests/conftest.py
(derandomize=True).
"""
from __future__ import annotations

import platform
import sys
from pathlib import Path

import arch
import lightgbm
import numpy as np
import pandas as pd
import purgedcv
import scipy
import statsmodels
from hypothesis import given
from hypothesis import strategies as st

from aionis.eval import phase_c, phase_d, phase_e1
from aionis.eval.ledger_anchor import canonical_config_sha256

_SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import phase_b_run  # scripts/ sys.path bootstrap above makes this importable

# key -> (module object the production code reads at call time, attribute,
# is-callable). ``_versions()`` re-imports these modules from sys.modules, so
# patching the module attributes IS the honest injection point.
_PATCHES: dict[str, tuple[object, str, bool]] = {
    "lightgbm": (lightgbm, "__version__", False),
    "purgedcv": (purgedcv, "__version__", False),
    "arch": (arch, "__version__", False),
    "python_full_version": (platform, "python_version", True),
    "numpy": (np, "__version__", False),
    "pandas": (pd, "__version__", False),
    "scipy": (scipy, "__version__", False),
    "statsmodels": (statsmodels, "__version__", False),
}
_EXPECTED_KEYS = frozenset(_PATCHES)

# semver-shaped version strings; historical-counterexample keys (numpy,
# pandas) come first in the sampled set so the marker multi-solve family is
# dense in every generated mutation list.
_VER = st.builds(
    lambda a, b, c: f"{a}.{b}.{c}",
    st.integers(min_value=0, max_value=99),
    st.integers(min_value=0, max_value=99),
    st.integers(min_value=0, max_value=99),
)
_MUTATIONS = st.lists(
    st.tuples(
        st.sampled_from(
            ["numpy", "pandas", "python_full_version", "lightgbm", "purgedcv",
             "arch", "scipy", "statsmodels"]
        ),
        _VER,
    ),
    min_size=1,
    max_size=3,
    unique_by=lambda kv: kv[0],
)


# ---------------------------------------------------------------------------
# A. the property
# ---------------------------------------------------------------------------
@given(mutations=_MUTATIONS)
def test_env_fingerprint_sensitivity(mutations: list[tuple[str, str]]) -> None:
    """PBT-47 P1-P3: full-axes completeness, per-mutation sig closure, and
    same-environment double-run identity under random version fakes."""
    v0a = phase_c._versions()
    v0b = phase_c._versions()
    # P3 identity: same environment -> bit-identical fingerprint (and sig)
    assert v0a == v0b
    # P1 completeness: python_full_version + the four numeric libs + the
    # frozen learner stack — the full INV-04 closure, no axis unpinned
    assert set(v0a) == _EXPECTED_KEYS
    assert all(isinstance(v, str) and v for v in v0a.values())
    sig0 = canonical_config_sha256({"sig_schema": 2, "versions": v0a})

    originals = {
        key: getattr(mod, attr) for key, (mod, attr, _callable) in _PATCHES.items()
    }
    try:
        sig_prev = sig0
        for key, fake in mutations:
            mod, attr, is_callable = _PATCHES[key]
            if fake == v0a[key]:
                fake = v0a[key] + ".9"  # the injected string must really differ
            setattr(mod, attr, (lambda bound=fake: bound) if is_callable else fake)
            v1 = phase_c._versions()
            assert v1[key] == fake, "the injected version must flow into _versions()"
            assert v1 != v0a, "config['versions'] must change with any version drift"
            sig1 = canonical_config_sha256({"sig_schema": 2, "versions": v1})
            assert sig1 != sig_prev, (
                f"a changed {key} version string must move the config sig "
                "(no sig-silent numeric environment drift)"
            )
            sig_prev = sig1
    finally:
        for key, (mod, attr, _callable) in _PATCHES.items():
            setattr(mod, attr, originals[key])

    # P3 identity again: restored environment reproduces the baseline exactly
    assert phase_c._versions() == v0a
    assert canonical_config_sha256({"sig_schema": 2, "versions": phase_c._versions()}) == sig0


# ---------------------------------------------------------------------------
# B. deterministic drift tripwire: the four-copy fingerprint parity
# ---------------------------------------------------------------------------
def test_four_phase_versions_shape_parity() -> None:
    """The fingerprint protocol is written FOUR times (phase_b script +
    three phase modules); one copy drifting its key set reopens the PBT-47
    hole (a dropped key = a whole environment axis unsigged again). All four
    copies must return the IDENTICAL dict on the live environment."""
    v_b = phase_b_run._versions()
    v_c = phase_c._versions()
    v_d = phase_d._versions()
    v_e1 = phase_e1._versions()
    assert v_b == v_c == v_d == v_e1
    assert set(v_c) == _EXPECTED_KEYS
