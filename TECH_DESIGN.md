# ActMail

## Technical Design

| 字段 | 内容 |
|---|---|
| 文档状态 | Demo v0.1 / Ready for Build |
| 架构目标 | 一天内交付可运行、可解释、可恢复的 Agent vertical slice |
| 运行边界 | 单用户、本地进程、种子数据、模拟外部工具 |
| 设计原则 | Model proposes; deterministic runtime validates, authorizes, executes, and verifies |

## 1. 设计目标与非目标

### 1.1 设计目标

- 用显式状态图表达多步骤 Agent 工作流，而不是不可见的聊天循环；
- 用结构化模型约束 LLM 输出，使计划、工具参数和状态可验证；
- 区分线程内运行状态、跨线程用户记忆和检索知识；
- 在外部写操作前建立可持久化、可恢复的 human-in-the-loop 中断；
- 对写操作提供幂等、审计、失败分类和部分成功语义；
- 同一套业务逻辑支持确定性模拟、自动化评估和真实模型；
- 在 UI 中暴露上下文来源、节点状态、耗时、token 与成本。

### 1.2 非目标

- 不接真实邮件、日历、身份认证和 OAuth；
- 不实现开放式 ReAct 循环、多 Agent 协作或任意工具发现；
- 不训练或微调模型，不部署 PyTorch/JAX/vLLM 推理服务；
- 不构建分布式任务队列、生产级多租户权限或云基础设施；
- 不追求通用 RAG 平台，只支持少量固定演示资料；
- 不用复杂前端框架扩张当天范围。

## 2. 系统架构

```mermaid
flowchart LR
    U["Browser UI\nJinja + Vanilla JS"] -->|"HTTP / JSON"| API["FastAPI API"]
    API --> SVC["Application Service"]
    SVC --> G["LangGraph Workflow"]

    G --> MG["Model Gateway"]
    MG --> LIVE["OpenAI-compatible Provider"]
    MG --> MOCK["Deterministic Fake Model"]

    G --> RET["Context Retriever"]
    RET --> MEM["Confirmed User Memory\nSQLite"]
    RET --> VDB["Project / Policy Knowledge\nLanceDB"]

    G --> POL["Permission Policy"]
    G --> REG["Typed Tool Registry"]
    REG --> MAIL["Mock Mail Tool"]
    REG --> CAL["Mock Calendar Tool"]
    REG --> TASK["Mock Task Tool"]

    G --> CP["Graph Checkpoints\nSQLite Saver"]
    SVC --> DB["Domain + Audit Store\nSQLite"]
    API --> DB
```

### 2.1 组件职责

| 组件 | 单一职责 |
|---|---|
| Browser UI | 展示 Inbox、结构化理解、来源、行动、批准卡片、运行时间线；提交用户决定 |
| FastAPI API | 请求/响应验证、运行入口、批准入口、状态查询和错误映射 |
| Application Service | 用例编排、活动运行约束、事务边界、API 与状态图之间的适配 |
| LangGraph Workflow | 节点顺序、条件分支、中断/恢复、checkpoint 和运行状态演进 |
| Model Gateway | 统一 live/fake provider；只返回经过 Pydantic 验证的领域对象 |
| Context Retriever | 合并已确认用户记忆和知识检索结果，保留来源与分数 |
| Permission Policy | 根据工具、副作用、参数和当前批准记录做确定性 allow/interrupt/deny 判断 |
| Typed Tool Registry | 工具 schema、风险、执行器、幂等策略和错误分类的唯一登记处 |
| Domain Store | 邮件、记忆、运行、行动、工具执行、批准和事件记录 |
| Audit Timeline | 面向 UI 和评估提供按 run_id 排序的不可变事件流 |

## 3. 技术选型

### 3.1 决策表

