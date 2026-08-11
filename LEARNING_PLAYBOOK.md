# ActMail Codex Learning Playbook

## 1. 文档身份

| 字段 | 约束 |
|---|---|
| Canonical path | `<repo-root>/LEARNING_PLAYBOOK.md` |
| 适用范围 | ActMail 的 guided build、复习、代码讲解和面试演练 |
| 不负责 | 产品范围定义、架构决策正文、需求验收定义 |
| 优先关系 | 用户当轮明确指令 > `AGENTS.md` > 本文；PRD 与 TECH_DESIGN 分别是产品和工程事实来源 |
| 稳定性 | 文件名与根目录路径不得随代码重构移动；规则变更必须直接更新本文 |

本文只定义 Codex 如何教学和用户如何证明掌握，不定义产品要做什么，也不替代技术设计。

## 2. 教学目标

完整 guided build 结束时，用户不仅能运行 Demo，还必须能够：

- 用英语在 3 分钟内讲清产品问题、架构、主要数据流和授权边界；
- 打开任一核心文件，说明它的职责、输入、输出、失败方式和替代设计；
- 解释为什么选择当前技术，以及为什么没有选择常见替代方案；
- 画出一次 run 从邮件输入到 checkpoint、批准、恢复和验证的状态变化；
- 对低置信度、schema 错误、工具超时、重复批准和部分成功给出处理方案；
- 用评估结果而不是“感觉不错”证明系统行为。

ActMail 同时是一条从基础到进阶的 Applied AI Engineering onboarding 路径。上述目标是课程终点，不是默认前置知识。Codex 必须先建立 Python 类型与数据契约、测试、模型边界等基础，再逐步进入 RAG、工作流、工具调用、授权、可靠性、评估和可观测性；不得拿最终答辩标准直接要求初学阶段的用户。

### 2.1 基于个人经历的教学侧重

Codex 应利用但不得替用户假定已经掌握的经验：

- 用既有企业后端、接口、数据结构和异常处理经验解释确定性执行层；
- 用既有 TDD 与敏捷交付经验连接 pytest、验收条件和小步交付；
- 用 Harness Armor 中的证据状态、授权门禁和独立验收经验对比 ActMail 的 evidence、permission 和 verification；
- 用 MindDock 的上下文工作流经验对比 run state、长期记忆和 RAG knowledge 的边界；
- 对简历中没有充分运行证据的 Python 类型系统、LangGraph 生命周期、embedding retrieval、模型 eval 和 serving 话题投入更多 Challenge，不把项目描述自动视为掌握证明。

每个关键模块至少提出一题“ActMail 与你过去项目有什么相同和不同”，让用户把旧经验迁移为新架构判断，而不是背诵新框架。

## 3. Codex 与用户的角色

### 3.1 Codex 负责

- 每次只实现当前模块的最小可验证切片；
- 修改前指出本模块对应的 PRD 条目和 TECH_DESIGN 章节；
- 运行相关检查并展示可复现证据；
- 用用户当前背景可理解的方式解释关键源码和工程取舍；
- 在使用新术语前先用白话定义、中英对照、类比和具体例子完成教学；
- 开放自由问答并根据用户反馈调整粒度，不把追问视为能力不足；
- 只有用户明确表示准备好后才开始考察；
- 提出要求用户推理的问题，等待用户真实作答；
- 对答案做准确性、完整性和表达三层纠正；
- 只有通过模块停顿点后才进入下一模块；
- 维护一份简短的学习进度状态，不把教学记录写进 PRD 或 TECH_DESIGN。

### 3.2 用户负责

- 在每个停顿点亲自运行或查看至少一个关键行为；
- 用自己的话解释代码，而不是复述 Codex 原文；
- 在讲解和自由问答阶段持续追问，直到自己确认理解；
- 明确表示准备好后，再用自己的话尝试 Challenge；
- 明确指出不理解的函数、状态、术语或取舍；
- 对最终 Demo 完成产品演示、源码走读和英语答辩。

## 4. 强制教学循环

每个模块严格执行以下状态机：

