# 隐藏底线挖掘：state 治理面（2026-12-10）

**任务**：找出 state 治理面所有「没明说、但系统正确性依赖它始终成立」的隐藏不变量，
逐条建模证明或给出可复现反例。
**方法**：只读分析 + 廉价验证（grep / git log --numstat / 可执行反例脚本在仓库外
tmp 运行，`python -I`）。零代码改动、state 既有文件零写入。
**范围**：state/ 四件套 + mandate.md + scripts/anchor_guard.py +
scripts/comment_hygiene_guard.py + scripts/comment_hygiene_whitelist.json +
tests/test_anchor_guard.py + tests/test_comment_hygiene_guard.py +
tests/test_web_terminal_data.py（ledger sha 钉）+ tests/test_monthly_review_watchdog.py
（lessons 写回钉）+ decisions/ADR + docs/ops-local-refresh.md 纪律节 + git 纪律
（CONTRIBUTING.md / .pre-commit-config.yaml）。

---

## 0. 已明说规则盘点（背景，不计入隐藏不变量）

| 规则 | 出处 |
|---|---|
| 旧条目零回改（handoff append-only） | runbook `docs/ops-local-refresh.md:293`；mandate §四「永不为：append-only 面回改」 |
| lessons 块一簿一月、旧块字节永不回改、UPDATE/DELETE=引用式标记（voids/supersedes） | runbook `:405/:413/:967-1004`；`scripts/monthly_review.py::append_lessons` docstring `:1424` |
| 引擎对 backlog/tasks 只读、只呈报不代写；digest 预渲染+人工入册（AJ-2） | runbook `:1147`；handoff 轮 128-续2/轮 180 |
| ledger 异常（行数缩/前缀变/孤儿行）→ 立即呈报业主，严禁自动清理 | runbook 处置矩阵 `:224`（-wj 孤儿先例，轮 120） |
| Conventional Commits / 原子提交 / frozen config 变更同 commit append ledger 行 / 禁 secrets-data | CONTRIBUTING.md §1/§2/§7 |
| 重写 main 历史、force-push、`git add -f`、绕过 pre-commit = Forbidden | AGENTS.md + .pre-commit-config.yaml 头注（"Bypassing is a Forbidden act"） |
| mandate 条款修订须业主明示、代理只许收紧、仓宪法优先 | state/mandate.md 头注修订规则 |
| 白名单=审计 D 级已核实地点，条目记录审计时点实况，「removing 前须重验」 | scripts/comment_hygiene_whitelist.json `_readme` |
| guard 四值判据恒定（drifted=0/lost=2/external=0/semantic=0）=唯一红线；explicit/hit/bare 自然增长豁免 | state/blockers.md 2026-12-10 正典化裁决；handoff 轮 180 |
| 新轮次值班条目必带 surface/evidence/rollback 三行字段 | runbook `:194` |

以下 G-01…G-13 为**隐藏不变量**（系统正确性依赖、但无成文或无机制承载）。

---

## G-01 「state 回改零容忍」无任何 commit/push 时刻的机制检测

**陈述**：state/ 文件（handoff/backlog/current/blockers）的「零回改」红线完全由纪律
承载；不存在任何工具在 commit 或 push 时验证 state 文件的 numstat 形状。

**隐匿处**：`.pre-commit-config.yaml` 只挂两个 hook：ruff + precommit_guard
（data/ / *.parquet / .env / >5MB，`scripts/precommit_guard.py:4-8`）；全仓
`grep -rn numstat scripts/ tests/ .github/` 仅命中测试注释（ledger re-pin 手记），
无任何脚本对 state/ 计算 numstat。AGENTS.md 的 Forbidden 与 mandate「永不为」
均无对应守卫。

**实证（git 史归因）**：
- `git log --numstat -- state/handoff.md` 显示**有删除的提交从未断绝**：
  2026-08 大量 del≠add（早期形态期），2026-11-14 起仅剩 del=add 平衡形
  （c30390dc4c 1/1、7586d23782 7/7——均为「handoff 轮 148-151 条目裸锚 8 值三轮刷」
  即**历史记录锚豁免**下的纯数字重钉，提交消息自注「历史记录锚豁免沿前轮裁定」）。
