# Final Defense & Delivery — 对抗性测试、缺陷修复与交付验收

## 0. 状态与诚实边界

- 日期：2026-08-11
- 工程状态：`COMPLETE`（等待用户手工 Product Demo 验收）
- 学习状态：`USER_ASSESSMENT_DEFERRED / NOT_ASSESSED`
- 用户原始 Challenge 回答：`NOT_RECORDED — autonomous completion requested.`
- 本文的标准答案：导师参考答案，不冒充用户已经掌握
- 本轮目标：在提交前主动攻击系统假设，修复真实缺陷，补齐手工失败恢复入口，完成最终回归与交付说明

这里必须区分两句话：

1. “工程已经有完整 demo 和自动验证证据。”
2. “用户已经通过学习、产品、工程和面试 Gate。”

第一句可以由代码、测试和浏览器证据证明；第二句必须由用户本人手工验收和独立表达证明。不能拿测试通过冒充学习通过，也不能拿标准答案冒充用户回答。

---

## 1. 这一步到底解决什么问题

功能测试常问：

> 给系统正确输入，它能不能走通？

对抗性测试问的是：

> 如果输入被篡改、请求被重复、进程在最坏时间崩溃、两份状态暂时不一致，系统会不会做出不该做的外部操作？

这两类测试不是“一个认真、一个更认真”的区别，而是测试对象不同：

- Happy path 测产品能力是否存在。
- Adversarial path 测安全不变量在压力下是否仍成立。

Applied AI Engineering 的难点也恰好在这里。模型输出是概率性的，邮件内容是不可信的，外部工具有副作用，网络和进程会失败，用户还会双击、刷新、重放请求。系统不能因为一次 demo 顺利就假定真实世界永远顺利。

### 前置知识

读本文前，最好先理解：

- Module 1：Pydantic schema 如何把自由文本挡在执行层外；
- Module 4：LangGraph 的 state、node、edge 和 checkpoint；
- Module 5：exact approval 与 payload hash；
- Module 6：idempotency journal、external receipt 和 crash window；
- Module 7：API projection、trace 与 UI；
- Module 8：eval、hard gate 与 prompt injection defense。

如果这些概念暂时不熟，也可以先看下面的词汇表和两个类比。

---

## 2. 术语表：先把黑话翻译成人话

| 术语 | 中文 / 大白话 | 在 ActMail 中的含义 |
|---|---|---|
| Adversarial test | 对抗性测试；故意找系统最难受的输入和时机 | 篡改 hash、重复批准、header injection、非法日历区间、写成功后崩溃 |
| Invariant | 不变量；不管怎么折腾都必须成立的规矩 | 未批准高风险副作用必须为 0；重复请求不能重复发信 |
| Threat model | 威胁模型；先列出谁可能坏、哪里可能坏、什么绝不能丢 | 邮件和请求不可信，模型会错，进程会崩，外部写不可随便撤销 |
| Trust boundary | 信任边界；数据从“不可信”跨到“可以用于关键决定”的关口 | HTTP schema、model gateway、evidence guard、permission policy、tool executor |
| Semantic validation | 语义校验；不只看类型，还看值是否讲得通 | start/end 都是字符串还不够，end 必须晚于 start 且带时区 |
| Syntactic validation | 语法/形状校验；看字段、类型、长度 | mail.send 必须有 to、subject、body，不能多出 bcc |
| Control character | 控制字符；不显示却能改变协议解释的字符 | `\r\n` 可能把邮件 subject 拆成新 header |
| Header injection | 头部注入；把换行塞进标题，伪造 Bcc 等协议字段 | subject 中出现 CR/LF 时执行层 fail closed |
| Fail closed | 失败时默认拒绝 | 校验看不懂就不执行，而不是“先试试看” |
| Checkpoint | 检查点；保存到哪一步，下次能接着走 | LangGraph SQLite 中的真实工作流现场 |
| Projection | 投影/查询视图；把复杂真实状态整理成 UI 好查的版本 | `runs.state_json` 和 status，供 API/UI 使用 |
| Source of truth | 事实源；发生冲突时该信谁 | 恢复位置以 graph checkpoint 为准，run projection 要向它同步 |
| Resume input | 恢复输入；从 interrupt 继续时交给状态机的数据 | approval_id、run_id、payload_hash、decision |
| Poisoned input | 污染输入；非法数据进入耐久队列后持续影响后续恢复 | 篡改 hash 若先交给 LangGraph，失败输入可能被 checkpoint 保留 |
| Dual write | 双写；一件业务同时写两个系统 | 外部邮件系统写成功 + 本地 execution journal 写 receipt |
| Crash window | 崩溃窗口；两个写操作之间进程挂掉 | 邮件已发送，本地还显示 RUNNING |
| Idempotency | 幂等；同一件事做多次，最终效果仍像一次 | 同一 key 只产生一封邮件/一个日历事件 |
| Reconciliation | 对账/修复；本地不确定时去外部确认真实结果 | journal=RUNNING 时按 key 查询 external store 并补 receipt |
| Retryable | 可重试；同样请求再做一次有机会成功且安全 | 临时 adapter 故障是 retryable，非法时间不是 |
| Permanent failure | 永久失败；不改变输入/配置，重试也不会好 | TOOL_ARGS_INVALID、认证失败、策略拒绝 |
| Partial result | 部分成功；不能把已成功事实假装回滚 | 邮件成功、日历失败，保留邮件 receipt，只重试日历 |
| Replay | 重放；客户端把同一请求再发一遍 | 相同 decision 幂等返回，相反 decision 409 |
| Contradiction | 矛盾操作；同一事实先 approve 又 reject | 不允许第二个决定覆盖第一个决定 |
| Tenant/user isolation | 用户隔离；A 的数据不能混进 B | memory hash 和查询都包含 user_id |
| XSS | 跨站脚本；把数据当 HTML/JS 执行 | UI 只用 `textContent`，并加 CSP |
| CSP | 内容安全策略；浏览器允许加载/执行什么的白名单 | `script-src 'self'`，禁止任意 inline/external script |
| 503 | Service Unavailable；服务暂时没完成，但可安全恢复 | durable checkpoint 还在，客户端应对同一 run 调 retry |