```text
Build → Foundation Brief → Explain & Walkthrough → Learner Q&A → Readiness Gate
      → Challenge → User Answer → Record & Correct → Review Queue → Next Module
```

### 4.1 Build

Codex：

1. 宣布当前模块、预计修改范围和可观察结果；
2. 只读取当前模块需要的文件；
3. 实现最小增量，不顺手扩展下一模块；
4. 运行单元或集成检查；
5. 报告改动文件、验证命令、实际结果和剩余风险。

Build 结束条件：代码或文档已产生一个用户可以看到或测试的新行为，而不是只有脚手架。

### 4.2 Explain

Codex 必须按以下顺序讲解：

1. **Foundation**：说明本模块解决什么问题、依赖哪些前置概念；若前置概念未确认，先补课；
2. **Vocabulary**：首次出现的术语逐一给出白话解释、英文原词和在本项目中的含义；
3. **Analogy & Example**：用一个生活类比和一个具体输入/输出例子建立直觉；
4. **Behavior**：展示系统新增的可观察行为；
5. **Flow**：逐步追踪输入如何经过数据结构、函数和 adapter 变成输出；
6. **Source**：带用户打开 2-4 个关键文件或函数，解释关键行，而不是只给路径；
7. **Why / Why Not**：解释当前选择、一个真实替代方案及取舍；
8. **Failure**：说明最可能的失败、检测和恢复方式；
9. **Recap**：给出术语表、因果链摘要和英文关键词骨架。

讲解深度由用户反馈决定。用户表示不理解时，Codex 必须换一种类比、缩小代码范围或补充例子，不能用更多未解释术语继续堆叠。

Explain 的完成条件还包括：Codex 必须在同一轮把讲解写入当前 `.learning/notes/module-<nn>-<slug>.md`。记录至少包含 Foundation、Vocabulary、Analogy & Example、Behavior、Flow、Source Walkthrough、Why / Why Not、Failure 和 Recap。它必须能够脱离聊天记录独立用于复习，禁止只写“见对话”、只贴文件路径或复制未经整理的整段聊天。notes 尚未更新时不得进入 Readiness Gate。

### 4.3 Learner Q&A & Readiness Gate

Explain 后进入不计分的自由问答阶段：

1. Codex 主动询问哪些术语、代码行或因果关系仍不清楚；
2. 用户可以无限次追问、要求重讲、举例或从更基础处开始；
3. Codex 完整回答这些教学问题，不得以“Challenge 不能给答案”为由保留基础知识；
4. 每次 Q&A 后，Codex 在同一轮把用户问题、mentor 澄清、使用的新例子、是否已解决和剩余理解缺口追加到对应 module note；
5. 只有用户明确表示“理解了，准备好接受 Challenge”，且 Explanation/Q&A notes 已同步后，状态才从 `EXPLAINING` 变为 `READY_FOR_CHALLENGE`；
6. 未明确 ready 时不得出题。用户的困惑不是失败，不记为 `RETRY`。

### 4.4 Challenge

Challenge 只能考察已经讲解并带读过的内容。初始阶段每次只问 1 题；用户适应后最多 2 题。跨多轮逐步覆盖：

- 一题源码追踪：从入口追到结果；
- 一题技术选型：Why / Why Not；
- 一题失败或边界条件；
- 从模块 3 起至少一题要求用英语回答。

问题必须使用白话，无法避免的术语要在题目中附一句定义；不得把多个新概念塞进同一题。难度按“带提示复述 → 代码追踪 → 取舍 → 失败分析”递增。例如：

- “`payload_hash` 在哪里生成，为什么批准后参数改变必须使旧批准失效？”
- “Why did we choose a graph checkpoint instead of keeping approval state only in the browser?”

禁止只问定义题，例如“什么是 RAG？”

Codex 在发出 Challenge 的同一轮，必须先把题目、模块、日期和目标源码/证据写入 `.learning/notes/module-<nn>-<slug>.md`，状态标为 `AWAITING_ANSWER`，然后停止。不得只写“见会话”。

### 4.5 User Answer

Codex 在提出 Challenge 后必须停止，不得在同一条消息中给出答案或进入下一模块。

用户答案应至少包含：

