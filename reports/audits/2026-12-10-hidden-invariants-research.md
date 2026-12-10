# Aionis 隐藏底线挖掘 — 研究管线面（Hidden Invariants Audit）

- 日期：2026-12-10
- 范围（research pipeline 面）：`src/aionis/`（eval / ingest / features / extraction）+ `scripts/phase_*_run.py` + `runs/ledger.jsonl` 机制 + `docs/phase-*-preregistration.md` + `docs/data-intake-rubric.md` + 冻结 configs + H6 确定性 + PurgedGroupKFold。
- 方法：只读代码考古 + 6 组廉价 hermetic 实验（全部在仓库外 `F:\ZCodeData\tmp_aionis_audit\` 执行；**ledger / frozen config / runs/results 零触碰，零代码改动**；定向测试子集 42 passed 仅作绿灯验证）。
- 红线遵守：未写任何仓库内实验脚本；未调用 Mimosa；未启动 workflow；`git status` 除既存 untracked `scripts/ops_local_refresh_hidden.vbs` 外无变化。

---

## 0. 已明说规则盘点（背景，不算隐藏底线）

AGENTS.md「Inviolable constraints」全节 + docs：config_committed-before-result、PIT（filed/ALFRED/VIXCLS/13D/constituents_on）、PurgedGroupKFold+embargo=21、H6（n_jobs=1、seed=0、uv.lock 版本钉、IC+raw scores 位一致断言）、双尾预注册、7 门数据接入、许可证白名单、no-disposable-artifacts。pre-reg phase-D §版本钉 明文只钉 **lightgbm/purgedcv/arch 三个版本**（`docs/phase-d-preregistration.md` L194）。以下所有「隐藏」判定以此为基线：**成文规则本身不算隐藏，但其成立所依赖的未成文前提才算**。

Ledger 观测事实（只读，71 行）：B 27→28、C 29→30、D 33→34、E1 35→37 均 config_committed 先于 confirmatory:first；track_c 46/47/48 三次 commit 仅 48 获得 result（49 行）；track_b 40–42 commit 无同 phase 的 confirmatory:first 行；行 1–19 为无 event 的 Phase-A 旧 schema；行 40+ 时间戳带微秒、27–37 为秒级（两代 `_now()`）。

---

## 1. 隐藏不变量清单（逐条）

裁决标记：**[已证]** 真底线，机制或实验支撑；**[被破]** 机制缺口/未验证假设，需修；**[表面]** 可违但无害，附无害性论证。

### INV-01「config_committed BEFORE result」在脚本层成立，在 orchestrator API 层无任何机制
- **陈述**：前置：任何 confirmatory 计算（`run_confirmatory`/`run_two_arm_oos`）。操作：计算任意 OOS 度量。保持性命题：ledger 中已存在与该 run 的 sig 匹配且 ts 更早的 `config_committed` 行。
- **隐匿处**：`src/aionis/eval/phase_c.py:280-289`、`phase_d.py:173-180`、`phase_e1.py`——`run_confirmatory` 的 `config`/`sig` 是**注入参数**，函数体**从不读 ledger、不校验 sig == sha256(config)、`ledger_path` 可为 None**；`save_run` 无条件写盘。`src/aionis/reporting/reproducibility.py:18` 自己承认："caller must still append the config_committed ledger row BEFORE observing any"。
- **模型与证明（脚本层）**：四个 main（`scripts/phase_b_run.py:180`、`phase_c_run.py:111`、`phase_d_run.py:139`、`phase_e1_run.py:133`）中 commit 是**第一个**度量相关调用前的语句；commit 前只有数据加载/bundle 构建/anomaly audit（无 OOS 度量观测）。hermetic 测试 `tests/test_phase_c_run.py:124-133` 按同一顺序镜像。
- **反例（可构造，本次未对真 ledger 执行）**：`phase_c.run_confirmatory(fund, px, mem, ..., sig="任意64hex", ledger_path=None)` 直接调用（notebook/REPL）→ 全部结果算完并 `save_run` 落盘 `runs/results/<sig>/`，ledger 零行。事后可被 `results.list_runs()` 的 `ledger: None`（`reporting/results.py:296-303`）检出，但**运行时零拦截**。三问：未被堵（无任何 assert）；严重度 **MEDIUM**（需要操作者主动绕过；防御的是操作者诚实性而非记录完整性）；修复切片 F1：orchestrator 入口按 E3 模式（`eval/forward_commit.py` ORDER 注释、`reporting/forward_ledger.py:248-273`）先读 ledger 断言 `config_committed(sig)` 存在且 `sig == sha256(config)`。
- **裁决**：**[已证]**（官方脚本路径结构性保证）+ **[被破]**（API 层缺口，见汇总）。

### INV-02 run 内 save_run 先于 confirmatory:first 行（无害）
- **陈述**：结果 artifacts 的 mtime 早于其 confirmatory ledger 行。
- **隐匿处**：`phase_c.py:368-373`（save_run）→ `:394-398`（append）。
- **证明**：HIGH-1 锚的是 **config_committed** 行（脚本更早），confirmatory 行只是结果记录；save_run 后、append 前崩溃只留下「有 artifacts 无结果行」——config 锚已在，`list_runs` 可对账。无害。
- **裁决**：**[表面]**（已证无害）。

### INV-03 config_sig 不承诺**代码身份**——「同 sig ⇒ 位一致」隐含「代码未变」，机制未堵 ⚠ 最重发现
- **陈述**：前置：两次运行使用同一 config_sig。操作：其间修改 `src/aionis/` 或 `scripts/` 任意代码（不改数据/uv.lock/被记录的 3 个库版本）。保持性命题（AGENTS.md 明文）：同 sig 重跑位一致、changed config = 新行、**never a silent overwrite**。
- **隐匿处**：`scripts/phase_b_run.py:86-97`、`phase_c.py:163-182`、`phase_d.py:105-122` 的 build_config 覆盖 data shas + uv_lock sha + {lightgbm,purgedcv,arch} 版本 + 参数，**无 git HEAD / 代码树 hash**。`runs/results/<sig>/` 是**原地覆写**（`reporting/results.py:153-179`：`mkdir(exist_ok=True)` + 全量重写 parquet/json + 新 ts 的 meta.json）。
- **反例路径（结构性成立，未对真目录执行）**：改动 `rank_ic.py` 一行 → `PHASE_C_NO_LEDGER=1 uv run python scripts/phase_c_run.py` → sig 与原 frozen 行**相同**（sig 不含代码）→ `save_run` 静默覆写 `runs/results/<同sig>/` 全部 artifacts → ledger 里的 confirmatory 数字与盘上 artifacts 从此不一致，且**无任何报错**。Phase B 的防线同样失效：`phase_b_run.py:170` 的 `FROZEN` 硬码常量只比较 sig（sig 不含代码）→ 改码后 guard 照样 PASS。C/D/E1 的 artifacts-only 模式**连这个 sig 常量守卫都没有**（`phase_c_run.py:107-109`、`phase_d_run.py:135-137`、`phase_e1_run.py:129-131` 只打印 sig 不比较）。三问：未被堵（FROZEN 守卫对代码漂移无效且只覆盖 B；`reporting/reproducibility.py:197` 的 RD-14 capsule 有 `git_tree_sha256` 字段但 confirmatory configs 均未接线）；严重度 **HIGH**（官方 artifacts 的完整性可被静默破坏；触发条件=任何重构）；修复切片 F2：config 增加 `git_tree_sha256` + dirty flag（复用 RD-14 字段），artifacts-only 模式对 dirty tree fail-closed，C/D/E1 补 sig-vs-frozen-ledger 校验（读 ledger 而非硬码常量）。
- **裁决**：**[被破]**（需修）。

### INV-04 版本指纹不完整 × uv.lock 按 python minor 多解 ⇒ 同一 sig 可对应两个不同数值环境
- **陈述**：前置：`requires-python = ">=3.10"`（`pyproject.toml:6`）。操作：换 python minor（3.10↔3.12）重装后重跑。保持性命题：同 sig ⇒ 位一致。
- **隐匿处**：`uv.lock:26-28` numpy 按 marker 解析为 2.2.6（<3.11）/2.4.6（==3.11）/**2.5.1（≥3.12）**；`uv.lock:30-31` pandas **2.3.3 vs 3.0.5**（大版本跨跃）；config `versions` 只含 3 个库（pre-reg 明文如此钉）。本 venv 实测 Python 3.12.4 + numpy 2.5.1 + **pandas 3.0.5**（`python -c` 输出）。pandas 2→3 的 `stack()` 语义/字符串 dtype 等变化使位差**高度可能**（本次单解释器环境未实测数值差，标 structural）。
- **模型**：换 minor 不改 uv.lock 字节 ⇒ `uv_lock_sha256` 不变 ⇒ sig 不变 ⇒ 若数值变，则同 sig 两个环境产出不同数字，并经 INV-03 的覆写路径静默固化为「同一冻结结果」的两个版本。
- **三问**：未被堵；严重度 **MED-HIGH**；修复切片 F3：config 记录 python_version + numpy/pandas/scipy/statsmodels 版本（一行 `_versions()` 扩充）。
- **裁决**：**[被破]**（跨环境重跑场景；同机历史重跑不受影响——这也解释了已实证的 H6 为何成立）。

### INV-05 record-once 的 ledger 面：append-only + sig 派生，无覆盖路径
- **陈述**：改 config ⇒ 必得新 sig ⇒ 新行/新目录；ledger 行永不改写。
- **证明**：`sig = sha256(json.dumps(config, sort_keys=True))`（`phase_c.py:193`）——config 变⇒sig 变⇒`run_dir`（`results.py:73-80`）新目录；`append_ledger` 只有 `open(..., "a")`（`phase_c.py:97-99`），无 update/delete 路径；全部 71 行经读校验为纯追加。ledger 面已证（artifacts 面的覆写缺口归 INV-03）。
- **裁决**：**[已证]**（限 ledger 面）。

### INV-06 `_sha("")` 空哨兵：缺失输入静默进入冻结 config
- **隐匿处**：`phase_b_run.py:61-62` 等：`path.read_bytes() if path.exists() else ""`。uv.lock 被改名/删除 ⇒ config 以空串 sha 正常 commit（数据文件缺失会在 load 时崩，uv.lock 不会）。
- **三问**：未堵；严重度 **LOW**（sha 变化仍会换 sig，只是 provenance 静默降级）；修复：`_sha` 对缺失关键文件 raise。
- **裁决**：**[表面]**。

### INV-07 ledger 追加无锁、坏行静默跳过
- **隐匿处**：`append_ledger` 无 fsync/锁（单操作者假设）；`read_ledger` 对 `JSONDecodeError` 仅 warning 跳过（`results.py:246-250`）——torn write（写一半崩溃）的行对读者静默消失。单操作者工作流下无害。
- **裁决**：**[表面]**。

### INV-08 被放弃的中间 config 的「观察前性」不可验证（内在限制）
- **观测**：track_c 46/47/48 三连 commit、仅 48 获得 result。机制上无法证明 46/47 在被换掉之前从未见过任何度量——ledger 只能保证「声明的 claim 的 config 行先于其结果行」（27→28、29→30、33→34、35→37、48→49 全部满足）。这是诚实操作者信任模型的固有边界，非缺陷；ADR-006 的 durable registry 即为此设计的文档面。
- **裁决**：**[表面]**（限内已证，界限如实声明）。

### INV-09 H6 进程内双跑为真；PYTHONHASHSEED 实测无关
- **证明**：`run_confirmatory` 的 H6 = 同进程内第二次全量重跑的 `np.array_equal`（`phase_c.py:317-329`；`_scores_equal` 按 (date,ticker) 索引对齐）。实验 **EXP-1**：同一 hermetic 切片（`compute_shared_folds` + `run_arm_oos`(frozen LightGBM) + `rank_ic_monthly`）在 `PYTHONHASHSEED=0` vs `424242` 两个独立进程中 fold 指纹/score 指纹/IC 指纹**逐字节相同**（sha256 全等，n_folds=3, 708 OOS 行）。set/dict 迭代序进特征的路径排查为空（metric 顺序来自 `list(METRIC_TAGS)`，特征列均为 list）。
- **裁决**：**[已证]**（限进程内 + hashseed 维度）。

### INV-10 H6 的跨机位一致依赖未成文条件：同 wheel + 同 CPU SIMD 路径 ⚠
- **隐匿处**：`eval/learner.py:17-34` FROZEN_PARAMS 有 `n_jobs=1` + 4 个 seed 针，但**无 `deterministic=True`、无 `force_row_wise/force_col_wise`**；config 版本指纹不含 CPU 特性、numpy/BLAS（见 INV-04）。n_jobs=1 消除了线程归约歧义，但直方图浮点归约的 SIMD 顺序随 CPU 特性（AVX2/AVX512）与 wheel 构建可变——跨机器位一致从未被验证过，也没有任何文档声明这个边界。
- **三问**：未堵（也不可能在本机堵）；严重度 **MED**（若论文复现者换机重跑，H6 位一致断言可能失败并表现为「不可复现」而非「泄漏」——错误方向是安全的）；修复切片：pre-reg/AGENTS 注明「H6 位一致界定为同机同 wheel」，或 learner 加 `deterministic=True` + 跨机仅要求容差一致。
- **裁决**：**[被破]**（未验证假设被当成无条件承诺使用）。

### INV-11 E3 score artifacts 的 `h6_deterministic=True` 是声明式硬码，非测量
- **隐匿处**：`eval/forward_score_runner.py:103`：`h6_deterministic=True,  # E3 is H6-deterministic by design`。B/C/D/E1 是双跑测量（INV-09），E3 的 score 元数据直接写死 True。
- **三问**：缓解：E3 的 scores 本体有 sha 封印（INV-22），flag 只是 meta 字段；严重度 **LOW**；修复：E3 score runner 做一次双跑测量。
- **裁决**：**[表面]**。

