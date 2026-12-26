"use strict";
const $ = id => document.getElementById(id);
let key = "", bearer = "", role = "", cases = [], busy = false, generation = 0;
const notice = text => { $("notice").textContent = text; };
function lock(message = "") {
  const token = bearer;
  generation++; key = ""; bearer = ""; role = ""; cases = []; busy = false;
  if (token) fetch("/staff/logout", {method:"POST", credentials:"omit", headers:{Authorization:"Bearer "+token}, keepalive:true}).catch(()=>{});
  $("key").value = ""; $("case-id").value = ""; $("filter").value = "";
  $("cases").replaceChildren(); $("detail").replaceChildren();
  $("ops-metrics").replaceChildren(); $("ops-status").textContent = "";
  $("admin-ops").hidden = true;
  $("workspace").hidden = true; $("lock").hidden = true; $("signin").hidden = false;
  notice(message); $("key").focus();
}
async function staffFetch(url, options = {}) {
  const current = generation;
  const response = await fetch(url, {
    ...options, cache: "no-store", credentials: "omit",
    headers: {...(bearer ? {Authorization:"Bearer "+bearer} : {"X-Staff-Review-Key":key}), "Content-Type":"application/json"}
  });
  if (current !== generation) throw new Error("Session closed.");
  if (response.status === 401 || response.status === 503) {
    lock("Staff access denied or unavailable."); throw new Error("Session closed.");
  }
  if (response.status === 403) throw new Error("Insufficient staff permissions.");
  if (response.status === 409) throw new Error("Case changed or transition is invalid. Refresh and review.");
  if (response.status === 404) throw new Error("Case not found.");
  if (!response.ok) throw new Error("Request failed. Try again.");
  const payload = await response.json();
  if (current !== generation) throw new Error("Session closed.");
  return payload;
}
function request(path, options = {}) { return staffFetch("/staff/handoffs" + path, options); }
function node(tag, text, cls) {
  const el = document.createElement(tag); el.textContent = text;
  if (cls) el.className = cls; return el;
}
function card(item, detail = false) {
  const el = node("article", "", "case");
  el.append(node("h3", item.case_id), node("p", item.status + " • " + item.trigger.replaceAll("_", " "), "muted"),
    node("p", "Created: " + new Date(item.created_at).toLocaleString(), "muted"), node("p", item.summary));
  const actions = node("div", "", "actions");
  const transitions = {pending: ["acknowledged", "cancelled"], acknowledged: ["resolved", "cancelled"]};
  for (const status of (role === "viewer" ? [] : transitions[item.status] || [])) {
    const button = node("button", {acknowledged:"Acknowledge", resolved:"Resolve", cancelled:"Cancel case"}[status], status === "cancelled" ? "secondary" : "");
    button.addEventListener("click", () => run(async () => {
      if (!window.confirm("Change " + item.case_id + " to " + status + "?")) return;
      await request("/" + encodeURIComponent(item.case_id), {method:"PATCH", body:JSON.stringify({status})});
      await refresh();
      if (detail) await lookup(item.case_id);
      notice("Case updated to " + status + ".");
    }));
    actions.append(button);
  }
  el.append(actions); return el;
}
function render() {
  $("total").textContent = String(cases.length);
  for (const status of ["pending", "acknowledged"]) $(""+status).textContent = String(cases.filter(x => x.status === status).length);
  const filtered = cases.filter(x => !$("filter").value || x.status === $("filter").value);
  $("cases").replaceChildren(...(filtered.length ? filtered.map(x => card(x)) : [node("p", "No matching active cases.", "muted")]));
}
async function refresh() { cases = (await request("")).items; render(); }
async function refreshMetrics() {
  if (role !== "admin" || !bearer) return;
  const data = await staffFetch("/staff/ops/metrics");
  const counts = Object.entries(data.responses || {}).map(([k, v]) => k + ": " + v).join(", ") || "none";
  $("ops-metrics").replaceChildren(
    node("p", "Uptime: " + data.uptime_seconds + "s • Graph ready: " + (data.graph_ready ? "yes" : "no") + " • Patient DB ready: " + (data.patient_database_ready ? "yes" : "no")),
    node("p", "Responses: " + counts)
  );
}
async function runRetentionPurge() {
  if (role !== "admin" || !bearer) return;
  if (!window.confirm("Purge expired terminal pending actions, closed handoffs, and old audit events?")) return;
  const result = await staffFetch("/staff/ops/retention-purge", {method:"POST"});
  const d = result.deleted || {};
  $("ops-status").textContent = "Purge completed — pending actions: " + (d.pending_actions_deleted || 0)
    + ", handoffs: " + (d.handoffs_deleted || 0) + ", audit events: " + (d.audit_events_deleted || 0) + ".";
}
async function lookup(id) {
  const item = (await request("/" + encodeURIComponent(id))).case;
  $("detail").replaceChildren(card(item, true));
}
async function run(fn) {
  if (busy) return;
  const current = generation; busy = true; notice("");
  try { await fn(); } catch (e) {
    if (current === generation) notice(e.message || "Request failed.");
  } finally { if (current === generation) busy = false; }
}
$("auth").addEventListener("submit", event => {
  event.preventDefault(); if (busy) return;
  const username = $("username").value.trim(), password = $("key").value;
  $("key").value = "";
  run(async () => {
    const current = generation;
    if (username) {
      const response = await fetch("/staff/login", {method:"POST", credentials:"omit", cache:"no-store",
        headers:{"Content-Type":"application/json"}, body:JSON.stringify({username,password})});
      if (!response.ok) { notice("Staff access denied or unavailable."); return; }
      const result = await response.json();
      if (current !== generation) return;
      bearer = result.access_token; role = result.role;
    } else { key = password.trim(); }
    await refresh();
    $("admin-ops").hidden = !(role === "admin" && bearer);
    if (role === "admin" && bearer) await refreshMetrics();
    $("signin").hidden = true; $("workspace").hidden = false; $("lock").hidden = false;
  });
});
$("refresh").addEventListener("click", () => run(refresh));
$("ops-refresh").addEventListener("click", () => run(refreshMetrics));
$("run-purge").addEventListener("click", () => run(runRetentionPurge));
$("filter").addEventListener("change", render);
$("lookup").addEventListener("submit", e => {e.preventDefault(); $("detail").replaceChildren(); run(() => lookup($("case-id").value.trim()));});
$("lock").addEventListener("click", () => lock());
window.addEventListener("pagehide", () => lock());
