# 变形关系模块·历史 Bug 变异回注审计（2026-12-13）

- **性质**：把登记册（`reports/design/2026-12-10-pbt-registry-draft.md`）中已修复的标志性历史 bug 一次性回注到修复前态（scoped：只动该修复触碰的路径），跑**全套属性测试套件**，验证每只历史 bug 是否被至少一条属性测试抓红。幸存者=保护缺口，逐条列出。
- **判定被测面**：`tests/test_property_*.py` 全量 **18 模块 / 55 测试**（13 既有属性模块 + 本批 5 个变形关系模块，`ls tests/test_property_*.py` 实测 18 个文件；基线跑 55 passed）。
- **杀灭判据**：回注后属性套件中**任一模块红**（pytest `FAILED` 或 `ERROR`）即杀灭；全绿=幸存者。非属性套件的反应**未测量、不作杀灭依据**（按任务协议，本 harness 只跑属性面）。
- **铁律遵行**：零 commit / 零 `git add`；`runs/ledger.jsonl`、frozen configs、预注册文档、`scripts/phase_*` 零触碰（mutant 路径表启动时断言不含受保护前缀，脚本 `_assert_safe_paths`）；每次回注后 `git checkout HEAD -- <paths>` 还原并以 `git status --porcelain --untracked-files=no` 为空自证；零网络；零凭据。

---

## 一、方法与命令实录

1. **选样**：登记册 55 坑 + `git log`/`git show --stat` 考古，选 10 只**有明确修复 commit** 的标志性 bug。两个登记册坑因**无源码修复 commit 可回注**被诚实排除：PBT-13 pass2 单例（登记册明记「修复：无」，只有结构注记）与 PBT-51 重复键爆炸（守卫断言先于事故存在，bug 在数据侧，无前态源码可回注）。
2. **回注**：两种 scoped 模式——
   - `reverse`：`git show <fix> -- <paths> | git apply -R --whitespace=nowarn`（精确移除该修复的 delta，保留后续演进）；用于补丁仍干净适用的 6 只。
   - `prefile`：`git checkout <fix>^ -- <paths>`（该路径的忠实历史前态）；用于文件深度漂移致反向补丁冲突的 4 只（`git apply -R -3` 预检会留冲突标记，弃用）。
   - 可行性预检：`git apply -R --check` 逐只预跑（本会话实录：6 OK / 4 FAIL→prefile）。
3. **全套件执行**：`uv run pytest tests/test_property_*.py --tb=no -q -rEf`（任务原文的 `tests/test_property_` 字面量不是合法 pytest 路径参数，用 shell 通配等价实现**同一被测面：全部 18 属性模块**）。
4. **自动化**：全部经 `tests/counterexamples/reinject_nightly.py`（不在 pytest 收集面：文件名无 `test_` 前缀，工作仅在 `__main__`）——`uv run python -I tests/counterexamples/reinject_nightly.py` 一条命令完成 回注→全套件→还原→自证→JSON 结论；还原留脏立即 abort（rc=3）。

**战役实录**（两段，逐行留痕）：
- 第一段（全量）：`[baseline] rc=0 red=none` → M01–M06 逐行完成。M07 回注后**外部终止**战役进程（环境回收后台任务，非脚本故障）；当时工作树仅残留 `M scripts/replay_blackbox.py`（M07 回注态），`git checkout HEAD -- scripts/replay_blackbox.py` 还原后 status 空自证。脚本自身守卫在 M01–M06 每步均已验证还原干净（否则即 abort），故前 6 只结果不受影响。
- 第二段（续跑）：给脚本加 `--mutant M07,M08,M09,M10 --skip-baseline` 续跑模式（默认行为不变），4 只逐行完成，`restored_clean: true`。

---

## 二、杀灭率表（10 mutants）

