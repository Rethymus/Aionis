# G-02 guard 语义强化设计稿 — anchor_guard hint 验证的三反例应对

- **日期**：2026-12-11
- **性质**：纯设计文档（零代码改动；唯一新文件=本文）。实现切片另行立项。
- **输入**：
  - `reports/audits/2026-12-10-hidden-invariants-governance.md` G-02 节（:77-111）+ 修复切片清单第 3 条；
  - `scripts/anchor_guard.py`（判定内核 ANCHOR_RE/SEMANTIC_SCOPE/verify_anchor:235-287）；
  - `tests/test_anchor_guard.py`（11 用例，含 live pin `test_repo_anchor_baseline`）；
  - `tests/test_property_anchor_semantics.py`（PBT-41，窄命题 P1-P4 + 三反例盲区声明）；
  - `reports/design/2026-12-10-pbt-registry-draft.md` PBT-41 条目（【半钉】）。
- **红线遵守**：guard 既有 owner 红线全部原样保留——纯 stdlib（`ast`/`tokenize` 均为 stdlib，零新依赖）、diagnose-only（`--fix` 仍拒绝写）、fail-soft（`--strict` 仍只看 drifted/lost）、SEMANTIC_SCOPE 白名单批迁制（本设计不扩白名单，不为迁而迁）。

---

## 0. 现状事实底座（2026-12-11 实测）

对真实双账本（DEFAULT_SOURCES）实跑 guard 的测量值，是后文所有论证的数据基础：

| 量 | 实测值 | 说明 |
|---|---|---|
| explicit 锚 | **154** | =152 hit + 2 lost（KNOWN_BAD 冻结债 handoff:2922/:2936）。任务书写的「152」即 hit 面 |
| hinted 锚 | **58** | 带 `(…)` hint 注记；其中 **45 个落在 SEMANTIC_SCOPE 对**（7 个全名 + 38 个短名 basename 解析后入对，即 hint 真正被消费的面），另 13 个 hint 为 scope 外装饰性（解析后忽略，行为=v1） |
| span 锚 | 40（其中 13 带 hint） | `:N-M` 形态 |
| bare `:N` | 604 | counted-not-verified，本设计不动 |
| 判定耗时（暖态） | **index_repo 3.657s + verify 0.065s ≈ 3.72s** | 任务书引「guard 现 0.326s」与今日树不匹配：差异全部在 `index_repo` 全树走查（树增长、Windows walk），**判定内核本身 65ms/154 锚**。本设计只动 verify 侧，不碰 index 侧（index 降耗是独立议题，见 §8 风险表 R5） |
| .py 目标 | 112/154 锚指向 .py，27 个不同文件 | AST 方案的适用面与缓存代价基础 |

**判定函数现状**（anchor_guard.py:272-287，scope 对内）：
`V(anchor) = in-bounds ∧ (∀h∈hints: h 是 window 原文的子串)`。
G-02 已证 V 是语义保持 S 的必要非充分条件——词面保留 + 实体更换/位移的变换全部满足 V 而违反 S。

---

## 1. 三反例逐一的检测机制

### 1.1 反例①：散文影子（prose shadow）

**形态**：hint 词面命中的行是注释/散文/docstring 而非代码符号行；行号已死但窗口含词面 → 判 hit。

**检测机制（候选对比）**：
- **token 级（推荐，L2 主案）**：对目标文件做 `tokenize`，把窗口内每次词面出现归类到 token 类别——`COMMENT` 类出现**永不计数**为代码出现；`STRING` 类计为 string 类出现；`NAME`/关键字经 `ast` 的 per-line 符号表交叉验证计为 symbol 类出现。注释影子因唯一归属 COMMENT 类 → 代码出现数=0 → semantic。
- **AST 级（纯标识符绑定，被实测否决为单独方案）**：只认 `Name`/`FunctionDef`/`arg`/`Attribute`/`alias` 节点。实测发现**现账本 17 个 hint 词面会误杀**——`monthly_review.py:1112-1113(prediction)` 指向的是代码里的字符串字面量 `"prediction:"`（解析标记本身），`scripts/monthly_review.py:2050(propose)` 指向 `"--propose"`：这些 hint 刻意锚在 STRING 常量上，是诚实的。纯 AST 绑定对这份账本不可用；**AST 必须与 STRING 常量类并集使用**（§2 统一内核）。
- **纯子串+注释剔除（heuristic）**：剥离注释行后数出现。可用但比 tokenize 粗（无法区分 docstring 与字符串字面量，且多行字符串拼接会误伤），不推荐。