- `git log --since=2026-11-01 --numstat -- state/`：约 10 个含删除提交，全部为
  平衡形（数字重钉/勘误 1 行→N 行展开，如 af6e1af275 1/13 = anchor-debt-cleanup、
  53b8da4b2b 1/3、9c498a54cb 1/4）。
- `git log --since=2026-12-01 --numstat -- state/`：**零删除提交**——近 10 天纯增
  惯例成立。

**模型**：定义破坏事件 E=「对 handoff.md 第 i 行做原位语义改写（行数不变）」。
逐一检查会先发现 E 的机制：(a) pre-commit hooks——不读 state，**不发现**；
(b) anchor_guard live pin（tests/test_anchor_guard.py::test_repo_anchor_baseline）——
仅当第 i 行恰好是两个 KNOWN_BAD 锚载体（:2922/:2936）或锚 token 被改时才红，
对普通散文行**不发现**；(c) lessons 聚合解析器（monthly_review `--lessons`）——仅当
被改行位于 `monthly-reflexion-lessons` 块内才可能发现；(d) 业主读 diff——事后
人眼，无门槛。**结论**：改一行既非锚载体也非 lessons 块的 handoff 散文
（state/handoff.md:1500 附近任取一行），全部门禁绿，破坏永久不可检——state/ 无
任何字节级基线（无 blob 快照、无 hash 钉、无 numstat 断言）。

**裁决**：**真底线被破（需修）**——按字面（绝对零回改）已被「历史记录锚豁免+
勘误展开」两类**已裁定的**例外实践破过（git 史在案）；有效规则实为
「零**语义**回改 + 数字重钉豁免 + 引用式标记豁免」，但该三分类从未成文、零机制。
**修复切片**（S）：pre-commit 增第三 hook——对 `state/*.md` 的 staged numstat
断言「删=0 或改=0，且改仅限白名单形状（纯数字行）」；或更轻：commit-msg 阶段
对 state/ diff 输出删除行数供提交者自证。严重度：**M**（当前实践健康，但一个
失控 agent 一条 Edit 即可无声回改且永不被检）。

---

## G-02 纯数字重钉的语义保持性：hint 词面子串验证无法钉住语义

**陈述**：锚=（文件：行号 [span]，(hint) 词面）。「重钉只改行号数字 ⇒ 锚仍指
同一语义内容」**不成立**——守卫的 hint 验证是「窗口内子串存在性」，
证明性反例如下（已在真实 `SEMANTIC_SCOPE` 对 (docs/ops-local-refresh.md,
scripts/monthly_review.py) 上可执行复现）。

**隐匿处**：`scripts/anchor_guard.py:272-287`——`window = lines[start-1:upper]`；
`missing = [h for h in hints if h not in window]`；全命中→`hit`。

**反例（可执行，tmp 目录复现，三轮全 `hit`）**：
1. **散文影子**：目标文件第 1 行是一条提到 `run_propose` 的**注释/散文**，真
   `def run_propose` 在第 9 行。锚 `scripts/monthly_review.py:1(run_propose)` 行号
   已死，但窗口含词面 → guard 判 `hit`，semantic=0。实测输出：
   `scoped prose-shadow: hit | exact, within 11 lines`。
2. **跨行 span 顺序颠倒**：span 锚 `:1-6(a, b)` 的窗口吞掉整个区间，两个 hint
   各自出现在窗口内**任意行**即判 hit——即使两实体在窗口内换位/错行也绿
   （`return card` 词面搬进另一个函数体同样绿）。
3. **重钉钉错同词面出现**：窗口内同词面出现 ≥2 次时，重钉到错误出现处与正确处
   判决无差别——数字重钉协议（轮 172：57 锚 ANCHOR_RE 驱动仅动数字）依赖
   「恰好钉到同一语义出现」这一**未验证前提**。

**模型**：guard 的判定函数 V(anchor) = in-bounds ∧ (∀h∈hints: h∈window)。
语义保持 S(anchor) = 「window 与原 window 指同一逻辑实体」。V 是 S 的必要非充分
条件：任何「词面保留+实体更换/位移」的变换满足 V 而违反 S。子串匹配对
注释/字符串/docstring 与代码符号无区分力。

