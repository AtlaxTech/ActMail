# Module 3 — Context & RAG · Notes

## 模块目标

建立检索与上下文边界：把项目文档（knowledge）和用户偏好（memory）分开存储，检索时返回带来源的 ContextHit，计划只能引用实际检索到的来源（evidence allowlist）。交付 KnowledgeStore（LanceDB ingestion + retrieval）、MemoryStore（幂等）、EvidenceGuard、FakeEmbedding。

停顿证据：正确资料进入 top 3（Hit@3）；伪造 ref 被 guard。

## 当前教学状态

- 状态：`PASS`（2026-08-11，三题全 PASS）
- Build：17/17 模块 3 测试绿；回归 34/34 全绿。
- Challenge：Q1（三状态区分，4 轮辨析）PASS；Q2（Hit@3 失败回退 + guard 关系）PASS；Q3（英文，RAG 核心概念）PASS。
- 核心掌握：三状态区分（run/memory/knowledge，邮件线程=run state 不进 memory）、Hit@3 失败回退（按收益：换 embedding > 改分块 > 调 threshold）、guard vs Hit@3 独立、RAG 核心概念（model 不检索/system 检索、chunk 省成本）、FakeEmbedding 中文分词失效、provider abstraction（EmbeddingProvider）、memory 形成机制（run state 存活期提取）。

## 前置知识（Foundation）

- 模块 2 的 provider abstraction：Protocol 抽象 vs 具体实现。模块 3 的 `EmbeddingProvider` 同模式（说明书≠人）。
- 模块 1 的 discriminated union + `extra='forbid'`：schema 边界挡非法形状。模块 3 的 evidence guard 是另一道边界——引用边界。
- TECH_DESIGN §9.2 三类状态、§10 RAG 组装。

## Vocabulary（术语表，中英对照）

- **RAG / 检索增强生成**：Retrieval-Augmented Generation。模型回答前先检索知识库，把资料塞给模型，让它"照资料回答"而非纯靠记忆。解决模型知识过时、不知私有数据、爱幻觉。模块 3 = RAG 的检索部分（ingest/retrieve/embed）+ ActMail 特有的 evidence guard（引用边界）。
- **run state / 运行状态**：一次邮件处理过程的临时状态（存 LangGraph checkpoint）。用完归档，不跨次累积。
- **long-term memory / 长期记忆**：跨 run 的用户确认偏好（存 `user_memories`）。只有用户明确确认才存。
- **knowledge / 知识库**：项目/政策文档及 embedding（存 LanceDB）。引用不可当用户偏好写回。
- **ContextHit / 上下文命中**：检索返回的一个资料块。带 `source_id`、`source_type`、`snippet`、`score`。
- **embedding / 嵌入**：把文本变成固定维度向量，让相似文本向量也相似。可比较、可检索。
- **FakeEmbedding / 假嵌入**：确定性 hash 嵌入，离线可重复。不语义，但测试稳定。
- **cosine similarity / 余弦相似度**：两个向量方向的一致程度。0=正交（无关），1=同向（最相似）。
- **ingestion / 摄取**：把文档切块、embedding、存入向量库。`content_hash` 去重。
- **content_hash / 内容哈希**：文本内容的 SHA256 指纹。未变则跳过重算（ingestion）/ 不重复存（memory）。
- **evidence_refs / 证据引用**：计划里引用的资料来源 ID。只能引用检索到的 ID。
- **evidence allowlist / 证据白名单**：检索返回的 `source_id` 集合。guard 检查 `evidence_refs` 是否都在里面。
- **Hit@3**：信息检索（IR）标准评估指标，RAG 沿用。检索返回的前 3 个结果里是否含正确答案：命中=1，没命中=0；一批 query 的命中率即 Hit@3 分数。来源：TECH_DESIGN §13 规定 Retrieval Hit@3 >= 90%；Playbook 模块 3 列为必考。为什么是 3：retrieve `max_hits=3`，评估"正确资料进 top 3"，3 是为控 prompt 长度。
- **idempotent / 幂等**：重复操作结果不变。memory persist 同一偏好两次只存一张。

## run/memory/knowledge 三状态速查表（Challenge 前复习，2026-08-11）

| 维度 | **run state**（运行状态） | **memory**（长期记忆） | **knowledge**（知识库） |
|---|---|---|---|
| **一句话** | "这次" | "这个人" | "大家" |
| **餐厅类比** | 这次请客的临时单子 | 老张的偏好卡 | 菜谱手册/政策手册 |
| **存什么** | 这次处理的中间状态（分析、计划、执行进度） | 用户确认的长期偏好 | 共享文档/政策 |
| **存多久** | 一次处理，用完归档 | 跨次，长期 | 长期，所有人共享 |
| **ActMail 存储** | checkpoint（模块 4/5 建）⏳ | `MemoryStore`（`memory.py`，in-process dict） | `KnowledgeStore` → LanceDB（`knowledge.py`） |
| **写入规则** | 系统自动（一次处理内） | **用户确认才写** | 管理员 ingestion，**运行时只读** |
| **幂等机制** | checkpoint | `content_hash`（user+content，`memory.py:18`） | `content_hash`（chunk text，`knowledge.py:32`） |

**禁止混用（三个典型错）**：
- ❌ **邮件线程当 memory** → 那是 run state，无限累积会让 memory 膨胀（TECH_DESIGN §9.2 明禁）
- ❌ **顾客偏好写进 knowledge** → 污染共享手册，个人评价不能进菜谱
- ❌ **knowledge 运行时写回** → knowledge 只读，检索结果不写回库

**关键区分（一句话记死）**：
- **run state** = 临时、一次、系统自动
- **memory** = 长期、个人、**用户确认才存**
- **knowledge** = 共享、**只读**、管理员维护

**为什么分开（三个失败场景）**：
1. 把 run state 当 memory → memory 无限膨胀 + 临时内容当偏好
2. 把 memory 写进 knowledge → 个人偏好污染共享知识
3. run state 不归档 → checkpoint 膨胀，下次处理受污染

## Analogy & Example（类比与例子）

**类比（接着餐厅）**：

| 代码 | 餐厅 | 作用 |
|---|---|---|
| LanceDB（knowledge） | 菜谱手册（政策、规则参考卡） | 查资料 |
| ingestion | 把手册按章节撕成卡片，每张编目 | 建库 |
| embedding | 卡片的索引号（文字→可比较的数字） | 检索依据 |
| FakeEmbedding | 固定规则编索引号 | 确定性测试 |
| retrieve | 顾客点单时按关键词翻卡片，取最相关 3 张 | 检索 |
| ContextHit | 翻到的那张卡片 | 检索结果 |
| evidence_refs | 后厨引用的卡号 | 计划证据 |
| evidence guard | 收银台检查后厨引用的卡号是否在给的 3 张里 | 防幻觉 |
| MemoryStore | 顾客个人偏好卡（"不吃辣"），跨次记住 | 长期记忆 |
| run state | 这次点单的临时单子 | 一次处理 |

**三类状态的关键区分**（本模块核心考点）：
- **菜谱手册（knowledge）** = 餐厅的参考资料，所有人共享，不能改成顾客偏好。
- **顾客偏好卡（memory）** = 某位顾客的个人记录，跨次记住，顾客确认才写。
- **临时单子（run state）** = 这次点单的状态，用完归档，不累积。

**禁止**：把整桌点单记录无限累积当"记忆"——那是 run state，不是 memory（TECH_DESIGN §9.2）。

**具体例子（输入/输出）**：
- 输入 query: `"Project Alpha meeting policy"`
- retrieve 返回: `[ContextHit(source_id="project_alpha::Meeting policy", score=0.22, snippet="Project Alpha requires a weekly sync...")]`
- 模型计划里 evidence_refs: `[EvidenceRef(source_id="project_alpha::Meeting policy")]` → guard 通过
- 模型若编造: `EvidenceRef(source_id="fabricated::x")` → guard 拒绝（不在 allowlist）

## Behavior（新增可观察行为）

1. `KnowledgeStore.ingest_dir()` → `(new_count, skipped_count)`；第二次调用 `new=0, skipped=all`（content_hash 去重）。
2. `KnowledgeStore.retrieve(query)` → 最多 3 个 ContextHit，`score ∈ [0,1]`，`source_type=KNOWLEDGE`。
3. `FakeEmbedding.embed(t)` 同 t 同向量，L2 归一化。
4. `check_evidence_refs(refs, hits)` → `GuardResult(ok, violated_refs)`；伪造 `source_id` → `ok=False`。
5. `MemoryStore.persist(user, content)` 幂等；同内容同 `memory_id`。

## Flow（数据流）