### INV-12 PurgedGroupKFold 的 group 块顺序 = first-appearance ⇒ 面板 (date,ticker) 排序是 fold 布局的承重前提
- **隐匿处**：purgedcv `_purged_kfold.py:118-131` 明文按 `pd.Series.unique()` 首现顺序切 group 块，并警告「ensure the groups Series is sorted by first occurrence time」；Aionis 侧无一处显式断言，仅靠 `two_arm.py:57-59` `_clean_panel` 的 `sort_values(["date","ticker"])` 结构性保证。
- **证明**：group=month 来自 `panel["date"].dt.to_period("M")`（`two_arm.py:76`），面板已排序 ⇒ 首现序=时序 ⇒ fold 块=时间连续块。关键分解：**无泄漏性本身与行序无关**——purge/embargo 是时间区间谓词（`purgedcv/_purge.py:63-76` 半开区间重叠删除；`_embargo.py:24-34` 非对称后验窗口），乱序面板只会改变 fold 布局语义（cross-fit 块不再按时间分带、H6 fold 指纹变化），不会让标签重叠进 train。
- **三问**：半堵（`get_group_sizes` 在 lambdarank 路径有 sorted 检查 `ranking_contract.py:117-119`，但 CV 主路径无）；严重度 LOW-MED（需未来调用者绕过 `_clean_panel` 才触发）；修复：`purged_group_kfold_splits` 入口断言 group 首现序单调。
- **裁决**：**[已证]**（当前管线）。

