# tests/ 面减码普查方案（二轮 · 只读普查产出 · 零代码改动）

- **日期**: 2026-12-11
- **性质**: 减码普查方案（设计文档）——本文件是本次任务的唯一新产出；未改动任何代码/ledger/frozen/state。
- **范围**: `tests/` 面 = 200 个 `test_*.py` + `conftest.py` + `fixtures/`（Python 面 45.7%，一轮普查 D-1 豁免项的专面二轮）。
- **方法**: 纯 stdlib AST 全量解析（fixture/helper/类方法/装饰器/parametrize）+ 全仓 token 交叉计数 + `pytest --collect-only`（2803 用例，**零收集错误**——收集期死的模块 = 0）+ skip/xfail 文本全扫 + CI/lane/runbook 契约引用面 rg。红线遵守：未跑全量，仅 --collect-only + 定向收集。
- **测试面的消费语义**: 与产品码不同——测试的「消费者」是 pytest 收集器与被测代码。因此「零代码引用」本身不构成死码（D-1 结论在二轮再次成立）；死码形态收窄为：**废模块 / 真重复 / 死 fixture / 死 helper / 失效 skip 守卫**五类。本轮按这五类普查。

## 0. 基线核算

| 项 | 实测值 | 方式 |
|---|---|---|
| `test_*.py` 文件数 | 200 | find |
| `test_*.py` 行数 | 62,320（+conftest 51 = 62,371；一轮口径 62,339 含 CRLF 差异） | wc -l |
| 收集用例 | **2803 collected, 0 errors**（7.6s） | `pytest --collect-only` |
| AST 层测试函数 | 2,706（差额 = parametrize 展开与嵌套类） | ast |
| module-level helper | 417 | ast |
| fixture | 76（3 个 autouse） | ast |
| skip/xfail 装饰器级 | **0** | ast |
| pytest.skip 内联 | 9 处（全部环境门控，见 D'） | rg |
| 跨文件同名测试名 | 30 个（10 簇） | ast 全量比对 |

---

## A' 批：废测试模块 —— **0 条**

四路证据链，全部为否定结果（如实登记，防后续重复普查）：

1. **收集期即死 = 0**：`--collect-only` 2803 条零 import error——不存在引用已删符号的模块。
2. **A 批删除清单回扫 = 0**：A-1~A-14 十四个已删符号（`latest_lessons_block`、`_score_vs_return_scatter`、`_find_text` 等）+ A-14 孤儿脚本名，在 `tests/` 零命中——A 批删除未留任何测试残骸（与一轮方案「测试零引用」预判吻合）。
3. **历史重构对照 = 0**：
   - A6 export 巨石拆分（2026-12-09）为 move-only + 纯 re-export 门面，59 committed JSON 指纹对拍验收；panel 专项测试（test_ic_deciles / test_model_card_contract / test_model_inventory_contract 等）经门面 `import export_terminal_data as et` 消费，拆分后旧测试文件与 panel 新测试**无同对象双份**（逐文件核对 import 与测试名单）。
   - 轮 28 性能批 / 轮 29 巨石总评未删除任何被测模块；90 天窗口内 src/scripts 删除仅 A-14（零测试引用）。
   - monthly_review lessons 面已全量升级为聚合视图断言（`active_lessons_view`：test_monthly_review.py:1270、watchdog 套件 :276/:291-312），`latest_lessons_block` 旧测试无残留。
4. **85 个无同名模块对应的测试文件**全部经 import 解析核验主体存活（收集干净即证明）；其中 test_guard_twin_equivalence.py 系一轮方案 B-1 第 1 步已落地的钉（134L，12-11 当日）——是**新载荷**不是废模块。

**A' 结论：tests/ 面不存在废模块。删整文件收益 = 0。**

---

## B' 批：重复覆盖重叠图（10 簇 / 30 同名测试名；**只列图不删，合并裁决留主会话**）

判据分三类：**镜像双写**（产品码 twin → 测试 twin；合并须先合并产品码，超出测试面）、**真重复**（同一共享函数的行为断言被多文件重复持有）、**平行覆盖**（同名不同对象——不是重复，仅命名碰撞）。

