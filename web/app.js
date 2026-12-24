// Author: Victor Ibhafidon
// Date: 24 December 2026
// Purpose: Wattline dashboard behaviour over simulated seed data, mirroring server policy rules.
// Connections: Reads web/data.json from scripts/generate_seed.py; policy logic mirrors src/wattline/policy.py.
"use strict";

const TITLES = {
  overview: ["Overview", "Fleet energy, idle capacity and control state"],
  fleet: ["Fleet", "Every GPU, workload, cap and measurement state"],
  attribution: ["Attribution and cost", "Workload and tenant energy, tariff cost, estimated carbon"],
  recommendations: ["Recommendations", "Exception queue with estimated effects and methods"],
  policy: ["Policy and control", "Administrator envelopes, canary trials, guardrails and rollback"],
  budgets: ["Budgets and alerts", "Energy ceilings per tenant, rack and cluster, alerts that never take control action"],
  benchmark: ["Benchmark", "Before and after energy, throughput and latency on the same workload"],
  audit: ["Audit", "Authorisation and outcome for every action"],
};
const state = { data: null, audit: [], caps: {}, priorCaps: {}, policy: null, recStatus: {}, budgets: [], alerts: [], acked: {} };
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

function audit(actor, action, subject, detail, outcome) {
  state.audit.unshift({ time: new Date().toLocaleTimeString("en-GB"), actor, action, subject, detail, outcome });
  renderAudit();
}

function switchView(name) {
  document.querySelectorAll(".nav").forEach((b) => b.classList.toggle("active", b.dataset.view === name));
  document.querySelectorAll(".view").forEach((v) => v.classList.toggle("active", v.id === `view-${name}`));
  $("view-title").textContent = TITLES[name][0];
  $("view-subtitle").textContent = TITLES[name][1];
}

function kpi(label, value, note) {
  return `<div class="kpi"><div class="label">${label}</div><div class="value">${value}</div><div class="note">${note}</div></div>`;
}

function renderOverview() {
  const o = state.data.overview;
  $("kpis").innerHTML = [
    kpi("Fleet power", `${o.avg_power_kw} kW`, `${o.gpus} GPUs across ${o.racks} racks, simulated`),
    kpi("Energy, window", `${o.energy_kwh_window} kWh`, o.energy_basis),
    kpi("Idle GPUs", o.idle_gpus, `${o.idle_power_kw} kW allocated but idle`),
    kpi("Protected workloads", o.protected_workloads, `of ${o.workloads} workloads, never capped`),
  ].join("");
  document.querySelector("#rack-table tbody").innerHTML = o.racks_detail.map((r) =>
    `<tr><td>${esc(r.rack_id)}</td><td>${esc(r.model)}</td><td>${r.gpus}</td><td>${r.avg_power_kw} kW</td><td>${r.avg_utilisation_pct}%</td></tr>`).join("");
  drawChart(o.series_kw);
}

function drawChart(series) {
  const canvas = $("power-chart");
  const ratio = window.devicePixelRatio || 1;
  const width = canvas.clientWidth || 640, height = 220;
  canvas.width = width * ratio; canvas.height = height * ratio;
  const ctx = canvas.getContext("2d");
  ctx.scale(ratio, ratio);
  const min = Math.min(...series) * 0.98, max = Math.max(...series) * 1.02;
  const x = (i) => 34 + (i / (series.length - 1)) * (width - 46);
  const y = (v) => height - 26 - ((v - min) / (max - min)) * (height - 48);
  ctx.strokeStyle = "#D9DEEA"; ctx.fillStyle = "#5A657D"; ctx.font = "12px Segoe UI, Arial";
  [min, (min + max) / 2, max].forEach((v) => {
    ctx.beginPath(); ctx.moveTo(34, y(v)); ctx.lineTo(width - 12, y(v)); ctx.stroke();
    ctx.fillText(v.toFixed(1), 2, y(v) + 4);
  });
  ctx.beginPath();
  series.forEach((v, i) => (i ? ctx.lineTo(x(i), y(v)) : ctx.moveTo(x(i), y(v))));
  ctx.strokeStyle = "#0B6E77"; ctx.lineWidth = 2.5; ctx.stroke();
  ctx.lineTo(x(series.length - 1), height - 26); ctx.lineTo(x(0), height - 26); ctx.closePath();
  ctx.fillStyle = "rgba(25,206,218,.22)"; ctx.fill();
  ctx.fillStyle = "#5A657D"; ctx.fillText("kW, simulated hour", 34, 16);
}

