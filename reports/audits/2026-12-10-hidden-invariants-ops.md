# 隐藏底线挖掘——ops/训练面（2026-12-10）

- **范围**：`scripts/ops_local_refresh.py` 夜通道 + `scripts/export/` 包与门面 +
  `web/src/data/aionis` 消费链 + `src/aionis/ingest/_url_guard.py`/`http_policy.py`
  礼貌与 SSRF 双层 + `scripts/replay_blackbox.py` / `t1_advance.py` /
  `monthly_review.py` 训练外环 + `reports/exploratory/replay/` 断点/冻结件体系 +
  AGENTS.md「Live prices DISPLAY ONLY」红线。
- **方法**：只读分析 + grep/git/测试文本核对；**零代码改动、零网络请求实发、
  runs/ledger.jsonl 零触碰**（全程 `git status` 干净，仅存量 untracked
  `scripts/ops_local_refresh_hidden.vbs` 非本批产物）。
- **产出**：23 条隐藏不变量，逐条给「陈述/隐匿处/证明或反例/裁决三选一」。

## 〇、背景：已明说规则（本轮挖掘的对照基线）

| 来源 | 明文规则 |
|---|---|
| AGENTS.md | 「Live prices via workers/prices 是 DISPLAY ONLY；研究面（features/eval/ingest/extraction）引入 live/current 价格=泄漏」；politeness ≥2s+指数退避，**枚举域=SEC/EDGAR/FRED/Tiingo/Alpaca/PRAW**；模型 API（GLM/SiliconFlow/ModelScope）**明文豁免** 2s host 规则 |
| ops_local_refresh.py 模块 docstring | DISPLAY-ONLY lane：无 frozen config、无 ledger commit；提交面仅 `web/src/data/aionis` + `reports/evidence`；ledger 仅弃 display-only `data_ingest` 追加；「3 failures per evening self-lock」 |
| replay_blackbox.py 模块 docstring | 四铁律：①bounded context ②零 ledger/研究面写 ③掩蔽结构化+档案化 ④配置先冻结后观察（record-once）；LLM 回复不可位重现=archive-only |
| t1_advance.py 模块 docstring | 已齐月不重答（断点语义非重跑到通过）；幂等 no-op；引擎失败=窗口耗尽即停 |
| data_health methodology 字段 | frozen 类面板「daily lane deliberately does NOT advance——推进即 rerun-to-significance」；as_of 读面板自身字段「never fabricated」 |

---

## 一、显示/研究双向隔离（INV-01~03）

### INV-01 【正向隔离】src/aionis 研究面对 web/src/data 显示载荷零读取
- **隐匿处**：AGENTS.md 只明说「live prices→OOS」单向；「显示面板 JSON→研究面」这
  条反向路径（例如研究脚本偷偷把已导出的 panel 当数据源）从未成文。
- **完备路径枚举（grep 实证）**：
  1. `src/aionis/` 全树引用 `web/src/data` 的命中=**仅 1 处且为注释**
     （`src/aionis/ingest/form13f.py:71`——「mirrored in web/src/data/aionis/
     index.ts Form13fChange.direction」文档串）。零代码读取。
  2. worker 端点 `aionis-prices.workers.dev` 在 `src/` 零命中；唯一出现=
     `scripts/export/panels_health.py:707`（api_catalog 的 live_prices 展示条目，
     方向=显示面公告 worker 存在，非调用）。
  3. `data/cache/display_panel.parquet`（** prices-through-TODAY 的实时面板**）
     消费者全集=export 包三处（panels_market:770 / panels_picks:717,910，均为
     daily 类显示导出）+ `scripts/llm_memory_probe.py`（LLM 记忆探针，非研究管
     线）。研究 runner（phase_* / track_* / res_*）零读取。
  4. `scripts/probe_provider_cutoff.py:73` 读 `web/src/data/aionis/form8k.json`
     ——见 INV-03（认可例外）。
  5. 反方向（显示→研究代码 import）：`scripts/export/panels_picks.py:897`
     `from aionis.eval.theme_signals import ...`——显示导出复用研究面**纯函数**，
     方向合法（显示可派生自研究代码）。
- **裁决：真底线已证**。附结构性注记：该底线**无机械守卫**——没有任何测试钉
  「src/aionis 不得 import/读取显示载荷」；今日为真靠的是无代码路径这一事实，
  未来一个 `pd.read_parquet("web/src/data/...")` 不会被任何门禁拦截。建议修复
  切片：一条静态守卫测试（扫描 src/aionis 对 `web/src` 与 `workers.dev` 的引
  用，零命中为绿）。

