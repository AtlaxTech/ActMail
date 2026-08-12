# Module 5 — Permission & Resume · Notes

> 工程状态：COMPLETE（45/45 tests）。学习掌握：NOT_ASSESSED。用户要求连续完成工程，因此 Challenge 直接附导师参考答案；参考答案不冒充用户作答，不据此标 `PASS`。

## 1. 模块地图

- 对应产品：`PRD.md` FR-5、FR-6，AC-4、AC-5、AC-6，NFR-2。
- 对应工程：`TECH_DESIGN.md` §7 权限模型、§9 持久化、§12.3 checkpoint 恢复。
- 文件范围：
  - `app/domain/approval.py`、`app/domain/enums.py`
  - `app/tools/registry.py`
  - `app/workflow/permission.py`、`nodes.py`、`graph.py`、`state.py`
  - `app/persistence/approval.py`
  - `tests/test_permission_resume.py`
- 可观察结果：Project Alpha 的安全动作先执行；`mail.send` 与 `calendar.create_event` 在执行前暂停并展示精确参数；批准后恢复，拒绝后不写；换一个 graph 实例也能用 SQLite checkpoint 接着跑。

## 2. Foundation：为什么“让用户点一下同意”远远不够

先从底层问题开始。模型输出有两个性质：

1. 它是**概率生成**的：同一封邮件可能生成稍有不同的措辞、时间或收件人。
2. 它不是执行事实：模型写“我已经发了邮件”只是文本，不能证明外部系统真的发生过写入。

而 `mail.send`、`calendar.create_event` 是 **side effect / 副作用**：函数返回以后，系统外部的世界变了。邮件可能已经被别人看到，日历可能已经邀请了参与者。这样的动作不能靠“模型大概理解了用户”来放行。

所以批准必须回答四个问题：

1. **谁在批准？** 本 Demo 是单用户，生产还要绑定用户身份和权限。
2. **批准哪个 run？** 不能拿 A 邮件的批准去放行 B 邮件。
3. **批准哪些动作和参数？** 收件人、正文、会议时间、参与者必须和屏幕上看到的一模一样。
4. **批准是否仍然有效？** 参数改过、请求已消费、请求已拒绝，都不能继续使用。

Module 5 解决的是第 2–4 问。身份认证属于 Out of Scope，不假装已经做了。

## 3. Vocabulary：术语先翻成大白话

| 术语 | 大白话 | ActMail 里的具体含义 |
|---|---|---|
| side effect / 副作用 | 函数跑完后，外面的世界被改了 | 发邮件、建日历事件 |
| authorization / 授权 | 判断“这次是否允许做” | 用户是否批准当前精确 payload |
| approval scope / 批准作用域 | 这张许可覆盖到哪里 | 一个 `run_id` + 一组高风险动作完整参数 |
| payload / 载荷 | 真正要执行的参数包 | tool、to、body、start、end、participants 等 |
| canonical JSON / 规范化 JSON | 先规定唯一排版，再算指纹 | key 排序、无多余空格、UTF-8 不转义中文 |
| payload hash / 参数哈希 | 参数包的固定长度指纹 | SHA-256，64 个十六进制字符 |
| interrupt / 中断 | 流程主动停下来等输入 | `await_approval` 节点调用 `interrupt()` |
| resume / 恢复 | 用同一流程 ID 把决定送回去 | `Command(resume=decision)` + 相同 `thread_id` |
| checkpoint / 检查点 | 工作流存档 | SQLite 中保存节点状态、通道版本和中断信息 |
| business projection / 业务投影 | 方便查询和审计的业务记录 | `approval_requests` SQLite 表 |
| registry / 工具登记表 | 系统自己的工具菜单和风险表 | `ToolRegistry` 说 `mail.send` 必须批准 |
| consume / 消费批准 | 这张许可已经用过了 | 执行完高风险动作后状态变 `CONSUMED` |

## 4. 类比：银行转账单 + 防拆封条

把批准想成银行柜台的转账单：

- 模型是帮你填转账单的助手；它可以建议收款人和金额，但没有权力按“确认转账”。
- `ApprovalRequest` 是柜员最后展示给你的完整单据：收款人、金额、用途都在上面。
- `payload_hash` 是这张单据的防拆封条编号。金额从 100 改成 1000，编号会变。
- `interrupt()` 是柜员把流程停住，说“请核对后签字”。
- `Command(resume=...)` 是你把签字后的决定交回来。
- `ToolRegistry` 是银行内部制度：即使助手在单据上写“低风险”，银行制度仍把转账判为高风险。
- checkpoint 是柜台系统存档。浏览器关了，单据还在银行系统里，不靠浏览器记忆。

