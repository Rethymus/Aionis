# backlog 延伸索引 92-96 五锚实施级深钻（2026-12-09，轮 175 延伸）

- **性质**：只读调研深钻报告（frontier-citation-anchors 后续）；本会话唯一落盘文件=本报告。
- **交办口径**：五锚=92 AnyJev / 93 kev / 94 NanoJev+S1-Arena / 95 MemOS / 96 SelfJev；
  深钻「JEV 自动推演 + 自我蒸馏」愿景契合度最高的 2 锚（四问：原始工作 / 可移植性 /
  切片提案 / 工作量与风险），其余 3 锚给拒收/观望裁决。
- **首轮调研报告落盘路径（如实注记）**：**无独立报告文件**。轮 175 提交 7fab385f89
  （docs(frontier): backlog 92-96 五锚登记）仅改 `state/backlog.md`（+60）与
  `state/handoff.md`（+4）；首轮调研内容=**内嵌** `state/backlog.md` :980-:1039
  （五锚条目原文+批尾辨明）与 handoff 轮 175 段。本报告直接通读该内嵌原文后展开。
- **本会话触碰面声明**：零改动任何既有文件；`runs/ledger.jsonl`、frozen configs、
  `scripts/phase_*` 零读写；`scripts/monthly_review.py`、`scripts/replay_blackbox.py`
  仅**只读**（WATCHDOG `parse_bounded_answer` :1481-:1519、replay 头部铁律段）用于锚定
  消费形态，零写入；`scripts/export_terminal_data.py` 与 `scripts/export/` 包**零读写**
  （并行实施拆分面，Mimosa 边界尊重）；未启动 workflow；网页抓取 gh api/api.github.com
  与 arxiv.org 全程 ≥2.2s 礼貌间隔；未写入任何凭据。

---

## 一、五锚裁决总表

| 锚 | 仓 | License | ★ / pushed（本日 gh api 一手） | 裁决 | 一句话理由 |
|---|---|---|---|---|---|
| 92 AnyJev | nokia-applied-research/AnyJev | Apache-2.0 | 1715 / 2026-10-21 | **实施候选**（读出口径+纪律面切片） | auto-decidable@risk 阈值+序翻转读出可直接量化 WATCHDOG defer 门，纯离线零接入 |
| 93 kev | jaredpalmer/kev | Apache-2.0 | 10598 / 2026-12-09（本日） | **观望** | 冻结评测纪律与本仓 ledger/frozen-config/read-once 已互为同构佐证，仓内无新机制可移植 |
| 94 NanoJev+S1-Arena | TianyuCodings/NanoJev + S1-Arena | MIT + Apache-2.0 | 2637+8 / 2026-10-16 | **观望** | 分布直出属模型结构/训练面（红线零接触）；S1-Arena 维持扫描入口候选（业主点头前零接入） |
| 95 MemOS | MemTensor/MemOS | Apache-2.0 | 12607 / 2026-12-09（本日） | **拒收**（本轮不接入） | 自演化记忆 OS=运行时自动写回面，与 state 四件套 append-only 业主治理模型冲突 |
| 96 SelfJev | jwuthri-cloud/SelfJev | Apache-2.0 | 33 / 2026-11-29 | **实施候选**（校准读出面切片） | 唯一显式 RLCD 闭环外源实现，验证读出面（Brier/ECE/conf-wrong）可零训练移植 |

**深钻锚选择与理由**：选 **96 SelfJev + 92 AnyJev**。判据=「JEV 自动推演 + 自我蒸馏」
契合度 × 机制可移植性（不装包/不下权重/不触研究面仍能落地）：
- SelfJev 是 backlog 96 原判「RLCD 轴 openjev-rlcd 之外唯一显式闭环」——与已建成的
  RLCD 个人训练法外环（monthly_review 校准聚合 Brier/Wilson + 反馈注入 + ExpeL 蒸馏）
  同轴度最高，其**验证读出面**（Brier/ECE 10-bin/confidently-wrong）是零训练可移植面；
- AnyJev 的 auto-decidable@risk 阈值 + 选项序翻转读出，恰好把 WATCHDOG {answer,p}
  defer 门（:1487-:1519）从「p 只记录」推进到「自动化域可量化」——自动推演的
  **自动化边界**问题，且 L0 读出数学（旋转平均+无标签先验除法）是模型无关纪律，
  口径可离线复算。93 kev 虽 HIGH 但属「方法佐证」无新机制；94 属结构/训练面；
  95 与治理模型冲突——三者均不入选。