function gpuState(g) {
  if (g.protected) return ["protected", "Protected"];
  if (g.avg_utilisation_pct < 10) return ["idle", "Idle"];
  if (g.avg_utilisation_pct > 85 && g.avg_power_w >= state.caps[g.gpu_id] * 0.98) return ["saturated", "Saturated"];
  return ["", "Running"];
}

function renderFleet() {
  const query = $("fleet-search").value.toLowerCase();
  const filter = $("fleet-filter").value;
  const rows = state.data.fleet.filter((g) =>
    (!filter || g.workload_class === filter) &&
    (!query || `${g.gpu_id} ${g.node_id} ${g.workload_id}`.toLowerCase().includes(query)));
  $("fleet-count").textContent = `${rows.length} of ${state.data.fleet.length} GPUs shown. Energy is a counter delta on simulated counters.`;
  document.querySelector("#fleet-table tbody").innerHTML = rows.map((g) => {
    const [cls, label] = gpuState(g);
    return `<tr><td>${esc(g.gpu_id)}</td><td>${esc(g.rack_id)}</td><td>${esc(g.workload_id || "-")}</td>` +
      `<td>${esc(g.workload_class.replaceAll("_", " "))}</td><td>${g.avg_power_w}W</td>` +
      `<td>${g.avg_utilisation_pct}%</td><td>${state.caps[g.gpu_id]}W</td><td>${g.energy_kwh} kWh</td>` +
      `<td class="state ${cls}">${label}</td></tr>`;
  }).join("") || `<tr><td colspan="9">No GPUs match. Clear the search or filter.</td></tr>`;
}


function renderAttribution() {
  const a = state.data.attribution;
  const tenant = $("tenant-filter").value;
  const price = Math.max(0, Number($("tariff-price").value) || 0);
  const pue = Math.max(1, Number($("tariff-pue").value) || 1);
  const rows = a.workloads.filter((w) => !tenant || w.tenant_id === tenant);
  const kwh = rows.reduce((sum, w) => sum + w.kwh, 0);
  const cost = kwh * pue * price;
  const carbon = rows.reduce((sum, w) => sum + w.carbon_kg, 0);
  $("attribution-kpis").innerHTML = [
    kpi("Energy, window", `${kwh.toFixed(2)} kWh`, tenant ? `attributed to ${tenant}, simulated` : "fleet counter delta, simulated counters"),
    kpi("Tariff cost", `GBP ${cost.toFixed(2)}`, `at GBP ${price.toFixed(2)}/kWh, PUE ${pue}, illustrative tariff`),
    kpi("Carbon", `${carbon.toFixed(2)} kg`, "estimated, sourced factor in report"),
    kpi("Idle energy", `${a.idle.kwh} kWh`, "visible, not allocated to tenants"),
  ].join("");
  $("attribution-note").textContent = a.basis_note + " Tariff inputs recompute cost live; energy and carbon do not change.";
  document.querySelector("#attribution-table tbody").innerHTML = rows.map((w) =>
    `<tr><td>${esc(w.workload_id)}${w.protected ? " (protected)" : ""}</td><td>${esc(w.tenant_id)}</td>` +
    `<td>${esc(w.workload_class.replaceAll("_", " "))}</td><td>${w.gpus}</td><td>${w.kwh} kWh</td>` +
    `<td>${w.share_of_fleet_pct}%</td><td>GBP ${(w.kwh * pue * price).toFixed(2)}</td>` +
    `<td>${w.carbon_kg} kg</td><td><span class="tag attributed">Attributed</span></td>` +
    `<td class="receipt">${w.receipt ? `${w.receipt.joules.toLocaleString("en-GB")} J · ${esc(w.receipt.method)} · Carbon factor ${w.receipt.carbon_provenance.factor_kg_per_kwh} kg/kWh, ${esc(w.receipt.carbon_provenance.source)}` : "receipt unavailable"}</td></tr>`).join("") ||
    `<tr><td colspan="10">No workloads for this tenant.</td></tr>`;
  $("idle-note").textContent = `Idle: ${a.idle.kwh} kWh. ${a.idle.method}. ${a.idle.note}`;
  const tenants = a.tenants.filter((x) => !tenant || x.tenant_id === tenant);
  document.querySelector("#tenant-table tbody").innerHTML = tenants.map((x) =>
    `<tr><td>${esc(x.tenant_id)}</td><td>${x.workloads}</td><td>${x.gpus}</td>` +
    `<td>${x.kwh} kWh</td><td>GBP ${(x.kwh * pue * price).toFixed(2)}</td><td>${x.carbon_kg} kg</td></tr>`).join("");
}

