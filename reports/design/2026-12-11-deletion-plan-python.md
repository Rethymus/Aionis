# Python 面减码普查方案（只读普查产出 · 零代码改动）

- **日期**: 2026-12-11
- **性质**: 减码普查方案（设计文档）——本文件是本次任务的唯一新产出；未改动任何代码/ledger/frozen/state。
- **范围**: Python 面 = `src/aionis/` + `scripts/` + `dashboard/` + `tests/`（482 个 .py，136,366 行）。
- **方法**: 纯 stdlib AST + 全仓 token 交叉核验（`python -I` stdin 脚本，无新依赖）+ ripgrep 全仓提及面扫描。每条候选过四层载荷面核查（契约/锚/研究/测试）后才分批。
- **先例依据**: 轮 28 性能批（reports/audits/2026-12-09-iterate-round-28.md）、轮 29 注释卫生批、轮 178 A6 门面拆分（reports/audits/2026-12-10-iterate-round-30.md）、ops 隐藏底线普查 INV-07 注 B（reports/audits/2026-12-10-hidden-invariants-ops.md）。

## 0. 基线核算

| 面 | 行数 | 占比 |
|---|---|---|
| `tests/` | 62,339 | 45.7% |
| `scripts/` | 35,471 | 26.0% |
| `src/aionis/` | 36,523 | 26.8% |
| `dashboard/` | 2,033 | 1.5% |
| **合计** | **136,366** | 100% |

符号普查（module-level def/class/常量）：6,161 个；其中 2,213 个零引用项全部位于 `tests/`（pytest 收集面，**不是死码**，见 D-1）；非测试面零引用项仅 **13 个符号 + 1 个孤儿脚本**。

---

## A 批：高置信死码（零引用 + 零契约 + 零锚；预计可安全删）

核查口径：全仓 live .py token 计数 == 1（仅定义行自身），且 docs/state/tasks/reports/justfile/pyproject 无锚引用（逐条 grep 实证），且非框架派发（decorator 已逐个核验）。**合计 ≈ 198 行。**

