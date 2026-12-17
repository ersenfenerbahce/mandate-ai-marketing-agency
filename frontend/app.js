/* MANDATE — CEO-Commanded $0 AI Marketing Agency Client */

const state = {
  view: "pipeline",
  overview: null,
  deals: [],
  activeDealId: null,
  activeDeal: null,
  meetingFilter: "all",
  busy: false,
};

// ---- Helpers ----

async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `Request failed (${res.status})`);
  }
  return data;
}

function esc(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function toast(message, tone = "default") {
  const container = document.getElementById("toast-container");
  const el = document.createElement("div");
  el.className = `toast ${tone}`;
  el.textContent = message;
  container.appendChild(el);
  setTimeout(() => el.remove(), 4200);
}

function formatStatusBadge(status) {
  const map = {
    DRAFT: ["badge-draft", "DRAFT · IDLE"],
    AGENT_WORKING: ["badge-working", "AGENTS WORKING"],
    IN_MEETING: ["badge-meeting", "IN DEAL MEETING"],
    ACTIVE: ["badge-active", "ACTIVE CAMPAIGN"],
    PAUSED: ["badge-paused", "PAUSED BY CEO"],
    TERMINATED: ["badge-terminated", "TERMINATED"],
    PENDING_CEO: ["badge-pending", "AWAITING CEO"],
    APPROVED: ["badge-approved", "CEO APPROVED"],
    REJECTED: ["badge-rejected", "REJECTED"],
    LOCKED: ["badge-draft", "LOCKED"],
    QUEUED: ["badge-queued", "QUEUED"],
    READY_DISPATCHED: ["badge-published", "READY-DISPATCHED"],
    PUBLISHED: ["badge-published", "PUBLISHED LIVE"],
  };
  const [cls, label] = map[status] || ["badge-draft", status];
  return `<span class="badge ${cls}">${esc(label)}</span>`;
}

function formatKindLabel(kind) {
  const labels = {
    social_thread: "X Launch Thread",
    social_post: "Social Post",
    video_promo: "9:16 Promo Video (MP4)",
    promo_idea: "$0 Promo Idea",
  };
  return labels[kind] || kind;
}

function shortTime(iso) {
  if (!iso) return "—";
  return iso.replace("T", " ").replace("+00:00", " UTC");
}

// ---- Navigation ----

function switchView(viewName) {
  state.view = viewName;
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.view === viewName);
  });
  document.querySelectorAll(".view-section").forEach((sec) => {
    sec.classList.toggle("active", sec.id === `view-${viewName}`);
  });

  if (viewName === "meeting") {
    loadMeetingRoom();
  } else if (viewName === "queue") {
    loadQueue();
  } else if (viewName === "ledger") {
    loadLedger();
  } else if (viewName === "config") {
    loadConfig();
  }
}

// ---- Data Loading ----

async function refreshAll() {
  const [overview, dealsRes] = await Promise.all([api("/api/overview"), api("/api/deals")]);
  state.overview = overview;
  state.deals = dealsRes.deals || [];
  renderTopbar();
  renderPipeline();

  if (state.activeDealId && state.view === "meeting") {
    await loadMeetingRoom(state.activeDealId);
  }
}