这个类比的关键不是“哈希很安全”，而是“用户签的是一张具体单据，不是给系统一张无限授权的空白支票”。

## 5. 第一性原理一：`payload_hash` 到底保护什么

### 5.1 为什么普通 JSON 不能直接算哈希

下面两个 JSON 在语义上相同，但字符串不同：

```json
{"to":["dana@example.com"],"subject":"Hi"}
{"subject": "Hi", "to": ["dana@example.com"]}
```

如果直接对原字符串算 SHA-256，key 顺序和空格不同就会得到不同指纹。这样用户没有改参数，批准却会被误判失效。

`canonical_json()` 先统一：

- `sort_keys=True`：对象 key 固定排序；
- `separators=(",", ":")`：去掉无意义空格；
- `ensure_ascii=False`：中文按 UTF-8 原文参与计算。

得到唯一字节序列后再算 SHA-256，同一逻辑 payload 才会稳定得到同一 hash。

### 5.2 hash 不是加密，也不是签名

- 它**不隐藏内容**：知道候选参数的人仍可自己算 hash。
- 它**不证明是谁批准的**：生产需要登录身份、会话签名或服务端审计。
- 它**不单独阻止恶意客户端篡改**：真正的保护来自服务端保存原请求，并同时比较 `approval_id + run_id + payload_hash`。
- 它解决的是**精确绑定与变更检测**：任何参数改变都会让旧批准不匹配。

所以正确表述是：“payload hash 把批准绑定到精确参数”，不是“hash 保证一切安全”。

## 6. 第一性原理二：为什么拆成 `permission_gate` 和 `await_approval`

LangGraph 恢复中断时，会从节点开头重新执行，不是从 `interrupt()` 下一行继续。假设写成：

```python
send_mail()                 # 已产生副作用
decision = interrupt(...)  # 在这里暂停
```

恢复时节点从头跑，`send_mail()` 会再执行一次。这就是重复邮件事故。

ActMail 把职责拆开：

1. `permission_gate`：只做确定性计算和幂等本地记录，生成并持久化批准请求；不执行高风险工具。
2. `await_approval`：节点里 `interrupt()` 之前没有高风险副作用。恢复时它从头重跑也没关系。
3. `execute_approved`：只有收到并验证精确批准后才执行高风险工具。

这叫 **side-effect ordering / 副作用顺序**：必须先持久化“我准备做什么”和“用户是否同意”，再做不可逆写入。

## 7. 状态流：输入怎样走到暂停、批准或拒绝

```text
execute_safe
  ├─ 执行 LOW/MEDIUM 动作，产生 safe receipts
  └─ 不碰 HIGH
      ↓
permission_gate
  ├─ registry 找出必须批准的动作
  ├─ 生成稳定 action_id
  ├─ canonical JSON → SHA-256 payload_hash
  ├─ SQLite 保存 ApprovalRequest(PENDING)
  └─ HIGH action result = AWAITING_APPROVAL
      ↓
await_approval
  └─ interrupt(完整 ApprovalRequest) → checkpoint 持久暂停
      ↓ Command(resume=decision), 相同 thread_id
validate exact approval_id + run_id + payload_hash
  ├─ approve → execute_approved → receipts → CONSUMED → verify
  └─ reject  → reject_actions → HIGH=REJECTED → verify
```

Project Alpha 暂停时批准卡片包含两项：

- `mail.send`：收件人 `dana.rivera@northwind.example`、主题和完整正文；
- `calendar.create_event`：标题、`2026-08-18T14:00:00Z` 到 `14:30:00Z`、参与者。

安全动作 `calendar.find_slots` 与 `mail.save_draft` 已完成。批准恢复时 checkpoint 直接回到 `await_approval`，所以它们不会再跑。

## 8. Source Walkthrough：按“四问”读核心组件

### 8.1 `app/domain/approval.py` — ApprovalRequest schema

1. 输入/输出：接收一批 `ApprovalAction`，承诺输出结构稳定、至少含 1 个动作的请求。
2. 谁调用：`PermissionPolicy.build_request()` 创建；graph state、repository 和 UI/API 消费。
3. 改什么状态：自身不写数据库，只描述状态；`status` 从 PENDING 投影到 APPROVED/REJECTED/CONSUMED。
4. 怎么失败：hash 不是 64 字符、actions 为空或字段缺失时，Pydantic 在边界拒绝；无需重试，应修复调用方数据。

### 8.2 `app/workflow/permission.py` — PermissionPolicy

