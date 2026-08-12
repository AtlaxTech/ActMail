# Module 10 — AI-native Product Contract

## Status

- Engineering: `COMPLETE`
- Learning: `EXPLAINING / NOT_ASSESSED`
- Readiness: `NOT_READY`
- Mastery: `NOT_ASSESSED`

> 这里的 Challenge 标准答案只供对照学习，不代表用户已经完成考核。

## 1. Foundation：为什么不能继续以 Inbox 为中心

传统邮件客户端的基本循环是：

```text
看见未读邮件 -> 打开 -> 理解 -> 查资料 -> 决定 -> 操作
```

如果接入 AI 后仍要求用户逐封打开、逐封点击 Analyze、逐封阅读分析，只是把“自己总结”换成“阅读模型总结”，用户的工作结构几乎没变。

AI-native 的第一性原理不是页面上出现 AI，而是：

> 系统先承担可以安全承担的理解和准备工作，让人的第一次主动操作直接落在真正需要判断的决策点。

因此 ActMail 的首要对象从 `Email` 变成 `Action Packet`：原邮件仍是来源，但用户操作的是已经准备好的工作成果。

## 2. Prerequisites

- 知道一封邮件对应一个独立 LangGraph run；
- 知道模型只提出计划，registry / guard / approval 决定能否执行；
- 知道 RAG 返回的是有 `source_id` 的 ContextHit；
- 知道高风险工具必须获得 exact approval。

## 3. Glossary

| Term | 大白话解释 | ActMail 中的含义 |
|---|---|---|
| Work Brief | 工作简报；整批工作已经被整理后的总览 | 4 封邮件的决策队列和事实计数 |
| Action Packet | 行动包；完成一件事所需内容放在一起 | 原邮件、证据、回复、日历、审批、回执 |
| Projection | 投影；不改底层事实，只换一种面向用户的组织方式 | 把多个 RunView 组合成 WorkBriefView |
| Aggregate | 聚合；把多个独立对象汇总 | Work Brief 汇总 4 个独立 run |
| Evidence Lens | 证据镜头；从结论反查依据 | ContextHit 与 EvidenceRef 的可交互 join |
| Run Map | 运行地图；真实节点状态的产品化显示 | TraceEvent 与 checkpoint 的阶段视图 |
| Decision point | 决策点；真的需要人判断的地方 | 精确批准、拒绝、恢复或澄清 |
| No-touch | 无需介入 | 系统完成摘要/安全准备后用户无需处理 |
| Deterministic projection | 确定性投影 | 同一底层 state 必须得到同一分类和计数 |

## 4. Analogy

普通邮箱像快递仓库：四个包裹到了，你要自己逐个拆箱、看说明、决定送到哪里。

ActMail 像一个可信的分拣台：

- 会议请求已经和档期、回复、日历放成一个行动包；
- 合同请求贴上“缺少 Legal 证据，不能承诺”的封条；
- HR 通知和 Newsletter 已进入简报；
- 只有会改变外部世界的包裹停在你面前等签字。

AI-native 的效率不是把拆箱说明写得更漂亮，而是让大部分包裹根本不再需要你亲手分拣。

## 5. Behavior 与用户流

### 输入

4 封种子邮件：Project Alpha、Contract、HR、Newsletter。

### 系统自动完成

1. 每封邮件建立独立 run；
2. 模型结构化理解；
3. RAG 取回偏好与资料；
4. 生成受约束计划；
5. guard 验证 evidence allowlist；
6. 执行安全动作；
7. 高风险动作停在审批点；
8. application 层把最新 run 投影成 Work Brief。

### 用户第一次真正操作

打开 Project Alpha Action Packet，查看证据并批准准确的回复与日历 payload。

## 6. Source Walkthrough

### 为什么 Work Brief 放在 application 层

Domain 层回答“一封邮件运行有哪些稳定事实”；workflow 层回答“节点怎样推进”；Work Brief 回答“用户怎样同时看四封邮件”。它是使用场景编排，不应反向污染纯领域模型或把多个 graph 合成一个超大 graph。

### 为什么复用独立 run

如果把四封邮件塞进同一个图：

- 一封失败可能让整个 session 失败；
- 审批 payload 会变得巨大；
- retry 很难只恢复一封；
- trace 和成本归因不清楚。

独立 run + 汇总投影同时得到批处理体验和故障隔离。

### 为什么分类必须在服务端计算

如果前端根据邮件 ID 写死 `Contract = blocked`，界面只是演戏。真实产品要求分类随 run 状态迁移：awaiting approval、approved、rejected、partial、recovered 都应改变 packet category。

### 为什么 Run Map 不展示思维链

工程上真正可验证的是节点、结构化输入输出、状态、耗时、工具回执和错误码。模型隐藏思维链既不是可靠审计事实，也可能泄露不该展示的内部内容。Run Map 展示控制流，不展示模型脑内独白。