```
ingestion:
  data/knowledge/*.md
    → _split_markdown (按 ## 切块)
    → content_hash 去重 (跳过已存在)
    → FakeEmbedding.embed(chunk) → vector
    → LanceDB table (chunk_id, text, content_hash, vector)

retrieval:
  EmailAnalysis.retrieval_query
    → FakeEmbedding.embed(query) → qvec
    → LanceDB cosine top-5
    → 过滤 sim < threshold
    → cap at 3
    → list[ContextHit]

guard:
  AgentPlan.evidence_refs + retrieved ContextHit[]
    → allowed = {hit.source_id}
    → 每个 ref.source_id 必须 in allowed
    → 否则 violated → ok=False
```

## Source Walkthrough（带读）

### [context.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/app/domain/context.py)
- `ContextHit`：检索返回的资料块。`source_id` 是 evidence_refs 可引用的 ID。`score ∈ [0,1]`。`metadata` 存 doc_id/section/source_path。纯 domain，不导入 LanceDB。
- `MemoryCandidate`：用户确认的偏好。`content_hash` 是幂等 key。

### [embeddings.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/app/retrieval/embeddings.py)
- `EmbeddingProvider` Protocol：`name` + `dim` + `embed`。说明书，不是实现（同模块 2 ModelProvider）。
- `FakeEmbedding`：md5 hash token → 64 维，L2 归一化。重叠词重叠维度，所以 Hit@3 有信号。

### [knowledge.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/app/retrieval/knowledge.py)
- `_split_markdown`：按 `## ` 切块，intro 单独一块。
- `KnowledgeStore.ingest_dir`：读已有 content_hash set，跳过未变 chunk，只 embed 新 chunk。返回 `(new, skipped)`。
- `KnowledgeStore.retrieve`：cosine top-5 → `sim = 1 - distance` → 过滤 threshold → cap 3。返回 ContextHit。
- 只在 adapter 层碰 LanceDB；返回 domain ContextHit（调用方不碰 LanceDB）。

### [guard.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/app/retrieval/guard.py)
- `check_evidence_refs`：`allowed = {hit.source_id}`；`violated = [ref.source_id for ref not in allowed]`。集合差。

### [memory.py](file:///Users/qilong.lu/WorkDir/atlax-tech/ActMail/app/retrieval/memory.py)
- `MemoryStore.persist`：`content_hash(user_id + content)`；已存在则返回旧的；否则新建。幂等。

## Why / Why Not

1. **Why 三类状态分开**（run/memory/knowledge）：
   - 防止把邮件线程当 memory（TECH_DESIGN §9.2 禁止"完整邮件线程无限累积当 memory"）。
   - memory 是用户确认偏好（跨次、个人）；knowledge 是文档（共享、不可改偏好）；run state 是临时（用完归档）。
   - **Why Not 混在一起**：混了会泄漏（把文档当用户偏好写回）、膨胀（邮件线程无限累积）、不可追溯（来源不明）。
2. **Why evidence allowlist**：模型会幻觉引用不存在的文档。guard 用检索到的 `source_id` 集合兜底，伪造 ref 进不了执行。
   - **Why Not 信任模型引用**：模型可能编"看起来合理"的 source_id；没有 allowlist 就无法挡。
3. **Why FakeEmbedding**：确定性 + 离线，测试可重复。live embedding 联网+花钱+不稳定。
   - **Why Not 直接用 live**：测试脆（embedding 模型更新会变）、要密钥、慢。同模块 2 FakeModel 理由。
4. **Why content_hash dedup**：live embedding 贵，未变不重算；memory 同内容确认两次只存一张。
   - **Why Not 每次全量重算**：浪费钱（live）、重复 memory。
5. **Why cosine top-5 → threshold → max 3**：top-5 召回，threshold 过滤低质，max 3 控 prompt 长度。
   - **Why Not 直接 top-3**：可能混入低质；threshold 兜底。

## Failure（失败模式）

1. **模型伪造 evidence_ref**：`source_id` 不在 allowlist → guard `ok=False` → plan 被拒（模块 4 guard_plan 处理）。
2. **Hit@3 失败**：正确资料没进 top 3 → 模型缺证据 → 调 threshold/embedding/分块策略。Eval 监控（TECH_DESIGN §13 Hit@3 >= 90%）。
3. **FakeEmbedding 语义弱**：token hash 不懂同义词/语义。生产换 LiveEmbedding。模块 3 只验证流程，不验证语义质量。
4. **memory 重复确认**：content_hash 幂等，只存一张。不幂等则会累积重复偏好。
5. **ingestion 重复**：content_hash 去重，跳过未变 chunk。不去重则重复存储+浪费 embedding。

## Recap

**因果链**：文档切块 → embedding → LanceDB（ingestion，content_hash 去重）；query → embedding → cosine top-5 → threshold → max 3 → ContextHit[]（retrieval）；plan.evidence_refs 必须 ⊆ retrieved source_ids（guard 挡伪造）；用户确认偏好 → content_hash 幂等存 memory（跨次）。

**三状态速记**：run state=临时单子 / memory=顾客偏好卡（跨次、确认才存）/ knowledge=菜谱手册（共享、不改偏好）。

**两道边界**：schema 边界（模块1，挡非法形状）+ evidence 边界（模块3，挡伪造引用）。

## Build 证据（2026-08-11）

- 命令：`.venv/bin/python -m pytest -q` → **34 passed in 1.09s**（m1: 9 + m2: 8 + m3: 17）。
- 交付：`app/domain/context.py`、`app/retrieval/{embeddings,knowledge,memory,guard}.py`、`data/knowledge/*.md`（4 份）、`tests/test_context_rag.py`（17 tests）。
- commit: `0eb1610 feat(retrieval): add context & RAG with LanceDB and evidence guard`。
- 停顿证据：Hit@3 测试绿（project_alpha 进 top 3）；伪造 ref 测试绿（guard 拒绝）。

## Learner Q&A 记录

- 2026-08-11：Build 完成，讲解已写入。待用户提问。
- 2026-08-11（Q1）：用户问"模块三是和 RAG 相关的知识么？"。答：是。RAG = Retrieval-Augmented Generation（检索增强生成），模型回答前先检索知识库再生成。模块 3 = RAG 检索部分（ingest/retrieve/embed）+ ActMail 特有的 evidence guard（引用边界）。已在 Vocabulary 补 RAG 词条。
- 2026-08-11（Q2）：用户反馈"Hit@3 突然冒出来，不知道从哪来"。根因：讲解直接用 Hit@3 没先定义。补：Hit@3 是 IR 标准指标（前 3 含正确答案则命中），来源 TECH_DESIGN §13（>= 90%）+ Playbook 模块 3 必考。已强化 Vocabulary 的 Hit@3 词条。
- 2026-08-11（Q3）：用户要求"从大到小详细讲解 RAG"，背景是对 RAG 只停留在概念层、模糊感觉和 embedding model 相关。完整讲解记入下方"RAG 深度讲解"大节。用户要求：note 事无巨细增量记录，包括辨析和答错，修改原文用 ~~strikethrough~~ + 注释。

## Challenge 记录

### Q1（三状态区分）— PASS（经过 4 轮辨析，2026-08-11）

**题目原文**：
> ActMail 处理一封邮件时，下面四样东西分别属于 run state / memory / knowledge 哪一类？为什么？
> 1. 这封邮件的 `EmailAnalysis`（模型分析结果）
> 2. 用户上周确认的"我喜欢早上开会"偏好
> 3. `project_alpha.md` 里的 "Meeting policy" section
> 4. 检索返回的 `ContextHit` 列表
> 再问：有人提议"把每次处理的邮件线程都存进 memory，方便下次参考"，对不对？为什么？
> 作答要求：分类 + 理由（用速查表的"写入规则/存多久/谁能改"说）+ 一个限制或失败场景。

**用户原文（第一次作答）**：
> 1. EmailAnalysis 属于 run state。因为是这次的分析结果
> 2. 用户偏好属于memory。因为memory存的就是用户确认的长期偏好。知识库存的是大家、长期、共享的规则和政策
> 3. project_alpha.md 里的 "Meeting policy" section 属于长期政策，所以属于knowledge
> 4. 检索返回的 ContextHit 列表 属于run state，因为是当下的运行结果。
> 有人提议"把每次处理的邮件线程都存进 memory，方便下次参考" 这个策略不对，应该存入knowledge。因为这不是属于某个用户的个人偏好，而是属于长期策略。当然如果这个规则只属于用户个人的喜好那么可以为这个用户单独存储，但如果是大家都需要的长期偏好那么就应该存进knowledge

**摘要**：四分类全对（EmailAnalysis=run state、偏好=memory、Meeting policy=knowledge、ContextHit=run state）。第二问"邮件线程存哪"答错——说"应该存 knowledge，因为是长期策略"。

**反馈**：分类 PASS。第二问错——邮件线程是某次具体沟通，不是共享政策。knowledge 是管理员维护的共享政策（`project_alpha.md`），运行时只读，塞邮件会污染 + 语义不对。正确：邮件线程=run state。

