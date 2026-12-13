# 变异杀灭率测定（2026-12-13）— 不变量矩阵 mechanism 行

- **输入**：`reports/audits/2026-12-13-invariant-matrix.md` 的 26 个 mechanism 行
  （OPS-INV-04/05/07/10/11/12/14/16/17/18/19/19b/20/21 + G-02/04/06/10 +
  RES-INV-01/03/04/05/09/14/16/22）；另按本轮 ask 的明示清单补测 G-07
  （`scripts/comment_hygiene_guard.py`，矩阵归类 wish）。共 **28 个测定行**。
- **方法**：手搓 harness（mutmut 不可用：`uv run python -c "import importlib.util;print(importlib.util.find_spec('mutmut'))"`
  → `None`，且无网络不可安装，如实注明）。仓库外沙盒副本：对每个机制组
  `git archive HEAD | tar -x` 到 `%TEMP%/aionis_mut/<组>`（17 棵树），
  树内 `git init + commit`（沙盒基础设施，主仓库零 add/commit）。
  每机制：在**机制被引行号区域**内用 tokenize+ast 生成文本级变异
  （`==↔!=`、`and↔or`、数值常量 ±1、`True↔False`、AST if 分支删除（force-False/force-True）、
  `not` 删除、`<↔<=`/`>↔>=`、以及少量定向字面量替换），
  每个变异先过 `compile()` 语法校验，逐个写入沙盒文件 →
  `uv run --no-sync --frozen pytest <该机制钉定测试文件> -x -q --tb=line`（cwd=沙盒根，
  `PYTHONPATH=<沙盒>/src` 覆盖 editable .pth；`UV_PROJECT_ENVIRONMENT` 指向仓库 .venv，零网络），
  **杀灭判据 = pytest 退出码 ≠ 0**（420s 超时按杀灭计；本轮实际 1 例超时，
  是 OPS-INV-07 的一例挂起变异，计入杀灭）。每变异跑完立即还原原文件并做
  sha256 双向校验（runner 断言 restore 成功）；跑毕全树 `git status` 复核零 tracked 改动。
- **套件**：一律取矩阵各行引用的钉定测试文件；三个重套件按矩阵引用的测试名做节点过滤
  （`test_property_sig_code_identity.py` 只跑 4 个引用测试、`test_determinism.py` 只跑
  `::test_compare_treatment_is_bit_deterministic`、RES-INV-05b 加 `test_results_ledger_index.py`）。
- **规模合规**：每机制 ≥15 个变异，或（区域位点不足 15 时）对小函数做位点穷尽并如实标注
  （OPS-INV-18：19 行两分支函数 9 位点含双向分支强制；OPS-INV-19b：39 行 try/except 函数
  9 位点；RES-INV-05a：3 行 sig 公式 3 位点；RES-INV-05b：append_ledger+commit_config
  锁步区 5 位点；G-10：写入几何 11 位点）。
- **G-06 方法特例**：该行机制本体就是 pytest 钉（fail-closed ledger digest pin），
  故变异对象为 **artifact**（runs/ledger.jsonl 的 15 种篡改：删行/换序/篡值/置空/删文件/CRLF/
  外来行等），杀灭者 = `test_web_terminal_data.py::test_ledger_append_only_not_mutated_by_export`。
- **判定语义**：幸存变异 = 「该测试套件杀不死这个变异」，即矩阵机制声明的**证伪候选**；
  其中一部分是绿路径等价变异（见逐条分类），不等于机制失效，但「哪个断言没长眼」逐条可读。

## 汇总表（28 行，全部基线绿 baseline_rc=0）

