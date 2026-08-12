# ActMail UI/UX Design System

## 1. Direction

ActMail is a high-density desktop mail application inspired by Reddit's directness: readable system-like typography, light neutral surfaces, thin dividers, compact rows, obvious interaction states, and a single confident orange accent. The supplied inbox screenshots define the layout target: persistent account/label rail, an initially full-width message list, and a reader/composer workspace revealed only after message selection.

This document replaces the previous dark landing-page direction. ActMail is an application used for hours, so hierarchy comes from spacing, type weight, and surface tone rather than spectacle.

## 2. Product personality

- Fast, grounded, calm, and slightly opinionated.
- AI appears as a useful layer inside normal mail work, not a glowing chatbot takeover.
- Dense enough for triage, generous enough for long-form reading.
- Familiar mail controls first; evidence and agent state are one disclosure away.
- Modern through precision rather than gradients or decorative imagery.

## 3. Tokens

### 3.1 Color

| Token | Value | Use |
|---|---|---|
| `--canvas` | `#f6f7f8` | Application background |
| `--surface` | `#ffffff` | Reader, dialogs, input surfaces |
| `--surface-subtle` | `#f2f3f5` | Selected rows, secondary controls |
| `--surface-warm` | `#fbfaf9` | Left navigation rail |
| `--ink` | `#1a1a1b` | Primary text |
| `--ink-secondary` | `#57606a` | Secondary text |
| `--ink-muted` | `#878a8c` | Metadata and placeholders |
| `--line` | `#e5e7eb` | Hairline dividers |
| `--line-strong` | `#d4d7dc` | Focused control boundaries |
| `--accent` | `#ff4500` | Primary CTA and active AI affordance |
| `--accent-soft` | `#fff1eb` | Selected accent surface |
| `--info-soft` | `#eef7ff` | AI summaries and evidence panels |
| `--success-soft` | `#eef8f0` | Verified receipt surface |
| `--danger` | `#b42318` | Destructive or error text only |

Orange is the only brand accent. Label colors may distinguish user-created taxonomy, but must remain small chips/dots and never repaint large surfaces.

### 3.2 Typography

- Primary: DM Sans, local webfont; fallback `-apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif`.
- Technical metadata: Geist, local webfont, with the same system fallback.
- Body text: 15–16px, line-height 1.55–1.7.
- Mail list: sender 14px/600, subject 14px/500, preview 13px/400.
- UI labels: 12–13px/500–600.
- Reader subject: 24px/650 maximum.
- Work Brief feature heading: 28–32px only in non-mail editorial views.
- Do not use all caps for normal controls. Eyebrows may use 11px uppercase with tracking.

### 3.3 Spacing and shape

- Core rhythm: 6, 10, 16, and 24px.
- Dense controls may use 4 or 8px; major view separation may use 32px.
- Standard radius: 10px.
- Large panel/dialog radius: 16px.
- Pills are reserved for chips, segmented states, and small status controls.
- Borders are 1px hairlines.
- Content cards avoid decorative shadows. Floating reader controls and origin-aware glass surfaces may use one restrained ambient depth layer to separate them from the workspace.

### 3.4 Motion

- Duration: 120–180ms for hover, selection, and panel transitions.
- Easing: `cubic-bezier(.2,.8,.2,1)`.
- List selection moves color/position by at most 2px.
- Loading uses subtle opacity, never pulsing the entire interface.
- Respect `prefers-reduced-motion` by disabling transitions and smooth scrolling.

## 4. Desktop layout

```text
Initial inbox                          After selecting mail
┌──────────────────┬────────────────┐  ┌────────────┬─────────────┬────────────────────┐
│ account / labels │ full mail list │  │ navigation │ compact list│ contextual reader  │
│ compose          │ search / tabs  │  │            │             │ summary / task/body│
│ assistant/BYOK   │ message rows   │  │            │             │ evidence / actions │
└──────────────────┴────────────────┘  └────────────┴─────────────┴────────────────────┘
```

- Left rail: 248px, fixed, warm neutral background.
- Message column: consumes all non-rail space before selection, then compacts to 350–410px and remains independently scrollable.
- Reader: consumes remaining width, white, independently scrollable.
- Selecting Inbox or using the reader back control returns to the two-column state and the animation reverses toward its origin.
- Full window fills `100dvh`; the page itself does not create a fourth scroll container.
- At 1100px, the rail compacts. At 780px, the reader replaces the message list. At 520px, dialogs become edge-to-edge sheets.

## 5. Core components

### 5.1 Compose button

The strongest rail control: orange-tinted or orange-filled depending on context, pencil icon, `Compose` label, 10px radius. It opens a functional sheet; it never navigates away.

### 5.2 Navigation item

40px minimum height with one library icon, text label, and optional count. Selected state uses a neutral tinted background and stronger text. Hover does not introduce a new accent color.

### 5.3 Search

Rounded 10px input with a real search icon, placeholder `Search mail and knowledge`, keyboard hint, and visible focus ring. Results combine mail snippets and retrieved knowledge; result types must be explicit.

### 5.4 Knowledge banner

A compact horizontal panel between search and tabs. It communicates that mail, memory, and LanceDB evidence are indexed. It is informational, not a hero advertisement.

### 5.5 Message row

- 76–94px depending on preview length.
- Avatar or initials, sender, time, subject, one-line preview, and small label/task markers.
- Unread uses weight and a dot, not a saturated background.
- Selected uses `--surface-subtle` with a 10px inset radius.
- Row actions appear on hover/focus without shifting content.

### 5.6 AI summary

