# 诊断报告 — theme_etfs_fetch 六基金失败根因（Global X 上游改版）

- **日期**: 2026-12-10（夜通道失败当晚诊断；只读诊断，代码零改动）
- **现象**: theme_etfs_fetch 4/10 OK（SOXX/ICLN/ARTY/BAI = iShares 全部），6 基金 FAIL
  （AIQ/CLOU/BKCH/LIT/BOTZ/BUG = Global X 全部），错误一致
  `RuntimeError: fund page carried no holdings CSV link (renamed?)`。
  ARK 系（独立脚本 `ark_holdings_fetch`）8/8 OK，与本故障无关。

## 根因（一句话）

**Global X（Mirae Asset）于 2026-10-13→10-14 之间把官网从服务端渲染 WordPress 迁移到
Next.js on Vercel（含 Vercel Security Checkpoint 机器人防线），基金页 HTML 不再内嵌
`assets.globalxetfs.com` 的 dated holdings CSV 链接——而 `theme_etfs._resolve_file`
恰恰依赖该链接（`_GX_CSV_RE` 从页面 HTML 抽取），于是 6 个 Global X 基金每晚必失败；
iShares 四基金走稳定直链 `latest-holdings.csv`，不受影响。**

关键转折：**旧文件宿主与命名约定仍然活着**。全部 6 个基金的
`https://assets.globalxetfs.com/funds/holdings/<lowercase-ticker>_full-holdings_<YYYYMMDD>.csv`
当晚实测 HTTP 200 text/csv（含最新 2026-12-09 文件），CSV 结构与现有 `parse_globalx`
逐列兼容。修复 = 换 URL 发现策略，**不需要新解析器、不需要 server-action 逆向**。

## 证据链

### 1. 代码定位（抛出点与选择器逻辑）
- `src/aionis/ingest/theme_etfs.py:230-240` `_resolve_file`：
  - iShares → `"url"` 直链直接返回；
  - Global X → GET 基金页 `https://www.globalxetfs.com/funds/<slug>/`，
    `raise_for_status()` 后用 **正则**（非 CSS 选择器、非 API）抽取链接：
    ```python
    _GX_CSV_RE = re.compile(
        r"https://assets\.globalxetfs\.com/funds/holdings/[a-z0-9-]+_full-holdings_\d{8}\.csv")
    ```
    匹配失败 → `RuntimeError("fund page carried no holdings CSV link (renamed?)")`（第 239 行）。
  - 模块 docstring 仍写 "server-rendered WordPress"（已过时）。
- runner：`scripts/theme_etfs_fetch.py`（薄封装，`cap:10, soft:True` 由
  `scripts/ops_local_refresh.py:154` 注册进本地夜通道，失败不阻塞其余面板）。

### 2. 失败与基金族 100% 对齐
- 成功 4 = iShares（注意：ARTY/BAI 实为 iShares 直链基金，非 Global X）；
  失败 6 = Global X 全部。故障按 issuer 干净切分。

### 3. 实测页面结构变化（2026-12-10 晚，礼貌抓取共 11 请求，≥3s 间隔，无凭据）
- `requests`（生产同 UA/指纹）GET `https://www.globalxetfs.com/funds/aiq/` → **HTTP 200**，
  响应头 `Server: Vercel`、`X-Vercel-Cache: HIT`、`X-Matched-Path: /[[...slug]]`、
  `X-Nextjs-Stale-Time: 300`（Next.js App Router）。
- 页面 657KB RSC payload 中：`assets.globalxetfs.com` 链接 **0** 个、`full-holdings`
  字样 **0** 处、任何 `.csv` href **0** 个 → `_GX_CSV_RE` 必然 miss → 正是第 239 行
  RuntimeError 的 200-路径（先 `raise_for_status()` 通过）。
- 下载按钮改为 Next.js **Server Action**（payload 内 `"Download Full CSV"` +
  `"fileName":"AIQ-holdings-Dec-9-2026.csv"` + `"getCsv":"$hb5"` 惰性引用），无静态链接可抽。
- 页面仍内嵌完整持仓行（70 个 equity ticker，`As of Dec 9, 2026`）——数据活着，只是换了载体。
- **curl 指纹**访问 www 页面时被 Vercel Security Checkpoint 拦截（HTTP 429 + 21KB 挑战页），
  而 `assets.globalxetfs.com` 静态文件对 curl 直连 **200 放行**——www 域不可再当可靠 oracle。

### 4. 旧文件宿主实测（修复可行性核心证据）
全部 GET 200 `text/csv`（2026-12-10 晚）：

| URL | 结果 |
|---|---|
| `.../holdings/aiq_full-holdings_20261209.csv` | 200, 7378B；L1=基金名，L2=`Fund Holdings Data as of 12/09/2026`，表头 `% of Net Assets,Ticker,Name,SEDOL,Market Price ($),Shares Held,Market Value ($)`，97 行——`parse_globalx` 逐列兼容，零改动可解析 |
| `.../holdings/aiq_full-holdings_20261012.csv` | 200, 7473B（历史文件保留） |
| `.../{lit,botz,bug,clou,bkch}_full-holdings_20261209.csv` | 全部 200（slug=小写 ticker，6/6 验证） |