function renderRecommendations() {
  const recs = state.data.recommendations;
  $("rec-count").textContent = recs.filter((r) => !state.recStatus[r.rec_id]).length;
  $("rec-list").innerHTML = recs.slice(0, 30).map((r) => {
    const status = state.recStatus[r.rec_id];
    return `<div class="rec"><div class="rec-head"><h3>${esc(r.title)}</h3>` +
      `<span class="tag estimated">Estimated</span></div>` +
      `<p>${esc(r.detail)}</p>` +
      `<p class="meta">Subject ${esc(r.subject)} · Estimated saving ${r.estimated_saving_kwh_per_day} kWh/day · Method: ${esc(r.method)} · Risk: ${esc(r.risk)}</p>` +
      `<p class="meta">Confidence ${r.confidence_pct}% (${esc(r.confidence_basis)}) · Forecast saving ${r.forecast_saving_kwh_per_day_low} to ${r.forecast_saving_kwh_per_day_high} kWh/day, ${esc(r.forecast_basis)} · Rack ${esc(r.rack_id)} ${r.rack_power_kw} kW of ${r.rack_ceiling_kw} kW ceiling, headroom ${r.rack_headroom_kw} kW · Rollback guardrail: ${esc(r.rollback_guardrail)}</p>` +
      (status ? `<p class="meta"><strong>${esc(status)}</strong></p>` :
        `<div class="button-row"><button data-rec="${esc(r.rec_id)}" data-decision="Approved for canary planning">Approve</button>` +
        `<button data-rec="${esc(r.rec_id)}" data-decision="Dismissed">Dismiss</button></div>`) + `</div>`;
  }).join("");
  document.querySelectorAll("[data-rec]").forEach((b) => b.addEventListener("click", () => {
    if ($("role").value === "viewer") { alert("Viewer role cannot decide recommendations. Switch role to operator or admin."); return; }
    state.recStatus[b.dataset.rec] = b.dataset.decision;
    audit($("role").value, "recommendation_decision", b.dataset.rec, b.dataset.decision, "recorded");
    renderRecommendations();
  }));
}

function renderPolicy() {
  const p = state.policy;
  $("policy-mode").value = p.mode;
  $("min-cap").value = p.min_cap_w; $("max-cap").value = p.max_cap_w; $("step").value = p.max_step_w;
  $("control-enabled").checked = p.enabled;
  syncPolicyOutputs();
  $("side-mode").textContent = p.mode.replaceAll("_", " ");
  $("side-mode-note").textContent = p.enabled ? "Control enabled for canary scope." : "Control disabled. Deny by default.";
  $("canary-note").textContent = `Canary scope: ${p.canary_gpu_ids.length} GPUs. Envelope version ${p.version}. ` +
    "Apply mirrors the server policy checks and acts on the simulated actuator only.";
  $("canary-gpu").innerHTML = p.canary_gpu_ids.map((id) =>
    `<option value="${esc(id)}">${esc(id)} (cap ${state.caps[id]}W)</option>`).join("");
}