---

## 二、锚 96 SelfJev 实施级深钻

### (a) 原始工作到底做了什么（一手证据）

**Fact（本日 gh api 一手，api.github.com）**：`jwuthri-cloud/SelfJev`，
description=「Self-hosted decision model (selfjev-4b) with a Jev-compatible API:
Python SDK, server, fine-tuning and RLCD.」Apache-2.0（代码）、33★、pushed
2026-11-29、archived=false、默认分支 master、homepage selfjev.dev、topics=
[classification, decisions, fine-tuning, guardrails, llm, llm-evaluation, lora,
python-sdk, qwen, self-hosted]。与 backlog 96 登记读数（Apache-2.0/33★/pushed
2026-11-29）**逐值一致**。

**Fact（README raw，gh api）**：
- selfjev-4b = Qwen3.5-4B + rank-64 LoRA adapter（230MB，vision 变体另发）；四类
  typed 答复：`Noul`（yes 概率）/`Choice`（逐选项概率）/`Score`（有序标尺位置）/
  `Multi`（多选各选项概率）；**直接对选项打分、不生成书面回答**；共享前缀树
  TreeServer 或 vLLM 后端两种引擎。
- TypeSafe Jev 兼容：`TYPESAFE_BASE_URL`/`TYPESAFE_API_KEY` 两环境变量即可把
  typesafe-sdk 指向自托管服务；默认模型名 `jev-latest` 由 selfjev-4b 应答。
- Decision Bench：3,657 题评测集（Text Decisions 1,991 / AI Response Review 946 /
  Record Reasoning 小集），含 expected answers、**provenance 与评分脚本**；
  实测 Text Decisions 95.7 vs Jev 97.2。
- **诚实披露三连（原文逐字）**：「The first two suites have AI-authored,
  AI-checked labels」「A fresh independent holdout remains necessary」「they come
  from the same authors and judges as SelfJev's training data, so they favour
  SelfJev」。训练来源披露：「use of Jev probabilities as a teacher signal」
  （模型卡注记）。

**Fact（docs/finetune.md + src/selfjev/training 文件树，gh api）**：
- `src/selfjev/training/` = {finetune.py, rlcd.py, losses.py, batching.py}；
  两命令：`selfjev finetune`（监督步）→ `selfjev rlcd`（校准步，`--init` 接续）。
- **RLCD 机制全貌**（finetune.md Part 2 逐字级）：对当前分布加噪声（sd 0.3）采
  8 个「try」概率 → 每个按混合 proper scoring rules 打分（默认
  `--reward log=1,brier=1,spherical=1`，可 `--reward brier=1,spherical=1` 去
  log 取最强 hedging）→ advantage=得分−均值 → 加 **KL anchor**（权重 0.05，
  锚=训练前一次性计算的模型自身概率）回拉 → 反传 LoRA。
- 文档自我澄清（逐字）：「Despite the name, none of this is reinforcement
  learning… what it does here is supervised fine-tuning with a calibration score
  as the loss.」
- 拉力对照表（finetune.md 原表）：sure-and-wrong（p(target)=0.05）时单例拉力
  log=0.95 / Brier=0.18 / spherical=0.05——**log 分对自信错误拉力最大，Brier/
  spherical 保 hedging**。
- 验证读出面：accuracy、cross-entropy、**Brier**、**ECE（10 bins）**、
  **confidently-wrong（conf ≥ 0.9）计数**；`rlcd` 以**最低验证 Brier** 选
  checkpoint；`train_meta.json` 记 base 修订、**data sha256**、每次验证。
- soft teacher 目标：`soft` 字段（教师概率）与硬标签按 `--soft-weight`（默认 0.5）
  混合；`scripts/train/jev_soft_targets.py` 从 Jev 概率写 soft 目标。

**Inference**：SelfJev 与本仓已建成外环的**同构点**在消费形态而非训练本体：
{answer,p} 单行概率契约 ≙ WATCHDOG {answer,p}（monthly_review.py:1487-:1519，
p 仅作答/弃门、禁再校准）；Brier 为主验证读出 ≙ replay T1 的 (p−y)² 聚合+
monthly_review calibration_bucket_summary；data sha256+每次验证留痕 ≙
config sha256 先入 ledger。「自我蒸馏」轴上它的独特点是 **KL anchor 纪律**
（少量批次不得把模型拖远离自身先验）与 **proper-scoring 拉力设计**（为何禁
log-score 主导的量化依据）。

