# Python 面减码二轮增量方案（B/C 批施工完成 · A 批后新鲜复扫 · A' 只列不施工）

- **日期**: 2026-12-11（二轮，接 `2026-12-11-deletion-plan-python.md` 一轮方案）
- **性质**: 施工记录（本轮 B/C 批已落地）+ 增量普查方案（A'/B'/C' 批只列清单，**A' 批留给主会话第三轮裁决，本轮零施工**）。
- **本轮改动面**: `scripts/probe_provider_cutoff.py`、`src/aionis/eval/cv.py`、`src/aionis/ingest/{form13f,stakes_13d_daily_index,politician_trades}.py`、`tests/test_guard_twin_equivalence.py`（新）、`tests/test_stakes_13d_daily_checkpoint.py`（仅 docstring 悬空名修正）。**未 commit、未 git add；零 ledger / 零 frozen 触碰；研究面 OOS 语义零变化。**
- **范围声明**: 工作树中另见 `web/` 若干 tsx/json 修改与未跟踪 `scripts/ops_local_refresh_hidden.vbs`——均系本地 ops lane 并发活动（晚间 terminal refresh），**非本任务产物、未触碰、不计入本批核算**。

---

## 0. 本轮 B/C 批施工记录（已完成，验收见 §5）

### B-1 守卫孪生统一（两步均做，测试先行）

- **第 1 步（纯测试）**: 新增 `tests/test_guard_twin_equivalence.py`（134L，12 例）。施工顺序为真"红→绿"：先对 twin 未统一态跑出恰好 2 枚红（`probe.assert_safe_url is guard.assert_safe_url` / 调用点接线 pin），其余 10 例对现行两守卫即绿；统一后全绿。
- **第 2 步（统一）**: `probe_provider_cutoff.py` 删内联 `_guard`（12L）+ 随之失效的 `import ipaddress/socket/urllib.parse`（3L），调用点改 `assert_safe_url(_ENDPOINT, (_VENDOR_HOST,))`（`from aionis.ingest._url_guard import assert_safe_url`）。净 **−13L**（numstat +8/−21，含 docstring Security 段如实改写 5→7L）。一轮方案第 2 步草拟的 `allow_fake_ip_ranges` 参数**未采用**——实证 `198.18.0.0/15` 本就不在 `_url_guard` deny 表内（omission 即放行），加参数属零消费新增逻辑，与红线冲突，故省略。
- **语义注记（如实）**: 统一后 probe 守卫语义 = 共享 guard 精确语义，逐地址裁定对照（runtime Python 3.12.4 实证）：

| 地址 | 原 inline `_guard` | 统一后 `assert_safe_url` | 判定 |
|---|---|---|---|
| 公网 (8.8.8.8) | allow (is_global) | allow (表外) | 同 |
| 127.0.0.1 / 169.254.169.254 / 10.0.0.1 | deny | deny (表内) | 同 |
| 100.64.0.1 CGNAT | deny (3.12.4 is_global=False) | deny (100.64/10) | 同 |
| 198.18.0.1 fake-IP（本地代理 DNS 模式） | allow（显式豁免） | allow（表 omission） | **同判异机制**——测试钉死 |
| 224.0.0.1 multicast | allow（is_global=True） | **deny**（224/4 在表） | 收紧，测试显式钉 |
| 192.0.2.1 TEST-NET-1 | deny（is_global=False） | **allow**（表外） | 放宽，测试显式钉 |

  唯二行为翻转（multicast 收紧 / TEST-NET 放宽）均发生在**无活性 URL 的理论输入空间**——活性调用点唯一 URL 是模块常量 `https://open.bigmodel.cn/...`（host 钉死 + 请求目标非用户输入，INV-07 注 B 原判不变），probe 属 ops/观测面非研究管线。两枚翻转在测试中**显式钉死并注明"pinned deliberately"**，非静默漂移。终态测试改钉统一后语义（一轮方案 §B-1 第 2 步预告的做法）：canonical 绑定 pin + 无 twin 回潮 pin（`not hasattr(probe, "_guard")`）+ 调用点源级 pin + 判定矩阵 + allowlist 先于 DNS 的 close pin。

