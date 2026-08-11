# Module 2 — Model Boundary · Notes

> 学习记录。本文件不是产品或架构事实。

## 模块目标

建立 model/system 边界：模型只产 **proposal**（提议），确定性代码验证后才变 **system fact**（事实）。交付 provider abstraction（FakeModel + LiveModel 同一协议）+ ModelGateway（校验 + 一次 repair）+ `analyze_email:v1` prompt。

停顿证据：FakeModel 输出稳定（5 次确定性）+ schema repair 路径可见（成功 / 失败两条）。

## 当前教学状态

- 状态：`EXPLAINING`（讲解已完成，进入 Learner Q&A，等待用户提问或确认 readiness）
- Build 完成：8/8 模块 2 测试绿；模块 1 回归 9/9 绿；合计 17 passed。

## 前置知识（Foundation）

- 模块 1 的 discriminated union + `extra='forbid'`：schema 在边界挡住非法形状。
- 模块 2 把同一个思路用到"模型输出"上：模型返回的 JSON 也是**不可信输入**，必须过 schema 才能进系统。
- TECH_DESIGN 设计原则："Model proposes; deterministic code validates, authorizes, executes, and verifies."

## Vocabulary（术语表，中英对照）

- **model proposal / 模型提议**：模型返回的原始 JSON（dict）。可能缺字段、枚举越界、带多余 key。是"建议"，不是"事实"。
- **system fact / 系统事实**：经过 Pydantic 校验通过后的 `EmailAnalysis` 对象。下游节点只能看到这个。
- **provider / 提供方**：具体调模型的实现（FakeModel 确定性、LiveModel 真实 API）。满足同一个 `ModelProvider` 协议。
- **provider abstraction / 提供方抽象**：业务代码依赖协议而非具体实现，fake/live 可替换，下游零改动。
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

- 尚未开始模块 2 自由问答。后续每个问题、澄清、是否解决和剩余缺口追加于此。