**Hypothesis**：SelfJev 的 RLCD 与 Jev 官方 RLCD 的语义一致度未交叉验证
（33★ 单人项目、无论文，仅 selfjev.dev/research 自述）；其 Decision Bench
标签为 AI-authored（作者自披露），作外置评测集的可信度未经本仓 7-gate 评估。

### (b) 可移植性（对照反泄漏红线逐条）

| 机制 | 可移植? | 红线核验 |
|---|---|---|
| 验证读出面：ECE(10 bins)+confidently-wrong(conf≥0.9) 计数 | **可**（纯函数离线读出） | 零 LLM 零网络零新依赖；facts-only 显示行；p 仍为 spoken confidence、禁再校准拟合语义不变；H6：纯函数同输入位一致 |
| 「拉力对照表」理论佐证（log/Brier/spherical 单例拉力） | **可**（docs 侧登记） | 仅引用零正文复制；Apache-2.0 白名单内；沿延伸索引 69 张力对并列先例，不据外文改在册协议 |
| selfjev-decision-bench 外置评测集 | **观望**（候选档案，不下载） | HF 数据下载面零接触（业主红线）；AI-authored 标签+同源偏置双披露须如实入档；7-gate 未过前零接入 |
| RLCD 微调闭环本体（rlcd.py/LoRA/训练） | **不可** | 训练面零接入（backlog 96 原判）；研究管线零 mock 零训练；`selfjevai-sdk` 装包面零接触 |
| 权重（selfjev-4b/merged/4-bit） | **不可** | HF 权重下载面零接触（沿 92-96 批「不下载权重」口径） |

许可证：SelfJev **代码 Apache-2.0=白名单内**；但其对比表中 openjev/jpt-4b 为
CC-BY-NC-4.0（非白名单）——本锚只引 SelfJev 本体与 docs 文本，**不引任何
CC-BY-NC 项**。

### (c) 切片提案（≤3 条 M 级，含验收标准与触碰面）

- **SJ-1（M）校准读出增补：ECE(10 bins) + confidently-wrong(conf≥0.9) 纯函数**
  作为 `calibration_bucket_summary` 的兄弟读出，月度 digest 追加 facts-only 行。
  验收：①纯 stdlib/numpy、零 LLM 零网络零新依赖；②固定 fixture golden 测试
  （空记录→None 不崩、完美校准→ECE=0、p/y 缺失记录跳过与现行口径一致）；③同
  输入重跑位一致（H6 口径，n_jobs 语义不适用=无并行面）；④分箱边界约定写死
  （左闭右开）并有测试钉；⑤defer 门语义零改动、无再校准拟合输出。
  触碰面：`scripts/monthly_review.py`（新纯函数+汇总行）、`tests/` 新测试文件；
  0 ledger / 0 frozen / 0 研究面（src/aionis/）。
- **SJ-2（S）「拉力对照表」张力对登记（docs/backlog append）**：将 SelfJev
  finetune.md 三评分规则单例拉力表（confident-wrong 0.05：log 0.95 / Brier
  0.18 / spherical 0.05）登记为「本仓 Brier 为主读出 + 禁 log-score 优化面」的
  外源佐证，与在册 61（jevmark「proper score 打采样动作即崩」）↔ 69（RLCD²
  「打分布可用作奖励」）张力对并排第三点。
  验收：①append-only 零回改；②引文逐字+URL+本日复核日期注记；③写入前后
  guard 六值恒定；④十词终验 rc=1→写入后仅自身命中。
  触碰面：`state/backlog.md`（append-only）；如业主裁给理论节则 `docs/` 对应
  文件 append 段。
- **SJ-3（S）selfjev-decision-bench 扫描入口候选档案（不下载零接入）**：沿
  backlog 94「S1-Arena=扫描入口候选」先例顺延建档，档案必须含 AI-authored
  标签与同源偏置两处披露逐字。
  验收：①backlog append-only 登记；②零下载零装包零数据面网络；③披露原文
  两处逐字入档；④标注「候选≠启用，扫描接入须业主点头」。
  触碰面：`state/backlog.md`（append-only）。