### C-1a…e 五条微内联（全部落地，语义逐字保持）

| # | 位置（一轮行号） | 施工 | numstat |
|---|---|---|---|
| C-1a | `cv.py:37-38` `_strict_empty_folds` | 删 helper；调用点 :188 内联 `os.environ.get(...).strip().lower() in _STRICT_TRUTHY`（88 字符 <100 上限） | cv.py 合计 +3/−11 |
| C-1b | `cv.py:83-85` `_safe_test_size` | 删 helper；:107 内联 `max(1, (n-1)//n_splits)`，docstring 一句降为行内注释 | （同上） |
| C-1c | `form13f.py:471-472` `_accession_no_dash` | :484 内联 `accession.replace("-", "")` | +1/−5 |
| C-1d | `stakes_13d_daily_index.py:61-62` `_daily_index_url` | :156 内联 `_DAILY_INDEX.format(...)`（99 字符）；`tests/test_stakes_13d_daily_checkpoint.py:10` docstring 悬空名同步改指 `_DAILY_INDEX` | +1/−5（+1/−1 测试） |
| C-1e | `politician_trades.py:641-642` `_raw_type` | :772 内联 f-string | +1/−5 |

**C 批净 −20L**（helper 块连带空行分隔；一轮"≤11L"指纯代码行，numstat 口径含空行）。一轮对 C-1a/1b"内联损害可读性"的保留意见如实记录：本次按任务令施工，两处内联行为与原 helper 逐字等价，`STRICT_EMPTY_FOLDS_ENV`/`_STRICT_TRUTHY` 模块常量原位保留。

**本轮净核算**: 代码面 −33L（B −13 + C −20）+ 测试 +134L = **净 +101L**。一轮原判复述：B 批价值 = 消灭双实现漂移风险并把"无一致性测试"的结构注记变成机械守卫，**不是减行**。

---

## 1. 复扫方法与新鲜态普查（A 批 `c14f758cbd` −209L 之后）

- **口径**: 沿一轮方案附录方法论——`uv run python -I` stdin AST 脚本（482 个 live .py；module-level + 一层 class-method 符号；token Counter 全仓 live .py 交叉计数，`计数==1` 仅定义行）；rg 提及面扫描（**rg 默认排除 gitignored 为权威口径**——`.mimosa/hook-state` 假阴性陷阱按一轮先例绕开，未采信任何宽语料结果）；形状查重另做（见 §2）。
- **新鲜普查数**: 零 token 引用符号 2,774 个（含 tests/ 收集面 2,754 个，D-1 豁免不变）；**非测试面 20 个，逐一对照一轮 D 批豁免清单后全部归类为已知载荷**（D-2 pydantic validator/dunder/protocol ×16、D-3 PANEL_ALIGNMENT_EXPORTS、D-4 config 三常量、D-5 fred_series、D-7 record-once 面 reproducibility 两符号、urllib redirect 协议 1 个）——**即：除下述 2 条外，一轮 D 批清单在新鲜态下完备，无漏网**。
- **A 批删件残余**: 15 个删名（14 符号 + 孤儿脚本 stem）`rg -w` 活码零命中——A 批收尾干净，无断引用。
- **传递闭包**: 全量 fresh census + ruff F401 净（src/scripts/tests/dashboard 全脸）= 本轮 B/C 施工亦未产生新孤儿/悬空 import。

## A' 批：高置信新死码（**只列不施工**，合计 35L；第三轮裁决）

两条均为**一轮 token 普查盲区**（同名孪生使全局 token 计数 >1 掩盖了"每份拷贝各自的引用面"），非 A 批传递闭包（已核 A-2 删除体未引用二者）：

