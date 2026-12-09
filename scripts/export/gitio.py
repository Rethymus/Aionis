"""Git collectors for the terminal export panels (2026-12-09 monolith split).

Two local-read-only git consumers unified (design 2.1): last-commit dates via
one `git log --name-only` walk (memoized per run) and HEAD blob fingerprints
via a single long-lived `git cat-file --batch` child (round-28 batch/single-
process optimizations kept verbatim, design invariant I8). Move-only cut from
export_terminal_data.py."""
from __future__ import annotations

import hashlib
import json

from export.common import WEB

# B3: export_knowledge_shelf used to run one `git log -1` subprocess PER doc
# (~75 docs/decisions files). One `git log --name-only` walk over HEAD
# builds the whole path -> last-commit-date map in a single process; each
# `_ks_git_date` call then reads the memo. Same values as the per-file calls
# (first appearance of a path in the newest-first history = its last commit;
# paths that never appear — untracked/new — degrade to the same honest null).
_KS_GIT_DATE_CACHE: dict[str, str | None] | None = None


def _ks_git_date_map() -> dict[str, str | None]:
    """One-process map of {repo-relative path: last-commit YYYY-MM-DD}.

    Walks the full HEAD history newest-first; the FIRST time a path appears
    is its most recent touching commit. Local repo only — no network, no
    fetch; any git failure degrades every entry to None (honest null)."""
    import subprocess  # local-repo query; no network, no fetch

    global _KS_GIT_DATE_CACHE
    if _KS_GIT_DATE_CACHE is not None:
        return _KS_GIT_DATE_CACHE
    dates: dict[str, str | None] = {}
    try:
        out = subprocess.run(  # fixed argv, no user input
            ["git", "-c", "core.quotePath=false", "log",
             "--name-only", "--pretty=format:%x00%cI", "HEAD", "--"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            check=True,
        ).stdout
    except Exception:  # noqa: BLE001 — git-date probe outside a repo; cache None dates
        _KS_GIT_DATE_CACHE = dates
        return dates  # outside a repo / git unavailable: every date None
    current_date: str | None = None
    for line in out.split("\n"):
        if line.startswith("\x00"):
            current_date = line[1:11] if len(line) >= 11 else None
            continue
        rel = line.strip()
        if rel and current_date and rel not in dates:
            dates[rel] = current_date
    _KS_GIT_DATE_CACHE = dates
    return dates


def _ks_git_date(rel: str) -> str | None:
    """Last commit date (YYYY-MM-DD) that touched the file — LOCAL git only."""
    return _ks_git_date_map().get(rel)


def _panel_fname(name: str) -> str:
    """Registration names are bare keys ('ark'), files are '<key>.json'
    (round-245 bug: both fingerprint readers did WEB/name and found NOTHING
    for every panel — the registry has been vacuous since round 213)."""
    return name if name.endswith(".json") else f"{name}.json"


class _HeadBlobReader:
    """Long-lived ``git cat-file --batch`` child — ONE process for every HEAD
    blob read in this run (B3: ``_committed_fingerprint`` used to spawn one
    `git show` per panel, ~59 processes per export).

    Request/response protocol per spec: write ``<spec>\n``, read the header
    line (``<spec> missing`` or ``<spec> blob <size>``), then read exactly
    ``size`` bytes + the trailing LF. Any failure kills the child; the next
    call transparently re-spawns. Local repo only — no network."""

    def __init__(self) -> None:
        self._proc: object | None = None
        self._atexit_registered = False

    def _spawn(self):
        import atexit
        import subprocess

        try:
            proc = subprocess.Popen(
                ["git", "cat-file", "--batch"],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                cwd=WEB.parent.parent,
            )
        except OSError:
            return None
        if not self._atexit_registered:
            atexit.register(self.close)
            self._atexit_registered = True
        return proc

    def get(self, spec: str) -> bytes | None:
        proc = self._proc if (self._proc is not None and self._proc.poll() is None) else None
        if proc is None:
            proc = self._spawn()
            self._proc = proc
        if proc is None:
            return None  # git unavailable: identical to "not in HEAD"
        try:
            proc.stdin.write((spec + "\n").encode("utf-8"))
            proc.stdin.flush()
            header = proc.stdout.readline()
            if not header:
                raise RuntimeError("cat-file closed the pipe")
            parts = header.decode("utf-8", errors="replace").strip().split(" ")
            if len(parts) < 2 or parts[-1] == "missing":
                return None
            size = int(parts[-1])
            content = proc.stdout.read(size)
            if content is None or len(content) != size:
                raise RuntimeError("short read from cat-file")
            proc.stdout.read(1)  # trailing LF after the blob
            return content
        except Exception:  # noqa: BLE001 — broken head-reader child torn down; next call re-spawns
            # Broken child: tear it down; the next call re-spawns fresh.
            self.close()
            return None

    def close(self) -> None:
        proc, self._proc = self._proc, None
        if proc is None:
            return
        try:
            if proc.stdin is not None:
                proc.stdin.close()
            if proc.stdout is not None:
                proc.stdout.close()
            proc.terminate()
            proc.wait(timeout=5)
        except Exception:  # noqa: BLE001 — teardown swallow (audit-D whitelist: terminate/wait race)
            pass


_HEAD_READER = _HeadBlobReader()
# Per-run memo: names are fingerprinted once (the wrapper calls this exactly
# once per panel per run, but pass-2/panel_changes flows may re-query).
_COMMITTED_FP_CACHE: dict[str, tuple[str, str | None]] = {}


def _committed_fingerprint(name: str) -> tuple[str, str | None]:
    """Fingerprint of the file AS LAST COMMITTED (git HEAD).

    Round 243 bug fix: the lane runs export_terminal_data TWICE per evening
    (pass 2 picks up the pct parse). The intra-process before/after capture
    made pass 2 record changed=0 for everything (its "before" was pass 1's
    fresh output), erasing the evening's true delta story from the registry.
    Comparing against HEAD instead makes the registry mean "vs last commit"
    — stable across passes. Untracked files have no HEAD version (new panel
    = empty before, honestly "changed" once written).

    B3: the HEAD blob is read through ONE shared ``git cat-file --batch``
    child (see :class:`_HeadBlobReader`) instead of one `git show` per
    panel; results are memoized per name for the run. Byte semantics are
    unchanged (HEAD content or the honest ("", None) when absent)."""
    if name in _COMMITTED_FP_CACHE:
        return _COMMITTED_FP_CACHE[name]
    raw = _HEAD_READER.get(f"HEAD:web/src/data/aionis/{_panel_fname(name)}")
    if raw is None:
        out = ("", None)
        _COMMITTED_FP_CACHE[name] = out
        return out
    try:
        payload = json.loads(raw)
        as_of = payload.get("as_of")
        payload.pop("snapshot_ts", None)
        content = json.dumps(payload, sort_keys=True, ensure_ascii=False)
        sha = hashlib.sha256(content.encode("utf-8")).hexdigest()[:12]
        out = (sha, str(as_of) if as_of is not None else None)
    except Exception:  # noqa: BLE001 — unreadable committed artifact -> raw-hash fingerprint
        out = (hashlib.sha256(raw).hexdigest()[:12], None)
    _COMMITTED_FP_CACHE[name] = out
    return out


def _panel_fingerprint(name: str) -> tuple[str, str | None]:
    """Content fingerprint EXCLUDING snapshot_ts (every _stamp call refreshes
    it, so raw-byte comparison would mark every panel "changed" every run —
    meaningless). Hash the canonical re-serialization with snapshot_ts
    dropped; as_of still reported separately (it IS the freshness signal)."""
    fp = WEB / _panel_fname(name)
    if not fp.exists():
        return ("", None)
    raw = fp.read_bytes()
    try:
        payload = json.loads(raw)
        as_of = payload.get("as_of")
        payload.pop("snapshot_ts", None)
        content = json.dumps(payload, sort_keys=True, ensure_ascii=False)
        sha = hashlib.sha256(content.encode("utf-8")).hexdigest()[:12]
        return (sha, str(as_of) if as_of is not None else None)
    except Exception:  # noqa: BLE001 — same raw-hash fallback for the gitignored bytes
        sha = hashlib.sha256(raw).hexdigest()[:12]
        return (sha, None)
