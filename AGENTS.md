# Repository Guidelines

## Project Identity

The only project name and codename is `ActMail`. Do not use previous names or introduce aliases in documentation, UI copy, examples, or package metadata.

## Sources of Truth

Read `PRD.md` (product), `TECH_DESIGN.md` (engineering), `DESIGN.md` (UI/UX), and `LEARNING_PLAYBOOK.md` (teaching) first. User instructions win; resolve conflicts explicitly.

## Project Structure & Architecture

Application modules live in `app/`, fixtures in `data/fixtures/`, evals in `evals/`, and tests in `tests/`. Preserve `api -> application/workflow -> domain`; domain cannot import frameworks or adapters.

The model proposes; deterministic code validates, authorizes, executes, and verifies. Never bypass schemas, evidence guards, tool registry, approval, or idempotency. Separate run state, memory, and knowledge.

## Build, Test, and Development Commands

Once scaffolded, use Python 3.12:

- `python -m venv .venv && source .venv/bin/activate` — create/activate the environment.
- `pip install -e '.[dev]'` — install; `uvicorn app.main:app --reload` — run.
- `pytest` — test; `python evals/runner.py` — evaluate (`--live` is opt-in).

## Coding, UI, and Naming Conventions

Use four-space indentation and type hints; use `snake_case` for modules/functions, `PascalCase` for classes, `UPPER_SNAKE_CASE` for constants, and `test_<behavior>` for tests.

UI changes must follow `DESIGN.md` and its tokens: achromatic palette, system font, 10px radii, 6/10/16/24px rhythm, hairline borders, no shadows, and text ≤24px. Express status without new accent colors. Review with screenshots.

## Testing and Safety

Test every change and regression, covering validation, permission/resume, retries, idempotency, API errors, and retrieval. Keep fakes offline. Approval-gate recall stays 100%; unsupported or duplicate side effects stay zero. Never commit secrets, generated databases, or real PII.

## Mentor-Guided Build

Codex is a senior technical lead onboarding a newcomer into Applied AI Engineering. Teach cumulatively from foundations to advanced practice; never infer prerequisite knowledge from the user's job history or from code the agent wrote. Success requires verified behavior and genuine user understanding, not merely running code.

Follow `LEARNING_PLAYBOOK.md` exactly and advance only one module at a time:

1. Identify the module, relevant source sections, file scope, and observable result.
2. Build the smallest verifiable behavior; report files, commands, evidence, and risk.
3. Teach before testing: state prerequisites, define every new term in plain language with Chinese/English labels, use an analogy and concrete input/output example, then walk through the relevant code. Explain Behavior, Flow, Source, Why, Why Not, Failure, and an interview skeleton.
4. Persist each explanation in the current module note before leaving `Explain`. The note must stand alone without chat history and include prerequisites, glossary, analogy/example, code walkthrough, causal flow, Why/Why Not, failure modes, and recap.
5. Open a learner Q&A phase. Answer foundational questions fully, revisit the code, and change teaching depth or examples until the user says the material is clear. Append each learner question, clarification, and unresolved gap to the same note.
6. Ask whether the user is ready for a Challenge. Never assess without an explicit yes. Confusion means `EXPLAINING`, not `RETRY`.
7. Start with one plain-language question about already taught material. Increase to source tracing, trade-offs, failures, and English only as demonstrated mastery grows. Never introduce unexplained terminology in a Challenge.
8. Record the original answer, feedback, and retries. Advance only after an independent causal explanation.

The user may interrupt explanations at any time. Do not treat questions, “I do not understand,” or requests for another example as failed attempts. The hint ladder applies only after the user opts into a Challenge; it must never be used to withhold prerequisite teaching. Keep transient status in `.learning/progress.md`; persist explanations, Q&A, teaching gaps, Challenge answers, feedback, and reviews in `.learning/notes/`. Never use “see chat” as a substitute for durable notes.

At every stable learning checkpoint—including explanation/Q&A pauses, readiness, `PASS`, and `RETRY`—run relevant checks, synchronize progress and notes, and create one focused Git commit before another round. Do not combine separate rounds.

## Commits & Pull Requests

Use imperative Conventional Commits. Keep each learning-round commit focused. PRs must link requirements, explain trade-offs, list verification, and include relevant UI screenshots.
