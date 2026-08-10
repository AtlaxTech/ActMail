# Module 0 — Contract & Map · Notes

> 学习记录（AGENTS.md 要求持久化 Challenge / answer / feedback / spaced-review）。本文件不是产品或架构事实。

## 模块目标

确认 PRD / TECH_DESIGN / DESIGN / LEARNING_PLAYBOOK 各自职责边界、目录结构、主流程图，为后续 8 个模块建立地图。

## Challenge 题目与标准答案

### Q1. 文档职责追踪

**题目**：批准卡片必须展示哪些字段？批准只对什么有效？该去哪份文档哪一节找？为什么不去另外两份？三份文档冲突时按什么优先级裁决？

**标准答案**：

- **去哪找**：`PRD.md` §7 FR-5「授权式自主」+ `TECH_DESIGN.md` §7.3「批准对象」。具体字段（收件人、主题/内容摘要、会议参与者、时间、时区等实际参数）在 PRD FR-5；`payload_hash`、`approval_id`、恢复时只执行 hash 匹配行动、参数被编辑后必须生成新批准请求——这些工程机制在 TECH_DESIGN §7.3。
- **为什么不去另外两份**：
  - `DESIGN.md` 只管视觉（achromatic、10px radii、hairline borders），不管业务字段语义；
  - `LEARNING_PLAYBOOK.md` 只管教学方法，明确声明「不负责产品范围定义、架构决策正文、需求验收定义」（§1）。
- **优先级裁决**：`LEARNING_PLAYBOOK.md` §1 定义优先关系——**用户当轮明确指令 > AGENTS.md > LEARNING_PLAYBOOK.md**；而 PRD 与 TECH_DESIGN 是各自领域的事实来源（产品 vs 工程），二者冲突时需"显式解决"（AGENTS.md: "User instructions win; resolve conflicts explicitly"）。即：产品需求以 PRD 为准、工程实现以 TECH_DESIGN 为准；若 PRD 与 TECH_DESIGN 互相矛盾，不能默默选一个，必须把冲突摆出来由人裁决。

**关键依据**：
- [PRD.md §7 FR-5](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/PRD.md)
- [TECH_DESIGN.md §7.3](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/TECH_DESIGN.md)
- [LEARNING_PLAYBOOK.md §1](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/LEARNING_PLAYBOOK.md)

**限制/失败场景**：若未来新增一份「运营手册」也写了批准字段，就会破坏"单一事实来源"。冲突未被显式 resolve 而是靠记忆选文档，是契约最容易走样的失败点。

---

### Q2. 一天范围与不可删核心

**题目**：为什么"批准门禁"和"可恢复状态"不可删？删掉它们，PRD §1 哪条核心命题会崩塌？

**标准答案**：

- **PRD §1 核心命题**："AI 读取邮件、理解任务、引用上下文、提出行动，**并在有副作用的操作前请求用户批准**。" —— 批准是命题本身，不是附加功能。
- **删"批准门禁"会崩塌什么**：PRD §3 成功定义的第 2 条「可控」直接失效——"任何发送邮件、创建或修改日历事件的动作，在执行前都必须显示准确参数并获得明确批准"。没有门禁，AI 可直接发邮件/建日历，产品从"审核 AI 已准备好的行动"退化为"AI 自动执行"，目标用户（PRD §2.1"不愿把最终控制权交给 AI"的知识工作者）会立刻流失。AC-4（高风险步骤被门禁）、AC-6（拒绝后不执行）、AC-7（重试幂等）全部无法满足。
- **删"可恢复状态"会崩塌什么**：PRD §2.2 JTBD 第 5 条"如果失败，系统停在了哪里，是否可以重试而不重复操作"失效。NFR-2 可靠性第 3 条"应用刷新或运行中断后，可恢复到最近一次已保存状态"失效。没有 checkpoint，刷新一次运行就丢，用户无法证明"没产生重复副作用"，AC-5（批准后恢复不重复保存草稿/查询时间）、AC-7（重试幂等）都无法验证。
- **为什么这两条恰好不可删**：它们分别守住 PRD 的「可控」和「可解释/可恢复」两条腿；而 DoD 可删项（编辑批准参数、真实模型模式、偏好写入界面）只是增强体验，删了主流程仍成立。TECH_DESIGN §18 把 4:15-5:15 的 interrupt/resume/批准/幂等标为"不可删减核心"。

**关键依据**：
- [PRD.md §1, §3, §10](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/PRD.md)
- [TECH_DESIGN.md §18](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/TECH_DESIGN.md)

**限制/失败场景**：如果时间真的用尽且这两条没做出来，正确做法是模块标 `RETRY` + 列最小补课路径，而不是用"基本完成"掩盖（Playbook §14）。用文字弱化失败项是 Playbook §10.2 明确禁止的。

---

### Q3. 主用户价值与模型边界

**题目**：用 TECH_DESIGN §6.2「两次模型调用预算」和 §7.2「权限判定五步」说明：模型在哪个环节不能越界？如果模型在 build_plan 里自报某行动 low 风险，系统凭什么不信它？