**精度提升论证**：影子反例的本质是「词面出现位置不携带代码性证据」；token 类别是 stdlib 内可得的最强代码性证据（COMMENT 由 lexer 显式标注，无歧义）。已知残差：**标识符形 hint 的 string 影子**（如窗口内某字符串字面量恰好含该词面而真符号在别处）仍判 hit——string 类出现按现账本语义必须计数（否则 17 处诚实锚误杀），此残差如实声明，L3 内容基线覆盖。
**误报风险**：若 STRING 类不计数 → 17 个词面当日误杀（实测数，§1.1 已述）；本设计取 STRING 计数 → 当日新增误报=0（§2 复核）。docstring 提及仍计数（docstring 是 Expr-Constant，属 STRING 类）→ docstring 影子是 L2 声明残差。
**性能影响**：tokenize+ast.parse 按目标文件缓存（lines_cache 同级），27 个不同 .py 目标一次性解析；最贵单文件 monthly_review.py（约 2700 行）ast.parse 实测量级 10-20ms，全量 ≤0.1-0.3s，verify 侧预算（≤1s）内宽裕。
**实现切片**：M（token/AST 混合内核 + 缓存 + 误杀回归钉）。
**分级覆盖**：L1 ✗（影子=唯一出现，不触发唯一性降级）；**L2 ✓**；L3 ✓。

### 1.2 反例②：span 内实体换位（swap / 错行）

**形态**：`:N-M(a, b)` 的窗口吞掉整个区间，两 hint 各自「窗口内任意行出现」即 hit；两实体换行/`return` 词面搬进另一函数体同样绿。

**检测机制（L2：hint↔行绑定，非窗口存在性）**：
每个 hint 必须绑定到 span 内**具体的行**（经 §1.1 的 token 类判定找到该词面的出现行），多 hint span 要求绑定行序列**按 hint 书写序单调不减**（同线共存允许相等，如 `:1274(LLM, --propose)` 双词面同线）。
- 换位反例：实体 a 从行 1 移到行 5、b 从行 5 移到行 1 → 绑定行序列（5,1）非单调 → semantic。
- `return card` 词面搬进同 span 另一函数体：`def foo` hint 绑定行仍在原位（FunctionDef 节点行），`return` 绑定行漂移 → 若破坏单调序 → semantic；若 span 内符号整体搬出 → 缺席 → semantic。
- 单 hint span 的多行绑定（同词面在 span 内多行出现）按反例③唯一性规则处理，不按本条。

**精度提升论证**：把判定从「集合包含」（∀h∈window）升级为「序保持的逐行指派」，正好补上 G-02 模型里缺失的自由度——窗口内行级重排。单调不减（允许相等）是能通过现账本全部 13 个带 hint span 的最弱序约束（实测复核：全部多 hint span 的现绑定行序单调）。
**误报风险**：行级重排中**恰好保序**的合法重构（如整段函数体下移但 hint 相对序不变且数字被同步重钉）不红——这是期望行为（数字重钉+保序=语义保持，无需人审）；真正会误红的是 hint 书写序与实际行序本就颠倒的历史锚——实测现账本 0 个（单调复核通过），故当日新增误报=0；但**未来新锚若倒序书写 hint 会立即红**，属可接受的约束收紧（hint 按行序写）。
**性能影响**：绑定行查找在 §1.1 的 per-line 符号/常量表上完成，表按文件缓存，边际成本 ≈0。
**实现切片**：M（与 §1.1 共享内核；增量=多 hint 指派+单调断言）。
**分级覆盖**：L1 ✗（换位保存在性）；**L2 ✓**；L3 ✓。