### INV-02 【frozen 类面板输入纯度】frozen 数据健康类面板绝不消费每日刷新输入
- **隐匿处**：`_DATA_HEALTH_MANIFEST` 的 frozen/daily/cadence 分类是**手工表**
  （`scripts/export/panels_health.py:28-104`）；「frozen 不推进」的真正机制=每
  个 frozen 导出器只读冻结研究产物。哪个导出器读哪个面板，没有任何交叉核对。
- **证明（逐源对齐）**：
  - frozen 类的 ic_deciles / stock_universe / model_card 等 → `_load_long_panel
    ("data/cache/track_b_panel.parquet")`（panels_model.py:871-872、
    panels_filings.py:51、panels_picks.py:49）=**冻结研究面板**（止于
    2026-06-30 切点），且列裁剪只取 `forward_return_h` 冻结列
    （common.py:54「READ-side only: no panel file is ever written here」）。
  - daily 类的 themes / theme_signals / market_context → 优先
    `display_panel.parquet`（prices through TODAY），缺才回退冻结面板
    （panels_market.py:767-771 等三处，回退方向=更陈旧而非更鲜活，安全方向）。
  - 显示写侧零 `to_parquet`（export 包全 grep 唯一 `.write(`=gitio 子进程 stdin）
    ——显示链永不回写研究面板。
- **裁决：真底线已证**（约定级：分类表↔输入源的对应靠 review 纪律，无机械钉；
  但当前逐一对齐成立）。

### INV-03 【认可例外】probe_provider_cutoff 读显示面板作 LLM 探针事件源
- **陈述**：`probe_provider_cutoff.py:245-258` 从 `web/src/data/aionis/
  form8k.json` 取最近 3 条 8-K 构造 dated-event 探针。
- **为何无害**：探针是「供应商知识截点测量」运维面，输出只进 runs/ 与 reports/
  的 provider_vintage 面板；不产生任何研究特征/评分；模块 docstring 明文声明
  该数据源选择与「EMPIRICAL probe——never recorded as vendor-declared cutoff」。
- **裁决：表面底线**（可违但无害：例外被文档钉死且消费面封闭）。

---

## 二、fail-open 保留的真实性与陈旧可观测性（INV-04~06）

### INV-04 【陈旧但真实】保留面板永不捏造，且保留值不会与新鲜值混淆
- **机制证明**（三重防线）：
  1. `_safe_export` 只吞 `FileNotFoundError`（runner.py:103）——解析 bug、字段
     漂移等真实缺陷一律传播→export_terminal_data 是 lane 硬步（soft: False）
     →RuntimeError→**无 commit**。
  2. SKIP 路径完全不触碰已提交 JSON——保留文件字节=上次真实导出，自带旧
     `snapshot_ts`/`as_of`，`_stamp` 只在真实重写时刷新（common.py:23-32）。
     data_health 的 `exported_at` 读面板自身 `snapshot_ts`（panels_health.py:
     401-410）→陈旧保留面板自动显示旧导出日，永不冒充新鲜。
  3. 半截写（torn write）→`strict_json_scan`（ops_local_refresh.py:227-245，
     `parse_constant` 拒 NaN/Infinity）在 gate 步硬失败→无 commit。CI 后备通道
     有同等严格扫描（refresh-terminal-data.yml:347-350）。
- **严格性边界**：`strict_json_scan` 只扫 `web/src/data/aionis/*.json` 不扫
  `reports/evidence/`——范围**一致**而非缺口：浏览器构建只消费 web/src/data；
  reports/evidence 是 repo/人读工件，Python json 宽容解析即可，且另有 shelf/
  evidence-matrix 契约测试覆盖（GATE_TEST_2/3 + GATE_TESTS_EV）。
- **裁决：真底线已证**。