| 行 | 机制文件（变异对象） | 变异区域 | 套件 | 变异 | 杀灭 | 杀灭率 |
|---|---|---|---|---|---|---|
| OPS-INV-04 | scripts/ops_local_refresh.py | :218-246,:960-982 | tests/test_ops_local_refresh.py | 18 | 3 | 16.7% |
| OPS-INV-05 | scripts/theme_etfs_fetch.py | :26-80 | test_theme_etfs_fetch + test_property_fetcher_exit_semantics | 18 | 12 | 66.7% |
| OPS-INV-07 | src/aionis/ingest/_url_guard.py + http_policy.py | 全文件 | test_url_guard + test_http_policy + test_guard_twin_equivalence | 37 | 33 | **89.2%** |
| OPS-INV-10 | scripts/ops_local_refresh.py | :196-228,:960-982 | tests/test_ops_local_refresh.py | 18 | 5 | 27.8% |
| OPS-INV-11 | scripts/ops_local_refresh.py | :396-462 | tests/test_ops_local_refresh.py | 20 | 4 | 20.0% |
| OPS-INV-12 | scripts/ops_local_refresh.py | :292-326 | tests/test_ops_local_refresh.py | 18 | 12 | 66.7% |
| OPS-INV-14 | scripts/export/cli.py + runner.py | cli:74-95, runner:28-60 | **无套件**（矩阵自注无测试钉） | 16 | 0 | **0.0%** |
| OPS-INV-16 | scripts/replay_blackbox.py | :243-278,:700-710 | tests/test_replay_blackbox.py | 16 | 10 | 62.5% |
| OPS-INV-17 | scripts/replay_blackbox.py | :619-627,:676-684,:906-947 | tests/test_replay_blackbox.py | 20 | 7 | 35.0% |
| OPS-INV-18 | scripts/replay_blackbox.py | :539-557 | tests/test_replay_blackbox.py | 9 | 4 | 44.4%（穷尽） |
| OPS-INV-19 | scripts/t1_advance.py | :95-172 | tests/test_t1_advance.py | 18 | 11 | 61.1% |
| OPS-INV-19b | scripts/replay_blackbox.py | :578-616 | test_replay_blackbox + test_property_run_dir_uniqueness | 9 | 5 | 55.6%（穷尽） |
| OPS-INV-20 | scripts/t1_advance.py | :95-120 | tests/test_t1_advance.py | 15 | 10 | 66.7% |
| OPS-INV-21 | scripts/data_snapshot_audit.py | :40-227 | tests/test_data_snapshot_and_mintrl.py | 20 | 11 | 55.0% |
| G-02 | scripts/anchor_guard.py | :160-186,:430-650 | tests/test_anchor_guard.py | 20 | 11 | 55.0% |
| G-04 | scripts/monthly_review.py | :1408-1464 | tests/test_monthly_review_watchdog.py | 15 | 12 | 80.0% |
| G-06 | runs/ledger.jsonl（artifact 变异） | 全文件篡改 | test_web_terminal_data::test_ledger_append_only… | 15 | 14 | 93.3% |
| G-07（wish，ask 指名） | scripts/comment_hygiene_guard.py | 全文件 | tests/test_comment_hygiene_guard.py | 20 | 11 | 55.0% |
| G-10 | scripts/monthly_review.py | :1440-1464 | test_monthly_review_watchdog + test_anchor_guard | 11 | 9 | 81.8%（穷尽） |
| RES-INV-01 | src/aionis/eval/ledger_anchor.py | :60-193 | test_record_once + test_property_commit_before_result | 20 | 15 | 75.0% |
| RES-INV-03 | src/aionis/reporting/results.py + code_identity.py | results:197-211,336-405; ci:63-128 | test_record_once + sig_code_identity 4 节点 | 33 | 20 | 60.6% |
| RES-INV-04 | src/aionis/eval/phase_c.py | :84-103 | test_property_env_fingerprint + test_record_once | 8 | 8 | **100%**（穷尽） |
| RES-INV-05a | src/aionis/eval/ledger_anchor.py | :68-70 | tests/test_record_once.py | 3 | 0 | **0.0%**（穷尽） |
| RES-INV-05b | src/aionis/eval/phase_c.py | :109-113,:210-220 | test_record_once + test_results_ledger_index | 5 | 0 | **0.0%**（穷尽） |
| RES-INV-09 | src/aionis/eval/phase_c.py | :114-121,:348-365 | test_phase_c_run + determinism::compare_treatment 节点 | 6 | 1 | 16.7% |
| RES-INV-14 | src/aionis/eval/cv.py | :33-34,:45-76,:91-207 | tests/test_cv.py | 20 | 13 | 65.0% |
| RES-INV-16 | src/aionis/eval/two_arm.py | :62-137 | tests/test_two_arm.py | 18 | 7 | 38.9% |
| RES-INV-22 | src/aionis/reporting/forward_ledger.py + forward_commit_runner.py | fl:230-300; fcr:40-456 | test_forward_ledger_invariants + runner + commit_invariants | 34 | 16 | 47.1% |

