"use strict";

const state = {
  mailbox: null,
  selectedMessageId: null,
  activeTab: "important",
  activeAccountId: "all",
  activeView: "inbox",
  briefView: "overview",
  briefPeriod: "week",
  taskFilter: "all",
  selectedTaskId: null,
  draggedTaskId: null,
  draggedTaskStatus: null,
  nativeTaskDrag: false,
  ignoreTaskClick: null,
  calendarView: "month",
  calendarCursor: new Date(),
  selectedCalendarItemId: null,
  busy: false,
  compose: {
    mode: "compose",
    emailId: null,
    draftId: null,
    attachments: [],
    ai: null,
  },
  assistantPlan: null,
};

const qs = (selector, root = document) => root.querySelector(selector);
const qsa = (selector, root = document) => [...root.querySelectorAll(selector)];

function el(tag, className = "", text = null) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== null) node.textContent = text;
  return node;
}

function icon(name) {
  const node = el("i", `ph ph-${name}`);
  node.setAttribute("aria-hidden", "true");
  return node;
}

function labelize(value) {
  return String(value || "").replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function formatTime(value) {
  if (!value) return "";
  return new Intl.DateTimeFormat(undefined, { hour: "2-digit", minute: "2-digit" }).format(new Date(value));
}

function formatShortDate(value) {
  if (!value) return "No due date";
  return new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" }).format(new Date(value));
}

function parseAddresses(value) {
  return value.split(/[,;]/).map((item) => item.trim()).filter(Boolean);
}

function showToast(message, kind = "default") {
  const toast = qs("#toast");
  toast.textContent = message;
  toast.dataset.kind = kind;
  toast.hidden = false;
  window.clearTimeout(showToast.timer);
  showToast.timer = window.setTimeout(() => { toast.hidden = true; }, 4200);
}

function setBusy(value, message = "") {
  state.busy = value;
  document.body.dataset.busy = String(value);
  document.body.dataset.busyMessage = message;
  qsa("button").forEach((button) => {
    if (button.dataset.keepEnabled === "true") return;
    if (value) {
      button.dataset.disabledBeforeBusy = String(button.disabled);
      button.disabled = true;
      return;
    }
    if (button.dataset.disabledBeforeBusy !== undefined) {
      button.disabled = button.dataset.disabledBeforeBusy === "true";
      delete button.dataset.disabledBeforeBusy;
    }
  });
  if (!value && state.mailbox) renderManagers();
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  if (response.status === 204) return {};
  const payload = await response.json();
  if (!response.ok) {
    const error = new Error(payload.error?.message || "Request failed");
    error.code = payload.error?.code || "REQUEST_FAILED";
    error.retryable = payload.error?.retryable;
    throw error;
  }
  return payload;
}

function getMessage(messageId = state.selectedMessageId) {
  return state.mailbox?.messages.find((item) => item.id === messageId) || null;
}

function hasLabel(message, labelId) {
  return message.labels.some((label) => label.label_id === labelId);
}

async function loadMailbox({ prepare = false } = {}) {
  if (prepare) await api("/api/work-brief/prepare", { method: "POST" });
  const { mailbox } = await api("/api/mailbox");
  state.mailbox = mailbox;
  if (state.selectedMessageId && !getMessage()) state.selectedMessageId = null;
  if (state.selectedTaskId && !mailbox.tasks.some((task) => task.task_id === state.selectedTaskId)) state.selectedTaskId = null;
  renderAll();
}

function renderAll() {
  if (!state.mailbox) return;
  const app = qs(".mail-app");
  const readerOpen = state.activeView === "inbox" && Boolean(state.selectedMessageId);
  app.classList.toggle("has-reader", readerOpen);
  app.classList.toggle("is-workspace", state.activeView !== "inbox");
  qs(".message-column").classList.toggle("reader-open", readerOpen);
  qs("#floating-agent").hidden = !readerOpen;
  if (!readerOpen) qs("#message-ai-panel").hidden = true;
  renderSidebar();
  renderMessageList();
  renderReader();
  renderProvider();
  renderManagers();
}

function renderSidebar() {
  const { tasks, work_brief: brief } = state.mailbox;
  const account = state.mailbox.account;
  const selectedAccountMessages = state.activeAccountId === "all"
    ? state.mailbox.messages
    : state.mailbox.messages.filter((message) => message.account_id === state.activeAccountId);
  qs("#inbox-count").textContent = selectedAccountMessages.filter(isInboxVisible).length;
  qs("#task-count").textContent = tasks.filter((task) => task.status !== "done").length;
  qs("#attention-count").textContent = brief.metrics.attention_count ?? 0;
  const initials = account.name.split(/\s+/).map((word) => word[0]).join("").slice(0, 2).toUpperCase();
  qs("#profile-avatar").textContent = initials;
  qs("#profile-name").textContent = account.name;
  qsa(".nav-item[data-view]").forEach((item) => {
    item.classList.toggle("is-active", item.dataset.view === state.activeView);
  });

  const accountList = qs("#account-list");
  accountList.replaceChildren();
  const unified = el("button", "account-item");
  unified.type = "button";
  unified.dataset.accountId = "all";
  unified.classList.toggle("is-selected", state.activeAccountId === "all");
  const unifiedCopy = el("span", "account-copy");
  unifiedCopy.append(el("strong", "", "All Inboxes"), el("small", "", account.email));
  const unifiedCount = state.mailbox.messages.filter(isInboxVisible).length;
  unified.append(el("span", "account-avatar", "AT"), unifiedCopy, el("b", "", String(unifiedCount)));
  unified.addEventListener("click", () => selectAccount("all"));
  accountList.append(unified);
  for (const mailboxAccount of state.mailbox.accounts) {
    const button = el("button", "account-item");
    button.type = "button";
    button.dataset.accountId = mailboxAccount.account_id;
    button.classList.toggle("is-selected", state.activeAccountId === mailboxAccount.account_id);
    const avatar = el("span", "account-avatar provider-avatar");
    avatar.dataset.provider = mailboxAccount.provider.toLowerCase().replaceAll(" ", "-");
    avatar.append(icon("envelope-simple"));
    const copy = el("span", "account-copy");
    copy.append(el("strong", "", mailboxAccount.provider), el("small", "", mailboxAccount.email));
    const visibleCount = state.mailbox.messages.filter(
      (message) => message.account_id === mailboxAccount.account_id && isInboxVisible(message),
    ).length;
    button.append(avatar, copy, el("b", "", String(visibleCount)));
    button.addEventListener("click", () => selectAccount(mailboxAccount.account_id));
    accountList.append(button);
  }

  const labels = qs("#sidebar-labels");
  labels.replaceChildren();
  for (const label of state.mailbox.smart_labels) {
    const count = selectedAccountMessages.filter(
      (message) => isInboxVisible(message) && hasLabel(message, label.label_id),
    ).length;
    const button = el("button", "label-nav");
    button.type = "button";
    button.dataset.labelId = label.label_id;
    const dot = el("span", "label-dot");
    dot.style.setProperty("--label-color", label.color);
    button.append(dot, el("span", "", label.name), el("b", "", String(count)));
    button.addEventListener("click", () => {
      state.activeView = "inbox";
      state.activeTab = label.label_id;
      qsa("#mail-tabs button").forEach((tab) => tab.classList.remove("is-active"));
      renderAll();
    });
    labels.append(button);
  }
}

function isInboxVisible(message) {
  if (message.state.archived) return false;
  if (!message.state.snoozed_until) return true;
  return new Date(message.state.snoozed_until).getTime() <= Date.now();
}

function selectAccount(accountId) {
  state.activeAccountId = accountId;
  state.activeView = "inbox";
  state.activeTab = "all";
  state.selectedMessageId = null;
  qsa("#mail-tabs button").forEach((item) => item.classList.toggle("is-active", item.dataset.tab === "all"));
  renderAll();
  const account = accountId === "all" ? null : state.mailbox.accounts.find((item) => item.account_id === accountId);
  showToast(account ? `${account.provider} inbox selected.` : "All connected inboxes selected.");
}

function filteredMessages() {
  if (!state.mailbox) return [];
  return state.mailbox.messages.filter((message) => {
    if (state.activeAccountId !== "all" && message.account_id !== state.activeAccountId) return false;
    if (!isInboxVisible(message)) return false;
    if (state.activeTab === "all") return true;
    return hasLabel(message, state.activeTab);
  });
}

function renderMessageList() {
  const list = qs("#message-list");
  list.replaceChildren();
  const messages = filteredMessages();
  qs("#list-caption").textContent = `${messages.length} ${state.activeTab === "all" ? "messages" : labelize(state.activeTab)}`;
  if (!messages.length) {
    const empty = el("section", "list-empty");
    empty.append(icon("tray"), el("strong", "", "Nothing is waiting here"), el("p", "", "ActMail keeps quiet categories out of your way."));
    list.append(empty);
    return;
  }
  for (const message of messages) {
    const row = el("button", "message-row");
    row.type = "button";
    row.dataset.messageId = message.id;
    row.classList.toggle("is-selected", message.id === state.selectedMessageId);
    row.classList.toggle("is-unread", message.state.unread);
    const avatar = el("span", "sender-avatar", message.sender_name.split(" ").map((word) => word[0]).join("").slice(0, 2));
    avatar.dataset.sender = message.sender.split("@")[1] || message.sender;
    const sender = el("span", "message-sender");
    sender.append(el("strong", "", message.sender_name), el("small", "", message.sender));
    const topic = el("span", "message-topic");
    topic.append(el("strong", "", message.subject), el("small", "", message.summary || message.preview));
    const meta = el("span", "message-meta");
    for (const label of message.labels.slice(0, 2)) {
      const chip = el("span", "mini-label", label.name);
      chip.style.setProperty("--label-color", label.color);
      meta.append(chip);
    }
    if (message.state.starred) meta.append(icon("star"));
    const time = el("time", "message-time", formatTime(message.received_at));
    row.append(avatar, sender, topic, meta, time);
    row.addEventListener("click", async () => {
      state.selectedMessageId = message.id;
      state.activeView = "inbox";
      if (message.state.unread) {
        try {
          await api(`/api/mailbox/messages/${message.id}`, {
            method: "PATCH",
            body: JSON.stringify({ unread: false }),
          });
          message.state.unread = false;
        } catch (error) {
          showToast(error.message, "error");
        }
      }
      renderAll();
    });
    list.append(row);
  }
}

function renderReader() {
  const reader = qs("#reader-content");
  reader.replaceChildren();
  qs(".reader-toolbar").hidden = state.activeView !== "inbox" || !state.selectedMessageId;
  if (state.activeView === "brief") {
    reader.append(renderBrief());
    return;
  }
  if (state.activeView === "tasks") {
    reader.append(renderTasks());
    return;
  }
  if (state.activeView === "calendar") {
    reader.append(renderCalendar());
    return;
  }
  const message = getMessage();
  if (!message) return;
  reader.append(renderMessage(message));
  qs("#star-message").classList.toggle("is-active", message.state.starred);
}

function renderMessage(message) {
  const article = el("article", "message-reader");
  const header = el("header", "message-title-block");
  const titleRow = el("div", "reader-title-row");
  titleRow.append(el("h1", "", message.subject));
  const chips = el("div", "reader-labels");
  for (const label of message.labels) {
    const chip = el("span", "reader-label", label.name);
    chip.style.setProperty("--label-color", label.color);
    chips.append(chip);
  }
  titleRow.append(chips);
  const sender = el("div", "sender-card");
  const avatar = el("span", "reader-avatar", message.sender_name.split(" ").map((word) => word[0]).join("").slice(0, 2));
  const senderCopy = el("div", "sender-copy");
  senderCopy.append(el("strong", "", message.sender_name), el("span", "", `${message.sender} · to ${state.mailbox.account.name}`));
  sender.append(avatar, senderCopy, el("time", "", formatShortDate(message.received_at)));
  header.append(titleRow, sender);
  article.append(header);

  const summary = el("section", "ai-summary-card");
  const summaryHead = el("div", "card-kicker");
  summaryHead.append(icon("sparkle"), el("strong", "", "AI summary"), el("span", "", message.ai_source));
  summary.append(summaryHead, el("p", "summary-copy", message.summary));
  if (message.summary_points.length) {
    const points = el("ul", "summary-points");
    message.summary_points.forEach((point) => points.append(el("li", "", point)));
    summary.append(points);
  }
  article.append(summary);

  if (message.tasks.length) article.append(renderThreadTasks(message));
  const calendarEvent = state.mailbox.calendar.find((event) => event.message_id === message.id);
  if (calendarEvent) article.append(renderCalendarCard(calendarEvent));

  const body = el("section", "email-body");
  message.body.split(/\n\n|(?<=\.)\s+(?=[A-Z])/).filter(Boolean).forEach((paragraph) => body.append(el("p", "", paragraph)));
    if (message.attachments.length) {
    const attachments = el("div", "attachment-list");
    for (const attachment of message.attachments) {
      const item = el("button", "attachment-chip");
      item.type = "button";
      item.append(icon("paperclip"), el("span", "", attachment.name), el("small", "", attachment.size));
      item.addEventListener("click", () => showToast(`${attachment.name} is fixture metadata. Attachment contents are excluded from AI.`));
      attachments.append(item);
    }
    body.append(attachments);
  }
  article.append(body);

  if (message.packet.evidence.length || message.packet.run_map.length) article.append(renderAgentTrace(message));

  const footer = el("footer", "message-actions");
  for (const [mode, label, iconName] of [["reply", "Reply", "arrow-bend-up-left"], ["reply_all", "Reply all", "arrow-bend-up-left"], ["forward", "Forward", "arrow-bend-up-right"]]) {
    const button = el("button", "secondary-button");
    button.type = "button";
    button.append(icon(iconName), el("span", "", label));
    button.addEventListener("click", () => openCompose(mode, message));
    footer.append(button);
  }
  article.append(footer);
  return article;
}

function renderThreadTasks(message) {
  const section = el("section", "task-agent-card");
  const header = el("div", "task-agent-head");
  header.append(icon("check-square"), el("div", ""));
  qs("div", header).append(el("strong", "", "Task Agent"), el("span", "", "Live state linked to this conversation"));
  section.append(header);
  const list = el("div", "thread-task-list");
  for (const task of message.tasks) {
    const row = el("div", "thread-task");
    const checkbox = el("button", "task-check");
    checkbox.type = "button";
    checkbox.classList.toggle("is-done", task.status === "done");
    checkbox.append(icon(task.status === "done" ? "check" : "check-square"));
    checkbox.addEventListener("click", () => setTaskStatus(task.task_id, task.status === "done" ? "open" : "done"));
    const copy = el("div", "task-copy");
    copy.append(el("strong", "", task.title), el("span", "", formatShortDate(task.due_at)));
    const select = el("select", "task-status-select");
    for (const value of ["open", "in_progress", "waiting", "scheduled", "done"]) {
      const option = el("option", "", labelize(value));
      option.value = value;
      option.selected = value === task.status;
      select.append(option);
    }
    select.addEventListener("change", () => setTaskStatus(task.task_id, select.value));
    row.append(checkbox, copy, select);
    list.append(row);
  }
  section.append(list);
  return section;
}

function renderCalendarCard(event) {
  const card = el("section", "calendar-card");
  const iconShell = el("span", "calendar-icon");
  iconShell.append(icon("calendar-dots"));
  const copy = el("div", "calendar-copy");
  copy.append(el("span", "calendar-provider", "ActMail Calendar"), el("h2", "", event.title));
  const facts = el("dl", "calendar-facts");
  for (const [term, value] of [["When", `${formatShortDate(event.start)} – ${formatTime(event.end)}`], ["Participants", (event.participants || []).join(", ") || "Not set"], ["Status", labelize(event.status)]]) {
    const row = el("div", "");
    row.append(el("dt", "", term), el("dd", "", value));
    facts.append(row);
  }
  copy.append(facts);
  card.append(iconShell, copy);
  return card;
}

function renderAgentTrace(message) {
  const details = el("details", "agent-trace");
  const summary = el("summary", "");
  summary.append(icon("flow-arrow"), el("span", "", "RAG evidence & LangGraph run"), el("b", "", message.packet.category === "ready_for_approval" ? "Waiting" : "Trace"));
  details.append(summary);
  const content = el("div", "trace-content");
  const evidence = el("section", "trace-section");
  evidence.append(el("h3", "", "Evidence allowlist"));
  if (!message.packet.evidence.length) evidence.append(el("p", "muted-copy", "No external knowledge was required for this message."));
  message.packet.evidence.forEach((hit) => {
    const card = el("article", "evidence-row");
    card.append(el("strong", "", hit.title || hit.source_id), el("span", "", hit.evidence_snippet || hit.snippet || "Retrieved evidence"));
    evidence.append(card);
  });
  const run = el("section", "trace-section");
  run.append(el("h3", "", "Durable run state"));
  const stages = el("ol", "run-stages");
  message.packet.run_map.forEach((stage) => {
    const item = el("li", "");
    item.dataset.status = stage.status;
    item.append(el("span", "run-dot"), el("strong", "", stage.label), el("small", "", stage.duration_ms ? `${stage.duration_ms.toFixed(1)} ms` : stage.status));
    stages.append(item);
  });
  run.append(stages);
  content.append(evidence, run);
  details.append(content);
  return details;
}

function segmentedControl(items, current, onChange, className = "segmented-control") {
  const control = el("div", className);
  for (const [value, label] of items) {
    const button = el("button", value === current ? "is-active" : "", label);
    button.type = "button";
    button.addEventListener("click", () => onChange(value));
    control.append(button);
  }
  return control;
}

function workspaceHeader({ eyebrow, title, copy, controls = [] }) {
  const header = el("header", "workspace-header glass-surface");
  const text = el("div", "workspace-heading");
  text.append(el("p", "eyebrow", eyebrow), el("h1", "", title), el("p", "", copy));
  const actions = el("div", "workspace-header-actions");
  controls.forEach((control) => actions.append(control));
  header.append(text, actions);
  return header;
}

function renderBrief() {
  const wrapper = el("section", "workspace-view brief-view");
  const tabs = segmentedControl(
    [["overview", "Overview"], ["knowledge", "Knowledge"], ["health", "Health"], ["reports", "Reports"]],
    state.briefView,
    (value) => { state.briefView = value; renderReader(); },
    "segmented-control brief-tabs",
  );
  const refresh = el("button", "glass-button");
  refresh.type = "button";
  refresh.append(icon("arrows-clockwise"), el("span", "", "Refresh intelligence"));
  refresh.addEventListener("click", refreshMailboxAI);
  wrapper.append(workspaceHeader({
    eyebrow: "ActMail Knowledge Base",
    title: "Your mailbox, maintained like a living wiki.",
    copy: "ActMail treats mail as a knowledge base: linked knowledge with provenance, freshness, health checks, and periodic synthesis—not a pile of generated summaries.",
    controls: [tabs, refresh],
  }));
  const content = el("div", "brief-workspace-content");
  if (state.briefView === "overview") content.append(renderBriefOverview());
  if (state.briefView === "knowledge") content.append(renderKnowledgeIndex());
  if (state.briefView === "health") content.append(renderKnowledgeHealth());
  if (state.briefView === "reports") content.append(renderPeriodicReports());
  wrapper.append(content);
  return wrapper;
}

function renderBriefOverview() {
  const section = el("section", "brief-overview");
  const metrics = state.mailbox.work_brief.metrics;
  const metricGrid = el("div", "brief-metrics");
  for (const [value, label, note] of [
    [metrics.email_count || state.mailbox.messages.length, "Indexed mail", "Source documents with stable IDs"],
    [metrics.no_touch_count || 0, "Quietly resolved", "No manual touch required"],
    [metrics.attention_count || 0, "Needs judgment", "Exact decisions, not more inbox"],
    [metrics.safe_steps_completed || 0, "Verified steps", "Completed with receipts"],
  ]) {
    const card = el("article", "metric-card glass-surface");
    card.append(el("strong", "", String(value)), el("span", "", label), el("small", "", note));
    metricGrid.append(card);
  }
  section.append(metricGrid);
  const split = el("div", "brief-overview-grid");
  const missions = el("section", "knowledge-section glass-surface");
  missions.append(el("div", "section-title-row"));
  qs(".section-title-row", missions).append(el("div", ""), el("span", "section-count", `${state.mailbox.work_brief.missions.length} active`));
  qs(".section-title-row > div", missions).append(el("h2", "", "Decision threads"), el("p", "", "Mail compiled into durable outcomes"));
  const missionList = el("div", "mission-list");
  for (const mission of state.mailbox.work_brief.missions) {
    const card = el("button", "mission-row");
    card.type = "button";
    card.dataset.category = mission.category;
    const number = el("span", "mission-number", mission.number || "");
    const copy = el("span", "mission-row-copy");
    copy.append(el("strong", "", mission.title), el("small", "", mission.outcome || mission.objective));
    const meta = el("span", "mission-row-meta");
    meta.append(el("span", "mission-state", labelize(mission.category)), el("small", "", `${mission.email_count || mission.packet_ids?.length || 0} sources`));
    card.append(number, copy, meta, icon("arrow-right"));
    card.addEventListener("click", () => {
      state.selectedMessageId = mission.primary_email_id;
      state.activeView = "inbox";
      renderAll();
    });
    missionList.append(card);
  }
  missions.append(missionList);
  const digest = el("section", "knowledge-section daily-digest glass-surface");
  digest.append(el("span", "digest-date", "Wednesday · Aug 12"), el("h2", "", "What changed since yesterday"));
  const digestList = el("ul", "digest-list");
  [
    "Project Alpha moved from evidence gathering to scheduling.",
    "The Acme agreement remains blocked on one missing liability cap.",
    `${metrics.no_touch_count || 0} informational messages were compressed without creating work.`,
  ].forEach((item) => digestList.append(el("li", "", item)));
  digest.append(digestList, el("p", "digest-provenance", `Built from ${state.mailbox.messages.length} mail sources · 2 memories · indexed project knowledge`));
  split.append(missions, digest);
  section.append(split);

  const foundation = el("div", "brief-foundation-grid");
  const layers = el("section", "knowledge-section foundation-card glass-surface");
  const layerHead = el("div", "section-title-row");
  layerHead.append(el("div", ""), el("span", "section-count", "4 layers"));
  qs("div", layerHead).append(el("h2", "", "Knowledge architecture"), el("p", "", "Separate source, memory, and run state so every answer can be traced"));
  layers.append(layerHead);
  const layerList = el("div", "knowledge-layer-list");
  [
    ["files", "Source mail", `${state.mailbox.messages.length} immutable documents`, "Indexed"],
    ["database", "Project knowledge", `${state.mailbox.knowledge.indexed_threads} linked threads`, "Current"],
    ["robot", "Confirmed memory", "2 user-approved preferences", "Controlled"],
    ["flow-arrow", "Agent receipts", `${metrics.safe_steps_completed || 0} verified steps`, "Auditable"],
  ].forEach(([iconName, name, detail, status]) => {
    const row = el("article", "knowledge-layer-row");
    const mark = el("span", "knowledge-layer-icon"); mark.append(icon(iconName));
    const copy = el("div", ""); copy.append(el("strong", "", name), el("small", "", detail));
    row.append(mark, copy, el("span", "layer-status", status)); layerList.append(row);
  });
  layers.append(layerList);

  const maintenance = el("section", "knowledge-section foundation-card glass-surface");
  maintenance.append(el("h2", "", "Wiki maintenance loop"), el("p", "", "A durable cycle keeps the mailbox useful after the first summary."));
  const maintenanceList = el("ol", "maintenance-list");
  [
    ["Ingest", "Normalize new mail and preserve source identity", `${state.mailbox.messages.length}/${state.mailbox.messages.length}`],
    ["Link", "Connect people, projects, decisions, and tasks", `${Math.max(0, state.mailbox.messages.length - 2)}/${state.mailbox.messages.length}`],
    ["Distill", "Promote only stable, reusable knowledge", "2 memories"],
    ["Review", "Surface stale or unsupported claims for judgment", "2 queued"],
  ].forEach(([name, detail, result], index) => {
    const item = el("li", "maintenance-step");
    item.append(el("span", "maintenance-index", String(index + 1).padStart(2, "0")), el("div", ""), el("b", "", result));
    qs("div", item).append(el("strong", "", name), el("small", "", detail)); maintenanceList.append(item);
  });
  maintenance.append(maintenanceList);

  const readiness = el("section", "knowledge-section foundation-card retrieval-card glass-surface");
  readiness.append(el("p", "eyebrow", "Retrieval readiness"), el("h2", "", "Answers stay grounded"));
  const score = el("div", "retrieval-score"); score.append(el("strong", "", "92%"), el("span", "", "source coverage"));
  readiness.append(score, el("p", "", "ActMail retrieves an allowlisted evidence set before DeepSeek proposes an answer. Attachments remain outside model context."));
  const readinessActions = el("div", "readiness-actions");
  const healthButton = el("button", "secondary-button"); healthButton.type = "button"; healthButton.append(icon("heartbeat"), el("span", "", "Open health"));
  healthButton.addEventListener("click", () => { state.briefView = "health"; renderReader(); });
  const reportButton = el("button", "secondary-button"); reportButton.type = "button"; reportButton.append(icon("article"), el("span", "", "View reports"));
  reportButton.addEventListener("click", () => { state.briefView = "reports"; renderReader(); });
  readinessActions.append(healthButton, reportButton); readiness.append(readinessActions);

  foundation.append(layers, maintenance, readiness);
  section.append(foundation);
  return section;
}

function renderKnowledgeIndex() {
  const layout = el("section", "knowledge-index-layout");
  const library = el("section", "knowledge-section glass-surface");
  const title = el("div", "section-title-row");
  title.append(el("div", ""), el("span", "section-count", `${state.mailbox.knowledge.indexed_threads} threads`));
  qs("div", title).append(el("h2", "", "Knowledge collections"), el("p", "", "Every collection preserves source mail and retrieval evidence"));
  library.append(title);
  const collections = el("div", "collection-list");
  const collectionData = [
    ["files", "Mail documents", state.mailbox.knowledge.mail_items, "Immutable source text and thread history"],
    ["database", "Project knowledge", 4, "LanceDB-indexed policies, briefs, and decisions"],
    ["robot", "Confirmed memory", 2, "User-approved preferences, never silently inferred"],
  ];
  collectionData.forEach(([iconName, name, count, note]) => {
    const row = el("article", "collection-row");
    const mark = el("span", "collection-icon"); mark.append(icon(iconName));
    const copy = el("div", ""); copy.append(el("strong", "", name), el("small", "", note));
    row.append(mark, copy, el("b", "", String(count)));
    collections.append(row);
  });
  library.append(collections);
  const topics = el("section", "knowledge-section glass-surface");
  const topicTitle = el("div", "section-title-row");
  topicTitle.append(el("div", ""), el("span", "section-count", "Live taxonomy"));
  qs("div", topicTitle).append(el("h2", "", "Linked topics"), el("p", "", "Open a topic to inspect its supporting mail"));
  topics.append(topicTitle);
  const topicList = el("div", "topic-list");
  for (const label of state.mailbox.smart_labels) {
    const matches = state.mailbox.messages.filter((message) => hasLabel(message, label.label_id));
    const item = el("button", "topic-row"); item.type = "button";
    const dot = el("span", "label-dot"); dot.style.setProperty("--label-color", label.color);
    const copy = el("div", ""); copy.append(el("strong", "", label.name), el("small", "", label.prompt));
    item.append(dot, copy, el("b", "", `${matches.length} mail`), icon("arrow-right"));
    item.addEventListener("click", () => {
      state.activeTab = label.label_id; state.activeView = "inbox"; state.selectedMessageId = null; renderAll();
    });
    topicList.append(item);
  }
  topics.append(topicList);
  layout.append(library, topics);
  return layout;
}

function renderKnowledgeHealth() {
  const total = Math.max(1, state.mailbox.messages.length);
  const summarized = state.mailbox.messages.filter((message) => Boolean(message.summary)).length;
  const labeled = state.mailbox.messages.filter((message) => message.labels.length).length;
  const linked = state.mailbox.messages.filter((message) => message.tasks.length || message.packet.evidence.length).length;
  const checks = [
    ["Summary coverage", summarized, total, "Every document should explain itself before opening"],
    ["Taxonomy coverage", labeled, total, "Messages linked to at least one Smart Label"],
    ["Action linkage", linked, total, "Mail connected to a task or retrieved evidence"],
    ["Provider readiness", state.mailbox.provider.configured ? 1 : 0, 1, state.mailbox.provider.configured ? `Live on ${state.mailbox.provider.model}` : "DeepSeek BYOK is not connected"],
  ];
  const average = Math.round(checks.reduce((sum, [, value, max]) => sum + (value / max) * 100, 0) / checks.length);
  const layout = el("section", "health-layout");
  const score = el("article", "health-score-card glass-surface");
  score.append(el("span", "health-label", "Knowledge health"), el("strong", "", String(average)), el("small", "", "Overall index confidence"));
  const status = el("span", "health-status", average >= 80 ? "Healthy" : average >= 60 ? "Needs attention" : "Incomplete");
  score.append(status);
  const list = el("section", "health-checks glass-surface");
  list.append(el("h2", "", "Index checks"), el("p", "", "Health is derived from coverage and provenance—not a model confidence score."));
  for (const [name, value, max, note] of checks) {
    const percent = Math.round((value / max) * 100);
    const row = el("article", "health-check-row");
    const head = el("div", ""); head.append(el("strong", "", name), el("span", "", `${percent}%`));
    const meter = el("div", "health-meter"); const fill = el("span", ""); fill.style.width = `${percent}%`; meter.append(fill);
    row.append(head, meter, el("small", "", note)); list.append(row);
  }
  const gaps = el("section", "health-gaps glass-surface");
  gaps.append(el("h2", "", "Maintenance queue"));
  const gapItems = [
    ["heartbeat", `${total - linked} weakly-linked messages`, "Review sources without tasks or evidence"],
    ["flag", `${state.mailbox.tasks.filter((task) => !task.due_at && task.status !== "done").length} tasks without dates`, "Add a date so Calendar can maintain the commitment"],
    ["article", `${state.mailbox.messages.filter((message) => message.ai_source !== state.mailbox.provider.model).length} baseline summaries`, "Refresh with live BYOK when appropriate"],
  ];
  gapItems.forEach(([iconName, title, note]) => {
    const row = el("article", "gap-row"); const mark = el("span", ""); mark.append(icon(iconName));
    const copy = el("div", ""); copy.append(el("strong", "", title), el("small", "", note)); row.append(mark, copy); gaps.append(row);
  });
  layout.append(score, list, gaps);
  return layout;
}

function renderPeriodicReports() {
  const section = el("section", "reports-layout");
  const period = segmentedControl([["week", "This week"], ["month", "This month"]], state.briefPeriod, (value) => { state.briefPeriod = value; renderReader(); });
  const summary = el("article", "report-lead glass-surface");
  summary.append(el("div", "report-lead-head"));
  qs(".report-lead-head", summary).append(el("div", ""), period);
  qs(".report-lead-head > div", summary).append(el("p", "eyebrow", "Periodic synthesis"), el("h2", "", state.briefPeriod === "week" ? "Week of August 10" : "August 2026"));
  summary.append(el("p", "report-summary", state.briefPeriod === "week"
    ? "Project work dominated the week: Alpha is ready to schedule, while Acme is correctly blocked until legal evidence arrives. Most operational mail required no touch."
    : "The mailbox is shifting from reactive triage toward maintained project knowledge. Decisions are increasingly linked to evidence and persistent tasks."));
  const facts = el("div", "report-facts");
  const metrics = state.mailbox.work_brief.metrics;
  [[metrics.reclaimed_minutes || 210, "minutes reclaimed"], [metrics.attention_count || 0, "decisions surfaced"], [metrics.evidence_protected_count || 0, "unsafe actions blocked"]].forEach(([value, label]) => {
    const fact = el("div", ""); fact.append(el("strong", "", String(value)), el("span", "", label)); facts.append(fact);
  });
  summary.append(facts, el("small", "report-source", "Compiled from immutable mail sources, confirmed memory, and workflow receipts."));
  const timeline = el("section", "report-timeline glass-surface");
  timeline.append(el("h2", "", "Knowledge changes"));
  const changes = [
    ["Today", "Project Alpha became an actionable scheduling thread", "3 linked mail · 2 confirmed preferences"],
    ["Yesterday", "Acme review was protected by the evidence guard", "Liability cap remains unresolved"],
    ["Mon", "Release and policy updates were compressed", "No external action created"],
  ];
  changes.forEach(([date, title, note]) => {
    const row = el("article", "report-change"); row.append(el("time", "", date), el("div", ""));
    qs("div", row).append(el("strong", "", title), el("small", "", note)); timeline.append(row);
  });
  section.append(summary, timeline);
  return section;
}

function taskMatchesFilter(task) {
  const today = new Date();
  const due = task.due_at ? new Date(task.due_at) : null;
  if (state.taskFilter === "today") return due && due.toDateString() === today.toDateString();
  if (state.taskFilter === "scheduled") return Boolean(due);
  if (state.taskFilter === "flagged") return task.flagged;
  return true;
}

function clearTaskDragState() {
  qsa(".task-card.is-dragging").forEach((card) => card.classList.remove("is-dragging"));
  qsa(".task-column.is-drag-target").forEach((column) => column.classList.remove("is-drag-target"));
  state.draggedTaskId = null;
  state.draggedTaskStatus = null;
  state.nativeTaskDrag = false;
}

function renderTasks() {
  const wrapper = el("section", "workspace-view tasks-view");
  const filters = segmentedControl([["all", "All"], ["today", "Today"], ["scheduled", "Scheduled"], ["flagged", "Flagged"]], state.taskFilter, (value) => { state.taskFilter = value; renderReader(); });
  const addButton = el("button", "glass-button"); addButton.type = "button"; addButton.append(icon("plus"), el("span", "", "New task"));
  addButton.addEventListener("click", () => qs("#task-quick-title")?.focus());
  wrapper.append(workspaceHeader({
    eyebrow: "Task Agent · user edits always win",
    title: "Work that stays current with the conversation.",
    copy: "Drag cards between states, add reminders, set priority, keep notes, and jump back to the source message without losing the board.",
    controls: [filters, addButton],
  }));
  const quick = el("form", "task-quick-add glass-surface");
  const quickInput = el("input"); quickInput.id = "task-quick-title"; quickInput.placeholder = "Add a reminder…"; quickInput.required = true;
  const quickDate = el("input"); quickDate.type = "datetime-local"; quickDate.setAttribute("aria-label", "Due date");
  const quickFlag = el("label", "task-quick-flag"); const flagInput = el("input"); flagInput.type = "checkbox"; quickFlag.append(flagInput, icon("flag"), el("span", "", "Flag"));
  const submit = el("button", "primary-button", "Add task"); submit.type = "submit";
  quick.append(icon("plus-circle"), quickInput, quickDate, quickFlag, submit);
  quick.addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      await api("/api/mailbox/tasks", { method: "POST", body: JSON.stringify({ title: quickInput.value.trim(), due_at: quickDate.value ? new Date(quickDate.value).toISOString() : null, flagged: flagInput.checked, list_name: "Inbox" }) });
      await loadMailbox(); showToast("Reminder added to the board.", "success");
    } catch (error) { showToast(error.message, "error"); }
  });
  wrapper.append(quick);

  const boardShell = el("div", "task-board-shell");
  const board = el("div", "task-board");
  const groups = [["open", "Inbox"], ["in_progress", "In progress"], ["waiting", "Waiting"], ["scheduled", "Scheduled"], ["done", "Done"]];
  for (const [status, title] of groups) {
    const column = el("section", "task-column"); column.dataset.status = status;
    const tasks = state.mailbox.tasks.filter((task) => task.status === status && taskMatchesFilter(task));
    const head = el("header", "task-column-head");
    const label = el("div", ""); label.append(el("span", "status-dot"), el("h2", "", title)); head.append(label, el("span", "", String(tasks.length))); column.append(head);
    column.addEventListener("dragover", (event) => { event.preventDefault(); column.classList.add("is-drag-target"); });
    column.addEventListener("dragleave", () => column.classList.remove("is-drag-target"));
    column.addEventListener("drop", async (event) => {
      event.preventDefault(); column.classList.remove("is-drag-target");
      const taskId = event.dataTransfer?.getData("text/plain") || state.draggedTaskId;
      const moved = taskId && state.mailbox.tasks.find((task) => task.task_id === taskId)?.status !== status;
      clearTaskDragState();
      if (moved) {
        state.ignoreTaskClick = taskId;
        await setTaskStatus(taskId, status);
      }
    });
    column.addEventListener("pointerenter", () => {
      if (state.draggedTaskId && !state.nativeTaskDrag && state.draggedTaskStatus !== status) column.classList.add("is-drag-target");
    });
    column.addEventListener("pointerleave", () => {
      if (!state.nativeTaskDrag) column.classList.remove("is-drag-target");
    });
    column.addEventListener("pointerup", async () => {
      if (!state.draggedTaskId || state.nativeTaskDrag) return;
      const taskId = state.draggedTaskId;
      const moved = state.draggedTaskStatus !== status;
      if (moved) state.ignoreTaskClick = taskId;
      clearTaskDragState();
      if (moved) await setTaskStatus(taskId, status);
    });
    if (!tasks.length) column.append(el("p", "empty-column", "Drop a reminder here"));
    for (const task of tasks) column.append(renderTaskCard(task));
    board.append(column);
  }
  boardShell.append(board);
  if (state.selectedTaskId) {
    const task = state.mailbox.tasks.find((item) => item.task_id === state.selectedTaskId);
    if (task) boardShell.append(renderTaskInspector(task));
  }
  wrapper.append(boardShell);
  return wrapper;
}