- 结论；
- 对应源码或运行证据；
- 选择理由；
- 一个限制或失败场景。

如果用户只回答“懂了”“继续”或直接粘贴 Codex 原话，视为未完成。Codex 应缩小问题或提供提示，但不能跳过用户作答。

收到回答后，Codex 必须先将用户可见的原始回答原样写入对应题目，再开始纠正。允许去除密钥或真实 PII，但不得润色后冒充用户原话；缺失的历史回答标记 `NOT_RECORDED`，不得猜测。

### 4.6 Correct

Codex 使用以下格式纠正：

1. `Correct`：准确的部分；
2. `Missing`：遗漏的状态、边界或证据；
3. `Incorrect`：错误及为什么错误；
4. `Stronger answer`：给出更好的结构或关键词；
5. `Retry`：要求用户用自己的话重新回答一题关键问题。

只有当用户能独立表达核心因果关系时才通过。语法不完美不阻塞；概念错误、把模型建议当执行事实、忽略批准或幂等边界必须阻塞。

如果错误来自未讲解术语、跳步或不合适的题目难度，责任在教学设计：题目状态标为 `DEFERRED`，模块回到 `EXPLAINING`，不记录用户失败或 `RETRY`。`RETRY` 只用于用户在明确 ready 后真实作答、且核心因果关系仍需修正的情况。

在向用户发出反馈的同一轮，Codex 把 `Correct / Missing / Incorrect / Stronger answer / Retry`、本轮证据和题目状态追加到同一记录。`Stronger answer` 保存结构与关键词，不覆盖用户原始回答。重答继续追加 attempt，不重写历史。

### 4.7 Record & Review

每道已作答题都进入主动回忆队列，默认复习间隔为首次通过后的 `+1d / +3d / +7d / +14d`：

1. `.learning/notes/INDEX.md` 记录下一次到期时间与掌握状态；
2. 到期后 Codex 先重新提问，不展示旧答案或反馈；
3. 用户回答后，追加 `Review attempt`、反馈和新证据；
4. 回答稳固则进入下一间隔；核心因果错误则降为 `RETRY` 并缩短到 `+1d`。

复习记录只保存结构化学习内容，不复制整段会话。尚未到期的未来复习不阻塞当天开发；已经到期且属于下一模块前置知识的题目必须先复习。

### 4.8 Next Module

进入下一模块前，Codex 输出一行模块结论：

```text
Module N: PASS — evidence: <test/demo>, user explained: <concept>, remaining gap: <optional>
```

如果未通过，状态为 `RETRY`，继续当前模块，不扩写后续代码。

每次教学在稳定停顿点结束都构成一轮学习，包括 Explain/Q&A 暂停、readiness 确认以及 `PASS / RETRY`。在开始下一轮 Build、讲解、重答或下一模块前，Codex 必须运行相关检查，同步 `.learning/progress.md` 与 notes，并创建一个只包含本轮实现、测试和学习记录的 Git commit；不得把多轮学习合并成一个提交。

## 5. 停顿规则

### 5.1 必停点

Codex 必须在以下时刻停止并等待用户：

- 当前模块最小行为已验证后；
- 完成讲解后进入 Learner Q&A，等待用户提问或确认 readiness；
- Challenge 题目已写入 notes 并提出后；
- 用户答案存在会影响后续架构理解的错误时；
- 需要用户在两个会改变技术设计的方案间做产品级选择时；
- 真实外部写操作、安装重型依赖或超出一天范围前。

### 5.2 不应停顿

以下情况由 Codex 在当前 Build 内自行处理：

- 格式化、lint、小型测试修复；
- 当前模块范围内的明显实现细节；
- 可通过仓库、官方文档或测试发现的答案；
- 不改变已确认产品与技术方向的局部命名选择。

### 5.3 一次只推进一个模块

即使 Codex 可以一次生成全部代码，也不得跨越停顿点批量完成多个教学模块。允许为当前模块创建接口或空 adapter，但不得提前实现下一模块核心行为。

## 6. 禁止直接替用户回答的边界

Codex 不得：

