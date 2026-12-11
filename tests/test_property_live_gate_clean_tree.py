"""PBT module — PBT-35 ledger re-pin clean-tree gate (G-06/G-09, fix F1b).

Registry: reports/design/2026-12-10-pbt-registry-draft.md PBT-35 (class I,
pin status 【半钉】; ranked #3 in section 15). Historical wound (round 165,
2026-11-16): commit 42bd3d5a re-pinned the ledger sha256 from a working
copy that carried ANOTHER session's uncommitted row (reddit_sentiment
10:42:10Z) — the "phantom pin". The writing session never committed that
row, it later vanished, and the pin went red again; corrected 2026-11-17
back to the committed truth (ec6d2892). Root cause: the live gate evaluated
the WORKING COPY while "worktree == HEAD at gate time" had no mechanism.
Fix landed in bfd3ea6b26 (F1b): the missing-ledger branch went fail-closed
(hard AssertionError with a git ls-files diagnosis, replacing the old
``if not ledger.exists(): return`` fail-open), and the re-pin protocol was
codified in tests/test_web_terminal_data.py (:1589-1601): pins are computed
against the COMMITTED audit chain — at re-pin time
``git diff --numstat -- runs/ledger.jsonl`` must print NOTHING.

The production surface here IS the governance pin itself (a test), so this
module does two things:
  A. PROPERTY TEST on a throwaway git repo (pilot ① shape): a faithful
     mirror kernel of the protocol (missing→fail-closed / numstat-clean
     precondition / LF-normalized sha256 over ``.replace(b"\r\n", b"\n")``)
     is probed under random uncommitted-append families:
     P1 DIRTY-REFUSE — worktree != HEAD (any count/form of uncommitted
        appended lines) makes the numstat gate FIRE, and a re-pin computed
        from that dirty copy would differ from the committed-chain digest —
        i.e. pinning it would encode exactly the round-165 phantom rows.
        The kernel refuses (PinRefused), reporting insertions/deletions.
     P2 APPEND-ONLY SHAPE — the uncommitted diff is N insertions, 0
        deletions, for every generated row form (jsonl / torn JSON / blank
        / whitespace), trailing newline or not.
     P3 CLEAN-PASS — numstat empty ⇒ the gate passes and the worktree
        digest equals the HEAD blob digest (== the seed pin, byte-stable);
        after committing the appends the gate passes again with the NEW
        committed digest, which must differ from the seed (the pin moves
        only with the batch, per the codified protocol).
     P4 MISSING-FAIL-CLOSED — tracked-but-absent and untracked variants
        both raise (with the tracked/untracked diagnosis), never silently
        pass.
  B. STATIC TRIPWIRE on the REAL pin test: tests/test_web_terminal_data.py
     must still contain the fail-closed missing branch, the numstat
     clean-tree precondition, the LF normalization, and the live pin — and
     must NOT contain the old fail-open ``return`` shape — so the protocol
     cannot silently rot while this module green-lights a mirror.

Mechanics: module-scoped throwaway git repo (tmp_path_factory, git init +
``core.autocrlf false``), reset to the seed commit before each example.
Zero network, zero real ``runs/`` touches. H6-compatible via the
deterministic profile in tests/conftest.py (derandomize=True).
"""
from __future__ import annotations

import hashlib
import re
import subprocess
from dataclasses import dataclass
from itertools import count
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

_TESTS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _TESTS_DIR.parent

SEED_LINES = (
    '{"_header": {"kind": "seed", "note": "pbt35 throwaway repo"}}',
    '{"event": "data_ingest", "ts": "2026-12-10T10:00:00Z", "n": 1}',
    '{"event": "data_ingest", "ts": "2026-12-11T10:00:00Z", "n": 2}',
)
REL = "runs/ledger.jsonl"


class PinRefused(RuntimeError):
    """Mirror of the codified re-pin precondition: worktree != HEAD."""


# ---------------------------------------------------------------------------
# throwaway git repo (module-scoped) + protocol mirror kernel
# ---------------------------------------------------------------------------
@dataclass
class ProbeRepo:
    root: Path
    ledger: Path
    seed_sha: str
    seed_digest: str


def _git(repo: Path, *args: str, binary: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(repo), "-c", "commit.gpgsign=false", *args],
        check=True,
        capture_output=True,
        text=not binary,
    )


