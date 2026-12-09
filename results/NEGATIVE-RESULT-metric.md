# 负结果：模式计数把 48 个无害文件报成缺陷（2026-12-08）

## 做了什么
第二轮修复前，先逐项审计 main 上被 census 命中的文件：对每个文件用仓库 pin 的
toolchain `leanprover/lean4:v4.29.0` 真跑 `lean`，按报错类型分
`PARSE_ERROR`（语法/解析阻塞）、`DEPS_ONLY`（只是缺 mathlib，解析正常）、`CLEAN`、`OTHER`。

## 结果（逐项，50 个文件）
```
flagged by pattern census : 50
解析正常 (DEPS_ONLY/CLEAN) : 48
真正解析阻塞               : 2
  - Superconductivity/RadiationTracker.lean
  - Tests/VerificationTests.lean
```
其中多个文件至今仍含字面 `-\n`（例如 `Complexity/CookLevin_theorem.lean`、
`Tutorial/BasicTutorial.lean`、`Tests/sylva_auto_proofs.lean`），
但**编译分类是 DEPS_ONLY**——因为那些 `\n` 位于块注释内部，Lean 不管。
`glued_import_files=21` 同理：多数是"注释行里出现了 import 这个词"。

## 结论
1. **round 2 无事可做**：`accepted=0`。如果我按旧指标动手，就会去改 48 个本来正常的文件——
   这正是本项目定义的「指标不等于事实」，而我差点犯在里面。
2. **round 1 的真实效果已被独立观测**：main 上 `import Mathlib` 生效文件数
   22,142 → **22,159（+17）**，说明那 17 个文件的 `import` 此前确实被困在坏注释里没有执行。
   同时解析阻塞文件数从 8（round 0 实测）降到 **2**。
3. **剩余 2 个是真语法缺陷**，不是格式问题：需要人工读原文决定意图，不能机器猜。

## 指标该怎么改（已提 PR）
TOE-SYLVA PR **#22** 把 census 换成：
- **确定性抽样真跑 `lean`**（按路径 sha256 取模，≤220 文件，不需要 mathlib：
  缺依赖与语法错误是不同消息，足以区分），输出 `PARSE_ERROR` 文件清单；
- **trapped-import 精确模式**：只匹配 `-/\n … import`（round-1 的真实故障形态）。

## 可复算
- 逐项结果：`results/metric_audit.json`（本 PR 附）
- 生成脚本：`scripts/audit_metric.py`


---

## ⚠️ 更正（2026-12-09 晚）：本文的核心数字是遮蔽型失明造成的低估

本文原称「50 个模式命中里 **48 个解析正常，只有 2 个真阻塞**」，并给出 `DEPS_ONLY` 分类。
**这个分类不成立**：`lean <file>` 在 import 无法解析时会**停止解析文件后续内容**，
所以"只有依赖错误"并不代表"语法没问题"，只代表"**没有给出语法判定**"。

合成对照（同 toolchain `leanprover/lean4:v4.29.0`）：

| 输入 | 带 import | 删除 import 整行后 |
|---|---|---|
| 不可解 import + 后文语法错 | 仅 `unknown module prefix 'Mathlib'` | **报出语法错** |
| 不可解 import + 语法正常 | 仅 import 错 | 无语法错（不误报） |

改用删除 import 的测法后，对 main（`7e6cb254ec`）确定性抽样 83 个文件实测：
**3 个语法损坏 / 80 个无语法错 / decisive 覆盖率 1.000 / 91 秒**：

| 文件 | 语法诊断数 |
|---|---|
| `MathematicalTools/LocalGlobalTemplate.lean` | 45 |
| `SYLVA_ActuarialMath.lean` | 6 |
| `Tutorial/BasicTutorial.lean` | 5 |

后两个正是本文当时当作对照的文件。原始逐项数据见 `results/strip_census_sample.json`。

**仍然成立的结论**：
1. 模式普查（任意字面 `\n` / 任意 `import` 前缀行）**确实虚报**——字面 `-\n` 多落在块注释内，无害；
2. 因此当时**没有提交第二批文件修改**，这个决定是对的；
3. `RadiationTracker.lean` 的修复有效（57 错 → 0、退出码 1 → 0）——该测试里 `import Lean` 可解，不受遮蔽影响。

**方法论收获**：分阶段流水线（解析→ elaboration→ 求值）里，**上游失败会静默下游检测**。
"未发现缺陷"必须附上"该检测在什么条件下才会生效 + 满足条件的样本占比"。