### INV-05 【陈旧可观测性】显示数据陈旧必然被某层机器监控捕获 —— **被实证破过，至今未修**
- **隐匿处**：INV-04 只保证「真实」，不保证「被看见」。监控链每层的覆盖缺口：
  1. **步骤层**：fetch 脚本退出码不编码数据失败。`scripts/theme_etfs_fetch.py`
     main() 无任何 sys.exit/raise——0/10 基金全失败照样 exit 0。全仓 census：
     exit=0 无条件的同类还有 cot_fetch / ark_holdings_fetch / ape_wisdom_fetch /
     market_prices_fetch / stakes13g_fetch / form13f_fetch / form13f_dir_fetch
     （news_feed/bts_tsi/korea_proxy 三家有诚实的 exit 1）。
  2. **lane 层**：`persistent_soft_fails` 警报只数**非零退出**的软失败
     （ops_local_refresh.py:984-1015 扫描 run.log 的 SUMMARY soft_fails）——
     exit 0 的数据级失败永远不进名单。
  3. **面板层**：陈旧真相只落在 `data_health.json` 的 as_of/exported_at +
     `source_health.days_since_latest`——但 days_since **只算 3 个源**
     （smart_money/stakes_13g/cot，panels_health.py:348-383）；全仓消费者 grep
     =web 渲染 + 测试断言 ≥0，**无任何机器警报消费陈旧度**。
  4. **站点层**：doctor L7 只比「站点 vs 仓库 snapshot_ts 滞后」——repo 内面板
     全体陈旧时 L7 依然 PASS（部署正常=层 7 绿）。
- **实证反例（已发生）**：theme_etfs 连败 2 个月（2026-10-13/14 Global X
  WordPress→Vercel 迁移，dated-URL 探测断裂）——每晚步骤 OK（exit 0）、每晚安
  睡、data_health 静默记录旧 as_of，直到 12-10 人工发现。步骤级 OK 设计掩盖数
  据级失败，与现行 state 记载一致（current.md 轮 179）。
- **是否已被堵住**：**只堵了根因**（fetcher 的 dated-URL 降序探测修复，10/10
  恢复）；**监控完备性缺口原样存在**——同类故障（任何上游静默迁移）复发时将
  再次静默 2 个月+。且 12-10 修复当日该步仍会 exit 0。
- **严重度**：高（对显示面）/不触研究面（显示-only 数据，无泄漏后果）。
- **修复切片**（S）：①7 家 exit-0 fetcher 补「total/全体失败→exit 1」（与
  news_feed 家对齐）；或②lane 增加一步「daily 类面板 as_of 距今天数阈值扫描」
  （读已提交 data_health，零网络）。
- **裁决：真底线被破（需修）**。

### INV-06 【as_of 提取覆盖】manifest 新面板的 as_of 必须有对应提取分支
- **隐匿处**：`_dh_as_of`（panels_health.py:185-322）是 60+ 键的手工 if 分支表；
  新面板进 `_DATA_HEALTH_MANIFEST` 而忘写 `_dh_as_of` 分支 → as_of=null **静默**
  →该面板陈旧度天然不可见（落回 INV-05 的缺口）。
- **现有守卫**：`tests/test_data_health_coverage_contract.py` 钉「三表同步」
  （生产者 manifest ↔ web barrel ↔ EXPECTED_PANELS，含
  test_no_unregistered_consumed_json），但**不钉 as_of 分支覆盖**（null 是合法
  值；frozen 类面板 null=设计态）。
- **裁决：表面底线**（当前无实例；daily 类面板若 null 即是未来 theme_etfs 同
  类事故的预埋——建议对 daily/cadence 类加「as_of 不得为 null」的契约钉）。

---

## 三、礼貌与 SSRF 双层（INV-07~09）——本轮最重实证任务

### INV-07 【politeness 全网封闭】每条出站数据请求必经 ≥2s host 间隔——第 5 处裸调用**未找到**
- **全仓 census（grep，非实发请求）**：`requests.get/post/Session`、
  `urlopen`/`urllib.request`、`httpx`、`http.client`、pandas URL-readers 在
  src/ + scripts/ + dashboard/ 的命中文件全集=11 个；逐一核对守卫接线：
  | 调用点 | politeness | SSRF |
  |---|---|---|
  | ape_wisdom.py / ark_holdings.py / theme_etfs.py | 自有 `_POLICY`(HttpRequestPolicy→HostSpacingPolicy min 2.0) | `assert_safe_url` 每调用点 |
  | news_feed.py + news_sentiment_gdelt.py | 共享 GDELT `_policy`（min_interval=15s） | `assert_safe_url` |
  | universe.py | `_HTTP_POLICY` 进程级单例（`_policy_get` 共享汇合点，:52/:84） | 调用点接线（ALLOWED_HOSTS :61） |
  | universe_ext.py | 经 `_policy_get` | `assert_safe_url` :76（**本轮确认已修**） |
  | reddit_sentiment.py | `_HOST_SPACING_POLICY = universe._HTTP_POLICY.spacing`（:72，显式共享单例） | `assert_safe_url` |
  | ff5.py | policy 注入（缺省新实例） | `assert_safe_url` |
  | eval/ff5_residual.py:290 | `universe._policy_get`（round-56 从 off-policy 修正的先例） | 无（见 INV-09 口径） |
  | health_check.py | `_gap()` ≥2s + 指数退避（三探针 `assert_safe_url` **已修**：:63/:86/:110） | 已修 |
  | baostock 族（ashare_price/regime_meso/build_ticker_metadata） | 显式 `pause=2.0` / `time.sleep(2.0)` | n/a（SDK 非 HTTP） |
  | PRAW 升级路径 | 复用 universe spacing（`_spacing_requestor_class`，reddit_sentiment.py:206） | n/a |
