"""Hermetic tests for the AJ-2 WATCHDOG option-order-flip SIDECAR probe
(scripts/monthly_review.py, backlog 92 AnyJev readout port — deep-dive
report reports/audits/2026-12-09-backlog-92-96-deepdive.md §三(c); owner
nod 2026-12-10 自行裁决批).

Four hard disciplines, each pinned here:
  1. the ORIGINAL bounded question stays FIRST and byte-unchanged;
  2. the probe is RECORD-ONLY (never enters the defer gate —
     parse_bounded_answer's four outcomes and run_weekly's findings are
     asserted untouched);
  3. the quarterly cap is hard-coded (<=1 firing per natural quarter,
     missed quarters never caught up);
  4. permuted-order replies reuse parse_bounded_answer unchanged; the
     permutation mapping is tested for ALL THREE presentation orders.

Zero network, zero LLM: the probe register lives in tmp_path fixtures.
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(_SCRIPTS))

import monthly_review as mr

# ------------------------------------------------------- discipline 1: byte pin

ORIGINAL_QUESTION_PIN = (
    "spin/persistent 是否原地打转或偏离值班目标？（月末会话回答，勿展开成新会话；"
    "固定选项集 A=原地打转 / B=偏离值班目标 / C=正常——answer 只回选项标签"
    " A|B|C，不得自由文本；回答格式=单行 JSON {\"answer\": \"A\"|\"B\"|\"C\", "
    "\"p\": 0到1之间的置信度}"
    "——Jev/System One 校准概率协议的运维层同构，round 131；p 是口头置信度仅记录"
    "轨迹，禁统计显著性声称，禁再校准拟合；输出约十 token 量级）")


def test_original_bounded_question_byte_pin() -> None:
    """AJ-2 acceptance ①: the original A/B/C question constant is
    byte-identical — the sidecar probe is an ADDITION, never an edit."""
    assert mr.WATCHDOG_BOUNDED_QUESTION == ORIGINAL_QUESTION_PIN


def _perm_month(perm: tuple[str, str, str]) -> str:
    """A month whose deterministic permutation is `perm` (pure mapping)."""
    for m in ("2026-10", "2027-01", "2027-04", "2027-07", "2027-10",
              "2028-01"):
        if mr.order_probe_permutation(m) == perm:
            return m
    raise AssertionError("permutation not reachable in scan window")


def _register_row(month: str, orig_label: str, probe_label: str,
                  perm: tuple[str, str, str] | None = None,
                  p: float = 0.7) -> str:
    """One register line in the digest-rendered contract shape."""
    perm = perm or mr.order_probe_permutation(month)
    question = mr.order_probe_question(perm)
    snap = mr.order_probe_snapshot_sha256(month, perm, question)
    return (f"- [{mr.order_probe_quarter(month)}] month={month} "
            f"perm={','.join(perm)} snapshot={snap} "
            f'original={{"answer": "{orig_label}", "p": {p}}} '
            f'probe={{"answer": "{probe_label}", "p": {p}}}')


def _presentation_label_for(perm: tuple[str, str, str],
                            semantic: str) -> str:
    """The presentation label that maps back to `semantic` under `perm`."""
    return "ABC"[perm.index(semantic)]


# ------------------------------------------------ discipline 2: record-only

def test_probe_is_post_answer_second_question_and_record_only() -> None:
    """The digest renders the ORIGINAL question first, the probe strictly
    after it (后置第二条), and the probe block self-declares record-only."""
    seeds = mr.lesson_seeds("2026-12", Path(_nonexistent_tmp()), [])
    text = mr.render_reflexion_section(seeds, None, [])
    lines = text.splitlines()
    orig_i = next(i for i, ln in enumerate(lines)
                  if ln.startswith("- watchdog bounded question:"))
    probe_i = next(i for i, ln in enumerate(lines)
                   if ln.startswith("- AJ-2 序翻转 sidecar 探针"))
    assert orig_i < probe_i  # original question FIRST, probe strictly after
    assert mr.WATCHDOG_BOUNDED_QUESTION in text  # byte content carried whole
    probe_block = "\n".join(lines[probe_i:probe_i + 5])
    assert "仅记录不进门" in probe_block
    assert "parse_bounded_answer" in probe_block  # same parser, zero diff
    assert '{"answer": "A"|"B"|"C"' in mr.order_probe_question(
        mr.order_probe_permutation("2026-12"))


def _nonexistent_tmp() -> str:
    import tempfile
    return tempfile.mkdtemp()


def test_parse_bounded_answer_four_outcomes_untouched() -> None:
    """The probe adds NO branch to the parser: the four existing outcomes
    are byte-for-byte the round-131 contract (defer gate zero-change)."""
    assert mr.parse_bounded_answer('{"answer": "B", "p": 0.5}') == {
        "ok": True, "answer": "B", "p": 0.5}
    assert mr.parse_bounded_answer("no json here") == {
        "ok": False, "reason": "format-miss", "raw": "no json here"}
    assert mr.parse_bounded_answer('{"answer": "B", "p": "high"}') == {
        "ok": False, "reason": "p-not-numeric",
        "raw": '{"answer": "B", "p": "high"}'}
    assert mr.parse_bounded_answer('{"answer": "B", "p": 1.5}') == {
        "ok": False, "reason": "p-out-of-range",
        "raw": '{"answer": "B", "p": 1.5}'}


def test_weekly_findings_unaffected_by_probe_register(tmp_path: Path) -> None:
    """The probe register exists in the repo -> run_weekly's report and
    exit code are IDENTICAL with and without it (record-only: nothing
    crosses into the Watchdog gate)."""
    def fetcher(wf: str, repo: Path) -> list[dict]:
        return []
    (tmp_path / "runs").mkdir()
    base, code_base = mr.run_weekly(tmp_path,
                                    datetime(2026, 12, 11, 9, 0),
                                    fetcher=fetcher, jobs_sig=lambda i: {})
    reg = tmp_path / mr.ORDER_PROBE_REGISTER_REL
    reg.parent.mkdir(parents=True, exist_ok=True)
    reg.write_text(_register_row("2026-12", "A", "A") + "\n",
                   encoding="utf-8")
    with_reg, code_reg = mr.run_weekly(tmp_path,
                                       datetime(2026, 12, 11, 9, 0),
                                       fetcher=fetcher, jobs_sig=lambda i: {})
    assert code_base == code_reg
    assert base == with_reg


# --------------------------------------- discipline 4: permuted-order parsing

def test_permutation_parsing_all_three_orders_round_trip() -> None:
    """AJ-2 acceptance ②: for EACH of the three presentation orders, a
    reply naming the permuted-position label parses through the UNCHANGED
    parse_bounded_answer and maps back to the intended canonical semantic
    (and a different label maps to a DIFFERENT semantic — the flip is
    detectable)."""
    for perm in mr.ORDER_PROBE_PERMUTATIONS:
        month = _perm_month(perm)
        assert mr.order_probe_permutation(month) == perm
        question = mr.order_probe_question(perm)
        # every canonical meaning appears in the rendered option list
        for _, meaning in mr.ORDER_PROBE_CANONICAL:
            assert meaning in question
        target = "B"  # canonical semantic 偏离值班目标
        label = _presentation_label_for(perm, target)
        verdict = mr.parse_bounded_answer(
            f'{{"answer": "{label}", "p": 0.8}}')
        assert verdict["ok"] and verdict["answer"] == label
        assert mr.order_probe_semantic_answer(perm, verdict["answer"]) \
            == target
        # a different presentation label maps elsewhere (flip detectable)
        other = next(lb for lb in "ABC" if lb != label)
        assert mr.order_probe_semantic_answer(perm, other) != target
        # out-of-enum labels degrade honestly to None (never invented)
        assert mr.order_probe_semantic_answer(perm, "Z") is None


def test_permutations_are_non_identity_and_quarter_deterministic() -> None:
    """No firing quarter ever sees the canonical order back (identity = no
    flip to probe); the order is pure/deterministic per month (H6 shape)."""
    assert mr.ORDER_PROBE_PERMUTATIONS != (("A", "B", "C"),) * 3
    for perm in mr.ORDER_PROBE_PERMUTATIONS:
        assert perm != ("A", "B", "C")
        assert sorted(perm) == ["A", "B", "C"]
    assert mr.order_probe_permutation("2026-12") == \
        mr.order_probe_permutation("2026-12")
    assert mr.order_probe_permutation("2026-10") == \
        mr.order_probe_permutation("2026-12")  # same natural quarter


def test_quarter_key_mapping_and_bad_month_rejected() -> None:
    assert mr.order_probe_quarter("2026-12") == "2026-Q4"
    assert mr.order_probe_quarter("2027-01") == "2027-Q1"
    assert mr.order_probe_quarter("2027-03") == "2027-Q1"
    assert mr.order_probe_quarter("2027-04") == "2027-Q2"
    for bad in ("2026-13", "2026-00", "20261x", "not-a-month"):
        try:
            mr.order_probe_quarter(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"bad month accepted: {bad}")


# ------------------------------------------ discipline 3: quarterly hard cap

def test_quarterly_cap_second_trigger_in_quarter_blocked(
        tmp_path: Path) -> None:
    """AJ-2 acceptance ③: one firing already recorded in the natural
    quarter -> the probe must NOT fire again (0 -> due, 1 -> not due,
    2 -> still not due)."""
    reg = tmp_path / mr.ORDER_PROBE_REGISTER_REL
    reg.parent.mkdir(parents=True)
    records, malformed = mr.collect_order_probe_records(tmp_path)
    assert records == [] and malformed == 0  # missing file -> honest baseline
    assert mr.order_probe_due("2026-12", records) is True
    reg.write_text(_register_row("2026-12", "A", "A") + "\n",
                   encoding="utf-8")
    records, _ = mr.collect_order_probe_records(tmp_path)
    assert mr.order_probe_due("2026-12", records) is False
    with open(reg, "a", encoding="utf-8") as fh:
        fh.write(_register_row("2026-11", "C", "C") + "\n")
    records, _ = mr.collect_order_probe_records(tmp_path)
    assert mr.order_probe_due("2026-12", records) is False
    ctx = mr.order_probe_context("2026-12", records, 0)
    assert ctx["due"] is False and ctx["question"] is None


def test_missed_quarter_is_never_caught_up(tmp_path: Path) -> None:
    """超期不触发: only the CURRENT quarter is consulted — a prior
    quarter's (missing) firing never pulls the probe into this quarter,
    and a prior quarter's record never blocks this quarter."""
    reg = tmp_path / mr.ORDER_PROBE_REGISTER_REL
    reg.parent.mkdir(parents=True)
    reg.write_text(_register_row("2026-09", "A", "A") + "\n",
                   encoding="utf-8")  # 2026-Q3 record
    records, _ = mr.collect_order_probe_records(tmp_path)
    assert mr.order_probe_quarter("2026-09") == "2026-Q3"
    assert mr.order_probe_due("2026-12", records) is True  # Q4 untouched
    ctx = mr.order_probe_context("2026-12", records, 0)
    assert ctx["fired"] == 0 and ctx["quarter"] == "2026-Q4"


