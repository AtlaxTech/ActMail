"use strict";

const appState = {
  emails: [],
  selectedEmail: null,
  run: null,
  memories: [],
  busy: false,
  failureArmed: false,
};

const workspace = document.querySelector("#workspace");
const emailList = document.querySelector("#email-list");
const emailCount = document.querySelector("#email-count");
const toast = document.querySelector("#toast");

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = String(text);
  return node;
}

function formatDate(value) {
  return new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(value));
}

function labelize(value) {
  return String(value || "unknown").replaceAll("_", " ");
}

function formatCompactValue(value) {
  if (Array.isArray(value)) {
    return value.map((item) => (
      item && typeof item === "object"
        ? Object.values(item).join(" → ")
        : String(item)
    )).join(", ");
  }
  if (value && typeof value === "object") return JSON.stringify(value);
  return String(value);
}

function showToast(message) {
  toast.textContent = message;
  toast.hidden = false;
  window.clearTimeout(showToast.timer);
  showToast.timer = window.setTimeout(() => { toast.hidden = true; }, 3200);
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const payload = await response.json();
  if (!response.ok) {
    const error = new Error(payload.error?.message || "Request failed");
    error.code = payload.error?.code;
    error.runId = payload.error?.run_id;
    throw error;
  }
  return payload;
}

function appendLabeledValue(parent, label, value, className = "analysis-item") {
  const item = element("div", className);
  item.append(element("span", "meta-label", label));
  item.append(element("span", "meta-value", value ?? "—"));
  parent.append(item);
}

function makeSection(title, description, status) {
  const section = element("section", "surface-card");
  const heading = element("div", "section-heading");
  const copy = element("div");
  copy.append(element("h3", "", title));
  if (description) copy.append(element("p", "", description));
  heading.append(copy);
  if (status) {
    const statusNode = element("span", "status-label", labelize(status));
    statusNode.dataset.status = status;
    heading.append(statusNode);
  }
  section.append(heading);
  return section;
}

async function loadInbox() {
  const [inboxPayload, memoryPayload] = await Promise.all([
    api("/api/emails"),
    api("/api/memories"),
  ]);
  appState.emails = inboxPayload.emails;
  appState.memories = memoryPayload.memories;
  emailCount.textContent = String(appState.emails.length);
  renderInbox();
  const preferred = appState.emails.find((email) => email.id === "email-alpha-review") || appState.emails[0];
  if (preferred) await selectEmail(preferred.id);
}

function renderInbox() {
  emailList.replaceChildren();
  for (const email of appState.emails) {
    const button = element("button", "email-row");
    button.type = "button";
    button.dataset.emailId = email.id;
    button.setAttribute("aria-current", String(appState.selectedEmail?.id === email.id));
    button.append(element("span", "email-subject", email.subject));
    button.append(element("span", "email-preview", `${email.unread ? "Unread · " : ""}${email.sender} · ${formatDate(email.received_at)}`));
    button.addEventListener("click", () => selectEmail(email.id));
    emailList.append(button);
  }
}

async function selectEmail(emailId) {
  if (appState.busy) return;
  const payload = await api(`/api/emails/${encodeURIComponent(emailId)}`);
  appState.selectedEmail = payload.email;
  appState.run = null;
  renderInbox();
  renderWorkspace();
}

function renderWorkspace() {
  workspace.replaceChildren();
  const email = appState.selectedEmail;
  if (!email) return;

  const header = element("header", "email-header");
  const titleRow = element("div", "email-title-row");
  const titleCopy = element("div");
  titleCopy.append(element("p", "eyebrow", "Selected email"));
  titleCopy.append(element("h2", "", email.subject));
  const hint = appState.emails.find((item) => item.id === email.id)?.initial_priority_hint;
  const hintNode = element("span", "status-label", `${labelize(hint)} hint`);
  hintNode.dataset.status = hint;
  titleRow.append(titleCopy, hintNode);
  const metadata = element("div", "email-meta");
  metadata.append(
    element("span", "", `From ${email.sender}`),
    element("span", "", `To ${email.recipients.join(", ")}`),
    element("span", "", formatDate(email.received_at)),
  );
  header.append(titleRow, metadata, element("p", "email-body", email.body));
  workspace.append(header);

  const command = element("section", "run-command");
  const commandCopy = element("div");
  commandCopy.append(element("h3", "", appState.run ? "Workflow result" : "Analyze & plan"));
  commandCopy.append(element("p", "", "The model proposes. Deterministic code validates evidence, assigns risk, pauses for exact approval, executes, and verifies receipts."));
  const runButton = element("button", "action-button", appState.run ? "Run loaded" : "Analyze & Plan");
  runButton.type = "button";
  runButton.disabled = Boolean(appState.run) || appState.busy;
  runButton.addEventListener("click", startRun);
  command.append(commandCopy, runButton);
  workspace.append(command);

  if (appState.busy && !appState.run) {
    const loading = makeSection("Running workflow", "Analyzing, retrieving evidence, and validating a structured plan.", "analyzing");
    loading.append(element("div", "loading-line"), element("div", "loading-line"), element("div", "loading-line"));
    workspace.append(loading);
  } else if (appState.run) {
    workspace.append(renderRun(appState.run));
  }
}