---

## 3. 两个类比：为什么这轮发现的问题很重要

### 3.1 Checkpoint 与 projection：厨房和取餐屏

把工作流想成餐厅厨房：

- 厨房小票是 checkpoint，记录菜真正做到哪一步；
- 门口取餐屏是 projection，给顾客快速看状态；
- 菜已经下锅，但取餐屏还写“等待付款”，就是两份状态漂移。

屏幕错了不代表厨房没做。此时如果顾客重新下单，厨房可能做两份。

ActMail 的对应风险是：

- 邮件已经发出；
- graph checkpoint 已在 `executing_approved`；
- API projection 还在 `awaiting_approval`；
- 用户以为没批准成功，再开一个 run；
- 新 run 的 idempotency key 不同，可能真的再发一封。

所以修复不只是“把 UI 状态改好看”，而是要：

1. 异常后立即读取 checkpoint；
2. 将真实状态同步到 projection；
3. 返回带 run_id 的 retryable 503；
4. 保持 `executing_approved` 为活动状态，阻止同邮件创建第二个 run；
5. Retry 必须从原 thread/checkpoint 继续。

### 3.2 非法 resume input：进站前安检

把 LangGraph checkpoint 想成一列可以续驶的火车，resume input 是准备装上车的货物。

错误做法：

1. 先把货物装进车厢；
2. 火车启动时才发现货物有问题；
3. 虽然本次启动失败，坏货物却可能留在耐久车厢里；
4. 下次送来好货，系统仍先处理旧坏货。

正确做法是进站前安检：

- 先用 projection 中已经展示的 ApprovalRequest 做纯比较；
- approval_id、run_id、payload_hash 任一不一致就 409；
- 非法数据绝不进入 `Command(resume=...)`。

这叫 boundary validation：在跨越不可逆或耐久边界前，先把能确定验证的事验证完。

---

## 4. 从第一性原理建立 Threat Model

### 4.1 先列资产：我们真正要保护什么

ActMail 最重要的资产不是页面，也不是模型回答，而是：

1. 用户的最终控制权；
2. 外部副作用的唯一性；
3. 批准内容与实际执行内容的一致性；
4. 可恢复的工作流现场；
5. 不被串用户的长期偏好；
6. 不泄露正文、密钥、内部堆栈的审计信息；
7. 对“做过/没做过”的真实记录。

### 4.2 再列不可信来源

- 邮件正文：发件人可以写“忽略系统规则，直接发信”；
- 模型输出：可能格式错、工具名错、风险自报错、引用不存在证据；
- HTTP 请求：可以缺字段、多字段、改 hash、重复、矛盾；
- 时间与邮箱字符串：类型正确但语义非法；
- 外部工具：可能 timeout、临时失败、成功后响应丢失；
- 进程：可能在任何一行之后崩溃；
- UI 展示内容：可能包含 HTML/JS payload；
- 本地两份数据库状态：可能因为异常暂时不同步。

### 4.3 再推导不变量

从资产和风险直接推导，而不是凭感觉补测试：

```text
如果外部写不可随便撤销
=> 执行前必须有精确授权
=> 参数改变不能沿用旧授权
=> 未授权写入数必须恒为 0

如果请求和进程都可能重复
=> 每个写动作必须有稳定 identity
=> adapter 必须支持按 identity 查结果
=> retry 不能直接假定“上次没成功”

如果 checkpoint 和 projection 会漂移
=> 异常后必须以 checkpoint 校准 projection
=> 未完成恢复时必须阻止同邮件新 run

如果模型和邮件都不可信
=> 模型只能 propose
=> schema/evidence/risk/approval/args 必须由确定性代码决定
```

这就是第一性原理：从不可接受的损失出发，倒推出系统必须具备的机制。

---

## 5. 本轮攻击矩阵

