# Record-Once 机制设计稿 — INV-03 / INV-01 / INV-04 修复设计（零代码，设计文档）

**Status**: PROPOSED — pending owner review（本稿为设计，不含任何代码改动）
**Date**: 2026-12-10
**Scope**: `src/aionis/eval/phase_{c,d,e1}.py` `run_confirmatory` 锚定、`src/aionis/reporting/results.py` 覆写面、
`scripts/phase_{b,c,d,e1}_run.py` 守卫与 build_config、`src/aionis/reporting/reproducibility.py`（capsule 字段复用）
**Input evidence**: `reports/audits/2026-12-10-hidden-invariants-research.md` §INV-01/INV-03/INV-04/INV-22
**红线遵守**: 本文为唯一新产物；`runs/ledger.jsonl`、frozen configs、`runs/results/` 零触碰；未启动 workflow；未调用 Mimosa。

---

## 0. 证据锚点（本文全部引用已逐行核实）

| 锚点 | 位置 | 事实 |
|---|---|---|
| 覆写面 | `src/aionis/reporting/results.py:153-179` | `run_dir(sig).mkdir(exist_ok=True)` + 全量重写 ic/summary/differential/controls/config + schema-2 panels + 新 ts 的 `meta.json`（meta 最后写）。**无任何存在性比对，静默原地覆写**。 |
| FROZEN 硬码 | `scripts/phase_b_run.py:170-176` | artifacts-only 模式 `FROZEN = "17245a75…"常量`，仅比较 **sig**（sig 不含代码身份→对代码漂移无效）；仅覆盖 Phase B。 |
| C/D/E1 无守卫 | `phase_c_run.py:107-109`、`phase_d_run.py:135-137`、`phase_e1_run.py:129-131` | artifacts-only 模式只 `print(sig)`，**不比较、不拦截**。 |
| API 层无锚 | `phase_c.py:280-289`、`phase_d.py:173-180`、`phase_e1.py:157-165` | `config`/`sig` 为注入参数；函数体不读 ledger、不校验 `sig == sha256(config)`；`ledger_path=None` 直接放行并 `save_run`。 |
| 机制级模板 | `reporting/forward_ledger.py:248-273`（E3） | 同 (config_sha, predict_ts) 已封印：字节相同→**幂等**不重写不重记；字节不同→**拒绝**（I2），原文不动、零行追加。E3 是全项目唯一机制级 commit-reveal 锚（INV-22 已证）。 |
| RD-14 capsule | `reporting/reproducibility.py:197-203` | `ReproducibilityCapsule` 已有 **REQUIRED fail-closed** 的 `git_tree_sha256` 字段（64hex），但 confirmatory configs 均未接线；capsule v1 另含 extraction 面必备字段（`raw_response_sha256`、`provider_metadata`、`parser_sha256` 等，`extra="forbid"`），**不能整体复用于 eval 面**。capsule `save()` 已有 refuse-to-overwrite 先例（`:341-357`）。 |
| uv.lock 多解 | `uv.lock:26-31` | numpy 按 marker 解出 2.2.6（<3.11）/2.4.6（==3.11）/**2.5.1（≥3.12）**；pandas **2.3.3（<3.11）vs 3.0.5（≥3.11）**（大版本跨跃）。`_versions()`（`phase_b_run.py:65-71` 等）仅记 lightgbm/purgedcv/arch 三库。 |
| ledger 面 | `runs/ledger.jsonl`（71 行，只读观测） | append-only 已证（INV-05）；两代 `_now()` 时间戳格式（27-37 秒级 / 40+ 微秒级）。B 的 `_append`（`phase_b_run.py:74-76`）用 **CWD 相对路径** `"runs/ledger.jsonl"`——顺带修复点。 |

**问题一句话**：AGENTS.md 承诺「同 sig ⇒ 位一致、never a silent overwrite」，但 sig 不承诺代码身份（INV-03/HIGH）、API 层无 commit-before-result 机制（INV-01/MED）、同 sig 可对应两个数值环境（INV-04/MED-HIGH）；三者叠加构成「改码重跑同 sig → 官方 artifacts 被静默覆写」的可构造路径。

---

## 1. 设计总览：四层防线 + 一条断代线

```
L1 sig 代码身份（治本）    config 增 code_identity{git_tree_sha256, code_dirty} + sig_schema=2
                          ⇒ 改码 ⇒ 新 sig ⇒ 新 ledger 行 + 新 run dir（SIG 派生天然防覆写）
L2 覆写守卫（纵深防御)    results.save_run 存在性比对：同值→幂等放行；异值→拒绝；
                          显式 force-rewrite-with-disclosure → 重写 + 强制 ledger 披露行
L3 API 层锚定（INV-01）   run_confirmatory 入口：sig==sha256(config) + ledger 可查 config_committed；
                          ledger_path=None → 拒绝，除非显式 allow_unrecorded opt-in + 披露
L4 环境指纹（INV-04）     _versions() 扩充 python_full_version + numpy/pandas/scipy/statsmodels
──────────────────────────────────────────────────────────────────────
断代线（横切）            sig_schema 1（历史行，append-only 不动）| sig_schema 2（新行起）
                          历史行与新行 **sig 不可比**（语义升级），以 metric 值对账，须业主知悉
```

设计原则：**E3 模式下放**（INV-22）——「幂等放行 / 异值拒改写」不是新发明，是把 `forward_ledger.py:248-273` 已实证的 I2 语义移植到 B/C/D/E1 的 artifacts 面。全部改动落在**新行/新 sig/新目录**，存量行与存量目录零改写（append-only 兼容）。

---

## 2. 面① — sig 补代码身份最小方案

### 2.1 方案比选

| 方案 | 内容 | 裁决 |
|---|---|---|
| A. **接线 `git_tree_sha256` 字段语义**（推荐） | 在 confirmatory `build_config()` 家族新增 `code_identity` 块，字段名与哈希语义对齐 RD-14 capsule（跨面一致性，未来 capsule 化零翻译成本） | **采纳** |
| B. 复用 RD-14 capsule 整体 | capsule v1 `extra="forbid"` 且 REQUIRED `raw_response_sha256`/`provider_metadata`/`parser_sha256`/`gold_schema_sha256`/`validation_manifest_sha256` 均为 extraction 面专属，eval 面无对应物 | **否决**（整体）；其**字段语义 + refuse-to-overwrite 先例**（`reproducibility.py:341`）被方案 A 吸收 |
| C. 定义 eval-capsule-v1 子集 schema | 干净但引入第二套 schema 版本管理 | **缓议**（列为后续可选，见 §8） |

### 2.2 `git_tree_sha256` 计算规范（确定性优先，H6 兼容）

新 helper（建议落点 `src/aionis/reporting/code_identity.py`，命名暂定）：

```
code_identity() -> {"git_tree_sha256": str(64hex), "code_dirty": bool}
```

- **范围**（minimal churn，只覆盖计算路径）：`git ls-files` 结果 ∩ {`src/aionis/**`, `scripts/**`}。
  明确排除：`docs/`、`reports/`、`tests/`、`data/`、`runs/`、`dashboard/`（文档/报告改动不应翻转 confirmatory sig；测试不进产物计算路径）。范围清单在设计评审时可调，落码后即冻结进 config（范围本身也写入 `code_identity.scope` 以自描述）。
- **算法**：对范围内文件按 **posix 相对路径排序**，逐个
  `h.update(rel_path.encode() + b"\0" + raw_bytes + b"\0")`，末值即 `git_tree_sha256`。
  哈希 **工作区字节**（非 index/HEAD），不对换行做归一化（跨平台稳定以「raw bytes + posix 路径」为契约）。
- **`code_dirty`**：范围内任一 tracked 文件与 HEAD 不一致（`git status --porcelain -- <scope>` 非空）⇒ True。
  语义：False ⇒ 该身份可由 commit 复现；True ⇒ 身份仅在本工作区可复现。
- **fail-closed 规则**（审计 F2）：`code_dirty=True` 时，**artifacts-only confirmatory 重跑（PHASE_*_NO_LEDGER=1）直接 abort**（无法主张「与冻结行位一致」）；带账重跑不因此 abort（新 sig 新行，本身合规），但 config 里 dirty 标记如实随行。

### 2.3 config schema（v2 断代）

`build_config()` 家族（B: `phase_b_run.py:86-97`；C: `phase_c.py:163-182`；D: `phase_d.py:105-122`；E1 同构）新增三键：

```json
"sig_schema": 2,
"code_identity": {"git_tree_sha256": "<64hex>", "code_dirty": false, "scope": ["src/aionis/**", "scripts/**"]},
"python_env": {"python_full_version": "3.12.4", "numpy": "...", "pandas": "...", "scipy": "...", "statsmodels": "..."}
```

`sig = sha256(json.dumps(config, sort_keys=True))` 公式不变 ⇒ **改一行代码 ⇒ config 变 ⇒ sig 变 ⇒ 新 ledger 行 + 新 `runs/results/<sig>/`**。AGENTS.md「changed config is a new ledger row」由此对代码漂移也成立——这是治本：覆写在 sig 派生层面就不再可达。

### 2.4 历史 sig 兼容性（append-only 断代）

- **历史行零触碰**：ledger 71 行与全部存量 `runs/results/<sig>/` 目录一字不改。`sig_schema` 缺失 ⇒ 读侧默认按 1（legacy）解释。
- **新行起断代**：schema-2 行自带 `sig_schema` 与 `code_identity`，断代点自描述；无需任何回填或迁移脚本。
- **不可比声明**：同一实验在 epoch 后重跑必得**不同 sig**（代码身份入 sig 是语义升级）。历史结论仍是 canon；跨断代对账**只许比 metric 值，不许比 sig 相等**。此为诚实披露义务（见 §7 风险表 R1 与业主通知点 N1）。
- 读侧展示：`results.list_runs()` 与 dashboard 为 legacy 行加 `sig_schema: 1` 缺省标记（仅展示，不改写）。

### 2.5 覆写面防护：`save_run` record-once 守卫（纵深防御，覆盖 legacy-sig 目录）

`results.py:153-179` 改为四分支判定（先比对、后落盘；`meta.json` 保持最后写——现序已是，保留该崩溃安全性质）：

| # | 目录状态 | 新产物比对结果 | 行为 |
|---|---|---|---|
| W1 | 不存在 | — | 正常首写（现状） |
| W2 | 存在 | 全部相等 | **幂等放行**：不重写任何文件、不刷新 meta ts、log `results_idempotent`（E3 `:248-260` 同构） |
| W3 | 存在 | 任一不等 | **`ResultsOverwriteRefused`**（新异常，携带 old/new per-artifact 摘要），**零写入** |
| W4 | W3 + 显式披露 | — | 仅当调用方显式传 `overwrite_disclosure={reason(非空), requested_by}` **且** 提供 `ledger_path`：执行重写 **并** 向 ledger 追加强制披露行（schema 见附录 A）。`ledger_path` 缺失 ⇒ 仍拒绝（披露无处落 ⇒ 不许覆写） |

比对语义（防误报）：`config/summary_*/differential/controls.json` 比 canonical JSON 字节；`ic_*.parquet`/`oos_*.parquet`/`ls_returns` 比加载后**值相等**（`np.array_equal`，同 `_scores_equal` 先例）；`meta.json` **不参与**比对（其 ts 本来就该变）。
W2 的幂等语义使 H6 重跑（同码同数据）零副作用；W3/W4 使「改码同 sig」在 legacy 断代前的过渡期也被堵死。**不存在任何静默覆写路径**。

---

## 3. 面② — FROZEN 硬码守卫扩展到 C/D/E1

沿用 `phase_b_run.py:170-176` 段式（hermetic：守卫不依赖读 ledger），在 `phase_c_run.py` / `phase_d_run.py` / `phase_e1_run.py` 的 artifacts-only 分支各加：

```python
FROZEN = "<修复批实测值>"          # 该 phase 冻结行 sig（实施批从 ledger 只读量取）
if sig != FROZEN:
    raise SystemExit(f"[{phase}] ABORT: rerun sig {sig} != frozen ledger sig {FROZEN} — "
                     "data/uv.lock/lib versions/code_identity drifted. Do NOT write artifacts.")