| # | 位置 | 符号 | 行数 | 证据 |
|---|---|---|---|---|
| A-1 | `scripts/monthly_review.py:1408-1419` | `latest_lessons_block` | 12 | 全仓 token 计数==1。**被取代路径**：handoff 轮 128-续3 明载「聚合视图（:1080 active_lessons_view **替代** latest_lessons_block 单块回看）」，`--lessons` CLI 路径与 render §6 均已改消费聚合视图；测试零引用（watchdog 套件已全部升级为聚合视图断言）。handoff 中的提法为历史轮次记录（描述替代关系），非活性锚。 |
| A-2 | `dashboard/views/charts.py:214-229` | `_score_vs_return_scatter` | 16 | 全仓 token 计数==1（含 tests）。**被取代路径**：`dashboard/views/fit.py:14` 导入的是 `_score_vs_return_scatter_with_fit`（with_fit 变体），plain 版无任何导入/调用点。**前置条件**：`tasks/active/TASK-A1-phase-b-oos-panel.md` 提及该名（其渲染描述实指 with_fit 行为）；TASK-A1 自 2026-07-30 BLOCKED 且自荐 DROP——删除前请业主确认 A1 终裁；若 A1 复活需 plain 版则转 D。 |
| A-3 | `src/aionis/features/diagnostics.py:35-41` | `_ALL_VERDICTS` | 7 | 零引用分组元组。五个 `VERDICT_*` 常量本身均活性使用（保留）；仅分组元组无消费者（诊断函数逐 verdict 分支硬编码）。 |
| A-4 | `src/aionis/ingest/form4.py:87-90` | `_find_text` | 4 | 零引用私有 helper（XML 文本取值）；`parse_form4_xml` 链路用其他取值方式。轮 29 已改写过 form4（handoff 轮 173「form4 改写」），此为改写残留。 |
| A-5 | `src/aionis/features/risk_factors.py:20-21` | `_DAYS_PER_MONTH` / `_DAYS_PER_YEAR` | 2 | 零引用常量（21/252）；文件内实际窗口常量是 `_DOWNSIDE_BETA_WINDOW`/`_IDIO_VOL_WINDOW`/`_TAIL_RISK_WINDOW`（均活性）。 |
| A-6 | `src/aionis/eval/retail_pressure.py:50` | `_SENTIMENT_RANGE` | 1 | 零引用；行内注释自述「for validation, not enforcement」——无任何校验消费它。 |
| A-7 | `src/aionis/features/anomaly_audit.py:32` | `_ANOMALY_KINDS` | 1 | 零引用种类元组；异常审计函数自带 kinds 硬编码。 |
| A-8 | `src/aionis/ingest/bts_tsi.py:51` | `_BTS_SOURCE_URL` | 1 | 零引用 URL 常量；bts_tsi 走 FRED 观测接口，该 BTS 站点 URL 无消费点（docs/audits 亦无锚）。 |
| A-9 | `src/aionis/ingest/def14a_persons.py:114` | `_DIRECTOR_ROLES` | 1 | 零引用 frozenset；角色判定用别处硬编码词表。 |
| A-10 | `src/aionis/ingest/form13f.py:72` | `_DIRECTIONS` | 1 | 零引用方向元组（new/increased/reduced/exited）；比较逻辑内联。 |
| A-11 | `scripts/cot_fetch.py:55` | `FROZEN_HISTORY_END` | 1 | 零引用；`YEARS` 元组（:56）硬编码 2016-2027 自行维护，该常量是写 `YEARS` 时的语义注脚残留。 |
| A-12 | `scripts/export_evidence_html.py:710` | `_TRACK_C_LEDGER_ROW` | 1 | 零引用；同区 `_TRACK_C_PREREG`（:711）活性（反证同区常量会被正常计数），此项是 ledger 行号易变后遗留。 |
| A-13 | `scripts/export_evidence_html.py:712` | `_WEB_PANEL_PATH` | 1 | 零引用路径常量（web/src/data/.../evidence_matrix.json）；evidence matrix 产物路径已在别处解析。 |
| A-14 | `scripts/def14a_persons_repair_names.py`（整文件） | — | 149 | **孤儿脚本**：rg 全仓提及面扫描（docs/state/tasks/tests/scripts/reports/evals/config/justfile/pyproject/根 md）零命中。**跨扫描对账**：一次更宽语料（含 gitignored 目录）的复扫曾报 0 孤儿——溯源实证其「提及」全部来自 `.mimosa/hook-state/sess_*.json` 代理会话运行时状态（记录的是代理自己读过该脚本，非消费者）+ 本方案文件自指；rg 默认排除 gitignored 路径故权威。此即轮 28 anchor_guard「扫入 .mimosa 19.4 万垃圾文件」同款陷阱的减码版复现，已绕开。用途已完成的一次性修复仪器（TASK-DISP-D，commit `ab64360840`）：修复 pre-fix 解析缓存中「Age 粘连」姓名；根因修复已落在 `aionis.ingest.def14a_persons`（capture 期剥离），现行缓存（data/cache/def14a_persons_parsed.json，2026-12-10 重跑）不含 repair_log 块=修复仪器已无对象。处置建议：直接删（git 历史保留）或按轮 171 先例对象层归档（四 blob BYTE-EXACT + refs 记录），业主二选一。 |