### 1.3 反例③：同词面错钉（same-lexical mis-pin）

**形态**：窗口内同词面出现 ≥2 次时，重钉到错误出现处与正确处判决无差别——纯数字重钉协议（轮 172，57 锚 ANCHOR_RE 驱动仅动数字）依赖「恰好钉到同一语义出现」这一未验证前提。

**检测机制（L1：唯一性要求，audit 修复切片原文的精确化）**：
hint 必须在窗口内**恰好一次代码性出现**：
- 出现次数按**词边界感知**计数（`(?<![A-Za-z0-9_])lexeme(?![A-Za-z0-9_])`），不用裸 `str.count`——实测差异案例：`monthly_review.py:1029-1036(prediction)` 的第 2 次裸子串命中在更长标识符 `reconcile_predictions` 内部，词边界计数后该锚当日保持唯一（裸计数会把误报面从 4 锚扩到 5 锚，且把「包含关系」误当「二次出现」）；
- 唯一（=1）→ hit；**多出现（≥2）→ 降级 `semantic`**，detail 串带歧义标记（如 `ambiguous: hint 'return' occurs 4x in lines 1482-1505`），与人审路由区分于缺席型 semantic；
- 出现数=0 → 既有 semantic（缺席型）不变。

**精度提升论证**：直接消灭「多出现窗口内重钉无差别」——错误重钉落点若与正确落点同窗口，唯一性检查使窗口本身进入待审态，重钉批必须先消歧（改 hint 更具体词面或收窄 span）才能回绿。与 audit 备选切片「重钉批 diff 断言『仅数字 token 变化』做成 guard 子命令」互补（judge 级 + batch 级双层防线，后者列为 L1-β 可选补充，S）。
**误报风险**：**当日即有 4 锚 / 5 词面触雷**（实测，§2 迁移表）——这不是误报而是「历史诚实锚在更强判据下暴露歧义」，处置=语义勘误批（§2），不是判据放松。设计上明确：歧义降级进 `semantic`（fail-soft），`--strict` 不因它红，硬门禁仍属业主决定（v2 边界不动）。
**性能影响**：per-hint 一次边界正则扫描窗口文本，65ms 总判定面增量 <1ms，可忽略。
**实现切片**：S（判定行数级改动 + 4 个单元钉 + PBT P7）。
**分级覆盖**：**L1 ✓**；L2 ✓（bound 唯一，同一规则在分类内核上自然成立）；L3 ✓。

### 1.4 反例 × 分级覆盖矩阵

| 反例 | L1 唯一性 | L2 token 级绑定 | L3 内容基线 |
|---|---|---|---|
| ① 散文影子 | ✗（单出现不触发） | **✓ COMMENT 类不计** | ✓ |
| ② span 换位 | ✗（存在性保持） | **✓ 单调逐行绑定** | ✓ |
| ③ 同词面错钉 | **✓ 多出现→semantic** | ✓ | ✓ |
| （外延）G-03-6 同形状整文件重写 | ✗ | ✗ | **✓ 唯一覆盖者** |

---

## 2. 统一判定内核（L1/L2 共享骨架，一次设计两段落地）

为避免 L1、L2 两次重写判定函数，内核按一个骨架设计、两段启用：

```
V'(anchor) = in-bounds
  ∧ ∀h∈hints: code_occurrences(h, window) == 1        # L1 段即生效
  ∧ 多 hint 时: 绑定行序列按书写序单调不减（允许相等）   # L2 段启用
code_occurrences(h, window):
  对 window 原文做词边界感知扫描得候选位置；
  每个候选位置与该文件的 tokenize token 流按 (line,col) 交集归类：
    COMMENT → 不计（反例①）
    STRING 常量 → 计（现账本 17 词面依赖此类，含 docstring）
    NAME/语句关键字（经 per-line ast 符号表交叉验证）→ 计
```