function syncPolicyOutputs() {
  $("min-cap-out").textContent = `${$("min-cap").value}W`;
  $("max-cap-out").textContent = `${$("max-cap").value}W`;
  $("step-out").textContent = `${$("step").value}W`;
}

function savePolicy() {
  const result = $("policy-result");
  if ($("role").value !== "admin") {
    result.className = "result denied";
    result.textContent = "Denied: saving an envelope requires the admin role.";
    audit($("role").value, "policy_update_denied", "cluster-lon-1", "admin role required", "denied");
    return;
  }
  if (Number($("min-cap").value) > Number($("max-cap").value)) {
    result.className = "result denied";
    result.textContent = "Denied: minimum cap cannot exceed maximum cap.";
    return;
  }
  state.policy = { ...state.policy, mode: $("policy-mode").value,
    min_cap_w: Number($("min-cap").value), max_cap_w: Number($("max-cap").value),
    max_step_w: Number($("step").value), enabled: $("control-enabled").checked,
    version: state.policy.version + 1 };
  result.className = "result ok";
  result.textContent = `Envelope saved, version ${state.policy.version}. Mode ${state.policy.mode}, control ${state.policy.enabled ? "enabled" : "disabled"}.`;
  audit("admin", "policy_updated", "cluster-lon-1", result.textContent, "applied");
  renderPolicy();
}

function applyCap() {
  const gpuId = $("canary-gpu").value;
  const proposed = Number($("proposed-cap").value);
  const current = state.caps[gpuId];
  const p = state.policy;
  const gpu = state.data.fleet.find((g) => g.gpu_id === gpuId);
  const reasons = [];
  if ($("role").value !== "admin") reasons.push("admin role required");
  if (!p.enabled) reasons.push("envelope disabled: control is off until an administrator enables it");
  if (["observe", "recommend"].includes(p.mode)) reasons.push(`mode ${p.mode} never applies caps`);
  if (p.mode === "approve_then_apply" && !$("approved").checked) reasons.push("approval required");
  if (gpu.protected) reasons.push("protected workload is never capped");
  if (proposed < p.min_cap_w || proposed > p.max_cap_w) reasons.push(`outside envelope ${p.min_cap_w} to ${p.max_cap_w}W`);
  if (Math.abs(proposed - current) > p.max_step_w) reasons.push(`step exceeds ${p.max_step_w}W maximum`);
  const result = $("control-result");
  if (reasons.length) {
    result.className = "result denied";
    result.textContent = `Denied: ${reasons.join("; ")}.`;
    audit($("role").value, "cap_change_denied", gpuId, reasons.join("; "), "denied");
    return;
  }
  state.priorCaps[gpuId] = current;
  state.caps[gpuId] = proposed;
  result.className = "result ok";
  result.textContent = `Applied on simulated actuator: ${gpuId} cap ${current}W to ${proposed}W inside envelope version ${p.version}. Guardrails armed.`;
  audit("admin", "cap_applied", gpuId, `${current}W to ${proposed}W`, "applied");
  renderPolicy(); renderFleet();
}

function rollback(kind) {
  const gpuId = $("canary-gpu").value;
  const gpu = state.data.fleet.find((g) => g.gpu_id === gpuId);
  const target = state.priorCaps[gpuId] ?? gpu.cap_w;
  const current = state.caps[gpuId];
  state.caps[gpuId] = target;
  const result = $("control-result");
  result.className = "result ok";
  result.textContent = kind === "breach"
    ? `Guardrail breach simulated (p95 latency regression over 2 percent). Automatic rollback: ${gpuId} cap ${current}W to ${target}W.`
    : `Manual rollback: ${gpuId} cap ${current}W to ${target}W.`;
  audit(kind === "breach" ? "guardrail" : $("role").value,
    kind === "breach" ? "automatic_rollback" : "manual_rollback", gpuId,
    `${current}W to ${target}W`, "rolled_back");
  renderPolicy(); renderFleet();
}


