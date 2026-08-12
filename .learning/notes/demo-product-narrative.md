# ActMail — Demo Product Narrative Remediation

> 日期：2026-08-11
>
> 工程状态：`COMPLETE`
>
> 学习状态：`EXPLAINING / NOT_ASSESSED`
>
> 这份笔记记录一次真实的产品表达缺陷、原因、修正和面试演示方法。标准答案是对照材料，不代表用户已经独立作答。

---

## 1. 用户反馈与诚实结论

用户反馈的核心是：

> 当前 Demo 看起来只是一个融入 AI 分析的普通信息流客户端。看不出一个多小时工程工作的含金量，也不知道该怎样给面试官演示。

这个判断成立。

问题不是底层系统没有价值，而是 UI 把产品定义错了。原首屏最醒目的动作是 `Analyze & Plan`，分析、证据、计划、审批、回执和 trace 又按技术模块从上到下排列。用户自然会得到这个印象：

```text
输入邮件 -> AI 分析 -> 展示很多技术详情
```

但 ActMail 真正的产品链是：

```text
输入邮件
  -> AI 提议怎样完成工作
  -> 确定性代码查证据、定风险、管权限
  -> 安全准备自动完成
  -> 外部副作用精确审批
  -> 工具执行并返回回执
  -> 失败时只恢复没完成的部分
```

大白话：发动机已经造出来了，但旧仪表盘只亮了一个“AI 分析”灯。面试官看不到发动机，不是面试者不会讲。

---

## 2. 先从第一性原理判断产品意义

### 2.1 第一条事实：邮件是语言，工作结果是状态变化

一封邮件是文字：

```text
“下周二或周三下午安排 30 分钟评审，并告诉我哪个时间可以。”
```

真正完成工作以后，外部世界应该发生变化：

- 有一封回复邮件；
- 日历里有一个事件；
- 参与人和时间正确；
- 以后重试不能再多出第二封邮件或第二个日历事件。

从“文字”到“外部状态变化”之间有很长的工程距离。总结模型只解决“看懂”，没有解决“安全完成”。

### 2.2 第二条事实：模型是概率系统

**Probabilistic system（概率系统）** 的大白话是：同一个输入，模型可能给出不同表达，也可能漏字段、编造证据、自报错误风险或输出不存在的工具。

这不代表模型没用。模型很适合处理模糊语言、归纳意图和提出候选计划，但不适合成为最终权限真相源。

所以 ActMail 的原则不是“消灭模型不确定性”，而是：

> 把不确定能力放在 proposal 层，把不可讨价还价的规则放进 deterministic runtime。

### 2.3 第三条事实：外部副作用通常不可随意撤销

**Side effect（副作用）** 指程序不只是算出一个值，还改变了外部世界，例如：

- 发邮件；
- 建日历；
- 扣款；
- 删除文件；
- 修改客户记录。

模型多写一句话可以重新生成，邮件发错人却不能假装没有发生。因此“生成文字”和“执行副作用”必须使用不同的安全标准。

### 2.4 第四条事实：批准必须对应具体对象

“同意安排会议”不是可靠授权，因为它没有说明：

- 发给谁；
- 正文是什么；
- 会议几点开始；
- 有哪些参与人；
- 持续多长时间。

ActMail 的 exact approval（精确批准）绑定最终 payload。payload 是工具真正会收到的参数包。任何字段变化都会改变 hash，旧批准立即失效。

### 2.5 从四条事实推出产品

```text
模型擅长理解语言
        +
副作用需要确定性控制
        +
批准必须绑定具体参数
        +
失败恢复不能重复写入
        =
ActMail：受控 AI 行动执行器
```

因此，ActMail 的意义不是“分析邮件更聪明”，而是：

> 让概率模型参与真实工作流，同时不让权限、证据和可靠性跟着模型一起漂移。

---

## 3. 产品一句话与责任边界

### 3.1 一句话定位

> Email copilots suggest. ActMail turns the suggestion into controlled work.

