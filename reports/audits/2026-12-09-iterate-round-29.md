# iterate 轮 29 交付报告——代码卫生清理批（禁令标记/补丁注释/废话注释三轴；2026-12-09）

> 动工前 `test -f` 实测 MISSING（首创落盘）。依据=两路只读扫描（Python 面/Web-TS-CI 面）
> +主会话合成清理计划（A 级根治 6/B 直接删/C-D 保留解锁/规则 R1-R6），业主令『按此派
> subagent 实施』后由两路实施 subagent（工 1 代码修复/工 2 规则基建）+主会话合并收尾完成。

## 总评（扫描定案，存档防重查）

本仓库注释纪律远好于典型研究仓库：FIXME/HACK/自打补丁语汇（中英双语）全 0、pragma 条条带
理由、seam/monkeypatch 注释显式声明、零注释死代码块、零空 TODO、零复述型废话（抽样仅 5 条）。
真正的债：①56 条惰性 noqa（ruff select 未启用所压规则=虚假安全感）②2 处真静默丢数据
③causal_broadcast 同点 4 连 ignore ④一处 CI 静音违例（违反同 step 自定政策）⑤一个 7800 行
巨石脚本（长期项）。

## 逐条目实录

1. **P0 静默异常×2**（fix）：market.py:337 Alpaca 单 symbol 失败 `except Exception: pass`→窄化
   (KeyError,TypeError,ValueError,requests.RequestException)+log.warning（对齐 :133 诊断范式；
   +import requests）；extract.py:50 LLM 抽取失败→failed/rate_limited 计数器+extract_done 披露
   （照抄 causal_broadcast 范式；返回结构向后兼容；429 冷却机制未移植=超范围如实披露）。
2. **causal_broadcast 4 连 ignore 根治**（refactor）：开头一次 `cd = Path(cache_dir) if …` 归一化，
   函数体统一用 `cd`，4 条 type:ignore 全删；行为零变化（path 逐字符相同/mkdir 同参）。
3. **baostock Protocol helper**（refactor）：ashare_price.py 新增 `_BaoStockResultSet(Protocol)`+
   `_baostock_rows()` 共享排水 helper，三文件 5 条 ignore 全删（grep 定案 5 条非任务书 6 条——
   如实）；regime_meso 取首行改排干取首（单票行业查询恒 1 行，无可观测差异）。
4. **P3 一行批×5**：monthly_review 2 处 misc ignore→assert 前置守卫；ops_local_refresh:791 夜包
   写失败补 log（:102 fail-open=D 级不动）；probe:257 补披露 print；forward_commit_runner
   tickers→_tickers 前缀删 ARG001；data_snapshot_audit except 窄化三异常。
5. **B 级注释**：4 条复述型删除（dashboard:56/ranking_contract:226/track_b_baseline:229/
   test_theme_signals:10）+form4_fetch:162 改写"为何"；数学验算注释（最好类型）保留存档。
6. **Web A4**：claim-browser-view.tsx:60 无守卫 `!`→null 双守卫条件渲染（对齐同文件 allBounds
   模式；verdict-board.tsx 不存在=任务书引用过时，如实）；tsc --noEmit rc=0。
7. **规则基建**（防回潮核心）：①pyproject select+`BLE,RUF100`+per-file-ignores tests/* E402；
   新告警面 115 处置：RUF100×44 tests E402 noqa 删、惰性 13 条清（S603 保留理由注释删 noqa 词、
   SLF001×3/ANN001×5/A002×2/D401 逐条）、**BLE001×64 逐条处置**（61 处补 `— 逐处理由` noqa
   正当化+3 处红线记录——causal_broadcast:307 主会话合并收尾补齐）；②新
   scripts/comment_hygiene_guard.py（纯 stdlib 六规则 R1-R6：惰性 noqa/宽捕获裸 pass 白名单/
   注释禁词/裸装饰线/pragma 理由/web+CI 禁词与 continue-on-error 尾注理由+计数上限 17）+
   comment_hygiene_whitelist.json（D 级 8 处实读入册，仅 2 处真触发）+23 用例测试含
   test_repo_comment_hygiene（对真实仓 rc=0=pytest 即门禁）；③ESLint 三规则
   （no-explicit-any error/ban-ts-comment error 零违例/no-non-null-assertion warn——实测 30 处
   非任务书 11 处如实）+僵尸 globalIgnores 删；**存量暴露如实**：4 个 react-hooks error 系
   HEAD 既有非本次引入（HEAD config 复核同红，业务代码修复不越界留待业主）。
8. **CI 修复**：refresh-terminal-data.yml :245 删 `>/dev/null 2>&1`（对齐 254 行自定政策——
   禁令标记类唯一真违例）+6 处无理由 continue-on-error 补真实理由尾注+**Degrade summary
   step**（17 步 id+outcome 聚合输出 $GITHUB_STEP_SUMMARY——ImportError 停更两月事故教训
   制度化）。
9. **主会话合并收尾**：runbook 3 锚重钉（2358→2360/2333→2335/2330→2332——工 1 assert 插入
   +2 行位移，六值回钉 150/148/0/2/0/0/579）；causal_broadcast:307 补 `# noqa: BLE001 ; pragma`
   双标记（工 2 红线区预留，理由=per-edge failure disclosed）。

## 门禁

全仓 ruff **All checks passed**；guard 对真实仓 **rc=0（R1-R6 全 0）**；guard 套件 23 绿+
anchor_guard 11 绿；全量 pytest 见提交信息（收尾实跑）；web lint 4 error=HEAD 既有 react-hooks
存量（如实，不越界）。

## 边界

触碰面=src/aionis（ingest/extraction/features/eval mission 指名卫生批：异常窄化/披露/类型归一=
行为零变化）+scripts+tests+dashboard+web 两文件+.github 一文件；0 ledger/0 frozen config/
0 OOS/研究判定面零改动；A6 巨石脚本拆分=长期项未动；Mimosa 红线遵守。

## 待业主区

①web lint 4 个 react-hooks 存量 error（HEAD 既有，修复属业务代码不越界）；②node_modules
prune 裁决；③billing/XNY 终采/Mimosa 排除/-wj 孤儿（原有四项不变）。

## 追加：web react-hooks 存量清零（同日追加批，4 error→0）

stock-view 条件 useMemo→模块级纯函数（rules-of-hooks+preserve-manual-memoization 双修）/
watchlist-strip effect-setState→render 派生 useMemo+effect 只留持久化（徽章输出逐字节等价）/
i18n mount-setState→useSyncExternalStore mini-store（SSG 确定性 zh+水合等价）/watchlist.ts
Set→useMemo（warn 37→36）。验收：lint 0 error（36 warn 既有）/tsc rc=0/build 1421 SSG rc=0。
