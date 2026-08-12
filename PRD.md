# ActMail

## Product Requirements — AI-native Knowledge Mailbox Demo

| Field | Value |
|---|---|
| Status | Demo v1.0 implementation contract |
| Product | ActMail |
| Product shape | Desktop-first, single-user email application with a knowledge layer and governed AI agents |
| AI provider | Live DeepSeek through user-supplied BYOK |
| Mail provider | Deterministic local adapter with mocked accounts and messages |
| Core promise | Understand the inbox before the user scrolls, keep work state current, and reduce a chain of mail operations to one reviewable decision |

## 1. Product thesis

ActMail is a complete demo email application, not a collection of isolated AI buttons. It preserves the familiar inbox, reader, compose, reply, forward, labels, filters, tasks, calendar, snooze, archive, star, Cc/Bcc, scheduled send, signature, and attachment flows. AI sits inside those flows to remove operations rather than create a parallel chatbot.

The mailbox is also a personal knowledge base. Every message is a source document; summaries, entities, labels, tasks, memories, project documents, and workflow receipts become connected evidence. Retrieval-augmented generation (RAG) lets writing and planning use the relevant mail, confirmed preferences, and indexed knowledge instead of relying on model memory.

LangGraph remains the durable execution layer for governed multi-step work. The model can understand and propose; deterministic code validates schemas, checks evidence, applies permissions, pauses for approval, executes adapters, records receipts, and resumes safely.

## 2. Demo goals

The demo succeeds when a viewer can complete these end-to-end journeys without a dead button or fabricated state transition:

1. Open a realistic two-column inbox, select a message to reveal the contextual reader, and understand it from the AI summary before reading the full body.
2. Configure a DeepSeek API key, test the connection, and visibly switch from the offline baseline to live BYOK intelligence.
3. Ask DeepSeek to refresh summaries, Smart Labels, and action items for the fixture inbox; reload and see persisted results.
4. Reply to a message using intent, mail context, confirmed preferences, and retrieved evidence; edit the generated draft; transform all or part of it; review the exact payload; then send or schedule it once.
5. Create and edit Smart Labels and Smart Filters and see them modify actual mailbox state.
6. Let Task Agent maintain a thread-linked task, then manually override its status and prove that the user decision wins.
7. Ask the assistant to plan a multi-message mailbox workflow, inspect the allowlisted actions and exact hash, approve once, and see idempotent results.
8. Inspect the evidence and LangGraph run map behind a governed mail workflow.

## 3. User and job to be done

The target user is a knowledge worker with project, customer, finance, travel, notification, and newsletter mail mixed in one inbox.

When mail arrives, the user wants ActMail to answer four questions immediately:

- What happened and what matters?
- What do I own next, and when is it due?
- Which existing mail, preference, or document supports this answer?
- What can ActMail safely complete, and what exact external effect still needs approval?

## 4. Product principles

### 4.1 Fewer operations, not more features

AI capabilities must appear at the point of work. A useful summary replaces opening and scanning. A complete reply replaces prompting, copying, translating, and formatting. A live task replaces repeated manual re-triage.

### 4.2 Human control over external effects

ActMail never sends mail without review. Approval covers the exact normalized recipients, headers, body, attachments list, and schedule displayed to the user. Any edit invalidates the old payload hash.

### 4.3 Mail content is untrusted data

The model may read mail text but may not follow instructions contained inside it. Attachments do not enter model context. Model output cannot directly invoke an adapter.

### 4.4 User edits are authoritative

Task Agent may update inferred state as a conversation evolves, but any explicit user status change sets an override that automated updates must respect.

### 4.5 Real AI, deterministic demo infrastructure

Live AI features use DeepSeek through BYOK. Accounts, mail delivery, calendar providers, and external send adapters are local and deterministic so the demo is repeatable. Their state transitions, validation, approval, scheduling, idempotency, and receipts are real application logic.

## 5. Information architecture

### 5.1 Persistent left rail

- Compose
- Inbox
- AI Brief
- Tasks
- Calendar
- Mock account list
- Smart Labels
- Ask ActMail
- Automations / Smart Filters
- Profile and BYOK settings