大白话：普通邮箱 AI 给建议，ActMail 把建议变成受控、可验证的工作结果。

### 3.2 四个角色各负责什么

| 角色 | 英文 | 只负责什么 | 不能负责什么 |
|---|---|---|---|
| 模型 | AI proposes | 理解语言、提议结构化 plan | 不能决定真实风险和权限 |
| 确定性代码 | Code validates & gates | schema、证据、registry、审批、重试 | 不能假装理解开放语言 |
| 用户 | You authorize | 决定精确外部写是否可以发生 | 不必手工完成所有安全准备 |
| 回执 | Receipts prove effects | 证明工具实际返回了什么 | 不能由模型口头宣称代替 |

这四段责任边界现在直接显示在首屏，因为它就是项目架构的产品化表达。

---

## 4. 为什么旧 UI 会让人误解

### 4.1 Visual hierarchy（视觉层级）错了

人不是把页面所有内容读完再判断产品。人会先看：

1. 最大标题；
2. 主按钮；
3. 第一个结果；
4. 页面要求自己做什么。

旧版四个信号是：

```text
Permissioned AI inbox
Analyze & Plan
Analysis
Evidence & context
```

即使底部有 approval、receipt 和 retry，用户也已经在前三秒把它分类成“AI 邮件分析器”。

### 4.2 Information architecture（信息架构）按代码模块排了，不是按用户问题排

旧顺序回答的是工程师的问题：

```text
analysis 节点输出什么？
retrieval 输出什么？
plan 输出什么？
trace 有多少事件？
```

面试官真正先问的是：

```text
它替我完成了什么？
它有什么权力？
它怎样证明没有越权？
失败以后会不会重复操作？
```

修正原则是：先回答产品问题，再允许展开工程证据。

### 4.3 Engineering evidence（工程证据）没有转译成用户结论

旧 UI 展示 `awaiting_approval`，但没有把它翻译成：

```text
2 个安全动作已完成
2 个外部写正在等待你
0 个高风险动作提前执行
```

状态码本身不是产品价值。产品 UI 要告诉用户这个状态保护了什么。

---

## 5. 新 Demo 的状态叙事

新 UI 不再只有“分析前”和“分析后”两种状态，而是从真实 run projection 推导出以下演示状态。

### 5.1 Input

页面先说明：

- 产品把邮件变成 controlled work；
- 安全动作：保存草稿、查档期；
- 受控动作：发邮件、建日历；
- 主按钮改成 `Build controlled action plan`。

这让点击前就能看懂目标结果。

### 5.2 Approval

关键结论：

```text
Prepared and validated—without crossing the line.
2 safe actions complete
2 writes awaiting you
0 writes executed early
```

这是权限架构的用户语言：系统有用，但没有越界。

### 5.3 Verified

关键结论：

```text
4/4 actions verified
2 authorized writes
4 effect receipts
```

这里强调“完成工作”，而不是“模型输出成功”。

### 5.4 Recovery

故意让日历发生两次临时失败：

```text
3 actions preserved
1 retryable failure
1 automatic retry recorded
```

按钮 `Retry failed action only` 直接放在结果卡，不再埋在长行动清单后面。

### 5.5 Recovery verified

手工恢复完成后不再退回普通成功文案，而是显示：

```text
3 actions stayed at 1 attempt
1 action retried
4/4 receipts verified
```

这三个数是幂等和局部恢复的界面证据。

### 5.6 Rejected

拒绝以后不说“失败”，而说：

```text
Useful preparation stayed; rejected writes did not run.
```

被拒绝不是系统故障，而是用户控制生效。

---

## 6. 术语表

### 6.1 Product narrative（产品叙事）

不是广告故事，而是用户通过页面形成的因果理解：输入是什么、系统做什么、为什么可信、下一步由谁决定。

### 6.2 Governed action（受控行动）

不是模型想调用工具就调用，而是行动先经过 schema、证据、风险、批准和幂等规则。

### 6.3 Control boundary（控制边界）