function renderTopbar() {
  const { agency, runtime, metrics } = state.overview;
  const frozen = agency.status !== "OPERATIONAL";

  const statusBadge = document.getElementById("global-status-badge");
  statusBadge.textContent = frozen ? "FROZEN" : "OPERATIONAL";
  statusBadge.classList.toggle("frozen", frozen);

  const providerLabels = {
    studio_zero: "STUDIO $0",
    gemini: "GEMINI FREE",
    groq: "GROQ FREE",
    openrouter: "OPENROUTER FREE",
    ollama: "OLLAMA LOCAL",
  };
  document.getElementById("global-provider-badge").textContent =
    providerLabels[runtime.llm_provider] || runtime.llm_provider.toUpperCase();
  document.getElementById("global-cost-badge").textContent = `$${Number(metrics.total_cost_usd || 0).toFixed(2)}`;

  const killBtn = document.getElementById("btn-kill-switch");
  killBtn.textContent = frozen ? "RESUME OPERATIONS" : "HALT ALL OPERATIONS";
  killBtn.classList.toggle("resume-mode", frozen);

  const banner = document.getElementById("frozen-banner");
  banner.classList.toggle("hidden", !frozen);
  if (frozen && agency.kill_reason) {
    document.getElementById("frozen-reason-text").textContent = agency.kill_reason;
  }

  document.getElementById("count-deals").textContent = metrics.total_deals;
  document.getElementById("count-pending").textContent = metrics.pending_approvals;
  document.getElementById("count-approved").textContent = metrics.approved_assets;

  document.getElementById("metric-total-deals").textContent = metrics.total_deals;
  document.getElementById("metric-in-meeting").textContent = metrics.in_meeting;
  document.getElementById("metric-active-deals").textContent = metrics.active_campaigns;
  document.getElementById("metric-pending-items").textContent = metrics.pending_approvals;
}

function renderPipeline() {
  const container = document.getElementById("deals-list");
  if (!state.deals.length) {
    container.innerHTML = `
      <div class="empty-state" style="grid-column: 1 / -1;">
        <h2>No Signed Deals Logged Yet</h2>
        <p>Your AI marketing agents are standing by on $0 idle. Log your first signed business deal — or load a sample deal — to open a Deal Meeting.</p>
        <div style="display:flex; gap:10px; justify-content:center; flex-wrap:wrap;">
          <button type="button" class="btn btn-primary" onclick="openDealModal()">+ Log Signed Deal</button>
          <button type="button" class="btn btn-secondary" onclick="seedDemoDeal()">Load Sample Deal</button>
        </div>
      </div>
    `;
    return;
  }

  container.innerHTML = state.deals
    .map((deal) => {
      const c = deal.counts || { total: 0, pending: 0, approved: 0, published: 0 };
      const primaryAction =
        deal.status === "DRAFT"
          ? `<button type="button" class="btn btn-primary btn-sm" onclick="prepareDealPitch('${deal.id}')">Command Agents: Prepare Pitch ($0)</button>`
          : `<button type="button" class="btn btn-primary btn-sm" onclick="openMeeting('${deal.id}')">Open Deal Meeting (${c.total})</button>`;

      return `
        <article class="deal-card">
          <div class="deal-card-top">
            <div>
              <div class="deal-partner">${esc(deal.partner_name)}</div>
              <h2 class="deal-card-title">${esc(deal.title)}</h2>
            </div>
            ${formatStatusBadge(deal.status)}
          </div>
          <p class="deal-summary-text">${esc(deal.deal_summary)}</p>
          <div class="platform-pills">
            ${(deal.platforms || []).map((p) => `<span class="pill">${esc(p)}</span>`).join("")}
          </div>
          <div class="deal-card-meta">
            <span>Approved: <strong>${c.approved}/${c.total}</strong> &middot; Dispatched: <strong>${c.published}</strong></span>
            <span class="mono-val cost-zero">$0.00</span>
          </div>
          <div class="deal-card-actions">
            ${primaryAction}
            <button type="button" class="btn btn-secondary btn-sm" onclick="openMeeting('${deal.id}')">Inspect</button>
          </div>
        </article>
      `;
    })
    .join("");
}

// ---- Deal Meeting Room ----

async function openMeeting(dealId) {
  state.activeDealId = dealId;
  switchView("meeting");
}

async function loadMeetingRoom(explicitId) {
  const container = document.getElementById("meeting-container");
  const targetId = explicitId || state.activeDealId || (state.deals[0] && state.deals[0].id);

  if (!targetId) {
    container.innerHTML = `
      <div class="empty-state">
        <h2>Deal Meeting Room Is Empty</h2>
        <p>Log a signed business deal first, then command your agents to prepare social posts, TikTok/YouTube MP4 promo videos, and $0 growth ideas.</p>
        <button type="button" class="btn btn-primary" onclick="openDealModal()">+ Log Signed Deal</button>
      </div>
    `;
    return;
  }

  state.activeDealId = targetId;
  const res = await api(`/api/deals/${targetId}`);
  state.activeDeal = res.deal;
  renderMeetingRoom();
}