**是否已被堵住**：未。轮 176「基线预存漂移辨明入档留业主」与 blockers 正典化只
冻结了**四值恒定**，未覆盖本类。唯一部分防线=「重钉批附实测注记」的自律
（轮 172 handoff：57 锚重钉逐值核对）。

**裁决**：**真底线被破（需修）**。严重度：**M**（一次错误重钉即把勘误链指向
错误实体，且四值判据全绿=正典基线称健康）。**修复切片**（S）：hint 验证升级为
「hint 必须出现在窗口内**且窗口内该词面唯一**（多出现→降级 semantic 待人审）」；
或重钉批的 diff 断言「仅数字 token 变化」做成 guard 子命令而非人眼。

---

## G-03 guard 四值判据的完备性缺口：判据恒定 ≠ 内容正确

**陈述**：blockers 正典（2026-12-10）把 drifted=0/lost=2/external=0/semantic=0
定为**唯一红线**。四值各自捕获：drifted=锚终点越界（目标文件行数缩短）、
lost=目标文件缺失或 basename 歧义、external=skip-list 豁免、semantic=（仅
SEMANTIC_SCOPE 一对）hint 词面缺席。**恒定 ≠ 语义健康**——guard 检测不到的
破坏类清单：

1. G-02 全部三类（词面保留的语义破坏）。
2. **bare `:N` 只计数不验证**（v1 声明缺口；runbook 未迁移区 + handoff 存量
   408+ 个不可检）。
3. **CJK 路径锚对 ANCHOR_RE 完全隐形**：路径字符集为 ASCII（anchor_guard.py:93-101），
   `注记/x.md:3` 形态的锚既不算 explicit 也不算 bare——**不进任何计数**。
4. **扫描面只有两文件**（DEFAULT_SOURCES = runbook+handoff）：state/current.md、
   state/backlog.md、state/blockers.md 内实测 13+40+2=**55 个显式 file:line 锚**
   从不被验证（grep 实测）。
5. **SEMANTIC_SCOPE 仅一对**：其余所有 hint 是「装饰性」的——解析后忽略
   （anchor_guard.py:117-122 自注）。写在锚后面的 hint 在 97% 的面上**看起来像
   被验证、实际没有**（semantic-scope-key-fix 修复的正是这个失败模式在 short-form
   上的表现；full-form 装饰性 hint 仍在）。
6. **同形状整文件重写**：目标文件行数与词面均保持的原位重写全绿（无内容基线）。

**裁决**：guard 对**结构漂移**的承诺成立（真底线已证）；但「四值恒定=治理健康」
这一**元判读**是**表面底线**——它只在「破坏必然改变行数/删文件/词面消失」的
假设下成立，而 G-02 的三类变换恰好全部绕开。严重度：**L-M**（需业主区知悉：
正典基线不是内容审计的替代品）。

---

## G-04 「引擎永不写 state/」的精确边界：唯一豁免通道 append_lessons

**陈述**：口号形态「引擎不写 state/」（runbook `:1147` AJ-2、handoff 各轮红线行）
作为全称命题**为假**：`scripts/monthly_review.py:1468` `append_lessons` 以
`open("a")` 写 `state/handoff.md`——引擎代码写 tracked state。