function renderTaskCard(task) {
  const message = getMessage(task.message_id);
  const card = el("article", "task-card"); card.draggable = false; card.dataset.priority = task.priority;
  card.addEventListener("pointerdown", (event) => {
    if (event.button !== 0) return;
    const start = { x: event.clientX, y: event.clientY };
    let moved = false;
    state.draggedTaskId = task.task_id;
    state.draggedTaskStatus = task.status;
    state.nativeTaskDrag = false;
    card.classList.add("is-dragging");

    const updateTarget = (pointerEvent) => {
      if (Math.hypot(pointerEvent.clientX - start.x, pointerEvent.clientY - start.y) < 6) return;
      moved = true;
      qsa(".task-column.is-drag-target").forEach((column) => column.classList.remove("is-drag-target"));
      const target = document.elementFromPoint(pointerEvent.clientX, pointerEvent.clientY)?.closest(".task-column");
      if (target && target.dataset.status !== task.status) target.classList.add("is-drag-target");
    };

    const finishDrag = async (pointerEvent) => {
      window.removeEventListener("pointermove", updateTarget);
      window.removeEventListener("pointerup", finishDrag);
      window.removeEventListener("pointercancel", cancelDrag);
      if (!state.draggedTaskId) return;
      const target = document.elementFromPoint(pointerEvent.clientX, pointerEvent.clientY)?.closest(".task-column");
      const nextStatus = target?.dataset.status;
      if (moved) state.ignoreTaskClick = task.task_id;
      clearTaskDragState();
      if (moved && nextStatus && nextStatus !== task.status) {
        await setTaskStatus(task.task_id, nextStatus);
      }
    };

    const cancelDrag = () => {
      window.removeEventListener("pointermove", updateTarget);
      window.removeEventListener("pointerup", finishDrag);
      window.removeEventListener("pointercancel", cancelDrag);
      clearTaskDragState();
    };

    window.addEventListener("pointermove", updateTarget);
    window.addEventListener("pointerup", finishDrag);
    window.addEventListener("pointercancel", cancelDrag);
  });
  card.addEventListener("click", (event) => {
    if (state.ignoreTaskClick === task.task_id) { event.preventDefault(); state.ignoreTaskClick = null; return; }
    state.selectedTaskId = task.task_id; renderReader();
  });
  const top = el("div", "task-card-top");
  top.append(el("span", "task-source", task.source.startsWith("ai:") ? "DeepSeek" : task.source === "manual" ? "Personal" : "Thread agent"));
  if (task.flagged) top.append(icon("flag"));
  card.append(top, el("h3", "", task.title));
  if (message) card.append(el("p", "task-mail-link", message.subject));
  if (task.notes) card.append(el("p", "task-notes-preview", task.notes));
  const footer = el("footer", "task-card-footer");
  footer.append(el("time", "", formatShortDate(task.due_at)), el("span", "task-priority", task.priority === "none" ? "No priority" : labelize(task.priority)));
  card.append(footer);
  return card;
}

