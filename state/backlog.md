# state/backlog.md — candidates, not committed

> Add ideas here during a sprint; evaluate at milestone boundaries. Do NOT interrupt the current
> task. See `WORKFLOW.md` §6 (freeze rules).
>
> 2026-09-21 轮 99 刷新：已完成项移入文末"已完成"区。owner-gated 研究项的权威清单在
> `tasks/active/TASK-RES-*.md`，此处只留指针。

## 开放候选

- **Phase B OOS panel.** `scripts/phase_b_run.py` predates the schema-2 OOS-persistence wiring;
  pass `oos_state` / `oos_base` to `save_run` + a solo B rerun so all 4 phases demo the fit charts.
  **S** task.（与 blockers 的 uv.lock sig 处置联动——先裁 sig 再跑 rerun。）
- **E2 build (LLM macro-causal, cutoff-controlled).** Blocked on TASK-STRAT owner decision.
  See `../docs/phase-e2-preregistration.md`, `../decisions/ADR-005-e2-underpowered-e3-forward-live.md`.
- **E3 forward-live launch.** The only POWERED zero-leak path; calendar-gated（9-30/10-31 影子窗，
  10-01 04:05 自动化已武装）。See `../docs/phase-e3-preregistration.md`.
- **Earnings as abstain / event-study event.** Zero-LLM abstention table (RD-08) covers
  FOMC/CPI/NFP/13D but NOT earnings; `earnings_8k_forward.py` exists so the PIT path is open.
  **BLOCKED until**: E3 headline HOLD lifted AND new owner-approved pre-registration/config
  (new event type = scope expansion; 7-gate; new ledger row). Never mutate B/C/D/E1. **M**.
- **SIC vintage.** SIC is current-snapshot (mild lookahead for reclassifiers); low priority
  (small effect). **M** task.
- **evals/cases golden fixtures.** Slot in once E3 forward-live produces commit/reveal fixtures.
- ~~**Slice 2 review LOW×5 cleanup（advisory）。**~~ **完成清账（10-05 轮 184）**：docstring 首跑注记
  ×3、structlog `forward_persist_real_ledger` warning、`persist_snapshot` DRY 均已在早前轮落地；
  最后一项 `keyfn = str.upper` 别名化简本轮落地（行为等价，forward 电池 EXIT=0）。

- ~~**i18n 字典按语言拆块（轮 201 候选）。**~~ **完成（10-06 轮 201，375064b19）**：每路由 -95KB；dict-zh 静态/dict-en 动态；audit+3 契约适配。

- **恢复道"仅重试软败步骤"策略（反思四 §一.3）。** 23:53 恢复道在 ok_committed 时 SKIP——软败步骤的
  数据最坏陈旧 24h+（如 GDELT 源缓存夜）。变更为"软败步骤选择性重跑"影响通道核心语义（幂等性/记账/
  push 边界），需 owner 对通道策略表态后专轮设计。**M**。

<!-- 以下五条=2026-11-12 iterate 轮 backlog-candidates-register 登记（研究面/代码级候选，
     全部不上施工：研究面须 mission 指名+预注册+config_committed，见各条触发条件） -->

- **purgedcv effective_n_trials / min_track_record_length（DSR n_trials 升级 + SR 最短跟踪记录）。**
  安装版 purgedcv 0.1.2 顶层已导出两函数名（2026-11-12 实测 `import purgedcv; dir()`；License MIT），
  能力在但语义属**研究面**（DSR/SPA 判定族=src/aionis/eval/ 面）。**触发条件：mission 明确指名研究面** +
  新预注册（N 计数口径随 config 冻结入 prereg 附录）+ `config_committed` ledger 行——三者缺一不上施工。
  来源：iterate 轮外向调研条目 2；与前沿吸收 #10（DSR 试验计数通缩+minTRL）同族。
- **langextract 结构化抽取辅助试点。** Apache-2.0（白名单内），但 extraction 面属研究管线
  （src/aionis/extraction/）——**试点限 tests/fixtures 标注层**（labeled fixture 合规域），绝不入真实
  抽取管线；扩至真实抽取须预注册 + mission 指名 + 新 ledger 行。来源：iterate 轮外向调研条目 3。
- **Harvey-Liu-Zhu t≥3.0 门槛入 docs/RESULTS.md（稳健性并列呈现）。** 多重检验视角与既有两尾预注册
  判定**并列呈现**候选，append-only 勘误语义，**不改判定门**（主检验=预注册两尾不变，HLZ 仅附录
  视角）。触发条件：业主对 RESULTS.md 呈现面点头。来源：iterate 轮外向调研条目 4。
- **fja05680/sp500 PIT 成员双源对照。** constituents_on 单源的双源审计候选（scripts/ 审计类，不改
  研究管线）；**只认 MIT 原仓**，fork/转载不认。**M**。触发条件：审计轮 mission 指名。来源：iterate
  轮外向调研条目 4。