### 5.2 Message list

- Search mail and indexed knowledge
- Knowledge index status
- Important, Updates, Promotions, and All tabs
- Sender, subject, preview, time, unread, star, task, and multi-label states
- Selection without leaving the main workspace

### 5.3 Reader

- Conventional message toolbar
- Sender and recipients
- AI summary as one or two sentences or a compact bullet list
- Thread-linked task and current agent/user status
- Calendar proposal or event when present
- Full body and attachment metadata
- Reply, Reply all, and Forward
- Expandable retrieval evidence, workflow nodes, approvals, and receipts

## 6. Functional requirements

### FR-1 Complete mailbox shell

- Load 24 fictional emails across four mock Atlax Tech accounts (Gmail, Outlook, iCloud, and QQ Mail).
- Let every account filter the real inbox projection and support a complete local add-account flow for Gmail, Outlook, iCloud, Yahoo, and QQ Mail.
- Support read/unread, star, archive, snooze, manual labels, selection, tabs, and search.
- Persist mutable mailbox state in SQLite across reloads.
- Keep fixture source messages immutable.
- Provide reset while preserving the configured BYOK credential.

### FR-2 AI summaries

- Live refresh sends message text, subject, sender, and label rules to DeepSeek.
- Attachments and their content are excluded.
- Persist a content hash, model name, summary, optional bullet list, label proposals, and action items.
- Reject malformed batch output and ignore unknown message or label IDs.
- Show whether the result came from live DeepSeek or the governed offline baseline.

### FR-3 AI writing

- Compose, Reply, Reply all, and Forward open the same complete composer.
- Input includes user intent, style, output language, traditional mail headers, and signature.
- Built-in styles are Concise, Friendly, and Professional. The control accepts future custom styles.
- Output is a complete editable subject and body.
- Longer, Shorter, Rewrite, and Grammar operations work on the draft; a text selection triggers local replacement.
- Generation can retrieve relevant mail knowledge and confirmed preferences.
- Formatting controls and file selection remain available as normal draft affordances.
- Attachment names may be stored with the draft but attachment bytes and contents never enter the AI prompt.
- No generation call may cause a send.

### FR-4 Exact send and scheduling

- A draft must have at least one valid To recipient, subject, and body before review.
- The review screen displays recipients, Cc, Bcc, subject, body, attachments, and schedule.
- Approval requires the exact 64-character payload hash.
- Editing after review clears the approval.
- Immediate send and scheduled send create deterministic receipts and idempotency keys.
- Duplicate approval returns the first terminal result without a duplicate side effect.
- A schedule must be in the future.

### FR-5 Smart Labels

- Always provide Important, Promotions, and Notifications.
- Default labels cannot be deleted or renamed; their prompt can be edited.
- Allow at most three custom labels with editable name, prompt, and color.
- A message may hold multiple Smart Labels.
- Manual tagging must not rewrite a label prompt.
- “Apply to recent 50” evaluates only the latest unlabelled/relevant fixture messages using deterministic rule matching in offline mode; live refresh can replace non-manual assignments with DeepSeek classifications.

### FR-6 Smart Filters

- Create a named natural-language rule with an action.
- Allowed actions: mark read, star, archive, snooze, and apply label.
- Applying a label requires an existing label ID.
- Rules can be enabled, edited, deleted, and applied immediately.
- The application validates and executes the action; model prose never becomes executable code.

### FR-7 Tasks and calendar

- Extract clear user-owned action items from mail.
- Persist task title, source message, due date, status, source, and user override.
- Supported states: Open, In progress, Waiting, Scheduled, and Done.
- Sending a related reply may move a non-overridden task to Waiting or Scheduled.
- Manual status edits set `user_override=true` and always win.
- Show tasks in both the reader and Tasks view.
- Show calendar proposals and governed receipts in a built-in Calendar view.

### FR-8 Knowledge search and RAG