function budgetStatusTag(status) {
  const cls = status === "breached" ? "unavailable" : status === "within_budget" ? "measured" : "estimated";
  return `<span class="tag ${cls}">${esc(status.replaceAll("_", " "))}</span>`;
}

function renderBudgets() {
  const budgets = state.budgets;
  const open = state.alerts.filter((a) => !a.acknowledged && !state.acked[a.alert_id]);
  $("alert-count").textContent = open.length;
  $("budget-kpis").innerHTML = [
    kpi("Budgets", budgets.length, "tenant, rack and cluster, simulated window"),
    kpi("Warnings and breaches", budgets.filter((b) => b.status !== "within_budget").length, "alerts notify only, no control action"),
    kpi("Open alerts", open.length, "acknowledge as operator or admin"),
    kpi("Evidence pack", "SHA-256", "manifest hash, basis labels intact"),
  ].join("");
  $("budget-note").textContent = state.data.budgets.note + " Projection basis: estimated, linear extrapolation with the method on each row in the API.";
  document.querySelector("#budget-table tbody").innerHTML = budgets.map((b) =>
    `<tr><td>${esc(b.scope_type)} ${esc(b.scope_id)}</td><td>${esc(b.period)}</td>` +
    `<td>${b.used_kwh} kWh</td><td>${b.limit_kwh} kWh</td>` +
    `<td><div class="budget-bar"><span style="width:${Math.min(100, b.pct_used)}%"></span></div>${b.pct_used}%</td>` +
    `<td>${b.headroom_kwh} kWh</td><td>${b.projected_kwh} kWh</td>` +
    `<td>${budgetStatusTag(b.status)}</td><td>${esc(b.basis)}</td></tr>`).join("") ||
    `<tr><td colspan="9">No budgets yet. Save one as admin.</td></tr>`;
  $("alert-list").innerHTML = state.alerts.map((a) => {
    const acked = a.acknowledged || state.acked[a.alert_id];
    return `<div class="rec"><div class="rec-head"><h3>${esc(a.severity)}: ${esc(a.scope_type)} ${esc(a.scope_id)}</h3>` +
      budgetStatusTag(a.status) + `</div><p>${esc(a.detail)}</p>` +
      (acked ? `<p class="meta"><strong>Acknowledged</strong></p>` :
        `<div class="button-row"><button data-ack="${esc(a.alert_id)}">Acknowledge</button></div>`) + `</div>`;
  }).join("") || `<p class="card-note">No alerts. Every budget is inside its warning line.</p>`;
  document.querySelectorAll("[data-ack]").forEach((b) => b.addEventListener("click", () => {
    if ($("role").value === "viewer") { alert("Viewer role cannot acknowledge alerts. Switch role to operator or admin."); return; }
    state.acked[b.dataset.ack] = true;
    audit($("role").value, "alert_acknowledged", b.dataset.ack, "acknowledged in dashboard session", "recorded");
    renderBudgets();
  }));
  const evidence = state.data.evidence;
  if (evidence) {
    $("evidence-note").textContent = `Evidence pack manifest SHA-256 ${evidence.manifest.sha256.slice(0, 16)}... ` +
      `${evidence.manifest.data_label}`;
  }
  syncBudgetScopes();
}

function syncBudgetScopes() {
  const type = $("budget-scope-type").value;
  const scopes = [...new Set(state.budgets.filter((b) => b.scope_type === type).map((b) => b.scope_id))].sort();
  const current = $("budget-scope-id").value;
  $("budget-scope-id").innerHTML = scopes.map((s) => `<option value="${esc(s)}">${esc(s)}</option>`).join("");
  if (scopes.includes(current)) $("budget-scope-id").value = current;
}