function renderMeetingRoom() {
  const deal = state.activeDeal;
  const container = document.getElementById("meeting-container");
  if (!deal) return;

  const deliverables = deal.deliverables || [];
  const filtered = deliverables.filter((d) => {
    if (state.meetingFilter === "all") return true;
    if (state.meetingFilter === "social") return d.kind === "social_thread" || d.kind === "social_post";
    if (state.meetingFilter === "video") return d.kind === "video_promo";
    if (state.meetingFilter === "promo") return d.kind === "promo_idea";
    return true;
  });

  const c = deal.counts || { total: 0, approved: 0, pending: 0, published: 0 };
  const isTerminated = deal.status === "TERMINATED";
  const dealSwitcher = state.deals
    .map(
      (d) =>
        `<option value="${d.id}" ${d.id === deal.id ? "selected" : ""}>${esc(d.partner_name)} — ${esc(d.title)}</option>`
    )
    .join("");

  // Context-sensitive CEO executive commands
  let ceoButtons = "";
  if (deal.status === "DRAFT") {
    ceoButtons = `
      <button type="button" class="btn btn-primary" id="btn-prepare-pitch" onclick="prepareDealPitch('${deal.id}')">
        Command Agents: Prepare Pitch &amp; Render MP4s ($0)
      </button>
    `;
  } else if (deal.status === "IN_MEETING") {
    ceoButtons = `
      <button type="button" class="btn btn-secondary" onclick="approveAll('${deal.id}')">Approve All (${c.total})</button>
      <button type="button" class="btn btn-approve" id="btn-activate-deal" onclick="activateDeal('${deal.id}')" ${c.approved === 0 ? "disabled" : ""}>
        CEO Sign-Off &amp; Activate Campaign (${c.approved} Approved)
      </button>
      <button type="button" class="btn btn-secondary" onclick="prepareDealPitch('${deal.id}')">Regenerate Pitch</button>
    `;
  } else if (deal.status === "ACTIVE") {
    ceoButtons = `
      <button type="button" class="btn btn-approve" onclick="dispatchAllApproved('${deal.id}')">Dispatch All Approved Now</button>
      <button type="button" class="btn btn-amber" onclick="pauseDeal('${deal.id}')">Pause Campaign</button>
      <button type="button" class="btn btn-danger-outline" onclick="terminateDeal('${deal.id}')">Terminate Deal</button>
    `;
  } else if (deal.status === "PAUSED") {
    ceoButtons = `
      <button type="button" class="btn btn-approve" onclick="activateDeal('${deal.id}')">Resume / Activate Campaign</button>
      <button type="button" class="btn btn-danger-outline" onclick="terminateDeal('${deal.id}')">Terminate Deal</button>
    `;
  }

  const strat = deal.strategy || {};
  const strategyBlock =
    strat && strat.core_angle
      ? `
      <div class="strategy-brief">
        <div>
          <span class="eyebrow">CHIEF STRATEGIST (VANGUARD) &middot; ${esc(strat.campaign_codename || "LAUNCH PLAN")}</span>
          <p style="margin:8px 0 12px; font-weight:600; font-size:0.96rem;">${esc(strat.core_angle)}</p>
          <div class="eyebrow">KEY ANGLES</div>
          <ul class="strategy-list">
            ${(strat.key_hooks || []).map((h) => `<li>${esc(h)}</li>`).join("")}
          </ul>
        </div>
        <div>
          <span class="eyebrow">PROPOSED ROLLOUT CADENCE (LOCKED UNTIL CEO ACTIVATION)</span>
          <ul class="strategy-list">
            ${(strat.rollout_cadence || []).map((r) => `<li>${esc(r)}</li>`).join("")}
          </ul>
          ${deal.ceo_notes ? `<div class="ceo-feedback-note"><strong>CEO Brief Note:</strong> ${esc(deal.ceo_notes)}</div>` : ""}
        </div>
      </div>
    `
      : "";

  const deliverablesHtml = !deliverables.length
    ? `
      <div class="empty-state">
        <h2>Agents Standing By for Your Command</h2>
        <p>This signed deal is in <strong>DRAFT</strong>. Click the command button above to summon VANGUARD, DISPATCH, FRAMEWORKS, and CATALYST to pitch social posts, rendered TikTok/YouTube MP4s, and $0 promotion ideas.</p>
      </div>
    `
    : filtered.map((item) => renderDeliverableCard(deal, item, isTerminated)).join("");

  container.innerHTML = `
    <div class="meeting-header-card">
      <div class="meeting-header-top">
        <div style="flex:1; min-width:260px;">
          <span class="eyebrow">DEAL-BASE BOARDROOM &middot; ${esc(deal.partner_name)}</span>
          <h1 class="meeting-deal-title">${esc(deal.title)}</h1>
          <p style="margin:8px 0 0; color:var(--text-secondary); max-width:740px;">${esc(deal.deal_summary)}</p>
        </div>
        <div style="display:flex; flex-direction:column; align-items:flex-end; gap:8px;">
          ${formatStatusBadge(deal.status)}
          <select id="meeting-deal-select" aria-label="Switch Deal" style="min-width:240px;" onchange="openMeeting(this.value)">
            ${dealSwitcher}
          </select>
        </div>
      </div>

      <div class="meeting-command-bar">
        <div class="command-bar-left">${ceoButtons}</div>
        <div class="command-bar-right">
          <span class="mono-val">Approved: ${c.approved}/${c.total}</span>
          <span class="mono-val cost-zero">Budget: $0.00</span>
        </div>
      </div>
    </div>

    ${strategyBlock}

    ${
      deliverables.length
        ? `
      <div class="filter-tabs">
        <button type="button" class="tab-btn ${state.meetingFilter === "all" ? "active" : ""}" onclick="setMeetingFilter('all')">All Pitches (${deliverables.length})</button>
        <button type="button" class="tab-btn ${state.meetingFilter === "social" ? "active" : ""}" onclick="setMeetingFilter('social')">Social Posts</button>
        <button type="button" class="tab-btn ${state.meetingFilter === "video" ? "active" : ""}" onclick="setMeetingFilter('video')">Videos (TikTok / YouTube MP4)</button>
        <button type="button" class="tab-btn ${state.meetingFilter === "promo" ? "active" : ""}" onclick="setMeetingFilter('promo')">$0 Promo Ideas</button>
      </div>
    `
        : ""
    }

    <div class="deliverables-stack">${deliverablesHtml}</div>
  `;
}