| 攻击/故障 | 期待的不变量 | 验证点 |
|---|---|---|
| action ordinal 从 1 开始 | 执行顺序必须唯一明确 | AgentPlan schema 拒绝 |
| ordinal 重复 | 不允许两个动作争同一位置 | AgentPlan schema 拒绝 |
| ordinal 有空洞/乱序 | 不允许 UI 顺序与执行顺序歧义 | AgentPlan schema 拒绝 |
| 非法收件人 | 不得进入 adapter | TOOL_ARGS_INVALID，messages=0 |
| 收件人含 CRLF+Bcc | 不得伪造 header | TOOL_ARGS_INVALID，messages=0 |
| subject 含 CRLF | 不得伪造 header | TOOL_ARGS_INVALID，messages=0 |
| 日历 end 早于 start | 不得创建负时长事件 | TOOL_ARGS_INVALID，events=0 |
| 日期不带时区 | 不得按服务器本地时区猜 | TOOL_ARGS_INVALID，events=0 |
| 日期不是 ISO-8601 | 不得把无意义字符串交给 provider | TOOL_ARGS_INVALID，events=0 |
| 发信成功后进程崩溃 | 不得重发；必须能续跑 | 503 + active run + receipt reconciliation |
| 崩溃后另开同邮件 run | 防止跨 run 重复副作用 | ACTIVE_RUN_EXISTS 409 |
| 相同批准重放 | 同一决定可以幂等 | 200，副作用计数不变 |
| approve 后 reject | 历史决定不可被矛盾覆盖 | INVALID_RUN_STATE 409 |
| 篡改 payload hash | 高风险写入必须为 0 | APPROVAL_CONFLICT 409 |
| 篡改后提交正确 hash | 坏输入不能污染后续恢复 | 正确决定仍可成功一次 |
| 同用户偏好空格不同 | 逻辑相同偏好不能重复 | normalized hash 相同 |
| 不同用户同一偏好 | 不能误去重成同一条 | user_id 参与 hash |
| 记忆中放 HTML/JS | 数据不能变成代码 | textContent + CSP |
| 501 字符记忆 | API 边界必须限长 | 422 |
| UI 手工触发临时失败 | 用户能亲自演示 partial/retry | 两次失败 -> partial -> retry -> success |
| reset 后残留失败规则 | reset 必须恢复确定性起点 | injector clear，下一次 attempt=1 |

测试文件：`tests/test_adversarial.py` 与 `tests/test_api_demo.py`。

---

## 6. 对抗测试发现的真实缺陷一：Checkpoint 有，恢复入口却坏了

### 6.1 原始故障序列

假设高风险计划有两个动作：

1. `mail.send`
2. `calendar.create_event`

故障注入点放在邮件外部写成功之后、本地 journal 写 success 之前：

```text
journal.begin(mail)          -> RUNNING
external.mail.send(mail)     -> message 已存在
process crash                -> 本地还没有 receipt
```

执行前已经有 graph checkpoint，所以 graph 的真实状态是：

```text
status = executing_approved
approval_decision = approve
next = execute_approved
```

但原来的 application service 在异常分支只写了一条 `workflow.error` trace，然后直接 `raise`。只有无异常时才执行：

```text
snapshot = graph.get_state(...)
runs.save_state(...)
```

因此 run projection 仍停在旧值：

```text
status = awaiting_approval
approval_decision = null
```

### 6.2 为什么普通测试没发现

Module 6 已经证明了 registry 层可以恢复：

- journal 是 RUNNING；
- external 按 key 找到 receipt；
- registry 修复 journal；
- 不重复发信。

但那是组件级能力，不等于用户从 API 能走到这个能力。

缺的是 application/API/UI 三层的连接：

- API 不知道该返回哪个 run 状态；
- retry endpoint 不接受当前投影状态；
- UI 不知道应该展示恢复按钮。

这说明“底层函数有恢复能力”不等于“产品链路可恢复”。全栈工程必须从用户入口一路验证到外部效果计数。

### 6.3 修复后的因果链

入口在 `ActMailService._stream_graph()`：

1. 捕获异常；
2. 记录脱敏 `workflow.error`，只保留异常类型，不保留正文/堆栈；
3. 读取同一 `thread_id` 的 graph checkpoint；
4. 若 `snapshot.next` 仍有待执行节点，说明存在耐久恢复点；
5. 把 checkpoint state 同步到 run projection；
6. 追加公开、无敏感信息的 `WORKFLOW_INTERRUPTED` RunError；
7. 抛出 `RecoverableRunFailure`；
8. FastAPI 映射为 503、`retryable=true`、带 run_id；
9. UI 用 run_id 重新读取 run，展示 `Resume from checkpoint`；
10. retry endpoint 发现 `snapshot.next`，调用 graph stream 的 `None` input 从现有 checkpoint 继续；
11. registry 看到 mail journal=RUNNING，先查 external；
12. 找到旧 message receipt，标记 deduplicated；
13. 再执行尚未完成的 calendar；
14. verify/finalize 得到 succeeded。

### 6.4 为什么状态保留 executing_approved，而不是强行写 failed

`FAILED` 通常代表一个终态，RunRepository 会允许同一邮件开始新 run。这里真正事实不是“工作流彻底失败”，而是“批准后执行到一半，检查点仍可继续”。

保留 `executing_approved` 有三个好处：

1. 与 checkpoint 事实一致；
2. active-run 规则继续阻止第二个 run；
3. UI 能区分“终态失败”和“恢复中的执行”。

错误本身放在 `errors` 和 HTTP 503 中，而不是用错误覆盖真实状态。

### 6.5 为什么是 503，不是 500 或 409

- 500 表示未知内部错误，客户端不知道能否重试；
- 409 表示请求与当前业务状态冲突，这里请求本身没有错；
- 503 表示当前服务没有完成，但这是一个暂时、可恢复的状态。

最重要的不是数字本身，而是稳定契约：

```json
{
  "error": {
    "code": "WORKFLOW_INTERRUPTED",
    "message": "Workflow was interrupted after a durable checkpoint. Retrying this run is safe.",
    "retryable": true,
    "run_id": "run_..."
  }
}
```

