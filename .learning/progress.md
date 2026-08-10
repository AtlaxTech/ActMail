# ActMail — Learning Progress

> 本文件是可删除的学习状态，不是产品或架构事实。持久学习记录见 `.learning/notes/`；架构与需求事实以 `PRD.md` / `TECH_DESIGN.md` 为准。

## 当前模块

- 模块 1 — Domain & Fixtures：EXPLAINING（Build 已验证，9 测试绿；原 Challenge 暂缓，先补基础讲解、源码带读与自由问答）
- 模块 0：PASS

## 模块进度

| 模块 | 状态 | 完成时间 |
|---|---|---|
| 0. Contract & Map | PASS | 2026-08-10 |
| 1. Domain & Fixtures | EXPLAINING | — |
| 2. Model Boundary | NOT STARTED | — |
| 3. Context & RAG | NOT STARTED | — |
| 4. Graph & Planning | NOT STARTED | — |
| 5. Permission & Resume | NOT STARTED | — |
| 6. Reliability | NOT STARTED | — |
| 7. API, UI & Trace | NOT STARTED | — |
| 8. Evals & Defense | NOT STARTED | — |

## 本次验证（模块 1）

- 环境：`.venv` 已建（python3.12.13），`pip install -e '.[dev]'` 装齐 pydantic/fastapi/langgraph/lancedb/openai 等。
- 测试：`.venv/bin/python -m pytest -q` → **9 passed in 0.02s**。
- 覆盖：4 封 fixture 加载、合法 plan 通过、未知工具名/额外参数/缺字段/约束违例/空收件人 被拒、低置信度无不确定性被拒（AC-8）、confidence 越界被拒。

## 用户已能解释的概念

- 模块 0：risk 数据源=registry 而非模型输出、两条不可删核心、文档职责边界。

## 当前理解缺口

- `schema / Pydantic model / type hint / Literal / union / discriminated union / validator / advisory risk / registry` 尚未完成从基础到代码的讲解与确认。
- 模块 1 原 Challenge 三题已暂缓，未计作答失败；只有完成讲解、自由问答且用户明确 ready 后，才会一次重写并提出 1 题。

## 学习笔记索引

- `.learning/notes/module-00-contract-map.md`
- `.learning/notes/module-01-domain-fixtures.md`

## 下一模块入口

- 当前入口：模块 1 Foundation Brief，从“数据为什么需要结构约束”开始讲解并带读代码。
- 模块 2 仍未开始；前置条件保持为模块 1 在 readiness 后通过 Challenge。
