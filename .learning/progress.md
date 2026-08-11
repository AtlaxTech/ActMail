# ActMail — Learning Progress

> 可删除的当前状态，不是产品或架构事实。持久讲解、用户原始回答和 Challenge 见 `.learning/notes/`。

## 当前执行方式

- 2026-08-11 用户明确要求暂停逐轮互动式教学，改为连续完成剩余工程。
- 每个后续模块仍须：小步实现、真实验证、完整第一性原理笔记、Challenge 题目与口语化标准答案、聚焦 Git commit。
- 标准答案是导师参考，不冒充用户回答。没有用户独立作答时，学习掌握保持 `NOT_ASSESSED`，模块不因参考答案而标 `PASS`。
- 工程状态与学习掌握状态分开记录；最终手工 Product/Engineering/Interview Gate 仍由用户验收。

## 当前模块

- 工程：模块 7 — API, UI & Trace 已完成；模块 7 新增 API 测试 `11 passed`，全量 `61 passed`。
- 学习：模块 4–7 均为 `EXPLAINING / NOT_ASSESSED`；Challenge 已附导师参考答案，等待用户日后对照学习或独立作答。
- 下一工程停顿点：模块 8 — Evals & Defense 完成；随后执行最终对抗性测试、全量回归、README/文档校准。项目仍未完成。

## 模块进度

| 模块 | 工程状态 | 学习状态 | 证据 |
|---|---|---|---|
| 0. Contract & Map | COMPLETE | PASS | 文档契约与范围已确认 |
| 1. Domain & Fixtures | COMPLETE | PASS | 9 个 schema/fixture 测试；用户已作答 |
| 2. Model Boundary | COMPLETE | PASS | 累计 17 个测试；用户已作答 |
| 3. Context & RAG | COMPLETE | PASS | 累计 34 个测试；用户已作答 |
| 4. Graph & Planning | COMPLETE | EXPLAINING / NOT_ASSESSED | 累计 40 个测试；Challenge 标准答案已提供，用户未作答 |
| 5. Permission & Resume | COMPLETE | EXPLAINING / NOT_ASSESSED | 累计 45 个测试；精确批准、拒绝、SQLite resume 已验证 |
| 6. Reliability | COMPLETE | EXPLAINING / NOT_ASSESSED | 累计 50 个测试；幂等、crash recovery、partial/retry 已验证 |
| 7. API, UI & Trace | COMPLETE | EXPLAINING / NOT_ASSESSED | API 新增 11 passed，全量 61 passed；桌面/窄屏浏览器主链、0 console error/warning、截图已验证 |
| 8. Evals & Defense | NOT_STARTED | NOT_ASSESSED | — |

## 本次实际验证

- 2026-08-11：`.venv/bin/pytest -q` → `61 passed, 1 third-party deprecation warning`。
- 2026-08-11：模块 7 改动后原有 `.venv/bin/pytest -q` 检查仍为 `50 passed`（该次运行发生在新增 API tests 之前）。
- Browser：`/` → Analyze & Plan → exact approval → succeeded；13 条 timeline；4 个 action succeeded；0 console error/warning。
- Narrow viewport：有效宽 520px，document width 520px，卡片均在 16–504px，无横向溢出。
- 尚未实现：evals、最终对抗性测试、最终全量回归和 README 校准。不得标记项目完成。

## 已有学习证据

- 模块 0–3 的用户原始回答、纠正与重答保存在各自 module note。
- 模块 4 的用户掌握未验收；`NOT_RECORDED` 明确表示没有用户答案，不能用导师答案替代。

## Spaced Review 队列

- 2026-08-12：模块 1 Q1；模块 2 Q1；模块 3 Q1/Q2/Q3。
- 2026-08-14：模块 1 Q2；模块 2 Q2。
- 2026-08-18：`extra='forbid'` + bcc 泄露；repair 与网络错误边界；memory 形成机制；guard vs Hit@3；“model 不检索/system 检索”英文表达。
- 模块 4 暂不排复习：用户未独立作答。

## 下一模块入口

- 模块 8 — Evals & Defense。
- 对齐：TECH_DESIGN §13、§17；Playbook Module 8；PRD 全部 acceptance criteria。
- 计划范围：10+ case dataset、deterministic eval runner、指标和硬门槛、prompt-injection/adversarial cases、最终架构答辩标准答案、Module 8 学习笔记。
