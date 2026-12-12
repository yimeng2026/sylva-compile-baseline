# A 类反例：`-/\n` 转义修复**不能批量执行**（2026-12-09）

对 17 个「含字面 `-/\n` 且已被 lean 确认有语法错」的文件，逐一应用
「把 `-/` 后的字面两字符 `\n` 还原为真实换行」，并用**同一仪器**重测
（删 import 整行 + 注入 `macro "Type*" => Type _`，toolchain `leanprover/lean4:v4.29.0`）。

| 文件 | 处数 | 修前语法诊断 | 修后 |
|---|---|---|---|
| `CondensedMatter/Superconductivity_Meta_Theorem.lean` | 29 | 11 | **41** (变差) |
| `EllipticCurveReduction.lean` | 30 | 4 | **28** (变差) |
| `MathematicalTools/CP004.lean` | 3 | 14 | 13 |
| `Complexity/CookLevin_theorem.lean` | 13 | 20 | 11 |
| `MillenniumProblems/BSD.lean` | 12 | 11 | 11 |
| `MathematicalTools/EmergentMath.lean` | 14 | 45 | 8 |
| `Meta/MathAgent.lean` | 43 | 62 | 7 |
| `MathematicalTools/DynamicalSystem.lean` | 1 | 6 | 5 |
| `NumberTheory/NumericalZeros.lean` | 8 | 12 | 5 |
| `Superconductivity/Superconductivity_Material_Derivation.lean` | 15 | 17 | 5 |
| `Superconductivity/Superconductivity_Pairing_Framework.lean` | 18 | 19 | 5 |
| `CondensedMatter/Superconductivity_Symmetry_Classification.lean` | 31 | 32 | 3 |
| `MathematicalTools/ProvingTechniques.lean` | 6 | 2 | **3** (变差) |
| `MathematicalTools/LocalGlobalTemplate.lean` | 7 | 15 | 2 |
| `MathematicalTools/Renormalization_Group_Formalization.lean` | 26 | 46 | 1 |
| `Tests/sylva_auto_proofs.lean` | 3 | 3 | 0 |
| `Tutorial/BasicTutorial.lean` | 7 | 5 | 0 |

**统计**：清零 **2** 个；改善但未清零 11 个；**变差 3 个**；不变 1 个。

## 机制（为什么同一个模式有两种后果）
1. **代码区**：文档串刚结束、`def/theorem` 被挤到闭合符同一行 —— 还原真换行**正确**（见 B 类批量 PR 与 `RadiationTracker`）。
2. **块注释内部**：该位置仍处于 `/- … -/` 打开状态。此时 `-/` 是**注释体内的意外闭合符**；
   把其后的字面 `\n` 变成真换行会使注释提前结束，
   **把原本被注释掉的中文散文暴露成代码**，语法错因此**增加**。

`EllipticCurveReduction.lean`（4 → 28）与 `CondensedMatter/Superconductivity_Meta_Theorem.lean`（11 → 41）
就是第 2 种，是本节标题的由来。

## 由此新增的规则（拟并入学说）
> **R11（模式化修复的批量禁令）**：任何基于文本模式的自动修复，在批量执行之前必须
> **逐文件做「修前 / 修后」双向前后测**；只要出现负收益样本，就禁止批量，改为
> **按语境分派**。判定语境的正确依据是「该位置是否在开启的块注释内」，
> 即必须先跟踪 `/-` 与 `-/` 的嵌套深度，而不是只看匹配到的模式本身。

## 与 B 类的对照（为什么那个可以批量）
B 类（叠放 doc 注释）的候选 316 个经逐文件重测 **316/316 全部改善到 0**，
且规则在语法层是**确定性**的（连续两个 `/-- … -/` 必然报错，已最小复现）——
所以 TOE-SYLVA PR #35 的批量是合法的。**同样是批量，差别在于有没有逐文件双向验证过。**

## 数据
`results/a_class_rows.json`：17 个文件的 `sites / before / after / safe` 原始记录。
本 PR **不修改任何语料文件**，只记录事实。
