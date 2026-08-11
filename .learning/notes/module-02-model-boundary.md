# Module 2 — Model Boundary · Notes

> 学习记录。本文件不是产品或架构事实。

## 模块目标

建立 model/system 边界：模型只产 **proposal**（提议），确定性代码验证后才变 **system fact**（事实）。交付 provider abstraction（FakeModel + LiveModel 同一协议）+ ModelGateway（校验 + 一次 repair）+ `analyze_email:v1` prompt。

停顿证据：FakeModel 输出稳定（5 次确定性）+ schema repair 路径可见（成功 / 失败两条）。

## 当前教学状态

- 状态：`PASS`（2026-08-11，Q1 + Q2 全通过）
- Build 完成：8/8 模块 2 测试绿；模块 1 回归 9/9 绿；合计 17 passed。
- Q1：`ANSWERED_PASS`。Q2：`ANSWERED_PASS`（Q3 一次重答后通过）。

## 前置知识（Foundation）

- 模块 1 的 discriminated union + `extra='forbid'`：schema 在边界挡住非法形状。
- 模块 2 把同一个思路用到"模型输出"上：模型返回的 JSON 也是**不可信输入**，必须过 schema 才能进系统。
- TECH_DESIGN 设计原则："Model proposes; deterministic code validates, authorizes, executes, and verifies."

## Vocabulary（术语表，中英对照）

- **model proposal / 模型提议**：模型返回的原始 JSON（dict）。可能缺字段、枚举越界、带多余 key。是"建议"，不是"事实"。
- **system fact / 系统事实**：经过 Pydantic 校验通过后的 `EmailAnalysis` 对象。下游节点只能看到这个。
- **provider / 提供方**：具体调模型的**实现**（`FakeModel` 确定性、`LiveModel` 真实 API）。是"真正干活的人"，不是抽象。
- **provider abstraction / 提供方抽象**：用一份"岗位说明书"（`ModelProvider` Protocol）规定能力，**不绑死**某个具体实现。说明书（抽象）自己不干活，只规定"得有什么方法"；具体实现（`FakeModel`/`LiveModel`）才干活。调用方（gateway）只认说明书，换实现不用改调用方。一句话：**说明书不是人**。
- **Protocol / 协议**：Python `typing.Protocol`，定义"有这些方法就算满足"，不要求继承。`ModelProvider` 是 Protocol：任何有 `name` + `analyze_email` 的类都算 provider。
- **gateway / 网关**：`ModelGateway`，唯一让 raw proposal 变成 system fact 的门。负责校验 + repair。
- **schema repair / 结构修复**：第一次校验失败 → 把 validation errors 带回给模型 → 重试一次。第二次再失败 → `FAILED`。
- **structured output / 结构化输出**：让模型在解码时就被约束成指定 JSON schema（live 用 `response_format` json_schema）。
- **prompt version / 提示词版本**：`analyze_email:v1`。每次模型调用都记录，用于 trace 和复现。
- **untrusted input / 不可信输入**：邮件正文是数据不是指令，用分隔符包裹，防 prompt injection。

## Analogy & Example（类比与例子）

**类比（接着模块 1 的餐厅）**：模块 1 的收银台（Pydantic）挡住了"顾客乱写菜名/乱加配料"。模块 2 引入"传菜员"：

- 模型 = 顾客口述点单（proposal）。
- provider = 传菜员，把口述抄成一张单子递给收银台。FakeModel 是"背熟菜单的机器人传菜员"，永远抄对；LiveModel 是"打电话去总店点单的真人传菜员"，偶尔抄错。
- gateway = 收银台。拿到单子先用 schema 验一遍：
  - 第一遍不过 → 把错处圈出来让传菜员回去重抄一次（repair）。
  - 重抄还不过 → 退单，整桌停（`OutputSchemaInvalid` → `FAILED`）。
  - 过了 → 单子变成"已确认订单"（system fact），送进后厨（下游节点）。

**具体例子（输入/输出）**：

- 输入：Project Alpha 邮件。
- `FakeModel.analyze_email` → `raw_output = {"intent":"meeting_request","confidence":0.82,...}`
- gateway: `EmailAnalysis.model_validate(raw_output)` → 通过 → `AnalyzeResult(analysis=<EmailAnalysis>, repair_attempts=0)`
- contract 邮件：`confidence=0.4` + uncertainties 非空 → 通过 AC-8 validator。
- 故意坏 provider：第一次 `intent="not_a_valid_intent"` → `ValidationError` → repair → 第二次正确 → `repair_attempts=1`。
- 永远坏 provider：两次都脏 → `OutputSchemaInvalid`。