function localDateTimeValue(value) {
  if (!value) return "";
  const date = new Date(value); const offset = date.getTimezoneOffset();
  return new Date(date.getTime() - offset * 60000).toISOString().slice(0, 16);
}

function renderTaskInspector(task) {
  const panel = el("aside", "task-inspector glass-surface");
  const head = el("header", "inspector-header");
  const title = el("div", ""); title.append(el("p", "eyebrow", "Reminder details"), el("h2", "", task.title));
  const close = el("button", "icon-button"); close.type = "button"; close.append(icon("x")); close.addEventListener("click", () => { state.selectedTaskId = null; renderReader(); });
  head.append(title, close); panel.append(head);
  const form = el("form", "task-detail-form");
  const titleField = el("label", "field-label"); titleField.append(el("span", "", "Title")); const titleInput = el("input"); titleInput.value = task.title; titleField.append(titleInput);
  const notesField = el("label", "field-label"); notesField.append(el("span", "", "Notes")); const notes = el("textarea"); notes.rows = 5; notes.value = task.notes || ""; notes.placeholder = "Add links, context, or a checklist note"; notesField.append(notes);
  const dueField = el("label", "field-label"); dueField.append(el("span", "", "Date & time")); const due = el("input"); due.type = "datetime-local"; due.value = localDateTimeValue(task.due_at); dueField.append(due);
  const statusField = el("label", "field-label"); statusField.append(el("span", "", "Status")); const status = el("select"); ["open", "in_progress", "waiting", "scheduled", "done"].forEach((value) => { const option = el("option", "", labelize(value)); option.value = value; option.selected = value === task.status; status.append(option); }); statusField.append(status);
  const priorityField = el("label", "field-label"); priorityField.append(el("span", "", "Priority")); const priority = el("select"); ["none", "low", "medium", "high"].forEach((value) => { const option = el("option", "", labelize(value)); option.value = value; option.selected = value === task.priority; priority.append(option); }); priorityField.append(priority);
  const flag = el("label", "check-field"); const flagged = el("input"); flagged.type = "checkbox"; flagged.checked = task.flagged; flag.append(flagged, icon("flag"), el("span", "", "Flag this reminder"));
  const provenance = el("section", "task-provenance"); provenance.append(el("strong", "", "Source & control"), el("p", "", task.user_override ? "You edited this task. Your state overrides future agent suggestions." : `Maintained by ${task.source}. Any edit you make becomes authoritative.`));
  if (getMessage(task.message_id)) {
    const source = el("button", "secondary-button"); source.type = "button"; source.append(icon("envelope-simple"), el("span", "", "Open source message")); source.addEventListener("click", () => { state.selectedMessageId = task.message_id; state.activeView = "inbox"; renderAll(); }); provenance.append(source);
  }
  const actions = el("footer", "inspector-actions"); const remove = el("button", "danger-button", "Delete"); remove.type = "button"; const save = el("button", "primary-button", "Save reminder"); save.type = "submit"; actions.append(remove, save);
  form.append(titleField, notesField, dueField, statusField, priorityField, flag, provenance, actions);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      await api(`/api/mailbox/tasks/${task.task_id}`, { method: "PATCH", body: JSON.stringify({ title: titleInput.value.trim(), notes: notes.value, due_at: due.value ? new Date(due.value).toISOString() : null, status: status.value, priority: priority.value, flagged: flagged.checked }) });
      await loadMailbox(); showToast("Reminder updated. Your edit now overrides the agent.", "success");
    } catch (error) { showToast(error.message, "error"); }
  });
  remove.addEventListener("click", async () => {
    try { await api(`/api/mailbox/tasks/${task.task_id}`, { method: "DELETE" }); state.selectedTaskId = null; await loadMailbox(); showToast("Reminder deleted."); }
    catch (error) { showToast(error.message, "error"); }
  });
  panel.append(form); return panel;
}