### A 批验证协议
1. 逐项定向套件：A-1 → `uv run pytest tests/test_monthly_review.py tests/test_monthly_review_propose.py tests/test_monthly_review_watchdog.py -q`（lessons 三套件）；A-2 → dashboard 导入冒烟 `uv run python -c "import dashboard.app"` + `streamlit` 手测 Fit Quality 标签页一次（或既有 dashboard 测试面）；A-4/A-9/A-10 → 对应 ingest 套件（test_form4*/test_def14a*/test_form13f*）；A-14 → `tests/` 无引用已实证，删后全量即可。
2. 全量门禁：`uv run pytest -q`（预期 RC=0，用例数不减——A 批无测试删除）+ `uv run ruff check`。
3. **双 guard**：`python scripts/anchor_guard.py` + `python scripts/comment_hygiene_guard.py`。**A-1 会致红**：runbook 钉了 `monthly_review.py:1422(append_lessons)/:1487(WATCHDOG_BOUNDED_QUESTION)/:1496-1519(parse_bounded_answer)/:1522(lesson_seeds)/:1766/:1838/:1869` 等行号锚，删除 :1408-1419 后整体 −12 行位移 → 按轮 172 先例重钉（预期 7-9 枚锚 hit 位移、semantic 全 hit、零 lost）。dashboard/src 面删除无 runbook 锚暴露（已核）。
4. **零 ledger/零 frozen 触碰**；A-2 不触发 web 构建（streamlit 面与 `web/` Next.js 构建无关，已核无交叉导入）。

**A 批预期净减：≈198 行（0.15%）。**

---

## B 批：重复封装合并

### B-1（唯一实锤）：`scripts/probe_provider_cutoff.py:51-62` 内联 `_guard` ↔ `src/aionis/ingest/_url_guard.py` 守卫孪生
- **证据**: ops 隐藏底线普查 INV-07 结构性注记 B（reports/audits/2026-12-10-hidden-invariants-ops.md:176-179）：inline `_guard` deny 判据（`is_global` + 198.18/15 fake-IP 代理豁免）与 `_url_guard` 的 12 网段显式 deny 表**不等价**（覆盖面近似非逐条），且**无一致性测试**。低危（host 钉死 + 请求目标非用户输入），业主已裁决「守卫孪生而非绕过」留档。
- **合并方向（两步，语义零变化红线内）**:
  - **第 1 步（推荐先做，纯测试零行为改动）**：新增一致性测试（如 `tests/test_guard_twin_equivalence.py`）：对一组代表性 URL（公网 https 钉定 vendor host / 127.0.0.1 / 169.254.169.254 / 100.64.0.1 CGNAT / 198.18.0.1 fake-IP / 非 https scheme）断言两守卫的 deny 集合关系，并**显式钉住已知分歧**（198.18/15 仅 inline 侧豁免）——把「无一致性测试」从结构注记变为机械守卫。
  - **第 2 步（可选，业主裁决后）**：给 `_url_guard` 增加显式 `allow_fake_ip_ranges` 参数（默认空=现语义），probe 脚本改为 `from aionis.ingest._url_guard import guard_url` 并传入 198.18/15，删 inline `_guard`（−12 行）。第 1 步的测试改钉统一后语义。
- **影响面**: `scripts/probe_provider_cutoff.py`（340L，tests/test_provider_vintage.py 以 `import probe_provider_cutoff` 消费——活性脚本，只动 guard 段）；`src/aionis/ingest/_url_guard.py`（191L，9 fetcher + health_check 汇合点，**D 批豁免面**——参数化须保持全部现调用点语义零变化）。
- **验证方式**: `uv run pytest tests/test_url_guard.py tests/test_provider_vintage.py tests/test_http_policy.py tests/test_health_check.py -q` + 新一致性测试 + 真弹一次 `uv run python scripts/probe_provider_cutoff.py --model <钉定 id>`（verdict 面不变）+ 全量 pytest/ruff + 双 guard。
- **净减**: 第 1 步净 **+**（加测试）；第 2 步 −12 行（抵不过测试新增，全批净约为零）。**本批的价值是消灭双实现漂移风险，不是减行。**

### B-2（范围外存档，不在 Python 面施工）
`clients/aionis-data/src/aionis_data/__init__.py` 存在 stdlib 版守卫孪生（轮 169 已带「空解析 fail-closed 对齐注记」）——独立发布包，不属本次 Python 面；仅登记防后人误判为 src 孪生。

---

## C 批：多余抽象扁平化

