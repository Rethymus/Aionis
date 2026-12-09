"""Hermetic tests for the comment-hygiene guard (scripts/comment_hygiene_guard.py).

规则基建批 (engineer-2, 2026-12-09): the guard is the pytest-side hygiene
gate — one static check per rule (R1-R6), whitelist exemption, CLI exit
semantics, and one LIVE pin (test_repo_comment_hygiene) that runs the real
guard against the real repo so the full pytest suite IS the gate. Fixtures
are tmp_path trees — zero network, zero repo mutation.

Line-anchor note: the whitelist JSON keys on ``path:line`` and parallel
batches legitimately move lines; when this test goes red the fix is EITHER
repairing the flagged line OR moving/updating the whitelist anchor with the
auditor's reason — never deleting the rule.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(_SCRIPTS))

import comment_hygiene_guard as cg

_REPO = Path(__file__).resolve().parents[1]

_MINI_PYPROJECT = """\
[tool.ruff.lint]
select = ["E", "F", "BLE", "RUF100"]

[tool.ruff.lint.per-file-ignores]
"tests/*" = ["E402"]
"""


def _write(repo: Path, rel: str, text: str) -> None:
    p = repo / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def _mini_repo(
    tmp_path: Path,
    files: dict[str, str],
    *,
    pyproject: str | None = _MINI_PYPROJECT,
    whitelist: dict | None = None,
    workflow: str | None = None,
) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir(parents=True)
    if pyproject is not None:
        _write(repo, "pyproject.toml", pyproject)
    for rel, text in files.items():
        _write(repo, rel, text)
    if whitelist is not None:
        _write(repo, "wl.json", json.dumps(whitelist))
    if workflow is not None:
        _write(repo, cg.REFRESH_WORKFLOW, workflow)
    return repo


def _rules(repo: Path, whitelist: Path | None = None) -> dict[str, int]:
    summary, _ = cg.run(repo, whitelist or repo / "wl.json", scan_roots=("src", "tests"))
    return summary


# ------------------------------------------------------------------ R1
def test_r1_flags_code_outside_select(tmp_path: Path) -> None:
    repo = _mini_repo(tmp_path, {"src/x.py": "a = 1  # noqa: SLF001\n"})
    summary = _rules(repo)
    assert summary["R1"] == 1


def test_r1_flags_shadowed_per_file_ignore(tmp_path: Path) -> None:
    repo = _mini_repo(tmp_path, {"tests/x.py": "import os  # noqa: E402\n"})
    summary = _rules(repo)
    assert summary["R1"] == 1


def test_r1_accepts_selected_codes_and_file_level(tmp_path: Path) -> None:
    text = (
        "# ruff: noqa: E501  — fixture mirrors a long-line format\n"
        "import os  # noqa: E402 lives in scripts/, not tests/\n"
        "b = 2  # noqa: BLE001\n"
    )
    repo = _mini_repo(tmp_path, {"src/x.py": text})
    summary = _rules(repo)
    assert summary["R1"] == 0


# ------------------------------------------------------------------ R2
def test_r2_flags_silent_bare_pass(tmp_path: Path) -> None:
    repo = _mini_repo(tmp_path, {"src/x.py": "try:\n    f()\nexcept Exception:\n    pass\n"})
    summary = _rules(repo)
    assert summary["R2"] == 1


def test_r2_noqa_reason_counts_as_disclosure(tmp_path: Path) -> None:
    repo = _mini_repo(
        tmp_path,
        {"src/x.py": "try:\n    f()\nexcept Exception:  # noqa: BLE001 - best-effort\n    pass\n"},
    )
    assert _rules(repo)["R2"] == 0


def test_r2_whitelist_exempts_declared_site(tmp_path: Path) -> None:
    files = {"src/x.py": "try:\n    f()\nexcept Exception:\n    pass\n"}
    wl = {"r2_bare_pass": {"src/x.py:3": "audited: teardown swallow"}}
    assert _rules(_mini_repo(tmp_path / "a", files), None)["R2"] == 1
    repo = _mini_repo(tmp_path / "b", files, whitelist=wl)
    summary, _ = cg.run(repo, repo / "wl.json", scan_roots=("src", "tests"))
    assert summary["R2"] == 0


def test_r2_ignores_narrow_excepts(tmp_path: Path) -> None:
    repo = _mini_repo(
        tmp_path, {"src/x.py": "try:\n    f()\nexcept OSError:\n    pass\n"}
    )
    assert _rules(repo)["R2"] == 0


# ------------------------------------------------------------------ R3
def test_r3_flags_forbidden_comment_tokens(tmp_path: Path) -> None:
    text = "# FIXME tighten\n# HACK ahead\n# 临时方案\nx = 1\n"
    repo = _mini_repo(tmp_path, {"src/x.py": text})
    assert _rules(repo)["R3"] == 3


def test_r3_ignores_docstrings_and_prose(tmp_path: Path) -> None:
    text = (
        '"""Docstrings describing the outside world stay legal: FIXME."""\n'
        "# clean comment\nx = 1\n"
    )
    repo = _mini_repo(tmp_path, {"src/x.py": text})
    assert _rules(repo)["R3"] == 0


# ------------------------------------------------------------------ R4
def test_r4_flags_stray_divider(tmp_path: Path) -> None:
    repo = _mini_repo(tmp_path, {"src/x.py": "x = 1\n# ----------\ny = 2\n"})
    assert _rules(repo)["R4"] == 1


def test_r4_accepts_labelled_sandwich(tmp_path: Path) -> None:
    repo = _mini_repo(
        tmp_path, {"src/x.py": "# ----------\n# section\n# ----------\nx = 1\n"}
    )
    assert _rules(repo)["R4"] == 0


# ------------------------------------------------------------------ R5
def test_r5_flags_pragma_without_reason(tmp_path: Path) -> None:
    repo = _mini_repo(tmp_path, {"src/x.py": "x = f()  # pragma: no cover\n"})
    assert _rules(repo)["R5"] == 1


def test_r5_accepts_reason_and_prose_mentions(tmp_path: Path) -> None:
    text = (
        "x = f()  # pragma: no cover - opt-in branch\n"
        '"""prose mentions ``# pragma: no cover`` describing the rule — fine."""\n'
    )
    repo = _mini_repo(tmp_path, {"src/x.py": text})
    assert _rules(repo)["R5"] == 0