**总体杀灭率：264 / 480 = 55.0%**（RES-INV-05 在矩阵为 1 行，本测定拆 05a/05b 两行，
合计 8 变异 0 杀灭；提交 JSON 时合并为一行）。

## 逐条幸存变异（幸存 = 套件杀不死；每条注明哪个断言没长眼）

### OPS 面

**OPS-INV-04（3/18）** strict_json_scan 函数体被钉死（NaN/Infinity 拒收杀灭），但 lane run-loop 的硬门接线全部幸存：
- `:962-963` `True→False`×2、`:965` `False→True`、`:969/:971/:975` branch-del、`:976` branch-del 双向 ——
  run 循环里 `step["name"].startswith("json validity")` 分派、`if problems: raise RuntimeError`（:969-972）、
  `if not ok:` → soft/hard 分流（:975-977）无一被执行断言。`test_ops_local_refresh.py` 只把
  `strict_json_scan` 当纯函数钉（:320-349），**「硬失败→RuntimeError→无 commit」的 lane 级接线零测试**——
  即矩阵 OPS-INV-04/10 引用的 gate 步骤（:219-223）只被形状钉（soft:False 常量被杀），不被行为钉。
- 常量：`:218` cap 5→6/4、`:223` 45→44、`:964` 60±1/1±1（步超时上限值未钉）。

**OPS-INV-05（12/18）** exit 语义主判据全钉死（`return 1`、`SystemExit(1)`、`n_fail and n_ok==0` 判据的
op/branch 变异全杀）。幸存 6：`:71` `__main__` 守卫 branch-del（import 路径等价）、
`:27` `exist_ok=True→False`、`:44/:50` flush True→False（print 细节）、
`:30` `n_fail=0→±1`（该初值只进总量判据与计数行，全成/全败两端结果不变——绿路径等价）。

**OPS-INV-07（33/37，全场最高）** 12 网段 deny 表、scheme allowlist、2s host 间隔、并发不可绕过、
SSRF 主判据全钉死。幸存 4 全是防御分支/边界值：`_url_guard.py:110` branch-del
（ipv4_mapped 候选追加——IPv4-mapped IPv6 的双检路径未测）、`:133` branch-del
（`if not host:` 空主机拒收——用例全带 host）、`http_policy.py:29` branch-del
（`_host_key` 空串拒收）、`:107` `<→<=`（`backoff_base < 2.0` 边界：恰 2.0 不再拒——
恰边界值用例缺席；矩阵引 :62-63 min_interval<2.0 的 ValueError 被钉死）。

**OPS-INV-10（5/18）** 杀灭的 5 条是 step-table 形状钉（gate 步 `"soft": False` 常量翻转、
硬步脚本路径分类）。幸存 13：与 INV-04 同一批 run-loop gate 分支（:969-976）+ 步 cap 常量
（`:200/:202/:204/:206` 10/10/30/35 ±1）。「门在 commit 之前」的**次序**本身是 STEPS 列表位置，
无位点可变异——行为级门接线（同 INV-04）未钉。

**OPS-INV-11（4/20）** ledger classifier 主判据（display-only 判据、foreign/not-json 拒弃）被钉死 4 条。
幸存 16：`:441` `!=→==`（commit_and_push `branch != "main"` 守卫——测试从未直跑 commit_and_push 的
git 交互）、`:454/:458` `!=→==`（pull/push returncode≠0 的 raise 分支——网络交互被 monkeypatch 掉）、
`:412/:414/:425/:427` branch-del（tidy_ledger/classifier 早退分支）、`:397-399` bool 翻转、
常量 `:423 1→2`、`:448/:454/:458 0→1`、`:456 500→501`。**分支语义：tidy_ledger 的
`git restore` 弃行路径只在 classifier 层被钉，diff→restore 执行链未钉。**