function renderDeliverableCard(deal, item, isTerminated) {
  const isVideo = item.kind === "video_promo";
  const meta = item.metadata || {};
  const hashtags = (item.hashtags || [])
    .map((h) => `<span class="hashtag">${esc(h)}</span>`)
    .join("");

  let contentHtml = "";
  if (isVideo && item.media_url) {
    contentHtml = `
      <div class="video-deliverable-grid">
        <div>
          <div class="phone-frame">
            <video controls preload="metadata" src="${esc(item.media_url)}?v=${item.version}"></video>
          </div>
          <div class="video-specs">
            <span>${esc(meta.resolution || "720x1280")}</span>
            <span>&middot;</span>
            <span>${esc(meta.duration_sec || "14")}s</span>
            <span>&middot;</span>
            <span>${esc(meta.size_kb || "")} KB</span>
          </div>
          <div style="margin-top:8px; display:flex; gap:6px; flex-wrap:wrap;">
            <a class="btn btn-secondary btn-sm" href="${esc(item.media_url)}" download="${esc(item.platform)}_${esc(item.id)}_v${item.version}.mp4">Download MP4</a>
            <button type="button" class="btn btn-secondary btn-sm" onclick="copyText(${JSON.stringify(meta.caption || item.body)})">Copy Caption</button>
          </div>
        </div>
        <div>
          <div class="eyebrow" style="margin-bottom:6px;">SCRIPT, STORYBOARD &amp; CAPTION &middot; AUDIO: ${esc(meta.audio_source || "$0")}</div>
          <pre class="copy-block">${esc(item.body)}</pre>
          ${hashtags ? `<div class="hashtag-row">${hashtags}</div>` : ""}
        </div>
      </div>
    `;
  } else {
    const promoBadges =
      item.kind === "promo_idea"
        ? `<div class="platform-pills" style="margin-bottom:10px;">
            <span class="pill">IMPACT: ${esc(meta.expected_impact || "High")}</span>
            <span class="pill">EFFORT: ${esc(meta.effort || "Low")}</span>
            <span class="pill">COST: $0.00</span>
          </div>`
        : "";
    contentHtml = `
      ${promoBadges}
      <pre class="copy-block">${esc(item.body)}</pre>
      ${hashtags ? `<div class="hashtag-row">${hashtags}</div>` : ""}
    `;
  }

  const canDispatch = deal.status === "ACTIVE" && item.approval_status === "APPROVED";
  const dispatchBtn = canDispatch
    ? `<button type="button" class="btn btn-primary btn-sm" onclick="dispatchDeliverable('${item.id}')">
         ${item.publish_status === "PUBLISHED" || item.publish_status === "READY_DISPATCHED" ? "Re-Dispatch" : "Dispatch / Publish Now"}
       </button>`
    : "";

  const shareLink =
    item.share_intent_url && item.approval_status === "APPROVED"
      ? `<a class="btn btn-secondary btn-sm" href="${esc(item.share_intent_url)}" target="_blank" rel="noopener noreferrer">Open ${esc(item.platform.toUpperCase())} Composer &rarr;</a>`
      : "";

  const pubResultNote =
    item.publish_result && item.publish_result.note
      ? `<div style="margin-top:8px; font-size:0.78rem; color:var(--accent-green); font-family:var(--font-mono);">${esc(item.publish_result.note)}</div>`
      : "";

  return `
    <article class="deliverable-card" id="card-${item.id}">
      <div class="deliverable-head">
        <div>
          <div class="deliverable-meta-row">
            <span class="pill">${esc(item.platform)}</span>
            <span class="pill">${esc(formatKindLabel(item.kind))}</span>
            <span class="pill">v${item.version}</span>
            <span class="eyebrow">${esc(item.agent_role)}</span>
          </div>
          <h3 class="deliverable-title">${esc(item.title)}</h3>
        </div>
        <div class="deliverable-meta-row">
          ${formatStatusBadge(item.approval_status)}
          ${formatStatusBadge(item.publish_status)}
        </div>
      </div>

      ${contentHtml}

      ${item.ceo_feedback ? `<div class="ceo-feedback-note"><strong>Latest CEO Directive:</strong> ${esc(item.ceo_feedback)}</div>` : ""}
      ${pubResultNote}

      <div class="deliverable-footer">
        <div class="deliverable-meta-row">
          <span class="hint-text">Window: ${esc(item.scheduled_for || "On CEO Command")} &middot; Provider: ${esc(meta.provider || "studio_zero")}</span>
        </div>
        <div class="deliverable-meta-row">
          ${
            !isTerminated
              ? `
            <button type="button" class="btn btn-approve btn-sm" onclick="decideDeliverable('${item.id}', 'APPROVED')">Approve</button>
            <button type="button" class="btn btn-amber btn-sm" onclick="toggleRevisionBox('${item.id}')">Request Revision</button>
            <button type="button" class="btn btn-danger-outline btn-sm" onclick="decideDeliverable('${item.id}', 'REJECTED')">Reject</button>
          `
              : ""
          }
          <button type="button" class="btn btn-secondary btn-sm" onclick="copyText(${JSON.stringify(item.body)})">Copy</button>
          ${shareLink}
          ${dispatchBtn}
        </div>
      </div>

      <div class="revision-drawer hidden" id="rev-box-${item.id}">
        <input type="text" id="rev-input-${item.id}" placeholder="Give your CEO revision directive (e.g., 'Make the opening hook bolder and mention 24/7 AI coverage')..." />
        <button type="button" class="btn btn-primary btn-sm" onclick="submitRevision('${item.id}')">Send to Agent</button>
      </div>
    </article>
  `;
}

