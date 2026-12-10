"""Suite-wide pytest configuration — hypothesis profile registration (PBT batch P1).

This conftest carries NO fixtures and NO collection hooks; its only job is to
register the deterministic hypothesis settings profiles used by the
``tests/test_property_*.py`` property-based tests (registry:
``reports/design/2026-12-10-pbt-registry-draft.md``, section 15 shape
convention). Non-hypothesis tests are unaffected.

Profiles
--------
``default`` (active unless overridden):
    - ``derandomize=True``  — every run of a property test generates the SAME
      input set (H6 culture: the test suite is reproducible, and a shrinking
      counterexample from any run reproduces verbatim next run / in CI).
    - ``deadline=None``     — per-example time budget disabled; Windows process
      scheduling and first-call JIT-ish warmup must not produce spurious
      DeadlineExceeded failures.
    - ``max_examples=75``   — moderate; cheap enough for the whole-tree suite.

``nightly`` (opt-in):
    - ``derandomize=False`` — fresh random cases each run (broader exploration
      when there is time to burn).
    - ``max_examples=500``  — deep sweep for the nightly/manual channel.

Profile selection
-----------------
- Local default:   nothing to do (``default`` loads automatically).
- Nightly/manual:  ``HYPOTHESIS_PROFILE=nightly uv run pytest tests/test_property_*.py``
- CI:              CI jobs run the default (deterministic) profile; a CI job
                  that wants the deep sweep sets ``HYPOTHESIS_PROFILE=nightly``
                  explicitly. Both profiles are CI-safe; ``derandomize=True``
                  exists so a CI failure is exactly reproducible locally, not
                  because CI requires it.
"""
from __future__ import annotations

import os

from hypothesis import settings

settings.register_profile(
    "default",
    derandomize=True,
    deadline=None,
    max_examples=75,
)
settings.register_profile(
    "nightly",
    derandomize=False,
    deadline=None,
    max_examples=500,
)
settings.load_profile(os.getenv("HYPOTHESIS_PROFILE", "default"))