1. 输入/输出：输入 `AgentPlan`，找出 registry 判为需批准的动作，输出精确 `ApprovalRequest`；输入 request + decision，验证是否完全匹配。
2. 谁调用：`permission_gate_node` 和 `await_approval_node`。
3. 改什么状态：不直接改外部状态；它是纯决策代码。
4. 怎么失败：approval/run/hash 任一不匹配抛 `InvalidApprovalDecision`。失败不可自动“猜一个正确值”，必须让用户重新看新请求。

### 8.3 `app/tools/registry.py` — ToolRegistry

1. 输入/输出：输入已通过 schema 的 `PlannedAction`，输出 `ActionResult + receipt`。
2. 谁调用：safe 和 approved execution nodes；内部调用 mock adapter。
3. 改什么状态：mock store 中的 drafts/tasks/messages/calendar_events。
4. 怎么失败：未知工具在 schema/enum 边界先失败；executor 异常会向上冒泡。Module 6 才补错误分类、重试、幂等记录。

关键：`model_risk="low"` 对 `mail.send` 无效。`ToolRegistry.authoritative_risk()` 仍返回 HIGH。

### 8.4 `app/persistence/approval.py` — ApprovalRepository

1. 输入/输出：把 request/decision 写进 SQLite，按 `approval_id` 读回。
2. 谁调用：permission、await、approved execution nodes。
3. 改什么状态：`approval_requests` 表；唯一约束绑定 `run_id + payload_hash`。
4. 怎么失败：不存在、hash/run 不匹配、已拒绝又批准时抛 `ApprovalConflict`。同一决定重复记录是幂等读回，但高风险执行的完整幂等留给 Module 6。

### 8.5 `app/workflow/nodes.py` — 四个权限节点

- `execute_safe_node`：只执行 registry 说“不需批准”的动作。
- `permission_gate_node`：先持久化 request，再写 graph state。
- `await_approval_node`：唯一暂停点，`interrupt()` 之前零高风险副作用。
- `execute_approved_node` / `reject_actions_node`：批准与拒绝分支。

### 8.6 `SqliteSaver` checkpoint

测试用 `SqliteSaver(sqlite3.Connection)` 编译 graph。`thread_id` 是 checkpoint 的业务主键之一。重建 Python graph 对象后，只要连接同一个 SQLite 文件并使用相同 `thread_id`，`Command(resume=...)` 就能加载中断状态。

注意两份持久化不是重复：

- checkpoint 回答“工作流跑到哪、节点状态是什么”；
- approval repository 回答“用户看到了什么请求、做了什么决定”。

前者给工作流恢复，后者给 API 查询和审计。生产可以在事务/一致性设计上进一步加强，但概念职责必须分开。

## 9. Why / Why Not：技术选型五段式

### 9.1 为什么不是浏览器保存“正在等批准”

- Context：用户可能刷新或关闭页面。
- Requirement：服务端必须知道真实暂停点，不能信客户端自报状态。
- Choice：LangGraph checkpoint + SQLite。
- Trade-off：多一个持久化组件，必须管理 `thread_id` 和 schema 兼容。
- Production evolution：PostgresSaver、身份认证、并发版本控制、过期策略。

浏览器状态只能作为视图缓存。若它是唯一事实，清缓存就丢流程；恶意客户端还能伪造“已经批准”。

### 9.2 为什么不是只存一个 `approved=true`

布尔值没有作用域。它回答不了“批准了哪个 run、哪个收件人、哪个时间”。参数变化后仍可能复用，等于空白支票。精确 payload + hash 才能让旧批准自动失效。

### 9.3 为什么一批高风险动作一个请求

Demo 主流程需要用户一次看清“发回复 + 建会议”这组有共同目标的动作，减少两次打断。代价是批次内任一参数变化会使整批 hash 变化；生产可支持按 action 单独批准、部分批准或策略化组合。

### 9.4 为什么用 LangGraph，不手写暂停表

手写 FSM 当然能做，但还要自己实现：节点游标、状态序列化、中断 payload、resume 路由、崩溃恢复和并发控制。LangGraph 已提供这些通用机制，ActMail 只实现领域规则。代价是要理解“节点重跑”和 checkpoint 生命周期，不能把框架当黑盒。

## 10. Failure：失败、检测和恢复