**标准答案**：

- **两次模型调用预算（§6.2）**：模型只在 `analyze_email`（意图/实体/不确定性/检索查询）和 `build_plan`（受约束行动计划与草稿）两个节点被调用。**执行、门禁、重试、验证、状态迁移全部由确定性代码完成**，"不得让模型声称工具已执行"。所以模型越界点 = 试图在 build_plan 之外触发工具，或在 analyze_email 里编造实体。
- **权限判定五步（§7.2）**——这是关键，模型自报 risk 在第几步被覆盖：
  1. 工具是否存在且参数通过 schema；
  2. 行动引用的事实是否存在于邮件或上下文证据；
  3. **工具风险是否允许自动执行**；
  4. 是否存在与 `payload_hash` 完全匹配、未消费的批准；
  5. 运行是否仍处于允许执行的状态。
- **§7.2 末句铁律**：「模型输出的 `risk` 只供解释，**最终风险由 registry 覆盖，不能由模型降级**。」所以模型在 build_plan 里把 `mail.send` 标成 `low`，系统不信它的原因有二：
  - 第 3 步用的是 **tool registry 里注册的 risk**（TECH_DESIGN §7.1：`mail.send`=High/必须批准），不是模型自报值；
  - 第 2 步 evidence guard 还会校验该行动引用的事实是否真实存在（防止模型凭空编造收件人/时间）。
- **模型边界总结**：模型只能"提议"（propose）行动和参数；确定性代码"校验、授权、执行、复核"。这正是 AGENTS.md 顶部那句"Model proposes; deterministic code validates, authorizes, executes, and verifies"。

**关键依据**：
- [TECH_DESIGN.md §6.2, §7.1, §7.2](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/TECH_DESIGN.md)
- [AGENTS.md](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/AGENTS.md)

**限制/失败场景**：若 registry 的 risk 配置写错（把 `mail.send` 误标 Low），模型自报值和 registry 恰好一致时漏洞不会暴露——这就是为什么 §17.1 要求"risk registry 覆盖模型 risk"必须有单测，且 Approval gate recall 门槛是 100%（§13.2）。

---

## 用户作答记录

### 第一次作答（用户当轮要求直接给答案后，Codex 按 §6.1 第5级给完整解释并要求复述）

用户复述了三题，反馈如下：

**Q1 — Correct**：文档职责分配正确（PRD FR-5 管业务字段、TECH_DESIGN §7.3 管工程机制；DESIGN 管视觉、LEARNING_PLAYBOOK 管教学，都不碰业务语义）。
- **Missing**：未答"三份文档冲突时按什么优先级裁决"这一小问。答案应是：用户当轮指令 > AGENTS.md > LEARNING_PLAYBOOK；PRD 与 TECH_DESIGN 各为产品/工程事实来源，互相冲突必须显式 resolve。属补强，不阻塞。

**Q2 — PASS**：正确抓住因果主轴——两条不可删分别守护「可控」和「可解释/可恢复」，DoD 可删项是体验增强、删后主流程仍成立。
- **Missing（非阻塞）**：没具体对应到 PRD §1 命题本身包含"批准"二字、也没列 AC-4/5/6/7 连锁失效，但因果已独立成立。

**Q3 — RETRY**：正确复述了模型边界总纲（只提议、两次调用预算、执行/门禁/重试/验证由确定性代码完成、"不得让模型声称工具已执行"、越界点定义）。
- **Missing（阻塞）**：复述题问的是"模型在 build_plan 自报某行动 low 风险，系统凭什么不信它"，用户答了背景却没答核心判定机制——即 §7.2 第 3 步用的是 **tool registry 注册的 risk**（§7.1）而非模型自报值，且 §7.2 末句"最终风险由 registry 覆盖，不能由模型降级"。这才是"凭什么不信"的答案。

### 第二次作答（Q3 Retry）

用户填空答：
> 系统不信模型自报的 low，是因为权限判定第三步用的是 tool registry 注册的 risk 不是来自模型自报值。所以模型把 mail.send 标 low 无效，registry 里 mail.send 的注册风险是 high/必须批准，因此该行动进入授权批准分支。

**判定：PASS**。三个空全部填对，因果链完整独立：
- 第 3 步 risk 来源 = registry（§7.1）而非模型输出；
- 模型自报 low 无效；
- registry 中 `mail.send` = High/必须批准 → 进入批准分支。

抓住了命门：risk 数据源是 registry 而非模型，模型在自身权限内写的 risk 字段会被确定性代码覆盖。

### 模块 0 状态

- **PASS**（2026-08-10）。Q1 Correct + 补强优先级裁决；Q2 PASS；Q3 第二次作答独立成立。
- Remaining gap（非阻塞）：Q1 优先级裁决用户未独立复述，记入 spaced-review。

## Spaced Review（间隔复习）

- 第一次复习：模块 1 Build 完成后，抽查 Q3（模型边界）。
- 第二次复习：模块 5（Permission & Resume）Build 前，抽查 Q2（不可删核心）与 Q1（payload_hash 作用域）。
