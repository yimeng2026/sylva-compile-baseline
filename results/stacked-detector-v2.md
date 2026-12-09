# 叠放注释检测器 v2（嵌套感知版）实测档案（2026-12-09）

## 动机
v1 只匹配单行 `/-- … -/`，漏掉「跨行 doc 注释 + 紧随另一个 doc 注释」（`SAT.lean` 即如此：
#35 之后重测仍 9→9）。

## 召回率测试本身先出过错
第一次测出 **0/120**，我差点判定 v2 不可用。真实原因：**worktree 当时停在已批量修复的 #35 分支**，
我是在"已修好"的副本上测漏检。切回 `origin/main` 重测：**120/120 = 1.00**。
> 教训：性能测试前先核对被测对象的版本（`git rev-parse HEAD` 一行即可）。

## 全库（真实 main `dfc8b0374`）
命中 **331** = #35 已覆盖 **312** + 新覆盖 **19**。

## 19 个新候选的逐文件双向前后测
| 文件 | 叠放对数 | 修前语法诊断 | 修后 | 仅标记变化断言 |
|---|---|---|---|---|
| `Meta/MathAgent.lean` | 4 | 62 | 59 | ok |
| `SymmetricFunctions.lean` | 3 | 57 | 54 | ok |
| `MathematicalTools/Renormalization_Group_Formalization.lean` | 5 | 46 | 43 | ok |
| `MathematicalTools/EmergentMath.lean` | 1 | 45 | 44 | ok |
| `LowDepthLowerBound.lean` | 1 | 39 | 39 | ok |
| `MathematicalTools/LocalGlobalTemplate.lean` | 2 | 15 | 15 | ok |
| `NumberTheory/NumericalZeros.lean` | 1 | 12 | 12 | ok |
| `SAT.lean` | 1 | 9 | 9 | ok |
| `SYLVA_SymmetryProtectedPhases.lean` | 6 | 8 | 2 | ok |
| `SYLVA_FractionalStatistics.lean` | 6 | 7 | 1 | ok |
| `SYLVA_QuantumInformationUnity.lean` | 2 | 6 | 2 | ok |
| `SYLVA_Ethics.lean` | 1 | 1 | 0 | ok |
| `CourseChain/Zp.lean` | 5 | 5 | 5 | **断言拦截** |
| `CourseChain/Qp.lean` | 4 | 4 | 4 | **断言拦截** |
| `NPClass/Basic.lean` | 3 | 2 | 2 | **断言拦截** |
| `CookLevin/Encoding.lean` | 3 | 0 | 0 | **断言拦截** |
| `CookLevin/Reduction.lean` | 4 | 0 | 0 | **断言拦截** |
| `CookLevin/SAT.lean` | 5 | 0 | 0 | **断言拦截** |
| `NPClass/PolynomialTime.lean` | 1 | 0 | 0 | **断言拦截** |

统计：清零 **1**；改善未清零 7；无变化 4；**断言拦截 7**；**修前本就 0（假阳性）4**。

## 结论
| 指标 | v1（单行） | v2（嵌套感知） |
|---|---|---|
| 召回（已知正例） | 覆盖其类内全部 | 120/120 抽测 = **1.00** |
| 候选精确率 | 316/316 = **1.00** | 15/19 = **0.79** |
| 可批量性 | **可以**（#35：312 个全部清零） | **不可以**（仅 1 个清零） |

1. **v2 只能当发现器，不能当批量依据**；
2. 若直接批量这 19 个，会**改坏 7 个**（断言拦下的那些，`/---`、`/-!` 形态下不是纯标记变化）、
   并对 **4 个无缺陷文件做无谓改动** —— 这是 **R11** 的第二次数据证实；
3. 正确下一步是修 v2 的假阳性成因（叠放对之间是否真的没有声明、较早者是否确为 doc 而非普通 `/-`），
   而不是扩大批量范围。

## 数据
`results/v2_rows.json`：19 个文件的 pairs / before / after / safe 原始记录。
本 PR 不修改任何语料文件。
