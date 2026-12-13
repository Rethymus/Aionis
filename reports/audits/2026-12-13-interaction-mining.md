# 交互失败挖掘：机制×机制两两组合审计（2026-12-13）

- **输入**：`reports/audits/2026-12-13-invariant-matrix.md`（58 行账本；本轮只用其中 26 条
  **mechanism** 行两两组合，先例复验按原样含 1 条 convention 行 OPS-INV-13）。
- **方法**：①同文件/同资源优先配对；②对每对构造「同时满足两条不变量机制的操作序列」；
  ③联合谓词成立→composition-holds+一句理由；构造出反例→counterexample-found+最小复现
  （本轮：2 个临时脚本探针 + 1 段 git 序列，全部在 `.omc/im-tmp/` 临时区执行，**已删除还原**）；
  ④本轮覆盖 **14 对**（下限 8、上限 15），含两已知先例复验。
- **验证手段**：读码（全部 `文件:行` 引用为一手实读）+ 8 个测试套件实跑（命令与结果见 §五）
  + 3 个实证探针（转录见 §二/§三/§六附录）。
- **结果**：**3 对 counterexample-found**（1 个新反例 + 2 个先例复验成立）、
  **11 对 composition-holds**。
- **边界自证**：零 commit、零 `git add`、runs/ledger.jsonl 与 frozen configs 与预注册文档与
  `scripts/phase_*` 全程只读、零网络；会话内一度因我的探针残留（临时 clone 置于仓库树内）
  触发 `test_repo_anchor_baseline` 瞬时红，已定位根因、清除残留并复跑还原（见 §五·事件记录）。
  工作树中另有并行会话未跟踪产物（`reports/design/2026-12-13-*` 七件、`tests/counterexamples/`
  单行反例集），非本轮所建、未触碰。

## 〇、结果总览

| # | 组合 | 判定 | 一句话 |
|---|---|---|---|
| 1 | OPS-INV-13 内部：as_of 挥发族 × gitio 指纹协议【**先例1复验**】 | **counterexample-found** | 合法次日晚 commit 落地→shelf git 日期族整体位移→对拍指纹翻转（假红复现，方向安全） |
| 2 | G-02 × G-10【**先例2复验**】 | **counterexample-found**（scoped） | v3 判据只在单对 scope 内生效；同一错锚构造自 handoff 源判定为 hit 静默通过 |
| 3 | OPS-INV-12 × OPS-INV-10【**本轮新反例**】 | **counterexample-found** | stale-running RUN 放行并发 lane → gate 与 commit 窗口被并发写穿透 → 未过闸字节入库 |
| 4 | OPS-INV-04 × OPS-INV-10 | composition-holds | strict scan 硬失败在 tidy/commit 之前 raise，坏字节到不了 web |
| 5 | OPS-INV-05 × OPS-INV-04 | composition-holds | fetcher 软失败不触碰导出输入；导出只吞 FileNotFoundError，崩硬→无 commit |
| 6 | OPS-INV-10 × OPS-INV-11 | composition-holds | gate 失败 RuntimeError 先于 commit；commit 只 add 白名单路径 |
| 7 | OPS-INV-11 × G-06 | composition-holds | 分类器拒研究行→不弃留脏；ledger 不在白名单不可被 lane 提交；钉 fail-closed 兜底 |
| 8 | OPS-INV-14 × OPS-INV-10 | composition-holds | lane 两遍 export 均不带 --pass2 且都在 gate 步之前；flag finally 复位无进程残留 |
| 9 | OPS-INV-16 × OPS-INV-18 | composition-holds | masking EXIT 7 在 append 前拦截；record-once 强制换目录，无「改冻配置重跑同档」路径 |
| 10 | OPS-INV-17 × OPS-INV-19b | composition-holds | mkdir O_EXCL 认领+uuid4 后缀目录各自写 header；append-only 无回填面 |
| 11 | OPS-INV-19 × OPS-INV-20 | composition-holds | EXIT 4 每次续跑前置校验计划=冻结窗；残留：跨 freeze 混月（见 §四） |
| 12 | RES-INV-01 × RES-INV-05 | composition-holds | anchor 只读扫描既有 config 行；append-only 面无回改，幂等重跑零写（钉） |
| 13 | RES-INV-03 × RES-INV-04 | composition-holds | code+env 双嵌入 sig 前；scope 只含 src/aionis+scripts——**吸收先例1的 web-commit 挥发族** |
| 14 | RES-INV-09 × RES-INV-03 | composition-holds | H6 进程内双臂断言；跨进程位差由 W3 覆写拒绝兜底成「可检测拒绝」 |