**OPS-INV-12（12/18）** stale-running→RUN 无条件豁免、attempt-cap 只查非 ok/running 态的主判据全钉死
（矩阵 :51-58 钉）。幸存 6 全是常量边界：`:293 0±1`、`:294 60→59/61`、`:320 0→±1`
（缺省值/分钟阈值 ±1——夹具只测远离边界的状态，恰边界（=60、=MAX）无用例）。

**OPS-INV-14（0/16，无套件）** 全部 16 个变异幸存：`cli.py:75` `pass2=False→True`×2、`:80` `and→or`
与 not-del、`:81` branch-del（`if _PASS2_SKIP_UNCHANGED` 打印分支）、`:84` `True→False`、
`:88` `False→True`（**finally 复位 `_PASS2_SKIP_UNCHANGED=False` → True**）、
`runner.py:33` `False→True`（模块缺省旗标）、`:42/:46` not-del+branch-del、`:53` `>→>=`+branch-del、
`:44 0.0±1`。矩阵本行自注「语言级 finally 保证；无独立测试钉」——变异测定把
「无测试钉」坐实为 0% 杀灭。这是全场最彻底的机制声明证伪：**pass-2 旗标 set/reset 闭环
完全无测试承载，防残留全靠 finally 的语言保证。**

**OPS-INV-16（10/16）** 掩蔽主判据全钉死（`m < t` 过滤 op-flip、assert_masking raise、:705 每月复验）。
幸存 6：`:252 0.5→1.5/−0.5`（std_ic 的平方根指数被改——无断言检查 std 值）、
`:252 (n-1)→(n-0)`（**n=2 时除零**——幸存说明 std 的 n=2 路径从未被执行）、
`:253 n>=2→3`（边界）、`:277 bad[:3]→[:4]`（错误消息切片，等价）。

**OPS-INV-17（7/20）** 杀灭 7：run_t1 `mapping[0]>0` 复验、header 只写新建 run_dir、
CLI a>0、`--provider` 拒 lessons/mapping 主判据。幸存 13，最重的一条：
**`:923` `forward_only: True→False`**（manifest 的 forward_only 旗标翻假仍绿——
test_replay_blackbox:471 断言了 mapping 被应用，但**没断言 forward_only 字段值**）。
其余：`:929/:934 and→or`（lessons/mapping 拒收的 `provider_override and X` 复合条件——
单因子违例场景等价）、`:906/:916` branch-del、`:621/:624` ensure_ascii 翻转（ASCII 内容等价）、
`:679/:681 0±1`、`:916 0±1`（消息/边界常量）。

**OPS-INV-18（4/9，穷尽）** 杀灭 4：record-once 覆写拒绝主判据（`cfg_path.exists()` 双向强制、
raise 分支删除）。幸存 5：`:542 ensure_ascii True→False`（ASCII 等价）、`:549 indent 2→±1`
与 `:549 False→True`、`:552` sidecar 文件名行加 `X`（**sha sidecar 的内容/格式零断言**——
矩阵 :552-553 的 SHA256 sidecar 只被写、不被读）。

**OPS-INV-19（11/18）** 已齐月跳过、全齐 no-op exit 0、引擎失败即停、header-only 不计数主判据全钉死。
幸存 7：`:110 or→and`（plan_months 的 duplicate∨sorted 复合校验——单违例用例只有一种，另一支漏测）、
`:134/:158 and→or`、`:107 branch-del`（`if not config_path.exists()` 拒收——**缺 config 场景无用例**）、
`:117 0/1±1`（错误消息 f-string 索引，等价）。

**OPS-INV-19b（5/9，穷尽）** 杀灭 5：裸 mkdir O_EXCL 原子认领、碰撞 uuid4 后缀、自由名逐字认领
（:551-572 三钉+property 测试全生效）。幸存 4：`:593 exist_ok True→False`（父目录已存→等价）、
`:605 flush`、`:607 range(8)→9/7`（碰撞重试次数边界——8 次耗尽路径不可测）。

**OPS-INV-20（10/15）** plan≠冻结训练窗 EXIT 4 主判据全钉死。幸存 5：`:110 or→and`
（`kind != … or not exploratory` 复合校验——单违例场景只测了一支）、`:117 0/1±1`（消息索引，等价）。