| # | 簇 | 文件 × 行 span | 判类 | surface | 合并方向（裁决留主会话） |
|---|---|---|---|---|---|
| B'-1 | `assert_no_outcome_fields` 五连测 | test_reproducibility_capsule.py:284-330（40L）↔ test_validation_manifest.py:261-320（40L），五名全同 | 镜像（产品 twin：reproducibility.py:99 ↔ validation_manifest.py:104；trial_intent.py:138 为第三 twin，测试名不同未计入） | 80L | 产品侧三 twin 收敛后测试随并；单独删测试=降产品 twin 守卫，禁。 |
| B'-2 | **HTTP 重试/缓存/分页行为簇** | test_stakes_13d.py:176-255（65L）+ test_stakes_13d_efts.py:196-298（86L）+ test_form_ipo.py:280-341（46L），backoff/cache-hit/4xx-fast-fail/5xx-retry 同名 | **真重复**：三 fetcher 均经共享 `_policy_get`（universe.py:64）→ HttpRequestPolicy；test_http_policy.py:93/:132/:151 已直接钉共享机器（:93 指数 backoff、:132 4xx 零 sleep、:151 上界） | 197L | 参数化合并：保留 1 份 fetcher wiring 证明（钉住各自 retries=4/backoff=4/linear 实参）+ 共享行为归 test_http_policy 直测；预计可减 **≈90-130L**，用例数减 6-8（披露）。 |
| B'-3 | daily_index ↔ 13g 解析五连测 | test_stakes_13d_daily_index.py:43-99（49L）↔ test_stakes_13g.py:77-122（38L），五名全同 | 镜像（产品 twin：parse_daily_13d ↔ parse_daily_13g，无共享实现） | 87L | 随产品 twin 合并参数化；单独删=降一边守卫，禁。 |
| B'-4 | phase runner 三联测 | test_phase_c_run.py:62-160（33L）+ test_phase_d_run.py:48-98（44L）+ test_phase_e1_run.py:41-99（41L）+ haircut 双份（phase_b_controls.py:66-79（14L）↔ phase_c_run.py:165-176（12L）） | 镜像（产品 twin：phase_c/d/e1 各自 build_config/commit_config；haircut_table 在 phase_b_run.py:173 与 phase_c.py:254 两份拷贝） | 170L | 同上——脚本三联测各钉各 phase 的 phase 字段实参（c_run :67 隐含、d_run :59 `phase=="D"`），非纯重复。 |
| B'-5 | model card ↔ inventory LF/sig 双份 | test_model_card_contract.py:327-407（17L）↔ test_model_inventory_contract.py:364-423（24L），两名全同 | 镜像（同文件内双守卫点：panels_model.py:149 与 :600 两个 raise 位各被一份测试钉住） | 41L | 可参数化为一名×2 实参（各守卫点保一位）；微收益。 |
| B'-6 | ValidationKind enum 双份 | test_trial_intent.py:624-630 ↔ test_validation_manifest.py:64-69 | 镜像（产品 twin：validation_manifest.py:38 ↔ trial_intent.py:42 两个 enum） | 10L | 随产品收敛。 |
| B'-7 | **property ↔ 旧单测重叠**（任务点名项） | test_property_cv_fold_coverage.py（210L：P1 hygiene :93-165、确定性钉 :168-209）↔ test_cv.py:139-255 kfold 块（86L：never_splits_a_group/each_group_once/no_overlap ↔ P1；empty_folds_accounted ↔ P2；strict_env_raises ↔ P3） | **同对象真重叠**：两者同测 `purged_group_kfold_splits`；property 面 = 随机 boards 的同一不变量，单测面 = 固定面板逐条断言。差异面：单测 :171 cross-fit 非时序性质 property 未覆盖 | 86L | **豁免④压倒合并**：PBT-24 登记册 Top10 序 7（reports/design/2026-12-10-pbt-registry-draft.md:449），EXP-4c 172/480 反例锚。P2/P3 的 property 版随机化强于单测固定板；若主会话裁决合并，删 test_cv.py:139-255 单测保 property（-86L）需先登记覆盖降级（固定板逐条断言→随机板）。 |
| B'-8 | empty_panel_is_safe | test_anomaly_audit.py:142 ↔ test_strategy_returns.py:97 | 平行（不同函数） | — | 无动作。 |
| B'-9 | future_truncation_invariance | test_ff5_exposures.py:149 ↔ test_ranking_contract.py:491 | 平行（rolling_factor_exposures ↔ ranking bin edges；同一 PIT 不变量命名碰撞） | — | 无动作；登记命名碰撞防误判。 |
| B'-10 | singleton_sic_group_is_nan | test_peer_momentum.py:43 ↔ test_propagation.py:40 | 平行（peer_momentum_panel ↔ propagate_panel） | — | 无动作。 |