安全准备和外部副作用之间的明确分界。运行到这里必须停下来等 exact approval。

### 6.4 Progressive disclosure（渐进披露）

先给最需要的结论，想深入的人再展开证据。新 UI 先显示 outcome，analysis、RAG 和 trace 放进可展开工程证据区。

这不是隐藏技术，而是避免技术细节抢走产品意义。

### 6.5 Action ledger（行动账本）

把每个动作的 purpose、risk、approval rule、status、attempt 和 receipt 放在一条可审计记录中。它比“Agent is done”更可靠。

### 6.6 Presenter Mode（演示者模式）

根据真实 run 状态生成当前讲稿和下一步点击。它不生成假数据，也不修改工作流，只把系统事实翻译成面试表达。

---

## 7. 类比：模型是业务新人，runtime 是公司的办事制度

想象一个很聪明的新同事读到客户邮件。

他可以：

- 判断客户想开会；
- 找出参与人；
- 起草回复；
- 建议一个时间。

但公司不会因此把公章、付款权限和客户群发权限直接交给他。真实流程还需要：

- 表格字段完整；
- 引用资料确实存在；
- 权限范围正确；
- 最终内容有人核对；
- 办完以后拿回凭证；
- 系统重启时不能再办一遍。

模型就是聪明新人，deterministic runtime 就是制度、审批台和业务账本。ActMail 的价值是让两者合作，而不是幻想其中一个能替代另一个。

---

## 8. 具体输入输出例子

### 8.1 输入

```text
Dana: 下周二或周三下午安排 30 分钟 Project Alpha 评审，
邀请 Dana、Sam 和 QA lead，并告诉我哪个时间可用。
```

### 8.2 模型提议

```text
Intent: meeting_request
Priority: high
Actions:
1. calendar.find_slots
2. mail.save_draft
3. mail.send
4. calendar.create_event
```

### 8.3 确定性系统补上的事实

```text
默认会议时长：30 分钟，来源是 user-confirmed memory
工作时间：09:00–17:00 Asia/Shanghai，来源是 user-confirmed memory
Project Alpha milestone：来源是 local knowledge
mail.send 风险：HIGH，覆盖模型自报 LOW
calendar.create_event 风险：HIGH
```

### 8.4 审批前结果

```text
find_slots: succeeded, receipt present
save_draft: succeeded, receipt present
mail.send: awaiting_approval, external count 0
create_event: awaiting_approval, external count 0
```

### 8.5 审批后结果

```text
mail.send: succeeded, message_id present
create_event: succeeded, event_id present
```

### 8.6 失败恢复结果

```text
第一次批准后：
mail.send attempt=1 succeeded
calendar.create_event attempt=2 failed retryable

手工定向恢复后：
mail.send attempt=1 succeeded       <- 没有重发
calendar.create_event attempt=3 succeeded
```

---

## 9. 源码带读

### 9.1 `app/templates/index.html`

职责：只提供稳定页面壳和侧栏入口。

关键变化：

- `AI execution control` 直接表达产品类别；
- 侧栏一句话是 `governed, verifiable work`；
- `Show presenter mode` 是演示辅助入口；
- `Arm recovery scenario` 把测试开关改写成可理解场景。

为什么模板不硬编码运行结论？

因为审批数量、动作状态和 retry 次数必须来自 API run projection。模板只负责静态壳，不能伪造动态事实。

### 9.2 `demoStage(run)`

职责：把后端 run status 和 retry facts 翻译成 UI 演示状态。

```text
no run -> input
awaiting_approval -> approval
succeeded + retry_count=0 -> verified
partial -> recovery
succeeded + retry_count>0 -> recovered
rejected -> rejected
executing_approved -> resume
```

为什么 recovered 不能和 verified 合并？

业务终态都叫 succeeded，但用户要理解的因果不同。普通成功证明执行链，恢复成功证明已完成动作没有被 replay。后端状态相同，不代表产品解释相同。

### 9.3 `renderWorkflowRail(run)`

职责：显示：