async function startRun() {
  appState.busy = true;
  renderWorkspace();
  try {
    const payload = await api("/api/runs", {
      method: "POST",
      body: JSON.stringify({ email_id: appState.selectedEmail.id }),
    });
    appState.run = payload.run;
  } catch (error) {
    if (error.code === "ACTIVE_RUN_EXISTS" && error.runId) {
      appState.run = (await api(`/api/runs/${encodeURIComponent(error.runId)}`)).run;
      showToast("Loaded the existing active run.");
    } else {
      renderError(error);
      return;
    }
  } finally {
    appState.busy = false;
  }
  renderWorkspace();
}

function renderRun(run) {
  const flow = element("div", "workflow-state");
  if (run.state.analysis) flow.append(renderAnalysis(run.state.analysis, run.status));
  flow.append(renderContext(run.state.context_hits || []));
  if (run.state.plan) flow.append(renderPlan(run.state.plan, run.state.action_results || []));
  if (run.state.pending_approval) flow.append(renderApproval(run));
  flow.append(renderTimeline(run.events || []));
  flow.append(renderSummary(run.summary));
  if (["succeeded", "partial", "rejected", "failed"].includes(run.status)) {
    flow.append(renderMemoryForm());
  }
  return flow;
}

function renderAnalysis(analysis, status) {
  const section = makeSection("Analysis", "Structured output validated against the domain schema.", status);
  const grid = element("div", "analysis-grid");
  appendLabeledValue(grid, "Intent", labelize(analysis.intent));
  appendLabeledValue(grid, "Priority", labelize(analysis.priority));
  appendLabeledValue(grid, "Confidence", `${Math.round(analysis.confidence * 100)}%`);
  appendLabeledValue(grid, "Summary", analysis.summary, "analysis-item wide");
  appendLabeledValue(grid, "Uncertainty", analysis.uncertainties?.join(" · ") || "None declared");
  appendLabeledValue(grid, "People", analysis.entities?.people?.join(", ") || "None extracted");
  appendLabeledValue(grid, "Project", analysis.entities?.project || "None extracted");
  appendLabeledValue(grid, "Deadline", analysis.entities?.deadline || "None extracted");
  appendLabeledValue(grid, "Meeting window", analysis.entities?.meeting_window || "None extracted");
  section.append(grid);
  return section;
}

function renderContext(hits) {
  const section = makeSection("Evidence & context", "Only these retrieved source IDs may support the plan.", `${hits.length} sources`);
  const list = element("ul", "context-list");
  for (const hit of hits) {
    const item = element("li", "context-item");
    const top = element("div", "context-topline");
    top.append(element("span", "context-title", hit.title), element("span", "tool-name", labelize(hit.source_type)));
    item.append(top, element("p", "context-snippet", hit.snippet));
    list.append(item);
  }
  if (!hits.length) list.append(element("li", "muted-copy", "No retrieval was required for this email."));
  section.append(list);
  return section;
}

function renderPlan(plan, results) {
  const section = makeSection("Action plan", plan.goal, `${plan.actions.length} actions`);
  section.append(element("p", "plan-rationale muted-copy", plan.rationale));
  const list = element("ol", "action-list");
  for (const action of plan.actions) {
    const result = results.find((candidate) => candidate.ordinal === action.ordinal);
    const item = element("li", "action-item");
    const top = element("div", "action-topline");
    top.append(
      element("span", "action-purpose", `${action.ordinal + 1}. ${action.purpose}`),
      element("span", "status-label", labelize(result?.status || "pending")),
    );
    item.append(top);
    item.append(element("span", "tool-name", `${action.tool_args.tool} · ${labelize(action.authoritative_risk)} risk · ${action.approval_required ? "approval required" : "automatic"}`));
    item.append(element("p", "action-rationale", action.rationale));
    if (result?.error_code) item.append(element("p", "action-rationale", `${result.error_code} · retryable ${result.retryable ? "yes" : "no"}`));
    if (result?.attempt > 0) item.append(element("p", "action-rationale", `${result.attempt} attempt${result.attempt === 1 ? "" : "s"}${result.deduplicated ? " · existing receipt recovered" : ""}`));
    if (result?.receipt) {
      const receipt = element("div", "action-receipt");
      receipt.append(element("span", "meta-label", "Verified receipt"));
      for (const [key, value] of Object.entries(result.receipt)) {
        const row = element("div", "receipt-row");
        row.append(
          element("span", "receipt-key", labelize(key)),
          element("span", "receipt-value", formatCompactValue(value)),
        );
        receipt.append(row);
      }
      item.append(receipt);
    }
    list.append(item);
  }
  if (!plan.actions.length) list.append(element("li", "muted-copy", "No write action proposed."));
  section.append(list);
  return section;
}