**B' 小结**：surface 合计 ≈ 671 行；镜像双写 6 簇（B'-1/3/4/5/6 ≈ 388L）**合并前置条件是产品码 twin 收敛**（属 src/ 面工程，超出本轮令）；真重复 2 簇中 B'-2 可独立施工（≈90-130L）、B'-7 被豁免④压倒。本轮净删 0。

---

## C' 批：死 fixture + 死断言辅助 —— **3 条，56 行**

核查口径：fixture = `@pytest.fixture` 且非 autouse 且文件内 token 数==1（仅 def 行）且无 `usefixtures`/`getfixturevalue`/跨测试 import 消费（全仓 rg + AST 双核）；helper = module-level def 且全仓 live .py token 计数==1。autouse 陷阱已排除（test_net_cost.py:19 / test_net_cost_sweep.py:22 的 `set_seed` 与 test_causal_broadcast.py:160 为 autouse=消费即存在）。

| # | 位置 | 符号 | 行数 | 证据 |
|---|---|---|---|---|
| C'-1 | `tests/test_forward_dashboard.py:31-44` | fixture `sample_summary_unpublishable` | 14 | 文件内 token==1；文件内 unpublishable 场景已由 `test_forward_kpi_publishable_threshold`（:70-100）**内联构造字典**（below/above 双分支）——fixture 是该测试改写前残留。非 autouse、无 usefixtures。 |
| C'-2 | `tests/test_chronological_oracle.py:55-78` | `_make_unresolved_label_panel` | 24 | 全仓 token==1。**独立旁证**：docs/code-review/commits/af7d6739…:35 已判定死码并注明根因——「未解析标签场景，NaT 测试（:380 illegal_unresolved_label）实际内联构造了自己的数据」。 |
| C'-3 | `tests/test_chronological_oracle.py:160-177` | `_make_monthly_group_panel` | 18 | 全仓 token==1；同上 code-review 旁证「月度组场景，无任何测试引用」（组场景测试各自内联 `to_period("M")` 构造）。 |

**豁免核查（每条必过）**：① CI/lane/契约引用：两文件均不在 GATE_TEST/GATE_TEST_2/3、evidence_refresh、runbook 引用面（rg 零命中）；handoff/ops-local-refresh 无 `文件:行` 锚（anchor_guard 扫描域仅两 ledger，实测 154 锚无一指向这三文件）。② mark 回归钉：三符号无装饰器、无 mark。③ local-artifact：无涉。④ record-once/PBT 新面：无涉。⑤ 历史文档 ：57-80 行号提及仅存在于 code-review 历史记录（非 ledger、非守卫域）。

**类内零引用方法 5 个**（`raise_for_status` ×4、`create` ×1，位于 test_event_text/test_event_vector/test_http_policy_adapters/test_property_fetcher_exit_semantics/test_universe_ext 的 fake 对象）——**豁免**：这是被测代码按鸭子类型调用的 fake 协议面，删除即静默改变 fake 行为（`raise_for_status` 是 requests 错误语义的模拟点）。

**C' 验证协议**：
1. 定向：`uv run pytest tests/test_forward_dashboard.py tests/test_chronological_oracle.py -q` → RC=0，用例数 **5+21=40 不变**（删 fixture/helper 不动收集面）。
2. `uv run pytest --collect-only -q` → 总数 **2803 不变**（披露：零变化是本批的预期，不是异常）。
3. `uv run ruff check` + 双 guard（anchor_guard 基线 152 hit/0 drift/2 pre-existing lost——删除不改锚位；comment_hygiene_guard 基线 0）。
4. `git diff --stat` 仅两文件、−56 行。

---

## D' 批：慢测试僵尸 —— **0 条僵尸测试；2 条失效 skip 守卫分支（6 行）**

装饰器级 skip/xfail 全仓 **0**（唯一模块级 mark 变量 `_needs_syncer` = ops_freeze_deploy.py:107 的 robocopy/rsync 工具门控——合法环境门）。全部 9 处内联 `pytest.skip` 逐一对照现状：

