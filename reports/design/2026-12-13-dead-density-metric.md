# 死密度度量报告 — 2026-12-13

动态可达集（coverage）∩ 静态候选（vulture/knip）= 高置信删除集；契约面豁免机器可读化；
候选集模拟删除传递闭包复扫出不动点证书。工具一律 `uv run --with <tool>` 临时形态。

## 结果一览（每面一行：总行数 / 高置信死候选行数 / 死密度）

| 面 | 总行数 | 高置信死候选行数 | 死密度 |
|---|---|---|---|
| python-src（`src/aionis/**/*.py`） | 36,445 | 0 | 0.0000% |
| python-scripts（`scripts/**/*.py`，tracked） | 35,701 | 1 | 0.0028% |
| tests（`tests/**/*.py`，tracked） | 64,946 | 0（管线域外；补充静态测量 49 行，见「notCovered 与诚实声明」） | 0.0000% |
| web-src（`web/src` + `web/scripts` 的 ts/tsx/mjs/js/css，tracked） | 31,966 | 106 | 0.3316% |
| **合计** | **169,058** | **107** | **0.0633%** |

高置信终集 = **121 个候选**（折叠到 107 个可删行）：`unreachable_code` 1、`unused_dependency` 1、`unused_export` 44、`unused_exported_type` 75。
候选按行折叠约定：一个 vulture 发现 = 其可删单元行；knip export/type = 其导出行；unused file = 整文件行数；dependency = 1 行。

## 四步执行实录（实际运行的命令）

1. **① 动态可达**：`uv run --with pytest-cov -- pytest -q --cov=src/aionis --cov=scripts --cov-report=json:reports/design/2026-12-13-coverage.json`
   — 全量 suite **exit 0**（绿），coverage JSON 落盘 2026-12-13 11:48：264 个文件被度量，17547/26819 语句覆盖（65.43%）。
2. **② 静态候选**：
   - `uv run --with vulture -- vulture src scripts --min-confidence 80` → **3 条**（conf≥80 只剩 100% 置信项）：
     `scripts/build_static_site.py:95` unreachable code after `return`（ast 核实：Return@94，孤儿字符串 Expr@95）、
     `scripts/probe_provider_cutoff.py:53` unused variable `newurl`（实为 urllib `HTTPRedirectHandler.redirect_request` 框架回调参数——契约绑定）、
     `src/aionis/eval/execution_costs.py:21` unused variable `on`（实为 `next_session_open` 关键字参数）。
   - `cd web && npx --offline knip` → **RC=1，122 条**（unused files 2 + unused dependencies 1 + unused exports 44 + unused exported types 75）。npx 走本地 npm 缓存（knip 6.55.0），零网络。
   - `npx --offline ts-prune --version` → **ENOTCACHED**（本地无缓存；铁律③禁网，不装）→ ts-prune **notCovered**。
   - 补充测量（ask 范围外）：`uv run --with vulture -- vulture tests --min-confidence 80` → 53 条 / 49 行。
3. **③ 契约面豁免 + 求差求交**：豁免清单见 `2026-12-13-contract-surface-exemptions.json`：
   - export 门面：`scripts/export_terminal_data.py` **140 名 as-form 再导出**（444 行纯门面，state/current.md:23 轮 178 A6 拆分契约）——实数 140 ✓；
   - 公开数据产品：`web/src/data/aionis/*.json` **59 个**；
   - post-build API 镜像：读 `web/scripts/build-api.mjs` 枚举 → `api/v1/` **112 artifacts**（59 panels.json + 48 csv 孪生 + catalog/health/openapi/csv-manifest/README 5 件）；
   - 已发布 gh-pages 消费面：`git ls-tree -r gh-pages --name-only`（head `e36dd85407d1`）**9305 路径**，其中 `api/v1/` **112 条** —— 镜像 112 ↔ 已发布 112 **完全相交（missing 0）**。
   - 静态候选与豁免求差：**0 条命中豁免面**（vulture/knip 的候选均不在四类契约面上）。
   - 与①求交（动态可达者剔除）：**2 条被剔除**——`newurl`（文件覆盖 54.6%，line 53 运行时已执行）、`on`（line 21 非 coverage 可度量语句，按外层语句判定：def 语句行运行时已执行）。规则：候选被剔除 ⟺ 其文件被任一测试 import 过 且 其单元行（或所在 ast 语句）被执行；0% 覆盖文件整档视为死，候选留守。
   - ⇒ **S₀ = 123**（py 1 + web 122）。web 面无运行时证据（notCovered），不作可达性剔除。
