# Web/TS 面减码二轮：B 批施工 + 复扫（增量方案）

- 日期：2026-12-11
- 上游：`reports/design/2026-12-11-deletion-plan-web.md`（一轮普查方案；A 批 14 文件已于
  fc25473b45 + b3b80e38ea 入史，−2101 行纯减，同数据快照页数 1511==1511 恒等）
- 性质：**B 批施工（B1+B2 高置信合并）+ B3/B4 自裁裁定 + A 批后复扫 + B' 批方案**。
- 本文件是本轮唯一新文档；未 commit、未 git add（工作区脏面见 §5）。

---

## 0. 基线实测（动工前，同 12-11 数据快照）

| 门 | 命令 | 动工前实测 |
|---|---|---|
| tsc | `cd web && npx tsc --noEmit` | **rc=0** |
| eslint | `cd web && npx eslint .` | **0 error / 36 warning**（全部 `no-non-null-assertion`，轮 173 在册折除集） |
| SSG 页数 | 清 `.next` 后 `pnpm build` | **N=1511**（exit 0；find out -name "*.html" 实测） |

页数口径遵守一轮方案 §5：**同数据快照前后对比，禁硬编码**（1421 为旧快照值）。本轮
N 于动工前当日实测（12-11 晚间终端刷新 fed1df601a 之后的数据面）。

---

## 1. B1 施工：PANEL_LABELS + PanelLabelKey union 双份合并（高置信）

一轮方案实比确认两视图 `:24-79` 区段逐字节相同（26 成员 literal union + 26 键 map）。

- **新建** `web/src/lib/panel-labels.ts`（62 行）：`export type PanelLabelKey` +
  `export const PANEL_LABELS`，内容逐字节取自原双份；头部注释说明「literal-keyed
  以过严格 `t(key)` union」的设计约束（原 data-health-view 注释原文保留）。
- `components/data-health/data-health-view.tsx`：删 ：22-79（58 行），+1 import。
- `components/api-docs/api-docs-view.tsx`：删 ：23-79（57 行），+1 import。
- 两视图消费面复核：`PanelLabelKey` 在两文件均仅被 map 声明使用；`PANEL_LABELS` 均
  仅用于 `labelKey = PANEL_LABELS[p.key]` → `labelKey ? t(labelKey) : raw`。迁移后
  类型结构不变，`t()` strict union 语义不变。

## 2. B2 施工：{var} 插值 helper 三份 → 单一 fmtTpl（高置信）

锚点 = 一轮方案指定：`atlas-divergence-prep.ts:20` 已导出的 `fmtTpl`（regex
`\{(\w+)\}` + 函数式替换器，单遍、替换值不做 `$` 语义解释）。未动该实现。

- `atlas-diagnostics.tsx`：删私有 `fmtTpl`（2 行注释 + 3 行函数）+ 1 空行；+1
  import（`./atlas-divergence-prep`）。净 −5。
- `atlas-claims-prep.ts`：删 `tf`（split/join 实现，7 行）；+2 行指引注释。净 −5。
- `atlas-claims.tsx` / `atlas-claims-charts.tsx`：import 改双行、**6 处调用点** `tf(` →
  `fmtTpl(`（claims 4 + claims-charts 2）、1 处 split 注释更新。净 ±0。

**行为等价证明**（零渲染字节变化的依据）：
1. 两实现差异仅：(a) `tf`=split/join 串行替换 vs `fmtTpl`=regex 单遍函数替换——
   对不含重复嵌套占位符的模板等价；(b) `tf` params `Record<string,string>` vs
   `fmtTpl` `Record<string, string | number>`（收窄处调用点传值本就全为 string，放宽安全）。
2. 全量实查受影响 dict key（dict-en.ts / dict-zh.ts）：`atlas.icpivot.n`、
   `atlas.icpivot.halves.note`、`atlas.forest.sesoi`、`atlas.forest.verdict`、
   `atlas.forest.context`、`atlas.diag.n`（+ zh 对称 6 条）——占位符全部 `\w+`
   （`{n}{start}{end}{v}{p}{n1}{r1}{n2}{r2}{t}`），无 tf 能替换而 fmtTpl 漏掉的形态。
3. 参数值面：月份 ISO 串、数字、判定词、`"—"`——均不含 `{`/`}`/`$` 模式；fmtTpl
   函数式替换器对返回值不做 `$&` 类解释，与 split/join 字面替换一致。
→ 对全部真实输入**逐字节等价**；regex 换实现属实现形态统一，非行为变更。

## 3. B3/B4 自裁裁定（判据：抽常量/合并净减为正 且 不改渲染字节，否则豁免）

| # | 项 | 裁定 | 依据 |
|---|---|---|---|
| B3 | recharts Tooltip `contentStyle` ×10（`{fontSize:"12px"}` ×8 + `{fontSize:12,borderRadius:8}` ×2） | **豁免** | 每站点替换后仍占一行（`contentStyle={TT}`），新常量模块 + 10 处 import → **净减为负**；两形需两个常量才保字节等价。仅字符级去重，不值 chunk 形变风险。 |
| B4 | 本地 fmt helper 与 lib/format.ts 合并 | **豁免** | ① `fmtSigned`/`fmtNum`（horizon-robustness-card）与 `fmt`（atlas-claims-prep）：`fmtNum≡fmt` 语义同，但**各只存在一份实现**（无双份可去），合并=跨域搬迁非去重，净减 ≤0；② `lib/format.ts` 无 fixed-dp/带符号变体，新增即搬迁；③ `fmtOfferPrice`（ipo-view）源码注释明示**刻意不用 fmtUsd**（整分精度是业务约定），非重复。判据不满足，不强行（与一轮方案 B4「不强行」一致）。 |

