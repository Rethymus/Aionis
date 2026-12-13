"""CE-RES-INV-02: reorder run_confirmatory so the result LEDGER row is
appended BEFORE the run artifacts are saved.

Matrix row RES-INV-02 (convention): save_run-before-append is a code-order
FACT with no pin; its harmlessness rides on the ledger_anchor config row
being earlier still. This script textually reorders the tail of
run_confirmatory (result dict -> append_ledger -> save_run -> return) in
an isolated HEAD worktree and runs the record-once suite (which pins
commit-before-result but not artifacts-before-result). Matrix
expectation: all green — silent.
"""

from __future__ import annotations

import _celib

_TARGET = "src/aionis/eval/phase_c.py"


def _reorder(text: str) -> str:
    i0 = text.index("    # save_run artifacts")
    i1 = text.index("    result = {", i0)
    i2 = text.index("    if ledger_path is not None:", i1)
    i3 = text.index("    return result", i2)
    save_block = text[i0:i1].rstrip("\n")
    result_append = text[i1:i3].rstrip("\n")
    mutated = text[:i0] + result_append + "\n\n\n" + save_block + "\n\n" + text[i3:]
    assert mutated.index("append_ledger(") < mutated.index("results.save_run("), (
        "reorder must put the ledger append BEFORE save_run"
    )
    return mutated


def main() -> int:
    ce = _celib.Experiment("RES-INV-02", "run_confirmatory 尾部重排：result 行先于 save_run 落盘")
    with ce.worktree() as wt:
        suites = ["tests/test_record_once.py"]
        if (wt / "tests/test_property_commit_before_result.py").is_file():
            suites.append("tests/test_property_commit_before_result.py")
        base = _celib.run_ruff(wt)[0]
        rc0, _ = _celib.run_pytest(wt, suites, timeout=420)
        ce.observe(f"baseline: ruff rc={base}; pytest {'+'.join(suites)} rc={rc0}")

        _celib.write(wt, _TARGET, _reorder(_celib.read(wt, _TARGET)))
        ce.observe("reorder applied: result-dict + append_ledger now precede results.save_run")

        mut = _celib.run_ruff(wt)[0]
        rc1, _ = _celib.run_pytest(wt, suites, timeout=420)
        ce.observe(f"mutated:  ruff rc={mut}; pytest rc={rc1}")

        caught = None
        if base == 0 and mut != 0:
            caught = "ruff check"
        if caught is None and rc0 == 0 and rc1 != 0:
            caught = "tests/test_record_once.py (+commit_before_result)"
        ce.conclude(caught)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