**OPS-INV-21（11/20）** 历史前缀 sha 漂移告警主判据（append 容忍/改史红）被钉死 11 条。
幸存 9：`:134/:149 or→and`（**告警分类复合条件——只中一种症状（仅截断或仅改史）时漏报方向未测**）、
`:98/:134 branch-del`、`:91/:154/:164/:165 bool-const`、`:144 0→1`。

### G 面

**G-02（11/20）** v3 判据的三反例钉（散文影子不计数、多处词面降级、span 错序）与数字重钉保持
全部杀灭。幸存 9 集中在 `:430-436`（`_classify_match` 的 comment/string/code 词类边界：
`!=→==`×2、`==→!=`、`and→or`、branch-del×2、常量 4→5/1→2）与 `:551 True→False`
（语义降级路径布尔）。**判读：词类分类器的内部分界（注释 vs 字符串 vs 代码）只被端到端
verdict 断言间接覆盖，分类边界本身±一格不红——hint 词面「装饰性」缺口（矩阵自注 97%）在分类器内部仍敞开。**

**G-04（12/15）** rc=3 零 event 拒、rc=2 同月拒、EOF append `startswith(before)` 主判据全钉死。
幸存 3：`:1455 and→or` 与 `:1455 branch-del`（`if existing and not existing.endswith("\n")` 的
补换行守卫——`startswith(before)` 对「块间少一个换行」不敏感）、`:1422 branch-del`
（MONTH_RE/strptime 坏月校验——**坏月输入的拒收路径无用例**）。

**G-06（14/15，artifact 变异）** 删行/换序/篡值/置空/删文件/外来行/空白注入 14 种篡改全部红。
唯一幸存：**CRLF 终止中间一行**——这正是钉自身的契约（digest 按 LF 归一，:1505-1508），
属**by-design 等价变异**：工作副本的 CRLF 污染对钉不可见，钉的是已提交真相的归一字节。
fail-closed（缺失→硬红）实测成立。

**G-07（11/20，wish）** R1-R6 规则主体与 CLI exit 语义被钉死 11 条。幸存 9：`:92/:95/:99 branch-del`
（豁免/`continue` 守卫）、`:96/:100/:136/:148 True→False`、`:48/:90 1→2`。
**判读与矩阵裁决一致：白名单豁免机制（位置键 path:line continue 分支）与规则计数细节无钉——
wish 的「结构仍敞开」被变异测定定量坐实。**

**G-10（9/11，穷尽）** append 几何的截断类变异（open("a")→"w"、写前删除、字节覆写）全被
watchdog 四态钉杀灭。幸存 2 = G-04 的 `:1455` 换行守卫两条（同上）。

### RES 面

**RES-INV-01（15/20）** commit-before-result 主判据全钉死：sig==sha256(config) 自洽、
ledger_path=None 默认拒、allow_unrecorded 须非空 reason、全行 config 等值扫描、
SigConfigMismatch/LedgerAnchorMissing 路径。幸存 5：`:60 frozen=True→False`（dataclass 冻结——
行为等价）、`:70 sort_keys=True→False`（测试 config 的插入序恰为排序序→绿路径等价）、
`:189 [:12]→[:13]/[:11]`（错误消息截断）、`:140 branch-del`
（`if row_cfg is None: continue` ——后续等值比较同样 continue，**真等价变异**）。

**RES-INV-03（20/33）** W1-W4 覆写拒绝、code_identity 突变敏感性、git 缺失/非 repo/零 in-scope
三 fail-closed 主判据杀灭 20 条。幸存 13：results.py `:197 branch-del`（磁盘缺件→比较 OSError
兜底同样 return False，**等价**）、`:198/:203 False→True`（json 损坏 except 分支——未测）、
`:206 ==→!=`（`if kind == "panel"` 分派——**套件从不提供 panel 件，分支未执行**）、
`:337/:339/:341 branch-del`（oos_state/oos_base/ls_returns 可选件入 plan 的三个 if——同样未供）、
`:390 1→±`（W4 披露行 `sig_schema` 缺省值）；code_identity.py `:68 check=True→False`
（测试直接以 OSError side_effect 打 subprocess，check 参数不可达→等价）、
`:73 [:2]→[:3]/[:1]`（错误消息参数截断）。