def test_not_due_month_renders_honest_skip_note(tmp_path: Path) -> None:
    """The not-due digest line states the hard cap, the fired count, and
    超期不补 — no catch-up language, no fabrication."""
    reg = tmp_path / mr.ORDER_PROBE_REGISTER_REL
    reg.parent.mkdir(parents=True)
    reg.write_text(_register_row("2026-12", "A", "A") + "\n",
                   encoding="utf-8")
    seeds = mr.lesson_seeds("2026-12", tmp_path, [])
    assert seeds["watchdog_order_probe"]["due"] is False
    text = mr.render_reflexion_section(seeds, None, [])
    line = next(ln for ln in text.splitlines()
                if ln.startswith("- AJ-2 序翻转 sidecar 探针"))
    assert "本月不触发" in line and "季频硬" in line
    assert "超期不补" in line and "已有记录行 1 条" in line
    assert "到节律" not in line


# ------------------------------------------- acceptance ③: record field shape

def test_record_fields_carry_permutation_and_snapshot_sha(tmp_path: Path) -> None:
    """AJ-2 acceptance ③: register rows (and the digest-rendered template)
    carry permutation + snapshot SHA256 (replay three-key shape: month +
    reply keys + snapshot); the snapshot is deterministic and distinguishes
    month/order/question."""
    row = _register_row("2026-12", "A", "A")
    reg = tmp_path / mr.ORDER_PROBE_REGISTER_REL
    reg.parent.mkdir(parents=True)
    reg.write_text(row + "\n", encoding="utf-8")
    records, _ = mr.collect_order_probe_records(tmp_path)
    rec = records[0]
    assert rec["permutation"] == mr.order_probe_permutation("2026-12")
    assert len(rec["snapshot_sha256"]) == 64
    int(rec["snapshot_sha256"], 16)  # hex sha256
    # deterministic (H6 shape: same inputs -> same digest)
    perm = rec["permutation"]
    q = mr.order_probe_question(perm)
    assert mr.order_probe_snapshot_sha256("2026-12", perm, q) == \
        rec["snapshot_sha256"]
    assert mr.order_probe_snapshot_sha256("2027-01", perm, q) != \
        rec["snapshot_sha256"]
    assert mr.order_probe_snapshot_sha256(
        "2026-12", ("B", "A", "C"), q) != rec["snapshot_sha256"]
    # the digest-rendered template row carries the same fields pre-filled
    ctx = mr.order_probe_context("2026-12", [], 0)
    assert "perm=" in ctx["register_row"]
    assert "snapshot=" in ctx["register_row"]
    assert ctx["snapshot_sha256"] in ctx["register_row"]
    assert ctx["register_row"].startswith("- [2026-Q4] month=2026-12")


