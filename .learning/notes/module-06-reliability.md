# Module 6 — Reliability · Notes

> 工程状态：COMPLETE（50/50 tests）。学习掌握：NOT_ASSESSED。Challenge 的导师答案只供项目完成后对照学习，不算用户通过。

## 1. 模块地图

- 产品依据：`PRD.md` FR-6、AC-7、NFR-2。
- 工程依据：`TECH_DESIGN.md` §12 失败/恢复、§17 测试策略。
- 核心文件：
  - `app/tools/reliability.py`
  - `app/tools/registry.py`
  - `app/persistence/execution.py`
  - `app/workflow/retry.py`
  - `app/domain/run.py`
  - `tests/test_reliability.py`
- 可观察结果：重复执行不会重复发邮件；临时错误自动重试；永久错误不盲重试；部分成功保留 receipt；显式 retry 只重跑失败项；最危险的 crash window 可以靠外部查询恢复。

## 2. Foundation：为什么“加个 try/except 重试”会制造事故

网络调用有一个无法只靠本地代码看清的瞬间：

```text
ActMail 发请求 → 外部日历创建成功 → 网络响应在回程丢了
```

这时 ActMail 看到的是“没有拿到成功响应”，但外部世界已经变了。如果简单重试，就可能创建第二个日历事件。

所以失败不能只分成“成功/异常”。至少要分：

1. **明确没执行**：请求在到外部系统前超时，可以安全重试。
2. **明确执行成功**：有 receipt，不能再写。
3. **结果未知**：可能执行了，也可能没执行。必须先查询外部系统，不能直接重写。
4. **永久失败**：参数/权限/资源有问题，重复同样请求不会变好。

可靠性工程的核心不是“多试几次”，而是“先判断重试是否安全，再决定试不试”。

## 3. Vocabulary：术语的大白话版本

| 术语 | 大白话 | ActMail 的实现 |
|---|---|---|
| at-least-once / 至少一次 | 为了不漏，失败后可能再执行 | graph resume、显式 retry |
| exactly-once / 恰好一次 | 业务效果既不漏也不重 | 不是网络天然保证，要靠幂等协议逼近 |
| idempotency / 幂等 | 同一件事做多次，业务结果仍只有一份 | UNIQUE idempotency key + 返回旧 receipt |
| idempotency key / 幂等键 | “这是不是同一件事”的身份证 | SHA-256(run_id + action_id + canonical args) |
| execution journal / 执行日志 | 动手前后都记账的流水 | `tool_executions` SQLite 表 |
| receipt / 回执 | 外部系统证明“真的做了”的凭证 | message_id、event_id、draft_id |
| crash window / 崩溃窗口 | 外部成功和本地记成功之间那条缝 | `CRASH_AFTER_EFFECT` 测试 |
| transient error / 临时错误 | 过一会可能自己好 | timeout、429、模拟暂时不可用 |
| permanent error / 永久错误 | 原样再试也不会好 | 权限错、参数错、资源不存在 |
| exponential backoff / 指数退避 | 每次失败等得更久一点 | base × 2^(attempt-1)，设上限 |
| jitter / 抖动 | 在等待时间上加一点随机量 | 避免大量请求同时再次冲击服务 |
| partial success / 部分成功 | 一组动作有的成功、有的失败 | 邮件成功、日历失败，run=PARTIAL |
| compensating action / 补偿动作 | 不能回滚时，另做一件事修正 | 发更正邮件，而不是假装撤回已发邮件 |

## 4. 类比：快递面单号

你在快递平台点了两次“下单”。平台如果每次都生成新快递单，就会来两个快递员。

可靠做法是：客户端给这次寄件一个稳定面单号。平台第一次看到它就创建订单；第二次再看到同一面单号，直接返回第一次的订单号，不新建。

- `idempotency_key` = 面单号；
- `tool_executions` = ActMail 自己的寄件流水；
- `mock_side_effects` = 快递公司的订单库；
- receipt = 快递订单号；
- crash window = 快递公司已经建单，但 ActMail 在保存订单号前停电；
- 恢复 = ActMail 拿面单号去快递公司查，找到了就补记 receipt，不再下单。