**用户原文（Retry 1）**：
> 你这个题问的有问题。线程确实属于run state。但是用户说存线程用来参考。参考动作对于用户是有价值的至少应该属于用户偏好，但是是否应该存入知识库有待商榷（从单一场景判断确实不应该存入知识库）

**反馈**：参考价值 ≠ 偏好。memory 存抽象稳定的个人习惯（"我喜欢早上开会"），不存原始具体事件（邮件内容）。把邮件线程塞 memory：① 不是偏好；② 无限累积膨胀（TECH_DESIGN §9.2 明禁）。

**用户原文（Retry 2，深问）**：
> 如果不先存怎么提取呢？我理解run state会随着每次的新操作而释放旧操作，那么LLM永远不可能记住重复操作，只会记住用户当下需要让模型做什么

**用户原文（Retry 3，再深问）**：
> 那我需要先问你一个问题：如果用户说的参考是指每次邮件的线程中都存在同样的操作呢？重复操作难道不应该放入memory作为参考么？难道要让用户每次都告诉LLM应该怎么做？

**辨析（关键教学点）**：
1. run state "归档" ≠ "销毁"——处理完冻结，可审计可恢复。
2. 提取发生在 **run state 存活期间**（这次处理中），不是"先存再提取"。流程：邮件进来→分析→识别候选偏好→用户确认→persist→run state 归档。
3. 跨次重复靠 **memory 累积提取的偏好**（每次提取一点），不是存所有邮件。
4. 餐厅类比：服务员从每次点单提炼偏好记到偏好卡，不是存所有点单单子。偏好卡累积→越来越懂顾客。
5. ActMail 状态：`MemoryStore.persist` 机制已建；"从邮件自动提取 MemoryCandidate"的节点模块 4/5 建。
6. 重复模式该存哪：个人习惯→memory（用户确认），通用规则→knowledge（政策文档）。存的是"提取的偏好/规则"，不是原始邮件线程。

**用户原文（最终复述，PASS）**：
> 因为邮件线程属于run state，重复模式会从run state的生命周期中提取，run state不是用完就销毁

**核心因果**：邮件线程=run state（不进 memory/knowledge）；提取在 run state 存活期发生；跨次重复靠 memory 累积偏好（不是存邮件）。

**Spaced Review**：+1d（08-12）复述"邮件线程 vs 提取偏好"区分；+7d（08-18）复述 memory 形成机制。

### Q2（Hit@3 失败回退 + guard 关系）— PASS（2026-08-11）

**题目原文**：
> 场景：ActMail 的 eval 发现两个 query 的检索结果不一样：
> - query `"Project Alpha meeting policy"` → Hit@3 命中（`project_alpha::Meeting policy` 进了 top-3）
> - query `"开会规则"` → Hit@3 失败（`project_alpha::Meeting policy` 没进 top-3）
> 1. 为什么 `"开会规则"` 漏召回，`"Project Alpha meeting policy"` 能命中？（提示：FakeEmbedding 的机制是什么？为什么中文同义词匹配不上？）
> 2. Hit@3 失败后怎么排查 + 优化？给至少 3 种方向，按收益从高到低排序，并说明每种的成本/代价。
> 3. Hit@3 失败时，evidence guard 会怎样？guard 和 Hit@3 是什么关系？（关键：guard 管的是"引用真不真"还是"检索对不对"？两者独立吗？）

**用户原文（第一次作答）**：
> 1. FakeEmbedding 只能验证"检索流程能跑通"，不验证语义质量。生产必须换 LiveEmbedding（真实语义模型）才有同义词召回能力。测试用它是为了确定性+离线（同输入永远同向量，不联网）。
> 2. Hit@3 失败回退（fallback，按代价从低到高）：调 threshold（阈值调低，让更多卡片进来，可能混入低质）；改分块（调 _split_markdown 策略）；换 embedding（FakeEmbedding → LiveEmbedding）；监控（Eval 跑 Hit@3，TECH_DESIGN §13 要求 ≥90%）。
> 3. Hit@3 失败 = 检索质量问题（knowledge.py retrieve 的事）；evidence guard = 引用边界问题（guard.py 的事）。两者独立：就算 Hit@3 失败，guard 照样只让模型引用实际检索到的那 3 张。guard 不负责"检索对不对"，只负责"引用真不真"。两道关各管各的。

**摘要**：Q1 方向对（FakeEmbedding 不语义）但缺 token 层面机制。Q2 列了 4 种方向但按"代价从低到高"排（问的是收益）+ 把监控当优化手段。Q3 完全对（guard/Hit@3 独立）。

**反馈**：Q3 PASS。Q1 缺 token 机制（为什么 cosine=0）。Q2 排序维度错（代价 vs 收益）+ 监控是发现手段不是优化手段。

**用户原文（Retry，PASS）**：
> 1. FakeEmbedding 用 text.lower().split() 按空格分词。"开会规则"实际只split出了一个token因为中文无空格，并且和英文文档token完全不重叠原因是FakeEmbedding 不懂语义 + 按空格分词对中文失效（中文没空格，整句一个 token）。
> 2. LiveEmbedding收益最大，直接解决同义词/跨语言，针对本场景的根因。改分块也可以解决但是切的太碎会丢失上下文。调整threshold能治标但是噪音很多

**Retry 摘要**：Q1 — `"开会规则"` 中文无空格 → `split()` 出一个 token → 和英文文档 token 不重叠 → cosine=0。根因：FakeEmbedding 不懂语义 + 按空格分词对中文失效。Q2 按收益：① 换 LiveEmbedding（最大收益，针对根因治本）；② 改分块（切太碎丢上下文）；③ 调 threshold（治标，噪音多）。监控是发现不是优化。

**Spaced Review**：+1d（08-12）复述 FakeEmbedding 中文分词失效 + Hit@3 优化排序；+7d（08-18）复述 guard vs Hit@3 独立。

### Q3（English, RAG core concept）— PASS（2026-08-11）

**题目原文（English）**：
> 1. Why do we say "the model does not retrieve, the system retrieves" in RAG? What does the model actually do?
> 2. How does chunk + retrieve save context cost compared to feeding the whole document to the model? Give a concrete numbers example (e.g., 50000-token doc vs top-3 chunks).
> 3. Give one piece of evidence from ActMail's code showing the system retrieves BEFORE the model is called.

**用户原文（第一次作答，English）**：
> 1. Model decides what information it needs; the system finds it; the model uses it to answer. In RAG, the LLM itself does not search the knowledge base. The retrieval system does that. The system takes the user query, searches the vector database or another search index, selects the most relevant chunks, and puts those chunks into the model's context. The model's job is mainly reasoning and generation. It reads the retrieved evidence, understands the question, combines the relevant information, and generates the final answer. The model may also help rewrite the search query or decide what to search for, but the actual retrieval is still performed by deterministic system components such as a retriever, vector database, or search engine.
> 2. Chunking and retrieval reduce context cost because we only send the relevant parts of a document to the LLM instead of sending the entire document every time. For example, imagine we have a 50,000-token document. If we put the whole document into the prompt, one request may contain roughly: 50,000 document tokens + 500 tokens for the question and instructions = 50,500 input tokens. Now suppose we split the document into chunks of around 800 tokens and retrieve the top 3 chunks. Then we send only: 3 × 800 = 2,400 retrieved tokens plus around 500 tokens for the question and instructions. So the total input becomes roughly 2,900 tokens instead of 50,500 tokens. That reduces the context passed to the LLM by about 94%, or roughly 17 times less input. This reduces token cost and usually improves latency. It can also improve answer quality because the model sees a smaller and more relevant context instead of having to find useful information inside a very large document. The trade-off is retrieval quality. If the correct chunk is not retrieved, the model cannot use information it never received.
> 3. `app/retrieval/knowledge.py#L122-155` This piece of code shows the system retrieves before the model is called.

**摘要**：Q1 完全对（model 推理+生成，system 检索，deterministic components）。Q2 完全对（50000 vs 2900，减 94%/17 倍，trade-off 检索质量）。Q3 方向对但缺流向（只引用 retrieve 方法，没点明 ContextHit 流向 build_plan）。

**反馈**：Q1/Q2 PASS。Q3 缺"retrieve 产出 ContextHit → build_plan 消费"的流向证据。

**用户原文（Retry，PASS，English）**：
> `app/retrieval/knowledge.py#L122-155` This piece of code returns list[ContextHit] and then build_plan(context: list[ContextHit], ...) consumed that and ContextHit as the evidence would be added into prompt. So In terms of timing, retrieve comes before build_plan (workflow orchestration module 4 is built, but the interface contract already exists).

**Retry 摘要**：retrieve 返回 `list[ContextHit]` → `build_plan(context: list[ContextHit])` 消费 → ContextHit 作为 evidence 加进 prompt → 时序 retrieve 先于 build_plan（workflow 模块 4 建，接口契约已存在）。

**Spaced Review**：+1d（08-12）复述 retrieve→build_plan 流向；+7d（08-18）复述"model 不检索/system 检索"英文表达。

