"""CE-RES-INV-10: H6's cross-rerun bit-identity is an unverified
assumption — perturbing the learner seed changes every score with no
mechanism noticing.

Matrix row RES-INV-10 (convention): FROZEN_PARAMS pins seeds and n_jobs=1
but no LightGBM deterministic flags; the H6 double-run assertion compares
only WITHIN one process. This script (isolated HEAD worktree): phase A
digests frozen-param predictions; then perturbs a REAL LightGBM seed
(bagging_seed 0->1 — measured: the nominal `random_state` key is ignored
by raw lgb.train params, so perturbing it moved nothing) and shows the
SAME nominal run produces different scores while tests/test_determinism
.py (which only compares intra-process double runs) stays green. Failure
direction is honest (irreproducibility, not leakage). Silent expected.
"""

from __future__ import annotations

import _celib

_TARGET = "src/aionis/eval/learner.py"
_OLD = '    "bagging_seed": 0,'
_NEW = '    "bagging_seed": 1,  # CE-RES-10: real LightGBM seed perturbation'

_PROBE = (
    "import hashlib, sys\n"
    "import numpy as np\n"
    "sys.path.insert(0, 'src')\n"
    "from aionis.eval.learner import LightGBMFrozen, FROZEN_PARAMS\n"
    "rng = np.random.default_rng(0)\n"
    "X = rng.normal(size=(240, 5))\n"
    "y = X @ np.array([1.0, -2.0, 0.5, 0.0, 3.0]) + rng.normal(scale=0.1, size=240)\n"
    "cols = [f'f{i}' for i in range(5)]\n"
    "train = {c: X[:, i] for i, c in enumerate(cols)}\n"
    "train['y'] = y\n"
    "test = {c: X[:100, i] for i, c in enumerate(cols)}\n"
    "import pandas as pd\n"
    "train, test = pd.DataFrame(train), pd.DataFrame(test)\n"
    "s1 = LightGBMFrozen().fit_predict(train, test, cols, 'y')\n"
    "s2 = LightGBMFrozen().fit_predict(train, test, cols, 'y')\n"
    "digest = hashlib.sha256(s1.to_numpy().tobytes()).hexdigest()[:12]\n"
    "print('bagging_seed=', FROZEN_PARAMS['bagging_seed'], "
    "'intra_run_equal=', bool((s1 == s2).all()), 'digest=', digest)\n"
)


def main() -> int:
    ce = _celib.Experiment("RES-INV-10", "learner bagging_seed 0→1：跨重跑分数全变，无任何机制察觉")
    with ce.worktree() as wt:
        rc, out = _celib.run_cmd(wt, [_celib.PY, "-c", _PROBE])
        line = next((x for x in out.splitlines() if x.startswith("bagging_seed=")), "")
        ce.observe(f"phase A (frozen bagging_seed): {line.strip() or f'probe rc={rc}'}")
        digest_a = line.split("digest= ")[-1].strip() if "digest=" in line else ""

        base = _celib.run_ruff(wt)[0]
        rc0, _ = _celib.run_pytest(wt, ["tests/test_determinism.py"], timeout=300)
        ce.observe(f"baseline: ruff rc={base}; pytest test_determinism rc={rc0}")

        _celib.replace_once(wt, _TARGET, _OLD, _NEW)
        rc, out = _celib.run_cmd(wt, [_celib.PY, "-c", _PROBE])
        line = next((x for x in out.splitlines() if x.startswith("bagging_seed=")), "")
        ce.observe(f"phase B (perturbed bagging_seed): {line.strip() or f'probe rc={rc}'}")
        digest_b = line.split("digest= ")[-1].strip() if "digest=" in line else ""
        if digest_a and digest_b:
            ce.observe(f"cross-rerun score digest changed: {digest_a} -> {digest_b} "
                       f"(differs: {digest_a != digest_b})")

        rc1, _ = _celib.run_pytest(wt, ["tests/test_determinism.py"], timeout=300)
        ce.observe(f"mutated: pytest test_determinism rc={rc1} (intra-run double still equal)")

        caught = None
        if rc0 == 0 and rc1 != 0:
            caught = "tests/test_determinism.py"
        ce.conclude(caught)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