## 7. RAG 优势怎样变成产品能力

旧方式：页面底部列出三段资料。

新方式：用户点开会议时长或参与人，Evidence Lens 显示：

- 来源类型：用户确认偏好 / 项目知识；
- source_id；
- 相关片段；
- retrieval score；
- 哪些 Action 共用这组证据。

合同场景更关键：缺失标准 liability cap 和 escalation contact 时，界面明确显示系统因此没有形成高风险承诺。这证明 RAG 同时提供“可以做什么”和“为什么现在不能做”。

## 8. LangGraph 优势怎样变成产品能力

```text
Understand -> Retrieve -> Plan -> Guard -> Prepare
                                      ↓
                                  Approval pause
                                      ↓ resume
                              Execute -> Verify
```

用户可以直接看到：

- 前五步已经完成；
- 图停在真实 interrupt；
- 未批准工具没有运行；
- 批准后同一个 run 从 checkpoint 继续；
- 部分失败只恢复失败 Action。

框架优势不再靠面试者口头声称，而是变成可操作的产品状态。

## 9. Why / Why Not

### 为什么不做通用 N8n 画布

ActMail 用户的目标是完成邮件工作，不是编排节点。可编辑画布会把系统复杂度转嫁给用户。Run Map 只读展示真实控制流，既能证明架构，也不要求用户成为工作流工程师。

### 为什么不增加聊天框作为主入口

聊天框把任务重新变成“用户先想一句 Prompt”。Work Brief 直接根据已有邮件准备成果，更符合减少操作的目标。聊天可以未来作为例外处理，不应主导主演示。

### 为什么不展示“节省 47 分钟”

系统没有测量用户原本会花多少时间，这个数字只能编。展示处理邮件数、自动步骤、等待决策、被阻止写和回执数，才是可复算的效率证据。

## 10. Failure Modes

### 重复 prepare

风险：刷新页面创建第二批 run 或重复草稿。解决：只为没有任何历史 run 的邮件创建运行，重复 prepare 复用最新 run。

### 前端计数漂移

风险：卡片写 2 个等待审批，底层却只有 1 个。解决：服务端统一生成 metrics，测试再从 action results 独立复算。

### RAG 伪引用

风险：Evidence Lens 展示不存在的来源。解决：EvidenceRef 必须 join 到 retrieved ContextHit；guard 继续拒绝 allowlist 外 ID。

### 动画先于事实

风险：UI 先显示成功，API 后来返回失败。解决：动效只响应服务端状态变化，刷新后能从投影重建。

### 一个批次共享审批

风险：用户批准 Project Alpha，却意外授权 Contract。解决：Work Brief 只是汇总，exact approval 仍绑定单 run + payload hash。

## 11. Interview Skeleton

> The AI-native change is not a new chat panel. ActMail automatically converts a batch of emails into decision-ready action packets. Each email keeps an isolated LangGraph run, and the application layer creates a deterministic Work Brief projection. RAG evidence is attached to actions, interrupts become visible approval boundaries, and recovery updates only the failed branch. The user starts at the decision point instead of starting with a prompt.

## 12. Challenge 与标准口语答案

### Q1：为什么 Work Brief 不应该实现成一个同时处理所有邮件的超级 LangGraph？

> 因为批量体验不等于共享故障边界。每封邮件独立运行，失败、审批、成本和重试都更容易隔离。Work Brief 只负责把这些 run 汇总给用户看，不需要破坏已经验证过的单邮件权限和恢复模型。

### Q2：为什么“自动展示四封邮件的固定分类”不能证明 AI-native？

> 因为那可能只是前端写死。真正的 AI-native 分类必须来自 analysis、plan、approval 和 action results，并随着批准、拒绝、失败和恢复改变。同一底层状态必须确定性得到同一分类。

### Q3：Run Map 和模型思维链有什么区别？

> Run Map 展示的是可以验证的工程事实，比如节点、状态、耗时、checkpoint、工具回执和错误。思维链是模型内部推理文字，不稳定，也不是权限或执行证据。产品应该展示控制流事实，不展示模型脑内独白。

### Q4：RAG 在合同场景中最大的价值是什么？

> 不只是找到更多文字，而是让系统知道行动边界。缺少 liability cap 和 escalation contact 时，RAG 的“没找到可靠证据”本身就是结果，它阻止 AI 作出没有依据的承诺，并把缺口明确交给用户。

## 13. Recap

```text
批量邮件
  -> 独立 run 处理
  -> 服务端确定性汇总
  -> Work Brief
  -> Action Packet
  -> Evidence Lens + exact approval
  -> checkpoint resume
  -> receipts / targeted recovery
```

一句话总结：

> AI Native 不是让用户更方便地问 AI，而是让用户根本不必从“问”开始。