function calendarItems() {
  const events = state.mailbox.calendar.map((event) => ({ ...event, id: event.event_id, type: "event" }));
  const reminders = state.mailbox.tasks.filter((task) => task.due_at).map((task) => ({
    id: task.task_id, type: "task", title: task.title, start: task.due_at, end: task.due_at,
    status: task.status, message_id: task.message_id, source: task.source,
  }));
  return [...events, ...reminders];
}

function dateKey(value) {
  const date = value instanceof Date ? value : new Date(value);
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
}

function addCalendarMonths(amount) {
  const cursor = new Date(state.calendarCursor); cursor.setMonth(cursor.getMonth() + amount); state.calendarCursor = cursor; renderReader();
}

function renderCalendar() {
  const wrapper = el("section", "workspace-view calendar-view");
  const nav = el("div", "calendar-nav");
  const previous = el("button", "icon-button"); previous.type = "button"; previous.append(icon("arrow-left")); previous.addEventListener("click", () => addCalendarMonths(-1));
  const today = el("button", "glass-button", "Today"); today.type = "button"; today.addEventListener("click", () => { state.calendarCursor = new Date(); renderReader(); });
  const next = el("button", "icon-button"); next.type = "button"; next.append(icon("arrow-right")); next.addEventListener("click", () => addCalendarMonths(1));
  nav.append(previous, today, next);
  const views = segmentedControl([["month", "Month"], ["week", "Week"], ["day", "Day"]], state.calendarView, (value) => { state.calendarView = value; renderReader(); });
  wrapper.append(workspaceHeader({
    eyebrow: "Built-in Calendar · mail + reminders",
    title: new Intl.DateTimeFormat(undefined, { month: "long", year: "numeric" }).format(state.calendarCursor),
    copy: "See proposed events and personal reminders together. Mail remains the source; Calendar maintains the commitment.",
    controls: [nav, views],
  }));
  const shell = el("div", "calendar-shell");
  if (state.calendarView === "month") shell.append(renderMonthCalendar());
  if (state.calendarView === "week") shell.append(renderWeekCalendar());
  if (state.calendarView === "day") shell.append(renderDayCalendar());
  const selected = calendarItems().find((item) => item.id === state.selectedCalendarItemId);
  if (selected) shell.append(renderCalendarInspector(selected));
  wrapper.append(shell); return wrapper;
}

