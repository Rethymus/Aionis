# 设计文档 — scripts/export_terminal_data.py 巨石拆分（2026-12-09）

> 性质：**只写设计，不改代码。** 本文档即本批唯一交付物。
> 动工前 `test -f reports/design/2026-12-09-export-monolith-split.md` 实测 **MISSING**（首创落盘）。
> 依据：轮 28（2026-12-09-iterate-round-28.md，性能批 + `picks.json` sha 对拍法）与轮 29
> （2026-12-09-iterate-round-29.md，总评第⑤条「一个 7800 行巨石脚本（长期项）」）两份审计；
> 全部现状数字为本会话 wc/grep/python 实跑实测（非转抄）。
> 编码：UTF-8 / CRLF。边界：ops lane（展示导出面）；0 ledger 写 / 0 frozen config / 0 OOS /
> 研究管线语义零变化；不回退轮 28 性能项。

---

## 0. 一句话结论

把 8176 行单文件按「共享内核 → git 采集 → 运行器 → 七个面板模块 → CLI」拆为
`scripts/export/` 包（11 个模块）+ 一个**纯 re-export 门面** `scripts/export_terminal_data.py`，
拆分全程 move-only、每步独立提交、每步以「59 个 committed JSON 的 snapshot_ts 排除指纹
对拍 = 空 diff」验收；依赖严格单向（DAG），唯一的历史环残迹（`:7345` 中部 import）
在 `shelf.py` 中合法化为模块顶部 import。

---

## 1. 实测现状（全部本会话实跑，命令与数字一一对应）

### 1.1 总量

| 指标 | 实测值 | 实测方式 |
|---|---|---|
| 总行数 | **8176** | `wc -l`（任务书/审计记载的 7928 已过时——轮 28 性能批后文件继续增长） |
| 文件形态 | Python, UTF-8, CRLF | `file` |
| 顶层 def/class | **106** | `grep -c "^def \|^class "` |
| 函数内 lazy import | **43** | `grep -c "^\s\+import \|^\s\+from "` |
| 模块中部 import | **1 处（:7345）**，带 `# noqa: E402` | `grep -n "^from \|^import "`（非头部唯一命中） |
| committed JSON 面板 | **59** | `ls web/src/data/aionis/*.json | wc -l` |
| 模块级常量 | 34 处（`WEB`、`_CARD_*`、`_KS_*`、`_DH_*`、`_LG_*` 等） | `grep -n "^[A-Z_][A-Z_0-9]* *="` |

### 1.2 import 结构（三层）

1. **头部（:15–:35）**：stdlib（hashlib/itertools/json/math/os/re/sys/datetime/pathlib）+
   pandas + `sys.path.insert(0, str(Path(__file__).parent))` + `import export_quarto_data as eq`
   （共享 payload 构建器，222 行；`:35` 处 `eq.OUT = WEB` 把它的输出目录重定向到终端数据目录）。
2. **模块中部（:7345）**：`from ks_sources import RESEARCH_SOURCES as _KS_RESEARCH_SOURCES  # noqa: E402`
   ——即审计指认的「循环依赖铁证」位置。实际语义见 1.3。
3. **函数内 lazy（43 处）**：`aionis.eval.*`（calibration/drift/theme_signals/portfolio_risk…）、
   `aionis.ingest.*`（bts_tsi/stakes_pct/form13f/def14a_persons/politician_trades/news_feed/
   ark_holdings/theme_etfs/form_ipo_price…）、`aionis.features.*`（risk_factors/selection_panel）、
   `statistics/glob/subprocess/atexit/argparse`，以及 runner 尾部对
   `export_research_dossier`(:8125) / `export_evidence_html`(:8133) 的延迟导入。

### 1.3 `:7345` 的定性（铁证的准确读法）

`scripts/ks_sources.py`（93 行，stdlib-only）的 docstring 明文记录了环的历史：**round-34 之前
dossier 面板嵌 shelf 文件的 content sha、shelf 嵌 dossier 的 sha——互哈希无不动点（真循环）**；
解法是把精选来源清单抽为独立叶子模块。`:7345` 的中部 import 就是那次破环的**残迹**：
它本身不再构成环（ks_sources 不反 import 任何脚本模块），但以「模块中部 import + noqa」
的形态留在巨石体内，成为卫生审计反复指认的目标。本设计把它的消除作为验收标准之一：
迁移后该 import 升为 `export/shelf.py` 的**模块顶部 import**（合法、无 noqa、仍单向）。

### 1.4 函数簇聚类（12 段实测切分；每段行数=段界差，def 数=段内 `^def|^class` 计数）

> 任务书假设的「CSV twin 群」**实测不存在**：`grep -in "csv"` 全部命中为
> (a) ARK/iShares 上游官方 CSV **来源文案**（:4369–:4376 方法论字符串）与
> (b) `export_ark` 读上游缓存 CSV 的解析代码（:6931–:6957）——没有任何"JSON 的 CSV 孪生输出"。
> 本表如实纠正该假设，聚类以实测为准。