| 位置 | 理由 | 现状判定 |
|---|---|---|
| test_ic_deciles.py:254 | local-artifact contract（frozen scores + US panel） | 豁免③，设计使然 |
| test_model_inventory_contract.py:678、:806 | local-artifact（committed inventory 对账 gitignored frozen 树） | 豁免③ |
| test_evidence_matrix_manifest.py:137 | local-artifact（differential.json） | 豁免③ |
| test_phase_dossier_meta.py:165 | local-artifact（phase dossier HTML） | 豁免③ |
| test_news_feed.py:420 | real cache not present（hermetic/CI） | 豁免③类（数据在场门控） |
| test_data_snapshot_and_mintrl.py:87 | mintrl payload not present（research-machine artifact） | 豁免③类 |
| **test_e3_forward_trigger.py:265-267、:277-279** | **"Config file not found (not created yet)"** | **失效守卫**：`config/e3_live_contracts.yaml` 已入库（git ls-files 实证；owner ratified 2026-08-03 D2）——skip 分支在一切 checkout 上恒为假，测试恒真跑。**非僵尸测试**（测试活着且在跑），仅守卫分支 2×3 行成死分支。 |

**D'-1/D'-2**：删除上述 6 行守卫分支（`if not config_path.exists(): pytest.skip(...)`）。**注意**：若业主倾向保留「config 可移走时的防御」，可转豁免登记不删——两条路均合法，默认建议删（守卫的存在理由即「尚未创建」已成伪命题，留着误导读者以为文件可选）。

**billing/CI 类属环境门控不在此列**（任务令明文）：test_ops_freeze_deploy syncer 门控、news_feed/mintrl 数据在场门控均属此类，全部豁免。

**D' 验证协议**：定向 `uv run pytest tests/test_e3_forward_trigger.py -q` → RC=0，14 用例不变；collect-only 2803 不变；ruff + 双 guard。

---

## 豁免清单（本轮全部核实，未删一字）

| 类 | 明细 |
|---|---|
| ① CI/lane/契约引用 | test_web_terminal_data.py + test_knowledge_shelf_panel_contract.py（refresh-terminal-data.yml:370 + ops_local_refresh.py:64-69 GATE_TEST/2 + CI deselect `test_ledger_append_only_not_mutated_by_export`）；test_research_dossier_pipeline.py + test_evidence_matrix_manifest.py + test_evidence_matrix_panel_contract.py（GATE_TEST_3 + evidence_refresh.py:58-62）；test_ops_local_refresh.py / test_ops_fastpath_triage.py / test_ops_deadman.py / test_ops_freeze_deploy.py（docs/ops-local-refresh.md:600/:609 + handoff:2861/2914/2916 运行面锚）；test_anchor_guard.py（65 处文档引用）；被测码 docstring 反锚：test_alignment.py（alignment.py:13、market_state.py:5）、test_xml_guard.py（_xml_guard.py:4）、test_monthly_review_propose.py（auto_decidable_readout.py:18、monthly_review.py:81）、test_monthly_review_order_probe.py（monthly_review.py:1515 byte-pin 声明）、test_record_once.py（frozen_sigs.py:15、code_identity.py:38） |
| ② mark 回归钉 | PBT 登记册 6 模块 21 测试（test_property_anchor_semantics / cv_fold_coverage(PBT-24 序 7) / fetcher_exit_semantics / fingerprint_equivalence / live_gate_clean_tree / run_dir_uniqueness；conftest hypothesis profile 即其基座）；test_record_once.py T1-T12（handoff:3082-3086 record-once S6 矩阵）；test_ops_fastpath_triage.py 首轮实弹回归钉（handoff:2914）；test_comment_hygiene_guard.py（门禁自测） |
| ③ local-artifact skip（设计） | 上表 5 处 local-artifact + 2 处数据在场门控 + ops syncer 工具门控 |
| ④ record-once / PBT 新面（12-10/12-11 刚落地，零触碰） | test_record_once.py（520L）、tests/test_property_*.py 全部、test_guard_twin_equivalence.py（134L，一轮 B-1 钉，12-11 当日） |
| ⑤ fake-object 协议面 | 5 个零引用类方法（raise_for_status ×4 / create ×1）——被测码鸭子类型调用点，非死码 |
| ⑥ 镜像双写测试（B' 不删理由） | 6 簇镜像测试的「重复」是产品 twin 的忠实倒影；单独删测试=静默卸载一边守卫 |

---

## 验证协议总纲（任一批施工时）

1. **定向套件**（批内逐项列于各批，RC=0 + 用例数披露）→ 2. `uv run pytest --collect-only -q`（总数披露：C'/D' 预期 2803 不变；B'-2/B'-7 若施工则披露减量与理由）→ 3. `uv run ruff check` → 4. 双 guard（anchor_guard 基线 hit=152/drifted=0/lost=2〔pre-existing〕；comment_hygiene_guard 基线 0）→ 5. 零 ledger 追加、零 frozen 触碰、零 state 覆写；纯测试面删除不触发 config_committed（无 frozen 配置变更）。