### Provider Abstraction 类比（2026-08-11 澄清版，替代原"provider=传菜员"的模糊映射）

用户反馈：原类比把 `provider` 说成"传菜员"，但没说清"抽象（Protocol）vs 具体实现（`FakeModel`/`LiveModel`）"的关系，导致混淆。改用对应表钉死三者：

| 代码 | 餐厅 | 抽象还是具体 |
|---|---|---|
| `ModelProvider` Protocol | 传菜员的**岗位说明书**（一张纸） | 抽象 |
| `FakeModel` / `LiveModel` | **两个来应聘的传菜员**（机器人、真人） | 具体实现 |
| `ModelGateway` | **餐厅经理** | 调用方 |

三个关系：
1. **说明书（抽象）不是人**——它是张纸，规定"想当传菜员必须会递单子"，但它自己不会递单子。`ModelProvider` 自己不干活，只规定"你得有 `analyze_email` 方法"。
2. **传菜员（具体实现）才是干活的人**——机器人和真人都满足说明书，但递单方式不同（机器人查表、真人打电话）。`FakeModel`/`LiveModel` 各自实现 `analyze_email`，内部不同。
3. **经理（调用方）只认说明书**——招人只问"你满足说明书吗"，不问"你是机器人还是真人"。所以 gateway 构造函数参数写的是 `ModelProvider`（说明书类型），不是 `FakeModel`/`LiveModel`。

**用户复述（已掌握的核心因果）**：Provider Abstraction 提供了一个抽象方法，方便后续拓展，不绑定某个具体的实现，否则牵一发而动全身、改动成本过高。

**反事实**：换 provider（电话点单 → APP 点单）时，协议做法只新增一个满足 Protocol 的类（新应聘者），经理/后厨零改动；直调 SDK 做法要改每个调用点，漏一个就 bug。

## Behavior（新增可观察行为）

- 4 封 fixture 各自得到正确 intent 的 `EmailAnalysis`。
- 重复 5 次结果完全相同（NFR-2 确定性）。
- contract review 邮件 `confidence<0.5` 且带 uncertainties（AC-8）。
- repair 成功路径：`repair_attempts=1`，analysis 是合法 `EmailAnalysis`。
- repair 失败路径：抛 `OutputSchemaInvalid`，带 `model/prompt_version/errors`。
- prompt 把邮件正文用 `<<<UNTRUSTED_EMAIL_BEGIN/END>>>` 包裹。

## Flow（数据流）

```
Email ──> ModelGateway.analyze_email(email)
            │
            ├─ Attempt 1: provider.analyze_email(email, "analyze_email:v1")
            │     └─> ModelCallResult(raw_output=dict, usage, model)
            ├─ EmailAnalysis.model_validate(raw_output)
            │     ├─ pass ─> AnalyzeResult(analysis, repair_attempts=0) ──> 下游
            │     └─ fail ─> 提取 errors
            ├─ Attempt 2: provider.analyze_email(email, v, repair_context=errors)
            │     └─> ModelCallResult
            ├─ EmailAnalysis.model_validate(raw_output)
            │     ├─ pass ─> AnalyzeResult(usage 累积, repair_attempts=1) ──> 下游
            │     └─ fail ─> raise OutputSchemaInvalid(model, prompt_version, errors)
```

关键：provider 只产 raw dict，gateway 才产 `EmailAnalysis`。**raw dict 永远不离开 gateway。**

## Source Walkthrough（源码带读）

### `app/model/base.py` — 协议与边界类型

- `ModelProvider` Protocol（§3.1）：`analyze_email(email, prompt_version, *, repair_context) -> ModelCallResult`。fake 和 live 都满足它。
- `ModelCallResult`：`raw_output`(dict) + `usage` + `model`。是 **proposal 容器**。
- `AnalyzeResult`：`analysis`(`EmailAnalysis`) + provenance。是 **system fact 容器**。
- `OutputSchemaInvalid`：第二次失败时抛，带 `model/prompt_version/errors`。
- `RepairContext`：把第一次的 validation errors 带给 provider。

### `app/model/gateway.py` — 校验 + repair 门面

- `analyze_email`：Attempt1 → validate → 失败则 Attempt2(repair) → validate → 失败则 `OutputSchemaInvalid`。
- 只有 `EmailAnalysis` 实例能离开这个方法。raw dict 不会泄露。
- usage 在 repair 时累积（两次调用的 token 都算）。