- **Jev 代码级候选（{answer,p} 输出契约 + --propose 预测陈述字段 + Brier 式月末对账）。** 判别层输出
  附概率陈述、提案卡带预测字段、月末对账命中记录（裁决与两栏分析见
  `reports/audits/2026-11-12-iterate-round.md` Jev 章节）。**诚实边界**：GLM 概率未校准、仅路由用——
  不得作校准概率消费；月度小样本对账仅**记录性**校准，禁任何统计显著性声称。触发条件：mission 指名 +
  预注册（涉 eval 呈现面）；provider 红线不变（不接 Jev API/typesafe-sdk）。来源：iterate 轮 Jev 专题
  （backlog-candidates-register 条）。
  延伸索引⑦（2026-11-13 append，frontier-citation-anchors；仅引用不装包不接入）：arXiv:2611.11480
  「Beyond Ranking: Are Decision Models Calibrated Relevance Scorers?」（cs.IR 2026-11-08，
  fox_fetch 一手复核可达）实测 Jev 原生概率**过自信**（>0.9 分带仅 66% 相关、需 2 参数校准修复）——
  上方「GLM 概率未校准/对账仅记录性/禁显著性声称」诚实边界的独立第三方实证；不接 Jev
  API/typesafe-sdk，provider 红线不变。
  延伸索引⑧（2026-11-13 append，frontier-reading-index；阅读清单锚，不装任何条目不引任何包）：
  awesome-decision-models（github.com/AnotiaWang——hosted APIs/open-weight 模型/runtimes/SDKs/
  applications/benchmarks/papers 分节导航，System One/typed-decisions 域；GitHub API 一手复核
  license spdx=CC0-1.0、715★、pushed 2026-11-13 仍活跃）——按延伸索引① CC0 仅索引用途先例，
  登记为后续 Jev 生态扫描单一入口（在册① awesome-system-one/② awesome-jev 两清单外覆盖面
  最全）。**如实标注**：CC0-1.0 非白名单代码许可（MIT/Apache/BSD），仅限阅读清单域；清单内
  任何条目不得因入册本索引而获得装包资格，装包仍须 7-gate+白名单+业主点头。
  延伸索引⑨（2026-11-13 append，frontier-reading-index；两篇张力论文并列引用锚，不择优偏引）：
  arXiv:2611.12521「Can the Confidence and Decisions of System 1 Models Be Trusted?」
  （cs.LG 2026-11-09）实测 provider confidence=**闭式散度变换**（1−H(p)/ln K；Clef-27B 为
  normalized margin）而非经验准确率，且一请求捆多问引致跨问定向干扰（Tev1-0.8B 二值翻转
  11.7-22.4%）；arXiv:2611.15592「Small Heads, Strong Decisions」（cs.AI 2026-11-11）受控
  同协议重训五种 readout，称一 prompt 读全问与逐问精度**相当**（1.6× 推理加速）——两文对
  「多问捆绑」结论相反（任务域/模型不同），张力如实并列，不据任何一篇改在册协议。补强对象：
  上方「GLM 概率未校准/对账仅记录性/禁显著性声称」诚实边界（12521 系 ⑦ 过自信读数的机制侧
  补强）与 WATCHDOG 单问单发+预枚举设计（`scripts/monthly_review.py:1274-1281`）的独立第三方
  实证/反向佐证；两篇 abs 页本会话 fox_fetch 复核可达。**注记**：不据此对 GLM 三 provider 概率
  作任何校准拟合（n=1 月度 p 记录禁检测拟合在册红线，#15 同款口径；WATCHDOG 常量内
  「禁再校准拟合」措辞同源）。
  延伸索引⑩（2026-11-13 append，frontier-citation-anchors；纯引用锚，不跑分不装包不接入）：
  S1CogBench（arXiv:2611.00911「What System One Decision Models Can and Cannot Do on
  Cognitive Experiments」，cs.CL 2026-10-31，Dengzhe Hou/Kazunori D Yamada；repo=
  github.com/dengzhe-hou/S1CogBench，license spdx=MIT 白名单内，本会话 GitHub API
  复核一手、pushed 2026-11-13 仍活跃）四重外部印证（abs 页+README :46 本会话逐句复核）：
  ①「a fast, well-formed decision does not show that the model used the evidence」——
  **格式合规≠语义合规**，反泄漏核心关切的独立第三方表述；②「aggregate scores hide how
  decisions respond to conditions」——**总分藏条件响应**，逐条对账呈现（A5
  `reconcile_predictions` judgments/facts 分账，`scripts/monthly_review.py:978`）不总分管总
  口径的旁证；③ README :46 逐字：Python 3.12 将内建 float `sum()` 改补偿求和，27 mode 中
  6 个浮点末位漂移、复现 2026-10-26 CPU validation 须逐位回到 3.11——**H6 位一致+uv.lock
  钉版纪律的直接外部实证**（解释器小版本即破位一致，钉版非仪式）；④「speed comes mainly
  from answering without generation」——速度=不生成，判别/生成成本结构对照注记
  （`docs/ops-local-refresh.md:327`）同向印证。**边界注记**：跑分须接 Jev API=违 provider
  红线（池仅 GLM/SiliconFlow/ModelScope），repo 仅引用不克隆不装不跑；读数不构成对 GLM
  三 provider 概率的任何校准拟合动作（#15 同款口径）。
  延伸索引⑪（2026-11-13 append，frontier-citation-anchors；Apache-2.0 登记仅引用，不装插件
  不接入）：johantor/brain（github.com/johantor/brain，license spdx=Apache-2.0 白名单内，
  本会话 GitHub API 复核一手、pushed 2026-11-13 仍活跃）三原则与月度 reflexion/backlog 门禁
  同构（README 本会话逐行复核）：① shadow 起草+人工 keep/pin/forget（README :11-12「drafts
  lessons in shadow mode…you keep, pin or forget each one」）≡ backlog 候选区仅登记不动
  （登记≠采纳，人工门保留）；② 反射输入不存外部文本（:33「cannot plant text that a later
  reflection reads」防注入边界）≡ 引用面不进判定面在册口径；③ 每 reply 计一次 token
  （:30「each reply counted once, subagents included」）≡ per-call 用量记账纪律。
  **边界注记**：仅引用；不装插件不挂 hook；brain 系会话级常驻工具，与 Aionis「无后台长驻
  进程」红线结构性冲突，永不引入。
  延伸索引⑫（2026-11-13 append，frontier-citation-anchors；独立生态总目页登记为 Jev 生态
  扫描第四入口，仅引证不复用）：jevtypesafeai.com/ecosystem（页面自述「independent
  roundup, not official」、source of truth=typesafe.ai，本会话 fox_fetch 一手复核可达；在册
  ① awesome-system-one/② awesome-jev/⑧ awesome-decision-models 三清单外第四扫描入口，
  覆盖 MCP servers/浏览器扩展/CLI/routers/SDK/游戏/providers 网关）。引证两点：
  （a）context compaction 描述「verbatim, no lossy summary」与活文档取舍纪律（append-only
  原文留档、勘误不回改、禁有损摘要重写）同向；（b）jev-loop-detector 四态
  progress/repeating/stuck/escalate 与恢复道惯例同构（推进/重复/卡死/升级）。
  **边界注记**：页面无逐件许可声明，star 数与命令页方自述「approximate—check each repo
  before installing」；页内任何工具装包须逐件 7-gate+许可证白名单+业主点头，入册本索引不
  获得装包资格；页内 jgrep 系外向调研 medium 未圈入项，维持原判不新增。
  延伸索引⑬（2026-11-13 append，frontier-citation-anchors；仅引用零接入）：arXiv:2611.16321
  （决策信息集中中间层——纯架构效率研究；Aionis 系外部 API 消费者，provider 侧架构不可
  触碰、无接入面）。adaptation 口径：仅作 Jev 索引延伸登记（架构类目引用），仓库任何
  「中间层/信息集中」类改动均须 mission 指名+预注册，不入本索引射程。
  **边界注记**：仅引用零接入；零新依赖零 SDK 零框架；provider 红线不变。
  延伸索引⑭（2026-11-13 append，frontier-citation-anchors；仅引用零接入）：arXiv:2611.00496
  （typed 接口生产偏见审计口径）。adaptation 口径：与 bounded answer {answer,p} 固定契约
  同构——「固定形状输出→事后只读审计」纪律（parse_bounded_answer :1363/--verify-bounded
  面），只借审计口径不接入其工具链。
  **边界注记**：仅引用零接入；零新依赖零 SDK 零框架。
  延伸索引⑮（2026-11-13 append，frontier-citation-anchors；仅引用零接入）：arXiv:2611.09264
  （数字轻推可操纵 System One 判决的实证）。adaptation 口径：支持环1b 注入纪律——校准
  反馈只注入 facts only 统计+固定禁令字面（CALIBRATION_FEEDBACK_NOTE
  monthly_review.py:1427；prohibition≠disposition），数字呈现永不作诱导性轻推。
  **边界注记**：仅引用零接入；零新依赖零 SDK 零框架；呈现≠校准红线重申。
  延伸索引⑯（2026-11-13 append，frontier-citation-anchors；仅引用零接入）：arXiv:2611.01015
  （IJev，Jev 生态条目）——延伸索引登记；具体内容待引用时一手复核，本条不转述不装包。
  **边界注记**：仅引用零接入；零新依赖零 SDK 零框架。
  延伸索引⑰（2026-11-13 append，frontier-citation-anchors；仅引用零接入）：arXiv:2610.42148
  （Flide，Jev 生态条目）——延伸索引登记；具体内容待引用时一手复核，本条不转述不装包。
  **边界注记**：仅引用零接入；零新依赖零 SDK 零框架。
  CLE 参照登记（2026-11-13 append，frontier-citation-anchors）：arXiv:2610.33956（continual
  learning 评估）=飞轮验收口径参照（continual learning，运维面 A/B 设想，未开工）——运维面
  「带 active lessons vs 清空 lessons」月度对照设想（非研究面对照）；未开工只登记，启用须
  业主点名+独立 mission。
  延伸索引⑱（2026-11-14 append，frontier-citation-anchors；仅引用零接入）：arXiv:2610.38211
  （RainCheck，high）——BSS 相对 climatology 基线带 95% CI 的报告口径；泄漏感知评估与
  PurgedGroupKFold+embargo 立场第三方同构。adaptation 口径：环1a 校准聚合
  （calibration_bucket_summary :1059 五桶+Wilson 95% CI+mean Brier）报告语言参照——相对
  基线读数带 CI 不裸报点值；PurgedGroupKFold+embargo=在册研究面方法论，仅第三方印证零改动。
  **边界注记**：仅引用零接入；零新依赖零 SDK 零框架；研究面零改动。
  延伸索引⑲（2026-11-14 append，frontier-citation-anchors；仅引用零接入）：arXiv:2610.28979
  （Anytime-Valid，high）——月度连续监控须 anytime 校正+not-enough-data 数学。
  adaptation 口径：环1 月度连续对账（reconcile/Brier/Wilson 面）统计语言远期参照——连续
  监控读数须 anytime 校正、样本不足=如实 not-enough-data 不硬判；当前面零改动，启用须
  业主点名。**边界注记**：仅引用零接入；零新依赖零 SDK 零框架。
  延伸索引⑳（2026-11-14 append，frontier-citation-anchors；仅引用零接入）：arXiv:2609.14138
  （LIMBO，high）——回放非免费、注入须显式预算。adaptation 口径：环2/步 6 INSIGHT 注入
  预算口径锚——反哺行（校准事实入 lessons）占 INSIGHT 0-2 条额度中 1 条（runbook 步 6
  注记行同批落），lessons 重放不无限倾倒。**边界注记**：仅引用零接入；零新依赖零 SDK
  零框架。
  延伸索引㉑（2026-11-14 append，frontier-citation-anchors；仅引用零接入）：arXiv:2611.14465
  （One Curve，medium）——BSS 权重语义=better-than-chance 数学正身+桶级
  |桶均 p−桶命中率| 语言。adaptation 口径：环1a 桶表读数语言参照——桶级差距绝对值呈现；
  BSS 语义仅作理解参照，不作研究面度量改动。**边界注记**：仅引用零接入；零新依赖零 SDK
  零框架。
  延伸索引㉒（2026-11-14 append，frontier-citation-anchors；仅引用零接入）：arXiv:2606.15306
  （LatentGym，medium）——探索/利用分离=环3「注入≠利用」验收观察口径。adaptation
  口径：注入（lessons/insight 进 prompt）与利用（据此改 p/阈值）分离纪律第三方同构；
  A/B 启用须业主点名。**边界注记**：仅引用零接入；零新依赖零 SDK 零框架。
  延伸索引㉓（2026-11-14 append，frontier-citation-anchors；仅引用零接入）：arXiv:2406.07817
  （nci/scores，Apache-2.0——本轮调研唯一一手核实许可证合规仓库）——isotonic/分位桶+
  度量名词表。adaptation 口径：只借度量名词表与分桶口径（环1a 校准聚合语言参照），不装包
  不克隆。**边界注记**：仅引用零接入；零新依赖零 SDK 零框架；白名单内≠装包资格。
  延伸索引㉔（2026-11-14 append，frontier-citation-anchors；仅引用零接入）：arXiv:2610.29288
  （Time-Uniform Dependent CLT，low）——序列依赖 CI 稳健化远期方向，仅 backlog 登记。
  adaptation 口径：环1 序列依赖下 CI 稳健化远期参照，当前 Wilson 面零改动；启用须业主
  点名+独立 mission。**边界注记**：仅引用零接入；零新依赖零 SDK 零框架。
  延伸索引㉕（2026-11-14 append，frontier-citation-anchors；仅引用零接入，三源一位=论文+repo+
  官方博文）：Hindsight——arXiv:2512.12818「Hindsight is 20/20: Building Agent Memory that
  Retains, Recalls, and Reflects」（cs.CL 2025-12-14，abs 页本日 fox_fetch 一手复核可达；四逻辑
  网络 world facts/agent experiences/entity summaries/evolving beliefs 区分 evidence 与 inference、
  三操作 retain/recall/reflect）；repo=github.com/vectorize-io/hindsight（license spdx=MIT 白名单
  内，本日 GitHub API 复核 60917★、pushed 2026-11-13 活跃、未 archive）。三锚映射：①facts-beliefs
  分离 ≡ 呈现面 facts-only 统计与判断分层（环1b CALIBRATION_FEEDBACK_NOTE
  `monthly_review.py:1431` 本日实测；「呈现≠校准」）；②retain/recall/reflect 三操作 ≡ 三环
  聚合→注入→蒸馏（design 报告 §2）同构；③去重前置过滤（写前先查等价）≡ prop: 去重键+`event:`
  UPDATE(supersedes)/NONE 引用式接替（`monthly_review.py:1211` EVENT_OP_RE 本日实测）的写前
  语义。**边界注记**：Hindsight 系 20B 级 backbone 记忆架构，其权重/API=provider 红线（LLM 池仅
  GLM/SiliconFlow/ModelScope，MIT 合规≠接入资格）；若去重语义被点名借鉴，实现须**零 LLM 零
  嵌入**（确定性文本键比对，prop: 同款）；仅引用零接入；零新依赖零 SDK 零框架。
  延伸索引㉖（2026-11-14 append，frontier-citation-anchors；仅引用零接入）：github.com/
  tigerless-labs/agent-memory（license spdx=MIT 白名单内，本日 GitHub API 复核 4317★、pushed
  2026-11-12 活跃）。三映射（语义源=iterate 轮 12 调研一手核实）：①sleep-time 整理道（闲时离线
  整理，整理不在请求路径）≡ 晚间通道离线批处理对照（夜间整理、白天只读消费）；②Markdown 单一
  事实源 ≡ state/*.md 单一事实源纪律（handoff/current/backlog 不双轨不镜像）；③分级读取（按需
  分层加载）≡ night_package refs 一跳摘要分层读取（轮 128-续2）同构。**边界注记**：仅引用零
  接入；零新依赖零 SDK 零框架；不引入其任何服务/常驻组件（无后台长驻进程红线）。
  延伸索引㉗（2026-11-14 append，frontier-citation-anchors；仅引用零接入）：arXiv:2502.12110
  （A-MEM，memory evolution 更新优于追加）；repo=github.com/agiresearch/A-MEM（license spdx=MIT
  白名单内，本日 GitHub API 复核 1214★、**pushed 2025-12-12 起约 11 个月未更新——停更态如实
  注记**）。映射：新记忆触发旧记忆更新而非无限堆叠 ≡ 轮 128-续3 UPDATE(supersedes) 引用式接替
  （`docs/ops-local-refresh.md:386` lessons 块格式节）**成对闭环**——A-MEM 供「何时该更新」的
  语义正源，在册契约供「如何不回改地更新」（append-only 引用式标记，与 ledger 新行不覆盖同构）。
  **边界注记**：仅引用零接入；零新依赖零 SDK 零框架；repo 停更如实注记。
  延伸索引㉘（2026-11-14 append，frontier-citation-anchors；仅引用零接入）：github.com/searls/
  todo_or_die（license spdx=MIT 白名单内，本日 GitHub API 复核 361★、pushed 2026-07-15）——
  **逾期显式爆发+严格时间门**：TODO 带死线、到期未清即运行时显式报错，不让待办无声滑过。映射 ≡
  backlog 老化 deadman 开火（--propose 实弹 5 张先例，轮 128-续2）同族语义：逾期=显式信号非静默
  腐烂。**边界注记**：仅借语义零接入（Ruby gem 非本栈）；零新依赖零 SDK 零框架。
  延伸索引㉙（2026-11-14 append，frontier-citation-anchors；仅引用零接入）：evidentlyai/evidently
  （license spdx=Apache-2.0 白名单内，本日 GitHub API 复核 8062★、pushed 2026-09-29 起约 6 周
  未更新——停更态如实注记）——**reference-vs-current 两窗口呈现范式**：漂移/质量呈现用「参考窗
  vs 当前窗」并列对照，不裸报单窗点值。映射 ≡ 环1a 校准聚合（calibration_bucket_summary
  `monthly_review.py:1060` 本日实测）呈现语言参照：参照对象=基线/climatology（p̄、BS_base），
  当前对象=本月读数，两窗并列。**auto-Tests 自动派生阈值明确不采**（自动阈值=数据拟合，与
  n=1 月度 p 记录禁检测拟合在册红线冲突）。**边界注记**：仅借呈现范式零装包；零新依赖零 SDK
  零框架；研究面零改动。
  延伸索引㉚（2026-11-14 append，frontier-citation-anchors；仅引用零接入）：arXiv:2611.03928
  「Sequential auditing of connected forecast errors under partial observations」（cs.LG
  2026-11-02，abs 页本日 fox_fetch 一手复核可达）——**缺失 outcome 审计停止语义**：评估所需
  true outcome 部分缺失时，审计在「已观测标签足以判定」或「检索预算耗尽」处**显式停止**，缺失
  本身是一等审计事实而非可忽略噪声。远期参照 ≡ 当前 resolved=0 时环2 insight 降级（「本月无
  resolved 对账行，insight 步跳过」）与 L2 gate not-enough-data 三态的同族延伸。adaptation
  口径：远期参照仅登记，启用须业主点名。**边界注记**：仅引用零接入；零新依赖零 SDK 零框架；
  研究面零改动。
  延伸索引㉛（2026-11-14 append，frontier-citation-anchors；仅引用零接入，**真增量登记——写回
  契约已在册不重登**）：arXiv:2504.19413（Mem0 论文侧；mem0ai/mem0 Apache-2.0 四操作写回契约
  已在册=`docs/ops-local-refresh.md:386` lessons 块格式节[轮 128-续3]+reports/design/
  2026-11-11-super-agent-gen2.md:95，本日 grep 复核在册态[在册引用形=mem0ai/mem0 仓库名，论文
  ID 此前未入册]——同 ExpeL 2308.10144 先例不重复登记整源）。真增量仅**生成侧预检两语义**：
  ①无等价才 ADD（写前检索等价记忆，命中即不新增）；②信息量更大才 UPDATE（候选与在册等价但
  信息量更大才接替，否则维持）。映射 ≡ 在册 `event: NONE`（重复已录不重写）的**判据侧**正源
  ——何时判「等价/更优」；adaptation 口径：lesson 写回前确定性预检语义参照。**边界注记**：判据
  实现须**零 LLM 零嵌入**（确定性文本比对）；仅引用零接入；零新依赖零 SDK 零框架。
  延伸索引㉜（2026-11-14 append，frontier-citation-anchors；仅范式引用零代码复制，
  **license=null 如实注记**）：github.com/Cyrene963/hermes-patches（Hermes Agent
  社区补丁合集；本日 GitHub API 复核 203★/23 fork、pushed 2026-11-12 活跃、
  license=null——与轮 12 pitmon 无 LICENSE 拒收先例同判：代码零复制，唯业主点名
  做思路参考故入引用锚）。范式五要素（PATCHES.md 本日一手实读复核，行号为其仓内
  行号）：①五列卡——`| Patch | Surface | Purpose | Evidence | Rollback |`
  （PATCHES.md:28），每补丁一行五格：面/目的/证据/回滚缺一不可；②四级证据标签
  ——Verified working / Partially verified / Code present only / Risk
  （PATCHES.md:7-10），「存在≠生效、部分验证≠已验证」分层如实；③晋升六步门
  （PATCHES.md:102-110）——升至 Verified working 前六步全过，第 3 步
  positive-control（:108，证预期行为真的发生而非函数返回了东西）、第 4 步
  clean-install（:109，净装路径复现）；④HERMES_INDIVIDUAL_PATCH_ALLOWLIST
  消费者挑选（PATCHES.md:19，HERMES_APPLY_INDIVIDUAL_PATCHES=0 可全关）；
  ⑤幂等 apply——先 `git apply --check` 再应用（PATCHES.md:17）。映射 ≡
  ①证据四级分层同构报告「未跑如实注记」纪律（轮 12 报告先例）与环1b facts-only
  分层；②positive-control ≡ 负向钉先例（首版误扫禁令被红面抓获——证「禁令真
  拦得住」而非「测试跑过了」）；③`--check` 先行 ≡ H6 同 sig 重跑位一致（先验
  可应用性再动手）；④ALLOWLIST 挑选 ≡ 装包须业主点名纪律。chain-guard 辨明：
  scripts/hermes-patch-chain-guard.sh（PATCHES.md:65）marker 验证的是「补丁生效
  了」（行为面）而非「补丁打了」（文件面）；commits 频率画像=漂移是常态作业
  （PATCHES.md 开篇「reason about drift, rollback, and upstream merge state」）。
  ast-grep（github.com/ast-grep/ast-grep，license spdx=MIT 白名单内，本日 GitHub
  API 复核 16572★）声明式规则模式注记为**条目 18（runbook `:N` 行号锚→标题锚
  迁移）增强供证**——覆盖缺口实测成立（外向调研条目 1-4）：MD051 只验 markdown
  内 fragment 链接，不验跨文件 file:line 锚。**边界注记**：仅范式引用零代码复制
  零安装零接入；拒收项沿轮 12 先例入本轮报告不入 backlog；零新依赖零 SDK 零框架；
  研究面零改动。
  延伸索引㉝（2026-11-15 append，frontier-citation-anchors；仅引用零接入）：arXiv:2607.23802
  「From RLVR to RLSVR: Task Transformation Induces Self-Verifiable Rewards for Open-Ended
  LLM Self-Improvement」（Qinsi Wang et al.，cs.AI，v1 2026-07-26/v2 2026-07-31，Comments=
  COLM 2026——abs 页本日 fox_fetch 一手复核）。核心语义：RLVR 的确定性可验证奖励长期局限于
  数学/代码域，RLSVR 借自监督 pretext-task 思想以**任务变换**把开放任务改造成可验证代理环境
  （verifiable proxy environments），由环境内部规则与交互结果自动生成奖励。协议级映射 ≡ 轮
  14 框架①「insight-quality-gate」质量门（映射落点：三条确定性判据=可证伪 hook/引用对账行
  id 回查/禁复述 retire，全零 LLM）——「任务变换→确定性可验证判据」= 给开放产出补装确定性
  判据再消费的协议级正源，与 parse_bounded_answer 三态兜底/prop: 去重键等在册零 LLM 门同族。
  **不采部分（红线）**：RL 训练循环（策略优化/奖励建模）与 SpyRL 自博弈环境（Who Is the
  Spy? 社交推理投票奖励）全不采——本仓「训练」=提示词/经验级条件化零微调零 SDK；投票奖励
  环境属交互式训练面，与稳态 token 不增烧/无长驻进程红线冲突。**边界注记**：仅协议映射引用
  零接入；零新依赖零 SDK 零框架；研究面零改动。

  延伸索引㉞（2026-11-15 append，frontier-citation-anchors；仅引用零接入；双源合一条目沿 ㉕
  Hindsight 多锚合一先例）：github.com/argoproj/argo-rollouts（Apache-2.0，本日 GitHub API
  复核 3623★、pushed 2026-11-13 活跃、archived=false）——AnalysisRun 官方文档本日一手复核
  **三态 verdict 词汇**（Successful/Failed/Inconclusive，结果分别驱动 continue/abort/pause）
  供轮 14 框架②「gate-assessment-bridge」桥的判定词汇表（≈ok/fail/not-enough-data，
  Inconclusive≈数据不足不判→pause，与轮 11 gate 三态同构）；「分析产出证据、晋升单独消费」
  （analysis 决定 rollout 推进而非替代部署本身）与「门绿≠实践健康」两注记必写。历史副锚：
  github.com/Netflix/kayenta（Apache-2.0，本日 GitHub API 复核 **archived=true、pushed
  2025-12-20 停摆**、1304★）——canary 自动判定分析先驱，Argo 官方文档 metric provider 历史
  清单仍列其名（渊源一手可证），沿 ㉗ A-MEM 停更注记先例只入历史锚不引活代码路径。**不采
  部分**：K8s 渐进交付运行时（Rollout/流量切分/自动回滚/CRD）全不采——本仓无服务部署面，
  只取三态判定词汇与「分析与晋升分离」语义；promotion gate 摘要零启用语义（只呈现不启用）。
  **边界注记**：仅引用零接入；零新依赖零 SDK 零框架；研究面零改动。

  延伸索引㉟（2026-11-15 append，frontier-citation-anchors；仅引用零接入）：arXiv:2508.06433
  「Memp: Exploring Agent Procedural Memory」（Runnan Fang et al.，cs.CL，v1 2025-08-08/
  v4 2026-04-15，Comments=ACL 2026 Findings——abs 页本日 fox_fetch 一手复核）+ repo
  github.com/zjunlp/MemP（MIT，本日 GitHub API 复核 42★、archived=false、**pushed 2026-01-30
  停更注记**[距本日约 9.5 月未推，沿 ㉗ A-MEM 先例如实注记]）。程序性记忆（step-by-step
  instructions + script-like abstractions）全生命周期 **Build/Retrieval/Update** + 动态
  regimen（continuously updates, corrects, and deprecates）供轮 14 框架③
  「memp-insight-lifecycle」——环 2 片段治理「新登记 vs 既有片段 refinement/deprecate 双
  路径」的全生命周期语义正源；deprecate ≡ 轮 128-续3 UPDATE(supersedes) 写前接替**成对闭环**
  （㉗ A-MEM 供「何时该更新」，Memp 补程序性侧 update/correct/deprecate 三操作）。与在册
  ㉕ Hindsight（陈述性 facts/beliefs）/㉗ A-MEM（笔记型更新语义）/㉛ Mem0（生成侧预检判据）
  不同族=Memp 管程序性维度（步骤/脚本），记忆光谱程序性缺口补齐=真增量。**不采部分**：
  online build 在线构建管线不采（蒸馏沿月末 offline 批量，稳态 token 不增烧）；检索/蒸馏
  实现面（嵌入相似度/迁移实验）不采——判定门零 LLM 零嵌入照守（㉕/㉛ 先例）。**边界注记**：
  仅引用零接入；零新依赖零 SDK 零框架；研究面零改动。
  延伸索引㊱（2026-11-15 append，frontier-citation-anchors；仅引用零接入）：arXiv:2510.04618
  「Agentic Context Engineering: Evolving Contexts for Self-Improving Language Models」
  （Qizheng Zhang et al.，cs.LG，v1 2025-10-06/v3 2026-03-29，Comments=ICLR 2026——abs 页
  本日 fox_fetch 一手复核）+ repo github.com/ace-agent/ace（Apache-2.0，本日 GitHub API
  复核 1455★、archived=false、pushed 2026-08-24 如实记载）。核心语义：contexts 作
  evolving playbooks 经 **generation/reflection/curation** 三模块累积-反思-整理 ≡ 三环
  同构正源（与 ㉕ Hindsight retain-recall-reflect 映射互证）；**structured, incremental
  updates（delta 增量）防 context collapse**（迭代重写侵蚀细节）≡ append-only 接替语义
  正源——「重写=漂移」反面教材坐实 lessons 块旧条不回改纪律。**不采部分**：不装 ace 包、
  不引 curator LLM 调用链——curator 反思面属 LLM 调用链，判据实现须**零 LLM 零嵌入**
  （在册红线）。**边界注记**：仅引用零接入；零新依赖零 SDK 零框架；研究面零改动。
  延伸索引㊲（2026-11-15 append，frontier-citation-anchors；仅引用零接入）：arXiv:2509.25140
  「ReasoningBank: Scaling Agent Self-Evolving with Reasoning Memory」（Siru Ouyang et
  al.，cs.AI，v1 2025-09-29/v2 2026-03-16，Comments=Accepted ICLR 2026——abs 页本日
  fox_fetch 一手复核）**论文主锚**；社区实现 github.com/thakshak/ReasoningBank（MIT，
  本日 GitHub API 复核 65★、pushed 2026-02-09 停更注记、**「论文主锚、非官方实现」
  注记必写**）；同名实现 ChangyWen/ReasoningBank（license=null 本日 API 复核 2★，沿
  pitmon/㉜ 无 LICENSE 先例**已排除**）。核心语义：从 agent **self-judged** successful
  and failed experiences 蒸馏可泛化推理策略=**失败侧同权**（对照仅存成功轨迹机制的反
  面）；Aionis 优势：reconcile 有真实 y（对账 outcome 事实）**无需 self-judge**；RLCD
  （在册学术锚，runbook 引用形）经验层零梯度转置+失败侧同权语义同向。**失败侧同权升级
  仅记 backlog 候选，待后续 mission 指名**（接入须业主点名纪律）。**边界注记**：仅引用
  零接入；零新依赖零 SDK 零框架；研究面零改动。
  延伸索引㊳（2026-11-15 append，frontier-citation-anchors；仅范式引用零代码复制，
  **0★ micro-star 如实注记**）：github.com/ayushagarwalhere/docs-drift（MIT，本日
  GitHub API 复核 0★、pushed 2026-11-01 活跃）——edit-time 钩子（VS Code 编辑器诊断
  +pre-commit hooks+MCP agent 编辑时检查）+同轮修复+CI CLI 同生态先成答案——「同轮
  修复」语义由本轮条目 3-5 锚跟改随批采纳（本条目 docs-only）；**「names not meaning」
  局限注记**（检查类目=CLI flags/env vars/symbols/paths 等名字存在性、不验含义）
  **写入锚文本**、不动 anchor_guard.py 本体以保持批 1 轮次归属纯净；**不安装插件
  本体**——VS Code 扩展 Node 运行时与本仓 Python CLI 不匹配，且检查类目**不覆盖
  backtick file:line 主类**（anchor_guard 主类无重叠=域内供证非替代）。与轮 127 条目
  名「docs-drift-fixes」同名不同实体辨明（彼=施工条目名、此=上游工具锚）。**边界
  注记**：仅范式引用零代码复制零安装零接入；零新依赖零 SDK 零框架；研究面零改动。
  延伸索引㊴（2026-11-15 append，frontier-citation-anchors；仅引用零接入）：
  github.com/suzgunmirac/dynamic-cheatsheet（MIT，本日 GitHub API 复核 280★、pushed
  2026-03-12 停更注记[~8 月未推，沿 ㉗ A-MEM 先例]）——**ACE 谱系前身**（Dynamic
  Cheatsheet: Test-Time Learning with Adaptive Memory）、「记片段不记全程」注脚
  （curated cheat sheet 记可复用片段而非完整轨迹 ≡ lessons 块片段化纪律同向）。
  **不采部分**：运行时自演化循环不采——test-time 自我改写属运行时面，与稳态 token
  不增烧红线冲突。**边界注记**：仅引用零接入；零新依赖零 SDK 零框架；研究面零改动。
  延伸索引㊵（2026-11-15 append，frontier-citation-anchors；仅引用零接入；license 分层
  注记）：repo github.com/forecastingresearch/forecastbench（MIT，本日 GitHub API 复核
  95★、pushed 2026-11-09 活跃）——dynamic、contamination-free 的 LLM 预测基准
  （human comparison groups 对照组设计远期参照）；**datasets 仓
  forecastingresearch/forecastbench-datasets=CC BY-SA 4.0 非 allowlist**（本日 API 复核
  44★；白名单仅 MIT/Apache/BSD）——**不 clone 不入 data/、不接 API 不引入记分流水线**
  （7-gate license 门）。**边界注记**：仅引用零接入；零新依赖零 SDK 零框架；研究面
  零改动。
  延伸索引㊶（2026-11-15 append，frontier-citation-anchors；仅登记候选零接入）：
  github.com/lycheeverse/lychee（Apache-2.0，本日 GitHub API 复核 4129★、pushed
  2026-11-13 活跃）——链接检查器（markdown 内 URL/fragment 域）。**仅登记候选**沿 #16
  duckdb uvx 先例**不入 pyproject**、装包须业主点头；GitHub slug 归一化假阳性先评估
  （接入前须证明对 runbook 锚域适配）。**边界注记**：仅引用零接入；零新依赖零 SDK
  零框架；研究面零改动。
  延伸索引㊷（2026-11-15 append，frontier-citation-anchors；仅引用零接入）：
  github.com/argoproj/argo-cd（Apache-2.0，本日 GitHub API 复核 24606★、pushed
  2026-11-14 活跃）——GitOps 常驻交付面；**远期参照**、与 ㉞ Argo Rollouts 同 org
  不同子项目不同语义轴（Rollouts=渐进交付判定词汇、CD=GitOps 常驻同步）**不构成
  重登**；**不引入常驻组件**只取「检测分离于修复」语义（drift 检测与修复动作分离 ≡
  呈报-入册分离、引擎只读不代记同向）。**边界注记**：仅引用零接入；零新依赖零 SDK
  零框架；研究面零改动。
  延伸索引㊸（2026-11-14 append，frontier-citation-anchors；仅引用零接入）：github.com/
  fiberplane/drift（MIT，本日 GitHub API 复核 159★、pushed 2026-06-22 起约 5 个月未推——
  停更态如实注记沿㉗先例；archived=false、实现语言 Zig 实测，Rust 系其解析支持语言列表
  一员非实现语言）——「Bind docs to code and check for drift」：markdown 锚绑定代码（文件
  或 AST symbol），`drift link` 对目标打内容签名=tree-sitter 解析的 normalized AST
  fingerprint（node kinds+token text、无空白无位置数据——重排版不误报，README 原文
  实测），`drift check` 重算指纹比对、CI 中 stale docs 阻断 merge=锚债由被动勘误翻转
  为主动拦截 ≡ scripts/anchor_guard.py:11 既有形（本日实测）。**仅借三语义供条目
  anchor-guard-v2**（落点条目名系交办给定，backlog 在册未见如实注记）：①syntax-aware
  归一化指纹防重排版误报 ②symbol 级锚收窄到声明子树 ③指纹随 link 落盘（drift.lock
  佐证在场）。**本体不装**：tree-sitter 解析面+Zig 工具链（zig build 安装面实测）违
  anchor_guard.py:11 纯 stdlib 零新依赖红线。**边界注记**：仅引用零接入；零新依赖零
  SDK 零框架；repo 停更如实注记；研究面零改动。
  延伸索引㊹（2026-11-14 append，frontier-citation-anchors；仅引用零接入，docs 在前）：
  K8s release-note 约定词面（本日一手复核三层：kubernetes/kubernetes PR 模板
  .github/PULL_REQUEST_TEMPLATE.md+kubernetes/release cmd/release-notes/README.md+
  community guide contributors/guide/release-notes.md）——release-note block 默认
  「NONE」（无 user-facing change 即不进 release notes，排除过滤大小写不敏感 none|n/a
  实测）+「include the string "action required"」用户行动句式（case insensitive 实测）
  =patch 卡 surface 字段词面先例；repo github.com/kubernetes/release（Apache-2.0，本日
  GitHub API 复核 505★、pushed 2026-11-13 活跃）供条目 patch-card-surface-rollback
  （落点条目名系交办给定，backlog 在册未见如实注记）。**bot 自动消费不采**：
  release-notes Go CLI+Prow 标注链本体不装不引。**rollback 句式词面未一手坐实**（约定
  文档三层均无、repo 内仅 changelog_data_test.go 测试数据 1 处实测）——如实留缺口沿
  轮 15 报告 :48 缺口行先例。**边界注记**：仅引用零接入；零新依赖零 SDK 零框架；
  研究面零改动。
  延伸索引㊺（2026-11-14 append，frontier-citation-anchors；仅引用零接入）：github.com/
  Joe-rq/ReJev（MIT，本日 GitHub API 复核 22★、pushed 2026-10-22 活跃）——Jev-style
  decision-model 训练复现（MiniCPM5-2B+LoRA，sealed holdout 1892 items/924 groups 带
  leakage checks 实测）；**第三方反泄漏纪律样本**：README 原文实测「The −2.33pp figure
  this line used to cite is void (corrected 2026-09-28) — it was measured on a
  contaminated split」（复现者发现 headline 数字受数据污染即公开作废+clean holdout
  更正读数 +0.63pp CI[−1.13, +2.37]+勘误指向 technical report §2.3）——原行 void 标注
  不抹历史 ≡ config_committed 先于结果/禁 rerun-to-significance（AGENTS.md 反泄漏锚）
  同族+勘误追加制（handoff 勘误节先例）同向。**边界注记**：仅引用零接入；零新依赖零
  SDK 零框架；研究面零改动。
  延伸索引㊻（2026-11-14 append，frontier-citation-anchors；仅引用零接入）：arXiv:
  2610.33775「The Hitchhiker's Guide to System 1 Models: Fast Decision-Making Beyond
  LLMS」（Haggai Roitman，cs.AI 2026-10-24 v1/2026-10-29 v2，190 refs；abs 页本日
  fox_fetch 一手复核）——System 1 决策模型**全景综述**（五族分类学：encoder-based
  classifiers/reward models/non-autoregressive decision engines/contrastive decision
  models/extraction models；摘要逐字「analyze Reinforcement Learning for Calibrated
  Decisions (RLCD)」+「IIA violations, ordinal-scale bias, and few-shot
  recalibration」+「unified entry point」）——在册四清单（① awesome-system-one/②
  awesome-jev/⑧ awesome-decision-models/⑫ jevtypesafeai.com/ecosystem 总目页）外
  **第五扫描入口**。**两语义供引证**：①IIA violations（无关选项独立性违例）现象=
  WATCHDOG 单问单发+预枚举 A|B|C 有界问必要性的独立第三方理论注记（捆绑多问引致
  跨问定向干扰，⑨ 张力对同映射不同源不构成重登）；②校准主题贯穿（proper scoring
  rules+few-shot recalibration under distribution shift）=判别/生成分层值班协议的
  文献全景背景。**不采部分**：runnable code/model zoo/70+ 开源复现仓一概不装不引；
  22 自评题与 practitioner's checklist 不入任何门禁。**边界注记**：仅引用零接入；
  零新依赖零 SDK 零框架；研究面零改动。
  延伸索引㊼（2026-11-14 append，frontier-citation-anchors；仅引用零接入）：arXiv:
  2608.27734「What survives honest evaluation? Leakage-safe, search-aware assessment of
  LLM-driven trading strategy discovery」（Eray Gençay，q-fin.ST 2026-08-27；abs 页
  本日 fox_fetch 一手复核）——**「结构防泄漏先于统计校正」第三方佐证**：摘要逐字
  「makes both corrections structural rather than procedural」+「a deliberately leaky
  oracle posting a Sharpe ratio of 35 survives Deflated Sharpe and
  probability-of-backtest-overfitting testing completely」——故意泄漏的 oracle 以
  Sharpe 35 骗过 DSR/PBO=**负控测试文化**（先证检测器抓得住已知坏样本）的独立第三方
  实证；另「453-stock point-in-time US equity universe」与本仓 PIT 成分股口径同构、
  「pre-registered hypotheses earn lower evidential bars than brute search」=预注册
  降低证据门槛的量化表述（两尾预注册锚同向）。**不采部分**：其 registry-validated
  agent 工具链与评测基建零接入——本仓 DSR 判定族（arch 既有用法）零改动，本条只作
  docs 引证。**边界注记**：仅引用零接入；零新依赖零 SDK 零框架；研究面零改动。
  延伸索引㊽（2026-11-14 append，frontier-citation-anchors；仅引用零接入；**同文第二
  语义防重复登记款**，沿轮 12 Mem0 先例）：arXiv:2611.03985 OLIVIA 协议——在册
  decisions/ADR-004 Evidence 引用锚已登记第一语义（掩码≠匿名 62-74% vs 28% 基线+无
  预注册策略穿越成本与 DSR）；本条登记第二语义（abs 页本日 fox_fetch 一手复核逐字）：
  「an analysis plan frozen by cryptographic hash, and a test period unblinded once
  through a logged lock」——**加密哈希冻结分析计划+一次性解盲** ≡ config_committed
  先于结果（冻结 sha256 入 runs/ledger.jsonl 后才观测 OOS 指标）的第三方同构；「the
  fine-tuned model's signal replicated on two validation quarters (daily information
  coefficients 0.055 and 0.065) but fell to 0.020 (t = 1.7) on the blinded
  January-July 2026 test」——**盲测 IC 跌至 0.020 t=1.7 诚实读数**与「null 结果+紧
  CI 是预期产出」同向。**不采部分**：其决策模型评测与商业模型读数零接入；ADR-004
  structural-only 裁定不变。**边界注记**：仅引用零接入；零新依赖零 SDK 零框架；
  研究面零改动。
  延伸索引㊾（2026-11-14 append，frontier-citation-anchors；仅引用零接入）：arXiv:
  2610.25784「UniJev: Separating Accuracy from Calibration in Trimodal System One
  Decision Models」（cs.CV 2026-10-19；abs 页本日 fox_fetch 一手复核）——摘要逐字
  「the existing RLCD algorithms change accuracy little and have inconsistent effects
  on visual calibration across recipes」=**训练法不保证校准的诚实读数**（判别层 p
  记录只对账不校准的第三方依据）；Cora 分桶（「groups current predictions by
  confidence and optimizes each prediction's confidence toward the empirical
  accuracy of its bin」）**仅借呈现语言**（五桶呈现+Wilson 区间既有形），**禁拟合**
  ——n=1 月度 p 记录禁任何校准拟合（#15 同款口径，Cora 本体=拟合动作不采）。
  **repo license=null 不认**：wjnwjnwj/UniJev 本日 GitHub API 复核 license=null、4★、
  pushed 2026-10-23——沿白名单纪律**只留论文主锚**，repo 不登记不引用。**边界注记**：
  仅引用零接入；零新依赖零 SDK 零框架；研究面零改动。
  延伸索引㊿（2026-11-14 append，frontier-citation-anchors；仅文献理解零装包零权重）：
  github.com/StartLuxLabs/StartLux-Decision（Apache-2.0 白名单内，本日 GitHub API
  复核 1745★[交办调研记 1744★，时点差 1 如实注记]、pushed 2026-10-23、archived=
  false）——0.8B-27B 开放决策模型+推理引擎（repo 自述「a calibrated probability for
  every option in one pass」+Engine for vLLM, llama.cpp and MLX）——供 Jev 生态
  「开放权重决策模型」分支的文献理解（单遍逐选项概率输出形态与 WATCHDOG 有界问
  同形参照）。**零装包零权重零接入**：引擎与模型权重一概不装不引不跑（LLM 池=
  GLM/SiliconFlow/ModelScope provider 红线不变）。**边界注记**：仅文献理解；零新
  依赖零 SDK 零框架；研究面零改动。
  延伸索引51（2026-11-14 append，frontier-citation-anchors；仅引用零接入；**同文第二
  落点防重复登记款**；**编号接续记法注记：带圈数字止于㊿=50（U+32BF）用尽，自本条起
  接续记法=「延伸索引」+阿拉伯数字直书 51/52/53…（沿「前沿吸收」节阿拉伯数字风格，
  前缀消歧不冲突）——记法施工时定、如实记录**）：arXiv:2611.09286 End-of-Day
  Reversal——在册 docs/08-lessons 门控解锁复制协议条目已登记第一语义（2016-2019
  先复现已发表符号才解锁主样本 linking statistic）；本条登记第二落点：**先复制后
  解锁门控 ≡ E3 影子窗同族**（上方 E3 forward-live 条目 calendar-gated 9-30/10-31
  影子窗——正向实盘是唯一 POWERED 零泄漏路径，影子窗先行=解锁主样本结论前的受控
  先证，同族的「先证后解锁」结构）。**镜像仓 license=NOASSERTION 不认**（调研侧
  gh api 读数；施工侧未独立定位镜像仓 slug 如实注记，不影响只留论文主锚判定）。
  **边界注记**：仅引用零接入；零新依赖零 SDK 零框架；研究面零改动。
  延伸索引52（2026-11-14 append，frontier-citation-anchors；仅登记候选零接入）：
  github.com/syrupy-project/syrupy（MIT 白名单内，本日 GitHub API 复核 905★、
  pushed 2026-11-11 活跃、archived=false；repo 自述「The most popular pytest
  snapshot plugin」）——pytest 快照测试插件（期望输出落盘快照文件+断言逐字节比对）。
  **仅登记候选沿 #16 duckdb uvx 先例**（同 ㊶ lychee 形）**不入 pyproject**、装包须
  业主点头；候选用途=月报渲染输出快照对账钉的备选实现——现有 tests 渲染钉已够用，
  未获指名不引入。**边界注记**：仅登记候选；零新依赖零 SDK 零框架；研究面零改动。
  延伸索引53（2026-11-14 append，frontier-citation-anchors；仅引用零接入；low）：arXiv:
  2611.14325「Point-in-Time Encoders for Earnings Calls」（Alessio Brini，cs.CL
  2026-11-10，IEEE BigData 2026 LLM4Finance workshop；abs 页本日 fox_fetch 一手
  复核）+repo github.com/Alessiobrini/point-in-time-encoders-for-earnings-calls
  （MIT 白名单内，本日 GitHub API 复核 0★、pushed 2026-11-10）——摘要逐字「a
  backtest needs an encoder that read no text written after the date of each
  vector」+「we train vintages under four pretraining recipes, with yearly cutoffs
  from 2010 to 2024, and each vintage reads only text dated on or before its
  cutoff」=**vintage 训练纪律** ≡ PIT 原则在编码器侧的同构佐证（本仓 fundamentals
  filed-date/ALFRED as-of vintage 口径的特征侧镜像）；诚实读数同向：「It forecasts
  returns no better…point-in-time vintages matter most for retrieval and little for
  forecasts of returns」——PIT 纪律主要救检索、对收益预测增益区间含零（null 友好）。
  **不采部分**：412,248 calls 语料/33.8M 编码器与四 recipe 不接入不复制（数据 7-gate
  +研究面零改动）。**边界注记**：仅引用零接入；零新依赖零 SDK 零框架；研究面零改动。
  延伸索引54（2026-11-14 append，frontier-citation-anchors；仅引用零接入）：arXiv:
  2609.10996「Rethinking Verbalized Confidence for LLM-as-a-Judge: A Compatibility
  Shift on Post-2025 Proprietary Models」（Yu-Chung Hsiao，cs.CL 2026-09-10；abs 页
  本日 fox_fetch 一手复核）——摘要逐字「the standard advice to prefer
  log-probabilities no longer holds on post-2025 models, where verbalized
  confidence is the better signal. We call this a compatibility shift」+「post-2025
  models accommodate these two additions with little balanced-accuracy cost,
  whereas pre-2025 models pay a measurable penalty」=**compatibility shift 代际
  注记**：logprobs-vs-verbalized 软信号选型随模型代际翻转、跨代照搬会翻错
  （provider 池 GLM/SiliconFlow/ModelScope 同域限定；延伸索引④ lm-evaluation-
  harness logprobs 三 provider 未验证必录限定 :580 同向）。摘要逐字「we introduce
  two new ingredients: an overconfidence advisory and self-debate」+「improve
  calibration, score-distribution spread, and robustness to task
  subjectivity」——**overconfidence advisory ≡ 环 1b CALIBRATION_FEEDBACK_NOTE
  同构**（monthly_review.py:1550「呈现≠校准」+:1600「环 1b 注入，facts only」——
  judge 侧对过自信出 advisory ≡ p 记录侧固定注记 facts only）；score-distribution
  spread=分布面呈现价值佐证（五桶呈现 docs/ops-local-refresh.md:769 p≥0.5 固定
  五桶 Wilson CI 同向——分布呈现优于单值点读）；「The shift is invisible under
  accuracy-only reporting」=单指标报告掩蔽效应 ≡ 记录性事实统计多面呈现必要性。
  **不采部分**：self-debate（多次推理调用，稳态 token 不增烧红线）；
  SummEval/AggreFact/HelpSteer2 评测基建零接入。**边界注记**：仅引用零接入；
  零新依赖零 SDK 零框架；研究面零改动。
  延伸索引55（2026-11-14 append，frontier-citation-anchors；仅引用零接入；论文主
  锚，repo license=null 不登记）：arXiv:2509.25532「Calibrating Verbalized
  Confidence with Self-Generated Distractors」（Victor Wang, Elias Stengel-Eskin，
  cs.CL 2025-09-29 v1/2026-02-27 v2，ICLR 2026；abs 页本日 fox_fetch 一手复核）——
  摘要逐字「this overconfidence often stems from a given LLM's heightened
  suggestibility when faced with claims that it encodes little information about;
  we empirically validate this hypothesis, finding more suggestibility on
  lower-accuracy claims」=**suggestibility bias 实证**（低准确度 claim 上更易被
  带偏）——支撑 WATCHDOG 两纪律：①有界问「预先枚举+只回选项+置信度」协议
  （WATCHDOG_BOUNDED_QUESTION monthly_review.py:1459+固定 A|B|C）不给模型自由
  生成面；②**干扰项措辞定型**：DINCO 的 distractor=模型自生成（摘要逐字
  「self-generated distractors (i.e. alternative claims)」措辞运行时可变），本仓
  反向定型=选项集固定+措辞冻结——suggestibility 实证=自生成面收窄的第三方依据。
  **不采部分**：方法体（多次推理+归一化）——摘要逐字「DINCO at 10 inference
  calls」成本模型+「normalizes by the total verbalized confidence」归一化=校准
  拟合动作，n=1 月度 p 记录禁拟合（#15 口径）+稳态 token 不增烧红线。
  **repo license=null 不认**：victorwang37/dinco 本日 GitHub API 复核
  license=null、6★——沿轮 12 pitmon/㉜ 无 LICENSE 先例零复制，只留论文主锚。
  **边界注记**：仅引用零接入；零新依赖零 SDK 零框架；研究面零改动。
  延伸索引56（2026-11-14 append，frontier-citation-anchors；仅引用零接入；**自演化
  综述两篇分立防配套混引款**，与 57 各自独立登记）：arXiv:2507.21046「A Survey of
  Self-Evolving Agents: What, When, How, and Where to Evolve on the Path to
  Artificial Super Intelligence」（Huan-ang Gao 等 27 作者，cs.AI 2025-07-28 v1/
  2026-01-16 v4，TMLR 01/2026、77 pages；abs 页本日 fox_fetch 一手复核）——摘要
  逐字「categorize adaptation methods by stages (e.g., intra-test-time,
  inter-test-time)」=**intra/inter-test-time 分期给三环正名**：环 1a/1b（月末单场
  会话内注入，monthly_review.py:1600 环 1b facts only）≈ intra-test-time 同族，
  环 2 insight 沉淀（跨月 lessons，monthly_review.py:1637 环 2·蒸馏）≈
  inter-test-time 同族——本仓适应面全部落在分期内的呈现/沉淀层，运行时自演化
  循环不采（㊴ Dynamic Cheatsheet 同判：test-time 自我改写属运行时面，稳态 token
  不增烧红线冲突）。**配属清单 license=null 不认**：XMUDeepLIT/Awesome-Self-
  Evolving-Agents 本日 GitHub API 复核 license=null、487★——不登记（白名单纪律），
  沿 ㊾/㉜ 形只留论文主锚。**不采部分**：演化机制本体（memory/tool/architecture
  演化、reward/feedback 循环）零接入。**边界注记**：仅引用零接入；零新依赖零
  SDK 零框架；研究面零改动。
  延伸索引57（2026-11-14 append，frontier-citation-anchors；仅引用零接入+repo 锚
  清单 MIT 仅索引用途；**自演化综述两篇分立防配套混引款**，与 56 各自独立登记）：
  arXiv:2508.07407「A Comprehensive Survey of Self-Evolving AI Agents: A New
  Paradigm Bridging Foundation Models and Lifelong Agentic Systems」（Jinyuan Fang
  等 15 作者，cs.AI 2025-08-10 v1/2025-08-31 v2；abs 页本日 fox_fetch 一手复核）
  ——摘要逐字「four key components: System Inputs, Agent System, Environment, and
  Optimisers」=四组件反馈环框架对读参照（本仓月末链「凭据→呈现→人工 bounded
  question→outcome 记录→lessons 沉淀」逐环对位，Optimiser=人工裁决非自动优化器
  ——L2 钥匙在业主语义不变）+「domain-specific evolution strategies developed for
  specialised fields such as biomedicine, programming, and finance, where
  optimisation objectives are tightly coupled with domain constraints」=域约束
  不可被通用方法稀释的反向注记。**repo 锚（CC0 清单先例仅索引用途同款）**：
  github.com/ANative-Lab/Awesome-Self-Evolving-Agents（MIT 白名单内，本日 GitHub
  API 复核 2523★、pushed 2026-05-16 停更态[~6 个月未推，沿 ㉗ 先例]）——只作本
  综述 repo 锚/阅读索引，**清单内条目零装包资格**（延伸索引① CC0 仅索引用途
  先例 :66-68 同款）。**同 org 实现仓 NOASSERTION 不认**：ANative-Lab/EvoAgentX
  本日 GitHub API 复核 license=NOASSERTION、3435★——综述清单≠本体实现仓如实
  辨明，实现仓不装不引。**不采部分**：自演化循环本体零接入。**边界注记**：仅
  引用零接入；零新依赖零 SDK 零框架；研究面零改动。
  延伸索引58（2026-11-14 append，frontier-citation-anchors；仅范式引用零代码复制
  零数据接入）：github.com/patronus-ai/trail-benchmark（TRAIL=Trace Reasoning and
  Agentic Issue Localization；MIT 白名单内，本日 GitHub API 复核 24★、pushed
  2025-05-14 停更态[~6 个月未推，沿 ㉗ 先例；archived=false、desc=null 实测]）——
  README 本日 gh api 一手实测逐字「a benchmark dataset of 148 annotated AI agent
  execution traces containing 841 errors across reasoning, execution, and planning
  categories」+「the best model achieving only 11% accuracy」——**分类学词汇表
  范式**：错误三分类词汇（reasoning/execution/planning）供环 2（insight 蒸馏
  monthly_review.py:1637）远期「零 LLM 规则归桶/零嵌入」参照（词汇表先查再写
  规则，零推理零嵌入成本；与 59 CatchBench entrants 含 rule scanners 同域）。
  **不采部分**：LLM 判官面不采（其 trace debugging 评测由 LLM 出分——LLM 判官
  与稳态零 LLM 确定性面冲突）；148 轨迹数据集**不 clone 不入 data/**（7-gate
  snapshot/politeness 门，标注数据本体零接入）。**边界注记**：仅引用零接入；
  零新依赖零 SDK 零框架；研究面零改动。
  延伸索引59（2026-11-14 append，frontier-citation-anchors；仅范式引用零代码复制
  零数据接入）：github.com/yzhao062/catchbench（CatchBench；MIT 白名单内，本日
  GitHub API 复核 12★、pushed 2026-11-14 当日活跃、archived=false）——README
  本日 gh api 一手实测逐字「A benchmark for auditing agents across three
  information states: the declared configuration before a run, a growing prefix
  while it runs, and the finished trace after it ends」+「The pillars are not
  three convenient buckets; they are the three information states a run passes」
  ——**三信息态 ≡ 本仓三态同构**：declared configuration before a run ≡
  config_committed（冻结 sha256 先于结果入 runs/ledger.jsonl）；growing prefix
  while it runs ≡ ledger append-only（执行中只增不改）；finished trace after it
  ends ≡ state/（current/handoff）+门禁读数（事后归因面）——供 ops doctor 九层
  与审计报告**分态归因语言**（错在声明配置侧/执行前缀侧/事后状态侧一眼可辨，
  judgments/facts 分账 monthly_review.py:1033 docstring/:1002 行内同族）；
  entrants 词面实测「LLM judges, rule scanners, structural and graph detectors,
  and anomaly detectors」——rule scanners=零 LLM 归桶先例同向。**与 ㉜
  （hermes-patches 五列卡范式）㉞（Argo Rollouts 三态 verdict 词汇）不同轴不构成
  重登**（信息态=观测时相轴 vs 五列卡=补丁档案轴 vs verdict=判定结果词汇轴）。
  **不采部分**：benchmark 本体/1187 declared agent configurations 数据/boards
  零接入不 clone；LLM judge entrant 面不采。**边界注记**：仅引用零接入；零新
  依赖零 SDK 零框架；研究面零改动。
  延伸索引60（2026-11-14 append，frontier-citation-anchors；仅引用零接入）：arXiv:
  2402.19379「Wisdom of the Silicon Crowd: LLM Ensemble Prediction Capabilities
  Rival Human Crowd Accuracy」（Philipp Schoenegger, Indre Tuminauskaite,
  Peter S. Park, Philip E. Tetlock，cs.CY 2024-02-29 v1/2024-07-22 v6；abs 页本日
  fox_fetch 一手复核）——摘要逐字「an LLM ensemble approach consisting of a crowd
  of twelve LLMs」=**多 LLM 预测聚合文献依据**：三 provider（GLM/SiliconFlow/
  ModelScope）p 聚合候选——**owner-gated 默认关闭仅呈现层**（聚合是呈现选择非
  拟合，未获指名不实现）；摘要逐字「We also observe an acquiescence effect, with
  mean model predictions being significantly above 50%, despite an almost even
  split of positive and negative resolutions」=**acquiescence effect 佐证 p̄/
  BS_base 基线纪律**（模型 p 系统性偏置必须经基线读出——monthly_review.py:
  1128-1130 BS_base=p̄(1-p̄)/BSS=1−BS/BS_base 同向，裸 p 阈值不可靠）；
  「Our preregistered main analysis shows…」preregistered 主分析先行+exploratory
  分账=预注册纪律同构（config_committed 先于结果同向）；「Past work …
  underperform」既有文献结论与本文「not statistically different from the human
  crowd」**contrarian 报告两面并列**（个体 LLM 弱于人 crowd/聚合 LLM 平齐两面
  并列，文献逆转型诚实报告先例）；Study 2 逐字「improving accuracy by between
  17% and 28%: though this leads to less accurate predictions than simply
  averaging human and machine forecasts」=人机信息注入有效但劣于双方直接平均
  （两面并列第二落点）。**不采部分**：925 人 crowd 人类预测数据/31 binary
  questions 零接入；「LLM 可替代人类预测」结论不采（本仓 p 记录=人工裁决面
  记录非自动预测器）。**边界注记**：仅引用零接入；零新依赖零 SDK 零框架；
  研究面零改动。
  延伸索引61（2026-11-15 append，frontier-citation-anchors；仅引用零接入）：github.com/
  yuan-phd/jevmark（**CAPS/jevmark**；Apache-2.0/0★/pushed 2026-11-11 活跃——本日 gh api
  一手实测；README 23884 字符本日实读，四组关键句逐字复核在案）——**RLCD 直系第三方
  复现**（README 逐字 "It re-implements the idea behind TypeSafe AI's Jev"；CAPS 全称
  =Chosen-Action Proper Scoring，v3 Brier learner 名）四供证：①README 逐字 "**A proper
  score as a REINFORCE reward is broken.** A wrong action's Brier reward is never below
  gold's…SST-5 score accuracy fell from 0.636 to 0.111"=**用采样动作自身 Brier/log 分作
  REINFORCE 奖励不可用**——11 关键函数 Brier/(p−y)² 打分纪律（reconcile :1023+环 1a
  :1141）的第三方理论警示：打分只作记录性对账，绝不回流为优化信号；②README 逐字
  "RLCD adds nothing on full labels; it helps when the only feedback is whether the
  model's own answer was right"=本仓 reconcile **有真实 y**（月末 outcome 人工对账）、
  无需 self-judge 的诚实读数对照（RLCD 价值域=无标签 self-feedback，本仓不在该域）；③
  README 逐字 "well calibrated in-domain (ECE 0.013 to 0.015) and overconfident on
  unfamiliar domains (ECE up to 0.22)"=provider 概率「未校准仅记录」边界佐证（域漂移
  即过自信——延伸索引54 代际注记同向）；④README 逐字 "every number there is cited to
  a committed `metrics.json`"≡**config_committed 同构**（数字锚定已提交度规文件）。
  **不采**：0★ 低成熟度+0.6B 实验规模注记（沿㊾ 单作者先例同判低权重）；repo 零 clone
  零装；SST-5/schema 实验数据零接入。
  延伸索引62（2026-11-15 append，frontier-citation-anchors；仅引用零接入）：arXiv:
  2611.14581「When Evaluators of AI Agents Disagree: An Empirical Study of Native
  Scoring, LLM Judges, and Commit-Boundary Checks on tau2-bench」（Sungbin Im 单作者
  低成熟度注记沿㊾ 先例，cs.SE 2026-11-10；abs 页本日 fox_fetch 一手复核）——摘要逐字
  "the boundary evaluator, a minimal rule-based check of whether a write was expected
  against whether one occurred in the trace"+"**The boundary evaluator, with no model
  call, caught all 11**; no judge significantly exceeded it on human labels"（LLM 判官
  11 禁写漏检 10-11，强判官仍漏 6；2160 episodes tau2-bench airline/retail）+收尾句
  "The choice of evaluator decides the conclusion; the minimal check exposes the
  failures the judges miss"=**零模型 commit-boundary 规则检查抓满 LLM 判官漏检**——
  anchor_guard 纯 stdlib 路线（v1 起零 LLM 零嵌入）+扩面批次 1 迁移设计（runbook :811-944
  hint 迁移）的依据引证；judge 复读自洽 98.2% vs 与原生评分一致仅 56.2%=自评≠评他佐证。
  **不采**：tau2-bench 本体/2160 traces/复现包（Zenodo）零 clone 零接入。
  延伸索引63（2026-11-15 append，frontier-citation-anchors；仅引用零接入）：arXiv:
  2611.16961「The Value of Thinking: Learning When to Reason in Hybrid Decision
  Models」（Zhengxu Yu 等 6 作者，cs.AI 2026-11-12；abs 页本日 fox_fetch 一手复核；
  **无官方 repo**——abs 页 code/data 链接区无实体，如实注记）——摘要逐字
  "the slow mode runs only where that value exceeds a price λ set per request"+
  "the utility the slow mode is expected to add over the fast one"=**「思考价值>价格 λ」
  路由**：token 经济红线（AGENTS.md 稳态不增烧）的学术形正式化——慢模式（长推理）只在
  期望增值超过价格时触发，与本仓「最便宜够用模型+bounded 单场」同构轴；CDPO
  （Calibrated Decision Policy Optimisation）系 **RL 训练配方**——仅谱系登记**零采**
  （本仓零微调红线，设计报告 §7 拒绝面全族）；评测面 JevBench（HDM-4B 0.857 vs Jev
  0.851）=Jev 指认资料域（backlog :682-:726）关联注记，不接 Jev API 不变。
  延伸索引64（2026-11-15 append，frontier-citation-anchors；仅引用零接入）：github.com/
  riponcm/projectmem（MIT/882★/pushed 2026-11-01——本日 gh api 一手实测）——**append-only
  typed events+确定性投影**同构（事件账本为源、视图可再生≡handoff append-only+current
  顶部条派生）；调研侧引文 "These histories are candidates for later warnings, not
  evidence"=**「预警候选≠预警有效」措辞范本**（直供 reports/design/2026-11-16-iterate-
  panorama.md §五.5——该节 else-分支「未在册不引用」注记因本条入册而过时，以本条为准；
  panorama §四 61-68 指针引导至此）。**不采**：本体零装零依赖；投影引擎不引入（本仓
  投影=current.md 顶部条人工顺延，足够）。
  延伸索引65（2026-11-15 append，frontier-citation-anchors；仅引用零接入；**论文主锚
  无官方 repo 如实注记沿㊾ 先例**）：DISCERN（双时态文献，调研侧一手判定；arXiv 编号
  未随交办给定——**按调研实测语义登记不臆造编号，编号待补后追加注记**）——双时态
  **preserve-at-write / resolve-at-read**（写入时保真快照、读取时按 as-of 解析）≡本仓
  PIT as-of 镜像（ALFRED as-of vintages/`constituents_on` PIT 成员——写入侧冻结、消费侧
  时点解析同构；施工侧未复核原文，语义系调研会话一手实测转述如实注记）。
  延伸索引66（2026-11-15 append，frontier-citation-anchors；仅引用零接入）：Minimal
  Superior Penalties（调研侧一手判定；编号未随交办，同 65 处理）——**单用 Brier 或 log
  分不满足 superiority**（不存在单一 Proper Scoring 同时最优）=环 1a 多指标呈现的理论
  注记：calibration_bucket_summary 五桶+Wilson CI+mean Brier 并列呈现而非单指标判优
  （EVOLUTION_SCOPE_NOTE 禁判优门同向；设计报告红线 5「呈现≠校准」同族）。施工侧未
  复核原文，语义系调研会话一手实测转述如实注记。
  延伸索引67（2026-11-15 append，frontier-citation-anchors；仅引用零接入）：升级可靠性
  审计（upgrade-dependency reliability audit 文献，调研侧一手判定；编号未随交办同 65
  处理）——**词法规则检测器在依赖未见改写下 recall 1.00→0.00 崩塌**（规则面=词面锚定，
  措辞变更即失效）=扩面批次 1「锚词固定+措辞冻结」纪律的第三方警示：hint 迁移后锚词
  即冻结面（EVENT_OP_RE/EVENT_REF_RE pattern 字节冻结钉同族先例）+词面漂移须以
  anchor_guard drifted 态显式呈现而非静默漏检。施工侧未复核原文，语义系调研会话一手
  实测转述如实注记。
  延伸索引68（2026-11-15 append，frontier-citation-anchors；仅引用零接入；**CC BY-SA
  4.0 仅链接零正文复制**）：Wikipedia「Jev」条目（en.wikipedia.org，三级源）=**Jev≠JEPA
  消歧的三级源**（backlog :682 名词指认资料区在册规则的公共百科侧证：Jev=TypeSafe AI
  System One 判别式决策模型 2026-09-15/RLCD，与 LeCun JEPA 无关——三级源仅供导航，
  权威指认仍以①-⑥ 指认资料区+轮 1 报告为准）；CC BY-SA 4.0 非 allowlist 许可——**仅
  链接引用零正文复制零改写派生**（沿 CC0 清单先例「仅索引用途」更严口径：非许可复制
  面为零）。
  延伸索引69（2026-11-15 append，frontier-citation-anchors；仅引用零接入；**张力对登记沿⑨
  并列先例不择优偏引**）：arXiv:2610.17309「StartLux-Decision: AutoThink Decision Models
  with Reinforcement Learning for Calibrated Deliberative Decisions」（Xialie Zhuang 等
  6 作者，cs.CL，v2 2026-10-20；abs 页本日 fox_fetch 一手复核）——RLCD²（Reinforcement
  Learning for Calibrated Deliberative Decisions）摘要逐字「uses a frozen model and
  proper scoring rules to reward improvements in decision probability quality」=**冻结
  模型+proper scoring 奖励概率（分布）质量**，与在册 61（:630）jevmark README 逐字「A
  proper score as a REINFORCE reward is broken」（打在采样动作上 .636→.111 崩）构成
  **张力对**：一侧称打分对象=分布可用作奖励、一侧实证打在采样动作即崩——沿⑨（:70
  「张力如实并列，不据任何一篇改在册协议」）**两文并列登记不据任何一方改协议**（本仓
  打分=记录性对账零优化信号，两说均不触发改动）；摘要逐字「applies a soft penalty to
  overlong reasoning traces」（超长推理软惩罚，推理均长至多 −65%）=**token 经济红线
  出口极注记**——63（:661）HDM 入口门控「价值>价格才思考」/本条出口惩罚=同一红线的
  入口/出口两极。**DecisionPivot 语义注记**（同文评测面无独立 URL，并入本条防同源
  重复登记）：摘要逐字「contrast pairs that differ in a single answer-changing
  detail」=**单细节翻转对照**≡轮 18 报告 §二决定性实验（semantic scope 键修复 ×5
  翻转转录）单变量对照同构——一次只翻一个变量、看结论是否随之翻转。repo=
  StartLux-Decision（㊿ :457 在册 Apache-2.0，2026-11-14 gh api 一手复核——**本轮
  未重核、沿用㊿ 记录如实注记**；论文题名与 repo 同名，论文↔repo 关联本日 abs 页侧证）。
  延伸索引70（2026-11-15 append，frontier-citation-anchors；仅引用零接入）：arXiv:
  2609.38850「Beyond Outcome Rewards: Post-Rationale Distribution Optimization for
  Selective Prediction in Reasoning Models」（Zhimin Gao 等 5 作者，cs.AI，v2
  2026-11-01；abs 页本日 fox_fetch 一手复核；官方实现 github.com/ZimmyGao/
  openjev-rlcd——本日 gh api 一手实测 spdx=MIT/62★/pushed 2026-11-03/archived=false，
  ZimmyGao=一作 Zhimin Gao 官方实现自洽）——PRDO 摘要逐字「applies a proper score to
  the answer distribution after each sampled rationale」=**打分对象=答案分布**，与本仓
  WATCHDOG {answer,p} 消费形态同构（scripts/monthly_review.py:1468
  parse_bounded_answer——**p 只定 defer 弃答门、不作后处理校准**；abs 侧证「selective
  deployment requires ranking which answers to accept or defer」=作答/弃门面）；「argmax
  作决策+max 只作答/弃门」细分与「expected reward linear in u…maximized by putting
  all probability on one answer」两句系调研会话自论文正文/repo README 引录——**施工侧
  仅复核 abs 页、摘要未见此两句，沿 65-67「施工侧未复核原文」体例如实注记**；后句与
  61（:630）合并成完整判据：**打分对象=分布则可用/打在采样动作则崩**（Aionis 消费侧
  纯对账零优化，仅纪律佐证）；摘要逐字「better selective ranking can coexist with
  lower full-coverage accuracy」=**选择性弃答面改进≠全覆盖面改进**，与 66（:686 单
  指标不满足 superiority）同向：分面呈现不判优。
  延伸索引71（2026-11-15 append，frontier-citation-anchors；**候选登记零装**；沿
  「前沿吸收」节 #16（duckdb 条）「使用形态限 uvx」形态——不入 pyproject、装须业主
  点头）：github.com/gitleaks/gitleaks（**MIT**/31038★/pushed 2026-10-28——本日 gh
  api 一手实测；description 逐字「Find secrets with Gitleaks」）——**Actions 停用期
  秘钥防线补强候选**（Actions 自 2026-11-11 按业主停用令全面暂停=CI 侧秘钥扫描同步
  离线；gitleaks 本地跑=零 CI 依赖的秘密扫描，gitignore 红线面 [.env/data/*
  .parquet] 的第二道本地防线）。**预检注记**：git grep 全仓 gitleaks 仅
  reports/design/2026-10-07-retakeover-audit.md:125「ruff→守卫→gitleaks 可后补」
  一处既有先声（本日实测）——审计侧为建议、本条为 backlog 正式候选登记，两处非重复
  登记。**边界**：候选登记≠安装——零装零依赖零 pyproject 改动；启用沿 #16 先例=uvx
  按需一次性调用+业主点头前置。
  延伸索引72（2026-11-15 append，frontier-citation-anchors；**纯引用零装**）：github.
  com/github/spec-kit（GitHub 官方，**MIT**/149820★/pushed 2026-11-12——本日 gh api
  一手实测；README 本日 gh api 实读）——**三态证据门**：README :31 逐字「An
  evidence-backed go, clarify, or stop decision」≡WORKFLOW.md 前 4 阶（opportunity→
  problem→research→decision 冻结门）同构；README :113 逐字「/speckit-constitution
  Create principles focused on code quality, testing, and maintainability」≡本仓
  constitution 同构（WORKFLOW.md 止停条件/预算红线同族）；README :191-192 逐字「pass
  the handoff summary from decision.md…Stopping with a documented reason」≡handoff
  append-only 成文产出纪律（每步产出落册可复核）。**纯引用**：工具本体零装零依赖——
  本仓已有 WORKFLOW.md+state/ 账本等价物，spec-kit 仅作「三态门+constitution+成文
  产出」既有纪律的第三方外部同构佐证，非缺失补丁。
  延伸索引73（2026-11-15 append，frontier-citation-anchors；**候选登记零装**；同 71
  沿「前沿吸收」节 #16 形态不入 pyproject、装须业主点头）：github.com/fpgmaas/deptry
  （**MIT**/1504★/pushed 2026-11-15 活跃——本日 gh api 一手实测；description 逐字
  「Find unused, missing and transitive dependencies in a Python project.」）——
  **依赖健康候选**：pyproject 声明面 vs import 面对账（unused/missing/transitive 三
  查）；**零成本阶梯先行**=「uv tree --outdated」（本会话实跑 rc=0 供证——uv 自带零
  新装、过时依赖清点零风险），deptry 属第二阶（须装包才可用，故候选登记而非即刻用）。
  **边界**：候选登记≠安装；零装零依赖；与依赖升级决策正交（deptry 只查声明对账不升
  版本；billing 冻结期依赖版本零动）。
  延伸索引74（2026-11-15 append，frontier-citation-anchors；仅引用零接入；**非
  allowlist 面=仅链接+短句引注零正文复制沿 68 CC BY-SA 严口径先例**）：Google SRE
  Workbook ch.9「Incident Response」（sre.google/workbook/incident-response/）
  +Wheel of Misfortune 正源=第一本书 ch.2「Accelerating SRE On-Call」（sre.
google/sre-book/accelerating-sre-on-call/，ch.9 页内交叉引用所指）——**本轮彩排
  方法论正源**，施工侧本日 curl 落盘去标签逐句一手：①ch.9「we practice
  responding to specific incidents using exercises like Wheel of Misfortune」
  +「intentionally treating minor problems as major ones requiring a
  large-scale response」=**低风险演练**（小问题按大响应练）+DiRT program 语境；
  ②正源「regular disaster role playing…commonly referred to as "Wheel of
  Misfortune" or "Walk the Plank"」+tabletop RPG 公式（game master 点将
  primary/secondary on-call 应答入页告警）；③演后复盘闭缺口=ch.10「Hold
  training exercises…a cast of engineers reenacts a previous postmortem」
  （重演既往事件≡合成 fixture 受控回放语义）。**辨明（如实注记）**：调研会话
  引语『role-play…already been solved』中 already been solved 词面在施工侧四页
  复核（incident-response/postmortem-culture/data-processing/on-call）零命中，
  最近似原文=「a validation that you could have solved this week's problem if
  you had been picked」——语义轴（演练用已解决事件回放）成立、词面不坐实，两
  口径并列登记；SRE 页许可文本施工侧未核到（页面 footer 无 Creative Commons
  字样 grep 实测），非 allowlist 定性承调研会话判定+68 严口径先例执行。**边界**：
  仅方法论引用；零装零依赖零接入；彩排施工须另派单。
  延伸索引75（2026-11-15 append，frontier-citation-anchors；**候选登记零装**沿
  71-73 形态：uvx 一次性 CLI 不入 pyproject、装须业主点头）：github.com/raimon49/
  pip-licenses（**MIT**/378★/pushed 2026-11-15 活跃——施工侧本日 gh api 一手
  复核，与调研会话逐值一致）——**许可红线机械化对账候选**：pyproject+uv.lock
  全量（含传递）依赖 license 清点 vs docs/data-license-allowlist.md（MIT/
  Apache/BSD）白名单对账，替代人工逐包 grep；反面对照面=AGENTS.md 排除清单
  （vectorbt/Commons Clause、backtrader/GPL、mlfinlab/paid、pypbo/AGPL、
  nautilus_trader/LGPL）。**边界**：候选登记≠安装；对账只读不改依赖（billing
  冻结期依赖版本零动）；零装零依赖。
  延伸索引76（2026-11-15 append，frontier-citation-anchors；仅引用零接入；**非
  allowlist 同 74 仅链接+短句引注**）：Google SRE Workbook ch.13「Data
  Processing Pipelines」（sre.google/workbook/data-processing/，施工侧本日 curl
  落盘一手复核）——「Potential Failure Modes→Delayed data」小节三句逐字：「Stale
  data is almost always better than incorrect data. If your pipeline
  processes incomplete or corrupt data, errors will propagate downstream.
  Restoring or reprocessing bad data takes time and can prolong an
  outage.」=**恢复道选择性重试 owner 讨论的第三方引用**：管线遇阻宁可停等旧
  数据也不吃坏数据——坏数据下行传播后恢复/重算反而延长故障，对位本仓恢复道「先
  推已验产物（ops-local-refresh.md:149(push_only_recovery) 先例）、失败步选择性
  重试而非全量重跑」讨论面。**边界**：仅讨论引用非规范依据（选择性重试未决、
  业主未裁）；零装零依赖零接入。
  延伸索引77（2026-11-15 append，frontier-citation-anchors；**候选登记零装+本轮
  不施工前置未决如实注记**；沿 71-73 装须业主点头）：github.com/pallets-eco/
  croniter（**MIT**/570★/pushed 2026-11-09——施工侧本日 gh api 一手复核；PyPI
  当前 7.0.0 本日 pypi.org/pypi/croniter/json 实测；pallets-eco 正仓）——**节奏
  表对账候选**：cron 表达式解析语义 vs docs/ops-local-refresh.md 四档节奏表人工
  口径的机械化对账。**本轮不施工如实注记**：调研【不该做】明示 TZ-aware/本地
  时区口径须业主先行确认——本仓调度现状=Windows 任务计划+Git Bash 本地时区，
  croniter 默认本地时区，口径未决前任何对账工具都可能引入伪偏差，前置未决故
  仅登记零动作。**边界**：候选登记≠安装≠施工；billing 冻结期零依赖动；节奏表
  零改动。
  延伸索引78（2026-11-15 append，frontier-citation-anchors；仅引用零接入）：
  arXiv:2506.06326「Memory OS of AI Agent」（Jiazheng Kang 等 4 作者，cs.AI，
  v1 2025-05-30；abs 页施工侧本日 fox_fetch 一手复核）+repo github.com/BAI-LAB/
  MemoryOS（**Apache-2.0 白名单内**/1622★/pushed 2026-07-07[约 4 月未推如实
  注记]——施工侧本日 gh api 一手复核）——**L2 晋级门「层间晋升判据」语义正源**：
  摘要逐字「three levels of storage units: short-term memory, mid-term memory,
  and long-term personal memory」+层间晋升两操作「short-term to mid-term
  updates follow a dialogue-chain-based FIFO principle, while mid-term to
  long-term updates use a segmented page organization strategy」=「什么内容凭
  什么判据晋升上一层」的形式化参照，对位本仓 L2 晋级门（:222 三态语境+:562
  「L2 钥匙在业主语义不变」）判据讨论；在册 ㉗ A-MEM（:198 笔记更新）/㉛ Mem0
  （:226 写回契约）/Memp（:290 程序性记忆）均非层间晋升轴=真增量不重登。**边界**：
  仅判据语义引用零装零接入；L2 晋级钥匙在业主语义不变。
  延伸索引79（2026-11-15 append，frontier-citation-anchors；仅引用零接入）：
  arXiv:2501.11733「Mobile-Agent-E: Self-Evolving Mobile Assistant for Complex
  Tasks」（Zhenhailong Wang 等 8 作者，cs.CL，v2 2025-01-28；abs 页施工侧本日
  fox_fetch 一手复核）——**仅论文锚沿 63 先例**（63「无官方 repo——abs 页 code/
  data 链接区无实体如实注记」同款；施工侧本日 gh api X-PLUG/Mobile-Agent-E 实测
  404）：摘要逐字「a persistent long-term memory comprising Tips and Shortcuts.
  Tips are general guidance and lessons learned from prior tasks…Shortcuts
  are reusable, executable sequences of atomic operations tailored for
  specific subroutines」=**Tips/Shortcuts 双层知识库≡lessons/剧本命令序列分层
  命名**的第三方同构（单条经验教训 vs 可复用原子操作序列两层），供月末 lessons
  与 runbook 剧本步骤序列两层结构的命名学引用非实现依据。**边界**：仅论文锚零装
  零接入；移动 agent 执行面与本仓零相关（纯知识分层命名引用）。
  延伸索引80（2026-11-16 append，frontier-citation-anchors；仅引用零接入）：arXiv:
  2609.29429（RLCDAlignBench，「Just Ask Jev」）+官方 repo github.com/sumleo/
  RLCDAlignBench（**MIT**/31★/pushed 2026-09-25——施工侧本日 gh api 一手复核
  license=MIT，与调研会话逐值一致）——**WATCHDOG 问句设计首篇实证基准**：『Question
  wording matters little, while context matters more』+单通用问零样本 AUROC 0.886+63×
  成本读数（调研会话给定读数）。在册㊻（:402）IIA 系理论注记非重登——本条=㊻ 理论
  轴的首个实证基准数据点，互补不重复。**边界**：仅引用零接入；MIT 已核实≠装包资格
  （装包仍须 7-gate+白名单+业主点头）；零新依赖零 clone。
  延伸索引81（2026-11-16 append，frontier-citation-anchors；仅引用零接入）：arXiv:
  2609.31142（JevAdvBench）+官方 repo github.com/JevAdvBench/JevAdvBench
  （org 与基准同名；**MIT**/2★/pushed 2026-09-28——施工侧本日 gh api search
  定位+一手复核 license=MIT，与调研会话已核实口径一致，repo slug 本日补齐）——
  **对位 H6 确定性基底的读数设计**：『0.8 阈值下 23.5% 执行决策是错的』
  『不应只凭置信行动』+identical re-runs flip 0.17% vs attacks flip
  46.3%（同配置重跑翻转率 vs 攻击翻转率对照，调研会话给定读数）——重跑近零漂移
  与攻击高翻转两读数对位本仓 H6 同配重跑位等契约（确定性基底第三方
  对照）。**边界**：仅引用零接入；零装零依赖零 clone。
  延伸索引82（2026-11-16 append，frontier-citation-anchors；仅引用零接入）：arXiv:
  2610.36689（PsyJev/JA-RLCD）——**无官方 repo 如实注记**：gh api search『PsyJev』
  『JA-RLCD』双查零结果（施工侧本日复核，与调研会话一致）——**张力谱系第四数据
  点**：61（:630）jevmark↔69（:706）RLCD²↔70（:725）PRDO 概率（分布）质量张力
  轴（:712 语义），沿⑨（:70）并列引用锚体例并列登记不择优偏引。**边界**：仅引用
  零接入；无 repo=无可装面，零 clone。
  延伸索引83（2026-11-16 append，frontier-citation-anchors；仅引用零接入）：arXiv:
  2611.13777（Omni-JEV）——**无 repo 如实注记**（gh api search『Omni-JEV』零官方
  命中；同名第三方 OmniJev 仓均官方性未证不采，辨明入轮 22 报告拒收节）——
  **分布族选择→分类 vs 概率质量权衡维度延伸**（调研会话给定维度）。**边界**：仅引用零
  接入；零装零依赖零 clone。
  延伸索引84（2026-11-16 append，frontier-citation-anchors；仅引用零接入）：arXiv:
  2609.28940（Pentest Harness）——**无 repo 如实注记**——**自证自判风险三连**
  （self-certify/self-judge 风险面），在册 62（:648）tau2 判官漏检同轴新数据点+基准不外推
  +小样本显著性诚实（调研会话给定三条读数）。**边界**：仅引用零接入；
  渗透域语义仅作风险面类比引证，零工具零脚本零 clone。
  延伸索引85（2026-11-16 append，frontier-citation-anchors；仅引用零接入；**社区
  活页站点许可未标明→沿 68（:699）严口径仅链接+短句引注零正文复制**）：jev.
  meetcoding.cn（社区活页站点，调研会话 low 判定）——**第六扫描入口候选**（在册
  ① awesome-system-one/② awesome-jev/⑧ awesome-decision-models/⑫ jevtypesafeai
  四清单+㊻（:411）第五之后顺延）。**边界**：许可未核到=非 allowlist 定性沿 68/74
  先例执行；候选≠启用，扫描接入须业主点头；零装零依赖。
  延伸索引86（2026-11-16 append，frontier-citation-anchors；仅引用零接入；**标识符预检=非纯
  rc=1：git grep -i threadpoolctl 全仓 5 命中全部在 uv.lock（转递依赖既有声明=预期区分），
  引用锚空间（backlog/reports/docs）rc=1 真增量**）：github.com/joblib/threadpoolctl
  （**BSD-3-Clause**/440★/pushed 2026-11-05——施工侧本日 gh api 一手复核逐值一致：
  license=BSD-3-Clause/stars=440/pushed=2026-11-05T11:30:48Z，desc=「Python helpers to
  limit the number of threads used in native libraries that handle their own internal
  threadpool (BLAS and OpenMP implementations)」）——**H6 位一致原生线程池盲区审计候选**：
  src/aionis/eval/learner.py:1 已钉 n_jobs=1（本会话实读），而 numpy/scipy BLAS/OpenMP 原生
  线程池未设限未观测；threadpoolctl 可枚举/限制之；uv.lock :4096/:4154 系 scipy/numpy 族
  转递依赖既有声明（marker 按 python_full_version 分支）。**边界**：本轮仅登记；doctor 呈现层
  threadpool_info 集成留后续业主点头不做；零新装零新依赖（转递在案=既有态）零 clone。
  延伸索引87（2026-11-16 append，frontier-citation-anchors；仅引用零接入；**官网无逐字许可
  声明→沿 68（:699）/74/85 严口径仅链接+短句引注零正文复制**）：reforms.cs.princeton.edu
  （REFORMS 检查表=ML-based science 共识报告标准）+ Science Advances 2024 DOI
  10.1126/sciadv.adk3452（免费全文 PMC11092361=调研会话给定，本批未复验）——施工侧本日
  官网实读复核逐值一致：**32 items/8 sections/19 researchers consensus**+Data leakage 与
  Computational reproducibility 两节在 8 节之列+页面零 license 声明实测——**AGENTS.md
  反泄漏锚第三方表述**（Data leakage 节=泄漏语义共识外源；Computational reproducibility
  节≈H6 同配置重跑位一致外框架）。**边界**：仅链接+短句引注零正文复制（非 allowlist 定性
  沿 68/74/85 先例）；不入任何门禁脚本不改判定门；零装零依赖零 clone。
  延伸索引88（2026-11-16 append，frontier-citation-anchors；仅引用零接入）：arXiv:2512.14609
  （Pohle/Wermuth/Weiß《Asymptotic Inference for Rank Correlations》——施工侧本日 arXiv abs
  页实读复核逐值一致：Marc-Oliver Pohle/Jan-Lukas Wermuth/Christian H. Weiß 三作者+v1
  2025-12-16/v2 2026-02-10）——**rank-IC 标准误方法论正源**：Kendall tau/Spearman rho/
  gamma/tau-b/grade correlation 渐近分布+U-statistics 相合方差估计+CI 构造（iid/离散/时序
  三情形，abs 页实读）=月度截面 rank-IC 的 SE/CI 呈现面方法论候选；沿 :46-48
  Harvey-Liu-Zhu『并列呈现不改判定门』先例（主检验=预注册两尾不变，HLZ 视角 append-only
  勘误语义）。**边界**：仅引用零接入；呈现面启用须业主对 RESULTS.md 点头（沿 HLZ 触发条件
  先例）；零装零依赖零 clone。
  ——本批辨明（frontier-anchors-86-plus，2026-11-16）：交办文称调研 JSON 在提示中截断、以
  调研员完整报告为准；施工侧检索实证调研员报告未落盘（近 12h 全树文件检索+.omc/.mimosa
  标识符 grep 除本会话自身 baseline 镜像外零命中），本批仅登记交办文给定三候选 86-88（逐条
  复核全过，零弃登面、零臆测补登）；调研员其余未在册条目如有，待其报告落盘或重新派单补登。
  延伸索引89（2026-11-17 append，frontier-citation-anchors；仅引用零接入；**同文第二语义
  防重复登记款，沿 ㊽（:431）/轮 12 Mem0 先例——第一语义已在册 ㊼（:418）=结构防泄漏先于
  统计校正+Sharpe-35 泄漏 oracle 骗过 DSR/PBO 负控+453 股 PIT universe+预注册降证据门槛，
  本条零重复登记第一语义**）：arXiv:2608.27734（Gençay，q-fin.ST 2026-08-27；abs 页本日
  fox_fetch 一手复核）第二语义=**隐式试验计数通缩（trial-count deflation）**：摘要逐字
  「the system records every strategy evaluation its search performs and deflates all
  reported performance by that trial count」+「neither look-ahead bias nor the intensity
  of the search behind the reported result is corrected for」——搜索强度逐次记录+按试验
  计数通缩=训练轨迹搜索强度可审计的外部正源（replay 调参治理 §4 审计面+铁律 3 检索正源）；
  adaptation（仓库同构非论文原文）：tuning-log 隐式试验计数器（轮 24 批①
  scripts/replay_blackbox.py：prompt 模板/桶宽/top-N/阈值改动次数累计）=按改动次数审计
  搜索强度（呈现/审计面，非绩效通缩数值接入）。**不采部分**：registry-validated 工具链与
  通缩判定数值零接入（㊼ 裁定不变）。**边界注记**：仅引用零接入；零新依赖零 SDK 零框架；
  研究面零改动。
  延伸索引90（2026-11-17 append，frontier-citation-anchors；仅引用零接入；**编号化首次
  登记——引用锚空间既有三处非 rc=1 如实辨明：docs/frontier_positioning.md:86（「LLMs
  don't help TS forecasting」短引）/docs/theory-of-computable-reality.md:37/reports/
  design/2026-08-03-citation-integrity-audit.md:36（✅ 逐字相符核验在案），编号索引此前
  未登记，沿 ㊽ 编号化已引文献+既有引用如实注记先例**）：arXiv:2406.16964「Are Language
  Models Actually Useful for Time Series Forecasting?」（Tan/Merrill/Gupta/Althoff/
  Hartvigsen，NeurIPS 2024 Spotlight，v1 2024-06-22/v2 2024-10-26；abs 页本日 fox_fetch
  一手复核逐字）——**LLM 时序预测无用正源**：「removing the LLM component or replacing
  it with a basic attention layer does not degrade forecasting performance -- in most
  cases, the results even improve!」+「pretrained LLMs do no better than models trained
  from scratch」——LLM 组件去除不降性能=方向增益缺失的文献面；adaptation（仓库同构非论文
  原文，replay 设计 §9 预期管理同构）：sign 预测≈掷硬币下 p→0.5 收敛/T0 climatology
  BSS≡0=诚实成功的外部反证正源——文献面支持「不追方向命中、只追校准」（replay 铁律 1）。
  **不采部分**：其 ablation 方法论/TS 编码器对比零接入。**边界**：官方仓 API 三处 404
  仅论文引用（调研给定，本批未复验仓库态）；仅引用零接入；零新依赖零 SDK 零框架；研究面
  零改动。
  延伸索引91（2026-11-17 append，frontier-citation-anchors；仅引用零接入；**编号化首次
  登记——引用锚空间既有三处非 rc=1 如实辨明：docs/frontier_positioning.md:34/docs/
  quant-selection-research.md:157（in-sample P1 vs 后-cutoff P2 alpha-decay 记忆子门
  计划+benstaf/lookaheadbench 无 LICENSE→重写方法不 vendor 既定裁定）/reports/design/
  2026-08-03-citation-integrity-audit.md:21（✅ 完全相符核验在案），编号索引此前未登记，
  沿 ㊽ 先例**）：arXiv:2601.13770「Look-Ahead-Bench: a Standardized Benchmark of
  Look-ahead Bias in Point-in-Time LLMs for Finance」（Mostapha Benhenda（LAGA），v1
  2026-01-20；abs 页本日 fox_fetch 一手复核逐字）——**PIT LLM 前视偏差标准化+regime-decay
  诊断正源**：「a standardized benchmark measuring look-ahead bias in Point-in-Time (PiT)
  Large Language Models (LLMs)」+「To distinguish genuine predictive capability from
  memorization-based performance, we analyze performance decay across temporally distinct
  market regimes」+「Results reveal significant lookahead bias in standard LLMs, as
  measured with alpha decay」——标准 LLM 类参数化前视跨 regime 可量测=掩蔽结构性不可假设
  消除的外部正源（replay 铁律 3 掩蔽证明依据）+regime-decay alpha decay=记忆审计信号
  （「没偷看」须可审计事实非声称）。**不采部分**：Pitinf 模型族/评测基建零接入（无 LICENSE
  重写不 vendor 沿 :157 既定裁定）。**边界注记**：仅引用零接入；零新依赖零 SDK 零框架；
  研究面零改动。
  ——本批辨明（frontier-anchors-89-91，2026-11-17）：交办文称调研三 ID 为真增量、须
  「git grep ID 全仓 rc=1 才登记」；施工侧实跑全仓 grep 三 ID 均 rc=0 有命中
  （2608.27734=backlog ㊼:418 既有编号登记+scripts/replay_blackbox.py docstring 本会话
  批①新增；2406.16964=docs 两处+audit 表 :36；2601.13770=docs 两处+audit 表 :21+
  scripts docstring 批①新增），与「新增量」前提矛盾如实辨明：①2608.27734 已编号在册
  （㊼）→按 ㊽ 同文第二语义先例仅登记第二语义（隐式试验计数通缩，abs 页新增逐字引文），
  第一语义零重复；②2406.16964/2601.13770 编号索引此前未登记（编号化首次）但引用锚空间
  既有引用非 rc=1，沿 ㊽「编号化已引文献+既有引用如实注记」先例登记并在条目内辨明——
  若业主裁定应弃登，勘误按 append-only 追加不回改。调研 JSON 截断：本批仅登记交办给定
  三 ID；调研完整输出如有 ①-88 外其余真增量，待调研员报告落盘或重新派单补登（沿 86-88
  批辨明先例）；rejected 清单调研员未落盘，零弃登面如实注记。
  延伸索引92（2026-12-09 append，frontier-citation-anchors；仅引用零接入；**HIGH**）：
  github.com/nokia-applied-research/AnyJev（Nokia 官方 applied-research org 仓；
  **Apache-2.0**/1715★/pushed 2026-10-21——调研员本日 gh api 一手复核；arXiv:2610.00831
  全仓检索零命中如实注记=论文身份未核仅仓读数消费，沿 82-84 无官方旁证如实注记先例）
  ——**auto-decidable@risk 阈值=WATCHDOG {answer,p} defer 门同构对照**：Qwen3-8B
  BANKING77-20 读数 order-flip 0.230→0.073/accuracy 0.747→0.803/auto-decidable@5% risk
  7.7%→46.3%（调研给定三条读数）：①按风险阈值划自动可判定域+域外 defer=WATCHDOG
  {answer,p} 置信 defer 门（:732 消费形态）同构外源对照；②order-flip 下降≈rank 稳定性
  外源点（名词指认区⑥同题选项序翻转敏感度警示同轴，2026-11-12 同批语义锚）；③real
  probabilities=61（:630）↔69（:706）↔70（:725）概率（分布）质量张力轴新点。**不采部分**：
  不装包；BANKING77-20 分类域读数不外推金融域（基准域≠研究域，沿 84 渗透域同款口径）；
  不改判定门（defer 门语义零改动）。**边界注记**：仅引用零接入；零新依赖零 SDK 零框架；
  研究面零改动。
  ——92 补注（append-only，2026-12-09）：上方 92 条目「论文身份未核」注记解除——
  arXiv:2610.00831 身份已核（2026-12-09 arxiv.org+README bibtex 双证一致）：abs 页
  题名「AnyJev Technical Report」与仓 README bibtex 九作者列表（Jiamu Zhang 等）
  逐字一致（README bibtex eprint={2610.00831}，github.com/nokia-applied-research/
  AnyJev 本日 gh api 一手复核；arxiv.org/abs/2610.00831 本日 WebFetch 一手复核）——
  解除注记原行零回改沿 append-only 勘误先例；Technical Report 非同行评审地位如实
  注记不变；深钻=reports/audits/2026-12-09-backlog-92-96-deepdive.md §三(a)。
  延伸索引93（2026-12-09 append，frontier-citation-anchors；仅引用零接入；**HIGH**；
  **标识符预检=『kev』子串高误报→jaredpalmer 定位+词边界检索，动工前全仓 rc=1 真增量**）：
  github.com/jaredpalmer/kev（**Apache-2.0**/10586★/pushed 2026-12-08——调研员本日 gh api
  一手复核）——**冻结评测套件=config_committed-before-result/H6 位一致契约第三方同构
  佐证**：Qwen3.5/3.8 底座 0.8B-27B HF 权重+kev-suites 冻结评测套件+CI 一体发布（调研
  会话给定三读数）——套件先冻结后评测随权重同发=「先冻结配置后见 OOS 数」第三方工程
  实践同构（本仓 config sha256 先入 ledger 后观察读数，AGENTS.md 反泄漏锚+H6 同配重跑
  位一致）；0.8B-27B 决策模型谱系=训练面规模轴外源参照。**不采部分**：不下载权重；
  不训练；零接线零装包（HF 权重下载面零接触）。**边界注记**：仅引用零接入；零新依赖
  零 SDK 零框架；研究面零改动。
  ——93 补注（append-only，2026-12-12 前台扫描批）：kev 12-09/12-10 双提交新增
  「paired cohort for NLL floor sensitivity」敏感性分析方法步（#305 8a7112ba+钉
  KEV_REF 的 #307 799b730a，gh api commits 一手本日复核）——**配对队列 NLL 地板
  敏感性=与本仓 holdout 配对协议（轮 170 pre/post paired |Δp|/BS 配对差）同族的
  外源方法佐证新点**；原判（冻结纪律=佐证非增量）维持，read-once/revision pin
  零变化。
  延伸索引94（2026-12-09 append，frontier-citation-anchors；仅引用零接入；**MED-HIGH**；
  双仓同批登记）：github.com/TianyuCodings/NanoJev（**MIT**/2636★/pushed 2026-10-16）+
  github.com/TianyuCodings/S1-Arena（**Apache-2.0**/8★/pushed 2026-10-16——均调研员本日
  gh api 一手复核）——①NanoJev=0.6B 并行决策『complete probability distributions out,
  zero output-token decoding』（逐字，调研会话给定）=分布直出零生成解码，与 WATCHDOG
  {answer,p} 消费形态（:732）同构+概率质量张力轴（61（:630）↔69（:706）↔70（:725））
  新数据点；②S1-Arena=arXiv:2610.21244 ~100K 题 Jev-like 评测基准+leaderboard——**扫描
  入口候选**（沿 85（:883-886）『第六扫描入口候选』先例顺延：候选≠启用，扫描接入须业主
  点头）。**不采部分**：不跑 ViZDoom 游戏演示域（演示域≠研究域）；基准本体零接入。
  **边界注记**：仅引用零接入；零新依赖零 SDK 零框架；研究面零改动。
  延伸索引95（2026-12-09 append，frontier-citation-anchors；仅引用零接入；**MED**）：
  github.com/MemTensor/MemOS（**Apache-2.0**/12607★/pushed 2026-12-09 本日活跃——调研员
  本日 gh api 一手复核；arXiv:2507.03724 全仓检索零命中如实注记=论文身份未核仅仓读数
  消费，沿 82-84 先例）——**记忆生命周期轴（㉛ Mem0（:299）后继）最活跃新数据点**：
  MemOS 2.0 Stardust 自演化记忆 OS（调研会话给定读数）——记忆采集/巩固/淘汰全生命周期
  管理=状态治理轴外部对照（对照 super-agent gen2 报告记忆写回契约在册态（:226-228）与
  state/ 四件套 append-only 治理（current/handoff/backlog/blockers））。**不采部分**：
  不部署不装包；Mem0/A-MEM/Hindsight 既有裁定不变（㉕/㉗/㉛ 写回契约语义零改动）。
  **边界注记**：仅引用零接入；零新依赖零 SDK 零框架；研究面零改动。
  延伸索引96（2026-12-09 append，frontier-citation-anchors；仅引用零接入；**MED-LOW**；
  **memoir 备选未入额如实注记：zhangfengcdt/memoir git-like 版本控制让位 MemOS（95）
  同轴更活跃数据点，本批不双登**）：github.com/jwuthri-cloud/SelfJev（**Apache-2.0**/
  33★/pushed 2026-11-29——调研员本日 gh api 一手复核）——**RLCD 轴新数据点（openjev-rlcd
  （:729）之外唯一显式闭环）**：selfjev-4b 含 vision+selfjev-decision-bench 数据集+PyPI
  SDK+Jev 兼容 API+显式 RLCD 微调闭环（调研会话给定读数）——显式 RLCD 训练闭环=69
  （:706）RLCD²↔70（:725）PRDO 概率（分布）质量张力轴训练面新数据点。**不采部分**：
  33★ 小社区读数不外推（小社区 repo 读数外推沿 81（:856）2★ repo 同款口径）；不下载
  权重；微调面零接入（PyPI SDK 零安装）。**边界注记**：仅引用零接入；零新依赖零 SDK
  零框架；研究面零改动。
  ——本批辨明（frontier-anchors-92-96，2026-12-09）：交办文称调研五 ID 为真增量；施工
  侧动工前实跑全仓 git grep -il 十词（AnyJev/jaredpalmer/2610.00831/2610.21244/
  2507.03724/MemOS/SelfJev/NanoJev/S1-Arena/memoir）均 rc=1 零命中（『kev』子串高误报
  弃用、以 jaredpalmer 定位防误报；写入后命中仅本条目自身=登记即预期不另辨明）；五条
  license/★/pushed 均调研员 gh api 本日一手，施工侧沿 86-88 批「交办给定候选逐条复核
  登记」口径零弃登面零臆测补登；本批纯 append，「前沿吸收」节标题自 append 前 :981 起
  顺移（append-only 零回改；guard 双跑六值恒定=backlog 非扫描面沿 anchor_guard.py
  两 ledger 口径）。
  延伸索引97（2026-12-09 append，frontier-citation-anchors；仅引用零接入；**张力对
  第三点沿 69（:706）/82（:867）并列体例不择优偏引**）：SelfJev docs/finetune.md
  「How the reward changes the model」拉力对照表（github.com/jwuthri-cloud/SelfJev
  docs/finetune.md，本日 gh api 一手复核 2026-12-09）——sure-and-wrong（p(target)=
  0.05）单例拉力 log=0.95 / Brier=0.18 / spherical=0.05（表行逐字「sure and wrong |
  0.05 | **0.95** | 0.18 | 0.05」+文档逐字「The log score pushes hardest on
  confident mistakes.」+表题逐字「How hard each score pulls the correct option's
  score up」）——**同一打分对象（分布）前提下的单例拉力谱新轴，与在册 61（:630）
  jevmark↔69（:706）RLCD² 张力对（一侧实证打在采样动作即崩、一侧称打分布可用作
  奖励）并列第三点**：log 分对自信错误单例拉力最大、Brier/spherical 保 hedging
  （文档自注默认 --reward log=1,brier=1,spherical=1 三规则混合、--reward brier=1,
  spherical=1「drops the log score for the most hedging」去 log 取最强 hedging）
  =**本仓 Brier 为主读出（calibration_bucket_summary+replay T1 (p−y)² 聚合）+
  打分只作记录性对账禁回流优化信号的外源量化佐证**（谱系计数沿 82（:867）第四
  数据点顺延本条为第五、交办口径对 61↔69 对并列第三，两口径并存如实注记）。
  **不采部分**：RLCD 训练闭环本体零接入（96（:1029）原判训练面红线维持）；
  finetune.md 读数系其模型/域不外推本仓。**边界注记**：仅引用零接入；零新依赖
  零 SDK 零框架；研究面零改动。
  延伸索引98（2026-12-09 append，frontier-citation-anchors；仅引用零接入；**92（:980）
  AnyJev 同源深化登记（沿深钻报告 93 kev 观望口径：外源冻结/止停纪律=佐证非增量）**）：
  AnyJev README defer 参数表+docs/levels.md level 契约（github.com/nokia-applied-
  research/AnyJev，本日 gh api 一手复核 2026-12-09）两处同构对照并列登记不择优偏引
  ——①**升级硬上限**：README 参数表逐字「max_cot_share | 0.2 | at most this share
  of the last cot_window decisions escalates; None removes the cap」+「cot_window |
  1000 | how many recent decisions the cap counts」
  =千次决策窗升级份额 ≤20% 硬上限防漂移 ≡ WORKFLOW.md:344-351 十七节停止条件/
  预算红线（「自动流程强制停止…超过 Token 预算」同族——升级=贵模型通道，份额硬顶=
  预算红线同构外源形）；②**level 契约拒弱证据**：docs/levels.md 逐字
  「decide(..., require="L0") raises LevelError when a decision is below the asked
  level」=下游可拒绝弱读出证据 ≡ AGENTS.md:98-99 Researcher 三分账纪律
  （「separates Fact/Inference/Hypothesis」——弱证据降级标注不冒充强证据，深钻
  报告 §五同名口径）。两处均系既有纪律的外源同构佐证非增量：本仓止停条件/三分账
  纪律零改动，外源文本不据改协议（沿⑨（:70）并列不偏引先例）。**不采部分**：anyjev
  装包/Tacit·Tacitus 权重/vLLM 部署零接触（92 原判维持）。**边界注记**：仅引用零
  接入；零新依赖零 SDK 零框架；研究面零改动。
  延伸索引99（2026-12-09 append，frontier-citation-anchors；仅引用零接入；**扫描
  入口候选档案沿 94（:1016-1017）S1-Arena 先例顺延：候选≠启用，扫描接入须业主点头；
  零下载零装包零数据面网络**）：selfjev-decision-bench（huggingface.co/datasets/
  Jwuthrich/selfjev-decision-bench；3,657 题=Text Decisions/AI Response Review/
  Record Reasoning 三套+expected answers+provenance+评分脚本——SelfJev README
  本日 gh api 一手复核 2026-12-09）候选档案——**诚实披露两处逐字入档**：①「The
  first two suites have AI-authored, AI-checked labels」+「A fresh independent
  holdout remains necessary.」（README 评测节逐字）；②同源偏置句逐字「they come
  from the same authors and judges as SelfJev's training data, so they favour
  SelfJev.」（README bias 节逐字）——AI-authored 标签+同源偏置双披露=7-gate
  （docs/data-intake-rubric.md）selection-honesty 门预审材料在档，7-gate 未过前
  零接入；作外置评测集的可信度未经本仓评估（深钻报告 Hypothesis 级如实注记）。
  **不采部分**：HF 数据下载面零接触（业主红线）；基准本体零接入；96（:1029）小
  社区读数不外推口径沿用。**边界注记**：仅引用零接入；零新依赖零 SDK 零框架；
  研究面零改动。
  ——本批辨明（backlog-92-补注+延伸索引97-99，2026-12-09）：交办四登记件=92 补注+
  SJ-2（97）/AJ-3（98）/SJ-3（99），照深钻报告 reports/audits/2026-12-09-backlog-
  92-96-deepdive.md §二(c)/§三(c)/§六.4-5 施工，编号沿 96 顺延；全部纯 append 零
  回改（92 补注插入致 93-96 条目与「前沿吸收」节标题顺移 +7 行，本批条目内引用
  行号一律按落盘后终态书写）；承重引文本日 gh api 四路一手复核（api.github.com，
  每次间隔 ≥2.5s：AnyJev README bibtex eprint={2610.00831}/max_cot_share+cot_window
  参数表/docs/levels.md require="L0" LevelError 句；SelfJev README 披露三连/
  docs/finetune.md 拉力对照表 sure-and-wrong 行）；十词终验四件写入前全仓 git grep
  rc=1 零命中（短语=「arXiv:2610.00831 身份已核（2026-12-09 arxiv.org+README
  bibtex 双证一致）」/「log 分对自信错误单例拉力最大、Brier/spherical 保 hedging」/
  「千次决策窗升级份额 ≤20% 硬上限防漂移」/「selection-honesty 门预审材料」，各取
  自对应件正文）、写入后命中仅本批新增行；guard 双跑六值恒定 152/150/0/2/0/0/584
  （backlog 非扫描面沿轮 175 先例）——**与交办目标六值 150/148/0/2/0/0/579 差异
  预存如实辨明**：579 系轮 172（aaf40843d0）态实算吻合，轮 173-175 handoff 条目
  散文新增显式锚 2（market.py:337/extract.py:50 皆 hit）+bare 5 致 HEAD 基线
  152/150/0/2/0/0/584（逐 commit 实算在案）；本批触碰面=backlog 单文件，handoff/
  runbook 零触碰（append-only 红线+触碰面约束双重），纯数字重钉不改变 explicit/
  hit/bare 计数，预存 delta 非本批所致亦非本批可修，留业主裁处。
  延伸索引100（2026-12-10 append，frontier-citation-anchors；仅引用零接入；**MED-HIGH**；
  **标识符预检=全仓 git grep -il JevHarness 2 命中均系既有审计溯源非 backlog 条目（深钻
  报告 §四 边注+handoff 轮 176 散文「如需须独立 intake」），backlog 引用锚空间 rc=1
  真增量（沿 86（:889）引用锚空间口径）**；**license=NONE 三证一手（gh api license
  字段空+git trees main 全 1331 blob 零 LICENSE/COPYING/NOTICE/COPYRIGHT 路径+README
  217 行零许可声明）=未声明非 allowlist 定性→沿 68（:699）/74（:773）/85（:883）/
  87（:900）严口径仅链接+短句引注零正文复制零装包（交办「未声明→拒收」默认口径与
  既定先例冲突处从先例，辨明入批尾留业主裁处）**）：github.com/TianyuCodings/JevHarness
  （**license=NONE**/564★/26 forks/pushed 2026-10-16/archived=false/main 分支/desc=
  「LLM-authored task-specific Jev harnesses with optional full-trajectory reward
  reflection and GEPA evolution.」——调研员本日 gh api 一手复核 2026-12-10（meta+
  README raw+trees recursive 三路，≥2.6s 间隔））——**LLM 构建 task-specific decision
  harness 轴首件一手档案（92-96 深钻报告 §四 边注+Hypothesis 4「未 intake」项的本
  intake 答复）**，同构点并列不择优偏引（沿 98 并列体例）：①**reward 完整性边界=
  95（:1020）MemOS 治理冲突的镜像正面**：README 逐字「That boundary makes it possible
  to change the harness without letting it rewrite its own reward or read hidden task
  state」（任务适配器持 observations/legal actions/side effects/scoring，harness 仅持
  特征构建+Jev 判定+决策逻辑）=「评分面不可被优化主体改写」外部架构明文——97（:1047）
  打分记录性对账禁回流优化信号+state 四件套业主突变权的外源同构佐证（与 95 拒收案
  正反并列如实注记）；②**开发冻结面**：README 逐字「Reason deeply during development.
  Freeze the strategy. Let Jev make fast, fuzzy decisions.」+「Once the harness is fixed,
  execution uses that code and its Jev calls; it does not need the authoring LLM on
  every decision.」=开发期 LLM 推理策略冻结为显式代码化策略、执行期零 authoring-LLM
  ——93（:1000）kev 冻结评测轴外源同构新形态（kev 冻结物=数据评测套件 blob，本件
  冻结物=LLM-authored 代码策略，仓树 auto_jev/frozen.py 一手在案；本仓 config sha256
  先入 ledger 后观察 OOS 数+H6 位一致同族），两形态并列不择优；③**动作分布概率≠
  结果概率+{answer,p} 消费形态**：README 逐字「These are action-choice probabilities,
  not the probability of winning the battle」+response 例 answers.action 三元组
  {choice:"switch:2", probabilities{}, confidence:0.64}（逐值一手复核）=61（:630）↔
  69（:706）↔70（:725）概率（分布）质量张力轴新数据点+WATCHDOG {answer,p} 消费
  形态（:732）同构外源形；④**selection 诚实披露两处逐字入档**：「The reported
  improvement is an example result on the selection Eval set, not an independent
  estimate of performance on unseen games」+「The page shows Train/Eval only,
  distinguishes sampled training coverage, and includes rejected proposals」（Pokémon
  25%→75% 系 selection-Eval 读数非未见域估计如实注记）=7-gate selection-honesty 门
  外源佐证（沿 99 披露入档体例）；⑤**完整执行轨迹**（每 episode 全量 decisions/
  observations/node 输入输出/Jev 问答/memory/failures 入轨迹+超限输入整件归档拒收
  零截断 byte cap）=replay_blackbox 引擎+monthly_review 外环（轨迹→反思→lessons
  蒸馏）同构外源形。**不采部分**：不装包不装 plugin（/plugin marketplace add 安装
  面零接触）不 clone；GEPA/reflection 进化优化训练面零接触（94（:1010）训练结构面
  口径沿袭，仓树 auto_jev/evolution.py 仅档案注记）；Pokémon 演示域读数不外推
  （演示域≠研究域沿 94 口径）；license 未声明=实施门禁（7-gate+许可证白名单）未过
  前零接入零代码复用——按现行 allowlist 该门结构性不可通过，本条目按永久仅引用
  定位。**边界注记**：仅引用零接入；严口径=仅链接+短句引注零正文复制（非 allowlist
  定性沿 68/74/85/87 先例）；零新依赖零 SDK 零框架零 clone；研究面零改动。
  ——本批辨明（延伸索引100 JevHarness 独立 intake，2026-12-10）：交办=深钻报告 §四
  94 边注披露未登记件的独立 intake（handoff 轮 176「如需须独立 intake」闭环+深钻
  Hypothesis 4 答复）；裁决=**严口径登记非拒收**，辨明三点：①轴价值成立——五同构点
  跨 93 冻结轴新形态/97 打分记录性外源佐证/95 治理冲突镜像反例互证/61↔69↔70 概率
  质量轴/:732 {answer,p} 消费形态，multi-strand 新数据点（mandate §二 情报覆盖轴
  「宁多看多拒，不错杀好方向」）；②license=NONE 系一手三证如实入档，严口径（仅
  链接+短句引注零正文复制零装包零 clone）已把许可风险中性化：登记态=零实施零复用
  零接触，非 allowlist 下实施门禁结构性不可通过即永久仅引用；③交办步骤 4 默认口径
  「未声明→拒收」与本仓 68/74/85/87 四件既定先例（未声明/非 allowlist 引用锚一律
  严口径登记）冲突处**从先例**——在册拒收实践先例系语义/治理冲突或零轴价值（95
  MemOS 自演化写回冲突、96 memoir 让位同轴更活跃点），本件非此类；业主如不认可
  从先例判定，append-only 勘误改判路径在案。编号沿 99 顺延；纯 append 零回改
  （「前沿吸收」节标题自 append 前 :1116 起顺移）；十词终验五短语写入前全仓
  git grep rc=1 零命中、写入后命中仅本批新增行；guard 双跑六值恒定（backlog 非扫描
  面沿轮 175/176 先例；写入前实测 152/150/0/2/0/0/591，较交办备忘 590 差 1 系轮
  173-176 handoff 散文自然增长预存漂移如实注记）。
  延伸索引101（2026-12-12 append，frontier-citation-anchors；仅引用零接入；**MED**；
  **0★/创建次日=小社区读数不外推沿 81 口径+自报读数未核如实注记**）：
  github.com/nordicnode/trisketch（**Apache-2.0**/0★/created 2026-12-12——gh api 一手
  本日复核）——**非 transformer System-One 决策引擎**（Rust；typed 词表 choice/
  score/noul 与 Jev/AnyJev 同族；三加性 sketch[稠密静态嵌入查找+稀疏哈希 n-gram+
  结构化 per-field] 融合原型打分对编译 per-schema Decision Packs；README 自报
  p50 0.6ms/typed-decisions 75% 未核）——轴价值五点并列不偏引：①**conformal
  abstention**=WATCHDOG defer 门的原理化外源对照形（AJ-1 auto-decidable@risk 阈值
  法的替代家族）②**结构化 option-order invariance**（构造保证序不变）=AnyJev 旋转
  平均统计缓解与 AJ-2 序翻转探针测量对象的工程上限参照③非 transformer 路径=概率
  （分布）质量张力轴新数据点④typed 消费形态 {answer,p} 同构⑤Decision Pack 编译
  产物=冻结纪律新形态（编译面冻结，沿 kev/L2 冻结物谱系）。**不采部分**：0★/次日
  龄读数零外推；自报性能未核；不装包（Rust 构建面）；基准域≠研究域。**边界注记**：
  仅引用零接入；零新依赖零 SDK 零框架；研究面零改动。
  延伸索引102（2026-12-12 append，frontier-citation-anchors；仅引用零接入；**MED-HIGH**；
  **训练结构面=零接触纯引用沿 94 口径**）：arXiv:2610.07730v2「SanSi: A Looped
  Typed Decision Model for System 1.5 Thinking」（2026-10-06 v2，abs 页本日一手）——
  **looped typed decision=System 1 与生成式推理之间的第三态**：同一层递归施加多次后
  才做 typed readout，每 loop 修订隐状态而不生成 token（System 1.5）；**每 loop 以
  proper scoring rule 训练=单模型服务 1..8 loop 全预算档**（anytime 读出族）；
  10,027 测试决策×59 源 72.0% 准确率（同形非 loop +13.5pp/同尺新模型 +5.3pp/3×
  参数模型 −1.8pp，abs 页摘要逐字）；loop 外推训练未见深度（深度可控任务）。轴
  价值：①anytime 预算分档读出=本仓 anytime 监控/promotion gate 预算轴外源同族
  ②per-loop proper scoring=概率（分布）质量张力轴（61↔69↔70）训练粒度新数据点
  （SelfJev RLCD 采样粒度的 loop 粒度姊妹形）③System 1→1.5→2 阶梯=typed 消费
  形态谱系新级。**不采部分**：训练面/权重/结构零接触（94 原判）；评测域≠研究域
  读数不外推（84 口径）；2610.07730 与在册 2610.21244/2610.00831 无关联辨明（同
  月不同工作）。**边界注记**：仅引用零接入；零新依赖零 SDK 零框架；研究面零改动。
  ——本批辨明（backlog-93-补注+延伸索引101-102 前台扫描批，2026-12-12）：前台执行
  （业主令暂不启用 subagent）三源扫描=已知七锚增量复核（gh api 七路 ≥2.5s 间隔：
  唯 kev 12-10 新推送实质，余星标自然增长）+新建仓搜索（gh api search created:
  >2026-11-01 十结果七噪音）+arXiv 直查（export.arxiv.org 双查询）；十词预检三
  标识符（TriSketch/SanSi/「NLL floor」）写入前全仓 rc=1 零命中真增量；sentien-io/
  decider 拒收辨明（0★/薄描述「local Jev-style scoring」无轴机制细节，同日一线索
  弃登）；「A First Look at System One Decision Models for Malware Detection」未
  登记（安全演示域≠研究域读数不外推沿 84 口径，类别增长一句话注记留此）；本批
  纯 append（93 补注插入致 94-100 条目顺移零回改）；guard 双跑六值恒定（backlog
  非扫描面沿轮 175/176 先例）；十词终验三短语写入后仅自身命中。
  延伸索引103（2026-12-12 append，frontier-citation-anchors；仅引用零接入；
  **MED-HIGH**；**训练目标面=零接触纯引用沿 94 口径**）：arXiv:2612.07552「When
  Can You Trust a Jev Probability? Typed Decision Models as Measurements」
  （2026-12-04，abs 页本日一手）——**「Jev 概率当测量仪器」测量论框架**：逐记录
  提问=概率语义谓词、其均值估计概念成立频率（前提=该集合上已校准）；研究哪些
  SFT/RL 目标产生校准概率（cross-entropy 训练致过自信方向如实注记于摘要首段）。
  轴价值：①训练目标→校准映射=概率（分布）质量张力轴（61↔69↔70）测量论新面
  ②「校准是该用法的前提」=本仓校准先行纪律（打分只作记录性对账）外源同构。
  **不采部分**：训练面/权重零接触；分类基准域≠研究域读数不外推。**边界注记**：
  仅引用零接入；零新依赖零 SDK 零框架；研究面零改动。
  延伸索引104（2026-12-12 append，frontier-citation-anchors；仅引用零接入；
  **HIGH**）：arXiv:2612.00235「Confident, Not Calibrated: Auditing System-One
  Decision Models and LLMs for Automated Triage」（2026-11-30，abs 页本日一手）
  ——**独立审计方法论=本仓校准桶摘要/Brier/Wilson 审计法外源同形**：对开放
  System-One 模型 Laya 做 CLINC150/Banking77/MASSIVE×11 语言×35 配置置信审计+
  Qwen3-8B 同题对照；发现逐字「confident but not calibrated, and in no consistent
  direction」（一基准概率过低余基准过高=方向不一致）+其自带 temp-scaling 不足以
  修复——**与本仓「校准拟合而非方向命中」铁律族同向**（自信≠校准+方向不一致=
  先校准后用的实证）。轴价值：①审计方法论外源同形佐证 ②校准先行纪律实证背书。
  **不采部分**：分类基准域≠研究域读数不外推（84 口径）。**边界注记**：仅引用
  零接入；零新依赖零 SDK 零框架；研究面零改动。
  延伸索引105（2026-12-12 append，frontier-citation-anchors；仅引用零接入；
  **HIGH**；**训练对策面=零接触纯引用沿 94 口径**）：arXiv:2611.39947「Clone-
  Invariant Choice Heads: Eliminating Option-Splitting Bias in Single-Pass
  Typed Decision Models」（2026-11-29，abs 页本日一手）——**选项拆分偏置轴**：
  m=5 同义克隆稀释目标置信（准确率 96.0%→57.0%、Decision Flip Rate 至 47.0%）、
  标量 Temperature Scaling 不能逆转 IIA 秩反转、两级失败层级（L1 Softmax 分区
  拥挤/L2 跨选项注意力）——**序不变轴第三机制家族**（AnyJev 旋转平均=统计缓解/
  TriSketch 结构保证=101（本批）/本篇 clone-invariant heads=训练对策）；AJ-2 序
  翻转探针（业主门控待点）测量对象的姊妹轴（克隆注入 vs 序置换）。**不采部分**：
  训练面/权重零接触；基准域≠研究域。**边界注记**：仅引用零接入；零新依赖零 SDK
  零框架；研究面零改动。
  延伸索引106（2026-12-12 append，frontier-citation-anchors；仅引用零接入；
  **HIGH**）：arXiv:2611.21393「Train After You Measure: a Pre-Registered
  Learning Curve for Fine-Tuning Typed Decision Models on One User's Labels」
  （2026-11-16，abs 页本日一手）——**预注册纪律外源同构最强佐证**：主研究
  「registered before any fine-tuning run」（摘要逐字）+固定 135 封测试集从未
  用于选择+margin 预注册；**诚实零结果入账**（首个 registered 研究各预算档全负
  −1.8..−7.3pp 如实报零+小模型微调未过 TF-IDF logistic regression 预注册
  margin）——**「预注册+固定 holdout+margin 先行+诚实零结果」=本仓宪法四件
  （config_committed 先于结果/双尾预注册/null 结果为预期产出/固定验证窗）在
  typed-decision 域的完整镜像**。轴价值：预注册纪律轴+零结果文化双佐证。
  **不采部分**：训练面/权重零接触；个人邮箱域≠研究域。**边界注记**：仅引用
  零接入；零新依赖零 SDK 零框架；研究面零改动。
  ——本批辨明（延伸索引103-106 前台扫描二波，2026-12-12）：前台执行业主令续推
  （暂不启用 subagent）；arXiv 类目系统扫描（cat:cs.LG×三关键词近 60 天 12 篇=
  **类别爆发实录**：System-One/typed-decision 月产 6 篇级）；四篇 HIGH 轴价值
  即登记（信任测量论/独立审计/克隆序不变/预注册镜像）；其余五篇未登记一句话
  列案（2612.01182 Jev-style eval vs LLM judges 数据选择/2611.39712 rules-of-
  thumb/2611.12521 信任扰动审计/2611.08439 label 措辞增广/2611.07736 looping
  扩展=SanSi 前作——轴相近但单篇增量薄于已登四篇，后续扫描可升格）+两域外
  （2611.32100 EEG/2611.20699 malware）84 口径不登记；十词预检四标识符写入前
  全仓 rc=1 零命中；guard 双跑六值恒定（backlog 非扫描面）；十词终验四短语
  写入后仅自身命中。
  延伸索引107（2026-12-12 append，frontier-citation-anchors；仅引用零接入；**HIGH**；
  **权重/装包面零接触**）：github.com/NandhaKishorM/laya（**Apache-2.0**/**36307★**
  ——本登记册最大锚， pushed 2026-12-09/archived false——gh api 一手本日复核）——
  **类目旗舰**：「Non-autoregressive System 1 decision engine」，typed choice/score/
  yes-no 对任意文本**双向单前向**出概率（readout 机制谱系第三点：AnyJev next-token
  限制/NanoJev 并行头/本篇双向编码式）+「calibrated probabilities」自称——**与 104
  独立审计（confident-but-not-calibrated 方向不一致）构成同一模型两陈述并列登记
  不择优偏引=「自信≠校准」铁律最强活例**；生态群=laya-mlx（mizorewww，7154★，
  MLX Apple Silicon 运行时 13.4/7.4ms 自报）+ollaya（108）+receptron/laya（1127★
  Node.js）+laya-server（113★ 自托管）+playground/system1-agents/arena（194/192/32★）
  ——**生态规模=类目生产级数据点**。轴价值：①readout 机制谱系第三点 ②校准张力
  轴活例（自称 vs 独立审计并列）③生态规模佐证 ④104 审计被审主体交叉引用。
  **不采部分**：权重/HF 下载面零接触；装包/运行时零接触；两陈述不择优；基准域
  ≠研究域。**边界注记**：仅引用零接入；零新依赖零 SDK 零框架；研究面零改动。
  延伸索引108（2026-12-12 append，frontier-citation-anchors；仅引用零接入；**MED**；
  **装包/部署面零接触**）：github.com/ollaya-dev/ollaya（**Apache-2.0**/1517★/
  pushed 2026-12-05——gh api 一手本日复核）——**「决策模型的 Ollama」**：Jev-
  compatible API server 拉取并服务 29 个开放决策模型（描述逐字前段）——部署标准化
  面（open 决策模型统一服务接口）生态数据点=107 生态群基础设施件。**不采部分**：
  装包/部署/服务面零接触；模型面读数不外推。**边界注记**：仅引用零接入；零新
  依赖零 SDK 零框架；研究面零改动。
  ——本批辨明（延伸索引107-108 Laya 生态前台扫描三波，2026-12-12）：业主令前台
  续推；扫描线=104 审计论文被审主体 Laya 追溯（gh api search「Laya decision
  model」503 结果）；核心=107（36307★ 本册最大）+运行时伴生 laya-mlx 7154★ 与
  ollaya 1517★ 升格双登记（94 双仓同批先例扩展为三实体）；receptron/laya-server/
  playground/system1-agents/arena 五件生态尾注一句话列案；「Cua-S1」未登记
  （system1-agents 描述提及第三模型名，无独立仓一手，Hypothesis 级留扫描线）；
  十词预检两标识符（NandhaKishorM/ollaya）写入前全仓 rc=1 零命中；guard 双跑
  六值恒定（backlog 非扫描面）；十词终验三短语写入后仅自身命中。
  延伸索引109（2026-12-12 append，frontier-citation-anchors；仅引用零接入；**MED**；
  **二波列案升格裁决**）：arXiv:2611.39712「Rules of Thumb for Decision Models:
  What Makes Performance Better (or Worse)」（2026-11-29，abs 页本日一手）——**60
  技法筛选×12 数据集（8 公开 4 私有）×8 决策模型+4 本地模型实证汇编**（TypeSafe
  Jev 上初筛再跨模型重测）；摘要首发现逐字「Adding nearest-neighbour labelled
  examples similar to the input added 6 to 11 points on Jev」+「However, wording
  chang[es]」（措辞变更方向待全文）——**kNN 相似标注例注入上下文 +6-11pp=本仓
  replay bounded context 组成轴的外源实证数据点**（月度 bounded context 由已答
  月档案构成，注入相似标注例的形态边界=禁再校准纪律内只读对照，不构成改动依据）。
  **不采部分**：TypeSafe Jev 闭源模型读数不外推；基准域≠研究域；**不构成
  bounded context 改动依据**（禁再校准）。**边界注记**：仅引用零接入；零新依赖
  零 SDK 零框架；研究面零改动。
  延伸索引110（2026-12-12 append，frontier-citation-anchors；仅引用零接入；
  **MED-HIGH**）：arXiv:2611.12521v2「Can the Confidence and Decisions of
  System 1 Models Be Trusted? An Explainability and Perturbation Audit」（2026-
  11-09 v2，abs 页本日一手）——**七开放权重决策模型×三架构族扰动/可解释性审计
  vs 同底座生成式基线**（104 单模型校准审计的跨模型扩展面）；摘要「easy to
  over-trust」表述与本仓「自信≠校准」铁律同向（107 Laya 自称-审计并列的跨模型
  泛化证据）。轴价值：扰动审计法+跨架构覆盖=校准张力轴的模型族间可比面。
  **不采部分**：基准域≠研究域读数不外推。**边界注记**：仅引用零接入；零新依赖
  零 SDK 零框架；研究面零改动。
  ——104 补注（append-only，2026-12-12 前台三波）：审计可复现工件锁定——
  github.com/Gjusev/laya-evals（**Apache-2.0**/1★——gh api 一手本日复核；描述
  逐字「LLM-as-judge and calibration auditing for System 1 decision models」）
  =2612.00235 审计论文的代码面伴生（1★ 小社区沿 81 口径不外推；工件身份随 104
  论文 standing 继承不独立设锚）。
  ——本批辨明（延伸索引109-110+104 补注 前台四波升格裁决，2026-12-12）：业主令
  前台续推；二波五篇列案的升格裁决落地=两升格（39712→109/12521→110）一维持
  （2612.01182 数据选择轴边缘维持列案）两域外维持（EEG/malware）；laya-evals
  审计工件随 104 补注（独立设锚拒绝=继承 standing）；预检=新短语「60 技法筛选/
  七模型三架构族/配对队列」家族 rc=1 起步（两 ID 已在二波批尾列案行=升格非首登
  如实注记）；guard 双跑六值恒定（backlog 非扫描面）；十词终验三新短语写入后
  仅自身命中。

## 前沿吸收（轮 127，2026-11-11；来源=reports/audits/2026-11-11-env-testpipeline-round.md §6b——两路前沿调研中 high 但 L 规模/存疑/触红线者，逐条含来源 URL）

> 实施前逐条过 7-gate（docs/data-intake-rubric.md）与许可证白名单（MIT/Apache/BSD）。

1. **哈希链账本 + 一次性 holdout 回执 + 门合取**（https://arxiv.org/abs/2611.06607；MIT 参考实现 github.com/henryzhangpku/autonomous-quant-researcher）——**触红线**：`runs/ledger.jsonl` 语义零改动、receipt 属 scripts/phase_*。
2. **动量倾斜归因预注册**（https://doi.org/10.1016/j.jfds.2026.100207；SSRN 7010050）——下一 phase 预注册，owner 研究决策。
3. **知识截止/结果感知新门**（https://www.ravenpack.com/blog/insights-and-limitations-in-stock-price-prediction-using-llms；arXiv:2401.03737）——需改 docs/data-intake-rubric.md，非运维轮可触碰面。
4. **purged-CV 第二实现一致性测试**（https://github.com/eslazarev/purged-cross-validation，MIT 64★）——**存疑**：PyPI 可安装性未验证；CPCV/PBO 仅诊断、不作主分割器。
5. **time-machine 时间桩 conftest**（https://adamj.eu/tech/2026/08/03/python-time-machine-o1-freezegun-on；MIT v3.6.0）——8 个 src 模块墙钟语义分批。
6. **pytest-randomly**（https://github.com/pytest-dev/pytest-randomly，MIT v5.1.0）——2430 用例随机序体检 + 豁免治理。
7. **pytest-xdist -n auto --dist loadfile + faulthandler_timeout=300**（https://docs.pytest.org/en/stable/explanation/flaky.html，MIT v3.8.0）——需 H6 位一致豁免组设计。
8. **抽取错误分类学人工审计**（https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6496861）——人工标注成本 L；审计集与 prompt 调整隔离。
9. **组合级 FDR 读数**（https://people.duke.edu/~charvey/Research/Published_Papers/P143_False_and_missed.pdf）——docs/RESULTS.md 报告层，不回溯改 α。
10. **DSR 试验计数通缩 + minTRL**（https://arxiv.org/html/2512.12924v1）——N 随 config 冻结，仅预注册附录。
11. **时序共形区间**（https://arxiv.org/html/2507.05470v1）——稳健性视角，不变更主检验。
12. **actionlint + zizmor 常驻静态校验**（https://github.com/rhysd/actionlint；https://github.com/zizmorcore/zizmor，均 MIT）——二进制未装未跑；如集成 doctor 需条件存在守卫，保守后置。
13. **act 本地 dry-run**（https://github.com/nektos/act，MIT）——解锁前预检工具，不入 repo 依赖。

### 2026-11-12 增补（轮 131-续，定夺框架条目 5；四条真增量候选——仅索引不装包，任何装包须业主点头；研究面若采纳照旧须预注册 + mission 指名）

> 四条与在册 #1-13、2026-11-12 backlog-candidates-register 五条（本文件 :38-57）、延伸索引④⑤⑥
> （:141-160）零重叠——本日实读复核；与 #11 时序共形区间不同族（变点检测≠区间估计）。
> 7-gate（docs/data-intake-rubric.md）与许可证白名单（MIT/Apache/BSD）照旧逐条过。

14. **uv lock --check（doctor 第 9 层候选，high）**——lockfile 与 pyproject 脱钩即报错，护 H6
    version-pinned（uv.lock）语义与 1308 限额续跑后环境一致性；uv 已是项目工具链**零新依赖零新许可证面**
    （来源锚：<https://docs.astral.sh/uv/reference/cli/>——前次调研 fox_fetch 全文核实
    --check/--locked/--frozen 语义，2026-11-12 fetch 复核页面可达；本地 `uv lock --help` 实测
    `--check`="Check if the lockfile is up-to-date"，`uv lock --check` 实跑 exit=0）。落点：
    `scripts/ops_local_refresh.py` `collect_layers()` :1263-1352——本日实读复核 L1-L8 八层，现无锁文件层。
15. **river PageHinkley 变点提示（medium）**——限审计/呈现面「给人看」的变点提示，**不入研究管线**；
    若将来触碰研究面（如 IC 序列变点）须预注册（github.com/online-ml/river，BSD-3-Clause——GitHub API
    已核实 6146★、2026-11-10 活跃）。红线注记：n=1 月度 p 记录**禁检测拟合**；min_instances 等
    量级参数须明示**不调参**。与 #11 时序共形区间不同族（变点检测≠区间估计）。
16. **duckdb 跨源 SQL 对账（medium）**——跨 parquet/CSV/JSON 源一次性 SQL 对账；使用形态限 `uvx`
    一次性 CLI——**不入 pyproject、不常驻进程**（github.com/duckdb/duckdb，MIT——已核实 43028★）。
17. **ty 类型检查（low）**——低 churn 模块试点**前须业主点头**；**不得入门禁**（gate 语义零改动）
    （github.com/astral-sh/ty，MIT——已核实）。

### 2026-11-13 增补（anchor-debt-cleanup 附带根治登记；一条中期候选——仅登记不迁移不装包，任何装包须业主点头）

18. **runbook `:N` 行号锚→标题锚迁移（medium）**——`docs/ops-local-refresh.md` 引用
    `scripts/monthly_review.py` 等的 `:N` 行号锚随代码顺移反复脱靶（根因=删行/加行顺移；
    同类漂移已连续多轮——轮 131-续四处括注刷新、轮 132 删 `PREDICTION_LINE_RE` 后 :978
    之后统一 −3、2026-11-13 本轮八行活锚实测刷新），中期候选=迁移为**标题/符号锚**
    （def 名/节标题/add_argument 旗标名）并配自动巡检：markdownlint MD051
    「Link fragments should be valid」（github.com/DavidAnson/markdownlint，MIT——
    2026-11-13 GitHub API 复核 spdx_id；Rules.md 规则名实测）与 remark-validate-links
    （github.com/remarkjs/remark-validate-links，MIT——同日 API 复核 spdx_id）。
    **仅登记不迁移不装包**；迁移施工须 mission 派单，任何装包须业主点头。

## 名词指认资料（Jev 指认规则；2026-11-12 轮 130-续入册，杜绝 JEPA 混读）

> 本区为名词指认参考，**非任务候选**——propose 引擎不解析本区（`backlog_open_candidates`
> 仅读「开放候选」节内 bullet，prop: 前缀标记扫描本区无命中；`scripts/monthly_review.py:697`
> 解析语义实读证实）。**Jev = TypeSafe 公司 AI System One 判别式决策模型**
> （discriminative decision model；2026-09-15 发布，RLCD 训练）；**与 LeCun 的
> JEPA（Joint-Embedding Predictive Architecture）无关**——两名词不得混读/互替。
> 裁决边界：协议级同构仅采两点（判别/生成分层、预测误差=改进信号），落点 docs+state
> （`docs/ops-local-refresh.md` 值班协议「判别层/生成层分层」小节 +
> `reports/audits/2026-11-12-iterate-round.md` Jev 章节）；「内部世界模型」叙事不采用
> （过度类比贴金）；**代码级 rejected**——无白名单轮子支撑（`docs/data-license-allowlist.md`
> grep 零命中）且接入 Jev API/typesafe-sdk 违 provider 红线（LLM pool =
> GLM/SiliconFlow/ModelScope ONLY，AGENTS.md）；代码级候选见同批
> backlog-candidates-register 条。
>
> **勘误（append-only，2026-11-12 复核）**：上方段内 `scripts/monthly_review.py:697`
> 行号过时——def `backlog_open_candidates` 行号实读 **:698**（2026-11-12 复核；
> :696-697 为空行）。
>
> **延伸阅读索引与同批指认（2026-11-12 append，仅索引不装条目）**：
> ① 阅读索引两清单（均 CC0-1.0，`docs/data-license-allowlist.md` ACCEPTED 表在册）：
> awesome-system-one（github.com/andyrewlee——System One 模型/agent/SDK/benchmark
> 总目）与 awesome-jev（github.com/KennethAshley——Jev 生态 410 条 19 类，评测类
> 含 Brier/ECE 校准条目）；**仅索引用途，不装任何条目、不引任何包**。
> ② Jeva null-aware 延伸研读：arXiv:2610.18773（Jeva: System One Models from
> First Principles，2026-10-13 提交，null-aware 为其四结构要求之首）；参考实现
> typesafe-sdk-python/js（官方仓，MIT）——**只读不引**（接入仍违 provider 红线）。
> ③ **Microsoft-Decision-1 实体指认**：微软决策评分模型（2026-10-09 官方 Command
> Line 博文发布，Qwen3.5-9B 后训练单遍判别决策模型）——与 JEPA 无关，同 Jev
> 指认规则防混读；其 Foundry API 接入与定价模式**不采**（provider 红线 +
> 无关本地运维）。
> ④ **lm-evaluation-harness 枚举打分先例**（github.com/EleutherAI/lm-evaluation-harness，
> MIT——2026-11-12 GitHub API 复核 spdx_id）：multiple_choice 任务类型=选择类任务
> 「枚举打分、零生成」的长期标准实践（logprobs/loglikelihood 打分路径），与
> bounded question 枚举协议同向（协议落点 docs/ops-local-refresh.md 值班协议
> 分层小节）。**限定注记（必录）**：logprobs/loglikelihood 路径在 GLM/
> SiliconFlow/ModelScope 三 provider 上**未验证、不可假定**；显式 {answer,p}
> 文本输出是多花 1-2 token 的稳妥等价物——Aionis 取文本输出路径，解析兜底不变。
> 仅索引不装条目不引包。
> ⑤ **RouteLLM 阈值校准边界**（github.com/lm-sys/RouteLLM，Apache-2.0——
> 2026-11-12 GitHub API 复核 spdx_id）：路由阈值校准需**代表性查询分布**——
> 外部印证 n=1 月度样本禁统计拟合的诚实边界，与本文件上方 2026-11-12 登记候选⑤
> （Jev 代码级候选）的诚实边界（:54-56：GLM 概率未校准、月度小样本对账仅记录性、
> 禁显著性声称）同向。仅索引不装条目不引包。
> ⑥ **「低置信选项反转重问」可选模式备忘**（来源=本索引① awesome-system-one
> 清单 FlexDM-LoRA 2.1 卡原文「re-reads low-confidence answers with options
> reversed」，2026-11-12 抓取复核）：对低置信 bounded 回答把选项取反后重问一次
> 作一致性校验——**待业主点头的可选模式，默认关闭**（重问=该子任务 token 翻倍，
> 且仍限月末单场会话内，不新增会话）；同清单 open-alternative-jev 卡载弱模型
> 选项序翻转敏感度警示（同题选项序翻转 72% vs 21%），故反转重问读数须按一致性
> 证据而非校准证据消费。未经业主点头不实施。

## Owner-gated（预注册级 GO 才可动；权威 spec 在 tasks/active/）

- **Strong-baseline ladder.** RES-01/02/03/10（momentum/FF5-cross-sectional/rank-label/LLM-eval）。
  FF5 另需数据准入（docs/data-intake-french-ff5.md）。
- **Economic-validity lens.** RES-04 next-open / RES-05 turnover-slippage / RES-06 liquidity-borrow /
  RES-07 delisting-capacity。
- **Zero-LLM ablation 扩展.** RES-09。
- **Gold set 后续阶段.** RES-08（stage 1 已冻结 e3-causal-gold-v1）。
- **P1-4 Track A 因子生成器.** 轮 59 裁决 DEFER 至 10 月末（单焦点纪律）。

## 已完成（自本清单销项，证据在 tasks/completed/ 或 state/current.md）

- ~~Horizon-robustness extension（h=10/h=42 已跑，B/C/D/E1 全 null 保持）~~（轮 ㉛ 审计发现已 DONE）。
- ~~SESOI/TOST + sequential gate~~ → AUD-07 + AUD-07B 完成（ADR-010 Amendment）。
- ~~Macro cumulative-preserve test [MEDIUM]~~ → ORCH-01 COMPLETE（8d19b28）。
- ~~LLM extractor evaluation 基建~~ → RD-04/05/06/07/08/11 + RES-10 rewrite 完成。
- ~~本地刷新通道/晚班 token 经济/GBK+NaN 修复~~ → 轮 89/96/97/98 运营化。
