"use strict";

const state = {
  data: null,
  query: "",
};

const $ = (selector) => document.querySelector(selector);
const byId = (id) => document.getElementById(id);

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function label(value) {
  return String(value ?? "unknown").replaceAll("_", " ").replaceAll("-", " ");
}

function statusClass(value) {
  return `status-${String(value ?? "unknown").toLowerCase().replace(/[^a-z0-9_-]/g, "-")}`;
}

function statusPill(value) {
  return `<span class="status-pill ${statusClass(value)}">${escapeHtml(label(value))}</span>`;
}

function miniChip(value) {
  return `<span class="mini-chip">${escapeHtml(value)}</span>`;
}

function matchesQuery(...values) {
  if (!state.query) return true;
  const haystack = values.flat().filter(Boolean).join(" ").toLowerCase();
  return haystack.includes(state.query);
}

function renderMetrics(data) {
  const summary = data.summary;
  const metrics = [
    [summary.experiments_concluded, "Concluded experiments", `${summary.experiments_total} created`],
    [summary.runs_total, "Recorded runs", "Failed runs remain evidence"],
    [summary.evaluations_total, "Evaluations", "Separate records by evaluator"],
    [`${summary.capability_progress_average}%`, "Capability progress", `${summary.capabilities_total} tracked capabilities`],
    [summary.techniques_production_useful, "Production-useful techniques", `${summary.techniques_total} total candidates and techniques`],
    [summary.resources_total, "External resources", `${summary.resources_planned_test} selected for testing`],
    [summary.style_directions_total, "Style directions", `${summary.community_signals_total} community signals retained separately`],
    [`${summary.experiments_concluded}/${summary.manual_experiment_target}`, "Manual discovery target", `Do not platform before at least ${summary.manual_experiment_minimum}`],
  ];

  byId("metric-grid").innerHTML = metrics.map(([value, title, note]) => `
    <article class="metric-card">
      <strong>${escapeHtml(value)}</strong>
      <span>${escapeHtml(title)}</span>
      <em>${escapeHtml(note)}</em>
    </article>
  `).join("");
}

function renderExperiments(data) {
  const rows = data.experiments.filter((item) => matchesQuery(
    item.id, item.title, item.status, item.question, item.next_action, item.capability_ids, item.style_direction_ids
  ));
  byId("experiment-count").textContent = `${rows.length} shown`;
  byId("experiment-list").innerHTML = rows.map((item) => `
    <article class="experiment-card record-filterable">
      <span class="record-id">${escapeHtml(item.id)}</span>
      <div>
        <h3>${escapeHtml(item.title)}</h3>
        <p>${escapeHtml(item.question)}</p>
        <p class="next-action"><strong>Next:</strong> ${escapeHtml(item.next_action)}</p>
      </div>
      <div class="record-stats">
        ${miniChip(`${item.run_count} runs`)}
        ${miniChip(`${item.evaluation_count} reviews`)}
        ${item.benchmark_id ? miniChip(item.benchmark_id) : ""}
        ${(item.capability_ids || []).slice(0, 3).map(miniChip).join("")}
        ${(item.style_direction_ids || []).slice(0, 4).map(miniChip).join("")}
      </div>
      ${statusPill(item.verdict || item.status)}
    </article>
  `).join("");
  return rows.length;
}

function renderCapabilities(data) {
  const rows = data.capabilities.filter((item) => matchesQuery(
    item.id, item.name, item.track, item.status, item.next_action
  ));
  byId("capability-grid").innerHTML = rows.map((item) => `
    <article class="capability-card record-filterable">
      <div class="card-topline">
        <div>
          <span class="record-id">${escapeHtml(item.id)}</span>
          <h3>${escapeHtml(item.name)}</h3>
        </div>
        ${statusPill(item.status)}
      </div>
      <p>${escapeHtml(label(item.track))}</p>
      <p class="next-action"><strong>Next:</strong> ${escapeHtml(item.next_action)}</p>
      <div class="progress-track" role="img" aria-label="${escapeHtml(item.name)} progress ${item.progress} percent">
        <div class="progress-fill" style="width: ${Math.max(0, Math.min(100, item.progress))}%"></div>
      </div>
      <div class="progress-meta">
        <span>${item.progress}% state marker</span>
        <span>${item.evidence_count} linked experiment${item.evidence_count === 1 ? "" : "s"}</span>
      </div>
    </article>
  `).join("");
  return rows.length;
}

function renderCurriculum(data) {
  const rows = data.curriculum.filter((item) => matchesQuery(
    item.sequence, item.title, item.question, item.status, item.capability_ids
  ));
  byId("curriculum-list").innerHTML = rows.map((item) => `
    <article class="curriculum-item record-filterable">
      <div class="curriculum-number">${String(item.sequence).padStart(2, "0")}</div>
      <div>
        <div class="card-topline">
          <h3>${escapeHtml(item.title)}</h3>
          ${statusPill(item.status)}
        </div>
        <p>${escapeHtml(item.question)}</p>
        <div class="record-stats">${(item.capability_ids || []).map(miniChip).join("")}</div>
      </div>
    </article>
  `).join("");
  return rows.length;
}

