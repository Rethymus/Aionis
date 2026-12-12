# PBT 批 P0——历史 Bug 全量翻坑登记册（草案，2026-12-10）

- **性质**：坑类登记册**草案**（业主令：「翻一遍历史上修过的所有 Bug，把每一个修过的坑都变成随机压力规则测试」；轮 181 PBT 批入队指令 64cff0bf58 的 P0 产物）。
- **方法**：只读挖掘。挖掘源四路全量不抽样：①`git log -i --grep="fix" main` 全量 **390** 条逐一归类（含 fix(web)/fix(ingest)/fix(security)/fix(ops)/fix(eval)/fix(ci)/fix(data)/fix(extraction)/fix(research)/fix(worker)/fix(forward) 等）；②`state/handoff.md`（3,074 行，web lane 轮 1–212 + iterate 轮 147–180）+ `state/current.md` 修复实录；③`reports/audits/`+`reports/design/` 历史事故节（2026-09-11 publish 事故、round-34 原始事故、2026-09-05 gh-pages 二次事故、2026-11-16 gh-pages 事故+ledger 幻钉、Mimosa 钩子拦截、super-agent gen2、A6 拆分设计书风险表）；④三份隐藏底线报告的 11 条被破项（`2026-12-10-hidden-invariants-{ops,research,governance}.md`，58 条不变量：37 已证/11 被破/10 表面）。
- **红线遵行**：零代码改动、唯一新文件=本草案、未启动 workflow、未调用 Mimosa、state/ 零写入、ledger 零触碰。
- **坑类分类法**（12 类）：**A 编码类 / B 序列化类 / C 契约类 / D 守卫接线类 / E 单例状态类 / F 幂等类 / G 数值稳定性类 / H 监控可见性类 / I 时序类 / J 治理锚类 / K 研究反泄漏类 / L UI 渲染类**。
- **每坑五元组**：坑 ID+现象 → 根因（机制层）→ 修复 commit/轮次 → 须恒成立的底线（前置条件/操作/保持性命题=PBT property 语句）→ 属性测试草案（生成策略/被测面/预期性质）。另标注钉状态：**【已钉】**=已有常规测试钉（注明套件）；**【半钉】**=钉了检测但缺口在协议/语义层；**【无钉】**=全无机械钉（PBT 优先）。
- **时点辨明（诚实边界）**：INV-05（fetcher exit-1）与 INV-19b（run_ts 原子 claim）的修复切片**已在工作副本 in-flight 但截至 HEAD 未提交**（`git status` 实测 M scripts/{7 fetcher,replay_blackbox}; 本登记册以 HEAD 态为准并注明 in-flight）。

---

## 〇、坑类分布总览

| 坑类 | 坑数 | 代表事故 | 无钉坑 |
|---|---|---|---|
| A 编码类 | 1 | 轮 97 GBK 一夜三型崩溃 | 0（已钉） |
| B 序列化类 | 2 | 09-11 NaN publish 事故 | 1 |
| C 契约类 | 6 | GLM 回复契约 exit 6 / GDELT ECON_MKT | 3 |
| D 守卫接线类 | 3 | SSRF 接线缺失×4+Mimosa 79 findings | 1 |
| E 单例状态类 | 4 | pass2 旗标 / monkeypatch 双指 27 处 | 4 |
| F 幂等类 | 6 | INV-19b 同秒毁档 / 13D checkpoint | 2 |
| G 数值稳定性类 | 6 | pandas>=3.0 NaN bug / 空 fold 静默丢 | 4 |
| H 监控可见性类 | 6 | theme_etfs 静默两月（INV-05） | 3 |
| I 时序类 | 5 | 轮 165 ledger 幻钉 / .nojekyll 二次事故 | 1 |
| J 治理锚类 | 6 | 42 锚 semantic 漂移 / round-34 循环哈希 | 5 |
| K 研究反泄漏类 | 6 | INV-03 sig 不含代码身份（HIGH） | 5 |
| L UI 渲染类 | 4 | React #418 嵌套锚 / as-typeof 坍缩 | 2 |
| **合计** | **55** | | **31** |

11 条被破项对号：INV-05→PBT-29、INV-19b→PBT-17、INV-03→PBT-46、INV-01→PBT-49、INV-04→PBT-47、INV-14→PBT-24、INV-17→PBT-26、G-01→PBT-40、G-02→PBT-41、G-06→PBT-35、G-07→PBT-42（另 INV-10→PBT-48 同族收录）。

**任务清单名↔仓内实录对齐辨明**：任务所列「轮 24 NaN 序列化/publish-site」在仓内实录为 **2026-09-11 publish 事故（轮 97=GBK 064a9d885e、轮 98=strict-JSON 双红 bb005d0bd1/f6df65e841）**；iterate 轮 24（2026-11-17）实为 y 源覆盖审计+replay 引擎轮，非 NaN 事故——以仓内 commit 链为准收录，两处均覆盖。

---

## 一、A 编码类

### PBT-01 【已钉→部分】非 ASCII 载荷遇现地 locale 裸 I/O 崩溃（轮 97 GBK 事故）
- **现象**：zh-CN Windows 上夜通道一夜三型崩溃（`UnicodeDecodeError: 'gbk' codec` 打在面板弯引号/emoji 处），GBK 输出污染下游、lane 自愈链中断。
- **根因**：裸 `open()`/`print()`/子进程管道回落平台 ANSI 现地编码（cp936）；导出链任意一层未显式钉编码，非 ASCII 字节在编码边界被现地解码。属「平台 locale 是隐式全局配置」类。
- **修复**：064a9d885e（force UTF-8 for the lane + export 链显式 encodings）+ b477b13b8a（轮 97 收官）；后续新建面沿先例显式 reconfigure：publish_site_local（17b9eaa289 轮 23）、replay_blackbox main（4fc926b910 轮 24）、ops_local_refresh 子进程 `encoding="utf-8", errors="replace"`；A6 拆分设计书把「GBK 复发」列为风险 R2（2026-12-09-export-monolith-split.md）。
- **底线**：前置：任意 Unicode 字符串载荷 s（含 CJK/弯引号/emoji/零宽字符）。操作：经导出链任意层 write→read 或子进程 pipe roundtrip。保持性命题：roundtrip(s) 字节恒等，且与平台 locale（LANG/LC_ALL/PYTHONIOENCODING 缺省值）无关；任何解码失败显式报错而非静默替换进入产物。
- **属性测试草案**：`hypothesis` 生成任意 text（`st.text()`，含 surrogate 剔除）；被测面=`scripts/export/common._stamp`+`ops_local_refresh` 子进程包装函数+`export_terminal_data` 写 JSON 路径；在 monkeypatch `sys.getdefaultencoding`/locale env 两态下断言 roundtrip 恒等+产物字节 UTF-8 可解码。现状：`tests/test_ops_local_refresh.py`/`test_monthly_review.py` 已含 GBK 字样钉（部分）；A6 拆分后新增导出器为最大回潮面。

---

## 二、B 序列化类

### PBT-02 【已钉】bare NaN/Infinity 入 JSON（09-11 publish 事故，轮 98 双红）
- **现象**：上游 NaN 未经清洗 `json.dump` 直出（Python 宽容默认），Turbopack 解析 invalid JSON，全站 publish 中断；ic_monthly 曾同病（33035c3a21）。
- **根因**：Python `json` 默认 `allow_nan=True` 产出非 RFC 8259 字节；「值域合法」与「序列化合法」无门。
- **修复**：bb005d0bd1（strict-JSON gate：`parse_constant` 拒 NaN/Infinity，lane 硬步）+ f6df65e841（轮 98）+ 33035c3a21（NaN→null sanitize）+ ceb9e4fc93（ThemeSignals.strength 诚实 null）；CI 后备通道同款扫描（refresh-terminal-data.yml）。
- **底线**：前置：任意面板 dict（值含 float('nan')/inf/缺字段/嵌套 null）。操作：导出+strict scan。保持性命题：产出字节集恒 RFC 8259 可解析；NaN 源必先显式 null 化且保留值不冒充新鲜（INV-04 语义联动）。
- **属性测试草案**：`st.floats(allow_nan=True)`+`st.recursive` 面板族；被测面=`ops_local_refresh.strict_json_scan`+各 exporter sanitize；断言 scan 对注入 NaN 恒 exit≠0、对合法值恒 exit 0（无假阳）。钉现状：`test_ops_local_refresh.py`+`test_data_snapshot_and_mintrl.py` 已钉 parse_constant——保留为回归钉，PBT 加值=值域爆炸扫遍 exporter 面。

### PBT-03 【已钉】as-typeof JSON 推断类型坍缩与 NaN% 静默渲染
- **现象**：TS 从 JSON 字面量推断类型：空数组坍缩 `never[]`（SmartMoney ac35c4d719、RedditPick 3c5aaf827e）、bull_ratio 坍缩；claim-browser 未守 `ci_lo!` 渲染 NaN%（2629160da5）；sentinel ticker 字符串污染展示（54abc43dc9）。
- **根因**：显示层类型=从「当日数据形状」归纳，空/退化样本日生成错误类型并固化；非空断言 `!` 把可空当必空。
- **修复**：dd64a50a99（显式 per-panel contract types）+上述三 fix+54abc43dc9；契约门 `test_web_terminal_data` 86 用例锁形状。
- **底线**：前置：任意符合显式 schema 的面板 JSON（含空数组/全 null/极端数值）。操作：类型检查+渲染守卫。保持性命题：显式类型不随样本日变化；可空字段渲染路径必经 null 双守卫（NaN% 不可达）。
- **属性测试草案**：生成器=JSON Schema 驱动的面板变体族（含 `[]`/`[null]`/NaN/超界值）；被测面=`web/src/data/aionis` contract 测试扩展（Node 侧跑纯函数守卫）；断言：任何 schema 合法输入不产生 `never[]` 收窄路径与未守卫 `!` 解引用。现状：形状门已钉（86 用例），null-守卫覆盖为 PBT 增量面。

---

## 三、C 契约类

### PBT-04 【已钉】LLM 回复契约脆断（answer 非 bool）
- **现象**：GLM 回 `{"answer":"false","p":0.5}` 致 exit 6 answer-not-bool（轮 24 T1 块 2016 检查点实测）。
- **根因**：契约解析只认 JSON 布尔；字符串布尔是模型高频形态，歧义容忍策略缺失。
- **修复**：beb32cd42a——精确小写 "true"/"false" 确定性强转+`answer_coerced_from_string` 逐回复审计标记（"False"/"yes" 仍拒不越权）。
- **底线**：前置：任意 `{answer, p}` 回复（answer∈bool/"true"/"false"/其他串，p∈[0,1] 外含）。操作：parse_blackbox_reply。保持性命题：合法域→布尔+coerced 标记（当且仅当来自字符串）；域外→format-miss 拒绝； coercing 恒可审计且幂等。
- **属性测试草案**：`st.one_of(st.booleans(), st.sampled_from(['true','false','True','yes','0','1']), st.text())`×`st.floats()`；被测面=`replay_blackbox.parse_blackbox_reply`。已钉：`test_replay_blackbox.py`（30 用例）含 coercion 回归钉——PBT 增值=域边界 fuzz（p 缺失/超界/类型漂移组合族）。