function renderApproval(run) {
  const request = run.state.pending_approval;
  const resolved = Boolean(run.state.approval_decision);
  const section = makeSection(
    resolved ? "Approval decision" : "Approval required",
    resolved ? "The recorded decision is immutable for this exact payload." : "Review the complete external writes. Any payload change invalidates this approval.",
    request.status,
  );
  section.classList.add("approval-card");
  const list = element("ol", "approval-list");
  for (const action of request.actions) {
    const item = element("li", "approval-item");
    item.append(element("span", "tool-name", `${action.tool} · ${action.risk} risk`));
    item.append(element("p", "approval-purpose", action.purpose));
    const payload = element("div", "approval-payload");
    for (const [key, value] of Object.entries(action.args)) {
      if (key === "tool") continue;
      const row = element("div", "payload-row");
      row.append(element("span", "meta-label", labelize(key)));
      const rendered = Array.isArray(value) ? value.join(", ") : String(value);
      row.append(element("span", "payload-value", rendered));
      payload.append(row);
    }
    item.append(payload);
    list.append(item);
  }
  section.append(list);
  section.append(element("p", "approval-hash", `Payload hash · ${request.payload_hash}`));

  if (!resolved && run.status === "awaiting_approval") {
    const buttons = element("div", "button-row");
    const approve = element("button", "action-button", "Approve exact actions");
    const reject = element("button", "action-button", "Reject");
    approve.type = reject.type = "button";
    approve.addEventListener("click", () => submitDecision("approve"));
    reject.addEventListener("click", () => submitDecision("reject"));
    buttons.append(approve, reject);
    section.append(buttons, element("p", "decision-note", "Approval covers only the displayed recipients, body, participants, and time."));
  } else if (run.state.approval_decision) {
    section.append(element("p", "decision-note", `Decision: ${labelize(run.state.approval_decision.decision)} · ${formatDate(run.state.approval_decision.decided_at)}`));
  }

  if (["executing_approved", "partial", "failed"].includes(run.status)) {
    const retryable = (run.state.action_results || []).some((result) => result.status === "failed" && result.retryable);
    const checkpointPending = run.status === "executing_approved";
    if (retryable || checkpointPending) {
      const retry = element("button", "action-button", checkpointPending ? "Resume from checkpoint" : "Retry failed action only");
      retry.type = "button";
      retry.addEventListener("click", retryRun);
      section.append(retry);
    }
  }
  return section;
}

async function submitDecision(decision) {
  const request = appState.run.state.pending_approval;
  appState.busy = true;
  setDecisionButtonsDisabled(true);
  try {
    const payload = await api(`/api/runs/${encodeURIComponent(appState.run.run_id)}/decision`, {
      method: "POST",
      body: JSON.stringify({
        approval_id: request.approval_id,
        payload_hash: request.payload_hash,
        decision,
      }),
    });
    appState.run = payload.run;
    if (decision === "approve" && appState.failureArmed) {
      appState.failureArmed = false;
      const failureButton = document.querySelector("#simulate-failure");
      failureButton.disabled = true;
      failureButton.textContent = "Failure scenario used";
    }
    showToast(decision === "approve" ? "Exact actions approved and verified." : "Actions rejected. No high-risk write ran.");
    renderWorkspace();
  } catch (error) {
    showToast(`${error.code || "ERROR"}: ${error.message}`);
    if (error.runId) {
      appState.run = (await api(`/api/runs/${encodeURIComponent(error.runId)}`)).run;
      renderWorkspace();
    } else {
      setDecisionButtonsDisabled(false);
    }
  } finally {
    appState.busy = false;
  }
}

function setDecisionButtonsDisabled(disabled) {
  for (const button of workspace.querySelectorAll(".approval-card button")) button.disabled = disabled;
}

async function retryRun() {
  try {
    const payload = await api(`/api/runs/${encodeURIComponent(appState.run.run_id)}/retry`, { method: "POST" });
    appState.run = payload.run;
    showToast("The run resumed safely without repeating completed writes.");
    renderWorkspace();
  } catch (error) {
    showToast(`${error.code || "ERROR"}: ${error.message}`);
  }
}