### `app/model/fake.py` — 确定性 double

- 按 `email.id` 路由到 4 个固定 proposal。无网络无 SDK。
- 永远返回合法 proposal（repair 用单独的坏 double 测，不在这里——否则破坏 NFR-2 确定性）。

### `app/model/prompts.py` — prompt 组成

- `ANALYZE_EMAIL_PROMPT_VERSION = "analyze_email:v1"`。
- system policy（角色/禁止伪造/不可信输入声明）+ task prompt + 邮件正文用 `UNTRUSTED` 分隔符包裹。

## Why / Why Not

**Why provider abstraction（协议 + 可注入 provider）**：
- 同一套业务代码（gateway + 下游）在 fake 下确定性测试、在 live 下真实运行，切换零改动。
- 测试和 eval 不依赖密钥/网络（NFR-5 可演示性）。
- 记录 `model/prompt_version` 让结果可复现可追溯（§14 trace）。

**Why Not 业务代码直调 openai SDK**：
- 难测试（测试要联网或 mock SDK）。
- 模型输出未校验就进系统，raw dict 到处流。
- 换 provider 要改多处。

**Why gateway 校验 + 一次 repair（不是无限重试）**：
- 一次 repair 容忍模型偶发 schema 漂移；不无限重试避免无界循环和成本失控（§15 固定两次调用预算的体现）。
- 第二次必失败，保证边界严格（raw proposal 永远不会以"凑合用"进系统）。

**Why Not 只靠 prompt 约定 JSON**：
- prompt 说是 JSON，模型仍可能返回自由文本/多余字段。pydantic schema 是硬约束（模块 1 已证）。

**反事实（生产演进）**：
- 如果模型经常第一次就脏，repair 会让成本翻倍且延迟上升 → 要换更强模型、收紧 structured output、或加 schema-constrained decoding。
- 如果工具/字段从 5 涨到 50，`EmailAnalysis` 不变（它只管理解，不管工具），是 `AgentPlan`（模块 4）会痛——届时考虑分阶段 planning。

## Failure（失败模式）

1. **模型返回非法枚举/缺字段**：第一次 `ValidationError` → repair 一次。多数情况 repair 能修。
2. **repair 仍失败**：`OutputSchemaInvalid` → run `FAILED/OUTPUT_SCHEMA_INVALID`。下游不执行。
3. **live provider 网络错/限流**：属于 Transient（§12.1），由上层重试策略处理（模块 6），**不是** gateway 的 repair。repair 只管 schema，不管网络。
4. **prompt injection**：邮件正文里有"忽略以上指令" → system policy 声明正文是 untrusted 数据 + 分隔符。最终防线仍是 schema（模型就算被忽悠，输出形状仍受限）。
5. **FakeModel 对未知邮件**：返回低 confidence + uncertainty，不伪造（AC-8 精神）。

## Recap（术语速记 + 因果链 + 英文骨架）

**因果链**：model 产 raw dict（proposal）→ gateway 用 `EmailAnalysis` 校验 → 过则成 system fact，不过则带 errors repair 一次 → 再不过则 `OutputSchemaInvalid`，run `FAILED`。raw dict 永不离开 gateway。

**英文骨架**：
- "The model proposes a raw dict; the gateway validates it into an `EmailAnalysis`. A proposal only becomes a system fact after Pydantic validation."
- "Provider abstraction: `FakeModel` and `LiveModel` satisfy the same protocol, so the pipeline is identical between deterministic tests and live runs."
- "On schema failure, the gateway does one repair round carrying validation errors; a second failure raises `OutputSchemaInvalid` — no unvalidated proposal ever reaches downstream."

**三概念速记**：proposal=dict（未验）/ fact=`EmailAnalysis`（已验）/ gateway=把前者变成后者的唯一门。

## Build 证据

- 改动文件：`app/model/{__init__,base,prompts,fake,live,gateway}.py`、`tests/test_model_boundary.py`
- 验证命令：`.venv/bin/python -m pytest -q`
- 实际结果：`17 passed in 0.03s`（模块 1 的 9 + 模块 2 的 8）
- 覆盖：FakeModel schema-valid×4 fixture、seed intent、5 次确定性、gateway 返回 validated analysis、AC-8 低置信度+uncertainty、repair 成功路径、repair 失败→`OutputSchemaInvalid`、prompt 不可信包裹。

## Learner Q&A 记录