### 模块 3 PASS 总结（2026-08-11）

- 三题全 PASS（Q1 4 轮辨析、Q2 一次 retry、Q3 一次 retry）。
- 核心掌握：三状态区分（邮件线程=run state，不进 memory/knowledge）、Hit@3 失败回退（按收益排序）、guard vs Hit@3 独立、RAG 核心概念（model 不检索/system 检索、chunk 省成本 94%）、FakeEmbedding 中文分词失效、memory 形成机制（run state 存活期提取）、provider abstraction（EmbeddingProvider）。
- evidence: 17/17 模块 3 测试绿；回归 34/34 全绿。
- remaining: workflow 编排（retrieve→build_plan 串联）模块 4 建。

## RAG 深度讲解（从大到小，2026-08-11 用户要求详细讲解后增量记录）

> 用户背景：对 RAG 只停留在概念层，模糊感觉与 embedding model 相关。以下从"为什么存在"到"ActMail 落实"逐层拆解。

### 第一层：RAG 为什么存在

纯 LLM（大语言模型）本质是"读大量文本后学会预测下一个词"。它有三个固有限制：

1. **知识截止**（knowledge cutoff）：模型训练到某个日期就不更新了。问"今天的新闻"，它不知道。
2. **不知私有数据**：企业内部文档、个人笔记、ActMail 的项目政策——模型训练时没见过，脑子里没有。
3. **幻觉**（hallucination）：遇到不知道的，模型不承认"不知道"，而是编一个看起来合理的答案。

**餐厅类比**：
- 纯 LLM = 后厨**闭卷考试**：只能凭脑袋记的做菜。新菜谱没学过就做不出，或瞎编一道。
- RAG = 后厨**开卷考试**：做菜前先翻菜谱手册（检索），照手册做。

**RAG 核心思想一句话**：与其让模型记住所有知识（不可能），不如回答前先查资料，把资料塞给模型，让它照资料回答。

**辨析：RAG ≠ embedding**。用户初始理解"模糊感觉和 embedding model 相关"——对，embedding 是 RAG 的核心技术之一（第三层讲），但 RAG 不等于 embedding。embedding 是"把文字变向量"的工具；RAG 是"检索+生成"的完整流程，embedding 只是其中一环。

### 第二层：RAG 标准三阶段

RAG 分三个阶段（**前两个是模块 3 的重点，第三个是模块 4**）：

#### 1. Indexing / 索引阶段（离线，建库，一次性或定期）
- **Load**：加载文档
- **Split / Chunk**（切块）：文档太长，切成小块
- **Embed**：每块用 embedding model 转成向量
- **Store**：向量 + 原文 + 元数据存入向量库

#### 2. Retrieval / 检索阶段（在线，每次查询）
- **Embed query**：用户问题转成向量
- **Search**：向量库里找最相似的 top-k 块
- **Filter**：过滤低分

#### 3. Generation / 生成阶段（在线）
- **Augment**（增强）：把检索到的块拼进 prompt（"根据以下资料回答：..."）
- **Generate**：模型基于资料生成答案

### 第三层：每阶段的关键技术

#### Embedding（嵌入）—— RAG 的基础
- **是什么**：把文本变成固定长度的数字向量（如 64 维、1536 维）。
- **为什么需要**：让"语义相似"**可计算**。两段文本语义相近 → 向量相近 → 余弦相似度高。文字本身没法直接比"相似度"，转向量后才能算。
- **怎么做**：embedding model 把语义编码进向量空间。训练好的 embedding model 让"猫"和"小猫"的向量近，"猫"和"汽车"的向量远。
- **ActMail**：FakeEmbedding 用 token hash（不语义，但确定性，测试稳定）；生产换 LiveEmbedding（真实语义模型）。

#### Chunking（分块）
- **为什么**：文档太长放不进 prompt；检索要精确到段落而非整篇（整篇返回=没检索）。
- **怎么切**：按字符数 / 按标题 / 按语义。ActMail 按 `##` 标题切（`_split_markdown`）。
- **取舍**：太大→一个块混多主题（召回粗）；太小→丢上下文。

#### Vector store（向量库）
- 存向量 + 原文 + 元数据，支持相似度搜索。
- ActMail 用 LanceDB（本地嵌入式，无独立服务；对比 Pinecone/Qdrant 要起服务）。

#### Similarity search（相似度搜索）
- **怎么比**：cosine similarity（余弦，看方向）、L2（欧氏距离，看绝对距离）。
- ActMail 用 cosine：0=正交（无关），1=同向（最相似）。
- **top-k + threshold**：召回 top-k 个最相似的，过滤低于阈值（threshold）的。

### 第四层：ActMail 模块 3 落实

| RAG 阶段 | ActMail 代码 | 餐厅类比 | 做完了没 |
|---|---|---|---|
| Indexing | `knowledge.py` `ingest_dir` + `embeddings.py` `FakeEmbedding` | 把菜谱手册撕成卡片编目 | ✅ 模块3 |
| Retrieval | `retrieve`（cosine top-5 → threshold → max 3） | 翻卡片找最相关 3 张 | ✅ 模块3 |
| Generation | 模块 4 `build_plan`（把 ContextHit 塞 prompt） | 后厨照卡片做菜 | ⏳ 模块4 |

**模块 3 只做了 Indexing + Retrieval，Generation 留给模块 4。** 所以模块 3 的代码是"建库 + 检索"，还没到"把检索结果喂给模型生成"。

### 第五层：ActMail 的取舍 + 比标准 RAG 多的两点

#### ActMail 的 RAG 是轻量演示版（TECH_DESIGN：不追求通用 RAG）
- 只 4 份文档，不做 hybrid rerank（混合检索重排）
- FakeEmbedding 不语义，只验证**流程能跑通**
- 生产换 LiveEmbedding 才有真实语义质量
- Hit@3 监控检索质量（≥90%）

#### ActMail 比标准 RAG 多的两点（ActMail 的"边界"风格）
1. **evidence guard**（`guard.py`）：标准 RAG 检索完就完了，模型用不用、怎么用不管。ActMail **强制** `evidence_refs` 只能引用检索到的 `source_id`——编造引用被挡。这是把模块 1/2 的"边界"思路用到引用上。
2. **三类状态分开**（run/memory/knowledge）：标准 RAG 不强调这个。ActMail 明确禁止把邮件线程当 memory、禁止把 knowledge 当偏好写回。

### 面试视角（用户提到 RAG 是面试高频点）

- **"什么是 RAG"** → 第一层（闭卷 vs 开卷，解决知识截止/私有数据/幻觉）。
- **"RAG 流程"** → 第二层（Indexing → Retrieval → Generation）。
- **"embedding 是什么/为什么"** → 第三层（文字→向量，让相似可计算）。
- **"怎么切块/为什么"** → 第三层 Chunking（太大粗、太小丢上下文）。
- **"cosine vs L2"** → 第三层（方向 vs 绝对距离）。
- **"RAG 怎么评估"** → Hit@3 / Hit@k（检索质量）+ 答案准确性（生成质量）。
- **"你的项目 RAG 有什么特点"** → 第五层（evidence guard 强制引用、三状态分开、FakeEmbedding 确定性测试）。

## RAG 深度讲解补充（2026-08-11 Q4，用户追问后的细化，逐字记录）

> 用户反馈：原"RAG 深度讲解"是提纲不是深度，带来更多问题。要求彻底讲明白 RAG 和 embedding。以下逐题深入，带具体例子。用户原话："你的深度讲解一点都不深度，反而带来了更多的问题。我需要你不能糊弄我。"

### Q1：RAG 一定要用 embedding 吗？什么时候用/不用？

**不一定。** RAG 的核心是"检索+生成"，"检索"这一步有多种实现：

| 检索方式 | 怎么匹配 | 要不要 embedding | 优势 | 劣势 |
|---|---|---|---|---|
| **关键词检索**（BM25/Elasticsearch） | 词频匹配，TF-IDF 变体 | 不用 | 精确（产品型号、人名、错误码）、便宜、成熟 | 词不同就漏（"开会规则"匹配不上"meeting policy"） |
| **语义检索**（向量） | embedding→向量相似度 | 用 | 懂语义（同义词、跨语言）、召回广 | 不精确（语义相关但答案不对也会召回）、要 embedding 成本 |
| **混合检索**（hybrid） | BM25 + 向量加权融合 | 用 | 两者优势叠加，准确性最高 | 复杂、成本中等 |

**什么时候用 embedding**：用户问题和文档**用词不同但语义相同**时（"开会规则" vs "meeting policy"），关键词匹配不上，embedding 能匹配。文档量大、自然语言表述多样时。

**什么时候不用 embedding（关键词就够）**：查精确关键词（产品型号 `SKU-123`、人名、错误码 `ERR_404`）；文档量小、术语统一；成本敏感。