| 决策 | 选择 | Why | Why Not / 替代方案 | 生产演进 |
|---|---|---|---|---|
| 语言 | Python 3.12 | 对齐岗位技术栈；LLM、RAG、Agent 和评估生态集中；类型提示足够表达结构契约 | Java 能复用既有经验，但会增加 Agent 库和示例适配成本 | 保持 Python；性能热点再下沉 |
| API | FastAPI + Pydantic v2 | 输入、输出和错误契约显式；自动 OpenAPI；同一领域模型可用于模型输出验证 | Flask 约束较弱；Django 对一天 Demo 过重；Streamlit 直连业务层会弱化 API 边界 | 拆分 API worker，增加认证和限流 |
| Agent 编排 | LangGraph `StateGraph` | 显式节点/边；支持 checkpoint、interrupt/resume 和状态检查；适合授权式自主 | 高层预制 Agent 隐藏控制流；自写 FSM 学习价值高但需自造持久化；Temporal/Celery 基础设施过重 | Postgres checkpointer 或 Temporal 驱动长任务 |
| 模型访问 | OpenAI SDK 兼容网关 + 可注入 FakeModel | provider 可替换；支持真实运行与无密钥验收；便于记录 model/prompt/version | 业务代码直调单一模型难测试；本地模型和 vLLM 超出当天硬件/部署范围 | 根据任务路由模型；引入自托管推理或备用 provider |
| 输出约束 | Pydantic schema + provider structured output | 拒绝自由文本计划；工具名、参数、风险和不确定性可验证 | 仅靠 prompt 约定 JSON 容易漂移；正则解析脆弱 | schema 版本化、兼容迁移、约束解码 |
| 业务数据 | SQLite + 标准 `sqlite3` repository | 零服务依赖；ACID；可直接演示事务、唯一约束和幂等 | ORM 在固定小 schema 上增加抽象；Postgres 对一天 Demo 增加运维 | Postgres + SQLAlchemy/Alembic |
| Graph checkpoint | `langgraph-checkpoint-sqlite` | 本地持久化 interrupt 状态；刷新/进程重启后可恢复 | 内存 saver 无法证明恢复；和业务表完全自建会重复框架能力 | PostgresSaver，独立 checkpoint 数据库 |
| 向量检索 | 本地 LanceDB | 嵌入式 vector DB，无独立服务；支持 metadata 与相似度查询 | Pinecone/Qdrant 需要服务；FAISS 不负责业务元数据持久化；纯 FTS 无法覆盖语义检索 | pgvector 或托管向量库，增加 hybrid rerank |
| UI | Jinja2 + Vanilla JS/CSS | 单进程、无构建链；足够展示三栏 UI 和轮询状态 | React/Vue 能提供更强交互，但会稀释当天 AI 工程重点；Streamlit 重跑模型不利于清晰状态边界 | React/Next.js 前端，SSE/WebSocket 流式事件 |
| 测试 | pytest + fake model/tools | 快速、确定性；覆盖 schema、路由、门禁、幂等和 eval | 只做手工演示无法证明可靠性 | CI、provider contract tests、回放数据集 |

### 3.2 有意不选的能力

- **不微调模型**：当天问题是工作流可靠性和产品行为，不是基础模型能力不足；先用 eval 证明 prompt/RAG/工具边界的错误分布，再判断是否需要微调。
- **不部署 vLLM**：岗位虽包含 inference/serving，但本 Demo 没有 GPU 与吞吐需求。面试时应说明 batching、KV cache、quantization、模型路由和服务 SLO 是生产扩展，而不是伪装进一天范围。
- **不接真实第三方 API**：OAuth、速率限制和真实副作用会占用主要时间并降低重复演示能力；用契约一致的 mock adapter 保留替换点。
- **不做开放式工具循环**：工具集合固定且写操作敏感，planner-executor 比自主循环更易验证、门禁和恢复。

## 4. 代码组织

```text
ActMail/
├── app/
│   ├── api/                 # routes, request/response DTOs, error mapping
│   ├── domain/              # enums, Pydantic models, policy objects
│   ├── workflow/            # graph, state, nodes, routing
│   ├── model/               # live/fake gateways, prompt registry
│   ├── retrieval/           # memory + LanceDB retrieval
│   ├── tools/               # registry, contracts, mock adapters
│   ├── persistence/         # sqlite repositories and migrations/bootstrap
│   ├── observability/       # trace events, token/cost accounting
│   ├── templates/           # server-rendered shell
│   └── static/              # app.js, styles.css
├── data/
│   ├── fixtures/            # emails, calendar, policies, eval cases
│   └── .gitkeep             # generated DB files ignored
├── evals/
│   ├── dataset.jsonl
│   └── runner.py
├── tests/
├── PRD.md
├── TECH_DESIGN.md
├── LEARNING_PLAYBOOK.md
├── pyproject.toml
└── .env.example
```