---

## 一、先例复验（2 对，均 counterexample-found）

### 1.【先例1复验】OPS-INV-13 内部：as_of 挥发族 × gitio 指纹协议 — **counterexample-found**

先例（任务给定的构造参照）：合法 commit 落地即假红。矩阵行 OPS-INV-13（convention-only）
的机制面 = gitio 双指纹函数的豁免集双写（`scripts/export/gitio.py:180` 与 `:202`，各
`payload.pop("snapshot_ts", None)`——**豁免集恰为 {snapshot_ts} 一个字段**）；挥发族 =
shelf 面板内嵌的 git 日期派生字段（`scripts/export/shelf.py:296` `"date": _ks_git_date(rel)`
+ `:308` `"as_of": max(dates)`——「落 commit 才动」，轮 30 报告
`reports/audits/2026-12-10-iterate-round-30.md` §三分层实证）。

**操作序列（临时 clone，HEAD=2d782c8ded）**：
```
baseline: _ks_git_date("decisions/index.md") = 2026-10-03
          shelf 日期映射规范指纹 = 96f29f415c72（json.dumps sort_keys→sha256[:12]，
          与 _panel_fingerprint 同构造）
合法操作：向 decisions/index.md 追加一行（display-only docs append，等价夜间 lane
          的白名单提交形态），以次日晚间时刻 commit（GIT_COMMITTER_DATE=2026-12-14）
对拍：    _ks_git_date("decisions/index.md") = 2026-12-14
          shelf 日期映射规范指纹 = b9dc0dac0b51
          as_of=max(dates) = 2026-12-14（原 2026-12-11）
```
**判定**：`fingerprint flipped: True`——合法 commit 落地后，零研究语义变更（docs 追加，
且在 `code_identity` scope 之外）即令 59-sha 等价对拍翻红。**对照腿**：同一实验中
`data_health` 面板 `_panel_fingerprint == _committed_fingerprint`（snapshot_ts 豁免
腿工作正常）——豁免集对挥发族只覆盖了一个字段，git 日期族完全裸露。
**联合谓词**：「基线↔对拍 59-sha 等价=内容等价（模豁免集）」在合法 commit 事件下不成立。
**与矩阵一致性**：与 OPS-INV-13 行的 convention 裁决及轮 30 §三「基线与对拍之间不得落
commit」程序性细则完全一致——**先例在今日代码上仍然活着，修复仍为程序性（无机制承载）**。
方向安全：故障形态=假红噪音，非静默腐败。

### 2.【先例2复验】G-02 × G-10 — **counterexample-found（scoped）**

先例：guard-hit×同词面多现（v2 判 hit 实为错锚）。v3 修复实证（本轮实测）：
`tests/test_anchor_guard.py` 15 passed，其中 P7 多处词面降级用例（:286-316）绿；探针在
**真实仓库字节**上复验：`scripts/monthly_review.py:1438-1454` 窗口 hint
`handoff_path` 3 次 code 出现 → `semantic | ambiguous: hint 'handoff_path' occurs 3x`。
v3 判据对先例构造（同词面多现）已闭合——**限 SEMANTIC_SCOPE 单对内**
（`scripts/anchor_guard.py:182-186`，实测 `scope set: [('docs/ops-local-refresh.md',
'scripts/monthly_review.py')]`）。