**"用普通 LLM 做检索"会怎样**（用户问：向量库用普通 LLM vs embedding 模型）：
- 如果用 LLM 读完所有文档再回答（无检索）：上下文放不下、每次调用要传全部文档，**成本爆炸**（LLM 按 token 计费）。
- 如果用 LLM 做相似度判断检索：**太慢太贵**——LLM 推理一次几百毫秒、几分钱；embedding 推理一次几毫秒、几厘钱。差 2-3 个数量级。
- embedding model 是**专门为"文本相似度"训练的小模型**，比通用 LLM 快、便宜、且相似度质量更高（专精）。所以**检索用 embedding，生成用 LLM，各司其职**——这是 RAG 成本可控的关键。

**成本与准确性**：embedding 检索便宜+快+语义召回好，但可能召回"语义相关但答案不对"的；关键词精确但漏语义；**hybrid 准确性最高、成本中等**，是生产主流。RAG 的成本主要是：ingestion 一次性 embedding（每块一次）+ 检索时 query embedding（每次一次）+ 生成时 LLM 调用。**embedding 成本远低于 LLM 生成**。

#### 辨析补充（2026-08-11 用户追问：chunk 是否强制 embedding）

> 用户原话："既然 RAG 的作用是检索+生成但是目前大多数 RAG 的相关技术都是进行 chunk 然后做向量数据库，那么在我的理解中 RAG 就是和 embedding 绑定的，为什么还说 embedding 可有可无呢？既然说了 LLM 成本高幻觉高那么必然要使用 chunk 技术，一旦 chunking 那么不是就必须要用 embedding 模型了么？"

**核心区分：概念上可选 vs 实践上主流**

- **概念层面**：RAG 的定义是"检索+生成"。检索这一步可以用关键词（BM25，不用 embedding）、向量（embedding）、或混合。所以**从 RAG 的定义看，embedding 不是必要条件**。BM25 + LLM 生成，也是 RAG（关键词版 RAG）。
- **实践层面**：为什么大多数 RAG 项目用 embedding？因为自然语言场景下，用户问题和文档**用词不同但语义相同**太常见（"开会规则" vs "meeting policy"），关键词检索召回差。embedding 解决了语义匹配。所以**主流 RAG = 向量 RAG**，embedding 几乎总会用。
- **准确说法**：**embedding 在概念上可选，在实践中是主流选择**。原 Q1 说"可有可无"是指概念上，但没说清实践上几乎总会用——这是表述问题。

**用户的逻辑链断点：chunk ≠ 必须 embedding**

用户推理："LLM 成本高幻觉高 → 必须 chunk → chunk 了就必须 embedding"。**断在第三步**。chunk 和 embedding 是两个**独立**步骤：
- **chunk** = 把文档切块（解决"文档太长"）
- **embedding** = 把块变向量（解决"语义匹配"）

chunk 之后，检索方式可选：
- 在块上建**倒排索引**做 BM25 关键词检索（不用 embedding）
- 在块上算 **embedding** 做向量检索
- 两者混合

**chunk 不强制 embedding**。chunk 是"把大变小"，embedding 是"把文字变向量"，两件事。

**餐厅类比**：
- chunk = 把菜谱手册撕成卡片（不管后面怎么查）
- embedding = 给卡片编"语义索引号"
- 关键词检索 = 按卡片上的字查目录
- 向量检索 = 按语义索引号查

撕了卡片（chunk）后，可以按字查（关键词），也可以按语义查（embedding）。**撕卡片不强制编语义号**。

**ActMail 代码里 chunk 和 embedding 是分开的**（`knowledge.py`）：
- `_split_markdown` = chunk（按 `##` 切块）——这一步**没有** embedding
- `ingest_dir` 里 `self._embedder.embed(chunk_text)` = embedding——**另一步**
- `retrieve` 里 `cosine` 搜索 = 向量检索

如果 ActMail 改成关键词 RAG：保留 `_split_markdown`（chunk），去掉 embedding，改用 BM25 在块上搜索——**还是 RAG**，只是检索方式不同。

**总结**：RAG 定义上不强制 embedding，但实践主流用 embedding。chunk 和 embedding 是独立步骤，chunk 不 imply embedding。

#### 辨析补充 2（2026-08-11 用户追问：不用 vector 时 chunk 的意义在哪）

> 用户原话："但是我既然都 chunking 了也就是把大变小了，如果不引入 vector 那 chunking 的意义在哪里？就为了把大上下文切成小段喂给模型么？"

**chunk 的两大意义**：
1. **检索粒度（核心）**：让检索（不管关键词还是向量）返回"最相关片段"而非"整篇"。不 chunk，检索没意义。
2. **上下文控制（次要）**：控制塞给模型的长度和成本。

用户说的"切小喂模型"是第 2 点。但**第 1 点才是 chunk 存在的根本原因**。

**具体例子：不 chunk vs chunk（用 BM25 关键词检索，不用 vector）**

ActMail 的 `project_alpha.md` 含 `## Overview` / `## Team` / `## Meeting policy` 三个 section。

**不 chunk（整篇一个 unit）**：
- BM25 搜 "meeting policy" → 返回**整篇文档**（整篇含这俩词）
- 模型拿到整篇，要自己在里面定位 meeting policy 那段
- 问题：召回粗、模型要自己找、成本高、可能漏

**chunk 后（按 `##` 切 3 块）**：
- BM25 搜 "meeting policy" → 返回 **"Meeting policy" 那个块**（那个块 "meeting""policy" 词频密度最高）
- 精确召回，模型直接拿到相关段

**所以 chunk 让 BM25 关键词检索也有意义**——它把检索粒度从"文档级"细化到"段落级"。不用 vector，chunk 照样有用。

**关键澄清**：
- chunk 是为**检索**服务的，不是为 **vector** 服务的。
- vector 只是检索的一种实现方式。BM25 是另一种。
- 只要你要"检索"（不管哪种），就需要 chunk 来定义"返回多细的片段"。

**三种情况对比**：

| 方案 | chunk? | 检索? | 意义 |
|---|---|---|---|
| 长上下文（全塞） | 不 chunk | 不检索 | 把整篇塞 prompt，成本高，文档多了放不下 |
| chunk 不检索 | chunk | 不检索 | **没意义**（切了但不检索，还是全塞？切来干嘛） |
| chunk + 检索（BM25 或 vector） | chunk | 检索 | RAG，返回最相关块，精确+省成本 |

**一句话**：chunk 的意义在于配合检索。不检索的 chunk 没意义；检索（不管关键词还是向量）都需要 chunk 来定义粒度。chunk 为检索服务，不为 vector 服务。

#### 辨析补充 3（2026-08-11 用户追问：模型是不是一块一块去检索？最根本的概念纠正）

> 用户原话："我把整段长上下文喂给模型检索，和切成小块喂给模型检索，本质上不都是把完整的内容喂给模型么？难道小块喂给模型就能少用点上下文窗口么？模型不还是要一块一块去检索？那跟把整段扔给它有什么区别呢？"

**这是 RAG 最根本的概念误解，必须先纠正，chunk 的意义才说得清。**

**核心误解：模型不检索，系统检索。**

模型（LLM）只会一件事：**读 prompt 里的内容，生成下一个 token**。模型本身没有"去知识库翻资料"的能力。它只看到 prompt 里有什么，就基于什么回答。

**检索是系统代码做的，发生在模型调用之前**：
1. 系统拿用户的 query
2. 系统去向量库/倒排索引里找最相关的 top-k 块
3. 系统**只把这 k 块**拼进 prompt（"根据以下资料回答：[块1][块2][块3] 问题：X"）
4. 调用模型，模型**只读这 k 块**生成答案

模型**根本不知道**有"整篇文档"或"整个知识库"存在。它只看到 prompt 里的 k 块。

**回答用户："小块喂模型能少用上下文窗口吗？"——能！正是这样。用户的直觉对了，只是没想通机制。**

假设知识库 10 份文档，每份 5000 token，共 **50000 token**：

| 方案 | 系统塞给模型什么 | 模型读多少 | 上下文窗口占用 |
|---|---|---|---|
| 不 chunk + 全塞 | 整个知识库 | 50000 token | 巨大，可能超窗口，成本高 |
| chunk + 检索 top-3 | 只有 3 块（每块 500 token） | **1500 token** | 小，成本低 |

**差 33 倍。** 模型只读系统塞的 1500 token，不读 50000 token。模型不"一块一块检索"——模型只读系统挑好的 3 块，直接生成。

**餐厅类比（把"谁检索"讲死）**：
- **模型 = 后厨厨师**：只会"看单子做菜"，不会自己去翻菜谱手册。
- **检索 = 服务员翻手册**：服务员按顾客问题，找出 3 张最相关的卡片。
- **prompt = 递给厨师的点单单子**：上面写"顾客问 X，参考卡片：[卡1][卡2][卡3]"。
- 厨师只看单子上的 3 张卡片做菜，**不会去翻整本手册**。