**实现要点（来自实测教训，写进实现任务验收面）**：
1. **多行字符串拼接归属陷阱**：隐式串联的隐式字符串常量（如 `:1029-1036` 的跨行 append）若按 AST `end_lineno` 摊派到每一行，会把单出现误判成 7 行绑定（实测复现）。出现计数必须以 **window 原文 + token 位置交集**为准，禁止按 AST 节点行区间摊派。
2. **`def X` 形 hint**：剥 `def ` 前缀后按标识符查 FunctionDef 名（现账本 3 处）。
3. **hint 语法保持 ASCII**：ANCHOR_RE hint 字符集 `[A-Za-z0-9_ .,()/\-]` 不动——全角文本（如 `"（p="`）**不能**写进 hint，§2 迁移候选词面均已按此校验。
4. **status/detail 语义**：歧义降级复用 `STATUS_SEMANTIC`（五态模型不变），仅 detail 串区分 `ambiguous` vs 缺席；`--strict` 行为零变化。
5. **scope 门不动**：一切新判定仍在 SEMANTIC_SCOPE 对内生效；scope 外 13 个装饰性 hint 锚与全部无 hint 锚行为逐字节不变。

---

## 3. 分级方案（工作量 / 风险 / 收益）

| 级 | 内容 | 切片 | 工作量 | 风险 | 收益 | 当日误报 |
|---|---|---|---|---|---|---|
| **L1** | 窗口内词面唯一性（词边界感知计数，多出现→semantic+歧义标记）；可选 L1-β：重钉批「仅数字 token 变化」diff 断言子命令 | S（+β 另 S） | 0.5-1 天 | **低**（判定面 65ms 增量<1ms；唯一行为变化=4 锚降级，勘误批可控） | 消灭反例③；落地 audit 修复切片清单第 3 条 | 4 锚（历史歧义暴露，勘误批消解） |
| **L2** | token 级出现分类（COMMENT 剔除/STRING 计数/NAME 交叉验证）+ 多 hint 单调绑定；§2 内核全量启用 | M | 2-3 天 | **中**（陷阱：纯标识符 AST 绑定会误杀 17 词面——必须 STRING 并集；多行常量摊派陷阱——必须 token 位置交集） | 消灭反例①②③全部 | 0（与 L1 同一降级集，实测收敛） |
| **L3** | 内容基线：hint token 内附短 hash（如 `file:123(hint,ab12cd)`，charset 兼容）或 sidecar 注册表（键=(src,src_line,target,start)，值=窗口内容规范化 sha256）；重钉协议随之扩展为「数字+hash 同步重钉」 | L | 3-5 天 + 业主门 | **中-高**（锚语法/重钉协议变更=owner sign-off；58 个 hinted 锚需 hash 播种批；合法行内编辑引发勘误churn——需规范化 hashing 缓解） | 唯一覆盖 G-03-6 同形状重写 + docstring 影子；判定最强 | 取决于规范化强度 |

**推荐序：L1 → L2 →（L3 挂起，业主点名才启动）**。
理由：
- L1 是 audit 已点名的修复切片（「一行级改动+测试」的精确化版），S 成本即时封死重钉无差别这一**已实伤路径**（轮 172 依赖未验证前提）；
- L2 与 L1 共享骨架，L1 落地后 L2 是同内核的分类段启用 + 换位/影子的 PBT 验收（§5），不产生二次重写；
- L3 的收益面（G-03-6、docstring 影子）在 G-02 三反例之外，代价是**锚语法与纯数字重钉协议的破坏性扩展**——协议变更必须业主明示，且 G-03 已裁定该类为「表面底线、元判读需业主区知悉」而非需修红线。不为迁而迁。

---

## 4. 兼容性约束

### 4.1 既有锚的迁移成本（任务书「152 显式锚」问题）