### INV-13「embargo=21 sessions」实为「样本首 21 sessions 的日历跨度」固定 Timedelta
- **隐匿处**：`two_arm.py:71-72`：`embargo_td = dates_sorted[emb] - dates_sorted[0]`，随后作为**常数日历宽度**施加于每个 fold 的 `[test_eval_end, +embargo]` 窗口（purgedcv `_embargo.py`）。唯一注释是 `two_arm.py:66-67` "the standard trading-day approximation"；AGENTS.md 与 pre-reg 均写 "embargo=21 sessions"（未提近似）。
- **实验 EXP-2**（真实 NYSE 日历 2016–2026）：21 sessions 的真实日历跨度在 44 个季度探点上为 **29–33 天**；管线固定宽度=30 天；**9/44 探点上偏短（有效 embargo < 21 sessions，最多短 ~3 sessions）**。缓解：标签重叠由 purge **精确**处理，embargo 只承担标签序列相关的缓冲；2–3 sessions 的欠额对月度 rank-IC 的影响远小于 CI 半宽门（0.015）。三问：部分堵（代码注释）；严重度 LOW；修复：embargo 改为按局部 session 计数（purgedcv 支持整数 horizon）或文档一句话。
- **裁决**：**[表面]**（量化后无害，但成文口径与机制口径有偏差，值得一句文档）。

