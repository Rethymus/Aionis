# Web/TS 面减码普查与清理方案（只读普查，零代码改动）

- 日期：2026-12-11
- 范围：`web/src/`（app/components/hooks/i18n/lib/data）+ `workers/prices/` + `web/scripts/*.mjs` + web 配置面
- 性质：**普查+方案**。本文件是本批唯一产出；未改任何代码、配置、数据。
- 业主令：不破坏任何现有功能，找所有死逻辑/重复封装/多余抽象，先做减法。

---

## 0. 基线实测（普查当日，全部只读命令）

| 门 | 命令 | 实测 |
|---|---|---|
| tsc | `cd web && npx tsc --noEmit` | **rc=0**（零类型错误） |
| eslint | `cd web && npx eslint .` | **0 error / 36 warning**（全部 `no-non-null-assertion`，轮 173 已知在册折除集，与 state/handoff 轮 174 记载一致） |
| SSG 产物 | `web/out/`（2026-12-09 构建） | **1511 个 .html**，sitemap **1508 URL**（sitemap-parity CI 门 PASS） |
| 页数口径 | — | 「1421 页」为 2026-11-16 数据快照的实测量（handoff :3010）；`stock/[ticker]` 等动态页随 `stock_universe` 数据增长，12-09 数据刷新后为 1511。**验证协议必须用同数据快照前后对比，不得硬编码 1421**（见 §5） |
| 数据 JSON | `web/src/data/aionis/*.json`（git 跟踪 59 个） | **零孤儿**：每个 JSON 都被 `index.ts` 或子模块 `.ts` import（`.mimosa/`、`.omc/` 会话垃圾已 gitignore，不在跟踪面） |
| i18n | 1350 个 key（zh/en 对称） | **零确证孤儿**；9 个「前缀动态拼接」key 见 §3-D2，与仓内 `web/scripts/i18n-audit.mjs --ci`（CI 门）结论一致 |