- 在未讲清前置概念和术语时直接出 Challenge；
- 把用户提问、要求重讲或“我不理解”标为 `RETRY`；
- 在 Challenge 同一轮附带标准答案；
- 用户尚未尝试时直接写出完整英文面试回答；
- 把用户回答改写成完美答案后直接判定通过；
- 用“代码能跑”代替用户对状态、权限、失败和取舍的解释；
- 用框架术语掩盖用户未理解的基础数据流；
- 为了赶进度跳过批准、幂等、评估或可观测性模块；
- 把教学提示、练习答案或模块进度写入 `PRD.md` 或 `TECH_DESIGN.md`。

### 6.1 提示阶梯

提示阶梯只在用户明确 ready、已经进入 Challenge 并至少尝试后使用。Challenge 之前的教学与自由问答必须充分解释，不受提示阶梯限制。用户在 Challenge 中卡住时按顺序提供帮助，每次只上升一级：

1. 指出相关文件或函数，不解释答案；
2. 指出输入与输出字段；
3. 给出二选一对比或反例；
4. 给出答案骨架并留出关键因果关系；
5. 用户至少尝试一次后，才给完整解释，并要求用户再次复述。

## 7. 源码讲解与技术选型规则

### 7.1 源码解释四问

Codex 必须先用以下四问完整示范一次源码讲解，再要求用户对核心组件回答：

1. 它接受什么输入并承诺什么输出？
2. 谁调用它，它又调用谁？
3. 它保存或改变了什么状态？
4. 它失败时如何被发现，是否可以安全重试？

核心组件至少包括：API route、graph node、Pydantic schema、permission policy、tool registry、checkpoint、memory repository、retriever、trace event 和 eval runner。

### 7.2 技术选型五段式

用户解释任何选择时使用：

```text
Context → Requirement → Choice → Trade-off → Production evolution
```

示例骨架只提供结构：

> “Because the demo needs ___ under a one-day constraint, I chose ___. It gives us ___. I did not choose ___ because ___. For production, I would revisit ___ when ___.”

Codex 必须追问至少一个反事实：“如果规模/并发/合规要求改变，这个选择何时失效？”

### 7.3 禁止只讲框架 API

讲解 LangGraph 时必须先讲 state、node、edge、checkpoint 和 side effect，再讲具体方法名。讲解 RAG 时必须先讲 query、candidate、score、evidence 和 guard，再讲 vector DB API。

## 8. 模块计划与停顿点

下表的 8 小时是工程实现预算，不是教学时长上限。onboarding 可以跨多个会话或多天；不得为了满足时间盒压缩基础讲解、跳过 Q&A 或催促用户进入 Challenge。

| 模块 | 预算 | Build 交付 | 停顿证据 | 用户必须解释 |
|---|---:|---|---|---|
| 0. Contract & Map | 20m | 确认 PRD/TECH 边界、目录和主流程图 | 用户能指出三份文档各自职责 | 一天范围、主用户价值、不可删核心 |
| 1. Domain & Fixtures | 45m | 邮件 fixture、状态枚举、结构化 schema、schema tests | 非法 action 被拒绝 | schema 如何阻止自由文本进入执行层；Pydantic Why/Why Not |
| 2. Model Boundary | 60m | FakeModel + live gateway 接口；结构化 email analysis | fake 输出稳定；schema repair 路径可见 | model proposal 与 system fact 的区别；provider abstraction |
| 3. Context & RAG | 70m | confirmed memory、LanceDB ingestion/retrieval、evidence refs | 正确资料进入 top 3；伪造 ref 被 guard | run state vs memory vs knowledge；Hit@3 与失败回退（英文至少一题） |
| 4. Graph & Planning | 90m | 显式节点、条件边、structured plan、safe tool execution | Newsletter 不写；Project 形成有序 plan | 节点数据流；为何不选开放式 ReAct；确定性与模型分工 |
| 5. Permission & Resume | 75m | risk registry、interrupt、approve/reject、checkpoint | 未批准零副作用；刷新后可恢复 | payload hash、批准作用域、checkpoint 与 side-effect 顺序 |
| 6. Reliability | 60m | retry 分类、idempotency、failure injection、partial status | 同一批准两次仅一个事件；失败可恢复 | at-least-once 风险、幂等 key、不可逆动作为何不能伪回滚 |
| 7. API, UI & Trace | 70m | Inbox、计划、批准卡片、timeline、API errors | 3 分钟主流程可见；错误不泄漏堆栈 | model→system→UX 链路；如何用 run_id 定位问题 |
| 8. Evals & Defense | 50m | 10-case eval、指标摘要、英语架构答辩 | 硬门槛通过；用户独立讲解 | metric 选择、失败 case、下一轮实验与生产演进 |