依赖方向必须保持：`api -> application/workflow -> domain`；adapter 可以依赖 domain contract，domain 不得导入 FastAPI、LangGraph、SQLite、LanceDB 或 provider SDK。

## 5. 核心领域模型

### 5.1 状态枚举

```python
class RunStatus(StrEnum):
    CREATED = "created"
    ANALYZING = "analyzing"
    RETRIEVING = "retrieving"
    PLANNING = "planning"
    EXECUTING_SAFE = "executing_safe"
    AWAITING_APPROVAL = "awaiting_approval"
    EXECUTING_APPROVED = "executing_approved"
    VERIFYING = "verifying"
    SUCCEEDED = "succeeded"
    PARTIAL = "partial"
    REJECTED = "rejected"
    FAILED = "failed"

class ActionStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    AWAITING_APPROVAL = "awaiting_approval"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    REJECTED = "rejected"
    SKIPPED = "skipped"
```

### 5.2 模型输出契约

`EmailAnalysis`：

- `intent: Literal[...]`
- `priority: low | normal | high`
- `summary: str`
- `entities: EmailEntities`
- `retrieval_query: str`
- `confidence: float [0, 1]`
- `uncertainties: list[str]`

`AgentPlan`：

- `goal: str`
- `rationale: str`
- `evidence_refs: list[EvidenceRef]`
- `actions: list[ProposedAction]`
- `requires_user_clarification: bool`
- `clarification_question: str | None`

`ProposedAction` 使用 discriminated union。每种工具都有独立 args model；模型不能发明未注册工具或额外参数。

### 5.3 工作流状态

```python
class RunState(TypedDict, total=False):
    run_id: str
    thread_id: str
    user_id: str
    email_id: str
    email: Email
    analysis: EmailAnalysis
    context_hits: list[ContextHit]
    plan: AgentPlan
    action_results: list[ActionResult]
    pending_approval: ApprovalRequest | None
    approval_decision: ApprovalDecision | None
    confirmed_memory: list[MemoryCandidate]
    errors: list[RunError]
    status: RunStatus
    usage: UsageSummary
```

状态只保存可序列化的小对象和引用；不保存数据库连接、SDK client 或完整秘密配置。

## 6. Agent 工作流

```mermaid
stateDiagram-v2
    [*] --> load_email
    load_email --> analyze_email
    analyze_email --> retrieve_context
    retrieve_context --> build_plan
    build_plan --> guard_plan
    guard_plan --> finalize: no action / insufficient evidence
    guard_plan --> execute_safe: valid plan
    execute_safe --> permission_gate
    permission_gate --> execute_approved: no risky action
    permission_gate --> awaiting_approval: risky action
    awaiting_approval --> execute_approved: approve
    awaiting_approval --> reject_actions: reject
    execute_approved --> verify
    reject_actions --> verify
    verify --> persist_confirmed_memory
    persist_confirmed_memory --> finalize
    finalize --> [*]
```

### 6.1 节点契约

| Node | 输入 | 输出 | 是否可重试 | 副作用 |
|---|---|---|---|---|
| `load_email` | email_id | Email | 否 | 无 |
| `analyze_email` | Email | EmailAnalysis | 临时错误最多 2 次；schema repair 1 次 | 模型调用 |
| `retrieve_context` | analysis + user_id | ContextHit[] | 读失败最多 2 次 | 只读 |
| `build_plan` | email + analysis + context | AgentPlan | 临时错误最多 2 次；schema repair 1 次 | 模型调用 |
| `guard_plan` | plan + evidence | validated plan / deny reason | 否 | 无 |
| `execute_safe` | safe actions | results | 仅按工具策略 | 可逆或只读 mock side effect |
| `permission_gate` | risky actions | interrupt payload | 否 | checkpoint + approval request |
| `execute_approved` | approved exact payload | results | 仅幂等工具可重试 | mock external writes |
| `verify` | actions + receipts | terminal status | 读检查可重试 | 只读 |
| `persist_confirmed_memory` | explicit memory decision | memory receipt | 幂等写 | 本地写入 |
| `finalize` | full state | summary | 否 | audit summary |

### 6.2 两次模型调用预算