function setMeetingFilter(filter) {
  state.meetingFilter = filter;
  renderMeetingRoom();
}

function toggleRevisionBox(id) {
  const el = document.getElementById(`rev-box-${id}`);
  el.classList.toggle("hidden");
  if (!el.classList.contains("hidden")) {
    document.getElementById(`rev-input-${id}`).focus();
  }
}

// ---- CEO Actions ----

async function seedDemoDeal() {
  try {
    const res = await api("/api/deals/seed-demo", { method: "POST" });
    toast("Sample signed deal logged in DRAFT. Command agents when ready.", "success");
    await refreshAll();
    openMeeting(res.deal.id);
  } catch (err) {
    toast(err.message, "error");
  }
}

async function prepareDealPitch(dealId) {
  try {
    toast("Summoning agents & rendering 9:16 MP4 promos at $0.00...");
    const btn = document.getElementById("btn-prepare-pitch");
    if (btn) {
      btn.disabled = true;
      btn.textContent = "Agents Working & Rendering Videos...";
    }
    const res = await api(`/api/deals/${dealId}/prepare-meeting`, { method: "POST" });
    state.activeDealId = dealId;
    state.activeDeal = res.deal;
    toast("Deal Meeting ready! All posts, MP4 videos, and promo ideas await CEO approval.", "success");
    await refreshAll();
    if (state.view !== "meeting") {
      switchView("meeting");
    } else {
      renderMeetingRoom();
    }
  } catch (err) {
    toast(err.message, "error");
    await refreshAll();
  }
}