Placed above the body so no scroll is needed to understand the message. Use `--info-soft`, 16px radius, `Summary` label, and either one paragraph or up to five bullets. The source/model appears as small metadata, never as a claim of certainty.

### 5.7 Thread-linked task

Task card shows checkbox/status control, title, due time, source, and whether a user override exists. Agent-suggested transitions are visually distinct in copy (`Suggested`, `Updated from reply`) rather than bright new colors.

### 5.8 Calendar card

White bordered panel containing title, time, location, organizer, status, and action buttons. In the demo, provider actions are deterministic local receipts; copy must not imply a real Google Calendar connection.

### 5.9 Evidence and run trace

Collapsed by default after the main content. Expanded state groups:

- Retrieved mail/knowledge/memory sources
- Model proposal
- Schema/evidence/permission guards
- LangGraph node progression and checkpoint
- Approval hash and adapter receipt

Technical identifiers use Geist and are selectable.

### 5.10 Dialogs and sheets

- Composer opens as a right-biased large sheet so message context remains legible.
- Settings opens from the lower-left profile control as an anchored, non-modal surface.
- Global Ask ActMail opens from its lower-left rail control as a non-modal assistant surface, preserving mailbox visibility.
- Message AI opens beside the message-level sparkle control and is scoped to the selected thread; it is not a duplicate of global Ask.
- Labels, account connection, and filters use non-modal contextual sheets beside the invoking control. Exact-send review may use a blocking dialog because it is the terminal authorization boundary.
- Every dialog has a title, concise purpose, close action, visible form labels, and explicit primary/secondary actions.
- Origin-aware surfaces animate from the control that opened them and return there when closed.
- Escape and backdrop close are allowed only before a terminal send decision.

### 5.11 Floating controls

- Reader actions are grouped into small glass shells above the content rather than embedded in a flat toolbar.
- Each shell has an outer translucent ring, inner hairline, soft ambient depth, and rounded icon targets.
- Response, organization, timing, and overflow actions each live in their own capsule. Every visible action produces a persisted state change, opens its contextual control, or reports an explicit result.
- Synchronization is a dedicated refresh action and never opens Settings.
- Automations uses a lightning/shortcut metaphor; filter glyphs are reserved for filter controls.
- Automations opens beside the control that launched it, with a left-bottom transform origin from the sidebar and a top-edge origin from the message-list filter control.
- The profile row identifies the Atlax Tech workspace and shows only a plain `AI connected` or `Connect AI provider` state. Model names and masked credentials stay inside BYOK settings.

### 5.12 Full-height workspaces

- Tasks is a five-state board with drag-and-drop status changes, quick capture, dates, flags, priority, notes, source-mail navigation, and a full-height detail inspector.
- Calendar offers month, week, and day views combining mail events with reminder deadlines, plus a contextual inspector.
- AI Brief is a mailbox knowledge workspace with Overview, Knowledge, Health, and Reports views. It exposes source layers, linked topics, maintenance gaps, periodic synthesis, provenance, and retrieval readiness.

## 6. Composer specification

Order is intentional:

1. Mode and human-review promise
2. To, Cc, Bcc, and Subject
3. AI intent input
4. Style and output language
5. Generate action
6. Transform toolbar: Longer, Shorter, Rewrite, Grammar
7. Editable body and traditional formatting affordances
8. Attachment metadata, with `Excluded from AI context` disclosure
9. Review send

The AI panel is a light tinted module inside the normal composer. Generated content lands in the same editable body field; it is never trapped inside a chat transcript.

Selected-text transformation should preserve the selection when possible. If the provider fails, the current draft must remain unchanged and the error must appear near the AI state.

## 7. Smart Labels and Filters

- Default labels are shown first and carry an `Always available` description.
- Custom label capacity is stated as `x / 3`.
- Color selection is optional and visually subordinate to name and prompt.
- Filter rows display natural-language rule, deterministic action, enabled state, and match count.
- Creation forms avoid exposing JSON or tool names.

## 8. Empty, loading, error, and offline states

- Initial reader: `Your mailbox is becoming knowledge.` with one short explanation.
- Offline AI: fixture summaries remain usable; DeepSeek-dependent controls explain `Connect DeepSeek` and open settings.
- Loading: disable only the relevant action, keep the rest of the mailbox navigable where safe, and display a concrete operation such as `DeepSeek is summarizing 24 messages`.
- Provider error: retain user input/draft and offer retry after checking key, model, balance, and network.
- Empty category: state what the filter means and offer `Show all mail`.
- Zero tasks/calendar: explain that items appear when mail contains an owned action or event.

## 9. Accessibility and interaction

- Every icon button has an accessible name and tooltip when its meaning is not universal.
- Keyboard focus uses a 2px accent outline with offset.
- Only modal authorization dialogs trap focus. Origin-aware mailbox panels are non-modal and leave the invoking workspace available.
- Inputs have visible labels; placeholder text is never the only instruction.
- Click targets are at least 36×36px on desktop and 44×44px on narrow screens.
- Color is never the only carrier of unread, status, risk, or task state.
- Long subjects, addresses, and body text wrap without horizontal scrolling.

## 10. Visual QA acceptance

- Compare the rendered app and supplied screenshots at the same desktop viewport.
- Confirm the three-column proportions, independent scrolling, baseline alignment, type weights, dividers, radius, and dialog placement.
- Exercise Compose, Reply, transforms, exact review, labels, filters, search, Task Agent, Calendar, assistant approval, and BYOK settings.
- Check 1440px desktop and 390×844 narrow layout.
- Check console errors and `prefers-reduced-motion`.
- Record open visual blockers honestly in `design-qa.md`; code inspection alone is not a visual pass.
