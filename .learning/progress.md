# ActMail — Learning Progress

> 可删除的学习状态，不是产品或架构事实。持久记录见 `.learning/notes/`。

## 当前模块

- 模块 2 — Model Boundary：**EXPLAINING**（Build 完成，讲解已写入 note，等待 Learner Q&A → readiness → Challenge）
- 模块 1 — Domain & Fixtures：PASS（2026-08-11）

## 模块进度

| 模块 | 状态 | 完成时间 |
|---|---|---|
| 0. Contract & Map | PASS | 2026-08-10 |
| 1. Domain & Fixtures | PASS | 2026-08-11 |
| 2. Model Boundary | EXPLAINING | — |
| 3. Context & RAG | NOT_STARTED | — |
| 4. Graph & Planning | NOT_STARTED | — |
| 5. Permission & Resume | NOT_STARTED | — |
| 6. Reliability | NOT_STARTED | — |
| 7. API, UI & Trace | NOT_STARTED | — |
| 8. Evals & Defense | NOT_STARTED | — |

## 本次验证（模块 2 Build）

- 测试：`.venv/bin/python -m pytest -q` → **17 passed in 0.03s**（模块 1 回归 9 + 模块 2 新增 8）。
- 模块 2 Build 交付：`app/model/{base,prompts,fake,live,gateway}.py` + `tests/test_model_boundary.py`。
- 停顿证据：FakeModel 5 次确定性、repair 成功路径（repair_attempts=1）、repair 失败→`OutputSchemaInvalid`。
- 待办：Learner Q&A → readiness → Challenge（model proposal vs system fact；provider abstraction）。

## 用户已能解释的概念

- 模块 0：risk 数据源=registry 而非模型输出、两条不可删核心、文档职责边界。
- 模块 1：discriminated union、extra="forbid"、model_risk advisory、schema 边界阻止自由文本、类型约束前置 vs 收 dict 后判断。
- 模块 2（待 Q&A/Challenge 确认）：model proposal vs system fact、provider abstraction、schema repair 一次上限。

## 仍需重答的问题

- 无阻塞。模块 1 已 PASS；模块 2 等待 Q&A。

## Spaced Review 队列

- 2026-08-12 (+1d)：模块1 Q1 复述（slack.post 退单 + 与 registry 无关）。
- 2026-08-14 (+3d)：模块1 Q2 复述（专用 vs 通用单子职责分离）。
- 2026-08-18 (+7d)：补 extra='forbid' 机制名 + bcc 泄露反事实。

## 学习笔记索引

- `.learning/notes/module-00-contract-map.md`
- `.learning/notes/module-01-domain-fixtures.md`
- `.learning/notes/module-02-model-boundary.md`

## 下一模块入口

- 当前模块 2 — Model Boundary：Build 完成，讲解已写入 `.learning/notes/module-02-model-boundary.md`。下一步是 Learner Q&A，用户明确"准备好"后出 Challenge（model proposal vs system fact；provider abstraction Why/Why Not）。
- 模块 3 — Context & RAG（待模块 2 PASS 后开始）。