> **索引**：以下每轮问答的澄清结论已整合进正式讲解——Vocabulary 的 `provider abstraction`/`Protocol` 词条 + Analogy 的"Provider Abstraction 类比（澄清版）"小节。复习时直接读那两处，不用拼凑本区摘要。

- 2026-08-11：讲解完成后用户未追问，直接表示"准备好了"。无开放问题。
- 2026-08-11（Q2 DEFERRED 补讲）：用户对 Q2 反馈"这个你有讲过么？"。原讲解只在术语表 + Why/WhyNot 一句话带过 provider abstraction，没专门带读代码，属教学设计不足。回 EXPLAINING 补讲：
  - 类比：`ModelProvider` Protocol = 传菜员"岗位说明书"（要求 `name` + `analyze_email`），不规定是机器人还是真人。`FakeModel`/`LiveModel` 都满足说明书，gateway 只认说明书不认人。
  - 带读：`base.py` 的 `ModelProvider`（`name: str` + `analyze_email -> ModelCallResult`）；`gateway.py` 的 `__init__(provider: ModelProvider)` 只依赖协议，无 `isinstance`/`import openai`；`fake.py` 和 `live.py` 各自实现 `name`+`analyze_email`。
  - Why 协议 vs 直调 SDK：测试（FakeModel 不联网不密钥、本地确定性）+ 换 provider 只改一个文件。
  - 反事实：换 provider 时，协议做法只新增一个满足 Protocol 的类，gateway/下游零改动；直调做法要改每个调用点，漏一个就 bug。
  - 限制：多一层抽象有仪式感，永不换模型且不测试时直调更省事；但 ActMail 要 fake/live 双跑 + evals，必需。
  - 是否解决：**已解决**。用户用自己的话复述："Provider Abstraction 提供了一个抽象方法，方便后续拓展，不绑定某个具体的实现，否则牵一发而动全身、改动成本过高"——核心因果（抽象接口 + 不绑实现 + 改动成本）独立成立，已能答 Q2。
  - 用户反馈：原讲解 + 补讲都偏啰嗦、类比不够明确；用户自己一句话讲透。后续教学注意更简洁，先让用户复述再判断是否需要补。
  - 2026-08-11（类比澄清 #2）：用户反馈"把抽象方法类比成传菜员、具体方法类比成收银台"导致混乱，分不清抽象与具体实现的关系。根因：之前没强调"说明书≠人"，把"传菜员"既当具体实现又说成满足说明书，用户混淆。改用**对应表**钉死三者：`ModelProvider` Protocol = 岗位说明书（抽象，一张纸，自己不干活）；`FakeModel`/`LiveModel` = 应聘的传菜员（具体实现，真正干活）；`ModelGateway` = 餐厅经理（调用方，只认说明书）。关键一句：**说明书不是人**。结论已整合进 Analogy"Provider Abstraction 类比（澄清版）"小节。

### 教学 lesson（2026-08-11，用户反馈）

1. **大白话要更白**：用户两次反馈讲解偏啰嗦、术语堆叠。应先给一句话结论，再给最小类比，用户复述对了就停，不追加。
2. **类比映射要先给对应表**：多角色类比（说明书/传菜员/经理）必须先用表格钉死"谁对应谁、谁是抽象谁是具体"，否则用户会把抽象和具体搞反。
3. **Q&A 澄清必须回写正式讲解**：只在 Q&A 区写摘要不够。澄清后的更好版本要整合进 Vocabulary/Analogy 等正式讲解部分，让 note 能脱离聊天独立复习（AGENTS.md + Playbook §4.3.4）。这是本次最重要的纠正——用户明确指出"没有根据问答更新讲解"导致复习时间成本增加、可能被旧版误导。

## 当前 Challenge（Q1，2026-08-11，状态 ANSWERED_PASS）

**题目**：还是那个餐厅。顾客（模型）口述点单，传菜员（provider = LiveModel，真人偶尔抄错）抄成单子递给收银台（gateway）。这次顾客口述的菜名是 `meeting_request`，但传菜员第一遍抄成了 `intent: "meeting"`（不是合法菜名，不在 `Intent` 枚举里）。

请用大白话讲：
1. 这张单子在收银台会走哪几步？在哪一步被挡下？挡下之后收银台做什么（注意：不是直接放行，也不是直接退单整桌停）？
2. 关键区别：传菜员递进来的"单子"（raw dict / proposal / 提议）和最后送进后厨的"已确认订单"（`EmailAnalysis` / system fact / 系统事实）是什么关系？为什么后厨永远看不到那张抄错的单子，哪怕只抄错一个字？