- **第 5 处答案**：**不存在第 5 处裸 provider 调用**。两处非典型面均不构成违例：
  - `scripts/probe_provider_cutoff.py`：model API（AGENTS.md 明文豁免 2s 规则；
    1.5s 节奏+429 退避）；不走 `_url_guard` 但自带 inline `_guard`（https-only
    +钉定 vendor host+getaddrinfo is_global 校验+198.18/15 fake-IP 代理豁免，
    :51-62）——**守卫孪生**而非绕过（见下注记）。
  - `scripts/ops_local_refresh.py` 的 curl（:1094，自部署 Pages 站点健康探针）
    与 gh CLI（verify_own_commit_ci/triage/doctor）——politeness 枚举域
    （SEC/EDGAR/FRED/Tiingo/Alpaca/PRAW）不覆盖自有基础设施；低频、单发、
    bounded（15-20s timeout）。对照：health_check 对 gh api 仍施加 `_gap()`
    （:133）——不一致但无害。
- **结构性注记 A（实例分裂）**：HostSpacingPolicy **不是**进程单例——5 个模块
  各持实例。不变量实际由「**host 互斥**」承重：ape(apewisdom.io)/ark
  (assets.ark-funds.com)/theme(ishares+globalxetfs)/gdelt(api.gdeltproject.org
  两模块**共享**同一实例)/universe 汇合点（githubusercontent 等）——当前无任何
  同 host 双实例碰撞（逐一核对）。这是靠运气而非机制的隔离；未来两个模块命中
  同一 host 时 2s 间隔将失守。建议：HostSpacingPolicy 收敛为显式共享注册表。
- **结构性注记 B（孪生守卫漂移）**：probe_provider_cutoff 的 inline `_guard`
  deny 判据（`is_global`+198.18/15）与 `_url_guard` 的 12 网段显式表**不等价**
  （实证覆盖面近似但非逐条）。两套实现无一致性测试。低危（host 钉死+请求目标
  非用户输入）。
- **裁决：真底线已证**（第 5 处未找到；两条结构性注记留档）。

### INV-08 【枚举外网络面】gh/curl 子进程不经礼貌层
- **陈述**：如上——ops lane 的 gh api 探针与 curl 自站探针无间隔约束。
- **为何无害**：每触发至多 ~15 次调用、单发+45s sleep 循环自有节奏、目标是
  GitHub API/自部署站（非枚举内数据源）；health_check 侧（唯一对 gh 有节奏要
  求处）已自觉施加 `_gap`。
- **裁决：表面底线**（枚举外自有 infra，速率自限）。

### INV-09 【新 fetcher 接线惯例】每个新网络调用点必须接线双层守卫
- **历史**：该底线**已被破 4 次**（health_check 三探针 + universe_ext:68；另有
  ff5_residual round-56 off-policy 修正为同类先例）——本轮确认四处均已接线。
- **当前态**：census 完毕零残项（见 INV-07）。但「防第 5 处」的机制仍缺：
  `_url_guard.assert_scheme_host_allowed` 的离线测试缝只钉**已接线**fetcher 的
  URL 常量通过 allowlist close；没有任何守卫强制「新出现的 requests 调用点必
  须有 guard/policy 引用」（本轮 Inv-07 的 census 方法本身即可固化为一条静态
  测试：grep `requests.(get|post)` 命中文件必须同时命中守卫符号——排除测试/
  worker）。
- **裁决：真底线已证**（当前态）；历史 4 次破+防回潮缺口留档，修复切片=把本
  轮 census 写成静态守卫测试。

---

## 四、夜通道提交链（INV-10~12）

### INV-10 【契约门先于提交】进 web 的数据必过 validity+contract 门
- **机制**：STEPS 中 gate 步（`strict_json_scan` + 5 个契约测试文件、硬步）位
  于所有 export 之后、`commit_and_push` 之前；gate 抛错→HARD-FAIL→无 commit。