# ------------------------------------------------- collection + aggregation

def test_register_collection_parses_and_counts_malformed(
        tmp_path: Path) -> None:
    reg = tmp_path / mr.ORDER_PROBE_REGISTER_REL
    reg.parent.mkdir(parents=True)
    stable = _register_row("2026-12", "A",
                           _presentation_label_for(
                               mr.order_probe_permutation("2026-12"), "A"))
    flipped = _register_row("2027-01", "A",
                            _presentation_label_for(
                                mr.order_probe_permutation("2027-01"), "C"))
    reg.write_text("\n".join([stable, flipped,
                              "不是寄存档行", ""]), encoding="utf-8")
    records, malformed = mr.collect_order_probe_records(tmp_path)
    assert len(records) == 2 and malformed == 1
    for rec in records:
        assert rec["original"]["ok"] and rec["probe"]["ok"]


def test_stability_rate_stable_flip_and_honest_buckets(
        tmp_path: Path) -> None:
    """stable/scorable rate; parse-miss and out-of-enum rows surface as
    side counts; unfilled template rows degrade to parse-miss (never
    fabricated into the rate); empty register -> none-yet baseline."""
    perm_q4 = mr.order_probe_permutation("2026-12")
    stable_row = _register_row("2026-12", "A",
                               _presentation_label_for(perm_q4, "A"))
    flip_row = _register_row("2027-01", "A",
                             _presentation_label_for(
                                 mr.order_probe_permutation("2027-01"), "C"))
    records, malformed = mr.collect_order_probe_records(_reg_repo(
        tmp_path, stable_row + "\n"))
    lines = mr.order_stability_lines(records, malformed)
    assert "序稳定率=1.000" in lines[0] and "stable 1 / scorable 1" in lines[0]
    records, _ = mr.collect_order_probe_records(_reg_repo(
        tmp_path, stable_row + "\n" + flip_row + "\n"))
    lines = mr.order_stability_lines(records, 0)
    assert "序稳定率=0.500" in lines[0] and "stable 1 / scorable 2" in lines[0]
    # external anchor point + 名词指认区⑥ same-axis note ride the readout
    assert "0.230→0.073" in "\n".join(lines)
    assert "名词指认区⑥" in "\n".join(lines)
    # unfilled template placeholders -> parse-miss side count, rate 1/2
    unfilled = _register_row("2026-12", "A", "A").replace(
        'probe={"answer": "A", "p": 0.7}',
        'probe={"answer": "A|B|C", "p": 0..1}')
    records, _ = mr.collect_order_probe_records(_reg_repo(
        tmp_path, stable_row + "\n" + unfilled + "\n"))
    lines = mr.order_stability_lines(records, 0)
    assert "序稳定率=1.000" in lines[0] and "解析缺否 1" in lines[0]
    # out-of-enum probe label -> honest label_miss side count
    bad_label = _register_row("2026-12", "A", "Z")
    records, _ = mr.collect_order_probe_records(_reg_repo(
        tmp_path, stable_row + "\n" + bad_label + "\n"))
    lines = mr.order_stability_lines(records, 0)
    assert "标签越枚举 1" in lines[0]
    # empty baseline
    lines = mr.order_stability_lines([], 0)
    assert "none yet" in lines[0] and "不造数" in lines[0]