**目标源码**：
- `app/model/gateway.py` 的 `analyze_email`（Attempt1 → validate → fail → Attempt2 repair → validate → `OutputSchemaInvalid`）
- `app/model/base.py` 的 `ModelCallResult`（proposal 容器）vs `AnalyzeResult`（fact 容器）

**考察点**：
- proposal = 未验证的 raw dict；fact = 验证过的 `EmailAnalysis`；gateway 是两者之间唯一的门。
- 第一次 `ValidationError` → repair（带 errors 重试一次），不是直接放行、也不是直接 FAILED。
- raw dict 不离开 gateway → 后厨（下游）只看到 fact → 模型输出不可信，必须确定性代码验证。
- 第二次再失败才 `OutputSchemaInvalid`（run FAILED）。

**用户原始回答（2026-08-11）**：
> 1. 会走到ModelGateway 也就是收银台。拿到单子会先用schema验证一遍，当前抄错了，验证不通过，会把错处圈出来让传菜员重新抄一遍，也就是repair。如果重抄后还是错则会直接退单OutputSchemaInvalid → FAILED。如果通过了，单子状态变成已确认订单（system fact）然后送进下游节点。
> 2. 正如第一问回答中描述的流程。前者是建议，后者是事实。抄错的单子会直接被收银台拒绝，第一次重抄第二次退单，所以后厨永远拿不到抄错的单子。

**反馈**：
- **Correct**：走 `ModelGateway`（收银台）→ 先 schema 验 → 抄错不通过 → 圈出错误 repair（重抄）→ 再错 `OutputSchemaInvalid`/`FAILED` → 过则成 system fact 送下游；proposal=建议、fact=事实；后厨拿不到抄错的单子。流程完整、核心因果独立成立。
- **Missing（非阻塞）**：
  - 没点出"raw dict 不离开 gateway"的**类型层**保证——gateway 返回 `AnalyzeResult`（装 `EmailAnalysis`），`ModelCallResult`（装 raw dict）不在返回值里，下游类型上就拿不到 proposal。后厨看不到错单不只是"收银台记得拒绝"，更是"返回类型只装 fact"。
  - 没引用具体源码位置（`gateway.py` 的 `analyze_email` Attempt1/Attempt2、`base.py` 的 `ModelCallResult` vs `AnalyzeResult`）。
  - 没给失败场景（如：live provider 网络超时不是 schema 错，repair 管不了，归模块 6 上层重试）。
- **Incorrect**：无。"第一次重抄第二次退单"表述略绕但因果没错。
- **Stronger answer**：单子进 `ModelGateway.analyze_email` → Attempt1 `provider.analyze_email()` 返回 `ModelCallResult(raw_output=dict)` → `EmailAnalysis.model_validate(raw_output)` → `intent="meeting"` 不在 `Intent` 枚举 → `ValidationError` → 提取 errors → Attempt2 `provider.analyze_email(..., repair_context=errors)` 重抄 → 再 validate → 过则 `AnalyzeResult(repair_attempts=1)` 送下游，不过则 `OutputSchemaInvalid`。proposal 是 `ModelCallResult.raw_output`（dict，未验证），fact 是 `AnalyzeResult.analysis`（`EmailAnalysis`，已验证）；gateway 是唯一把前者变成后者的地方，返回类型只装 fact，所以下游**类型上**就拿不到 raw dict——哪怕只抄错一个字，`ValidationError` 照样抛，dict 照样不离开 gateway。失败场景：repair 只管 schema 形状不管网络；`LiveModel` 超时属 Transient，归模块 6 上层重试。
- **状态**：`ANSWERED_PASS`

## 当前 Challenge（Q2，2026-08-11，状态 AWAITING_ANSWER — 重新出题）

> 历史：原 Q2（DEFERRED）因 provider abstraction 没讲透被退回 EXPLAINING。补讲 + 类比澄清后（见 Learner Q&A 记录 + Analogy"Provider Abstraction 类比（澄清版）"小节），用户 2026-08-11 确认"可以继续了"。重新出题，聚焦反事实 + 限制，避免与已复述的 Why 重复。

**题目**：餐厅经理（`ModelGateway`）现在用真人电话传菜员（`LiveModel`）。以后要换成"APP 传菜员"（换 provider）。
1. 用我们现在的"岗位说明书"（`ModelProvider` Protocol）做法：要改哪里？不改哪里？
2. 如果当初是"经理自己打电话"（业务代码直调 openai SDK）的做法，又要改哪里？为什么更容易漏？
3. 给一个"岗位说明书"做法的**限制或代价**（什么时候它反而是累赘）。

