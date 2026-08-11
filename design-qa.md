# ActMail Design QA

## Target

- Product: ActMail AI-native knowledge mailbox
- Reference images:
  - `/Users/qilong.lu/Desktop/截屏2026-08-12 00.01.53 (2).png`
  - `/Users/qilong.lu/Desktop/截屏2026-08-12 00.02.17.png`
  - `/Users/qilong.lu/Desktop/截屏2026-08-12 00.05.51.png`
  - `/var/folders/2d/ynmk9sn560sbplg_tp188rv00000gn/T/codex-clipboard-9468ee3f-42be-4482-a606-c8089d6ad282.png`
- Visual direction: supplied three-column mail layout with Reddit-like type density, restrained light surfaces, hairline dividers, compact interactions, and one orange brand accent
- Comparison viewport: 1555×1120 content area, matching the supplied reference aspect ratio
- Intended narrow viewport: 390×844
- Local route: `http://127.0.0.1:8000/`

## Implemented comparison surfaces

### Structure

- Persistent left rail for Compose, Inbox, AI Brief, Tasks, Calendar, mock account, Smart Labels, Automations, assistant, and BYOK.
- Initial two-column inbox with a full-width message list; selecting mail progressively reveals the compact list and reader as a third column.
- Independently scrolling message list with search, knowledge-index banner, category tabs, dense rows, labels, unread state, and selection.
- Independently scrolling reader with mail toolbar, sender, subject, AI summary, linked task, calendar card, body, attachments, RAG evidence, LangGraph run map, and reply actions.
- Reader tools use layered floating glass shells. Global Ask, message AI, and BYOK are separate, origin-aware surfaces that preserve context.
- Tasks is a five-column drag/drop board with reminder capture and an inspector; Calendar has month/week/day; AI Brief has Overview/Knowledge/Health/Reports.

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

## Automated UI integrity evidence

- `node --check app/static/app.js`: passed.
- Template/JavaScript selector audit: all 79 literal ID selectors used by JavaScript exist in the HTML shell.
- Unsafe-rendering scan: no `innerHTML`, `insertAdjacentHTML`, `document.write`, `eval`, or `new Function` in the UI.
- FastAPI shell/API tests: 100 passed.
- CSP and framing protection assertions: passed.
- Core interaction APIs, including manual compose, live-AI provider doubles, exact approval, labels, filters, tasks, and assistant plans: passed.

## Raster comparison

- The supplied initial-inbox reference and the rendered two-column inbox were placed in one 1555×1120 comparison input and visually inspected together.
- The supplied reader reference and the rendered three-column reader were placed in a second combined comparison input.
- Corrected visible issues: initial reader disclosure, flat toolbar grouping, AI action scope, origin-inconsistent dialogs, knowledge-view status placement, clipped workspace controls, and unused lower workspace regions.
- Verified task status drag in the selected WebView through the Pointer Events fallback, then dragged the task back to its original state. Native HTML5 drag remains available for desktop browsers.
- Final browser console: zero application errors or warnings after inbox, reader, message AI, Tasks, Calendar, AI Brief, Settings, synchronization, and global Ask flows.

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
- `.venv/bin/pytest -q`: 100 passed (one upstream Starlette deprecation warning).
- `.venv/bin/python evals/runner.py`: 10/10 cases and all 13 hard gates passed.
- In-app browser interaction and raster QA: passed at the comparison viewport.

## Result

Functional, structural, and raster visual QA: passed.

final result: PASS
