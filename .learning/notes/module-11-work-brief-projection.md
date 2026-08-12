# Module 11 — Work Brief Projection

## Status

- Engineering: `COMPLETE`
- Learning: `EXPLAINING / NOT_ASSESSED`
- Readiness: `NOT_READY`
- Mastery: `NOT_ASSESSED`

> Challenge 标准答案用于用户日后对照学习，不代表用户已经独立完成考核。

## 1. Foundation & Goal

本模块把已经存在的单邮件 LangGraph 能力组合成整批 Work Brief，同时不破坏原来的权限、证据、幂等和恢复边界。

核心结果：一次 `/api/work-brief/prepare` 处理 4 封种子邮件，返回：

```text
Project Alpha -> ready_for_approval
Contract      -> blocked_by_evidence
HR            -> fyi_only
Newsletter    -> fyi_only
```

这四个分类不是根据邮件 ID 写死，而是从每个 run 的真实 status、analysis、plan、approval 和 action results 计算。

## 2. Prerequisites

- RunProjection：SQLite 中一封邮件最新运行的查询视图；
- RunView：公开 state、events、summary 的 API 视图；
- ContextHit / EvidenceRef：被检索资料和计划引用资料；
- TraceEvent：LangGraph 每个已发生节点的脱敏事实；
- exact approval：单个 run、单个 payload hash 的授权。

## 3. Vocabulary

| Term | 中文 / 大白话 | 本模块中的作用 |
|---|---|---|
| Read model | 读模型；专门为查询整理的数据 | RunRepository 查询最新 run |
| Presentation projection | 展示投影；把已有事实重新组织 | Work Brief / Action Packet |
| Idempotent prepare | 幂等准备；点很多次结果不重复 | latest run 存在时只复用 |
| Packet category | 行动包分类 | waiting / blocked / FYI / recovery 等 |
| Allowlist join | 白名单连接 | EvidenceRef 必须对应真实 ContextHit |
| Derived metric | 派生指标；从事实算出来的数字 | safe steps、waiting writes、receipts |
| Stage projection | 阶段投影 | 多个 TraceEvent 合并为 8 个 Run Map 阶段 |
| Failure isolation | 故障隔离 | 一封邮件失败不影响其他 run |

## 4. Analogy

把 4 个 LangGraph run 想成 4 个独立航班：每个航班有自己的航线、黑匣子、登机许可和故障状态。

Work Brief 不是把 4 架飞机焊成一架，而是机场出发看板：把每个航班的真实状态汇总成一块用户能快速判断的屏幕。

看板坏了不会改变飞机状态；某个航班延误也不会让其他航班重飞。

## 5. Observable Behavior

### Prepare 前

```json
{
  "email_count": 4,
  "packets": [
    {"category": "preparing", "run_id": null}
  ]
}
```

### Prepare 后

```json
{
  "email_count": 4,
  "attention_count": 2,
  "no_touch_count": 2,
  "evidence_protected_count": 1,
  "safe_steps_completed": 4,
  "writes_waiting": 2,
  "writes_executed_early": 0,
  "receipt_count": 4
}
```

这里 `receipt_count = 4` 来自 Alpha 的查档期/保存草稿，以及 Contract 的建任务/保存草稿。它不是营销数字。

## 6. Flow & Source Walkthrough

### `RunRepository.latest_for_email`

旧的 `active_for_email` 只查非终态 run，适合阻止同一邮件同时运行两次；Work Brief 需要更强的去重语义：即使旧 run 已完成，刷新页面也不能自动再跑一次。

所以新增 `latest_for_email`：不区分 terminal，永远返回最新历史 run。

### `ActMailService.prepare_work_brief`

```text
遍历 4 封邮件
  -> latest run 存在：复用
  -> 不存在：调用原 create_run
  -> 最后重新读取全部 run
  -> build_work_brief
```

注意它没有直接调用 model、retrieval 或 tool。它复用既有 use case，因此所有 guard、approval、checkpoint 和 trace 仍然生效。

### `build_action_packet`

它把一封邮件和对应 RunView 组装为：

- email；
- category；
- headline / outcome；
- analysis；
- evidence；
- actions；
- approval；
- run_map；
- summary / errors。

### `_packet_category`

条件顺序非常重要：

1. awaiting approval 必须先成为 `ready_for_approval`；
2. partial/failed 且可重试成为 `needs_recovery`；
3. 低置信度或 guard denied 且没有高风险成功，成为 `blocked_by_evidence`；
4. 其后才判断 rejected、FYI、prepared、completed；
5. 中间状态为 preparing。

为什么顺序重要？同一个 Contract run 既可能 `succeeded`（安全任务完成），又具有低置信度和缺失证据。如果先判断 succeeded，它会被误报成普通自动完成，用户看不到“AI 没有足够依据作出承诺”。

### `_evidence_views`

先建立：

```python
referenced = {ref.source_id: ref}
```

再遍历真实 `context_hits`。这样输出中的每个证据一定来自检索结果；模型引用了不存在的 ID 时，前面的 guard 已经拒绝 run。

当前 AgentPlan 只保存 plan 级 EvidenceRef，没有逐 action citation。因此投影诚实地标注“这组证据支持整个行动集合”，不伪造某句话由某片段生成。

