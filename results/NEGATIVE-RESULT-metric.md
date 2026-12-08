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
