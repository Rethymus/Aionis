"""Knowledge-shelf exporter (2026-12-09 monolith split, move-only).

Method shelf catalog over docs/ + decisions/ (design 2.1): the five-rail
category whitelist, curated evidence-artifact hashes, teaser mining, and
export_knowledge_shelf. The round-34 leaf import (ks_sources) lives here at
module top — legal, one-way, no noqa (design 1.3: the historical
dossier<->shelf content-hash cycle is dead; ks_sources imports nothing)."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

# Curated outbound bookmarks moved verbatim to scripts/ks_sources.py (round-34:
# single source of truth shared with export_research_dossier — breaks the
# circular hash dependency dossier<->shelf).
from ks_sources import RESEARCH_SOURCES as _KS_RESEARCH_SOURCES

from export.common import WEB, _stamp
from export.gitio import _ks_git_date

# --- knowledge shelf (browsable library over the repo's own method docs) ------
#
# The reference "bookshelf" equivalent, done WITHOUT content appropriation:
# layer 1 is Aionis's OWN method library (docs/ + decisions/ — repo PolyForm-NC, zero
# third-party copyright surface): a catalog of metadata + a first-paragraph
# teaser extracted at EXPORT time into the tracked JSON (the web build
# environment has no repo files, so the panel must carry its own catalog),
# with the full text staying on GitHub (link-out). Layer 2 is a FIXED
# editorially-curated bookmark list of first-hand public research sources —
# link-out + one static sentence, no fetching, no scraping, no summary APIs.

# Category whitelist — the shelf's five fixed rails (contract-tested).
_KS_CATEGORIES = ("preregistration", "adr", "results", "rubric", "theory")
_KS_CATEGORY_ORDER = {c: i for i, c in enumerate(_KS_CATEGORIES)}

# Layer 3 — generated evidence artifacts: the self-contained HTML evidence
# cards produced by earlier research rounds (tracked under reports/evidence/).
# The catalog entries are fixed literals (bilingual names/descriptions are
# static strings, not scraped); sha256 + byte count are computed AT EXPORT
# TIME from the local tracked file so a reader can verify the downloaded
# artifact byte-for-byte against the catalog entry. A missing file degrades
# honestly (sha256/n_bytes = null) — never a fabricated hash.
_KS_EVIDENCE_ARTIFACTS: list[dict[str, str]] = [
    {
        "id": "atlas-claim-v1",
        "name_en": "Headline claim evidence card",
        "name_zh": "头条主张证据卡",
        "desc_en": (
            "Single-page glance of the headline claim: IC / CI / p / verdict "
            "/ SESOI — the provenance-pinned counterpart of web/out/atlas.html."
        ),
        "desc_zh": (
            "头条主张的单页速览：IC / CI / p / verdict / SESOI——"
            "web/out/atlas.html 的可溯源对应物。"
        ),
        "path": "reports/evidence/atlas-claim-v1.html",
        "url": (
            "https://github.com/Rethymus/Aionis/blob/main/"
            "reports/evidence/atlas-claim-v1.html"
        ),
    },
    {
        "id": "research-dossier-v1",
        "name_en": "Research provenance dossier",
        "name_zh": "溯源研究档案",
        "desc_en": (
            "Full provenance chain — 24-entry source register through report "
            "to modeling analysis — with a closed [S#] citation loop."
        ),
        "desc_zh": (
            "溯源研究档案：24 条来源登记表 → 报告 → 建模分析全流程，"
            "[S#] 引用闭包。"
        ),
        "path": "reports/evidence/research-dossier-v1.html",
        "url": (
            "https://github.com/Rethymus/Aionis/blob/main/"
            "reports/evidence/research-dossier-v1.html"
        ),
    },
    {
        "id": "research-dossier-b-v1",
        "name_en": "Phase B meta dossier",
        "name_zh": "Phase B 元档案",
        "desc_en": (
            "Meta-only card for the fundamental-timing claim: differential "
            "values, ledger reconciliation, IC series summary, controls."
        ),
        "desc_zh": (
            "基本面时点主张的 meta-only 卡：差分值、账本对账、IC 序列摘要、"
            "控制检验。"
        ),
        "path": "reports/evidence/research-dossier-b-v1.html",
        "url": (
            "https://github.com/Rethymus/Aionis/blob/main/"
            "reports/evidence/research-dossier-b-v1.html"
        ),
    },
    {
        "id": "research-dossier-d-v1",
        "name_en": "Phase D meta dossier",
        "name_zh": "Phase D 元档案",
        "desc_en": (
            "Meta-only card for the relationship-bundle claim: differential "
            "values, ledger reconciliation, IC series summary, controls."
        ),
        "desc_zh": (
            "关系网络主张的 meta-only 卡：差分值、账本对账、IC 序列摘要、"
            "控制检验。"
        ),
        "path": "reports/evidence/research-dossier-d-v1.html",
        "url": (
            "https://github.com/Rethymus/Aionis/blob/main/"
            "reports/evidence/research-dossier-d-v1.html"
        ),
    },
    {
        "id": "research-dossier-e1-v1",
        "name_en": "Phase E1 meta dossier",
        "name_zh": "Phase E1 元档案",
        "desc_en": (
            "Meta-only card for the cross-firm propagation claim: differential "
            "values, ledger reconciliation, IC series summary, controls."
        ),
        "desc_zh": (
            "跨公司传播主张的 meta-only 卡：差分值、账本对账、IC 序列摘要、"
            "控制检验。"
        ),
        "path": "reports/evidence/research-dossier-e1-v1.html",
        "url": (
            "https://github.com/Rethymus/Aionis/blob/main/"
            "reports/evidence/research-dossier-e1-v1.html"
        ),
    },
]

# ADR-style front-matter list rows ("- **date:** 2026-07-27") are registry
# metadata, not prose — skipped when mining the teaser.
_KS_META_SKIP = re.compile(
    r"^(date|status|supersedes|superseded\s+by|deciders|tags?)\s*:", re.IGNORECASE
)


def _ks_clean_line(line: str) -> str:
    """Strip markdown decoration from one line to plain prose."""
    s = line.strip()
    if s.startswith(">"):  # blockquote: the project's own status-line convention
        s = s.lstrip(">").strip()
    s = re.sub(r"<!--.*?-->", "", s)  # html comments
    s = re.sub(r"^#{1,6}\s*", "", s)  # heading markers
    s = re.sub(r"^[-*+]\s+", "", s)  # list markers
    s = re.sub(r"`([^`]*)`", r"\1", s)  # inline code
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)  # links -> text
    s = s.replace("**", "").replace("*", "")
    return s.strip()


def _ks_title(text: str, rel: str) -> str:
    """First '# ' heading as the shelf title; filename stem when absent."""
    for line in text.splitlines():
        if line.startswith("# "):
            t = _ks_clean_line(line[2:])
            if t:
                return t
    return Path(rel).stem  # honest fallback: doc without a # heading


def _ks_summary(text: str, max_sentences: int = 3, max_chars: int = 240) -> str:
    """First 2-3 sentences of body prose as a safe teaser slice.

    Skips the title line, code fences, tables, headings and html comments;
    keeps blockquote status lines (the repo's own summary convention) and
    list prose. Hard-capped at ``max_chars`` so the payload stays a catalog,
    never a content copy.
    """
    prose: list[str] = []
    in_fence = False
    seen_title = False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if not seen_title:
            if line.startswith("# "):
                seen_title = True
            continue
        s = line.strip()
        if not s or s.startswith(("<!--", "|", "#")):
            continue
        c = _ks_clean_line(line)
        if not c or _KS_META_SKIP.match(c):
            continue
        prose.append(c)
    joined = " ".join(prose)
    # Sentence boundaries: CJK terminators always; ASCII '.' only when the
    # next char is whitespace/EOL (keeps "v0.1", "e.g" from splitting).
    sentences: list[str] = []
    buf = ""
    for i, ch in enumerate(joined):
        buf += ch
        if ch in "。！？!?" or (
            ch == "." and (i + 1 == len(joined) or joined[i + 1] in " \t")
        ):
            sentences.append(buf.strip())
            buf = ""
    if buf.strip():
        sentences.append(buf.strip())
    picked: list[str] = []
    total = 0
    for s in sentences:
        if len(picked) >= max_sentences or total + len(s) > max_chars:
            break
        picked.append(s)
        total += len(s) + 1
    teaser = " ".join(picked)
    if not teaser and sentences:  # single over-long first sentence
        teaser = sentences[0]
    if len(teaser) > max_chars:
        teaser = teaser[:max_chars].rstrip() + "…"
    return teaser


def _ks_classify(rel: str) -> str:
    """Shelf category for a repo .md path (the 5-rail whitelist)."""
    parts = rel.split("/")
    stem = Path(rel).stem.lower()
    if "preregistration" in stem:
        return "preregistration"
    if stem == "results" or stem.endswith("-results"):
        return "results"
    if parts[0] == "decisions":  # ADR-*.md + the index registry
        return "adr"
    if "rubric" in stem or stem == "data-license-allowlist":
        return "rubric"
    return "theory"


def _ks_evidence_artifacts() -> list[dict[str, object]]:
    """Pin export-time sha256 + byte count for the tracked evidence artifacts.

    The catalog entries are frozen literals; the hash and size are computed
    HERE from the LOCAL tracked file so a reader can verify the downloaded
    artifact byte-for-byte against the catalog entry. A missing file degrades
    honestly (sha256/n_bytes = null) — never a fabricated hash.

    Hashes/bytes are over **LF-normalized content** (CRLF folded to LF) — the
    git-blob / GitHub-raw form. A working-tree checkout under autocrlf would
    otherwise pin a checkout-dependent hash and break verification for anyone
    downloading the raw artifact (observed live in the H3 integration: a CRLF
    checkout pinned 47,057 bytes where the LF blob is 46,768).
    """
    out: list[dict[str, object]] = []
    for spec in _KS_EVIDENCE_ARTIFACTS:
        entry: dict[str, object] = dict(spec)
        p = Path(spec["path"])
        if p.is_file():
            raw = p.read_bytes().replace(b"\r\n", b"\n")
            entry["sha256"] = hashlib.sha256(raw).hexdigest()
            entry["n_bytes"] = len(raw)
        else:
            entry["sha256"] = None  # honest null: artifact absent on checkout
            entry["n_bytes"] = None
        out.append(entry)
    return out


def export_knowledge_shelf() -> None:
    """Method shelf catalog over docs/ + decisions/ (display-only, zero network).

    Writes the browsable JSON the /shelf page renders: per-doc metadata (title
    / path / category / last-commit date / char count / first-2-3-sentence
    teaser) with link-outs to the GitHub source, category counters (KPI), and
    the fixed curated research-source bookmarks. The web build environment has
    no repo files — the panel MUST carry its own catalog (build-time static
    read, never a runtime fs access). Zero network: git dates come from the
    local repository; the curated layer is frozen literals in the exporter.
    """
    if not Path("docs").is_dir():
        raise FileNotFoundError("docs/ (repo method library)")
    if not Path("decisions").is_dir():
        raise FileNotFoundError("decisions/ (ADR registry)")
    files = sorted(
        str(p).replace("\\", "/")
        for p in (*Path("docs").glob("*.md"), *Path("decisions").glob("*.md"))
    )
    docs = []
    for rel in files:
        text = Path(rel).read_text(encoding="utf-8")
        docs.append({
            "title": _ks_title(text, rel),
            "path": rel,
            "category": _ks_classify(rel),
            "date": _ks_git_date(rel),
            "n_chars": len(re.sub(r"\s", "", text)),
            "summary": _ks_summary(text),
            "url": f"https://github.com/Rethymus/Aionis/blob/main/{rel}",
        })
    # Deterministic order: category rail order, then path.
    docs.sort(key=lambda d: (_KS_CATEGORY_ORDER[d["category"]], d["path"]))
    categories = {c: sum(1 for d in docs if d["category"] == c) for c in _KS_CATEGORIES}
    dates = [d["date"] for d in docs if d["date"]]
    artifacts = _ks_evidence_artifacts()
    payload = {
        "status": "ok",
        # Shelf freshness = the newest last-commit date among the cataloged
        # docs (the panel advances on the repo's own documentation cadence).
        "as_of": max(dates) if dates else None,
        "n_docs": len(docs),
        "n_categories": sum(1 for c in categories.values() if c),
        "categories": categories,
        "docs": docs,
        "research_sources": _KS_RESEARCH_SOURCES,
        "evidence_artifacts": artifacts,
        "methodology": (
            "Layer 1 — Aionis's OWN method library: catalog of docs/ + "
            "decisions/ markdown (repo PolyForm-NC; zero third-party copyright "
            "surface). Each entry carries metadata plus a safe teaser slice "
            "(first 2-3 sentences, <=240 chars) extracted at export time; "
            "the full text stays on GitHub (link-out). Dates are last-commit "
            "dates read from the LOCAL git repository (no network). Layer 2 "
            "— a FIXED editorially-curated bookmark list of first-hand "
            "public research sources (BIS / Fed FEDS / IMF / NBER / arXiv "
            "q-fin / FRASER / FRED-ALFRED / RePEc): link-out + one static "
            "sentence each, no fetching, no scraping, no summary APIs — "
            "copyright stays with the authors, we only catalog. Categories "
            "are a fixed 5-rail whitelist (preregistration / adr / results / "
            "rubric / theory); n_docs reconciles to the sum of the rails. "
            "Layer 3 — generated evidence artifacts: self-contained HTML, "
            "byte-stable, sha256 + byte count pinned at export time from the "
            "local tracked file so a reader can verify the download against "
            "the catalog (a missing file degrades honestly to null — never "
            "fabricated). Superseded artifact versions are retained under "
            "reports/evidence/archive/ (move-don't-delete — the archive only "
            "grows). Display-only reference lane — never part of any "
            "research or OOS pipeline."
        ),
    }
    (WEB / "knowledge_shelf.json").write_text(json.dumps(_stamp(payload), indent=2))
    print(
        f"[export-terminal] knowledge_shelf: {len(docs)} docs across "
        f"{payload['n_categories']} categories "
        f"({', '.join(f'{c}={n}' for c, n in categories.items())}), "
        f"{len(artifacts)} evidence artifacts, "
        f"as_of {payload['as_of']}",
        flush=True,
    )