**实测结论：不需要重钉的锚 = 150/152（hit 面）+ 2 KNOWN_BAD（不动）**。唯一行为变化面是 SEMANTIC_SCOPE 对内 45 个 hinted 锚中的 **4 个**：

| 账本位置 | 锚 | 触雷词面（窗口内出现数） | 迁移候选（owner 勘误批定夺，均为 ASCII 合法词面） |
|---|---|---|---|
| runbook:362 | `scripts/monthly_review.py:1482-1505(def parse_bounded_answer, return)` | `return` ×4 | 删 `return` token（`def parse_bounded_answer` 已唯一钉住实体），或换 `p-not-numeric`（`:1499` reason 串，实测窗口内唯一；注意 `format-miss` 在该窗口 ×2——`:1486` docstring 提及 + `:1505` 代码，恰为 §1.1 docstring 残差的活例，不可用作词面） |
| runbook:403 | `scripts/monthly_review.py:1051-1125(def reconcile_predictions, return)` | `return` ×2 | 删 `return` token（`def reconcile_predictions` 已唯一；span 内 `lines_out`/`records` 均 ≥2 次不可用） |
| runbook:869 | `monthly_review.py:1112-1113(prediction)` | `prediction` ×2（两行均为 `"prediction:"` 串） | 收窄为 `:1112(prediction)`（该行词边界唯一），或换 `claim`（`:1113` 上的 Name，窗口内唯一） |
| runbook:931 | `monthly_review.py:1086-1090(overdue)` | `overdue` ×2（1086 赋值 + 1090 f-string 表达式） | 收窄为 `:1086(overdue)`，或换 `pending outcome`（`:1087` 串，唯一） |

- 其余 41 个 scope 内 hinted 锚：新判据下逐锚复核**全部保持 hit**（词边界计数 + token 分类实测通过）；
- 13 个 scope 外装饰性 hint 锚、其余无 hint 锚、604 bare、2 KNOWN_BAD：**行为零变化**；
- 迁移批性质：**hint 词面重写≠纯数字重钉**——轮 172 的 ANCHOR_RE 驱动仅动数字协议不覆盖 hint token，本批是新批型「hint 重钉批」，须按勘误批纪律走（逐锚附实测注记），**不得**借数字重钉工具顺手改。

### 4.2 锚行号语法保持

- ANCHOR_RE/BARE_RE/hint 字符集**一字不动**；L1/L2 不引入新锚语法（L3 的 hash-in-token 才动语法，故挂起）；
- 纯数字重钉协议**保持兼容**：数字重钉后 hint 不变，新判据对重钉前后窗口的判定在「词面唯一」前提下逐值恒定（PBT P2 推广，§5）——即数字重钉仍然只动数字；
- 勘误批 4 锚的行内 hint 重写不移动行号（同行内 token 替换），runbook/handoff 既有坐标零位移，KNOWN_BAD 的 handoff:2922/:2936 钉不受扰动（handoff 零触碰）。

### 4.3 tests/test_anchor_guard.py 既有钉不回退（逐用例复核）

| 用例 | L1/L2 下判定 | 依据 |
|---|---|---|
| test_parse_and_verdicts / ambiguous / strict_exit_codes / fix_diagnose_only | 不变 | 无 hint，判定路径未触及 |
| test_semantic_hint_hit_and_drift | 不变 | `:1-2(def render_card, return)`：`return` 窗口内 1 次、绑定行 2；`render_card` 绑定行 1 → 单调 → hit；缺席臂 → semantic 不变 |
| test_hint_ignored_outside_scope / short_form_hint_outside_scope | 不变 | scope 门未动 |
| test_scope_key_resolves_short_form_hints | 不变 | `:2(return)` 窗口单行 1 次 → hit；错符号臂 → 缺席 semantic 不变 |
| test_hint_syntax_parsing | 不变 | 语法层零改动 |
| **test_repo_anchor_baseline（live pin）** | **依赖 §4.4 时序** | `semantic==0` 断言在 4 锚降级后会红 |