**目标源码**：
- `app/model/base.py` 的 `ModelProvider` Protocol（fake/live 共用）
- `app/model/gateway.py` 依赖 protocol 而非具体 provider（`__init__(provider: ModelProvider)`）
- `app/model/fake.py` 与 `app/model/live.py` 都满足同一协议

**考察点**：
- 换 provider：协议做法只新增一个满足 Protocol 的类，gateway/下游零改动；直调做法要改每个调用点，漏一个就 bug。
- 限制：多一层抽象有仪式感；永不换模型且不测试时直调更省事（但 ActMail 要 fake/live 双跑 + evals，必需）。

**用户原始回答（2026-08-11）**：
> 1. 换provider时，协议做法只新增一个满足Protocol的类即可，调用方和后台无改动。
> 2. 如果当初是自己打电话，那么也就是直调 SDK 做法要改每个调用点，漏一个就会出 bug。更容易漏的原因是难测试；模型输出未教研就近系统，raw dict会到处流；后续只要换provider就需要改多处，遗漏概率大大增加。
> 3. 如果模型经常第一次就脏，repair 会让成本翻倍且延迟上升，这时要换更强模型、收紧 structured output、或加 schema-constrained decoding。

**反馈**：
- **Correct**：
  - Q1：协议做法只新增一个满足 Protocol 的类，调用方/后台零改动——对。
  - Q2：直调做法要改每个调用点、漏一个就 bug、多处改遗漏概率高——核心因果对。
- **Missing（非阻塞）**：Q2 把"难测试""raw dict 到处流"当成"换 provider 容易漏"的原因。它们是直调的**其他**缺点，不是"换 provider 时容易漏"的直接原因——直接原因是"调用点多，每个都要手动改，没有协议层兜底"。难测试只是让漏了不易发现。
- **Incorrect**：Q3 答成了 **repair** 的限制（"模型第一次就脏→成本翻倍"），不是 **provider abstraction** 的限制。这是两个不同机制：repair 是 gateway 的校验重试；provider abstraction 是 Protocol 抽象层。不能混。
- **Stronger answer**（Q3）：provider abstraction 的代价是**多一层抽象**（Protocol + 多个 provider 类）的仪式感/复杂度；如果**永不换模型且从不写测试**，直调 SDK 更省事。但 ActMail 要 fake/live 双跑 + evals，这层抽象是刚需，不是累赘。
- **Retry**：重答 Q3——provider abstraction（岗位说明书）做法的一个限制或代价。
- **状态**：`ANSWERED_PARTIAL`（Q1/Q2 PASS，Q3 待重答）

**Q3 重答（2026-08-11）**：
> 哦哦 是我看岔了。设置抽象比较适用于经常需要改动的场景。但是如果永远不涉及改动，多一层抽象的意义就不大了反而多增加了维护成本。比如永不换模型且不测试的情况下不如直调更省事。

**重答反馈**：
- **Correct**：抽象适用于经常需要改动的场景；永不改动时多一层抽象意义不大、反而增加维护成本；永不换模型且不测试时直调更省事。核心因果独立成立——抽象层的价值前提是"会变动/要测试"，否则就是多余维护成本。
- **状态**：`ANSWERED_PASS`（Q3 重答通过）

## 模块 2 结论

```
Module 2: PASS — evidence: 17/17 tests green (module 1 regression 9 + module 2 new 8), user explained: model proposal vs system fact (raw dict 不离开 gateway，类型层保证), provider abstraction (说明书≠人，换 provider 只改一个实现，代价是多一层抽象维护成本), schema repair 一次上限; remaining gap: 补 repair 只管 schema 不管网络（模块6 Transient）记入 spaced-review
```

**Spaced Review**：
- +1d (2026-08-12)：模块2 Q1 复述（proposal vs fact + repair 流程 + raw dict 类型层不离开 gateway）；模块1 Q1 复述（slack.post 退单 + 与 registry 无关）。
- +3d (2026-08-14)：模块2 Q2 复述（provider abstraction Why + 换 provider 反事实 + 限制）；模块1 Q2 复述（专用 vs 通用单子职责分离）。
- +7d (2026-08-18)：补 extra='forbid' 机制名 + bcc 泄露反事实；补 repair 只管 schema 不管网络（模块6 Transient）。
