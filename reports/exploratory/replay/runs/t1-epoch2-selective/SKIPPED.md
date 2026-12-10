<!-- EXPLORATORY REPLAY — not a claim, not a gate (design: reports/design/2026-11-17-replay-training-ignition.md; zero runs/ledger.jsonl writes; research face untouched) -->

# epoch-2 选择性重答——SKIPPED 登记（mission【4】epoch2-selective，2026-11-18）

## 门槛核验（本批实跑命令与输出）

- epoch-1 计数面：`uv run python scripts/t1_advance.py --status` →
  **`54/120 months have records`**（断点月 2020-07，窗耗尽 de27fe0660）。
- mission 规则：「窗口关或 epoch-1 <100 月则如实跳过登记后续」——窗当时开
  （holdout-pairing 同日五窗全过），但 **54 < 100 计数面门槛不满足 → 跳过成立**。
- 前置条件核验（已满足但本批不适用）：双判据已预注册于 tuning-log 检查点状态节
  2026-11-18 块（高水位=值桶 REL 0.099590 只紧不松 + 方差下限=分年 BSS std
  0.093891），门槛先行条件 in place。

## 裁决：跳过重答（零引擎调用、零 LLM 消耗、零目录产物除本登记文件）

in-sample 选择性重答（最差 12 月带 params+lessons）在 45% 训练面上进行=对未吃满
的拟合面做二次搜索，trial-count 通缩（2608.27734）与审计折扣（2608.23808）风险
放大——按 mission 门槛如实跳过，登记后续。

## 后续协议（触发后按此执行，无需重开裁决）

1. **触发条件**：epoch-1 记录面 ≥100 月（`t1_advance.py --status` 实测）且窗开；
   或业主明示 override。
2. **重答对象**：epoch1-calibration.md「最差 12 月」清单（|p−y| 降序）：
   2016-10, 2017-05, 2016-05, 2016-12, 2018-02, 2017-01, 2018-11, 2018-03,
   2017-07, 2018-05, 2018-10, 2019-12。
3. **命令形**（逐月单月窗+sleep 300 重试纪律，输出独立目录，pre-anchor 零触碰）：
   `uv run python scripts/replay_blackbox.py --tier t1 --config
   reports/exploratory/replay/config-frozen.json --params
   reports/exploratory/replay/params/params-current.json --lessons
   reports/exploratory/replay/lessons.md --out
   reports/exploratory/replay/runs/t1-epoch2-selective --from <m> --to <m>`
   （注意：config 用 **config-frozen.json** 训练窗冻结件——重答的是 epoch-1 训练月；
    holdout 用 v2-validation 件与本批无关。）
4. **通缩注记（强制，逐项入报告）**：epoch-2=暴力搜索非预注册假设——任何 in-sample
   改善**只作诊断不作主张**；报告必须附 (a) trial-count 通缩注记（12 月×重试=多次
   采样面，2608.27734 口径）；(b) 有效独立样本数折扣声明；(c) 审计层口径
   （2608.23808）的「改善-噪声不可分」注记；(d) 与 holdout-pairing 同款「采样+
   lessons+映射」三因不可分声明（p_pre_mapping 分离映射分量）。
5. **禁止回填**：改善月禁止回填 epoch-1 聚合表（epoch1-calibration.md 与任何已推
   报告的历史数字零改写）；重答记录为独立平行面，与原记录并存不替换。
6. **判读门槛**：预注册双判据（tuning-log）先行；改善若触发判据提升，thresholds
   计数器逐次 +1。

## 评估注记（2026-12-10，跳过前提已变后的触发条件重实测；只读评估批——零阈值改动、零既有行回改、零 GLM 调用、零引擎/脚本执行）

**评估时点与依据**：handoff 轮 178 时点。T1 已 **120/120** 全量完成（计划任务静默
收官，末月 2025-12 落盘 `20261120-002125-t1`，UTC 2026-11-20 00:21）；handoff 于
轮 171 后未再记 T1 进度，本次为首次正式重实测。依据=tuning-log 2026-11-18 双判据
预注册段+本文件六项协议+epoch1-calibration.md 54 月基线+params-current.json 冻结态
+holdout-pairing 先例（ mandate.md §三 授权全自主按预注册判据）。

**逐判据实测**：

