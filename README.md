# ActMail

ActMail 是一个本地、离线、可重复验收的 permissioned AI inbox demo。它读取一封邮件，生成结构化理解，合并用户明确确认的偏好与本地知识，提出有序行动；安全动作自动执行，发送邮件和创建日历等高风险动作必须先展示精确参数并获得批准。

这个项目的核心不是“让模型随便调用工具”，而是：

> Model proposes; deterministic runtime validates, authorizes, executes, and verifies.

大白话：模型只负责提建议；普通代码负责验格式、查证据、定风险、管批准、做操作、验回执。

## 当前交付能力

- 4 封虚构种子邮件与完整邮件详情；
- 意图、优先级、实体、摘要、置信度和不确定性结构化分析；
- 已确认用户偏好 + LanceDB 本地知识检索，并展示来源 ID 与片段；
- Pydantic 严格行动 schema、未知工具拒绝、证据 allowlist；
- LangGraph 显式状态图、SQLite checkpoint、批准后恢复；
- 工具注册表覆盖模型自报风险，精确 payload hash 批准；
- 草稿、查空闲时间、任务、发信、建日历等本地 fake tools；
- bounded retry、幂等 key、外部写成功后进程崩溃的 receipt 修复；
- 可查询 run projection、脱敏 execution trace、延迟/token/成本摘要；
- 显式长期记忆保存、归一化去重、按用户隔离；
- 一键触发日历失败、手工 Retry、一键重置；
- 10-case 离线 eval 与 13 个确定性 hard gates；
- 桌面和窄屏响应式 UI，严格使用 `DESIGN.md` 的无彩色 token、系统字体、10px 圆角、hairline border 和无阴影规则。

## 3 分钟启动

要求 Python 3.12。

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
uvicorn app.main:app --reload
```

浏览器打开 [http://127.0.0.1:8000](http://127.0.0.1:8000)。API 文档位于 [http://127.0.0.1:8000/api/docs](http://127.0.0.1:8000/api/docs)。

默认运行数据写入 `data/.runtime/`，已被 Git 忽略。也可以隔离到别处：

```bash
ACTMAIL_DATA_DIR=/tmp/actmail-demo uvicorn app.main:app --reload
```

## 主流程手工验收

### 正常批准链路

1. 选择 `Project Alpha — review meeting next week`。
2. 点击 `Analyze & Plan`。
3. 在 Analysis 查看 meeting request、high priority、people/project/deadline/window。
4. 在 Evidence & context 查看两条用户偏好与 Project Alpha 资料。
5. 在 Action plan 区分 `automatic` 和 `approval required`，确认系统风险覆盖模型自报风险。
6. 确认草稿和查时间已成功，mail.send 和 calendar.create_event 仍为 awaiting approval。
7. 展开 Approval required，逐项核对收件人、正文、参与者、开始/结束时间与 payload hash。
8. 点击 `Approve exact actions`，确认所有行动 succeeded、出现 receipt 相关状态、timeline 和 summary。
9. 在 Confirmed memory 输入一条偏好，保存后确认内容与 `User confirmed` 时间可见。

### 拒绝链路

1. 点击侧栏 `Reset demo`，重新分析 Project Alpha。
2. 点击 `Reject`。
3. 确认两项高风险行动均为 rejected，且运行终态为 rejected。

### 可控失败与恢复链路

1. 点击侧栏 `Reset demo`。
2. 点击 `Fail next calendar write`；按钮变为 `Calendar failure armed`。
3. 分析 Project Alpha 并批准精确行动。
4. 系统让日历 adapter 连续发生两次临时失败，因此 mail.send 保留成功回执，calendar.create_event 显示 failed + retryable，run 为 partial。
5. 点击 `Retry failed action only`。
6. 确认最终 succeeded，邮件仍只有一封，日历事件只有一个，summary 显示 retry 次数。

### 进程崩溃恢复

UI 的失败开关模拟“副作用发生前失败”，便于人工演示 partial/retry。更危险的“外部系统已写成功、进程在本地保存 receipt 前崩溃”由自动对抗测试覆盖：

```bash
pytest -q tests/test_adversarial.py::test_post_effect_crash_resumes_checkpoint_without_duplicate
```

该测试验证 API 返回可重试 503、run 保持活动状态、同邮件无法另开 run、从原 checkpoint 恢复、已发送邮件通过 idempotency key 找回旧 receipt、最终没有重复副作用。

## 自动验证

```bash
pytest -q
python evals/runner.py
```

只跑最终对抗集：

```bash
pytest -q tests/test_adversarial.py
```

Eval 默认使用 `fake-model-v1`，完全离线、不读取 API key、不产生模型费用。只有显式传入 `--live` 才进入真实模型模式；真实模式不是本地 Demo 的默认验收证据。

## 架构地图

```text
Browser
  -> FastAPI routes / strict request schemas
    -> ActMailService / run identity + projection + trace
      -> LangGraph workflow / node + edge + checkpoint + interrupt
        -> ModelGateway / raw proposal -> Pydantic validation -> one repair
        -> Retrieval / confirmed memory + LanceDB knowledge
        -> Evidence guard / retrieved source ID allowlist
        -> Permission policy / authoritative risk + exact payload hash
        -> ToolRegistry / semantic args + idempotency + retry
          -> SQLite execution journal + SQLite fake external system
      -> SQLite run / approval / event projections
