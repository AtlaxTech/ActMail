# ActMail Technical Design

## 1. Purpose

This document describes the implemented AI-native mailbox demo. It covers the familiar email product shell, live DeepSeek BYOK features, RAG over mail and local knowledge, thread-linked tasks, Smart Labels and Filters, exact send review, and the existing governed LangGraph execution path.

The governing rule is unchanged:

> The model proposes; deterministic code validates, authorizes, executes, and verifies.

Mocked provider edges are deliberate: fixture mail accounts and local mail/calendar adapters keep the demo repeatable. The application logic behind them—validation, persistence, scheduling, approvals, idempotency, receipts, agent plans, retrieval, and user overrides—is real. DeepSeek calls are live once the user configures BYOK.

## 2. Runtime and dependencies

- Python 3.12
- FastAPI + Jinja2 application shell
- Pydantic v2 strict domain/request schemas
- SQLite business state, execution journal, provider settings, and LangGraph checkpoints
- LangGraph for durable governed workflows
- LanceDB plus deterministic embedding for local retrieval
- OpenAI Python SDK as the DeepSeek-compatible HTTP adapter
- HTTPX SOCKS transport support for developer environments that route provider traffic through a proxy
- Vanilla JavaScript and CSS; no frontend build step

## 3. Dependency direction

```text
browser
  -> FastAPI routes and request schemas
    -> application services / workflow orchestration
      -> framework-free domain contracts

application services
  -> persistence, retrieval, model, and tool ports/adapters

LangGraph nodes
  -> model gateway, retrieval, permission policy, tool registry
```

`app/domain/` imports no FastAPI, SQLite, LangGraph, OpenAI SDK, or browser concerns. Routes validate and delegate; they do not contain business decisions.

## 4. System map

```mermaid
flowchart LR
    UI["Three-column mailbox UI"] --> API["FastAPI routes"]
    API --> Mailbox["MailboxService"]
    API --> Work["ActMailService"]

    Mailbox --> MailRepo["MailboxRepository / SQLite"]
    Mailbox --> DS["ByokAIProvider / DeepSeek"]
    Mailbox --> KB["LanceDB knowledge"]
    Mailbox --> Memory["Confirmed memory"]

    Work --> Graph["LangGraph governed workflow"]
    Graph --> Gateway["ModelGateway"]
    Gateway --> Configured["ConfiguredModelProvider"]
    Configured --> DSModel["DeepSeekModel when BYOK exists"]
    Configured --> Fake["Deterministic baseline otherwise"]
    Graph --> Guard["Schema + evidence + permission guards"]
    Graph --> Tools["Authoritative ToolRegistry"]
    Graph --> Checkpoint["SQLite checkpoint"]
    Tools --> Journal["Idempotency journal + local adapters"]
```

## 5. Source and mutable state

Fixture messages under `data/fixtures/` are immutable source records. User and AI state lives in SQLite and references a source `message_id`.

### 5.1 Business tables

| Table | Purpose |
|---|---|
| `mailbox_message_state` | Unread, star, archive, and snooze state |
| `smart_labels` | Default and custom label definitions |
| `message_labels` | Multi-label assignment with manual/rule/AI source |
| `smart_filters` | Natural-language rule plus deterministic action |
| `mailbox_tasks` | Thread-linked task, due date, status, source, user override |
| `mailbox_drafts` | Headers, body, style, language, status, schedule, hash, receipt |
| `assistant_plans` | Proposed allowlisted actions, exact hash, terminal result |
| `mailbox_ai_cache` | Content hash, model, summary, points, labels, action items |
| `provider_settings` | Local provider/base URL/model/secret setting |
| `mailbox_accounts` | Mock provider identity and selectable account metadata |

Existing run, approval, memory, execution, and checkpoint tables remain separate. A demo reset clears mailbox activity, AI caches, runs, effects, and checkpoints but preserves provider settings.

### 5.2 State separation

- Run state is the recoverable execution scene for one workflow.
- Confirmed memory is an explicit user preference across runs.
- Knowledge is indexed reference material and mail evidence.
- Mailbox projection is UI/business state.

None of these is silently promoted into another lifecycle.

## 6. BYOK architecture

### 6.1 Configuration

`MailboxRepository` stores provider, base URL, model, and API key locally. Public projections return only `configured` and a last-four `key_hint`. Empty key updates preserve the current secret.

Demo storage is not a production secrets manager. Production must use platform keychain or encrypted KMS-backed storage.

### 6.2 Provider adapter

`ByokAIProvider.complete_json()` creates an OpenAI-compatible client at call time and requests JSON mode. The default endpoint is `https://api.deepseek.com`; the default demo model is `deepseek-v4-flash`. DeepSeek V4 enables thinking by default, but ActMail explicitly disables thinking for schema-shaped mailbox calls. This avoids spending the short connection-test token budget on hidden reasoning before the final JSON object.

