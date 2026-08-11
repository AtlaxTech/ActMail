# ActMail — Learning Progress

> 可删除的学习状态，不是产品或架构事实。持久记录见 `.learning/notes/`。

## 当前模块

- 模块 1 — Domain & Fixtures：**PASS**（2026-08-11）
- 模块 2 — Model Boundary：NOT_STARTED（待用户确认开始 Build）

## 模块进度

| 模块 | 状态 | 完成时间 |
|---|---|---|
| 0. Contract & Map | PASS | 2026-08-10 |
| 1. Domain & Fixtures | PASS | 2026-08-11 |
| 2. Model Boundary | NOT_STARTED | — |
| 3. Context & RAG | NOT_STARTED | — |
| 4. Graph & Planning | NOT_STARTED | — |
| 5. Permission & Resume | NOT_STARTED | — |
| 6. Reliability | NOT_STARTED | — |
| 7. API, UI & Trace | NOT_STARTED | — |
| 8. Evals & Defense | NOT_STARTED | — |

## 本次验证（模块 1）

- 测试：`.venv/bin/python -m pytest -q` → **9 passed in 0.02s**。
- Challenge：Q1（slack.post 退单 vs registry）PASS、Q2（discriminated union vs 通用单子 Why/Why Not）PASS。
- 用户独立解释：discriminated union 把工具名校验+参数校验合并成一次 schema 校验、与 registry 无关；专用配料单 vs 通用单子的职责分离取舍。

## 用户已能解释的概念

- 模块 0：risk 数据源=registry 而非模型输出、两条不可删核心、文档职责边界。
- 模块 1：discriminated union、extra="forbid"、model_risk advisory、schema 边界阻止自由文本、类型约束前置 vs 收 dict 后判断。

## 仍需重答的问题

- 无阻塞。模块 1 已 PASS。

## Spaced Review 队列

- 2026-08-12 (+1d)：模块1 Q1 复述（slack.post 退单 + 与 registry 无关）。
- 2026-08-14 (+3d)：模块1 Q2 复述（专用 vs 通用单子职责分离）。
- 2026-08-18 (+7d)：补 extra='forbid' 机制名 + bcc 泄露反事实。

## 学习笔记索引

- `.learning/notes/module-00-contract-map.md`
- `.learning/notes/module-01-domain-fixtures.md`

## 下一模块入口

- 模块 2 — Model Boundary（预算 60m）：FakeModel + live gateway 接口、结构化 email analysis、schema repair 路径。停顿证据：fake 输出稳定 + schema repair 可见。前置：用户确认开始。