**隐匿处**：真实不变量是**三段式**且从未一次性成文：
1. 确定性读出/探针/重放模式（--weekly/--propose/序翻转探针/replay_blackbox/
   auto_decidable_readout）**零 state 写**——grep 全 scripts/ 实证：
   replay_blackbox 只写 runs/*；auto_decidable「Read-only on state/backlog.md;
   writes only the explicit --out」；ops_local_refresh 的 STATE_FILE 在
   `data/ops/`（gitignored），非 state/。
2. **恰一个**引擎代码写通道：`--append-lessons-from`（唯一调用点
   monthly_review.py:2141，仅 main CLI 路径可达），由月末会话**人工触发**，
   契约门 rc=3（零 event: 行拒）+ rc=2（同月块已存在拒）+ EOF 追加
   （open("a") 结构性保证既有字节不动；tests/test_monthly_review_watchdog.py
   :234-288 钉四态）。
3. 新寄存档（state/calibration-months.md、未来的 state/watchdog-order-probe.md
   ——实测尚不存在）**无任何引擎写者**，纯人工 append 纪律。

**隐藏依赖**：append_lessons 必须**只在 EOF 追加**——tests/test_anchor_guard.py
KNOWN_BAD 钉死 handoff:2922/:2936 的 src_line 坐标，任何中插/顶插都会移位爆红
（检测存在，但「handoff:1-2936 行数冻结」这条约束本身未成文，见 G-11）。
另一隐匿张力：提交红线常写「引擎不写 handoff」（如 c30390dc4c），与 append_lessons
并存——靠「该模式是人工承载动作」的语义区分调和，无机制区分「谁调用的」。

**裁决**：**真底线已证**（三段式边界在现实中处处成立，grep+调用点+测试钉三层
实证）；风险在口号传播：新引擎作者照字面「引擎永不写 state/」自我豁免或误建
第二个 state writer 时，无守卫拦截。严重度：**L**。**修复切片**（XS）：一个
hermetic 测试断言「scripts/ 全树对 state/ 的写路径恰等于
{monthly_review.append_lessons}」（静态 grep 断言即可），把唯一通道钉进 CI。

---

## G-05 mandate「只紧不松」= 纯纪律，零机制

**陈述**：mandate.md 头注修订规则（「修改必须源自业主明示；代理不得自行放宽
暂停/永不为清单；收紧随时允许」）无任何机制承载。

**实证**：`grep -rn mandate tests/ scripts/ .github/workflows/` 零命中（仅无关
词干）——无测试钉 mandate 内容、无 CI 校验、无 hash 钉。反例：任一 agent 对
mandate §四「暂停询问清单」删除一项并提交——git 历史可见（事后可查）但
commit/push 时刻零拦截；若该提交混在大批中且业主未读 diff，放宽即生效。
另「与仓宪法冲突时仓宪法优先、章程只加授权层」的一致性同样无交叉校验：
AGENTS.md 若收紧，mandate 可静默变为过期冲突文本。

**裁决**：**真底线（纪律承载，机制缺位）**。严重度：**L-M**（单文件、业主拥有、
diff 事后可见——与 G-01 同族；但 mandate 是授权根源面，被放宽的代价高于普通
state 行）。修复切片（XS）：pre-commit 对 state/mandate.md 的 staged diff 做
「仅收紧」人审提示，或钉其 sha（每次业主确认修订后重钉，同 ledger 钉协议）。

---

## G-06 ledger sha 钉的更新协议：工作副本钉 + fail-open + 幻钉事故链

**陈述**：tests/test_web_terminal_data.py:1560 钉 `runs/ledger.jsonl` 的
LF 归一 sha256（ec6d2892…）。更新协议仅存在于注释链（每次 re-pin 附
「verified via git diff (numstat n/0) before re-pinning」手记，2026-08-30 起
14 段）。三条隐藏不变量支撑其正确性，**全部无机制**：

1. **「re-pin 时工作副本==HEAD」**——轮 165 幻钉实证：2026-11-16 的 re-pin
   （42bd3d5a）覆盖了**并行会话未提交的工作副本行**（reddit_sentiment ts
   2026-11-16T10:42:10Z），该行写入会话从未落库，行随后消失 → 钉再次爆红 →
   2026-11-17 三重定性后钉回已提交真相 ec6d2892（tests 注释 :1547-1559 全文在案）。
   `git log -- runs/ledger.jsonl` 末触点=003906a3e5（2026-10-10）——即 11-16 与
   11-17 两次钉更新**都与任何 ledger commit 解耦**，「钉更新须与 append 同
   commit」既非实际协议也无机制（协议实为「验证 diff 后择机重钉」）。
2. **钉的 fail-open**：`if not ledger.exists(): return`（:1478-1479）——ledger
   一旦缺失（被误 gitignore / 换机漏 clone），门**静默通过**。且注释自称
   「the gitignored ledger」是**文档腐烂**：`.gitignore` 无 ledger 条目
   （check-ignore rc=1），`git ls-files runs/` 含 ledger.jsonl，CONTRIBUTING §2
   明言 tracked——tracked 事实与钉注释矛盾，恰好掩蔽了 fail-open 的危险性。
3. **LF 归一（:1485-1487）隐藏纯换行重写**：全文件 CRLF↔LF 翻转不改变 digest
   （平台稳定性的代价）； Weekly `ledger_spot_check`（monthly_review.py:501）是
   无状态抽查（JSONL 可解析+config_committed-before-result 顺序），**检测不了
   行数缩/前缀变**——runbook `:224` 那一行处置矩阵的触发者只能是人眼+钉。

**裁决**：**真底线被破（需修）**——幻钉是已发生一次的真实事故（被手工纠正，
审计链无损是运气+纪律的乘积）。严重度：**M-H**（ledger 是反泄漏大厦的根审计面）。
**修复切片**（S）：(α) re-pin 时同一提交内断言
`git diff --numstat -- runs/ledger.jsonl` 为空（工作副本==HEAD）——把轮 165 的
手工三重定性机械化；(β) 钉测试把 `return` 改为对 tracked 文件缺失硬红
（`git ls-files` 确认 tracked 后缺失=红）；(γ) 注释链补一行「ledger is tracked,
not gitignored」修文档腐烂；(δ) 可选：钉行追加 rows 单调下界（注释链已记每次
行数，机器可查）。

---

## G-07 comment_hygiene_whitelist.json：位置豁免的积垢与后门

**陈述**：R2/R5 豁免键是 `path:line` **位置键**——guard 在规则命中后查
`key in wl["r2_bare_pass"]`（comment_hygiene_guard.py:375-377/:384-387），即
**该行号上将来落下的任何新违例都会被静默豁免**。往白名单加条目/往
`scan_excludes` 加文件/上调 `r6_max_continue_on_error` 三条路全部绕过 R1-R6，
对白名单自身的唯一守卫是 test_repo_whitelist_anchors_exist——只验证**文件存在**
（行号漂移不红）。

**实证（积垢已发生）**：whitelist 四条 market.py 条目（:132/:246/:494/:541）
自注「whitelist keeps the guard green **until then**（Fix owned by the
engineer-1 merge）」；轮 173 修复已落地——sed 实测四行现均为
`except Exception:  # noqa: BLE001 — <reason>` 带披露形态（R2 本就不再触发），
extract.py:84 的 pragma 现已带 reason 后缀——**五条临时豁免在修复落地后从未
清偿**，全部成为休眠位置雷：未来任何 bare pass 恰好落在这些行号即静默豁免。
`_readme` 契约「re-verify before removing」无机制承载且已被违反（修复后无人
重验清偿）。

**模型**：豁免函数 E(path,line,t) = (path:line ∈ WL)——与行内容语义无关。
条目登记时 E≈语义（审计时点对准），随代码上移漂移，E 与语义脱钩后即成
永久后门。防失控规矩=0（加条目无 owner 门、无上限、无过期）。

**裁决**：**真底线被破（需修）**。严重度：**M**（后门当前休眠但结构敞开，
且积垢先例证明「临时」会变「永久」）。**修复切片**（S）：白名单键升级为
`path:line:expected_snippet`（或旁挂 snippet 表），test_repo_whitelist 断言
现场行含 snippet，否则红=强制重验/清偿；本轮先清偿 5 条休眠条目。

---

## G-08 双零提交惯例（state numstat 删 0 改 0=纯增）为何是底线+零机制

**陈述**：轮报文化把「numstat n+/0-」作为验收语言（handoff 各轮 evidence 行）。
其底线地位来自两个未明说依赖：(a) state 行是**引用目标**——锚（file:line 指向
runbook/handoff 的行号）、KNOWN_BAD 的 src_line、轮次勘误链、lessons 块 id
（month#n）全部按行/按字节定位，删除或改写既有行=无声失效他人引用；(b) 手记
审计语义——handoff 是「history, not a scratchpad」（append_lessons docstring）。
机制检测：**零**（G-01 已证）。

**裁决**：**真底线（纪律承载）**，与 G-01 同根同修复切片。近期实践健康
（2026-12-01 起 state/ 零删除提交）。严重度：**M**（合并入 G-01 计）。

---

## G-09 门禁运行在工作副本而非 HEAD：幻钉的机制根源

**陈述**：所有 live 钉（ledger sha、anchor 基线、comment 卫生）对**工作副本**
求值。隐含不变量「跑门时会话的工作副本==HEAD」无机制保证——并行会话的未提交
改动即制造幻红/幻绿；轮 165 幻钉是该类的已实伤实例（re-pin 会话钉住了**另一个**
会话工作副本里的行）。push 时序纪律（「本批提交后执行 push」，轮 160-167 诚实
边界注记）与 publish_site_local.py 的竞态门（ls-remote tip≠HEAD → rc=2 绝不
force）只在 site lane 有机制，main lane 无。

**裁决**：**真底线（已被实伤一次）**，与 G-06(α) 同修复切片：重钉/跑 live 门
前机械断言相关文件工作副本==HEAD。严重度：**M**。

---

## G-10 KNOWN_BAD 钉与「handoff 上方零插入」的未成文耦合

**陈述**：test_anchor_guard 的 KNOWN_BAD 以 (src, src_line=2922/2936) 坐标钉住
handoff 两个存量 lost 锚。该坐标有效**依赖**：handoff.md 前 2936 行内永不发生
行数变化——即 lessons 追加只在 EOF（成立，append_lessons 用 open("a")）、数字
重钉全为平衡形（成立，G-01 实证）、runbook 侧锚可自由重钉而 handoff 侧不可的
**不对称**从未成文。任何「把 digest 预渲染到 handoff 顶部/中部」的未来改动会
爆红——检测存在（好事），但约束本身（「handoff:≤2936 行数冻结」）隐含在测试
夹具里而非任何章程文本。docstring 已部分自注（「live in the append-only
handoff (旧条目零回改 red line)」）。

**裁决**：**真底线已证**（耦合存在且被钉间接守护）；严重度：**L**（一次爆红
即暴露，修复=在 test docstring/runbook 补一行成文）。归档价值：它演示了
「钉即检测」如何替代机制——检测有，成文无。

---

## G-11 AGENTS.md ≡ CLAUDE.md 字节恒等：双读者面零校验

**陈述**：CLAUDE.md 头注规定 AGENTS.md 是其字节级拷贝（Claude Code 读 CLAUDE.md，
Codex 系读 AGENTS.md）。实测今日恒等成立（`git hash-object` 两者同为
ceec0f9273e3…）。机制校验：零（pre-commit 两 hook 均不查；workflows 无相关步）。

**反例**：只改 AGENTS.md 一处 Forbidden 条目→两份宪法静默分叉，两个 agent 面读到
不同底线，且锚定 AGENTS.md 的任何治理引用（本报告即一）指向与实际生效规则
不符的文本。

**裁决**：**真底线（纪律承载）**。严重度：**L-M**（宪法分叉属最高杠杆面之一，
但触发需显式提交、事后可见）。修复切片（XS）：pre-commit 增一行断言
`git hash-object CLAUDE.md AGENTS.md` 相等。

---

## G-12 「current.md 顶部条=最新世界状态」的 prepend 语义

**陈述**：会话协议第一步「读 state/current.md」的正确性依赖一个未成文布局
不变量：新条目**插在顶部**（prepend），顶部 active 条即当前世界状态。实证：
current.md 首部=12-10 轮 180，向下递减到 11-06，尾部存 2026-08-03 条
（531KB 全史累积、从不修剪）；轮 167 rollback 手记自证其反向操作形态：
「current 顶部条回退=**手工删除插入** 3 行旧轮 166 条原样在位零回改」——即
current.md 被**裁定豁免**于 append-only（允许顶部插入+删除错误插入），与
handoff 的 EOF 纯增截然不同。两文件同为 state/ 却适用相反的写入几何，
「append-only 面」的范围划分（handoff/backlog=是，current=否，blockers=重写
豁免[轮 99 全量重写+已解除区划线]）从未成文——mandate「永不为：append-only
面回改」中的「面」字边界全靠惯例。

**裁决**：**真底线已证（范围划分未成文）**。严重度：**L**（布局今天健康；
风险=新 agent 把 current 当 handoff 式追加到尾部，或把 handoff 当 current 式
顶部改写——两者都会破坏读序/锚坐标，后者有钉兜底、前者无）。修复切片（XS）：
在 state/ 四件套各自头注补一行写入几何声明（顶部 prepend/EOF append/重写豁免）。

---

## G-13 「轮 N」编号是双系列：裸轮号引用跨 lane 歧义

**陈述**：handoff/blockers/测试注释中的「轮 N」至少存在两个独立编号系列：
web lane（handoff 头部「## 2026-10-06 (轮 195-212)」、ledger 钉注释
「round 248b / 2026-10-10」）与 ops lane（blockers「轮 99/2026-09-21」、
「轮 120/2026-11-06」、handoff「轮 165/2026-11-16」→「轮 180/2026-12-10」）。
单系列假设下时间序矛盾（248@10-10 早于 165@11-16），故 ≥2 系列成立。裸
「轮 N」跨 lane 引用需要语境消歧；轮 167 勘误批（⑬→㉜、『handoff 轮 163』→
轮 164）已为个别混用付过勘误成本。

**裁决**：**表面底线（可违，勘误文化兜底）**——成本是每次跨 lane 引用必须带
日期/lane 语境，勘误先例显示偶发混用可修；无静默正确性破坏路径（引用错误会被
实读核对发现）。建议（非必修）：轮次引用成文规范「轮 N（lane，日期）」。

---

## 1. 裁决分布汇总

| # | 不变量 | 裁决 | 严重度 |
|---|---|---|---|
| G-01 | state 回改零容忍无机制（有效规则=三豁免分类，未成文） | **真底线被破（需修）** | M |
| G-02 | 纯数字重钉语义保持（hint 子串验证三反例全 hit） | **真底线被破（需修）** | M |
| G-03 | guard 四值恒定≠内容正确（六类检测不到） | 表面底线（元判读需业主区知悉） | L-M |
| G-04 | 引擎永不写 state/（唯一豁免 append_lessons，三层实证） | 真底线已证 | L |
| G-05 | mandate 只紧不松=纯纪律 | 真底线（机制缺位） | L-M |
| G-06 | ledger 钉协议（幻钉已实伤+fail-open+文档腐烂） | **真底线被破（需修）** | M-H |
| G-07 | 白名单位置豁免积垢（5 条休眠雷实测在案） | **真底线被破（需修）** | M |
| G-08 | 双零提交惯例（引用完整性依赖，零机制） | 真底线（并入 G-01 修） | M |
| G-09 | 门禁=工作副本求值（幻钉机制根源） | 真底线（已实伤，并入 G-06 修） | M |
| G-10 | KNOWN_BAD×handoff 上方零插入耦合 | 真底线已证（钉兜底，成文缺） | L |
| G-11 | AGENTS≡CLAUDE 字节恒等零校验 | 真底线（纪律承载） | L-M |
| G-12 | state 四件套写入几何划分未成文 | 真底线已证（布局健康） | L |
| G-13 | 轮号双系列歧义 | 表面底线（勘误兜底） | L |

**分布**：13 条不变量——真底线被破（需修）4（G-01/02/06/07）；真底线已证
（含纪律承载）7（G-04/05/08/09/10/11/12）；表面底线 2（G-03/13）。

## 2. 被破项修复切片清单（按杠杆/成本排序，均 S 或 XS）

1. **G-06(α)+G-09**：re-pin 与 live 门运行前的「工作副本==HEAD」机械断言
   （`git diff --numstat -- runs/ledger.jsonl` 为空）——直接消灭幻钉类事故。
2. **G-07**：白名单键附 expected_snippet + 测试断言现场行匹配 + 清偿 5 条休眠
   条目（market.py×4、extract.py:84）。
3. **G-02**：anchor_guard hint 验证加「窗口内词面唯一性」断言（多出现→semantic
   待人审），一行级改动+测试。
4. **G-01+G-08**：pre-commit 第三 hook 对 state/*.md 断言删=0（数字重钉批以
   提交消息标记豁免）。
5. **G-11**：pre-commit 一行断言 CLAUDE.md/AGENTS.md blob 相等。
6. **G-04**：hermetic 测试钉「scripts/ 对 state/ 的写路径恰=append_lessons」。
7. **G-06(β/γ)**：ledger 缺失改硬红；修「gitignored」腐烂注释。
8. **G-05/G-12**：mandate sha 钉（业主修订时重钉）+ state 四件套头注写入几何
   声明。

## 3. 方法附记

- 反例执行环境：仓库外 `%TEMP%` 目录、`python -I`，零仓库写入；G-02 三例在
  真实 SEMANTIC_SCOPE 对上复现（`scoped prose-shadow: hit`）。
- git 史证据全部来自本仓 `git log --numstat` 可复现命令，命令见各节。
- 本报告唯一产出文件；state/ 既有文件零写入；零代码改动。