| ID | 历史 bug | 登记册坑 | 修复 commit | 回注模式 | 杀灭? | 红的属性模块 | 杀灭类型 |
|---|---|---|---|---|---|---|---|
| M01 | 轮 97 GBK：导出链裸 locale 编码边界，一夜三型崩溃 | PBT-01（A） | `064a9d885e` | prefile | **否（幸存）** | —（全绿） | — |
| M02 | 轮 98 bare NaN/Infinity 入 JSON（09-11 publish 事故） | PBT-02（B） | `bb005d0bd1` | prefile | **否（幸存）** | —（全绿） | — |
| M03 | Alpaca volume `except: pass` 吞 provider 故障 + extract.py LLM 失败零计数 | PBT-07（C） | `4812592711` | reverse | **否（幸存）** | —（全绿） | — |
| M04 | theme_etfs dated-URL 升序探测对上游迁移盲（Global X 静默两月） | PBT-09（C） | `dc444ea99f` | reverse | **否（幸存）** | —（全绿） | — |
| M05 | 损坏缓存 1 字节截断炸全导出链（SOXX 2026-12-11） | PBT-56 | `ace844a68d` | reverse | **是** | `test_property_corrupt_cache_resilience.py` | 断言/raise 级：裸 `RuntimeError: no 'Fund Holdings as of' date line`（`src/aionis/ingest/theme_etfs.py:197`）逃逸导出链；属性测试 + SOXX 事故锚双红（单模块复核实测） |
| M06 | CV 空 fold 静默 continue→覆盖行蒸发（EXP-4c 172/480） | PBT-24（G，INV-14） | `4795bffb2a`（cv.py 片） | prefile | **是** | `test_property_cv_fold_coverage.py` | import 级：`ImportError: cannot import name 'STRICT_EMPTY_FOLDS_ENV'`（`tests/test_property_cv_fold_coverage.py:48`；单模块复核实测；语义断言因收集中止未执行到） |
| M07 | run_ts 同秒碰撞毁已答月档案（INV-19b） | PBT-17（F） | `4795bffb2a`（replay_blackbox 片） | reverse | **是** | `test_property_run_dir_uniqueness.py` | 运行时级：`AttributeError: module 'replay_blackbox' has no attribute 'uuid'`（4 测试全红，单模块复核实测；认领 API 本体被移除，钉在 API 接缝响亮红） |
| M08 | 8 家 fetcher total-failure 照样 exit 0（INV-05，theme_etfs 静默两月实证） | PBT-29（H） | `4795bffb2a`（8 fetcher 片） | reverse | **是** | `test_property_fetcher_exit_semantics.py` | 断言级：8 个 exit 三分性测试全 FAILED（main() 回 None=exit 0；含 `test_theme_etfs_total_outage_anchor_is_red` 历史反例锚；单模块复核实测） |
| M09 | record-once 覆写守卫缺失：同 sig 静默覆写冻结 artifacts（INV-03 HIGH） | PBT-46（K） | `fe820b4835`（**仅 src/results.py 片**） | reverse | **是** | `test_property_commit_before_result.py` | import 级：`ImportError: cannot import name 'ResultsOverwriteRefused'`（`tests/test_property_commit_before_result.py:65`；单模块复核实测） |
| M10 | 空窗语义假阴：earnings_8k_empty 把真空窗当可放行（round 248 fail-closed） | PBT-06（C） | `6caa567927` | prefile | **否（幸存）** | —（全绿） | — |

**杀灭率：5/10 = 50%。**（`mutantsInjected=10, killed=5, survivors=5`）

杀灭类型分布：断言/raise 级 2（M05/M08）+ 运行时 API 接缝级 1（M07）+ import 级 2（M06/M09）。两条 import 级红是**响亮红**（钉模块对被测面新契约符号的模块级导入），但语义层断言未及执行——如实注记，不是伪造的语义验证。

---

## 三、幸存者清单（保护缺口，5 条）

1. **M01（轮 97 GBK）幸存——PBT-01 钉的齿牙与本修复本体错位**。`064a9d885e` 的修复本体是 `export_terminal_data.py` 等 4 文件的 `read_text(...)` → `read_text(encoding="utf-8")` 转换（`git show` 实测：无一处 `open()` 位点变化），而 `test_property_utf8_export_contract.py` 的静态齿牙=**裸 `open()`/`Path.open()` AST census**（`_BARE_OPEN_CENSUS`，模块 docstring :44-48 明文把 `read_text`/`write_text` 排除在钉外）；P1–P3 性质测的是 stdlib 行为，与源码回注无关；且无属性模块导入导出链本体。**缺口**：导出链真实写路径在敌意 locale 下的字节恒等性无性质钉（现仅常规套件 `test_ops_local_refresh.py` 的 GBK 字样钉承载，不在本套件）。
2. **M02（strict-JSON NaN 门）幸存——`strict_json_scan` 无任何属性级再钉**。回注移除 `scripts/ops_local_refresh.py` 的 NaN 拒绝门后全绿：变形关系模块的 JSON 策略域**显式排除 NaN**（`test_property_metamorphic_json_reserialize_identity.py:77` `allow_nan=False`；`test_property_utf8_export_contract.py:117` 同），无属性模块导入/调用 `strict_json_scan` 或重钉 `parse_constant` 拒绝语义。**缺口**：NaN→拒绝门只有常规套件钉（`test_ops_local_refresh.py`），属性面（值域爆炸扫 exporter 面，登记册 PBT-02 草案）未落地。
3. **M03（Alpaca/LLM 静默吞异常）幸存——`market.py`/`extract.py` 零属性触点**。反向移除 narrowed-except+failed/rate_limited 计数披露后全绿：18 属性模块无一导入 `aionis.ingest.market`/`aionis.extraction.extract`（逐一 grep 导入面实测）。**缺口**：登记册 PBT-07 的「失败必入披露面 + 成功/失败计数守恒（sum=attempt 数）」性质未落地。
4. **M04（theme dated-URL 探测序）幸存——PBT-09【无钉】状态维持**。降序探测恢复逻辑（`dc444ea99f`，`_gx_candidate_dates`/`_resolve_file`→tuple）回退后全绿：`test_property_corrupt_cache_resilience.py` 钉的是解析器单源恒等+损坏韧性（不涉探测序）；`test_property_fetcher_exit_semantics.py` 对 theme 的测试在脚本层 mock `fetch_all`，探测内部不可见。**缺口**：模拟上游漂移族（升/降/穿插/缺失月布局）下探测收敛性质的 hermetic 落点缺位（登记册明记【无钉】，本审计实证该缺口为真）。
5. **M10（空窗语义 fail-closed）幸存——forward readiness 零属性触点**。`6caa567927` 前态回注后全绿：无属性模块导入 `aionis.ingest.forward.*`/`stakes_13d`。**缺口**：登记册 PBT-06 的「合法空窗→info ∨ 真采集失败→fail-closed，两者不互相冒充」密度连续谱性质未落地。