```text
Understand -> Ground -> Prepare -> Authorize -> Verify
```

这条 rail 不是另一个状态机。它只读取 run 的 analysis、plan、approval decision 和 status，生成 done/current/pending 视觉状态。

如果 UI 自己维护一套独立流程状态，会发生什么？

- 刷新后 UI 和后端不一致；
- UI 可能显示 Verify 完成，但后端还在 partial；
- 恢复 checkpoint 后页面不知道真实节点。

所以 UI projection 必须来自后端事实，不能成为第二执行真相源。

### 9.4 `renderOutcome(run)`

职责：先回答“发生了什么”。

它从 `action_results` 计算：

- succeeded 数量；
- receipt 数量；
- safe/high-risk 数量；
- rejected/retryable 数量；
- attempt=1 与 attempt>1 的数量。

这些数字不是模型生成文案，而是确定性结果的聚合视图。

### 9.5 `renderPresenterCue(run)`

职责：为每个真实阶段提供：

- 当前该说什么；
- 下一步点什么；
- 完整 90 秒故事。

它不调用 API、不修改 run、不执行工具。因此 Presenter Mode 是 presentation adapter，不是工作流分支。

### 9.6 `revealOutcome()`

DOM 重新渲染以后，把新 outcome 滚到视口顶部。

为什么需要它？

没有它，用户点击批准以后仍停留在旧按钮附近，新的完成结论可能出现在屏幕外。演示者会误以为点击没反应或不知道下一步讲什么。

### 9.7 `proof-disclosure`

Structured understanding、Grounding evidence、Durable execution trace 和 Runtime accounting 被收进可展开区。

这不是降低它们的重要性，而是调整阅读顺序：

```text
Outcome first
Control/action second
Engineering evidence on demand
```

### 9.8 `tests/test_api_demo.py`

新增回归检查保证壳和脚本继续出现：

- governed/verifiable 定位；
- Presenter Mode；
- approval/recovery/recovered 关键结论；
- 90 秒故事入口。

浏览器测试继续负责布局、可见状态、点击链和 console；字符串测试不能替代视觉测试。

---

## 10. UI/UX 为什么这样选

### 10.1 为什么不重新发明视觉风格

`DESIGN.md` 已经规定：

- 全灰阶；
- 系统字体；
- 最大 24px；
- 10px 圆角；
- 6/10/16/24px 节奏；
- 1px hairline；
- 无阴影。

本轮问题是产品叙事，不是品牌视觉。重新换配色、加渐变或大营销 Hero 会掩盖真正问题，也违反事实源。

### 10.2 为什么结果卡使用数字

“系统很安全”是主张，不是证据。

```text
0 writes executed early
3 actions stayed at 1 attempt
4/4 receipts verified
```

数字直接连接后端事实，更容易演示和反问。

### 10.3 为什么审批卡提前

awaiting approval 阶段，最重要的用户任务是决定是否允许副作用。因此 approval card 在 action ledger 前面。成功以后，action ledger 又回到 authorization record 前面，因为此时最重要的是结果和 receipts。

### 10.4 为什么 recovery CTA 必须靠近 outcome

局部失败时，唯一合理的下一步是定向恢复。按钮埋在长列表底部会破坏因果关系，也会让演示者误操作 Reset 或重新创建 run。

---

## 11. Why / Why Not

### 11.1 为什么不是加一个更花哨的 Dashboard

因为问题不是信息量不足，而是结论顺序错误。加更多图表只会让面试官更难看出主链。

### 11.2 为什么不是做成聊天机器人

聊天入口适合开放问题，但本项目的关键是精确 action payload、审批和状态恢复。把这些塞进聊天气泡会弱化结构字段，也容易让“模型说完成”混同于“工具已完成”。

### 11.3 为什么不隐藏技术细节

技术细节仍在 engineering proof disclosure 和 action ledger 中。区别是先讲清业务意义，再让面试官按兴趣深入 schema、RAG、trace 或 receipts。