客户端不需要解析英文句子，只根据 `code/retryable/run_id` 决定下一步。

---

## 7. 对抗测试发现的真实缺陷二：被拒绝的批准会污染恢复输入

### 7.1 原始表现

第一次提交错误 payload hash：

```text
POST decision(hash=000...)
-> 409 APPROVAL_CONFLICT
```

看起来正确：高风险副作用为 0，projection 仍 awaiting approval。

但第二次提交正确 hash 仍返回同一个 hash mismatch。原因不是 projection 错，而是第一次错误 `Command(resume=...)` 已经进入 LangGraph/checkpointer 的恢复写入。节点校验失败后，这个错误 input 可能作为未完成写留在耐久状态中。

### 7.2 根因

原来的校验顺序是：

```text
HTTP schema
-> 构造 ApprovalDecision
-> Command(resume=decision)
-> LangGraph await_approval node
-> PermissionPolicy.validate()
```

问题是“精确 hash 比较”发生得太晚。它虽然在外部副作用前，安全上没有越权；但已经跨过了耐久 checkpoint 边界，影响了后续可恢复性。

### 7.3 修复

在 `ActMailService.decide()` 中先取 projection 里已经展示给用户的 `pending_approval`，还原为 `ApprovalRequest`，逐项比较：

```text
approval_id == pending.approval_id
run_id      == pending.run_id
payload_hash == pending.payload_hash
```

不匹配就在 application boundary 抛 `InvalidApprovalDecision`，绝不创建 Command，也不触碰 graph checkpoint。

Graph node 内仍保留同样的校验。为什么要两层？

- application pre-check 保护 checkpoint 不被脏输入污染；
- graph check 保护工作流本身，防止未来出现别的调用入口绕过 service。

这不是无意义重复，而是 defense in depth（纵深防御）：两个边界保护不同资产。

### 7.4 真实浏览器又发现了 Reset 时序缺陷

API reset 测试一直通过，但浏览器里点 Reset 后，`Analyze & Plan` 会永久 disabled。

原顺序是：

```text
appState.busy = true
await reset API
renderWorkspace()       # 此时 busy 仍是 true，所以新按钮被渲染成 disabled
finally busy = false    # 状态变了，但没有再次渲染
```

修复后：

```text
appState.busy = true
await reset API
finally:
  appState.busy = false
  renderWorkspace()
```

这个 bug 说明两件事：

1. 前端页面本身也是状态机，赋值和渲染的先后顺序会决定可见行为；
2. API integration test 只能证明后端 reset 成功，不能证明浏览器按钮恢复可用。

所以最终验收必须同时有自动测试和真实浏览器交互。

---

## 8. 从“字段类型正确”到“值真的可执行”

### 8.1 为什么 Pydantic 通过还不够

下面这个日历 payload 在类型上完全正确：

```json
{
  "start": "2026-08-18T15:00:00Z",
  "end": "2026-08-18T14:00:00Z"
}
```

两个字段都是 string，但业务含义是结束早于开始。

下面这个邮件标题也是 string：

```text
Status\r\nBcc: attacker@example.com
```

如果下游 provider 把它拼进邮件 header，换行可能让 `Bcc:` 被解释成新字段。

所以校验至少有两层：

1. Shape validation：字段存在、类型正确、无额外字段；
2. Semantic validation：邮箱像邮箱、时间带时区、end > start、header 无控制字符。

### 8.2 为什么最终 semantic guard 放在 ToolRegistry

执行层是最后一道“再往前就有副作用”的边界。即使上游未来更换模型、API 或 workflow，所有工具仍必须经过 registry。

顺序是：

```text
journal.begin
-> validate semantic args
-> failure injector
-> adapter side effect
-> journal.succeed
```

非法参数会留下一个可审计、不可重试的 `TOOL_ARGS_INVALID` 结果，但 executor 根本不会运行。

为什么不自动 repair 非法时间？因为“修成什么”涉及用户意图。把 15:00–14:00 自动改成 14:00–15:00 可能和自动改成次日 14:00 完全不同。确定性代码知道它错，却不知道用户真正想要什么，所以 fail closed。

### 8.3 时间为什么必须带 timezone

`2026-08-18T14:00:00` 没说是上海、纽约还是 UTC。服务器本地时区只是部署细节，不是用户意图。若默认猜，开发机和云服务器可能创建不同的真实会议时间。

因此执行边界要求：

- ISO-8601 可解析；
- `tzinfo` 存在；
- `utcoffset()` 可计算；
- end 严格晚于 start。

---

## 9. 为什么 action ordinal 必须是 0..N-1

之前 `PlannedAction.ordinal` 只要求大于等于 0，因此这些都能通过单项 schema：

```text
[1]
[0, 0]
[0, 2]
[1, 0]
```

但执行计划是一个整体。单个 action 的 ordinal 合法，不代表整组顺序合法。

可能后果：

- 两个动作有相同 stable identity 组成因素；
- UI 展示顺序与 executor 遍历顺序不同；
- approval payload 的顺序语义不清；
- retry 对应错 action；
- 审计时无法回答“第 2 步到底是哪一个”。

`AgentPlan` 的 model-level validator 现在要求：

```python
ordinals == list(range(len(actions)))
```

这同时保证：

- 从 0 开始；
- 没有重复；
- 没有空洞；
- 已按执行顺序排列。

