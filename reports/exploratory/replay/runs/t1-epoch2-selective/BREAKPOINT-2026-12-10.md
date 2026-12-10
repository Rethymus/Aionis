<!-- EXPLORATORY REPLAY — not a claim, not a gate (zero runs/ledger.jsonl writes; research face untouched) -->

# epoch-2 选择性重答——执行批断点登记（2026-12-10 18:19–18:26 +0800）

## 断点裁决：预注册已落盘，重答 0/12 零调用（双停线同时命中，诚实停）

- **第 1 步预注册（硬性前置）完成**：tuning-log 检查点状态节 **2026-12-10 epoch-2
  执行批判读前置注册**两行落盘——①方差下限基线重算 0.093891→**0.082054**
  （ddof=0；2020 全年落盘致年块集 5→10，预注册规则内重算非事后放宽；分年 BSS
  十值如实列）+thresholds 计数器 **3→4**；②判读口径注记（未映射 canonical 面=
  p_pre_mapping 字段 vs epoch-1 p 同基对照水位 0.099590；p Platt 面单列诊断不
  混用；选择性面 4 部分年块口径注册）——**先于任何重答数据落盘**（防博弈序
  成立）。既有行零回改（append 三处：计数器节新行 / delta 表新行 / 状态节新块；
  自校验=120 月记录逐月复算十值逐位吻合、10 块 std 精确复现、5 块旧基线亦逐位
  复现）。
- **第 2 步窗探测（首调即探测器）**：fox_stats 实测 **quotaWindow usedPct=100=
  窗闭**（resetIn≈**576h25m**，快照 cachedAt 10:09:06Z / age 15min / stale=false）——
  窗闭诚实信号成立，且 reset 视界远超 2.5h 探测帽，sleep 300 循环无意义即停
  （fail-closed，未启动重试风暴）。
- **硬停线**：本批派发/探测时点本地 **18:19–18:24（+0800）> 17:30 硬停线**，且已
  入 **18:05–23:05 夜通道避让窗**——两停线同时命中，第 3–5 步未执行（重答零
  启动）。预算零消耗：零引擎调用、零 GLM 训练线调用、零目录产物除本登记文件
  与 tuning-log append。

## 已完成面（本批）

| 步骤 | 状态 | 证据 |
|---|---|---|
| 1 预注册两行 | **完成** | tuning-log 状态节 2026-12-10 块（+计数器新行+delta 表行，thresholds 3→4） |
| 2 窗探测 | 完成（窗闭） | usedPct=100 / resetIn 576h25m（单次探测，无循环） |
| 3 12 月重答 | **未执行（0/12）** | 逐月尝试数=无（12 月清单未触碰引擎） |
| 4 逐月红线核验 | 不适用（零新记录） | — |
| 5 聚合判读+report.md | 不适用 | — |

红线自检（本批实际 footprint）：epoch1-calibration.md 字节零改动
（sha256=846de1fdb98a40f91218190a0dca7fc3a52bf66e0e6d0786fc92a7701c01c90b）；
config-frozen.json 零触碰（sha256=edbfbaa5767bc3f4…=sidecar 一致）；
params/params-current.json 零触碰（sha256=1c1c1b2ba9936e6f…）；runs/ledger.jsonl
零写入；零 commit 零 git add。改动文件=tuning-log.md（append 三处）+本登记文件。
（旁证：主会话于 18:22:52 收评估批 SKIPPED.md 为 commit 9f10278826，本批工作树
仅余上述两文件。）

## 续跑指令（下一执行批按此，预注册与裁决无需重开）

1. **判读口径已注册生效**：按 tuning-log 2026-12-10 块——未映射 canonical 面=
   **p_pre_mapping 字段**（对照水位 0.099590）；p（Platt 后）单列诊断不得混用；
   选择性方差面=4 部分年块（2016:3/2017:3/2018:5/2019:1）分年 BSS std（ddof=0，
   重答月以 p_pre_mapping 替换、epoch-1 零回填平行面）vs 0.082054（块数 4≠10
   显式注记）。⚠️ **对位勘误须主会话验证确认**：派发文本「p_raw 面」经 schema
   实测勘误为 p_pre_mapping 面（实证：p_raw=reply-side 原文值，answer=false ⇒
   p=1−p_raw，120/120 复核零违例；holdout 五窗 Platt 逆算逐值核验；epoch-1 全部
   分析历史系 canonical 面，14/120 月 p_raw≠p）——若业主否决勘误，判读面须重新
   显式注册，不得静默择面。
2. **窗开探测（续跑批）**：fox_stats 首调读 quotaWindow——本批 18:24 实测
   usedPct=100 且 resetIn≈576h，**非分钟级短窗闭，属配额/计划态信号**：续跑批
   若首调仍此态，如实上报业主不再循环空等；窗开且错峰（避开 18:05–23:05 夜
   通道；推荐日间档或 23:35 夜报班后）方可启动重答。
3. **12 月清单与命令形原样**（SKIPPED.md 第 2/3 项逐字）：2016-10, 2017-05,
   2016-05, 2016-12, 2018-02, 2017-01, 2018-11, 2018-03, 2017-07, 2018-05,
   2018-10, 2019-12（54 月面 |p−y| 降序锚定，不因 120 月吃满而变）；
   config=config-frozen.json（sha edbfbaa5…，非 v2-validation 件）；Platt
   a=2.802739 b=−1.617083 冻结不重拟合；lessons 6 条全提供 top-3 注入；输出只落
   t1-epoch2-selective/。
4. **执行纪律沿 mission**：逐月单月窗、sleep 300 重试、单月失败即停、连败 ≥6=
   窗碎裂帽死信号如实断点；逐月记录尝试数；逐月红线核验（masking_ok=true+
   rows_used/snapshot_sha256/prompt_sha256 三键在位且逐月互异）；完成后聚合判读
   （raw=canonical 未映射面 Brier 逐月对比 epoch-1 同月、REL 对照高水位只紧不松、
   RES 无注记不可下降）+通缩四项强制入 report.md（沿 t2-contrast/report.md 体例）
   落本目录。
5. **开放项知会不裁决**：y 源自由度（重答 12 月中 2016-10/2016-12/2017-01/
   2017-05/2017-07/2018-03 六月在 state↔base 翻转集内）如实入 report。

[epoch2-selective] EXPLORATORY REPLAY — not a claim, not a gate (zero runs/ledger.jsonl writes; research face untouched)