PBT 模块 P1-P4：合成窗口内 hint 均按构造唯一（filler 词面族与 hint 词面族不相交，实测构造复核），**L1/L2 下 P1-P4 逐条保持绿**——窄命题不回退，只扩不破。

### 4.4 live pin 的落地时序（业主通知点②的前置）

- **时序 A（推荐）**：勘误批先行——owner/勘误会话按 §4.1 表改 4 锚 hint → guard 现判据下仍全 hit、pin 绿 → 再落 L1/L2 → pin 继续绿，`semantic==0` 断言**零改动**。
- **时序 B（备选）**：判据先行——L1 落地当日 4 锚降级，`test_repo_anchor_baseline` 的 `semantic==0` 需临时改为冻结 4 锚 known-ambiguous 基线（仿 KNOWN_BAD 形态），勘误批清偿后收回为 `==0`。改动两次、churn 更大，仅当业主要求 guard 立即升级时用。

---

## 5. 与 PBT 模块的联动（窄命题 → 全命题）

`tests/test_property_anchor_semantics.py` 现状：P1-P4 钉「纯数字重钉保判定」，三反例在 docstring 里声明为 **INDISTINGUISHABLE 盲区**。升级后的扩展（同一模块内新增属性，P1-P4 原样保留作回归面）：

| 新属性 | 生成器变异算子 | 断言（升级后判据） | 启用段 |
|---|---|---|---|
| **P7 唯一性降级**（L1 验收） | 在窗口内注入第 2 处同词面代码出现（新赋值行 `x = <hint-lexeme>-ish` 或重复调用行） | 判定=semantic 且 detail 含 ambiguous 标记（与缺席型区分）；唯一化后（删注入）回 hit | L1 |
| **P5 影子可检出**（L2 验收） | 在 stale 行号处插入仅含 hint 词面的**注释行**（`# see run_propose`）；对照臂：同词面 STRING 行 | 注释臂=semantic（COMMENT 不计）；STRING 臂=hit（STRING 计数，防 §1.1 的 17 词面误杀回归） | L2 |
| **P6 换位可检出**（L2 验收） | 双实体 span 窗口施加交换算子（两实体行互换 / `return` 词面搬入 span 内另一 def 体） | 判定=semantic（单调绑定被破坏）；保序位移+数字同步重钉臂=hit（P2 语义的 L2 推广） | L2 |
| **P8 重钉保判定·全判据** | 现 P2 的插入族叠加 P5/P6/P7 算子（数字重钉不变） | 数字节内重钉前后判定恒等（round-172 修复形在新判据下仍畅通） | L1+L2 |

配套文档动作（实现任务内完成，非本设计范围）：
- 模块 docstring 的 HONEST BLIND SPOTS 段从「三反例 remain INDISTINGUISHABLE」改写为「三反例已可检出；残差=标识符形 hint 的 string 影子 / docstring 类提及 / G-03-6 同形状重写（L3 域）」；
- PBT-41 注册表条目状态推进：【半钉】→【已钉（L1/L2 段）】，残差段指向 L3 挂起项；
- 新增钉的 derandomize 走 tests/conftest.py 既有 H6 兼容 profile，机制同现状。

---

## 6. 工作量与风险汇总表

| 切片 | 规模 | 依赖 | 主要风险 | 缓解 |
|---|---|---|---|---|
| L1 判据（唯一性+歧义降级） | S | §4.4 时序定案 | 4 锚当日降级红 pin | 时序 A 勘误先行；或时序 B 冻结基线 |
| §4.1 hint 重钉勘误批（4 锚） | XS | 业主过目候选词面 | 词面选错（非唯一/含全角） | 每词面按词边界计数预验（本设计已预验 4 个候选） |
| L1-β 重钉批 diff 断言子命令（可选） | S | 无 | 与既有 diagnose-only 红线交互（只读报告，无写） | 沿 --fix 拒写先例，纯报告 |
| L2 token 分类内核 | M | L1 | 纯标识符 AST 绑定误杀 17 词面；多行常量摊派伪多出现 | §2 两条例证化实现要点 + P5 STRING 对照臂钉死 |
| L2 单调绑定 | （并入 M） | L2 内核 | 未来倒序书写新锚红 | 锚书写规约加一句「hint 按行序」（runbook 微注） |
| PBT P5-P8 | S | L1/L2 分段启用 | 随机算子稳定性 | derandomize profile 沿用 |
| L3 内容基线 | L | **业主明示 opt-in** | 协议/语法破坏性变更、58 锚播种、勘误 churn | 挂起；启动前另立设计+业主门 |
| index_repo 降耗（独立议题） | S-M | 无 | 与本设计无关的树增长 3.66s | 缓存/剪枝另立项；预算论证以 verify 侧为准 |