1. **100 月门槛（触发条件，本文件第 1 项）——满足**。本批红线禁执行
   `t1_advance.py`，用等价只读清点替代 `--status`：`runs/t1-monthly-advance/runs/`
   120 目录含 manifest.json，120 个 distinct 月与 `t1-monthly-plan.txt`（2016-01..
   2025-12）精确一致（零缺失/零重复/零越窗），n_records 全=1，config_sha256 全=
   edbfbaa5…（训练窗冻结件原字节），provider 全=glm，lessons_provided 全=0，
   masking_ok 全真 → **120/120 ≥ 100**。子条件「窗开」=派发时点运行时条件（本批
   只读观察 quotaWindow usedPct=100=窗闭，归执行批首调实测——首调失败=窗闭诚实
   信号，不构成触发歧义）。
2. **高水位 REL 只紧不松——语义定性如实**：tuning-log 原文该判据为**判读/验收
   门槛**（「后续任何检查点判读用的 reliability 误差阈值不得弱于已达成最小值」），
   **非触发条件**；触发条件唯本文件第 1 项（mandate §三「触发与执行按预注册双判据」
   系压缩措辞；操作语义以 tuning-log 预注册段+本文件协议为准：第 1 项=触发、
   第 6 项=判读）——无歧义、不须补注册。epoch-2 应用注意：水位 0.099590 为原值
   未映射口径；带 --params 的新记录含 p_raw/p_pre_mapping/p 三面（holdout-pairing
   实证字段形态）——raw 面（p_raw vs epoch-1 p）同基判读干净可行；映射 p' 面判读
   须显式注记口径且不得与 0.099590 水位混用比较（预注册原文自带该规则）。
3. **方差下限分年 BSS std 重算规则——需重算且已预演（本批纯算术零 LLM）**：方法
   自校验=复算 epoch-1 五块与注册基线逐位吻合（分年 BSS 五值全 match、std
   0.093891 精确复现）；按注册规则「全年落盘后基线按同式重算」得 **10 块基线候选
   =0.082054**（ddof=0；分年 BSS：2016 −0.051644 / 2017 +0.068465 / 2018 −0.142749
   / 2019 +0.126695 / 2020 全年 +0.024316 / 2021 −0.129479 / 2022 +0.032983 /
   2023 −0.050509 / 2024 −0.008871 / 2025 +0.055162）。正式生效属执行批：thresholds
   计数器 +1（注册规则原文「阈值改动（含基线重算）逐次计入」），如实注记数值下降
   （0.093891→0.082054）原因=年块集 5→10 扩大（预注册规则内重算，非事后放宽）。
   工作量=秒级纯算术，零 LLM。

**边界语义注记（判读口径点，非触发歧义）**：epoch-2 选择性 12 月面上「已完成年块」
按构造不存在（重答月分布 2016:3 / 2017:3 / 2018:5 / 2019:1 = 四部分年块）——方差
下限判据意图（「不可疑地均匀」防稀释）适用，但执行批判读前须显式注记口径（选择性
面 4 部分块 std vs 10 块基线 0.082054），不得静默选择；同批一并注记 raw/映射判读面
选择。此为协议第 6 项「预注册双判据先行」的执行前置注册行（tuning-log append，
两行注册：①基线重算登记+计数器 +1；②判读口径注记）。

**裁决：触发条件达成——执行待主会话排窗**。执行方案要点（全案见评估批报告）：
月集合=本文件第 2 项 12 月清单原样（54 月面 |p−y| 降序锚定，不因 120 月吃满而变；
全 120 月面重选最差 12=新预注册事项，本批不越权）；臂=第 3 项命令形原样
（config-frozen.json 训练窗冻结件+Platt 系数冻结不重拟合[重拟合=新 calibration_
mapping delta 未预注册=禁止]+lessons 6 条全提供 top-3 注入）；预算 12-30 调
（holdout 实测 1-4 试/月）/1.5-4h 墙钟（窗节奏 ~17-18min/窗、窗内 3-8 调；约束=
RPM 窗节奏非 token 量）；错峰避夜通道 18:05-23:05（推荐日间档或 23:35 夜报班后）；
主会话循环首选（sleep 300 纪律、失败即停）+schtasks 备选（新任务名，沿
t1-advance 已验证挂载模式）；通缩四项与禁止回填三键（rows_used/snapshot_sha256/
prompt_sha256 逐月在位互异+epoch1-calibration.md 字节零改动+新记录只落本目录）
按第 4/5 项强制逐项入报告。既有开放项知会不阻塞：y 源自由度（state↔base 8/54
翻转，重答 12 月中 6 月在翻转集内：2016-10/2016-12/2017-01/2017-05/2017-07/
2018-03）独立核验已标记送业主；record-once 冻结钉定合法，epoch-2 与 epoch-1 同
引擎数据源=同面 y，比较结构性一致。

[epoch2-selective] EXPLORATORY REPLAY — not a claim, not a gate (zero runs/ledger.jsonl writes; research face untouched)