1. **参数被编辑**：新 canonical payload → 新 hash；旧 decision 被 `PermissionPolicy.validate` 拒绝。恢复方式：显示新请求，重新批准。
2. **客户端改 hash**：服务端 request 中的 hash 不匹配，抛 `InvalidApprovalDecision`；零高风险副作用。
3. **请求已经拒绝/消费**：repository 状态不是 PENDING；不能重新放行。
4. **浏览器刷新/graph 对象重建**：同 SQLite checkpoint + thread_id 恢复；测试已证明。
5. **在 interrupt 前执行外部写**：恢复时节点重跑会重复；当前通过节点拆分规避。
6. **工具成功后、graph 还没记 receipt 就崩溃**：这是 Module 5 尚未解决的 crash window。checkpoint 可能让 `execute_approved` 重跑，造成重复副作用。Module 6 必须用 idempotency key + execution journal + 外部查询解决。
7. **两个客户端同时决定**：repository 的状态条件能挡明显二次决定，但完整并发/版本控制仍需 production-grade transaction 和 optimistic locking。

第 6 点非常重要：**可恢复不等于幂等**。checkpoint 只告诉你“从哪里再跑”，不会自动保证“再跑不会重复”。

## 11. Behavior Evidence

命令：

```bash
.venv/bin/python -m pytest -q
```

结果：`45 passed in 1.51s`，Module 5 新增 5 个集成测试：

1. 未批准：safe draft=1，message=0，calendar_event=0，状态 AWAITING_APPROVAL。
2. 批准：safe draft 仍为 1，高风险两项各 1，最终 SUCCEEDED，approval CONSUMED。
3. 拒绝：高风险两项 0，action 状态 REJECTED，run REJECTED。
4. hash 篡改：抛 `InvalidApprovalDecision`，高风险副作用 0。
5. 重建 graph：从相同 SQLite checkpoint 恢复，safe 不重复。

## 12. Recap

因果链：模型提出计划 → registry 找出真实高风险动作 → 服务端规范化完整参数 → SHA-256 生成精确作用域指纹 → request 落 SQLite → checkpoint 在无副作用节点暂停 → 相同 thread_id 恢复 → 校验 approval/run/hash → 批准才执行，拒绝则零写。

面试骨架：

> “ActMail treats approval as an exact capability, not a boolean. The server hashes the canonical high-risk payload, persists the request before interrupting, and resumes with the same thread ID. The decision must match the approval ID, run ID, and payload hash. The interrupt node has no external side effects because LangGraph re-executes the node on resume.”

## 13. Challenge 与导师参考答案

### M5-Q1（中文源码追踪）：为什么旧批准不能批准新参数

**题目**：从 `PermissionPolicy.build_request()` 开始追踪：如果批准卡展示的是 14:00 的会议，后来参数被改成 15:00，旧的批准为什么不能继续用？请说出 canonical JSON、payload hash、request、decision、validate 五个环节，并指出 hash 不能解决的一个安全问题。

**用户原始回答**：`NOT_RECORDED`（用户选择工程完成后再对照学习）。

**导师参考答案（口语化）**：

系统先把 run_id 和所有高风险 action 的完整参数整理成固定顺序的 canonical JSON，再算 SHA-256。14:00 和 15:00 的字符串不同，所以 hash 一定不同。旧 `ApprovalRequest` 保存的是 14:00 对应的 hash，用户提交的 `ApprovalDecision` 也必须带这个 hash。`validate()` 同时比较 approval_id、run_id 和 payload_hash。参数改成 15:00 后，系统会生成新 hash；旧 decision 对不上，就在执行器之前被拒。

但 hash 不能证明“是谁点了批准”，也不能隐藏参数。生产还需要身份认证、授权、审计和防重放。hash 在这里主要负责精确绑定和变更检测。

**状态**：`USER_ASSESSMENT_DEFERRED`。

### M5-Q2（English）：checkpoint 与 side-effect 顺序

**Challenge**: Why is `interrupt()` placed in a separate `await_approval` node instead of calling an external tool and then interrupting in the same node? Explain what LangGraph does on resume, what could be duplicated, and what checkpointing does *not* guarantee.

**User answer**: `NOT_RECORDED`.

**Mentor reference answer (spoken English)**:

LangGraph resumes an interrupt by running the interrupted node again from the beginning. It does not continue from the exact Python line after `interrupt()`. If the node sent an email before it called `interrupt()`, resuming would send that email again.

ActMail avoids that by separating the steps. `permission_gate` builds and persists the exact request. `await_approval` only pauses and validates the resumed decision, so replaying it has no external write. `execute_approved` runs only after approval.

A checkpoint guarantees that we can recover the workflow state and location. It does not automatically make external tools idempotent. If a tool succeeds and the process crashes before its receipt is saved, the node may run again. Module 6 needs an idempotency key and execution journal to close that crash window.

**Status**: `USER_ASSESSMENT_DEFERRED`.
