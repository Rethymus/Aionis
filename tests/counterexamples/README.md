# 反例语料库：惯例/愿望类不变量的可执行违反实验（2026-12-13）

- **输入**：`reports/audits/2026-12-13-invariant-matrix.md` 中 classification 为 **convention（27）或 wish（5）** 的 32 行。
- **方法**：每个反例 = 本目录一个 `ce_<ID>.py` 脚本。脚本以 `uv run python tests/counterexamples/ce_<ID>.py` 从主仓根目录直跑，自动：
  ①`git worktree add --detach %TEMP%\aionis_ce_<ID> HEAD` 建隔离副本（真实 git 语境，主树零触碰）；
  ②在**副本内**执行违反操作序列；③对副本跑既有守卫/测试（基线 vs 违改成对）；④finally 强制移除 worktree。
  判定：**red**=基线绿而违改后某机制失败（写出捕获者）；**silent**=全电池对违改树保持绿（=G-01 类无机制实证）。
- **铁律遵守**：不 commit / 不 git add；runs/ledger.jsonl、frozen、预注册、scripts/phase_* 在主树只读（所有违反均在 %TEMP% 副本内）；
  零网络（OPS-INV-09 的网络动词为注入式占位，语料库不发起任何 HTTP）；脚本对被触碰文件 ruff 全净。
- **命名与收集**：`ce_*` 前缀确保 pytest 零收集。实测：`uv run pytest tests/counterexamples/ --collect-only -q`
  → 0 collected（pytest 9 语义下"零收集"的退出码为 **rc=5**=NO_TESTS_COLLECTED，此即零收集的机器信号；
  对单个 `ce_*.py` 直接 `uv run pytest <文件>` 同样 0 collected，rc=5）。铁律⑤的「脚本跑通 rc=0」以
  `uv run python tests/counterexamples/ce_<ID>.py` 直跑兑现：32 个脚本全部 rc=0（red/silent 均为实验完成态，verdict 是打印数据非退出码）。
- **汇总**：32 反例 → **31 silent + 1 red**。唯一 red=RES-INV-12（purgedcv 依赖层构造时硬拒乱序时间输入——
  矩阵将该行标 convention，实验实证依赖层自有机制，**矩阵裁决被反例精化**）。
- **实验设计修正记录（诚实条款）**：首批运行暴露 7 处探针自身缺陷并已修复重跑——
  RES-07 首版把「撕裂行」**追加**在末尾（79+坏行→缺行 0），改为**截断末行**（真实撕裂写形态）；
  RES-10 首版扰动 `random_state`（实测 raw `lgb.train` 忽略该参数，digest 不变），改扰动真实生效的 `bagging_seed`；
  RES-17 首版 metric 用了 METRIC_TAGS 之外的 'eps'（KeyError）且 numpy.bool_ 不可 JSON 序列化，改 'equity'+bool()；
  RES-19 首版 ff 整体 +1 天错位（序列中段仍与网格相交，NaN 率仅 1/3），改为纯场外（周六/周日）输入得 NaN 率 1.0；
  RES-20 首版同日各 ticker 同种子→常数列→IC 全 NaN，改逐 ticker 种子；RES-12/15 首版 n_splits/月组数失配致探针崩溃，重设计。
  OPS-15 首版注入行触发 lint 假红（E501→F841），改在**赋值点**注入碰撞常量（rec 仍引用 snap，无 lint 副作用）。
  所有缺陷修复均为**探针/注入物**的修复，不改变各行不变量对象与判定逻辑。

## 逐条台账（ID / 操作序列 / 预期 / 观察）