### INV-14 空 fold 被静默丢弃 ⇒ fold 覆盖完整性无断言（潜伏）
- **隐匿处**：`eval/cv.py:158-159`（`if len(train_idx)==0 or len(test_idx)==0: continue`；walk-forward 同 `:104-105`）；下游 `two_arm.py:131-132` 再跳过空 fold，`two_arm.py:137` `dropna(subset=["score"])` 把未覆盖行**静默**逐出 OOS 面板。
- **实验 EXP-4c**：4 groups × 120 sessions 合成面板、embargo=全程宽度 ⇒ 返回 **3/4 folds，覆盖 308/480，172 行静默丢失，零报错**；EXP-4b 证明现实参数（embargo=21, n_splits=4）下覆盖 480/480 全覆盖。三问：未堵（无 `union(test_idx)==all rows` 断言）；严重度 **MED**（潜伏：任何未来参数/数据形态变化即触发月度子集化而不报警）；修复 F4：`purged_group_kfold_splits` 末尾断言覆盖完备。
- **裁决**：**[被破]**（潜伏缺口；现实参数下未触发）。

### INV-15 eval_date 尾部 clamp 是防御性 no-op
- **证明**：`two_arm.py:73-75` `min(pos[d]+horizon, n_sess-1)` 只在样本尾 horizon 内触发，而这些行的 `y_fwd_ret` 为 NaN，已在 `_clean_panel` 先被 dropna——clamp 永不作用于保留行。
- **裁决**：**[已证]**。