### 11.4 为什么不把 Presenter Mode 默认打开

产品本身必须在关闭 Presenter Mode 时也能自解释。演示稿是用户的辅助层，不应该成为产品成立的前提。

### 11.5 为什么 Presenter Mode 不从模型动态生成讲稿

演示讲稿对应确定状态，适合确定性模板。用模型生成会引入延迟、漂移和可能错误描述当前 run 的风险，得不偿失。

---

## 12. 失败模式与对抗思考

### 12.1 UI 显示安全，但 API 可以绕过

防线：approval、registry 和 idempotency 都在后端。前端隐藏按钮不是安全边界。

### 12.2 UI 数字和后端不一致

防线：数字只从 public run projection 与 action results 计算，不建立独立 mock 指标。

### 12.3 恢复成功却无法证明没有重放

防线：Recovered outcome 显示 attempt 分布，action ledger 显示每个 receipt ID。

### 12.4 Presenter Mode 说错当前阶段

防线：cue 由 `demoStage(run)` 推导，并通过真实浏览器逐阶段检查。

### 12.5 新结果生成但用户看不到

防线：`revealOutcome()` 在 plan、decision 和 retry 后定位新 outcome。

### 12.6 技术证据把产品结论挤到屏幕外

防线：progressive disclosure；默认显示 outcome、control 和 ledger。

### 12.7 恢复按钮埋在长页面底部

这是浏览器测试实际发现的缺陷。修复后 recovery CTA 位于 outcome 内，且页面只有一个同名 retry 按钮。

---

## 13. 90 秒口语演示

### 开场

> Most AI email products stop at a summary or draft. ActMail goes one step further: it turns an email into controlled work. The model proposes, but deterministic code controls evidence, risk, permission, execution, and verification.

### 建立计划

> With one click, the email becomes a typed action plan grounded in confirmed user preferences and project knowledge. Safe preparation runs automatically. External writes do not.

### 精确批准

> Two reversible actions are already complete, while the email send and calendar write remain at zero. Approval is bound to the exact recipients, body, participants, and time. If any parameter changes, the old approval is invalid.

### 完成结果

> After approval, the same durable workflow resumes. Now I have four verified action results and four receipts. The UI is not trusting the model to say “done”; it displays execution evidence.

### 故障恢复

> I can also force the calendar adapter to fail twice. The mail remains successful, and ActMail retries only the missing calendar action. After recovery, the first three actions are still at one attempt, while only the calendar action advanced to three attempts. That is targeted, idempotent recovery—not rerunning the whole agent.

---

## 14. 面试追问与口语回答

### Q1：这不就是一个 AI 邮件客户端吗？

> The inbox is only the input surface. The actual project is a governed execution system around a probabilistic model. The difficult parts are typed model boundaries, grounded evidence, authoritative tool risk, exact approval, durable resume, idempotent side effects, receipts, and eval gates. I used email because it is an easy domain for demonstrating all of those concerns in one vertical slice.

### Q2：为什么模型不能自己判断风险？

> Risk is a business policy, not a language prediction. A model can propose a label, but the runtime must own the final answer. In ActMail, the model may call mail.send low risk, but the registry overrides it to high risk and requires approval. That keeps security stable when prompts or models change.

### Q3：为什么 fake tools 也值得演示？

> The demo deliberately removes OAuth and third-party availability so the engineering behavior is repeatable. The fake adapters still exercise the same permission, retry, idempotency, journal, receipt, and recovery contracts. Production work would replace adapters and add provider contract tests, but the control-plane design remains the same.

### Q4：失败后为什么不重新跑 Agent？

> Because the world may already be partially changed. If the mail succeeded and I rerun the whole plan, I could send it twice. I preserve action-level results and retry only the retryable failed action. Idempotency keys and external receipt reconciliation handle the harder crash window where the provider succeeded but the local process lost the response.

### Q5：这个项目最能说明 Applied AI Engineering 的哪一点？

