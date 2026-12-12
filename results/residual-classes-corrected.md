# 残余分类的更正：C1 从 1 个变成 3 个，并发现仪器自己造出的第三类伪影

## 这次更正的起因
读那 13 个「C3 需逐处阅读」文件的原文时，发现它们**并不属于同一类**，而且
**我的分类器有一个概念性错误**。

## 错误：把「能当命令关键字」当成「能当标识符」
旧分类器在识别保留字撞名时，排除了 `class`、`axiom`、`have`、`with` 等词，
理由是「它们是合法命令关键字」。**这是概念混淆**：一个词能作为命令起始，
不代表它能被用作标识符。于是这些真缺陷被错分进 C3。

按 R15（判据取被测系统自身的报错，不加自造过滤）重跑后：

| 类 | 判据 | 文件数 | 变化 |
|---|---|---|---|
| **C1 保留字撞名** | lean 报 `unexpected token '<标识符>'` | **3** | 旧值 1 ⇒ **少报了 2 个** |
| **C4 Lean 3 关键字 `postulate`** | 全库无定义 + 核心拒绝 + 手册只有 `axiom` | **4** | 全新类 |
| **C2 括号失衡（真字符丢失）** | 代码区括号数量不等 | 1 | 不变 |
| **C3 仍需逐处阅读** | 以上皆非 | 剩余 | 从 13 缩小 |

C1 实际命中的保留字：`axiom`、`with`、`class`、`exists`、`have`
（例：`def materialSatisfiesAxiom (m : Material) (axiom : TheoryAxiom)`、
`let class := inferTenFoldClass sys`）。

## 新发现：仪器造成的第三类伪影（必须承认，不能当缺陷报）
最小复现（`leanprover/lean4:v4.29.0`，**无 Mathlib**）：

| 输入 | 结果 |
|---|---|
| `def S : Set Nat := { n \| n > 3 }` | **error: unexpected token '}'** |
| `example : Prop := ∃! n : Nat, n = 0` | **error: unexpected token '!'** |
| `example : Prop := ∀ n : Nat, n = n` | clean |

⇒ **集合构造式 `{ x \| … }` 与 `∃!` 都是 Mathlib 记法，不是核心语法。**
而普查为了绕开兄弟模块依赖会删掉 import，于是**用了这些记法的文件会被造出语法错**。
全库统计：**27 个文件使用集合构造式，4 个使用 `∃!`，4 个使用 `postulate`**。

## 因此本轮的结论是"停止继续分类"，而不是给出新数字
> 残余分类（含上面这张更正表）在 **PR #39 的 sound 仪器**（保留 Mathlib import、
> 只屏蔽包内 import、用 `lake env lean`）于 CI 实跑之前，**只能视为暂定值**。
> 继续用已知会造假冒错的尺子去细分缺陷类型，是在给错误增加精度外观。

`postulate` 这一类不受该限制影响：它在**有 Mathlib 时也不存在**（Lean 4 手册只有 `axiom`；
全库亦无任何 `macro/elab/syntax` 定义 `postulate`），所以 4 个文件是真缺陷，
修法是改成 `axiom`——但那会改变声明的语义类别（`def`/`theorem` vs 公理），
属**改语义**，按 R11 不批量，需逐处确认。

## 与已发布记录的关系
`results/residual-inventory.md`（PR #6）里的 C1=1 / C2=1 / C3=13 是**旧分类器的产物**，
本文件为其更正；原文保留不删。

## 数据
`results/residual_classes_corrected.json`：逐文件的 lean 报错保留字、`postulate` 命中、
以及更正说明；`results/notation_artifact_evidence.json`：最小复现输入与输出。