## 4. 复扫（A 批删除 14 文件后的新鲜态）

### 4a. import 图孤岛复扫 → 零孤岛
全量扫描 `src/`（app/ 路由入口除外，基名 import 双向 grep）：唯一候选
`data/aionis/index.ts` 为**目录导入误报**（`@/data/aionis` 形态，65 个消费者实测）。
A 批 transitive closure 计算正确，无连坐遗漏、无新增孤儿。

### 4b. 残余引用复扫 → 零命中
- 14 个删除模块名（`ui/sidebar`、`use-mobile`、`empty-state`、`dynamic-breadcrumb`、
  `ui/select|avatar|popover|progress|slider|switch|checkbox|collapsible|separator|breadcrumb`）：
  `web/src` + `web/scripts` grep **零命中**；`git grep` 全跟踪 web 树**零命中**。
- CSS 残余：`bg-sidebar` / `text-sidebar-*` / `frost-mask` / `animate-marquee` /
  `marquee` 在 `src/` **零命中**（一轮 A4 三块删除干净，无 class 残留）。

### 4c. 语义级同形 UI 块（**只列方案，不施工**——UI 重构风险高）
- **B'1 verdict 状态三联样式串**：emerald triple ×12、amber triple ×9、slate triple ×2
  （共 23 处，散布 ~10 文件）。其中两处为**逐字节双份常量**：
  `HOLD_BADGE`（model-health-view.tsx:433 ≡ horizon-robustness-card.tsx:32，amber 份
  一名 `BREAK_BADGE` 一名 `BROKE_BADGE`）；`FRESHNESS_STYLE`（api-docs-view:26）≡
  `CATEGORY_STYLE`（data-health-view:27）的 daily/cadence/frozen 三值逐字节（前者多
  `planned` 一态）。方案：`lib/verdict-styles.ts`（HOLD/BREAK/NEUTRAL + freshness
  trio 常量），估净减 ~15-25 行。Tailwind JIT 安全性：类串保持完整字面量单点存放，
  JIT 文本扫描仍可见，无拼接断裂风险。风险定级中低（视觉语义面，需业主批）→ **B' 批候选**。
- **B'2 SVG 图 `<table>` fallback 同形块**：13 文件 ~20 处
  `<table className="w-full text-left text-[12px]">` 形态（atlas 系 7 处）。各表列数、
  单元格内嵌（badge/code/pre）各异，抽 `FigureTable` 的 props 面会复杂化，无障碍
  结构回归风险高、净减不确定 → **列为远期，不施工**（维持任务指示）。

## 5. 门禁复验（施工后，全绿）

```text
npx tsc --noEmit            → rc=0
npx eslint .                → 0 error / 36 warning（在册折除集不变，零新增）
pnpm build（清 .next 后）    → exit 0；SSG 页数 1511 == 基线 N=1511（同数据快照恒等）
node scripts/sitemap-parity.mjs → PASS：1508 URL 全解析（与一轮基线一致）
node scripts/i18n-audit.mjs --ci → exit 0（0 orphans，zh/en 对称；key 宇宙不变）
```

- 渲染抽检：`out/atlas.html` 静态字节含 `SESOI ±0.01`——B2 新 fmtTpl 路径的 SSR
  直接证据；api-docs / data-health 的面板标签属 lazy-mount 水合期渲染（round-113/114
  既有设计，静态 HTML 本就不含标签文本），页数恒等佐证无路由/生成面变化。
- `web/i18n-audit-report.json` 为**跟踪的随批工件**，被本轮门禁刷新（工作区 ` M`，
  随批提交时一并入库；本轮不 commit 不 add）。

## 6. 行数诚实核算

`git diff --stat`（6 tracked files）= **+17 / −139**；新模块 `lib/panel-labels.ts`
62 行 → **本轮净 −60 行**（一轮估 B1≈57 + B2≈14 ≈ 71；实差因 import 行与指引注释
计入，方向一致）。

## 7. 红线复核（本批合规声明）

- **零新增逻辑**：唯一新文件内容 = 原双份逐字节；fmtTpl 换实现经占位符全量实查等价；
  6 处调用点纯换名。无新分支、无新行为。
- **数据 JSON 零触碰**：`git status` 无 `src/data/` 变更；`bps_sweep.json` 等数据面未动。
- **display-only 红线完好**：`workers/prices/` 零触碰；`lib/live-prices.ts` 零触碰；
  live 价格仍仅入显示层。
- 未启动 workflow；未 commit、未 git add；工作区脏面 = 6 modified（B 批）+
  1 新模块 + 1 刷新的审计工件 + 本方案文档 + 既有 `scripts/ops_local_refresh_hidden.vbs`（非本轮）。
- 构建缓存：`.next` 已在动工前与施工后各清理一次（两次 build 均为冷缓存实测）。

## 8. B' 批（待业主批，暂不执行）

| # | 项 | 预估净减 | 风险 | 前置 |
|---|---|---|---|---|
| B'1 | verdict 三联样式串合并 `lib/verdict-styles.ts`（23 处/~10 文件，含 HOLD_BADGE、FRESHNESS≡CATEGORY 两组逐字节双份） | ~15-25 行 | 中低（视觉语义面） | 业主确认 verdict 语义常量可单点化 |
| B'2 | FigureTable 表格 fallback 抽象（13 文件 ~20 处） | 不确定 | 高（无障碍结构 + 内嵌单元格异构） | 远期，独立设计轮 |

C 批结论承一轮：**仍为空**（本轮 B 批施工后复扫未见新增多余抽象；web 面可达「零已知
死码 + 已知重复仅剩语义级 B' 两项」状态）。