function saveBudget() {
  const result = $("budget-result");
  if ($("role").value !== "admin") {
    result.className = "result denied";
    result.textContent = "Denied: saving a budget requires the admin role.";
    audit($("role").value, "budget_save_denied", $("budget-scope-id").value, "admin role required", "denied");
    return;
  }
  const limit = Number($("budget-limit").value);
  if (!(limit > 0)) {
    result.className = "result denied";
    result.textContent = "Denied: limit must be a positive number of kWh.";
    return;
  }
  const type = $("budget-scope-type").value, scope = $("budget-scope-id").value;
  const existing = state.budgets.find((b) => b.scope_type === type && b.scope_id === scope);
  const used = existing ? existing.used_kwh : 0;
  const pct = Math.round(used / limit * 10000) / 100;
  const status = pct >= 100 ? "breached" : pct >= 80 ? "warning" : "within_budget";
  const row = { budget_id: `budget-${type}-${scope}`, scope_type: type, scope_id: scope,
    period: "hour", limit_kwh: limit, used_kwh: used, pct_used: pct,
    headroom_kwh: Math.round((limit - used) * 10000) / 10000,
    projected_kwh: used, status, basis: existing ? existing.basis : "attributed_share_of_measured" };
  state.budgets = state.budgets.filter((b) => b.budget_id !== row.budget_id).concat(row);
  result.className = "result ok";
  result.textContent = `Budget saved: ${type} ${scope} limit ${limit} kWh per hour, ${pct}% used, status ${status}.`;
  audit("admin", "budget_saved", row.budget_id, result.textContent, "applied");
  renderBudgets();
}

function download(name, text, type) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const link = document.createElement("a");
  link.href = url; link.download = name; link.click();
  URL.revokeObjectURL(url);
}

function exportEvidence(kind) {
  const result = $("export-result");
  if ($("role").value === "viewer") {
    result.className = "result denied";
    result.textContent = "Denied: evidence export requires the operator role.";
    audit("viewer", "evidence_export_denied", kind, "operator role required", "denied");
    return;
  }
  if (kind === "json") {
    download("wattline-evidence-pack.json", JSON.stringify(state.data.evidence, null, 2), "application/json");
  } else if (kind === "attribution") {
    const rows = [["workload_id", "tenant_id", "kwh", "cost_gbp", "carbon_kg_estimated", "basis", "simulated"]];
    state.data.attribution.workloads.forEach((w) => rows.push(
      [w.workload_id, w.tenant_id, w.kwh, w.cost_gbp, w.carbon_kg, w.receipt ? w.receipt.basis : "attributed", "true"]));
    download("wattline-attribution.csv", rows.map((r) => r.join(",")).join("\n"), "text/csv");
  } else {
    const rows = [["budget_id", "scope_type", "scope_id", "limit_kwh", "used_kwh", "pct_used", "status", "basis", "simulated"]];
    state.budgets.forEach((b) => rows.push(
      [b.budget_id, b.scope_type, b.scope_id, b.limit_kwh, b.used_kwh, b.pct_used, b.status, b.basis, "true"]));
    download("wattline-budgets.csv", rows.map((r) => r.join(",")).join("\n"), "text/csv");
  }
  result.className = "result ok";
  result.textContent = `Exported ${kind} evidence with basis labels and simulated marking intact.`;
  audit($("role").value, "evidence_exported", kind, "basis labels intact", "recorded");
}

function renderSavedRuns() {
  const runs = (state.data.benchmark_runs && state.data.benchmark_runs.runs) || [];
  document.querySelector("#saved-runs-table tbody").innerHTML = runs.map((r) =>
    `<tr><td>${esc(r.run_id)}</td><td>${esc(r.kind)}</td><td>${esc(r.actor)}</td>` +
    `<td>${esc(JSON.stringify(r.params))}</td><td>${r.simulated ? "Yes, simulated" : "No"}</td></tr>`).join("") ||
    `<tr><td colspan="5">No saved runs yet. Run a benchmark through the API.</td></tr>`;
}