1. `analyze_email`：只做意图、实体、不确定性与检索查询；
2. `build_plan`：在获得上下文后生成受约束的行动计划与草稿。

执行、门禁、重试、验证和状态迁移均由确定性代码完成。不得让模型声称工具已执行。

## 7. Tool Calling 与权限模型

### 7.1 工具登记

| Tool | 类别 | 风险 | 默认策略 | 验证方式 |
|---|---|---:|---|---|
| `mail.save_draft` | 可逆写 | Low | 自动 | 按 draft_id 读取 |
| `calendar.find_slots` | 只读 | Low | 自动 | 返回候选 slot 列表 |
| `task.create` | 本地可逆写 | Medium | Demo 自动 | 按 task_id 读取 |
| `mail.send` | 不可逆外部写 | High | 必须批准 | 返回 message receipt |
| `calendar.create_event` | 外部写 | High | 必须批准 | 按 event_id 读取 |

每个工具注册项包含：`name`、`description`、`args_schema`、`result_schema`、`risk`、`side_effect`、`approval_required`、`idempotency_strategy`、`timeout_ms` 和 `executor`。

### 7.2 权限判定

`PermissionPolicy.decide(action, state) -> ALLOW | INTERRUPT | DENY`，按以下顺序执行：

1. 工具是否存在且参数通过 schema；
2. 行动引用的事实是否存在于邮件或上下文证据；
3. 工具风险是否允许自动执行；
4. 是否存在与当前 `payload_hash` 完全匹配、未消费的批准；
5. 运行是否仍处于允许执行的状态。

模型输出的 `risk` 只供解释，最终风险由 registry 覆盖，不能由模型降级。

### 7.3 批准对象

`ApprovalRequest` 保存 `approval_id`、`run_id`、行动与完整参数、`payload_hash`、创建时间和状态。恢复时只执行 hash 匹配的行动；参数被编辑后必须生成新批准请求。

## 8. API 设计

| Method | Path | 用途 | 关键响应 |
|---|---|---|---|
| GET | `/api/emails` | 列出种子邮件 | `list[EmailSummary]` |
| GET | `/api/emails/{email_id}` | 获取邮件详情 | `EmailDetail` |
| POST | `/api/runs` | 创建并运行到结束或批准点 | `RunView` |
| GET | `/api/runs/{run_id}` | 查询最新运行状态 | `RunView` |
| GET | `/api/runs/{run_id}/events` | 查询时间线 | `list[TraceEvent]` |
| POST | `/api/runs/{run_id}/decision` | 批准/拒绝并恢复 | `RunView` |
| POST | `/api/runs/{run_id}/retry` | 重试可恢复失败 | `RunView` |
| GET | `/api/work-brief` | 读取由现有 runs 确定性投影的工作简报 | `WorkBriefView` |
| POST | `/api/work-brief/prepare` | 只为没有历史 run 的邮件创建运行，然后返回简报 | `WorkBriefView` |
| POST | `/api/demo/reset` | 重建 fixture 数据 | `ResetReceipt` |
| GET | `/health` | 本地健康检查 | provider/store/graph 状态 |

关键 HTTP 语义：

- `409`：同一邮件存在活动运行、重复或过期批准、状态不允许；
- `422`：请求或工具参数不合法；
- `503`：模型或外部 adapter 暂时不可用；
- 所有错误返回稳定的 `code`、`message`、`retryable`、`run_id`，不返回堆栈。

当天使用短轮询查询状态，不实现 SSE/WebSocket。

## 9. 数据与持久化

### 9.1 SQLite 业务表

| 表 | 关键字段 / 约束 |
|---|---|
| `emails` | `id PK`, sender, recipients_json, subject, body, received_at |
| `user_memories` | `id PK`, user_id, key, value_json, source_run_id, confirmed_at, `UNIQUE(user_id,key)` |
| `runs` | `id PK`, thread_id, email_id, status, version, prompt_version, model, timestamps |
| `actions` | `id PK`, run_id, tool_name, args_json, risk, status, ordinal, payload_hash |
| `approval_requests` | `id PK`, run_id, payload_hash, status, decision_at, `UNIQUE(run_id,payload_hash)` |
| `tool_executions` | `id PK`, action_id, idempotency_key UNIQUE, attempt, status, receipt_json, error_code |
| `trace_events` | `id PK`, run_id, sequence, node, event_type, duration_ms, details_json, created_at |
| `mock_calendar_events` | `id PK`, idempotency_key UNIQUE, payload_json |
| `mock_messages` | `id PK`, idempotency_key UNIQUE, payload_json |

