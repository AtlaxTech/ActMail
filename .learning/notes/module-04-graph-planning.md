# Module 4 — Graph & Planning · Notes

## 模块目标

用 LangGraph 把前三个模块的边界串成一条可审计、可恢复的工作流：`load_email → analyze_email → retrieve_context → build_plan → guard_plan → execute_safe → verify → persist_confirmed_memory → finalize`。模型只**提议**（analysis + plan）；确定性代码**校验、分流、执行、验证**。交付显式节点、条件边、structured plan、safe tool execution。

停顿证据：Newsletter 不写（actions 空 → finalize）；Project Alpha 形成有序 plan；伪造 ref 被 guard 挡。

## 当前教学状态

- 状态：`EXPLAINING`（工程 Build 完成，40/40 测试绿；用户于 2026-08-11 明确要求暂停逐轮作答，改为连续完成工程。学习掌握尚未验收，不标 `PASS`）
- Build：6 个新测试；回归 40/40 全绿。
- Challenge：M4-Q1（中文源码追踪）与 M4-Q2（英文技术选型/失败分析）已出；按用户新指令补充导师参考答案。参考答案不冒充用户回答，也不产生 mastery 结论。

## 前置知识（Foundation）

- 模块 1：schema 边界（discriminated union + `extra='forbid'`）挡非法形状。
- 模块 2：provider abstraction + model proposal vs system fact + schema repair 一次。模型只提议，gateway 校验。
- 模块 3：evidence guard（引用边界）+ 三状态（run/memory/knowledge）+ retrieve 返回 ContextHit。
- 模块 4 把这三道边界串进一个 graph：schema 边界（analyze/build_plan gateway）→ evidence 边界（guard_plan）→ 执行边界（execute_safe 只跑 LOW/MEDIUM）。

## Vocabulary（术语表，中英对照）

- **state machine / 状态机**：一组状态 + 状态间的转移规则。这里指 LangGraph 的 StateGraph——显式节点 + 显式边，每一步都可审计。
- **node / 节点**：状态机里的一个工位，接受 state、返回部分 state 更新。如 `build_plan` 节点调模型生成 AgentPlan。
- **edge / 边**：节点之间的连线。普通边 = 固定顺序；条件边 = 按状态分流。
- **conditional edge / 条件边**：按当前 state 决定下一个节点。如 `guard_plan` 后：plan 有 actions → `execute_safe`；无 actions 或被拒 → `finalize`。
- **state / 状态**：在节点间流转的数据包（RunState）。LangGraph 序列化它做 checkpoint。
- **checkpoint / 检查点**：把 state 持久化存档。崩溃/重启后能从 checkpoint 恢复（模块 5 用 interrupt/resume）。
- **LangGraph**：一个显式状态机框架，给 checkpoint + interrupt/resume + 状态检查。对比 ReAct 自主循环。
- **ReAct / 开放式工具循环**：模型自主决定"下一步调哪个工具、调几次"。灵活但控制流藏在模型里，难审计/难门禁/难恢复。
- **planner-executor / 规划-执行分离**：模型先产出完整 plan，确定性代码再逐条执行。比自主循环易验证、门禁、恢复（TECH_DESIGN §4）。
- **safe tool execution / 安全工具执行**：只跑 LOW/MEDIUM 风险工具（可逆/本地写）。HIGH 风险跳过，等模块 5 的 approval。
- **authoritative risk / 权威风险**：工具风险由 registry 决定，模型的 `model_risk` 只是建议、不能降级（TECH_DESIGN §7.2）。
- **AgentPlan**：build_plan 产出的有序行动计划。含 goal、rationale、evidence_refs、actions[]。
- **PlannedAction**：plan 里的一条有序动作。含 ordinal、tool_args（discriminated union）、purpose、model_risk、rationale。
- **ActionResult**：执行一条 action 的结果。含 action_id、status、receipt、error。

## 类比（接着餐厅，新增"固定流程图"）

- **LangGraph state machine** = 餐厅墙上的**固定流程图**（点单→收银→后厨→传菜→结账），每步有明确入口出口，挂在墙上人人可见。
- **开放式 ReAct** = 让一个服务员**自己决定下一步干啥**（"我觉得该先去后厨，再去收银..."）。灵活但没人能预测顺序，出问题难追。
- **node** = 流程图上每个**工位**（收银台、后厨、传菜台）。
- **edge** = 工位间的**箭头**。条件边 = "收银台验单后：合格→后厨；不合格→直接退单台"。
- **state** = **传单夹**，每个工位读写，工位间传递。
- **checkpoint** = 传单夹可**存档**，停电后回来接着干。
- **build_plan** = 顾客口述后，**经理写一张有序任务单**（先查日历、再起草回复）。
- **guard_plan** = 收银台**核对任务单引用的资料**是否真在检索到的卡片里（第二道边界）。
- **execute_safe** = 后厨**只做安全菜**（凉菜、备料）；高风险菜（明火炒、外卖发出）跳过，等经理批准（模块 5）。

## Behavior / Flow / Source（节点数据流）

```
START
  → load_email          # email_id -> Email
  → analyze_email       # Email -> EmailAnalysis (gateway: schema boundary)
  → retrieve_context    # analysis.retrieval_query -> ContextHit[]
  → build_plan          # email + analysis + context -> AgentPlan (gateway: shape boundary)
  → guard_plan          # plan.evidence_refs ⊆ context? (evidence boundary)
      ├─ denied / no actions → finalize
      └─ valid + has actions → execute_safe
  → execute_safe        # LOW/MEDIUM run, HIGH skipped
  → verify              # action_results -> SUCCEEDED/PARTIAL/FAILED
  → persist_confirmed_memory  # pass-through (module 4)
  → finalize            # terminal status
  → END
```

源码：
- [graph.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/app/workflow/graph.py) — StateGraph 编排 + `_route_after_guard` 条件边。
- [nodes.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/app/workflow/nodes.py) — 9 个节点工厂函数。
- [state.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/app/workflow/state.py) — RunState TypedDict。
- [tools.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/app/workflow/tools.py) — tool registry + `execute_safe`。
- [gateway.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/app/model/gateway.py) — `build_plan`（shape boundary，一次 repair）。
- [fake.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/app/model/fake.py) — `_plan_for` 按 fixture 返回固定 plan。