4. **④ 模拟删除传递闭包**：对 S₀ 迭代回扫——凡被非 S 代码引用者移出 S。引用宇宙（`git ls-files`，未跟踪 WIP 天然排除）：py = src/scripts/tests/dashboard/examples 的 .py + `.github/workflows` + `pyproject.toml` + `justfile` + `config/*`；web = `web/src`（**剔除 data JSON——数据产品不是代码消费者**）+ `web/scripts` + web 配置 + `.github/workflows`。docs/ 属散文不作为引用证据。
   - 消费者判据（kind-aware，三轮假阳性修正后定型）：unused export/type 的删除单元是 `export` 关键字——消费者 = 非 S 文件以**语句级导入**（含多行 import 回溯、`export type {..} from` 再导出、`alias.NAME` 限定访问）从候选模块导入并使用该名；同名局部声明（shadow decl）、注释行、同名但来自**其他模块**的导入（如 recharts 的 `Tooltip`）都不是消费者；`unreachable_code` 是行级片段，不可被 name 引用（删除从未执行的代码不可能破坏任何名字）；dependency 用精确导入说明符匹配；unused file 用文件名全库扫。
   - **不动点：2 轮收敛**。round1 移出 2 = knip 的两个「unused file」假阳性：`web/scripts/i18n-audit.mjs`（`.github/workflows/ci.yml:16,87` CI 门禁调用）、`web/scripts/sitemap-parity.mjs`（`.github/workflows/publish-site.yml:68` 调用）——闭包成功纠回 knip 盲区；round2 移出 0 ⇒ 收敛。终集 **121 候选 / 107 行**。

## 交付物

| 文件 | 内容 |
|---|---|
| `reports/design/2026-12-13-dead-density-metric.md` | 本报告 |
| `reports/design/2026-12-13-contract-surface-exemptions.json` | 四类契约面豁免清单（机器可读；140 名逐名列举）+ 镜像↔gh-pages 相交核验 |
| `reports/design/2026-12-13-dead-candidates.json` | 原始静态候选（125）→ 豁免（0 命中）→ 可达剔除（2）→ S₀（123）→ 终集（121）全链路，含逐条证据 |
| `reports/design/2026-12-13-fixpoint-certificate.json` | 收敛证书：迭代轮数 2、每轮移出清单（带引用证据）、终集逐条 + residualRisk |
| `reports/design/2026-12-13-published-consumption-audit.json` | gh-pages 消费面审计（9305 路径 / api v1 112 / 镜像全交） |
| `reports/design/2026-12-13-coverage.json` | 步①原始覆盖证据（264 文件 / 65.43%） |

## notCovered 与诚实声明

- **ts-prune：notCovered** — 本地 npm 缓存无此包（`ENOTCACHED`），铁律③禁网故不安装；web 面静态候选仅由 knip 覆盖。
- **web 面运行时可达性：notCovered** — 仓库无 web 测试套件的覆盖度量；web 候选未做可达性剔除，仅靠闭包回扫（保守方向：宁可误留不可误删）。
- **tests 面：管线域外** — ask 的管线域为 src+scripts；tests 面仅作补充静态测量：53 条 / 49 行，且几乎全部为测试替身 stub 函数的签名参数（如 `def flaky(url, headers=None, timeout=None)`），属 vulture 已知误报模式，未计入高置信集。
- **并行写扰（如实记录）**：全量 suite 于 11:48 绿色完成（exit 0）后，`pytest --collect-only` 复查**两次**均报 `tests/test_property_metamorphic_dict_insertion_order.py` 收集错误（`NameError: name '_JSON_CONTAINER' is not defined`）。该文件及 `tests/counterexamples/`、`tests/test_property_metamorphic_*.py` 均为**未跟踪的并行写手 WIP**（git status `??`），非本任务产物；按铁律②只读不碰。按 ask 预案重试一次仍复现。其影响仅限「收集计数」复查失败——步①的覆盖率证据本身有效（当时收集完整且全绿）。
- **kni­p 假阳性被闭包纠回**：2 条 unused-file 候选实为 CI 调用的运维工具，闭包以 CI workflow 引用证据移出——这正是「静态候选 × 动态/配置面回扫」双重证据设计的目的。
- **candidates 数 125 = vulture 3 + knip 122**；豁免命中 0 说明四类契约面当前没有任何 vulture/knip 候选落入——契约面在静态工具视角下是干净的。
- 工具形态：vulture / pytest-cov / knip 均为临时形态（`uv run --with` / `npx --offline`），未进 pyproject。

## 铁律自证

- 未 commit、未 git add；全部改动 = `reports/design/2026-12-13-*` 五件新文件 + `.omc/deadmetric/`（gitignored 暂存：管线脚本、vulture/knip 原始捕获）+ 根目录 `.coverage`（gitignored）。
- 研究管线零触碰：`runs/ledger.jsonl`、frozen configs、预注册文档、`scripts/phase_*` 全程只读；未修改任何既有源文件；无 scoped 临时 checkout（gh-pages 仅 `git ls-tree` / `git rev-parse` 只读访问）。
- 未访问网络（npx 走 `--offline` 本地缓存；uv 工具包走本地缓存解析）。
- 凭据零接触；无 URL 请求。
- 本任务新增文件均为数据/文档，无新增测试文件；触碰的脚本（`.omc/deadmetric/pipeline.py`、`probe_cov.py`）`uv run ruff check` 全净。