### INV-16 面板组合性：行集恒等 = 价格 × PIT 成员 × 有标签；一切 join 是 left ⇒ 布局断言守护
- **陈述**：任何 arm/任何特征集的 panel 行集与参考布局逐位置相同。
- **证明**：`compute_shared_folds` 用**空 fundamentals** 建 ref（`two_arm.py:82-93`，fund 不增删行）；`build_selection_panel` 全部 merge 为 `how="left"`（`selection_panel.py:104/120/122/129`）；`run_arm_oos:124-126` 断言 `layout.equals(ref_layout)`（顺序敏感）。实验 **EXP-3**：extra_features 携带重复 (date,ticker) 键 ⇒ 面板 708→865 行爆炸 ⇒ 断言**立即触发**（"align_on=filed row layout diverges from ref"）。配套：PIT filed 语义在派生面板中传递（`fundamentals.py:203` merge_asof backward on filed；派生比率 `selection_panel.py:107-116` 全部由 close[t] × filed≤t 值构成——组合封闭）。`tests/test_two_arm.py` 5 项结构测试绿灯（本审计 42 passed 之一部）。
- **裁决**：**[已证]**（本审计中守护机制最强的不变量）。

### INV-17 pit_align 同日 filed tie-break = 底层行序「最后者胜」（未成文语义约定）
- **隐匿处**：`fundamentals.py:199` `drop_duplicates("align_dt", keep="last")`——同一 ticker/metric 同一天多条 fact（如 10-K 与当日 10-K/A、或重挂同一 fact）时，胜者取决于 `fundamentals_long` 的**行序**（=EDGAR fetch 顺序），与 form 类型/修正优先级无关。
- **实验 EXP-5**：同 (ticker,metric,filed) 两条 value=111/999，原始序 → 999 胜；反转序 → **111 胜**。三问：堵了一半——行序变化会改变 fundamentals parquet 字节 ⇒ sha 变 ⇒ 新 sig（账面完整性不破），但「谁应胜出」的语义规则无处成文；严重度 **LOW-MED**（值语义正确性，非泄漏）；修复 F5：成文化 tie-break（如 prefer 更晚 `end`，或 10-K/A > 10-K）并在 pit_align 实现。
- **裁决**：**[被破]**（语义约定未成文且依赖 ingest 顺序这一偶然量）。

### INV-18 membership 的 (date,ticker) 唯一性只在 build 时去重，use 时无校验
- **隐匿处**：`universe.py:143-146` parser `drop_duplicates`；`:189-190` cache 命中直接 `read_parquet` 不复检唯一性。下游 `mask_panel_to_pit:318-321` inner join 遇重复键会**复制面板行**。
- **实验 EXP-6**：40 行重复 membership 下，双臂面板**同胀 ⇒ 布局断言照样 PASS**（这正是 INV-16 断言的盲区：它比较两臂，不比较真值）；逐月 IC 数组改变（同分重复点移动平均秩；本种子下均值巧合不变）。三问：未堵；严重度 **LOW**（cache 由去重 parser 一次性写入，实际污染需手工改 cache）；修复 F6：mask 入口 `assert not membership.duplicated(["date","ticker"]).any()`。
- **裁决**：**[表面]**。