### C-0 结论性零发现（普查证据，防后续重复普查）
- **单实现 Protocol/ABC：0 条合格候选**。`LLMClient`（extraction/llm_client.py:93）有测试实现（tests/test_schema.py）；`Embedder`（event_vector.py:28）有三实现（Hash/BGE/GLM）；`CausalEdgeLLMClient`（causal_broadcast.py:75）为 DI 类型契约 + 大量测试 fake（test_causal_broadcast.py 8+ 处 `client=`）+ `__all__` 导出；`_BaoStockResultSet`/`ResponseLike` 为外部对象结构类型。→ 全部 D 豁免。
- **多层包装链（A→B→C）：0 条**。全 src+scripts 一语句纯转发函数仅 4 个，无链。
- **过度参数化（恒值形参）：0 条合格**。关键词实参 ≥2 调用点全同字面量扫描零命中（注：扫描覆盖关键词实参；位置实参恒值未成批检出，如实记录为扫描局限）。

### C-1 可选微扁平（单调用点 2-3 行 trivial helper；**净收益微小，不推荐主动施工**）
| # | 位置 | 符号 | 行数 | 内联方案 |
|---|---|---|---|---|
| C-1a | `src/aionis/eval/cv.py:37-38` | `_strict_empty_folds` | 2 | 调用点（1 处）内联 raise 表达式 |
| C-1b | `src/aionis/eval/cv.py:83-85` | `_safe_test_size` | 3 | 同上 |
| C-1c | `src/aionis/ingest/form13f.py:475-476` | `_accession_no_dash` | 2 | 内联 `accession.replace('-', '')` |
| C-1d | `src/aionis/ingest/stakes_13d_daily_index.py:61-62` | `_daily_index_url` | 2 | 内联 f-string |
| C-1e | `src/aionis/ingest/politician_trades.py:641-642` | `_raw_type` | 2 | 内联进 `_direction`（唯一调用者，同文件 :634） |

**诚实评估**：5 项共 ≈11 行；其中 C-1a/1b 命名自文档化、内联损害可读性；建议仅在相应文件因其他原因被触碰时顺手处理，不为减行专门施工。其余 90+ 个「单调用点」函数均为正常分解（含大量 4 语句内的 readiness `_check_*`、forward_ledger 查找 helper——后者属 record-once 载荷面，见 D-7），**不是抽象债**。

### C 批验证协议
任一项施工：对应 ingest/eval 定向套件 + 全量 pytest + ruff + 双 guard（ politician_trades/cv 面无 runbook 行号锚暴露，已核）。

**C 批预期净减：≤11 行（0.008%）。**

---

## D 批：存疑不删（看似死实为载荷——防误删清单）