async function decideDeliverable(id, decision) {
  try {
    await api(`/api/deliverables/${id}/decision`, {
      method: "POST",
      body: JSON.stringify({ decision }),
    });
    toast(`Marked deliverable as ${decision}.`, decision === "APPROVED" ? "success" : "default");
    await refreshAll();
  } catch (err) {
    toast(err.message, "error");
  }
}

async function submitRevision(id) {
  const input = document.getElementById(`rev-input-${id}`);
  const feedback = input.value.trim();
  if (feedback.length < 3) {
    toast("Enter a brief revision directive for the agent.", "error");
    return;
  }
  try {
    toast("Sending CEO directive back to owning agent...");
    await api(`/api/deliverables/${id}/revise`, {
      method: "POST",
      body: JSON.stringify({ feedback }),
    });
    toast("Revised asset submitted to Deal Meeting for CEO review!", "success");
    await refreshAll();
  } catch (err) {
    toast(err.message, "error");
  }
}

async function approveAll(dealId) {
  try {
    await api(`/api/deals/${dealId}/approve-all`, { method: "POST" });
    toast("All deliverables approved by CEO. Ready to activate campaign!", "success");
    await refreshAll();
  } catch (err) {
    toast(err.message, "error");
  }
}

async function activateDeal(dealId) {
  try {
    await api(`/api/deals/${dealId}/activate`, { method: "POST" });
    toast("CEO Sign-Off recorded. Campaign is now ACTIVE!", "success");
    await refreshAll();
  } catch (err) {
    toast(err.message, "error");
  }
}

async function pauseDeal(dealId) {
  try {
    await api(`/api/deals/${dealId}/pause`, { method: "POST" });
    toast("Campaign paused by CEO command.");
    await refreshAll();
  } catch (err) {
    toast(err.message, "error");
  }
}

async function terminateDeal(dealId) {
  try {
    await api(`/api/deals/${dealId}/terminate`, { method: "POST" });
    toast("Deal permanently terminated by CEO command.");
    await refreshAll();
  } catch (err) {
    toast(err.message, "error");
  }
}

