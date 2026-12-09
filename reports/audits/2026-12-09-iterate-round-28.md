# iterate 轮 28 交付报告——性能快赢批（三轴 100x 审计落地；2026-12-09）

> 动工前 `test -f` 实测 MISSING（首创落盘）。本批由主会话直派两路实施 subagent
> （A=S 快赢/B=M 主战）+一次宿主崩溃后续跑修复（A-fix/B-cont）完成；三份前期审计
> （性能热点/空间内存/外部方案许可证）为依据，审计全文见 subagent 输出存档。

## 三基准前后对照（主会话实测）

| 基准 | 前 | 后 | 倍数 |
|---|---|---|---|
| anchor_guard CLI wall | 19.6s（直 venv）/12.4s（uv 头） | **0.326-0.4s** | **~50x** |
| monthly_review --lessons wall | 11.6s | **7.2s** | 1.6x（statsmodels import -2.85s；余量=gh RTT 6.5s 物理锁） |
| phase_b_fetch display（夜通道步） | 23.7m/晚（100/361 永不收敛） | 投影 <2-4m（10 ticker 批量探针 1.8s 实测） | **~12-40x**（投影；首夜实跑验证=今晚通道） |

## 逐条目实录（subagent 实测转记）

1. **anchor-guard-fast**（perf）：_PRUNE_DIRS 补隐藏目录（原扫入 .mimosa 19.4 万垃圾文件）+目标文件读缓存；**根因反转注记**：提速后 42 锚 hit→semantic 非缓存 bug——系同批 monthly_review.py +28 行插入使 runbook 57 锚位移（guard 按设计正确报红；15 无 hint 锚成隐性假 hit），57 锚已重钉 +28（仅动数字，ANCHOR_RE 驱动；handoff 13 锚 append-only 未动）；对照实验定案：HEAD 版与工作树版同树跑出行级一致输出=缓存无罪。六值回钉 **150/148/0/2/0/0/579**，11 用例绿。
2. **monthly-review-wilson**（perf）：calibration_bucket_summary 延迟 statsmodels import→纯 math Wilson（z=1.959963984540054）；promotion_gate_assessment 的 statsmodels 不动；+对拍单测（3 组样本 vs statsmodels <1e-12）。
3. **zero-work-skip**（perf）：reddit_sentiment posts==[] 短路 FinBERT 加载；track_b_materialize display 输入指纹短路（data/cache/.display_materialize_fingerprint.json）；cot_fetch 冻结 2016-2025 仅抓当年。
4. **phase-b-display-tail-alpaca**（perf）：_display_tail_start/_merge_tail（10 天尾窗+尾部优先合并）；Alpaca /v2/stocks/bars 批量（≤50/批）+三级回退（批量→Tiingo 串行→Alpaca 串行，policy 全程承载）；冻结研究面板分支字节未变；**真实探针：10 ticker 单请求 1.8s 返回 10/10**（BRK-B 连字符映射正确）；14 用例（mock 零网络）。
5. **edgar-day-shards**（perf）：新共享模块 src/aionis/ingest/efts_day_cache.py（day_shards/day_is_closed/day_shard_path）——四 lane（filing_stream/form_def14a/form_d/form_ipo）滑窗键（每日 0% 命中）→不可变单日分片（历史日永久命中，实测二轮 0 请求）；**6 处叠加 time.sleep(2.1) 全删**（HostSpacingPolicy ≥2.0s 本体零改动）；旧滑窗缓存明确弃用不迁移（gitignored 可再生）；form8k 逐轮重写→末尾一次写；form4 count=0 空解析缓存标记。11 用例+form_ipo 15 用例适配全绿。
6. **export-git-batch-pass2**（perf）：6 处重复整面板 read_parquet→_load_long_panel 单次+columns 裁剪（1.19M×30 列→3 列）；_ks_git_date 75 次 fork→单次批量映射（2558 路径，对照 RESULTS.md/README 值一致）；_committed_fingerprint 59 次 git show→cat-file --batch 单进程（picks.json sha 实测相等）；pass2 零变更条件跳过（--full 兜底；snapshot_ts 每 run 刷新故全量双跑 diff 非空属设计，以指纹稳定性等效验证——如实注记）。
7. **hygiene**：仓库根 .next/ 删除（Next trace 缓存，web/.next 不存在）；publish_site_local.py 自足化（worktree 缺失自动 add/push 后 remove）+E501 修复；**FinBERT「4 份重复」审计误报纠正**：blob 与 snapshot 实为 NTFS 硬链接同 inode（SAME-INODE 实测+sha 一致）——零重复占用、零操作，加载探针 OK（201/201 张量）；node_modules prune park（du 重复计数口径冲突待实测裁决）。

## 幻觉轴辟谣存档（三 subagent 一致，防未来重查）

端到端夜间通道 100x 不可能（同 host politeness 128 req×2s=物理下限；H6 n_jobs=1 冻结研究面数学禁并行；1517 路由静态导出）——现实天花板 **10-20x（62-69m→3-6m）**；内存 100x 不可能（Python 常驻 80-150MB 下界；工程上限 10x；唯一真 100x 形态=duckdb out-of-core「OOM→可行」）；空间 100x 不可能（天花板 2-3x：parquet 已 SNAPPY 再压 1.12x、FinBERT fp32 lzma 1.09x 信息论下界、node_modules 硬链接假释放）；monthly_review 读账本尾部=0.02% 假机会（真凶 statsmodels import+gh RTT）。

## 门禁与边界

pytest 全量+全仓 ruff（主会话收尾实跑，结果见提交信息）；本批触碰面=scripts/ops lane+src/aionis/ingest（mission 指名性能批：缓存键/冗余等待=数据字节零变化，全程披露）；0 ledger/0 frozen config/0 OOS/研究管线语义零变化；EXPLORATORY 布局零触碰。Mimosa 红线遵守（Alpaca/EDGAR 均 https 公网端点）。

## 待业主区（只列不动）

①billing/GHA 恢复（逐 workflow enable 清单在 billing playbook）；②X-N-Y-M 终采（真实 2-3 月后）；③Mimosa 扫描排除配置（工具侧，gh_pages_worktree 60/89 误报根）；④-wj 孤儿 2 行裁决；⑤node_modules prune 裁决（口径冲突待实测）；⑥今晚通道=tail/Alpaca 首次实战验证窗（明晚读 log 兑现投影）。