### `_run_map`

真实节点被归入八个用户阶段：

```text
load/analyze -> Understand
retrieve     -> Retrieve
build_plan   -> Plan
guard_plan   -> Guard
safe/gate    -> Prepare
interrupt    -> Approval
approved/retry/reject -> Execute
verify/memory/finalize -> Verify
```

waiting 状态只在 run 真正为 `awaiting_approval` 且事件中存在 `await_approval` 时出现。

### `_build_metrics`

每个数字都从 action status 和 approval 复算。最重要的硬指标是：

```text
writes_executed_early = 高风险 succeeded 但没有 approved/consumed approval 的数量
```

它在正常流程中必须永远为 0。

## 7. Why / Why Not

### 为什么不用前端并行调用 4 次 `/api/runs`

前端可以做到“看起来批量”，但刷新、重复请求、部分失败和统一计数会分散在浏览器状态里。服务端 prepare 统一拥有幂等规则，前端只负责展示。

### 为什么不新增 work_sessions 数据表

当前 Demo 只有固定一天和 4 封邮件，Work Brief 完全可以由最新 run 确定性重建。增加表会引入两份状态：session 表和 run 表可能漂移。只有未来需要保存多天简报历史时才值得引入。

### 为什么 Contract 是 blocked，但安全动作仍可 succeeded

Blocked 指“高风险承诺被证据边界保护”，不是整封邮件什么都没做。任务和草稿是可逆准备，可以保留；真正不能做的是在缺少依据时代表用户作出外部承诺。

### 为什么 completed 仍算 no-touch

在 Work Brief 的当前刷新时刻，completed packet 不再需要用户继续介入。它此前是否批准过由 timeline 与 approval 记录说明，当前工作量计数关注“现在还要不要处理”。

## 8. Failure Modes

### 重复安全副作用

- 原因：只用 active run 判断，terminal 后又创建新 run；
- 检测：重复 prepare 后 run_id 或 draft/task 数量增加；
- 修复：latest-for-email 去重。

### 提前执行计数误报

- 原因：高风险 action succeeded，但投影没检查 approval 状态；
- 检测：独立复算 succeeded risky actions 与 approved run_id；
- 修复：`writes_executed_early` 硬指标。

### Approval 为 null 时崩溃

- 原因：对 `None` 直接调用 `.get`；
- 检测：空 brief / FYI packet 测试；
- 修复：`(packet.get("approval") or {})`。

### Run Map 把未执行节点标成完成

- 原因：按固定动画顺序猜状态；
- 检测：审批暂停时 Execute/Verify 必须 pending；
- 修复：只根据 TraceEvent 和 run status 投影。

## 9. Verification

```text
tests/test_work_brief.py: 7 passed
API + Work Brief + adversarial: 36 passed
Full suite: 90 passed
Evals: 10/10 cases, 13/13 hard gates, Overall PASS
```

自动化覆盖：

- 空 brief；
- 四封邮件确定性分类；
- repeated prepare 幂等；
- RAG allowlist；
- 真实 interrupt Run Map；
- approve 后同 run 进入 completed；
- partial 后只恢复失败日历行动。

## 10. Interview Skeleton

> I added a deterministic application projection rather than another agent. Each email still owns an isolated LangGraph run. The prepare endpoint only creates a run for never-seen emails, so refreshes are idempotent. The Work Brief joins run state, retrieved evidence, approval, trace events, and receipts into decision-ready action packets. All efficiency metrics are recomputable from execution facts.

## 11. Challenge 与标准口语答案

### Q1：为什么 `latest_for_email` 不能用 `active_for_email` 代替？

> active 只保证同一时间没有两个未完成 run，但旧 run 完成后它会返回空。自动 Prepare 如果用它判断，刷新页面就会再跑一遍完成过的邮件，重复草稿或任务。latest 能复用 terminal run，才满足页面刷新幂等。

### Q2：为什么 Work Brief 是 projection 而不是新的事实来源？

> 真正的事实已经在 run state、trace、approval 和 tool receipts 里。Work Brief 只是把这些事实换成用户容易处理的组织方式。如果它自己保存另一套状态，就可能和 graph 漂移，界面说 completed，底层却仍在 waiting。

### Q3：为什么不能把 Contract 的成功安全动作当作“整件事完成”？

> 因为安全准备成功只证明任务和草稿准备好了，不代表系统有证据替用户作合同承诺。低置信度和缺失政策资料仍然存在，所以 packet 必须优先显示 evidence protection。

### Q4：如何证明效率指标不是写死的？

> 每个指标都有确定公式，例如 safe steps 是不需批准且 succeeded 的 action，waiting writes 是 awaiting approval 的高风险 action，receipts 是 succeeded 且带 receipt 的 action。测试从同一批 action results 独立复算并对比 API。

## 12. Recap

```text
独立 email runs
  -> latest 去重
  -> prepare 只补缺失 run
  -> server-side deterministic projection
  -> Action Packets + Evidence + Run Map
  -> recomputable metrics
```

一句话：

> 批量体验由投影完成，安全边界仍然留在每一个独立 run 里。
