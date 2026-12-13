# PBT 红绿配对审计——tests/test_property_*.py 13 模块对历史修复的前态复跑（2026-12-13）

- **性质**：红绿配对审计（考古员产出）。对既有属性测试逐模块定位其登记册坑 ID 指认的历史修复 commit，scoped checkout 前态（`git checkout <fix>~1 -- <该修复触碰的 src 路径>`）后复跑该属性模块，判定 **red**（对历史 bug 跑出红）/ **green**（对 bug 也绿=装饰性）/ **no-prefix**（现测试 import 前态不存在的符号，无法对前态执行；或无可定位前态=none-found）。
- **登记册**：`reports/design/2026-12-10-pbt-registry-draft.md`（§十六钉状态总更新为准）。
- **基线**：HEAD 上 13 模块全量 `uv run pytest tests/test_property_*.py -q` → **49 passed**（rc=0，实测）。此后每次实验后逐一 `git checkout HEAD -- <路径>` 恢复并 `git status` 自证；终态 `git diff --cached` 与 `git diff HEAD` 均空（0 行）、暂存区空——主树零残留。
- **执行命令口径**：一切经 `uv run pytest`；scoped checkout 只触碰该修复触碰的 src 路径（fix 内新建文件以前态不存在=工作树临时移除后原样恢复，`git checkout HEAD -- <路径>` 逐字还原并核回）。

## 主表（逐行=模块 / 坑 / 修复 commit / 前态 SHA / 判定 / 证据摘要）

| # | 模块（tests/） | 坑 | 修复 commit | 前态 SHA（复跑基面） | 判定 | 证据摘要（scoped 复跑实测） |
|---|---|---|---|---|---|---|
| 1 | `test_property_fetcher_exit_semantics.py` | PBT-29 | `4795bffb2a` | `4795bffb2a~1` | **red** | 8 家 fetcher 脚本 scoped 前态下 **9/9 全红**：theme/ark 全败矩阵 main() 返回 None≠1；total-outage 确定性锚 `test_theme_etfs_total_outage_anchor_is_red` 红=2026-10 Global X 迁移两月静默事故形态逐字复现 |
| 2 | `test_property_corrupt_cache_resilience.py` | PBT-56/58 | `ace844a68d` | `ace844a68d~1` | **red** | 2/4 红：损坏缓存（含 1 字节 SOXX 锚 `test_one_byte_sox_incident_anchor`）在前态 `export_theme_etfs` 处 `RuntimeError("no 'Fund Holdings as of' date line")` 裸炸导出链，never-raise 命题破；PBT-58 单源/纯函数两臂绿（解析器复用先于本修复已存在） |
| 3 | `test_property_pit_tiebreak.py` | PBT-26 | `6e9b3edfb5` | `6e9b3edfb5~1` | **red** | 1/4 红：`test_tie_stability_contract_gap_record` 端到端 INV-17 oracle 破——面板得 **116.0 ≠ 成文 119.0**（不稳定 quicksort 打乱 tie 组，即修复 commit 所记 hypothesis 17 行实测反例形状逐位复现）；其余 3 条普遍不变量（untied 精确映射/tie 塌缩/NaN 前缀）前态即绿，与登记册「全域钉」设计一致 |
| 4 | `test_property_anchor_semantics.py` | PBT-41 | `cc67ff83ac` | `cc67ff83ac~1` | **red** | 4/6 红：pre-v3 判定内核下 P5 散文影子串 / P6 span 换位重钉 / P7 同词面重复 / P8 全判据重钉保持四性质全红（API 签名兼容=行为级真红非导入错）——G-02 三反例类均被 v3 内核性质捕获 |
| 5 | `test_property_utf8_export_contract.py` | PBT-01 | `064a9d885e` | `064a9d885e~1` | **green（装饰性）** | 6/6 全绿。P1-P3 钉的是 Python stdlib 不变量（ensure_ascii/字节往返/GBK 响亮）+`export.common._stamp`（A6 拆分后模块，该修复未触碰）；P4 裸 `open(` 普查在前态四文件**零新增**（`git show 064a9d885e~1:<4 文件>` 实测无裸 open——轮 97 实伤面=裸 `read_text()`×21+PYTHONUTF8=1 注入，而 P4 明文不数 read_text）。⇒ 本模块对轮 97 历史 bug 不构成红：见「结论与建议」 |
| 6 | `test_property_cv_fold_coverage.py` | PBT-24 | `4795bffb2a` | `4795bffb2a~1` | **no-prefix** | 收集期 `ImportError: cannot import name 'STRICT_EMPTY_FOLDS_ENV'`（`git show 4795bffb2a -- src/aionis/eval/cv.py` 实证该常量+`cv_empty_folds_dropped` 事件为修复本体新引）——现测试 import 前态不存在符号，如实 no-prefix |
| 7 | `test_property_run_dir_uniqueness.py` | PBT-17 | `4795bffb2a` | `4795bffb2a~1` | **no-prefix** | 4/4 运行期 `AttributeError`（`rb._claim_run_dir`/`rb.uuid` 均为修复新增；前态 replay_blackbox 无此符号）——属「import 前态不存在的符号」的运行期形态，如实 no-prefix |
| 8 | `test_property_commit_before_result.py` | PBT-49 | `fe820b4835` | `fe820b4835~1` | **no-prefix** | 收集期 `ModuleNotFoundError: aionis.eval.ledger_anchor`（修复新建模块；前态树以工作树临时移除三新文件忠实复现后实测） |
| 9 | `test_property_env_fingerprint.py` | PBT-47 | `fe820b4835` | `fe820b4835~1` | **no-prefix** | 同前态基面，收集期 `ModuleNotFoundError: aionis.eval.ledger_anchor`（canonical_config_sha256 在新模块内） |
| 10 | `test_property_sig_code_identity.py` | PBT-46 | `fe820b4835` | `fe820b4835~1` | **no-prefix** | 同前态基面，收集期 `ModuleNotFoundError: aionis.reporting.code_identity`（修复新建模块） |
| 11 | `test_property_lane_order_freshness.py` | PBT-57 | `a5d126ea8b`（evidence_refresh 新建）+`ace844a68d`（实操批，未触写入器） | `a5d126ea8b~1` | **no-prefix** | 前态下 P1-P4（manifest 写入器新鲜度语义）**绿**——写入器与生俱来正确、登记前从未坏过（历史仅 feat S1/M3+减码 move）；P5 lane 接线钉 `FileNotFoundError`=`scripts/evidence_refresh.py` 为修复新建入口（现测试 importlib 引用前态不存在模块） |
| 12 | `test_property_live_gate_clean_tree.py` | PBT-35 | 修复面在测试侧（`c7925543bf` 幻钉钉回+`bfd3ea6b26` G-06 fail-closed，均只触 `tests/test_web_terminal_data.py`/docs，`git show --stat` 实证） | `none-found` | **no-prefix** | 模块零 src 符号引用（throwaway git repo+重钉协议镜像内核，守卫即测试模块自身）——不存在可 scoped checkout 的 src 前态，红绿二分对此模块不可构造，如实 none-found |
| 13 | `test_property_fingerprint_equivalence.py` | PBT-32 | 无（PBT-32 为登记**风险**：pop 集双写漂移，从未有落地代码修复；两指纹函数历史仅 `71941f279e` perf+`419d053144` move-only） | `none-found` | **no-prefix** | 无可定位历史修复=无前态可复跑；模块本身即该坑的修复载体（登记册 §十六：P1 批钉入） |