| 簇 | 行界（行数） | def 数 | 函数/类清单（`:行号`） | 内容 |
|---|---|---|---|---|
| A 头部+共享内核 | 1–150（150） | 7 | `_stamp:38` `_load_ticker_metadata:50` `_load_long_panel:73` `_enrich_with_metadata:93` `_calibration_disclaimer:105` `_committed_json:129` `_skip_retain:138` | import 三层、`WEB:32`、`eq.OUT` 重定向:35、面板列裁剪缓存 `_LONG_PANEL_CACHE:70` |
| B picks/评估核心面板 | 151–1489（1339） | 20 | `export_picks:151` `export_sector_breakdown:270` `export_picks_backtest:364` `_read_ledger_rows:463` `_find_climax_row:487` `export_metrics:509` `export_taco:572` `export_companies_dir:632` `export_freight_taco:671` `_theme_mean_signals:779` `_theme_monthly_series:789` `_build_news_theme:799` `_refresh_news_sentiment_only:849` `export_themes:870` `export_theme_signals:1052` `export_model_health:1153` `export_calibration_reliability:1185` `export_cot:1232` `export_form4:1294` `export_pick_conviction:1441` | OOS 分数驱动的选股/主题/COT/Form4 面（一个 `export_picks` 写 picks/shorts/picks_meta 三个文件） |
| C smart-money/13G | 1490–2109（620） | 11 | `_sm_norm_name:1490` `_sm_ticker_maps:1497` `_sm_dedup_enrich:1552` `_pct_status:1601` `_apply_pct:1618` `_rows_from_daily_aggregate:1656` `_sm_committed_extra:1681` `_refresh_smart_money_recent_only:1748` `export_smart_money:1813` `_cleanse_ticker:1952` `export_stakes13g:1962` | 常量 `_SM_FILER_PLACEHOLDER:1487` `_SM_PCT_METHODOLOGY:1735` `_TICKER_SENTINELS:1949` 随簇走 |
| D reddit/市场/宏观/账本审计 | 2110–2608（499） | 6 | `export_reddit_meta:2110` `export_market_context:2207` `_alfred_latest_series:2330` `_monthly_points:2350` `export_macro_drivers:2362` `export_ledger_audit:2481` | ALFRED as-of 点位、账本只读审计 |
| E model_card/inventory/vintage | 2609–3424（816） | 12 | `_sha256_file_raw:2609` `_sha256_file_lf:2614` `_sha256_line:2624` `export_model_card:2629` `_inv_amendment_decl:2956` `_inv_result_digest:2978` `_inv_chains:3010` `_inv_round6:3113` `_inv_read_meta:3120` `_inv_read_diff:3146` `export_model_inventory:3164` `export_provider_vintage:3335` | 冻结产物哈希卡与谱系对账（只读 ledger）；常量 `MODEL_CARD_VERSION:2577`/`MODEL_INVENTORY_VERSION:2944`/`_CARD_*`/`_SUPERSEDE_RE`/`_LEDGER_ROW_REF_RE` 随簇走 |
| F ic_deciles/horizon | 3425–3647（223） | 2 | `export_ic_deciles:3425` `export_horizon_robustness:3537` | `_DECILE_SCORES:3410` 随簇走 |
| G headline/data_health/api_catalog | 3648–4540（893） | 10 | `export_headline_provenance:3648` `_strict_jsonable:3828` `_dh_read:3847` `_dh_rows:3895` `_dh_last_month_of_series:3924` `_dh_as_of:3933` `_dh_days_since:4085` `_source_health:4096` `export_data_health:4134` `export_api_catalog:4396` | `_dh_read` 是**通用 committed 面板读取器**（23 处跨簇调用，应下沉共享内核）；`_dh_rows/_dh_as_of/_dh_days_since/_source_health/_DATA_HEALTH_MANIFEST:3749/_DH_ROWS_LIST:3860/_DH_FROZEN..:3744-3746` 仅 data_health/api_catalog 簇内使用；`_API_LICENSE:4214` 仅 api_catalog 使用 |
| H universe/13F/filing 流 | 4541–5873（1333） | 10 | `export_stock_universe:4541` `export_form13f:4735` `export_form13f_stars:4938` `export_form8k:4981` `export_form_ipo:5059` `export_form_d:5235` `export_form_def14a:5323` `export_def14a_persons:5416` `export_filing_stream:5595` `export_form13f_dir:5793` | EDGAR 持仓/申报流面 |
| I 另类数据/谱系 | 5874–7326（1453） | 11 | `export_korea_proxy:5874` `export_politician_trades:5950` `export_news_feed:6057` `export_politician_trades_tx:6154` `export_party_index:6291` `_lg_norm:6474` `export_lineage_graph:6480` `export_ark:6917` `export_theme_etfs:7027` `export_reddit_trending:7147` `export_executives:7248` | `_LG_LANES/_LG_LANE_OF:6470-6471` 随簇走 |
| J knowledge shelf | 7327–7711（385） | 8 | `_ks_clean_line:7454` `_ks_title:7468` `_ks_summary:7478` `_ks_classify:7535` `_ks_git_date_map:7559` `_ks_git_date:7597` `_ks_evidence_artifacts:7602` `export_knowledge_shelf:7631` | 常量 `_KS_CATEGORIES/_KS_CATEGORY_ORDER:7339-7340`、`:7345` 中部 import、`_KS_EVIDENCE_ARTIFACTS:7354`、`_KS_META_SKIP:7449`、`_KS_GIT_DATE_CACHE:7556` |
| K 运行器/指纹 infra | 7712–8016（305） | 7 | `_panel_fname:7720` `_HeadBlobReader:7727(class)` `_committed_fingerprint:7808` `_panel_fingerprint:7843` `_newest_input_mtime:7877` `_safe_export:7899` `export_panel_changes:7975` | git **采集**第二处：`_HEAD_READER:7802`（cat-file --batch 单进程）；全局 `_EXPORT_DELTAS:7717` `_COMMITTED_FP_CACHE:7805` `_PASS2_SKIP_UNCHANGED:7873` `_NEWEST_INPUT_MTIME:7874` |
| L CLI/main | 8017–8176（160） | 2 | `main:8017` `_run_all_exporters:8034` | `__main__` argparse 块 :8152–8176；60 处 `_safe_export` 注册 + `export_panel_changes()` 直调 :8147 |

（段界合计 8176 行、106 def，与 1.1 一致。簇界是**段界**而非模块界——少量函数/常量按
"跟随唯一消费者"原则归入 2.1 的目标模块，见映射表。）

