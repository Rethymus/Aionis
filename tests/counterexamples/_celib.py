"""Shared harness for the invariant counterexample corpus (ce_*.py).

Method (per the 2026-12-13 invariant-matrix work order):
  1. materialize an isolated git worktree of HEAD under the OS temp dir —
     real git context, zero writes to the main working tree;
  2. apply the violation operation sequence to THE COPY only;
  3. run the repo's existing guards/tests against the copy, baseline vs
     mutated, and classify:
       RED    = some existing mechanism failed the mutated tree (cite it);
       SILENT = the whole battery stayed green on the mutated tree
                (G-01-class no-mechanism evidence);
  4. always remove the worktree(s) (finally), so the main tree gains only
     the new files under tests/counterexamples/.

Exit code: 0 once the experiment ran to completion — RED and SILENT are
both completed outcomes; the verdict is printed data, not a status code.
The ``ce_`` prefix keeps pytest from collecting these files (pytest's
default ``python_files`` pattern is ``test_*.py``); zero collection is
verified via ``uv run pytest --collect-only -q``.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PY = sys.executable
RUFF = Path(sys.executable).with_name("ruff.exe")


# --- git worktree lifecycle --------------------------------------------------

def _git(args: list[str], cwd: Path) -> str:
    proc = subprocess.run(
        ["git", *args], cwd=str(cwd), capture_output=True, text=True,
        encoding="utf-8", errors="replace",
    )
    if proc.returncode != 0:
        msg = f"git {' '.join(args)} failed rc={proc.returncode}: {proc.stderr.strip()}"
        raise RuntimeError(msg)
    return proc.stdout


def make_worktree(tag: str) -> Path:
    """Isolated checkout of HEAD under %TEMP% (shared objects, detached)."""
    path = Path(tempfile.gettempdir()) / f"aionis_ce_{tag}"
    registered = str(path) in _git(["worktree", "list", "--porcelain"], REPO)
    if registered:
        _git(["worktree", "remove", "--force", str(path)], REPO)
    elif path.exists():
        shutil.rmtree(path, ignore_errors=True)
    _git(["worktree", "add", "--detach", str(path), "HEAD"], REPO)
    return path


def remove_worktree(path: Path) -> None:
    subprocess.run(
        ["git", "worktree", "remove", "--force", str(path)], cwd=str(REPO),
        capture_output=True, text=True,
    )
    subprocess.run(["git", "worktree", "prune"], cwd=str(REPO), capture_output=True, text=True)


class Experiment:
    """Collects observations and prints the final RED/SILENT verdict."""

    def __init__(self, ce_id: str, op: str) -> None:
        self.ce_id = ce_id
        self.op = op
        self.lines: list[str] = []

    def observe(self, line: str) -> None:
        self.lines.append(line)

    def conclude(self, caught_by: str | None) -> int:
        print(f"CE: {self.ce_id}")
        print(f"OP: {self.op}")
        for line in self.lines:
            print(f"  {line}")
        if caught_by:
            print(f"VERDICT: RED — caught by: {caught_by}")
        else:
            print("VERDICT: SILENT — no existing mechanism fired on the violation sequence")
        return 0

    @contextmanager
    def worktree(self) -> Iterator[Path]:
        """Context manager yielding an isolated HEAD worktree, always removed."""
        path = make_worktree(self.ce_id.replace("RES-INV", "RES").replace("OPS-INV", "OPS"))
        try:
            yield path
        finally:
            remove_worktree(path)


# --- subprocess runners -------------------------------------------------------

def _env(wt: Path) -> dict[str, str]:
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    # Prepend the COPY's root and src/ so imports resolve to the mutated tree,
    # never to the main repo's editable install.
    env["PYTHONPATH"] = os.pathsep.join(
        [str(wt), str(wt / "src"), env.get("PYTHONPATH", "")]
    ).rstrip(os.pathsep)
    for key in [k for k in env if k.startswith("AIONIS_")]:
        del env[key]  # experiments must see repo defaults, not ambient knobs
    return env


def run_cmd(wt: Path, args: list[str], timeout: int = 300) -> tuple[int, str]:
    proc = subprocess.run(
        args, cwd=str(wt), capture_output=True, text=True, encoding="utf-8",
        errors="replace", env=_env(wt), timeout=timeout,
    )
    return proc.returncode, (proc.stdout + "\n" + proc.stderr)[-4000:]


def run_pytest(wt: Path, args: list[str], timeout: int = 300) -> tuple[int, str]:
    cmd = [PY, "-m", "pytest", "-q", "--no-header", "-p", "no:cacheprovider", *args]
    return run_cmd(wt, cmd, timeout)


def run_guard(wt: Path, script: str, args: list[str] | None = None) -> tuple[int, str]:
    return run_cmd(wt, [PY, str(wt / script), *(args or [])])


def run_ruff(wt: Path) -> tuple[int, str]:
    return run_cmd(wt, [str(RUFF), "check", "."], timeout=180)


# --- guard battery ------------------------------------------------------------

def g_battery(wt: Path) -> list[tuple[str, int, str]]:
    """The commit-time guard battery (the two pre-commit hooks + the two
    diagnose guards), run inside the worktree copy."""
    out: list[tuple[str, int, str]] = []
    rc, text = run_guard(wt, "scripts/precommit_guard.py", ["--all"])
    out.append(("precommit_guard --all", rc, text))
    rc, text = run_ruff(wt)
    out.append(("ruff check .", rc, text))
    rc, text = run_guard(wt, "scripts/comment_hygiene_guard.py")
    out.append(("comment_hygiene_guard", rc, text))
    rc, text = run_guard(wt, "scripts/anchor_guard.py")
    out.append(("anchor_guard (fail-soft)", rc, text))
    return out


def battery_caught(base: list[tuple[str, int, str]], mut: list[tuple[str, int, str]]) -> str | None:
    """RED iff a guard that was green at baseline fails after the mutation."""
    base_rc = {name: rc for name, rc, _ in base}
    for name, rc, _ in mut:
        if rc != 0 and base_rc.get(name, 0) == 0:
            return name
    return None


def battery_lines(battery: list[tuple[str, int, str]]) -> list[str]:
    return [f"{name}: rc={rc}" for name, rc, _ in battery]


# --- anchor_guard summary -------------------------------------------------------

_SUMMARY_RE = re.compile(
    r"explicit=(\d+) hit=(\d+) drifted=(\d+) lost=(\d+) "
    r"external=(\d+) semantic=(\d+) bare-unverified=(\d+)"
)


def anchor_counts(wt: Path) -> dict[str, int]:
    rc, text = run_guard(wt, "scripts/anchor_guard.py")
    m = _SUMMARY_RE.search(text)
    if rc != 0 or m is None:
        raise RuntimeError(f"anchor_guard failed or unparsable rc={rc}:\n{text[-800:]}")
    keys = ("explicit", "hit", "drifted", "lost", "external", "semantic", "bare")
    return dict(zip(keys, (int(v) for v in m.groups()), strict=True))


def anchor_regressed(base: dict[str, int], mut: dict[str, int]) -> str | None:
    """RED iff the mutation produced NEW drifted/lost anchors (the only
    statuses any existing mechanism acts on)."""
    for key in ("drifted", "lost"):
        if mut[key] > base[key]:
            return f"anchor_guard {key} count increased"
    return None


# --- file mutation helpers (operate on the worktree copy ONLY) -----------------

def read(wt: Path, rel: str) -> str:
    return (wt / rel).read_text(encoding="utf-8")


def write(wt: Path, rel: str, text: str) -> None:
    (wt / rel).write_text(text, encoding="utf-8", newline="")


def replace_once(wt: Path, rel: str, old: str, new: str) -> None:
    text = read(wt, rel)
    count = text.count(old)
    if count != 1:
        raise AssertionError(f"replace target not unique in {rel}: count={count}")
    write(wt, rel, text.replace(old, new, 1))


def append_line(wt: Path, rel: str, line: str) -> None:
    text = read(wt, rel)
    if not text.endswith("\n"):
        text += "\n"
    write(wt, rel, text + line + "\n")


def delete_line_containing(wt: Path, rel: str, needle: str) -> None:
    lines = read(wt, rel).splitlines(keepends=True)
    hits = [i for i, ln in enumerate(lines) if needle in ln]
    if len(hits) != 1:
        raise AssertionError(f"delete target not unique in {rel}: hits={len(hits)}")
    del lines[hits[0]]
    write(wt, rel, "".join(lines))


def numstat(wt: Path, rel: str) -> str:
    return _git(["diff", "--numstat", "--", rel], wt).strip() or "(no diff)"


def grep_count(wt: Path, rel: str, needle: str) -> int:
    text = read(wt, rel)
    return sum(1 for line in text.splitlines() if needle in line)