**组合反例（scope 外静默）**：同一「错锚构造」（hint 词在目标行仅以 comment 类出现）双跑：
```
probe2a  src="docs/ops-local-refresh.md"（in scope）  → semantic（hint(s) absent）
probe2b  src="state/handoff.md"（scope 外）           → hit | exact, within 2950 lines
```
机制根因：`anchor_guard.py:507` 的 scope 检查不命中时直落 `:559` `STATUS_HIT`（v1
「in bounds = hit」，hints parsed, then ignored，`:488-499` 注释自认）。G-10 的
KNOWN_BAD 坐标钉（`tests/test_anchor_guard.py:39-41`，handoff:2922/:2936）只检测
handoff 行数位移——原地重钉不改行数，两机制同时静默。**联合谓词**：「数字重钉后锚仍指
同一语义实体」对 handoff 源锚不可验证地失败（与矩阵 G-02 行自注的「97% 锚 hint 装饰性」
范围缺口一致，本轮以可执行探针升级为组合级反例）。

---

## 二、本轮新反例（1 对）

### 3. OPS-INV-12 × OPS-INV-10 — **counterexample-found**（guard 窗口 × commit 窗口 TOCTOU）

两条机制各自成立（本轮实测）：
- OPS-INV-12：`scripts/ops_local_refresh.py:317-318` stale running→RUN；钉
  `tests/test_ops_local_refresh.py:51-58`（stale 10000min→RUN）与 :66-78（跨午夜）绿。
  探针（真实 guard_decision，B1）：`guard(stale 10000min running): RUN`；
  fresh 10min→SKIP:in-progress。**关键事实**：全 lane 步骤 cap 总和=**602 分钟**
  （探针实测）——健康长跑 lane 超 90 分钟是常态，guard 注释的「stale marker = crashed
  run」假设对长 lane 不成立；且 marker 只在启动时写一次（无心跳），90 分钟阈值与
  lane 实际时长脱钩。历史「00:56 near miss」（`:288-291` 注释）证明双触发真发生。
- OPS-INV-10：gate 步（strict scan `:968-973` + 5 契约测试文件 `:219-223`，soft:False）
  在 tidy（`:981`）与 commit_and_push（`:1016`）之前；同一 lane 内 gate 后无白名单
  面板写入（tidy 只 `git restore runs/ledger.jsonl`，`:428`）。

**联合攻击序列（最小复现，git 序列 + 双扫描）**：
```
[临时 git 仓库，路径形状=ALLOWED_COMMIT_PATHS（ops_local_refresh.py:63）]
1. init + 提交合法面板字节 {"status":"ok","snapshot_ts":...}
2. Lane A gate 等价操作：strict_json_scan 语义（:237-245 parse_constant 拒 NaN/Infinity）
   → "LANE-A strict scan: CLEAN -> gate passes"
3. Lane B（由 B1 实证的 guard RUN 合法化）写入裸 NaN 字节：
   {"status":"ok","vix":NaN,...} → 同一扫描对此报
   "ValueError: non-strict JSON token: NaN"（即 Lane B 字节是 gate 会拒的）
4. Lane A 继续 commit_and_push 逐字序列（:443-451）：git add <白名单> → commit
   （**无任何复检**——源码 :443-451 实读：add 后仅查 staged 非空即 commit）
5. git show HEAD:web/src/data/aionis/data_health.json
   → {"status": "ok", "vix": NaN, "snapshot_ts": "2026-12-13T11:00:00+00:00"}
6. 对 committed blob 复跑 strict 扫描 → ValueError: non-strict JSON token: NaN
```
**判定**：Lane A 的 gate 在它自己的 commit 之前跑过（OPS-INV-10 谓词对 Lane A 成立）；
Lane B 的启动是 guard 的规定行为（OPS-INV-12 谓词成立）；但**联合保证「进 web 的数据必过
validity+contract 硬门」被打破**——入库字节从未经过任何 gate。NaN 面板正是
`strict_json_scan` docstring（`:231-234`）自证的历史真实故障形态（09-11 publish-site
outage）。这是 G-09 幻钉事故（并行会话未提交工作副本渗入钉值）在 web 数据面上的同构：
**并发写窗口 × 求值-落地窗口**。
**修复方向（本轮零实现，仅记录）**：`commit_and_push` 在 add 前重跑
`strict_json_scan()`（同一函数、零新机制），或 lane 级互斥锁（文件锁）替代 90 分钟启发式。

---

## 三、composition-holds（11 对）