### 1.5 跨簇耦合实测（无环论证的证据基础）

共享内核 helper 的调用密度（`grep -c`）：

| helper | 调用数 | 分布 |
|---|---|---|
| `_safe_export(` | 60 | 全部集中在 K/L（运行器注册） |
| `_stamp(` | 47 | 各面板簇 |
| `_dh_read(` | 23 | G/I/H/B 等多簇（读 committed 前驱面板） |
| `_load_long_panel(` | 13 | B/E 等簇（轮 28 列裁剪缓存） |
| `_skip_retain(` | 9 | 各面板簇 |
| `_committed_json(` | 8 | C 等簇 |
| `_HEAD_READER` | 3 | 仅 K 簇 |

关键负结果（决定性证据）：

- **零跨簇直接函数调用**：`grep -n "export_[a-z0-9_]*("` 排除 def 行/注册区后，唯一命中是
  `:8147 export_panel_changes()`——它本身就在运行器 L 簇内。
  即：**任何面板从不调用另一个面板的 Python 函数**；派生面板（executives←form8k、
  form13f_stars←form13f、party_index←politician_trades_tx、api_catalog←data_health、
  lineage_graph←13f/def14a/13g/smart_money）全部通过 `_dh_read` **读 committed JSON 文件**
  完成数据传递。Python import 图今天就没有面板间边——拆分只需**保持**这个性质。
- `_dh_*` 家族中除 `_dh_read` 外全部只在 G 簇内互调（:3987/:4109/:4118/:4127-4128/:4145/:4163/:4175）。

### 1.6 消费方清单（公共 API 面的证据）

| 消费方 | 调用形态 | API 依赖 |
|---|---|---|
| CI `.github/workflows/refresh-terminal-data.yml:322` | `uv run python scripts/export_terminal_data.py` | 脚本路径 + 零参数=全量导出 |
| CI 同文件 `:339` | `python -c "sys.path.insert(0,'scripts'); from export_terminal_data import export_knowledge_shelf; ..."` | **按名从门面 import `export_knowledge_shelf`** |
| `scripts/ops_local_refresh.py:203-208` | 子进程两跑：`python scripts/export_terminal_data.py`（hard 步）+ pass 2（soft 步） | 脚本路径；`PYTHONUTF8=1` 注入（轮 97 GBK 根治） |
| `scripts/ops_local_refresh.py:122`（SHELF_MATRIX） | `python -c "from export_terminal_data import export_knowledge_shelf; ..."` | 按名 import |
| `scripts/evidence_refresh.py:80-85` | `import export_terminal_data; export_terminal_data.main()` | **`main()` 可调用** |
| `tests/`（12 个测试文件） | `sys.path` 注入 scripts/ 后 `import export_terminal_data as et/etd` | **30 个唯一属性访问**（下表；另有 `main()`、`WEB` 经模块全名访问） |

测试触碰的属性面（`grep -rhoE "\bet[d]?\.[A-Za-z_]\w*" tests | sort -u` 实得 32 行，
剔除 1 处 `et.iloc` grep 噪声 + 1 处 `_safe_export` 双别名重复 = 30 个唯一属性）：

- 公共（16）：`MODEL_CARD_VERSION` `MODEL_INVENTORY_VERSION` `export_horizon_robustness`
  `export_ic_deciles` `export_knowledge_shelf` `export_model_card` `export_model_inventory`
  `export_calibration_reliability` `export_def14a_persons` `export_form4` `export_form_ipo`
  `export_macro_drivers` `export_model_health` `export_picks` `export_sector_breakdown`
  `export_stock_universe`
- 私有（14，测试也在用 → 门面必须继续 re-export）：`_API_LICENSE` `_CARD_RESULT_FIELDS`
  `_DATA_HEALTH_MANIFEST` `_DH_FROZEN` `_dh_as_of` `_inv_chains` `_ks_classify` `_ks_git_date`
  `_ks_summary` `_ks_title` `_safe_export` `_build_news_theme` `_refresh_news_sentiment_only`
  `_refresh_smart_money_recent_only`

`tests/test_ops_local_refresh.py:148-166` 还把 `export_terminal_data` 断言为 STEPS 里唯一的
hard-fail 步——步名与顺序属于受测契约，本设计不动 ops_local_refresh.py。

---

## 2. 拆分方案

### 2.1 目标模块树

