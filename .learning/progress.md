# ActMail — Learning Progress

> 可删除的学习状态，不是产品或架构事实。持久记录见 `.learning/notes/`。

## 当前模块

- 模块 1 — Domain & Fixtures：EXPLAINING（按新流程重新讲解；Challenge 三题 DEFERRED，因教学设计未先讲术语）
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

## 本次验证（模块 1 Build）

- 环境：`.venv`（python3.12.13），`pip install -e '.[dev]'` 装齐。
- 测试：`.venv/bin/python -m pytest -q` → **9 passed in 0.02s**。
- 覆盖：4 封 fixture 加载、合法 plan 通过、未知工具名/额外参数/缺字段/约束违例/空收件人 被拒、低置信度无不确定性被拒（AC-8）、confidence 越界被拒。

## 用户已能解释的概念

- 模块 0：risk 数据源=registry 而非模型输出、两条不可删核心、文档职责边界。
- 模块 1 Q2（非正式尝试）：类型约束前置 vs 收 dict 后判断——方向正确。

## 仍需重答的问题

- 模块 1 三题 Challenge 标 DEFERRED（教学未先讲术语），回到 EXPLAINING 重新讲解后再 readiness gate。

## 学习笔记索引

- `.learning/notes/module-00-contract-map.md`
- `.learning/notes/module-01-domain-fixtures.md`

## 流程调整记录

- 2026-08-10：用户反馈"先考后讲太难、术语看不懂"。AGENTS.md/Playbook 已更新为"Teach before testing → Q&A → Readiness Gate → Challenge"。模块 1 回到 EXPLAINING，按九段式重讲。

## 下一模块入口

- 模块 2 — Model Boundary：FakeModel + live gateway。前置：模块 1 讲解 + Q&A + readiness + Challenge 通过。