- **反例构造（坏数据溜进 commit 的可能路径）逐一封堵验证**：
  - 半截 JSON（进程中断 torn write）→ strict scan 拒 → 封堵 ✓
  - bare NaN → strict scan（`parse_constant`）+ web 契约测试双拦 → 封堵 ✓
  - 结构漂移（缺字段/错型）→ test_web_terminal_data 86 用例 → 封堵 ✓
  - 面板覆盖漂移 → data_health coverage contract → 封堵 ✓
  - **语义错误数据**（parser 把 A 列读成 B 列、上游污染但形状完好）→ **不可封
    堵**（契约门=形状/覆盖/来源门，非语义门）；panel_changes 的 `n_changed`
    只记录不阻断=设计（它是给人看的 diff 注册表）。此边界应视为明示而非隐匿。
- **裁决：真底线已证**（结构层；语义层固有不可守且已被设计声明覆盖）。

### INV-11 【ledger 原子性】lane 永不 commit ledger、弃行仅限 display 签名
- **机制**：`commit_and_push` 只 `git add` 两个白名单路径；`tidy_ledger` 的弃行
  判据要求**全部**新增行逐一通过 `event=data_ingest ∧ dataset∈{reddit_sentiment,
  news_feed}` 且逐行 JSON 可解析——任何一行不匹配（含撕裂行 ValueError）→整批
  判 foreign，留脏不弃。
- **反例构造**：并发研究会话 append 一条 reddit_sentiment data_ingest 行且未及
  提交→lane `git restore` 会把它一并弃掉。后果=研究侧丢失一条 provenance 行。
  **但**：这两个 dataset 是 forward-only 无 PIT 历史的显示采集（无研究消费路
  径，grep 证实研究面零读取 reddit/news_feed 缓存），且 CI 临时 runner 语义本
  就是隐式弃行——边界成立。
- **裁决：真底线已证**（附边界注记：弃行按签名不按作者，若未来任一 dataset 升
  格研究输入，此 discard 政策必须先行修订）。

### INV-12 【attempts self-lock】「每晚 3 次失败自锁」的 crash 豁免
- **隐匿处**：docstring 称「3 failures per evening self-lock」，但
  `guard_decision` 对 stale `running` marker（≥90min）无条件返回 RUN
  （ops_local_refresh.py:292-298+317-318），**不查 attempts**。进程被 kill -9/
  断电留下 running marker 的硬崩溃循环可整晚每 20min 重试，永不触发 attempt-cap。
- **这是有意行为**：`tests/test_ops_local_refresh.py:51-58` 明钉 stale-running
  →RUN（liveness 优先）。后果=资源/唤醒消耗，无正确性后果（每次重跑仍过全套
  gate 才 commit）。
- **裁决：表面底线**（有意豁免；建议把 docstring「3 failures per evening
  self-lock」改为「3 *failed-attempt* self-lock（crash 级 running 豁免）」一
  行勘误）。

---

## 五、指纹协议健全性（INV-13~14）

### INV-13 【59-sha 等价=内容等价（模豁免集）】豁免集完备性靠程序细则而非机制
- **机制现状**：`_committed_fingerprint`/`_panel_fingerprint`（gitio.py:155-208）
  均为「canonical 重序列化 + `pop("snapshot_ts")`」——豁免集={snapshot_ts} 且
  **双写于两函数**；`as_of` 保留在哈希内（=新鲜度信号，属内容）。
- **不完备实证（已发生）**：round-30 wave-2 受控对拍——跨 UTC 日界令
  data_health/panel_changes 的 UTC 派生 `as_of` 位移，4/59 面板假 diff
  （57/59）；协议精化三条入档（reports/audits/2026-12-10-iterate-round-30.md
  §三：as_of 派生族分层表+「基线与对拍之间不得落 commit」细则+UTC 日界陷阱）。
- **守卫性质**：全部是**程序性**（分层表+操作纪律），非机械断言。两个方向的
  推演：
  - *新 volatile 字段出现*（如未来导出器多盖一个 `generated_at`）→ 指纹 diff
    假红（响亮、安全方向：停工排查而非静默错判）；工程师若以「把它加进 pop
    集」消红，风险=该字段若同时承载内容则真实变更被豁免——**pop 集双写漂移**
    （两函数各改一处、另一处遗漏）目前无测试钉（grep tests：无
    fingerprint/gitio 一致性断言）。
