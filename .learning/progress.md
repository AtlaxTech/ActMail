# ActMail — Learning Progress

> 可删除的当前状态，不是产品或架构事实。持久讲解、用户原始回答和 Challenge 见 `.learning/notes/`。

## 当前执行方式

- 2026-08-11 用户明确要求暂停逐轮互动式教学，改为连续完成剩余工程。
- 每个后续模块仍须：小步实现、真实验证、完整第一性原理笔记、Challenge 题目与口语化标准答案、聚焦 Git commit。
- 标准答案是导师参考，不冒充用户回答。没有用户独立作答时，学习掌握保持 `NOT_ASSESSED`，模块不因参考答案而标 `PASS`。
- 工程状态与学习掌握状态分开记录；最终手工 Product/Engineering/Interview Gate 仍由用户验收。

## 当前模块

- 工程：AI-native 产品重构正在进行；Module 9 Dimension 设计源迁移已完成，功能与浏览器改版尚未完成。
- 学习：模块 4–8 均为 `EXPLAINING / NOT_ASSESSED`；Challenge 与标准口语答案已记录，等待用户日后对照学习或独立作答。
- 交付：旧 Demo 仍可运行，但新的 Dimension UI/UX、Work Brief、Action Packet、RAG 证据镜头和运行地图尚在构建；不得标记本轮重构完成。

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
| 7. API, UI & Trace | COMPLETE | EXPLAINING / NOT_ASSESSED | Product Narrative remediation 后全量 83 passed；首屏定位、Presenter、approval、recovery、recovered、桌面/窄屏已验证 |
| 8. Evals & Defense | COMPLETE | EXPLAINING / NOT_ASSESSED | 10/10 eval cases；13/13 hard gates；全量 65 passed |
| Final Defense & Delivery | COMPLETE | EXPLAINING / NOT_ASSESSED | 15 个 adversarial tests；全量 82 passed；正常/失败/恢复/记忆/reset/窄屏浏览器复核通过 |
| 9. Dimension Design System | COMPLETE | EXPLAINING / NOT_ASSESSED | Refero Extended DESIGN.md、Tokens、CSS Variables、Tailwind Theme 已统一；用户未独立作答 |
| 10. AI-native Product Contract | COMPLETE | EXPLAINING / NOT_ASSESSED | PRD/TECH_DESIGN 已定义 Work Brief、Action Packet、Evidence Lens、Run Map 和可复算效率指标 |
| 11. Work Brief Projection | COMPLETE | EXPLAINING / NOT_ASSESSED | 7 个新投影测试；API/Work Brief/adversarial 合计 36 passed；用户未独立作答 |

## 本次实际验证

- 2026-08-11：锁定 Refero Dimension style `fbcf9cbb-7c6b-449d-862a-bce521a8ab1d` 和 1440×1024 官方参考图。
- 2026-08-11：旧 ChatGPT `DESIGN.md`、`tokens.json`、`variables.css`、`theme.css` 已替换为 Dimension 设计源；本轮功能与视觉实现仍为 IN_PROGRESS。
- 2026-08-11：PRD/TECH_DESIGN 已将逐封 Analyze 流程替换为整批 Work Brief，并明确每封邮件仍保持独立 LangGraph run 与 exact approval 边界。
- 2026-08-11：`tests/test_work_brief.py` → `7 passed`；API + Work Brief + adversarial → `36 passed`。Repeated prepare 复用同一组 run_id，Project Alpha/Contract/HR/Newsletter 分类符合真实 state。
- 2026-08-11：Work Brief 后端检查点全量 `.venv/bin/pytest -q` → `90 passed`；eval → `10/10 cases, 13/13 hard gates, Overall PASS`。

- 2026-08-11：`.venv/bin/pytest -q` → `61 passed, 1 third-party deprecation warning`。
- 2026-08-11：模块 7 改动后原有 `.venv/bin/pytest -q` 检查仍为 `50 passed`（该次运行发生在新增 API tests 之前）。
- Browser：`/` → Analyze & Plan → exact approval → succeeded；13 条 timeline；4 个 action succeeded；0 console error/warning。
- Narrow viewport：有效宽 520px，document width 520px，卡片均在 16–504px，无横向溢出。
- 2026-08-11：`.venv/bin/python evals/runner.py` → `10/10 cases, 13/13 gates, Overall PASS`。
- 2026-08-11：`.venv/bin/pytest -q` → `65 passed, 1 third-party deprecation warning`。
- 2026-08-11：`tests/test_adversarial.py` → `15 passed`；发现并修复 checkpoint/projection 漂移与 poisoned resume input。
- 2026-08-11：浏览器失败链 → failure armed → partial（calendar 2 attempts）→ retry → succeeded（3 attempts）；verified receipts 可见；0 page console error/warning。
- 2026-08-11：浏览器 Reset 检查发现并修复 busy/render 顺序；修复后 Analyze 与 failure buttons 恢复 enabled。
- 2026-08-11：窄屏有效宽 473px，document width 473px，7 张卡片 16–457px，无横向溢出。
- 2026-08-11：最终 `.venv/bin/pytest -q` → `82 passed, 1 third-party deprecation warning`。
- 2026-08-11：最终 `.venv/bin/python evals/runner.py` → `10/10 cases, 13/13 gates, Overall PASS`。
- 2026-08-11：用户指出 Demo 的产品价值不可见；原 UI 被诊断为按内部技术模块而非用户因果问题组织，不能把工程完成冒充产品表达完成。
- 2026-08-11：Demo Product Narrative remediation 相关 API/adversarial tests → `29 passed`；全量 `.venv/bin/pytest -q` → `83 passed, 1 third-party deprecation warning`。
- 2026-08-11：改版后 eval → `10/10 cases, 13/13 gates, Overall PASS`；plan p95 `33.04 ms`，approved p95 `15.53 ms`。
- 2026-08-11：Browser 首屏展示 AI/Code/User/Receipt 责任边界；approval 显示 `2 safe / 2 waiting / 0 early`；普通成功显示 `4/4 / 2 / 4`。
- 2026-08-11：Browser 故障链显示 partial 后只有一个首屏可见定向 Retry；恢复终态显示 3 个动作保持 1 attempt、1 个动作被重试、4/4 receipts；action attempts 为 `1, 1, 1, 3`；console 0 error/warning。
- 2026-08-11：Browser 窄屏有效宽 520px、document width 520px；outcome 与 approval 卡片位于 16–504px，无横向溢出；临时 viewport 已恢复。

## 已有学习证据

- 模块 0–3 的用户原始回答、纠正与重答保存在各自 module note。
- 模块 4 的用户掌握未验收；`NOT_RECORDED` 明确表示没有用户答案，不能用导师答案替代。

## Spaced Review 队列

- 2026-08-12：模块 1 Q1；模块 2 Q1；模块 3 Q1/Q2/Q3。
- 2026-08-14：模块 1 Q2；模块 2 Q2。
- 2026-08-18：`extra='forbid'` + bcc 泄露；repair 与网络错误边界；memory 形成机制；guard vs Hit@3；“model 不检索/system 检索”英文表达。
- 模块 4 暂不排复习：用户未独立作答。

## 下一入口

- 用户按 README 启动项目，打开 `Show presenter mode`，按内置 90 秒脚本执行 Product Demo Gate。
- 用户阅读模块 4–8 与 Final Defense 笔记后，可恢复 Challenge/Engineering/Interview Gate。
- 在用户亲自完成这些 Gate 前，学习状态继续保持 `NOT_ASSESSED`，不冒充 guided build PASS。
