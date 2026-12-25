/* MANDATE — Independent Full-Service CEO-Commanded $0 AI Marketing Agency Client */

const state = {
  view: "pipeline",
  overview: null,
  deals: [],
  capacity: null,
  activeDealId: null,
  activeDeal: null,
  meetingFilter: "all",
  selectedParallelIds: new Set(),
  pendingRecon: null,
};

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
  setTimeout(() => el.remove(), 4500);
}

function formatMoney(val) {
  const num = Number(val || 0);
  return num <= 0 ? "$0 (Organic)" : `$${num.toLocaleString("en-US", { maximumFractionDigits: 0 })}`;
}

function formatStatusBadge(status) {
  const map = {
    DRAFT: ["badge-draft", "DRAFT · IDLE"],
    AGENT_WORKING: ["badge-working", "7 DEPTS WORKING"],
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
    AVAILABLE: ["badge-draft", "OPEN POD"],
  };
  const [cls, label] = map[status] || ["badge-draft", status];
  return `<span class="badge ${cls}">${esc(label)}</span>`;
}

function formatKindLabel(kind) {
  const labels = {
    site_recon: "Live Website Recon & Age Audit",
    ops_timeline: "Ops & Timeline Plan",
    brand_creative: "Brand Naming & Creative",
    strategy_cro: "Strategy & CRO Funnel",
    social_thread: "X Launch Thread",
    social_post: "Social Post",
    video_promo: "9:16 Promo Video (MP4)",
    pr_press: "PR & Press Release",
    influencer_schedule: "Influencer Meeting Schedule",
    launch_hype: "Launch Countdown & Product Hunt",
    community_promo: "Reddit / Discord / Cross-Promo",
    pr_podcast_affiliate: "Podcast Pitches & Promo Codes",
    geo_seo: "GEO (AI Search) & SEO",
    paid_email: "Paid Media & Email",
    analytics_ops: "Analytics KPI & Web Ops",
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
  } else if (viewName === "orgchart") {
    renderOrgChart();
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
  state.capacity = dealsRes.capacity || overview.capacity;

  // Clean up any stale selected IDs no longer in DRAFT
  const draftIds = new Set(state.deals.filter((d) => d.status === "DRAFT").map((d) => d.id));
  for (const id of Array.from(state.selectedParallelIds)) {
    if (!draftIds.has(id)) state.selectedParallelIds.delete(id);
  }

  renderTopbar();
  renderPodStrip();
  renderPipeline();
  if (state.view === "orgchart") renderOrgChart();
  if (state.activeDealId && state.view === "meeting") {
    await loadMeetingRoom(state.activeDealId);
  }
}

function renderTopbar() {
  const { agency, runtime, metrics, capacity } = state.overview;
  const frozen = agency.status !== "OPERATIONAL";

  const statusBadge = document.getElementById("global-status-badge");
  statusBadge.textContent = frozen ? "FROZEN" : "OPERATIONAL";
  statusBadge.classList.toggle("frozen", frozen);

  document.getElementById("global-pods-badge").textContent = `${capacity.active_pods} / ${capacity.max_pods}`;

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

function renderPodStrip() {
  const strip = document.getElementById("pod-capacity-strip");
  const cap = state.capacity;
  if (!cap || !cap.pods) return;

  strip.innerHTML = cap.pods
    .map(
      (pod) => `
      <div class="pod-tile ${pod.occupied ? "occupied" : ""}" ${pod.deal_id ? `style="cursor:pointer;" onclick="openMeeting('${pod.deal_id}')"` : ""}>
        <div class="pod-tile-head">
          <span class="pod-name">${esc(pod.label)}</span>
          ${formatStatusBadge(pod.status)}
        </div>
        <div class="pod-company">${pod.occupied ? esc(pod.company_name) : '<span style="color:var(--text-muted); font-weight:400;">Ready for Client</span>'}</div>
      </div>
    `
    )
    .join("");
}

function renderPipeline() {
  const container = document.getElementById("deals-list");
  const drafts = state.deals.filter((d) => d.status === "DRAFT");
  const parallelBar = document.getElementById("parallel-action-bar");

  if (drafts.length >= 2) {
    parallelBar.classList.remove("hidden");
    const count = state.selectedParallelIds.size;
    document.getElementById("parallel-selected-label").textContent =
      count > 0
        ? `${count} client compan${count === 1 ? "y" : "ies"} selected for parallel launch`
        : `${drafts.length} draft clients ready — run 1 at a time or up to 4 in parallel`;
    document.getElementById("btn-run-parallel").disabled = count === 0;
  } else {
    parallelBar.classList.add("hidden");
  }

  if (!state.deals.length) {
    container.innerHTML = `
      <div class="empty-state" style="grid-column: 1 / -1;">
        <h2>Your Independent AI Marketing Agency Is Standing By</h2>
        <p>All 7 departments (23 AI agent roles) are idle at $0.00 cost. Paste a website URL for Agent SCOUT to scan — or enter 5 client details — to launch a single or parallel Deal Meeting.</p>
        <div style="display:flex; gap:10px; justify-content:center; flex-wrap:wrap;">
          <button type="button" class="btn btn-primary" onclick="openDealModal()">+ Onboard Client Company</button>
          <button type="button" class="btn btn-secondary" onclick="seedDemoDeal()">Load 1 Sample Client</button>
          <button type="button" class="btn btn-secondary" onclick="seedParallelClients()">Load 3 Clients (Parallel)</button>
        </div>
      </div>
    `;
    return;
  }

  container.innerHTML = state.deals
    .map((deal) => {
      const c = deal.counts || { total: 0, pending: 0, approved: 0, published: 0 };
      const isDraft = deal.status === "DRAFT";
      const checked = state.selectedParallelIds.has(deal.id) ? "checked" : "";
      const podTag = deal.pod_slot ? `<span class="pill pill-ink">POD ${deal.pod_slot}</span>` : "";

      const isPromo = deal.campaign_mode === "launch_promo";
      const primaryAction = isDraft
        ? `<button type="button" class="btn btn-primary btn-sm" onclick="prepareDealPitch('${deal.id}')">${isPromo ? "Launch Promo Sprint ($0)" : "Launch All 7 Depts ($0)"}</button>`
        : `<button type="button" class="btn btn-primary btn-sm" onclick="openMeeting('${deal.id}')">Open Deal Meeting (${c.total})</button>`;

      return `
        <article class="deal-card">
          <div class="deal-card-top">
            <div>
              <div class="deal-partner">${esc(deal.company_name)}</div>
              <h2 class="deal-card-title">${esc(deal.product_offering)}</h2>
            </div>
            ${formatStatusBadge(deal.status)}
          </div>
          <p class="deal-summary-text">${esc(deal.company_overview)}</p>
          <div class="platform-pills">
            ${podTag}
            <span class="pill">${isPromo ? "PROMO SPRINT" : "FULL AGENCY"}</span>
            <span class="pill">BUDGET: ${esc(formatMoney(deal.client_budget_usd))}</span>
            <span class="pill">TIME: ${esc(deal.campaign_timeline)}</span>
          </div>
          <div class="deal-card-meta">
            <span>Approved: <strong>${c.approved}/${c.total}</strong> &middot; Dispatched: <strong>${c.published}</strong></span>
            <span class="mono-val cost-zero">Agency Cost: $0.00</span>
          </div>
          <div class="deal-card-actions">
            ${primaryAction}
            <button type="button" class="btn btn-secondary btn-sm" onclick="openMeeting('${deal.id}')">Inspect</button>
            ${
              isDraft
                ? `<label class="select-draft-label">
                     <input type="checkbox" ${checked} onchange="toggleParallelSelect('${deal.id}', this.checked)" />
                     Parallel
                   </label>`
                : ""
            }
          </div>
        </article>
      `;
    })
    .join("");
}

function toggleParallelSelect(dealId, isChecked) {
  if (isChecked) {
    if (state.selectedParallelIds.size >= 4) {
      toast("COO Capacity Limit: Select up to 4 client companies in parallel.", "error");
      renderPipeline();
      return;
    }
    state.selectedParallelIds.add(dealId);
  } else {
    state.selectedParallelIds.delete(dealId);
  }
  renderPipeline();
}

function selectAllDraftsForParallel() {
  const drafts = state.deals.filter((d) => d.status === "DRAFT").slice(0, 4);
  state.selectedParallelIds = new Set(drafts.map((d) => d.id));
  renderPipeline();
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
        <p>Onboard a client company with 5 CEO inputs, then summon your 6 AI departments to present the full marketing campaign for your approval.</p>
        <button type="button" class="btn btn-primary" onclick="openDealModal()">+ Onboard Client Company</button>
      </div>
    `;
    return;
  }

  state.activeDealId = targetId;
  const res = await api(`/api/deals/${targetId}`);
  state.activeDeal = res.deal;
  renderMeetingRoom();
}

function matchesMeetingFilter(item, filter) {
  if (filter === "all") return true;
  if (filter === "strategy") return ["site_recon", "ops_timeline", "brand_creative", "strategy_cro"].includes(item.kind);
  if (filter === "promo_launch") return ["launch_hype", "community_promo", "pr_podcast_affiliate"].includes(item.kind);
  if (filter === "social") return ["social_thread", "social_post"].includes(item.kind);
  if (filter === "video") return item.kind === "video_promo";
  if (filter === "pr_influencer") return ["pr_press", "influencer_schedule"].includes(item.kind);
  if (filter === "geo_acq") return ["geo_seo", "paid_email", "analytics_ops"].includes(item.kind);
  return true;
}

function renderMeetingRoom() {
  const deal = state.activeDeal;
  const container = document.getElementById("meeting-container");
  if (!deal) return;

  const deliverables = deal.deliverables || [];
  const filtered = deliverables.filter((d) => matchesMeetingFilter(d, state.meetingFilter));
  const c = deal.counts || { total: 0, approved: 0, pending: 0, published: 0 };
  const isTerminated = deal.status === "TERMINATED";
  const isPromoSprint = deal.campaign_mode === "launch_promo";
  const modePill = isPromoSprint ? "LAUNCH PROMO SPRINT" : "FULL 7-DEPT AGENCY";

  const dealSwitcher = state.deals
    .map(
      (d) =>
        `<option value="${d.id}" ${d.id === deal.id ? "selected" : ""}>${d.pod_slot ? `[Pod ${d.pod_slot}] ` : ""}${esc(d.company_name)} — ${esc(d.product_offering.slice(0, 34))}</option>`
    )
    .join("");

  let ceoButtons = "";
  if (deal.status === "DRAFT") {
    ceoButtons = `
      <button type="button" class="btn btn-primary" id="btn-prepare-pitch" onclick="prepareDealPitch('${deal.id}')">
        Summon ${isPromoSprint ? "Launch Promotion Squad" : "All 7 Departments"} &amp; Render MP4s ($0)
      </button>
    `;
  } else if (deal.status === "AGENT_WORKING") {
    ceoButtons = `
      <button type="button" class="btn btn-primary" id="btn-prepare-pitch" onclick="prepareDealPitch('${deal.id}')">
        Retry / Run All 7 Departments ($0)
      </button>
    `;
  } else if (deal.status === "IN_MEETING") {
    ceoButtons = `
      <button type="button" class="btn btn-secondary" onclick="approveAll('${deal.id}')">Approve All (${c.total})</button>
      <button type="button" class="btn btn-approve" id="btn-activate-deal" onclick="activateDeal('${deal.id}')" ${c.approved === 0 ? "disabled" : ""}>
        CEO Sign-Off &amp; Activate Campaign (${c.approved} Approved)
      </button>
      <button type="button" class="btn btn-secondary" onclick="prepareDealPitch('${deal.id}')">Regenerate All</button>
    `;
  } else if (deal.status === "ACTIVE") {
    ceoButtons = `
      <button type="button" class="btn btn-approve" onclick="dispatchAllApproved('${deal.id}')">Dispatch All Approved Now</button>
      <button type="button" class="btn btn-amber" onclick="pauseDeal('${deal.id}')">Pause Campaign</button>
      <button type="button" class="btn btn-danger-outline" onclick="terminateDeal('${deal.id}')">Terminate Client</button>
    `;
  } else if (deal.status === "PAUSED") {
    ceoButtons = `
      <button type="button" class="btn btn-approve" onclick="activateDeal('${deal.id}')">Resume / Activate Campaign</button>
      <button type="button" class="btn btn-danger-outline" onclick="terminateDeal('${deal.id}')">Terminate Client</button>
    `;
  }

  const strat = deal.strategy || {};
  const strategyBlock =
    strat && strat.core_angle
      ? `
      <div class="strategy-brief">
        <div>
          <span class="eyebrow">STRATEGY &amp; CREATIVE BRIEF &middot; ${esc(strat.campaign_codename || "LAUNCH")} &middot; ${esc(strat.creative_qa_score || "")}</span>
          <p style="margin:8px 0 10px; font-weight:600; font-size:0.95rem;">${esc(strat.core_angle)}</p>
          <div class="eyebrow">BRAND NAME &amp; CREATIVE IDEAS (CREATIVE DIRECTOR AUTEUR)</div>
          <ul class="strategy-list">
            ${(strat.brand_creative_ideas || []).map((idea) => `<li>${esc(idea)}</li>`).join("")}
          </ul>
        </div>
        <div>
          <span class="eyebrow">CAMPAIGN ROLLOUT ACROSS ${esc(deal.campaign_timeline)} (LOCKED UNTIL CEO APPROVAL)</span>
          <ul class="strategy-list">
            ${(strat.rollout_cadence || []).map((r) => `<li>${esc(r)}</li>`).join("")}
          </ul>
          ${deal.ceo_notes ? `<div class="ceo-feedback-note"><strong>CEO Directive:</strong> ${esc(deal.ceo_notes)}</div>` : ""}
        </div>
      </div>
    `
      : "";

  const deliverablesHtml = !deliverables.length
    ? `
      <div class="empty-state">
        <h2>All 7 Departments Standing By for Your Command</h2>
        <p>This client company is in <strong>DRAFT</strong>. Click the button above to assign a Client Pod and have your 23 AI agents build the Website Recon audit, Promotion &amp; Launch kit, social strategy, brand ideas, PR, influencer schedule, GEO/SEO kit, and 9:16 MP4 videos.</p>
      </div>
    `
    : filtered.map((item) => renderDeliverableCard(deal, item, isTerminated)).join("");

  container.innerHTML = `
    <div class="meeting-header-card">
      <div class="meeting-header-top">
        <div style="flex:1; min-width:260px;">
          <span class="eyebrow">CLIENT DEAL MEETING &middot; ${deal.pod_slot ? `POD ${deal.pod_slot} OF 4` : "UNASSIGNED POD"} &middot; ${esc(deal.company_name)}</span>
          <h1 class="meeting-deal-title">${esc(deal.company_name)} &mdash; ${esc(deal.product_offering)}</h1>
          <p style="margin:6px 0 0; color:var(--text-secondary); max-width:760px;">${esc(deal.company_overview)}</p>
          <div class="intake-chips">
            <span class="pill pill-ink">${esc(modePill)}</span>
            <span class="pill">CLIENT BUDGET: ${esc(formatMoney(deal.client_budget_usd))}</span>
            <span class="pill">TIMEFRAME: ${esc(deal.campaign_timeline)}</span>
            ${deal.website_url ? `<span class="pill">URL: ${esc(deal.website_url)}</span>` : ""}
          </div>
        </div>
        <div style="display:flex; flex-direction:column; align-items:flex-end; gap:8px;">
          ${formatStatusBadge(deal.status)}
          <select id="meeting-deal-select" aria-label="Switch Client Company" style="min-width:255px;" onchange="openMeeting(this.value)">
            ${dealSwitcher}
          </select>
        </div>
      </div>

      <div class="meeting-command-bar">
        <div class="command-bar-left">${ceoButtons}</div>
        <div class="command-bar-right">
          <span class="mono-val">Approved: ${c.approved}/${c.total}</span>
          <span class="mono-val cost-zero">Agency Spend: $0.00</span>
        </div>
      </div>
    </div>

    ${strategyBlock}

    ${
      deliverables.length
        ? `
      <div class="filter-tabs">
        <button type="button" class="tab-btn ${state.meetingFilter === "all" ? "active" : ""}" onclick="setMeetingFilter('all')">All (${deliverables.length})</button>
        <button type="button" class="tab-btn ${state.meetingFilter === "promo_launch" ? "active" : ""}" onclick="setMeetingFilter('promo_launch')">Promotion &amp; Launch Squad</button>
        <button type="button" class="tab-btn ${state.meetingFilter === "strategy" ? "active" : ""}" onclick="setMeetingFilter('strategy')">Site Recon, Strategy &amp; Brand</button>
        <button type="button" class="tab-btn ${state.meetingFilter === "social" ? "active" : ""}" onclick="setMeetingFilter('social')">Social Posts</button>
        <button type="button" class="tab-btn ${state.meetingFilter === "video" ? "active" : ""}" onclick="setMeetingFilter('video')">Videos (MP4)</button>
        <button type="button" class="tab-btn ${state.meetingFilter === "pr_influencer" ? "active" : ""}" onclick="setMeetingFilter('pr_influencer')">PR &amp; Influencer Meetings</button>
        <button type="button" class="tab-btn ${state.meetingFilter === "geo_acq" ? "active" : ""}" onclick="setMeetingFilter('geo_acq')">GEO, SEO, Paid &amp; Analytics</button>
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
  const hashtags = (item.hashtags || []).map((h) => `<span class="hashtag">${esc(h)}</span>`).join("");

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
            <button type="button" class="btn btn-secondary btn-sm" onclick="copyDeliverable('${item.id}', true)">Copy Caption</button>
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
    contentHtml = `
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
      ? `<a class="btn btn-secondary btn-sm" href="${esc(item.share_intent_url)}" target="_blank" rel="noopener noreferrer">Open ${esc(item.platform.toUpperCase())} &rarr;</a>`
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
            <span class="pill pill-ink">${esc(item.department || "Agency")}</span>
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
          <button type="button" class="btn btn-secondary btn-sm" onclick="copyDeliverable('${item.id}')">Copy</button>
          ${shareLink}
          ${dispatchBtn}
        </div>
      </div>

      <div class="revision-drawer hidden" id="rev-box-${item.id}">
        <input type="text" id="rev-input-${item.id}" placeholder="Give your CEO revision directive to ${esc(item.agent_role)}..." />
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

// ---- Org Chart View ----

function renderOrgChart() {
  const container = document.getElementById("orgchart-grid");
  const depts = (state.overview && state.overview.departments) || [];
  if (!depts.length) return;

  container.innerHTML = depts
    .map(
      (dept) => `
      <section class="org-dept-panel">
        <div class="org-dept-header">
          <h2 class="org-dept-title">${esc(dept.name)}</h2>
          <span class="pill">Medium-Agency Equivalent: ${esc(dept.human_equivalent)}</span>
        </div>
        <div class="org-roles-grid">
          ${dept.roles
            .map(
              (r) => `
            <article class="org-role-card ${r.type === "human" ? "ceo-role" : ""}">
              <div class="roster-head">
                <strong>${esc(r.title)}</strong>
                <span class="pill ${r.type === "human" ? "" : "pill-ink"}">${esc(r.codename)} &middot; ${esc(r.cost)}</span>
              </div>
              <p class="roster-focus">${esc(r.description)}</p>
            </article>
          `
            )
            .join("")}
        </div>
      </section>
    `
    )
    .join("");
}

// ---- CEO Actions ----

async function seedDemoDeal() {
  try {
    const res = await api("/api/deals/seed-demo", { method: "POST" });
    toast("Sample client company onboarded in DRAFT. Launch when ready.", "success");
    await refreshAll();
    openMeeting(res.deal.id);
  } catch (err) {
    toast(err.message, "error");
  }
}

async function seedParallelClients() {
  try {
    const res = await api("/api/deals/seed-parallel-demo", { method: "POST" });
    state.selectedParallelIds = new Set((res.deals || []).map((d) => d.id));
    toast("Loaded 3 independent client companies! Click 'Run Parallel Pitch Now' to launch all 3 together.", "success");
    await refreshAll();
  } catch (err) {
    toast(err.message, "error");
  }
}

async function runParallelPitch() {
  const ids = Array.from(state.selectedParallelIds);
  if (!ids.length) {
    toast("Select 1 to 4 draft client companies first.", "error");
    return;
  }
  const btn = document.getElementById("btn-run-parallel");
  try {
    btn.disabled = true;
    btn.textContent = `Running ${ids.length} Client Pods in Parallel...`;
    toast(`COO assigned ${ids.length} parallel pods. All 6 departments preparing campaigns & MP4s at $0.00...`);
    const res = await api("/api/deals/prepare-parallel", {
      method: "POST",
      body: JSON.stringify({ deal_ids: ids }),
    });
    state.selectedParallelIds.clear();
    toast(`All ${res.deals.length} client Deal Meetings are ready for CEO review!`, "success");
    await refreshAll();
  } catch (err) {
    toast(err.message, "error");
    await refreshAll();
  } finally {
    if (btn) btn.textContent = "Run Parallel Pitch Now ($0)";
  }
}

async function prepareDealPitch(dealId) {
  try {
    toast("Summoning all 6 departments & rendering 9:16 MP4 promos at $0.00...");
    const btn = document.getElementById("btn-prepare-pitch");
    if (btn) {
      btn.disabled = true;
      btn.textContent = "All 6 Departments Working & Rendering Videos...";
    }
    const res = await api(`/api/deals/${dealId}/prepare-meeting`, { method: "POST" });
    state.activeDealId = dealId;
    state.activeDeal = res.deal;
    toast("Full-agency Deal Meeting ready! Review & approve deliverables as CEO.", "success");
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
    toast("Sending CEO directive back to owning department...");
    await api(`/api/deliverables/${id}/revise`, {
      method: "POST",
      body: JSON.stringify({ feedback }),
    });
    toast("Revised deliverable submitted back to Deal Meeting!", "success");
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
    toast("CEO Sign-Off recorded. Client campaign is now ACTIVE!", "success");
    await refreshAll();
  } catch (err) {
    toast(err.message, "error");
  }
}

async function pauseDeal(dealId) {
  try {
    await api(`/api/deals/${dealId}/pause`, { method: "POST" });
    toast("Client campaign paused by CEO command (pod freed).");
    await refreshAll();
  } catch (err) {
    toast(err.message, "error");
  }
}

async function terminateDeal(dealId) {
  try {
    await api(`/api/deals/${dealId}/terminate`, { method: "POST" });
    toast("Client engagement permanently terminated by CEO command.");
    await refreshAll();
  } catch (err) {
    toast(err.message, "error");
  }
}

async function dispatchDeliverable(id) {
  try {
    await api(`/api/deliverables/${id}/dispatch`, { method: "POST" });
    toast("Deliverable dispatched cleanly at $0.00 agency cost!", "success");
    await refreshAll();
    if (state.view === "queue") loadQueue();
  } catch (err) {
    toast(err.message, "error");
  }
}

async function dispatchAllApproved(dealId) {
  try {
    const res = await api(`/api/deals/${dealId}/dispatch-approved`, { method: "POST" });
    toast(`Dispatched ${res.dispatched_count} CEO-approved deliverable(s)!`, "success");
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
        body: JSON.stringify({ reason: "CEO resumed full agency operations." }),
      });
      toast("Agency operations resumed under CEO command.", "success");
    } else {
      await api("/api/ceo/kill-switch", {
        method: "POST",
        body: JSON.stringify({ reason: "Immediate global halt ordered by CEO." }),
      });
      toast("KILL SWITCH ACTIVATED: All campaigns paused & 18 AI agents frozen.", "error");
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

function copyDeliverable(id, captionOnly = false) {
  const deliverables = (state.activeDeal && state.activeDeal.deliverables) || [];
  const item = deliverables.find((d) => d.id === id);
  if (!item) return;
  const text = captionOnly ? ((item.metadata && item.metadata.caption) || item.body) : item.body;
  copyText(text || "");
}

// ---- Queue, Ledger, Config ----

async function loadQueue() {
  const container = document.getElementById("queue-list");
  const res = await api("/api/queue");
  const items = res.queue || [];
  if (!items.length) {
    container.innerHTML = `
      <div class="empty-state">
        <h2>No CEO-Approved Assets in Queue</h2>
        <p>Approve deliverables inside a client Deal Meeting and activate the campaign to unlock execution here.</p>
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
              ${item.pod_slot ? `<span class="pill pill-ink">POD ${item.pod_slot}</span>` : ""}
              <span class="pill">${esc(item.department || "Agency")}</span>
              <span class="pill">${esc(formatKindLabel(item.kind))}</span>
              ${formatStatusBadge(item.deal_status)}
              ${formatStatusBadge(item.publish_status)}
            </div>
            <strong>${esc(item.title)}</strong>
            <div class="hint-text">${esc(item.company_name || "")} &middot; Window: ${esc(item.scheduled_for || "On Command")}</div>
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
  const res = await api("/api/ledger?limit=120");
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

// ---- Client Intake Modal & Agent SCOUT Website Scanner ----

function openDealModal() {
  state.pendingRecon = null;
  document.getElementById("deal-website-url").value = "";
  const banner = document.getElementById("recon-result-banner");
  banner.classList.add("hidden");
  banner.innerHTML = "";
  document.getElementById("deal-modal").classList.remove("hidden");
  document.getElementById("deal-website-url").focus();
}

function closeDealModal() {
  document.getElementById("deal-modal").classList.add("hidden");
}

async function scanWebsiteWithScout() {
  const urlInput = document.getElementById("deal-website-url");
  const btn = document.getElementById("btn-scan-website");
  const banner = document.getElementById("recon-result-banner");
  const rawUrl = urlInput.value.trim();
  if (!rawUrl) {
    toast("Enter a website URL (e.g., https://example.com) for Agent SCOUT to scan.", "error");
    return;
  }
  try {
    btn.disabled = true;
    btn.textContent = "SCOUT Scanning...";
    const res = await api("/api/recon/scan", {
      method: "POST",
      body: JSON.stringify({ url: rawUrl }),
    });
    const recon = res.recon;
    state.pendingRecon = recon;

    // Auto-fill CEO form fields from live website recon
    document.getElementById("deal-company").value = recon.company_name || "";
    document.getElementById("deal-overview").value = recon.company_overview || "";
    document.getElementById("deal-product").value = recon.product_offering || "";
    if (recon.recommended_mode) {
      document.getElementById("deal-mode").value = recon.recommended_mode;
    }

    banner.innerHTML = `
      <strong>SCOUT Recon Complete:</strong> ${esc(recon.site_purpose)} &middot;
      <strong>Domain Age:</strong> ${esc((recon.domain_age && recon.domain_age.age_label) || "Unavailable")} &middot;
      <strong>GEO/SEO Score:</strong> ${esc(recon.geo_seo_score)}/100.
      Auto-filled Company, Overview &amp; Product below — review and click <strong>Onboard Client</strong>.
    `;
    banner.classList.remove("hidden");
    toast("Agent SCOUT scanned the website & auto-filled your client brief!", "success");
  } catch (err) {
    toast(err.message, "error");
  } finally {
    btn.disabled = false;
    btn.textContent = "Scan Website (SCOUT)";
  }
}

// ---- Bootstrap ----

document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.view));
  });

  document.getElementById("btn-open-new-deal").addEventListener("click", openDealModal);
  document.getElementById("btn-new-deal-inline").addEventListener("click", openDealModal);
  document.getElementById("btn-close-modal").addEventListener("click", closeDealModal);
  document.getElementById("btn-cancel-modal").addEventListener("click", closeDealModal);
  document.getElementById("btn-scan-website").addEventListener("click", scanWebsiteWithScout);
  document.getElementById("btn-seed-demo").addEventListener("click", seedDemoDeal);
  document.getElementById("btn-seed-parallel").addEventListener("click", seedParallelClients);
  document.getElementById("btn-select-all-drafts").addEventListener("click", selectAllDraftsForParallel);
  document.getElementById("btn-run-parallel").addEventListener("click", runParallelPitch);
  document.getElementById("btn-kill-switch").addEventListener("click", toggleKillSwitch);
  document.getElementById("btn-resume-banner").addEventListener("click", toggleKillSwitch);
  document.getElementById("btn-refresh-queue").addEventListener("click", loadQueue);
  document.getElementById("btn-refresh-ledger").addEventListener("click", loadLedger);

  document.getElementById("new-deal-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const form = e.target;
    const websiteUrl = document.getElementById("deal-website-url").value.trim();
    const payload = {
      company_name: form.company_name.value.trim(),
      company_overview: form.company_overview.value.trim(),
      product_offering: form.product_offering.value.trim(),
      client_budget_usd: Number(form.client_budget_usd.value || 0),
      campaign_timeline: form.campaign_timeline.value.trim() || "30 days",
      campaign_mode: form.campaign_mode.value || "full_marketing",
      website_url: websiteUrl,
      site_recon: state.pendingRecon || {},
      ceo_notes: form.ceo_notes.value.trim(),
    };
    try {
      const res = await api("/api/deals", { method: "POST", body: JSON.stringify(payload) });
      form.reset();
      state.pendingRecon = null;
      closeDealModal();
      toast(`Onboarded '${payload.company_name}' in DRAFT. Summon your agency when ready.`, "success");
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