- **裁决：表面底线**（故障方向为假红噪音而非假绿；真风险点=pop 集双写漂移，
  修复切片=一条「两函数对同一构造样本返回同 sha」的钉）。

### INV-14 【pass-2 模式一致性】_PASS2_SKIP_UNCHANGED 的设置-复位闭环
- `cli.main` 设置、`finally` 复位 + `_HEAD_READER.close()`（cli.py:79-89）——
  防 import 复用进程残留全局态。实证：夜通道两遍 export 均**不带** --pass2
  （STEPS 两条 export argv 无参）→ pass-2 逻辑在 lane 上今日恒 false（保留给
  手动/未来）。不变量暂不承载真实流量。
- **裁决：表面底线**（当前为休眠路径；闭环正确，休眠即安全）。

---

## 六、replay/训练外环（INV-15~20）

### INV-15 【掩蔽三键逐月互异】rows_used/snapshot_sha256/prompt_sha256
- **断言位置盘点**（任务核心问句：「断言在引擎还是只在测试？」）：
  - **引擎**：逐月记录三键存在（replay_blackbox.py:686-689）+ `assert_masking`
    每月强断言（:263-276，exit 7）——但**无任何跨月互异 pairwise 断言**。
  - **测试**：test_replay_blackbox.py:353 钉 `rows_used == 该月序列索引`（互异
    的构造代理）、:354 钉 snapshot 非空；**无 prompt_sha256 互异钉**。轮 170
    「掩蔽三键」CHECK=一次性人工独立核验，非可重跑钉。
- **构造证明（互异为何仍成立）**：`truncated_context` 的 months 集合对任意
  t₁≠t₂ 互异（严格 m<t 过滤 ⇒ 不同 prior 集）⇒ context JSON 字节互异 ⇒
  snapshot_sha256 互异；prompt 模板含 `@MONTH@`+context 块 ⇒ prompt_sha256 互
  异；rows_used 严格单调增。三键互异是**掩蔽正确性的定理**，非独立假设。
- **裁决：真底线已证**（构造级定理；建议补一条跨月互异测试把定理变钉）。

### INV-16 【掩蔽结构性】context 行恒 < t
- 引擎内双保险：`truncated_context` 过滤（:247）+ `assert_masking` 每月复验
  （:663），violation→EXIT_MASKING；双向测试 :88-101（含边界月/首月空窗）。
  档案面=月记录内嵌 `prompt` 全文+snapshot_sha256 → 事后可审计（「not
  assumed, auditable」成立）。
- **裁决：真底线已证**（机制级，本轮未见缺口）。

### INV-17 【forward-only Platt】参数只前向应用、历史零回填
- **机制证明（无回写路径）**：引擎对历史记录的全部写=新 `runs/<run_ts>-t1/`
  目录内 append（`_write_jsonl_header` 只在**新建** run_dir 上写 header）；全
  仓无任何函数接受旧 run_dir 为写目标。mapping 仅当 `--params` 显式传入时应用
  （:853-881），`a>0` CLI+引擎双层校验（:637/:874），`p_pre_mapping` 字段并记，
  manifest 记 `forward_only: true`。epoch-1 已落盘记录物理不可触（tracked 文
  件，git 历史可见篡改）。对比臂（--provider）结构拒绝 mapping 与 lessons
  （:887-897，arm identity 红线）。
- **注记**：`tuning-log.md` append-only/隐式试验计数=**纯程序纪律**（md 文件无
  机械守卫）；12-10 勘误实践（原行零回改+文末追认行）显示纪律运行中，但这是
  文化而非机制。
- **裁决：真底线已证**（回填无路径；tuning-log 部分为程序级）。

### INV-18 【freeze record-once】配置先冻结后观察
- `freeze()` 对已存在 config-frozen.json 硬拒（EXIT 8，:538-556）+SHA256
  sidecar；y 源变更/窗口变更=新 freeze（config 内嵌 note+default 指向冻结
  parquet 的 sha256_at_freeze）；t1_advance 的 plan↔config 逐月相等校验
  （INV-20）防「拿新 freeze 跑旧计划」错位。
- **裁决：真底线已证**（机制级）。