**RES-INV-04（8/8，100%）** `_versions()` 七个版本项逐一篡改为 "0.0.0"（8 变异含两项条目删除）
**全部被杀**——test_property_env_fingerprint 指纹敏感性矩阵 + test_record_once T12
把「一个 sig ↔ 一个数值环境」钉到了每一项。全场唯一满分行。

**RES-INV-05a（0/3，穷尽）** canonical 公式三变异全幸存：`sort_keys=True→False`、
`sha256→md5`、`.encode()→.encode("utf-16-le")`。
**判读：套件内 sig 只被「自洽消费」**——commit 得到的 sig 再喂回 assert，公式改了两边一起改，
无任何测试把公式输出与**外部已知值**（如 ledger 里历史 sig、独立手算 sha256）对锁。
矩阵「THE sig formula（与 commit_config 锁步）」的锁步性在测试层无承载。

**RES-INV-05b（0/5，穷尽）** 全幸存：`open(ledger_path, "a")→"w"`（**append-only 写模式翻转为
覆写模式，test_record_once 全绿**——单行断言/扫描型断言察觉不了「历史行被截断」）、
`json.dumps(...) → json.dumps(entry)`（default=str 丢弃——非串值场景未测）、
`ensure_ascii False→True`、commit_config 公式 `sha256→md5`、`sort_keys` 翻转。
**判读：RES-INV-05 的 append-only 面（open("a") 无 update/delete）在本套件内是纯纪律，无机制。**

**RES-INV-09（1/6）** H6 双跑断言链的 5 个家族变异（`and→or`×3、branch-del、`ensure_ascii` 类）
全部绿路径等价：确定性跑道上四项恒 True，`and→or` 仍 True——**断言链的语义只能在
非确定性发生时区分，文本变异造不出非确定性**。第 6 个变异是定向字面量替换
（第二遍 `_arm_ic` 的 params 换 `dict(params, min_data_in_leaf=1)` 模拟臂间发散）
→ **被杀**：`test_phase_c_run.py:140 assert result["H6_deterministic"] is True`
确实长着眼，只是它的猎物是真非确定性而非断言链排版。结论：机制有效，
但「断言链本身」的变异不可杀属等价类，如实计入幸存。

**RES-INV-14（13/20）** 空 fold 显式核算、strict env 硬错、正常零丢弃主判据杀灭 13 条。
幸存 7：`:59/:67 or→and`（assert_chronological_split 的 NaN/长度复合守卫——
部分 NaN 输入场景未测）、`:57/:59/:67 branch-del`、`:118 or→and`
（walk-forward 空 partition 的双侧丢弃条件——**单侧空 fold 的 chronological 路径未测**；
purged 路径（矩阵引 :176-197）被钉死）。

**RES-INV-16（7/18）** 布局断言主判据（`assert layout.equals(ref_layout)`）及其触发路径杀灭 7 条。
幸存 11：`:131 or→and` + branch-del（fold 内空 tr/te 的 skip 分支）、
`:71/:72` embargo clamp 常量 ±1（embargo 口径矩阵自注 convention 级——变异测定同判）、
`:84 n_splits 缺省 5→6`（调用点全显式传参→等价）。

**RES-INV-22（16/34）** 幂等 re-commit、MUTATION refuse、sealed parquet 不覆写、reveal 时序四态拒
主判据杀灭 16 条。幸存 18：forward_ledger `:271/:272 [:12]→[:13]/[:11]`（消息切片）；
runner 侧 `:179/:185/:189/:206 branch-del`、`:185 ==→!=`、`:179/:340 and→or`、
`:194/:209/:307/:311 True→False`、`:69/:70/:78` 月末 session helper 常量 ±1——
**ORDER 链的两侧端点（freeze 行、commit 行）被钉死，runner 中段装配 seams 的防御分支无独立断言**。

## 最重的证伪候选（Top 8，按机制声明受损度排序）