```
scripts/
  export_terminal_data.py        # 门面（保留原路径）：纯 re-export + __main__ 委托；零业务逻辑
  ks_sources.py                  # 原地不动（export_research_dossier 共享；stdlib-only 叶子）
  export_quarto_data.py          # 原地不动（上游共享构建器，222 行）
  export/
    __init__.py                  # 空（仅 docstring）；禁止放逻辑，防 import 副作用分叉
    common.py                    # ~220 行：WEB、eq 桥（OUT 重定向）、_stamp、_load_ticker_metadata、
                                 #   _load_long_panel+_LONG_PANEL_CACHE+_CALIBRATION_PANEL_COLUMNS、
                                 #   _enrich_with_metadata、_calibration_disclaimer、_committed_json、
                                 #   _skip_retain、_dh_read、_strict_jsonable
                                 #   sys.path 注入（唯一定位 scripts/ 的 __file__ 锚点，见 2.4-I1）
    gitio.py                     # ~190 行：git 采集群合一——
                                 #   最后提交日期：_KS_GIT_DATE_CACHE、_ks_git_date_map、_ks_git_date
                                 #   HEAD blob：_panel_fname、_HeadBlobReader、_HEAD_READER、
                                 #     _COMMITTED_FP_CACHE、_committed_fingerprint、_panel_fingerprint
                                 #   （两处 git 消费者同为"本地只读 git 查询"，共用一个模块；不改轮 28
                                 #    的批量/单进程优化语义）
    runner.py                    # ~230 行：_EXPORT_DELTAS、_newest_input_mtime、
                                 #   _NEWEST_INPUT_MTIME、_PASS2_SKIP_UNCHANGED、_safe_export、
                                 #   export_panel_changes
    panels_picks.py              # B 簇（1339 行，20 def）
    panels_market.py             # C+D 簇（1119 行，17 def）：smart_money/stakes13g + reddit_meta/
                                 #   market_context/macro_drivers/ledger_audit
    panels_model.py              # E+F 簇 + export_headline_provenance（~1219 行，15 def）：
                                 #   冻结研究产物/账本谱系面板组（model_card/inventory/vintage/
                                 #   ic_deciles/horizon_robustness/headline_provenance）
    panels_filings.py            # H 簇（1333 行，10 def）
    panels_health.py             # ~700 行：export_data_health + _dh_rows/_dh_last_month_of_series/
                                 #   _dh_as_of/_dh_days_since/_source_health + _DH_ROWS_LIST/
                                 #   _DATA_HEALTH_MANIFEST/_DH_FROZEN/_DH_DAILY/_DH_CADENCE +
                                 #   export_api_catalog + _API_LICENSE
    panels_altdata.py            # I 簇（1453 行，11 def）
    shelf.py                     # ~340 行：_KS_CATEGORIES/_KS_CATEGORY_ORDER、_KS_EVIDENCE_ARTIFACTS、
                                 #   _KS_META_SKIP、_ks_clean_line/_ks_title/_ks_summary/_ks_classify、
                                 #   _ks_evidence_artifacts、export_knowledge_shelf；
                                 #   顶部 `from ks_sources import RESEARCH_SOURCES as _KS_RESEARCH_SOURCES`
                                 #   （:7345 残迹在此合法化；模块自身无环，见 2.3）
    cli.py                       # ~200 行：main、_run_all_exporters（60 处注册顺序逐行保留）、
                                 #   cli_entry()（argparse 块整体搬迁，含 --pass2/--full 文案）
```

最大模块 1453 行（panels_altdata），全部 < 1.5k 行；门面收缩到 ~80 行（docstring + re-export
表 + `__main__` 两行委托）。

### 2.2 职责与依赖方向（单向，禁环）

```
ks_sources.py ──────────── (叶子, stdlib-only)
      ↑
export/common.py ──→ stdlib, pandas, export_quarto_data(eq)   [唯一上游: 共享构建器]
      ↑                    ↑
export/gitio.py            export/panels_picks / panels_market / panels_model /
      ↑                    panels_filings / panels_health / panels_altdata / shelf
      |                        ↑
      |                    (panels_* 之间：无边。派生面板数据流 = committed JSON 文件，
      |                     经 common._dh_read 读取——实测 :1.5 零跨面板函数调用)
      ↑                        ↑
export/runner.py  ─────────────┘ (经参数注入 fn，不 import 任何 panels_*)
      ↑
export/cli.py ──→ runner + 全部 panels_* + shelf + eq 构建器
      |             └─(lazy, 保持 :8125/:8133 形态)→ export_research_dossier, export_evidence_html
      ↑
scripts/export_terminal_data.py（门面）──→ cli + 全部子模块（仅 re-export）
```

**逐边清单（模块级 import，全部单向）：**

| 从 | 到 | 内容 |
|---|---|---|
| common | (外部) eq | `import export_quarto_data as eq` + `eq.OUT = WEB`（时序不变式见 I3） |
| gitio | common | 只用 `WEB` |
| shelf | common, gitio, ks_sources | `_stamp/_dh_read`、`_ks_git_date`、`RESEARCH_SOURCES` |
| panels_picks/market/model/filings/health/altdata | common | `_stamp/_skip_retain/_dh_read/_load_long_panel/_committed_json/...` + 各自 lazy 的 `aionis.*`（43 处 lazy import 随所属函数原样搬迁，仍函数内） |
| runner | common, gitio | `WEB/_skip_retain`、`_committed_fingerprint/_panel_fingerprint/_panel_fname` |
| cli | runner + 7 个面板模块 + eq | 注册表按名 import `export_*` 函数 |
| facade | cli + 全部子模块 | re-export |

**无环论证（三条，均为实测支撑）**：

1. **面内无环**：上面逐边表构成有向无环图——common 是唯一"汇"，panels_* 只指向 common，
   互相之间无边（1.5 实测：除 :8147（runner 内部）外不存在任何 `export_xxx()` 直接调用；
   面板间数据流全部走 `web/src/data/aionis/*.json` 文件 + `_dh_read`）。DAG 不含回到自身的
   路径，构造上无环。
2. **面外环已死且不再复活**：历史上唯一的真环是 dossier↔shelf **互嵌内容 sha**（round-34
   记录）；破环靠抽叶 ks_sources，本次迁移**不移动 ks_sources.py、不新增任何对
   export_research_dossier/export_evidence_html 的模块级 import**（cli 保持函数内 lazy，
   且这两个脚本本就不 import 本包的模块级符号——CI :331-339 的注释记录了在这里 import
   它们曾引发 ImportError 教训，故 lazy 形态原样保留）。
3. **运行器反转**：`_safe_export(name, fn, ...)` 以参数接收面板函数——runner 不 import
   panels_*，注册动作发生在 cli。依赖箭头只会从 cli 流出，不存在 runner→panels→runner 回路。

**防回归守卫（P2 可选，第 12 步）**：新增 `tests/test_export_pkg_dependency_direction.py`，
静态断言（正则扫 `scripts/export/*.py` 的模块级 import）：`panels_*` 不得 import
`export.runner`/`export.cli`/其他 `panels_*`；`runner` 不得 import `panels_*`/`cli`；
仅 `facade` 与 `cli` 允许 import 面板模块。把本节的 DAG 钉成可执行契约。