function renderMonthCalendar() {
  const month = el("section", "calendar-month glass-surface");
  ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].forEach((day) => month.append(el("div", "calendar-weekday", day)));
  const cursor = new Date(state.calendarCursor.getFullYear(), state.calendarCursor.getMonth(), 1);
  const gridStart = new Date(cursor); gridStart.setDate(1 - cursor.getDay());
  const items = calendarItems(); const todayKey = dateKey(new Date());
  for (let index = 0; index < 42; index += 1) {
    const date = new Date(gridStart); date.setDate(gridStart.getDate() + index);
    const cell = el("div", "calendar-month-day"); cell.classList.toggle("is-outside", date.getMonth() !== cursor.getMonth()); cell.classList.toggle("is-today", dateKey(date) === todayKey);
    const dateButton = el("button", "calendar-date", String(date.getDate())); dateButton.type = "button"; dateButton.addEventListener("click", () => { state.calendarCursor = date; state.calendarView = "day"; renderReader(); }); cell.append(dateButton);
    items.filter((item) => dateKey(item.start) === dateKey(date)).slice(0, 3).forEach((item) => cell.append(calendarItemButton(item)));
    const overflow = items.filter((item) => dateKey(item.start) === dateKey(date)).length - 3;
    if (overflow > 0) cell.append(el("span", "calendar-more", `+${overflow} more`));
    month.append(cell);
  }
  return month;
}

function calendarItemButton(item) {
  const button = el("button", `calendar-item calendar-item-${item.type}`); button.type = "button"; button.dataset.status = item.status;
  button.append(el("time", "", formatTime(item.start)), el("span", "", item.title));
  button.addEventListener("click", (event) => { event.stopPropagation(); state.selectedCalendarItemId = item.id; renderReader(); });
  return button;
}

function renderWeekCalendar() {
  const week = el("section", "calendar-week-view glass-surface");
  const start = new Date(state.calendarCursor); start.setDate(start.getDate() - start.getDay());
  const items = calendarItems();
  for (let index = 0; index < 7; index += 1) {
    const date = new Date(start); date.setDate(start.getDate() + index);
    const column = el("div", "calendar-week-column"); column.classList.toggle("is-today", dateKey(date) === dateKey(new Date()));
    const head = el("header", ""); head.append(el("span", "", new Intl.DateTimeFormat(undefined, { weekday: "short" }).format(date)), el("strong", "", String(date.getDate()))); column.append(head);
    const dayItems = items.filter((item) => dateKey(item.start) === dateKey(date));
    if (!dayItems.length) column.append(el("p", "calendar-empty", "No commitments"));
    dayItems.forEach((item) => column.append(calendarItemButton(item))); week.append(column);
  }
  return week;
}

function renderDayCalendar() {
  const day = el("section", "calendar-day-view glass-surface");
  const heading = el("header", "day-view-heading"); heading.append(el("span", "", new Intl.DateTimeFormat(undefined, { weekday: "long" }).format(state.calendarCursor)), el("strong", "", new Intl.DateTimeFormat(undefined, { month: "long", day: "numeric" }).format(state.calendarCursor))); day.append(heading);
  const items = calendarItems().filter((item) => dateKey(item.start) === dateKey(state.calendarCursor));
  const timeline = el("div", "day-timeline");
  for (let hour = 8; hour <= 18; hour += 1) {
    const row = el("div", "timeline-hour"); row.append(el("time", "", `${String(hour).padStart(2, "0")}:00`), el("div", ""));
    items.filter((item) => new Date(item.start).getHours() === hour).forEach((item) => qs("div", row).append(calendarItemButton(item))); timeline.append(row);
  }
  if (!items.length) timeline.append(el("p", "calendar-day-empty", "No events or reminders on this day.")); day.append(timeline); return day;
}

function renderCalendarInspector(item) {
  const panel = el("aside", "calendar-inspector glass-surface");
  const head = el("header", "inspector-header"); const copy = el("div", ""); copy.append(el("p", "eyebrow", item.type === "task" ? "Reminder" : "Mail event"), el("h2", "", item.title));
  const close = el("button", "icon-button"); close.type = "button"; close.append(icon("x")); close.addEventListener("click", () => { state.selectedCalendarItemId = null; renderReader(); }); head.append(copy, close); panel.append(head);
  const facts = el("dl", "calendar-inspector-facts");
  [["When", formatShortDate(item.start)], ["Status", labelize(item.status)], ["Source", item.type === "task" ? labelize(item.source) : "Governed mail workflow"]].forEach(([term, value]) => { const row = el("div", ""); row.append(el("dt", "", term), el("dd", "", value)); facts.append(row); }); panel.append(facts);
  if (getMessage(item.message_id)) { const source = el("button", "secondary-button"); source.type = "button"; source.append(icon("envelope-simple"), el("span", "", "Open source mail")); source.addEventListener("click", () => { state.selectedMessageId = item.message_id; state.activeView = "inbox"; renderAll(); }); panel.append(source); }
  return panel;
}

async function setTaskStatus(taskId, status) {
  const task = state.mailbox.tasks.find((item) => item.task_id === taskId);
  if (!task || task.status === status) return;
  const previousStatus = task.status;
  task.status = status;
  renderReader();
  try {
    const { task: updated } = await api(`/api/mailbox/tasks/${taskId}`, { method: "PATCH", body: JSON.stringify({ status }) });
    const current = state.mailbox.tasks.find((item) => item.task_id === taskId);
    if (current) Object.assign(current, updated);
    renderReader();
    showToast(`Moved to ${labelize(status)}. Your manual status now overrides the agent.`, "success");
  } catch (error) {
    const current = state.mailbox.tasks.find((item) => item.task_id === taskId);
    if (current) current.status = previousStatus;
    renderReader();
    showToast(error.message, "error");
  }
}

async function updateSelectedMessage(changes, success) {
  const message = getMessage();
  if (!message) return;
  try {
    await api(`/api/mailbox/messages/${message.id}`, { method: "PATCH", body: JSON.stringify(changes) });
    Object.assign(message.state, changes);
    renderAll();
    if (success) showToast(success);
  } catch (error) {
    showToast(error.message, "error");
  }
}

function openCompose(mode = "compose", message = null) {
  state.compose = { mode, emailId: message?.id || null, draftId: null, attachments: [], ai: null };
  qs("#compose-mode-label").textContent = labelize(mode === "compose" ? "new message" : mode);
  qs("#compose-to").value = mode === "forward" ? "" : message?.sender || "";
  qs("#compose-cc").value = "";
  qs("#compose-bcc").value = "";
  qs("#compose-subject").value = message ? `${mode === "forward" ? "Fwd" : "Re"}: ${message.subject.replace(/^(Re|Fwd):\s*/i, "")}` : "";
  qs("#compose-intent").value = "";
  const signature = `Best,\n${state.mailbox.account.name}`;
  qs("#compose-body").value = mode === "forward" && message
    ? `${signature}\n\n---------- Forwarded message ----------\nFrom: ${message.sender}\nSubject: ${message.subject}\n\n${message.body}`
    : `\n\n${signature}`;
  qs("#schedule-send").value = "";
  qs("#compose-evidence").hidden = true;
  renderComposeAttachments();
  qs("#compose-dialog").showModal();
  qs("#compose-intent").focus();
}