| # | 位置 | 符号 | 行数 | 证据 |
|---|---|---|---|---|
| A'-1 | `dashboard/views/charts.py:66-95` | `_return_distribution` | 30 | 与 `dashboard/views/helpers.py:184-213` **字节级恒等**（diff 全等）。消费面全指向 helpers 副本：`volatility.py:19`、`app.py:95`（:139 re-export 列表同源于 helpers import）、`tests/test_dashboard_volatility.py:10` 均自 helpers 导入；charts 副本文件内零调用、`from dashboard.views.charts import` 的 8 处无一含该名；非 py 锚面（docs/state/tasks/reports）零命中；anchor_guard drifted=0 无行号锚暴露。 |
| A'-2 | `dashboard/views/data_loading.py:134-138` | `_car_summary` | 5 | 与 `dashboard/views/event.py:268-272` 形状恒等；唯一调用方 event.py 自带并用自带副本（:44/:277）；data_loading 副本文件内零调用、无导入者；非 py 锚面零命中。 |

**A' 验证协议**（第三轮施工时）：删除 + `uv run pytest tests/test_dashboard_volatility.py tests/test_dashboard*.py -q` + `uv run python -c "import dashboard.app"` 冒烟 + 全量 pytest/ruff + 双 guard（两处无 runbook 行号锚，已核 drifted=0 基线）。

---

## 2. 语义级近重复复扫（形状哈希 67 组 → 逐组字节复核）

方法补强：归一化 AST 形状哈希（命名/常量脱敏）初筛 67 组跨文件形状恒等 → **逐组 `sed -n` + `diff` 字节级复核**定真伪（哈希屏蔽常量，"形状同"≠"字节同"，全部候选以字节证据分级）。

### B' 批：真重复合并候选（**只列不施工**）

| # | 簇 | 证据 | 预估净减 | 风险/前置 |
|---|---|---|---|---|
| B'-1 | **EFTS 客户端三模块 mirror 链**: `stakes_13d` → `stakes_13d_efts` → `form4_efts`（后者模块 docstring 自述 "Mirror of :mod:`aionis.ingest.stakes_13d_efts`"） | `_get_json` 28L/30L 除 docstring 散文外字节恒等；`_fetch_efts_hits` 23L×2 除一词（"Form 4"↔"SC 13D"）外字节恒等；`_cache_dir`/`_efts_url`/`_efts_cache_path` 同构。gross ~110L | ~55–60L（参数化 root_form/UA/docstring 副本归一） | **PIT ingest 面**（form4 链供 phase B 数据路径）：须缓存文件名逐字节不变（避免缓存重失效）、定向套件 test_form4*/test_stakes_13d* + 全量、逐函数 diff 存档 |
| B'-2 | `form_d` ↔ `form_def14a` 三函数对（`fetch_form_d_filings`/`fetch_form_def14a_filings` 42/41L、`form_d_status`/`def14a_status` 9L×2、window 对） | diff 全为命名+prose（status 对 16 行 diff、fetch 对 19 行 diff，代码路径恒等）。gross ~101L | ~45–50L | 同上 PIT ingest 面；两模块 docstring 各自的 7-gate 判词需原位保留 |
| B'-3 | `export_evidence_html.py` ↔ `export_research_dossier.py` helper 簇（`_esc`/`_px`/`f4`/`_na`/`plain`/`x`/`tx`/`xx`/`y`/`main` 9 对） | 代码恒等、仅 docstring/中文降级 prose 一词之差（"面板缺失"↔"来源缺失"）。gross ~45L | ~25–30L（共享进既有 `scripts/export/common.py`——`_stamp` 已是该文件先例） | 渲染/导出面，低风险；prose 差异参数化时保留各自文案 |
| B'-4 | `phase_e1_run._build_self_prop`(41L) ↔ `sensitivity_horizon._build_self_prop`(49L) | 后者 docstring 自述 "mirrors `scripts.phase_e1_run._build_self_prop` exactly"；代码仅日志 tag 与注释异。gross ~90L | ~35–40L | **E1 预注册构造面**——若业主倾向保守可移 D'；合并方向是提取共享 helper（进 `src/aionis/eval/propagation` 邻接），PIT 构造逐字节对齐 + E1 定向套件 |

**B' 合计 gross ~346L，预估净减 ~160–185L。** 均为"同形逻辑同名/异名双写"的真重复（区别于一轮 C-0 的"单实现抽象债=0"结论——那是抽象层，这是复制层）。

