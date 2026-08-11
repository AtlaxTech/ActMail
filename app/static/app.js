"use strict";

const appState = {
  emails: [],
  selectedEmail: null,
  run: null,
  memories: [],
  busy: false,
  failureArmed: false,
  presenterMode: false,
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

function revealOutcome() {
  const outcome = workspace.querySelector(".outcome-panel");
  if (!outcome) return;
  window.requestAnimationFrame(() => outcome.scrollIntoView({ block: "start" }));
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

function countResults(run, predicate) {
  return (run?.state?.action_results || []).filter(predicate).length;
}

function demoStage(run) {
  if (!run) return "input";
  if (run.status === "awaiting_approval") return "approval";
  if (run.status === "succeeded" && run.summary?.retry_count > 0) return "recovered";
  if (run.status === "succeeded") return "verified";
  if (run.status === "partial") return "recovery";
  if (run.status === "rejected") return "rejected";
  if (run.status === "executing_approved") return "resume";
  if (run.status === "failed") return "failed";
  return "planning";
}

function renderProductIntro() {
  const section = element("section", "product-intro");
  const copy = element("div", "product-intro-copy");
  copy.append(
    element("p", "eyebrow", "The product in one sentence"),
    element("h2", "", "Email copilots suggest. ActMail turns the suggestion into controlled work."),
    element("p", "product-description", "It converts unstructured email into a checked action plan, runs only safe preparation, pauses external writes for exact approval, and verifies every result."),
  );
  section.append(copy);

  const boundary = element("div", "control-boundary", "");
  const roles = [
    ["AI", "proposes"],
    ["Code", "validates & gates"],
    ["You", "authorize"],
    ["Receipts", "prove effects"],
  ];
  for (const [owner, responsibility] of roles) {
    const item = element("div", "boundary-item");
    item.append(element("strong", "", owner), element("span", "", responsibility));
    boundary.append(item);
  }
  section.append(boundary);
  return section;
}

function renderWorkflowRail(run) {
  const rail = element("ol", "workflow-rail");
  rail.setAttribute("aria-label", "ActMail control flow");
  const stage = demoStage(run);
  const terminal = ["verified", "recovered", "recovery", "rejected", "failed"].includes(stage);
  const approvalFinished = Boolean(run?.state?.approval_decision);
  const definitions = [
    ["Understand", Boolean(run?.state?.analysis), stage === "input" || stage === "planning"],
    ["Ground", Boolean(run?.state?.plan), stage === "planning"],
    ["Prepare", Boolean(run?.state?.plan), stage === "planning"],
    ["Authorize", approvalFinished, stage === "approval"],
    ["Verify", stage === "verified" || stage === "recovered", stage === "resume" || stage === "recovery" || stage === "failed"],
  ];
  definitions.forEach(([label, done, current], index) => {
    const item = element("li", "workflow-step");
    if (done) item.dataset.state = "done";
    else if (current) item.dataset.state = "current";
    else if (terminal) item.dataset.state = "stopped";
    else item.dataset.state = "pending";
    if (current) item.setAttribute("aria-current", "step");
    item.append(element("span", "step-number", String(index + 1)), element("span", "step-label", label));
    rail.append(item);
  });
  return rail;
}

function renderPresenterCue(run) {
  const stage = demoStage(run);
  const cues = {
    input: {
      position: "1 / 4",
      script: "Most AI email tools stop at a summary or draft. ActMail goes further: it prepares real work, while deterministic code—not the model—controls what may execute.",
      next: "Click “Build controlled action plan”.",
    },
    planning: {
      position: "1 / 4",
      script: "One trigger now runs understanding, retrieval, evidence checks, risk policy, and safe preparation as one durable workflow.",
      next: "Wait for the exact approval boundary.",
    },
    approval: {
      position: "2 / 4",
      script: "Two reversible steps already finished. The email send and calendar write are blocked. Approval is bound to these exact recipients, body, participants, and time—not to a vague yes.",
      next: "Inspect the payload, then click “Approve exact actions”.",
    },
    verified: {
      position: "3 / 4",
      script: "This is completed work, not a chat answer. Every action has a verified receipt, and the approval record proves which exact external writes were authorized.",
      next: "Reset, then click “Arm recovery scenario” to show the reliability story.",
    },
    recovered: {
      position: "4 / 4",
      script: "Recovery finished without replaying completed work. The first three actions stayed at one attempt; only the calendar action advanced to three attempts and produced its missing receipt.",
      next: "Point to the attempt counts and receipt IDs in the controlled action ledger.",
    },
    recovery: {
      position: "4 / 4",
      script: "Mail succeeded but calendar failed. ActMail preserves completed work and exposes a targeted retry, so recovery does not resend the email or replay the whole plan.",
      next: "Click “Retry failed action only”, then compare attempt counts and receipts.",
    },
    resume: {
      position: "4 / 4",
      script: "The workflow stopped after a durable checkpoint. It can resume the same run without inventing a new plan or repeating completed effects.",
      next: "Click “Resume from checkpoint”.",
    },
    rejected: {
      position: "3 / 4",
      script: "The useful preparation remains visible, but rejected external writes stay at zero. This is the difference between assistance and uncontrolled autonomy.",
      next: "Reset to replay the approval or recovery branch.",
    },
    failed: {
      position: "4 / 4",
      script: "The failure is explicit and bounded. The system exposes what failed and whether a safe retry exists instead of pretending the workflow completed.",
      next: "Inspect the failed action and recovery control.",
    },
  };
  const cue = cues[stage];
  const aside = element("aside", "presenter-cue");
  const top = element("div", "presenter-cue-top");
  top.append(element("span", "meta-label", `Presenter cue · ${cue.position}`), element("span", "status-label", labelize(stage)));
  aside.append(top, element("p", "presenter-script", `“${cue.script}”`));
  const next = element("p", "presenter-next");
  next.append(element("strong", "", "Next: "), document.createTextNode(cue.next));
  aside.append(next);

  const full = element("details", "presenter-full-story");
  full.append(element("summary", "", "Show the complete 90-second story"));
  const list = element("ol", "presenter-story-list");
  const story = [
    "Problem: language models can suggest actions, but real side effects need deterministic control.",
    "Plan: ActMail grounds the request in confirmed preferences and project knowledge, then validates a typed action plan.",
    "Permission: safe preparation runs automatically; external writes pause with their final parameters visible.",
    "Execution: an exact approval resumes the durable graph and every tool effect must return a verified receipt.",
    "Reliability: retry and crash recovery reuse idempotency records, so partial success is preserved without duplicate work.",
  ];
  for (const line of story) list.append(element("li", "", line));
  full.append(list);
  aside.append(full);
  return aside;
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

  workspace.append(renderProductIntro(), renderWorkflowRail(appState.run));
  if (appState.presenterMode && !appState.run) workspace.append(renderPresenterCue(null));

  const header = element("header", "email-header");
  const titleRow = element("div", "email-title-row");
  const titleCopy = element("div");
  titleCopy.append(element("p", "eyebrow", "Demo input · unstructured request"));
  titleCopy.append(element("h3", "email-title", email.subject));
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

  if (!appState.run) {
    const command = element("section", "run-command");
    const commandCopy = element("div", "run-command-copy");
    commandCopy.append(element("h3", "", "Turn this email into controlled work"));
    commandCopy.append(element("p", "", "One trigger builds a grounded plan and executes only reversible preparation. Anything that communicates or changes an external system stops for you."));
    const contract = element("dl", "execution-contract");
    const automatic = element("div", "contract-row");
    automatic.append(element("dt", "", "Runs automatically"), element("dd", "", "Save reply draft · check availability"));
    const gated = element("div", "contract-row");
    gated.append(element("dt", "", "Stops for approval"), element("dd", "", "Send email · create calendar event"));
    contract.append(automatic, gated);
    commandCopy.append(contract);
    const runButton = element("button", "action-button primary-command", "Build controlled action plan");
    runButton.type = "button";
    runButton.disabled = appState.busy;
    runButton.addEventListener("click", startRun);
    command.append(commandCopy, runButton);
    workspace.append(command);
  }

  if (appState.busy && !appState.run) {
    const loading = makeSection("Building the control packet", "Understanding the email, retrieving allowed evidence, validating the plan, assigning authoritative risk, and running safe preparation.", "running");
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
  revealOutcome();
}

function renderRun(run) {
  const flow = element("div", "workflow-state");
  flow.append(renderOutcome(run));
  if (appState.presenterMode) flow.append(renderPresenterCue(run));

  const unresolvedApproval = run.state.pending_approval && !run.state.approval_decision;
  if (unresolvedApproval) flow.append(renderApproval(run));
  if (run.state.plan) flow.append(renderPlan(run.state.plan, run.state.action_results || []));
  if (run.state.pending_approval && !unresolvedApproval) flow.append(renderApproval(run));

  const proof = element("details", "proof-disclosure");
  proof.append(element("summary", "", "Inspect AI reasoning, source evidence, and durable execution trace"));
  const proofBody = element("div", "proof-body");
  if (run.state.analysis) proofBody.append(renderAnalysis(run.state.analysis, run.status));
  proofBody.append(renderContext(run.state.context_hits || []));
  proofBody.append(renderTimeline(run.events || []));
  proofBody.append(renderSummary(run.summary));
  proof.append(proofBody);
  flow.append(proof);

  if (["succeeded", "partial", "rejected", "failed"].includes(run.status)) {
    flow.append(renderMemoryForm());
  }
  return flow;
}

function renderOutcome(run) {
  const stage = demoStage(run);
  const total = run.state.plan?.actions?.length || 0;
  const succeeded = countResults(run, (result) => result.status === "succeeded");
  const receipts = countResults(run, (result) => Boolean(result.receipt));
  const safeSucceeded = countResults(run, (result) => (
    result.status === "succeeded"
    && run.state.plan?.actions?.find((action) => action.ordinal === result.ordinal)?.approval_required === false
  ));
  const highSucceeded = countResults(run, (result) => (
    result.status === "succeeded"
    && run.state.plan?.actions?.find((action) => action.ordinal === result.ordinal)?.approval_required === true
  ));
  const rejected = countResults(run, (result) => result.status === "rejected");
  const retryable = countResults(run, (result) => result.status === "failed" && result.retryable);
  const singleAttempt = countResults(run, (result) => result.status === "succeeded" && result.attempt === 1);
  const retriedActions = countResults(run, (result) => result.status === "succeeded" && result.attempt > 1);
  const waiting = run.state.pending_approval?.actions?.length || 0;

  const content = {
    approval: {
      eyebrow: "Control boundary reached",
      title: "Prepared and validated—without crossing the line.",
      description: `${safeSucceeded} safe preparation steps are complete. ${waiting} external writes are blocked until you approve their exact final parameters.`,
      metrics: [[safeSucceeded, "safe actions complete"], [waiting, "writes awaiting you"], [highSucceeded, "writes executed early"]],
    },
    verified: {
      eyebrow: "Completed work",
      title: "The email became verified action, not another chat answer.",
      description: "The durable workflow resumed from approval, executed each authorized effect, and stored receipts that the UI can independently display.",
      metrics: [[`${succeeded}/${total}`, "actions verified"], [highSucceeded, "authorized writes"], [receipts, "effect receipts"]],
    },
    recovered: {
      eyebrow: "Recovery verified",
      title: "Failed work recovered without replaying completed effects.",
      description: "The existing run and its receipts were reused. Only the missing calendar effect retried; the already-sent email stayed on its original single attempt.",
      metrics: [[singleAttempt, "actions stayed at 1 attempt"], [retriedActions, "action retried"], [`${receipts}/${total}`, "receipts verified"]],
    },
    recovery: {
      eyebrow: "Safe recovery",
      title: "Partial success is preserved; only failed work will retry.",
      description: "Completed effects remain completed. The recovery control targets the retryable action and keeps earlier mail or calendar writes from being replayed.",
      metrics: [[succeeded, "actions preserved"], [retryable, "retryable failure"], [run.summary.retry_count, "automatic retries recorded"]],
    },
    rejected: {
      eyebrow: "Human control retained",
      title: "Useful preparation stayed; rejected writes did not run.",
      description: "ActMail can do the reading, grounding, drafting, and planning without silently taking external action after the user says no.",
      metrics: [[safeSucceeded, "safe actions preserved"], [rejected, "writes rejected"], [highSucceeded, "rejected writes executed"]],
    },
    resume: {
      eyebrow: "Durable checkpoint",
      title: "The workflow can continue from its last safe boundary.",
      description: "The same run remains active because creating a second run could duplicate an effect whose response was lost during a crash.",
      metrics: [[succeeded, "actions preserved"], [1, "active run retained"], [receipts, "receipts recovered"]],
    },
    failed: {
      eyebrow: "Bounded failure",
      title: "The system stopped explicitly instead of claiming success.",
      description: "The action ledger identifies the failed step, retry policy, and preserved results so recovery can be reasoned about from evidence.",
      metrics: [[succeeded, "actions preserved"], [retryable, "retryable failures"], [receipts, "receipts retained"]],
    },
    planning: {
      eyebrow: "Workflow active",
      title: "ActMail is building a governed action packet.",
      description: "Model output is being converted into validated domain objects before any tool policy is applied.",
      metrics: [[0, "unapproved writes"], [0, "hidden actions"], [1, "durable run"]],
    },
  }[stage];

  const section = element("section", "outcome-panel");
  section.dataset.stage = stage;
  section.append(element("p", "eyebrow", content.eyebrow), element("h3", "outcome-title", content.title), element("p", "outcome-description", content.description));
  const metrics = element("dl", "outcome-metrics");
  for (const [value, label] of content.metrics) {
    const item = element("div", "outcome-metric");
    item.append(element("dd", "", value), element("dt", "", label));
    metrics.append(item);
  }
  section.append(metrics);
  const checkpointPending = stage === "resume";
  const failedActionRetry = ["recovery", "failed"].includes(stage) && retryable > 0;
  if (checkpointPending || failedActionRetry) {
    const retry = element("button", "action-button outcome-action", checkpointPending ? "Resume from checkpoint" : "Retry failed action only");
    retry.type = "button";
    retry.addEventListener("click", retryRun);
    section.append(retry);
  }
  return section;
}

function renderAnalysis(analysis, status) {
  const section = makeSection("Structured understanding", "The model response is useful only after it passes the typed domain schema.", status);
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
  const section = makeSection("Grounding evidence", "The plan may cite only source IDs from this retrieved allowlist.", `${hits.length} sources`);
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
  const section = makeSection("Controlled action ledger", "AI proposed the steps; deterministic policy assigned the real risk and execution rule.", `${plan.actions.length} actions`);
  section.append(element("p", "plan-goal", plan.goal));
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
    resolved ? "Exact authorization record" : "Control boundary: your approval required",
    resolved ? "The immutable decision below is bound to this exact payload." : "Review the complete external writes. Any recipient, body, participant, or time change invalidates this approval.",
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
      failureButton.textContent = "Recovery scenario used";
    }
    showToast(decision === "approve" ? "Exact actions approved and verified." : "Actions rejected. No high-risk write ran.");
    renderWorkspace();
    revealOutcome();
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
    revealOutcome();
  } catch (error) {
    showToast(`${error.code || "ERROR"}: ${error.message}`);
  }
}

function renderTimeline(events) {
  const section = makeSection("Durable execution trace", "Ordered, redacted node evidence shows where the workflow paused, resumed, and verified.", `${events.length} events`);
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
  const section = makeSection("Runtime & model accounting", "Deterministic fake-model usage, latency, retries, and estimated cost.", "offline");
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
    failureButton.textContent = "Arm recovery scenario";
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
    button.textContent = "Recovery scenario armed";
    showToast("Recovery scenario armed: mail can succeed while calendar pauses after its automatic retries.");
  } catch (error) {
    button.disabled = false;
    showToast(`${error.code || "ERROR"}: ${error.message}`);
  }
});

document.querySelector("#presenter-toggle").addEventListener("click", (event) => {
  appState.presenterMode = !appState.presenterMode;
  const button = event.currentTarget;
  button.setAttribute("aria-pressed", String(appState.presenterMode));
  button.textContent = appState.presenterMode ? "Hide presenter mode" : "Show presenter mode";
  renderWorkspace();
});

loadInbox().catch((error) => renderError(error));