function openAnchoredDialog(dialogId, origin) {
  const dialog = qs(`#${dialogId}`);
  qsa("dialog.anchored-dialog[open]").forEach((item) => {
    if (item !== dialog) item.close();
  });
  dialog.dataset.origin = origin;
  const anchor = qs(`#${origin}`);
  if (!dialog.open) dialog.show();
  if (anchor) {
    const bounds = anchor.getBoundingClientRect();
    const dialogWidth = Math.min(560, window.innerWidth - 24);
    const measuredHeight = Math.min(
      dialog.getBoundingClientRect().height || 680,
      window.innerHeight - 24,
    );
    const opensFromToolbar = origin === "list-filter";
    dialog.dataset.anchorPlacement = "top";
    let left;
    let top;
    if (opensFromToolbar) {
      left = Math.min(bounds.right + 10, window.innerWidth - dialogWidth - 12);
      top = Math.min(bounds.bottom + 10, window.innerHeight - measuredHeight - 12);
    } else {
      left = Math.min(window.innerWidth - dialogWidth - 12, bounds.right + 12);
      top = bounds.top + (bounds.height / 2) - (measuredHeight / 2);
    }
    left = Math.max(12, left);
    top = Math.max(12, Math.min(window.innerHeight - measuredHeight - 12, top));
    dialog.style.setProperty("--anchor-left", `${left}px`);
    dialog.style.setProperty("--anchor-top", `${top}px`);
    dialog.style.setProperty("--anchor-origin-x", opensFromToolbar ? "0px" : "0px");
    dialog.style.setProperty(
      "--anchor-origin-y",
      `${Math.max(0, Math.min(measuredHeight, bounds.top + (bounds.height / 2) - top))}px`,
    );
    anchor.focus({ preventScroll: true });
  }
}

function composePayload(operation = "generate", selectedText = "") {
  return {
    email_id: state.compose.emailId,
    mode: state.compose.mode,
    intent: qs("#compose-intent").value.trim(),
    style: qs("#compose-style").value,
    language: qs("#compose-language").value,
    operation,
    current_body: qs("#compose-body").value,
    selected_text: selectedText,
    to: parseAddresses(qs("#compose-to").value),
    cc: parseAddresses(qs("#compose-cc").value),
    bcc: parseAddresses(qs("#compose-bcc").value),
    subject: qs("#compose-subject").value.trim(),
    attachments: state.compose.attachments.map((item) => item.name),
    signature: `Best,\n${state.mailbox.account.name}`,
  };
}

async function generateDraft(operation = "generate") {
  if (!state.mailbox.provider.configured) {
    showToast("Connect DeepSeek from the lower-left Settings button before using AI writing.");
    return;
  }
  const editor = qs("#compose-body");
  const selectedText = editor.value.slice(editor.selectionStart, editor.selectionEnd);
  if (operation !== "generate" && !editor.value.trim()) {
    showToast("Generate or type a draft before transforming it.");
    return;
  }
  setBusy(true, "DeepSeek is writing");
  qs("#compose-ai-state").textContent = "DeepSeek is writing…";
  try {
    const { result } = await api("/api/mailbox/compose/generate", {
      method: "POST",
      body: JSON.stringify(composePayload(operation, selectedText)),
    });
    if (operation === "generate") {
      state.compose.draftId = result.draft.draft_id;
      qs("#compose-subject").value = result.subject;
      qs("#compose-to").value = result.to.join(", ");
      qs("#compose-body").value = result.body;
    } else if (selectedText) {
      editor.setRangeText(result.replacement, editor.selectionStart, editor.selectionEnd, "end");
    } else {
      editor.value = result.body;
    }
    state.compose.ai = result.ai;
    renderComposeEvidence(result.ai);
    qs("#compose-ai-state").textContent = `${result.ai.model} · editable draft`;
    showToast(operation === "generate" ? "Complete draft generated. Review and edit before send." : `${labelize(operation)} applied.`);
  } catch (error) {
    qs("#compose-ai-state").textContent = "AI request failed — your draft is unchanged";
    showToast(error.message, "error");
  } finally {
    setBusy(false);
  }
}

function renderComposeEvidence(ai) {
  const panel = qs("#compose-evidence");
  panel.replaceChildren();
  const head = el("div", "compose-evidence-head");
  head.append(icon("database"), el("strong", "", `${ai.evidence.length} RAG sources used`), el("span", "", "Attachments excluded"));
  panel.append(head);
  ai.evidence.slice(0, 3).forEach((hit) => panel.append(el("p", "", `${hit.title}: ${hit.snippet.slice(0, 160)}…`)));
  panel.hidden = false;
}

function renderComposeAttachments() {
  const list = qs("#compose-attachments");
  list.replaceChildren();
  for (const attachment of state.compose.attachments) {
    const chip = el("span", "compose-attachment");
    chip.append(icon("paperclip"), el("span", "", attachment.name), el("small", "", attachment.size || "local"));
    const remove = el("button", "", "×");
    remove.type = "button";
    remove.addEventListener("click", () => {
      state.compose.attachments = state.compose.attachments.filter((item) => item !== attachment);
      renderComposeAttachments();
    });
    chip.append(remove);
    list.append(chip);
  }
}

async function saveAndReviewDraft() {
  const scheduledValue = qs("#schedule-send").value;
  const update = {
    to: parseAddresses(qs("#compose-to").value),
    cc: parseAddresses(qs("#compose-cc").value),
    bcc: parseAddresses(qs("#compose-bcc").value),
    subject: qs("#compose-subject").value.trim(),
    body: qs("#compose-body").value.trim(),
    attachments: state.compose.attachments.map((item) => item.name),
    scheduled_for: scheduledValue ? new Date(scheduledValue).toISOString() : null,
  };
  setBusy(true, "Preparing exact approval");
  try {
    if (!state.compose.draftId) {
      const { draft } = await api("/api/mailbox/drafts", {
        method: "POST",
        body: JSON.stringify({
          ...update,
          email_id: state.compose.emailId,
          mode: state.compose.mode,
          style: qs("#compose-style").value,
          language: qs("#compose-language").value,
        }),
      });
      state.compose.draftId = draft.draft_id;
    } else {
      await api(`/api/mailbox/drafts/${state.compose.draftId}`, { method: "PUT", body: JSON.stringify(update) });
    }
    const { draft } = await api(`/api/mailbox/drafts/${state.compose.draftId}/review`, { method: "POST" });
    renderSendReview(draft);
    qs("#send-review-dialog").showModal();
  } catch (error) {
    showToast(error.message, "error");
  } finally {
    setBusy(false);
  }
}

function renderSendReview(draft) {
  const panel = qs("#send-review-content");
  panel.replaceChildren();
  const rows = [["To", draft.to.join(", ")], ["Cc", draft.cc.join(", ") || "—"], ["Bcc", draft.bcc.join(", ") || "—"], ["Subject", draft.subject], ["Schedule", draft.scheduled_for ? formatShortDate(draft.scheduled_for) : "Send now"], ["Body", draft.body]];
  for (const [term, value] of rows) {
    const row = el("div", "review-row");
    row.append(el("strong", "", term), el("span", "", value));
    panel.append(row);
  }
  const hash = el("code", "payload-hash", `${draft.payload_hash.slice(0, 24)}…`);
  panel.append(hash);
  qs("#approve-send").dataset.payloadHash = draft.payload_hash;
  qs("#reject-send").dataset.payloadHash = draft.payload_hash;
  qs("#approve-send").textContent = draft.scheduled_for ? "Approve schedule" : "Approve exact send";
}

async function decideDraft(decision) {
  const button = decision === "approve" ? qs("#approve-send") : qs("#reject-send");
  const payloadHash = button.dataset.payloadHash;
  setBusy(true, decision === "approve" ? "Executing approved send" : "Preserving draft");
  try {
    const { draft } = await api(`/api/mailbox/drafts/${state.compose.draftId}/decision`, {
      method: "POST",
      body: JSON.stringify({ payload_hash: payloadHash, decision }),
    });
    qs("#send-review-dialog").close();
    qs("#compose-dialog").close();
    await loadMailbox();
    if (decision === "approve") showToast(draft.status === "scheduled" ? "Send scheduled with a verifiable receipt." : "Message sent once with a verifiable receipt.", "success");
    else showToast("Send rejected. The draft was preserved and nothing left ActMail.");
  } catch (error) {
    showToast(error.message, "error");
  } finally {
    setBusy(false);
  }
}

function renderProvider() {
  const provider = state.mailbox.provider;
  qs("#provider-status").textContent = provider.configured ? "AI connected" : "Connect AI provider";
  qs("#provider-name").value = provider.provider || "deepseek";
  qs("#provider-url").value = provider.base_url || "https://api.deepseek.com";
  qs("#provider-model").value = provider.model || "deepseek-v4-flash";
  qs("#provider-key").placeholder = provider.configured ? `Configured ${provider.key_hint} — leave blank to keep` : "sk-…";
}

async function saveProvider() {
  const payload = {
    provider: qs("#provider-name").value,
    base_url: qs("#provider-url").value.trim(),
    model: qs("#provider-model").value.trim(),
    api_key: qs("#provider-key").value.trim(),
  };
  setBusy(true, "Saving BYOK locally");
  try {
    const { provider } = await api("/api/mailbox/settings/provider", { method: "PUT", body: JSON.stringify(payload) });
    state.mailbox.provider = provider;
    qs("#provider-key").value = "";
    qs("#provider-feedback").textContent = "Saved locally. New LangGraph runs and mailbox AI calls now use this provider.";
    renderProvider();
    showToast("DeepSeek BYOK saved locally.", "success");
  } catch (error) {
    qs("#provider-feedback").textContent = error.message;
    showToast(error.message, "error");
  } finally {
    setBusy(false);
  }
}

async function testProvider() {
  setBusy(true, "Testing DeepSeek JSON mode");
  try {
    const { result } = await api("/api/mailbox/settings/provider/test", { method: "POST" });
    qs("#provider-feedback").textContent = `Connected to ${result.model}. JSON contract verified.`;
    showToast("DeepSeek connection verified.", "success");
  } catch (error) {
    qs("#provider-feedback").textContent = error.message;
    showToast(error.message, "error");
  } finally {
    setBusy(false);
  }
}

async function refreshMailboxAI() {
  if (!state.mailbox.provider.configured) {
    await loadMailbox();
    showToast("Mailbox synced. Connect DeepSeek in Settings to refresh AI intelligence.");
    return;
  }
  setBusy(true, `DeepSeek is summarizing and organizing ${state.mailbox.messages.length} messages`);
  try {
    const { result } = await api("/api/mailbox/ai/refresh", { method: "POST" });
    await loadMailbox();
    showToast(`${result.processed} messages refreshed with ${result.model}.`, "success");
  } catch (error) {
    showToast(error.message, "error");
  } finally {
    setBusy(false);
  }
}