### (d) 工作量预估 + 主要风险

- SJ-1：M（约 0.5 天）。主要风险=ECE 分箱约定分歧（以写死的边界约定+测试钉
  对冲）；无研究面风险。
- SJ-2/SJ-3：S（各 <0.5 天，可打包进一轮 docs 批）。
- **锚级风险**：①**小社区/单人维护**（33★，jwuthri-cloud 一人，pushed 2026-11-29
  即 10 天前）——沿 backlog 81（2★ repo）口径：读数不外推；本锚消费形态是
  「机制文档佐证+离线读出移植」，**不引代码依赖**，故停更不伤害已登记引用；
  ②许可证：本体 Apache-2.0 干净，但对比表混入 CC-BY-NC-4.0 项目——引用纪律
  已在 (b) 写死；③R LCD 语义一致度未核（Hypothesis）——所有切片只消费其
  **读出面/披露面**，不消费其训练声明。

---

## 三、锚 92 AnyJev 实施级深钻

### (a) 原始工作到底做了什么（一手证据）

**Fact（本日 gh api 一手）**：`nokia-applied-research/AnyJev`，description=
「Turn any LLM into a Jev-style decision model: typed decisions, real
probabilities, no training. (continue updating, welcome any issue and PR
request)」，Apache-2.0、1715★、pushed 2026-10-21、archived=false、homepage=
pypi.org/project/anyjev、topics=[calibration, decision-model, jev, jev-model,
llm, system-one, transformers, vllm]。与 backlog 92 登记读数**逐值一致**。
作者署名（README）：Nokia（Sunnyvale）+ Tencent Hunyuan + HK PolyU 九人。

**Fact（README raw，gh api）**——两条路径：
- **Training-free `Decider`（L0，零标签零训练）**：对 K 选项按**循环置换逐轮
  读取**答案位置 next-token 分布；**除以无标签输入估计的 label prior**+对 K 次
  旋转做平均，消除标签偏好与位置偏好。Qwen3-8B、BANKING77 20-way、300 测试项：
  raw→L0 = order-flip **0.230→0.073**、accuracy **0.747→0.803**、ECE
  **0.240→0.184**、**auto-decidable at ≤5% error 7.7%→46.3%**（证据路径
  `bench/results_v01/2026-09-22/Qwen__Qwen3-8B.json`；README 逐字声明「Every
  number in this README is read from committed JSON」）。
- **Rotation budget**：`calibrate_adaptive(route, unlabelled_tickets,
  target=0.01)` 用模型自身全轮读出作参照、零标签定停机阈；certified 1%
  disagreement 下 18 轮只读 7.2 轮，vLLM 2.2× 吞吐（docs/rotation_budget.md）。
- **Adaptive defer 门（Tacit）**：top-2 选项 log-prob 差 < `tau`（默认 0.5）判
  低置信 → 升级到模型自身推理；`max_cot_share=0.2` 硬上限（每 `cot_window=1000`
  次决策最多 20% 升级）；每次升级上报（`route=="cot"` 且保留第一遍），
  `tacit.stats` 计数。
- **Self-distilled Tacit**（1.7B–9B，HF morriszjm 系）：逐字「trained by
  self-distillation: the model learns to give, in one forward pass, the answers
  it reaches when it reasons. No human labels and no other model are involved.」
- **Level 契约**：每个 Decision 携带 `level`，`require="L0"` 令下游拒绝更弱
  读出（docs/levels.md）。
- 榜单读数：Decision Index 0.3 无训练 L0（Gemma-4-31B）Full 60.22，149 名中第 5
  （2026-10-12）；Tacitus 31B Full 66.47 并列第 3（2026-10-21）。

**Fact（arXiv abs 页，本日 WebFetch 一手）**：arXiv:2610.00831 =「AnyJev
Technical Report」，作者列表与 README bibtex 逐字一致（Jiamu Zhang 等 9 人）。
摘要核：readout「restricts the next-token distribution at the answer position
to the option tokens」；label prior estimated from unlabelled inputs；log-prob
「averaged… over the K cyclic rotations of the option list」；stopping rule
对全轮决策校验，verified 0.008 disagreement bound，10.6/18 轮（serving 实跑
7.3 轮），2.2× decisions/s。→ **backlog 92「论文身份未核」注记可解除**
（arxiv.org 一手 + README bibtex 双证一致；建议沿 append-only 先例在 backlog
补注解除而非回改）。