## 5. 第一性原理一：为什么分布式系统很难真正“exactly once”

ActMail 和外部邮件/日历是两个独立系统，没有一个共同数据库事务。你无法用本地 SQLite 的一次 commit 同时控制外部系统的 commit。

时间线：

```text
T1 本地 journal 写 RUNNING
T2 外部系统写成功
T3 本地 journal 写 SUCCEEDED + receipt
```

如果在 T2 和 T3 中间崩溃，本地只知道 RUNNING，外部已经成功。这就是 **dual-write problem / 双写问题**：两个系统的写入无法天然原子化。

业界常见的解决不是宣称物理上的 exactly-once，而是组合：

1. 稳定 idempotency key；
2. 外部系统对该 key 建唯一约束；
3. 本地 execution journal；
4. unknown 状态先 query；
5. 成功时复用旧 receipt。

从业务观察结果看，它表现得像“恰好一次”；底层传输仍可能是 at-least-once。

## 6. 第一性原理二：幂等 key 为什么包含这三部分

当前公式：

```text
sha256(run_id + action_id + canonical_args)
```

- `run_id`：不同处理流程不能互相去重。两封不同邮件都需要发同样正文时，应各发一次。
- `action_id`：同一 run 里的两个合法动作要区分。action_id 本身由 run + ordinal + args 稳定生成。
- `canonical_args`：参数变化必须变成新业务动作。收件人或时间改了，不能错误复用旧 receipt。

为什么还要同时放 action_id 和 args，看起来有重复？这是 **defense in depth / 纵深防御**：action_id 的生成规则未来可能改，journal 仍保存 canonical args 并检测“同 key 不同 args”的碰撞或编程错误。

SHA-256 在这里不是加密，而是把任意长度业务身份压成固定长度 key。真正防重复的是数据库 `PRIMARY KEY/UNIQUE` 与执行协议。

## 7. 执行算法：每一步为什么这样排

`ToolRegistry.execute()` 的逻辑：

```text
1. 算 stable action_id + canonical args + idempotency key
2. journal 已 SUCCEEDED?
   → 直接返回旧 receipt，deduplicated=true
3. journal 是 RUNNING?
   → 用 key 查询外部系统
   → 查到 receipt：补记 SUCCEEDED，返回，不再写
4. journal.begin() 原子记 RUNNING / attempt+1
5. failure injector 的 before hook（测试临时/永久失败）
6. 调外部 adapter，外部表用 idempotency key 唯一约束
7. failure injector 的 after hook（模拟 T2-T3 crash window）
8. journal.succeed(receipt)
9. 返回 ActionResult
```

异常分支：

- `TransientToolError`：journal 记 FAILED + retryable；未到上限就指数退避 + jitter 后再试。
- `PermanentToolError`：journal 记 FAILED + retryable=false；立即返回失败，不盲重试。
- `SimulatedCrashAfterSideEffect`：故意不被 registry 吞掉，模拟进程突然消失。下次新实例走第 3 步查询外部 receipt。

## 8. 指数退避 + jitter 的底层理由

假设外部服务 10:00:00 挂了，有 1000 个客户端都立即重试：

- 固定 1 秒重试：1000 个请求会在 10:00:01 再次同时打过去；服务刚恢复又被打挂。
- 指数退避：1s、2s、4s、8s，逐渐减轻压力。
- jitter：每个客户端再随机偏移一点，避免它们仍然整齐同步。

ActMail Demo 的等待是 10–50ms，保证测试快；算法形状与生产一致。生产会根据 provider 的 `Retry-After`、SLO 和最大允许延迟调参数。

为什么 validation error 不重试？同一非法参数等 50ms 还是非法。错误分类先于 retry policy。

## 9. Partial success：为什么不能“全组回滚”

主场景批准后可能发生：

1. 邮件发送成功，得到 `message_id`；
2. 日历创建永久失败。

如果把整个事务说成失败并“回滚”，是在撒谎：外部邮件已经到达收件箱，SQLite 删除一行也撤不回来。

正确语义：

- 保留邮件 `SUCCEEDED + receipt`；
- 日历标 `FAILED + error_code + retryable`；
- run 标 `PARTIAL`；
- 只对失败且 retryable 的动作开放 retry；
- 不再执行成功邮件。

