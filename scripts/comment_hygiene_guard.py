"""Comment-hygiene guard — static rules hygiene gate for Python + web + CI.

规则基建批 (2026-12-09, engineer-2 规则/配置/惰性清理条目). Follows the
scripts/anchor_guard.py tradition: pure stdlib, argparse CLI, explicit exit
code semantics, JSON whitelist, UTF-8 output reconfigure. Diagnose-only:
never writes/repairs anything (repair is a human diff, the guard only reports).

Rules (v1, scope src/ scripts/ tests/ dashboard/ for R1-R5; web + the
refresh-terminal-data workflow for R6):
- R1  noqa directive with a rule code that is NOT covered by pyproject
      [tool.ruff.lint] select — or shadowed by a matching per-file-ignores
      entry (the directive can never fire there; ruff's RUF100 does the
      dynamic half, this is the static half so pytest gates it without ruff).
- R2  ``except Exception``/``except BaseException`` whose body within 2 lines
      is a bare ``pass`` with NO disclosure comment in the same segment
      (noqa-with-reason or a ``# pragma`` reason counts as disclosure).
      Whitelisted audit-D sites are exempt (declared semantics).
- R3  line-leading comment containing a forbidden token
      (FIXME|HACK|XXX|WORKAROUND|hotfix|临时方案|权宜). Docstrings are NOT
      comments — descriptions of the outside world stay legal.
- R4  bare decorative divider ``# ---{6,}`` with no comment text on either
      adjacent line (a divider must label a section; the closing line of a
      ``# ---`` / text / ``# ---`` sandwich is fine because its previous
      line is text).
- R5  ``# pragma: no cover`` without a `` - ``/`` — `` reason suffix.
- R6  web-side banned tokens (TODO|FIXME|HACK|WORKAROUND|@ts-ignore|as any)
      in web/src + web/scripts code files; eslint-disable WITHOUT a ``--``
      reason suffix; refresh-terminal-data.yml ``continue-on-error:`` lines
      without a same-line ``# <reason>`` tail; and the total
      continue-on-error count over the configured ceiling (17 baseline,
      recorded in the whitelist JSON — raising it is a conscious decision).

Exit semantics: violations > 0 -> exit 1 (this guard IS the pytest gate;
test_repo_comment_hygiene runs it against the real repo). ``--report-only``
reports without failing (fail-soft escape hatch for local triage).
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_WHITELIST = Path(__file__).resolve().parent / "comment_hygiene_whitelist.json"

# R1-R5 scan roots (repo-relative). archive/ is NOT under these roots; .venv
# and node_modules are pruned defensively in case they ever nest inside.
SCAN_ROOTS = ("src", "scripts", "tests", "dashboard")
PRUNE_DIRS = frozenset(
    {".git", ".venv", "__pycache__", "node_modules", ".next", "dist", "web", "archive"}
)

# R6 web-side roots + code extensions (data JSONs deliberately excluded:
# company name data legitimately contains tokens like "HACKETT GROUP").
WEB_ROOTS = ("web/src", "web/scripts")
WEB_EXTS = frozenset({".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"})

# The workflow whose degrade-continues are governed (one lane, one ceiling).
REFRESH_WORKFLOW = ".github/workflows/refresh-terminal-data.yml"

# ---------------------------------------------------------------- R1: noqa
NOQA_RE = re.compile(r"(\bruff:\s*)?\bnoqa\b\s*:?\s*([A-Z]+[0-9]{3}(?:\s*,\s*[A-Z]+[0-9]{3})*)")

# --------------------------------------------------------------- R2: pass
EXCEPT_RE = re.compile(r"^\s*except\s+(Exception|BaseException)\b.*:\s*$")
EXCEPT_INLINE_PASS_RE = re.compile(
    r"^\s*except\s+(?:Exception|BaseException)\b[^:]*:\s*pass\s*(#.*)?$"
)
# Directive words carry machine codes; a REASON tail after them is the human
# disclosure (a bare "noqa <code> - reason" tail, e.g. logout best-effort,
# IS disclosed). Written without the literal directive spelling so ruff
# never parses these prose examples as real suppression directives.
_DIRECTIVE_WORDS = ("noqa", "pragma:")


def _has_disclosure(lines: list[str], lo: int, hi: int) -> bool:
    """True when any line in [lo, hi) carries a human-readable comment.

    A bare ``# noqa: CODE`` with no reason tail does NOT count — stripping
    only the codes must leave actual prose behind.
    """
    for idx in range(lo, hi):
        if "#" not in lines[idx]:
            continue
        tail = lines[idx].split("#", 1)[1].strip()
        for word in _DIRECTIVE_WORDS:
            if tail.startswith(word):
                stripped = re.sub(r"[A-Z]+[0-9]{3}|noqa|pragma:\s*no\s*cover", "", tail)
                stripped = re.sub(r"[-—:,]", "", stripped).strip()
                if len(stripped) >= 3:
                    return True
                break
        else:
            if tail:
                return True
    return False


# --------------------------------------------------------------- R3: words
R3_TOKENS = tuple(
    re.compile(r"\b" + t + r"\b") for t in ("FIXME", "HACK", "XXX", "WORKAROUND", "hotfix")
)
R3_CJK_TOKENS = ("临时方案", "权宜")
LINE_COMMENT_RE = re.compile(r"^\s*#")

# --------------------------------------------------------------- R4: rules
DIVIDER_RE = re.compile(r"^\s*#\s*-{6,}\s*$")
ANY_COMMENT_RE = re.compile(r"^\s*#")

# --------------------------------------------------------------- R5: pragma
# The (?:^|\s) prefix keeps prose mentions (docstrings describing the rule,
# inline strings like `x pragma: no cover y`) from matching — a real
# coverage pragma always has whitespace or line start before its ``#``.
PRAGMA_RE = re.compile(r"(?:^|\s)#\s*pragma:\s*no\s*cover")
# The reason may trail directly OR after a same-line suppression directive:
# any `- <word>` after the pragma counts (the prose above deliberately avoids
# the literal directive spelling so ruff never parses this comment as real).
# A bare pragma with nothing after it stays a violation.
PRAGMA_REASON_RE = re.compile(r"[-—]\s*\S")

# --------------------------------------------------------------- R6: web
WEB_TOKENS = tuple(
    re.compile(p) for p in (r"\bTODO\b", r"\bFIXME\b", r"\bHACK\b", r"\bWORKAROUND\b")
)
WEB_EXACT_TOKENS = ("@ts-ignore",)
WEB_AS_ANY_RE = re.compile(r"\bas\s+any\b")
ESLINT_DISABLE_RE = re.compile(r"eslint-disable")
CONTINUE_ON_ERROR_RE = re.compile(r"^\s*continue-on-error:")


@dataclass(frozen=True)
class Finding:
    rule: str
    path: str  # repo-relative posix
    line: int  # 1-based, 0 = file-level
    detail: str

    @property
    def where(self) -> str:
        return f"{self.path}:{self.line}" if self.line else self.path


@dataclass(frozen=True)
class RuffConfig:
    select: tuple[str, ...]
    per_file_ignores: tuple[tuple[str, tuple[str, ...]], ...]

    def covers(self, code: str) -> bool:
        return any(code == s or code.startswith(s) for s in self.select)

    def shadowed(self, rel_posix: str, code: str) -> bool:
        for pattern, codes in self.per_file_ignores:
            if fnmatch.fnmatch(rel_posix, pattern) and code in codes:
                return True
        return False


def load_ruff_config(repo: Path) -> RuffConfig | None:
    """Parse [tool.ruff.lint] select + per-file-ignores (stdlib only).

    tomllib on 3.11+; a bracket-regex fallback keeps the guard importable on
    3.10 (requires-python floor) without adding a TOML dependency.
    """
    p = repo / "pyproject.toml"
    if not p.is_file():
        return None
    text = p.read_text(encoding="utf-8", errors="replace")
    try:
        import tomllib  # availability probe only; parse by hand below
    except ImportError:
        tomllib = None  # type: ignore[assignment]
    if tomllib is not None:
        data = tomllib.loads(text)
        lint = data.get("tool", {}).get("ruff", {}).get("lint", {})
        select = tuple(lint.get("select", []))
        pfi = tuple(
            (str(k), tuple(v))
            for k, v in lint.get("per-file-ignores", {}).items()
        )
        return RuffConfig(select=select, per_file_ignores=pfi)
    # 3.10 fallback: pull just the two tables by regex (format owned by this
    # repo; changes to the TOML shape would surface as a config-parse skip).
    sel = re.search(r"\[tool\.ruff\.lint\]\s*select\s*=\s*\[([^\]]*)\]", text)
    select = tuple(re.findall(r'"([^"]+)"', sel.group(1))) if sel else ()
    pfi: list[tuple[str, tuple[str, ...]]] = []
    block = re.search(r"\[tool\.ruff\.lint\.per-file-ignores\](.*?)(?:\n\[|\Z)", text, re.S)
    if block:
        for k, v in re.findall(r'"([^"]+)"\s*=\s*\[([^\]]*)\]', block.group(1)):
            pfi.append((k, tuple(re.findall(r'"([^"]+)"', v))))
    return RuffConfig(select=select, per_file_ignores=tuple(pfi))


def _iter_py_files(repo: Path, scan_roots: tuple[str, ...]) -> list[Path]:
    out: list[Path] = []
    for root in scan_roots:
        base = repo / root
        if not base.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [d for d in dirnames if d not in PRUNE_DIRS]
            for f in filenames:
                if f.endswith(".py"):
                    out.append(Path(dirpath) / f)
    return sorted(out)


def _iter_web_files(repo: Path) -> list[Path]:
    out: list[Path] = []
    for root in WEB_ROOTS:
        base = repo / root
        if not base.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [d for d in dirnames if d not in PRUNE_DIRS]
            for f in filenames:
                if Path(f).suffix in WEB_EXTS:
                    out.append(Path(dirpath) / f)
    return sorted(out)


def _rel(path: Path, repo: Path) -> str:
    try:
        return path.relative_to(repo).as_posix()
    except ValueError:
        return path.as_posix()


def check_r1(lines: list[str], rel: str, cfg: RuffConfig | None) -> list[tuple[int, str]]:
    """noqa codes outside select / shadowed by per-file-ignores."""
    hits: list[tuple[int, str]] = []
    if cfg is None:
        return hits
    for i, line in enumerate(lines, 1):
        for m in NOQA_RE.finditer(line):
            for code in re.findall(r"[A-Z]+[0-9]{3}", m.group(2)):
                if not cfg.covers(code):
                    hits.append((i, f"noqa {code} not in pyproject select set"))
                elif cfg.shadowed(rel, code):
                    hits.append((i, f"noqa {code} shadowed by per-file-ignores"))
    return hits


def check_r2(lines: list[str]) -> list[tuple[int, str]]:
    hits: list[tuple[int, str]] = []
    for i, line in enumerate(lines):
        m = EXCEPT_INLINE_PASS_RE.match(line)
        if m:
            # Inline except/pass: the line itself is the whole segment.
            if not _has_disclosure(lines, i, i + 1):
                hits.append((i + 1, "inline `except Exception: pass` with no disclosure"))
            continue
        if not EXCEPT_RE.match(line):
            continue
        indent = len(line) - len(line.lstrip())
        for j in (i + 1, i + 2):
            if j >= len(lines):
                break
            body = lines[j].strip()
            if body.startswith("#"):
                continue  # comment lines inside the window are fine
            if body == "pass" and (len(lines[j]) - len(lines[j].lstrip())) > indent:
                if not _has_disclosure(lines, i, j + 1):
                    hits.append((i + 1, "`except Exception` with bare `pass`, no disclosure"))
                break
            if body:
                break  # real statement — not a silent swallow
    return hits


def check_r3(lines: list[str]) -> list[tuple[int, str]]:
    hits: list[tuple[int, str]] = []
    for i, line in enumerate(lines, 1):
        if not LINE_COMMENT_RE.match(line):
            continue
        for rx in R3_TOKENS:
            m = rx.search(line)
            if m:
                hits.append((i, f"forbidden comment token {m.group(0)!r}"))
        for tok in R3_CJK_TOKENS:
            if tok in line:
                hits.append((i, f"forbidden comment token {tok!r}"))
    return hits


def check_r4(lines: list[str]) -> list[tuple[int, str]]:
    hits: list[tuple[int, str]] = []
    for i, line in enumerate(lines):
        if not DIVIDER_RE.match(line):
            continue
        prev = lines[i - 1] if i else ""
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        if not ANY_COMMENT_RE.match(prev) and not ANY_COMMENT_RE.match(nxt):
            hits.append((i + 1, "bare decorative divider with no comment text beside it"))
    return hits


def check_r5(lines: list[str]) -> list[tuple[int, str]]:
    hits: list[tuple[int, str]] = []
    for i, line in enumerate(lines, 1):
        m = PRAGMA_RE.search(line)
        if m and not PRAGMA_REASON_RE.search(line[m.end():]):
            hits.append((i, "`# pragma: no cover` without ` - <reason>` suffix"))
    return hits


def check_r6_web(lines: list[str]) -> list[tuple[int, str]]:
    hits: list[tuple[int, str]] = []
    for i, line in enumerate(lines, 1):
        for rx in WEB_TOKENS:
            m = rx.search(line)
            if m:
                hits.append((i, f"web banned token {m.group(0)!r}"))
        for tok in WEB_EXACT_TOKENS:
            if tok in line:
                hits.append((i, f"web banned token {tok!r}"))
        if WEB_AS_ANY_RE.search(line):
            hits.append((i, "web banned token `as any`"))
        if ESLINT_DISABLE_RE.search(line) and " -- " not in line:
            hits.append((i, "eslint-disable without `-- <reason>` suffix"))
    return hits


def check_r6_workflow(text: str, ceiling: int) -> list[tuple[int, str]]:
    hits: list[tuple[int, str]] = []
    count = 0
    for i, line in enumerate(text.splitlines(), 1):
        if not CONTINUE_ON_ERROR_RE.match(line):
            continue
        count += 1
        if "#" not in line:
            hits.append((i, "continue-on-error without same-line `# <reason>` tail"))
    if count > ceiling:
        hits.append(
            (0, f"continue-on-error count {count} exceeds ceiling {ceiling} (whitelist)")
        )
    return hits


def load_whitelist(path: Path) -> dict:
    if not path.is_file():
        return {"r2_bare_pass": {}, "r6_max_continue_on_error": 17}
    data = json.loads(path.read_text(encoding="utf-8"))
    data.setdefault("r2_bare_pass", {})
    data.setdefault("r6_max_continue_on_error", 17)
    return data


def run(
    repo: Path,
    whitelist_path: Path | None = None,
    scan_roots: tuple[str, ...] = SCAN_ROOTS,
    with_web: bool = True,
) -> tuple[dict[str, int], list[Finding]]:
    """Run all rules; returns (per-rule violation counts, findings)."""
    wl = load_whitelist(whitelist_path or DEFAULT_WHITELIST)
    cfg = load_ruff_config(repo)
    findings: list[Finding] = []
    excludes = tuple(wl.get("scan_excludes", ()))

    for path in _iter_py_files(repo, scan_roots):
        rel = _rel(path, repo)
        if any(fnmatch.fnmatch(rel, pat) for pat in excludes):
            continue  # e.g. this guard's own test file: its fixtures quote the
            # forbidden tokens as string literals; text scanning is intentional.
        text = path.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()
        for lineno, detail in check_r1(lines, rel, cfg):
            findings.append(Finding("R1", rel, lineno, detail))
        for lineno, detail in check_r2(lines):
            key = f"{rel}:{lineno}"
            if key in wl["r2_bare_pass"]:
                continue  # audited declared-semantics site
            findings.append(Finding("R2", rel, lineno, detail))
        for lineno, detail in check_r3(lines):
            findings.append(Finding("R3", rel, lineno, detail))
        for lineno, detail in check_r4(lines):
            findings.append(Finding("R4", rel, lineno, detail))
        for lineno, detail in check_r5(lines):
            key = f"{rel}:{lineno}"
            if key in wl.get("r5_pragma_no_reason", {}):
                continue  # parallel-batch handoff, see whitelist entry
            findings.append(Finding("R5", rel, lineno, detail))

    if with_web:
        for path in _iter_web_files(repo):
            rel = _rel(path, repo)
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
            for lineno, detail in check_r6_web(lines):
                findings.append(Finding("R6", rel, lineno, detail))
        wf = repo / REFRESH_WORKFLOW
        if wf.is_file():
            text = wf.read_text(encoding="utf-8", errors="replace")
            ceiling = int(wl["r6_max_continue_on_error"])
            for lineno, detail in check_r6_workflow(text, ceiling):
                findings.append(Finding("R6", REFRESH_WORKFLOW, lineno, detail))

    summary: dict[str, int] = {f"R{i}": 0 for i in range(1, 7)}
    for f in findings:
        summary[f.rule] += 1
    return summary, findings


def _report(summary: dict[str, int], findings: list[Finding]) -> None:
    for f in sorted(findings, key=lambda x: (x.rule, x.path, x.line)):
        print(f"{f.rule}  {f.where}  {f.detail}")
    print(
        "summary: "
        + " ".join(f"{k}={summary[k]}" for k in sorted(summary))
        + f"  total={sum(summary.values())}"
    )


def main(argv: list[str] | None = None, repo: Path = REPO_ROOT) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(
        description="Comment-hygiene guard: noqa/select, silent swallows, "
        "forbidden tokens, stray dividers, pragma reasons, web+CI tokens "
        "(diagnose-only; hard exit gate for pytest)."
    )
    parser.add_argument("--repo", type=Path, default=repo, help="repo root to scan")
    parser.add_argument(
        "--whitelist", type=Path, default=DEFAULT_WHITELIST, help="whitelist JSON path"
    )
    parser.add_argument(
        "--scan-root",
        action="append",
        default=None,
        metavar="DIR",
        help="restrict the R1-R5 python scan to these roots (repeatable; "
        "default: src scripts tests dashboard)",
    )
    parser.add_argument(
        "--no-web", action="store_true", help="skip the R6 web/workflow checks"
    )
    parser.add_argument(
        "--report-only",
        action="store_true",
        help="always exit 0 even with violations (fail-soft triage mode)",
    )
    args = parser.parse_args(argv)
    scan_roots = tuple(args.scan_root) if args.scan_root else SCAN_ROOTS
    summary, findings = run(
        args.repo, args.whitelist, scan_roots=scan_roots, with_web=not args.no_web
    )
    _report(summary, findings)
    if args.report_only:
        return 0
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