**不 chunk**：手册是一整本没撕 → 服务员只能把**整本手册**递给厨师 → 厨师要翻完整本找相关页（累、慢、可能漏）。
**chunk**：手册撕成卡片编目 → 服务员找出 **3 张最相关的卡片**递给厨师 → 厨师只看 3 张。

**chunk 的真正意义（最终版）**：

chunk 不是"把大变小喂模型"，而是**让系统能精确挑出'相关的几块'，只把这几块喂模型**。

- 不 chunk：系统没法"挑"（最小单位是整篇），只能整篇塞 → 模型读整篇。
- chunk：系统能挑出 top-k 块 → 模型只读 k 块。

**模型读的量从"整篇/整库"变成"top-k 块"——这就是 chunk + 检索省上下文、省成本的根本机制。** 模型从不检索，它只读结果。

#### 辨析补充 4（2026-08-11 用户复述辨析3后的精确化：噪音 ≠ 幻觉）

> 用户复述："chunk 是切块后先由系统检索，选出需要的部分喂给模型生成。整段喂模型会掺入不必要的内容造成更多噪音，所以幻觉概率更高。对么？"

**对的部分**：
1. ✓ chunk 后系统先检索，选出相关块喂模型
2. ✓ 整段喂会掺入无关内容（噪音）

**要修正的：噪音 ≠ 直接导致幻觉**

用户说"噪音多 → 幻觉概率更高"。这个因果关系**不精确**。整段喂模型的真正问题有三个，按重要性：

**1. 成本/窗口（最直接）**：50000 token vs 1500 token，成本差 33 倍，可能超窗口放不下。这是 chunk + 检索最直接的收益——**省成本**。

**2. Lost in the middle（长上下文遗忘）**：模型在长上下文里，对**中间部分**的注意力会下降（LLM 已知现象，叫 "lost in the middle"）。关键资料如果在中间，模型可能**漏看** → 等于没看到资料 → 编造（幻觉）。**这才是整段喂→幻觉的真正机制**，不是"噪音直接→幻觉"。

**3. 噪音干扰**：无关内容多，模型可能被误导跑偏。这是"分心/不准确"，不是严格意义的幻觉（编造）。

**幻觉的真正机制**：
幻觉 = 模型**没资料**时编造。RAG 通过**给资料**降低幻觉。整段喂的幻觉风险来自：长上下文 → 模型漏看资料（lost in the middle）→ 等于没资料 → 编造。

**精确说法**：chunk + 检索让模型**专注看最相关的几块**，避免长上下文漏看，从而降低"因漏看资料而编造"的风险。主要收益还是**省成本**，幻觉降低是间接收益。

**用户理解方向对（整段喂有问题），但机制要精确**：主要问题是成本/窗口和 lost in the middle，不是噪音直接导致幻觉。

## RAG 在 ActMail 的代码落地（结合源码，2026-08-11 用户要求结合实际代码讲解）

### 1. RAG 三阶段对应代码

| RAG 阶段 | ActMail 代码 | 位置 |
|---|---|---|
| Indexing（建库） | `KnowledgeStore.ingest_dir` | `knowledge.py:76-113` |
| Retrieval（检索） | `KnowledgeStore.retrieve` | `knowledge.py:122-155` |
| Generation（生成） | 模块 4 `build_plan`（未做） | ⏳ |

domain 层 `ContextHit`（`context.py:15-27`）是检索返回类型——workflow 只拿 `ContextHit`，**不碰 LanceDB**（和模块 2 的 `ModelProvider` 一样的"说明书≠人"模式：store 是唯一碰 LanceDB 的，返回 domain 类型给上层）。

### 2. chunk 怎么执行

`_split_markdown`（`knowledge.py:36-54`）用正则按 `##` 切：
```python
parts = re.split(r"^##\s+", text, flags=re.MULTILINE)
```
- 第一个 `##` 之前（intro，含 `#` 标题）→ 单独一块
- 每个 `##` section → 一块

看 `project_alpha.md` 实际切分（4 份文档切完约 15-20 块）：
- 块0: intro（`# Project Alpha` + 概述）
- 块1: `## Overview`
- 块2: `## Team`
- 块3: `## Meeting policy`
- 块4: `## Approval threshold`

`chunk_id` 格式 `{doc_id}::{section}`（`knowledge.py:97`），如 `project_alpha::Meeting policy`——这就是 `evidence_refs` 引用的 `source_id`。

### 3. 参数怎么调

三个常量（`knowledge.py:27-29`）：
- `DEFAULT_THRESHOLD = 0.05` — 相似度下限
- `DEFAULT_TOP_K = 5` — 粗召回
- `MAX_HITS = 3` — 最终上限

**为什么这些值**：
- **threshold=0.05 很低**：FakeEmbedding 是 hash，cosine 普遍很低，只有词重叠才有分。设低避免全过滤掉。**换 LiveEmbedding 后要调高**（语义相似度分布不同，0.05 会放进太多噪音）。
- **top_k=5 → max_hits=3 两步**：5 是"召回窗口"（多取避免过滤后不够 3），3 是"喂模型的量"（控 prompt 长度/成本）。

### 4. retrieve 流程（`knowledge.py:122-155`）

1. embed query → qvec（line 133）
2. `tbl.search(qvec).metric("cosine").limit(top_k)` → LanceDB 返回 top-5（line 134）
3. `_distance` 是 cosine distance（0=相同），转 `sim = max(0, 1-distance)`（line 138）
4. `sim < threshold` 过滤（line 139）
5. 累计到 `max_hits(3)` 停（line 153）

### 5. 预期效果

`test_hit_at_3_surfaces_relevant_doc`（`test_context_rag.py:78-84`）：
- query `"Project Alpha meeting policy"`
- 断言 `project_alpha` 进 top-3

**为什么能命中**：`FakeEmbedding.embed`（`embeddings.py:42-50`）按 token hash。query 的 token（project/alpha/meeting/policy）hash 到某些维度；`project_alpha` 的 "Meeting policy" section 也含 meeting/policy → 维度重叠 → cosine > 0。

**局限**：FakeEmbedding 靠**字面词重叠**。query 和文档用词一致能命中；同义词（"开会规则" vs "meeting policy"）就漏。生产换 LiveEmbedding 才有语义召回。

### 6. 怎么判断 chunk 有效性 + 优化

**判断**：
- `test_hit_at_3`（单条断言，`test:78-84`）：query 能不能召回正确文档。
- 批量 Hit@3（TECH_DESIGN §13 ≥90%）：跑一批 query，看正确资料进 top-3 的比例。**但 evals/ 目录还没建**，当前只有 tests 里的单条断言，没有批量 ≥90% 监控。
- 抽样看 chunk：切的块语义完整不、混主题不。

**优化方向**（5 种，按收益/成本）：
1. **embedding**：换 LiveEmbedding，同义词能召回（**最大收益**）。
2. **切法**：section 太长（>500 token）改递归切（先 `##` 再段落）；太碎合并相邻。
3. **混合检索**：加 BM25，精确词 + 语义结合。
4. **query 改写**：用户问"开会规则"→ 系统改写成"meeting policy"再检索（query expansion）。
5. **参数**：threshold 调高过滤噪音 / 调低多召回；top_k 调大。

### 7. 当前实现的诚实评估

- ✅ 流程完整（ingest/retrieve/guard/memory 都有）
- ✅ 测试覆盖（17 个 test，含 Hit@3 + guard + dedup）
- ⚠️ FakeEmbedding 不语义，只验证流程
- ⚠️ evals/ 还没建，Hit@3 只有单条断言，没有批量 ≥90% 监控
- ⏳ Generation（`build_plan`）模块 4 做

## 多格式文档的 chunk（延伸：生产场景，2026-08-11 用户追问）

> 用户原话："如果需要 chunk 的内容不只是 markdown 呢？比如企业知识库存在各种各样格式的文档 word、pdf、excel、ppt、plain text、markdown，这种情况下怎么做 chunk？"

### 核心区分：多格式有两个挑战

1. **解析（loading）**：不同格式先读成文本/结构。每种格式要不同的库。
2. **切分（chunking）**：读成文本后，按格式特点切。

ActMail 现在只做 markdown，所以 `ingest_dir` 直接 `glob("*.md")` + `read_text`（`knowledge.py:89-90`）。生产要支持多格式，这两步都要扩展。

### 每种格式的加载 + 切分

| 格式 | 加载库 | 加载后形态 | 切分策略 |
|---|---|---|---|
| **Markdown** | 内置 read_text | 结构化（有 `#`/`##` 标记） | 按 `##` 标题切（ActMail 现在做法） |
| **Plain text** | 内置 | 纯文本无结构 | 按段落（`\n\n`）或固定长度切 |
| **PDF** | PyMuPDF / pdfplumber | 纯文本（常丢格式） | 按页/按段落；表格要专门处理 |
| **Word .docx** | python-docx | 带样式（Heading/段落） | 按标题样式（Heading 1/2）切 |
| **Excel .xlsx** | openpyxl / pandas | 二维表格 | 按 sheet / 按行组切 |
| **PPT .pptx** | python-pptx | 幻灯片序列 | 每页 slide 一块（自然边界） |