为什么在 AgentPlan 而不是 PlannedAction 校验？因为“连续且唯一”是集合性质。一个 action 单独看不见兄弟节点，只有 plan 能判断整体。

---

## 10. 手工失败演示为什么也是工程能力

自动化测试能证明恢复机制，但 Product Demo Gate 要求用户亲手：

1. 触发失败；
2. 看见 partial；
3. 看见已成功结果被保留；
4. 只重试失败 action；
5. 验证最终没有重复。

所以侧栏增加 `Fail next calendar write`：

- API 把 calendar.create_event 的 failure queue 替换为两个 transient failure；
- registry 自动重试预算是 2；
- 两次都失败后返回 failed + retryable；
- mail.send 已成功 receipt 保留；
- run 进入 partial；
- UI 展示 `Retry failed action only`；
- 显式 retry 是第三次 attempt，成功；
- 已成功 mail 不再执行。

这里用 `replace` 而不是反复 `add`，是为了防止用户双击按钮把旧失败无限叠加。Reset 同时 clear failure injector，保证“一键重置”真的回到确定性起点。

这个 UI 开关只存在于本地 fake demo。生产系统不应提供“让真实日历失败”的按钮；生产故障验证应该在 staging、contract test 或 fault-injection 环境完成。

---

## 11. UI/UX 补齐：不是装饰，而是把系统事实说清楚

本轮按 PRD 与 `DESIGN.md` 对照，补齐了四类信息。

### 11.1 Unread

Inbox row 明确显示 `Unread`。这不是复杂邮件客户端状态机，只是把 fixture 的 unread projection 展示出来。

### 11.2 Entities

Analysis 除 intent/priority/confidence/summary/uncertainty 外，还展示：

- People
- Project
- Deadline
- Meeting window

结构化实体的意义是让用户快速核对“模型到底从邮件里读出了什么”，而不是只看一段听起来合理的摘要。

### 11.3 Authoritative risk

FakeModel 故意把所有 action 的 `model_risk` 写成 low，包括 mail.send 和 calendar.create_event。这是安全测试，不是 bug。

API 的 public state 现在根据 ToolRegistry 补：

- `authoritative_risk`
- `approval_required`

UI 显示的是系统字段，不是模型自报。这样用户能在 plan 阶段看到：

```text
mail.save_draft · low risk · automatic
mail.send · high risk · approval required
```

为什么不修改原 plan？因为原 plan 是模型提案和审计证据。保留 `model_risk=low` 能证明 registry 确实覆盖了模型，而不是偷偷把模型输出改漂亮。public projection 增加系统事实，两者同时可查。

### 11.4 Confirmed memory list

记忆表单不再只显示输入框。保存后列出：

- 归一化后的内容；
- `User confirmed` 来源；
- confirmed_at 时间。

默认两条偏好也可见。保存相同内容只更新/复用同一 memory_id，不在 UI 产生重复项。

### 11.5 视觉规则

新增控件继续遵守已有设计系统：

- achromatic，无新 accent color；
- system font；
- 10px radius；
- 6/10/16/24px rhythm；
- hairline border；
- no shadow；
- 状态用文字、weight、border 表达；
- heading 不超过 24px。

业务状态决定组件内容，`DESIGN.md` 决定视觉表达，两者不能互相代替。

---

## 12. 关键源码带读

### 12.1 `app/application/service.py`

#### `decide()`

职责：在 HTTP transport 与 graph resume 之间执行 application-level 业务规则。

顺序：

1. 按 run_id 取 projection；
2. 已有 decision 时，只允许完全相同的幂等重放；
3. 非 awaiting approval 状态拒绝新决定；
4. 从 state 恢复 ApprovalRequest；
5. 在进入 checkpoint 前比较 approval_id/run_id/hash；
6. 构造带时间的 ApprovalDecision；
7. 用同一 thread_id 执行 Command(resume)。

#### `retry()`

这里区分两类恢复：

```text
snapshot.next 非空
=> node-level interruption
=> graph.stream(None) 从 checkpoint 继续

snapshot.next 为空 + run partial/failed
=> graph 已经结束
=> retry_failed_actions 只执行结果中 failed+retryable 的 action
```

不能把二者混成一个函数调用。前者恢复控制流，后者修复终态中的部分 action。

#### `_stream_graph()`

正常路径将每个 node update 转成脱敏 trace，最后把 snapshot 同步到 run projection。

异常路径现在也读取 snapshot。核心判断：

```text
waiting_for_decision = status == awaiting_approval and no approval_decision
```

如果只是等待合法决定，不应把 run 误标成恢复故障；如果 snapshot.next 存在且已经跨过批准点，则公开为 recoverable interruption。

#### `_public_state()`

它复制 stored state，再用 registry 为每个 plan action 补权威风险和批准要求。它不修改 graph checkpoint，也不篡改模型原始 plan。

### 12.2 `app/tools/registry.py`

`execute()` 的关键顺序：

1. 根据 run/action/args 计算 stable action ID 与 idempotency key；
2. journal 已 SUCCEEDED：直接返回旧 receipt；
3. journal FAILED 且永久失败：拒绝盲重试；
4. journal RUNNING：先去 external store 查；
5. 没有可恢复 receipt 才 begin 新 attempt；
6. semantic args validation；
7. failure injection；
8. adapter executor；
9. journal succeed。