| # | 面 | 明细 | 豁免理由 |
|---|---|---|---|
| D-1 | tests/ 全部 2,213 个零 token 引用 def/class | 各 test_* 文件的 Test* 类与 test_* 函数 | pytest 收集面——消费即存在；另 664 个被同文件 helper/fixture 显式引用。占 tests/ 62,339 行的绝对主体。 |
| D-2 | 14 个零引用类方法 | `reproducibility.py` compute_capsule_id/validate_temperature、`validation_manifest.py` validate_iso8601/normalize_created_at、`trial_intent.py` ×4、`gold_annotation.py` ×4、`http_policy.RetryPolicy.__post_init__`、`design_matrix.DesignMatrix.__len__` | 12 个为 pydantic `field_validator`/`model_validator` 装饰（框架按装饰器注册调用，AST/文本均无名字引用）；`__post_init__` 为 dataclass 协议；`__len__` 为 dunder 协议。**删除即静默卸载校验**。 |
| D-3 | `src/aionis/features/panel_alignment.py:403-407` `PANEL_ALIGNMENT_EXPORTS` | 零代码引用的导出清单 | 行内注释自证「导出清单（**供 config 冻结**）（预指定，无 outcome-based selection）」——预注册/冻结面载荷，删除违反 selection-honesty。 |
| D-4 | `src/aionis/config.py:38/41/42` `ECONOMIC_EVENT_TYPES`/`FOMC_RELEASE_TIME_ET`/`MACRO_PRINT_TIME_ET` | 零代码引用配置常量 | `ECONOMIC_EVENT_TYPES` 被 handoff 轮次锚定（state/handoff.md:2789「event_type semantics confirmed (config.py ECONOMIC_EVENT_TYPES)」）；三者构成受控事件集的预注册语义钉（release 时间窗语义），属 config 冻结邻接面。 |
| D-5 | `src/aionis/features/selection_panel.py:41-50` `fred_series` | 零代码引用 | **研究面豁免**：docs/market-driver-framework.md:87 显式钉为「② 无风险利率 DFF via FRED 宏观广播机制（selection_panel.py:fred_series → build_selection_panel 跨截面 broadcast）✓」的在栈路径 + http-request-site-inventory 审计在册。外部复现流程可消费。 |
| D-6 | `src/aionis/ingest/csi300_constituents.py`（262L，零静态 import） | 模块级孤儿 | **研究面豁免**：docs/data-intake-csi300-constituents.md:255 钉定复现入口 `from aionis.ingest.csi300_constituents import fetch_csi300_constituents`（动态 import 型入口），PIT 快照 sha256 复现链一环。 |
| D-7 | record-once 新载荷族 | `src/aionis/eval/frozen_sigs.py`（**工作树未提交修改**）、`ledger_anchor.py`、`reporting/code_identity.py`（均 12-11 当日触碰）、`reporting/forward_ledger.py`（含 `_sha256_bytes` 等单调用 helper）、`reporting/results.py` record-once 四分支守卫、`reproducibility.py` | S1-S6 record-once 实施批（12-11，state/current.md 首条）刚落地/在飞：S2 code_identity、S4 ledger anchor、S3 save_run 四分支；业主 commit 后还有二段再冻结。**本轮零触碰**。`_committed_fingerprint`/`_panel_fingerprint`（scripts/export/gitio.py:155/190，export_terminal_data.py as-form :63/:75 + runner.py:75/:77 消费）为**有意双指纹协议**（工作树 vs 已提交），任务令已豁免。 |
| D-8 | 契约面汇总 | ①`scripts/export_terminal_data.py`（444L 纯 re-export 门面，85+ `as` 形重导出，§2.3 契约「140 名」面）；②`ops_local_refresh.py:132 STEPS` 清单 + `_actions_paused`/triage/doctor 八层；③`monthly_review.py` `WATCHDOG_BOUNDED_QUESTION`/`lesson_seeds`/`active_lessons_view`/`--propose` 引擎全链；④`_url_guard.py`/`HostSpacingPolicy`（http_policy.py:52）/`universe.py:64 _policy_get` 汇合点；⑤`scripts/anchor_guard.py`/`comment_hygiene_guard.py`/`precommit_guard.py` 双/三 guard 自身；⑥dashboard 对测试的 re-export 面（app.py:53「Re-export demo run generator that tests import」）；⑦全部 monkeypatch 字符串目标（`"aionis.xxx.yyy"`/`"lane.datetime"` 形态，轮 178 双指机制 27 处） | 任一被「零调用点」误判即破坏契约/测试。文本级 token 扫描已把字符串目标计为引用（保守方向正确），本清单为二次保险。 |
| D-9 | F1a 统一面 | 八家脚本的 stderr 归因行/exit 判据模式 | F1a 刚统一（12-10 修复波，重置后重派中），任务令明文豁免；同形代码是**协议**非重复。 |
| D-10 | pydantic/入口框架面 | `config.Settings`（:57，:111 `settings = Settings()` 单例全局消费）、`aionis.cli`（pyproject `[project.scripts]` 入口 `aionis=cli:main`）、各 `__init__.py`（包语义） | import 图「零导入」≠死。csi300 同理已单独列。 |
| D-11 | 候选二向界 | A-2 `_score_vs_return_scatter` 的 TASK-A1 锚；A-14 的归档 vs 删除二选一 | 见 A 批前置条件——业主终裁后 A↔D 移动。 |

