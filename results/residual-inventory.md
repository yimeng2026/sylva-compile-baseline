# 残余缺陷档案：两条机械规则解释 95.4% 的语法损坏（2026-12-09）

## 主结论
对 **329 个 REAL（结论可信）** 的损坏文件，依次应用两条机械修复：
- **B 类**：`/-- … -/` 叠放 → 把较早那个改为 `/-`（核心层判据，见 R13）
- **A 类**：文档串结束符后的字面 `\n` → 还原为真实换行

| 结果 | 文件数 | 占比 |
|---|---|---|
| **修复后语法诊断清零** | **314** | **95.4%** |
| 仍有残余 | 15 | 4.6% |

> 这把"语料语法质量"从一堆零散错误收敛成一句可核对的话：
> **95.4% 的语法损坏由两个机械规则解释，只有 15 个文件需要人来读。**

## 15 个残余的分类

### 本档案判据的两次自我修正（写明，以免读者以为一次到位）
1. **第一版**用「行首出现保留字」判定撞名 → 把 `variable`、`instance`、`example`、`have`、`let`、
   `show` 这些**合法命令起始词**全部误报，得出「70 个文件」的错误数字（已删除该结论）。
2. **第二版**改为取 lean 报错里的 `unexpected token 'X'`，但没过滤标点 →
   `/--`、`:`、`\`、`=`、`!` 被当成"关键词"，仍是错的。
3. **本版（正确判据）**：`unexpected token 'X'` 中的 X 必须是**标识符形状**且**不属于合法命令关键字**。

### 修正后的分类
| 类 | 判据 | 文件数 | 明细 |
|---|---|---|---|
| **C1 保留字撞名** | lean 报 `unexpected token '<标识符>'`，该词是 Lean 保留字 | **1** | `MathAgent.lean` → `exists` |
| **C2 括号失衡（真字符丢失）** | 代码区 `([{{` 与 `)]}}` 数量不等 | **1** | `EllipticCurveReduction.lean`（失衡 +39，残余 28 处） |
| **C3 需逐处阅读** | 以上不成立（错误来自构造未收尾 / 注释形态） | **13** | `CookLevin_theorem.lean`, `Superconductivity_Meta_Theorem.lean`, `Superconductivity_Symmetry_Classification.lean`, `CP004.lean`, `DynamicalSystem.lean`, `EmergentMath.lean`, `LocalGlobalTemplate.lean`, `Renormalization_Group_Formalization.lean` |

### C2 的证据片段
```
| inputVar (i : ℕ          缺右括号
wiring : List (Option (ℕ× ℕ)
… = some (j, k) →j < i ∈k < i
```
（注意：这段一度被我错认成 `LowDepthLowerBound.lean` 的特征——见下节。）

## 一处对上一轮说法的更正
我上一轮称 `LowDepthLowerBound.lean` 是"字符丢失型损坏"。做完两类修复后它**诊断清零**，
说明那些括号出现在**注释体内**，不是代码缺陷。真正的 C2 文件是 `EllipticCurveReduction.lean`。
> 这是同一教训第三次出现：**拿错误上下文当机制，就会把现象写成结论。**

## 为什么 C1 不批量改名
`exists` 是字段名，改名会牵连同文件的 `{ exists := … }` 与 `obj.exists` 引用 ——
属**改语义**而非改格式。按 R11，批量化前必须逐文件验证并同步引用点，故此处只建清单。

## 数据
- `results/residual_classes.json`：314 清零 / 15 残余 + 括号失衡度
- `results/reserved_word_hits.json`：C1/C2/C3 取证明细（含每文件的 `unexpected token` 集合）
