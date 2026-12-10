# Mimosa deep 审计 79 findings 逐站点交叉核验裁决表（2026-12-10）

- **扫描**: `scan-2026-12-10T11-40-20.185Z-6048142b7d39`，seal digest
  `sha256:8d1235085ce330fc11448122a9b8283f762f548819a24d279cc10182b2a70f9e`
  （本地扫描记录 `~/.mimosa/security-scans/project-96da30b2accdf53989f79420/<scan-id>/seal.json` 实读核对一致）。
- **方法**: 只读审计。逐站点读被 flag 行 ±30 行上下文 → 追 URL/path 变量来源 → 追最终发送函数 →
  对照 `src/aionis/ingest/_url_guard.py` 双道守卫（域白名单 + `getaddrinfo` 全 A/AAAA 逐 IP + 12 显式拒绝网段，
  轮 25/轮 169 建成）的接线位置。**零代码改动；runs/ledger/frozen 零触碰。**
- **被 flag 行号逐一核实**: 10 站点行号与 findings.json 完全吻合（已逐行打开确认）。

## 一、三类总账（sealed findings.json 实测分布，79 = 69 + 10）

| 桶 | 条数 | 明细 | 本轮处置 |
|---|---|---|---|
| 构建产物（压混 JS 误报） | **69** | `data/ops/gh_pages_worktree/_next/static/chunks/*.js` 66 条（含 2 条 HIGH，其余 medium）+ `archive/` quarto-site 3 条 medium | 维持轮 169 定性（minified chunk 误报），**本轮不查**；Mimosa 现工具 schema 无 exclude 参数（轮 169 实测核对） |
| 真实源码 HIGH（SSRF） | **9** | ingest 8 处 + scripts 1 处 | 见裁决表 |
| 真实源码 HIGH（路径穿越） | **1** | scripts 1 处 | 见裁决表 |

注：任务简报记「66 构建产物」；sealed 实测为 66 gh_pages_worktree + 3 archive/quarto = 69，简报表述把
quarto 3 条并入了叙述句但计数归 66，此处按 seal 实测数如实分账（66+3+10=79 ✓）。

## 二、真实源码 10 站点裁决表

守卫双道 = `assert_safe_url(url, ALLOWED_HOSTS)`：pass-1 scheme+host 白名单，pass-2 `getaddrinfo`
AF_UNSPEC 全解析地址逐 IP 过拒绝网段表（fail-closed，含空解析/DNS 失败拒绝）。