**Inference**：L0 的数学（K 次旋转平均+无标签先验除法）是**模型无关的读出
纪律**；对本仓的价值不在装包（不装 anyjev），而在两个口径：①风险阈值划自动
可判定域（auto-decidable@risk 是把 defer 门从「逐题口头 p」升级为「域级可
审计读数」的口径）；②选项序敏感性是可测量的（order-flip 率），本仓 WATCHDOG
单题 A/B/C 同样暴露于选项序，但从未测量。

**Hypothesis**：本仓月度 WATCHDOG 单题存在可测的选项序敏感（未经本仓数据
检验；名词指认区⑥ 2026-11-12 选项序翻转敏感度警示同轴，backlog 92 已并列）。

### (b) 可移植性（对照反泄漏红线逐条）

| 机制 | 可移植? | 红线核验 |
|---|---|---|
| auto-decidable@risk 口径（风险阈值 r 下 p≥阈 的自动可判定份额+域内经验错误率） | **可**（对既有 (p,y) 校准记录离线复算的纯函数） | 零 LLM 零网络零新依赖；Wilson 95% CI 沿既有读出口径；facts-only 显示；不改 defer 门语义（backlog 92「不改判定门」逐字遵守）；H6：纯函数位一致 |
| 选项序翻转 sidecar 探针（季度一次，同一月度末会话内追加第二 bounded question，只记录不进门） | **可**（须业主点头——触碰会话契约面） | 原题先行且语义零改动；探针行约十 token 量级（沿 WATCHDOG 注记输出体量）；回复仅记录轨迹+permutation 元数据；无统计显著性声称（沿 p 口径纪律）；月度会话零新增 |
| level 契约（require="L0" 拒绝弱证据） | **可**（仅作纪律佐证登记） | 与 Fact/Inference/Hypothesis 三分账同构，docs 侧引用 |
| 升级硬上限（max_cot_share/cot_window） | **可**（仅作 WORKFLOW 止停条件外源对照登记） | docs/backlog append-only |
| anyjev 装包 / Tacit·Tacitus 权重 / vLLM 部署 | **不可** | 装包零接触；HF 权重下载面零接触；研究面零改动（backlog 92 原判） |

许可证：Apache-2.0=白名单内；Tacit 权重承袭基座 Apache-2.0（README 声明），
数据集各自许可（THIRD_PARTY.md）——本仓零下载，许可证风险≈0。

### (c) 切片提案（≤3 条 M 级，含验收标准与触碰面）

- **AJ-1（M）auto-decidable@risk 离线读出纯函数**：输入 (p,y) 校准记录
  （现行 `_collect_prediction_records` 同源），输出 r∈{1%,5%,10%} 阈值下的
  auto-decidable 份额、域内经验错误率、Wilson 95% CI；与 backlog 92 读数
  7.7%→46.3% 仅口径同构、域不同（BANKING77 vs 本仓预测记录）如实注记。
  验收：①建议**新文件** `scripts/auto_decidable_readout.py` + `tests/` 新测试
  （零改动 monthly_review 主体以降爆炸半径；若业主偏好并入 engine 侧亦可，
  触碰面改 `scripts/monthly_review.py` 新纯函数）；②golden fixture 测试（空
  记录→空读出、全 defer→份额 0、完美分离→域内错误率 0）；③同输入重跑位一致；
  ④零网络零 LLM 零新依赖；⑤显示层 facts-only，判定门零改动；⑥带
  `*_NO_LEDGER=1` 式可复现模式（沿 scripts 惯例），ledger 零写。
  触碰面：新文件两个（脚本+测试）或 monthly_review+tests；0 frozen / 0
  src/aionis/。
- **AJ-2（M）WATCHDOG 选项序翻转 sidecar 探针（季度≤1 次，记录性）**：同一
  月度末 23:35 会话内、原题应答完成后追加第二条 bounded question（A/B/C 序
  置换），回复与 permutation 元数据（含快照 SHA256，沿 replay 结构）仅记录；
  聚合为序稳定率读出，对照 AnyJev 0.230→0.073 外源点与名词指认区⑥ 同轴。
  验收：①原 A/B/C 问题先行且逐字不变；②探针输出约十 token 量级、单行 JSON
  同契约（复用 parse_bounded_answer，置换序回复解析有单元测试）；③记录字段
  含 permutation 与 snapshot SHA；④频率上限硬编码（自然季 ≤1 次）防漂移；
  ⑤**须业主点头后施工**（会话契约面）。
  触碰面：`scripts/monthly_review.py`（问题常量+记录收集+聚合读出）、
  `tests/`；运维 runbook 一行季节奏注记。