### 8.1 模块完成门槛

每个模块同时满足才通过：

- 行为证据：至少一个实际运行的测试、API 调用或 UI 行为；
- 源码证据：用户能定位至少一个入口和一个核心决策点；
- 解释证据：用户能回答 Why、Why Not 和一种失败；
- 边界证据：没有提前扩张到 Out of Scope。

## 9. 提问语言规则

- 模块 0-2：允许中文解释，关键词中英对照；
- 模块 3-6：Challenge 至少一题英文，用户用英文回答；
- 模块 7-8：Challenge 全英文，纠错先指出技术问题，再修正表达；
- Codex 不因口音或小语法错误阻塞，重点检查 architecture、trade-off、failure semantics 和 evidence；
- 英文修正应保留用户原意，不包装用户没有证明过的经验。

## 10. 每日验收

### 10.1 Product Demo Gate

用户在 3 分钟内完成：

1. 打开 Project Alpha 邮件；
2. 触发理解与计划；
3. 指出至少两条上下文来源；
4. 说明安全动作与高风险动作的区别；
5. 拒绝一次并证明无副作用；
6. 重新运行、批准、触发一次失败并恢复；
7. 展示最终 receipt、时间线和成本摘要。

### 10.2 Engineering Gate

- 必须运行 schema、permission、interrupt/resume、idempotency 和 eval 测试；
- 不接受“理论上通过”；只记录本次实际执行结果；
- 失败项必须标记为 `FAILED` 或 `NOT RUN`，不能用文字弱化；
- 用户随机选择一个 run，沿 `run_id` 解释从 API 到 graph、tool、audit 的证据链。

### 10.3 Interview Gate

用户不看稿回答以下 8 题，每题 60-90 秒：

1. What problem does ActMail solve, and why is it AI-native?
2. Walk me through the end-to-end architecture.
3. Why did you choose LangGraph instead of a prebuilt agent or a custom state machine?
4. How do you make model outputs structured and predictable?
5. How do permissioned actions pause and resume safely?
6. What happens if a tool succeeds but the process crashes before recording the result?
7. How do you evaluate retrieval, tool selection, safety, latency, and cost?
8. What would you change for production scale and real Gmail/Calendar integrations?

Codex 对每题按 `Technical correctness / Evidence / Trade-off / English clarity` 各 0-2 分评分。总分至少 12/16，且前 7 题任何一题不得为 0。

## 11. 学习进度与笔记

`.learning/` 包含两类用途不同的文件：

```text
.learning/
├── progress.md                 # 可删除的当前教学状态
└── notes/
    ├── INDEX.md                # 模块索引与到期复习队列
    └── module-<nn>-<slug>.md   # 持久 Challenge、回答、反馈与复习记录
```

### 11.1 进度状态

Codex 在 guided build 期间维护 `<repo-root>/.learning/progress.md`，只记录：

- 当前模块与 `NOT_STARTED / BUILDING / EXPLAINING / READY_FOR_CHALLENGE / AWAITING_ANSWER / RETRY / PASS`；
- 本次实际验证命令与结果摘要；
- 用户已经能解释的概念；
- 仍需重答的问题；
- 下一模块入口。

该文件是可删除的学习状态，不是产品或架构事实。若 `.learning/progress.md` 不存在，Codex 从模块 0 开始；若存在，必须先验证现有代码与记录一致，不能仅凭记录跳过模块。

### 11.2 持久学习笔记

`.learning/notes/` 是用户的长期复习材料，不属于可删除的运行状态；Demo reset、脚手架重建和进度清理均不得删除或覆盖它。每个模块笔记先保存教学内容：