## 7. 业主通知点

1. **4 锚 hint 重钉勘误批**（§4.1 表）：hint 词面重写超出纯数字重钉协议形状，属新批型，逐锚候选词面需 owner 过目后落（引擎只出 diff 提案，不落账本）。
2. **live pin 时序抉择**（§4.4）：时序 A（勘误先行，pin 零改动）vs 时序 B（判据先行，pin 临时冻结 4 锚基线）。推荐 A。
3. **semantic 状态语义加宽**：今后 `semantic` 覆盖「缺席 + 窗口内歧义」两型，detail 串区分；`--strict` 仍不因 semantic 退出的 fail-soft 边界**不变**，是否硬门禁歧义态仍待业主区（沿 v2 待决项）。
4. **L3 挂起项**：若业主需要 G-03-6 同形状重写覆盖，须明示启动——届时锚语法/重钉协议变更是破坏性协议变更。
5. **残差盲区**（L1/L2 后仍真）：标识符形 hint 的 string 影子、docstring 提及、G-03 其余五类（bare 不可检、CJK 路径锚隐形、扫描面仅双账本、scope 单对、同形状重写）——正典基线仍非内容审计替代品（G-03 元判读继续成立）。

## 8. 残余风险与开放问题

- **R1**：词边界计数对**跨行标识符**（隐式拼接、反斜杠续行）的窗口文本扫描是按原文行独立进行的——理论上可构造跨行词面分裂假阴性；实测现账本无此形态，PBT P7 生成器不生成该族（声明边界）。
- **R2**：STRING 类计数的残差（§1.1）是 L2 的**设计取舍**而非疏漏——把 STRING 剔除会让 17 处诚实锚当日红。若未来 hint 语法允许显式类别标注（如 `(str:prediction)`），可再收紧；本设计不扩语法。
- **R3**：单调绑定对**重排后合法重钉**（实体位移+数字重钉+hint 顺序不变）存在一型误红：hint 书写序与新行序颠倒的重钉批会被 P6 判红——处置同勘误批（重写 hint 顺序），发生面=新批纪律，量级预期极低。
- **R4**：4 锚勘误批若与轮 172 族数字重钉批同车提交，会混淆批型审计——规约：hint 重钉批独立提交、独立注记。
- **R5（正名）**：任务书预算「guard 现 0.326s ≤1s」在今日树上已因 index_repo 树增长失效（实测 3.72s）；本设计对 verify 侧增量 ≤0.3s（L2 满载），**但整 guard 的 ≤1s 预算需先解决 index 侧**（独立 S-M 切片：目录剪枝收紧或 index 持久化缓存），否则预算论证口径不一。此为测量事实澄清，不属 G-02 语义面。

---

*设计依据的全部实测数字（154 explicit/58 hinted/45 scoped/40 span/604 bare；verify 65ms；L1 降级集 4 锚 5 词面；纯 AST 误杀 17 词面；L1⊂L2 降级集收敛；13 带 hint span 单调复核通过；4 候选词面唯一性预验，含 format-miss ×2 反例否决）均于 2026-12-11 对工作树实跑 anchor_guard 内核与 ast/tokenize 分析脚本取得；脚本为一次性分析、未入库（零代码改动红线）。*
