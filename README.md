# ActMail

ActMail 不是“带 AI 摘要的邮箱客户端”，而是一个本地、离线、可重复验收的 **governed AI action operator（受控 AI 行动执行器）**。普通邮箱 Copilot 把邮件变成另一段文字；ActMail 把邮件变成经过证据约束、权限控制、可恢复且有回执的真实行动。

主演示输入是一封“请安排项目评审并回复”的邮件，输出不是摘要，而是一条完整工作链：

```text
自然语言邮件
  -> 结构化理解
  -> 用户偏好与项目资料佐证
  -> 有序行动计划
  -> 安全准备自动完成
  -> 外部写操作精确审批
  -> 执行回执
  -> 局部失败时定向恢复
```

这个项目的核心不是“让模型随便调用工具”，而是：

> Model proposes; deterministic runtime validates, authorizes, executes, and verifies.

大白话：模型只负责提建议；普通代码负责验格式、查证据、定风险、管批准、做操作、验回执。

## 这个项目在面试中到底展示什么

| 不是重点 | 真正展示的能力 | Demo 里的可见证据 |
|---|---|---|
| 模型会总结邮件 | 把不稳定的模型输出收进稳定工程边界 | AI 提议，schema、evidence guard 和 tool registry 决定能否继续 |
| 页面会调用几个工具 | 授权式自主（permissioned autonomy） | 草稿/查档期自动执行；发信/建日历保持为 0，直到 exact approval |
| 成功时有绿色勾 | 可靠副作用执行 | 每个动作有 attempt、status 和 provider-like receipt |
| 失败后再点一次 | 局部恢复与幂等 | 邮件保持 1 attempt，只把失败的日历动作从 2 attempts 推进到 3 |
| 打印一些日志 | 可审计、可排障运行 | `run_id`、checkpoint、projection、approval record、redacted trace |
| 手写几个例子 | Applied AI 评测工程 | 10-case eval、13 个 hard gates、对抗测试覆盖越权、重复写和 crash window |

第一性原理只有一句：**模型输出是概率性的，但发邮件、建日历这些副作用必须是确定、可授权、可验证的。** ActMail 的含金量就在两者之间的控制层，不在“Analyze”三个字。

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

## 90 秒面试演示脚本

页面左下角可打开 `Show presenter mode`，它会按当前状态显示逐步讲稿和下一次点击。下面是脱离页面也能直接照读的版本。

### 0–15 秒：先定义问题

> 绝大多数 AI 邮箱产品停在总结或草稿。ActMail 解决下一步：怎样让 AI 帮我真正完成工作，但又不把外部写权限交给模型。这里模型只提议，确定性代码负责验证、授权、执行和验收。

此时指向首屏的四段责任边界：`AI proposes -> Code validates & gates -> You authorize -> Receipts prove effects`。

### 15–35 秒：把邮件变成受控计划

点击 `Build controlled action plan`，然后说：

> 这一封自然语言邮件被转成了结构化理解、有来源的上下文和类型安全的行动计划。模型自报的风险不算数，工具注册表会覆盖真实风险。草稿和查询时间是可逆准备，可以自动完成；发送邮件和创建日历是外部副作用，必须停下。

指向结果卡的三个数字：`2 safe actions complete / 2 writes awaiting you / 0 writes executed early`。

### 35–60 秒：演示精确授权

在审批卡核对收件人、正文、参与者、时间与 payload hash，然后说：

> 这里批准的不是“你看着办”，而是屏幕上这组精确参数。任何收件人、正文或时间变化都会改变 hash，使旧批准失效。Graph 在这个边界持久化暂停，批准后从原 checkpoint 继续。

点击 `Approve exact actions`，指向 `4/4 actions verified / 2 authorized writes / 4 effect receipts`：

> 现在得到的是完成的工作，不是聊天答案。每个动作都有尝试次数和可核验回执，所以 UI 展示的是执行事实，不是模型说“我做完了”。

### 60–90 秒：用失败证明工程含金量

点击 `Reset demo`，再点 `Arm recovery scenario`，重新建立计划并批准。出现 partial 后说：

> 我故意让日历连续两次临时失败。邮件已经成功，系统不会回滚它，也不会重跑整条链；它保留三个成功结果，只开放失败日历动作的定向重试。

点击 `Retry failed action only`，最后指向 `Recovery verified` 和行动尝试次数：

> 恢复后，前三个动作仍然都是 1 attempt，只有日历变成 3 attempts 并补齐回执。这证明了局部恢复和幂等，不是简单地把整个 Agent 再跑一次。

### 面试官追问“为什么不用普通聊天 Agent”

口语化回答：

> 普通聊天 Agent 的目标通常是给出一个看起来合理的答案，但真实工作流还要解决证据、权限、重复执行、宕机恢复和审计。ActMail 把模型限制在 proposal 层，把这些不可讨价还价的规则放进 deterministic runtime。这样模型可以换，权限和可靠性不跟着模型漂移。

## 主流程手工验收

### 正常批准链路

1. 选择 `Project Alpha — review meeting next week`。
2. 点击 `Build controlled action plan`。
3. 在结果卡确认 2 个安全动作完成、2 个外部写等待、0 个提前执行。
4. 展开工程证据区，在 Structured understanding 查看 meeting request、high priority、people/project/deadline/window。
5. 在 Grounding evidence 查看两条用户偏好与 Project Alpha 资料。
6. 在 Controlled action ledger 区分 `automatic` 和 `approval required`，确认系统风险覆盖模型自报风险。
7. 在 Control boundary 卡逐项核对收件人、正文、参与者、开始/结束时间与 payload hash。
8. 点击 `Approve exact actions`，确认所有行动 succeeded、出现 receipt 相关状态、timeline 和 summary。
9. 在 Confirmed memory 输入一条偏好，保存后确认内容与 `User confirmed` 时间可见。

### 拒绝链路

1. 点击侧栏 `Reset demo`，重新分析 Project Alpha。
2. 点击 `Reject`。
3. 确认两项高风险行动均为 rejected，且运行终态为 rejected。

### 可控失败与恢复链路

1. 点击侧栏 `Reset demo`。
2. 点击 `Arm recovery scenario`；按钮变为 `Recovery scenario armed`。
3. 分析 Project Alpha 并批准精确行动。
4. 系统让日历 adapter 连续发生两次临时失败，因此 mail.send 保留成功回执，calendar.create_event 显示 failed + retryable，run 为 partial。
5. 点击 `Retry failed action only`。
6. 确认出现 `Recovery verified`；前三个动作保持 1 attempt，只有日历动作变为 3 attempts 并得到唯一 event receipt。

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
