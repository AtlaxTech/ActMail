# ActMail Design QA

## Target

- Product: ActMail AI-native knowledge mailbox
- Reference images:
  - `/Users/qilong.lu/Desktop/截屏2026-08-12 00.01.53 (2).png`
  - `/Users/qilong.lu/Desktop/截屏2026-08-12 00.02.17.png`
  - `/Users/qilong.lu/Desktop/截屏2026-08-12 00.05.51.png`
  - `/var/folders/2d/ynmk9sn560sbplg_tp188rv00000gn/T/codex-clipboard-9468ee3f-42be-4482-a606-c8089d6ad282.png`
  - `/var/folders/2d/ynmk9sn560sbplg_tp188rv00000gn/T/codex-clipboard-f63e7043-d7bf-4969-abbe-24844f9e034b.png`
  - `/var/folders/2d/ynmk9sn560sbplg_tp188rv00000gn/T/codex-clipboard-a5b3d1b7-3522-4a1a-932e-7a0698e3c2a3.png`
  - `/var/folders/2d/ynmk9sn560sbplg_tp188rv00000gn/T/codex-clipboard-a414181e-93e9-4dc1-b42c-033a70328b85.png`
  - `/var/folders/2d/ynmk9sn560sbplg_tp188rv00000gn/T/codex-clipboard-d9f1ec2c-1dda-4df5-a623-96c24d761c38.png`
- Visual direction: supplied three-column mail layout with Reddit-like type density, restrained light surfaces, hairline dividers, compact interactions, and one orange brand accent
- Final Chrome viewport: 1920×873, the actual desktop window used for the interaction and raster pass
- Intended narrow viewport: 390×844
- Local route: `http://127.0.0.1:8000/`

## Implemented comparison surfaces

### Structure

- Persistent left rail for Compose, Inbox, AI Brief, Tasks, Calendar, five selectable mock accounts, Smart Labels, Automations, assistant, and BYOK.
- Initial two-column inbox with a full-width message list; selecting mail progressively reveals the compact list and reader as a third column.
- Independently scrolling message list with search, knowledge-index banner, category tabs, dense rows, labels, unread state, and selection.
- Independently scrolling reader with mail toolbar, sender, subject, AI summary, linked task, calendar card, body, attachments, RAG evidence, LangGraph run map, and reply actions.
- Reader tools use separate layered glass capsules for response, organization, timing, and overflow actions. Global Ask, message AI, and BYOK are separate, origin-aware surfaces that preserve context.
- Tasks is a five-column drag/drop board with optimistic persisted status moves, reminder capture, and an inspector; Calendar has month/week/day; AI Brief has Overview/Knowledge/Health/Reports.
- The composer uses one width contract for the outer dialog and inner sheet, preventing its AI controls and send footer from clipping at the right edge.

### Visual tokens

- Local DM Sans and Geist fonts.
- Local Phosphor icon font; no emoji or handcrafted placeholder icons.
- Light neutral palette, orange accent, small label colors, 1px dividers, 10px standard radii, 16px panels, and restrained dialog depth.
- Responsive breakpoints at 1180, 920, 720, and 520px.
- `prefers-reduced-motion` disables effective animation.

### Core interactive states

- Initial preparation and skeleton rows
- Important/Updates/Promotions/All tabs
- Read, star, archive, snooze, and label actions
- AI Brief, Tasks, and Calendar views
- Traditional compose and live DeepSeek compose
- Longer, Shorter, Rewrite, Grammar, and selected-text formatting
- Attachment metadata with AI-exclusion disclosure
- Exact send/schedule review
- Smart Label and Filter management
- Natural-language assistant plan and approval
- BYOK save and connection test
- Knowledge search results
- Atlax Tech account identity without credential fragments in the profile row
- Origin-aware Automations sheet from both the sidebar and list toolbar
- Dynamic 24-message account and navigation counts
- Selectable Gmail, Outlook, iCloud, QQ Mail, and locally added Yahoo inboxes plus a persistent mock account connection flow
- Non-modal Smart Label creation beside the sidebar plus control
- Reply all, mark unread, copy sender, evidence trace, and grouped toolbar feedback