## 红率与装饰性清单

- **红率 = 4/11**（可定位前态的 11 个模块中 4 个对历史修复跑出红：#1 fetcher、#2 corrupt-cache、#3 pit-tiebreak、#4 anchor；green 1 个；no-prefix 6 个，其中 2 个 none-found）。
- **装饰性清单（对历史 bug 也绿）**：`tests/test_property_utf8_export_contract.py`（PBT-01）。
- **红模块名单**：`test_property_fetcher_exit_semantics.py`、`test_property_corrupt_cache_resilience.py`、`test_property_pit_tiebreak.py`、`test_property_anchor_semantics.py`。

## 结论与建议（诚实层）

1. **四红=四模块的真防波堤**：PBT-29/56/26/41 的属性测试对各自历史修复呈行为级红（含逐字历史事故锚），防回潮价值实证成立。
2. **PBT-01 模块装饰性判定的口径**：判定是「对登记册指认的历史修复（064a9d885e 轮 97 GBK）跑不出红」——它钉的是**未来的零新增裸 open 回潮**与 **stdlib 层 locale 无关构造**，而非历史伤口本身（裸 read_text 面+PYTHONUTF8 注入明文不在钉面）。它并非无用（前瞻绊线仍在），但按本审计口径如实列绿；若要真红化，需把 P4 普查面扩到「无 encoding 的 read_text/write_text 新增」或对 `ops_local_refresh.run_step` 的 PYTHONUTF8 注入做性质钉（登记册半钉清单 PBT-01 行原有意涵）。
3. **六个 no-prefix 的机制**：五个是「属性测试与修复同体/同批落地」（cv 事件常量、run_dir claim、record-once 三模块的新模块面、evidence_refresh 入口），测试引用的符号在修复中诞生，前态下不可执行——这类钉只能证明**当前语义**（基线绿），无法红绿证明「抓得住历史 bug」；一个（live_gate）是守卫即测试模块自身，无 src 面可退化。
4. **边界如实**：本次为 git-log+登记册双路定位修复 commit；执行环境 Windows+Git Bash+uv；全程零网络、零 commit、零 `git add`、ledger/frozen/预注册/phase_* 零触碰、主树恢复经 `git status`+双 diff 空自证。会话期间另有并行工作流的未跟踪文件出现（`tests/test_property_metamorphic_*.py` 五件、`reports/audits/2026-12-13-invariant-matrix.md`、`scripts/ops_local_refresh_hidden.vbs`）——非本审计产物，原样未动。