### PBT-05 【已钉】上游枚举/语义方向漂移
- **现象**：GDELT `ECON_MKT`（无效主题）静默零产出（50388b243d）；form4 merge disclosure 方向写反（1d7421f6d8）；DEF 14A 人名粘年龄头（ab64360840，8b615bb579 契约钉）。
- **根因**：上游受控词表/语义约定未在边界白名单化；解析器对未知值静默降级。
- **修复**：50388b243d、1d7421f6d8、ab64360840+9365c21c90（缓存再生成）。
- **底线**：前置：任意上游记录流（含未知枚举值/字段换位）。操作：parser。保持性命题：未知值→显式披露计数（不静默丢、不冒充已知类）；语义方向常量（narrowed/widened）单点定义。
- **属性测试草案**：生成器=真实 fixture×枚举变异算子（值替换/删字段/换序）；被测面=`news_sentiment_gdelt`/`form4` parser。已钉：`test_news_sentiment_gdelt.py` 27 用例、`test_def14a_person_names.py`。

### PBT-06 【已钉】空窗语义假阴/假阳（合法空窗 vs 采集失败不可分辨）
- **现象**：`stakes_13d_empty` 把「8 月宇宙零 13D=合法空窗」判 FAIL（3894655306 修：改 info+测试翻转 PASS 语义）；反侧 `earnings_8k_empty` 把真空窗当可放行（6caa567927 修：window-aware submissions refresh fail-closed，round 248）。
- **根因**：空窗判定与窗口定义（披露日历/会话日历）耦合缺失；判据把「结构零」与「采集零」混同。
- **修复**：3894655306（三缺陷批）+6caa567927+003906a3e5（freshness fix 后 re-replay）。
- **底线**：前置：任意窗口×披露日历。操作：empty-检查。保持性命题：合法空窗→info（非 fail）；真采集失败→exit≠0 fail-closed；两者从不互相冒充。
- **属性测试草案**：生成器=随机日历区间×合成披露流（密度 0/稀疏/饱和）；被测面=`eval/forward` readiness 判据。已钉：trigger/forward 套件；PBT 增值=密度连续谱扫边界。

### PBT-07 【已钉】传输/解析失败静默（+0/N 与 except:pass）
- **现象**：Tiingo/Alpaca 失败静默 +0/N（97191eed0a）；market.py Alpaca volume `except Exception: pass` 吞 provider 故障、extract.py LLM 失败零计数（4812592711）；DFF fetch 被 de-silence（8e89ea3038）；stakes_13d 对永久 4xx 重试浪费（616253e65e）。
- **根因**：异常吞噬宽于契约（bleeding except）+「无数据」与「失败」共用零值通道。
- **修复**：上四 fix+3d1c4f75af（narrowed except 面）。
- **底线**：前置：任意失败注入族（网络错/4xx/5xx/解析错）。操作：fetcher。保持性命题：一切失败进入披露面（counter/log/exit code）且语义分级（永久 4xx=fast fail 不重试；瞬态=bounded retry）；成功计数与失败计数守恒（sum=attempt 数）。
- **属性测试草案**：`st.sampled_from` 故障族×重试预算参数；被测面=`src/aionis/ingest/market.py`/`stakes_13d`/`extraction`。已钉：`test_providers_fail_closed.py`/`test_market.py` 12 用例部分钉；PBT 增值=计数守恒性质。

### PBT-08 【已钉】配置硬编码与环境参数错序
- **现象**：glm provider 硬编码 base_url 不读 settings（c853f667c9）；Alpaca backstop 实参顺序错，「401 是我们的不是 key 的」（dd995481f7）；endDate='today' 直传 HTTP 400（00a88827c4）。
- **根因**：环境面参数（URL/凭证序/日期语义）未走单点配置；日期语义字符串未归一。
- **修复**：上三 fix。
- **底线**：前置：任意 settings 组合×日期输入。操作：provider 构造/请求组装。保持性命题：请求参数全部来自注入配置（无字面量环境值）；日期恒 ISO 化；实参序由类型签名锁定。
- **属性测试草案**：settings 变异族（base_url/缺失/空白）+日期域采样；被测面=`extraction/providers.py`+`ingest` 请求组装。已钉：provider/settings 套件部分。

### PBT-09 【无钉】上游端点静默迁移（Global X WordPress→Vercel、东方财富 502、Sina 换源、ModelScope 退役）
- **现象**：theme_etfs dated-URL 探测连败 2 个月零告警（dc444ea99f 修：降序探测恢复 10/10）；CN 源 502 换 Sina+cache key v2（a4ff39e72f/c9e8f9fe41/3ba4251ab4）；modelscope 某型号上游退役（dc24ea7303）。
- **根因**：dated-URL 升序探测对「迁移+旧 URL 保留最新一帧」的站点天然盲；上游不受本项目契约约束。
- **修复**：上列 fix；但「上游任意静默变更」不可根除，只能压缩发现时延（联动 PBT-29）。
- **底线**：前置：模拟上游漂移族（迁移/缓存冻结/退役/字段换位）。操作：fetcher 探测。保持性命题：探测策略在漂移族上有限时延内自愈或显式失败（不静默陈旧）；降序探测对任意「最新帧在前/在后」布局均收敛。
- **属性测试草案**：fake transport 生成 URL 时序布局族（升/降/穿插/缺失月）；被测面=`theme_etfs` dated-URL 探测纯函数。**【无钉】**（网络面 hermetic 缺位）——PBT 首选落点。

---

## 四、D 守卫接线类

### PBT-10 【半钉】SSRF 双层守卫接线缺失（历史 4 处+Mimosa 79 findings 8 处）
- **现象**：health_check 三探针+universe_ext:68 出站请求无守卫（f736e4a37f 终裁闭环）；轮 25 批① 接线 9 处（ape/ark/theme/ff5/news_feed/nsg/reddit:470/aionis-data/universe 两点）；Mimosa scan-2026-11-16 判 8×SSRF ingest+1×客户端；ff5_residual round-56 off-policy 先例。
- **根因**：守卫按「每个调用点显式接线」而非「构造上不可绕过」；新调用点不自动继承。
- **修复**：轮 25 批①（`_url_guard.py` 新建：域名白名单+getaddrinfo 全记录+12 网段显式拒+fail-closed 空解析）+f736e4a37f+2ae237b782（79 findings 对平）。
- **底线**：前置：任意出站 URL（含 DNS rebinding/NAT64/mapped-IPv6/CGNAT 100.64/10/环回/私网）。操作：`assert_safe_url`。保持性命题：非白名单 host 或任一解析 IP∈拒绝网段→raise；空解析→raise（fail-closed）；孪生实现（aionis-data stdlib 版）与 canonical 双表 byte-equal。
- **属性测试草案**：`st.ip_addresses()` 全域×host 白名单 fuzz×DNS mock 返回族（多记录/空/混合）；被测面=`_url_guard.assert_safe_url`+孪生。已钉：`test_url_guard.py` 14 用例；**缺钉面=「新调用点必须接线」静态守卫**（INV-09 修复切片：grep `requests.(get|post)` 命中文件必命中守卫符号）——做成 `tests/test_property_net_call_sites_wired.py` 静态性质测试。

### PBT-11 【无钉】礼貌层 HostSpacingPolicy 进程级实例分裂
- **现象**：5 模块各持实例，同 host 互斥靠「当前无同 host 双实例」这一事实承重（INV-07 注记 A）；未来任两模块命中同 host 即 2s 间隔失守。
- **根因**：策略为实例级而非注册表级；共享单例是惯例非机制。
- **修复**：无（结构注记留档）；gdelt 两模块显式共享+reddit 复用 universe spacing 为局部先例。
- **底线**：前置：任意模块调用序列（含同 host 双模块交错）。操作：各 `_get`。保持性命题：同 host 相邻出站请求间隔≥min_interval（进程全局）；跨 host 不互相阻塞。
- **属性测试草案**：生成器=模块×host×时刻随机调度序列；被测面=HostSpacingPolicy 注册表化改造后的 `policy_get` 汇合点；时钟注入（fake clock）断言间隔性质。**【无钉】**——先做注册表收敛切片（S）再钉。

### PBT-12 【已钉】XML 实体扩展外封内开（XXE/billion-laughs）
- **现象**：expat 2.6.2（<2.7.2 OWASP DoS 区间）下 stock `ET.fromstring` 5×10 嵌套实体展开 10 万字符零报错。
- **根因**：Python 官方不承诺实体扩展防护，防护责任在调用方；C 加速 parser 无 `.parser` 钩子。
- **修复**：7f03011890/轮 25 批②（`_xml_guard.py` 手写 forbid_dtd：掩加速器取纯 Python parser+StartDoctypeDeclHandler 拒 DOCTYPE+ParseError 重绑零变化接线 form13f/form4/politician_trades）。Mimosa 钩子曾拦截测试内负控断言（前提证据改会话实跑留档——工具链交互坑另录）。
- **底线**：前置：任意 XML 字节（含 DOCTYPE/外部实体/嵌套实体/合法文档）。操作：三入口解析。保持性命题：DOCTYPE→`XmlDtdForbiddenError`；合法 XML 输出与裸 ET 逐字节一致；错误契约按入口各自降级/传播语义。
- **属性测试草案**：生成器=XML 语法定向变异（DOCTYPE 位置/实体名/嵌套深度）；被测面=`_xml_guard`+三入口。已钉：`test_xml_guard.py` 7 用例+加速器复原钉。

---

## 五、E 单例状态类

### PBT-13 【无钉】pass-2 全局旗标设置-复位闭环（休眠路径）
- **现象**：`_PASS2_SKIP_UNCHANGED` 由 cli.main 设置、finally 复位+`_HEAD_READER.close()`（INV-14 ops）；轮 28 引入 pass2 零变更跳过后成为夜通道两遍 export 依赖面。
- **根因**：模块级可变全局承载跨调用状态；任何新入口（import 复用/异常路径）可残留。
- **底线**：前置：任意入口调用序列（main 正常/异常/直接 import 后调用）。操作：执行任意导出函数。保持性命题：序列结束后全局态恒等初值；pass-2 为真时跳过语义与全量重导 59-sha 等价。
- **属性测试草案**：随机入口序列（含注入异常）→断言全局复位；同输入 pass2 on/off 双跑 59-sha 相等。被测面=`scripts/export/cli.py`。**【无钉】**。

### PBT-14 【无钉】eq.OUT import 时副作用重定向
- **现象**：`import export_quarto_data as eq; eq.OUT = WEB`（common.py 设计不变量 I3）；先 import 导出器后 import common 的入口会把面板写进 `archive/quarto-site/data` 且 strict 门对旧文件通过、panel_changes 假阴（INV-22 ops）。DAG 守卫钉模块边不钉 import 序。
- **底线**：前置：任意 import 序排列举。操作：调用 eq 导出器。保持性命题：`eq.OUT` 恒指向 WEB（或显式注入目标），写路径与 import 序无关。
- **属性测试草案**：`st.permutations(import 顺序)`；被测面=`export.common`+`export_quarto_data`；静态性质测试断言「facade/cli import 序 common-first」或改造为显式注入后断言无模块级可变默认。**【无钉】**（修复切片已在 INV-22 登记）。

### PBT-15 【无钉】字符串式 monkeypatch 盲区（补丁双指机制，27 处修复实录）
- **现象**：A6 拆分中 `monkeypatch.setattr(et, "WEB", …)` 形态不被 `et.X` grep 抓到——补丁打在门面、消费方已迁包模块→盲打（测试静默打在无人读的对象上）。步 4-8 累计修复 27 处；步 9/10 预警 grep 零命中=机制预检反向证明（round-30 §三.3）。
- **根因**：字符串形式 patch 的目标解析推迟到运行期，静态 grep 与 AST 工具双双失明；模块拆分改变对象同一性。
- **底线**：前置：任意测试文件×任意被 patch 符号。操作：执行测试。保持性命题：patch 目标对象与消费方读取对象恒同一（`is` 判等）；字符串 patch 无「打上即丢失」形态。
- **属性测试草案**：AST 扫描性质测试——遍历 tests/ 收集 `monkeypatch.setattr(<模块表达式>, "<名>", …)`，解析目标模块实为可变属性链+运行期抽验对象恒等（对门面/包模块双指补丁断言两路都在）；被测面=tests/ 全树+`export/` 包。**【无钉】**（现有 DAG 守卫只钉依赖边）。