### INV-19 【已答月永不重答——主路径】presence-cursor 幂等
- **机制**：`scan_progress` 全量扫描 advance 根（双布局兼容：`<root>/runs/
  <ts>-t1` + 旧式 `<root>/<ts>-t1`）计数每目录非 header 月记录 → `next_pending`
  =计划中无记录月 → 已齐月跳过、计划全齐=no-op exit 0。header-only 断点目录
  不计数（诚实留痕）；引擎失败立即停（exit 2，「不重跑到通过」）。轮 25 初版
  只扫根层→已答月会被重答——**已实证抓过一次**，修复=嵌套布局回归钉
  （test_t1_advance.py:106-114）+双布局兼容（:126-136）。
- **同月重答会发生什么（构造）**：a) 并发双进程（schtasks+手动）→各自新
  run_ts 目录→同月双答=「duplicate-success（listed, not deduped）」诚实披露面
  （:230-233），聚合取 latest dir 仍良定义；b) jsonl 某月行损坏→该月计 pending
  →重答补录（档案多一条，无静默丢失）。两者均不产生**错误**数据，只产生冗余。
- **裁决：真底线已证**。

### INV-19b 【run_ts 目录唯一性】同秒碰撞可毁已答月档案 —— **可构造反例，未堵**
- **反例（操作序列）**：两个 t1_advance 进程（schtasks 30min 节奏+人工补跑并
  发）各自的 `_invoke_engine` 在**同一 UTC 秒**启动两个单月引擎实例（月份
  M₁≠M₂）→ `run_ts = now(UTC).strftime("%Y%m%d-%H%M%S")` 相同（replay_blackbox
  .py:843）→ 两个实例写**同一** `runs/<ts>-t1/month-records.jsonl` → 后到者的
  `_write_jsonl_header`（:577-582，`write_text` 整文件覆写）**销毁**先到者的月
  记录 → M₁ 从 cursor 中消失 → 下一轮被重答（原 LLM 回复永久丢失——档案不可
  再生）。
- **概率评估**：单进程内 sequential+`--spacing-s 8` 默认使碰撞不可能；仅并发双
  进程且两引擎启动落在同一秒才触发——罕见但可构造，且 `run_dir` 唯一性在引擎
  内**无断言**（不检查目录已存在非空即写 header）。
- **后果**：月记录档案静默损失（exploratory 面，不触 ledger/研究面；聚合可由
  重答补齐，但「archive-only, no recompute」的诚实承诺被打破）。
- **修复切片**（XS）：`_write_jsonl_header` 前若 run_dir 已存在且非空 →
  EXIT_USAGE/换 `--out` 子目录；或 run_ts 带毫秒+进程 pid。
- **裁决：真底线被破（需修，低概率中影响）**。

### INV-20 【plan↔config 绑定】错窗续跑防线的机制化
- `check_plan_against_config`（t1_advance.py:105-119）：计划月列表必须逐月等于
  冻结 config 训练窗，不等→EXIT 4。挡住「换了新 freeze/改了窗口后拿旧计划续
  跑」的错位（这正是重答/漏答的系统源头）。测试钉 :59。
- **裁决：真底线已证**（机制级）。

---

## 七、其余（INV-21~22）