### INV-19 非 session 日历网格的输入静默 NaN 降级
- **隐匿处**：`selection_panel.py:120-129`：`ff`/`macro`/`extra` 按 normalize 后的 session date 等值 join，miss ⇒ NaN ⇒ LightGBM 原生吞 NaN ⇒ 特征静默失明（信息丢失不报错）。前置约定：所有 date-keyed 输入必须午夜归一化对齐 NYSE session 网格。实际调用链（`phase_c.py:128-145` 用 `sessions = sorted(px.index)`）满足；无守卫。
- **三问**：未堵；严重度 LOW；修复：join 后对关键 bundle 列做 NaN 率阈值断言（phase_c_run 的 anomaly audit 精神延伸）。
- **裁决**：**[表面]**。

### INV-20 rank_ic_monthly 只取每月最后 session；该日 score/y 为 NaN ⇒ 整月静默消失
- **隐匿处**：`rank_ic.py:51-55`（`transform("max")==date` 选月末）；`rank_ic_by_date:29` dropna。与 INV-14 链式：被跳过 fold 的月末行 → score NaN → 该月 IC 缺失，`n_months` 缩小无警告。现实参数下（全覆盖）无害。
- **裁决**：**[表面]**。

### INV-21 zero-mock 分离：ledger 写入路径无 mock 通道（模块边界，非运行时机制）
- **证明**：`scripts/phase_*_run.py` 无任何 `MockLLMClient`/`make_synthetic_*` 引用（grep 全空），数据路径硬编码 `data/cache/*.parquet`；mock 与合成数据只存在于 `tests/`（labeled fixtures）与 `src/aionis/cli.py:320` 的**显式 `--mock` flag**（docstring："test fixtures only"），而 cli.py 不写 ledger（无 append 调用）。所以「真数据路径」与「fixture 路径」的区分 = ledger 写入面与 mock 面无交集；运行时无从区分，也无需区分。
- **裁决**：**[已证]**（对 ledger 面；CLI 探索面的 mock 是白名单化合法存在）。

### INV-22 E3 forward 面是全项目唯一「机制级」commit-reveal 锚
- **证明**：`forward_commit_runner.py:13-15` ORDER：freeze I_t → `forward_iset_frozen` 行（iset sha 封印）→ config sha256 → 单次 fit → `forward_prediction_committed` 行（`scores_sha256`），全部在 t+21 结果实现之前（I1）；I2 不可改性在 `reporting/forward_ledger.py:248-273`：同 (config_sha, predict_ts) 的 parquet 已存在且字节相同 → 幂等；**字节不同 → raise，拒绝覆写**。fail-closed 入口（runner `:291-297` 拒绝伪造 cutoff）。这是 B/C/D「脚本约定 + 注释 ORDER」与 E3「sha 封印 + 拒改写机制」的对照——E3 模式正是 INV-01/INV-03 修复切片的现成模板。
- **裁决**：**[已证]**。

---

## 2. 裁决汇总表

| # | 不变量（一句话） | 隐匿处 | 裁决 | 严重度 |
|---|---|---|---|---|
| INV-01 | commit-before-result 脚本层成立，API 层无校验 | phase_c/d/e1 `run_confirmatory` 注入 sig | 已证（脚本）/被破（API） | MED |
| INV-02 | save_run 先于 confirmatory 行 | phase_c.py:368→394 | 表面（无害） | — |
| INV-03 | **sig 不含代码身份 ⇒ 同 sig 静默覆写 artifacts 可构造** | build_config 全家族；results.py:153-179 | **被破** | **HIGH** |
| INV-04 | **uv.lock 按 py-minor 多解，版本指纹仅 3 库** | uv.lock:26-31；_versions() | **被破**（structural） | MED-HIGH |
| INV-05 | ledger append-only + sig 派生防覆盖 | phase_c.py:97,193 | 已证 | — |
| INV-06 | `_sha("")` 空哨兵 | phase_b_run.py:61 | 表面 | LOW |
| INV-07 | ledger 无锁/坏行跳过 | results.py:246-250 | 表面 | LOW |
| INV-08 | 被弃 config 的观察前性不可验证 | ledger 46-49 | 表面（内在限制） | — |
| INV-09 | H6 进程内位一致；hashseed 无关（EXP-1） | phase_c.py:317-329 | 已证 | — |
| INV-10 | **跨机位一致=未验证假设（无 deterministic=True）** | learner.py:17-34 | **被破** | MED |
| INV-11 | E3 h6 flag 硬码 True | forward_score_runner.py:103 | 表面 | LOW |
| INV-12 | 面板排序承重 fold 布局；泄漏防护与行序无关（时间区间谓词） | purgedcv + two_arm.py:57 | 已证 | — |
| INV-13 | embargo=固定 30 天 Timedelta，真实跨度 29-33 天（EXP-2） | two_arm.py:71-72 | 表面（量化无害） | LOW |
| INV-14 | **空 fold 静默丢弃，覆盖无断言（EXP-4c: 172/480 行静默丢失）** | cv.py:158-159 | **被破**（潜伏） | MED |
| INV-15 | eval_date clamp 为防御性 no-op | two_arm.py:73-75 | 已证 | — |
| INV-16 | 面板组合性：全 left-join + 布局断言（EXP-3 证明断言触发） | selection_panel.py + two_arm.py:124 | 已证 | — |
| INV-17 | **pit_align 同日 tie-break=行序最后者胜（EXP-5 翻值）** | fundamentals.py:199 | **被破**（语义未成文） | LOW-MED |
| INV-18 | membership 唯一性仅 build 时去重（EXP-6 穿过断言） | universe.py:143/189 | 表面 | LOW |
| INV-19 | 非 session 网格输入静默 NaN | selection_panel.py:120-129 | 表面 | LOW |
| INV-20 | 月末 NaN ⇒ 整月静默消失 | rank_ic.py:51-55 | 表面 | LOW |
| INV-21 | zero-mock：ledger 写入面与 mock 面无交集 | cli.py:320 + phase scripts | 已证 | — |
| INV-22 | E3 commit-reveal 为唯一机制级锚（I1/I2 拒改写） | forward_ledger.py:248-273 | 已证 | — |

