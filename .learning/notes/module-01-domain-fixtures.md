# Module 1 — Domain & Fixtures · Notes

> 学习记录。本文件不是产品或架构事实。

## 模块目标

建立 domain schema 边界 + 种子 fixture + schema 测试。停顿证据：非法 action 被拒绝。

## 当前教学状态

- 状态：`AWAITING_ANSWER`
- Readiness：`READY`（用户 2026-08-11 明确"准备好了"）
- 讲解已完成：餐厅类比 + ProposedAction 逐行拆解
- 原 Challenge：`DEFERRED`（已用白话重讲替代）

## 当前 Challenge（白话 Q1，2026-08-11，状态 AWAITING_ANSWER）

**题目**：顾客（模型）递给收银台一张单子，菜名写的是 `slack.post`。请用大白话讲：收银台（Pydantic）拿到这张单子后会发生什么？走到哪一步、为什么退单？这道退单跟"registry（菜单的辣度登记表，模块 5 才有）"有没有关系？为什么？

**目标源码**：`app/domain/actions.py:64-73`（ProposedAction）、`:30/37/44/50/57`（5 个 Literal tool）。

**考察点**：slack.post 不在 5 张配料单的 Literal 里 → discriminator 找不到匹配分支 → 退单（ValidationError）；与 registry 无关（registry 是模块 5 risk 覆盖，不是工具名校验）。

**用户原始回答（2026-08-11）**：
> slack.post 会死在第一步，因为并不在定义中。它不是registry层。registry是模块5的risk覆盖，跟工具名合法性是两回事。

**反馈**：
- **Correct**：死在第一步（菜名检查）、不在定义中（不在 5 个 Literal 里）、与 registry 无关、registry 是模块 5 risk 覆盖跟工具名合法性两回事——核心因果独立成立。
- **Missing（非阻塞）**：可补术语锚点——"不在 5 张配料单的 `Literal` 里"、"discriminator='tool' 找不到匹配分支"、"退单=`ValidationError`"。
- **Stronger answer**：slack.post 不在 5 个 `Literal["..."]` 里 → discriminator 找不到匹配分支 → Pydantic 抛 `ValidationError`，单子进不了执行层；registry 是模块 5 的 risk 覆盖，根本不参与工具名校验。
- **状态**：`ANSWERED_PASS`

## 当前 Challenge（白话 Q2，2026-08-11，状态 AWAITING_ANSWER）

**题目**：我们收银台用"每道菜一张专用配料单，按菜名分流"（discriminated union）。另一种做法是"一张通用单子，菜名随便填、配料随便填一坨"（`tool:str + args:dict`）。请用大白话讲：(1) 如果用通用单子，顾客给 mail.send 塞一个 bcc（多余配料），会发生什么？跟现在专用配料单 + extra='forbid' 比有什么不同？(2) 一个真实理由：为什么选专用配料单而不是通用单子？

**目标源码**：`app/domain/actions.py:26`（extra="forbid"）、`:64-73`（discriminated union）；测试 `tests/test_domain_schema.py::test_extra_param_on_tool_rejected`。

**考察点**：通用单子 args:dict 不校验结构→bcc 溜进执行层；专用配料单 extra='forbid' 当场拒。Why: 类型约束前置 vs 收 dict 后判断。

**用户原始回答（2026-08-11）**：
> 如果是通用单子，顾客给 mail.send 塞一个 bcc（多余配料），通用表管不到，多余的信息会流进后台，后台需要自己判断单子对不对，但是它本身的职责只应该处理单子，不应该核验单子。当前的专用单子就会首先将问题单子也就是顾客自行添加配料的单子拦截在外层，每道菜一张专用配料单，按菜名分流。

**反馈**：
- **Correct**：通用单子管不到多余配料→bcc 溜进后台→后台被迫验单（职责错位，后厨只该做菜不该验单）；专用单子当场拦截问题单子；按菜名分流。核心因果独立成立，抓住了"职责分离"这个关键设计原则。
- **Missing（非阻塞）**：可补 `extra='forbid'` 机制名；第2问正面理由可更明确——"类型约束前置，把校验挡在边界"；反事实：bcc 这种隐藏副作用参数溜进执行层可能造成邮件泄露。
- **Stronger answer**：通用单子 `args:dict` 不校验结构 → bcc 溜进执行层 → 后台被迫验单（违反职责分离）；专用配料单 `extra='forbid'` 在 schema 边界当场拒，后台只管执行。理由：类型约束前置，校验在边界，业务逻辑不承担验单职责。
- **状态**：`ANSWERED_PASS`

## 模块 1 结论

```
Module 1: PASS — evidence: 9/9 schema tests green, user explained: discriminated union 把工具名校验+参数校验合并成一次 schema 校验、与 registry 无关；专用配料单 vs 通用单子的职责分离取舍, remaining gap: 补 extra='forbid' 机制名 + 反事实(bcc 泄露) 记入 spaced-review
```

**Spaced Review**：
- +1d (2026-08-12)：复述 slack.post 为何被拒 + 与 registry 无关。
- +3d (2026-08-14)：复述专用配料单 vs 通用单子的职责分离理由。
- +7d (2026-08-18)：补 `extra='forbid'` 机制名 + bcc 泄露反事实。

## 讲解记录（大白话 · 餐厅类比，2026-08-11）

用户反馈"术语看不懂、很迷茫"，改用餐厅收银台类比重讲，降低抽象度。

