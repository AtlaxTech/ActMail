# Module 09 — Dimension Design System Migration

## Status

- Engineering: `COMPLETE`
- Learning: `EXPLAINING / NOT_ASSESSED`
- Readiness: `NOT_READY`
- Mastery: `NOT_ASSESSED`
- Source: Refero style `fbcf9cbb-7c6b-449d-862a-bce521a8ab1d`
- Source product: `https://www.dimension.dev`

> 本模块的 Challenge 和标准答案是用户要求的对照学习材料，不代表用户已经独立作答，也不能把学习状态标记为 PASS。

## 1. 这一阶段到底解决什么

旧版 ActMail 使用 ChatGPT 风格：白色背景、系统字体、10px 小圆角、低对比度边框。这套视觉没有工程错误，但会让产品继续像“普通邮箱旁边加了一个 AI 面板”。

本阶段把唯一视觉来源替换成 Dimension：暮光渐变、黑色画布、磨砂玻璃、DM Sans、Geist、白色胶囊主按钮和编辑式留白。这里不是把颜色换成黑色，而是把设计规则变成可被代码复用、可被测试对照的稳定输入。

大白话：不能每写一个组件都凭感觉问“这个灰色差不多吧”。先把尺子、色卡、字号表和圆角模具统一，后面所有页面才可能长得像同一个产品。

## 2. 前置知识

阅读本模块前只需要知道三件事：

1. 浏览器最终根据 CSS 决定颜色、字体、间距和动画；
2. 同一个数值如果散落在几十个选择器里，后续修改很容易漏；
3. 设计系统的目标不是让页面更“艺术”，而是把视觉决策变成可重复的约束。

## 3. 术语表

| Term | 中文 / 大白话解释 | 在 ActMail 中的作用 |
|---|---|---|
| Design system | 设计系统；一整套视觉和交互规则 | 规定哪些颜色、字体、圆角和组件可以出现 |
| Design token | 设计令牌；给视觉数值起稳定名字 | `--color-void-canvas` 代表 `#0a0a0a` |
| CSS custom property | CSS 自定义属性；浏览器能读取的变量 | 应用 CSS 通过 `var(...)` 消费 Token |
| Semantic token | 语义 Token；名字表达用途而不只是颜色 | `--surface-graphite` 表示“抬高一层的面板” |
| Source of truth | 唯一事实来源 | Refero 的 Dimension `DESIGN.md` 是视觉真相源 |
| Visual hierarchy | 视觉层级；用户先看见什么、后看见什么 | 白色主按钮必须比 Ghost Button 更醒目 |
| Frosted glass | 磨砂玻璃；半透明表面叠加轻微模糊 | Action Packet 和浮动审批栏的主要表面 |
| Hairline border | 发丝线边框；只有 1px 的轻边界 | 不用厚边框和大阴影也能区分表面 |
| Typography scale | 字体层级表 | 13/16/18/24/36/48/72px 各有固定职责 |
| Drift | 漂移；实现逐渐偏离设计源 | 新增任意紫色按钮就是视觉漂移 |

## 4. 类比和具体例子

把设计系统想成餐厅的中央厨房：

- `DESIGN.md` 是菜谱和出品标准；
- `tokens.json` 是原料清单；
- `variables.css` 是每个档口都能取用的统一调料盒；
- `theme.css` 是给 Tailwind 使用的同一份原料映射；
- `app/static/styles.css` 才是实际做菜的地方。

输入：

```css
color: var(--color-bone);
background: var(--surface-graphite);
border-radius: var(--radius-cards);
```

输出：

```text
文字使用 #ededed
面板使用 #161616
卡片圆角为 24px
```

如果以后设计源把 `Bone` 调整为别的暖白，只修改 Token，消费它的组件就会一起更新。

## 5. 文件与因果流

```text
Refero Dimension 页面
        ↓ 官方导出的规范
DESIGN.md
        ↓ 机器可读值
tokens.json
        ↓ 浏览器 / Tailwind 映射
variables.css + theme.css
        ↓ 组件样式消费
app/static/styles.css
        ↓
用户在浏览器里看到一致的 ActMail
```

### `DESIGN.md`

它记录人类可读的完整规则：颜色、字体、间距、圆角、组件、Do/Don't、渐变使用边界和布局原则。它不是灵感参考，而是后续设计审查的契约。

### `tokens.json`

它把视觉值转成结构化数据。结构化的意义是工具和测试不必从自然语言里猜 `Dusk Violet` 是多少。

### `variables.css`

这是原生 CSS 的运行时接口。页面不应该继续写旧的 `#f9f9f9`、`#0d0d0d`，而应该通过 Dimension 变量引用唯一来源。

### `theme.css`

这是 Refero 提供的 Tailwind v4 映射。当前 ActMail 没有依赖 Tailwind 运行时，但保留它能保证设计交付文件完整，也避免未来引入 Tailwind 时重新手抄一套不一致的值。

## 6. 关键设计原则的第一性原理

### 为什么主按钮只能使用白色填充

如果每种状态都得到一个彩色按钮，颜色就失去优先级含义。Dimension 把白色实心按钮保留给唯一主动作，其他动作使用透明 Ghost Button。用户不用读完所有文字，也能知道下一步是什么。