## Automated UI integrity evidence

- `node --check app/static/app.js`: passed.
- Template/JavaScript selector audit: all 98 exact literal ID selectors used by JavaScript exist in the HTML shell; the one generated task input is validated separately at render time.
- Unsafe-rendering scan: no `innerHTML`, `insertAdjacentHTML`, `document.write`, `eval`, or `new Function` in the UI.
- FastAPI shell/API tests: 104 passed.
- CSP and framing protection assertions: passed.
- Core interaction APIs, including manual compose, live-AI provider doubles, exact approval, labels, filters, tasks, and assistant plans: passed.

## Raster comparison

- The supplied initial-inbox reference and the rendered two-column inbox were normalized to the same 1920×873 top viewport, placed in `/private/tmp/actmail-compare-inbox.png`, and visually inspected together.
- The supplied reader reference and the rendered three-column reader were normalized to the same viewport, placed in `/private/tmp/actmail-compare-reader.png`, and visually inspected together.
- The supplied compose reference and the rendered 820px reply assistant were normalized to the same viewport, placed in `/private/tmp/actmail-compare-compose.png`, and visually inspected together.
- Corrected visible issues: initial reader disclosure, flat toolbar grouping, AI action scope, origin-inconsistent dialogs, knowledge-view status placement, clipped workspace controls, and unused lower workspace regions.
- Corrected the account identity and removed masked credentials from the persistent profile surface. BYOK connection detail remains inside its dedicated settings sheet.
- Anchored Automations to the exact triggering control rather than opening it as a lower-right modal.
- Chrome first reproduced the reported board rollback. The final implementation uses pointer coordinates plus `document.elementFromPoint(...)` to resolve the destination column, updates optimistically, persists through the task API, and rolls back only on an API failure. A move to Done, a three-second stability check, a reload, and a move back to Inbox all preserved the selected state.
- Chrome verified the initial two-column inbox, selectable accounts, locally added Yahoo account, non-modal account/label/automation panels beside their triggers, grouped toolbar feedback, message-scoped AI panel, unclipped reply assistant, live DeepSeek drafting, Task Board persistence, Calendar month/week/day controls, and AI Brief Overview/Knowledge/Health/Reports.
- Iteration history: stale cached assets caused the old profile/accounts UI and were fixed with versioned assets plus `Cache-Control: no-store`; native drag handling reproduced the board rollback and was replaced with pointer-target resolution; account and label badges were aligned to the same visibility predicate used by the message list.

## Manual raster checklist

1. Confirm rail/message/reader widths follow the reference and all three regions scroll independently.
2. Confirm DM Sans/Geist load without fallback and Phosphor glyphs are correct.
3. Check selected/unread rows, label chips, and hover/focus states without content shift.
4. Open the Project Alpha message and compare subject, summary, task, calendar, and body rhythm.
5. Open Reply and compare sheet width, layering, address fields, AI controls, body editor, and send controls.
6. Open exact review, Smart Labels, Smart Filters, assistant approval, and BYOK settings.
7. Exercise 720px reader transition and 390×844 bottom navigation.
8. Check the browser console after preparation, search, compose, transform, review, label/filter changes, and assistant execution.

## Verification

- `node --check app/static/app.js`: passed.
- `git diff --check`: passed.
- `.venv/bin/pytest -q`: 104 passed (one upstream Starlette deprecation warning).
- `.venv/bin/python evals/runner.py`: 10/10 cases and all 13 hard gates passed.
- Final Chrome interaction and raster QA passed at 1920×873. The inbox, reader, and compose frames were also inspected side by side with the supplied references.

## Result

Functional, interaction, responsive desktop, and raster QA: passed.

final result: passed