**类比映射**：
- 顾客 = 模型；单子 = 模型输出 JSON；菜单 = `ToolName` 枚举（5 道菜）
- 每道菜的配料单 = `MailSendArgs` 等 args model
- 收银台 = Pydantic；"按菜名翻配料单" = discriminated union；菜名字段 = discriminator（`tool`）
- 多余配料拒 = `extra="forbid"`；后厨 = 执行层（模块 4-5）

**收银台 4 步**：①菜名在菜单上吗 → ②按菜名翻配料单 → ③配料齐吗 → ④有多余料吗 → 全过才进后厨。

**核心因果**：菜名不在菜单 → 退（工具名校验）；配料缺/多 → 退（字段校验）。**工具名合法性与参数合法性是同一次 schema 校验，不分层**——这是 Q1 的关键纠正点。

**收银台管不到（留给后续模块）**：
- "收件人 Dana 是不是真人" → evidence guard（模块 4）
- "顾客说不辣 vs 菜单标辣" → registry 覆盖 `model_risk`（模块 5）
- "confidence 数字真假" → evidence guard（模块 4）

**Q1 纠正**：`slack.post` 死在收银台第①步（菜名不在菜单），**不是** registry 层；registry 是模块 5 的 risk 覆盖，跟工具名合法性是两码事。

**Q3b 答案**：保留 `model_risk` 是为在小票上展示"顾客说不辣 / 菜单说辣"的对比，让用户一眼看出"模型想降级、被系统拦下"。
**Why Not 通用单子**（`tool:str + args:dict`）：不认菜名、不管多余料，后厨得自己验单，失了边界拒绝这条停顿证据。

### 逐行拆解 ProposedAction（2026-08-11，actions.py:64-73）

用户要求拆 `ProposedAction = Annotated[Union[...], Field(discriminator="tool")]` 那一行，拆成 3 块：

- **`Union[5 个 args model]`** = 5 张配料单摞一起；一个行动提议可能是这 5 种工具形状之一。
- **`Field(discriminator="tool")`** = 使用说明：按 `tool` 字段分流，一步跳到对应配料单。不用它会挨个试 5 张，慢且歧义；这就是 "discriminated"（判别式）的含义。
- **`Annotated[X, Y]`** = 把类型 X 和说明 Y 打包成套装。因为"用 discriminator 分流"这条说明要贴到 Union 上，需要 Annotated 当贴标签工具。

**整行** = "5 张配料单 + 说明书：按 tool 分流"。Pydantic 看 tool → 跳配料单 → 检查配料；菜名不在 5 张 `Literal` 里 → 退单（ValidationError）。`slack.post` 就这样被拒。

**三概念速记**：Union=摞一起、discriminator=使用说明、Annotated=打包成套。

## Learner Q&A 记录

- 尚未开始模块 1 的自由问答。后续每个问题、mentor 澄清、补充例子、是否解决和剩余缺口都必须追加在这里，不能只保留在对话窗口。

## Build 证据

**改动文件**：
- `pyproject.toml`、`.gitignore`
- `app/domain/{enums,email,analysis,actions,plan}.py`
- `data/fixtures/emails.json`（4 封种子邮件）
- `tests/test_domain_schema.py`（9 测试）

**验证命令**：
```
.venv/bin/python -m pytest -q
```

**实际结果**：`9 passed in 0.02s`

**覆盖**：
1. 4 封 fixture 加载为 Email；
2. 合法 plan（safe + risky action）通过；
3. 未知工具名 `slack.post_message` 被拒；
4. 额外参数 `bcc` 被拒（extra="forbid"）；
5. 缺失必填字段被拒；
6. 字段约束违例（duration_minutes=999）被拒；
7. 空收件人列表被拒（min_length=1）；
8. 低置信度（<0.5）无 uncertainties 被拒（AC-8）；
9. confidence=1.5 越界被拒。

## 关键设计点

- `ProposedAction` 是 discriminated union，按 `tool` Literal 字段分发；`extra="forbid"` 阻止额外参数。模型只能提议预定义形状。
- `PlannedAction.model_risk` 是模型自报，注释明确 advisory only；registry 覆盖在模块 5。
- `EmailAnalysis` 有 `low_confidence_must_flag_uncertainty` validator：confidence<0.5 必须有 uncertainties（AC-8）。
- domain 零框架依赖，只 import pydantic/typing/enum。

## 原 Challenge 题目（已暂缓，未计作答失败）

### Q1. 源码追踪
一封邮件的某个 `ProposedAction` 从模型输出到被 `PlannedAction` 接受，要经过哪些校验？如果模型输出 `{"tool": "slack.post_message", ...}`，它会死在哪个机制、哪一行附近？请指出具体文件。

### Q2. 技术选型 Why / Why Not
为什么用 `discriminated union`（每种工具一个 args model + Literal tool 字段），而不是单一扁平 model（`tool: str` + `args: dict`）？至少给一个 Why Not 的真实替代方案及未选原因，并说出反事实：如果未来工具数量从 5 个涨到 50 个，当前选择何时会变痛？

### Q3. 失败 / 边界
`EmailAnalysis` 里我加了 `low_confidence_must_flag_uncertainty`（confidence<0.5 必须有 uncertainties）。这对应 AC-8。请回答：
(a) 这个 validator 放在 domain schema 层合适吗？有没有它**挡不住**的"伪造确定性"场景？
(b) `PlannedAction` 里 `model_risk` 是模型自报、注释说 advisory only。为什么还要存它？删掉不行吗？

## 用户作答状态

- 尚未进入正式作答。下一状态是 `EXPLAINING → READY_FOR_CHALLENGE`，不是 `RETRY`。

## Spaced Review

- 模块 5 Build 前：复述 discriminated union 如何阻止自由文本 + model_risk 为何 advisory。
