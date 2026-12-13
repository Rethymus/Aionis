"""Metamorphic batch — MR-M4 fingerprint-pipeline parse idempotency (F idempotency class).

Registry: reports/design/2026-12-10-pbt-registry-draft.md — NEW metamorphic
relation of this batch (no historical pit ID; registered here as MR-M4),
anchored on the F 幂等类 (§六) and on pinned PBT-32 (【已钉】
tests/test_property_fingerprint_equivalence.py). The registry protocol's
normalizer N — parse bytes, pop ``snapshot_ts``, re-dump with
``sort_keys=True, ensure_ascii=False`` (scripts/export/gitio.py:178-186,
:199-208) — runs over ITS OWN output every pass-2/evening lane
(scripts/export/gitio.py:157-168: pass 2 re-fingerprints what pass 1
normalized); a non-idempotent normalizer would make the registry's verdict
depend on how many times a panel was processed, not on its content.

Metamorphic relation (transform T, oracle R): apply the pipeline's
normalizer N to an ALREADY-NORMALIZED payload — T = N∘N (and N after any
serialization variant) — the oracle is bit-frozen:

  P1 OPERATOR FIXED POINT — N(N(payload)) == N(payload), and the bytes of
     the canonical text re-parsed and re-dumped are BYTE-identical (bit
     identity, not just sha identity). as_of passes through N unchanged.
  P2 PANEL-WRITER PIPELINE IDEMPOTENCY — ``export.gitio._panel_fingerprint``
     over normalized file bytes equals the same fingerprint taken after the
     file is re-normalized and rewritten: re-processing a normalized panel
     never moves (sha, as_of).
  P3 COMMITTED-WRITER PIPELINE IDEMPOTENCY — the same for
     ``export.gitio._committed_fingerprint`` across an amended commit whose
     blob is the re-normalized form of the previous blob.
  P4 MEMO TRANSPARENCY — on unchanged input the per-run memo
     (``gitio._COMMITTED_FP_CACHE``) never changes the answer: warm-cache
     and cache-cleared calls agree (idempotency survives the B3
     memoization, gitio.py:150-152).
  P5 RAW-BRANCH STABILITY — non-JSON bytes take the honest raw-hash
     fallback (sha256(raw)[:12], None) on both writers, and re-processing
     the identical bytes is stable (the fallback branch is idempotent too).

Mechanics: REAL throwaway git repo (module-scoped tmp_path_factory fixture),
worktree committed + amended per example, gitio per-run state reset per
example (fresh cat-file child). H6-compatible via the deterministic default
profile (derandomize=True, max_examples=75).
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

_SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import export.gitio as gitio

# ---------------------------------------------------------------------------
# Strategies: JSON-round-trippable panel payload families (PBT-32 domain).
# ---------------------------------------------------------------------------
_JSON_VALUE = st.one_of(
    st.none(),
    st.booleans(),
    st.integers(min_value=-(10**9), max_value=10**9),
    st.floats(allow_nan=False, allow_infinity=False),
    st.text(
        alphabet=st.characters(codec="utf-8", min_codepoint=32, max_codepoint=0x4FFF),
        max_size=12,
    ),
)
_JSON_CONTAINER = st.one_of(
    _JSON_VALUE,
    st.lists(_JSON_VALUE, max_size=3),
    st.dictionaries(st.text(alphabet="abc_", max_size=6), _JSON_VALUE, max_size=3),
)
_PANEL_DICTS = st.dictionaries(
    keys=st.one_of(
        st.sampled_from(["as_of", "generated_at", "value", "note", "level"]),
        st.text(alphabet="xyz_", min_size=1, max_size=6),
    ),
    values=_JSON_CONTAINER,
    min_size=1,
    max_size=6,
)
_SNAP_TS = st.text(alphabet="0123456789T:-+Z.abc", min_size=8, max_size=24)
_PANEL_NAME = st.text(alphabet="abcdefgh", min_size=1, max_size=6)


def _is_non_json(raw: bytes) -> bool:
    """Filter predicate: keep only bytes that take the raw-hash fallback."""
    try:
        json.loads(raw)
    except Exception:  # noqa: BLE001 — probe IS the point: want the fallback branch
        return True
    return False


_RAW_BYTES = st.binary(min_size=1, max_size=48).filter(_is_non_json)


@pytest.fixture(scope="module")
def m4_repo_web(tmp_path_factory) -> Path:
    """One throwaway git repo per module; yields its web/src/data/aionis."""
    root = tmp_path_factory.mktemp("m4_idempotency_repo")
    web = root / "web" / "src" / "data" / "aionis"
    web.mkdir(parents=True)

    def _git(*args: str) -> None:
        subprocess.run(
            ["git", "-C", str(root), "-c", "commit.gpgsign=false", *args],
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

    _git("-c", "init.defaultBranch=main", "init")
    _git("config", "user.email", "m4-idempotency@example.invalid")
    _git("config", "user.name", "MR-M4 Idempotency Probe")
    # Byte-exact blobs: the host gitconfig may carry core.autocrlf=true
    # (Git-for-Windows default), which rewrites CRLF -> LF on `git add`,
    # making _committed_fingerprint diverge from _panel_fingerprint on the
    # P5 raw branch (MR-M4's oracle is bit-frozen). Repo-local opt-out plus
    # $GIT_DIR/info/attributes `* -text` (highest attribute precedence, so a
    # host core.attributesFile cannot re-enable conversion) quarantine this
    # throwaway repo from every host EOL policy.
    _git("config", "core.autocrlf", "false")
    (root / ".git" / "info" / "attributes").write_text("* -text\n", encoding="utf-8")
    yield web
    gitio._HEAD_READER.close()


def _git_head_exists(web: Path) -> bool:
    root = web.parent.parent.parent
    proc = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "--verify", "HEAD"],
        capture_output=True,
    )
    return proc.returncode == 0


def _write_and_commit(web: Path, files: dict[str, bytes]) -> None:
    """Stage ``files`` and commit — the initial commit, amended thereafter."""
    root = web.parent.parent.parent
    for stale in web.glob("*.json"):
        stale.unlink()
    for rel, raw in files.items():
        (web / rel).write_bytes(raw)
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True, capture_output=True)
    args = ["commit", "-m", "m4 probe"]
    if _git_head_exists(web):
        args += ["--amend", "--no-edit"]
    subprocess.run(
        ["git", "-C", str(root), "-c", "commit.gpgsign=false", *args],
        check=True,
        capture_output=True,
    )


def _reset_gitio_state(web: Path) -> None:
    """Per-example hygiene: fresh cat-file child + empty per-run memo."""
    gitio.WEB = web
    gitio._COMMITTED_FP_CACHE.clear()
    gitio._HEAD_READER.close()


def _normalize(raw: bytes) -> tuple[str, str | None]:
    """The writers' normalizer N, lifted verbatim from
    scripts/export/gitio.py:178-186 (parse -> pop snapshot_ts -> canonical
    dump). Returns (canonical_text, as_of)."""
    payload = json.loads(raw)
    as_of = payload.get("as_of")
    payload.pop("snapshot_ts", None)
    content = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return content, (str(as_of) if as_of is not None else None)


@given(
    payload=_PANEL_DICTS,
    snap=_SNAP_TS,
    written=_PANEL_NAME,
    raw_bytes=_RAW_BYTES,
    raw_name=_PANEL_NAME,
)
def test_parse_idempotency_invariants(
    m4_repo_web: Path,
    payload: dict,
    snap: str,
    written: str,
    raw_bytes: bytes,
    raw_name: str,
) -> None:
    """MR-M4: P1 operator fixed point + P2/P3 pipeline idempotency on both
    writers + P4 memo transparency + P5 raw-branch stability."""
    assume(written.lower() != raw_name.lower())

    body = dict(payload)
    body["snapshot_ts"] = snap
    canonical, expected_as_of = _normalize(json.dumps(body).encode("utf-8"))
    canonical_bytes = canonical.encode("utf-8")

    # P1 operator fixed point: N(N(payload)) bit-identical, as_of passthrough
    canon2, as_of2 = _normalize(canonical_bytes)
    assert canon2 == canonical
    assert canon2.encode("utf-8") == canonical_bytes
    assert as_of2 == expected_as_of

    orig_web = gitio.WEB
    try:
        # P2 panel writer: normalized file re-normalized -> fingerprint frozen
        _reset_gitio_state(m4_repo_web)
        (m4_repo_web / f"{written}.json").write_bytes(canonical_bytes)
        fp1 = gitio._panel_fingerprint(written)
        assert fp1 == (hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:12], expected_as_of)

        renorm, renorm_as_of = _normalize((m4_repo_web / f"{written}.json").read_bytes())
        assert (renorm, renorm_as_of) == (canonical, expected_as_of)
        (m4_repo_web / f"{written}.json").write_bytes(renorm.encode("utf-8"))
        assert gitio._panel_fingerprint(written) == fp1

        # P3 committed writer: normalized blob re-normalized -> fingerprint frozen
        _reset_gitio_state(m4_repo_web)
        _write_and_commit(m4_repo_web, {f"{written}.json": canonical_bytes})
        cfp1 = gitio._committed_fingerprint(written)
        assert cfp1 == fp1  # dual-writer identity on the normalized form

        blob2 = _normalize(
            subprocess.run(
                ["git", "-C", str(m4_repo_web.parent.parent.parent), "show",
                 f"HEAD:web/src/data/aionis/{written}.json"],
                check=True, capture_output=True,
            ).stdout
        )[0]
        _reset_gitio_state(m4_repo_web)
        _write_and_commit(m4_repo_web, {f"{written}.json": blob2.encode("utf-8")})
        assert gitio._committed_fingerprint(written) == cfp1

        # P4 memo transparency: warm-cache vs cache-cleared calls agree
        warm = gitio._committed_fingerprint(written)
        gitio._COMMITTED_FP_CACHE.clear()
        cold = gitio._committed_fingerprint(written)
        assert warm == cold == cfp1
        assert gitio._panel_fingerprint(written) == fp1

        # P5 raw branch: non-JSON bytes -> raw fallback, stable under re-processing
        _reset_gitio_state(m4_repo_web)
        (m4_repo_web / f"{raw_name}.json").write_bytes(raw_bytes)
        rfp1 = gitio._panel_fingerprint(raw_name)
        assert rfp1 == (hashlib.sha256(raw_bytes).hexdigest()[:12], None)
        (m4_repo_web / f"{raw_name}.json").write_bytes(raw_bytes)
        assert gitio._panel_fingerprint(raw_name) == rfp1

        _reset_gitio_state(m4_repo_web)
        _write_and_commit(m4_repo_web, {f"{raw_name}.json": raw_bytes})
        assert gitio._committed_fingerprint(raw_name) == rfp1
    finally:
        gitio.WEB = orig_web
        gitio._COMMITTED_FP_CACHE.clear()
        gitio._HEAD_READER.close()