### 为什么 Dusk Violet 不能成为普通按钮颜色

它的职责是形成短暂的视觉聚焦，例如产品揭示或运行阶段的横向光带。把它铺满按钮、标签和图标，会从“稀缺信号”退化成普通品牌紫。

### 为什么不用大阴影

阴影的作用是暗示物体离背景更远，但大量阴影会产生层层悬浮的卡片墙。Dimension 用表面明度、透明度、模糊和 1px 边界表达层级，更适合信息密集的工作应用。

### 为什么字体必须同时使用 DM Sans 和 Geist

DM Sans 负责正文、UI 和大标题，读起来几何、清楚；Geist 负责编辑式章节标题，增加技术产品的精密感。它们不是随机混搭，每种字体有固定职责。Geist 不应用于 24px 以下正文。

## 7. Why / Why Not

### 为什么直接替换旧设计源

用户已经明确放弃 ChatGPT 风格。如果同时保留两套视觉系统，组件开发时就会出现“这个地方到底听哪份”的歧义。唯一来源必须只有 Dimension。

### 为什么不只改 `app/static/styles.css`

直接把当前页面染黑可以短期变样，但 `DESIGN.md`、Token 和实际 CSS 会相互矛盾。后续维护者仍会按照旧规则继续写代码，漂移很快再次发生。

### 为什么不复制 Dimension landing page 的业务结构

视觉系统回答“长什么样、怎样动”，ActMail 的 PRD 回答“完成什么工作”。复制 landing page 会丢失邮件、RAG、审批和工具执行；正确做法是复用视觉语法，替换为 ActMail 的真实业务组件。

## 8. 失败模式、检测和恢复

### 失败 1：旧 Token 残留

- 表现：页面同时出现白底 ChatGPT 卡片和黑底 Dimension 面板；
- 检测：搜索旧 Token 名和旧色值；
- 恢复：全部改为 Dimension 语义变量。

### 失败 2：把紫色当状态色滥用

- 表现：成功、失败、审批按钮都使用紫色；
- 检测：查找 `#6b62f2` 的直接使用；
- 恢复：只允许它出现在渐变 Wash 或 Spotlight。

### 失败 3：字体加载失败

- 表现：布局换行、按钮宽度和标题密度与参考图不同；
- 检测：浏览器检查 computed `font-family` 和网络请求；
- 恢复：正确加载 DM Sans / Geist，并保留 Inter / system-ui fallback。

### 失败 4：设计文件和浏览器结果不同

- 表现：Token 文件正确，但组件仍硬编码旧值；
- 检测：相同 viewport 下把参考截图与实现截图并排比较；
- 恢复：修复消费层，而不是再改设计源迁就错误实现。

## 9. 验证证据

- `DESIGN.md` 与 Refero 页面导出的 Extended DESIGN.md 内容一致；
- `tokens.json` 可通过 JSON 解析；
- `variables.css` 与 `theme.css` 使用同一组颜色、字体、间距和圆角值；
- 旧 ChatGPT Token 名不再出现在四个设计源文件中；
- 参考截图固定为 Refero 官方 1440×1024 Dimension 图。

## 10. 面试口语骨架

> I did not treat the redesign as a collection of CSS tweaks. I replaced the visual source of truth first: the human-readable design contract, machine-readable tokens, native CSS variables, and the Tailwind theme all come from the same Refero Dimension extraction. That prevents visual drift before feature work starts. The product behavior remains ActMail; only the design language is cloned.

大白话版本：

> 我不是先随手把页面改黑，而是先把设计规范、机器 Token 和 CSS 变量统一成同一来源。这样后面每个业务组件都只能从同一个色卡和尺寸表里拿值，不会越做越不像参考设计。

## 11. Challenge（用户评估延后）

### Q1

为什么只修改 `app/static/styles.css`，不能算完成设计系统迁移？

### 标准口语答案

> 因为那只是把当前页面表面改了，设计文档、Token 和实际实现仍然互相矛盾。下一个开发者按照旧 `DESIGN.md` 写组件时，旧风格马上又会回来。完整迁移要让人看的规范、机器读取的 Token 和浏览器消费的变量都指向同一个来源。

### Q2

为什么 Dimension 的紫色不能拿来做普通主按钮？

### 标准口语答案

> 因为这套设计把紫色定义成很稀缺的聚焦信号，只允许用于渐变光带和 Spotlight。主按钮的层级由白色实心胶囊表达。如果把紫色铺到按钮、标签和状态上，颜色会失去含义，也会破坏它接近黑白的克制感。

### Q3

你怎样向面试官证明这次不是“换了一个主题色”？

### 标准口语答案

> 我会展示四层一致性：DESIGN.md 定义规则，tokens.json 保存机器可读值，variables.css 和 theme.css 提供消费接口，最终组件只使用这些语义变量。然后用相同 viewport 的参考图和产品截图做视觉对照。它改变的是设计决策的来源和约束，不只是颜色。

## 12. Recap

```text
选择唯一视觉来源
  -> 导出人类规范和机器 Token
  -> 建立 CSS / Tailwind 接口
  -> 业务组件只能消费这些接口
  -> 浏览器截图对照检测漂移
```

记住一句话：

> 设计系统不是一张好看的图，而是一组不允许每个页面重新发明答案的工程约束。