**分布**：22 条 —— 已证 **9**（01-脚本面、02、05、09、12、15、16、21、22）；被破/机制缺口 **5**（03、04、10、14、17）；表面 **8**（02、06、07、08、11、13、18、19、20 注：02/08 双计其一）。

## 3. 被破项清单（按严重度）

1. **INV-03（HIGH）**：config_sig 不含代码身份；`runs/results/<sig>/` 原地覆写；B 的 FROZEN 常量守卫对代码漂移无效，C/D/E1 无守卫。修复 F2（git_tree_sha256 接线 RD-14 + fail-closed）。
2. **INV-04（MED-HIGH）**：python-minor 依赖的 uv.lock 多解 + 版本指纹缺 numpy/pandas/scipy/statsmodels。修复 F3（`_versions()` 扩充）。
3. **INV-10（MED）**：H6 跨机位一致是未验证假设（缺 `deterministic=True`、CPU SIMD 路径未钉、未成文）。修复：成文边界或加开关。
4. **INV-14（MED，潜伏）**：空 fold 静默丢弃、覆盖完整性无断言。修复 F4（`assert union(test_idx)==all`）。
5. **INV-17（LOW-MED）**：pit_align 同日 tie-break 依赖 ingest 行序、语义未成文。修复 F5（成文 + 确定性规则）。
6. **INV-01（MED，半破）**：orchestrator API 层无 ledger 校验。修复 F1（E3 式 guard）。

**修复切片排序建议**：F2 → F3 → F1 → F4 → F5 →（文档一句）F7/INV-10 边界声明。全部为小切片，均不动 ledger 存量行（append-only 新行/新 sig 生效即可）。

## 4. 附录：实验记录（仓库外 `F:\ZCodeData\tmp_aionis_audit\`）

- **EXP-1 hashseed**：`exp1_hashseed.py` × `PYTHONHASHSEED=0|424242 uv run python` → fold/score/IC sha256 全等（输出见 §INV-09）。
- **EXP-2 embargo**：`exp2_embargo_span.py` → 跨度集合 {29,30,31,32,33}；管线 30 天；9/44 探点偏短。
- **EXP-3 布局守卫**：`exp3_guard_paths.py` §3 → dup-key extra: 865 vs 708 行 → AssertionError 触发。
- **EXP-4b/4c 静默丢 fold**：`exp4b/4c` → embargo=21: 480/480；embargo=全程: folds=3, 覆盖 308/480, **零报错**。
- **EXP-5 tie-break**：同日双 fact，原序→999，反序→**111**。
- **EXP-6 membership 重复**：逐月 IC 数组改变、双臂同胀断言不触发。
- 绿灯验证：`uv run pytest tests/test_two_arm.py tests/test_cv.py tests/test_phase_c_run.py tests/test_phase_d_run.py tests/test_phase_b_pit.py tests/test_selection_panel.py tests/test_determinism.py` → **42 passed**。