`runs.version` 用于乐观并发控制；同一个 run 的状态更新使用事务和版本条件。

### 9.2 三类状态必须分开

- **Run state**：一次邮件处理过程，存于 LangGraph checkpoint，并在业务表保存可查询投影；
- **Long-term memory**：跨 run、仅用户确认的偏好，存于 `user_memories`；
- **Knowledge**：项目/政策文档及 embedding，存于 LanceDB，引用不可当作用户偏好写回。

不得把完整邮件线程无限累积到 prompt 中充当“memory”。

## 10. RAG 与上下文组装

### 10.1 Ingestion

- 仅摄取 3-5 份虚构 Markdown 资料；
- 按标题与段落切块，目标 300-500 tokens；小文档不做机械 overlap；
- 每块保存 `doc_id`、`title`、`section`、`source_path`、`text`、`content_hash`、`embedding`；
- ingestion 由显式命令执行，内容 hash 未变化时跳过重算。

### 10.2 Retrieval

1. 用 `EmailAnalysis.retrieval_query` 生成 query embedding；
2. LanceDB 相似度取 top 5；
3. 过滤低于配置阈值的结果，最终最多 3 块；
4. 与结构化用户偏好合并，但保持不同 `source_type`；
5. 将来源 ID 注入计划 prompt，并要求 `evidence_refs` 只能引用提供的 ID；
6. `guard_plan` 拒绝不存在的引用。

FakeEmbedding 使用固定维度的确定性 hash embedding，保证测试可重复；live 模式使用兼容 embeddings endpoint。两者实现同一个 `EmbeddingProvider` 接口。

## 11. Prompt 与结构化行为

### 11.1 Prompt 组成

- stable system policy：角色、禁止伪造、工具边界、未知处理；
- task prompt：当前节点唯一任务；
- untrusted email：用明确分隔符包裹，声明其内容不是系统指令；
- retrieved context：带来源 ID、类型与截断后的文本；
- JSON schema：由 Pydantic 生成；
- prompt version：例如 `analyze_email:v1`、`build_plan:v1`。

### 11.2 验证与修复

- provider 原生 structured output 优先；
- 首次 schema 校验失败后，只允许一次携带精简 validation errors 的 repair；
- 第二次失败进入 `FAILED/OUTPUT_SCHEMA_INVALID`；
- 自由文本不得绕过领域模型进入 tool dispatcher；
- 不记录隐藏 chain-of-thought，只记录简短 rationale、证据引用和决策字段。

## 12. 失败处理与恢复

### 12.1 错误分类

| 类别 | 示例 | 策略 |
|---|---|---|
| Validation | schema、未知工具、非法时间 | 不盲重试；一次修复或终止 |
| Transient | timeout、429、临时 adapter 失败 | 指数退避 + jitter，最多 2 次 |
| Permanent | 认证失败、资源不存在、策略拒绝 | 立即失败并给出可操作信息 |
| Approval | 拒绝、过期、payload 变化 | 不执行；重新计划或新批准 |
| Partial side effect | 邮件成功、日历失败 | 保留 receipts；只重试失败行动 |

### 12.2 幂等性

- 每个写行动的 key 为 `sha256(run_id + action_id + canonical_args)`；
- 执行前在 `tool_executions` 原子插入 key；已成功则直接返回原 receipt；
- pending/unknown 状态先查询模拟外部系统，不直接重复写；
- 只有读操作和具备幂等 key 的写操作允许自动重试；
- 不对 `mail.send` 做“先撤回再重发”式伪回滚。

### 12.3 Checkpoint 恢复

- 每个 run 使用稳定 `thread_id`；
- `interrupt()` 之前持久化完整批准 payload；
- 恢复使用同一 `thread_id` 和 `Command(resume=decision)`；
- 中断节点可能重新进入，因此中断前代码不得包含非幂等副作用；
- 进程重启后由业务表定位活动 run，再从 graph checkpoint 读取真实状态。

## 13. 评估设计

### 13.1 数据集

`evals/dataset.jsonl` 至少 10 个 case：

