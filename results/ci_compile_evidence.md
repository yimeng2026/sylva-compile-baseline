# CI 证据摘录 - 机器检验的编译基线

来源：TOE-SYLVA PR #20 / #21 的 `lean-compile-check` workflow（GitHub Actions，ubuntu-latest）。
run id `48036989918`（head `f85846cd4b`，含 28 个转义修复）。

## 环境事实

| 步骤 | 结果 | 含义 |
|---|---|---|
| Read pinned toolchain | success | 仓库 pin 的是 `leanprover/lean4:v4.29.0` |
| Install elan + toolchain | success | 工具链可安装（v1 在此失败，是我 workflow 的 bug，已修） |
| `lake update` | success | lakefile 依赖可解析 |
| **`lake exe cache get`** | **success** | **该 pin 版本的 mathlib 预编译缓存可获得 - 依赖墙可翻** |
| Compile theorem-bearing files | **failure** | **`RESULT pass=0 fail=7`** |
| Full `lake build`（informational） | 日志显示 `error: build failed` | 整包构建不通过 |

## 失败原因已不是解析，而是证明本身

```
FAIL Tutorial/BasicTutorial.lean
     :120:2 error: Tactic `rfl` failed: The left-hand side
       a.add zero = ... （结合律目标无法 rfl 闭合）
FAIL MathematicalTools/ProvingTechniques.lean
     :120:3 error: unknown tactic
     :119:76 error: unsolved goals
FAIL MathematicalTools/DynamicalSystem.lean
     :102:73 error: unexpected identifier; expected 'lemma'
FAIL MathematicalTools/Renormalization_Group_Formalization.lean
     :123:5 warning: unused variable `op`（后续 error 见完整日志）
FAIL MathematicalTools/LocalGlobalTemplate.lean
     :203:37 warning: unused variable `compat`
FAIL Superconductivity/Superconductivity_Pairing_Framework.lean
     :285:55 error: unexpected token '\'; expected 'lemma'
FAIL Tests/VerificationTests.lean
     :10:2 error: unexpected identifier; expected command（该文件未被本 PR 修复）
```

## 结论（严格对应证据）

1. 在 mathlib 可用环境下，**0/7 个不依赖 mathlib 的含定理文件通过 Lean 检验**。
2. 修复转义前它们停在解析阶段（第 8/37 行），修复后推进到第 100-285 行的**证明/策略错误**：
   修复有效，但**没有让任何定理成立**。
3. 因此这批形式化此前从未被机器检验过；现有 CI 的
   `Core Sorry Audit`（grep `^\s*sorry\b`）与 `Lean Core Build (four audited targets)`
   在同一提交上仍为 **success** - 说明既有绿灯不覆盖这些文件。
4. 整包 `lake build` 失败，故"22,179 文件 / 2,600 万声明"不能作为已验证规模引用。

## 复现

```bash
# 在 TOE-SYLVA 的 fix/escaped-newline-parse 分支
gh run view 48036989918 --log | grep -E 'PASS |FAIL |RESULT |build failed'
```