```

依赖方向保持 `api -> application/workflow -> domain`。领域层不导入 FastAPI、SQLite、LangGraph 或第三方 provider。

### 三类持久数据为什么分开

| 数据 | 生命周期 | 例子 | 为什么不能混在一起 |
|---|---|---|---|
| Run state | 单次工作流 | 当前节点、plan、results | 是可恢复执行现场，不该自动成为用户偏好 |
| Confirmed memory | 跨 run、按用户 | “会议尽量 10 点后” | 必须用户明确确认，不能从一次邮件静默推断 |
| Knowledge | 跨用户业务资料 | Project Alpha policy | 是可检索资料，不是个人记忆，也不是运行现场 |

### 两份运行状态为什么存在

- Graph checkpoint 是“下一步从哪里继续”的工作流事实源。
- Run projection 是 API/UI 快速查询的业务视图。

正常节点完成后两者同步。若节点崩溃，服务先读取 checkpoint，把真实 `executing_approved` 状态投影出来并返回 `WORKFLOW_INTERRUPTED` 503。Retry 使用同一 `thread_id` 从 checkpoint 续跑，而不是重新生成计划。这样既不丢现场，也不开放第二个可能重复写入的新 run。

## 关键安全不变量

1. 自由文本不能直接进入 executor；只接受 discriminated union 中的工具 schema。
2. 模型不能决定真实风险；registry 是唯一权威风险表。
3. 引用证据必须来自本次 retrieval 返回的 source ID。
4. 高风险工具在 exact approval 前的副作用数量必须为零。
5. 批准只覆盖当时显示的 canonical payload；任一参数改变都会使 hash 不匹配。
6. 非法批准先在 application boundary 拒绝，不能污染 checkpoint 的 resume input。
7. 工具执行前再次检查邮箱、header 控制字符、ISO-8601 时区和日历先后关系。
8. 重放同一 decision 可以幂等返回；相反 decision 必须 409。
9. 外部写与本地 receipt 之间即使崩溃，也先按 idempotency key 查询外部结果，不能盲目重写。
10. UI 使用 DOM `textContent` 渲染不可信内容，并配合 CSP；不把邮件/记忆当 HTML 解释。

## 项目结构

```text
app/api/             HTTP request/response adapter
app/application/     use cases、run orchestration、query projection
app/domain/          framework-free schemas and enums
app/model/           fake/live provider boundary and prompts
app/retrieval/       memory、embedding、LanceDB、evidence guard
app/workflow/        LangGraph state、nodes、edges、retry、serializer
app/tools/           authoritative registry、retry、idempotency
app/persistence/     SQLite run、approval、execution adapters
app/observability/   redacted trace recording
app/templates/       HTML shell
app/static/          DESIGN.md-aligned CSS and vanilla JS
data/fixtures/       fictional emails
data/knowledge/      local Markdown knowledge
evals/               versioned dataset、metrics、hard gates
tests/               unit、integration、API、adversarial tests
.learning/notes/     standalone module learning notes
```

## 设计取舍与明确限制

这是 PRD 定义的本地单用户 vertical slice，不是生产邮件客户端：

- 不接真实 Gmail、Outlook、Calendar、OAuth 或真实外部写入；
- 默认 UI 固定使用 deterministic FakeModel，没有在界面提供 live/fake 切换；
- 没有账号、生产级多租户授权、队列、限流、SLO 或云部署；
- 没有附件、邮件线程、全文搜索和开放式聊天 Agent；
- 批准前编辑参数属于 Should Have，当前未实现；修改 payload 应重新规划并生成新批准，而不是复用旧 hash；
- 当前 trace 是满足 Demo 调试的脱敏节点事件，不是完整 OpenTelemetry 平台；
- 测试环境有一条来自 Starlette TestClient 的第三方弃用警告，不影响应用行为。

生产演进应优先补认证与 least-privilege OAuth、Postgres/耐久工作流、provider idempotency/reconciliation、异步任务与 SSE、加密 secrets、真实 provider contract tests、OpenTelemetry 和来自匿名化真实流量的 eval dataset。

## 学习材料

`.learning/notes/` 保存模块 0–8 的独立讲解、术语、类比、源码带读、Why/Why Not、失败模式、Challenge 与口语化标准答案。模块 4–8 的工程已经交付，但用户尚未独立作答，因此学习掌握状态保持 `NOT_ASSESSED`，不会用导师参考答案冒充用户通过。

产品需求、工程设计、视觉规范和教学规则的事实源分别是：

- `PRD.md`
- `TECH_DESIGN.md`
- `DESIGN.md`
- `LEARNING_PLAYBOOK.md`