### PBT-16 【已钉】同语义常量双源漂移（重复 `_GDELT_MIN_INTERVAL`）
- **现象**：news_sentiment_gdelt 残留 stale 副本间隔常量（d5e02b0366 清除）；aionis-data 孪生 SSRF 双表靠 byte-equal 钉同步（轮 25）。
- **根因**：同一常量两处定义无单源。
- **底线**：前置：任意常量表。操作：改任一副本。保持性命题：副本间恒等（或单源化）。
- **属性测试草案**：静态双源扫描+值相等断言。已钉：`test_url_guard.py` 双表 byte-equal 先例；推广面【半钉】。

---

## 六、F 幂等类

### PBT-17 【无钉（HEAD）→ in-flight】run_ts 同秒碰撞毁已答月档案（INV-19b）
- **现象**：两个 t1_advance 进程同 UTC 秒启动引擎→同 `runs/<ts>-t1/` 目录→后到者 `_write_jsonl_header` 整文件覆写销毁先到者月记录→该月从 cursor 消失被重答（LLM 原回复永久丢失，档案不可再生）。
- **根因**：`run_ts=now(UTC).strftime(秒级)` 无唯一性断言；header 写入为非原子整文件覆写。
- **修复**：工作副本 in-flight——`_claim_run_dir` mkdir() 原子抢占+碰撞者 uuid4 尾缀重试（保 `*-t1` 扫描兼容）；**HEAD 上未提交**。
- **底线**：前置：任意并发进程调度（两实例同秒/异秒启动，月份相同或相异）。操作：并发 run。保持性命题：已写月记录行集只增不减（append-only 档案）；每目录恰一 owner；单进程合法路径目录名逐字不变。
- **属性测试草案**：生成器=并发调度族（同秒双启/三启/碰撞后重试交织）；被测面=`replay_blackbox._claim_run_dir`+`_write_jsonl_header`；tmp 隔离+线程模拟并发。**【无钉】**（修复合入后本测试即防回潮钉）。

### PBT-18 【已钉】推进器 scan_progress 嵌套布局漏扫→已答月重答
- **现象**：初版只扫根层，引擎真实落点 `<advance_root>/runs/<ts>-t1/` 一层，`--status` 误数 0/120、下轮循环将重答已齐月浪费配额（轮 25 收尾实测发现）。
- **修复**：5004bb0755（`_advance_run_dirs` 双层扫描 runs/ 优先+根层兼容+回归钉）。
- **底线**：前置：任意目录布局（嵌套/根层/混合/header-only/损坏行）。操作：scan_progress。保持性命题：已齐月计数=两布局并集的真值；断点月=计划中首个无记录月（保序）；header-only 不计。
- **属性测试草案**：生成器=目录树布局族（随机深度/空目录/损坏 jsonl 行）；被测面=`t1_advance.scan_progress`。已钉：`test_t1_advance.py`（17 用例，含嵌套回归钉）。

### PBT-19 【已钉】checkpoint 族（中断不毁走查、不丢增量）
- **现象**：13D checkpoint save 遇 Windows 文件锁（WinError 5）杀死全走查（ba89153958 修：retry+direct-write fallback）；form4 增量丢多交易 accession（6ae06ea75b 修：schema 迁移+preserve）；per-issuer write-through（05ab7b1697）；GDELT per-chunk checkpoint 防 CI 超时零产出（34eacb2374）；form4 脚本尾一次写无中间检查点被 900s 帽静默杀死（92fbda0b33，另入 PBT-38）。
- **底线**：前置：任意中断点序列（每步后 kill）。操作：重启续跑。保持性命题：终态数据=无中断终态（无丢失无重复）；checkpoint 写入自身失败不毁主数据。
- **属性测试草案**：生成器=中断点随机位置族；被测面=form4_incremental/stakes_13d_daily_checkpoint/gdelt checkpoint。已钉：`test_form4_incremental.py` 11 用例、`test_stakes_13d_daily_checkpoint.py` 等。

### PBT-20 【半钉】ledger 原子性与「合法 append vs 钉冲突」
- **现象**：reddit collector 合法 +1 行触发 ledger 钉红（2d47db456a 从 refresh gate 摘除该钉、按协议重钉 0924ce2b/91bc7640 先例）；lane 弃行判据按签名不按作者——并发研究侧 reddit 行可被 `git restore` 一并弃掉（INV-11 边界注记）。
- **底线**：前置：任意 ledger 增行序列（display 签名内/外/撕裂行）。操作：lane tidy_ledger+钉校验。保持性命题：行数单调不缩（除显式弃行签名）；撕裂/异签名行→整批留脏不弃；合法 append 永不使 lane 失败（钉与 append 的耦合解耦协议化）。
- **属性测试草案**：生成器=行注入族（合法 reddit/news_feed/研究行/撕裂 JSON）；被测面=`ops_local_refresh.tidy_ledger`+`test_web_terminal_data` 钉。已钉：append-only 钉+86 用例形状门（半钉=弃行签名未来升格研究输入时政策未机械化）。

### PBT-21 【已钉】运行状态/参数静默不持久化
- **现象**：`--through` frame 无条件持久化修复——扩展曾被丢弃（6bb15c838a，round 245b）；first-run backup 字段未持久化（0f7bcc4eed）；ipo walk per-walk 计数未入 ledger（b9bbf4d456）。
- **底线**：前置：任意 CLI 会话参数。操作：执行+中断+重读。保持性命题：语义影响续跑的参数全部落盘且重读后行为一致。
- **属性测试草案**：参数随机组合→执行→模拟中断→重读断言状态等价。已钉：相应回归钉。

### PBT-22 【已钉】缓存/窗口边界污染
- **现象**：pre-fix 缓存 DEF 14A 脏行在装配时清洗（1604be0377）；IPO 价格缓存剪裁到 bounded walk 窗（9366fc54b4）；tracked JSON 在全部 fetch 驱动 exporter 间保留+VIX refresh（d0d43af60b）；display fetch 跨 run 收敛（budget exit+cache freshness，d7e34a964e）；form_ipo fresh-checkout skip 钉（ef904ae6d4）。
- **底线**：前置：任意缓存新鲜度组合（陈旧/缺/半新）。操作：export。保持性命题：缺缓存=诚实 skip+retain（不 clobber 活面板）；缓存命中不越过 freshness 守卫。
- **属性测试草案**：缓存时间轴随机族→断言 skip/refresh 判定与 as_of 单调。已钉：`test_form_ipo.py`/`test_export_terminal_data.py`。

---

## 七、G 数值稳定性类

### PBT-23 【已钉】pandas/numpy 版本语义漂移
- **现象**：pandas>=3.0 下 `peer_momentum ex-self mean` 按 size 而非 count 聚合 NaN（05264c69b8）；pandas4 concat-sort 行为变化（52a8d0982d）；CSI300 NaT 处理+快照日期 cap（3caa3ad907）；CN 面板构建族 bug（715c91bc58）；pandas 2→3 `stack()` 语义跨跃是 INV-04 位差根源之一。
- **底线**：前置：钉定版本集内任意版本×任意面板形状（含全 NaN 组/单行组）。操作：特征计算。保持性命题：关键聚合语义（count/size、排序、NaT 归约）跨版本结果恒等（或在断言容差内）；全 NaN 组产出显式值而非污染下游。
- **属性测试草案**：面板形状族（groups 含 0/1/全 NaN 行）×版本参数化（uv 钉定矩阵）；被测面=`features/peer_momentum`+`selection_panel`。已钉：`test_peer_momentum.py`/`test_panel_alignment.py`（同机）；跨版本对拍为 PBT 增量。

### PBT-24 【无钉】空 fold 静默丢弃→覆盖完整性无断言（INV-14 research，EXP-4c：172/480 行零报错蒸发）
- **现象**：`cv.py:158-159` 空训练/测试 fold `continue`；下游再跳空 fold+dropna 把未覆盖行静默逐出 OOS 面板；现实参数（embargo=21, n_splits=4）下全闭合（EXP-4b 480/480），参数/数据形态一变即触发月度子集化不报警。
- **底线**：前置：任意面板（groups 数/sessions 长度/embargo/n_splits 任意组合，含极端 embargo=全程宽）。操作：`purged_group_kfold_splits`。保持性命题：`union(test_idx)==all rows` 或显式 raise；返回 fold 数=n_splits 或报错。
- **属性测试草案**：`st.integers` 面板尺寸族（4 groups×120 sessions 已知反例锚定）×embargo∈[0, 全宽]×n_splits∈[2,10]；被测面=`eval/cv.py`。**【无钉】**——修复 F4（覆盖断言）+PBT 同片落地。

### PBT-25 【无钉】embargo「21 sessions」实为固定 30 天 Timedelta 近似（INV-13，EXP-2：44 探点 9 处有效 embargo<21 sessions）
- **现象**：`two_arm.py:71-72` 把首 21 sessions 的日历跨度当常数宽施加每 fold；真实跨度 29–33 天随季度漂移。
- **底线**：前置：任意 NYSE 日历区间。操作：embargo 计算。保持性命题：有效 embargo≥21 sessions（真实 session 计数），或按局部 session 计数精确实现。
- **属性测试草案**：`pandas-market-calendars` 随机季度区间族→断言 embargo_td≥局部 21 sessions 真实跨度。被测面=`two_arm.embargo_td`。**【无钉】**（量化无害但口径偏差应一句话成文或换整数 horizon）。

### PBT-26 【无钉】pit_align 同日 filed tie-break=底层行序「最后者胜」（INV-17，EXP-5 翻值：同日双 fact 111/999 随行序翻转）
- **现象**：`fundamentals.py:199` `drop_duplicates(keep="last")` 胜者=EDGAR fetch 顺序，与 form 类型/修正优先级无关；语义规则无处成文。
- **底线**：前置：同 (ticker,metric,filed) 多条 fact 任意行序排列。操作：pit_align。保持性命题：输出值与输入行序无关（由成文 tie-break 规则决定，如 prefer 更晚 end/10-K>A>10-K）。
- **属性测试草案**：`st.permutations(fact 行序)`×双值族；被测面=`fundamentals.pit_align`。**【无钉】**——修复 F5（成文+确定性规则）先行，PBT 钉置换不变性。

### PBT-27 【已钉】学习器/API 约束族（行数帽、group 排序、并发崩溃）
- **现象**：LightGBM 10000-rows/query 帽撞月末全截面采样（1376c75898 修：月终采样）；ranking contract 单行月（5e2ce6d815）；Track Adaptive n_jobs=4→2 崩溃→2→1（fdd9398e8f/22f6f65871，H6 n_jobs=1 锚）；`get_group_sizes` lambdarank 路径 sorted 检查（ranking_contract.py:117-119）。
- **底线**：前置：任意面板尺寸/group 形状/n_jobs。操作：learner 调用。保持性命题：调用参数恒在 API 约束内（采样帽、sorted group、n_jobs=1）；违反即显式 raise 不静默退化。
- **属性测试草案**：尺寸边界族（帽±1）×group 排序扰动；被测面=`eval/learner.py`+`ranking_contract`。已钉：`test_learner_rank_objective.py`/`test_ranking_contract.py`。

