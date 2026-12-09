"""auto-decidable@risk offline readout — AJ-1 (backlog 92 AnyJev port slice).

Deep-dive anchor: reports/audits/2026-12-09-backlog-92-96-deepdive.md §三(c)
AJ-1. AnyJev's auto-decidable@risk readout turns the WATCHDOG {answer, p}
defer gate (monthly_review.py: parse_bounded_answer, p recorded as spoken
confidence only) into a DOMAIN-LEVEL auditable number: under a tolerated
error budget r, the auto-decidable set is the records whose spoken p clears
the threshold t = 1 − r, and its in-domain empirical error rate is scored
against recorded outcomes. This script is the OFFLINE, READ-ONLY
recomputation of exactly that 口径 over the existing (p, y) calibration
records — the SAME _collect_prediction_records output monthly_review's
calibration consumers read (one parser, N consumers, zero drift).

Discipline (report §三(c) acceptance ①-⑥):
- Zero LLM, zero network, zero new dependencies: pure stdlib + the already
  importable monthly_review module (its Wilson estimator is the pinned
  round-28 pure-math ``wilson_interval``, z = 1.959963984540054,
  cross-checked against statsmodels in tests/test_monthly_review_propose.py).
- FACTS-ONLY display: the share/rate/CI lines record numbers, they never
  advise. BANKING77 domain readings do NOT extrapolate to this domain and
  vice versa (backlog 92 原判 — DOMAIN_NOTE is rendered on every output).
  An auto-decidable share is NOT an automation permit: the defer gate
  semantics are untouched, the automation-boundary decision stays with the
  owner.
- No recalibration: p stays spoken confidence; nothing here fits or
  adjusts p or thresholds (thresholds r ∈ {1%, 5%, 10%} are the report's
  fixed readout constants, hardcoded).
- H6 determinism: pure functions, no randomness, no parallel face — same
  input -> bit-identical output.
- Ledger zero-write BY CONSTRUCTION: this readout has no write face at
  all (no ledger row, no frozen config, no state/ edit). The
  ``AUTO_DECIDABLE_NO_LEDGER=1`` reproducibility mode (scripts 惯例:
  PHASE_*_NO_LEDGER / SNAP_NO_LEDGER / PROBE_NO_LEDGER precedents) makes
  that contract explicit and is REQUIRED to run — without it the script
  refuses (exit 2), so a casual invocation can never be mistaken for a
  ledger-writing surface.

Window convention (replay_blackbox.py 惯例): ``--from``/``--to`` take
YYYY-MM and filter records by their ``due`` month (the parser's only month
field); no window = the whole backlog. Bad month format is rejected by
the same validator monthly_review's --month uses; a reversed window is a
usage error (exit 2, replay EXIT_USAGE slot).

Usage::

    AUTO_DECIDABLE_NO_LEDGER=1 uv run python scripts/auto_decidable_readout.py
    AUTO_DECIDABLE_NO_LEDGER=1 uv run python scripts/auto_decidable_readout.py \\
        --from 2026-01 --to 2026-06 --out reports/audits/auto-decidable.md

Exit codes: 0 = readout rendered; 2 = usage/config refusal (missing
AUTO_DECIDABLE_NO_LEDGER, bad --from/--to, reversed window, missing
backlog file). Read-only on state/backlog.md; writes only the explicit
--out target when given.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import monthly_review as mr  # noqa: E402 (path bootstrap above, tests do too)

ROOT = Path(__file__).resolve().parents[1]
BACKLOG_DEFAULT = Path("state") / "backlog.md"

# Report-fixed readout constants (deep-dive report §三(c) AJ-1: r ∈
# {1%, 5%, 10%}) — presentation constants, never fitted.
RISK_PCTS: tuple[int, ...] = (1, 5, 10)

EXIT_OK = 0
# Same semantic slot as replay_blackbox.EXIT_USAGE: invalid args/config.
EXIT_USAGE = 2

DOMAIN_NOTE = (
    "域不同注记（backlog 92 原判）：本读数对本仓月度预测对账记录（个人运维面）"
    "按 AnyJev auto-decidable@risk 口径离线复算，与 AnyJev README 的 "
    "BANKING77 20-way 分类基准仅口径同构、域不同——BANKING77 读数不外推本域，"
    "本域读数亦不外推金融域；auto-decidable 份额≠自动化准许——WATCHDOG "
    "defer 门语义零改动，自动化边界决策权在业主")


def _is_wrong(p: float, y: int) -> bool:
    """The negation of the hit rule reconcile_predictions scores:
    hit = (p >= 0.5) == (y == 1). One rule, N consumers."""
    return (p >= 0.5) != (y == 1)


def auto_decidable_rows(records: list[dict],
                        risk_pcts: tuple[int, ...] = RISK_PCTS
                        ) -> list[dict]:
    """Pure readout: one row per risk threshold r (input order preserved —
    deterministic). Population semantics: records WITH a spoken p are the
    decision-eligible universe (a missing p is a full defer by absence and
    is reported in the header, never silently dropped); the auto-decidable
    subset at r is p >= 1 − r/100 among them (IEEE754 comparison on the
    spoken values). The in-domain empirical error rate scores only the
    auto subset with a recorded outcome y (facts available); Wilson 95% CI
    via the pinned pure-math estimator on (errors, n_scored). Undefined
    quantities render as None (honest absence — the renderer says so in
    words, nothing invented). Empty records -> [] (empty readout)."""
    if not records:
        return []
    eligible = [r for r in records if r["p"] is not None]
    n_eligible = len(eligible)
    rows: list[dict] = []
    for pct in risk_pcts:
        threshold = 1.0 - pct / 100.0
        auto = [r for r in eligible if r["p"] >= threshold]
        share = (len(auto) / n_eligible) if n_eligible else None
        scored = [r for r in auto if r["y"] is not None]
        n_errors = sum(1 for r in scored if _is_wrong(r["p"], r["y"]))
        if scored:
            error_rate = n_errors / len(scored)
            ci_low, ci_high = mr.wilson_interval(n_errors, len(scored))
        else:
            error_rate, ci_low, ci_high = None, None, None
        rows.append({"risk_pct": pct, "threshold": threshold,
                     "n_eligible": n_eligible, "n_auto": len(auto),
                     "share": share, "n_scored": len(scored),
                     "n_errors": n_errors, "error_rate": error_rate,
                     "ci_low": ci_low, "ci_high": ci_high})
    return rows


def render_readout(rows: list[dict], counts: dict, source: str,
                   window: dict) -> str:
    """Facts-only markdown: header population counts, one line per risk
    threshold, DOMAIN_NOTE, and the NO_LEDGER mode line. Undefined share /
    error rate degrade to honest words, never fabricated numbers."""
    lines = [
        "# auto-decidable@risk offline readout（AJ-1 · backlog 92 AnyJev "
        "口径移植——零 LLM 零网络，只读）",
        "",
        f"> source: {source} · 记录 n={counts['n_records']}"
        f"（p 有值 {counts['n_eligible']} / p,y 已对账 "
        f"{counts['n_resolved']} / pending 未对账 {counts['n_pending']} / "
        f"p 未填 {counts['n_missing_p']}）· 窗口 {window['text']}",
    ]
    if window["excluded"]:
        lines.append(f"> 窗口外/无 due 未入窗 {window['excluded']} 条"
                     "（如实列示，不入读数）")
    lines += [
        "> AUTO_DECIDABLE_NO_LEDGER=1 可复现模式：ledger 零写"
        "（本读出无任何写面）",
        f"> {DOMAIN_NOTE}",
        "",
    ]
    if not rows:
        lines.append("- none yet（零记录——空读出，不造数）")
    for row in rows:
        if row["share"] is None:
            share_txt = "无定义（无可判定记录——无 spoken confidence 面）"
        else:
            share_txt = (f"{row['share']:.4f}"
                         f"（{row['n_auto']}/{row['n_eligible']}）")
        if row["error_rate"] is None:
            err_txt = "—（auto 域内无可评分记录，不造错误率）"
        else:
            err_txt = (f"{row['error_rate']:.4f}"
                       f"（{row['n_errors']}/{row['n_scored']}）、"
                       f"Wilson 95% CI ({row['ci_low']:.4f}, "
                       f"{row['ci_high']:.4f}，z={mr._WILSON_Z}）")
        lines.append(f"- r={row['risk_pct']}%（p≥{row['threshold']:g}）: "
                     f"auto-decidable 份额 {share_txt}、"
                     f"域内经验错误率 {err_txt}")
    lines += ["", "（呈现≠准许：以上仅记录性事实统计，禁据此改判定门或 "
              "p——同 monthly_review CALIBRATION_FEEDBACK_NOTE 纪律）", ""]
    return "\n".join(lines)


def _window_records(records: list[dict], from_ym: str | None,
                    to_ym: str | None) -> tuple[list[dict], dict]:
    """Replay-convention window: keep records whose due month lies within
    [--from, --to] (each bound optional). Records WITHOUT a due month are
    not windowable — under any window they are excluded and COUNTED (an
    honest exclusion, never a silent drop). No window -> everything."""
    if from_ym is None and to_ym is None:
        return records, {"text": "全量（无 --from/--to）", "excluded": 0}
    kept = [r for r in records if r["due"] is not None
            and (from_ym is None or r["due"] >= from_ym)
            and (to_ym is None or r["due"] <= to_ym)]
    excluded = len(records) - len(kept)
    lo = from_ym or "…"
    hi = to_ym or "…"
    return kept, {"text": f"--from={lo} --to={hi}（按 due 月）",
                  "excluded": excluded}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="auto-decidable@risk offline readout over the monthly "
                    "prediction-reconciliation records (read-only; requires "
                    "AUTO_DECIDABLE_NO_LEDGER=1)")
    parser.add_argument("--from", dest="from_ym", default=None,
                        type=mr._month_type,
                        help="window start YYYY-MM (default: no lower bound)")
    parser.add_argument("--to", dest="to_ym", default=None,
                        type=mr._month_type,
                        help="window end YYYY-MM (default: no upper bound)")
    parser.add_argument("--backlog", default=None,
                        help="read this backlog file instead of "
                             "state/backlog.md (read-only)")
    parser.add_argument("--out", default=None,
                        help="write the markdown here (default: stdout)")
    return parser


def main(argv: list[str] | None = None) -> int:
    if not os.environ.get("AUTO_DECIDABLE_NO_LEDGER"):
        print("[auto-decidable] AUTO_DECIDABLE_NO_LEDGER=1 required "
              "(reproducibility mode, scripts 惯例): this readout never "
              "writes the ledger — the env var makes that contract explicit "
              "before anything runs", file=sys.stderr)
        return EXIT_USAGE
    parser = build_parser()
    args = parser.parse_args(argv)
    if (args.from_ym is not None and args.to_ym is not None
            and args.from_ym > args.to_ym):
        print(f"[auto-decidable] window reversed: --from {args.from_ym} > "
              f"--to {args.to_ym}", file=sys.stderr)
        return EXIT_USAGE
    backlog_path = (Path(args.backlog) if args.backlog
                    else ROOT / BACKLOG_DEFAULT)
    if not backlog_path.is_file():
        print(f"[auto-decidable] backlog file not found: {backlog_path}",
              file=sys.stderr)
        return EXIT_USAGE
    text = backlog_path.read_text(encoding="utf-8", errors="replace")
    records = mr._collect_prediction_records(text)
    windowed, window = _window_records(records, args.from_ym, args.to_ym)
    counts = {
        "n_records": len(windowed),
        "n_eligible": sum(1 for r in windowed if r["p"] is not None),
        "n_resolved": sum(1 for r in windowed if r["p"] is not None
                          and r["y"] is not None),
        "n_pending": sum(1 for r in windowed if r["p"] is not None
                         and r["y"] is None),
        "n_missing_p": sum(1 for r in windowed if r["p"] is None),
    }
    rows = auto_decidable_rows(windowed)
    markdown = render_readout(rows, counts, str(backlog_path), window)
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(markdown, encoding="utf-8")
        print(f"wrote {out_path}", file=sys.stderr)
    else:
        print(markdown, end="")
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