### 2.3 公共 API 保持（消费方零变化）

1. **脚本路径与 CLI 面零变化**：`python scripts/export_terminal_data.py [--pass2] [--full]`
   照旧可用——门面保留 argparse 行为（实现在 `export/cli.py::cli_entry`，门面
   `if __name__ == "__main__": from export.cli import cli_entry; cli_entry()`）。
   CI :322、ops_local_refresh 两步跑、`test_ops_local_refresh` 的 hard-step 断言全部无感。
2. **按名 import 零变化**：`from export_terminal_data import export_knowledge_shelf`
   （CI :339、ops_local_refresh :122）、`import export_terminal_data; ...main()`
   （evidence_refresh）照旧——门面 re-export 下表全部名字。
3. **测试属性面零变化**：门面显式 re-export 1.6 所列 30 个属性名（含 14 个私有名——
   显式列出，不用 `import *`）。现有 12 个测试文件就是契约：漏一个名字当场收集失败。
4. **`main(*, pass2: bool = False, full: bool = False)` 签名逐字保留**；`main` 的
   finally 复位 `_PASS2_SKIP_UNCHANGED=False` + `_HEAD_READER.close()` 语义逐行平移。
5. **ks_sources.py / export_quarto_data.py 原地不动**（前者被 export_research_dossier 共享；
   后者是上游构建器）。`eq.OUT = WEB` 重定向保持在 common 模块导入时执行（见 I3）。
6. **写盘路径与 CWD 语义零变化**：`WEB=Path("web/src/data/aionis")`、`data/cache/...`、
   `runs/...` 全部保持 CWD 相对（从仓库根运行）——**禁止**在数据路径上引入 `__file__` 锚点
   （唯一例外：common.py 用 `Path(__file__).resolve().parents[1]` 定位 scripts/ 以注入
   sys.path，见 I1）。

### 2.4 不变量清单（move-only 纪律，每步验收逐条对照）

| # | 不变量 | 说明 |
|---|---|---|
| I1 | sys.path 注入唯一化 | 现在 `:29 sys.path.insert(0, Path(__file__).parent)` 在门面里（parent=scripts/）。拆分后门面仍是 scripts/ 直属文件，注入**留在门面**（零变化）；common.py 自身**不重复注入**——common 只被门面/包内模块 import，此时 sys.path 已含 scripts/。若未来出现"绕过门面直接 `import export.common`"的入口，才在 common 加 parents[1] 注入（设计预留，本次不做，避免两处注入竞争） |
| I2 | 路径全部 CWD 相对 | `WEB`、`data/cache`、`runs/`、`docs/`、`decisions/`、`reports/evidence/` 逐字保留；禁 `__file__` 锚定数据路径 |
| I3 | import 副作用时序 | 现在 `import export_terminal_data` 即触发 `WEB.mkdir` + `eq.OUT = WEB`（:32-35）。拆分后这两行移入 common.py 顶部原顺序；门面第一条业务 import 即 `from export.common import ...`；runner/cli/panels 都经 common 传递该副作用——任何入口路径下时序不变 |
| I4 | 写盘口径逐行保留 | 各面板 `json.dumps` 参数**有差异**：多数 `indent=2`，部分 `default=str`（:262/:361/:460/:866/:1049…），`export_panel_changes` 独有 `allow_nan=False`（:8008），`_stamp` 注入的 snapshot_ts 保持每面板都有；全部 `read_text/write_text` 显式 `encoding="utf-8"`（轮 97 GBK 事故根治面）——move-only 保证逐字符不丢 |
| I5 | 全局单例随唯一消费者整体迁移 | `_LONG_PANEL_CACHE`(common)、`_KS_GIT_DATE_CACHE`(gitio)、`_HEAD_READER`/`_COMMITTED_FP_CACHE`(gitio)、`_EXPORT_DELTAS`/`_NEWEST_INPUT_MTIME`/`_PASS2_SKIP_UNCHANGED`(runner)——各自只有一个消费簇，随簇走，不复制、不新增转发别名 |
| I6 | 注册顺序逐行保留 | `_run_all_exporters` 的 60 处 `_safe_export` 顺序及其注释（form8k→executives、form13f→form13f_stars、politician_trades_tx→party_index、面板→data_health→api_catalog、panel_changes 最后直调）整块搬迁到 cli.py，注释一并带走；顺序错乱会破坏"派生面板读 committed 前驱"的时序，被 59-sha 对拍当场抓出（如 executives 在 form8k 前跑会 SKIP→面板缺失→集合 diff 非空） |
| I7 | ledger 只读 | 全文件无 ledger 写路径；`_read_ledger_rows`/model_card/model_inventory/headline_provenance 的行号/签名/supersede 正则逻辑逐行平移；每步验收断言 `git status` 不出现 `runs/` 下任何变化 |
| I8 | 轮 28 性能项不回退 | `_load_long_panel` 单次列裁剪缓存、`_ks_git_date_map` 单进程批量、`cat-file --batch` 单子进程、pass2 零变更跳过——语义与调用点原样保留（本轮是**纯移动**，不含任何算法改动） |

---

## 3. 迁移步骤（12 步渐进；每步 = 可独立提交 + `uv run pytest -q` 全绿 + `uv run ruff check` 干净 + 第 4 节协议 59-sha 空 diff）

每一步的机械形态：把目标函数/常量**整块剪切**到新模块 → 门面（或已建包模块）加
`from export.X import <名字>`（保持名字在原命名空间可见）→ 中间态允许门面内残留未迁代码
（绞杀者模式：门面逐月收缩，始终可运行）。每步只动一个方向，禁止"顺手改注释/改文案"。