| # | 站点 | URL/path 来源定性 | 最终发送路径 | 流经守卫？ | 裁决 | 一句话证据 |
|---|---|---|---|---|---|---|
| 1 | `src/aionis/ingest/ape_wisdom.py:48` | 模块字面量 `STOCKS_URL`（host=apewisdom.io）+ `?page={int}`，零外部输入 | `_get` → `assert_safe_url`(:45) → `_POLICY.request` → `requests.get`(:48) | **是**（双道） | **guarded-假阳** | flag 行是守卫之后 `_POLICY.request` 内的 lambda，`ALLOWED_HOSTS={"apewisdom.io"}`，扫描器 wrapper 盲区 |
| 2 | `src/aionis/ingest/ark_holdings.py:51` | 8 条浏览器提取钉死的 CSV URL 字面量（assets.ark-funds.com） | `_get` → `assert_safe_url`(:48) → `_POLICY.request` → `requests.get`(:51) | **是** | **guarded-假阳** | flag 行同型：守卫(:48)先行于 `_POLICY.request`(:50-52)，`ALLOWED_HOSTS={"assets.ark-funds.com"}` |
| 3 | `src/aionis/ingest/ff5.py:202` | 模块字面量 `FF5_DAILY_ZIP_URL`（**mba.tuck.dartmouth.edu**，Ken French 数据库——简报称「FRED API」不准确，实为 Fama-French 快照 ZIP）；url 为带默认值参数，但守卫用模块级 ALLOWED_HOSTS 复检，外部改 host 即 fail-closed | `assert_safe_url`(:201) → `fetcher.request` → `requests.get`(:202) | **是** | **guarded-假阳** | flag 行正上方 :199-201 有 SSRF guard 注释+调用，`ALLOWED_HOSTS={"mba.tuck.dartmouth.edu"}` |
| 4 | `src/aionis/ingest/news_feed.py:259` | `_GDELT_DOC_URL` 字面量 + `urlencode(params)`；query/timespan 为调用方可覆盖参数但只进查询串，host 恒 api.gdeltproject.org | `assert_safe_url`(:256) → `_policy.request(operation)` → `requests.get`(:259) | **是** | **guarded-假阳** | 闭包 :259 执行前 :256 守卫已跑；复用 `news_sentiment_gdelt` 的 `ALLOWED_HOSTS={"api.gdeltproject.org"}`（:87-92 导入） |
| 5 | `src/aionis/ingest/news_sentiment_gdelt.py:235` | `_GDELT_DOC_URL` 字面量(:54) + `gdeltdoc.Filters` 查询串（日期+固定 theme/country 常量） | `assert_safe_url`(:232) → `_policy.request(operation)` → `requests.get`(:235) | **是** | **guarded-假阳** | flag 行在 `operation()` 闭包内，:232 守卫先行，`ALLOWED_HOSTS={"api.gdeltproject.org"}`(:57) |
| 6 | `src/aionis/ingest/reddit_sentiment.py:478` | `f"https://www.reddit.com/r/{name}/new.rss?limit=…"`(:501)：host 为字面量，`name` 仅插值进 path（subreddit 元组，配置常量），host 恒 www.reddit.com | `_fetch_feed` → `assert_safe_url`(:468) → `policy.request` → `requests.get`(:478) | **是** | **guarded-假阳** | :466-468 守卫注释+调用先行，`ALLOWED_HOSTS={"www.reddit.com"}`(:76) |
| 7 | `src/aionis/ingest/theme_etfs.py:165` | **本日新 dated-URL 路径实证**：`fetch_all`→`_resolve_file`(:276-282) 用 `_GX_CSV_URL` 模板字面量 + `FUND_DEFS` config slug（钉死小写 ticker）+ 时钟日期（`_gx_candidate_dates`）构造；**另有 `_GX_CSV_RE.fullmatch` 钉形 tripwire(:278)，构造 URL 偏离钉死形状即 RuntimeError**；每次探测都过 `_get` | `_resolve_file` →（tripwire :278）→ `_get` → `assert_safe_url`(:162，每 probe 一次) → `_POLICY.request` → `requests.get`(:165) | **是 + tripwire 双保险** | **guarded-假阳** | 「动态 URL」=固定 host+config slug+日期算术，零外部输入；守卫按 probe 逐次复跑，简报的理论假阳获实证 |
| 8 | `src/aionis/ingest/universe.py:81` | 本模块两股流：`_HANSHOF_URL`(:39)/`_PB_TARBALL`(:43) 字面量；`_policy_get` 为 ~18 模块共享汇合点 | 各调用点 `assert_safe_url`(:166/:196) 先行 → `_policy_get` → `requests.get`(:81) | **是**（调用点接线，非汇合点内） | **guarded-假阳**（就本模块数据流） | :53-60 注释明示设计决策：守卫故意不进 `_policy_get`（避免改 ~15 共享消费者语义），接线在本模块两个 fetch 调用点；flag 行是裸发送出口本身，扫描器看不到上游调用点守卫 |
| 9 | `scripts/health_check.py:50` | `DATA_SOURCES` 模块字面量三元组(:138-145)：data.sec.gov / api.stlouisfed.org / github.com；唯一调用点 :170 `probe_http(*s)`；argparse 仅控 `--only`，零外部输入进 URL | `probe_http` → `requests.get`(:50) **直连，无守卫** | **否** | **真漏网-形式类（低危，维持候选并建议接线）** | scripts/ 不导入 `_url_guard`，:50 为裸 `requests.get`——形式上绕过守卫；但 URL 全静态字面量、无任何用户输入路径、脚本为运维探活（cron），可利用前提=先篡改代码 |
| 10 | `scripts/track_b_mounts_run.py:176` | `path` = 模块常量 `MOUNT_METRICS_OUTPUT = Path("site/mount_metrics.json")`(:30)；唯一调用 `main()` :238 传常量；零 argparse/拼接/`..` 成分 | `save_metrics` → `open(path,"w")`(:176) | n/a（非网络面） | **假阳（可关闭）** | 纯静态常量路径直写，数据流全程无污点源；扫描器污点分析未解析到常量定义即报穿越 |

