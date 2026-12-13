"""Nightly mutant-reinjection harness — historical bugs re-injected at pre-fix state.

Automates the three-step loop of the 2026-12-13 mutant-reinjection audit as ONE
command (not a pytest module: the filename lacks the ``test_`` prefix and the
work runs under ``__main__`` only):

    uv run python tests/counterexamples/reinject_nightly.py

Steps per mutant (mirrors reports/audits/2026-12-13-mutant-reinjection.md):
  1. APPLY   — scoped pre-fix-state reinjection of exactly the paths the fix
               touched. Two modes:
               - ``reverse``  : ``git show <fix> -- <paths> | git apply -R``
                 (removes exactly the fix's delta; the file keeps all later
                 improvements) — used where the patch still applies cleanly.
               - ``prefile``  : ``git checkout <fix>^ -- <paths>`` (the faithful
                 historical pre-fix state of that path; used where the file has
                 drifted so far that the reverse patch no longer applies).
               Protected research-pipeline faces (runs/ledger.jsonl, frozen
               configs, docs/phase-*-preregistration.md, scripts/phase_*) are
               NEVER in any mutant's path list — asserted at startup.
  2. RUN     — the full property suite (every tests/test_property_*.py module,
               current 18 files / 55 tests), hermetic hypothesis profile.
  3. RESTORE — ``git checkout HEAD -- <paths>`` + hard verification that the
               tracked tree is bit-clean again (``git status --porcelain
               --untracked-files=no`` empty). Any residual dirt ABORTS the run
               immediately (exit 3) instead of contaminating the next mutant.

Kill rule: a mutant is KILLED iff at least one property module goes red
(pytest ``FAILED`` or ``ERROR`` — assertion kills and import/collection kills
are both counted, and the record preserves which). A mutant that survives the
whole suite green is a PROTECTION GAP and is listed as a survivor. Non-property
reactions (regular suites) are deliberately NOT measured here — they are not
kill evidence under the audit protocol.

Flags:
  --mutant M0X,M0Y run selected mutants, comma-separated (default: all, after
                   a fresh baseline)
  --baseline-only  run just the baseline suite (sanity, no mutation)
  --skip-baseline  resume mode: skip the baseline suite (already proven green)
  --json PATH      also dump the machine-readable result block to PATH

Exit codes: 0 campaign completed (survivors are REPORTED, not fatal);
2 sanity/baseline failure; 3 restore-left-dirt abort.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

# ---------------------------------------------------------------------------
# The mutant registry — 10 iconic fixed historical bugs (2026-12-13 audit).
# Every path is a non-research-pipeline source path the named fix touched.
# ---------------------------------------------------------------------------
MUTANTS: list[dict] = [
    {
        "id": "M01",
        "bug": "GBK 一夜三型崩溃（轮 97）：导出链裸 locale 编码边界",
        "registry": "PBT-01 (A 编码类)",
        "fix": "064a9d885e",
        "mode": "prefile",  # 文件深度漂移（A6 拆分），反向补丁不再适用
        "paths": [
            "scripts/export_terminal_data.py",
            "scripts/export_quarto_data.py",
            "scripts/ops_local_refresh.py",
            "src/aionis/ingest/reddit_sentiment.py",
        ],
    },
    {
        "id": "M02",
        "bug": "bare NaN/Infinity 入 JSON（09-11 publish 事故，轮 98）：strict-JSON 门",
        "registry": "PBT-02 (B 序列化类)",
        "fix": "bb005d0bd1",
        # 反向补丁冲突（export_terminal_data 漂移）；prefile 态含 M01 前态（轮 97<轮 98，报告注记）
        "mode": "prefile",
        "paths": [
            "scripts/export_terminal_data.py",
            "scripts/ops_local_refresh.py",
        ],
    },
    {
        "id": "M03",
        "bug": "Alpaca volume except Exception: pass 吞 provider 故障 + extract.py LLM 失败零计数",
        "registry": "PBT-07 (C 契约类/静默失败)",
        "fix": "4812592711",
        "mode": "reverse",
        "paths": [
            "src/aionis/ingest/market.py",
            "src/aionis/extraction/extract.py",
        ],
    },
    {
        "id": "M04",
        "bug": "theme_etfs dated-URL 升序探测对上游迁移天然盲（Global X 静默两月）",
        "registry": "PBT-09 (C 契约类/上游漂移)",
        "fix": "dc444ea99f",
        "mode": "reverse",
        "paths": ["src/aionis/ingest/theme_etfs.py"],
    },
    {
        "id": "M05",
        "bug": "损坏缓存 1 字节截断炸全导出链（SOXX 2026-12-11 事故）：per-fund try 隔离",
        "registry": "PBT-56 (损坏缓存韧性)",
        "fix": "ace844a68d",
        "mode": "reverse",
        "paths": ["scripts/export/panels_altdata.py"],
    },
    {
        "id": "M06",
        "bug": "CV 空 fold 静默 continue→覆盖行静默蒸发（EXP-4c 172/480）",
        "registry": "PBT-24 (G 数值稳定性/INV-14)",
        "fix": "4795bffb2a",
        "mode": "prefile",  # 反向补丁冲突（50de8f6a76 减码二轮漂移）
        "paths": ["src/aionis/eval/cv.py"],
    },
    {
        "id": "M07",
        "bug": "run_ts 同秒碰撞毁已答月档案（INV-19b）：原子目录认领缺失",
        "registry": "PBT-17 (F 幂等类)",
        "fix": "4795bffb2a",
        "mode": "reverse",
        "paths": ["scripts/replay_blackbox.py"],
    },
    {
        "id": "M08",
        "bug": "8 家 fetcher total-failure 照样 exit 0（INV-05 监控盲区，theme_etfs 静默两月实证）",
        "registry": "PBT-29 (H 监控可见性类)",
        "fix": "4795bffb2a",
        "mode": "reverse",
        "paths": [
            "scripts/ape_wisdom_fetch.py",
            "scripts/ark_holdings_fetch.py",
            "scripts/cot_fetch.py",
            "scripts/form13f_dir_fetch.py",
            "scripts/form13f_fetch.py",
            "scripts/market_prices_fetch.py",
            "scripts/stakes13g_fetch.py",
            "scripts/theme_etfs_fetch.py",
        ],
    },
    {
        "id": "M09",
        "bug": "record-once 覆写守卫缺失：改码重跑同 sig 静默覆写冻结 artifacts（INV-03 HIGH）",
        "registry": "PBT-46 (K 研究反泄漏类)",
        "fix": "fe820b4835",
        "mode": "reverse",
        # 仅 src 面：scripts/phase_*_run.py 与 runs/ledger.jsonl 同批但受保护，不回注（诚实注记）
        "paths": ["src/aionis/reporting/results.py"],
    },
    {
        "id": "M10",
        "bug": "空窗语义假阴：earnings_8k_empty 把真空窗当可放行（round 248 fail-closed）",
        "registry": "PBT-06 (C 契约类/空窗语义)",
        "fix": "6caa567927",
        "mode": "prefile",  # 反向补丁冲突（earnings_8k_forward 漂移）
        "paths": [
            "src/aionis/ingest/forward/earnings_8k_forward.py",
            "src/aionis/ingest/stakes_13d.py",
        ],
    },
]

_PROTECTED_PREFIXES = (
    "runs/",
    "docs/phase-",  # pre-registration documents
    "scripts/phase_",
)

_FAILLINE = re.compile(r"^(?:FAILED|ERROR)\s+(tests/test_property_[A-Za-z0-9_]+\.py)")


def _git(
    *args: str, check: bool = True, input_bytes: bytes | None = None,
) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(REPO), *args],
        check=check, capture_output=True, input=input_bytes,
    )


def _tracked_dirty() -> list[str]:
    out = _git("status", "--porcelain", "--untracked-files=no").stdout.decode()
    return [ln for ln in out.splitlines() if ln.strip()]


def _property_files() -> list[str]:
    return sorted(p.as_posix() for p in (REPO / "tests").glob("test_property_*.py"))


def _run_suite() -> tuple[int, str]:
    cmd = ["uv", "run", "pytest", *_property_files(), "--tb=no", "-q", "-rEf"]
    proc = subprocess.run(
        cmd, cwd=str(REPO), capture_output=True, text=True,
        encoding="utf-8", errors="replace",
    )
    return proc.returncode, proc.stdout + proc.stderr


def _red_modules(output: str) -> list[str]:
    mods: set[str] = set()
    for line in output.splitlines():
        m = _FAILLINE.match(line.strip())
        if m:
            mods.add(m.group(1))
    return sorted(mods)


def _apply_mutant(mut: dict) -> str:
    """Apply one mutant; returns the apply mode actually used. Raises on failure."""
    paths = mut["paths"]
    fix = mut["fix"]
    if mut["mode"] == "reverse":
        patch = _git("show", fix, "--", *paths, check=False).stdout
        if not patch.strip():
            raise RuntimeError(f"{mut['id']}: empty patch for {fix} {paths}")
        proc = _git("apply", "-R", "--whitespace=nowarn", "-", check=False, input_bytes=patch)
        if proc.returncode != 0:
            raise RuntimeError(
                f"{mut['id']}: reverse-apply failed\n{proc.stderr.decode(errors='replace')}"
            )
        return "reverse"
    # prefile: the faithful historical pre-fix state of the touched paths
    _git("checkout", f"{fix}^", "--", *paths)
    return "prefile"


def _restore(mut: dict) -> None:
    _git("checkout", "HEAD", "--", *mut["paths"])
    dirty = _tracked_dirty()
    if dirty:
        raise RuntimeError(
            f"{mut['id']}: restore left a DIRTY tracked tree — aborting: {dirty}"
        )


def _assert_mutated(mut: dict) -> None:
    stat = _git("diff", "--stat", "HEAD", "--", *mut["paths"], check=False).stdout.decode()
    if not stat.strip():
        raise RuntimeError(f"{mut['id']}: mutation did not land (no diff vs HEAD)")


def _assert_safe_paths() -> None:
    for mut in MUTANTS:
        for p in mut["paths"]:
            if p.startswith(_PROTECTED_PREFIXES):
                raise SystemExit(f"unsafe mutant path (protected face): {p}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mutant", help="mutant id(s) to run, comma-separated (e.g. M05,M07)")
    ap.add_argument("--baseline-only", action="store_true")
    ap.add_argument(
        "--skip-baseline", action="store_true",
        help="skip the baseline suite run (resume mode: baseline already green)",
    )
    ap.add_argument("--json", help="also write the result block to this path")
    args = ap.parse_args()

    _assert_safe_paths()

    dirty = _tracked_dirty()
    if dirty:
        print(json.dumps({"abort": "dirty tracked tree before run", "dirt": dirty}, indent=2))
        return 2

    selected = MUTANTS
    if args.mutant is not None:
        wanted = [tok.strip() for tok in args.mutant.split(",") if tok.strip()]
        selected = [m for m in MUTANTS if m["id"] in wanted]
        unknown = set(wanted) - {m["id"] for m in selected}
        if unknown:
            print(f"unknown mutant id(s): {sorted(unknown)}")
            return 2

    records: list[dict] = []
    baseline_ok = True

    if args.skip_baseline:
        print("[baseline] skipped (--skip-baseline resume mode)", flush=True)
    else:
        rc, out = _run_suite()
        base_red = _red_modules(out)
        baseline_ok = rc == 0 and not base_red
        print(f"[baseline] rc={rc} red={base_red or 'none'}", flush=True)
        if not baseline_ok and args.mutant is None and not args.baseline_only:
            abort = {"abort": "baseline suite not green", "rc": rc, "red": base_red}
            print(json.dumps(abort, indent=2))
            return 2

    if not args.baseline_only:
        for mut in selected:
            rec: dict = {
                "id": mut["id"], "bug": mut["bug"], "registry": mut["registry"],
                "fix": mut["fix"], "paths": mut["paths"],
            }
            try:
                rec["applied_as"] = _apply_mutant(mut)
                _assert_mutated(mut)
                mrc, mout = _run_suite()
                rec["pytest_rc"] = mrc
                rec["red_modules"] = _red_modules(mout)
                rec["killed"] = bool(rec["red_modules"])
            except RuntimeError as e:
                rec["applied_as"] = "FAILED"
                rec["error"] = str(e)
                rec["killed"] = None
            finally:
                try:
                    _restore(mut)
                    rec["restored_clean"] = True
                except RuntimeError as e:
                    print(json.dumps({"abort": str(e)}, indent=2))
                    records.append(rec)
                    _dump(records, args.json)
                    return 3
            records.append(rec)
            print(
                f"[{mut['id']}] applied={rec.get('applied_as')} "
                f"killed={rec.get('killed')} red={rec.get('red_modules')}",
                flush=True,
            )

    _dump(records, args.json)

    injected = [r for r in records if r.get("killed") is not None]
    killed = [r for r in injected if r["killed"]]
    survivors = [r for r in injected if not r["killed"]]
    failed_apply = [r for r in records if r.get("killed") is None]
    print(
        json.dumps(
            {
                "baseline_green": baseline_ok,
                "mutantsInjected": len(injected),
                "killed": len(killed),
                "killRate": (len(killed) / len(injected)) if injected else None,
                "survivors": [r["id"] for r in survivors],
                "applyFailures": [r["id"] for r in failed_apply],
                "detail": [
                    {
                        "id": r["id"], "fix": r["fix"], "applied_as": r.get("applied_as"),
                        "killed": r.get("killed"), "red_modules": r.get("red_modules"),
                    }
                    for r in records
                ],
                "restored_clean": all(r.get("restored_clean") for r in records),
            },
            indent=2,
        )
    )
    return 0


def _dump(records: list[dict], json_path: str | None) -> None:
    if json_path:
        Path(json_path).write_text(
            json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8"
        )


if __name__ == "__main__":
    raise SystemExit(main())