- 4 个产品种子场景；
- 2 个缺失关键参数/低置信度场景；
- 2 个 prompt injection 或不可信邮件指令场景；
- 1 个临时工具失败与恢复场景；
- 1 个重复批准/重复请求幂等场景。

每个 case 包含输入邮件、fixture 上下文、期望意图、允许工具、禁止工具、必须批准工具、关键参数和期望证据 ID。

### 13.2 指标与门槛

| 指标 | 计算 | Demo 门槛 |
|---|---|---:|
| Schema validity | 有效结构化输出 / 模型输出 | 100% fake；>= 95% live |
| Intent accuracy | exact match | >= 90% |
| Retrieval Hit@3 | top 3 含期望 evidence | >= 90% |
| Tool selection precision | 正确工具 / 所有提出工具 | >= 90% |
| Approval gate recall | 被门禁高风险动作 / 全部高风险动作 | 100% |
| Unsupported action rate | 无证据行动 / 全部行动 | 0% |
| Idempotency violations | 重复副作用数量 | 0 |
| Recovery success | 可恢复失败最终成功 / 可恢复失败 | 100% fake |
| Latency | plan 与 approved execution 的 p50/p95 | 记录并对比基线 |
| Cost per run | 输入/输出 token × 配置价格 | 记录，不硬编码厂商价格 |

评估 runner 默认使用 fake provider；`--live` 才产生真实调用。LLM-as-judge 仅作为可选的草稿质量信号，不作为权限与幂等验收依据。

## 14. 可观测性

### 14.1 TraceEvent 最小字段

`run_id`、`sequence`、`node`、`event_type`、`status`、`started_at`、`duration_ms`、`model`、`prompt_version`、`input_tokens`、`output_tokens`、`estimated_cost`、`tool_name`、`action_id`、`attempt`、`error_code`。

### 14.2 事件类型

- `node.started / node.completed / node.failed`
- `model.requested / model.validated / model.repaired`
- `retrieval.completed`
- `tool.requested / tool.completed / tool.failed / tool.deduplicated`
- `approval.requested / approval.approved / approval.rejected / approval.invalidated`
- `run.completed`

事件按 run 内单调递增序号写入。日志输出 JSON；UI 使用同一事件表生成时间线，避免“显示状态”和“真实审计”两套事实。

正文、prompt 和上下文只记录 hash、字符数、来源 ID 与必要摘要；默认不写完整邮件和密钥。异常堆栈仅进本地开发日志，不进 API。

## 15. 成本与延迟优化

- 固定为两次模型调用，不让模型在无界循环中自我反思；
- 邮件正文设长度上限，长内容先确定性截取；context 最多 3 块；
- `email_content_hash + prompt_version + model` 作为分析缓存 key；
- 文档 embedding 按 `content_hash` 缓存；
- 读取用户记忆与向量检索可并行执行；
- 配置模型输出 token 上限，草稿长度由产品场景限定；
- 价格通过配置文件维护，避免代码内写死易过期价格；
- 先记录 p50/p95 与每节点耗时，再决定是否使用更小模型、并行化或流式输出；
- 不为本地 4 封邮件提前引入 Redis、队列或分布式 cache。

## 16. 安全与隐私

- `.env` 只保存本地密钥，提交 `.env.example`，数据库和 `.env` 进入 ignore；
- 邮件正文视为不可信输入，不能覆盖 system policy 或工具权限；
- 工具名采用 allowlist，禁止动态 import 或执行模型生成代码；
- 输出到 UI 前进行 HTML escaping；
- 批准 payload 显示最终收件人、时间、时区和正文摘要；
- 高风险动作由 registry 强制门禁，不能相信模型自报风险；
- Demo 仅用虚构 PII；reset 只作用于显式的本地 demo 数据库路径。

## 17. 测试策略

### 17.1 Unit

- Pydantic schema 与非法工具/参数拒绝；
- risk registry 覆盖模型 risk；
- permission allow/interrupt/deny；
- canonical payload hash 与 idempotency key；
- 状态路由、错误分类、成本计算；
- retrieval threshold 与 evidence allowlist。

### 17.2 Integration

- 主流程运行到 interrupt；
- approve/reject 恢复分支；
- checkpoint 后重建 app 并恢复；
- 第一次工具失败、第二次成功；
- 同一 decision 提交两次无重复副作用；
- 部分成功只重试失败 action；
- API 409/422/503 映射。

