# ActMail

ActMail is a runnable AI-native email demo: a familiar three-column mailbox, a knowledge-base layer over mail, live DeepSeek BYOK writing/classification, thread-linked tasks, Smart Labels and Filters, and a governed LangGraph path for actions that change the outside world.

The design principle is simple:

> The model proposes; deterministic code validates, authorizes, executes, and verifies.

Fixture accounts, mail delivery, and calendar providers are local so the demo is repeatable. Their business state machines are implemented. AI is live once you add your DeepSeek key.

## What works

- 12-message inbox with read, star, archive, snooze, tabs, search, and multi-label state
- AI summary above every message, persisted after live refresh
- Compose, Reply, Reply all, Forward, Cc/Bcc, signature, attachment metadata, and scheduled send
- DeepSeek intent-to-draft with Concise, Friendly, and Professional styles; language selection; longer, shorter, rewrite, grammar, and selected-text replacement
- Exact send review with stale-hash rejection and idempotent receipts
- Three immutable default Smart Labels plus up to three custom labels
- Natural-language Smart Filters backed by deterministic actions
- Task extraction, Tasks view, Calendar view, and user-overrides-agent precedence
- Mail + memory + LanceDB knowledge search and evidence display
- Natural-language assistant plans with an action allowlist, exact approval hash, and idempotent execution
- LangGraph checkpoints, permission gates, evidence guards, retries, and receipts for governed external effects
- DeepSeek/OpenAI-compatible BYOK settings with connection test and secret redaction

## Run

Requires Python 3.12.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000` in a browser. API docs are at `/api/docs`.

Runtime data defaults to `data/.runtime/` and is ignored by Git. To isolate a run:

```bash
ACTMAIL_DATA_DIR=/tmp/actmail-demo uvicorn app.main:app --reload
```

## Connect DeepSeek BYOK

1. Open the profile/settings card in the lower-left rail.
2. Keep provider `DeepSeek` and base URL `https://api.deepseek.com`.
3. Keep or change model `deepseek-v4-flash`.
4. Paste the key, save, and run `Test connection`.
5. Use the refresh icon to classify/summarize the inbox, or open Reply and generate a draft.

The key is stored only in the local runtime SQLite database. API responses expose only a last-four hint. This is appropriate for a local demo, not production secret storage.

Without a key, conventional mailbox features and the deterministic governed baseline remain usable. DeepSeek-dependent endpoints return `BYOK_REQUIRED` and the UI opens settings.

## Five-minute demo

1. Open the Project Alpha mail and point to the summary, task, and evidence before the body.
2. Connect DeepSeek and refresh the inbox to show persisted live summaries and Smart Labels.
3. Click Reply, enter `Confirm Thursday at 10:00`, choose Professional and English, and generate the complete draft.
4. Edit the body, select a phrase and rewrite it, then open Review send.
5. Explain that the displayed recipients/body/schedule produce an exact hash; approve and show the one stored receipt plus task status update.
6. Open Smart Labels, create `Billing`, and optionally apply it to the recent fixture mail.
7. Ask ActMail to archive the newsletter, review its allowlisted plan, and approve once.
8. Open AI Brief or the reader evidence panel to show retrieved sources, LangGraph nodes, checkpoint, permission boundary, and receipts.

## Verification

```bash
pytest -q
python evals/runner.py
node --check app/static/app.js
```

The test suite never calls a paid model. Live behavior is exercised through the same BYOK adapter boundary with a deterministic provider double. Use the UI connection test for an explicit real DeepSeek request.

## Project map

```text
app/api/             HTTP schemas and routes
app/application/     mailbox use cases, Work Brief projection, run orchestration
app/domain/          framework-free contracts
app/model/           fake/live model boundary and DeepSeek BYOK adapter
app/persistence/     mailbox, run, approval, execution, memory SQLite adapters
app/retrieval/       confirmed memory, LanceDB knowledge, evidence guard
app/workflow/        LangGraph state, nodes, checkpoints, permission/resume flow
app/tools/           typed tool registry, retry, idempotency, local provider adapters
app/templates/       HTML shell
app/static/          three-column UI, icons, fonts, JavaScript, CSS
data/fixtures/       fictional mail
data/knowledge/      local indexed knowledge
evals/               offline evaluation dataset and gates
tests/               unit, integration, API, product, and adversarial tests
```

See [PRD.md](PRD.md), [TECH_DESIGN.md](TECH_DESIGN.md), [DESIGN.md](DESIGN.md), and [design-qa.md](design-qa.md) for the current contracts and verification state.

## Demo boundaries

There is no production OAuth, Gmail/Outlook synchronization, real external mail/calendar write, multi-user account system, encrypted keychain, or attachment-content processing. Those provider edges are intentionally local. Do not use real PII or commit API keys/runtime databases.