### PDF 是最难的

PDF 解析是 RAG 的"老大难"：
- **文本 PDF**：PyMuPDF/pdfplumber 能提取，但可能乱序、表格变乱。
- **扫描 PDF（图片）**：要 OCR（Tesseract / unstructured）。
- **表格**：要专门工具（camelot / tabula）保留结构。
- 所以生产 PDF 常用 **Unstructured.io**（专门做难格式解析）。

### 表格/图片的特殊处理

- **表格**：不能简单切行（丢结构）。要么保留 markdown 表格 / JSON，要么用 LLM 把表格转成自然语言描述再切。
- **图片**：OCR 提文字，或多模态 embedding（图文混合检索）。

### 生产做法：统一中间表示 + 框架

生产 RAG 不为每种格式写一套，而是：
1. 用 **loader** 把每种格式解析成**统一中间格式**：`Document(text=..., metadata={source, page, section, ...})`
2. 用 **splitter** 统一切分（或按格式选 splitter）

**框架推荐**：
- **LangChain**：document_loaders（几十种格式）+ text_splitters。最全。
- **LlamaIndex**：偏 RAG 优化。
- **Unstructured.io**：专门做 PDF/邮件/扫描件等"难格式"。

### ActMail 怎么扩展（如果要支持多格式）

扩展点：
1. `ingest_dir` 的 `glob("*.md")`（`knowledge.py:89`）→ 按扩展名分发给不同 loader
2. `_split_markdown` → 加 `_split_pdf` / `_split_docx` / `_split_generic`
3. 或引入 LangChain loaders + splitters 统一处理

但 ActMail 是教学项目，TECH_DESIGN 明确"不追求通用 RAG"，只做 markdown。生产系统才需要多格式。

## 换 LiveEmbedding 的改动清单（代码层面，2026-08-11 用户追问）

### 好消息：provider abstraction 让核心零改动

因为有了 `EmbeddingProvider` Protocol（`embeddings.py:18-27`），`KnowledgeStore` 只调 `self._embedder.embed()`（`knowledge.py:106,133`），**不关心是谁**。这正是模块 2 讲的"说明书≠人"的价值——换实现，调用方零改动。

### 改动清单（4 项）

**改动 1：新增 `LiveEmbedding` 类（app/retrieval/embeddings.py）**

照 `LiveModel`（`live.py:23-83`）同一模式（lazy import SDK + env 读 key）：

```python
class LiveEmbedding:
    name = "live-openai-embedding-v1"
    dim = 1536  # text-embedding-3-small（注意：不再是 64）

    def __init__(self, *, model="text-embedding-3-small",
                 base_url=None, api_key=None):
        import openai  # lazy，让测试不依赖 SDK
        self._model = model
        self._client = openai.OpenAI(
            base_url=base_url or os.getenv("OPENAI_BASE_URL"),
            api_key=api_key or os.getenv("OPENAI_API_KEY"),
        )

    def embed(self, text: str) -> np.ndarray:
        resp = self._client.embeddings.create(model=self._model, input=text)
        vec = np.array(resp.data[0].embedding, dtype=np.float32)
        # L2 归一化（和 FakeEmbedding 一致，让 cosine = 点积）
        norm = float(np.linalg.norm(vec))
        if norm > 0.0:
            vec /= norm
        return vec
```

**关键细节**：LiveModel 不归一化（不涉及向量），但 **LiveEmbedding 必须归一化**——和 FakeEmbedding 保持一致（`embeddings.py:48-50`），否则 cosine 计算不一致。

**改动 2：维度不兼容 → 重建 LanceDB 表（最易踩的坑）**
- FakeEmbedding `dim=64`，LiveEmbedding `dim=1536`
- LanceDB 表的 vector 列维度**建表时固定**（`knowledge.py:112` `create_table`）
- 旧表 64 维，新向量 1536 维 → `add` 报错 / cosine 算错
- **必须 drop 旧表重新 ingest**，或用新表名（`knowledge_chunks_v2`）隔离
- `content_hash` 去重跨 embedding 版本会**误判**（相同文本 hash 相同，但维度不同）→ 重建表才能清掉

**改动 3：threshold 重新调**
- FakeEmbedding cosine 普遍很低（`knowledge.py:27` `DEFAULT_THRESHOLD=0.05`）
- LiveEmbedding 真实语义 cosine 分布高（语义相关 0.3-0.8，无关 0.1-0.3）
- **threshold=0.05 会放进大量噪音** → 调高到 0.2-0.3
- 改 `DEFAULT_THRESHOLD` 或改成可配置参数

**改动 4：provider 选择/注入点**
- 现在还没有 `app/main.py`（app/ 下只有 `__init__.py`），测试硬编码 `FakeEmbedding()`
- 生产要一个工厂选择 fake vs live（类似模块 2 evals `--live` 选 LiveModel）
- 加 `make_embedder()` 工厂或环境变量切换

### 不用改的（验证 abstraction 价值）

| 文件 | 为什么不用改 |
|---|---|
| `KnowledgeStore.__init__`/`ingest_dir`/`retrieve` | 只调 `self._embedder.embed()`，protocol 兼容 |
| `guard.py` | 和 embedding 无关（只管 source_id 集合） |
| `context.py`/`memory.py` | 纯 domain，不碰 embedding |
| 测试 | 继续用 `FakeEmbedding`（确定性，离线） |

### 关键陷阱总结
1. **维度不兼容**：换 embedding 必须重建 LanceDB 表，不能混用。
2. **content_hash 跨版本误判**：相同文本 hash 相同，但向量维度不同——重建表清掉旧记录。
3. **threshold 不调会全是噪音**：语义 embedding 的 cosine 分布和 hash 完全不同。
4. **必须 L2 归一化**：和 FakeEmbedding 保持一致，否则 cosine 计算不一致。

**所以"换 LiveEmbedding"不是"加个类就完事"**——加类只是 1/4，还要重建表 + 调 threshold + 处理去重 + 加注入工厂。但 `KnowledgeStore` 的检索逻辑一行不改，这就是 provider abstraction 的回报。

### Q2+Q4：Embedding 深入（带具体数字例子）

#### 向量到底是什么
"向量"就是一个**固定长度的数字数组**，如 `[0.12, -0.45, 0.78, 0.03, ...]`。长度叫维度（dim），常见 64/384/768/1536/3072 维。ActMail 的 FakeEmbedding 是 64 维，OpenAI text-embedding-3-small 是 1536 维。

#### 向量怎么来的
embedding model 是一个**神经网络**：输入文本 → 输出向量。训练时喂海量"相似文本对"（问答对、同义句、相邻段落），网络学会把语义编码到向量空间的**几何位置**——语义相近的文本，向量位置也相近。

#### 具体例子（用 3 维示意，真实是 1536 维）
```
"猫"     → [0.90, 0.10, 0.05]
"小猫"   → [0.88, 0.12, 0.04]   # 和"猫"很近
"狗"     → [0.70, 0.25, 0.10]   # 和"猫"较近（都是宠物）
"汽车"   → [-0.50, 0.70, 0.60]  # 和"猫"远
```
- `cosine("猫","小猫") ≈ 0.99`（几乎同向，最相似）
- `cosine("猫","狗") ≈ 0.95`（相近）
- `cosine("猫","汽车") ≈ -0.4`（方向相反，无关）

这就是 embedding 的本事：**"猫"和"小猫"字面不同，但 embedding 模型知道它们语义近**。关键词检索做不到这点。

#### cosine similarity 具体怎么算
两个向量 A、B 的余弦相似度 = `A·B / (|A||B|)`（点积除以模长积）。几何意义是两向量夹角的余弦：
- 夹角 0° → cosine=1（完全同向，最相似）
- 夹角 90° → cosine=0（正交，无关）
- 夹角 180° → cosine=-1（反向，相反）

ActMail 的 FakeEmbedding 已 L2 归一化（|A|=|B|=1），所以 cosine = 点积 `A·B`，计算简化。

#### embedding model 的种类
- **OpenAI**：text-embedding-3-small（1536维）、text-embedding-3-large（3072维）
- **开源**：BGE、e5、sentence-transformers（384/768维，可本地跑）
- **中文**：BGE-zh、m3e
- 维度越高表达能力越强，但存储和计算成本越高。

#### ActMail 的 FakeEmbedding 为什么"不语义"
它用 `md5(token) % 64` 把每个词 hash 到 64 维的某一维。纯粹是"**相同词→相同维度**"的机械映射。它**不懂**"猫≈小猫"——"猫"和"小猫"hash 到不同维度，cosine=0。它只匹配**字面重叠的词**。

