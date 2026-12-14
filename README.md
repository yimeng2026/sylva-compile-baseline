# sylva-compile-baseline


> [!NOTE]
> **📌 仓库状态** · 🟢 活跃 · `Python` · 最近推送 2026-12-12 · 60 次提交 · **地基线 · TOE-SYLVA**
> 🏠 [账户主页](https://github.com/yimeng2026) ｜ 🗂 [全目录 garden-index](https://github.com/yimeng2026/garden-index) ｜ 📜 [运营登记 garden-registry](https://github.com/yimeng2026/garden-registry)

**目的**：给 TOE-SYLVA 的 Lean 语料建一份**可复算的编译基线**，回答一个此前从未被诚实回答过的问题——

> 这些 `.lean` 文件，到底有多少**真的被 Lean 接受过**？

答案不是"零 sorry 所以全通过"。现有 CI 的 `sorry-audit` 只做
`grep -rn '^\s*sorry\b'`，**从不编译**；所以"零 sorry"只证明"文件里没出现 `sorry` 这两个词"。

---

## 1. 实测结论（2026-12-08，本机 CPU，Lean `v4.29.0`＝仓库 pin 的 toolchain）

扫描范围：`sylva_formalization/SylvaFormalization`（排除 `mathlib4_extracted/`、`archive/`、构建目录）。

| 指标 | 数值 | 含义 |
|---|---:|---|
| `.lean` 文件总数 | **22,453**（3,173,765 行） | 语料规模，取自 TOE-SYLVA @ dfc8b037475d0487c2966b3afd03f0c473cb9f10 的仓库 tarball（sha256 `ec75fd8d…424b23c`）；**旧值 142,037 已撤回**，它含 vendored Mathlib |
| `import Mathlib` | **138,843（97.75%）** | 本机无 mathlib ⇒ **无法验证**（非"失败"） |
| 需要其它外部依赖 | 22 | 同上 |
| **不依赖 mathlib 的文件** | **3,172（2.23%）** | 本机唯一可判定的子集 |
| ├─ **空文件（0 字节/纯空白）** | **3,158** | 无内容，不得记为成果 |
| ├─ 自述占位文件（"占位…原文件为空"） | 2 | 同上 |
| ├─ 只有 `def`，无定理 | 4 | 同上 |
| └─ **含 `theorem/lemma/example`** | **8** | 见下 |
| 这 8 个的编译结果 | **8 个全部 COMPILE_ERROR** | **0 个通过** |
| 全语料 `sorry` | 词级 **5,749** / 代码区 **571**；`admit` 223 / **200** | 而 CI 报 0（口径不同）；**旧值 41,947 已撤回**（含依赖树），见 evidence-schema PR #55 |
| 全语料 `admit` | 223 | 同上 |
| 全语料 `axiom`/`opaque` | **260 / 0** | **二次更正**：上一轮我写 0 是因为行首锚定正则漏了 `re.M`（`^` 只匹配整串开头）。真值 260 条、分布在 83 个文件、200 个唯一名，含 `axiom CookLevin`、`axiom CircuitSAT_is_NPComplete`、`axiom yang_mills_mass_gap_axiom`、`axiom hodge_conjecture_axiom`、`axiom BSD_known_rank_0`、`axiom FirstFourZerosRH` ⇒ 旧的 263 数量级基本正确，指控恢复；名单见 evidence-schema `reports/toe-sylva-axioms-dfc8b03747.json` |
| 全语料 `native_decide` | 43 | 信任 kernel 的判定 |

**全语料声明密度**：行首 `theorem|lemma|example|def|…` 命中 **648,670** 次（TOE-SYLVA @ dfc8b037475d0487c2966b3afd03f0c473cb9f10 实测；**旧值 26,892,120 虚高约 41 倍**，因其统计了 vendored Mathlib）（下界，宽松式含 `protected` 会更高）。文件数与声明数都不能当作"已验证"的证据。

## 2. 抽样：装好 mathlib 就能编吗？

对 Mathlib 依赖型文件做分层抽样（25 个目录、每目录随机、seed=20261208、N=100；每目录枚举上限 400，见 §4 局限）：

| 分类 | n | 比例 |
|---|---:|---:|
| `NEEDS_MATHLIB`（**能解析**，只是缺依赖） | 91 | 91% |
| `SYNTAX_ERROR`（**解析就失败**，mathlib 救不了） | **9** | **9%** |

⇒ 至少 9% 的 Mathlib 依赖文件**在任何环境下都不可能曾被机器检验**。

## 3. 已定位的具体缺陷（可修）

| 缺陷 | 文件数 | 证据 |
|---|---:|---|
| 字面 `-\n`（转义未解释：`-/` 后跟反斜杠 n，导致 `import` 掉进注释、后续全部错位） | **30** | `Main_legacy.lean`、`Complexity/CookLevin_theorem.lean`、`CondensedMatter/CrystalStructure.lean` … |
| `import` 被粘在同行其它文本之后 | **21** | `defect_precise.json` |
| `=====` 出现在**块注释之外**（真会报错） | **6** | `SYLVA_Evolution.lean` 等 |
| `=====` 出现在块注释**之内**（合法 Lean，**不是缺陷**） | 66,166 | 见 §4 |

第 3 类是我自己第一版扫出来的假阳性——`markdown_separators=66,172` 看起来吓人，但精确定位后发现 66,166 个都在 `/- -/` 里，合法。

## 4. 方法学自陈（本项目自己也要被审计）

本轮我**三次推翻自己的中间结论**，全部记录在此，不删：

1. **第一版 harness 报"252 个文件编译通过"** → 假象：其中多数是 **0 字节空文件**（空文件当然编译通过），且声明正则漏了 `protected theorem`（严格 44,000 vs 宽松 83,000，漏 47%）。已重写为 v2，空文件/占位文件单独计类、**不得记为成果**。
2. **我据 `unexpected token '\'` 断言"LaTeX 混入 Lean"** → 错。真实原因是 `-/\n` 转义污染。而且我那次 LaTeX 扫描的正则写成了 `\\\\`（匹配两个反斜杠），报"0 个文件"属**假阴性**，不能当证据。
3. **`import_glued_after_token=66,253`** → 正则把正常换行算进去了。精确重测后是 **21**。
4. **局限**：抽样时每目录只枚举前 400 个文件，且 `os.walk` 顺序非随机，故 9% 是**有偏估计**；空文件判定只看 `strip()`；`import` 检测基于正则而非 Lean 的 AST。

## 5. 这些结论意味着什么

- 语料的**规模**（14 万文件、2,600 万声明关键词）**不等于**任何已验证内容。这与 `DEVELOPMENT_DIRECTIONS.md` 自己写的"操作数/文件数≠真实性指标"一致——现在有了量化版。
- 97.75% 的文件处于 **"从未编译、当前不可验证"** 状态：既不能说它对，也不能说它错。诚实档位是 **self-reported**，不是 `machine_checked`。
- 唯一在本机可判定的含定理子集，**8/8 编译失败**。
- 生态里**真正确过**的是另外两个小内核：`Synthesis.lean`（0 `sorry`，公理足迹仅 `propext/Classical.choice/Quot.sound`）与 `ScaleKill.lean`（**不依赖任何公理**）——它们只用 Std/core，能在无 mathlib 的机器上真编译。

## 6. 修复路线（按性价比）

1. **一行修**：把 30 个文件里的字面 `-\n` 还原成换行（+21 处 glued import）→ 使这些文件至少能解析。
2. **CI 真编译**（本仓 `templates/lean-compile-check.yml` 已给出可直接搬到 TOE-SYLVA 的版本）：用 `leanprover-community/setup-mathlib` 建依赖，对**有界 roots 子集**跑 `lake build`，把"grep sorry"换成"Lean 接受/拒绝"。**这一步才把 self-reported 变成 machine_checked。**
3. **空文件治理**：3,158 个空 `.lean` 应从"成果计数"里剔除或明确标注——它们贡献文件数，不贡献任何定理。
4. 只有 2 落地后，"我们有多少定理被机器接受"才有资格出现在任何对外文档里。

## 7. 复现

```bash
# 全部只读；本机需 elan + leanprover/lean4:v4.29.0（仓库 pin 的版本）
python scripts/scan_roots.py        # 项目结构 / 依赖 / 标记计数
python scripts/compile_baseline.py  # 分层：空/占位/仅定义/含定理 -> 真编译判定
python scripts/defect_precise.py    # 精确缺陷计数 + 依赖墙直接证据
python scripts/syntax_sample.py     # Mathlib 依赖文件的分层抽样判定
```
原始输出见 `results/`（JSON，逐文件可追）。目录路径写死为本地克隆位置，换机需改 `ROOT`。

---

**License**：Apache-2.0（与被审计仓库 TOE-SYLVA 的 `Synthesis`/`evidence-schema` 治理件一致）
**状态**：Under Suspicion —— 本文所有数字都由脚本产出、可被重跑推翻；若你的环境有 mathlib 并能 `lake build` 通过，请把结果提上来，我据此把档位改判为 `machine_checked` 并保留本次记录。

## 8. 本次交付自身的一个疏漏（已修正）

我最初把 `lean-compile-check.yml` 放进了本仓的 `.github/workflows/`。但本仓**没有 Lean 源文件**，而该 workflow 假定的工作目录是 `sylva_formalization/SylvaFormalization`，于是它会**恒定变红**——一个必然失败且不含信息的 CI 信号，正是这个项目要消除的东西。已移到 `templates/lean-compile-check.yml` 并加范围说明；真正生效的副本只存在于 TOE-SYLVA 的 PR #20。

另外本仓建仓时的 13 次逐文件推送触发了 11 次 Actions 运行（多次被并发取消），这也顺带证明 YAML 在 GitHub 侧可被正常解析。

## 9. 机器检验的最终裁决（CI，mathlib 可用）

本仓 README §2/§6 的推测已在 TOE-SYLVA 的 CI 上变成事实（run `48036989918`）：

* `lake update` 与 `lake exe cache get` **均成功** -> 该 pin 版本的 mathlib 缓存可获得，依赖墙能翻；
* 在此前提下逐个 `lake env lean` 编译含定理文件：**`RESULT pass=0 fail=7`**；
* 失败原因已从解析错误（第 8/37 行）推进为**证明错误**（`Tactic 'rfl' failed`、`unsolved goals`、`unknown tactic`，第 100-285 行）；
* 全量 `lake build` -> `build failed`。

同一次运行上，既有 `Core Sorry Audit` 与 `Lean Core Build (four audited targets)` 仍为 success - 这精确说明了旧绿灯为什么不能当作"已被 Lean 接受"。

详见 `results/ci_compile_evidence.md` 与 `results/repair_verification.json`（28/30 文件经修复后达到"可解析、仅缺依赖"状态；2 个仍有其它语法缺陷，未纳入）。

## 10. 负结果与指标自纠（2026-12-08）

第二轮修复前先逐项审计，发现**模式 census 虚报**：50 个命中文件里只有 2 个真正解析失败，48 个正常（`-\n` 在块注释里、`import` 出现在注释行）。因此**没有提交第二批文件修改**——按旧指标动手就会去改 48 个本来正常的文件。

同时 round 1 的效果被独立观测到：main 上 `import Mathlib` 生效文件 22,142 → **22,159（+17）**，解析阻塞文件从 8 → **2**。指标修正见 TOE-SYLVA PR #22，明细见 `results/NEGATIVE-RESULT-metric.md` 与 `results/metric_audit.json`。

## 11. 第三种缺陷类（2026-12-09）

`Tests/VerificationTests.lean` 是**双重编码不可逆损坏**（UTF-8 被按 GBK 解码后再存 UTF-8），
换行符与不可映射字节已丢失，**不修**；同类症状但可逆的 `RadiationTracker.lean` 已修（57 错误 → 0，TOE-SYLVA PR #23）。
详见 `results/DEFECT-CLASS-mojibake.md`（含建议的 CI mojibake 检测规则）。

明细见 `results/mojibake-census.md`：live 树仅 1 个命中、检测器 0 误报（24,811 文件）、另有 73 个「派生副本」命名文件（`_amputated` 36 / `_fixed` 15 / `_filled` 12 …）。

## 🔗 关联项目

| 项目 | 关系 |
|---|---|
| [garden-meta-audit](https://github.com/yimeng2026/garden-meta-audit) | CI 审计对象 |

**完整目录**：[garden-index](https://github.com/yimeng2026/garden-index)