function renderTimeline(events) {
  const section = makeSection("Execution trace", "Redacted node metadata; message bodies are not written to trace storage.", `${events.length} events`);
  const list = element("ol", "event-list");
  for (const event of events) {
    const row = element("li", "event-row");
    const copy = element("div");
    copy.append(element("div", "event-node", `${event.sequence}. ${labelize(event.node)}`));
    const detailParts = [labelize(event.status)];
    if (event.details?.run_status) detailParts.push(`run ${labelize(event.details.run_status)}`);
    if (event.details?.context_count !== undefined) detailParts.push(`${event.details.context_count} sources`);
    copy.append(element("div", "event-details", detailParts.join(" · ")));
    row.append(copy, element("span", "event-time", `${event.duration_ms.toFixed(1)} ms`));
    list.append(row);
  }
  section.append(list);
  return section;
}

function renderSummary(summary) {
  const section = makeSection("Run summary", "Deterministic fake model usage and execution accounting.", "offline");
  const grid = element("div", "summary-grid");
  const values = [
    ["Duration", `${summary.total_duration_ms.toFixed(1)} ms`],
    ["Model calls", summary.model_calls],
    ["Input tokens", summary.input_tokens],
    ["Output tokens", summary.output_tokens],
    ["Retries", summary.retry_count],
    ["Estimated cost", `$${summary.estimated_cost_usd.toFixed(4)}`],
  ];
  for (const [label, value] of values) {
    const item = element("div", "summary-item");
    item.append(element("span", "meta-label", label), element("strong", "", value));
    grid.append(item);
  }
  section.append(grid);
  return section;
}

function renderMemoryForm() {
  const section = makeSection("Confirmed memory", "Nothing is remembered automatically. Save only an explicit preference you want reused.", "user controlled");
  const form = element("form", "memory-form");
  const input = element("input");
  input.name = "preference";
  input.maxLength = 500;
  input.placeholder = "Example: Prefer meetings after 10:00 local time.";
  input.setAttribute("aria-label", "Preference to remember");
  const button = element("button", "action-button", "Save confirmed preference");
  button.type = "submit";
  form.append(input, button);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const content = input.value.trim();
    if (!content) return;
    try {
      const payload = await api("/api/memories", { method: "POST", body: JSON.stringify({ content }) });
      const existing = appState.memories.findIndex((item) => item.memory_id === payload.memory.memory_id);
      if (existing >= 0) appState.memories[existing] = payload.memory;
      else appState.memories.push(payload.memory);
      input.value = "";
      showToast("Preference saved. Replaying the same request will not duplicate it.");
      renderWorkspace();
    } catch (error) {
      showToast(`${error.code || "ERROR"}: ${error.message}`);
    }
  });
  section.append(form);
  const list = element("ul", "memory-list");
  for (const memory of appState.memories) {
    const item = element("li", "memory-item");
    item.append(
      element("span", "memory-content", memory.content),
      element("span", "memory-source", `User confirmed · ${formatDate(memory.confirmed_at)}`),
    );
    list.append(item);
  }
  if (!appState.memories.length) list.append(element("li", "muted-copy", "No confirmed preferences."));
  section.append(list);
  return section;
}

function renderError(error) {
  appState.busy = false;
  renderWorkspace();
  const section = makeSection("Workflow error", "The request stopped without exposing an internal stack trace.", error.code || "failed");
  section.classList.add("error-card");
  section.append(element("p", "", error.message));
  workspace.append(section);
}

document.querySelector("#reset-demo").addEventListener("click", async () => {
  if (appState.busy) return;
  appState.busy = true;
  try {
    await api("/api/demo/reset", { method: "POST" });
    appState.memories = (await api("/api/memories")).memories;
    appState.run = null;
    appState.failureArmed = false;
    const failureButton = document.querySelector("#simulate-failure");
    failureButton.disabled = false;
    failureButton.textContent = "Fail next calendar write";
    showToast("Demo state reset. Fixture emails and confirmed defaults restored.");
  } catch (error) {
    showToast(`${error.code || "ERROR"}: ${error.message}`);
  } finally {
    appState.busy = false;
    renderWorkspace();
  }
});

document.querySelector("#simulate-failure").addEventListener("click", async (event) => {
  if (appState.busy || appState.failureArmed) return;
  const button = event.currentTarget;
  button.disabled = true;
  try {
    await api("/api/demo/fail-next-calendar", { method: "POST" });
    appState.failureArmed = true;
    button.textContent = "Calendar failure armed";
    showToast("Demo armed: the next calendar write will pause as a retryable failure.");
  } catch (error) {
    button.disabled = false;
    showToast(`${error.code || "ERROR"}: ${error.message}`);
  }
});

loadInbox().catch((error) => renderError(error));