function renderResources(data) {
  const rows = data.resources.filter((item) => matchesQuery(
    item.id, item.name, item.category, item.resource_type, item.status, item.summary,
    item.roles, item.modalities, item.delivery, item.license_classification
  ));
  byId("resource-count").textContent = `${rows.length} shown`;
  byId("resource-grid").innerHTML = rows.map((item) => `
    <article class="resource-card record-filterable">
      <div class="card-topline">
        <div>
          <span class="record-id">${escapeHtml(item.id)}</span>
          <h4>${escapeHtml(item.name)}</h4>
        </div>
        ${statusPill(item.status)}
      </div>
      <p>${escapeHtml(item.summary)}</p>
      <div class="record-stats">
        ${miniChip(label(item.category))}
        ${miniChip(label(item.resource_type))}
        ${miniChip(item.local_execution ? "local capable" : "external runtime")}
        ${item.api_available ? miniChip("API") : ""}
      </div>
      <div class="resource-meta">
        <span>${escapeHtml(label(item.license_classification))}</span>
        <span>${item.license_review_required ? "license review required" : "license recorded"}</span>
      </div>
    </article>
  `).join("");
  return rows.length;
}

function renderStyleDirections(data) {
  const rows = data.style_directions.filter((item) => matchesQuery(
    item.id, item.name, item.status, item.summary, item.source_resource_ids,
    item.applicable_outputs, item.visual_traits, item.avoid, item.linked_experiment_ids
  ));
  byId("style-direction-count").textContent = `${rows.length} shown`;
  byId("style-direction-grid").innerHTML = rows.map((item) => `
    <article class="direction-card record-filterable">
      <div class="card-topline">
        <div>
          <span class="record-id">${escapeHtml(item.id)}</span>
          <h4>${escapeHtml(item.name)}</h4>
        </div>
        ${statusPill(item.status)}
      </div>
      <p>${escapeHtml(item.summary)}</p>
      <div class="record-stats">
        ${(item.source_resource_ids || []).map(miniChip).join("")}
        ${(item.applicable_outputs || []).slice(0, 3).map(miniChip).join("")}
      </div>
      <div class="resource-meta">
        <span>capture ${escapeHtml(label(item.reference_capture_status))}</span>
        <span>motion ${escapeHtml(item.motion_intensity)}</span>
      </div>
    </article>
  `).join("");
  return rows.length;
}

function renderTechniques(data) {
  const rows = data.techniques.filter((item) => matchesQuery(
    item.id, item.title, item.status, item.principle
  ));
  byId("technique-count").textContent = `${rows.length} shown`;
  byId("technique-list").innerHTML = rows.map((item) => `
    <article class="record-row record-filterable">
      <span class="record-id">${escapeHtml(item.id)}</span>
      <div>
        <h4>${escapeHtml(item.title)}</h4>
        <p>${escapeHtml(item.principle)}</p>
        <p>${item.experiment_count} concluded evidence link${item.experiment_count === 1 ? "" : "s"}</p>
      </div>
      ${statusPill(item.status)}
    </article>
  `).join("");
  return rows.length;
}

function renderBenchmarks(data) {
  const rows = data.benchmarks.filter((item) => matchesQuery(
    item.id, item.title, item.status, item.capability_ids
  ));
  byId("benchmark-count").textContent = `${rows.length} shown`;
  byId("benchmark-list").innerHTML = rows.map((item) => `
    <article class="record-row record-filterable">
      <span class="record-id">${escapeHtml(item.id)}</span>
      <div>
        <h4>${escapeHtml(item.title)}</h4>
        <p>Version ${escapeHtml(item.version)}. Fixed inputs ${item.fixed_inputs_ready ? "ready" : "not yet frozen"}.</p>
      </div>
      ${statusPill(item.status)}
    </article>
  `).join("");
  return rows.length;
}

function renderIntegrations(data) {
  byId("integration-list").innerHTML = data.integrations.map((item) => `
    <article class="integration-record">
      <strong>${escapeHtml(item.name)}</strong>
      <p>${escapeHtml(item.role)}</p>
      <div class="integration-meta">
        ${miniChip(item.mode)}
        ${miniChip(item.status)}
      </div>
    </article>
  `).join("");

  const names = {
    model_notes: "Model notes",
    tool_notes: "Tool notes",
    workflow_notes: "Workflows",
    failure_mode_notes: "Failure modes",
    decisions: "Decisions",
  };
  byId("knowledge-counts").innerHTML = Object.entries(data.knowledge_counts).map(([key, value]) => `
    <div class="knowledge-count">
      <strong>${value}</strong>
      <span>${escapeHtml(names[key] || label(key))}</span>
    </div>
  `).join("");
}

function render() {
  if (!state.data) return;
  const data = state.data;
  byId("lab-name").textContent = data.lab.name;
  byId("lab-phase").textContent = label(data.lab.phase);
  byId("last-updated").textContent = `Repository updated ${data.lab.last_updated}`;
  byId("footer-version").textContent = `v${data.lab.version}`;

  renderMetrics(data);
  const visibleCounts = [
    renderExperiments(data),
    renderCapabilities(data),
    renderCurriculum(data),
    renderResources(data),
    renderStyleDirections(data),
    renderTechniques(data),
    renderBenchmarks(data),
  ];
  renderIntegrations(data);

  byId("no-results").hidden = visibleCounts.some((count) => count > 0);
}

async function loadData() {
  try {
    const response = await fetch("data/index.json", { cache: "no-store" });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    state.data = await response.json();
    render();
  } catch (error) {
    console.error(error);
    byId("load-error").hidden = false;
  }
}

byId("record-filter").addEventListener("input", (event) => {
  state.query = event.target.value.trim().toLowerCase();
  render();
});

loadData();