### PBT-28 【已钉】数值边界与显示格式
- **现象**：haircut underflow/VIX sha/cutoff（f1753576e5）；DSR grid+guarded deflated_sharpe+SPA/MCS floor（c6384e0fa9）；mount② net-cost turnover 模型纠错+反退化测试（58814ff756）；坐标轴 raw float `67.740000C` 垃圾 tick（6e4fafd44b）；A2a per-year slice cap bug（edc1add7f7）。
- **底线**：前置：任意参数极值（0/负/NaN/帽边界）。操作：指标计算/格式化。保持性命题：守卫函数对非良域 raise 或 NaN-safe；格式化输出恒为合法显示串。
- **属性测试草案**：`st.floats` 极值族×formatter 不变式（无科学计数泄漏/单位换算恒等）。已钉：`test_deflated_sharpe.py`/`test_strategy_returns.py`/`test_net_cost.py`/`test_peer_momentum.py`；formatter 面【无钉】并入 L 类清单。

---

## 八、H 监控可见性类

### PBT-29 【无钉（HEAD）→ in-flight】步骤 OK≠数据 OK：exit-0 监控盲区（INV-05，theme_etfs 静默两月实证）
- **现象**：7 家 fetcher（theme_etfs/cot/ark/ape_wisdom/market_prices/stakes13g/form13f[_dir]）total failure 照样 exit 0→lane `persistent_soft_fails` 只数非零退出→data_health 静默记录旧 as_of→doctor L7 只比站点滞后→全链绿两月（2026-10-13/14 Global X 迁移至 12-10 人工发现）。`days_since` 仅 3 源、无机器警报消费者。
- **根因**：退出码语义未编码数据级失败；监控链四层（步骤/lane/面板/站点）各自盲区乘积。
- **修复**：根因 dc444ea99f（dated-URL 降序探测）；监控完备性切片①（各家 total-failure→exit 1）**工作副本 in-flight 未提交**；切片②（lane as_of 距今天数阈值扫描）未落地。
- **底线**：前置：任意故障注入族（全源失败/部分失败/上游迁移/缓存冻结）。操作：fetcher→lane→doctor 全链。保持性命题：数据级失败必使至少一层机器信号非绿（fetcher exit≠0 ∨ lane soft-fail ∨ as_of 阈值报警）；部分失败保持 exit 0 但计数披露。
- **属性测试草案**：生成器=成功率谱系（0%~100%）×失败模式族；被测面=7 fetcher main 返回值+`ops_local_refresh` soft-fail 扫描+as_of 阈值步（切片②落地后）；断言「全败必红、部分败必披露、全成必绿」三分性。**【无钉】**——P2 首批。

### PBT-30 【半钉】as_of 提取分支覆盖缺钉（INV-06）
- **现象**：`_dh_as_of` 60+ 键手工 if 表；新面板进 manifest 忘写分支→as_of=null 静默→陈旧度天然不可见（落回 PBT-29 缺口）。三表同步钉有（manifest↔barrel↔EXPECTED_PANELS），as_of null 无钉。
- **底线**：前置：manifest∩daily/cadence 类面板全集。操作：data_health 导出。保持性命题：daily 类面板 as_of≠null；null 仅限 frozen 类设计态。
- **属性测试草案**：manifest 驱动生成（新增面板变异）→契约断言。被测面=`panels_health._dh_as_of`。半钉：`test_data_health_coverage_contract.py` 9 用例（三表同步）+扩展一条 null-禁令即闭合。

### PBT-31 【已钉】镜像/证据链漂移穿绿 CI 与乱序级联
- **现象**：轮 182 evidence_matrix 镜像漏提交穿绿 CI（311d604e0c 补 panel mirror drift contract）；CI 数据刷新后证据链过期漂移告警（3b0be5e29d/8d285eb418 sha 重钉）；合法编辑 rubric 致 dossier sha 漂移，初按单跑致下游 3 红（out-of-order 反例，e691d79d9e round-134续4——`evidence_refresh --check` 单一入口五步有序级联）；registry filename 归一化缺陷使 what-changed 注册表自轮 213 空转（b4cd138a0b）、skipped exporters 不进注册表（db9dc74cb4）。
- **底线**：前置：任意面板/工件内容变更+任意重导顺序。操作：导出链。保持性命题：变更后镜像契约恒红直至同步；乱序重导被 `--check` 拦（有序级联单入口）；一切变更（含 skip）必入 changes 注册表。
- **属性测试草案**：变更×顺序随机族→断言漂移可检性与注册表完备性。已钉：`test_evidence_matrix_panel_contract.py`/`test_evidence_refresh.py` 4 用例/registry 钉。

### PBT-32 【无钉】指纹协议 as_of 挥发族假 diff 与 pop 集双写漂移（INV-13 ops）
- **现象**：round-30 wave-2 跨 UTC 日界 4/59 面板假 diff（57/59）；协议精化三条入档（as_of 派生族分层/基线与对拍间不得落 commit/UTC 日界陷阱）；`_committed_fingerprint`/`_panel_fingerprint` 豁免集 {snapshot_ts} 双写两函数无一致性钉（grep tests 零命中）——「加字段进 pop 集」若单边修改，真变更可被静默豁免。
- **底线**：前置：任意面板 dict（含/缺 snapshot_ts/as_of/generated_at 类新挥发字段×UTC 日界两侧）。操作：双指纹函数。保持性命题：同构造样本两函数 sha 恒等；豁免集变更必双写（单边改动可检）；派生族字段位移=预期效应非等价违例。
- **属性测试草案**：面板字段族×时钟两侧采样（fixed UTC 时刻注入）；被测面=`export/gitio._committed_fingerprint`/`_panel_fingerprint`。**【无钉】**——一条「两函数同样本同 sha」钉+PBT 字段变异即闭合。

### PBT-33 【已钉】SKIP-and-retain 退化保留族（fail-open 的正确形态）
- **现象**：无 gitignored 价格缓存的本机跑曾清空 7 面板（60ee8b02dc 修：5 exporter 退化输出 retain 守卫+5 hermetic 回归测试，「同条件复跑全保留」实证）；fresh CI checkout 缺 walk cache 诚实 skip（e76e2249af/c6f5f94374/ef904ae6d4）；macro_drivers partial ALFRED cache skip-and-retain（8e89ea3038）；stale-panel 重建契约（7cf5167dd4/cfb92404ce——complete-but-date-stale 面板不再复用）。
- **底线**：前置：任意退化输入组合（空/缺缓存/陈旧达标）。操作：exporter。保持性命题：退化输出永不覆写已提交面板（SKIP-and-retain）；保留值带旧 snapshot_ts 不冒充新鲜；真新数据照常覆写。
- **属性测试草案**：输入健康度谱系族×exporter 笛卡尔积→断言 retain/refresh 二分完备。已钉：5 exporter 回归+`test_export_terminal_data.py`。

### PBT-34 【已钉】注册表/披露面完备性
- **现象**：随轮 213 起注册表文件名归一化失效致 what-changed 空转（b4cd138a0b）；reflection-4 skipped exporters 不入注册表（db9dc74cb4）；executives 方法论硬编码 5-issuer→动态披露（7791c62710）；ipo walk ledger 披露（b9bbf4d456）。
- **底线**：前置：任意导出器集合（含 skip 态）。操作：changes 注册表生成。保持性命题：注册表条目集=实际变更集（无空转、无漏录）。
- **属性测试草案**：变更集合族→注册表对账。已钉：相应回归钉。

---

## 九、I 时序类

### PBT-35 【半钉】live 门=工作副本求值：幻钉事故链（轮 165，G-06/G-09）
- **现象**：2026-11-16 re-pin（42bd3d5a）覆盖**并行会话未提交工作副本行**（reddit_sentiment ts 10:42:10Z，该行写入会话从未落库随后消失）→钉爆红→11-17 三重定性后钉回已提交真相 ec6d2892（c7925543bf+tests 注记 :1547-1559 全文在案）。钉 fail-open（`if not ledger.exists(): return`）+「the gitignored ledger」文档腐烂（实为 tracked）+LF 归一隐藏纯换行重写+weekly spot_check 无状态查不出行数缩。
- **根因**：live 门对工作副本求值而「跑门时工作副本==HEAD」无机制；钉更新与 append 无同 commit 协议。
- **底线**：前置：任意并行写入场景（A 会话改工作副本、B 会话跑门/重钉）。操作：live 门求值。保持性命题：工作副本≠HEAD 的文件上跑门→显式拒绝/dirty 标记，绝不产出可被重钉的「幻真相」；ledger 缺失（tracked 但不在盘）→硬红非静默过。
- **属性测试草案**：生成器=两会话交织操作族（append/stash/checkout/re-pin 时序）；被测面=`test_web_terminal_data` 钉前置守卫（G-06(α) 切片：`git diff --numstat -- runs/ledger.jsonl` 空断言）+缺失→红分支。半钉：钉本体在（86 用例），协议守卫无钉。

### PBT-36 【半钉】发布链竞态与覆盖事故族
- **现象**：gh-pages `.nojekyll` 被 force-push clobber 两次（387439e287→bb3934327d→d04256ed44 加 public/ 兜底）；2026-11-16 Pages API 404→凭证重建+112 提交重推+本地发布链贯通（轮 23 业主实录）；`GITHUB_TOKEN` push 不触发 on:push→deploy-pages 需 dispatch（2e6d3737c9）；rebase side-swap 丢 round-85 新面板（f95151e7dc，ff3c0ecc72 改先 rebase 再 commit）；publish_site_local 竞态门 ls-remote tip≠HEAD→rc=2 绝不 force（17b9eaa289）。
- **底线**：前置：任意远端 tip/本地 HEAD 交织。操作：发布链。保持性命题：竞态即拒发（绝不 force 覆盖未知 tip）；发布产物恒含 `.nojekyll`；数据 commit 后部署链必触发（无静默断链）。
- **属性测试草案**：tip 状态族（相同/领先/落后/缺失/不可达）×runner mock；被测面=`publish_site_local` 竞态门+workflows YAML 静态断言。已钉：`test_publish_site_local.py` 10 用例+`test_ops_freeze_deploy.py`（半钉=workflow 触发链语义）。

### PBT-37 【已钉】时钟/日历/平台依赖族
- **现象**：CI UTC 时钟钉 in-window hook 测试（5f7b839285）；跨午夜运行准入第二 lane（2ce4585c96 修：lane liveness date-independent）；pre-18:00 catch-up 不得抑制晚 lane（8b4a28e199）；hook 仅 18:00-24:00+同晚重启惯性（6559fbe78b）；IS_WINDOWS 分支 CI 走错（01add90297）；fake rows 相对日期 time-bomb 类防御（c57e38a4c8）；三晚 self-lock=陈旧测试期望非 lane 故障（92b088cbf4 drift-immune pins）；pnpm 9/10 workspace 语义错诊「cwd illusion」（ba15ac106d）；hermetic 六连败根因清扫（c014c7e96e）。
- **底线**：前置：时钟平移/时区/平台（Windows/Linux）/周末日历变奏。操作：lane 判定函数。保持性命题：lane 状态判定与真实日期解耦（注入时钟）；期望值随日历自导出非硬编码；平台分支显式钉定。
- **属性测试草案**：`st.datetimes` 全域×fake clock 注入×平台 flag；被测面=`ops_evening_hook`/`ops_local_refresh.guard_decision`/契约钉生成器。已钉：各 fix 均带测试（`test_ops_local_refresh.py` 43 用例族）。

### PBT-38 【已钉】超时帽静默杀死
- **现象**：13D 日更抓取 18.5min 实测被 900s 帽静默杀死、脚本尾一次写无中间检查点→smart_money 陈旧两轮（92fbda0b33 修：cap 15→40min+披露）；Form4 20min 步帽（66a3d3c8b4）。
- **底线**：前置：任意步骤时长分布。操作：lane 步骤执行。保持性命题：被帽杀步骤必留痕（partial checkpoint+非零退出或显式 disclosure），产物不静默缺帧。
- **属性测试草案**：时长边界族×checkpoint 位置；被测面=STEPS 编排。已钉：`test_ops_local_refresh.py` 部分。