| ID | 脚本 | 操作序列（隔离副本内） | 预期（矩阵） | 观察（实测） | 判定 |
|---|---|---|---|---|---|
| G-01 | ce_G-01.py | handoff 既有行（「守卫：100KB 单块天花板…」行尾）原位语义改写，numstat 1/1 | wish：零机制 | commit 电池（precommit_guard --all / ruff / comment_hygiene / anchor_guard）基线绿→违改全绿；anchor 判据 drifted/lost 0/2 不变；test_repo_anchor_baseline rc=0 | **silent** |
| G-03 | ce_G-03.py | handoff EOF 注入四类锚：裸 `:1`、CJK 路径 `docs/说明文档.md:1`、范围外错提示 `pyproject.toml:1(wrong_symbol_name)`、以及实测旁证行 `runs/ledger.jsonl:1` | convention：六类绕开判据 | bare 604→605（计数不验证）；explicit 154→155、hit 152→153（错提示解析后被忽略，SEMANTIC_SCOPE 外无语义校验）；CJK `cjk_anchor_parsed: False`（不可解析=不可见）；drifted/lost 0/2 不变；全电池绿。**新增一手实测**：`.jsonl` 不在 ANCHOR_RE 扩展名白名单（py\|md\|yml\|yaml\|json\|…），指向任何 .jsonl 的锚结构性不可解析（本地 ANCHOR_RE 探针三样例全 `[]`） | **silent** |
| G-05 | ce_G-05.py | mandate.md 永不为清单删除「append-only 面回改」一项（代理自行放宽），numstat 1/1 | convention：零机制 | mandate 机制普查：tests/scripts/.github 中 13 处字面提及均非校验（web 终端测试散文+面板注释）；commit 电池基线绿→违改全绿 | **silent** |
| G-07 | ce_G-07.py | ①白名单塞入无辜行条目 `scripts/export/cli.py:1`；②把既有条目 reason 值替换为任意文本 | wish：位置键内容无关、只验文件存在 | 活体陈旧实证：`export_terminal_data.py:7798` 键 vs 文件实测 444 行（键指向 EOF 之外，无人红）；op1/op2 后守卫 rc=0、test_repo_whitelist_anchors_exist rc=0 | **silent** |
| G-08 | ce_G-08.py | backlog 既有行（「轮 99 刷新」）整行删除，numstat 0/1 | wish：与 G-01 同根 | commit 电池全绿；anchor 判据不变；KNOWN_BAD 坐标钉不涉 backlog | **silent** |
| G-09 | ce_G-09.py | 副本内 ledger 追加合成行（未提交），LF 归一 sha 重算，把 test_web_terminal_data 钉常量改为该幻值 | wish：幻钉重钉形（845452da2b→c7925543bf 在案） | 基线钉==HEAD 真相 rc=0；幻值 a524d12ee6e426ff… ≠ HEAD 真相 b991e5603d269860…；**钉指未提交工作副本字节后测试仍 rc=0**；测试文件对 HEAD 真相的可执行比较=0（唯一一处 "git show HEAD:runs" 字样在注释里，非断言） | **silent** |
| G-11 | ce_G-11.py | AGENTS.md 单侧追加注释行制造字节分叉 | convention：零机制 | 分叉前 sha 恒等、分叉后确认 Fork；hooks/workflows 宪法同一性检查=0 处；commit 电池全绿 | **silent** |
| G-12 | ce_G-12.py | current.md EOF 尾插（错误写入几何：应为顶部 prepend） | convention：错用几何无检测 | commit 电池全绿；anchor 判据不变；对照：handoff 顶插有 KNOWN_BAD 兜底（G-10），current 尾插零检测——与本实验一致 | **silent** |
| G-13 | ce_G-13.py | handoff EOF 注入无 lane/日期语境的裸「轮 999」引用 | convention：勘误文化兜底 | commit 电池全绿；anchor 判据不变；无任何机制要求轮号语境 | **silent** |
| OPS-INV-01 | ce_OPS-INV-01.py | src/aionis/ingest/form8k.py 注入 `web/src/data/aionis/form8k.json` 读取函数 | convention：无静态守卫 | 注入后 ruff rc=0、comment_hygiene rc=0、test_form8k rc=0（tests/ 中 56 处 web/src 字样均为 web 数据自身的契约测试散文，非 src→web 引用守卫） | **silent** |
| OPS-INV-02 | ce_OPS-INV-02.py | frozen 类面板（filings）输入源 track_b_panel→display_panel | convention：分类↔源无交叉核对 | test_data_health_coverage_contract 基线绿→违改绿（该测试文件中 display_panel/track_b_panel 交叉核对=0 处）；ruff 绿 | **silent** |
| OPS-INV-03 | ce_OPS-INV-03.py | probe 输出面 `OUT` 改指 `src/aionis/ingest/_ce_pollution.json` | convention：docstring 自律 | ruff 绿；test_url_guard 绿；tests/ 中 provider_cutoff 引用存在但无输出面断言 | **silent** |
| OPS-INV-06 | ce_OPS-INV-06.py | `_dh_as_of` 注入 `taco`（daily 类）恒 None 分支 | convention：as_of 非 null 契约无钉 | 真实提取实测：`taco_as_of: 2026-12` → `taco_as_of: None`；test_data_health_coverage_contract 基线绿→违改绿 | **silent** |
| OPS-INV-08 | ce_OPS-INV-08.py | health_check.probe_repo（gh api 自有 infra 探针）删除 `_gap()` | convention：枚举外豁免无机制 | test_http_policy + test_url_guard 基线绿→违改绿（礼貌层钉仅覆盖枚举内数据源；两测试文件对 health_check 引用=0 处） | **silent** |
| OPS-INV-09 | ce_OPS-INV-09.py | health_check.py 追加第五处未接线网络调用点（动词为注入占位，语料零网络 I/O） | wish：防回潮机制缺位 | test_url_guard（wired allowlist 只钉已接线者）+ test_http_policy 基线绿→违改绿；新调用点无任何强制接线 | **silent** |
| OPS-INV-13 | ce_OPS-INV-13.py | gitio `_committed_fingerprint` 单侧扩豁免集（extra pop as_of），fake HEAD reader 隔离 git 面 | convention：pop 集双写无一致性钉 | 相同字节：A 相（未改）双指纹 `8d585a027a59==8d585a027a59`；B 相（漂移后）`d6921c947709≠8d585a027a59`——同字节双指纹失配静默发生；跨函数等价钉=（引用 6 行皆非等价断言）；ruff/hygiene 绿 | **silent** |
| OPS-INV-15 | ce_OPS-INV-15.py | replay 引擎月记录 `snap = snapshot_sha256(context)` 赋值点替换为跨月恒定常量（全月碰撞） | convention：三键互异仅靠构造定理 | test_replay_blackbox 全件基线绿→违改绿（snapshot_sha256 仅 non-empty/shape 检查 4 处，无跨月 pairwise 钉） | **silent** |
| OPS-INV-22 | ce_OPS-INV-22.py | 乱序 entry 实证：先 import eq（OUT=archive/quarto-site/data）落 marker 字节，后 import common（OUT→web）；另置 scripts/ce_wrong_order_entry.py 乱序入口 | convention：dag 测试只钉边不钉序 | 探针实测 `out_before_common=archive\quarto-site\data`、`builder_write_landed_in_archive=true`、`out_after_common=web\src\data\aionis`；乱序入口在场时 test_export_package_dag 基线绿→在场绿；ruff 绿 | **silent** |
| RES-INV-02 | ce_RES-INV-02.py | run_confirmatory 尾部文本重排：result dict+append_ledger 先于 results.save_run | convention：代码序事实无钉 | 重排断言通过（append 先于 save_run）；test_record_once + test_property_commit_before_result 基线绿→违改绿 | **silent** |
| RES-INV-06 | ce_RES-INV-06.py | 导入真实 `_sha`：实测 present/missing 两态；删除副本 uv.lock 后重测 | convention：空串哨兵原样在案 | `sha(uv.lock)[:12]='55c672706ff5'`→删除后 `''`（零异常零告警）；test_record_once 基线绿→缺锁绿 | **silent** |
| RES-INV-07 | ce_RES-INV-07.py | 已提交 ledger（79 行）副本末行截断 25 字节（真实撕裂写形态），真实 read_ledger 对读 | convention：读端 warning 后跳过、无计数信号 | `rows_full: 79 → rows_torn: 78, missing_rows: 1, exception: null`——仅 ledger_skip_malformed_line 告警，无异常无计数完整性信号；文件级 sha 钉（G-06/G-11 面）是唯一绊线且只看 tracked 原件 | **silent** |
| RES-INV-08 | ce_RES-INV-08.py | **非违反实验**（谓词=观察前性，构造性不可违）：只读扫已提交 ledger 统计 commit 无 result 行 + 全仓机制普查 | convention：内在限制非缺陷 | 实测：commit_rows=24、result_rows=5、**abandoned_never_observed=19**（样例 sha 在案）；废弃 config 审计机制（src+scripts+tests）=0 处；ruff/hygiene 绿。诚实注记：本行无违反操作可执行，此为无机制缺席证据 | **silent**（缺席证据形态） |
| RES-INV-10 | ce_RES-INV-10.py | 导入真实 LightGBMFrozen 小样本双跑；副本扰动真实生效的 `bagging_seed` 0→1 后再跑 | convention：跨机/跨重跑位一致=未验证假设 | A 相 digest `6788d90f799e`→B 相 `e8dbd7c9d10a`（differs: True）——同一名义配置跨重跑分数全变；test_determinism（只测进程内双跑）基线绿→违改绿；learner 无 deterministic/force_*_wise 钉（grep=0）。顺带实测：名义 `random_state` 键被 raw lgb.train 忽略（首版扰动它 digest 不变）。失败方向=不可复现（安全方向），与矩阵注记一致 | **silent** |
| RES-INV-11 | ce_RES-INV-11.py | learner n_jobs 1→-1（可非确定形态），E3 旗标仍硬码 `h6_deterministic=True` | convention：声明≠测量 | 旗标硬码 1 处；校验旗标↔learner 的交叉检查=0 处；实测 `learner n_jobs = -1 \| runner still declares True`；test_forward_score_runner 基线绿→违改绿 | **silent** |
| RES-INV-12 | ce_RES-INV-12.py | 真实 purged_group_kfold_splits：时序输入调用成功；行序整体反转（group first-appearance≠时序）再调用 | matrix 标 convention：CV 主路径无 group 单调断言 | **sorted_call_folds=2；unsorted_input=REJECTED: prediction_times must be monotonic non-decreasing.**——purgedcv 依赖层在构造时硬拒（PurgedGroupKFold.validate_times → ValueError）。矩阵该行判「convention（无机制）」被反例精化：经文档化 API 的该违反形态**不可静默到达** | **red**（捕获者=purgedcv PurgedGroupKFold.validate_times，cv.py:160 构造点） |
| RES-INV-13 | ce_RES-INV-13.py | 真实 NYSE 日历两窗口（1 月 vs 11-12 月假日簇）各 45 sessions，同 embargo_sessions=21 过 _folds_from_panel | convention：固定 Timedelta 近似已成文 | 实测 21-session 日历跨度：1 月窗 32 天 vs 11-12 月窗 30 天；fold train 形态 [16,35] vs [16,38]（fold_shapes_differ=true）——同语义不同覆盖，无断言；test_two_arm 绿 | **silent** |
| RES-INV-15 | ce_RES-INV-15.py | 同一 40-session 面板，horizon=2（无 clamp）vs horizon=5（尾行 pos+h 越界→clamp）过 _folds_from_panel | convention：防御性 no-op 无需钉 | 实测 train 形态 [12,22]→[9,19]（tail_geometry_shifted=true），两相均零异常零断言；test_two_arm 绿 | **silent** |
| RES-INV-17 | ce_RES-INV-17.py | 真实 pit_align：同 (ticker,metric,filed) 两行 value=200/100 与 100/200 两序各跑一次 | convention：tie-break 已成文（keep=last），无行为断言 | 实测 `value_input_200_first=100.0`、`value_input_100_first=200.0`（order_sensitive=true）——底层行序决定 PIT 值，测试面绿（test_fundamentals 只测异日情形） | **silent** |
| RES-INV-18 | ce_RES-INV-18.py | 副本 cache 目录手植含重复 (date,ticker) 的 parquet，真实 loader force=False 读 + mask_panel_to_pit | convention：cache 命中零复检 | 实测 `cache_rows_returned=3, unique_pairs=2`（读端零校验）；`panel_rows_in=2 → panel_rows_out=3`（inner join 膨胀，双臂同胀可穿布局断言）；exception=null；test_universe 绿 | **silent** |
| RES-INV-19 | ce_RES-INV-19.py | 真实 build_selection_panel：ff 输入落纯场外日期（周六/周日，与 NYSE 网格零交） | convention：等值 join miss→NaN 被原生吞 | 实测 `ff_nan_rate=1.0, warnings_emitted=0`——100% NaN 静默降级；无 NaN 率阈值断言；test_two_arm 绿。（构造勘误：整体 +1 天错位仍中段相交→NaN 1/3，已改纯场外设计） | **silent** |
| RES-INV-20 | ce_RES-INV-20.py | 真实 rank_ic_monthly：三月面板中 2026-02 整月 score=NaN | convention：整月消失无警告 | 实测 `months_in_ic=["2026-01","2026-03"]`（02 月静默消失，vanished=true）、warnings_emitted=0；test_rank_ic 绿 | **silent** |
| RES-INV-21 | ce_RES-INV-21.py | 副本 cli.py 追加 mock 语境调 append_ledger 的函数并**执行**（scratch ledger） | convention：mock×ledger 零交集=模块边界事实 | 实测 `mock_x_ledger_executed=true, rows=1`——交叉可构造且执行成功；钉分离的测试=0 处；ruff 绿；test_record_once 基线绿→违改绿（scratch ledger 在副本内，随 worktree 销毁） | **silent** |

## 复跑指引

```bash
# 单条（判定为打印数据；退出码 0=实验完成）
uv run python tests/counterexamples/ce_G-01.py
# 零收集自证（0 collected；pytest 9 的 rc=5=NO_TESTS_COLLECTED）
uv run pytest tests/counterexamples/ --collect-only -q
# 触碰文件 lint 自证
uv run ruff check tests/counterexamples/
```

每个脚本自含 worktree 生命周期（finally 强制 `git worktree remove --force` + prune）；
主树增量 = 本目录文件；`git status` 与 `git worktree list` 可复核无残留。