1. **OPS-INV-14 = 0%**：pass-2 旗标 set/reset 闭环 16 变异全幸存——机制完全无测试承载（矩阵已注，测定坐实）。
2. **RES-INV-05 = 0%（8/8 合并）**：ledger append-only 写模式（"a"→"w"）与 canonical 公式
   （md5/编码/键序）在 record_once/ledger_index 套件内零杀灭——「append-only + 公式锁步」
   在测试层纯靠自觉。
3. **OPS-INV-04/10 的 lane 硬门接线（合计 8/36）**：strict_json_scan 函数被钉，但
   run-loop 的 `problems→RuntimeError`、soft/hard 分流、gate-先于-commit 行为分支全部幸存——
   「坏字节进不了 web」的最后一跳（lane 执行面）无行为钉。
4. **OPS-INV-17 `:923 forward_only: True→False` 幸存**：manifest 的 forward_only 旗标翻假不红
   ——「前向应用」的档案面声明无断言。
5. **OPS-INV-21 `:134/:149 or→and` 幸存**：快照审计的单症状告警（只截断或只改史）漏报方向未测。
6. **OPS-INV-11 `:441 branch != "main"` 翻转幸存**：lane 的分支守卫与 pull/push 失败 raise 分支
   零执行覆盖（git 交互全被 mock 掉）。
7. **RES-INV-14 `:118 or→and` 幸存**：chronological 空 fold 只在双侧空时丢弃——单侧空 fold
   带着错误形状穿过 walk-forward 路径（purged 路径已钉）。
8. **G-02 `:430-436` 词类分类边界 ±一格幸存**：v3 判据的端到端 verdict 钉不住分类器内部边界
   ——「散文影子不计数」的判据面在 hint 分类粒度上仍可漂移。

## 边界与诚实条款

- **主仓库零改动（自证）**：harness 的全部写路径经 `safe_join` 包含校验（拒绝绝对路径与 `..`），
  只落在 `%TEMP%/aionis_mut/**`；17 棵沙盒树跑毕 `git status --porcelain | grep -v "^??"` 全为 0。
  主仓库只新增本报告文件（untracked，未 git add、未 commit）；本轮**零 commit、零 git add**
  （沙盒树内的 `git init/add/commit` 是 harness 基础设施，发生在 %TEMP%，非 Aionis 仓库）。
- **研究管线零触碰**：runs/ledger.jsonl 仅在沙盒树内被复制/篡改（G-06 变异对象），主仓库原件
  只读；frozen configs、预注册文档、scripts/phase_* 未列入任何变异区域，主树零触碰。
- **并行会话观察**（非本人改动，如实记录）：测定期间主仓库工作树出现两个 tracked 文件改动
  `src/aionis/extraction/extract.py`、`src/aionis/ingest/market.py`
  （内容为移除 `# noqa: BLE001` 注释，正是 G-07 白名单清偿对象 market.py×4+extract.py；
  mtime 2026-12-13 13:02）。本测定对这两个文件零写入（不在任何变异区域，harness 写面被
  safe_join 限制在 %TEMP%）。`uv run ruff check` 当前报 10 个错，全部位于这两个文件
  （extract.py:50,69; market.py:70,131,148,245,266,336,488,535）——系并行会话在途改动，
  非本测定的验证义务对象；本测定未新增/修改任何 repo .py 文件（harness 全在 %TEMP%，
  报告为 markdown 不在 ruff 范围）。
- **mutmut 不可用**（find_spec=None，无网络），harness 手搓于
  `C:/Users/92813/AppData/Local/Temp/aionis_mut/{engine,runner,driver}.py + config_{a,b}.json`；
  逐变异结果 JSON 落盘 `%TEMP%/aionis_mut/results/*.json`（28 个，含每条变异的 rc 与输出尾）。
- **变异集的已知局限**（如实）：文本算子造不出「真非确定性」（RES-INV-09 的 5 个等价幸存）、
  造不出「次序类」断言（OPS-INV-10 的门-先于-commit 次序）；这类缺口以定向字面量变异补测
  （RES-INV-09 的 params 发散变异被杀，证明钉的 kill-path 存在）。
- 杀灭判据 = 套件退出码≠0（含收集错误与超时）；「等价变异」判定为人工判读，
  逐条给出了等价性论证，未盲计为机制失效。
