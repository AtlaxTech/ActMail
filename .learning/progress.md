# ActMail — Learning Progress

> 可删除的当前状态，不是产品或架构事实。持久讲解、用户原始回答和 Challenge 见 `.learning/notes/`。

## 当前执行方式

- 2026-08-11 用户明确要求暂停逐轮互动式教学，改为连续完成剩余工程。
- 每个后续模块仍须：小步实现、真实验证、完整第一性原理笔记、Challenge 题目与口语化标准答案、聚焦 Git commit。
- 标准答案是导师参考，不冒充用户回答。没有用户独立作答时，学习掌握保持 `NOT_ASSESSED`，模块不因参考答案而标 `PASS`。
- 工程状态与学习掌握状态分开记录；最终手工 Product/Engineering/Interview Gate 仍由用户验收。

## 当前模块

- 工程：模块 5 — Permission & Resume 已完成，`45 passed`；下一步进入模块 6 — Reliability。
- 学习：模块 4 保持 `EXPLAINING` / `NOT_ASSESSED`；M4-Q1/Q2 已附导师参考答案，等待用户日后对照学习或独立作答。
- 下一工程停顿点：同一批准重复提交最多一个副作用；临时失败可恢复；部分成功只重试失败动作；相关测试全绿并完成 Module 6 笔记与聚焦提交。

## 模块进度

| 模块 | 工程状态 | 学习状态 | 证据 |
|---|---|---|---|
| 0. Contract & Map | COMPLETE | PASS | 文档契约与范围已确认 |
| 1. Domain & Fixtures | COMPLETE | PASS | 9 个 schema/fixture 测试；用户已作答 |
| 2. Model Boundary | COMPLETE | PASS | 累计 17 个测试；用户已作答 |
| 3. Context & RAG | COMPLETE | PASS | 累计 34 个测试；用户已作答 |
| 4. Graph & Planning | COMPLETE | EXPLAINING / NOT_ASSESSED | 累计 40 个测试；Challenge 标准答案已提供，用户未作答 |
| 5. Permission & Resume | COMPLETE | EXPLAINING / NOT_ASSESSED | 累计 45 个测试；精确批准、拒绝、SQLite resume 已验证 |
| 6. Reliability | NOT_STARTED | NOT_ASSESSED | — |
| 7. API, UI & Trace | NOT_STARTED | NOT_ASSESSED | — |
| 8. Evals & Defense | NOT_STARTED | NOT_ASSESSED | — |

## 本次实际验证

- 2026-08-11：`.venv/bin/python -m pytest -q` → `45 passed in 1.51s`。
- 已审计全部一方工程源码、fixture、测试、四份事实文档与 Module 0–4 学习材料。
- 尚未实现：工具执行幂等/失败恢复、API/UI/trace、eval/对抗性测试。不得标记项目完成。

## 已有学习证据

- 模块 0–3 的用户原始回答、纠正与重答保存在各自 module note。
- 模块 4 的用户掌握未验收；`NOT_RECORDED` 明确表示没有用户答案，不能用导师答案替代。

## Spaced Review 队列

- 2026-08-12：模块 1 Q1；模块 2 Q1；模块 3 Q1/Q2/Q3。
- 2026-08-14：模块 1 Q2；模块 2 Q2。
- 2026-08-18：`extra='forbid'` + bcc 泄露；repair 与网络错误边界；memory 形成机制；guard vs Hit@3；“model 不检索/system 检索”英文表达。
- 模块 4 暂不排复习：用户未独立作答。

## 下一模块入口

- 模块 6 — Reliability。
- 对齐：PRD FR-6、AC-7；TECH_DESIGN §12、§17；Playbook Module 6。
- 计划文件范围：持久 mock 外部系统、tool execution journal、幂等 key、错误分类/重试、失败注入、partial/retry 集成测试、Module 6 学习笔记。