function renderBenchmark() {
  const b = state.data.benchmark;
  $("benchmark-note").textContent = `${b.note} Basis: ${b.basis}. Three repetitions, alternating A/B order, warm-up excluded.`;
  document.querySelector("#benchmark-table tbody").innerHTML = [b.baseline, b.trial].map((r) =>
    `<tr><td>${esc(r.label)}</td><td>${r.cap_w}W</td><td>${r.energy_kwh} kWh</td>` +
    `<td>${r.throughput_tokens_s} tokens/s</td><td>${r.p95_latency_ms} ms</td><td>${r.joules_per_token}</td></tr>`).join("");
  $("benchmark-kpis").innerHTML = [
    kpi("Energy change", `${b.energy_saving_pct}%`, "saving at trial cap, simulated"),
    kpi("Throughput change", `${b.throughput_change_pct}%`, "trade-off shown, not hidden"),
    kpi("p95 latency change", `${b.p95_latency_change_pct}%`, "guardrail tolerance is 2 percent"),
  ].join("");
  renderReplay();
  renderSavedRuns();
}

function renderReplay() {
  const r = state.data.replay;
  if (!r) return;
  $("replay-note").textContent =
    `Identical simulated traffic replayed twice on ${r.gpus} simulated GPUs over ${r.minutes} minutes. ` +
    `Circuit ceiling ${r.ceiling_kw} kW. Basis: ${r.basis}. Method: ${r.method}.`;
  document.querySelector("#replay-table tbody").innerHTML =
    [["Baseline, device maximum cap", r.baseline], ["Wattline policy, ceiling held", r.policy]].map(([label, a]) =>
      `<tr><td>${esc(label)}</td><td>${a.energy_kwh} kWh</td><td>${a.tokens.toLocaleString("en-GB")}</td>` +
      `<td>${a.tokens_per_second}</td><td>${a.tokens_per_joule}</td>` +
      `<td>${a.time_over_ceiling_minutes} min (${a.time_over_ceiling_pct}%)</td><td>${a.peak_kw} kW</td></tr>`).join("");
  $("replay-kpis").innerHTML = [
    kpi("Energy change", `${r.energy_change_pct}%`, "policy against baseline, simulated replay"),
    kpi("Output tokens change", `${r.tokens_change_pct}%`, "trade-off shown, not hidden"),
    kpi("Time over ceiling", `${r.baseline.time_over_ceiling_minutes} to ${r.policy.time_over_ceiling_minutes} min`, "baseline to policy"),
    kpi("Tokens per joule", `${r.baseline.tokens_per_joule} to ${r.policy.tokens_per_joule}`, "baseline to policy, estimated"),
  ].join("");
  $("replay-disclosure").textContent = r.disclosure;
  drawReplayChart(r);
}

function drawReplayChart(r) {
  const canvas = $("replay-chart");
  const ratio = window.devicePixelRatio || 1;
  const width = canvas.clientWidth || 640, height = 240;
  canvas.width = width * ratio; canvas.height = height * ratio;
  const ctx = canvas.getContext("2d");
  ctx.scale(ratio, ratio);
  const all = [...r.baseline.series_kw, ...r.policy.series_kw, r.ceiling_kw];
  const min = Math.min(...all) * 0.97, max = Math.max(...all) * 1.03;
  const x = (i) => 40 + (i / (r.minutes - 1)) * (width - 54);
  const y = (v) => height - 30 - ((v - min) / (max - min)) * (height - 56);
  ctx.strokeStyle = "#D9DEEA"; ctx.fillStyle = "#5A657D"; ctx.font = "12px Segoe UI, Arial";
  [min, r.ceiling_kw, max].forEach((v) => {
    ctx.beginPath(); ctx.moveTo(40, y(v)); ctx.lineTo(width - 14, y(v)); ctx.stroke();
    ctx.fillText(v.toFixed(1), 4, y(v) + 4);
  });
  const line = (series, colour) => {
    ctx.beginPath();
    series.forEach((v, i) => (i ? ctx.lineTo(x(i), y(v)) : ctx.moveTo(x(i), y(v))));
    ctx.strokeStyle = colour; ctx.lineWidth = 2.5; ctx.stroke();
  };
  line(r.baseline.series_kw, "#B42318");
  line(r.policy.series_kw, "#0B6E77");
  ctx.setLineDash([6, 4]); ctx.strokeStyle = "#7A4A00"; ctx.lineWidth = 2;
  ctx.beginPath(); ctx.moveTo(40, y(r.ceiling_kw)); ctx.lineTo(width - 14, y(r.ceiling_kw)); ctx.stroke();
  ctx.setLineDash([]);
  ctx.fillStyle = "#B42318"; ctx.fillText("Baseline kW", 44, 16);
  ctx.fillStyle = "#0B6E77"; ctx.fillText("Wattline policy kW", 140, 16);
  ctx.fillStyle = "#7A4A00"; ctx.fillText(`Circuit ceiling ${r.ceiling_kw} kW`, 290, 16);
}