### 5. 逐晚可复现性（缓存 mtime + 提交记录）
- `data/cache/theme_etfs/`：Global X 六基金最后成功 **2026-10-13 18:29**
  （数据 as-of 2026-10-12），此后零新增；iShares 持续到 2026-12-10。
- 精确断点：**2026-10-13 18:29 全 10 OK → 2026-10-14 19:12 仅 4 iShares OK**
  （该晚 iShares 文件照常落盘、Global X 无文件）= 上游改版窗口。
- 夜通道每晚照跑（`data/ops/local_refresh_state.json`：2026-12-10 `ok_committed`，
  theme_etfs 为 soft 步骤）；`web/src/data/aionis/theme_etfs.json` 每晚提交但
  Global X `as_of` 冻结在 **2026-10-12** 两个月（iShares 12-08/09），滞后被如实披露。

## 修复方案（M 级切片，未实施）

**目标**：Global X 六基金恢复夜通道 10/10，且不再依赖被 checkpoint 防线覆盖的 www 页面。

### 改动文件与内容
1. **`src/aionis/ingest/theme_etfs.py`**（唯一代码改动面）：
   - `FUND_DEFS` Global X 六项：`"page"` 键 → `"slug"`（= 小写 ticker，已 6/6 实测）。
   - `_resolve_file` globalx 分支改为 **dated-URL 降序探测**（date-descent）：
     候选日 = ET 今天起往回最近 ≤6 个自然日（pandas-market-calendars 已在依赖中，
     可用交易日历收紧），逐个构造
     `https://assets.globalxetfs.com/funds/holdings/{slug}_full-holdings_{YYYYMMDD}.csv`，
     200 即返回；404 = 该日未发布 → 下一候选（现有 `RetryPolicy` 对 404 立即抛
     `HTTPStatusError`、对 429/5xx 重试——降序循环捕获后继续，语义正好匹配）。
   - 全部候选耗尽 → 维持诚实的 per-fund 失败（升级错误消息，含尝试日期列表）。
   - `ALLOWED_HOSTS` 零改动（assets 域已在白名单；`tests/test_url_guard.py:200-203`
     恰好已钉住该 URL 形状 `icln_full-holdings_20260101.csv`，SSRF 守卫无需动）。
   - docstring 更新：WordPress → Next.js/Vercel 迁移事实 + 新发现策略。
   - 预算声明：典型 1 GET/基金（好于旧方案 2 GET），最坏 ≤6 GET/基金 + 4 iShares。
2. **`tests/test_url_guard.py`**：`if "page" in spec` 分支改 `"slug"`（同文件既有
   dated-URL 形状断言保留）。
3. **新增（或就近扩展）hermetic 测试**：monkeypatch `_get` 的 fake transport，
   钉三例——首个候选 200 即命中；首候选 404 次候选命中；全部 404 → 升级版错误。
4. **`docs/data-intake-etf-holdings.md`**：Global X 段落改写（页面链接发现 →
   dated-URL 降序探测 + 2026-10-14 迁移事件记录）。

### 可选加固（不阻塞 M 切片）
若未来 assets 旧路径被下线（Next.js 按钮 server-action 化是信号）：fallback 到解析
www 页 RSC payload 内嵌的 `"fileName":"<TICK>-holdings-<Mon-D-YYYY>.csv"` /
`As of <date>`（已验证存在于 AIQ 页），但 www 域受 Vercel checkpoint 干扰、只作
最后手段并保持诚实失败。

### 验收标准
1. `uv run python scripts/theme_etfs_fetch.py` → `done: 10/10 funds refreshed`；
   Global X 六个缓存文件 as-of = 当前已发布交易日（当晚验证应得 2026-12-09）。
2. 行数与体量对齐历史（aiq ≈93 CSV 行/88 持仓、7.4KB 量级；六基金均非空解析）。
3. `uv run pytest -q` 全绿、`uv run ruff check` 干净；新增 hermetic 测试 3 例过。
4. 导出后 `web/src/data/aionis/theme_etfs.json` 六个 Global X `as_of` 从 2026-10-12
   推进到当前文件日期（如上游当天未发布则如实保持最近可用日）。
5. 单次运行对 globalx 两域的请求总数有界且在日志可核（≤ 6×6+4 上界）。

### 风险与边界
- 旧 assets 路径自 2026-10-14 起持续存活两个月（当晚全 6 实测 200），判定为稳定
  CDN 遗留；若下线，可选加固兜底，兜底也失效则如实 per-fund 失败（不 mock、不猜测数据）。
- display lane 铁律不受影响：无 ledger/frozen/OOS 触碰；数据仍仅进终端展示。
- 本诊断共发出 11 个 HTTP 请求（≤15 上限），全部 ≥3s 间隔、无凭据；
  仓库内除本报告外零新增文件（探针脚本与抓取物均在系统临时目录）。
