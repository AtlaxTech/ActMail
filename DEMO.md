# ActMail Demo Runbook

## Before the room

```bash
source .venv/bin/activate
pytest -q
python evals/runner.py
uvicorn app.main:app --reload
```

Open the local app, reset the demo if needed, and keep your DeepSeek key ready. Never paste the key into source files, terminal history, screenshots, or chat.

## 5-minute product story

### 0:00–0:40 — Mailbox as knowledge

Open the Project Alpha message.

> This still behaves like an email app, but ActMail treats every message as part of a knowledge base. Before I scroll, it has already compressed the message into a summary, maintained a task linked to the thread, and connected the relevant evidence and workflow state.

Point to the three-column layout, summary, task, calendar card, and collapsed `RAG evidence & LangGraph run` section.

### 0:40–1:20 — Live DeepSeek BYOK

Open the lower-left profile, paste the key, save, and test the connection.

> The AI is not mocked. This is my DeepSeek account through BYOK. The key remains in the local runtime database and the app only exposes a last-four hint. Existing workflows switch provider without a restart.

Click the refresh icon.

> One model call updates summaries, labels, and clear user-owned action items across the inbox. Deterministic code rejects unknown message IDs, labels, and malformed output. Attachments are excluded.

### 1:20–2:30 — Intent to complete draft

Click Reply on Project Alpha. Enter `Confirm Thursday at 10:00 and ask Dana to share the final agenda.` Choose Professional and English, then Generate.

> DeepSeek receives my intent, this email's text context, confirmed preferences, and retrieved knowledge. It returns a complete draft inside the normal composer—not a chat answer I still need to copy.

Select a sentence and click Rewrite. Show Longer/Shorter/Grammar, Cc/Bcc, signature, formatting, and attachment controls.

> Attachment metadata belongs to the draft, but attachment contents never enter the AI context. I can also ignore AI entirely and write a traditional draft; the same review and send logic still works.

### 2:30–3:15 — Exact human approval

Click Review send.

> AI generation never sends. Deterministic code normalizes the recipients, headers, body, attachments, and schedule and hashes this exact payload. If I edit anything, this approval becomes invalid.

Approve.

> The demo mail provider records one idempotent receipt. A duplicate approval returns the same result instead of sending twice. The thread task can advance automatically, but any task status I change manually always wins.

### 3:15–4:05 — Smart Labels and Filters

Open Smart Labels, explain the three immutable defaults, and create `Billing` with a natural-language prompt. Turn on recent-mail application.

Open Automations and create a filter such as `Quiet newsletters` → Mark read.

> Natural language describes membership, but it never becomes executable code. The application only permits a small action enum and validates every target. A message can have multiple labels, and manual tagging never changes the rule.

### 4:05–4:40 — Agent workflow with control

Open Ask ActMail and enter `Archive the newsletter and star the Project Alpha review.` Generate a plan, inspect it, then approve.

> DeepSeek translates the request into allowlisted mailbox actions. Unknown tools and IDs are dropped. The user approves the exact normalized plan hash; execution is deterministic and idempotent. Sending mail is deliberately absent from this shortcut and must use the governed effect path.

### 4:40–5:00 — RAG + LangGraph close

Expand the Project Alpha evidence/run section or open AI Brief.

> RAG grounds the decision in mail, confirmed memory, and LanceDB knowledge. LangGraph provides the durable execution state: schema validation, evidence allowlist, authoritative risk, checkpointed approval, bounded retry, idempotency, and receipts. That is why ActMail is a knowledge-base-like mail app with an agent, rather than another email summarizer.

## Fallback when the provider is unavailable

- Conventional mail, manual drafts, labels, filters, tasks, calendar, search, Work Brief, and the deterministic governed workflow remain usable.
- Show `offline-baseline` in `/health` and the clear `Connect DeepSeek` prompt.
- Do not claim the fallback summary came from DeepSeek.
- If a real request fails, keep the draft/intent visible, verify key/model/balance/network, and retry once.

## Demo safety checklist

- Use only the fictional fixture account and messages.
- Do not show the full API key; close the settings sheet after the last-four hint appears.
- Do not imply Gmail, Outlook, or Google Calendar is connected.
- Say `local demo adapter` for send/calendar receipts.
- Say `live DeepSeek` only after the connection test succeeds.
- Say `attachments excluded from AI context`; do not imply attachment analysis.