- **AJ-3（S）升级上限+level 契约同构对照登记（docs/backlog append）**：
  max_cot_share/cot_window 千次硬上限 ↔ WORKFLOW 止停条件/预算红线；
  `require="L0"` 拒弱证据 ↔ 三分账证据等级纪律。两处并列登记不择优偏引。
  验收：①append-only；②引文逐字+本日复核注记；③guard 六值恒定；④十词
  终验 rc=1→写入后仅自身命中。
  触碰面：`state/backlog.md`（append-only）。

### (d) 工作量预估 + 主要风险

- AJ-1：M（约 0.5-1 天，含测试+注记）。风险低——最大风险是口径被误读为
  「本仓预测可自动化」的准许（报告与输出行必须 facts-only+域不同注记）。
- AJ-2：M（约 0.5-1 天+季度运维节律协调）。主要风险=**会话契约面膨胀与门
  语义污染**——三纪律对冲（原题先行逐字不变/探针后置只记录/季频硬上限）；
  次要风险=季度节律进 runbook 的维护成本。
- AJ-3：S（<0.5 天）。
- **锚级风险**：①维护活跃度=中上（Nokia 官方 org、1715★、CI badge、ROADMAP
  活跃+help-wanted 文件），但 pushed 2026-10-21 距今约 7 周——口径引用不受
  停更影响，无依赖引入风险；②论文=Technical Report（arXiv:2610.00831）非
  同行评审——读数消费时沿「无官方旁证如实注记」已升级为「官方一手已核」，
  但评审地位如实注记；③BANKING77 分类域读数不外推金融域（backlog 92 原判
  沿用）。

---

## 四、其余 3 锚裁决

- **93 kev —— 观望。** 理由：其冻结评测纪律（「read each test set only once
  per released model」「Kev 1.0 trains nothing new. It fixes the checkpoints,
  cards, evaluation suites…」、Hub revision pin+SHA-256、PLAN.md 负结果账）
  与本仓 config_committed 先于观测/H6/冻结 5 个月验证窗互为**佐证**而非增量
  ——仓内已无新机制可移植，剩余接入面只剩 HF 权重/数据下载（红线零接触）。
  证据：github.com/jaredpalmer/kev README（EVAL SUITES frozen 徽章 :9、
  read-once 句 :48、Kev 1.0 冻结句 :65；本日 gh api 一手复核）。
- **94 NanoJev+S1-Arena —— 观望。** 理由：分布直出机制属实（README 逐字
  「states and questions in, complete probability distributions out. Zero
  output-token decoding.」，本日复核）但属模型结构/训练面（decision heads+
  训练管线），本仓零训练零权重红线内无实施切片；S1-Arena（arXiv:2610.21244
  「System1-Arena: Which Decisions Can Be Left to System 1?」~100K 题+
  leaderboard）维持 backlog 94「扫描入口候选」原判，业主点头前零接入。
  证据：github.com/TianyuCodings/NanoJev README :5/:7（本日 gh api 一手）。
  边注：README 另揭示 **JevHarness**（TianyuCodings/JevHarness，「Let an LLM
  build task-specific decision harnesses…optional refinement using rewards
  and execution traces」）——未在 92-96 登记册内，如业主认为有轴价值须走
  独立 intake，不在本报告展开（Hypothesis 级）。
- **95 MemOS —— 拒收（本轮不接入）。** 理由：「Self-evolving memory OS」
  是运行时自动写回/自演化面，与本仓 state 四件套 append-only、状态突变权归
  业主的治理模型直接冲突；其记忆采集/巩固/淘汰生命周期概念已被 state 四件套
  +monthly_review lesson_seeds/ExpeL 蒸馏+前沿吸收节既有裁定（Mem0/A-MEM/
  Hindsight 写回契约语义零改动）覆盖；装包部署面零接触。证据：
  github.com/MemTensor/MemOS 仓 description（本日 gh api 一手；12607★/pushed
  2026-12-09 活跃度本身不构成豁免——冲突在治理语义不在质量）。