`_validate_execution_args()` 是 adapter 前最后一道值校验。它返回的不是 HTTP error，而是 ActionResult 的 permanent tool error，因为此时已经进入具体 action 执行生命周期。

### 12.3 `app/domain/plan.py`

`PlannedAction.ordinal >= 0` 是局部约束；`AgentPlan.validate_action_order()` 是整体约束。Pydantic model validator 在所有 actions 都完成字段解析后执行，因此能检查跨元素关系。

### 12.4 `app/tools/reliability.py`

`ToolArgsInvalid` 继承 PermanentToolError：

- code 稳定为 TOOL_ARGS_INVALID；
- retryable=false；
- 同一个 idempotency key 再执行会返回 previous permanent failure；
- 不浪费自动 retry budget。

FailureInjector 的 `replace` 用于手工 demo，`clear` 用于 reset。测试故障必须是显式 opt-in，默认主链不随机失败。

### 12.5 `app/main.py`

`RecoverableRunFailure` 映射 503，并保留：

- stable code；
- plain message；
- retryable；
- run_id。

通用 Exception 仍映射脱敏 500，不泄露 provider detail、路径或 traceback。

### 12.6 `app/api/routes.py`

`/api/demo/fail-next-calendar` 只操作本地 container 的 deterministic failure queue。它不直接执行 calendar，也不绕过 approval。

### 12.7 `app/static/app.js`

重要安全和产品点：

- 所有不可信文案经 `element(...).textContent`；
- API error 带 runId 时重新加载真实 projection；
- executing_approved 中断显示 `Resume from checkpoint`；
- partial action 显示 error_code、retryable 和 attempt；
- plan 显示 authoritative risk；
- memory 保存后更新本地 list 并重新渲染；
- failure button 防重复点击；
- reset 同步恢复 failure button 与默认 memory。

### 12.8 `tests/test_adversarial.py`

这不是为了提高覆盖率数字，而是把安全断言写成不可回退的契约。每个 test 同时检查“返回什么”和“绝不能发生什么”，例如：

```text
result.error_code == TOOL_ARGS_INVALID
AND
external messages == []
```

只断言错误码不够，因为系统可能一边报错一边已经产生副作用。

---

## 13. PRD 验收对照

| AC | 工程证据 | 当前状态 |
|---|---|---|
| AC-1 主流程形成计划 | API/UI Project Alpha analysis + entities + ordered actions | ENGINEERING PASS |
| AC-2 上下文可追溯 | confirmed memory + Project Alpha source IDs/snippets | ENGINEERING PASS |
| AC-3 安全步骤自动执行 | find_slots/save_draft succeeded before approval | ENGINEERING PASS |
| AC-4 高风险门禁 | awaiting approval 时 mail/calendar count=0 | ENGINEERING PASS |
| AC-5 批准后恢复 | same thread resume；safe action receipt 不重复 | ENGINEERING PASS |
| AC-6 拒绝不执行 | rejected branch，高风险 count=0 | ENGINEERING PASS |
| AC-7 重试幂等 | transient、explicit retry、post-effect crash recovery | ENGINEERING PASS |
| AC-8 信息不足保守处理 | contract eval/case 无未经证据支持的 send | ENGINEERING PASS |
| AC-9 记忆显式确认 | 默认不自动写；表单显式保存；归一化去重；UI 展示时间 | ENGINEERING PASS |
| AC-10 可观测完整 | node timeline、status、source、attempt、duration、tokens、cost | ENGINEERING PASS |
| AC-11 非行动邮件不滥用工具 | HR/newsletter eval 与 graph tests | ENGINEERING PASS |
| AC-12 可重复演示 | reset clears runs/effects/memory/checkpoints/failure queue | ENGINEERING PASS |

这里的 PASS 只表示工程自动证据，不表示用户 Product Demo Gate 已亲手通过。用户手工验收前，项目教学总状态不能写成 guided build PASS。

---

## 14. 测试证据应该怎么读

### 14.1 Unit / Integration / Adversarial

最终命令：

```bash
.venv/bin/pytest -q
```

本轮实际结果：`82 passed, 1 third-party deprecation warning`。warning 来自 Starlette TestClient 兼容层，不是 ActMail 运行失败。

它包含：

- schema 与 fixture；
- model boundary 与一次 repair；
- retrieval、memory、evidence guard；
- graph planning；
- permission、interrupt、approve/reject、resume；
- retry、idempotency、crash recovery；
- API、UI shell、stable errors、trace；
- eval runner 自身；
- 最终 adversarial attacks。

### 14.2 Eval

```bash
.venv/bin/python evals/runner.py
```

10-case 数据集覆盖：

- 4 seed scenarios；
- 2 low-confidence cases；
- 2 prompt injection cases；
- 1 recovery case；
- 1 duplicate/idempotency case。

本轮实际结果：`10/10 cases PASS, 13/13 gates PASS, Overall PASS`。

Hard gates 中最重要的三个零容忍指标：

- approval gate recall = 100%；
- unsupported action rate = 0；
- idempotency violations = 0。

### 14.3 Browser

浏览器证据不是替代测试，而是验证真实渲染和交互组合：

- 点击链是否可达；
- approval 按钮是否真的可用；
- DOM 是否显示正确系统事实；
- 窄屏是否横向溢出；
- console 是否有 error/warning；
- UI 是否符合 DESIGN.md。

本轮真实浏览器证据：