| 步 | commit 主题 | 内容 | 验收要点 |
|---|---|---|---|
| 1 | 建包 + common.py | 建 `scripts/export/{__init__.py,common.py}`；迁 A 簇 7 函数 + `WEB`/eq 桥/`_LONG_PANEL_CACHE` + 从 G 簇提前下沉 `_dh_read`、`_strict_jsonable`（两函数当前被 model_health:1149 与多簇使用，先归位）；门面改从 common re-export（此时 `:7345` 等其余代码仍在门面） | `import export_terminal_data` 时序不变（I3）；测试 30 名可见 |
| 2 | gitio.py | 迁 `_ks_git_date_map/_ks_git_date/_KS_GIT_DATE_CACHE`（自 J）+ `_panel_fname/_HeadBlobReader/_HEAD_READER/_committed_fingerprint/_panel_fingerprint/_COMMITTED_FP_CACHE`（自 K）；门面 re-export（测试用 `_ks_git_date`、runner 内代码仍引用旧名——re-export 保证不破） | git 采集行为字节等价：`_committed_fingerprint("picks")` 前后同值 |
| 3 | runner.py | 迁 `_safe_export/_EXPORT_DELTAS/_newest_input_mtime/_PASS2_SKIP_UNCHANGED/export_panel_changes`；runner→common/gitio 单向建立；门面 re-export `_safe_export`（测试契约） | pass2 开关经 `main` 全局复位的语义不变（I5） |
| 4 | shelf.py | 迁 J 簇余量（`_KS_CATEGORIES/_KS_EVIDENCE_ARTIFACTS/_KS_META_SKIP/_ks_clean_line/_ks_title/_ks_summary/_ks_classify/_ks_evidence_artifacts/export_knowledge_shelf`）；**`:7345` 升为 shelf.py 模块顶部 import、noqa 移除**；门面 re-export `export_knowledge_shelf/_ks_classify/_ks_git_date/_ks_summary/_ks_title` 等 | knowledge_shelf.json 指纹与基线全等（git date 输入未变：迁移 commit 不触 docs/decisions） |
| 5 | panels_picks.py | B 簇 20 def 整块（含 `_read_ledger_rows/_find_climax_row`） | picks/shorts/picks_meta/metrics/... 指纹全等 |
| 6 | panels_market.py | C+D 簇 17 def（含 `_SM_*/_TICKER_SENTINELS/_alfred_latest_series/_monthly_points`） | smart_money/stakes_13g/macro_drivers/ledger_audit 指纹全等 |
| 7 | panels_model.py | E+F 簇 12+2 def + `export_headline_provenance`；`MODEL_CARD_VERSION/MODEL_INVENTORY_VERSION/_CARD_*/_inv_*/_DECILE_SCORES` 随簇 | model_card（`allow_uv_lock_drift=True` 调用点在 cli，参数不动）/model_inventory/ic_deciles/horizon_robustness/headline_provenance 指纹全等；测试 `_inv_chains/_dh_as_of` 等仍可见 |
| 8 | panels_filings.py | H 簇 10 def | form13f/form8k/form_ipo/form_d/form_def14a/def14a_persons/filing_stream/filers13f/stock_universe 指纹全等 |
| 9 | panels_health.py | data_health/api_catalog + `_dh_*` 余量 + `_DH_*/_DATA_HEALTH_MANIFEST/_API_LICENSE`；测试契约 `_DATA_HEALTH_MANIFEST/_DH_FROZEN/_dh_as_of` 经门面可见 | data_health/api_catalog 指纹全等 |
| 10 | panels_altdata.py | I 簇 11 def + `_LG_*` | ark/theme_etfs/reddit_trending/executives/party_index/lineage_graph 指纹全等 |
| 11 | cli.py + 门面纯化 | `main/_run_all_exporters/cli_entry`（argparse）迁入 cli.py；门面收缩为：docstring + 显式 re-export 表 + `__main__` 两行委托；删除门面内全部残留业务代码与 `:29` 之外的旧 import | CLI 面等价（`--help` 文案逐字）、evidence_refresh 的 `main()` 调用等价；59-sha 全量对拍（此时全部 60 处注册已在 cli.py，顺序逐行未动） |
| 12（P2 可选） | 依赖方向守卫 | `tests/test_export_pkg_dependency_direction.py`（2.2 的静态断言）；本设计文档落盘提交 | 守卫绿；pytest 全绿 |

**中间态稳定性**：步骤 1–10 期间门面同时含"残留业务代码 + re-export"，两个命名空间
指向**同一函数对象**（re-export 不复制定义），不存在新旧两份逻辑漂移的可能；
每步之后 `git grep "noqa: E402" scripts/export_terminal_data.py` 命中数应单调递减，第 4 步后为 0。

---

## 4. 等价性验收协议（每步必跑；沿用并精确化轮 28 的 sha 对拍法）

### 4.1 指纹口径（与轮 28 验证过的 `_panel_fingerprint` 语义完全一致）

每个 committed JSON 的指纹 =
`json.loads(bytes) → pop('snapshot_ts') → json.dumps(payload, sort_keys=True, ensure_ascii=False) → sha256[:12]`。

排除 `snapshot_ts` 的原因（轮 28 实测注记）：`_stamp` 每次 run 都刷新时间戳，
**全量双跑原始字节 diff 非空属设计**，等价性必须以"内容指纹"度量。
指纹文件写入 repo 外临时目录（`$TEMP`），**绝不**写进 tracked 面。

### 4.2 操作序列（Git Bash，Windows 本机=夜通道同环境：全缓存、zh-CN、离线读）