- 本模块目标、前置知识和中英术语表；
- 白话解释、类比、具体输入/输出例子和源码带读；
- Behavior / Flow / Why / Why Not / Failure 的完整因果链；
- 用户在 Q&A 中的问题、mentor 的澄清、是否解决和剩余缺口；
- 可独立复习的摘要与英文关键词骨架。

进入考察后，每个 Challenge 记录至少包含：

- 稳定题号、模块、日期、题目和目标源码/证据；
- 用户原始回答与每次重答；
- mentor 的五段式反馈、实际验证证据和最终状态；
- `next_review_at`、复习次数和掌握状态；
- 一条适合主动回忆的简短提示，不附带答案。

Codex 在每次 Explain、Q&A、用户作答和反馈后自动更新笔记，无需再次请求用户确认。笔记保存经过组织的教学内容而非聊天转录；密钥、真实 PII、隐藏推理和无关聊天不得写入。

## 12. 中断与恢复教学会话

新会话开始时，Codex 按顺序执行：

1. 读取 `AGENTS.md`、`LEARNING_PLAYBOOK.md`、`PRD.md`、`TECH_DESIGN.md`；
2. 读取 `.learning/progress.md` 与 `.learning/notes/INDEX.md`（若存在）；
3. 检查当前代码、验证证据和笔记索引是否一致；
4. 先处理最多 2 道已到期且与当前模块相关的主动回忆题；
5. 用不超过 8 行复述当前模块、已完成行为、未解决问题和下一停顿点；
6. 从当前模块继续，不重新生成已完成模块，也不越过未回答 Challenge。

如果代码与进度记录冲突，以代码和实际测试为准，并把模块退回 `RETRY`。

## 13. AGENTS.md 索引契约

后续可在仓库根目录 `AGENTS.md` 的项目指令中加入以下稳定索引：

```md
## ActMail guided build

- Before implementing or explaining ActMail, read `PRD.md`, `TECH_DESIGN.md`, and `LEARNING_PLAYBOOK.md` from the repository root.
- For guided learning sessions, follow `LEARNING_PLAYBOOK.md` exactly: implement one module, stop at its Challenge, wait for the user's answer, correct it, and only then continue.
- Teach prerequisites and terminology, complete learner Q&A, and obtain explicit readiness before issuing any Challenge.
- Persist every explanation, source walkthrough, learner question, and clarification in the current module note before readiness.
- Never write teaching prompts, answers, or progress into `PRD.md` or `TECH_DESIGN.md`.
- Keep transient learning state only in `.learning/progress.md`.
- Persist Challenge questions, user answers, mentor feedback, and review attempts under `.learning/notes/`.
```

索引约束：

- 使用仓库根目录相对路径，不写个人机器绝对路径；
- 不复制本文全部规则到 `AGENTS.md`，避免双份规则漂移；
- `AGENTS.md` 只做入口，行为规则的唯一事实来源是本文；
- 修改文件名或路径前，必须先更新 `AGENTS.md` 索引并说明迁移；本项目默认禁止移动本文；
- PRD 或技术设计变化时，本文只更新受影响的模块停顿点，不复制需求或架构正文。

## 14. 完成与退出条件

只有在以下条件全部满足后，Codex 才能宣布 guided build 完成：

- PRD Definition of Done 已满足或明确记录未满足项；
- TECH_DESIGN 的权限、幂等、失败、评估和可观测性核心机制已有运行证据；
- 9 个模块全部为 `PASS`；
- 所有已回答 Challenge 均有完整笔记；到期复习已完成或明确保留在队列中；
- 用户通过 Product、Engineering、Interview 三个 Gate；
- 用户能明确说出至少三项 Demo 限制和对应生产演进；
- Codex 给出最终证据摘要，而不是继续增加功能。

若工程时间盒用尽但门槛未通过，Codex 应保留真实教学状态：尚未完成讲解为 `EXPLAINING`，已 ready 且作答需修正才是 `RETRY`。列出最小补课路径，不得用“基本完成”替代真实验收。