### D' 批：形状孪生但为有意载荷（豁免清单，防误删）

| 族 | 明细 | 豁免理由 |
|---|---|---|
| D'-1 预注册 per-phase 面 | `phase_c/d/e1` 的 `_versions`×3（+`phase_b_run`）/`commit_config`×3/`differential`×3/`_arm_ic`×2/`shuffle_*`×2 | 预注册管线逐 phase 独立成文是协议双写；`_versions` 为 INV-04 环境指纹契约（每 runner 自钉 resolved numeric environment）；合并触碰 frozen-config 邻接面 |
| D'-2 record-once 邻接纪律自含 | `validation_manifest`/`reproducibility`/`trial_intent` 三模块的 `assert_no_outcome_fields`×3/`reject_outcome_fields`×3/`normalize_*`×3/`to_stable_json`×3/`from_json`×3（+`causal_edge.assert_no_forbidden`） | schema 纪律三模块有意自含（record-once 载荷邻接，一轮 D-7 同族）；合并把独立可审计模块耦到公共 helper，减 ~70L 但损审计自含性——业主裁决项 |
| D'-3 fetcher 协议骨架 | `ark_holdings_fetch`↔`theme_etfs_fetch` main（42/43L）、`def14a`↔`form_d`↔`form_ipo` main 三胞胎（28/28/30L） | F1a 后 stderr 归因/exit 判据**同形是协议**（一轮 D-9 原判），且总体失败判据逐家定制（INV-05 设计字面）；mains 除 tag/文案/prose 外恒等——正是协议落地的形态 |
| D'-4 结构化平行 | `corporate_vital_signs` 六比率函数（常量各异）；`alignment.py` 单行 accessor 对 | 归一化哈希的预期假阳性：常量脱敏后同形、实义各异 |
| D'-5 hash wrapper 族 | `_sha`/`sha256_file`/`_sha256`/`_sha256_bytes` ×14+（2–3L 每处） | 惯例微 helper 非债；收敛反而给研究模块加跨模块 import 耦合（一轮 D-7 已对 forward_ledger `_sha256_bytes` 同判）。同族 `form_ipo_price._acc_nodash`↔`stakes_pct._acc_nodash`（2L×2）同理——共享模块净增 import 行，减码为负 |

### F1a 残留分叉裁定（任务重点抽样的回答）

- **F1a 八家**（theme_etfs/ark/cot/ape_wisdom/market_prices/stakes13g/form13f/form13f_dir，commit `4795bffb2a`）：`TOTAL-FAILURE → exit 1 / partial → exit 0 / __main__ try-except 一行 stderr 归因` 模式字节级 uniform——**统一后零残留分叉**。
- **附发现（非残留分叉，系覆盖缺口）**: `def14a_fetch` / `form_d_fetch` / `form_ipo_fetch` / `stakes_13d_daily_fetch` 四家**不在 F1a 八家名单**：`__main__` 为裸 `main()`（无 try/except 归因行），异常可自然传播 exit 1 但 **0 行 graceful-skip 无 EFTS 冻结判据**（对照 F1a 对 form13f_dir "全年 0 filers=EFTS 冻结特征→exit 1" 的定制判据）——同型 INV-05 盲区可能仍在。**补齐属新增逻辑（加守卫），非减码，本方案不施工、不列入 A'/B'/C'；提请业主单独裁决。**

---

## 3. C' 批

**0 条合格新候选**。一轮 5 条已全部施工（§0）；二轮新鲜普查未发现新的单调用点 trivial helper（census 非测试面 20 项全数 D 豁免）；§2 D'-5 的 2L 孪生对合并为负收益（理由同上）。

## 4. 行数核算汇总

| 项 | 行数 |
|---|---|
| 本轮 B-1 已施工（代码） | −13L |
| 本轮 C 批已施工（代码，numstat 口径） | −20L |
| 本轮新增测试 `test_guard_twin_equivalence.py` | +134L |
| **本轮净** | **+101L**（B 批以守卫换行数，原判复述） |
| A' 批（只列） | 35L |
| B' 批（只列，预估净） | 160–185L |
| C' 批 | 0 |
| **二轮可裁决增量合计** | **~195–220L ≈ 全仓 Python 面 0.16%** |