Allowed custom base URLs must use HTTPS, except explicit localhost endpoints for development. Missing keys raise `BYOK_REQUIRED` (409). Authentication, balance, model, rate-limit, provider, JSON, proxy, and network failures become specific sanitized `LIVE_AI_UNAVAILABLE` messages (503, retryable). Raw provider errors, payloads, and keys do not cross the API boundary.

### 6.3 Existing workflow provider

`ConfiguredModelProvider` checks the current setting on every call, so changing BYOK requires no restart. With a configured key it selects `DeepSeekModel`; otherwise it selects the deterministic FakeModel baseline used by offline tests and initial data preparation.

Raw workflow output still goes through `ModelGateway`: strict Pydantic validation, at most one schema-aware repair, and stable error handling.

## 7. AI mailbox refresh

`MailboxService.refresh_ai()` makes one batch JSON-mode request for the 24 fixture emails. The source set is distributed across four default mock accounts. Account selection is a real mailbox projection; adding an account validates and persists a local account record but deliberately performs no provider OAuth or network sync.

Input:

- label IDs and current natural-language rules
- message ID, sender, subject, and body

Excluded:

- attachments and attachment bytes
- secrets and provider settings
- executable tools or unbounded system instructions

Output contract:

```json
{
  "messages": [
    {
      "id": "email-alpha-review",
      "summary": "...",
      "summary_points": ["..."],
      "labels": ["important"],
      "action_items": [{"title": "...", "due_at": null}]
    }
  ]
}
```

Deterministic code drops unknown IDs, unknown labels, empty summaries, oversized fields, and malformed action items. It replaces only non-manual label assignments. `ensure_task` does not overwrite an existing task, which preserves user status and override.

## 8. RAG and the mailbox knowledge model

ActMail treats each message as a source document and combines three retrieval classes:

1. lexical mail search over sender, subject, and body;
2. confirmed user memory scoped to the demo user;
3. LanceDB retrieval over local knowledge Markdown.

AI writing builds a query from the intent or current subject, retrieves relevant knowledge, and sends only stable source ID, title, and snippet fields to the provider. Confirmed memory is included separately so the model cannot confuse a project document with a personal preference.

The governed LangGraph path applies a stricter evidence allowlist: a plan may cite only source IDs returned during that run. UI projections include evidence, `run_id`, node map, approval state, and receipts but redact full prompts and sensitive body content from events.

## 9. Compose and draft lifecycle

```mermaid
stateDiagram-v2
    [*] --> Editing: DeepSeek generates or user edits
    Editing --> Editing: transform / save
    Editing --> AwaitingApproval: normalize + hash exact payload
    AwaitingApproval --> Editing: any edit clears hash
    AwaitingApproval --> Rejected: keep as draft
    AwaitingApproval --> Sent: exact approve
    AwaitingApproval --> Scheduled: exact approve + future time
    Sent --> Sent: duplicate approve is idempotent
    Scheduled --> Scheduled: duplicate approve is idempotent
```

### 9.1 Generation

`DraftCommand` validates mode, intent, style, language, recipient lists, subject, signature, operation, current body, selected text, and attachment names. The model receives message text context, confirmed preferences, retrieved evidence, and requested headers. Attachments are returned in an `attachments_ignored` audit field but never sent to the model.

Generate creates a persisted `editing` draft. Longer, Shorter, Rewrite, and Grammar return content for the existing draft; the UI applies `replacement` only to a selected range when present.

### 9.2 Review

`DraftUpdate` validates recipients and requires a future schedule. The review payload contains draft ID, To/Cc/Bcc, subject, body, attachment names, and schedule. Canonical JSON with sorted keys and compact separators is SHA-256 hashed.

Only a matching `SendDecision` may transition the draft. Duplicate matching approval returns the original stored receipt. A different decision after a terminal state or a stale hash is rejected.

### 9.3 Provider boundary

The local send receipt is the deterministic demo adapter. It includes one idempotency key, receipt ID, effect type, accepted time, schedule, and recipient count. Replacing this adapter with SMTP/Gmail must preserve the same command/receipt/idempotency contract.

## 10. Smart Labels

Three default rows are seeded by stable IDs: `important`, `promotion`, and `notification`. `ensure_default_label` can update system name/color during migrations while preserving the user-edited prompt. Application rules reject delete, rename, and recolor operations for defaults.

Custom labels use generated stable IDs and a maximum count of three. Assignments use a composite `(message_id, label_id)` key and a source string:

- `manual`
- `rule-engine`
- `ai:<model>`
- `filter:<id>`
- `assistant:<plan_id>`

Manual assignments survive live classification refreshes.

## 11. Smart Filters

A filter stores display name, natural-language prompt, deterministic `FilterAction`, optional action value, enabled flag, and match count. Offline matching tokenizes the prompt, removes stop words, and requires a bounded keyword overlap with message text.

The natural-language rule never executes directly. The allowlist is:

- `mark_read`
- `star`
- `archive`
- `snooze`
- `apply_label` with an existing label ID