def _lf_digest(raw: bytes) -> str:
    """The pin's LF-normalized digest (tests/test_web_terminal_data.py:1512)."""
    return hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()


def _numstat(repo: Path, rel: str) -> str:
    proc = _git(repo, "diff", "--numstat", "--", rel)
    return proc.stdout.strip()


def pin_probe(repo: Path, rel: str) -> tuple[str, str]:
    """Mirror kernel of the ledger re-pin protocol.

    Missing ledger → hard AssertionError with the tracked/untracked
    diagnosis (G-06 fail-closed, :1483-1509); dirty worktree → PinRefused
    (re-pin precondition, :1593-1601); clean tree → (worktree digest, HEAD
    digest), both LF-normalized (:1512-1517).
    """
    path = repo / rel
    if not path.exists():
        tracked = subprocess.run(
            ["git", "-C", str(repo), "ls-files", "--error-unmatch", rel],
            capture_output=True,
        ).returncode == 0
        where = (
            "tracked but absent from the working copy (broken clone or "
            "accidental deletion; restore with: git checkout -- " + rel + ")"
            if tracked
            else "absent AND untracked (removed from the index or gitignored; "
            "untracking the audit root is a forbidden change)"
        )
        raise AssertionError(f"{rel} (the append-only audit ledger) is missing — {where}")
    dirty = _numstat(repo, rel)
    work = _lf_digest(path.read_bytes())
    head_raw = _git(repo, "show", f"HEAD:{rel}", binary=True).stdout
    head = _lf_digest(head_raw)
    if dirty:
        raise PinRefused(
            f"working copy != HEAD for {rel} ({dirty!r}) — re-pin forbidden: "
            "pins are computed against the COMMITTED audit chain, never "
            "against uncommitted working-copy rows (round-165 phantom pin)"
        )
    return work, head


@pytest.fixture(scope="module")
def probe_repo(tmp_path_factory) -> ProbeRepo:
    root = tmp_path_factory.mktemp("pbt35_ledger_repo")
    (root / "runs").mkdir()
    ledger = root / "runs" / "ledger.jsonl"
    ledger.write_bytes(("\n".join(SEED_LINES) + "\n").encode("utf-8"))
    _git(root, "-c", "init.defaultBranch=main", "init")
    _git(root, "config", "user.email", "pbt35@example.invalid")
    _git(root, "config", "user.name", "PBT Clean-Tree Probe")
    _git(root, "config", "core.autocrlf", "false")
    _git(root, "add", "-A")
    _git(root, "commit", "-m", "seed ledger")
    seed_sha = _git(root, "rev-parse", "HEAD").stdout.strip()
    return ProbeRepo(
        root=root,
        ledger=ledger,
        seed_sha=seed_sha,
        seed_digest=_lf_digest(ledger.read_bytes()),
    )


_EXAMPLE = count()


def _reset_to_seed(repo: ProbeRepo) -> None:
    _git(repo.root, "reset", "--hard", repo.seed_sha)


def _append_bytes(n_appends: int, row_form: str, trailing_nl: bool, idx: int) -> bytes:
    lines: list[str] = []
    for i in range(n_appends):
        if row_form == "jsonl":
            lines.append(
                f'{{"event": "data_ingest", "ts": "2026-12-12T00:00:{i:02d}Z", '
                f'"idx": {idx}}}'
            )
        elif row_form == "torn":
            lines.append('{"event": "data_ingest", "ts": "2026-12-')
        elif row_form == "blank":
            lines.append("")
        else:  # ws
            lines.append("   ")
    blob = "".join(line + "\n" for line in lines)
    last = lines[-1] if lines else ""
    # a missing final newline is only a real append when the last line is
    # non-empty (stripping it from a blank line would append zero bytes)
    if not trailing_nl and last != "":
        blob = blob[:-1]
    return blob.encode("utf-8")


# ---------------------------------------------------------------------------
# A. the property
# ---------------------------------------------------------------------------
@st.composite
def _gate_case(draw) -> tuple:
    n_appends = draw(st.integers(min_value=0, max_value=8))
    row_form = draw(st.sampled_from(["jsonl", "torn", "blank", "ws"]))
    trailing_nl = draw(st.booleans())
    miss_arm = draw(st.sampled_from([
        "none", "none", "tracked_missing", "untracked_missing",
    ]))
    return n_appends, row_form, trailing_nl, miss_arm