所以 FakeEmbedding 只能验证"检索流程能跑通"，**不验证语义质量**。生产必须换 LiveEmbedding（真实语义模型）才有同义词召回能力。测试用它是为了**确定性+离线**（同输入永远同向量，不联网）。

### Q3+Q4：Chunking 深入（带具体例子）

#### 谁来切
**代码切**（ingestion 脚本自动切），不是人手动切，一般也不用 LLM 切。ActMail 的 `knowledge.py` `_split_markdown` 用正则按 `##` 标题切。

> 可以用 LLM 做语义切分（让 LLM 判断在哪断），但**贵且慢**，生产很少用。主流是规则切。

#### 怎么切（4 种策略，带例子）

**1. 固定长度切**（fixed-size）：按字符/token 数切。
```
文档: "AAAAABBBBBCCCCCDDDDD"（每 5 字一段）
块1: "AAAAA"
块2: "BBBBB"
块3: "CCCCC"
块4: "DDDDD"
```
问题：可能切断句子（"请批准\n这笔报销" 被切成两块）。解决：加 **overlap**（重叠），相邻块重叠一部分：
```
块1: "AAAAABBBB"（0-9）
块2: "BBBBBCCCC"（5-14）  # 重叠了"BBBBB"
```
LangChain 的 `CharacterTextSplitter(chunk_size=500, chunk_overlap=50)` 就是这样。

**2. 按结构切**（structural）：按标题/段落/章节。ActMail 按 `##`：
```
# Project Alpha      ← intro 块
## Overview          ← 块1
## Team              ← 块2
## Meeting policy    ← 块3
```
优势：每块语义完整（一个 section 一个主题）。劣势：section 长度不均（有的 50 字，有的 800 字）。

**3. 递归切**（recursive）：先按大结构切，太大再按段落，再太大按句子。LangChain 的 `RecursiveCharacterTextSplitter` 默认按 `["\n\n", "\n", " ", ""]` 递归切。

**4. 语义切**（semantic）：用 embedding 判断语义转折点，在语义变化处切。贵，少用。

#### 大块小块怎么定义
没有标准答案，看文档和模型：
- **经验值**：200-500 token/块（demo），生产 256-1024 token。
- ActMail 按 `##` 切，目标 300-500 token（TECH_DESIGN §10.1）。
- 太大：一个块混多主题（"Overview + Team" 挤一块）→ 检索不精确。
- 太小：丢上下文（"它需要批准"——"它"指什么？在上一句）→ 模型拿到碎片拼不出信息。

#### 用户怎么知道切对没
**看检索效果（Hit@3）+ 跑 eval**：
- 切得不好 → 检索不到正确块 → Hit@3 低。
- 调整切法（改 chunk_size / 改按标题切 / 加 overlap），重跑 eval，看 Hit@3 变化。
- 抽样人工看：切的块语义是否完整、是否混主题、是否切断关键信息。

#### 取舍具体化
- **太大**（整篇一块）：检索返回整篇，模型在长文本里找答案容易漏；prompt 长，LLM 成本高；一个块混多主题，召回不精确。
- **太小**（每句一块）：丢上下文（"它"指代不清）；块数爆炸，存储和检索成本高；碎片拼不出完整信息。
- **overlap**：相邻块重叠 50-100 token，避免在边界切断关键信息（如一个报销政策跨两句，overlap 保证两句在至少一个块里完整出现）。

### Q5：幻觉/知识截止/私有数据的解决 + RAG 与成本/memory/长上下文/缺陷

#### 三个问题的解决（用户指出原讲解只提问题没讲解决）

**知识截止怎么解决**：
RAG 把新资料 ingestion 进知识库，模型检索到就能回答——**不用重新训练模型**。这就是 RAG 的核心价值：知识更新只更新知识库，不重训模型。改一份文档，下次检索就生效。

**私有数据怎么解决**：
RAG 把私有文档 ingestion，模型检索回答。私有数据**不进模型参数**（不泄漏给模型训练），只在检索时按需提供。企业数据留在自己的向量库里。

**幻觉怎么降低，和 RAG 的关系**：
幻觉 = 模型编造。降低方法：
1. **RAG**：给模型真实资料，让它"照资料回答"——有依据→少编。
2. **evidence guard**（ActMail 特有）：强制模型只能引用检索到的 `source_id`，编造引用被挡——进一步约束。
3. 其他：temperature 调低、让模型允许说"不知道"、要求引用标注。

**RAG 不是消除幻觉，是降低**——模型可能还是曲解资料、或资料本身错。但比纯 LLM 好很多。ActMail 的 evidence guard 是额外一道关：不只给资料，还**验证模型真的用了资料**（引用必须真实）。

#### RAG 与上下文成本/模型调用成本
- **不用 RAG**：每次要把所有相关文档塞进 prompt（上下文爆炸），LLM 按 token 计费，**成本高**；且上下文窗口有限放不下。
- **用 RAG**：只检索 top-k 最相关块（如 3 块）塞进 prompt，上下文短，**成本低**。
- 核心成本优势：**从"全量塞"变成"精准塞 top-k"**。1 万份文档全塞 vs 检索 3 块——成本差几个数量级。

#### RAG 与 memory 的关系
- **memory** = 跨次记住用户偏好/历史（长期、个人化）。
- **RAG** = 检索知识库（共享文档）。
- 两者都是"给模型额外信息"，但**来源不同**：memory 是个人历史，RAG 是共享知识。
- ActMail 明确分开（三状态）：memory 存用户确认偏好，knowledge 存文档，**不混**。
- 有些系统把 memory 也做成向量检索（检索历史对话），那是 memory + RAG 结合。但 ActMail 禁止把邮件线程当 memory 无限累积。

#### RAG vs 长上下文 LLM（用户提的"LLM Wiki"方向）
现在长上下文模型（Gemini 1M token、Claude 200K）能放很多文档，有人质疑 RAG 是否还必要：
- **长上下文**：小文档全塞进去，简单直接，不用建向量库。但**成本高**（每次调用都传全部）、**检索精度不如专门检索**（模型在长文本里找答案可能漏）、**文档量大了还是放不下**。
- **RAG**：精准 top-k，成本低，可扩展到大文档库。但要建库+维护。
- **当前（2026）主流**：**RAG + 长上下文结合**。RAG 做粗筛（从 1 万份找 50 份），长上下文做精读（50 份塞进去让模型综合）。不是二选一。

#### RAG 的天然缺陷 + 为什么还那么多人用

**RAG 的天然缺陷**：
1. **检索可能漏**（Hit@3 失败）——正确资料没进 top-k，模型拿不到。
2. **检索到了但模型曲解**——资料对，回答错。
3. **切块破坏上下文**——关键信息被切断在块边界。
4. **embedding 不懂领域术语**——专业领域召回差。
5. **多跳推理弱**——答案要综合多个文档，单次检索难。

**为什么还那么多人用（过渡架构论的反面）**：
1. **比纯 LLM 好**：纯 LLM 幻觉更严重、不知私有数据、知识截止。RAG 是明确进步。
2. **比微调便宜**：微调要数据+算力+周期（周级），RAG 只需更新知识库（分钟级）。
3. **可解释**：能知道模型引用了哪些资料（evidence refs），出问题能追溯。
4. **知识即时更新**：改文档就生效，不用重训。
5. **没有完美替代**：长上下文贵且有限；Agent（多步检索）复杂且慢。**RAG 是当前性价比最高的折中**。

"过渡架构"论：有人认为未来长上下文 LLM + Agent 会取代 RAG。但当前（2026）RAG 仍是企业落地最成熟的方案——**成本、可控性、可解释性**三项都占。企业雇人组 RAG 不是因为完美，是因为**没有更好的性价比方案**。

### 教学 lesson（2026-08-11 Q4 补充）

1. **"深度讲解"不能是提纲**：用户明确反馈原讲解"一点都不深度，反而带来更多问题"。深度=具体例子+数字+机制+取舍，不是列要点。
2. **提问题要讲解决**：提"幻觉/知识截止/私有数据"必须讲怎么解决，不能只列问题。
3. **基础概念要带具体例子**：embedding/chunking/cosine 必须有数字和切分示例，否则用户学不进去。

### 教学 lesson（2026-08-11，用户反馈）

1. **术语第一次出现必须先定义**：Hit@3、RAG 在讲解里直接使用，用户不知道从哪来。术语表里有但对话讲解没先讲——用户看对话时不会先翻 note。规则：对话里任何新术语第一次出现，先用一句话定义 + 类比，再用。
2. **接模块 2 的 lesson**：大白话要更白、类比要先给对应表。模块 3 术语密度更高（RAG/Hit@3/embedding/cosine/ingestion...），更要严格控制"先定义后使用"。

## Challenge（待 readiness）

- 用户须解释：run state vs memory vs knowledge；Hit@3 与失败回退。
- 至少一题英文（Playbook §9）。