```bash
# ===== 一次性基线（在任何迁移 commit 之前，于当前 HEAD）=====
git status --short --branch                 # 必须 clean（有未提交改动先处理）
uv run python scripts/export_terminal_data.py                    # 全量导出（与夜通道同一命令）
uv run python -c "import hashlib,json,pathlib;web=pathlib.Path('web/src/data/aionis');out={};
  p_list=sorted(web.glob('*.json'));
  [out.__setitem__(p.name,(lambda pl: (pl.pop('snapshot_ts',None),
    hashlib.sha256(json.dumps(pl,sort_keys=True,ensure_ascii=False).encode('utf-8')).hexdigest()[:12])[-1])
    (json.loads(p.read_text(encoding='utf-8')))) for p in p_list];
  pathlib.Path.home().joinpath('.etd_fp_base.json').write_text(json.dumps(out,indent=1,sort_keys=True),encoding='utf-8')"
git restore web/src/data/aionis             # 丢弃本地产物；tracked 面板回到 HEAD（基线不落盘）

# ===== 每个迁移步 commit 之后 =====
uv run python scripts/export_terminal_data.py
uv run python -c "<同上脚本，写出 ~/.etd_fp_stepN.json>"
diff ~/.etd_fp_base.json ~/.etd_fp_stepN.json    # 要求：零输出（文件集合与逐文件指纹全等）
git restore web/src/data/aionis                  # 再次丢弃产物
uv run pytest -q                                 # 全绿
uv run ruff check                                # 干净
```

（上面 `-c` 内联串为可读性手工折行——执行版写成单行，或放 `$TEMP/etd_fp.py` 临时脚本；
临时脚本不入仓。）

### 4.3 口径细则与已论证的稳定性

1. **文件集合相等**：diff 是「名字→指纹」的整表比较——某面板这步被 SKIP（源缺失保留旧值）
   在两侧同样发生 → 指纹相同；一侧新写出/一侧缺失 → diff 非空 = FAIL。集合语义天然覆盖
   "多文件单导出器"（picks→picks/shorts/picks_meta）与第 60 个运行器产物 panel_changes.json。
2. **同日约束**：`panel_changes.json` 的 `as_of` = 当日、`data_health` 的 `days_since_*`
   依赖当日日期。协议要求**每步验收当日完成**（基线与该步对拍同日）；跨日则重做基线
   （代码无变化时两次基线也应互 diff 为空——这本身又是一次确定性抽查）。
3. **git 日期稳定性**：`knowledge_shelf` 的 `date`/`as_of` 来自 `_ks_git_date_map`（本地
   `git log HEAD`）。迁移 commit 只新增 `scripts/`、`tests/`、`reports/design/` 文件，
   **不触碰 `docs/*.md` 与 `decisions/*.md`** → shelf 目录面的 last-commit 日期集合不变 →
   指纹稳定。若某步确需改 docs（本设计不需要），该步验收前先单独 commit docs，再以
   commit 后 HEAD 为基线重对拍（写进 commit message 防止后人误判）。
4. **不污染 tracked 面**：每步验收以 `git restore web/src/data/aionis` 收尾；迁移 commit
   序列的 `git show --stat` 应只含 `scripts/export*/`、`tests/`、`reports/design/`。
   CI 夜通道照常提交真实面板，与本协议互不干扰（协议只在本地、当次、restore 后归零）。
5. **失败处置**：diff 非空 → 该步 commit 不允许存在（amend 修复或 revert 后重做）；
   先用 `diff` 定位首个不同面板，再比对该面板 `json.dumps(indent=2)` 逐行——99% 命中
   注册顺序（I6）或写盘口径（I4）两类根因，均可静态定位。
6. **性能不回退抽查**（随第 11 步做一次）：`time` 全量导出 wall 与迁移前基线同量级
   （容差 ±10%；轮 28 优化点 `_load_long_panel`/cat-file/批量 git date 均为纯移动，
   预期零漂移）。

---

## 5. 风险表

| # | 风险 | 症状 | 防线 | 检出途径 |
|---|---|---|---|---|
| R1 | 循环依赖复活（新模块互 import；或把 dossier/evidence_html 升为模块级 import 重建互哈希环） | ImportError / sha 不动点崩溃（round-34 原始事故形态） | 2.2 逐边单向表 + runner 反转 + cli 保持 lazy；P2 守卫测试钉 DAG；`__init__.py` 空 | 第 12 步守卫 + 每步 pytest；`:7345` noqa 计数归零审计 |
| R2 | GBK 事故复发（轮 97：zh-CN Windows 裸 I/O 回退 GBK，一夜三型崩溃） | `UnicodeDecodeError: 'gbk' codec`（面板弯引号/emoji 处） | move-only 逐字符保留 `encoding="utf-8"`；ops_local_refresh 的 `PYTHONUTF8=1` 注入不动（消费方零变化）；本协议验收本身就在 zh-CN Windows 实跑——任何回退都会让导出当场响亮崩溃而非静默错值 | 59-sha 对拍（跑不过即 FAIL）+ ruff |
| R3 | ledger / frozen 语义被触碰 | 冻结配置漂移、账本被写、OOS 面污染 | 本设计全程 display 面 move-only；I7 断言；model_card 的 `allow_uv_lock_drift=True` 调用点保持 | 每步 `git show --stat` 无 `runs/`、无 `src/aionis/`；pytest 全量 |
| R4 | import 副作用时序漂移（`WEB.mkdir`/`eq.OUT` 未在 import 时发生） | 测试收集期写盘路径不存在；eq 构建器写回旧 OUT 目录 | I3：两行原顺序置 common 顶部，门面首条 import 即 common；所有入口（facade/cli/evidence_refresh/测试）都经门面或包 → common 先于一切面板执行 | pytest 全绿 + 59-sha（写错目录会直接集合 diff 非空） |
| R5 | sys.path / __file__ 锚点漂移 | 从非仓库根运行崩溃；数据路径错位 | I1/I2：数据路径保持 CWD 相对；门面注入逻辑原样保留 | 夜通道实际是仓库根 CWD 运行——本地对拍同条件，偏差立即暴露 |
| R6 | 全局单例分裂（如 `_EXPORT_DELTAS` 出现两份） | panel_changes 漏条目 / pass2 判定失真 | I5：单例随唯一消费簇整体迁移，不建转发别名；re-export 指向同一对象 | 59-sha + `panel_changes.json` 指纹（n_tracked=60 恒定） |
| R7 | 注册顺序/时序破坏（派生面板先于前驱跑） | executives/form13f_stars/party_index 等 SKIP→面板缺失或滞旧 | I6：注册块整块搬迁注释随行 | 集合 diff 当场抓缺失面板 |
| R8 | 写盘口径漂移（丢 `default=str`/`allow_nan=False`/`indent=2` 差异） | NaT/datetime 序列化崩溃或 NaN 混入（2026-09-11 publish-site 事故形态） | I4：逐行移动，禁"顺手统一" | 59-sha 对拍（NaN/类型差异改变字节→指纹变）+ pytest 契约测试 |