> Applied AI Engineering is not just calling a model. It is designing a reliable system around an uncertain component. The model handles ambiguity; deterministic code handles contracts, evidence, permissions, side effects, recovery, and evaluation. The product quality comes from the boundary between those two kinds of systems.

---

## 15. Challenge 与标准口语答案

> 以下问题还没有用户独立作答，不能标 PASS。

### Challenge 1

**Question**

为什么旧 Demo 明明实现了 approval、receipt 和 retry，用户仍然只看出“分析功能”？

**Standard spoken answer**

> 因为产品认知主要由首屏标题、主按钮和第一个结果决定。旧页面把 Analyze & Plan 放在主位置，又按 analysis、context、plan、approval、trace 的代码模块顺序展示。最值钱的控制和可靠性证据被埋在长页面下面，所以用户先把它归类成 AI 分析器。功能存在不等于价值可见。修复方式是先显示完成了什么、阻止了什么和下一步由谁决定，再渐进披露工程细节。

### Challenge 2

**Question**

为什么 `Recovery verified` 不能只显示普通的 `succeeded`？

**Standard spoken answer**

> 两者业务终态都成功，但要证明的因果不同。普通成功证明审批后能执行并拿到回执；恢复成功还必须证明没有重放已经完成的动作。所以 UI 要显示前三个动作仍是一次 attempt，只有失败的日历动作增加 attempt，并且最后补齐 receipt。否则用户只看到成功，看不到幂等和局部恢复。

### Challenge 3

**Question**

Presenter Mode 为什么不是另一个前端状态机？

**Standard spoken answer**

> 如果前端自己维护执行状态，刷新或 crash recovery 后会和后端漂移。Presenter Mode 只是 presentation adapter。它从 run projection 读取 analysis、plan、approval decision、status 和 retry count，再选择对应讲稿。它不能执行工具，也不能改变权限，所以后端仍然是唯一执行事实源。

### Challenge 4

**Question**

用一句英文向面试官解释 ActMail 和普通 AI inbox 的差别。

**Standard spoken answer**

> A normal AI inbox helps you understand or draft; ActMail turns the suggestion into governed action by separating probabilistic planning from deterministic evidence, permission, execution, and verification.

### Challenge 5

**Question**

为什么把 analysis 和 trace 收进展开区不是“隐藏含金量”？

**Standard spoken answer**

> Because evidence is useful only after the audience knows what claim it supports. The outcome and control boundary establish the product claim first. The expandable analysis, grounding, and trace then let an interviewer verify how the claim is implemented. Progressive disclosure changes the reading order; it does not remove the evidence.

---

## 16. 验证证据

本轮稳定检查：

```text
tests/test_api_demo.py + tests/test_adversarial.py: 29 passed
JavaScript syntax: node --check passed
Browser console: 0 error / 0 warning
```

真实浏览器逐步验证：

1. 首屏可见一句话定位、四段责任边界和 automatic/approval contract；
2. Presenter Mode 显示当前讲稿与下一次点击；
3. approval 阶段显示 `2 / 2 / 0` 关键数字；
4. exact approval payload 包含收件人、正文、参与人、时间和 hash；
5. 普通成功显示 `4/4 / 2 / 4`；
6. partial 显示 3 个成功结果、1 个 retryable failure；
7. 页面只有一个、且首屏可见的 `Retry failed action only`；
8. 恢复后邮件仍为 1 attempt，日历为 3 attempts；
9. 每一步 console 都没有应用 error 或 warning。

---

## 17. 本轮学习状态

```text
User feedback: RECORDED
Mentor explanation: RECORDED
Engineering remediation: COMPLETE
Challenge standard answers: PROVIDED
User independent answers: NOT_RECORDED
Mastery: NOT_ASSESSED
PASS: NOT CLAIMED
```

下一次用户对照学习时，可以先不用读源码，按第 13 节完整演示一次；然后从 outcome 数字反向追到 action result、approval record、checkpoint 和 execution journal。这样学习顺序会从“它解决什么问题”进入“它怎样可靠地解决”，不再从文件列表开始。