```

- **守卫值 = 修复批实测值**：实施批（非本设计批）在每个 phase 的 sig-schema-2 定型后，做一次 canonical 重跑量取新 sig。注意：schema-2 的冻结 sig 必然 ≠ 历史行 sig（断代，§2.4），因此实施批须为 B/C/D/E1 各追加**一条新的 `config_committed` 行**（append-only 新行，合规；历史行不动）——这是业主通知点 N3。
- **防硬码腐化**：新增一条只读对账测试（§6 T8）：测试只读解析 `runs/ledger.jsonl`，断言每个 phase 的硬码 `FROZEN` == 该 phase 最新 `config_committed` 行 sig。硬码漂移/ledger 追加新冻结行时测试报警，兼顾 hermetic 与不腐化。
- **面①与本面的关系**：L1（代码身份入 sig）治本；本守卫是 artifacts-only 重跑的**入口闸**（在任何 metric 观测前 fail-closed），两者互补而非替代。schema-2 下 `code_dirty=True` 同时触发 abort（§2.2）。

---

## 4. 面③ — `run_confirmatory` API 层锚定（INV-01）

### 4.1 锚定 helper（E3 ORDER 模式下放）

新共享 helper（建议落点 `src/aionis/eval/ledger_anchor.py`，命名暂定），C/D/E1 `run_confirmatory` 入口与 B 的 main 统一调用：

```
assert_ledger_anchor(sig, config, ledger_path, *, phase, allow_unrecorded=False) -> AnchorResult
```

1. **sig 自洽**：`sig == sha256(json.dumps(config, sort_keys=True))`，不等 ⇒ raise（编程错误，不可披露豁免）。
2. **ledger 必查**：`ledger_path=None` ⇒ 默认 **raise `LedgerAnchorMissing`**；仅当调用方显式 `allow_unrecorded=True` 才放行（见 4.2）。
3. **commit-before-result 断言**：读 ledger（复用 `results.read_ledger`，只读），要求存在 ≥1 行
   `event=="config_committed"` 且 `config_sig==sig` 且 `row["config"]==config`（全等，非仅 sig 碰撞）；
   不存在 ⇒ raise。ts 先后由调用序结构性保证（锚定发生在任何 OOS 度量观测之前，即 E3 `forward_commit.py` ORDER 注释的 per-phase 同构；`confirmatory:first` 行仍在其后追加，现状不变）。
4. `AnchorResult` 携带 `{"recorded": True, "commit_ts": ...}` 供结果 dict/日志如实标注。

签名变更：`run_confirmatory(..., ledger_path: str|Path|None = None, allow_unrecorded: bool = False, ...)`——默认值从「静默不入账」翻转为「拒绝」，hermetic 测试经显式 `allow_unrecorded=True` 或临时 ledger 路径保持绿（现有 `tests/test_phase_c_run.py` 等按此适配）。

### 4.2 不入账路径：显式 opt-in + 披露

- **opt-in 参数**：`allow_unrecorded=True` 是唯一旁路；无参数即无旁路（notebook/REPL 误调用直接被锚拦下）。
- **披露（不入账路径的披露落在 run dir，而非 ledger**——保持 `PHASE_*_NO_LEDGER=1` 的「零 ledger 写入」既有契约（AGENTS.md 明文该模式存在））：
  - `meta.json` 增 `"ledger_recorded": false`；
  - run dir 增 `disclosure.json`（持久披露记录）：`{"recorded": false, "reason": <调用方必填>, "ts", "sig", "phase"}`；
  - 结果 dict 携带 `"ledger_recorded": false`，脚本 stdout 打印 `ARTIFACTS-ONLY (unrecorded, disclosed)`；
  - `list_runs()` 已有的 `ledger: None` 对账面（`results.py:296-303`）继续作为事后检出层。
- **严格备选（业主决策点）**：opt-in 同时向默认 ledger 追加 `unrecorded_run_disclosed` 行。代价：`NO_LEDGER` 模式不再是零写入，需改名/公告。本稿默认不采，理由：重跑披露属于 run 级事实，ledger 行应留给账面事件（commit / confirmatory / rewrite-disclosure）。
- **强制披露行仅在 W4（force-rewrite）路径入 ledger**——「披露行」在唯一可能破坏 record-once 的动作上是**机制保证**（无 ledger 路径即无覆写权限，§2.5 W4）。
- 顺带修复：B 的 `_append`（`phase_b_run.py:74-76`）CWD 相对路径 `"runs/ledger.jsonl"` 改为 settings 派生的绝对 LEDGER 常量（与 C/D/E1 一致）——S3 接线的伴生小改，独立可回滚。

---

## 5. 面④ — INV-04：python minor 指纹钉入 sig / capsule

- **`_versions()` 扩充**（B/C/D/E1 四处同构，一行式改动）：在现三库（lightgbm/purgedcv/arch）之外增
  `python_full_version`（`platform.python_version()`）、`numpy`、`pandas`、`scipy`、`statsmodels`。
  记**完整**版本号而非仅 minor：numpy/pandas wheel 的微版本也可能改数值路径，且 uv.lock 已按 `python_full_version` marker 解析（`uv.lock:26-31`），锚定粒度对齐。
- **效果**：换 python minor 重装 ⇒ `python_env` 变 ⇒ config 变 ⇒ 新 sig ⇒ 新行新目录。同一 sig 从此**只对应一个已解析数值环境**，INV-04 的「同 sig 两环境」路径闭合。
- **capsule 侧**：`ReproducibilityCapsule`（RD-14）如后续接线，`python_env` 同构入 capsule 字段（v1 schema `extra="forbid"` ⇒ 需 schema 版本演进，列为 §8 缓议；本批只钉 config 面）。
- **边界声明（并入 INV-10 语境）**：本设计钉的是**环境身份**（同 sig ⇒ 同解析环境），不承诺跨机位一致（CPU SIMD / wheel 构建面，INV-10 另案：成文「H6 位一致界定为同机同 wheel」或 learner 加 `deterministic=True`）。本稿不越界声明。

---

## 6. 面⑤ — hermetic 测试矩阵 + 断代注记方案

全部测试 hermetic：`results_base=tmp_path`、临时 ledger 文件、注入 config/sig、monkeypatch `code_identity()`；**零触碰真实 `runs/`**。建议落点 `tests/test_record_once.py`（+ 各 phase 测试的锚定用例）。

| # | 用例 | 构造 | 断言 |
|---|---|---|---|
| T1 | 同码重跑 → 幂等放行 | save 两次全同产物 | W2：目录内容与 meta ts 均不变，log idempotent，无披露行 |
| T2 | 同码重跑带异值产物 → 拒绝覆写 | 二次 save 时篡改一个 IC 值 | W3：`ResultsOverwriteRefused`，磁盘零变化 |
| T3 | 改码重跑（legacy 注入 sig）→ 拒绝 | 固定旧式 sig + 异值产物 | W3 拒绝；提示信息含 legacy 断代指引 |
| T4 | 改码 → 新 sig → 新目录 → 放行 | config 注入不同 `git_tree_sha256` | sig 变 ⇒ run_dir 变 ⇒ 正常写入（L1 治本路径） |
| T5 | sig ≠ sha256(config) → 拒绝 | 手工错配注入 | 锚定第 1 条 raise，不可豁免 |
| T6 | ledger 无 config_committed 行 → 拒绝 | 空 ledger + `ledger_path` 提供 | `LedgerAnchorMissing`；结果/产物零落盘 |
| T7 | `ledger_path=None` 默认 → 拒绝；opt-in → 披露 | 默认调用 vs `allow_unrecorded=True` | 默认 raise；opt-in 产出 `disclosure.json` + `ledger_recorded:false` |
| T8 | FROZEN 硬码对账（只读） | 只读解析真实 `runs/ledger.jsonl` | 各 phase 硬码 == 该 phase 最新 `config_committed` sig（漂移报警） |
| T9 | `code_dirty=True` → artifacts-only abort | monkeypatch dirty flag | PHASE_*_NO_LEDGER 分支 SystemExit |
| T10 | 断代注记 | legacy meta（无 sig_schema）+ schema-2 meta 混存 | legacy 按 1 解释、schema-2 如实读出；`list_runs` 标记正确；历史 fixture 字节零变化 |
| T11 | 披露行 schema | W4 路径（带 disclosure + ledger） | 追加 `results_rewrite_disclosed` 行，含 old/new 摘要与非空 reason；`ledger_path` 缺失时 W4 仍拒绝 |
| T12 | `python_env` 指纹 | 改变注入的 python/pandas 版本串 | sig 随之变化（INV-04 闭合的回归测试） |

**断代（revision note）方案汇总**：`config.sig_schema=2` + `meta.json.sig_schema/ledger_recorded` + `code_identity.scope` 自描述 + `disclosure.json`（不入账路径）+ `results_rewrite_disclosed` ledger 行（覆写路径）+ 读侧 legacy 缺省规则（缺失即 1）。断代信息全部随行自载，无中心注册表、无回填。

---

## 7. 面⑥ — 工作量评估（M/L 切片）、风险表、业主通知点

### 7.1 切片与量级（全部小切片；顺序即依赖序）

| 切片 | 内容 | 量级 | 验收 |
|---|---|---|---|
| S1 | `python_env` 入 `_versions()` ×4 phases（面④） | **S/M** | T12 绿 |
| S2 | `code_identity()` helper + build_config 接线 ×4 + `sig_schema`（面①） | **M** | T4/T9 绿；config 自描述 |
| S3 | `results.py` record-once 守卫 + 异常 + `list_runs` 断代标记（面①§2.5） | **M** | T1-T3/T10 绿 |
| S4 | `ledger_anchor` helper + C/D/E1/B 接线 + B 相对路径修复（面③） | **M** | T5-T7/T11 绿；既有 phase 测试适配后全绿 |
| S5 | FROZEN 守卫扩展 C/D/E1 + 修复批量测新冻结值 + 各 phase 追加一条新 `config_committed` 行（面②） | **M** | T8 绿；四 phase artifacts-only 重跑被新守卫接住 |
| S6 | 测试矩阵收口 + 文档一句（AGENTS/RESULTS 断代与「同机同 wheel」边界注记） | **M** | 全矩阵绿；`ruff check` 清洁 |

总体量级 **M/L**（跨 4 个 phase 脚本 + eval 三 orchestrator + reporting 两模块 + 测试矩阵；单切片均小、可独立评审回滚）。实施序建议 S1→S2→S3→S4→S5→S6（S5 依赖 schema 定型故最后）。

### 7.2 风险表

| # | 风险 | 等级 | 缓解 |
|---|---|---|---|
| R1 | **sig 语义升级 ⇒ 历史行不可比**：epoch 后同实验重跑必得新 sig，与历史冻结行 sig 永不相等 | 高（认知面） | 诚实披露 + 业主通知 N1；跨断代只许 metric 值对账；`list_runs`/dashboard/RESULTS.md 标注 sig_schema；历史行与目录零触碰 |
| R2 | `git_tree_sha256` 范围与确定性争议（换行符、平台、docs 是否入范围） | 中 | raw bytes + posix 路径契约；范围最小化（src+scripts）且随 config 自描述；实施前业主确认范围（N1 一并） |
| R3 | dirty tree 下带账重跑产生「不可复现身份」的行 | 中 | `code_dirty` 如实随行；artifacts-only confirmatory 重跑 fail-closed（T9）；评审惯例：confirmatory 前先 commit |
| R4 | W4 披露通道被滥用为常规覆写 | 中 | 披露行强制（无 ledger 无覆写）；`list_runs` 对账面暴露重写事件；业主通知 N2 |
| R5 | capsule_id 「只算不验」既有 P2（`reproducibility.py:292`）被新接线继承 | 低 | 本批不触 capsule；§8 缓议若启动须带 verify() |
| R6 | `uv.lock` 任何 bump ⇒ 全线新 sig（行数增长） | 低 | 本就是 AGENTS.md 语义（changed config = new row）；披露于 N3 |
| R7 | 既有 hermetic 测试因锚定默认翻转而红 | 中 | 显式 `allow_unrecorded=True`/临时 ledger 适配；S4 切片内完成，不得 skip |
| R8 | 修复批量测新 FROZEN 值期间的临时窗口（守卫未齐 + schema 已翻） | 低 | S5 与 S2 同批合入；窗口内禁止 confirmatory 操作（handoff 声明） |

### 7.3 业主通知点（不可静默）

- **N1（实施批合入前）**：sig 语义升级公告——历史 71 行（及全部存量 run 目录）从此与新 sig **不可比**；跨断代对账口径 = metric 值；`code_identity` 范围（src+scripts）确认。
- **N2（事件触发）**：任何 `results_rewrite_disclosed` 行产生即通报（理想为永不触发）。
- **N3（实施批内）**：B/C/D/E1 各追加一条 schema-2 `config_committed` 新行（新冻结 sig），RESULTS.md / dashboard 同步标注断代点。

---

## 8. 非目标（本设计明确不做）

- 不改 E3 forward 面（`forward_ledger.py` 已是机制级锚，INV-22 已证；它反为本设计的模板）。
- 不触 INV-10（`deterministic=True` / 跨机位一致）、INV-14（fold 覆盖断言）、INV-17（tie-break 成文化）、INV-07（ledger 锁）——各属独立切片。
- 不做 ledger 任何存量行改写、迁移、回填；不做 `runs/results/` 存量目录整理。
- 不引入 eval-capsule-v1 新 schema（缓议：若业主要求 eval 面也走 capsule 封印，再立切片，须带 `verify()` 补 P2）。
- 零代码改动随本设计稿成立；所有落码均在获批后的实施批。

---

## 附录 A — 披露行 schema（`results_rewrite_disclosed`，W4 唯一 ledger 写入面）

```json
{"ts": "<ISO-8601 UTC>", "event": "results_rewrite_disclosed", "phase": "B|C|D|E1",
 "config_sig": "<sig>", "sig_schema": 2,
 "reason": "<非空人读理由>", "requested_by": "<操作者/会话标识>",
 "old_artifacts": {"ic_state.parquet": "<sha256>", "...": "..."},
 "new_artifacts": {"ic_state.parquet": "<sha256>", "...": "..."}}
```

append-only 追加于 `runs/ledger.jsonl`；`list_runs` 对账面将其呈现为该 sig 的最新事件（取代 `confirmatory:first` 的 `latest_event` 位），保证重写不可隐身。