### 4. OPS-INV-04 × OPS-INV-10 — holds
半截写/NaN 故障形态（`:231-234` 自证的真实历史）触发 strict scan（`:227-245`）→
RuntimeError（`:972-973`）→ tidy（`:981`）/commit（`:1016`）不执行 → 坏字节进不了 web；
good 字节走完 gate 才可入库。保留路径（SKIP）留 committed 旧值自证陈旧。证据：套件
`tests/test_web_terminal_data.py`（86 用例）经 gate 步引用；`ops_local_refresh.py:968-980` 实读。

### 5. OPS-INV-05 × OPS-INV-04 — holds
八家 fetcher 总体失败 exit≠0（修复 `4795bffb2a`）→ 步骤 soft=True 记录（`:974-977`）
→ lane 继续 → 导出用最后好缓存；导出器只吞 FileNotFoundError（`export/runner.py:103`），
崩硬则 export_terminal_data 步（soft=False，`:204`）硬失败 → 无 commit → 保留文件=
上次真实导出。persistent_soft_fails 从最近 ≤5 晚日志核算（`:989-1010`）。证据：套件
`tests/test_ops_local_refresh.py` 43 passed。

### 6. OPS-INV-10 × OPS-INV-11 — holds
gate 失败 RuntimeError（`:979-980`）先于 tidy/commit；commit 只 add
`("web/src/data/aionis", "reports/evidence")`（`:63`、`:443-444`）→ 坏文件留脏不入库。
注记：gate 步 deselect G-06 ledger 钉（`:79`）是自洽的——gate 时刻 ledger 合法地脏
（display 行未 tidy），且 ledger 不在白名单永不被本 lane 提交。

### 7. OPS-INV-11 × G-06 — holds（同资源 runs/ledger.jsonl 的跨面对）
tidy_ledger（`:419-434`）仅当**全部**新增行=event=data_ingest ∧ dataset∈{reddit_sentiment,
news_feed} 才 `git restore` 弃行；分类器拒研究行/坏 JSON（钉
`tests/test_ops_local_refresh.py:122-132` 绿）。弃行后工作副本==HEAD → G-06 钉
（LF 归一 sha == b991e560…，`tests/test_web_terminal_data.py:1517-1613`，本轮单跑
1 passed）成立；ledger 不在白名单 → lane 不可能提交 ledger 变更；缺文件 → fail-closed
硬红（`:1479-1511`）。并发会话追加研究行 → 留脏 → 下次全量套件红（检测，方向安全）。

### 8. OPS-INV-14 × OPS-INV-10 — holds
pass-2 旗标 set→finally 复位（`export/cli.py:80-89`）无进程残留；lane 的第二遍导出
（`:207-208`）argv 不带 `--pass2`（实读 STEPS）=全量导出，且两遍导出都是 gate 步
（`:219-223`）**之前**的步骤 → 即使启用 pass-2，入库字节仍全部过 gate。休眠态
（`_PASS2_SKIP_UNCHANGED` runner 缺省 False，`export/runner.py:33`）由语言级 finally 保证。

### 9. OPS-INV-16 × OPS-INV-18 — holds
`assert_masking`（`replay_blackbox.py:266-277`，EXIT_MASKING=7）在 ask/append 之前
（`:705`→`:708-738`）→ 违例月零落档；`freeze()` 硬拒覆写（`:544-548`，EXIT 8）→
改配置=新目录新冻结；失败月无记录 → `scan_progress` 不计数（`t1_advance.py:139-160`）
→ 续跑在新认领目录重做该月。不存在「同档承载改后配置」的合法序列。证据：套件
`tests/test_replay_blackbox.py` 32 passed。

### 10. OPS-INV-17 × OPS-INV-19b — holds
`_claim_run_dir`（`:578-616`）裸 mkdir O_EXCL 原子认领，碰撞者 uuid4 后缀目录（仍
`*-t1` 可被扫描）；header 只写入**自己认领的**目录（`:619-624`）；记录 append-only
（`:627-629`）→ 双进程零交集，先到者档案不可达。同月重复跨目录如实列出不去重
（`t1_advance.py:139-160`，钉 `tests/test_t1_advance.py:123-132` 绿）。