方法学说明：本轮扫描用「import 基名全量 grep + 符号级 grep + 动态 `import()` 串面 + transitive closure」四路交叉，自引用排除按 Windows 路径分隔符做了归一（初扫曾因 `\` vs `/` 漏判 `ui/sidebar`，已修正复核）。

---

## 1. 载荷面核查（每条删除候选都先过这五关）

1. **数据 JSON 消费面**：`data/aionis/index.ts` 的聚合对象 `aionis`（44 个字段）**全部被消费**（逐字段 grep 实测，最低 1 次）；93 个导出 type 全部有「文件内 cast 锚点 + 外部消费者」双重用途，**零真死 type**。唯一例外：`bpsSweep`（`index.ts:25` import + `:1394` accessor）在 web 侧零消费者——但 `bps_sweep.json` 本身经 `scripts/build-api.mjs`（prebuild）逐字节镜像到公开数据 API `/api/v1/panels/bps_sweep.json`，是**对外数据产品**。→ 只删 web 侧死 import+accessor（7 行），**JSON 保留**（A7）。
2. **SSG 构建入口**：`prebuild=build-api.mjs → next build（output:export, basePath=/Aionis）`。42 个 page.tsx 全部入路由图；动态 import 串面（`confirmation/picks/regime/track` 等页）逐条核过，**无一指向死码**。
3. **sitemap-parity 契约**：`publish-site.yml:68` 跑 `node scripts/sitemap-parity.mjs`；`sitemap.ts` 的 ROUTE_PANEL 表引用 `dataHealth.panels`（live）。删除批不触碰 app/ 路由 → 页数/URL 数不变。
4. **display-only 红线**：`workers/prices/src/worker.js`（195 行）+ `lib/live-prices.ts`（106 行）整链核查——`useLivePrices` 仅被 `overview/watchlist-strip`、`picks/picks-view`、`stock/stock-view`（全部 display 组件）消费；`src/aionis/`（Python 研究面）零引用。**红线完好，本批不触碰该链的功能代码**。
5. **轮 29（react-hooks 清零）载荷**：`stock-view.tsx` / `overview/watchlist-strip.tsx` / `i18n/provider.tsx`（useSyncExternalStore mini-store）/ `lib/watchlist.ts` 全部 live 且已是新形态，**无旧形态残留**（grep 旧 pattern 零命中）。

---

## 2. A 批：高置信死码（13 文件 + 2 处死 CSS + 1 处死 accessor，共 **2100 行**）

判定标准：全仓（app+components+lib+hooks+i18n+scripts+动态 import 串）零引用，或仅被 A 批内其他死文件引用（transitive closure 已算尽）。

### A1 shadcn-fintech 模板残留 UI 组件（零 importer）

| 文件 | 行数 | 证据 |
|---|---|---|
| `web/src/components/ui/sidebar.tsx` | 723 | 零 import（top-nav/congress-view 中的 "Sidebar" 均为注释）；top-nav 移动菜单实际用 `ui/sheet` |
| `web/src/components/ui/select.tsx` | 201 | 零 import |
| `web/src/components/ui/avatar.tsx` | 109 | 零 import（`stream/avatar-initials.tsx` 是另一实现，3 处消费，live） |
| `web/src/components/ui/popover.tsx` | 90 | 零 import（back-to-top 的 "popover" 是注释；dropdown/dialog/command 是独立实现） |
| `web/src/components/ui/progress.tsx` | 83 | 零 import |
| `web/src/components/ui/slider.tsx` | 52 | 零 import |
| `web/src/components/ui/switch.tsx` | 32 | 零 import |
| `web/src/components/ui/checkbox.tsx` | 29 | 零 import |
| `web/src/components/ui/collapsible.tsx` | 21 | 零 import |

小计 1340 行。

### A2 transitive 死码（仅被 A1 引用，随 A1 连坐）

| 文件 | 行数 | 唯一引用方 |
|---|---|---|
| `web/src/components/ui/separator.tsx` | 25 | 仅 `ui/sidebar.tsx`（死） |
| `web/src/hooks/use-mobile.ts` | 19 | 仅 `ui/sidebar.tsx`（死） |
| `web/src/components/ui/breadcrumb.tsx` | 125 | 仅 `components/dynamic-breadcrumb.tsx`（死，见 A3） |

小计 169 行。注：`ui/skeleton`（dashboard/loading live）、`ui/tooltip`（app/layout live）、`ui/sheet`（top-nav live）、`ui/input`（input-group live）**不连坐**，已逐条排除。

### A3 模板残留根组件（零 importer）

| 文件 | 行数 | 证据 |
|---|---|---|
| `web/src/components/empty-state.tsx` | 466 | 零 import；内容是 fintech 模板 12 种 SVG 空态插画（accounts/transactions/crypto/budgets…），与本站无关 |
| `web/src/components/dynamic-breadcrumb.tsx` | 62 | 零 import；labelMap 全是模板路由（sign-in/sign-up…） |

小计 528 行。

### A4 死 CSS（globals.css）

| 块 | 行数 | 证据 |
|---|---|---|
| `--sidebar-*` 主题 token（:19-26 @theme 8 行 + :118-125 :root 8 行 + :193-200 .dark 8 行） | 24 | 唯一消费者 `bg-sidebar`/`text-sidebar-*` 类只在死的 `ui/sidebar.tsx` 内 |
| `.frost-mask` + `.frost-mask-bottom`（:483-502 含注释） | 20 | 全仓零引用 |
| `@keyframes marquee` + `@utility animate-marquee`（:407-417） | 12 | 全仓 tsx 零引用 |

小计 56 行。

### A5 `bpsSweep` 死 accessor（data/aionis/index.ts）

`import bpsSweepJson from "./bps_sweep.json"`（:25）+ `bpsSweep: bpsSweepJson as {...}[]`（:1394-1399）→ web 侧零消费（逐字段 grep）。删 7 行；**`bps_sweep.json` 数据文件保留**（经 build-api.mjs 仍是对外 `/api/v1/panels/` 数据产品，属载荷面红线）。

### A 批合计

**2037（TS/TSX）+ 56（CSS）+ 7（index.ts）= 2100 行**，占 web+workers 代码面 ≈6.1%。

---

## 3. B 批：重复合并（≈ **95 行**净减，均为低风险等价合并）

| # | 重复 | 位置 | 方案 | 净减 |
|---|---|---|---|---|
| B1 | `PanelLabelKey` union（~28 行）+ `PANEL_LABELS` map（~28 行）**逐字节双份** | `components/api-docs/api-docs-view.tsx` ↔ `components/data-health/data-health-view.tsx`（两文件 :25-75 区段实比相同） | 提取到单一模块（如 `lib/panel-labels.ts` 或 data-health-view 导出）供两处 import | ≈57 |
| B2 | `{var}` 模板插值 helper 三份：`fmtTpl`（atlas-divergence-prep.ts 导出版）、`fmtTpl`（atlas-diagnostics.tsx 私有逐字拷贝）、`tf`（atlas-claims-prep.ts，split/join 等价实现） | components/atlas/ 三文件 | 统一 import 单一实现（atlas-divergence-prep 已导出的那份是现成锚点） | ≈14 |
| B3（可选） | recharts Tooltip `contentStyle={{ fontSize: "12px" }}` ×8 + `{{ fontSize: 12, borderRadius: 8 }}` ×2，散布 10 处图表组件 | components/ 各 charts | 提取共享常量 | ≈15 |
| B4（可选） | 本地格式化小 helper 与 `lib/format.ts` 并存：`fmtSigned`/`fmtNum`（horizon-robustness-card.tsx:37-43）、`fmt`（atlas-claims-prep.ts:8）、`fmtOfferPrice`（ipo-view.tsx:186） | 各组件 | 语义略有差异（负号/精度/价格 tick），合并须逐函数比对行为等价后进行，不强行 | ≈10 |

B1/B2 为「同形实比相同」高置信合并；B3/B4 列为可选低优先（收益小、需行为比对）。

---

## 4. C 批：多余抽象（**0 条可执行**——诚实结论）

逐类排查结果：

- **单消费者 context/provider**：全仓唯一 `createContext` = `SidebarContext`，在被删除的 `ui/sidebar.tsx` 内（随 A 批消失）。`I18nProvider` 85 处消费，非单消费者。
- **单实现接口 type**：`DictKey` 等全部有编译期校验/消费双用途（§1-1），无「只有 type 没有第二形态」的壳。
- **只透传 props 的包装组件**：逐一实读 `ui/lazy-mount`（round-113/114 CLS+hydration 设计文档齐备）、`ui/reveal`、`ui/frosted-scroll-area`、`ui/input-group`、`components/force-camp/layout.ts`（Fruchterman-Reingold 纯函数，非 Next layout）、`sticky-tabs`、`segment-header`、`provenance-badge` 等——全部有实职责 + live 消费者，**无 pass-through 壳**。

C 批为零不是没查，是查完为空；与轮 173 总评「零死代码块」互证。**本仓 web 面的债集中在「模板残留未清」，不在「抽象过度」。**

---

## 5. 每批验证协议（实施批必须逐条过，全绿才算 done）

```bash
cd web
npx tsc --noEmit                                    # rc=0（基线 0 error）
npx eslint .                                        # 0 error，warning ≤36（不新增）
npx pnpm@10.34.6 install --frozen-lockfile          # 仅 A1 需要时（无依赖变更可跳）
pnpm build                                          # exit 0；SSG 页数 == 同数据快照动工前实测值（先记录 pre 值，不做绝对值断言）
node scripts/sitemap-parity.mjs                     # PASS（URL 数不变）
node scripts/i18n-audit.mjs --ci                    # exit 0（key 宇宙不变）
```

- 页数基线：动工前先跑一次 build 记录「同数据快照页数 N」（12-11 数据快照下 N≈1511 或当日刷新后的值）；批次后复测必须 == N。**不得用历史值 1421 断言**（数据相关页随 stock_universe 增长）。
- A 批额外断言：`git grep -l "components/ui/sidebar\|empty-state\|dynamic-breadcrumb"` 在删除后仅剩本方案文档引用；`out/` 产物 diff 仅减少死组件 chunk（各页 HTML 字节不变）。
- A 批建议单独成批（纯删除零行为面）；B1/B2 各自独立小批（有行为等价要求）；B3/B4 与 C 批不实施（C 为空）。
- 提交纪律：Conventional Commits（`refactor(web): deletion batch A — template leftovers`）；不触碰 `runs/ledger.jsonl` 语义（display lane 无冻结配置变更；若业主认为需要，按 ADR-006 记 once）。

---

## 6. D 批：存疑不删 + 豁免理由（**8 条**）

| # | 项 | 不删理由 |
|---|---|---|
| D1 | `workers/prices` `/api/health` 端点（~20 行） | 零程序化消费者，但 `workers/prices/README.md:33` 记载为部署后人工冒烟命令；运维诊断面。若业主要求减，需先在 README 摘除引用 |
| D2 | 9 个「前缀动态拼接」i18n key：`atlas.flow.cat.{cadence,daily,frozen}`、`forcecamp.legend.{institution,person,staker}`、`forcecamp.type.{co_board,co_hold,co_target}` | 均经模板串消费：`t(\`atlas.flow.cat.${c}\`)`（c 来自 `DataHealthPanel["category"]` **数据驱动**）、`t(\`forcecamp.type.${kind}\`)`（:498 三值字面量 union）、`t(\`forcecamp.legend.${kind}\`)`。与仓内 i18n-audit 的 `suspiciousPrefixOnly` 结论一致；删任何一个都可能线上运行时缺 key |
| D3 | `bps_sweep.json` 数据文件 | build-api.mjs 逐字节镜像为公开 `/api/v1/panels/bps_sweep.json` 数据产品；删文件=破坏对外 API 契约与导出器输出面（只删 web 侧死引用，A5） |
| D4 | 21 个 `RouteLayout` 样板 layout.tsx（300 行，每文件 14 行 metadata+透传） | Next.js 每路由 metadata 的惯用法；工厂化（`makeLayout(meta)`）与框架文件约定对抗、收益低。豁免 |
| D5 | 36 处 `no-non-null-assertion` warning | 轮 173 已立折除跟踪（error 级禁新增）；是折除计划不是删除计划范畴 |
| D6 | `shadcn` devDependency + `components.json` | 组件作者工具链（shadcn CLI 添加新 ui 组件用），非运行时死码。若业主确认不再加组件可另批删 |
| D7 | tsconfig 无 `noUnusedLocals/noUnusedParameters` | 现状全量扫描零 unused export，开启属防回潮加固（配置变更）非本轮删除；建议并入规则基建批 |
| D8 | `web/Aionis` 符号链接（→ out/） | 本地构建产物别名，git 未跟踪，不占仓库面 |

---

## 7. 总行数诚实核算

| 面 | 行数（实测） |
|---|---|
| `web/src/`（ts/tsx/css，排除 .mimosa/.omc） | 33,661 |
| ├ components/ | 25,466 |
| ├ i18n/（dict-en 1444 + dict-zh 1442 + dict + provider） | 3,009 |
| ├ app/（42 页 + layout/sitemap/robots/og…） | 2,585 |
| ├ data/（.ts 类型层；59 个 JSON 数据载荷不计入代码面） | 2,144 |
| ├ lib/ + hooks/ | 457 |
| `web/scripts/`（build-api / sitemap-parity / i18n-audit，全部 CI/prebuild 挂钩） | 457 |
| `workers/prices/src/worker.js` | 195 |
| 配置面（tsconfig/eslint/next.config/postcss/components.json/package.json） | ≈150 |
| **Web/TS 面合计** | **≈34,430** |
| **A+B 可减** | **≈2,195（≈6.4%）**；其中 A 占 95.7% |

可达性结论：**web 面减码空间有限且高度集中**——95% 的可减行是 2025-08 模板迁移时未清的 shadcn-fintech 残留（13 个文件），属「一次搬迁债」而非系统性冗余；B 批收益小；C 批为空。删除 A 批后 web 面即达「零已知死码」状态，后续减码应转向轮 173 已指出的巨石脚本（A6 长期项）而非 TS 面。

Top-10 减行候选（按行数降序）：
1. `ui/sidebar.tsx` 723（+连坐 separator 25 + use-mobile 19 + CSS token 24 = 簇 791）
2. `empty-state.tsx` 466
3. `ui/select.tsx` 201
4. `ui/breadcrumb.tsx` 125 + `dynamic-breadcrumb.tsx` 62（簇 187）
5. `ui/avatar.tsx` 109
6. `ui/popover.tsx` 90
7. `ui/progress.tsx` 83
8. B1 PANEL_LABELS 双份 ≈57
9. 死 CSS 三块（frost-mask 20 + marquee 12 + 其余 sidebar token 已并入 1）合计 56
10. `ui/slider.tsx` 52

（以上 10 项合计 ≈1,994 行 = 全部可减行的 91%。）

---

## 8. 红线复核（本批合规声明）

- 零代码改动：本批唯一新文件 = 本方案；未运行任何写码命令；`git status` 无新增脏文件（仅既有 state 与本文件）。
- 未启动 workflow；工具面仅 grep/awk/wc + 既有 `npx tsc`/`npx eslint`（只读）。
- 未触碰：`runs/ledger.jsonl`、冻结配置、`state/`、数据 JSON、`workers/prices` 行为面。