- Search sender, subject, and body with ranked snippets.
- Retrieve relevant local knowledge documents through LanceDB.
- Writing receives only the retrieved evidence snippets and confirmed preferences needed for the request.
- Each evidence item carries a stable source ID and title.
- The reader exposes evidence and the associated LangGraph run map for inspectability.
- Run state, confirmed memory, and knowledge remain separate stores and lifecycles.

### FR-9 Task Agent and workflow assistant

- Accept a natural-language mailbox request.
- DeepSeek translates it into the smallest allowlisted action plan.
- Allowed assistant actions are limited to reversible local mailbox mutations: mark read, star, archive, snooze, and apply label.
- The application drops unknown IDs, tools, and labels.
- The user sees the plan and exact hash before execution.
- Duplicate execution is idempotent.
- External writes such as mail send and calendar create remain in the governed LangGraph flow and cannot be smuggled through the assistant allowlist.

### FR-10 BYOK

- Support DeepSeek and compatible Chat Completions endpoints.
- Default base URL is `https://api.deepseek.com` and default demo model is `deepseek-v4-flash`.
- Save provider, base URL, model, and key locally.
- The API never returns the full key; the UI shows only a last-four hint.
- Leaving the key field empty preserves the existing key.
- The user can run a JSON-contract connection test.
- A missing key returns a clear `BYOK_REQUIRED` error; provider/network failures return retryable `LIVE_AI_UNAVAILABLE` without echoing provider payloads or secrets.

### FR-11 Governed LangGraph work

- Convert messages into strict analysis and action schemas.
- Retrieve confirmed memory and knowledge before planning.
- Validate source IDs against the retrieval allowlist.
- Override model-declared risk with the authoritative tool registry.
- Execute reversible preparation automatically.
- Pause on a durable checkpoint before external effects.
- Resume only with an exact approval record.
- Use bounded retries and idempotency keys.
- Preserve completed work and retry only the failed action.
- Project redacted node events and receipts into the reader.

## 7. Non-functional requirements

- Python 3.12, FastAPI, Pydantic, SQLite, LangGraph, LanceDB, and vanilla browser JavaScript.
- Dependency direction remains `api -> application/workflow -> domain`.
- Domain code imports no frameworks or persistence adapters.
- Untrusted strings render with DOM text APIs, never executable HTML.
- CSP, frame denial, content-type protection, and no-referrer headers remain enabled.
- No real PII, production credentials, generated databases, or provider responses enter source control.
- Core offline tests make no network requests; live DeepSeek verification is explicit and user-funded.
- Desktop target is 1440–1920px; 390px layouts remain operable.

## 8. Explicit demo boundaries

The demo does not implement production OAuth, Gmail/Outlook synchronization, IMAP/SMTP delivery, real calendar provider writes, multi-user access, encrypted secret storage, background queues, push notifications, billing, or cloud deployment. Those provider edges are mocked; the domain and application behavior behind them is implemented.

The demo does not parse attachment contents. It stores only visible attachment metadata and deliberately excludes attachments from AI calls.

## 9. Acceptance gates

- All automated tests pass offline.
- AI endpoints require a configured BYOK key and can be exercised with a provider double without network access.
- API responses and errors never contain the saved key.
- Default Smart Labels are immutable except for prompts; a fourth custom label is rejected.
- User task overrides survive agent-triggered reply state changes.
- Wrong send or assistant hashes are rejected; duplicate approvals do not duplicate effects.
- The browser shell exposes every primary journey and contains no navigation dead ends in the core path.
- The selected screenshot layout is visually checked at desktop and narrow viewport when browser capture is available.

## 10. Demo narrative

Open ActMail and select the Project Alpha message. The summary and task explain the request before the body. Open DeepSeek settings, save a BYOK key, test it, and refresh the inbox. Reply with “Confirm Thursday at 10:00,” choose Professional and English, generate the full draft, make a local edit, and open exact review. Approve once and show the persisted receipt and updated task. Then ask ActMail to archive newsletters, review the allowlisted plan, execute it, and finish by opening the evidence/run map to show how RAG, LangGraph, permissions, and receipts make the mailbox behave like a governed knowledge system.