---

## 五、Fact / Inference / Hypothesis 三分账

**Fact（本报告全部本日一手：gh api api.github.com ×9 次、WebFetch arxiv.org
×1，全程 ≥2.2s 间隔）**
1. 五仓 license/★/pushed/archived/description 逐值（与 backlog 92-96 登记读数
   全部一致；kev 10586★→本日 10598★ 为自然增长，非矛盾）。
2. AnyJev：L0 三读数（order-flip 0.230→0.073 / acc 0.747→0.803 /
   auto-decidable@5% 7.7%→46.3%）+ECE 0.240→0.184（README 表，证据路径
   bench/results_v01/2026-09-22/Qwen__Qwen3-8B.json）；rotation budget
   （target=0.01、7.2/18 轮、2.2×）；adaptive defer 门参数面
   （tau/max_cot_share/cot_window/route/stats）；level 契约；
   **arXiv:2610.00831 身份已核**（题名+九作者列表双证一致）。
3. SelfJev：RLCD 机制全貌（8 tries/sd 0.3、--reward 混合评分、KL anchor 0.05、
   rlcd 按最低验证 Brier 选 checkpoint）；验证读出面五件
   （acc/CE/Brier/ECE-10bin/conf≥0.9 计数）；train_meta.json 纪律
   （data sha256+每次验证）；训练来源「Jev probabilities as a teacher signal」；
   诚实披露三连逐字。
4. kev：冻结纪律三句逐字（read-once / fix-then-compare / revision pin+SHA256）。
5. NanoJev：逐字句确认 + S1-Arena 论文题名与 ~100K 题读数 + JevHarness 存在。

**Inference（由 Fact+本仓红线推演，非直接观测）**
1. 两锚「读出口径/纪律可移植、训练与权重面不可移植」的切分判定。
2. auto-decidable@risk 可由本仓 (p,y) 校准记录离线复算的可行性判定。
3. AnyJev 维护活跃度「中上」、SelfJev「小社区停更风险高但不伤引用形态」的评级。
4. AnyJev L0 数学是模型无关读出纪律的判定（依据=摘要 readout 描述+README
   how-it-works 表，未逐行读源码）。

**Hypothesis（未检验，登记待验）**
1. 本仓 WATCHDOG 单题存在可测选项序敏感（AJ-2 的立项前提）。
2. ECE-10bin/conf-wrong 读出对 24 个月回放窗口有诊断增量（SJ-1 的价值前提）。
3. SelfJev RLCD 与 Jev 官方 RLCD 语义一致度（33★ 单人无论文，未交叉验证）。
4. JevHarness 对本仓「LLM 构建决策 harness」轴的价值（未 intake）。

---

## 六、建议下一步（哪些切片值得排进 backlog）

1. **AJ-1（auto-decidable@risk 离线读出）**——最高优先：纯函数零研究面风险，
   直接量化 WATCHDOG defer 门的自动化域，与 backlog 92 HIGH 锚互锁；建议下一
   运维轮以 S/M 单任务施工。
2. **SJ-1（ECE-10bin + conf≥0.9 读出）**——次高：与 AJ-1 同批施工（同读出面族、
   同测试基建），一轮双收。
3. **AJ-2（序翻转 sidecar 探针）**——**须业主点头**（触碰月度末会话契约面，
   虽只记录）；点头后作为下一自然季的开始节施工。
4. **SJ-2 / AJ-3 / SJ-3（三件 docs/backlog append 批）**——可打包进一轮 docs
   lane（沿轮 175 纯增先例：numstat 纯增+guard 六值恒定+十词终验）。
5. **backlog 92 补注（论文身份已核）**——沿 append-only 先例补一行
   「arXiv:2610.00831 身份已核（本日 arxiv.org+README bibtex 双证）」，
   零回改。建议与第 4 项同批。
6. **不建议**：任何装包（anyjev/selfjevai-sdk）、任何 HF 权重或数据集下载、
   任何训练面接入、MemOS 接入——均触既有红线或治理冲突，五锚原判「仅引用
   零接入」的边界在实施级深钻后**全部维持**，本报告只在零接入边界内开辟
   读出/登记两类切片。