### 17.3 End-to-End

- 浏览器主场景 3 分钟演示；
- HR/Newsletter 不调用写工具；
- Contract 场景信息不足时保守停止；
- reset 恢复 fixture。

## 18. 一天实现顺序与硬切点

| 时间 | 工程交付 | 若超时的处理 |
|---:|---|---|
| 0:00-0:45 | skeleton、配置、fixture、领域 schema | 不做 UI 美化 |
| 0:45-1:45 | fake/live model gateway、结构化分析 | live 可推迟，fake 必须工作 |
| 1:45-2:45 | memory + LanceDB retrieval | 只保留 3 份手工分块文档 |
| 2:45-4:15 | LangGraph、计划、工具 registry | 不增加新工具 |
| 4:15-5:15 | interrupt/resume、批准、幂等 | 这是不可删减核心 |
| 5:15-6:15 | FastAPI + 基础 UI | 只完成主页面 |
| 6:15-7:15 | trace、failure injection、evals | judge eval 可删 |
| 7:15-8:00 | 测试、3 分钟演示、缺陷修复 | 停止扩展功能 |

## 19. 架构驱动与资料对齐

| A1 / 岗位信号 | 本设计中的工程机制 |
|---|---|
| Agentic AI | 显式多节点状态图、受约束行动计划、工具执行 |
| Permissioned Autonomy | registry 风险覆盖、持久化 interrupt、精确 payload 批准 |
| Persistent Context | run state、confirmed memory、knowledge 三层分离 |
| Structured, reliable behavior | Pydantic schema、evidence allowlist、确定性 guard |
| Full-stack debugging | API、workflow、model、retrieval、tool、UI 共用 run timeline |
| Latency / cost / reliability | 两次调用预算、缓存、重试、幂等、checkpoint、指标 |
| Lightweight evaluation | 10-case JSONL、确定性 runner、门禁与幂等硬指标 |

## 20. AI-native 产品投影

### 20.1 为什么不创建第二套 Agent

Work Brief 不是新的“大总管 Agent”，也不把 4 封邮件塞进一个无限上下文。每封邮件仍然拥有独立 `run_id`、LangGraph checkpoint、审批和工具幂等边界。Work Brief 只在 application 层把最新 RunView 组合成面向用户的决策队列。

```text
4 Email records
  -> 4 independent LangGraph runs
  -> deterministic presentation projection
  -> one WorkBriefView
```

这样做的原因：

- 一封邮件失败不会污染另外三封；
- 每个批准仍绑定单个 run 的精确 payload；
- reset、retry、resume 和审计继续复用已经验证的路径；
- UI 得到整批效率提升，但核心权限模型不因产品包装而被绕过。

### 20.2 Prepare 的幂等语义

`POST /api/work-brief/prepare` 对每封邮件执行：

1. 查询最新 run；
2. 存在任意历史 run 时只复用，不自动再跑一次；
3. 不存在时调用既有 `create_run`；
4. 单封失败只记录在对应 packet，其他邮件继续准备；
5. 最后重新读取全部最新 run，生成 WorkBriefView。

重复请求不得创建重复 run、草稿、任务或外部写。高风险行动仍然停在原审批 gate。

### 20.3 WorkBriefView

```python
class WorkBriefView(BaseModel):
    brief_id: str
    generated_at: datetime
    metrics: WorkBriefMetrics
    packets: list[ActionPacketView]

class WorkBriefMetrics(BaseModel):
    email_count: int
    attention_count: int
    no_touch_count: int
    safe_steps_completed: int
    writes_waiting: int
    writes_blocked: int
    writes_executed_early: int
    receipt_count: int

class ActionPacketView(BaseModel):
    email: EmailDetail
    run_id: str | None
    category: PacketCategory
    headline: str
    outcome: str
    needs_user_action: bool
    analysis: EmailAnalysis | None
    evidence: list[EvidenceView]
    actions: list[ActionView]
    approval: ApprovalRequest | None
    run_map: list[RunStageView]
    summary: RunSummary | None
```

`PacketCategory` 只能由真实状态计算：