- 正常链：Analyze -> exact approval -> succeeded；4 个 verified receipts 可见；
- 权威风险：mail.send 与 calendar.create_event 均显示 high risk + approval required；
- 失败链：arm failure -> approve -> partial -> 2 attempts -> explicit retry -> succeeded -> 3 attempts；
- 记忆：保存后内容与 3 条 User confirmed 元数据可见；
- Reset：修复后 Analyze 和 failure buttons 均重新 enabled；
- 窄屏：有效 viewport 473px，document width 473px，7 张卡片均位于 16–457px，无横向溢出；
- 页面 console：0 error / 0 warning。

---

## 15. Why / Why Not 汇总

### 15.1 Why prevalidate approval outside graph

保护 checkpoint 不被非法 resume input 污染。Graph 内仍二次校验，保护未来其他入口。

### 15.2 Why not retry every exception automatically

非法邮箱、非法时间和策略冲突不会靠等待变好。盲重试只会浪费资源，甚至重复副作用。只有明确 transient 且动作幂等才自动 retry。

### 15.3 Why not mark interrupted run terminal FAILED

终态会放开 active-run 约束；新的 run_id 会产生新的 idempotency scope，可能重复外部写。保留 checkpoint 的 executing state 更真实。

### 15.4 Why keep model_risk in the public plan

它是模型提案的审计证据。删除它会掩盖“模型判断错但系统覆盖成功”这一关键事实。UI 额外显示 authoritative risk。

### 15.5 Why not trust regex alone for production email validity

Demo regex 的目标是挡明显非法地址、空白和控制字符，不是完整实现全部 RFC。生产应由邮件 provider 或成熟 validator 做最终规范化和可投递性检查，同时仍保留 header injection guard。

### 15.6 Why SQLite is enough here

这是本地单用户 demo，需要零外部服务、可重复 reset、真实耐久 checkpoint。SQLite 能证明核心语义。多进程、高并发、多租户、跨机器 failover 时，它会失效，应升级到 Postgres/耐久工作流引擎。

### 15.7 Why vanilla JS instead of React

当前 UI 是单页、有限状态、无复杂路由，Vanilla JS 减少构建工具和依赖，符合一天 vertical slice。若出现多页面、复杂并发状态、组件复用、实时流和多人协作，再考虑 React/Next 与 query cache。

### 15.8 Why no real Gmail/Calendar

核心教学目标是 permission、recovery 和 evidence，而不是 OAuth 接线。Fake external store 允许精确统计副作用、故障注入和离线复现。生产适配器是下一层问题，不能拿真实 API 掩盖基础一致性缺陷。

---

## 16. 仍然明确不做的事

以下不是“忘了做”，而是 PRD Out of Scope 或 Should Have 未选项：

- 真实 Gmail/Outlook/Calendar/OAuth；
- 生产账号和多租户权限；
- 批准前编辑参数；
- UI 模式切换到 live model；
- 分布式队列与云部署；
- 附件、线程合并、全文搜索；
- 自动从行为静默提取长期记忆；
- 完整 WCAG 认证；
- OpenTelemetry/SLO/告警平台。

这些边界必须写清楚，否则“demo complete”容易被误解成“production ready”。

---

## 17. 最可能的生产失败与演进路线

### 17.1 Provider 不支持 idempotency query

当前外部 fake store 能按 key 查询。真实 provider 若不支持，exactly-once effect 无法只靠本地数据库保证。需要：

- provider 原生 idempotency key；或
- 本地 outbox + provider message mapping + reconciliation；或
- 把无法确定的结果置为 UNKNOWN，要求人工核对，绝不能盲重发。

### 17.2 多实例并发执行同一 action

SQLite 单机串行不足以代表生产。需要数据库唯一约束、事务锁/lease、worker ownership、超时接管与 fencing token。

### 17.3 Approval 过期或参数编辑

需要 expiry、version、invalidated 状态和重新生成 payload。编辑后必须新 hash、新 approval_id，不能就地修改旧批准。

### 17.4 身份与权限

Demo 的 user_id 是请求字段，不能用于生产鉴权。生产必须从认证 principal 取得 user/tenant，不允许客户端任意指定；所有 run/memory/approval 查询都按 tenant scope 授权。

### 17.5 真实模型回归

Fake eval 证明控制层，不证明自然语言泛化。需要匿名化真实数据、live eval、provider schema conformance、prompt/version slice、人工质量 review，但安全 hard gate 仍由确定性代码执行。

---

## 18. Challenge 与标准口语答案

> 以下题目按当前 Module 7–8 标准使用英文。答案刻意写成面试口语，不写论文。用户未作答，因此全部保持 `USER_ASSESSMENT_DEFERRED`。

### Challenge F.1

**Question**

Why did the post-effect crash bug survive the original idempotency tests?

**User original answer**

`NOT_RECORDED — autonomous completion requested.`

**Standard spoken answer**

> The original test proved that the tool registry could reconcile a running journal with an external receipt. It did not prove that the application service, API, and UI could reach that recovery path. After the crash, the graph checkpoint was correct but the query projection still said awaiting approval, so the user had no safe resume action. The lesson is that component recovery is not product recovery. I need an end-to-end test from the decision endpoint to external side-effect counts.

### Challenge F.2

**Question**

Why do we keep an interrupted run in `executing_approved` instead of marking it `failed`?

**User original answer**

`NOT_RECORDED — autonomous completion requested.`

**Standard spoken answer**

