# ActMail — Learning Progress

> 可删除的学习状态，不是产品或架构事实。持久记录见 `.learning/notes/`。

## 当前模块

- 模块 3 — Context & RAG：**PASS**（2026-08-11）
- 下一模块：模块 4 — Graph & Planning（待用户确认开始 Build）

## 模块进度

| 模块 | 状态 | 完成时间 |
|---|---|---|
| 0. Contract & Map | PASS | 2026-08-10 |
| 1. Domain & Fixtures | PASS | 2026-08-11 |
| 2. Model Boundary | PASS | 2026-08-11 |
| 3. Context & RAG | PASS | 2026-08-11 |
| 4. Graph & Planning | NOT_STARTED | — |
| 5. Permission & Resume | NOT_STARTED | — |
| 6. Reliability | NOT_STARTED | — |
| 7. API, UI & Trace | NOT_STARTED | — |
| 8. Evals & Defense | NOT_STARTED | — |

## 本次验证（模块 3）

- 测试：`.venv/bin/python -m pytest -q` → **17 passed**（模块 3 新增）；回归 34/34 全绿。
- Build 交付：`app/retrieval/{embeddings,knowledge,memory,guard}.py` + `app/domain/context.py`（ContextHit/MemoryCandidate）+ `data/knowledge/*.md` + `tests/test_context_rag.py`。
- Challenge：Q1（三状态区分，4 轮辨析）PASS；Q2（Hit@3 失败回退 + guard 关系）PASS；Q3（英文，RAG 核心概念）PASS。
- 用户独立解释：三状态区分（邮件线程=run state 不进 memory/knowledge，memory 形成靠 run state 存活期提取偏好）；Hit@3 失败回退（按收益：换 LiveEmbedding > 改分块 > 调 threshold）；guard vs Hit@3 独立（引用真不真 vs 检索对不对）；RAG 核心概念（model 不检索/system 检索、chunk 省成本 94%）；FakeEmbedding 中文分词失效（按空格 split 对中文无效）。

## 用户已能解释的概念

- 模块 0：risk 数据源=registry 而非模型输出、两条不可删核心、文档职责边界。
- 模块 1：discriminated union、extra="forbid"、model_risk advisory、schema 边界阻止自由文本、类型约束前置 vs 收 dict 后判断。
- 模块 2：model proposal vs system fact、provider abstraction（Protocol 抽象 vs 具体实现）、schema repair 一次上限、raw dict 不离开 gateway 的类型层保证、provider abstraction 的代价（多一层抽象维护成本）。
- 模块 3：RAG（检索+生成，model 不检索/system 检索）、三状态区分（run/memory/knowledge）、chunk 为检索服务（不为 vector）、chunk 省成本（94%）、embedding 可选但主流（hybrid 最准）、Hit@3 失败回退（按收益排序）、guard vs Hit@3 独立、FakeEmbedding 中文分词失效、memory 形成机制（run state 存活期提取偏好）、provider abstraction（EmbeddingProvider）、evidence allowlist（引用边界）。

## 仍需重答的问题

- 无阻塞。模块 3 已 PASS。

## Spaced Review 队列

- 2026-08-12 (+1d)：模块1 Q1 复述（slack.post 退单 + 与 registry 无关）；模块2 Q1 复述（proposal vs fact + repair 流程 + raw dict 类型层不离开 gateway）；模块3 Q1 复述（邮件线程 vs 提取偏好）；模块3 Q2 复述（FakeEmbedding 中文分词失效 + Hit@3 优化排序）；模块3 Q3 复述（retrieve→build_plan 流向）。
- 2026-08-14 (+3d)：模块1 Q2 复述（专用 vs 通用单子职责分离）；模块2 Q2 复述（provider abstraction Why + 换 provider 反事实 + 限制）。
- 2026-08-18 (+7d)：补 extra='forbid' 机制名 + bcc 泄露反事实；补 repair 只管 schema 不管网络（模块6 Transient）；补模块3 memory 形成机制（run state 存活期提取）；补模块3 guard vs Hit@3 独立；补模块3"model 不检索/system 检索"英文表达。

## 学习笔记索引

- `.learning/notes/module-00-contract-map.md`
- `.learning/notes/module-01-domain-fixtures.md`
- `.learning/notes/module-02-model-boundary.md`
- `.learning/notes/module-03-context-rag.md`

## 下一模块入口

- 模块 4 — Graph & Planning（预算 90m）：LangGraph 状态机、build_plan 节点、plan→approval→execute→verify 编排。停顿证据：plan 能引用 retrieve 的 ContextHit；伪造 ref 被 guard 挡。前置：用户确认开始。Challenge 至少一题英文（Playbook §9）。