def _reg_repo(tmp_path: Path, text: str) -> Path:
    import tempfile
    repo = Path(tempfile.mkdtemp())
    reg = repo / mr.ORDER_PROBE_REGISTER_REL
    reg.parent.mkdir(parents=True)
    reg.write_text(text, encoding="utf-8")
    return repo


def test_stability_carries_no_significance_claim() -> None:
    """The spoken-p discipline carries over: the rate line itself makes NO
    statistical-significance claim; the standing note carries the
    EXPLORATORY prohibition verbatim."""
    records, _ = mr.collect_order_probe_records(_reg_repo(
        Path(_nonexistent_tmp()), ""))
    lines = mr.order_stability_lines(records, 0)
    assert "显著" not in lines[0]
    assert "无统计显著性声称" in mr.ORDER_PROBE_NOTE
    assert "EXPLORATORY" in mr.ORDER_PROBE_NOTE
    assert "defer 门/判定语义零改动" in mr.ORDER_PROBE_NOTE


# ------------------------------------------------- integration through seeds

def test_seeds_digest_integration_due_and_cap(tmp_path: Path) -> None:
    """lesson_seeds carries BOTH the pinned original question and the probe
    context; the probe never displaces the original (defer-gate key
    unchanged), and a register row in-quarter flips due -> honest skip."""
    seeds = mr.lesson_seeds("2026-12", tmp_path, [])
    assert seeds["watchdog_bounded_question"] == mr.WATCHDOG_BOUNDED_QUESTION
    assert seeds["watchdog_order_probe"]["due"] is True
    assert "已置换" in seeds["watchdog_order_probe"]["question"]
    reg = tmp_path / mr.ORDER_PROBE_REGISTER_REL
    reg.parent.mkdir(parents=True)
    reg.write_text(_register_row("2026-12", "A", "A") + "\n",
                   encoding="utf-8")
    seeds = mr.lesson_seeds("2026-12", tmp_path, [])
    assert seeds["watchdog_order_probe"]["due"] is False
    # the stability readout rides the seeds over the SAME register
    assert any("序稳定率" in ln or "none yet" in ln
               for ln in seeds["order_stability_lines"])