function renderAudit() {
  document.querySelector("#audit-table tbody").innerHTML = state.audit.map((e) =>
    `<tr><td>${esc(e.time)}</td><td>${esc(e.actor)}</td><td>${esc(e.action)}</td>` +
    `<td>${esc(e.subject)}</td><td>${esc(e.detail)}</td><td>${esc(e.outcome)}</td></tr>`).join("") ||
    `<tr><td colspan="6">No actions yet this session. Save an envelope or decide a recommendation.</td></tr>`;
}

async function init() {
  try {
    const response = await fetch("data.json");
    if (!response.ok) throw new Error(`data.json ${response.status}`);
    state.data = await response.json();
  } catch (error) {
    document.querySelector("main").innerHTML =
      `<article class="card"><h2>Dashboard data unavailable</h2><p class="card-note">` +
      `Run python3 scripts/generate_seed.py and serve the web folder over HTTP. Detail: ${esc(error.message)}</p></article>`;
    return;
  }
  state.policy = state.data.policy;
  state.data.fleet.forEach((g) => { state.caps[g.gpu_id] = g.cap_w; });
  const classes = [...new Set(state.data.fleet.map((g) => g.workload_class))].sort();
  $("fleet-filter").innerHTML = `<option value="">All workload classes</option>` +
    classes.map((c) => `<option value="${esc(c)}">${esc(c.replaceAll("_", " "))}</option>`).join("");
  document.querySelectorAll(".nav").forEach((b) => b.addEventListener("click", () => switchView(b.dataset.view)));
  $("fleet-search").addEventListener("input", renderFleet);
  $("fleet-filter").addEventListener("change", renderFleet);
  const tenants = [...new Set(state.data.attribution.tenants.map((x) => x.tenant_id))].sort();
  $("tenant-filter").innerHTML = `<option value="">All tenants (operator view)</option>` +
    tenants.map((x) => `<option value="${esc(x)}">${esc(x)} only</option>`).join("");
  ["tenant-filter", "tariff-price", "tariff-pue"].forEach((id) =>
    $(id).addEventListener("input", renderAttribution));
  ["min-cap", "max-cap", "step"].forEach((id) => $(id).addEventListener("input", syncPolicyOutputs));
  $("save-policy").addEventListener("click", savePolicy);
  $("apply-cap").addEventListener("click", applyCap);
  $("simulate-breach").addEventListener("click", () => rollback("breach"));
  $("manual-rollback").addEventListener("click", () => rollback("manual"));
  state.budgets = state.data.budgets.budgets;
  state.alerts = state.data.alerts.alerts;
  $("budget-scope-type").addEventListener("change", syncBudgetScopes);
  $("save-budget").addEventListener("click", saveBudget);
  $("export-evidence").addEventListener("click", () => exportEvidence("json"));
  $("export-attribution-csv").addEventListener("click", () => exportEvidence("attribution"));
  $("export-budgets-csv").addEventListener("click", () => exportEvidence("budgets"));
  renderOverview(); renderFleet(); renderAttribution(); renderRecommendations(); renderPolicy(); renderBudgets(); renderBenchmark(); renderAudit();
  audit("system", "session_started", "cluster-lon-1", "Observe mode, control disabled, simulated telemetry", "recorded");
}

init();