### PBT-39 【已钉】并行会话/分阶段事故
- **现象**：option B「shell lift 与 Overview render 从未 staged」（cadd5122a1，并行 lane 状态事故）；display B1 三步拆分（d4bc5d588e）；夜通道提交白名单双路径（d0d43af60b）。
- **底线**：前置：多 lane 交织提交序列。操作：staging/commit。保持性命题：每 lane 产物完整入提交（无「改了没 add」态），原子批可对账。
- **属性测试草案**：状态机模型（lane×file 事件序列）→不变式=已改 tracked 必被后续原子批覆盖或显式披露。已钉：流程纪律+numstat 自证文化（机制层归 PBT-40）。

---

## 十、J 治理锚类

### PBT-40 【无钉】state 回改零容忍零机制（G-01/G-08）
- **现象**：pre-commit 仅 ruff+precommit_guard，无任何工具验证 state/ numstat；「历史记录锚豁免+勘误展开」两类已裁定例外把绝对零回改破成「零语义回改+两豁免」三分类，但分类从未成文零机制；handoff 散文行原位改写全门禁绿不可检。
- **底线**：前置：任意对 state/*.md 的 staged diff。操作：pre-commit。保持性命题：删行数=0 或改仅限白名单形状（纯数字重钉/引用式标记），否则红。
- **属性测试草案**：生成器=对合成 state 文件的 Edit 变异族（原位改写/删除/中插/EOF 追加/数字重钉）；被测面=pre-commit 第三 hook（G-01 修复切片）的性质测试；**机制落地前**先落「numstat 断言函数」纯函数版属性测试。**【无钉】**。

### PBT-41 【已钉（L1/L2 段）】重钉语义保持失效（G-02 三反例+42 锚 semantic 漂移+57 锚位移重钉）
- **现象**：hint 验证=窗口内子串存在性——散文影子（:1 提及 `run_propose` 的注释让死锚判 hit）/跨行 span 颠倒双双 hit/窗口内同词面多出现重钉无差别，三轮反例全 `hit`（G-02 可执行复现）；轮 172（iterate 28）：月评 +28 行插入致 runbook 57 锚位移，提速后 42 锚 hit→semantic 实为 guard 按设计正确报红→ANCHOR_RE 驱动仅动数字重钉+28（33c1e875e6 scope-key 修复 short-form 装饰性失效先例、7e3a6bbc7b dead-anchor-hunt、ce52d11d06 runbook 勘误批、6fd4ebebf6 knowledge shelf 重钉同族）。
- **根因**：V(anchor)=界内∧hints⊆window 是语义保持 S 的必要非充分条件；子串匹配对注释/字符串/docstring 无区分力。
- **底线**：前置：任意目标文件变换族（移动实体/插散文/同词面多次出现/span 换位/纯数字行号变化）。操作：verify_anchor。保持性命题：变换后锚仍指同一逻辑实体 ⇔ 判 hit；词面多出现→semantic 待人审（非 hit）；纯数字重钉不改变判定。
- **属性测试草案**：生成器=源文件变异算子族（insert/move/swap/shadow-prose）×锚参数族；被测面=`anchor_guard.verify_anchor`（真实 SEMANTIC_SCOPE 对上）。**已钉（2026-12-11 G-02 语义强化批，设计稿 reports/design/2026-12-11-guard-semantics-hardening.md，时序 A 勘误先行）**：v3 判定内核（L1 词边界唯一性+L2 tokenize/AST 分类+单调绑定）落地后——`test_anchor_guard.py` 15 用例（11 既有钉逐条保绿+P5 影子/STRING 对照臂+P6 换位+P7 唯一性降级+P8 全判据重钉保持，三反例先红后绿实证）；`test_property_anchor_semantics.py` P1-P4 窄命题原样保绿+P5-P8 属性形态对齐。残差（标识符形 hint 的 string 影子/docstring 提及/跨行词面分裂/G-03-6 同形状重写）指向 L3 挂起项——业主明示才启动，不为迁而迁。

### PBT-42 【半钉】白名单位置豁免积垢与后门（G-07）
- **现象**：豁免键=path:line 位置键：该行号未来落下的任何新违例静默豁免；market.py×4+extract.py:84 五条「临时」豁免在修复落地后未清偿成休眠雷；唯一守卫 `test_repo_whitelist_anchors_exist` 只钉文件存在。
- **底线**：前置：任意白名单条目×现场行内容漂移。操作：comment_hygiene_guard。保持性命题：条目现场行不含 expected_snippet→红（强制重验/清偿）；豁免函数与行语义绑定非位置绑定。
- **属性测试草案**：生成器=条目行漂移族（上移/下移/内容替换）；被测面=守卫+白名单测试扩展（snippet 断言）。半钉。

### PBT-43 【无钉】双宪法字节恒等与文件模式（G-11+ae83fe3dce）
- **现象**：CLAUDE.md≡AGENTS.md 字节恒等零校验（git hash-object 同为 ceec0f9273e3）；AGENTS.md 曾以 symlink mode 入库（ae83fe3dce 修）。
- **底线**：前置：任意对两文件的修改。操作：pre-commit。保持性命题：两 blob 恒等且均为 regular file。
- **属性测试草案**：静态性质测试（hash-object 相等+mode 断言），一行级。**【无钉】**。

### PBT-44 【无钉（成文缺）】写入几何与坐标耦合（G-10/G-12/G-13）
- **现象**：KNOWN_BAD 钉 handoff:2922/:2936 坐标⇒「handoff 上方零插入」约束隐含在测试夹具；current.md 顶部 prepend vs handoff EOF append vs blockers 重写豁免——四件套相反写入几何从未成文；「轮 N」双系列（web lane vs ops lane）跨 lane 引用歧义（轮 21/22 报告勘误批 9e70d7596c 付过勘误成本）。
- **底线**：前置：任意 state 写入操作。操作：写路径断言。保持性命题：handoff 行数≤KNOWN_BAD 坐标冻结；current 仅顶部插入；lessons 仅 EOF 追加；轮号引用带 lane/日期语境。
- **属性测试草案**：静态守卫——「scripts/ 对 state/ 的写路径恰={monthly_review.append_lessons}」（G-04 修复切片）+写入几何头注存在性检查。半钉（KNOWN_BAD 钉兜底检测；成文与静态守卫无）。

### PBT-45 【已钉】指纹循环依赖（round-34 原始事故）
- **现象**：dossier 面板嵌 shelf 文件 content sha、shelf 嵌 dossier sha——互哈希无不动点（真循环，ks_sources.py docstring 在案）；a3ef43478c 抽叶 ks_sources 破环；A6 拆分把「循环复活」列为风险 R1 并以 `test_export_package_dag` 9 测试钉死 DAG（Kahn 无环/相对 import 禁令/门面零顶层 def/双向突变验证）。
- **底线**：前置：任意模块依赖图。操作：DAG 守卫。保持性命题：依赖图无环（含 lazy import 边白名单外零环）。
- **属性测试草案**：随机依赖图生成→拓扑判定（性质本身已由 DAG 测试承载，PBT 增值=对新增模块自动纳入扫描面）。已钉：`test_export_package_dag.py` 9 用例。

---

## 十一、K 研究反泄漏类

### PBT-46 【无钉（设计先行 a91113187e）】config_sig 不含代码身份→同 sig 静默覆写 artifacts（INV-03 research，HIGH）
- **现象**：`runs/results/<sig>/` 原地覆写（mkdir exist_ok+全量重写）；sig=sha256(config) 不含 git 树/代码；改 rank_ic 一行后 NO_LEDGER 重跑→同 sig 静默覆写冻结 artifacts，ledger 数字与盘上不一致零报错；B 的 FROZEN 硬码守卫只比 sig 对代码漂移无效，C/D/E1 连守卫都没有。
- **修复态**：record-once 机制设计书（a91113187e，E3 模式下放四层防线：sig 代码身份/覆写守卫四分支/零静默覆写/API 层 ledger 锚定，12 hermetic 测试矩阵+切片 S1-S6）**已落盘待施工**。
- **底线**：前置：两次运行同 sig，其间任意 `src/aionis`/`scripts` 代码变更（数据/uv.lock/钉定库版本不变）。操作：重跑。保持性命题：代码变更⇒新 sig 新行新目录；同 sig 同代码重跑位一致且覆写被拒（fail-closed）；dirty tree 下 artifacts-only 模式拒绝写。
- **属性测试草案**：生成器=代码树微变异族（AST 级单 token 变更）×config 冻结态；被测面=`phase_*_run.build_config`+`reporting/results.py` 覆写守卫；断言「sig 对代码敏感、覆写路径不存在」。**【无钉】**——设计书测试矩阵落地后的性质化扩展。

### PBT-47 【无钉（设计先行）】版本指纹不完整×uv.lock 按 python minor 多解（INV-04，MED-HIGH）
- **现象**：numpy 2.2.6/2.4.6/2.5.1、pandas 2.3.3/3.0.5 按 marker 多解；config versions 只钉 lightgbm/purgedcv/arch 三库（pre-reg 明文如此）；换 minor 不改 uv.lock 字节⇒sig 不变⇒同 sig 两个数值环境（经 PBT-46 路径静默固化）。
- **底线**：前置：python minor∈{3.10,3.11,3.12}×依赖解析。操作：build_config。保持性命题：环境指纹（python_version+numpy/pandas/scipy/statsmodels）入 config；不同解析环境⇒不同 sig（或显式等价断言）。
- **属性测试草案**：marker 矩阵枚举（python minor×平台 marker）→断言指纹互异。被测面=`_versions()` 扩充（F3 切片）。**【无钉】**。

### PBT-48 【无钉（边界未成文）】H6 跨机位一致=未验证假设（INV-10，MED）
- **现象**：FROZEN_PARAMS 无 `deterministic=True`/force_row_wise；直方图浮点归约 SIMD 顺序随 CPU/wheel 可变；跨机位一致从未验证却被当无条件承诺；E3 `h6_deterministic=True` 为声明式硬码（forward_score_runner.py:103，INV-11）。
- **底线**：前置：同机同 wheel 双跑（含 PYTHONHASHSEED 变奏）。操作：全量重跑。保持性命题：进程内双跑 IC+raw scores 位一致（EXP-1 已证 hashseed 无关）；跨机=文档化边界（非静默承诺）。
- **属性测试草案**：双跑位一致性质测试已有雏形（`test_determinism.py`）；PBT 增值=hashseed/fold 顺序/输入行序扰动下断言不变。半钉：同机面已钉；跨机边界成文无。

### PBT-49 【无钉（设计先行）】orchestrator API 层 commit-before-result 无校验（INV-01 半破，MED）
- **现象**：`run_confirmatory` 的 sig/ledger_path 为注入参数，函数体不读 ledger 不校验 sig==sha256(config)；`ledger_path=None` 全量算完照常 save_run（REPL/notebook 可构造）；`reporting/reproducibility.py:18` 自认 caller 责任；E3 `forward_ledger.py:248-273` 已有机制模板（字节不同即 raise 拒覆写）。
- **底线**：前置：任意调用序（commit 前/后/缺失/伪 sig）。操作：run_confirmatory。保持性命题：无匹配且更早的 config_committed 行→计算前 raise；sig≠sha256(config)→raise。
- **属性测试草案**：调用序族（先算后 commit/不 commit/错 sig）→断言 fail-closed。被测面=`eval/phase_c/d/e1.py` 入口。**【无钉】**——F1 切片（E3 式 guard）落地后性质化。

### PBT-50 【半钉】PIT/成员/日历契约族
- **现象**：VIXCLS no-revision 契约（b8270049a1）；true PIT fundamentals filed 对齐+runtime config sha 绑定（3e7c096aa6）；CSI300 半开 [opt_in,opt_out) 成员（f498ff4e97）；vintage probe 陈旧硬编码 fallback 假漂移（e6ec5e389c，round 122 REPAIR_PROBE）；ALFRED DFF 分片 vintage+datetime dtype（ddbb47d790）；membership (date,ticker) 唯一性仅 build 时去重、use 时 `mask_panel_to_pit` inner join 遇重复键复制面板行且双臂同胀穿过布局断言（INV-18，EXP-6）；非 session 网格输入静默 NaN 降级（INV-19）；月末 NaN 整月静默消失（INV-20）。
- **底线**：前置：任意成员表（含重复键）×任意日期网格（含非午夜/非 session）。操作：mask/join/IC。保持性命题：membership 重复→入口 raise；panel 行集=价格∩PIT∩有标签且逐位置恒等；关键特征 NaN 率超阈→显式报警；IC 月集=面板月末会话全集（缺月显式）。
- **属性测试草案**：成员重复注入族×日历噪声族；被测面=`universe.mask_panel_to_pit`/`selection_panel`/`rank_ic`。已钉：`test_universe.py`/`test_phase_b_pit.py`/`test_rank_ic.py`（半钉=use 时唯一性断言缺失，修复 F6 一行+PBT）。

### PBT-51 【已钉】面板 join 重复键爆炸断言（INV-16，EXP-3 实证断言触发）
- **现象**：extra_features 携带重复 (date,ticker) 键→面板 708→865 行爆炸→`run_arm_oos` 布局断言立即触发（"align_on=filed row layout diverges from ref"）——全 left-join+参考布局断言是全审计中守护机制最强项。
- **底线**：前置：任意附加特征键族（含重复/缺失/乱序）。操作：build_selection_panel→run_arm_oos。保持性命题：面板行集与参考布局逐位置相同，否则 raise。
- **属性测试草案**：`st.lists` 特征键族（dup 密度谱系）→断言恒触发。已钉：`test_two_arm.py` 结构测试+运行时断言；PBT 增值=dup 密度连续谱与错误信息质量。

---

## 十二、L UI 渲染类

### PBT-52 【无钉（pytest 面）】SSR/水合时序族
- **现象**：React #418 MiniPicks 嵌套锚塌 SSR 标记（954dfcd781，timing-dependent hydration 两轮开档后根因封闭）；conditional useMemo/rules-of-hooks、effect-setState、i18n provider mount-setState→useSyncExternalStore（ba2003fffc 全清 4→0）；LazyMount effect 内 sync setState 级联（df22f7214a）；exhaustive-deps 16 条（217f8338c8）；RSC prefetch 404 storm（Windows-local only，eaf8533dd7 更正范围）。
- **底线**：前置：任意组件树×任意渲染环境（SSR/SSG/客户端水合）。操作：render。保持性命题：单 h1/嵌套交互元素禁令/钩子调用序恒定；SSG 输出字节确定（同输入同 bytes）。
- **属性测试草案**：Node 侧纯函数抽取（badge 派生/i18n mini-store）做性质测试；组件树面以 lint 规则（已硬化 71e2730f71）+build 产物断言（1421 SSG rc=0 门）承载。**【无钉（行为层）】**。

### PBT-53 【半钉】路由/SEO 结构族
- **现象**：dev basePath 404+空 taco 图（e3274e3e6a）；lens map 404 潜伏自部署（7ad89d1d4c）；sitemap canonical dup+根条目折叠（27023e40ce）；sitemap lastModified 假值→真面板/region as_of 源（95115e0aba）；404 页双语（64018e207b）；/atlas sr-only h1（156ec72a09）；六死链（db08696d75）。
- **底线**：前置：任意路由集×任意面板 as_of。操作：build。保持性命题：sitemap URL 集=实际页面集（parity 门）；lastModified 溯源真实 as_of；零死链。
- **属性测试草案**：路由清单×面板集变异→parity 断言。半钉：sitemap-parity 门+i18n orphan CI 门（6fd4faca39/147 轮入 CI）已钉主干。

### PBT-54 【已钉】显示新鲜度诚实族（PIT 纪律显示面）
- **现象**：complete-but-date-stale 面板复用致 as_of 冻结在构建日（cfb92404ce）；themes 混合源新鲜度诚实披露（7603430914）；hero 数字溯源冻结 config（c303b06edb）；coverage tally 陈旧（a18b80aeab）；snapshot_ts 全面板（2afcf27ad9）；per-theme as_of（ebc55a58e7）；headline birth certificate（498bf09991）。
- **底线**：前置：任意面板新鲜度组合。操作：导出+渲染。保持性命题：每个展示值可溯源 snapshot_ts/as_of；保留/混合源恒标注不冒充新鲜。
- **属性测试草案**：新鲜度谱系族→溯源字段存在性+值匹配断言。已钉：`test_web_terminal_data.py` lineage 钉（ledger_row/metrics）+data_health 契约。

### PBT-55 【已钉】a11y/视觉回归族
- **现象**：WCAG AA 三轮（6b4ddfd95e/c7ad6b107d/4fd388c435）；死 hsl token+recharts 动画停摆（08e7a94e99）；heatmap cell 映射 bug（f4eb08076b）；ic_deciles 标签窗 off-by-h+CN 值规则（ef383a8cc0）；CJK 字号地板/对比度 token 族。
- **底线**：前置：任意主题/语言/数据形状。操作：渲染审计。保持性命题：对比度≥AA、token 全解析、cell 映射双射。
- **属性测试草案**：axe 程序化审计进 CI（33 路由普查已有底稿）——性质化=token 表×色板变异扫描。已钉：audit-driven+部分 lint；全量 CI 化为候选。

---

## 十三、全量 fix commit 归类覆盖表（390 条，逐一落坑；纯状态/报告/建设批归并说明）

> 说明：`git log -i --grep="fix" main` 命中 390 条，其中约 130 条为 docs(state)/docs(reports)/feat 建设批（随 grep 词面命中「fix」字样或为修复轮的收尾/报告批）——按任务要求「纯文档/纯状态提交可归并说明」归入对应坑的修复链记录，不另立坑。带 `→` 表示该提交是坑的修复本体；`（钉）`为随 fix 落地的回归测试钉；`[归并]`为状态/报告/建设批。

**A 编码类（PBT-01）**：→064a9d885e（轮 97 本体）；[归并] b477b13b8a；d04256ed44 内 UTF-8 先例随 I 类；17b9eaa289/4fc926b910/17b9eaa289 见 D/F/轮 23-24 报告链；d07f4a81ee（tests as_posix=Windows 路径编码邻域）。

**B 序列化类（PBT-02/03）**：→bb005d0bd1、→33035c3a21、→ceb9e4fc93、→54abc43dc9、→dd64a50a99、→3c5aaf827e、→ac35c4d719、→2629160da5、→552e35e3e8（契约测试钉）；[归并] f6df65e841（轮 98 收官）。

**C 契约类（PBT-04~09）**：→beb32cd42a、→50388b243d、→1d7421f6d8、→ab64360840、→3894655306、→6caa567927、→003906a3e5、→97191eed0a、→4812592711、→616253e65e、→8e89ea3038、→3d1c4f75af、→c853f667c9、→dd995481f7、→00a88827c4、→05a3b338a0、→dc444ea99f、→a4ff39e72f、→c9e8f9fe41、→3ba4251ab4、→dc24ea7303、→73c265ed60、→06834a443c、→5b2a131a1d、→ca93f39e06、→6ae06ea75b、→ca73381a2f、→7e666d87c1、→0fefd6f24a、→3631b95983、→2b73f8fc02、→7f0d6b3630、→ddbb47d790；[归并] 8606f55eda、43b8db78ee、951cc75db7、fb970005d0、a9913f3546、4062b19dd0、cd3008fab9。

**D 守卫接线类（PBT-10~12）**：→f736e4a37f、→7f03011890、→6085e923af、轮 25 批①批②（9+3 处接线，见 reports/audits/2026-11-17-iterate-round-25.md）、→2ae237b782（对平）；（钉）test_url_guard 14/test_xml_guard 7。

**E 单例状态类（PBT-13~16）**：→d5e02b0366；pass2 面→0c85e18e06+5807875e38（轮 28/30 建设批，风险面见 A6 设计书）；monkeypatch 双指→0c85e18e06/c7fb227df7/a93cf5b953/419d053144 四波内 27 处（round-30 §三）；[归并] 71f0b11c50（设计文档）。

**F 幂等类（PBT-17~22）**：→5004bb0755、→ba89153958、→05ab7b1697、→6ae06ea75b、→34eacb2374、→4bd8a78da1、→1604be0377、→9366fc54b4、→d0d43af60b、→d7e34a964e、→6bb15c838a、→0f7bcc4eed、→b9bbf4d456、→2d47db456a、→ef904ae6d4、INV-19b 修复（工作副本 in-flight，未提交）；[归并] 26e1090a4a、ebdb894216（sidecar 原字节钉邻域）。

**G 数值稳定性类（PBT-23~28）**：→05264c69b8、→52a8d0982d、→3caa3ad907、→715c91bc58、→f1753576e5、→c6384e0fa9、→58814ff756、→edc1add7f7、→6e4fafd44b、→1376c75898、→5e2ce6d815、→fdd9398e8f、→22f6f65871、→d620e99614、→2de52a87a3、→64746bb34b（CV 审计 oracle 钉）、→a5ca915822。

**H 监控可见性类（PBT-29~34）**：→796a73318e、→60ee8b02dc、→e76e2249af、→c6f5f94374、→ef904ae6d4、→8e89ea3038、→311d604e0c、→3b0be5e29d、→8d285eb418、→e691d79d9e、→b4cd138a0b、→db9dc74cb4、→7791c62710、→cfb92404ce、→7cf5167dd4、→5ea664973e、→eb370c7d03、→828a00767e、→8d89aafc44、→22ce0bbf4d、→d4bc5d588e、→4c9e7c2f8b、→9e68cc52b8、→20df473494、→a71ba809e6、→87dc94ad1b、→f7bf2e902c（export-abort 静默截断→披露）、→198e86f42e（snapshot tripwire 建设）、→148fdd62ea、→0528ccec65、→ae356dab74、→e952098741、→a08a8a75a8、→5a1075f650、→a91113187e（INV-03/01/04 设计书，K 类联动）；INV-05 exit-1 切片（工作副本 in-flight）；[归并] 0f7bcc4eed（F 类联动）。

**I 时序类（PBT-35~39）**：→c7925543bf（幻钉钉回）、→387439e287、→bb3934327d、→d04256ed44、→2068851360、→2e6d3737c9、→ff3c0ecc72、→f95151e7dc、→92fbda0b33、→66a3d3c8b4、→5f7b839285、→2ce4585c96、→8b4a28e199、→6559fbe78b、→01add90297、→c57e38a4c8、→92b088cbf4、→ba15ac106d、→c014c7e96e、→cadd5122a1、→2a45f23b6e、→a08ec16cd9、→fd3e07f909、→f353ddb508、→d3ad51faac、→41b19c5ec1（依赖帽）、→e663c71561、→48004a14a2；[归并] 27bf24edee（deploy gate 协议）、0c95e013f7、0a4b9f460e。

**J 治理锚类（PBT-40~45）**：→a3ef43478c（round-34 破环）、→33c1e875e6、→7e3a6bbc7b、→ce52d11d06、→6fd4ebebf6、→ae83fe3dce、→8b615bb579（def14a 契约钉）、→5653648a06（引用完整性邻域）、→3ad4710db8、→20191fd2f1；轮 172/57 锚重钉+42 锚漂移实录（handoff 轮 172+2026-12-09-iterate-round-28.md）；轮 165 幻钉协议链（G-06）；[归并] ce52d11d06 内 anchor-guard 新建（0a1ce62107 邻域）、轮 21/22 勘误批 9e70d7596c、docs 锚批（d76551e1dd/7cd8b717cf/c5e9f19185/f4a3d4bfb4/0fc167f0e7/cf81576c92/5e776275f8/a2b671c33d/0a1ce62107）。

**K 研究反泄漏类（PBT-46~51）**：→b8270049a1、→3e7c096aa6、→f498ff4e97、→e6ec5e389c、→edc162d92d、→d921da79e4、→f7c04c349c、→031e6eee6a、→ef4c948066、→387ac0217c、→a8c7798f98、→6a4528c982、→104b21edb3（真跑批随 BDF 归并）；[归并] a64a6a13ec（三面报告）、a91113187e（设计书）、docs prereg/audit 批（0e6ea80869/232327fb0e/12751c2d72/20581ffa23/e50d67486c/da764d0e1e/ab4345419d/3a53e736ff）。

**L UI 渲染类（PBT-52~55）**：→954dfcd781、→ba2003fffc、→71e2730f71、→df22f7214a、→217f8338c8、→e3274e3e6a、→7ad89d1d4c、→27023e40ce、→95115e0aba、→64018e207b、→156ec72a09、→6fd4faca39、→c02c4c3ccc、→4fd388c435、→6b4ddfd95e、→c7ad6b107d、→08e7a94e99、→f4eb08076b、→ef383a8cc0、→a12657da13、→4a68a15ce0、→ef199e0f92、→d0ee67b7dc、→d321125b0d、→7603430914、→c303b06edb、→a18b80aeab、→2afcf27ad9、→ebc55a58e7、→498bf09991、→7791c62710（联动 H）、→86fce92963、→4c1fab6d3b、→0958bee4eb、→bab3e18aee、→b0d12f2e81、→7f7fb14f53、→8e25c31887、→8e87236f31、→ec11158809、→c0aa3355b9、→a10059ca6d、→5fa415dab1、→4e31fee4c8、→f4eb08076b、→c35cc728bc、→b5de014d94、→6a8b076d59、→b5a62f6bc7、→c22d7c8651（feat 归并）、→c169a3975e、→0c4991e33b、→1e7dd2fc34、→34bad9f4a2、→a235e52255、→c80838a21b、→8345641247、→145f9b65be、→0343ce5e21、→89f2d6ad26、→02ceb10910、→6a448d24c9、→a86fe8a10c、→ab90a9258b、→2df61444bc、→1a1e4c5c1f、→da94dd84c3、→0677acf5fa、→85942088cb、→63aec01338、→7efc42282d、→92cdb3cd81、→bb83117b7b、→d128bc623b 之外的全部 feat(web) 建设批；[归并] e73dd9d362、2b8cd42af9、ea49f2bfc0、6341850103、a7b55e6433、53edb883fb、e88fb1da16、4a04a9b1f7、11c3097641、e95e5d6dfb、99/e95 系 state 批。

**横切建设/状态归并批（无独立坑面）**：11aad019dc、4db36c5ed0、1968df794a、1968df794a 邻域 docs(readme) 批（4db36c5ed0/eefd0443bb/2cebe1ac67/efb4f390d7/7fdfcbf628 邻域）、fe2b586489/7cf3e72370/abf6d02e57/1f58942145/eaf8533dd7/6c6f620a45/b2b0ca586d/daa402e98e/370bda70f2/1524802299/39c3aa0481/b799d06e42/577407c59d/0613c77dae/4131510b95/1674cf82ef/0c3f58d3ed/daa402e98e、研究 docs 批（83ec7aff42/a4736735d4/83c4b431ba/49a24f8ef3/a5d126ea8b/d128bc623b/3a3c2cfd61/0e6ea80869/64ce5082a9/ecd68a1b6c/98b8eba4da/bdf3fd9b5f/af7b93193a/c98754dad8/2f87970889/5f884a357d/9edf3c60e0/ee223ae908/8a46179138/5dfe849d81/97e56884cf/feb80ba25b/ea335c8258/2f0efd0ef6/f4aa3349fe/a1a8094faa/d86ecd7d95/6f04f26efb/5c564f84fb/8b0154d0e5/0677acf5fa/3ba4251ab4、e014ce1889/cd785c67a3/6ca6f1baf6/198956b7ac/9bc413410a/1178d1eb13/0b44b705cc/7fdfcbf628/f1d7b4df32/6236c1244f/9897d90781/145f9b65be）、e9bc33b659/3e54d901ac（[skip ci] 根因对，I 类联动）、8606f55eda、6228db0208、198e86f42e、8606f55eda、64cff0bf58（PBT 入队指令本身）。

---

## 十四、钉状态汇总与无钉坑清单（31 条，PBT 优先面）

**【无钉】全清（属性测试直接落点）**：
PBT-09（上游漂移探测收敛）、PBT-11（礼貌层进程级 host 互斥）、PBT-13（pass2 全局复位）、PBT-14（eq.OUT import 序）、PBT-15（monkeypatch 双指恒等）、PBT-17（run_ts 同秒唯一性，HEAD 态）、PBT-24（CV 覆盖完备）、PBT-25（embargo session 真值）、PBT-26（tie-break 置换不变）、PBT-29（exit-0→信号非绿三分性，HEAD 态）、PBT-32（指纹双写恒等）、PBT-40（state numstat）、PBT-43（双宪法字节恒等）、PBT-46（sig 代码身份/覆写拒）、PBT-47（环境指纹互异）、PBT-48（双跑位一致+hashseed 扰动）、PBT-49（API 层 ledger 锚）、PBT-50 之 use-time 唯一性/NaN 率分项。

**【半钉】补钉面**：PBT-01（编码回潮面=A6 新导出器）、PBT-10（静态接线守卫缺）、PBT-11、PBT-16（双源推广）、PBT-20（弃行签名政策）、PBT-30（as_of null 禁令）、PBT-35（工作副本==HEAD 前置守卫）、PBT-36（workflow 触发链语义）、PBT-42（snippet 断言）、PBT-44（写入几何静态守卫）、PBT-48（跨机边界成文）、PBT-50（NaN 率阈值）、PBT-53（lastModified 溯源）、PBT-55（axe CI 化）。（PBT-41 于 2026-12-11 G-02 语义强化批推进【已钉（L1/L2 段）】，移出本清单。）

**【已钉】保留面（PBT 增值=域爆炸/组合谱系）**：PBT-02/03/04/05/06/07/08/12/18/19/21/22/23/27/28/31/33/34/37/38/39/45/51/54。

---

## 十五、P2 建测优先级（无钉×高危先行）与 tests/test_property_*.py 清单

排序判据：①被破且已实伤（事故在案）＞被破可构造＞潜伏缺口；②研究面/审计链完整性＞显示面；③修复切片已 in-flight 的先落防回潮钉。

| # | 坑 | 优先理由 | 建议测试模块 |
|---|---|---|---|
| 1 | PBT-46 sig 不含代码身份 | HIGH，反泄漏大厦根审计面，设计书已先行（a91113187e），属性即其验收 | `tests/test_property_sig_code_identity.py` |
| 2 | PBT-29 exit-0 监控盲区 | 已实伤两月；修复 in-flight→立即钉防回潮（三分性性质） | `tests/test_property_fetcher_exit_semantics.py` |
| 3 | PBT-35 幻钉/工作副本==HEAD | M-H 已实伤一次；ledger=根审计面 | `tests/test_property_live_gate_clean_tree.py` |
| 4 | PBT-41 重钉语义保持 | M，一次错误重钉即污染勘误链且四值全绿 | `tests/test_property_anchor_semantics.py` |
| 5 | PBT-17 run_ts 同秒毁档 | 档案不可再生；修复 in-flight→钉 mkdir 原子性 | `tests/test_property_run_dir_uniqueness.py` |
| 6 | PBT-47 版本指纹多解 | MED-HIGH，跨环境重跑静默位差通道 | `tests/test_property_env_fingerprint.py` |
| 7 | PBT-24 空 fold 覆盖完备 | MED 潜伏，172/480 反例锚定 | `tests/test_property_cv_fold_coverage.py` |
| 8 | PBT-32 指纹 pop 集双写 | 假红噪音+真豁免漂移双风险，一条恒等钉+字段变异 | `tests/test_property_fingerprint_equivalence.py` |
| 9 | PBT-49 API 层 ledger 锚 | 操作者诚实性防线机械化（E3 模板现成） | `tests/test_property_commit_before_result.py` |
| 10 | PBT-26 tie-break 行序 | 数值语义正确性（EXP-5 翻值实证） | `tests/test_property_pit_tiebreak.py` |

**次优先（11–20）**：PBT-15 monkeypatch 双指→`test_property_patch_target_identity.py`；PBT-40 state numstat→`test_property_state_append_only.py`（pre-commit hook 性质）；PBT-14 import 序→`test_property_export_out_redirect.py`；PBT-09 上游漂移→`test_property_upstream_drift_convergence.py`；PBT-11 host 互斥→`test_property_host_spacing_global.py`；PBT-10 静态接线守卫→`test_property_net_call_sites_wired.py`；PBT-13 pass2 复位→`test_property_pass2_global_reset.py`；PBT-43 字节恒等→`test_property_dual_constitution_blob.py`；PBT-25 embargo 真值→`test_property_embargo_session_truth.py`；PBT-30 as_of 非空禁令→并入 `test_data_health_coverage_contract` 扩展钉。

**形态约定（沿轮 181 令）**：hypothesis dev 依赖自裁倾向——属性测试优先用「定向生成器+确定性 profile」实现（`derandomize=True`，H6 相容）；每条性质先以已知历史反例为 seed（如 EXP-4c 面板、G-02 散文影子、round-30 UTC 日界）保证先红后绿取证链。

---

## 附：方法与局限

- 全量判定基于 HEAD（含工作副本 in-flight 修复的明示）；`git log -i --grep="fix"` 计 390 条逐一归类，覆盖表内 hash 均可 `git show` 复核。
- 三份隐藏底线报告的 37 条「已证」与 10 条「表面」不变量未逐条立坑（非历史 Bug）；其中已带修复切片建议者（INV-01/06/09/13/15/19b、G-01/02/04/05/06/07/11）按其切片并入对应坑的属性测试草案。
- dashboard/streamlit 与 workers/prices 源码未逐行审（沿 ops 报告局限声明）；web 渲染层坑（L 类）以 lint/构建门+审计轮实录为据，行为层 pytest 缺位如实标注。
- 本文件=本轮唯一产出；零代码改动、零 state 写入、零网络实发、runs/ledger.jsonl 零触碰。

---

## 十六、PBT 批 P2-C 追加（2026-12-11）——三新坑类登记 + 钉状态总更新

- **性质**：**append-only 追加节**（红线：本节之前既有内容零回改；本节与 §〇/§十四 的钉状态冲突处，**以本节为准**——原节保留登记时点快照，不原地改写）。登记今日（2026-12-11）三新坑类 PBT-56/57/58 + 把 P1 批（2026-12-10 九个属性模块）与本批（P2-C 四个新模块）落地的钉状态一次性对账。
- **证据源**：今日修复批 `ace844a68d`（fix(ops): record-once ledger 后随批+工件新鲜度链全链重渲染+theme 面板韧性补丁）；`scripts/export/panels_altdata.py` 现地 fix 注记（"2026-12-11: a corrupt cache entry … skip + disclose"）；五轮 whack-a-mole 实践图谱（今日 web lane 实录：面板刷新后 evidence HTML/matrix/shelf 逐工件补渲染才自洽）；EXP-5/INV-17 成文规则（`src/aionis/ingest/fundamentals.py` pit_align docstring）；轮 97 GBK 事故链既有登记（PBT-01）。

### PBT-56 【已钉（P2-C，test_property_corrupt_cache_resilience.py）】损坏缓存韧性类——单文件字节级损坏炸全导出链
- **现象**：`data/cache/theme_etfs/SOXX_20261209.csv` 落成 1 字节截断文件，`export_theme_etfs` 无 try 包裹 `parse_any(fp.read_text(encoding="utf-8"))`→异常沿 export_terminal_data→evidence_refresh→夜通道全链炸；一条缓存坏行=当日全部面板+证据链不刷新。
- **根因**：「缓存文件字节完整」是导出链未成文的隐式前提；per-fund 故障隔离只做了 fetch 侧（`fetch_all` per-fund `except Exception`），export 侧无对应隔离——同一资金在 fetch 侧隔离、在 export 侧爆炸。
- **修复**：`ace844a68d`（2026-12-11）——`export_theme_etfs` per-fund `try: parse_any(...) except (RuntimeError, ValueError)`→stderr 披露「corrupt cache entry skipped: <文件名>」+continue（面板省略该资金，永不猜补；新跑自动再生缓存）。同族先例：extract.py corrupt-cache 处理、SKIP-and-retain 族（PBT-33）。
- **底线**：前置：缓存目录任意资金×任意损坏形态（截断[含 1 字节]/空文件/非 UTF-8 字节/半行/仅头无日期行）任意组合。操作：`export_theme_etfs`。保持性命题：全链**永不 raise**；每损坏资金→恰一条含其文件名的 stderr 披露；健康资金照常解析入面板（n_funds=健康数，值逐字段正确）；全损坏→SKIP 披露+面板文件**不落盘**（tracked JSON retain，非空壳 clobber）。
- **属性测试草案**：per-fund 形态策略（healthy/empty/one_byte/half_line[随机截断点]/non_utf8/header_only）×3 资金宇宙（真解析器+假 FUND_DEFS，tmp 隔离）→断言 never-raise+披露计数=损坏数+面板=健康集+全坏 retain。附确定性锚：SOXX 1 字节+健康邻资金（今日事故最小复现）。**已钉（P2-C）**：`tests/test_property_corrupt_cache_resilience.py`。

### PBT-57 【已钉（P2-C，test_property_lane_order_freshness.py）】已提交工件新鲜度链类——面板刷新后工件必须按 lane 序重渲染才自洽
- **现象**：今日（2026-12-11）五轮 whack-a-mole：面板刷新后 atlas HTML/evidence matrix/knowledge shelf 的 sha 互锁（dossier 嵌 atlas sha；matrix/shelf 钉工件 sha256）只在「按 lane 序全链重渲染」后自洽；逐工件补渲染的任何乱序组合都要靠 contract 门逐轮抓红返工（ace844a68d 全链重渲染批的动因）。历史同族三伤：2026-09-09 license cascade、轮 182 镜像漏提交、轮 215（evidence_refresh docstring 在案）。
- **根因**：工件链是 sha 有向无环（面板→atlas→dossier→matrix/shelf re-pin），只有拓扑序渲染收尾自洽；「从记忆乱序跑」无机制拦截，只能靠事后 contract 门检测——检测在环、序不在环。
- **修复**：`scripts/evidence_refresh.py`（STEP_NAMES 单一有序入口，`--check` 收尾）+ ace844a68d（新鲜度链全链重渲染实操批）。既有静态钉：`test_evidence_refresh.py` 4 用例（序不变量+mock 执行序）；缺口=**新鲜度链语义**（乱序渲染必可检、按序渲染必自洽）无钉。
- **底线**：前置：任意面板→工件变更子集族（0~全部工件）。操作：真 manifest 写入器 `export_evidence_matrix_manifest`（tmp 注入）。保持性命题：①按序（先工件后 re-pin）渲染→manifest 摘要=盘上工件新鲜重算，漂移集=∅；②乱序（re-pin 后再渲染子集 S）→漂移集**恰=S**（S 非空则必非空=永不静默；S 空则必空=永不假红）；③无变更重复 re-pin→字节恒等（幂等钉）。
- **属性测试草案**：随机变更子集×fixture 树（ledger/differential/metrics 按契约形构造，工件内容随版本计数派生）→三分性断言+确定性锚（单工件迟渲染→漂移集大小 1，whack-a-mole 最小形态）。**已钉（P2-C）**：`tests/test_property_lane_order_freshness.py`——lane 序=唯一合法渲染序的语义化钉。

### PBT-58 【已钉（P2-C，并入 test_property_corrupt_cache_resilience.py）】双解析器分歧类——fetch 侧与 export 侧解析器接受度分叉
- **现象**：theme fetcher 解析器（`aionis.ingest.theme_etfs.parse_*`）与面板导出器解析器对新格式日期行/列布局接受度分叉：fetch OK 落缓存→export 炸（或反之），同一 CSV 两个消费面两种命运；exporter 曾持私有解析副本（A6 拆分前 monolith 内联形态）。
- **根因**：解析逻辑双源复制无单源钉；「fetch 侧验收过的字节」与「export 侧可解析的字节」两个集合无恒等约束——缓存即契约，双解析即契约漂移面。
- **修复**：exporter 重用 ingest 解析器（`panels_altdata.export_theme_etfs` 现地 `from aionis.ingest.theme_etfs import FUND_DEFS, parse_any`，docstring 明文 "the exporter reuses those parsers so cache and JSON can never disagree on row semantics"）；fetch 侧落盘文本与 export 侧读入文本同解析器闭环。
- **底线**：前置：任意 CSV 文本 T（合法族+变异族）。操作：双消费路径。保持性命题：①**单源恒等**：exporter 的解析符号与 ingest.parse_any 对象恒同、exporter 源内无 `def parse_*` 私有副本（静态性质）；②**接受度纯函数**：accept(tick,T) 只依赖 (tick,T)，两次调用同判定；③exporter try-clause 覆盖域={RuntimeError, ValueError}与 T 的实raise类型对齐（PBT-56 never-raise 的解析器侧联合钉）。
- **属性测试草案**：合法模板×行级/单元格级变异族喂真解析器→双路判定恒等+纯函数+静态单源断言。**已钉（P2-C）**：`tests/test_property_corrupt_cache_resilience.py`（PBT-58 三个子命题与 PBT-56 同模块同面）。

### 钉状态总更新（本节为准，替代 §〇 总览列与 §十四 清单的相应行）

**P1 批（2026-12-10，conftest hypothesis dev + 9 属性模块）已钉**——§十四【无钉】清单自本节起相应除名（原行不回改）：

| 坑 | 属性模块（tests/） | 钉后状态 |
|---|---|---|
| PBT-46 | `test_property_sig_code_identity.py` | 【已钉（PBT）】sig 代码身份/覆写拒（record-once fe820b4835 落地面上） |
| PBT-29 | `test_property_fetcher_exit_semantics.py` | 【已钉（PBT）】exit-0→信号非绿三分性 |
| PBT-35 | `test_property_live_gate_clean_tree.py` | 【已钉（PBT）】幻钉/工作副本==HEAD 前置守卫 |
| PBT-17 | `test_property_run_dir_uniqueness.py` | 【已钉（PBT）】run_ts 同秒唯一性（mkdir 原子 claim） |
| PBT-47 | `test_property_env_fingerprint.py` | 【已钉（PBT）】环境指纹完备×互异敏感 |
| PBT-24 | `test_property_cv_fold_coverage.py` | 【已钉（PBT）】CV 覆盖完备+披露对账 |
| PBT-32 | `test_property_fingerprint_equivalence.py` | 【已钉（PBT）】指纹双写恒等 |
| PBT-49 | `test_property_commit_before_result.py` | 【已钉（PBT）】API 层 ledger 锚 fail-closed |
| PBT-41 | `test_property_anchor_semantics.py` | 【已钉（L1/L2 段）】（2026-12-11 G-02 语义强化批，见 §十 原条目追加注记） |

**P2-C 批（2026-12-11，本节+四新模块）新钉**：

| 坑 | 属性模块（tests/） | 钉后状态 |
|---|---|---|
| PBT-26 | `test_property_pit_tiebreak.py` | 【已钉（PBT，范围化）】tie-break 契约钉+稳定缺口记录（见下方实施勘误注记） |
| PBT-56 | `test_property_corrupt_cache_resilience.py` | 【已钉（PBT）】损坏缓存韧性（never-raise+披露+retain 三分性） |
| PBT-57 | `test_property_lane_order_freshness.py` | 【已钉（PBT）】新鲜度链三分性（按序自洽/乱序必检/幂等钉） |
| PBT-58 | 并入 `test_property_corrupt_cache_resilience.py` | 【已钉（PBT）】解析器单源恒等+接受度纯函数 |
| PBT-01 | `test_property_utf8_export_contract.py` | 【半钉→强化钉】UTF-8 导出契约性质（locale 无关字节恒等+响亮失败）+全仓裸 `open()` 零新增 grep 钉（11 处冻结清单）；裸 `read_text/write_text` 167 处仍为登记态（JSON `ensure_ascii` ASCII 契约为其运行期防线，本批性质化） |

**PBT-26 实施勘误注记（诚实边界，本批 PBT 的实质发现）**：①原条目草案命题「输出值与输入行序无关」与 INV-17 成文规则**不符**——成文规则（pit_align docstring）即「同 align_dt 时**末位输入行胜**，行序依赖是 BY DESIGN，由 data-sha 契约捕获」，故钉的是成文 oracle 而非置换不变。②**性质测试当场抓到 doc-实现缺口**：docstring 声称 keep="last" 前是「stable `sort_values("align_dt")`」，实现**未传 `kind=`**——pandas 默认 quicksort 非稳定，hypothesis 缩到 17 行实测反例（2024-01-23 tie 组输入序 [114..119]，排序后 […118,117,119,115,114,116]，面板得 116 而成文规则应为 119；机制直证=sort 后 tie 组顺序可见打乱）。初版探针（全同键 200 试样×宽至 39 稳定）被证伪为「全同键侥幸」，嵌入他行即翻。结论：成文规则仅在 sort 不可打乱的域**可靠成立**——唯一 align_dt 行（无 tie 可破）与整帧单 tie 组（全同键→恒等 argsort，EXP-5 伤域）。故本钉**范围化**：普遍不变量（untied 精确映射/tie 塌缩+胜者∈tie 值域/NaN 前缀/确定性）全域钉；成文 oracle 全合格钉于稳定域（整帧 tie 组×全排列）；缺口以**前瞻自升级记录钉**留档（`test_tie_stability_contract_gap_record`：今日断言缺口仍在；一行修复 `kind="mergesort"` 落地的同一刻，该测试自动翻转为端到端成文 oracle 验证并保绿——修复不可无声落地）。修复属研究面改动，本批零触碰（红线），留 F-类切片候选并在此留档。

### P2-C 后【无钉】残余清单（§十四 差分，本节为准）

PBT-09、PBT-11、PBT-13、PBT-14、PBT-15、PBT-25、PBT-40、PBT-43、PBT-48、PBT-50 之 use-time 唯一性/NaN 率分项。（已移出：PBT-17/24/26/29/32/46/47/49→P1+P2-C；PBT-41→G-02 批；PBT-56/57/58 本批新登记即钉。）