### 11. OPS-INV-19 × OPS-INV-20 — holds（残留注记见 §四）
每次 advance 前置 `check_plan_against_config`（`t1_advance.py:105-119`，EXIT_PLAN_
MISMATCH=4）逐月比对计划=冻结训练窗；已齐月 presence 跳过（`:139-165`）；引擎失败
立即停不重跑到通过（`:187-189` run_advance）。钉：`tests/test_t1_advance.py`
20 passed（含嵌套布局与 exit 语义）。

### 12. RES-INV-01 × RES-INV-05 — holds
`assert_ledger_anchor` 只读扫描既有 `config_committed` 行（config 字节全等，
`ledger_anchor.py:134-152`）先于任何度量/写盘；`append_ledger` 仅 open("a")
（`phase_c.py:110-112`）；幂等重跑零写（`tests/test_record_once.py` 17 passed，含
:112 幂等钉）。ts 序（config 行 < 结果行）由调用序结构性保证（模块 docstring :24-28）。

### 13. RES-INV-03 × RES-INV-04 — holds（**且吸收先例1挥发族**）
code_identity + 全环境版本均嵌入 config 在 sig 之先（`phase_c.py:85-103` `_versions`；
`code_identity.py:101-128`；sig_schema=2）→ 任一漂移=新 sig=新目录（W1）或 W3 拒
（`results.py:42-54`）。**组合要点**：`CODE_IDENTITY_SCOPE=("src/aionis/**",
"scripts/**")`（`code_identity.py:52`）——ops lane 的 web/reports 合法夜间提交**不在
指纹 scope 内**，先例 1 的 commit-landing 挥发族无法假红研究面 sig；scripts/ 内合法提交
翻 sig=设计内新行（record-once），artifacts-only 重跑显式拒+披露
（`ledger_anchor.py:176-193`）。证据：`tests/test_record_once.py` 17 passed +
property 三件 8 passed（110s）。

### 14. RES-INV-09 × RES-INV-03 — holds
H6 进程内双臂位一致断言（`phase_c.py:349-360`，`_scores_equal` `:115-120`）界定在同
进程；跨进程 BLAS 位差（RES-INV-10 convention 缺口）下，同 sig 重跑若产物不同 → W3
ResultsOverwriteRefused 零写（`results.py:42-54`）→ **组合把 H6 的未验证跨机假设转化
为可检测拒绝**，静默腐败不可能。证据：`tests/test_determinism.py` 2 passed（84s）+
`tests/test_record_once.py` 覆写拒绝用例绿。

---

## 四、残留注记（如实记录，非反例）

1. **P11 跨 freeze 混月**：`scan_progress` 按 presence 计数全部 `*-t1` 目录，不核对各月
   档案的 `config_sha256`；窗口不变的换参 re-freeze（新目录）下，旧配置完成的月会被
   新 campaign 跳过 → 单一 campaign 混两配置。两行的字面谓词均未破（EXIT 4 只看计划
   vs 当前冻结窗），且 header 的 `config_sha256`（`replay_blackbox.py:621-623`）使混月
   可事后审计——诚实留痕存在，缺的是前置核对。
2. **基名解析二义面（本轮事故的机制化教训）**：`resolve_target`
   （`anchor_guard.py:271-285`）的 basename 回退在全树剪枝行走中做唯一性判定——仓库树
   内出现同基名副本（vendored copy、并行 clone）即令裸短名锚全体 lost（本轮实测 108 条
   瞬时 lost）。属 G-03「范围外文件锚」族的机制化实例，建议剪枝行走显式排除 `.omc/`。
3. **guard 无心跳**：OPS-INV-12 的 90 分钟 stale 判据与 lane 实际时长（cap 总和 602 分）
   脱钩，「stale=crashed」假设对健康长 lane 不成立——P3 反例的根因半边；单独看仍是
   设计内行为（测试钉死），故不另立行。

## 五、验证清单（本轮全部实跑）