---

## 四、诚实边界（全部如实注记）

- **prefile 混淆注记**：M02 的 `bb005d0bd1^` 前态天然含 M01 前态（轮 97<轮 98）；M06 的 `4795bffb2a^` 前态连带回退 `50de8f6a76` 减码二轮对 `cv.py` 的后续演进；M10 前态连带 `stakes_13d.py` 的后续无关演进。prefile=路径的忠实历史前态（任务定义的 scoped checkout 语义），delta 归因以上表「回注模式」列明示。
- **M09 范围注记**：`fe820b4835` 同批触碰 `scripts/phase_*_run.py`（×4）与 `runs/ledger.jsonl`（+4 行）——均为受保护面，**不回注**；M09 仅回注 `src/aionis/reporting/results.py`（覆写守卫本体）。record-once 的 script 侧接线性质因此未测，缺口归入 PBT-46 剩余面而非本审计新增。
- **非属性反应未测量**：回注必然使常规套件（如 `test_ops_local_refresh.py`、`test_theme_etfs_fetch.py`、`test_record_once.py` 520 行）红；按任务协议只统计属性套件反应，其余未跑、不作杀灭依据。
- **harness 中断实录**：第一段战役在 M07 套件运行中被环境终止（非脚本缺陷）；残留回注态已还原并 status 自证；M07–M10 经续跑模式完成，结论合并。
- **任务原文命令形态**：原文 `uv run pytest tests/test_property_ -q` 的路径字面量非法（pytest 会报 file or directory not found）；实际执行 `uv run pytest tests/test_property_*.py --tb=no -q -rEf`（同面：18 模块 55 测试全量）。
- **排除候选**：PBT-13（pass2 单例）与 PBT-51（重复键爆炸）无源码修复 commit，无「修复前态」可回注，如实排除（见第一节）。`97191eed0a`（Tiingo/Alpaca +0/N）与 `4812592711` 同文件同类，为避免同文件两 mutant 互相污染归因，取后者回注。

## 五、结论

- **杀灭率 50%（5/10）**：显示面/幂等/监控三分性三类已钉坑（PBT-56/24/17/29/46）全部被其属性模块抓红——5 个新变形关系模块与既有属性模块对「修复引入的新契约面」保护有效。
- **幸存 5 条即 5 个真实保护缺口**（§三）：共性=被回注的坑**本体不在任何属性模块的导入面或策略域内**。属性套件对「修复前已存在、由常规测试承载」的坑（GBK read_text 面、strict-JSON 门、market/extract 静默失败、上游探测序、空窗 fail-closed）结构性失明。按登记册 P2 清单，这 5 面正是【无钉】/【半钉】残余（PBT-07/09 增值面、PBT-01/02 属性化增量、PBT-06 增量）——本审计以 10 只实证把它们从「登记推断」升格为「实测缺口」。

## 六、产物

- 夜间复跑脚本：`tests/counterexamples/reinject_nightly.py`（一条命令：`uv run python -I tests/counterexamples/reinject_nightly.py`；支持 `--mutant M0X,M0Y` / `--skip-baseline` / `--baseline-only` / `--json PATH`；ruff 全净；本会话经它执行了全部 10 只回注）。不在 pytest 收集面。
- 本报告：`reports/audits/2026-12-13-mutant-reinjection.md`。
- 工作树终态：零 tracked 改动（`git status --porcelain --untracked-files=no` 为空，战役后复跑基线 55 passed 全绿）。