@given(case=_gate_case())
def test_property_repin_requires_clean_tree(probe_repo: ProbeRepo, case: tuple) -> None:
    """PBT-35 P1-P4: dirty worktree → refused (and the would-be pin digest
    differs from the committed chain — the phantom-pin hazard); clean tree →
    allowed with digest == HEAD; committed appends move the pin exactly
    once; missing ledger → hard red with diagnosis."""
    n_appends, row_form, trailing_nl, miss_arm = case
    idx = next(_EXAMPLE)
    _reset_to_seed(probe_repo)

    if miss_arm == "tracked_missing":
        probe_repo.ledger.unlink()
        with pytest.raises(AssertionError, match="tracked but absent"):
            pin_probe(probe_repo.root, REL)
        return
    if miss_arm == "untracked_missing":
        probe_repo.ledger.unlink()
        _git(probe_repo.root, "rm", "--cached", REL)
        with pytest.raises(AssertionError, match="untracked"):
            pin_probe(probe_repo.root, REL)
        return

    if n_appends:
        probe_repo.ledger.write_bytes(
            probe_repo.ledger.read_bytes()
            + _append_bytes(n_appends, row_form, trailing_nl, idx)
        )
        # P2 — the uncommitted diff is append-only shaped: N in, 0 out
        stat = _numstat(probe_repo.root, REL)
        cols = stat.split("\t")
        assert int(cols[0]) == n_appends
        assert int(cols[1]) == 0

        # P1 — the gate fires, and the dirty copy's digest is NOT the
        # committed digest: re-pinning now would encode phantom rows
        # (the round-165 mechanism, caught before it can pin).
        dirty_digest = _lf_digest(probe_repo.ledger.read_bytes())
        with pytest.raises(PinRefused):
            pin_probe(probe_repo.root, REL)
        assert dirty_digest != probe_repo.seed_digest

        # the protocol's remedy: the append lands as a commit first, the
        # re-pin rides the same batch — gate then passes on the new truth
        _git(probe_repo.root, "add", REL)
        _git(probe_repo.root, "commit", "-m", "pbt35 append")
        work, head = pin_probe(probe_repo.root, REL)
        assert work == head
        assert work != probe_repo.seed_digest  # the pin moves with the batch
    else:
        # P3 — clean tree: gate passes, digest equals HEAD == the seed pin
        work, head = pin_probe(probe_repo.root, REL)
        assert work == head == probe_repo.seed_digest


# ---------------------------------------------------------------------------
# B. static tripwire on the real pin test
# ---------------------------------------------------------------------------
def test_real_pin_test_still_carries_the_protocol() -> None:
    """The mirror kernel above only stays honest while the REAL pin test
    (tests/test_web_terminal_data.py) still carries the codified protocol.
    Tripwire on the load-bearing tokens: fail-closed missing branch, numstat
    clean-tree precondition, LF normalization, a live 64-hex pin assertion —
    and the ABSENCE of the old fail-open ``return`` shape.

    Note (2026-12-11): the tripwire deliberately does NOT pin the literal
    digest VALUE — the pin value legitimately changes on every protocol-
    compliant re-pin (see the re-pin history in test_web_terminal_data.py).
    What must never change is the assert shape itself."""
    src = (_TESTS_DIR / "test_web_terminal_data.py").read_text(encoding="utf-8")
    for token in (
        "runs/ledger.jsonl",
        "--error-unmatch",
        "raise AssertionError",
        "--numstat",
        'replace(b"\\r\\n", b"\\n")',
    ):
        assert token in src, f"pin protocol token went missing: {token!r}"
    # the pin assert must still exist in its canonical 64-hex shape; the
    # concrete value is owned by the re-pin protocol, not by this tripwire
    assert re.search(
        r'assert digest == "[0-9a-f]{64}"', src
    ), "live pin assert (assert digest == <64-hex>) went missing"
    # the pre-F1b fail-open shapes must never come back
    assert "return  # fresh CI checkout may lack" not in src
    assert re.search(r"if not ledger\.exists\(\):\s*\n\s*return\b", src) is None, (
        "fail-open missing-ledger branch resurfaced in the ledger pin test"
    )