async function dispatchDeliverable(id) {
  try {
    await api(`/api/deliverables/${id}/dispatch`, { method: "POST" });
    toast("Deliverable dispatched cleanly at $0.00!", "success");
    await refreshAll();
    if (state.view === "queue") loadQueue();
  } catch (err) {
    toast(err.message, "error");
  }
}

async function dispatchAllApproved(dealId) {
  try {
    const res = await api(`/api/deals/${dealId}/dispatch-approved`, { method: "POST" });
    toast(`Dispatched ${res.dispatched_count} CEO-approved asset(s) at $0.00!`, "success");
    await refreshAll();
  } catch (err) {
    toast(err.message, "error");
  }
}

async function toggleKillSwitch() {
  const frozen = state.overview && state.overview.agency.status !== "OPERATIONAL";
  try {
    if (frozen) {
      await api("/api/ceo/resume", {
        method: "POST",
        body: JSON.stringify({ reason: "CEO resumed agency operations." }),
      });
      toast("Agency operations resumed under CEO command.", "success");
    } else {
      await api("/api/ceo/kill-switch", {
        method: "POST",
        body: JSON.stringify({ reason: "Immediate global halt ordered by CEO." }),
      });
      toast("KILL SWITCH ACTIVATED: All campaigns paused & agents frozen.", "error");
    }
    await refreshAll();
  } catch (err) {
    toast(err.message, "error");
  }
}

function copyText(text) {
  navigator.clipboard.writeText(text).then(
    () => toast("Copied to clipboard.", "success"),
    () => toast("Copy failed — select text manually.", "error")
  );
}

// ---- Queue, Ledger, Config Views ----

async function loadQueue() {
  const container = document.getElementById("queue-list");
  const res = await api("/api/queue");
  const items = res.queue || [];
  if (!items.length) {
    container.innerHTML = `
      <div class="empty-state">
        <h2>No CEO-Approved Assets in Queue</h2>
        <p>Approve posts, videos, or promo ideas inside a Deal Meeting and activate the deal to unlock execution here.</p>
      </div>
    `;
    return;
  }

  container.innerHTML = items
    .map((item) => {
      const canDispatch = item.deal_status === "ACTIVE";
      return `
        <article class="queue-item">
          <div>
            <div class="deliverable-meta-row" style="margin-bottom:4px;">
              <span class="pill">${esc(item.platform)}</span>
              <span class="pill">${esc(formatKindLabel(item.kind))}</span>
              ${formatStatusBadge(item.deal_status)}
              ${formatStatusBadge(item.publish_status)}
            </div>
            <strong>${esc(item.title)}</strong>
            <div class="hint-text">${esc(item.partner_name)} &mdash; ${esc(item.deal_title)} &middot; Window: ${esc(item.scheduled_for || "On Command")}</div>
          </div>
          <div class="deliverable-meta-row">
            ${item.media_url ? `<a class="btn btn-secondary btn-sm" href="${esc(item.media_url)}" download>Download MP4</a>` : ""}
            ${item.share_intent_url ? `<a class="btn btn-secondary btn-sm" href="${esc(item.share_intent_url)}" target="_blank" rel="noopener noreferrer">Open ${esc(item.platform.toUpperCase())} &rarr;</a>` : ""}
            <button type="button" class="btn btn-primary btn-sm" ${canDispatch ? "" : "disabled"} onclick="dispatchDeliverable('${item.id}')">Dispatch Now</button>
          </div>
        </article>
      `;
    })
    .join("");
}

async function loadLedger() {
  const tbody = document.getElementById("ledger-tbody");
  const res = await api("/api/ledger?limit=100");
  const rows = res.ledger || [];
  if (!rows.length) {
    tbody.innerHTML = `<tr><td colspan="4" style="text-align:center; color:var(--text-muted); padding:28px;">No commands recorded yet.</td></tr>`;
    return;
  }
  tbody.innerHTML = rows
    .map(
      (r) => `
      <tr>
        <td class="mono-val" style="white-space:nowrap;">${esc(shortTime(r.created_at))}</td>
        <td><strong>${esc(r.actor)}</strong></td>
        <td><span class="pill">${esc(r.command)}</span></td>
        <td>${esc(r.detail)}</td>
      </tr>
    `
    )
    .join("");
}