不可逆世界里常用 **Saga/compensation**：如果业务需要修正，另发更正邮件或取消事件。这是新副作用，不是假回滚。本 Demo 不自动做补偿，避免擅自扩大影响。

## 10. 显式 retry 为什么只看 `FAILED + retryable`

`retry_failed_actions()` 先从已有 ActionResult 取出：

```python
status == FAILED and retryable is True
```

再用稳定 action_id 找回对应 PlannedAction。成功、拒绝、永久失败一律不进重试集合。

即使本地状态误以为某动作失败，registry 仍会用同一 idempotency key 查询 journal/外部系统。也就是说有两层保护：

1. workflow 层只挑该重试的动作；
2. tool 层保证同一动作即使被重复调用也不重复写。

## 11. Source Walkthrough：核心组件四问

### 11.1 `app/tools/reliability.py`

1. 输入/输出：定义 execution record、journal 协议、错误类别、失败注入、RetryPolicy。
2. 谁调用：ToolRegistry；SQLite 和内存 journal 实现该 Protocol。
3. 改什么状态：`FailureInjector` 消费测试规则；RetryPolicy 只等待，不改业务数据。
4. 怎么失败：临时/永久错误是预期业务失败；模拟 crash 故意穿透，证明恢复路径。

### 11.2 `app/persistence/execution.py`

1. 输入/输出：按 idempotency key 读写 execution record；按同一 key 读写 mock external receipt。
2. 谁调用：ToolRegistry。
3. 改什么状态：`tool_executions` 和 `mock_side_effects` 两张表。
4. 怎么失败：同 key 不同 canonical args 立即报错；数据库写失败不能假装工具成功。

两张表刻意分开模拟两个系统。即使当前都在 SQLite 文件里，代码仍按“本地 journal vs 外部系统”两个职责处理，测试才能制造 T2-T3 崩溃。

### 11.3 `app/tools/registry.py`

1. 输入/输出：PlannedAction → ActionResult。
2. 谁调用：execute_safe、execute_approved、retry_failed_actions。
3. 改什么状态：journal + mock external store。
4. 怎么失败：可恢复错误变结构化 FAILED；未知 crash 向上冒泡；重复成功返回旧 receipt。

### 11.4 `app/workflow/retry.py`

1. 输入/输出：完整 run state → 只包含 retry 后字段的 partial state update。
2. 谁调用：Module 7 的 `/retry` application service。
3. 改什么状态：失败 action result、run status、成功后 approval CONSUMED。
4. 怎么失败：没有 retryable action 时原样返回；永久失败不调用 executor。

## 12. Why / Why Not：工程选型

### 12.1 为什么 journal 要在执行前写 RUNNING

如果只在成功后记一条记录，进程在外部写完后崩溃，本地完全不知道这次尝试存在。提前记 RUNNING，恢复时看到“不确定尝试”，就知道必须 query 外部。

### 12.2 为什么不只靠外部系统的唯一 key

外部唯一约束负责“不重复创建”，本地 journal 还负责 attempt、error_code、retryable、receipt 和 timeline。没有 journal，UI 无法解释发生了什么，也无法区分从未执行和结果未知。

### 12.3 为什么不捕获所有 Exception 然后重试

认证失败、schema 错、策略拒绝重复多少次都不会好；盲重试只会增加负载和副作用风险。只有明确标记 transient 且幂等的动作自动重试。

### 12.4 生产演进

- SQLite → Postgres，事务用 `SELECT ... FOR UPDATE` 或原子 upsert；
- 外部 API 原生 idempotency header；
- outbox/inbox pattern；
- 后台 reconciliation job 定期修复长期 RUNNING/UNKNOWN；
- 按 provider 返回码细分 retry policy；
- metrics 监控 retry rate、unknown age、dedup hit。

## 13. Failure Modes 与诚实边界