Future live classification can propose matches; application code still owns action validation and execution.

## 12. Task Agent

Task rows bind to one `message_id` and record `source` and `user_override`. Live AI refresh can create tasks but cannot overwrite an existing task. Sending or scheduling a related reply updates only non-overridden tasks to `waiting` or `scheduled`.

A direct user status update always writes `user_override=true`. Every automatic transition checks that flag first.

This gives the desired product behavior: the agent maintains current work when the user is passive, and yields permanently when the user expresses an explicit decision.

## 13. Workflow assistant

The assistant accepts a natural-language command and asks DeepSeek for the smallest set of local mailbox actions. Deterministic validation enforces:

- action type is in the reversible allowlist;
- every message ID exists in the current snapshot;
- an apply-label target exists;
- at most 12 actions are retained;
- empty/invalid plans do not reach approval.

The stored plan hash covers the generated plan ID and normalized actions. Execution requires the exact hash and becomes terminal/idempotent. The assistant cannot send mail or create an external calendar event; those effects require the governed LangGraph flow.

## 14. Governed LangGraph lifecycle

The existing graph remains the high-assurance path for multi-step work:

```text
load_email
  -> analyze_email
  -> retrieve_context
  -> build_plan
  -> guard_plan
  -> permission_gate
  -> execute_safe_actions
  -> await_approval (durable interrupt)
  -> execute_approved_actions
  -> verify_receipts
  -> complete / partial / rejected
```

Core invariants:

1. The model cannot introduce an unknown tool.
2. Registry risk overrides model risk.
3. Cited evidence must be in the current retrieval allowlist.
4. External writes are zero before exact approval.
5. Resume input must match the pending approval ID and payload hash.
6. Tool arguments are revalidated at execution.
7. Execution uses semantic idempotency keys and a local journal.
8. Bounded retry preserves completed action results.
9. A post-effect crash reconciles an existing provider receipt before replay.
10. Run trace is redacted and safe for UI projection.

## 15. API surface

### Mailbox

- `GET /api/mailbox`
- `GET /api/mailbox/search?q=`
- `PATCH /api/mailbox/messages/{message_id}`
- `POST /api/mailbox/messages/{message_id}/snooze`
- `POST /api/mailbox/messages/{message_id}/labels`

### Labels, filters, tasks

- `POST|PATCH|DELETE /api/mailbox/labels...`
- `POST|PATCH|DELETE /api/mailbox/filters...`
- `PATCH /api/mailbox/tasks/{task_id}`

### Live AI and compose

- `POST /api/mailbox/ai/refresh`
- `POST /api/mailbox/compose/generate`
- `POST /api/mailbox/drafts` (traditional/manual draft)
- `PUT /api/mailbox/drafts/{draft_id}`
- `POST /api/mailbox/drafts/{draft_id}/review`
- `POST /api/mailbox/drafts/{draft_id}/decision`

### BYOK and assistant

- `GET|PUT /api/mailbox/settings/provider`
- `POST /api/mailbox/settings/provider/test`
- `POST /api/mailbox/assistant/plans`
- `POST /api/mailbox/assistant/plans/{plan_id}/execute`

### Governed work

- Existing email, Work Brief, run, approval, retry, memory, reset, and failure-injection endpoints remain supported.

## 16. Error and security boundaries

- Request models use `extra="forbid"`.
- Recipient lists normalize case, remove duplicates, and reject whitespace/missing `@`.
- Provider base URL requires HTTPS except localhost.
- Key values never appear in API responses, health, logs, events, or traces.
- Unhandled errors return a generic 500 without paths, SQL, stack frames, or provider output.
- CSP limits scripts/styles/images/connections to self, denies framing, and disables referrer leakage.
- Browser code builds untrusted message content with `textContent`/DOM nodes, not HTML interpolation.
- Attachment content is outside every model prompt.

## 17. Verification strategy

Offline tests cover:

- domain schema rejection and provider boundary repair;
- retrieval/evidence guard behavior;
- permission pause/resume/reject;
- retry, idempotency, and post-effect crash reconciliation;
- 24-message, four-account Work Brief and Mission compilation;
- mailbox projection and local state mutation;
- default/custom label rules;
- BYOK secret redaction and provider switching;
- live-AI output handling through a deterministic provider double;
- draft review/hash/idempotency and ignored attachments;
- user task override precedence;
- allowlisted assistant planning, exact execution, and duplicate execution.

`node --check` verifies browser syntax. Visual QA must use a rendered browser comparison; code inspection is not a visual pass.

## 18. Production evolution

Before production, add OAuth and least-privilege provider scopes, encrypted secrets, real mail/thread synchronization, real provider idempotency/reconciliation, Postgres, background queues, streaming progress, multi-user tenancy, attachment malware/data-loss controls, rate limits, OpenTelemetry, cost budgets, provider contract tests, deletion/export controls, and evaluations built from safely anonymized production-like traffic.