function renderManagers() {
  renderLabelManager();
  renderFilterManager();
}

function renderLabelManager() {
  const list = qs("#label-manager-list");
  list.replaceChildren();
  const customCount = state.mailbox.smart_labels.filter((item) => !item.is_default).length;
  for (const label of state.mailbox.smart_labels) {
    const card = el("article", "manager-card");
    const head = el("div", "manager-card-head");
    const dot = el("span", "label-dot");
    dot.style.setProperty("--label-color", label.color);
    head.append(dot, el("strong", "", label.name), el("span", "", label.is_default ? "Default · locked name" : "Custom"));
    card.append(head);
    const prompt = el("textarea", "manager-prompt");
    prompt.rows = 2;
    prompt.value = label.prompt;
    card.append(prompt);
    const actions = el("div", "manager-actions");
    const save = el("button", "secondary-button", "Save rule");
    save.type = "button";
    save.addEventListener("click", async () => {
      try {
        await api(`/api/mailbox/labels/${label.label_id}`, { method: "PATCH", body: JSON.stringify({ prompt: prompt.value, apply_recent: true }) });
        await loadMailbox();
        showToast(`${label.name} rule updated and applied.`);
      } catch (error) { showToast(error.message, "error"); }
    });
    actions.append(save);
    if (!label.is_default) {
      const remove = el("button", "danger-button", "Delete");
      remove.type = "button";
      remove.addEventListener("click", async () => {
        try {
          await api(`/api/mailbox/labels/${label.label_id}`, { method: "DELETE" });
          await loadMailbox();
          showToast(`${label.name} deleted.`);
        } catch (error) { showToast(error.message, "error"); }
      });
      actions.append(remove);
    }
    card.append(actions);
    list.append(card);
  }
  qs("#label-form button[type='submit']").disabled = customCount >= 3 || state.busy;
  qs("#label-form h3").textContent = customCount >= 3 ? "Custom label limit reached" : `Create a Smart Label · ${customCount}/3 used`;
  const labelSelect = qs("#filter-label");
  labelSelect.replaceChildren();
  state.mailbox.smart_labels.forEach((label) => {
    const option = el("option", "", label.name);
    option.value = label.label_id;
    labelSelect.append(option);
  });
}

function renderFilterManager() {
  const list = qs("#filter-manager-list");
  list.replaceChildren();
  for (const filter of state.mailbox.smart_filters) {
    const card = el("article", "manager-card filter-card");
    const head = el("div", "manager-card-head");
    head.append(icon("funnel"), el("strong", "", filter.name), el("span", "", `${filter.match_count} matches`));
    card.append(head, el("p", "", filter.prompt), el("code", "", `${labelize(filter.action)}${filter.action_value ? ` → ${filter.action_value}` : ""}`));
    const actions = el("div", "manager-actions");
    const toggle = el("button", "secondary-button", filter.enabled ? "Disable" : "Enable");
    toggle.type = "button";
    toggle.addEventListener("click", async () => {
      try {
        await api(`/api/mailbox/filters/${filter.filter_id}`, { method: "PATCH", body: JSON.stringify({ enabled: !filter.enabled, apply_now: false }) });
        await loadMailbox();
      } catch (error) { showToast(error.message, "error"); }
    });
    const remove = el("button", "danger-button", "Delete");
    remove.type = "button";
    remove.addEventListener("click", async () => {
      try {
        await api(`/api/mailbox/filters/${filter.filter_id}`, { method: "DELETE" });
        await loadMailbox();
      } catch (error) { showToast(error.message, "error"); }
    });
    actions.append(toggle, remove);
    card.append(actions);
    list.append(card);
  }
}

async function planAssistant() {
  const command = qs("#assistant-command").value.trim();
  if (!command) return;
  if (!state.mailbox.provider.configured) {
    const panel = qs("#assistant-plan");
    panel.replaceChildren(el("p", "assistant-summary", "Connect DeepSeek from the lower-left Settings button, then return here to plan this workflow."));
    panel.hidden = false;
    showToast("BYOK is required for live workflow planning.");
    return;
  }
  setBusy(true, "DeepSeek is planning a safe mailbox workflow");
  try {
    const { plan } = await api("/api/mailbox/assistant/plans", { method: "POST", body: JSON.stringify({ command }) });
    state.assistantPlan = plan;
    const panel = qs("#assistant-plan");
    panel.replaceChildren(el("p", "assistant-summary", plan.summary));
    const list = el("ol", "assistant-actions");
    plan.actions.forEach((action) => list.append(el("li", "", `${labelize(action.type)} · ${action.message_ids.length} message${action.message_ids.length === 1 ? "" : "s"}`)));
    panel.append(list, el("code", "payload-hash", `${plan.plan_hash.slice(0, 24)}…`));
    panel.hidden = false;
    qs("#plan-assistant").hidden = true;
    qs("#execute-assistant").hidden = false;
  } catch (error) {
    showToast(error.message, "error");
  } finally {
    setBusy(false);
  }
}

async function executeAssistant() {
  if (!state.assistantPlan) return;
  setBusy(true, "Executing approved mailbox workflow");
  try {
    const { plan } = await api(`/api/mailbox/assistant/plans/${state.assistantPlan.plan_id}/execute`, { method: "POST", body: JSON.stringify({ plan_hash: state.assistantPlan.plan_hash }) });
    qs("#assistant-dialog").close();
    state.assistantPlan = null;
    await loadMailbox();
    showToast(`${plan.result.applied.length} mailbox updates completed exactly once.`, "success");
  } catch (error) {
    showToast(error.message, "error");
  } finally {
    setBusy(false);
  }
}

async function searchMailbox(query) {
  const list = qs("#message-list");
  const panel = qs("#search-results");
  if (query.trim().length < 2) {
    panel.hidden = true;
    list.hidden = false;
    return;
  }
  try {
    const { results } = await api(`/api/mailbox/search?q=${encodeURIComponent(query)}`);
    panel.replaceChildren();
    const head = el("div", "search-result-head");
    head.append(el("strong", "", `${results.messages.length} mail matches`), el("span", "", `${results.knowledge.length} knowledge hits`));
    panel.append(head);
    for (const result of results.messages) {
      const row = el("button", "search-result-row");
      row.type = "button";
      row.append(icon("envelope-simple"), el("div", ""));
      qs("div", row).append(el("strong", "", result.subject), el("span", "", result.snippet));
      row.addEventListener("click", () => {
        state.selectedMessageId = result.message_id;
        state.activeView = "inbox";
        qs("#mail-search").value = "";
        panel.hidden = true;
        list.hidden = false;
        renderAll();
      });
      panel.append(row);
    }
    for (const hit of results.knowledge) {
      const row = el("article", "search-result-row knowledge-result");
      row.append(icon("book-open-text"), el("div", ""));
      qs("div", row).append(el("strong", "", hit.title), el("span", "", hit.snippet.slice(0, 220)));
      panel.append(row);
    }
    list.hidden = true;
    panel.hidden = false;
  } catch (error) {
    showToast(error.message, "error");
  }
}

function openTagPopover() {
  const message = getMessage();
  if (!message) return;
  qs("#more-popover").hidden = true;
  qs("#more-message").classList.remove("is-active");
  const popover = qs("#tag-popover");
  const trigger = qs("#tag-message");
  popover.replaceChildren(el("strong", "", "Apply Smart Label"));
  for (const label of state.mailbox.smart_labels) {
    const row = el("label", "tag-option");
    const input = el("input");
    input.type = "checkbox";
    input.checked = hasLabel(message, label.label_id);
    const dot = el("span", "label-dot");
    dot.style.setProperty("--label-color", label.color);
    row.append(input, dot, el("span", "", label.name));
    input.addEventListener("change", async () => {
      try {
        await api(`/api/mailbox/messages/${message.id}/labels`, { method: "POST", body: JSON.stringify({ label_id: label.label_id, applied: input.checked }) });
        await loadMailbox();
        showToast(`${label.name} ${input.checked ? "applied" : "removed"}.`, "success");
      } catch (error) { showToast(error.message, "error"); }
    });
    popover.append(row);
  }
  const bounds = trigger.getBoundingClientRect();
  popover.style.top = `${bounds.bottom + 8}px`;
  popover.style.right = `${Math.max(12, window.innerWidth - bounds.right)}px`;
  popover.hidden = !popover.hidden;
  trigger.classList.toggle("is-active", !popover.hidden);
}

function toggleMessageAI(force) {
  const message = getMessage();
  if (!message) return;
  const panel = qs("#message-ai-panel");
  const nextHidden = force === undefined ? !panel.hidden : !force;
  panel.hidden = nextHidden;
  qs("#floating-agent").setAttribute("aria-expanded", String(!nextHidden));
  if (!nextHidden) {
    qs("#message-ai-context").textContent = message.subject;
    window.setTimeout(() => qs("#message-ai-command").focus(), 160);
  }
}

async function runMessageAI(questionOverride = "") {
  const message = getMessage();
  if (!message) return;
  const question = questionOverride || qs("#message-ai-command").value.trim();
  if (!question) return;
  const resultPanel = qs("#message-ai-result");
  if (!state.mailbox.provider.configured) {
    resultPanel.replaceChildren(
      el("strong", "", "Live message intelligence needs BYOK"),
      el("p", "", message.summary || "Open Settings from the lower-left corner to connect DeepSeek."),
    );
    resultPanel.hidden = false;
    return;
  }
  const runButton = qs("#run-message-ai");
  runButton.disabled = true;
  qs("#message-ai-panel").classList.add("is-running");
  resultPanel.replaceChildren(el("p", "message-ai-thinking", "Reading this thread and its grounded mailbox context…"));
  resultPanel.hidden = false;
  try {
    const { result } = await api(`/api/mailbox/messages/${message.id}/ask`, {
      method: "POST",
      body: JSON.stringify({ question }),
    });
    resultPanel.replaceChildren(el("p", "message-ai-answer", result.answer));
    if (result.citations.length) {
      const citations = el("div", "message-ai-citations");
      citations.append(el("small", "", `${result.citations.length} grounded source${result.citations.length === 1 ? "" : "s"}`));
      result.citations.slice(0, 3).forEach((item) => citations.append(el("span", "", item.title)));
      resultPanel.append(citations);
    }
    resultPanel.append(el("small", "ai-safety-note", `${result.model} · attachments excluded · no action executed`));
  } catch (error) {
    resultPanel.replaceChildren(el("p", "message-ai-error", error.message));
  } finally {
    runButton.disabled = false;
    qs("#message-ai-panel").classList.remove("is-running");
  }
}

async function archiveSelectedMessage() {
  const message = getMessage();
  if (!message) return;
  try {
    await api(`/api/mailbox/messages/${message.id}`, {
      method: "PATCH",
      body: JSON.stringify({ archived: true }),
    });
    state.selectedMessageId = null;
    await loadMailbox();
    showToast("Message moved to Archive.", "success");
  } catch (error) {
    showToast(error.message, "error");
  }
}