### INV-21 【数据快照审计 tripwire】no-revision 合同的可检验化
- `scripts/data_snapshot_audit.py`（lane 步骤「data snapshot audit」，soft）：
  对 tracked 研究历史缓存记录 行数/max 日期/全文件 sha256/**历史前缀 sha256**
  基线；audit 模式分类漂移（上游静默改史→红）。lane 中 soft=True（报警不阻断
  ——研究面完整性属人工裁决域，显示 lane 无权拦）。
- **裁决：真底线已证**（方向性注记条目：这是「上游 no-revision 信任→可检验」
  的第一步，覆盖面 v0）。

### INV-22 【eq.OUT 重定向 import 序】export.common 的 import 时副作用
- `import export_quarto_data as eq; eq.OUT = WEB`（common.py:14-20，设计不变量
  I3）：任何入口若**先** import export_quarto_data、**后** import export.common
  再调用 eq 导出器→面板写进 `archive/quarto-site/data`（:25 默认 OUT）——静默
  错位（web 面板保留旧值+strict/契约门对**旧文件**通过，panel_changes 假阴）。
- 现状：全部入口（facade→cli→common 首行 :12）common-first；DAG 守卫
  （test_export_package_dag）钉模块**边**不钉 import **序**。
- **裁决：表面底线**（现入口安全；无未来守卫——修复切片=DAG 测试补「facade/
  cli import 序 common-first」静态钉或去掉 import 时副作用改显式注入）。

---

## 八、总裁决

| 裁决 | 条目 | 数量 |
|---|---|---|
| **真底线已证** | INV-01, 02, 04, 07, 09, 10, 11, 15, 16, 17, 18, 19, 20, 21 | **14** |
| **真底线被破（需修）** | INV-05（陈旧监控完备性——theme_etfs 实证、7 家 exit-0 fetcher 系统性缺口、至今只修根因）；INV-19b（run_ts 同秒碰撞可毁月记录档案——可构造反例） | **2** |
| **表面底线（可违但无害）** | INV-03（认可例外）, 06（as_of 分支覆盖缺钉）, 08（gh/curl 枚举外面）, 12（crash 豁免自锁）, 13（指纹豁免集程序守卫）, 14（pass-2 休眠）, 22（import 序副作用） | **7** |

- **不变量总数：23**。
- **礼貌守卫「第 5 处绕过」答案：未找到**——全仓 requests/urllib 直呼面 census
  闭合，11 个文件全部经 policy/guard（含已修 4 处逐一复核在位）；残留两处非典
  型面（probe_provider_cutoff 自带 inline 守卫孪生=model-API 明文豁免域；
  ops lane 的 gh/curl=politeness 枚举外自有 infra）均不构成违例，但留下两条结
  构性注记：HostSpacingPolicy 多实例靠 host 互斥承重（INV-07 注记 A）、SSRF
  守卫孪生实现漂移无一致性测试（注记 B）。

## 九、被破项清单与最小修复切片

1. **INV-05 显示陈旧监控完备性（高优先）**
   - 症状：数据级失败（上游静默迁移）在 步骤 OK→lane 绿→doctor 绿 全链不可见；
     theme_etfs 连败 2 个月实证；7 家 fetcher exit 0 无条件（cot/ark/ape_wisdom/
     market_prices/stakes13g/form13f/form13f_dir/theme_etfs）。
   - 切片（S，二选一或并行）：①各 fetcher「成功率=0→exit 1」与 news_feed 家对
     齐；②lane 增加只读步「daily/cadence 类面板 as_of 距今天数阈值扫描」（读已
     提交 data_health.json，零网络，超阈→soft_fails 名单）。
2. **INV-19b replay run_ts 目录唯一性（低概率，档案完整性）**
   - 切片（XS）：`replay_blackbox._cmd_run` 在写 header 前断言 run_dir 不存在或
     为空，冲突→新目录名（ms+pid 后缀）；或 `_write_jsonl_header` 改为
     O_EXCL 语义。

## 十、防回潮建议（非本轮改动，登记性质）

- INV-01/09：把本轮 census 固化为两条静态守卫测试——(a) src/aionis 对
  `web/src`/`workers.dev` 零引用；(b) 命中 `requests.(get|post)` 的非测试文件必
  须同时命中 guard/policy 符号。
- INV-13：补「`_committed_fingerprint` ≡ `_panel_fingerprint`（同构造样本）」钉，
  防 pop 集双写漂移。
- INV-15：补跨月三键互异断言（把构造定理变测试钉）。
- INV-06：daily/cadence 类面板 data_health 契约加「as_of 非 null」断言。
- INV-12：ops_local_refresh docstring「3 failures per evening self-lock」勘误为
  「3 failed-attempt self-lock（crash/running 豁免，liveness 优先）」。

## 附：本轮验证方法与边界

- 全部结论来自：源码逐行读（ops_local_refresh 全文、export 包 common/runner/
  gitio/panels_health/cli、replay_blackbox 全文、t1_advance 全文、theme_etfs/
  form_d/probe_provider_cutoff/health_check、http_policy/_url_guard 全文）+
  定向 grep（网络调用点 census、web/src/data 引用面、days_since 消费者、退出码
  政策、测试钉位置）+ 测试文件断言文本核对 + 既有审计/断点/冻结件实读
  （round-30 报告 §三、t1-breakpoint.md、tuning-log.md、params-current.json）。
- **零代码改动、零数据文件写入、零网络请求实发、runs/ledger.jsonl 零触碰**
  （会话内 `git status --short --branch` 全程=`## main...origin/main` + 存量
  untracked `scripts/ops_local_refresh_hidden.vbs`，非本批产物）。
- 局限：`state/current.md` 519KB 未全文读（仅前 80 行+定向引用）；dashboard/
  streamlit 与 web TSX 渲染层未逐行审（INV-05 的「web 渲染 days_since」已由
  grep 定位，渲染层不做数据生产，不在隐藏底线承载面内）；workers/prices 源码
  未审（明文 DISPLAY ONLY 边界的 src/ 侧引用已证零）。