| 检查 | 命令 | 结果 |
|---|---|---|
| ops lane 套件 | `uv run pytest tests/test_ops_local_refresh.py --tb=no -p no:cacheprovider` | **43 passed in 8.90s** |
| replay 套件 | `uv run pytest tests/test_replay_blackbox.py --tb=no -p no:cacheprovider` | **32 passed in 4.01s** |
| t1_advance 套件 | `uv run pytest tests/test_t1_advance.py --tb=no -p no:cacheprovider` | **20 passed in 0.55s** |
| anchor 守卫套件 | `uv run pytest tests/test_anchor_guard.py --tb=short -p no:cacheprovider`（残留清除后） | **15 passed in 8.73s** |
| record-once 套件 | `uv run pytest tests/test_record_once.py --tb=no -p no:cacheprovider` | **17 passed in 13.78s** |
| sig/env/anchor property 三件 | `uv run pytest tests/test_property_sig_code_identity.py tests/test_property_env_fingerprint.py tests/test_property_commit_before_result.py --tb=no -p no:cacheprovider` | **8 passed in 110.17s** |
| H6 确定性 | `uv run pytest tests/test_determinism.py --tb=no -p no:cacheprovider` | **2 passed in 83.87s** |
| G-06 ledger 钉单跑 | `uv run pytest "tests/test_web_terminal_data.py::test_ledger_append_only_not_mutated_by_export" --tb=no -p no:cacheprovider` | **1 passed in 0.41s** |
| 实验 A（先例1） | `uv run python .omc/im-tmp/probe/a_gitio_probe.py`（临时 clone 内） | 转录见 §一 |
| 实验 B1（guard） | `uv run python -I .omc/im-tmp/probe/b_guard_probe.py` | 转录见 §二 |
| 实验 B2（TOCTOU） | 临时 git 仓库 git 序列 + `python -I -c` strict 扫描 ×3 | 转录见 §二 |
| 实验 C（anchor scope） | `uv run python -I .omc/im-tmp/probe/c_anchor_probe.py` | 转录见 §一 |

**事件记录（还原自证）**：实验 A 的临时 clone 置于 `.omc/im-tmp/clone`（仓库树内）期间
复跑 anchor 套件出现 `test_repo_anchor_baseline` 瞬时红（1 failed：108 条裸基名锚因
树内同名副本解析 ambiguous→lost）。定位为本探针残留污染（非回归）后
`rm -rf .omc/im-tmp` 并复跑 → **15 passed**。全部临时物已删除；`.omc/` 为 gitignored
运行时目录，主工作树跟踪文件零改动。

**铁律自证**：①零 commit/零 git add（HEAD 恒为 2d782c8ded，`git log` 见 §五前核对）；
②研究管线四类路径只读，历史代码仅 `git show`/Read；③零网络（clone 为 `git clone
--local` 本地克隆）；④探针无 URL、无凭据字面量；⑤本轮**未新增任何测试文件**（探针为
临时脚本已删，报告内嵌全文转录），铁律⑤无对象；⑥所有 Python 经 `uv run`。

## 六、附录：探针脚本全文（已删文件的存档转录）

<details><summary>a_gitio_probe.py（实验 A）</summary>

```python
import hashlib, json, os, subprocess, sys
from pathlib import Path
CLONE = Path(r"F:/ZCodeData/Aionis/.omc/im-tmp/clone")
os.chdir(CLONE); sys.path.insert(0, str(CLONE / "scripts"))
import export.gitio as g
from export.gitio import _committed_fingerprint, _ks_git_date, _panel_fingerprint
TARGET = "decisions/index.md"
def fresh_git_date(rel):
    g._KS_GIT_DATE_CACHE = None   # bypass module memo
    return _ks_git_date(rel)
def shelf_date_map():
    files = sorted([str(p).replace("\\","/") for p in Path("docs").glob("*.md")]
                 + [str(p).replace("\\","/") for p in Path("decisions").glob("*.md")])
    g._KS_GIT_DATE_CACHE = None
    return {rel: fresh_git_date(rel) for rel in files}
def fp12(payload):
    return hashlib.sha256(json.dumps(payload, sort_keys=True,
        ensure_ascii=False).encode("utf-8")).hexdigest()[:12]
def git(*a):
    subprocess.run(["git","-c","user.email=probe@local","-c","user.name=probe",*a],
                   cwd=CLONE, check=True, capture_output=True)
m1 = shelf_date_map(); print("baseline decisions/index.md git-date:", m1[TARGET])
print("baseline shelf date-map fingerprint:", fp12(m1))
cf_before = _committed_fingerprint("data_health")
with open(CLONE/TARGET, "a", encoding="utf-8") as fh:
    fh.write("\n<!-- interaction-mining probe: legitimate append -->\n")
os.environ["GIT_AUTHOR_DATE"] = os.environ["GIT_COMMITTER_DATE"] = "2026-12-14T20:30:00+08:00"
git("add", TARGET); git("commit", "-qm", "probe: legitimate docs append (display-only)")
m2 = shelf_date_map(); print("after-commit git-date:", m2[TARGET],
    "| fp:", fp12(m2), "| flipped:", fp12(m1) != fp12(m2))
cf_after = _committed_fingerprint("data_health"); pf = _panel_fingerprint("data_health")
print("committed fp unchanged:", cf_before == cf_after,
      "| panel fp == committed fp (snapshot_ts exemption):", pf[0] == cf_after[0])
```
</details>