---

## 诚实核算：「删一半」可达性

- **本轮高置信可减合计：62 行**（C' 56 + D' 6）≈ **tests/ 面的 0.10%**（全仓 Python 面 136,366 行的 0.045%）。
- **可选施工**（业主裁决后）：B'-2 参数化合并 +≈90-130 行（tests 面 +0.15~0.21%，用例数 −6~8）；B'-7 合并 +86 行（需先登记覆盖降级，与豁免④冲突，默认不动）。
- **B' 其余 4 簇（≈388L surface）合并前置条件在 src/ 面**（产品 twin 收敛），测试侧单独无动作。
- **结论：tests/ 面「删一半」（≈31,000 行）不可达，差距三个数量级。** 结构性原因：2,706 个测试函数 = pytest 收集面（消费即存在）；76 fixture 中 73 活跃（3 autouse + 消费面完好）；417 helper 中仅 2 死；skip 全部是环境门控设计；跨文件同名 30 个中 24 个是产品 twin 的镜像或平行覆盖——**删它们不是减码而是降覆盖**。与一轮 Python 面结论同构：本仓已在 12 轮迭代中完成事实减码，剩余为有意载荷（回归钉/契约测试/预注册守卫），不是债。

## Top10（按可减/重叠权重）

| 序 | 项 | 批 | 行 |
|---|---|---|---|
| 1 | test_chronological_oracle.py `_make_unresolved_label_panel`（:55-78，code-review 旁证） | C'-2 | 24 |
| 2 | test_chronological_oracle.py `_make_monthly_group_panel`（:160-177，同上旁证） | C'-3 | 18 |
| 3 | test_forward_dashboard.py fixture `sample_summary_unpublishable`（:31-44，被内联重写取代） | C'-1 | 14 |
| 4 | test_e3_forward_trigger.py :265-267 失效 skip 守卫（config 已入库） | D'-1 | 3 |
| 5 | test_e3_forward_trigger.py :277-279 失效 skip 守卫 | D'-2 | 3 |
| 6 | stakes/13d/13d_efts/form_ipo 重试行为三写（共享 `_policy_get` 已有直测）——可参数化合并 | B'-2 | surface 197 / 可施工 90-130 |
| 7 | test_cv.py:139-255 kfold 块 ↔ PBT-24 property 重叠 | B'-7 | surface 86（豁免④压倒，默认不动） |
| 8 | daily_index ↔ 13g 解析五连测（产品 twin） | B'-3 | surface 87（前置在 src/） |
| 9 | assert_no_outcome_fields 双 twin 五连测（产品 twin） | B'-1 | surface 80（前置在 src/） |
| 10 | phase runner build/commit/synthetic 三联（产品 twin） | B'-4 | surface 170（前置在 src/） |

## 附：普查方法可复现性

- AST 遍历：module-level FunctionDef/AsyncFunctionDef/ClassDef + 装饰器名解析（fixture/autouse/given/parametrize/validator 判别）+ end_lineno 行 span。200 文件全量，无抽样。
- 引用计数：全仓 live .py（tests+src+scripts+dashboard+web/src）token Counter；「死」判据 = 全仓计数−同文件计数 ≤ 0 且同文件 ≤ 1（字符串内出现亦计入——保守方向，天然覆盖 monkeypatch 字符串目标与 `__all__`）。
- fixture 判据补充：autouse 三处人工复核豁免（`set_seed` ×2、causal_broadcast :160）；`usefixtures`/`getfixturevalue` 全仓零命中；conftest 无 fixture（仅 hypothesis profile 注册）——fixture 作用域天然文件局部，跨文件消费不存在。
- 陷阱登记（防后人误判）：①fake 对象的 `raise_for_status`/`create` 是被测码鸭子类型面（豁免⑤）；②同名测试跨文件 ≠ 重复——须先核产品侧是 twin 还是同函数（B' 三分类判据）；③tests/fixtures/ 两个目录均活跃（aionis-data ← test_aionis_data_client.py:21；llm_replay ← test_extraction_replay.py）；④anchor_guard 扫描域仅两 ledger，code-review 历史 ：行 提及非守卫域。
- 收集口径：`uv run pytest --collect-only` 2803 collected / 0 errors（2026-12-11 实测）；定向窗口 forward_dashboard(5)+chronological_oracle(21)+e3_trigger(14)=40。