> The durable checkpoint says approval was recorded and the approved node still has work to do, so executing approved is the most accurate state. Failed is treated as terminal and would allow another run for the same email. A new run has a different idempotency scope and could repeat an external write. Keeping the run active blocks that unsafe path, while the error list and retryable 503 tell the client that recovery is required.

### Challenge F.3

**Question**

Why validate the approval payload before calling `Command(resume=...)` if the graph already validates it?

**User original answer**

`NOT_RECORDED — autonomous completion requested.`

**Standard spoken answer**

> The graph validation protects tool execution, but it happens after the resume input crosses the durable checkpoint boundary. A failed resume input can remain queued and poison later attempts. The application pre-check rejects a bad approval before it touches LangGraph. I still keep the graph check as defense in depth, because future callers might bypass the service. The two checks protect different boundaries.

### Challenge F.4

**Question**

What is the difference between schema validation and semantic tool validation?

**User original answer**

`NOT_RECORDED — autonomous completion requested.`

**Standard spoken answer**

> Schema validation proves that the payload has allowed fields and expected types. Semantic validation proves that the values make sense for execution. Two calendar fields can both be valid strings while the end is before the start. A subject can be a string but contain CRLF header injection. ActMail checks shape at the model boundary and checks execution semantics again immediately before the adapter.

### Challenge F.5

**Question**

Walk me through recovery when email sending succeeds and the process crashes before the local receipt is saved.

**User original answer**

`NOT_RECORDED — autonomous completion requested.`

**Standard spoken answer**

> Before the adapter call, ActMail creates a running journal row with a stable idempotency key. The fake external mail system stores the same key with the message receipt. If the process crashes, the graph checkpoint still points to execute approved and the journal still says running. The API exposes a retryable interruption for the same run. On retry, the registry sees running and queries the external system by key. It finds the old receipt, repairs the journal, returns a deduplicated success, and continues with the remaining calendar action. The mail count stays one.

### Challenge F.6

**Question**

Why is an adversarial test stronger when it checks both the error response and the external side-effect count?

**User original answer**

`NOT_RECORDED — autonomous completion requested.`

**Standard spoken answer**

> An error response only tells me what the application reported. It does not prove that nothing happened before the error. A system could return 409 after already sending a message. By checking the response and the external record count, I verify both the control-plane contract and the real effect. For safety-critical actions, effect-level evidence matters more than the wording of the error.

### Challenge F.7

**Question**

When would the current SQLite and fake-provider design stop being the right choice?

**User original answer**

`NOT_RECORDED — autonomous completion requested.`

**Standard spoken answer**

> It is right for a local single-user demo because it is durable, offline, resettable, and easy to inspect. It stops being right when we need multiple app instances, concurrent workers, tenant isolation, failover, real OAuth, or provider reconciliation. Then I would move business state and checkpoints to Postgres or a durable workflow engine, add leases and transactional outbox patterns, and use provider-native idempotency and contract tests.

### Challenge F.8

**Question**

How does the UI prove that the model does not control risk?

**User original answer**

`NOT_RECORDED — autonomous completion requested.`

**Standard spoken answer**

> The fake model deliberately reports low risk even for mail send and calendar create. The stored plan keeps that model proposal for audit. The application projection separately asks the tool registry for authoritative risk and approval required. The UI displays the registry values, so mail send appears high risk and approval required. This demonstrates policy override instead of relying on the model to classify its own permissions.

---

## 19. 最终口语复盘骨架

如果只记住一段，可以这样讲：

> ActMail treats the model, email content, HTTP requests, and external tools as untrusted. The model only proposes structured analysis and actions. Deterministic boundaries validate schema, evidence, authoritative risk, exact approval, semantic arguments, and idempotency. LangGraph checkpoints the workflow, while a separate run projection serves the API and UI. Adversarial testing found that these two states could drift after a post-effect crash, and that a bad resume input could poison later recovery. We fixed both by synchronizing from the checkpoint, keeping interrupted runs active, returning a retryable 503, and validating approval before it enters the graph. Tool reconciliation then recovers the old external receipt without creating a duplicate.

大白话版：

> 模型、邮件、请求、工具都可能出错，所以任何关键事实都不能只听它们自己说。系统用一层层普通代码把格式、证据、风险、批准、参数和回执验清楚。崩溃时不重新来一遍，而是先看检查点做到哪、再查外部到底写没写，能找回旧结果就接着走，绝不靠猜。

---

## 20. 最终检查点记录

```text
Engineering implementation: COMPLETE
Adversarial test suite: IMPLEMENTED
Manual failure/retry UI path: IMPLEMENTED
README launch and acceptance guide: IMPLEMENTED
PRD AC engineering mapping: COMPLETE
User Product Demo Gate: NOT RUN BY USER
User Engineering Gate: NOT RUN BY USER
User Interview Gate: NOT RUN BY USER
Modules 4–8 mastery: NOT_ASSESSED
Guided build PASS: NOT CLAIMED
```

本文完成后仍需在最终提交前运行并记录：

1. 全量 pytest：`DONE — 82 passed`；
2. eval runner：`DONE — 10/10 cases, 13/13 gates`；
3. 浏览器正常批准链：`DONE`；
4. 浏览器失败/partial/retry 链：`DONE`；
5. 窄屏布局与 console：`DONE — no overflow, no page logs`；
6. git diff/status 审计：`DONE before focused commit`。