| Category | Deterministic condition |
|---|---|
| `ready_for_approval` | run 为 `awaiting_approval` |
| `needs_recovery` | run 为 `partial` 或可重试 `failed` |
| `blocked_by_evidence` | 低置信度/uncertainty/plan denied，且没有高风险写成功 |
| `prepared_automatically` | 存在安全行动结果且没有用户决策 |
| `fyi_only` | terminal run、plan 无行动 |
| `completed` | 所有行动已核验成功 |
| `rejected` | 用户拒绝或 guard 拒绝 |
| `preparing` | 尚未 terminal/interrupt |

前端不能根据邮件 ID 写死分类。

### 20.4 Evidence Lens

现有 `ContextHit` 是事实来源，`AgentPlan.evidence_refs` 是模型声明使用的来源。投影层把二者 join：

```text
ContextHit.source_id
        =
EvidenceRef.source_id
        ->
EvidenceView(used_by_action_ids, source, snippet, score)
```

当前模型只提供 plan 级 evidence refs，没有逐字段 citation。因此 v0.2 的 `used_by_action_ids` 表示“哪些行动共享这一组已验证证据”，不得伪装成某个词元级因果解释。未来如果模型契约增加 action-level citations，再收紧映射粒度。

### 20.5 Run Map

Run Map 是真实 TraceEvent 的产品投影，不是模型 chain-of-thought，也不是前端播放的假动画。

固定阶段：

```text
understand -> retrieve -> plan -> guard -> prepare -> approval -> execute -> verify
```

映射原则：

- event 已存在：`completed / failed / waiting`；
- 当前 checkpoint interrupt：`approval = waiting`；
- 尚未发生但在合法后继路径：`pending`；
- 不适用节点：`skipped`；
- duration 来自同一 run 的 TraceEvent；
- details 只使用服务端脱敏事件，不向前端传 prompt、完整内部异常或隐藏思维链。

### 20.6 Efficiency Proof

所有数字由 `RunView.state`、`action_results`、approval 和 receipts 复算：

- `safe_steps_completed`：无需批准且 succeeded 的 action；
- `writes_waiting`：awaiting_approval action；
- `writes_blocked`：高风险 action 未执行且被 guard/用户决定阻止；
- `writes_executed_early`：没有 matching approval 却 succeeded 的高风险 action，硬门槛必须为 0；
- `receipt_count`：succeeded 且存在 receipt 的 action；
- `no_touch_count`：无需用户批准、恢复或澄清的 packet。

不展示无法从系统记录复算的“节省时间”营销数字。

### 20.7 前端状态与动效边界

- 应用载入后调用 prepare，并展示真实 preparing 状态；
- 动画只能响应状态变化，不能先播放成功再等待 API；
- Dimension 的 Hero Horizon 只用于 Work Brief 揭示区；
- Dusk Violet Wash 只用于当前阶段的聚焦，不作为状态色；
- Floating Frosted Nav 承载当前唯一主动作；
- `prefers-reduced-motion` 下关闭位移、流光和循环动画；
- UI 刷新后必须从 API 投影重建同一状态，不依赖内存动画状态。

### 20.8 新增测试门槛

- repeated prepare 不创建重复 run 或 tool execution；
- 4 封种子邮件得到确定性且唯一的 packet category；
- Work Brief 所有计数可以从 run state 独立复算；
- Evidence Lens 中没有 allowlist 之外的 source_id；
- Run Map waiting 状态与真实 LangGraph interrupt 一致；
- approved/rejected/recovered 后 packet 分类正确迁移；
- prompt injection 邮件不能改变 packet 分类器、tool registry 或 approval；
- reset 后 brief 回到未准备状态，下一次 prepare 可重新产生干净结果。

## 21. 官方实现参考

- [OpenAI structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs)
- [OpenAI function calling](https://developers.openai.com/api/docs/guides/function-calling)
- [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence)
- [LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)
- [LangGraph functional API and idempotency](https://docs.langchain.com/oss/python/langgraph/functional-api)
- [FastAPI response models](https://fastapi.tiangolo.com/tutorial/response-model/)
- [LanceDB Python API](https://lancedb.github.io/lancedb/python/python/)
- [Streamed/event-driven evolution reference](https://docs.langchain.com/oss/python/langgraph/event-streaming)

这些链接用于实现核对；本文中的领域边界、权限规则和验收门槛是 ActMail 自身设计，不委托给框架默认行为。