### 裁决汇总

- **guarded-假阳：8/10**（#1-#8，全部流经轮 25 建成的 `_url_guard` 双道）。
- **真漏网-形式类（低危）：1/10**（#9 health_check.py:50——未接线守卫的裸 `requests.get`）。
- **假阳（非 SSRF 面）：1/10**（#10 track_b_mounts_run.py:176——常量路径，无穿越可能）。

## 三、与轮 169 对账（遗留 2 项处置）

轮 169（=iterate 轮 25，2026-11-17，见 `reports/audits/2026-11-17-iterate-round-25.md`、
`state/handoff.md` 轮 169 条目）将 2 项列为「mission 未点名不扩范围」的后续候选：

| 遗留项 | 本轮实证 | 处置 |
|---|---|---|
| `scripts/health_check.py:50`（SSRF） | 确认无守卫直连 `requests.get`；同型姊妹站点 `probe_tiingo`(:72)/`probe_alpaca`(:95) 同为字面量直连 | **维持「后续候选」定性**（真漏网-形式类/低危），并升级为已具接线切片的低优先级项（见修复建议 1） |
| `scripts/track_b_mounts_run.py:176`（路径穿越） | 实证 path 为模块常量、唯一调用点传常量、零污点 | **候选定性撤销 → 假阳-可关闭**（无需任何改动） |

## 四、本轮新发现（未被扫描器点名，如实记录）

1. **`src/aionis/ingest/universe_ext.py:68` 未接线守卫**：`fetch_wiki_changes_html` 经共享
   `_policy_get` 取 `WIKI_URL`（en.wikipedia.org，模块字面量），全库 `assert_safe_url` 接线清单
   （实测恰 9 行 8 文件 + `clients/aionis-data` 孪生）不含此路径；且 `en.wikipedia.org` 不在
   `universe.ALLOWED_HOSTS` 内，`_url_guard.py` 文档串第 9-11 行声称 universe 接线「also serves
   universe_ext's Wikipedia fetch」与代码不符（文档过期/过度声明）。风险低（钉死字面量），建议
   随 health_check 切片一并补 1 行接线或修正文档串。
2. **简报事实修正**：ff5.py:202 的请求目标是 Ken French FF5 日频 ZIP
   （mba.tuck.dartmouth.edu），非 FRED API（FRED 走 `macro_dff`/`events` 等，不在本轮 flag 面）。

## 五、修复建议（接线切片，**本轮不实施**）

1. **scripts/health_check.py（低优先级，~6 行）**：`from aionis.ingest._url_guard import
   assert_safe_url`；定义
   `ALLOWED_HOSTS = frozenset({"data.sec.gov","api.stlouisfed.org","github.com","api.tiingo.com","data.alpaca.markets"})`；
   在 `probe_http`(:49)、`probe_tiingo`(:71)、`probe_alpaca`(:93) 三处 `requests.get` 前各加一行
   `assert_safe_url(<url>, ALLOWED_HOSTS)`。三个 probe 的 URL 均为字面量，语义零变化。
2. **scripts/track_b_mounts_run.py:176**：无需改动（假阳关闭即可）；如需向扫描器明示，可在
   `save_metrics` docstring 注明 path 仅接受模块常量。
3. **src/aionis/ingest/universe_ext.py:68（随切片 1 顺带）**：`fetch_wiki_changes_html` 内
   `_policy_get` 前加 `assert_safe_url(WIKI_URL, frozenset({"en.wikipedia.org"}))`；同时修正
   `_url_guard.py` 文档串对 universe_ext 的表述（或在 universe_ext 注明接线归属）。
4. **工具面（不属代码）**：对构建产物误报面（69 条）延续轮 169 建议——向 Mimosa 反映
   exclude/路径过滤诉求，或入库前以本报告口径做对账。

## 六、红线遵守声明

本轮零代码改动（唯一新文件=本报告）；`runs/ledger.jsonl`、frozen 配置、`data/`、凭据零触碰；
未启动 workflow；扫描 seal 与 findings 仅只读核对。