async function markSelectedUnread() {
  const message = getMessage();
  if (!message) return;
  try {
    await api(`/api/mailbox/messages/${message.id}`, {
      method: "PATCH",
      body: JSON.stringify({ unread: true }),
    });
    message.state.unread = true;
    renderMessageList();
    showToast("Message marked as unread.", "success");
  } catch (error) {
    showToast(error.message, "error");
  }
}

function toggleMoreActions() {
  const popover = qs("#more-popover");
  const button = qs("#more-message");
  qs("#tag-popover").hidden = true;
  qs("#tag-message").classList.remove("is-active");
  if (!popover.hidden) {
    popover.hidden = true;
    button.classList.remove("is-active");
    return;
  }
  const bounds = button.getBoundingClientRect();
  popover.style.top = `${bounds.bottom + 8}px`;
  popover.style.right = `${Math.max(12, window.innerWidth - bounds.right)}px`;
  popover.hidden = false;
  button.classList.add("is-active");
}

async function handleMoreAction(action) {
  const message = getMessage();
  qs("#more-popover").hidden = true;
  qs("#more-message").classList.remove("is-active");
  if (!message) return;
  if (action === "mark-unread") {
    await markSelectedUnread();
    return;
  }
  if (action === "copy-sender") {
    try {
      await navigator.clipboard.writeText(message.sender);
      showToast("Sender address copied.", "success");
    } catch (_error) {
      showToast(`Sender: ${message.sender}`);
    }
    return;
  }
  const trace = qs(".agent-trace");
  if (trace) {
    trace.open = true;
    trace.scrollIntoView({ behavior: "smooth", block: "start" });
    showToast("Evidence and workflow trace opened.");
  } else {
    showToast("This message has no workflow trace yet.");
  }
}

function bindEvents() {
  qs(".rail-toggle").addEventListener("click", () => qs(".mail-app").classList.toggle("is-rail-collapsed"));
  qs("#compose-button").addEventListener("click", () => openCompose());
  qs("#reply-toolbar").addEventListener("click", () => openCompose("reply", getMessage()));
  qs("#reply-all-toolbar").addEventListener("click", () => openCompose("reply_all", getMessage()));
  qs("#forward-toolbar").addEventListener("click", () => openCompose("forward", getMessage()));
  qs("#star-message").addEventListener("click", () => updateSelectedMessage({ starred: !getMessage().state.starred }, "Star state updated."));
  qs("#archive-message").addEventListener("click", archiveSelectedMessage);
  qs("#mark-unread-message").addEventListener("click", markSelectedUnread);
  qs("#snooze-message").addEventListener("click", async () => {
    const message = getMessage();
    if (!message) return;
    const until = new Date(Date.now() + 24 * 60 * 60 * 1000).toISOString();
    try {
      await api(`/api/mailbox/messages/${message.id}/snooze`, { method: "POST", body: JSON.stringify({ until }) });
      state.selectedMessageId = null;
      await loadMailbox();
      showToast("Message snoozed until tomorrow.");
    } catch (error) { showToast(error.message, "error"); }
  });
  qs("#tag-message").addEventListener("click", openTagPopover);
  qs("#more-message").addEventListener("click", toggleMoreActions);
  qsa("[data-more-action]").forEach((button) => button.addEventListener("click", () => handleMoreAction(button.dataset.moreAction)));
  qs("#list-filter").addEventListener("click", () => openAnchoredDialog("filters-dialog", "list-filter"));
  qs("#back-button").addEventListener("click", () => {
    state.selectedMessageId = null;
    renderAll();
  });

  qsa(".nav-item[data-view]").forEach((button) => button.addEventListener("click", () => {
    state.activeView = button.dataset.view;
    if (state.activeView === "inbox") state.selectedMessageId = null;
    renderAll();
  }));
  qs("#open-brief").addEventListener("click", () => { state.activeView = "brief"; renderAll(); });
  qsa("#mail-tabs button").forEach((button) => button.addEventListener("click", () => {
    state.activeTab = button.dataset.tab;
    qsa("#mail-tabs button").forEach((item) => item.classList.toggle("is-active", item === button));
    renderMessageList();
  }));

  qs("#toggle-cc").addEventListener("click", () => { qs("#optional-addresses").hidden = !qs("#optional-addresses").hidden; });
  qs("#generate-draft").addEventListener("click", () => generateDraft("generate"));
  qsa("[data-transform]").forEach((button) => button.addEventListener("click", () => generateDraft(button.dataset.transform)));
  qsa("[data-format]").forEach((button) => button.addEventListener("click", () => {
    const editor = qs("#compose-body");
    const start = editor.selectionStart;
    const end = editor.selectionEnd;
    const selected = editor.value.slice(start, end);
    const marker = button.dataset.format === "bold" ? "**" : "*";
    editor.setRangeText(`${marker}${selected || "text"}${marker}`, start, end, "select");
    editor.focus();
  }));
  qs("#compose-form").addEventListener("submit", (event) => { event.preventDefault(); saveAndReviewDraft(); });
  qs("#approve-send").addEventListener("click", () => decideDraft("approve"));
  qs("#reject-send").addEventListener("click", () => decideDraft("reject"));
  qs("#attach-file").addEventListener("click", () => {
    const input = el("input");
    input.type = "file";
    input.multiple = true;
    input.addEventListener("change", () => {
      state.compose.attachments.push(...[...input.files].map((file) => ({ name: file.name, size: `${Math.max(1, Math.round(file.size / 1024))} KB` })));
      renderComposeAttachments();
      showToast("Attachment added to the draft. Its content will not be sent to DeepSeek.");
    });
    input.click();
  });

  qs("#settings-button").addEventListener("click", () => openAnchoredDialog("settings-dialog", "settings-button"));
  qs("#add-account").addEventListener("click", () => openAnchoredDialog("account-dialog", "add-account"));
  qs("#account-provider").addEventListener("change", (event) => {
    qs("#account-display-name").value = `Atlax Tech · ${event.target.value}`;
  });
  qs("#account-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      const { account } = await api("/api/mailbox/accounts", {
        method: "POST",
        body: JSON.stringify({
          provider: qs("#account-provider").value,
          display_name: qs("#account-display-name").value.trim(),
          email: qs("#account-email").value.trim(),
        }),
      });
      state.activeAccountId = account.account_id;
      qs("#account-dialog").close();
      await loadMailbox();
      showToast(`${account.provider} mock account connected.`, "success");
    } catch (error) {
      qs("#account-feedback").textContent = error.message;
      showToast(error.message, "error");
    }
  });
  qs("#settings-form").addEventListener("submit", (event) => { event.preventDefault(); saveProvider(); });
  qs("#test-provider").addEventListener("click", testProvider);
  qs("#refresh-ai").addEventListener("click", refreshMailboxAI);

  qs("#manage-labels").addEventListener("click", () => openAnchoredDialog("labels-dialog", "manage-labels"));
  qs("#label-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      await api("/api/mailbox/labels", { method: "POST", body: JSON.stringify({ name: qs("#label-name").value, prompt: qs("#label-prompt").value, color: qs("#label-color").value, apply_recent: qs("#label-backfill").checked }) });
      event.currentTarget.reset();
      qs("#label-color").value = "#878a8c";
      await loadMailbox();
      showToast("Smart Label created and future matching enabled.", "success");
    } catch (error) { showToast(error.message, "error"); }
  });

  qs("#filters-button").addEventListener("click", () => openAnchoredDialog("filters-dialog", "filters-button"));
  qs("#filter-action").addEventListener("change", () => { qs("#filter-label-field").hidden = qs("#filter-action").value !== "apply_label"; });
  qs("#filter-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const action = qs("#filter-action").value;
    try {
      await api("/api/mailbox/filters", { method: "POST", body: JSON.stringify({ name: qs("#filter-name").value, prompt: qs("#filter-prompt").value, action, action_value: action === "apply_label" ? qs("#filter-label").value : null, enabled: true, apply_now: qs("#filter-apply-now").checked }) });
      event.currentTarget.reset();
      await loadMailbox();
      showToast("Smart Filter created and applied.", "success");
    } catch (error) { showToast(error.message, "error"); }
  });

  const openAssistant = () => {
    state.assistantPlan = null;
    qs("#assistant-plan").hidden = true;
    qs("#plan-assistant").hidden = false;
    qs("#execute-assistant").hidden = true;
    openAnchoredDialog("assistant-dialog", "assistant-button");
    qs("#assistant-command").focus();
  };
  qs("#assistant-button").addEventListener("click", openAssistant);
  qs("#floating-agent").addEventListener("click", () => toggleMessageAI());
  qs("#close-message-ai").addEventListener("click", () => toggleMessageAI(false));
  qs("#run-message-ai").addEventListener("click", () => runMessageAI());
  qs("#message-ai-command").addEventListener("keydown", (event) => {
    if ((event.metaKey || event.ctrlKey) && event.key === "Enter") runMessageAI();
  });
  qsa("[data-message-ai]").forEach((button) => button.addEventListener("click", () => {
    const action = button.dataset.messageAi;
    if (action === "reply") {
      toggleMessageAI(false);
      openCompose("reply", getMessage());
      return;
    }
    if (action === "tasks") {
      const linkedTask = state.mailbox.tasks.find((task) => task.message_id === state.selectedMessageId);
      state.selectedTaskId = linkedTask?.task_id || null;
      state.activeView = "tasks";
      renderAll();
      return;
    }
    qs("#message-ai-command").value = "Find related messages, people, decisions, and unresolved context.";
    runMessageAI(qs("#message-ai-command").value);
  }));
  qs("#plan-assistant").addEventListener("click", planAssistant);
  qs("#execute-assistant").addEventListener("click", executeAssistant);

  qsa("[data-close]").forEach((button) => button.addEventListener("click", () => qs(`#${button.dataset.close}`).close()));
  qsa("dialog").forEach((dialog) => dialog.addEventListener("click", (event) => {
    if (event.target === dialog && !state.busy) dialog.close();
  }));

  let searchTimer;
  qs("#mail-search").addEventListener("input", (event) => {
    window.clearTimeout(searchTimer);
    searchTimer = window.setTimeout(() => searchMailbox(event.target.value), 260);
  });
  document.addEventListener("keydown", (event) => {
    if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
      event.preventDefault();
      qs("#mail-search").focus();
    }
    if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "n") {
      event.preventDefault();
      openCompose();
    }
  });
}

async function init() {
  bindEvents();
  setBusy(true, "ActMail is preparing the governed mailbox");
  try {
    await loadMailbox({ prepare: true });
  } catch (error) {
    const reader = qs("#reader-content");
    reader.replaceChildren();
    const panel = el("section", "fatal-panel");
    panel.append(icon("shield-check"), el("h1", "", "ActMail could not prepare the mailbox."), el("p", "", error.message));
    reader.append(panel);
    showToast(error.message, "error");
  } finally {
    setBusy(false);
  }
}

init();