---

## 验证协议总纲（任一批施工时）

1. **定向套件**（批内逐项列于各批）→ 2. **全量** `uv run pytest -q`（RC=0，基线用例数不减）→ 3. `uv run ruff check` → 4. **双 guard**：`python scripts/anchor_guard.py`（runbook/handoff 行号锚受 A-1 位移影响须按轮 172 先例重钉，semantic 面必须全 hit 零 lost）+ `python scripts/comment_hygiene_guard.py` → 5. 涉 dashboard 时 streamlit 手测一次；**不涉 `web/` 构建**（已核无交叉导入）。6. 全程零 ledger 追加、零 frozen_sigs 触碰、零 state 覆写（本方案仅为设计文档，不触发 config_committed——无 frozen 配置变更）。

---

## 诚实核算：「删一半」可达性

- **可减合计**：A ≈198 行 + B ≈0 净（−12 行抵测试新增）+ C ≤11 行 ≈ **210 ±10 行 ≈ 全仓 Python 面的 0.15%**。
- **结论：「删一半」（≈68,000 行）不可达，且差距是两个数量级。** 证据链：
  1. **tests/ 占 45.7%（62,339 行）**，其中 pytest 收集面为消费性存在（D-1），不属于死码可删域；收编/合并测试=降覆盖，超出「不破坏功能」令。
  2. **scripts/ 35,471 行、~210 个入口**：rg 全仓提及面扫描仅 **1 个孤儿**（A-14）——每个其余脚本都被 docs/state/tasks/tests/reports 之一锚定（runbook 四档节奏表、预注册复现入口、夜间通道消费面等）。入口脚本族的「行数」是运行面而非可删面。
  3. **src/aionis/ 36,523 行**：非测试零引用面仅 ~50 行（A-3~A-13）；多层包装链 0 条；单实现 Protocol 0 条合格；恒值形参 0 条合格。死码密度 <0.2%，与轮 28/29/30、A6 拆分、F1a 统一后的实际状态一致——**本仓 Python 面已经在过去 12 轮迭代中完成了事实上的减码**，剩余质量是「有意载荷」（预注册钉、协议双写、框架派发、契约重导出），不是债。
  4. 若业主要的是**行数级**缩减而非死码清理，唯一的大盘子是 tests 收编与 scripts 合档——两者都触碰「不破坏现有功能/复现链」红线，须另开预注册式任务单独裁决，不属本减码普查范围。

## 附：普查方法可复现性

- 符号清单：`ast.parse` 遍历 module-level FunctionDef/AsyncFunctionDef/ClassDef/Assign/AnnAssign（482 文件 6,161 符号，含 end_lineno 行数）。
- 引用计数：全仓 live .py（排除 `__pycache__/.venv/node_modules/.git/data/site/.zcode/archive`）`[A-Za-z_][A-Za-z0-9_]*` token Counter；`计数==1` = 仅定义行（字符串内出现也计入——保守方向，天然覆盖 `__all__`/monkeypatch 字符串目标）。
- 方法级：class 体一层 FunctionDef 同法 + decorator 逐个核验（pydantic validator 豁免）。
- 孤儿脚本：rg -w `<stem>` over docs state tasks tests scripts reports dashboard src evals examples config justfile pyproject.toml 根 md。**注意 rg 默认排除 gitignored 路径——此为本普查的权威口径**：含 gitignored 目录（`.mimosa/` 会话状态等）的宽语料扫描会把「代理自己读过该文件」误计为消费者提及（实证：对 A-14 的复扫差异全部溯源到 `.mimosa/hook-state/sess_*.json`），故 0 孤儿的宽扫结论不采信、以 rg 排除态结果为准。
- 扫描局限（如实）：①位置实参恒值未成批检出；②动态 `getattr(x, name_var)` 间接引用理论上可漏检（本仓 grep 无此模式命中）；③`archive/` 引用不计为活性（符合其语义）。