1. idempotency key 算法改变：旧执行可能无法命中。生产必须版本化 key 算法。
2. 外部系统不支持 key 查询：无法可靠关闭 unknown 窗口，需要业务搜索键或人工 reconciliation。
3. 外部写成功但查询最终一致性延迟：立即查不到不能直接重写，要保持 UNKNOWN 并稍后查。
4. journal 数据库与外部系统都不可用：停止，不猜测。
5. 永久失败被错误标 transient：会浪费请求；但唯一 key 仍防重复。
6. transient 被错误标 permanent：不会重复，但可能漏掉可恢复机会，UI 必须允许人工判断。
7. 当前显式 retry helper 由 Module 7 service 写回 graph state；Module 6 单独验证算法，不假装 API 已完成。

## 14. Behavior Evidence

命令：`.venv/bin/python -m pytest -q`

结果：`50 passed in 1.75s`。Module 6 新增 5 个可靠性测试：

1. 重复执行同一 mail action：同 receipt、`deduplicated=true`、外部仅 1 条、attempt 仍是 1。
2. crash window：外部 mail=1、本地 RUNNING；新实例 query 后补记 SUCCEEDED，外部仍 1。
3. calendar 第一次 transient：第二次成功，attempt=2，event=1。
4. mail 成功 + calendar permanent：run=PARTIAL，mail receipt 保留，event=0，approval 未伪装消费。
5. 两次 transient 耗尽自动预算后显式 retry：只重跑 calendar，mail 仍 1，event 变 1，attempt=3，run SUCCEEDED。

## 15. Recap 与面试骨架

因果链：稳定业务身份 → journal 先记 RUNNING → 外部用同 key 唯一写 → 本地记 receipt；若中间崩溃，恢复先 query；临时错误有界退避重试，永久错误停止；部分成功保留已成功 receipt；显式 retry 只挑 FAILED+retryable。

英文骨架：

> “The transport is at-least-once, so ActMail makes the business effect idempotent. Every write has a stable key derived from the run, action, and canonical arguments. We record RUNNING before the external call. If the process crashes after the external commit, a new worker queries the external system by that key and repairs the journal instead of writing again. Partial success preserves receipts and retries only failed, retryable actions.”

## 16. Challenge 与标准答案

### M6-Q1（中文源码追踪）：最危险的崩溃窗口

**题目**：一封邮件实际已经发出，但进程在 `journal.succeed()` 前崩溃。新进程为什么不会再发一封？请从 idempotency key、RUNNING record、外部 UNIQUE key、lookup、补记 receipt 依次讲清，并说明如果外部系统不能按 key 查询会怎样。

**用户原始回答**：`NOT_RECORDED`。

**导师参考答案（口语化）**：

执行前系统已经用 run、action 和规范化参数算出稳定幂等 key，并在 journal 记成 RUNNING。外部发邮件也带同一个 key，而且外部表对它有唯一约束。邮件发完以后本地还没来得及记成功就崩了，所以新进程看到的是 RUNNING，不会直接判断失败重发；它先拿同一个 key 去外部查。查到原来的 message receipt 后，把 journal 补成 SUCCEEDED，再把旧 receipt 返回。整个过程没有第二次外部写。

如果外部系统既不支持 idempotency key，也不能按业务唯一键查询，那就无法自动确定第一次到底成功没成功。正确状态应该是 UNKNOWN，交给延迟 reconciliation 或人工处理，不能盲目重发。

**状态**：`USER_ASSESSMENT_DEFERRED`。

### M6-Q2（English）：为什么不可逆动作不能伪回滚

**Challenge**: An approved email is sent successfully, but calendar creation fails permanently. Why does ActMail return `PARTIAL` instead of rolling the whole run back? What does it retry, what does it preserve, and what would a real compensating action look like?

**User answer**: `NOT_RECORDED`.

**Mentor reference answer (spoken English)**:

The email already exists in another person's inbox, so deleting a local database row cannot undo it. Calling the whole run “rolled back” would hide a real side effect. ActMail keeps the mail action as `SUCCEEDED` with its message receipt, marks the calendar action `FAILED`, and sets the run to `PARTIAL`.

An explicit retry selects only failed actions that are marked retryable. It never sends the successful email again, and the tool layer still checks the same idempotency key. A real compensation would be a new business action, such as sending a correction email or canceling a created event. Compensation is another side effect with its own approval and audit trail; it is not a magical rollback.

**Status**: `USER_ASSESSMENT_DEFERRED`.