---

## 6. 明确不做（Non-goals）

1. **不改任何导出内容**：payload 结构/字段/文案/方法论字符串/URL/哈希口径逐字保留（move-only）。
2. **不改 JSON schema**：59 个 committed 面板的键集与类型零变化；不新增/不删除面板文件。
3. **不触研究面**：`src/aionis/`（eval/ingest/features/extraction）零改动；43 处 lazy
   `aionis.*` import 随函数搬迁但被调方零触碰。
4. **不回退轮 28 性能项**（I8）：列裁剪缓存/cat-file --batch/批量 git date/pass2 跳过全保留；
   本设计也不做新性能优化（轮 28 已做，避免与等价性验收互相干扰）。
5. **不动消费方**：`ops_local_refresh.py`、`refresh-terminal-data.yml`、`evidence_refresh.py`、
   `export_research_dossier.py`、`export_evidence_html.py`、`ks_sources.py`、
   `export_quarto_data.py` 全部零改动。
6. **不改 ledger / frozen config / pre-registration**；不产生任何新 ledger 行
   （`config_committed` 规则不适用——无冻结配置变更）。
7. **不重命名/移动既有 tracked docs**；本设计只新增 `reports/design/` 本文档与
   （第 12 步）一个守卫测试文件。
8. 不引入新第三方依赖；不把 `scripts/export/` 发布为 `src/aionis` 子包（scripts 层保持
   sys.path 注入形态，与夜通道运行方式一致）。

---

## 7. 提交切分（Conventional Commits，一步一提交）

```
docs(design): add export-monolith split design (measurements + 12-step plan)     ← 本文档
refactor(scripts): extract export/common shared kernel (move-only, sha-equal)
refactor(scripts): extract export/gitio git collectors (batch-map + cat-file kept)
refactor(scripts): extract export/runner safe-export wrapper (pass2 semantics kept)
refactor(scripts): extract export/shelf; hoist ks_sources import to top (E402 gone)
refactor(scripts): extract export/panels_picks (B cluster, move-only)
refactor(scripts): extract export/panels_market (C+D clusters, move-only)
refactor(scripts): extract export/panels_model (E+F+headline, move-only)
refactor(scripts): extract export/panels_filings (H cluster, move-only)
refactor(scripts): extract export/panels_health (data_health/api_catalog, move-only)
refactor(scripts): extract export/panels_altdata (I cluster, move-only)
refactor(scripts): reduce export_terminal_data facade to re-exports; move cli/main
test(scripts): pin export package dependency direction (DAG guard)               ← 第 12 步（P2）
```

每条 commit message 附验收证据摘要行（59/59 fingerprints equal、pytest 全绿、ruff 0、
`git show --stat` 面）。迁移序列任一步失败 → 依第 4.3.5 处置，两次修复失败即按
WORKFLOW 升级为 BLOCKED，不带病推进。

---

## 8. 与既有轮次的衔接

- **轮 28（性能批）**：其对拍法（排除 snapshot_ts 的内容指纹）被本设计采纳为第 4 节协议；
  其四个导出性能项全部划入 I8 不回退清单；本轮拆分**不做**任何新性能改动。
- **轮 29（卫生批）**：总评第⑤条「7800 行巨石脚本（长期项）」由本设计给出闭环路径；
  拆分后 `scripts/export_terminal_data.py` 收缩到 ~80 行门面，E402/noqa 面归零。
- **round-34 环残迹**：`:7345` 的中部 import 在第 4 步合法化（shelf.py 顶部 import），
  ks_sources 的"破环单一事实源"地位不变（export_research_dossier 继续共享）。
- **轮 97 GBK 事故**：编码纪律（显式 utf-8 + PYTHONUTF8=1）列为本设计 R2 一级风险与
  move-only 红线，验收环境即 zh-CN Windows 本机。

## 9. 验收声明（本文档自身的验收）

- [x] 设计文档落盘 `reports/design/2026-12-09-export-monolith-split.md`（动工前 test -f 实测 MISSING）
- [x] 行数/def/import/常量/面板数/消费方均为 wc/grep/python 实跑数据（1.1–1.6 逐表可复现）
- [x] 函数簇聚类给出各簇行数与完整函数清单（1.4，106 def 无遗漏）
- [x] 拆分后无环论证（2.2：DAG 逐边表 + 三条论证 + 面板间零函数调用实测）
- [x] 每步等价性验收协议可操作（第 4 节含命令级序列与失败处置）
- [x] 明确不做清单 + 提交切分建议（第 6、7 节）