def test_r5_whitelist_exempts_handoff_site(tmp_path: Path) -> None:
    files = {"src/x.py": "x = f()  # pragma: no cover\n"}
    wl = {"r5_pragma_no_reason": {"src/x.py:1": "parallel-batch handoff"}}
    repo = _mini_repo(tmp_path, files, whitelist=wl)
    summary, _ = cg.run(repo, repo / "wl.json", scan_roots=("src", "tests"))
    assert summary["R5"] == 0


# ------------------------------------------------------------------ R6
def test_r6_flags_web_banned_tokens(tmp_path: Path) -> None:
    _write(tmp_path / "r", "web/src/x.ts", "// TODO: later\nconst a = x as any\n")
    _write(tmp_path / "r", "web/src/y.ts", "// @ts-ignore\n")
    summary, _ = cg.run(tmp_path / "r", tmp_path / "r" / "wl.json", scan_roots=("src",))
    assert summary["R6"] == 3


def test_r6_web_tokens_clean(tmp_path: Path) -> None:
    _write(
        tmp_path / "r",
        "web/src/x.ts",
        "const ok = 1;\n// eslint-disable-next-line foo -- reason\n",
    )
    summary, _ = cg.run(tmp_path / "r", tmp_path / "r" / "wl.json", scan_roots=("src",))
    assert summary["R6"] == 0


def test_r6_flags_eslint_disable_without_reason(tmp_path: Path) -> None:
    _write(tmp_path / "r", "web/src/x.ts", "// eslint-disable-next-line no-console\n")
    summary, _ = cg.run(tmp_path / "r", tmp_path / "r" / "wl.json", scan_roots=("src",))
    assert summary["R6"] == 1


def test_r6_flags_workflow_reasonless_continue(tmp_path: Path) -> None:
    wf = "steps:\n  - run: x\n    continue-on-error: true\n"
    repo = _mini_repo(tmp_path, {}, workflow=wf)
    summary, _ = cg.run(repo, repo / "wl.json", scan_roots=("src",), with_web=True)
    assert summary["R6"] == 1


def test_r6_accepts_reasoned_continue(tmp_path: Path) -> None:
    wf = "steps:\n  - run: x\n    continue-on-error: true  # prior cache survives\n"
    repo = _mini_repo(tmp_path, {}, workflow=wf)
    summary, _ = cg.run(repo, repo / "wl.json", scan_roots=("src",), with_web=True)
    assert summary["R6"] == 0


def test_r6_flags_ceiling_exceeded(tmp_path: Path) -> None:
    wf = (
        "steps:\n  - run: x\n    continue-on-error: true  # a\n"
        "  - run: y\n    continue-on-error: true  # b\n"
    )
    repo = _mini_repo(tmp_path, {}, workflow=wf, whitelist={"r6_max_continue_on_error": 1})
    summary, _ = cg.run(repo, repo / "wl.json", scan_roots=("src",), with_web=True)
    assert summary["R6"] == 1  # ceiling breach (the two reasoned lines pass)


# ------------------------------------------------------------------ CLI
def test_cli_exit_semantics(tmp_path: Path) -> None:
    clean = _mini_repo(tmp_path / "clean", {"src/x.py": "x = 1\n"}, whitelist={})
    assert cg.main(["--repo", str(clean), "--whitelist", str(clean / "wl.json")]) == 0
    dirty = _mini_repo(tmp_path / "dirty", {"src/x.py": "a = 1  # noqa: SLF001\n"}, whitelist={})
    assert cg.main(["--repo", str(dirty), "--whitelist", str(dirty / "wl.json")]) == 1
    assert (
        cg.main(["--repo", str(dirty), "--whitelist", str(dirty / "wl.json"), "--report-only"])
        == 0
    )


# ------------------------------------------------------------------ live pin
def test_repo_comment_hygiene() -> None:
    """The real-repo gate: the checked-in tree must stay at zero findings.

    This IS the CI wiring — the Tests workflow revives into a tree where
    the full pytest suite enforces comment hygiene without any extra job.
    """
    summary, findings = cg.run(_REPO)
    assert findings == [], (
        "comment-hygiene findings (repair the line or move the whitelist "
        f"anchor with a reason): {[f'{f.rule} {f.where} {f.detail}' for f in findings]}"
    )
    assert summary == {f"R{i}": 0 for i in range(1, 7)}


def test_repo_whitelist_anchors_exist() -> None:
    """Every whitelist anchor must point at a file that exists (line numbers
    may drift under parallel batches; a lost FILE is always real drift)."""
    wl = cg.load_whitelist(cg.DEFAULT_WHITELIST)
    assert isinstance(wl["r6_max_continue_on_error"], int)
    for key in wl["r2_bare_pass"]:
        rel = key.rsplit(":", 1)[0]
        assert (_REPO / rel).is_file(), f"whitelist anchor file missing: {key}"
    for key in wl.get("r5_pragma_no_reason", {}):
        rel = key.rsplit(":", 1)[0]
        assert (_REPO / rel).is_file(), f"whitelist anchor file missing: {key}"