async function loadConfig() {
  const cfg = await api("/api/config");
  document.getElementById("cfg-provider").value = cfg.llm_provider || "studio_zero";

  const rosterEl = document.getElementById("roster-list");
  rosterEl.innerHTML = (cfg.roster || [])
    .map(
      (a) => `
      <div class="roster-card">
        <div class="roster-head">
          <strong>${esc(a.name)}</strong>
          <span class="pill">${esc(a.codename)} &middot; ${esc(a.cost)}</span>
        </div>
        <p class="roster-focus">${esc(a.focus)}</p>
      </div>
    `
    )
    .join("");

  const connEl = document.getElementById("connector-status-grid");
  connEl.innerHTML = Object.entries(cfg.connectors || {})
    .map(
      ([, info]) => `
      <div class="connector-tile">
        <div style="display:flex; justify-content:space-between; align-items:center; gap:6px; margin-bottom:4px;">
          <strong>${esc(info.label)}</strong>
          <span class="badge ${info.live_ready ? "badge-approved" : "badge-draft"}">${esc(info.mode)}</span>
        </div>
        <div style="color:var(--text-muted); font-size:0.74rem;">${esc(info.free_note)}</div>
      </div>
    `
    )
    .join("");
}

// ---- Deal Intake Modal ----

function openDealModal() {
  document.getElementById("deal-modal").classList.remove("hidden");
  document.getElementById("deal-title").focus();
}

function closeDealModal() {
  document.getElementById("deal-modal").classList.add("hidden");
}

// ---- Bootstrap Event Listeners ----

document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.view));
  });

  document.getElementById("btn-open-new-deal").addEventListener("click", openDealModal);
  document.getElementById("btn-new-deal-inline").addEventListener("click", openDealModal);
  document.getElementById("btn-close-modal").addEventListener("click", closeDealModal);
  document.getElementById("btn-cancel-modal").addEventListener("click", closeDealModal);
  document.getElementById("btn-seed-demo").addEventListener("click", seedDemoDeal);
  document.getElementById("btn-kill-switch").addEventListener("click", toggleKillSwitch);
  document.getElementById("btn-resume-banner").addEventListener("click", toggleKillSwitch);
  document.getElementById("btn-refresh-queue").addEventListener("click", loadQueue);
  document.getElementById("btn-refresh-ledger").addEventListener("click", loadLedger);

  document.getElementById("new-deal-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const form = e.target;
    const platforms = Array.from(form.querySelectorAll('input[name="platforms"]:checked')).map((c) => c.value);
    const payload = {
      title: form.title.value.trim(),
      partner_name: form.partner_name.value.trim(),
      deal_summary: form.deal_summary.value.trim(),
      value_proposition: form.value_proposition.value.trim(),
      target_audience: form.target_audience.value.trim(),
      tone: form.tone.value.trim(),
      cta: form.cta.value.trim(),
      ceo_notes: form.ceo_notes.value.trim(),
      platforms: platforms.length ? platforms : ["x", "tiktok", "youtube"],
      budget_usd: 0.0,
    };
    try {
      const res = await api("/api/deals", { method: "POST", body: JSON.stringify(payload) });
      form.reset();
      closeDealModal();
      toast("Signed deal logged in DRAFT. Open Deal Meeting to summon agents.", "success");
      await refreshAll();
      openMeeting(res.deal.id);
    } catch (err) {
      toast(err.message, "error");
    }
  });

  document.getElementById("config-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const payload = {};
    for (const [k, v] of fd.entries()) {
      const val = String(v).trim();
      if (k === "LLM_PROVIDER" || val !== "") {
        payload[k] = val;
      }
    }
    try {
      await api("/api/config", { method: "POST", body: JSON.stringify(payload) });
      toast("Agency $0 configuration saved.", "success");
      await refreshAll();
      await loadConfig();
    } catch (err) {
      toast(err.message, "error");
    }
  });

  refreshAll().catch((err) => toast(err.message, "error"));
});