一轮「删一半不可达、差两个数量级」结论经二轮复扫**维持**：A 批后新增死码密度仅 35L，真重复合并候选集中在三个自述-mirror 的复制簇（PIT ingest 面占 2/4），其余形状孪生均为协议/预注册/纪律自含载荷。

## 5. 本轮验收记录

1. **定向**：`tests/test_guard_twin_equivalence.py` + `test_provider_vintage` + `test_url_guard` + `test_http_policy` + `test_health_check` + `test_cv` + `test_cv_split_audit` + `test_property_cv_fold_coverage` + `test_form13f` + `test_stakes_13d*`(3) + `test_politician_trades` = **130 passed**。
2. **ruff**：`src/ scripts/ tests/ dashboard/` 全脸 **All checks passed**（新测试文件的 RUF100 noqa 已即时清偿——tests/* 有 per-file E402 豁免）。
3. **双 guard**：`anchor_guard` hit=152/drifted=0/lost=2（两枚 lost 均为「目标文件不在仓」的历史先例锚 `prompts.py:113`、`iterate-round-2.md`，与本轮位移无关）；`comment_hygiene_guard` total=0。
4. **全量**：共三跑，`> runs/pytest_r2_full.log 2>&1; echo RC=$?`——
   - 第 1/2 跑（AGENTS.md 规范命令字面 `uv run pytest -q`，与 `pyproject addopts="-q"` 叠加为 `-qq`）：**RC=0 ×2**（`-qq` 额外安静本就抑制最终汇总行；初判"uv 缓冲竞态丢行"系误诊，经最小用例字节级复核定位为 verbosity 叠加）。
   - 第 3 跑（规范形 `uv run pytest`，`-q` 仅由 addopts 供给）：`1 failed, 2809 passed`，RC=1。唯一失败 `test_stakes_13d_efts.py::test_fetcher_retry_wiring_via_shared_policy[form_ipo]` 为**并发 lane 编辑竞态、与本轮改动无关**：该测试文件在本跑执行期间被另一 lane 在线改写（mtime 2026-12-11 20:13:25 落在跑窗内，+103/−43——正是给 form_ipo 分支补 `>=2s host-spacing → [..., 2.0]` 期望的那笔编辑），pytest 导入旧期望表、执行到新 `form_ipo` 源码（源文件 12-09 起未动）→ 记录 `[4, 8, 2.0]` 对旧期望 `[4.0, 8.0]` 失配；pytest 回溯源码渲染行错位（`>` 行缩进异常）与该竞态同源。**现态整文件+test_form_ipo 复跑 26 passed RC=0；单例三参数复跑 3 passed**。本轮触碰面不含该文件（git status 中其与 web/*、test_form_ipo/test_stakes_13d/test_chronological_oracle/test_e3_forward_trigger/test_forward_dashboard 的修改均系并发 lane 产物，未触碰、未计入核算）。
5. 零 commit / 零 git add / 零 ledger / 零 frozen_sigs / 零 state 覆写。

## 6. 遗留

- 全量验收基线取**第 1/2 跑 RC=0**（与定向 130 passed、双 guard 净、ruff 全脸净共同构成验收）；第 3 跑唯一失败为并发 lane 在线改写测试文件的导入竞态（诊断见 §5.4，现态复跑全绿）。含 passed 数的完整汇总（2809 passed 基线 + 本轮净增 12 例）以 `runs/pytest_r2_full.log` 为证。
- 若业主需要与并发 lane 编辑解耦的终态 RC=0 证明，建议在并发 lane 静默窗口（无 web//tests 在线编辑时）再跑一次规范形全量。
- 第三轮裁决清单：A'-1/A'-2 施工；B'-1…B'-4 逐组 owner call（PIT ingest 面两项建议按一轮四层载荷核查协议逐函数 diff 存档后施工）；D'-2 record-once 纪律自含是否解耦；F1a 四家覆盖缺口是否补齐（新增逻辑，单独任务）。
