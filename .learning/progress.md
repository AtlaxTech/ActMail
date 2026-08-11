# ActMail — Learning Progress

> 可删除的学习状态，不是产品或架构事实。持久记录见 `.learning/notes/`。

## 当前模块

- 模块 2 — Model Boundary：**PASS**（2026-08-11）
- 下一模块：模块 3 — Context & RAG（待用户确认开始 Build）

## 模块进度

| 模块 | 状态 | 完成时间 |
|---|---|---|
| 0. Contract & Map | PASS | 2026-08-10 |
| 1. Domain & Fixtures | PASS | 2026-08-11 |
| 2. Model Boundary | PASS | 2026-08-11 |
| 3. Context & RAG | NOT_STARTED | — |
| 4. Graph & Planning | NOT_STARTED | — |
| 5. Permission & Resume | NOT_STARTED | — |
| 6. Reliability | NOT_STARTED | — |
| 7. API, UI & Trace | NOT_STARTED | — |
| 8. Evals & Defense | NOT_STARTED | — |

## 本次验证（模块 2）

- 测试：`.venv/bin/python -m pytest -q` → **17 passed in 0.03s**（模块 1 回归 9 + 模块 2 新增 8）。
- Build 交付：`app/model/{base,prompts,fake,live,gateway}.py` + `tests/test_model_boundary.py`。
- Challenge：Q1（proposal vs system fact + repair 流程）PASS；Q2（provider abstraction Why/反事实/限制）PASS（Q3 一次重答后通过）。
- 用户独立解释：model proposal（raw dict）vs system fact（EmailAnalysis），raw dict 不离开 gateway（类型层保证）；provider abstraction（说明书≠人，换 provider 只改一个实现，代价是多一层抽象维护成本）；schema repair 一次上限。

## 用户已能解释的概念

- 模块 0：risk 数据源=registry 而非模型输出、两条不可删核心、文档职责边界。
- 模块 1：discriminated union、extra="forbid"、model_risk advisory、schema 边界阻止自由文本、类型约束前置 vs 收 dict 后判断。
- 模块 2：model proposal vs system fact、provider abstraction（Protocol 抽象 vs 具体实现）、schema repair 一次上限、raw dict 不离开 gateway 的类型层保证、provider abstraction 的代价（多一层抽象维护成本）。

## 仍需重答的问题

- 无阻塞。模块 2 已 PASS。

## Spaced Review 队列

- 2026-08-12 (+1d)：模块1 Q1 复述（slack.post 退单 + 与 registry 无关）；模块2 Q1 复述（proposal vs fact + repair 流程 + raw dict 类型层不离开 gateway）。
- 2026-08-14 (+3d)：模块1 Q2 复述（专用 vs 通用单子职责分离）；模块2 Q2 复述（provider abstraction Why + 换 provider 反事实 + 限制）。
- 2026-08-18 (+7d)：补 extra='forbid' 机制名 + bcc 泄露反事实；补 repair 只管 schema 不管网络（模块6 Transient）。

## 学习笔记索引

- `.learning/notes/module-00-contract-map.md`
- `.learning/notes/module-01-domain-fixtures.md`
- `.learning/notes/module-02-model-boundary.md`

## 下一模块入口

- 模块 3 — Context & RAG（预算 70m）：confirmed memory、LanceDB ingestion/retrieval、evidence refs。停顿证据：正确资料进入 top 3；伪造 ref 被 guard。前置：用户确认开始。Challenge 至少一题英文（Playbook §9）。