<details><summary>b_guard_probe.py（实验 B1）</summary>

```python
import sys, time
from datetime import datetime
sys.path.insert(0, r"F:/ZCodeData/Aionis/scripts")
import ops_local_refresh as lane
now = datetime(2026, 12, 15, 21, 0)
fresh = {"date":"2026-12-15","status":"running","started_at_epoch":time.time()-10*60}
stale = {"date":"2026-12-15","status":"running","started_at_epoch":time.time()-10_000*60}
print(lane.guard_decision(now, fresh))    # SKIP:in-progress (…stale cap 90min…)
print(lane.guard_decision(now, stale))    # RUN
print(lane.RUNNING_STALE_MINUTES, sum(s["cap"] for s in lane.STEPS))  # 90 602
```
</details>

<details><summary>c_anchor_probe.py（实验 C）</summary>

```python
import sys
from pathlib import Path
sys.path.insert(0, r"F:/ZCodeData/Aionis/scripts")
import anchor_guard as ag
REPO = Path(r"F:/ZCodeData/Aionis")
row1 = ag.verify_anchor(ag.Anchor(src="docs/ops-local-refresh.md", src_line=1,
    target="scripts/monthly_review.py", start=1438, end=1454,
    hints=("handoff_path",)), REPO, {})
# → semantic | exact, ambiguous: hint 'handoff_path' occurs 3x in lines 1438-1454
row2 = ag.verify_anchor(ag.Anchor(src="docs/ops-local-refresh.md", src_line=2,
    target="scripts/monthly_review.py", start=1462, end=1462,
    hints=("audit",)), REPO, {})
# → semantic | exact, in bounds but hint(s) absent from lines 1462-1462: audit
row3 = ag.verify_anchor(ag.Anchor(src="state/handoff.md", src_line=2,
    target="scripts/monthly_review.py", start=1462, end=1462,
    hints=("audit",)), REPO, {})
# → hit | exact, within 2950 lines   ← scope 外静默
print(sorted(ag.SEMANTIC_SCOPE))
# → [('docs/ops-local-refresh.md', 'scripts/monthly_review.py')]
```
</details>

<details><summary>实验 B2 git 序列（临时仓库，已删）</summary>

```bash
git init; 提交 {"status":"ok","snapshot_ts":"2026-12-13T10:00:00+00:00"} 于
  web/src/data/aionis/data_health.json
python -I strict 扫描 → "LANE-A strict scan: CLEAN -> gate passes"
写入 {"status":"ok","vix":NaN,"snapshot_ts":"2026-12-13T11:00:00+00:00"}
python -I strict 扫描 → ValueError: non-strict JSON token: NaN（gate 会拒的字节）
git add web/src/data/aionis && git commit   # :443-451 逐字，无复检
git show HEAD:web/src/data/aionis/data_health.json
  → {"status": "ok", "vix": NaN, "snapshot_ts": "2026-12-13T11:00:00+00:00"}
git show HEAD:… | python -I strict 扫描 → ValueError: non-strict JSON token: NaN
  （未过闸字节已入库——反例闭合）
```
</details>