> 🗣️ **大白话拆穿（逐节点讲数据流）**：9 个节点每个就干一件事，照着 [nodes.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/app/workflow/nodes.py) 看就行。
>
> | # | 节点 | 干啥 | 输入 → 输出 | 模型还是确定性 |
> |---|---|---|---|---|
> | 1 | `load_email` | 拿 email_id 去加载邮件 | `email_id` → `Email` | 确定性（`email_loader`） |
> | 2 | `analyze_email` | 让模型分析邮件意图 | `Email` → `EmailAnalysis` | **模型**（`gateway.analyze_email`） |
> | 3 | `retrieve_context` | 用分析得出的 query 去知识库检索 | `analysis.retrieval_query` → `ContextHit[]` | 确定性（`knowledge_store.retrieve`） |
> | 4 | `build_plan` | 让模型生成行动计划 | `email + analysis + context` → `AgentPlan` | **模型**（`gateway.build_plan`） |
> | 5 | `guard_plan` | 核对 plan 引用的资料真不真 | `plan.evidence_refs ⊆ context_hits`? | 确定性（`check_evidence_refs`） |
> | 6 | `execute_safe` | 跑 LOW/MEDIUM 工具，HIGH 跳过 | `plan.actions` → `ActionResult[]` | 确定性（`execute_safe`） |
> | 7 | `verify` | 看 action 结果定状态 | `action_results` → `SUCCEEDED/PARTIAL/FAILED` | 确定性 |
> | 8 | `persist_confirmed_memory` | 模块 4 是空操作，只列已确认 memory | — → `confirmed_memory` | 确定性 |
> | 9 | `finalize` | 确定最终 status | `status` → 终态 status | 确定性 |
>
> **关键观察**：9 个节点里**只有 2 个调模型**（`analyze_email` + `build_plan`），其他 7 个全是确定性代码。这就是"模型只提议，确定性代码干所有副作用活"的体现。
>
> **条件边只有一个**：`guard_plan` 后面分叉（见 [graph.py:80-84](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/app/workflow/graph.py#L80)）：
>
> - plan 被拒 / 没 plan / 没 actions（比如 newsletter 不写）→ 走 `finalize`（直接结束）
> - plan 有效且有 actions → 走 `execute_safe`（继续执行）
>
> 其他边全是固定顺序的直线。所以整个流程图基本是"一条直线 + 中间一个分叉"。

## Why / Why Not（关键选型）

1. **Why LangGraph（显式状态机）vs Why Not 开放式 ReAct**：
   - 显式节点/边 → 控制流**可审计**（每步有 trace）、**可门禁**（guard_plan 挡在执行前）、**可恢复**（checkpoint + interrupt/resume 模块 5）。
   - ReAct 把控制流藏在模型里 → 难预测顺序、难加门禁、崩溃后难恢复（模型"想到哪了"无法重建）。
   - ActMail 工具集固定且写操作敏感 → planner-executor 比 自主循环更易验证（TECH_DESIGN §4 "不做开放式工具循环"）。

   > 🗣️ **大白话拆穿（为啥不选 ReAct）**：ReAct 就是让模型自己当指挥——"我觉得下一步该调 `send_mail` 工具"，模型说调啥就调啥。听起来很灵活，但对 ActMail 这种"写操作敏感"的场景是灾难。
   >
   > 三个具体痛点（对照 [graph.py:1-19](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/app/workflow/graph.py#L1) 的注释）：
   >
   > 1. **难审计**：ReAct 把"下一步干啥"藏在模型的脑回路里，你只能事后看模型生成了啥文本。ActMail 的显式节点每步都有 trace，谁都能看清。
   > 2. **门禁更容易漏放**：裸的开放式 ReAct 循环如果把模型给出的 tool call 直接交给执行器，就没有一个像 `guard_plan` 这样一眼可见、必经的计划级检查点。要注意，ReAct **不是天生做不了门禁**；工程上可以在每次工具调用前加确定性 middleware/policy。ActMail 不选它，是因为这里的工具固定、写操作敏感，显式 planner-executor 让“先检查完整计划、再执行”更容易证明，少一条容易漏接的旁路。
   > 3. **难恢复**：ReAct 跑一半崩了，你不知道模型"想到哪了"，没法重建。ActMail 每轮存 checkpoint，崩了能从存档接着跑。
   >
   > **核心区别一句话**：ReAct = 模型当指挥、自己决定下一步；planner-executor = 模型只写一张"任务清单"，确定性代码照着清单逐条执行。后者所有控制权都在代码手里，**模型永远不能声称"工具跑了"**——执行权在 `execute_safe` 手里。

2. **Why planner-executor（先 plan 再执行）vs Why Not 边想边执行**：
   - 先产出完整 plan → 能在执行前**整体 guard**（evidence 边界）、**整体审批**（HIGH 风险一次批准）、**整体展示给用户**。
   - 边想边执行 → 执行了一半才发现错，难回滚、难审计。
3. **Why execute_safe 只跑 LOW/MEDIUM vs Why Not 全跑**：
   - HIGH 风险（mail.send、calendar.create_event）不可逆 → 必须等用户批准（模块 5 的 permission_gate + interrupt）。
   - 模块 4 先建安全路径，模块 5 加 HIGH 的 approval wiring。
4. **Why registry 权威风险 vs Why Not 信模型的 model_risk**：
   - 模型可能低估风险（说 mail.send 是 low）→ 必须由 registry 覆盖，模型不能降级（TECH_DESIGN §7.2）。

## 失败模式（Failure）

1. **模型伪造 evidence ref** → guard_plan 拒 → status REJECTED，action_results 空（plan 没到 execute_safe）。
2. **plan 的 schema 不合法**（如 tool 名错）→ gateway build_plan 第一次校验失败 → repair 一次 → 再失败 `OutputSchemaInvalid` → run FAILED。
3. **HIGH 风险动作** → execute_safe 跳过（SKIPPED）→ verify 看到没 succeeded → status 取决于其他 action。
4. **节点崩溃** → checkpoint 可恢复（模块 5 的 resume 才完整；模块 4 的 MemorySaver 是内存，进程重启丢失——模块 5 换 sqlite）。

## Recap

- **三道边界串起来**：schema（gateway）→ evidence（guard_plan）→ 执行（execute_safe 只 LOW/MEDIUM）。
- **模型只提议，确定性代码校验/分流/执行/验证**——这是"model proposes; deterministic code validates, authorizes, executes, verifies"的完整体现。
- **LangGraph 选显式状态机不选 ReAct**：可审计、可门禁、可恢复。
- **planner-executor**：先 plan 再执行，能在执行前整体 guard + 审批。

> 🗣️ **大白话拆穿（模型和确定性代码怎么分工）**：整个 ActMail 流程，模型只在两个地方出手，其他全是确定性代码。
>
> **模型出手的两个节点**（通过 `gateway`）：
>
> 1. `analyze_email` — 让模型理解邮件意图，产出 `EmailAnalysis`（retrieval_query + 摘要等）。这是模型擅长的"理解自然语言"。
> 2. `build_plan` — 让模型基于邮件+分析+检索资料，产出 `AgentPlan`（有序 action 列表）。这是模型擅长的"规划"。
>
> **模型永远干不了的事**（全在确定性代码手里）：
>
> - **加载邮件** — `load_email` 调 `email_loader`，跟模型无关
> - **检索资料** — `retrieve_context` 调 `knowledge_store.retrieve`，纯代码
> - **校验引用真不真** — `guard_plan` 调 `check_evidence_refs`，纯代码门禁（防模型伪造 ref）
> - **执行工具** — `execute_safe` 调 `execute_safe()`，**模型永远不能声称"工具跑了"**（执行权在代码手里）
> - **判断成败** — `verify` 看 `action_results` 定 `SUCCEEDED/PARTIAL/FAILED`，纯代码
> - **存记忆** — `persist_confirmed_memory` 列已确认 memory，纯代码
> - **定终态** — `finalize` 定最终 status，纯代码
>
> **为啥这么分？** 模型擅长"理解 + 规划"，但不擅长"精确执行 + 可信校验"。让模型做它擅长的（理解、规划），让它**不能碰**它不擅长的（执行、定成败）。这就是 [nodes.py:1-8](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/app/workflow/nodes.py#L1) 注释里那句 "the model only PROPOSES (via gateway); these nodes validate, route, execute, and verify — never let the model claim a tool ran"。
>
> **三道边界**就是这种分工的体现：
>
> 1. **schema 边界**（`gateway` 的 `build_plan`）：模型产出的 plan 必须符合 schema，不符合 repair 一次，再不行就拒。模型不能输出乱七八糟的东西。
> 2. **evidence 边界**（`guard_plan`）：模型 plan 里引用的资料必须真在检索结果里，不能伪造。模型不能编造证据。
> 3. **执行边界**（`execute_safe`）：只跑 LOW/MEDIUM，HIGH 跳过等人批准。模型不能自己执行高风险动作。
>
> 一句话总结：**模型只提议，确定性代码校验/分流/执行/验证**。模型的输出永远要过确定性代码的关才能落地。

## Challenge 记录

> 状态：`USER_ASSESSMENT_DEFERRED`（2026-08-11 已出题；用户随后明确要求连续完成工程并直接给标准答案）
> Playbook §4.4：模块 4 起至少一题英文；只考察已讲解并带读过的内容；禁止只问定义题。
>
> 记录规则：下面的“导师参考答案”用于用户工程完成后的对照式学习。它不是用户原始回答，不得据此把模块标成 `PASS`。

### Q1（中文，源码追踪）— 节点数据流

- **题号**：M4-Q1
- **模块**：4. Graph & Planning
- **日期**：2026-08-11
- **类型**：源码追踪（从入口追到结果）
- **题目**：

  打开 [nodes.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/app/workflow/nodes.py)。假设一封 **newsletter 邮件**进来（即 `actions` 为空的 case），从 `load_email` 节点开始，逐节点讲清楚：

  1. 每个节点拿什么输入、产出什么输出（到分叉前为止）；
  2. 在哪个节点会走条件边的 **`finalize` 分支**（而不是 `execute_safe`）？为什么？
  3. 最终 `RunStatus` 是什么？

- **要求**：用自己的话讲，不要复述 Codex 原文；引用具体源码行或字段（如 `state["plan"]`、`plan.actions`、`RunStatus.REJECTED`）。
- **目标源码/证据**：
  - [nodes.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/app/workflow/nodes.py) — 9 个节点工厂函数
  - [graph.py:39-49](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/app/workflow/graph.py#L39) — `_route_after_guard` 条件边路由函数
  - [state.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/app/workflow/state.py) — `RunState` TypedDict
- **用户原始回答**：`NOT_RECORDED`（用户本轮选择暂不逐题作答；不得猜测或代写）
- **mentor 反馈**：未评分。没有用户独立回答，不能做 Correct / Missing / Incorrect 判定。
- **状态**：`USER_ASSESSMENT_DEFERRED`
- **next_review_at**：（通过后填）
- **主动回忆提示（不含答案）**：一封 newsletter 进来，从 load_email 走到 finalize，中间哪步分叉、为什么、最终 status 是啥？

#### 导师参考答案（口语化，不计作用户回答）

Newsletter 走的还是同一条前半段流水线：

1. `load_email` 从 `state["email_id"]` 取邮件，写入 `state["email"]`，状态改成 `ANALYZING`。
2. `analyze_email` 调 gateway，拿到已经过 schema 校验的 `EmailAnalysis`；Newsletter 的 intent 是 `newsletter`，然后状态改成 `RETRIEVING`。
3. `retrieve_context` 读取 `analysis.retrieval_query`。这个 fixture 的 query 是空字符串，所以不会查知识库，得到 `context_hits=[]`，状态改成 `PLANNING`。
4. `build_plan` 仍然会调用 planner，但 FakeModel 对 Newsletter 返回一个合法 `AgentPlan`，关键是 `plan.actions=[]`。这说明“无需行动”也是一个明确计划，不是系统忘了规划。
5. `guard_plan` 先检查 `plan.evidence_refs` 是否都来自 `context_hits`。空引用对空上下文是合法的，所以没有 `plan_denied_reason`，节点暂时把状态写成 `EXECUTING_SAFE`。
6. 真正决定分叉的不是 `guard_plan_node` 函数本身，而是它后面的条件边 `_route_after_guard(state)`。该函数看到 `not plan.actions` 为真，返回 `"finalize"`，所以根本不会进入 `execute_safe`，`action_results` 继续为空。
7. `finalize` 发现当前状态还不是终态、同时也没有拒绝原因，于是把最终状态设为 `RunStatus.SUCCEEDED`。

一句话：Newsletter 被成功理解为“不需要动作”，因此是“成功结束且零工具调用”，不是 `REJECTED`，更不是 `FAILED`。

### Q2（英文，技术选型 + 失败分析）— 为何不选 ReAct + 确定性与模型分工

- **题号**：M4-Q2
- **模块**：4. Graph & Planning
- **日期**：2026-08-11
- **类型**：技术选型（Why / Why Not）+ 失败分析
- **题目**（**用英文回答**）：

  ActMail chose **planner-executor** with an explicit `guard_plan` node over an open **ReAct** loop (see [graph.py:1-19](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/app/workflow/graph.py#L1) for the design rationale).

  1. Give **one concrete failure mode** that `guard_plan` catches but a ReAct loop would miss. Reference the source.
  2. Why does ActMail let the model only **PROPOSE** (via `gateway`) and never let it execute tools itself? What invariant does this protect?

- **要求**：Answer in English. Reference source files/lines where relevant (e.g. `nodes.py`, `tools.py`, `gateway.py`). Don't just paste definitions — explain the trade-off.
- **目标源码/证据**：
  - [graph.py:1-19](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/app/workflow/graph.py#L1) — 设计理由注释
  - [nodes.py:52-70](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/app/workflow/nodes.py#L52) — `guard_plan_node`（evidence allowlist guard）
  - [nodes.py:73-78](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/app/workflow/nodes.py#L73) — `execute_safe_node`（模型不碰执行）
  - [tools.py:56-81](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/app/workflow/tools.py#L56) — `execute_safe`（registry 权威风险）
  - [gateway.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/app/model/gateway.py) — `build_plan`（schema boundary，一次 repair）
- **用户原始回答**：`NOT_RECORDED`（用户本轮选择暂不逐题作答；不得猜测或代写）
- **mentor 反馈**：未评分。没有用户独立回答，不能做 Correct / Missing / Incorrect 判定。
- **状态**：`USER_ASSESSMENT_DEFERRED`
- **next_review_at**：（通过后填）
- **主动回忆提示（不含答案）**：Why planner-executor + guard_plan over ReAct? One failure mode guard catches. Why model only PROPOSES, never executes?

#### Mentor reference answer (spoken English, not a user answer)

One concrete failure is a fabricated evidence reference. A model can return a plan that cites `FAKED::never_retrieved`. That plan may still have the right JSON shape, so schema validation alone is not enough. In `guard_plan_node`, deterministic code builds an allowlist from the actual `context_hits`. If the source ID is not in that set, the run becomes `REJECTED` and `action_results` stays empty.

I would not claim that every ReAct system must miss this. A well-engineered ReAct loop can put a deterministic policy in front of every tool call. The trade-off is that the guard is easier to audit and test in ActMail's explicit graph: the full plan always passes through one named node before any action runs. With a loose open loop, it is easier to accidentally connect one tool path directly to an executor and bypass the check.

The model only proposes because model output is probabilistic and untrusted. `ModelGateway` validates the plan shape, `guard_plan` validates its evidence, and the tool registry supplies the real risk instead of trusting `model_risk`. Only deterministic executors can create an `ActionResult` and receipt. This protects the invariant that a tool is considered executed only when code actually ran it and produced a verifiable result. In later modules, the same boundary also guarantees that high-risk tools cannot run without an exact user approval.

口语化中文拆解：模型擅长“看懂和出主意”，代码负责“验单、查证据、定风险、真执行”。最关键的底线是：模型说“我发完了”不算，只有执行器返回 receipt 才算真的做过。

## Learner Q&A 记录

（待用户提问后记录）

---

# 框架源码深度补充 — LangChain-core + LangGraph（2026-08-11）

> 用户在模块3 PASS 后提出：希望像讲 RAG 那样，深度讲解 LangChain 和 LangGraph 这两个框架的**源码底层原理**（不是项目源码），搞清楚它们能解决什么问题、为什么会出现、彼此区别。要求事无巨细、大白话、保持耐心，秉持"AI 时代的新术语只是传统架构换了个名字"的视角。
>
> 本节是已有"ActMail 用法层"讲解的**下一层**：从框架源码本身看 Runnable 抽象、LCEL 管道、Pregel 执行引擎、Channel reducer、Checkpoint、Interrupt。

## 0. 核心论点（先记住这一句，后面都是论证）

> **AI 时代的新术语 ≈ 传统软件架构换了个名字。**
>
> - LangChain 的 `Runnable` = 一个"统一接口的函数对象"（接口抽象模式），跟 Java 的 `Function<T,R>`、Spring 的 `Function` Bean 是同一类东西。
> - LangChain 的 LCEL（`prompt | llm | parser`）= Unix 管道（`cat | grep | wc`），用 Python 的运算符重载实现。
> - LangGraph 的 `StateGraph` = 显式状态机 + 工作流引擎，跟 BPMN、Airflow、Temporal 是同一类东西。
> - LangGraph 的 `Pregel` 执行引擎 = Google 2010 年那篇分布式图计算论文的 BSP（Bulk Synchronous Parallel）模型。
> - LangGraph 的 `Channel` = MapReduce 的 reducer + CRDT（无冲突复制数据类型）。
> - LangGraph 的 `Checkpoint` = 数据库事务的 WAL（预写日志）+ 游戏存档。
> - LangGraph 的 `Interrupt/Resume` = 传统工作流引擎里的"人工任务"（BPMN 的 User Task）。

后面每一节都会用源码证明这条论点。

> 🗣️ **大白话拆穿（这段你就记住一句话）**：上面那一堆花哨的等号，全是在说"AI 框架里的新名词 = 老技术换了个皮"。直接对照：
>
> - `Runnable` = 一个"函数对象"，跟 Java 里的 `Function` 一回事
> - LCEL 的 `|` = 跟你在 Linux 命令行写 `a | b | c` 串命令是一回事
> - `StateGraph` = 一个"流程图编排工具"，跟 Activiti/Camunda 那种审批流引擎一回事
> - `Pregel` 执行引擎 = 一种"分轮执行"的引擎：大家同一轮并发跑、跑完一起对齐、再进下一轮
> - `Channel` = "多个人同时往一个变量写东西时怎么合"的规矩
> - `Checkpoint` = "存档点"，跟游戏存档一回事
> - `Interrupt/Resume` = 流程跑到一半"暂停，等人批准再继续"
>
> 后面的源码论证你不用背，记住这 7 句就够面试用。

## 1. 先搞清楚三个包：`langchain` vs `langchain-core` vs `langgraph`

这是理解整个生态的第一个关键。ActMail 环境里：

```
$ pip show langchain langgraph langchain-core
Name: langgraph      Version: 1.2.10   ✓ 装了
Name: langchain-core Version: 1.5.3    ✓ 装了
（langchain 主包没装）
```

**没装 `langchain` 主包不是疏忽，是有意的。** 三个包的关系：

| 包 | 诞生时间 | 定位 | 现状 |
|---|---|---|---|
| `langchain` | 2022 年 10 月 | 最早的"大杂烩"包：chains、agents、tools、prompts、memory 全塞一起 | 历史包袱，新项目不推荐 |
| `langchain-core` | 2023 年拆分出来 | 只放**底层抽象**：Runnable、RunnableConfig、messages、outputs、callbacks、prompts。零依赖业务逻辑 | 所有 langchain 生态的基石，ActMail 用它 |
| `langgraph` | 2024 年初 | 新一代**状态机 + Agent** 框架，用来取代 langchain 包里老的 chain/agent 写法 | ActMail 用它 |

**演化逻辑**：langchain 团队发现老的 `Chain` 类（一堆 `LLMChain`、`RetrievalQA`、`ConversationalRetrievalChain`）写法死板、难组合、难调试，于是做了两件事：

1. 把底层抽象拆出来做 `langchain-core`，定义 `Runnable` 这个统一接口，发明 LCEL（`|` 语法），让你用"管道"的方式自由组合；
2. 发现管道（DAG）表达不了循环、人在回路、持久化，又做了 `langgraph`，把 Runnable 升级成状态机。

所以 ActMail 的技术栈 = `langchain-core`（Runnable 抽象）+ `langgraph`（状态机）。`langchain` 主包是上一代的产物。

> 🗣️ **大白话拆穿**：三个包用一句话说清楚——
>
> - `langchain` = 最早做出来的"大杂烩"包，啥都塞进去，开箱即用但耦合重
> - `langchain-core` = 从 langchain 里把"统一接口标准"那块单独抽出来做地基
> - `langgraph` = 新一代方案，建在 langchain-core 上面，解决 langchain 写不了的"分叉/暂停/存档恢复"问题
>
> 一句话关系：`langchain-core` 是地基，`langchain` 和 `langgraph` 是建在上面的**两代兄弟**（不是父子）。ActMail 用地基 + 新方案，跳过了老的全家桶。

## 2. LangChain-core 的核心：Runnable 抽象

### 2.1 Runnable 是什么？= "统一接口的函数对象"（接口抽象模式）

**传统类比**：Java 的 `java.util.function.Function<T,R>`、Python 的 `Callable`、Spring Cloud Function 的 `Function`。就是一个规定了"输入→输出"契约的接口。

**源码事实**（[base.py:133](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langchain_core/runnables/base.py#L133)）：

```python
class Runnable(
    ABC,
    Generic[Input, Output],
    Serializable,
):
```

它继承了 `Generic[Input, Output]`——这就是 Java 的 `Function<Input, Output>` 的 Python 写法。`ABC` 是抽象基类（Abstract Base Class），跟 Java 的 `interface` 或 `abstract class` 一样：必须有抽象方法。

**唯一必须实现的方法**：`invoke`（[base.py:873-894](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langchain_core/runnables/base.py#L873)）。

**关键魔法**：子类只要实现 `invoke`，就**自动免费获得**这套接口（都是基类的默认实现）：

| 方法 | 默认实现 | 传统类比 |
|---|---|---|
| `ainvoke` | 把同步 `invoke` 丢到线程池跑（`run_in_executor`） | `CompletableFuture.supplyAsync()` |
| `batch` | 用 `ThreadPoolExecutor.map` 并行调 `invoke` | Java `parallelStream` |
| `abatch` | 用 `asyncio.gather` 并行调 `ainvoke` | `CompletableFuture.allOf()` |
| `stream` | 只 `yield` 一次 `invoke` 的结果（降级版） | 没有，等于同步 |
| `astream` | 同上（异步版） | — |
| `transform` | 把输入迭代器缓冲成单值后调 `stream` | RxJava 的 `collectList` |

源码证据（[base.py:1182-1201](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langchain_core/runnables/base.py#L1182)）：

```python
def stream(
    self,
    input: Input,
    config: RunnableConfig | None = None,
    **kwargs: Any | None,
) -> Iterator[Output]:
    """Default implementation of `stream`, which calls `invoke`."""
    yield self.invoke(input, config, **kwargs)
```

**这就是"接口抽象模式"的威力**：你只写一个"怎么处理单条输入"，框架自动给你加同步/异步/批量/流式四种调用方式。这正是 Spring Cloud Function、Java 的 Function 接口在干的事。

**反直觉点**：`RunnableLambda`（[base.py:5310-5318](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langchain_core/runnables/base.py#L5310)）如果你只传一个异步函数，同步 `invoke` 会直接抛 `TypeError`，**不会**自动帮你跑线程池——只有 `ainvoke` 会 fallback，`invoke` 不会反向 fallback。这是设计取舍：避免隐藏的性能陷阱。

> 🗣️ **大白话拆穿**：这一节就讲一件事——`Runnable` 是个**"统一函数接口"**，规定所有想当"零件"的代码都必须实现一个叫 `invoke()` 的方法。
>
> 三个要点：
>
> 1. **它就是个函数对象**：你给它输入，它给你输出。跟 Java 的 `Function<T,R>`、Python 的 `Callable` 一个意思，只是换了个名字。
> 2. **你只写一份代码，自动获得四种调用方式**：你只要实现 `invoke`（同步调用），框架免费送你 `ainvoke`（异步）、`batch`（批量）、`stream`（流式）。代价是子类继承时多继承一个抽象基类。
> 3. **反直觉点（不常用，面试可以不提）**：如果你把一个异步函数传给 `RunnableLambda`，**只能用 `ainvoke` 调，不能用 `invoke`**——框架不会自动帮你把异步转同步。这是为了避免你无意中跑出线程池开销。
>
> 一句话总结：`Runnable` = 统一函数接口 + 自动给你加上异步/批量/流式的外壳。

### 2.2 LCEL 的 `|` 运算符 = Unix 管道（运算符重载）

**传统类比**：Unix 管道 `cat file.txt | grep "error" | wc -l`。每个命令是一个程序，`|` 把上一个的输出接到下一个的输入。

**源码事实**：`|` 是 Python 的运算符重载。Python 解析 `a | b` 时会调 `a.__or__(b)`。

[base.py:648-667](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langchain_core/runnables/base.py#L648)：

```python
def __or__(
    self,
    other: Runnable[Output, Other] | Callable[...] | Mapping[...],
) -> RunnableSerializable[Input, Any]:
    return RunnableSequence(self, coerce_to_runnable(other))
```

**就这一行**。`prompt | llm | parser` 在 Python 解析阶段就被翻译成：

```
((prompt | llm) | parser)
= RunnableSequence(RunnableSequence(prompt, llm), parser)
```

**优化**：相邻的 `RunnableSequence` 会被扁平化合并（[base.py:3350-3366](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langchain_core/runnables/base.py#L3350)），避免嵌套：

```python
if isinstance(other, RunnableSequence):
    return RunnableSequence(
        self.first, *self.middle, self.last,
        other.first, *other.middle, other.last,
        name=self.name or other.name,
    )
```

**执行**：`RunnableSequence.invoke` 就是循环（[base.py:3434-3451](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langchain_core/runnables/base.py#L3434)）：

```python
for i, step in enumerate(self.steps):
    config = patch_config(config, callbacks=run_manager.get_child(f"seq:step:{i+1}"))
    with set_config_context(config) as context:
        if i == 0:
            input_ = context.run(step.invoke, input_, config, **kwargs)
        else:
            input_ = context.run(step.invoke, input_, config)
```

**翻译成大白话**：`prompt | llm | parser` 这个表达式构造出来的对象，调它的 `.invoke({"question": "什么是 RAG?"})` 时，内部就是：

```python
output1 = prompt.invoke({"question": "什么是 RAG?"})
output2 = llm.invoke(output1)
output3 = parser.invoke(output2)
return output3
```

跟你自己手写 for 循环没区别。LCEL 的价值是**声明式**：你只声明"先 prompt 再 llm 再 parse"，不写循环、不写 async/await、不写线程池——这些由基类的默认实现接管。

> 🗣️ **大白话拆穿**：这一节就讲一件事——`|` 这个符号就是"把前一个的输出喂给后一个"，跟你在 Linux 命令行写 `cat | grep | wc` 是一回事。
>
> 三个要点：
>
> 1. **`|` 是 Python 的运算符重载**：你写 `a | b`，Python 实际上调用 `a.__or__(b)`。langchain 在 `__or__` 里返回一个 `RunnableSequence` 对象，把 a 和 b 包进去。
> 2. **执行时就是个 for 循环**：`RunnableSequence.invoke` 内部就是 for 循环，把上一步输出当下一步输入。跟你手写循环没区别。
> 3. **价值是"声明式"**：你只声明"先 prompt 再 llm 再 parse"，不用自己写循环、不用自己写 async/await、不用自己写线程池——这些由基类默认实现接管。
>
> 一句话总结：LCEL 的 `|` = Python 运算符重载 + 内部 for 循环串行调用。

### 2.3 流式 / 批处理 / 异步 / 重试 / fallback：一套接口搞定（装饰器模式）

这是 Runnable 抽象最值钱的地方。传统代码里你要给一个函数加"重试"、"失败兜底"、"限流"、"打点"，得写一堆 try/except/装饰器/中间件。Runnable 把这些全做成可组合的"装饰 Runnable"。

**装饰器模式的源码实现**：[base.py:5839](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langchain_core/runnables/base.py#L5839) `RunnableBinding`。它的 `invoke` 是这样（[base.py:5996-6006](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langchain_core/runnables/base.py#L5996)）：

```python
def invoke(self, input, config=None, **kwargs):
    return self.bound.invoke(
        input,
        self._merge_configs(config),
        **{**self.kwargs, **kwargs},
    )
```

**这就是教科书式的装饰器模式**（Decorator Pattern）：`RunnableBinding` 包着另一个 Runnable，调它时先合并 config、再调被包的那个。`bind()`、`with_config()`、`with_retry()`、`with_fallbacks()` 全返回 `RunnableBinding` 的子类。

| 装饰方法 | 返回类型 | 干什么 | 传统类比 |
|---|---|---|---|
| `with_config(config)` | `RunnableBinding` | 给后续调用绑死一组 config | 函数柯里化 |
| `bind(stop=["\n"])` | `RunnableBinding` | 给 LLM 绑死参数 | functools.partial |
| `with_retry(stop_after_attempt=3)` | `RunnableRetry` | 用 `tenacity` 重试 | Spring Retry |
| `with_fallbacks([llm2, llm3])` | `RunnableWithFallbacks` | 主失败试备 | Hystrix 熔断/降级 |
| `with_listeners(on_start=..., on_end=...)` | `RunnableBinding` | 注入回调 | 拦截器/中间件 |

**fallback 源码**（[fallbacks.py:186-207](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langchain_core/runnables/fallbacks.py#L186)）就是顺序 try/except：

```python
for runnable in self.runnables:
    try:
        output = runnable.invoke(input, config, **kwargs)
    except self.exceptions_to_handle as e:
        last_error = e
        continue
    else:
        return output
```

> 🗣️ **大白话拆穿**：这一节讲的是——Runnable 还能"加外壳"，给零件加各种花活功能。
>
> 三个要点：
>
> 1. **"装饰器模式"听起来唬人，其实就是一个"套娃"模式**：外面再套一个 Runnable，套的那层在调用时加点料（比如重试、失败兜底、绑死参数）。
> 2. **常见的外壳**：
>    - `with_retry()` = 失败自动重试（类似 Spring 的 `@Retryable`）
>    - `with_fallbacks()` = 主的失败了试备的（类似熔断器 Hystrix）
>    - `bind()` = 给 Runnable 绑死一组参数（类似 `functools.partial`）
>    - `with_config()` = 绑死一组配置（类似函数柯里化）
> 3. **fallback 内部就是顺序 try/except**：一个个试，谁成功用谁的结果。这就是它源码的全部。
>
> 一句话总结：装饰器模式 = "套娃"模式，给 Runnable 套一层外壳加点料，内部就是 try/except + 配置合并。

### 2.4 RunnablePassthrough / assign / Parallel：并行分支

**`RunnablePassthrough`**（[passthrough.py:225-233](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langchain_core/runnables/passthrough.py#L225)）：传统类比是 `lambda x: x`（恒等函数）。`invoke` 收到什么就返回什么。它存在的意义是"在管道里占位"——有些步骤需要把原始输入透出去给下游用。

**`RunnablePassthrough.assign(context=retriever)`**（[passthrough.py:205-223](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langchain_core/runnables/passthrough.py#L205)）：传统类比是"dict 合并 + 并行计算"。它做两件事：

1. 在原 dict 上并行跑所有 assign 进来的 Runnable（每个都拿到完整原 dict）；
2. 把结果合并进原 dict。

源码（[passthrough.py:484-502](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langchain_core/runnables/passthrough.py#L484)）：

```python
def _invoke(self, value, run_manager, config, **kwargs):
    return {
        **value,   # 保留原 dict
        **self.mapper.invoke(value, patch_config(config, ...), **kwargs),  # 加新字段
    }
```

**`RunnableParallel`**（[base.py:4164-4177](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langchain_core/runnables/base.py#L4164)）：传统类比是 Java 的 `ForkJoinPool`、Go 的 `errgroup.Wait`。一个输入同时分发给多个子 Runnable，等全部完成，组装成 dict 返回。

```python
with get_executor_for_config(config) as executor:
    futures = [
        executor.submit(_invoke_step, step, input, config, key)
        for key, step in steps.items()
    ]
    output = {key: future.result() for key, future in zip(steps, futures)}
```

**经典 RAG chain 数据流**：`RunnablePassthrough.assign(context=retriever) | prompt | llm | parser`

输入 `{"question": "什么是 RAG?"}`，每一步的输入输出：

| 步骤 | 输入 | 输出 |
|---|---|---|
| `assign(context=retriever)` | `{"question": "什么是 RAG?"}` | `{"question": "什么是 RAG?", "context": ["片段A", "片段B"]}` |
| `prompt` | 上一步 dict | `ChatPromptValue(messages=[...])` |
| `llm` | `ChatPromptValue` | `AIMessage(content="RAG 是...")` |
| `parser` | `AIMessage` | `"RAG 是..."`（str） |

`assign` 这一步让 `retriever` 和原始 `question` **同时**出现在下游 prompt 看到的 dict 里——这就是 RAG chain 的关键模式。

> 🗣️ **大白话拆穿**：这一节讲的是——三个"特殊零件"，专门用在拼装时干杂活。
>
> 三个零件：
>
> 1. **`RunnablePassthrough` = 啥都不做的占位符**：给它啥它原样返回啥。用法跟 Python 的 `lambda x: x` 一样。
> 2. **`RunnablePassthrough.assign(context=retriever)` = 在原 dict 上加字段**：输入 `{"question": "xxx"}`，输出 `{"question": "xxx", "context": [...]}`。它是 RAG chain 的关键——让原始问题和检索结果同时出现在下游 prompt 看到的字典里。
> 3. **`RunnableParallel` = 一份输入并发分发**：一份输入同时喂给多个子 Runnable，等全部跑完，组装成 dict 返回。
>
> 一句话总结：这三个就是"拼装时的辅助零件"——占位、加字段、并行分发。

### 2.5 RunnableBranch / RouterRunnable：条件分支

**`RunnableBranch`**（[branch.py:208-236](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langchain_core/runnables/branch.py#L208)）：传统类比是 `if/elif/else`。它存一组 `(condition, runnable)` 对，invoke 时**顺序遍历**，第一个 condition 返回 True 的就调它的 runnable，全不命中调 default。

```python
for condition, runnable in self.branches:
    if condition.invoke(input):
        return runnable.invoke(input)
return self.default.invoke(input)
```

**`RouterRunnable`**（[router.py:106-116](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langchain_core/runnables/router.py#L106)）：传统类比是 `switch/case` 或**字典查表**。输入必须是 `{key: "xxx", input: ...}`，直接 `runnables[key].invoke(input)`，O(1) 查找，不跑条件函数。

```python
def invoke(self, input, config=None, **kwargs):
    key = input["key"]
    runnable = self.runnables[key]
    return runnable.invoke(input["input"], config)
```

**区别一句话**：`RunnableBranch` 是顺序 if/elif（要跑条件函数），`RouterRunnable` 是字典查表（O(1)）。

> 🗣️ **大白话拆穿**：这一节讲的是——Runnable 里也能做"if-else 分支"，有两种写法。
>
> 两个零件：
>
> 1. **`RunnableBranch` = 顺序 if/elif/else**：存一组 `(条件, 零件)` 对，挨个跑条件函数，第一个返回 True 的就调它的零件。相当于 Python 的：
>    ```python
>    if cond1: return runnable1.invoke(x)
>    elif cond2: return runnable2.invoke(x)
>    else: return default.invoke(x)
>    ```
> 2. **`RouterRunnable` = 字典查表**：输入是 `{"key": "xxx", "input": ...}`，直接 `runnables[key].invoke(input)`。相当于 switch/case，或者字典查表，O(1)。
>
> 一句话总结：`RunnableBranch` = 顺序 if/elif；`RouterRunnable` = 字典查表（更快）。

## 3. Runnable 抽象的三个根本局限（这是 LangGraph 出现的原因）

这是整个讲解的转折点。Runnable 这套抽象看起来很美——声明式、流式、批、异步、重试、fallback 一套接口全搞定。但它有**三个根本性局限**，正是这三个局限逼出了 LangGraph：

### 3.1 局限一：不能循环（DAG 无回边）

`__or__` 只能把 Runnable 拼成线性或并行序列，**拼不出回边**。`prompt | llm | parser` 永远是从前往后走，不能"如果 parser 失败，回到 llm 再试一次"。

源码证据：[config.py:171](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langchain_core/runnables/config.py#L171) 的 `recursion_limit`（默认 25）配合 `RunnableLambda._invoke` 里的递减检查——当 RunnableLambda 返回一个 Runnable 时会递归 invoke，但这是受保护的递归，不是图循环。要循环只能在外部 Python 代码里 `while` 反复调 invoke，Runnable 抽象本身表达不了"回到节点 A"。

### 3.2 局限二：不能"等用户批准再继续"（invoke 是阻塞的）

`invoke` 是同步阻塞到返回的调用，**没有 suspend 语义**。你没法写"执行到第 3 步时暂停，等用户点批准后把结果喂回来继续"。

`with_listeners` 只能在 `on_start`/`on_end`/`on_error` 注入回调（[base.py:1898-1968](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langchain_core/runnables/base.py#L1898)），没法在中间暂停。

### 3.3 局限三：不能持久化中间状态（崩溃不能恢复）

`RunnableConfig` 是 call-scoped 的（[config.py:57](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langchain_core/runnables/config.py#L57)），Runnable 实例本身不存执行历史。每次 invoke 都是 fresh 的——如果 `prompt | llm | parser` 跑到 llm 完成后进程崩了，重启后没法从"llm 已完成、parser 未开始"恢复。

**这三个局限对应的三类需求**正是 Agent 系统的核心：

- 循环：Agent 反复调用工具直到完成；
- 人审：高风险动作执行前要人批准（ActMail 的 mail.send、calendar.create_event）；
- 持久化：长流程崩溃后能恢复（ActMail 的 approval 刷新页面后继续）。

**所以 LangGraph 出现了**——它把 Runnable 的"DAG 管道"升级成"显式状态机 + 持久化 + 人在回路"。

> 🗣️ **大白话拆穿**：这就是为啥要有 langgraph——Runnable 拼出来的链本质是"一条直线跑到底"，它搞不定三件事：
>
> 1. **没法回头跑**：`a | b | c` 只能从前往后，没法说"如果 c 失败，回到 b 再试一次"。Agent 要反复调工具直到完成，Runnable 表达不了。
> 2. **没法中间停下来等人**：Runnable 的 `invoke` 是同步阻塞调用，一启动就跑到返回，没法说"执行到第 3 步暂停，等用户点批准再继续"。ActMail 模块 5 要发邮件前等人审批，Runnable 做不到。
> 3. **跑一半崩了没法接着跑**：Runnable 不存执行历史，每次 invoke 都是"全新一跑"。崩了重启只能从头来。ActMail 想要刷新页面后接着审批，做不到。
>
> 这三件事就是 langgraph 出来解决的。**langgraph = Runnable + 这三个补丁**。

## 4. LangGraph 的核心：状态机 + 持久化 + 人在回路

### 4.1 StateGraph = 状态机构建器（DAG 构造）

**传统类比**：BPMN 工作流引擎（Activiti、Camunda）、Airflow DAG、Temporal Workflow。你声明节点和边，引擎负责调度执行。

**源码事实**：[state.py:200-209](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/graph/state.py#L200) 类属性——StateGraph 内部维护 5 个核心数据结构：

```python
edges: set[tuple[str, str]]                    # 普通边的集合
nodes: dict[str, StateNodeSpec]                # 节点名 -> 节点配置
branches: defaultdict[str, dict[str, BranchSpec]]  # 条件边
channels: dict[str, BaseChannel]               # 状态字段的 channel 映射
managed: dict[str, ManagedValueSpec]           # 框架内部管理的值
schemas: dict[type, dict[str, ...]]            # schema -> channel 的映射缓存
```

**关键点**：StateGraph 只是个**构建器**（builder），它本身不执行。它只负责收集你声明的节点和边，等 `compile()` 时翻译成执行引擎。

三个核心方法：

**`add_node(name, action)`**（[state.py:873-907](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/graph/state.py#L873)）：把 action（普通函数、Runnable、lambda 都行）用 `coerce_to_runnable` 统一包成 Runnable，存进 `self.nodes[name]`。包成 Runnable 的好处是节点也自动获得 sync/async/batch 接口。

```python
self.nodes[node] = StateNodeSpec(
    coerce_to_runnable(action, name=node, trace=False),
    metadata,
    input_schema=input_schema,
    retry_policy=retry_policy,
    ...
)
```

**`add_edge(start, end)`**（[state.py:938-967](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/graph/state.py#L938)）：往 `self.edges` 加二元组 `(start, end)`。如果是"多对一"（fan-in，多个 start 等一个 end），会进 `waiting_edges`，compile 时翻译成 `NamedBarrierValue` 通道（屏障，所有 start 都到了才触发 end）。

**`add_conditional_edges(source, router, path_map)`**（[state.py:1005-1017](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/graph/state.py#L1005)）：

- `router` 是个函数，接受 state 返回一个 hashable（字符串或数字）；
- `path_map` 是 `{返回值: 目标节点名}` 的字典，或者 `[节点名]` 列表（直接当节点名用）。

router 也被 `coerce_to_runnable` 包成 Runnable。存进 `self.branches[source]`。

ActMail 的例子（[graph.py:80-84](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/app/workflow/graph.py#L80)）：

```python
g.add_conditional_edges(
    "guard_plan",
    _route_after_guard,  # router: state -> "finalize" | "execute_safe"
    {"finalize": "finalize", "execute_safe": "execute_safe"},
)
```

> 🗣️ **大白话拆穿**：这一节讲的是——StateGraph 就是个"流程图草稿本"，你往里写节点和边，它替你记着，但**它自己不会跑**。
>
> 三个核心动作：
>
> 1. **`add_node("名字", 函数)` = 在流程图上加一个工位**：函数会被自动包成 Runnable（这样它也自动有同步/异步/批量接口）。
> 2. **`add_edge("A", "B")` = 画一根从 A 到 B 的箭头**：表示执行完 A 就走 B。
> 3. **`add_conditional_edges("A", 路由函数, 路径表)` = 画一根"分叉箭头"**：路由函数看 state 返回字符串，根据字符串决定走哪个节点。
>
> ActMail 的例子：`guard_plan` 节点执行完，调 `_route_after_guard(state)` 返回 "finalize" 或 "execute_safe"，分别走不同节点。
>
> 一句话总结：StateGraph = 流程图草稿本，只记不跑；`add_node/add_edge/add_conditional_edges` 就是"加工位、画箭头、画分叉箭头"。

### 4.2 `compile()` 把 StateGraph 翻译成 Pregel（关键！）

**传统类比**：编译器把高级语言翻译成字节码。你写的是 Python 风格的 `add_node/add_edge`，compile 把它翻译成 Pregel 引擎能跑的内部结构。

**源码事实**：[state.py:1333-1388](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/graph/state.py#L1333)：

```python
compiled = CompiledStateGraph(
    builder=self,
    channels={
        **self.channels,
        **self.managed,
        START: EphemeralValue(self.input_schema),   # 虚拟 START 节点也是个 channel
    },
    input_channels=START,
    checkpointer=checkpointer,
    interrupt_before_nodes=interrupt_before,
    interrupt_after_nodes=interrupt_after,
    ...
)
# 逐个翻译
compiled.attach_node(START, None)
for key, node in self.nodes.items():
    compiled.attach_node(key, node)
for start, end in self.edges:
    compiled.attach_edge(start, end)
for starts, end in self.waiting_edges:
    compiled.attach_edge(starts, end)
for start, branches in self.branches.items():
    for name, branch in branches.items():
        compiled.attach_branch(start, name, branch)
return compiled.validate()
```

**`CompiledStateGraph` 继承自 `Pregel`**（[state.py:1391-1394](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/graph/state.py#L1391)）：

```python
class CompiledStateGraph(
    Pregel[StateT, ContextT, InputT, OutputT],
    Generic[StateT, ContextT, InputT, OutputT],
):
```

**所以 `g.compile()` 返回的对象本质上是一个 Pregel 实例**。这解释了 [constants.py:28-31](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/constants.py#L28) 里 `START="__start__"`、`END="__end__"` 的注释为什么是 "virtual node in graph-style Pregel"——它们是 Pregel 执行模型里的虚拟节点。

**翻译的关键魔法**：节点和边**不直接互相调用**，全部通过"通道"传递信号。

- **节点 → PregelNode**（[state.py:1518-1533](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/graph/state.py#L1518)）：每个节点变成一个 `PregelNode` 对象，它有两个关键属性：
  - `triggers`：监听哪些 channel（收到信号就执行）；
  - `writers`：执行完往哪些 channel 写信号。

```python
branch_channel = _CHANNEL_BRANCH_TO.format(key)  # "branch:to:{节点名}"
self.channels[branch_channel] = EphemeralValue(Any)
self.nodes[key] = PregelNode(
    triggers=[branch_channel],
    writers=[ChannelWrite(write_entries)],
    bound=node.runnable,   # 用户传的函数包在这
    ...
)
```

- **边 → 通道写入**（[state.py:1537-1561](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/graph/state.py#L1537)）：边 `a -> b` 不直接连节点，而是给节点 a 增加一个 writer，往 `branch:to:b` 通道写个 None（信号）；节点 b 的 `triggers` 就是 `branch:to:b`。

```python
def attach_edge(self, starts, end):
    if isinstance(starts, str):
        if end != END:
            self.nodes[starts].writers.append(
                ChannelWrite((ChannelWriteEntry(f"branch:to:{end}", None),))
            )
```

**这是 Pregel 模型的核心设计**：节点之间不直接调用，全部通过通道传递触发信号。这跟传统的"函数 A 调函数 B"完全不同——它更像"消息总线"或"事件驱动"。

> 🗣️ **大白话拆穿**：这一节讲的是——`compile()` 就是个"翻译器"，把你写的草稿本翻译成引擎能跑的内部结构。
>
> 关键点是"通道"这个概念，听起来唬人，其实就是个**"信号桶"**：
>
> 1. **每个节点变成一个 `PregelNode`**：它有两个关键属性——`triggers`（我盯着哪些信号桶，有动静就执行）和 `writers`（执行完往哪些信号桶里丢个信号）。
> 2. **每条边变成"丢信号"**：边 A→B 不是"A 直接调 B"，而是给节点 A 加一个动作"执行完往 `branch:to:B` 桶里丢个信号"。节点 B 的 `triggers` 就是盯 `branch:to:B` 桶，看到有信号就执行。
> 3. **节点之间不直接调用，全部通过"信号桶"传递**：这跟传统的"函数 A 调函数 B"完全不同——更像"消息总线"或"事件驱动"。
>
> 为啥要这么搞？因为这样节点之间解耦，引擎可以并发跑多个节点，只要看信号桶有没有动静就行。
>
> 一句话总结：`compile()` = 把草稿本翻译成引擎能跑的内部结构；核心机制是"信号桶"——节点执行完往桶里丢信号，其他节点盯桶，有动静就执行。

### 4.3 Pregel 执行引擎 = BSP 模型（Google 2010 论文）

**传统类比**：BSP（Bulk Synchronous Parallel，1990 年 Leslie Valiant 提出）= "超级步循环"。Google 2010 年发了篇 Pregel 论文把这个模型用在分布式图计算上（算 PageRank）。LangGraph 借用了这个模型做状态机执行。

**BSP 模型的核心**：

```
while 还有计算要做:
    并发执行所有待跑节点（superstep N）
    等所有节点完成（同步屏障 barrier）
    把所有节点的写入应用到状态（apply writes）
    进入下一轮（superstep N+1）
```

**关键约束**：superstep N 的写入只在 superstep N+1 可见。整个 superstep 内 channel 是不可变的，写入只在 superstep 之间应用。

**源码事实**：[main.py:2959-2988](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/pregel/main.py#L2959)——主循环，注释把模型说得很清楚：

```python
# Similarly to Bulk Synchronous Parallel / Pregel model
# computation proceeds in steps, while there are channel updates.
# Channel updates from step N are only visible in step N+1
# channels are guaranteed to be immutable for the duration of the step,
# with channel updates applied only at the transition between steps.
while loop.tick():
    for _ in runner.tick([t for t in loop.tasks.values() if not t.writes], ...):
        yield from _output(...)
    loop.after_tick()
```

**`loop.tick()`**（[_loop.py:599-681](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/pregel/_loop.py#L599)）：准备这一轮要跑的任务。

```python
def tick(self) -> bool:
    if self.step > self.stop:          # 超步数耗尽
        self.status = "out_of_steps"
        return False
    self.tasks = prepare_next_tasks(...)   # 选出待跑节点
    if not self.tasks:                  # 没任务了 = 完成
        self.status = "done"
        return False
    if self.interrupt_before and should_interrupt(...):
        self.status = "interrupt_before"
        raise GraphInterrupt()
    return True
```

**`prepare_next_tasks`**（[_algo.py:391-512](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/pregel/_algo.py#L391)）：决定哪些节点该执行。**核心机制是 channel 版本号比较**——每个节点记录"我上次看到的各 channel 版本号"，如果某 channel 当前版本 > 节点 seen 的版本，节点就被触发。

[_algo.py:1260-1277](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/pregel/_algo.py#L1260)：

```python
def _triggers(channels, versions, seen, null_version, proc) -> bool:
    for chan in proc.triggers:
        if channels[chan].is_available() and versions.get(chan, null_version) > seen.get(chan, null_version):
            return True
    return False
```

**翻译成大白话**：每个节点记着"我上次看到的各通道版本号"。如果某通道被更新过（版本号变大），且这个节点监听这个通道，节点就被触发执行。这跟前端框架的"依赖追踪"（Vue 的 reactive、React 的 useMemo 依赖数组）是同一种思想。

**`after_tick`**（[_loop.py:683-726](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/pregel/_loop.py#L683)）：收集所有 task 的 writes，调 `apply_writes` 写回 channels，存 checkpoint。

```python
def after_tick(self):
    self.updated_channels = apply_writes(
        self.checkpoint,
        self.channels,
        self.tasks.values(),
        self.checkpointer_get_next_version,
        self.trigger_to_nodes,
    )
    self._put_checkpoint({"source": "loop"})   # 每个 superstep 存一次 checkpoint
```

**终止条件**：

1. `prepare_next_tasks` 返回空 = 没节点要跑 = `status="done"`（正常结束）；
2. `step > stop` = 超步数耗尽 = `status="out_of_steps"` → 抛 `GraphRecursionError`（[main.py:3002-3011](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/pregel/main.py#L3002)）。

**反直觉点**：`recursion_limit`（默认 25）实际上是**superstep 数上限**，不是递归深度！[_loop.py:1701](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/pregel/_loop.py#L1701) `stop = self.step + recursion_limit + 1`。命名叫 recursion 是历史包袱，本质是"最多跑多少轮"。

> 🗣️ **大白话拆穿**：这一节讲的是——Pregel 引擎用"分轮执行"的方式跑流程图。
>
> **核心套路就一句话**：每一轮"所有该跑的节点一起并发跑、跑完一起对齐、再把结果写回状态、进下一轮"。
>
> 几个要点：
>
> 1. **"超级步"听起来唬人，就是"一轮"**：每轮跑一波节点，跑完进下一轮。
> 2. **节点怎么知道该不该跑？** 每个节点记着"我上次看到的各信号桶版本号"，如果某信号桶被更新过（版本号变大），节点就被触发。跟前端框架的"依赖追踪"是一个意思（Vue 的 reactive、React 的 `useMemo` 依赖数组）。
> 3. **每轮跑完存一次存档**：这就是为啥崩了能从断点恢复——每轮结束都存档了。
> 4. **`recursion_limit` 名字唬人，其实就是"最多跑多少轮"**：默认 25。叫 recursion 是历史包袱，本质是轮数限制，不是递归深度。
>
> 一句话总结：Pregel 引擎 = "分轮执行"：每轮并发跑该跑的节点 → 对齐 → 写回状态 → 存档 → 进下一轮。

### 4.4 Channel = reducer 模式（状态合并抽象）

**传统类比**：MapReduce 的 reducer、CRDT（Conflict-free Replicated Data Type，无冲突复制数据类型）、Git 的 merge 函数。解决的核心问题是：**多个节点并发写同一个字段，怎么合并？**

**源码事实**：[base.py:19-121](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/channels/base.py#L19) `BaseChannel` 抽象类，规定 5 个核心方法：

```python
class BaseChannel(Generic[Value, Update, Checkpoint], ABC):
    @abstractmethod
    def get(self) -> Value: ...
    @abstractmethod
    def update(self, values: Sequence[Update]) -> bool: ...
    def consume(self) -> bool: ...
    def finish(self) -> bool: ...
```

**三种核心 channel**：

| Channel | 传统类比 | 合并语义 | 场景 |
|---|---|---|---|
| `LastValue` | 普通变量赋值 | 后写覆盖前写，**每步只能一个写**，多了报错 | 单写字段（如当前步骤结果） |
| `BinaryOperatorAggregate` | MapReduce reducer | 用 reducer 函数 `fold` 合并所有写 | list 累积、dict 合并、计数器 |
| `Topic` | PubSub 消息总线 | 累积所有值，可清空 | 消息累积、Send 任务通道 |

**LastValue 源码**（[last_value.py:56-67](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/channels/last_value.py#L56)）：

```python
def update(self, values):
    if len(values) == 0:
        return False
    if len(values) != 1:
        raise InvalidUpdateError("Can receive only one value per step. Use an Annotated key to handle multiple values.")
    self.value = values[-1]
    return True
```

**Binop 源码**（[binop.py:123-144](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/channels/binop.py#L123)）：

```python
def update(self, values):
    if self.value is MISSING:
        self.value = values[0]
        values = values[1:]
    for value in values:
        self.value = self.operator(self.value, value)   # 用 reducer 合并
    return True
```

**TypedDict → Channel 的自动翻译**（[state.py:1836-1859](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/graph/state.py#L1836)）：

- `Annotated[list, add_messages]` → `BinaryOperatorAggregate(list, add_messages)`（用 reducer 合并）
- `Annotated[T, SomeChannelInstance()]` → 那个 channel 实例
- 裸类型 `str` → `LastValue`（默认覆盖）

**`add_messages`** 就是 Binop + 一个合并函数（[message.py:60-66](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/graph/message.py#L60)）：按 message ID 合并两个消息列表，相同 ID 的用新的覆盖旧的。

**为什么不直接用 dict？** 源码揭示 5 个原因：

1. **并发写仲裁**：一个 superstep 里多个节点可能同时写同一字段，dict 没法表达"覆盖 vs 合并 vs 累积"，channel 的 `update` 负责各自语义；
2. **版本号触发**：channel 有 `channel_versions`，节点通过 `versions_seen` 比较版本决定是否被触发；
3. **可序列化**：channel 提供 `checkpoint()/from_checkpoint()`，让 checkpoint 能保存恢复；
4. **生命周期信号**：`consume()`（订阅者消费后清空）、`finish()`（图结束时通知）支持 ephemeral 信号通道；
5. **异构语义**：state 里既有用户数据字段（Binop/LastValue），又有内部信号通道（`branch:to:X` 用 EphemeralValue、`join:...` 用 NamedBarrierValue、`TASKS` 用 Topic），统一抽象让 Pregel loop 不用区分对待。

> 🗣️ **大白话拆穿**：这一节讲的是——"通道"（Channel）就是"多人同时往一个变量写东西时怎么合"的规矩。
>
> **核心问题**：一轮里可能多个节点同时写同一个字段（比如多个节点都往 messages 列表里加消息），直接 dict 没法表达"覆盖 vs 合并 vs 累积"。Channel 就是来解决这个的。
>
> 三种合并规矩：
>
> 1. **`LastValue` = 后写覆盖前写**：每轮只能一个写，多了报错。适合"当前步骤结果"这种单写字段。
> 2. **`BinaryOperatorAggregate` = 用一个函数把所有写合并**：比如列表用 `+` 拼起来，计数器用 `+` 累加。这就是 MapReduce 的 reducer 思路。
> 3. **`Topic` = 累积所有值，可清空**：适合消息累积场景。
>
> 在你写 state 的 TypedDict 时，langgraph 自动帮你翻译：
> - 裸类型 `str` → `LastValue`（默认覆盖）
> - `Annotated[list, add_messages]` → `Binop`（用 `add_messages` 函数合并）
>
> 为啥不直接用 dict？源码揭示了 5 个原因（并发仲裁 / 版本号触发 / 可序列化 / 生命周期信号 / 异构语义），核心就是：**channel 不只是存数据，还要管"谁触发谁"、"崩了怎么恢复"、"内部信号怎么传"这些事**，dict 干不了这些。
>
> 一句话总结：Channel = "多写合并规矩" + "版本号触发" + "可序列化" + "生命周期信号"——是 state 的升级版字段。

### 4.5 Checkpoint = 状态快照（持久化）

**传统类比**：数据库事务的 WAL（Write-Ahead Log，预写日志）、游戏的"存档点"、Git 的 commit。

**源码事实**：[checkpoint/base/__init__.py:92-123](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py#L92) `Checkpoint` TypedDict：

```python
class Checkpoint(TypedDict):
    v: int                                    # 版本号
    id: str                                   # checkpoint ID（时间戳排序）
    ts: str                                   # 时间戳
    channel_values: dict[str, Any]           # 每个 channel 的当前值（序列化）
    channel_versions: ChannelVersions         # {channel_name: 版本号}
    versions_seen: dict[str, ChannelVersions] # {node_id: {channel: 该节点见过的版本}}
    updated_channels: list[str] | None        # 这次更新了哪些 channel
```

**`thread_id` 是什么？** [base/__init__.py:182-200](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py#L182) 文档明说：

> The `thread_id` is the primary key used to store and retrieve checkpoints. Without it, the checkpointer cannot save state, resume from interrupts, or enable time-travel debugging.

**翻译**：`thread_id` 是 checkpointer 的主键，相当于"会话 ID"或"对话 ID"。同一个 thread_id 多次 invoke 会自动续上之前的状态——这就是"持久会话"的实现。

**续接源码**（[_loop.py:1651-1663](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/pregel/_loop.py#L1651)）：

```python
saved = self.checkpointer.get_tuple(self.checkpoint_config)  # 拿最新 checkpoint
if saved is None:
    saved = CheckpointTuple(..., empty_checkpoint(), {"step": -2}, None, [])  # 首次
```

[_loop.py:1700-1701](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/pregel/_loop.py#L1700)：

```python
self.step = self.checkpoint_metadata["step"] + 1   # 从上次的 step+1 继续
self.stop = self.step + self.config["recursion_limit"] + 1
```

**三种实现对比**：

| Checkpointer | 存储 | 适用场景 | 源码位置 |
|---|---|---|---|
| `MemorySaver` | 进程内存（`defaultdict`） | 测试、调试，进程重启丢失 | [checkpoint/memory/__init__.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/checkpoint/memory/__init__.py) |
| `SqliteSaver` | sqlite 文件 | 小项目、demo | [checkpoint/sqlite/__init__.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/checkpoint/sqlite/__init__.py) |
| `PostgresSaver` | Postgres | 生产（源码注释明说） | 需另装 `langgraph-checkpoint-postgres` |

源码注释（[memory/__init__.py:38-42](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/checkpoint/memory/__init__.py#L38)）：

> Only use `InMemorySaver` for debugging or testing purposes. For production use cases we recommend installing langgraph-checkpoint-postgres and using `PostgresSaver` / `AsyncPostgresSaver`.

**ActMail 现在用的是 `MemorySaver`**（[graph.py:90](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/app/workflow/graph.py#L90)），模块 5 要换成 sqlite/postgres 才能跨进程恢复。

**checkpoint 存的时机**：不是图执行完才存，而是**每个 superstep 之间都存**：

1. input 阶段存一次（`source="input"`，[_loop.py:1032-1033](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/pregel/_loop.py#L1032)）；
2. 每个 superstep 结束存一次（`source="loop"`，[_loop.py:717-718](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/pregel/_loop.py#L717)）；
3. exit 时存一次（`source="loop"`，[_loop.py:1323-1334](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/pregel/_loop.py#L1323)）。

**还有 per-task write 持久化**（[_loop.py:466-494](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/pregel/_loop.py#L466)）：每个 task 完成立刻把 `(task_id, channel, value)` 写进 checkpointer 的 writes 表。这是中断恢复的关键——即使图在 superstep 中间挂掉，已完成的 task writes 不会丢，下次 resume 时只重跑未完成的 task。

> 🗣️ **大白话拆穿**：这一节讲的是——Checkpoint 就是"存档点"，跟游戏存档一个意思。
>
> 几个要点：
>
> 1. **存啥**：存当前所有 channel 的值 + 版本号 + 各节点见过的版本号。简单说就是"整个流程图的当前状态"。
> 2. **`thread_id` = 会话 ID**：同一个 `thread_id` 多次调用会自动续上之前的状态。这就是"持久会话"的实现——你刷新页面后用同一个 `thread_id` 调用，就能接着跑。
> 3. **三种存档方式**：
>    - `MemorySaver` = 存内存里（测试用，重启丢）——ActMail 现在用这个
>    - `SqliteSaver` = 存 sqlite 文件（小项目）
>    - `PostgresSaver` = 存 Postgres 数据库（生产用）
> 4. **每跑完一轮就存一次**：不是跑完整个图才存，是每个 superstep 都存。这样崩了能从上一轮接着跑。
> 5. **更细的：每个 task 完成立刻存**：即使一轮中间挂掉，已完成的 task 不会丢，下次只重跑未完成的。
>
> 一句话总结：Checkpoint = "存档点"，每轮结束都存，`thread_id` 是会话 ID，崩了能从上次存档接着跑。

### 4.6 Interrupt / Resume = 人在回路（阻塞-恢复）

**传统类比**：BPMN 工作流引擎里的"人工任务"（User Task）——流程执行到这里暂停，等人处理完再继续。ActMail 模块 5 要用这个做"高风险动作审批"。

**源码事实**：`interrupt(value)` 函数在 [types.py:901-934](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/types.py#L901)：

```python
def interrupt(value: Any) -> Any:
    conf = get_config()["configurable"]
    scratchpad = conf[CONFIG_KEY_SCRATCHPAD]
    idx = scratchpad.interrupt_counter()   # 这是节点内第几次调 interrupt
    if scratchpad.resume:                   # 有 resume 值（来自 Command(resume=...)）
        if idx < len(scratchpad.resume):
            return scratchpad.resume[idx]   # 直接返回 resume 值，不抛异常
    v = scratchpad.get_null_resume(True)
    if v is not None:
        return v
    # 没有 resume 值 → 抛 GraphInterrupt
    raise GraphInterrupt((
        Interrupt.from_ns(value=value, ns=conf[CONFIG_KEY_CHECKPOINT_NS]),
    ))
```

**核心机制（分三步）**：

**第一次调用（挂起）**：
1. 节点内调 `interrupt("需要批准的内容")`；
2. scratchpad 里没有 resume 值 → `raise GraphInterrupt(Interrupt(ns=当前节点命名空间))`；
3. 这个异常是 `GraphBubbleUp` 子类，会从节点内部一路抛到 `PregelRunner.commit`；
4. commit 把 `(INTERRUPT, [Interrupt(...)])` 写进 `checkpoint_pending_writes`（持久化，[_runner.py:584-591](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/pregel/_runner.py#L584)）：
   ```python
   if isinstance(exception, GraphInterrupt):
       writes = [(INTERRUPT, exception.args[0])]
       self.put_writes()(task.id, writes)
   ```
5. `_suppress_interrupt`（[_loop.py:1336-1375](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/pregel/_loop.py#L1336)）捕获异常，存最终 checkpoint，emit `__interrupt__` 事件，把异常**抑制**（return True）让 stream 正常结束——用户看到的是"图停在了某个节点"，不是异常报错。

**Resume（恢复）**：
1. 用户调 `graph.invoke(Command(resume=用户批准值), config={"configurable": {"thread_id": 同一个}})`；
2. `map_command` 把 `Command(resume=...)` 翻译成 writes（[_io.py:74-78](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/pregel/_io.py#L74)）：
   ```python
   if cmd.resume is not None:
       yield (NULL_TASK_ID, RESUME, cmd.resume)
   ```
3. 这些 writes 写进 pending_writes（[_loop.py:924-931](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/pregel/_loop.py#L924)）；
4. 下次 invoke 从 checkpoint 加载，`prepare_next_tasks` 重新把挂起的节点作为 PULL 任务触发——**节点函数从头重跑**；
5. 但这次 scratchpad.resume 非空（从 pending_writes 取出，[_algo.py:1289-1318](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/pregel/_algo.py#L1289)），`interrupt()` 第二次被调用时走"返回 resume 值"分支，不再 raise。

**关键反直觉点**：节点**不是从挂起点继续执行**，而是**整个节点函数从头重跑**。`interrupt()` 的文档明说："The graph resumes from the start of the node, **re-executing** all logic."

**这意味着节点函数必须幂等**——已经写过的 state 写入会被 scratchpad 重新提交，但节点内的副作用（print、外部 API 调用）会再发生一次。这是用 LangGraph 写 Agent 最重要的注意事项之一。

> 🗣️ **大白话拆穿**：这一节讲的是——Interrupt/Resume 就是"流程跑到一半暂停，等人批准再继续"。
>
> **核心套路就两步**：
>
> 1. **第一次跑（暂停）**：节点里调 `interrupt("需要批准的内容")`，框架抛异常，异常被 catch，把"这里要等人"这件事存进 `pending_writes` 并存盘。流程暂停。
> 2. **第二次跑（恢复）**：用户回复后，调 `Command(resume="同意/不同意")`。框架重新跑这个节点，但这次 `interrupt()` 不抛异常了，直接返回 resume 的值（"同意/不同意"）。节点根据这个值决定走哪条路。
>
> **关键反直觉点（非常重要）**：
>
> - 节点**不是从上次暂停的地方继续执行**，而是**整个节点函数从头重跑**一遍。
> - 这意味着你的节点函数必须**幂等**——重跑不能有副作用（比如已经发过的邮件不能再发、已经 print 过的日志会再 print）。
> - 这一点是用 LangGraph 写 Agent 最容易踩坑的地方。
>
> ActMail 模块 5 要用这个做"高风险动作审批"——执行 `mail.send` 前暂停，等用户批准再继续。
>
> 一句话总结：Interrupt = 节点里调 `interrupt()` 暂停；Resume = 用户回复后整个节点重跑，但 `interrupt()` 这次返回用户给的值。节点必须幂等。

## 5. LangChain-core vs LangGraph：源码对比总结

| 维度 | LangChain-core (Runnable) | LangGraph (StateGraph/Pregel) |
|---|---|---|
| 核心抽象 | `Runnable` 函数对象（接口抽象） | `StateGraph` 状态机 + `Pregel` 执行引擎 |
| 连接方式 | `|` 运算符重载 → `RunnableSequence` | `add_edge` / `add_conditional_edges` |
| 执行模型 | 线性 for 循环（`for step in steps: input = step.invoke(input)`） | BSP superstep 循环（`while loop.tick(): runner.tick(); after_tick()`） |
| 节点通信 | 上一步输出直接喂下一步（函数返回值） | 节点通过 channel 传递信号（不直接调用） |
| 状态管理 | 无（每次 invoke 是 fresh 的） | `Channel` + `Checkpoint` 持久化 |
| 合并语义 | 无（单写） | `LastValue` 覆盖 / `Binop` reducer / `Topic` 累积 |
| 控制流 | DAG 无回边（线性 + 并行） | 可循环、可条件分支、可 interrupt |
| 人审 | 不支持（invoke 阻塞到返回） | `interrupt()` / `Command(resume=)` 原生支持 |
| 崩溃恢复 | 不支持 | checkpoint + per-task writes，可从中间步骤恢复 |
| 并发模型 | `ThreadPoolExecutor` / `asyncio.gather` | superstep 内并发 + 屏障同步 |
| 适用场景 | 线性 RAG chain、ETL 管道 | Agent loop、多步审批、持久会话、复杂工作流 |

## 6. 为什么 ActMail 选 LangGraph（呼应项目源码）

回到 [graph.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/app/workflow/graph.py) 的注释，现在能完全看懂了：

> Explicit control flow is auditable and resumable (checkpoint). An open tool-calling loop hides control flow inside the model, making it hard to verify, gate, or resume after a crash.

**ActMail 选 LangGraph 的三个理由，对应 Runnable 的三个局限**：

1. **需要人审**（模块 5）：邮件回复涉及 HIGH 风险动作（`mail.send`、`calendar.create_event`），执行前必须用户批准 → 需要 `interrupt/resume`。Runnable 做不到。
2. **需要条件分支**：plan 有 actions 走 `execute_safe`，无 actions（newsletter）走 `finalize` → 需要 `add_conditional_edges`。Runnable 的 `RunnableBranch` 能做简单分支，但配合 checkpoint 不行。
3. **需要崩溃恢复**：用户刷新页面后能继续审批 → 需要 checkpoint + thread_id。Runnable 无状态，做不到。

[graph.py:75-88](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/app/workflow/graph.py#L75) 的 9 个节点 + 条件边，本质上是把模块 1-3 建立的三道边界（schema → evidence → execution）用状态机串起来：

```
START → load_email → analyze_email → retrieve_context → build_plan
→ guard_plan ─┬─ (denied/no actions) → finalize → END
              └─ (valid + has actions) → execute_safe → verify
                 → persist_confirmed_memory → finalize → END
```

## 7. AI 术语 → 传统架构 映射表（复习用）

| AI 时代术语 | 传统架构概念 | 本质 |
|---|---|---|
| `Runnable` | 函数接口抽象（Java `Function<T,R>`、Spring `Function`） | 规定输入→输出契约的接口 |
| LCEL（`a | b | c`） | Unix 管道（`cat | grep | wc`） | 运算符重载构造管道 |
| `RunnableSequence` | 函数组合 `f(g(h(x)))` | for 循环串行调用 |
| `RunnableParallel` | `ForkJoinPool` / `errgroup.Wait` | 线程池并行分发 |
| `RunnablePassthrough` | 恒等函数 `lambda x: x` | 透传输入 |
| `RunnablePassthrough.assign` | dict 合并 + 并行计算 | 保留原 dict + 加字段 |
| `RunnableBranch` | `if/elif/else` | 顺序条件判断 |
| `RouterRunnable` | `switch/case` 字典查表 | O(1) 直接选 |
| `with_retry` / `with_fallbacks` | Spring Retry / Hystrix 熔断 | 装饰器模式 |
| `RunnableConfig` | 调用上下文 / 链路上下文 | tags/metadata/callbacks 透传 |
| `StateGraph` | BPMN 工作流引擎、Airflow DAG | 显式状态机构建器 |
| `add_node` / `add_edge` | 状态机的状态 + 转移 | 声明节点和边 |
| `add_conditional_edges` | 状态机的条件转移 | 按 state 分流 |
| `compile()` | 编译器（高级语言→字节码） | StateGraph → Pregel |
| `Pregel` 执行引擎 | BSP 模型（Google 2010 论文） | superstep 循环 |
| superstep | BSP 的"超级步" | 一轮并发执行 + 屏障同步 |
| `Channel` | MapReduce reducer / CRDT | 多写合并抽象 |
| `LastValue` channel | 普通变量赋值 | 后写覆盖 |
| `Binop` channel | MapReduce reducer | 用函数 fold 合并 |
| `Topic` channel | PubSub 消息总线 | 累积多值 |
| `Checkpoint` | 数据库 WAL / 游戏存档 | 状态快照持久化 |
| `thread_id` | 会话 ID / 对话 ID | checkpoint 主键 |
| `interrupt()` | BPMN User Task | 阻塞等人 |
| `Command(resume=)` | 人工任务完成信号 | 恢复值喂回节点 |
| `MemorySaver` | 内存数据结构 | 测试用，重启丢失 |
| `SqliteSaver` | sqlite 文件 | 小项目 |
| `PostgresSaver` | 关系数据库 | 生产 |
| `recursion_limit` | superstep 数上限 | 历史命名，本质是轮数限制 |

## 8. 框架源码核心总结

**LangChain-core**：`Runnable`（[base.py:133](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langchain_core/runnables/base.py#L133)）是一个 `Generic[Input, Output]` 抽象基类，只强制实现 `invoke`，默认实现通过相互调用免费提供 `ainvoke`/`batch`/`abatch`/`stream`/`astream`/`transform` 全套接口。LCEL 的本质就是 `Runnable.__or__`（[base.py:648](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langchain_core/runnables/base.py#L648)）一行 `return RunnableSequence(self, coerce_to_runnable(other))`，把多个 Runnable 拼成静态链；`RunnableSequence.invoke` 用 `for step in self.steps` 把上一步输出喂下一步。`RunnableParallel` 做同输入并发分发，`RunnablePassthrough.assign` 做保留原 dict + 加字段。`RunnableConfig` 通过 `var_child_runnable_config` ContextVar + `ensure_config`/`patch_config` 自动透传 callback/tracing/限流。`with_retry`/`with_fallbacks`/`bind`/`with_config` 全用 `RunnableBinding` 装饰器模式。**强大之处**：一套 `|` 接口拿到 sync/async/batch/stream/retry/fallback/callback。**根本局限**：DAG 无回边（无循环）、invoke 阻塞（无人审暂停）、无状态持久化（崩溃不能恢复）。

**LangGraph**：`StateGraph` 是用户态构建器，把 TypedDict 翻译成 channel 映射，把 `add_node/edge/conditional_edges` 存进 nodes/edges/branches。`compile()` 把这些翻译成 `CompiledStateGraph`（`Pregel` 子类）：每个节点变成 `PregelNode`（triggers 指向 `branch:to:X` 通道，writers 把返回值拆成 channel 写入），每条边变成通道写入。`Pregel.invoke` 启动 `SyncPregelLoop`，主循环 `while loop.tick(): runner.tick(); after_tick()` 是 BSP superstep——每步用 `prepare_next_tasks` 通过 channel 版本号比较选出待跑节点，并发执行，`after_tick` 用 `apply_writes` 把 writes 写回 channel 并存 checkpoint。`Channel` 抽象（LastValue/Binop/Topic/Ephemeral）解决多节点并发写合并、版本触发、信号通道。`Checkpoint` 每个 superstep 存（`thread_id` 主键），`Interrupt` 通过 `raise GraphInterrupt` 把 `(INTERRUPT, Interrupt(ns=...))` 写入 pending_writes 并存盘，`Resume` 时 `Command(resume=)` 变成 RESUME write 喂回 scratchpad，节点从头重跑但 `interrupt()` 第二次返回 resume 值。

## 9. 关键源码文件速查

**LangChain-core**：
- [runnables/base.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langchain_core/runnables/base.py) — Runnable 基类、RunnableSequence、RunnableParallel、RunnableLambda、RunnableBinding
- [runnables/passthrough.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langchain_core/runnables/passthrough.py) — RunnablePassthrough / RunnableAssign / RunnablePick
- [runnables/branch.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langchain_core/runnables/branch.py) — RunnableBranch
- [runnables/router.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langchain_core/runnables/router.py) — RouterRunnable
- [runnables/config.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langchain_core/runnables/config.py) — RunnableConfig / ensure_config / patch_config / var_child_runnable_config
- [runnables/retry.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langchain_core/runnables/retry.py) — RunnableRetry（tenacity 重试）
- [runnables/fallbacks.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langchain_core/runnables/fallbacks.py) — RunnableWithFallbacks

**LangGraph**：
- [graph/state.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/graph/state.py) — StateGraph + CompiledStateGraph
- [graph/message.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/graph/message.py) — add_messages reducer
- [pregel/main.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/pregel/main.py) — Pregel 类 + superstep 主循环
- [pregel/_loop.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/pregel/_loop.py) — SyncPregelLoop / tick / after_tick / interrupt 处理
- [pregel/_algo.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/pregel/_algo.py) — prepare_next_tasks / apply_writes / _triggers
- [pregel/_runner.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/pregel/_runner.py) — PregelRunner（task 执行 + commit）
- [pregel/_io.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/pregel/_io.py) — map_command（Command → writes）
- [pregel/_read.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/pregel/_read.py) — PregelNode.invoke
- [channels/base.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/channels/base.py) — BaseChannel 抽象
- [channels/last_value.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/channels/last_value.py) — LastValue
- [channels/binop.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/channels/binop.py) — BinaryOperatorAggregate
- [channels/topic.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/channels/topic.py) — Topic
- [checkpoint/base/__init__.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py) — Checkpoint / CheckpointMetadata
- [checkpoint/memory/__init__.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/checkpoint/memory/__init__.py) — MemorySaver
- [checkpoint/sqlite/__init__.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/checkpoint/sqlite/__init__.py) — SqliteSaver
- [types.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/types.py) — interrupt / Command
- [constants.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/.venv/lib/python3.12/site-packages/langgraph/constants.py) — START / END
