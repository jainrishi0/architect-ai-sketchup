"use strict";

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));

const App = {
  seq: 0,
  pending: {},
  online: false,
  loaded: false,

  // Sends an action to Ruby; resolves with {ok, text, data}.
  call(action, args = {}) {
    return new Promise((resolve) => {
      const id = ++this.seq;
      this.pending[id] = resolve;
      sketchup.action(JSON.stringify({ id, action, args }));
    });
  },

  reply(msg) {
    const resolve = this.pending[msg.id];
    delete this.pending[msg.id];
    if (resolve) resolve(msg);
  },

  init(info) {
    $("#ext-version").textContent = "Extension " + info.version;
  },

  // Engine supervisor state: online | starting | offline | failed.
  status(s) {
    this.online = s.online;
    const text = { online: "AI engine " + s.version, starting: "Starting AI engine…", offline: "AI engine offline",
                   failed: "AI engine failed" }[s.state] || "AI engine offline";
    $("#engine").className = "pill " + s.state;
    $("#engine-text").textContent = text;
    $("#engine").title = s.online ? `Connected (process ${s.pid})` : s.error || "";
    $("#engine-retry").hidden = s.state !== "failed";
    $$("[data-needs-engine]").forEach((b) => {
      if (!b.classList.contains("busy")) b.disabled = !s.online;
    });
    if (s.online && !this.loaded) this.loadData();
  },

  async loadData() {
    this.loaded = true;
    const [cat, mats] = await Promise.all([this.call("catalog"), this.call("materials")]);
    if (!cat.ok || !mats.ok) { this.loaded = false; return; }
    fill($("#room_type"), cat.data.room_types.map((t) => [t, t[0].toUpperCase() + t.slice(1)]));
    fill($("#item"), cat.data.items.map((i) => [i.id, `${i.name} (${i.size_text})`]));
    this.materials = mats.data.materials;
    const box = $("#swatches");
    box.innerHTML = "";
    for (const m of this.materials) {
      const b = document.createElement("button");
      b.className = "swatch";
      b.innerHTML = `<i style="background:rgb(${m.color.join(",")})"></i><span>${esc(m.name.replace(/^AI /, ""))}<small>${esc(m.category)}</small></span>`;
      b.addEventListener("click", () => this.run(b, "apply_material", { material: m }));
      box.appendChild(b);
    }
    report();
    Studio.load();
  },

  // Background job progress from Ruby (Jobs module).
  job(j) {
    let row = document.getElementById("job-" + j.id);
    if (!row) {
      row = document.createElement("div");
      row.id = "job-" + j.id;
      row.className = "job";
      row.innerHTML = `<span class="job-label"></span><progress max="1" value="0"></progress>
        <span class="job-msg"></span><button class="link">Cancel</button>`;
      row.querySelector("button").addEventListener("click", (e) => {
        e.target.disabled = true;
        this.call("cancel_job", { id: j.id });
      });
      $("#jobs").appendChild(row);
    }
    row.querySelector(".job-label").textContent = j.label;
    row.querySelector("progress").value = j.progress || 0;
    row.querySelector(".job-msg").textContent = j.status === "queued" ? "queued" : `${Math.round((j.progress || 0) * 100)}% ${j.message || ""}`;
  },

  jobDone(id) {
    const row = document.getElementById("job-" + id);
    if (row) row.remove();
  },

  modelChanged() {
    $("#boq-table").innerHTML = "";
    $("#boq-export").disabled = true;
    log(true, "New model active");
  },

  openTab(name) {
    $$("nav button").forEach((b) => b.classList.toggle("active", b.dataset.tab === name));
    $$(".tab").forEach((t) => t.classList.toggle("active", t.id === "tab-" + name));
  },

  // Project measurement system from Ruby. state "new" = must choose before anything is built.
  project(p) {
    if (this.proj && this.proj.unit !== p.unit) { // old-unit quantities must not stay on screen
      $("#boq-table").innerHTML = "";
      $("#boq-export").disabled = true;
    }
    this.proj = p;
    $("#units-badge").textContent = "Units: " + p.short;
    for (const [k, v] of Object.entries(p.defaults)) { // inputs get values, text spans get labels
      const el = $("#" + k);
      if (el) el.tagName === "INPUT" ? (el.value = v) : (el.textContent = v);
    }
    if (p.state === "new") this.openUnits(true);
    else if (this.unitsMandatory) this.closeUnits();
    if (this.loaded) this.loadData(); // furniture size labels are formatted in the project unit
    report();
  },

  openUnits(mandatory) {
    this.unitsMandatory = mandatory;
    const current = mandatory ? null : this.proj.unit;
    $("#units-options").innerHTML = this.proj.systems.map((s) =>
      `<label><input type="radio" name="unit" value="${esc(s.id)}" ${s.id === current ? "checked" : ""}> ${esc(s.label)}</label>`).join("");
    $("#units-intro").textContent = mandatory
      ? "Choose the unit for this new project. All dimensions, quantities and drawings will use it."
      : "Project Settings: current unit is " + this.proj.label + ".";
    $("#units-note").hidden = mandatory;
    $("#units-cancel").hidden = mandatory;
    $("#units-continue").textContent = mandatory ? "Continue" : "Change units";
    $("#units-continue").disabled = true;
    $("#units-dialog").hidden = false;
    $("#units-options").onchange = () => {
      const pick = document.querySelector("input[name=unit]:checked");
      $("#units-continue").disabled = !pick || pick.value === current;
    };
    const first = document.querySelector("input[name=unit]");
    if (first) first.focus();
  },

  closeUnits() {
    this.unitsMandatory = false;
    $("#units-dialog").hidden = true;
  },

  argsFor(action) {
    if (action === "build_room") {
      const a = {};
      for (const k of ["width", "depth", "height", "wall"]) a[k] = $("#" + k).value;
      a.preset = $("#room_preset").value;
      return a;
    }
    if (action === "furnish_room") return { room_type: $("#room_type").value };
    if (action === "insert_furniture") return { item: $("#item").value };
    return {};
  },

  async run(button, action, args) {
    button.disabled = true;
    button.classList.add("busy");
    $("#progress").hidden = false;
    $("#progress-text").textContent = button.textContent.replace("…", "") + "…";
    const res = await this.call(action, args ?? this.argsFor(action));
    button.classList.remove("busy");
    button.disabled = button.hasAttribute("data-needs-engine") && !this.online;
    $("#progress").hidden = Object.keys(this.pending).length === 0;
    log(res.ok, res.text);
    if (action === "boq" && res.ok) showBoq(res.data);
    if (res.ok && res.data && res.data.spec_view) Studio.showSpec(res.data.spec_view);
    if (res.ok && res.data && res.data.entity) Studio.last = res.data.entity; // used when nothing is selected
    if (action === "furniture_schedule" && res.ok) Studio.showSchedule(res.data.rows);
  },
};

function fill(select, options) {
  select.innerHTML = options.map(([v, t]) => `<option value="${esc(v)}">${esc(t)}</option>`).join("");
}

function esc(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

function log(ok, text) {
  const li = document.createElement("li");
  li.className = ok ? "ok" : "err";
  li.textContent = text;
  $("#log").prepend(li);
}

function showBoq(d) {
  const rows = d.rows.map((r) =>
    `<tr><td>${esc(r.category)}</td><td>${esc(r.item)}</td><td>${esc(r.material)}</td><td class="num">${r.count}</td><td class="num">${r.volume.toFixed(3)}</td>` +
    `<td class="num">${esc(r.quantity_text || "")}</td><td>${esc(r.basis || "")}</td></tr>`).join("");
  $("#boq-table").innerHTML = `<table><thead><tr><th>Category</th><th>Item</th><th>Material</th><th class="num">Count</th><th class="num">Volume ${esc(d.volume_unit)}</th><th class="num">Quantity</th><th>Basis</th></tr></thead>
    <tbody>${rows}</tbody><tfoot><tr><td colspan="3">Total</td><td class="num">${d.part_count}</td><td class="num">${d.total_volume.toFixed(3)}</td><td></td><td></td></tr></tfoot></table>`;
  $("#boq-export").disabled = false;
}

$$("nav button").forEach((b) => b.addEventListener("click", () => App.openTab(b.dataset.tab)));
$("#engine-retry").addEventListener("click", () => App.call("restart_engine"));
$("#new-project").addEventListener("click", () => App.call("new_project"));
$("#units-badge").addEventListener("click", () => App.proj && App.openUnits(App.proj.state === "new"));
$("#units-cancel").addEventListener("click", () => App.closeUnits());
$("#units-dialog form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const pick = document.querySelector("input[name=unit]:checked");
  if (!pick) return;
  $("#units-continue").disabled = true;
  const res = await App.call("set_project_units", { unit: pick.value });
  log(res.ok, res.text);
  if (res.ok) App.closeUnits();
  else $("#units-continue").disabled = false;
});
$$("[data-action]").forEach((b) => b.addEventListener("click", () => App.run(b, b.dataset.action)));
$$("[data-needs-engine]").forEach((b) => (b.disabled = true));
window.App = App;
// ---------- Furniture Studio ----------
const Studio = {
  data: null,

  async load() {
    const res = await App.call("furniture_catalog");
    if (!res.ok) return;
    this.data = res.data;
    const cats = ["All", ...new Set(res.data.templates.map((t) => t.category))];
    fill($("#fs-category"), cats.map((c) => [c, c]));
    fill($("#fs-style"), [["", "No style (standards only)"], ...res.data.styles.map((s) => [s, s.replace("_", " ")])]);
    this.list();
    report();
  },

  list() {
    if (!this.data) return;
    const cat = $("#fs-category").value, q = $("#fs-search").value.trim().toLowerCase();
    const items = this.data.templates.filter((t) => (cat === "All" || t.category === cat) &&
      (!q || (t.name + " " + t.category).toLowerCase().includes(q)));
    const keep = $("#fs-template").value;
    fill($("#fs-template"), items.map((t) => [t.id, `${t.category} — ${t.name}`]));
    if (items.some((t) => t.id === keep)) $("#fs-template").value = keep;
    else if (items.length) $("#fs-template").selectedIndex = 0;
    this.form();
  },

  template() {
    return this.data && this.data.templates.find((t) => t.id === $("#fs-template").value);
  },

  form(values = {}) {
    const t = this.template();
    if (!t) { $("#fs-fields").innerHTML = $("#fs-finishes").innerHTML = ""; return; }
    $("#fs-fields").innerHTML = t.fields.map((f) => {
      const id = "fs-f-" + f.key, v = values[f.key] ?? "";
      if (f.kind === "choice") {
        const opts = [`<option value="">default</option>`, ...f.choices.map((c) => `<option value="${esc(c)}" ${c === v ? "selected" : ""}>${esc(c.replace("_", " "))}</option>`)];
        return `<label>${esc(f.label)}<select id="${id}" data-key="${esc(f.key)}">${opts.join("")}</select></label>`;
      }
      const hint = f.kind === "length" ? "e.g. 2100 mm, 7 ft" : "number";
      return `<label>${esc(f.label)}<input id="${id}" data-key="${esc(f.key)}" value="${esc(v)}" placeholder="${hint} (empty = standard)" autocomplete="off"></label>`;
    }).join("");
    const fin = this.data.finishes;
    $("#fs-finishes").innerHTML = t.roles.map((r) => `<label>Finish: ${esc(r)}<select data-role="${esc(r)}">` +
      `<option value="">default</option>${fin.map((m) => `<option value="${esc(m.id)}" ${values["material_" + r] === m.id ? "selected" : ""}>${esc(m.name.replace(/^AI /, ""))}</option>`).join("")}</select></label>`).join("");
  },

  args(extra = {}) {
    const params = {}, finishes = {};
    $$("#fs-fields [data-key]").forEach((el) => { if (el.value.trim() !== "") params[el.dataset.key] = el.value.trim(); });
    $$("#fs-finishes [data-role]").forEach((el) => { if (el.value) finishes[el.dataset.role] = el.value; });
    return { template: $("#fs-template").value, params, finishes, style: $("#fs-style").value, lod: Number($("#fs-lod").value), ...extra };
  },

  showSpec(v) {
    if (!v) return;
    const rows = v.rows.map((r) => `<tr><td>${esc(r.key.replace(/_/g, " "))}</td><td>${esc(r.value)}</td>` +
      `<td><span class="src ${esc(r.source)}">${esc(r.source)}</span></td></tr>`).join("");
    const as = v.assumptions.length ? `<div class="assume"><strong>Assumptions to confirm:</strong><ul>${v.assumptions.map((a) => `<li>${esc(a)}</li>`).join("")}</ul></div>` : "";
    $("#fs-spec").innerHTML = `<h2 class="sub">Specification (${esc(v.standards)}, LOD ${v.lod}${v.style ? ", " + esc(v.style) : ""})</h2>` +
      `${as}<table><thead><tr><th>Parameter</th><th>Value</th><th>Source</th></tr></thead><tbody>${rows}</tbody></table>`;
  },

  showSchedule(rows) {
    const body = rows.map((r) => `<tr>${r.map((c, i) => `<td class="${i === 8 ? "basis-" + esc(c) : ""}">${esc(c)}</td>`).join("")}</tr>`).join("");
    $("#fs-schedule-table").innerHTML = `<table><thead><tr><th>Section</th><th>Item</th><th>Part / material</th><th>Material / qty</th>` +
      `<th>Thk</th><th>Length</th><th>Width</th><th>Qty</th><th>Basis</th></tr></thead><tbody>${body}</tbody></table>`;
    $("#fs-schedule-export").disabled = false;
  },

  async run(button, action, args) {
    await App.run(button, action, args);
  },
};

$("#fs-category").addEventListener("change", () => Studio.list());
$("#fs-search").addEventListener("input", () => Studio.list());
$("#fs-template").addEventListener("change", () => Studio.form());
$("#fs-design").addEventListener("click", (e) => App.run(e.target, "design_furniture", Studio.args()));
$("#fs-variations").addEventListener("click", (e) => App.run(e.target, "furniture_variations", Studio.args({ count: 3 })));
$("#fs-update").addEventListener("click", (e) => App.run(e.target, "update_furniture", Studio.args({ entity: Studio.last })));
$("#fs-load").addEventListener("click", async () => {
  const res = await App.call("furniture_selected", { entity: Studio.last });
  log(res.ok, res.text);
  if (!res.ok) return;
  $("#fs-category").value = "All";
  Studio.list();
  $("#fs-template").value = res.data.template;
  $("#fs-style").value = res.data.style || "";
  $("#fs-lod").value = String(res.data.lod);
  Studio.form(res.data.user);
  Studio.showSpec(res.data.spec_view);
});
$("#fs-schedule").addEventListener("click", (e) => App.run(e.target, "furniture_schedule"));
$("#fs-schedule-export").addEventListener("click", (e) => App.run(e.target, "furniture_schedule_export"));

// Tells Ruby what the page actually rendered (used by the in-SketchUp self-test).
function report() {
  sketchup.report(JSON.stringify({
    tabs: $$("nav button").map((b) => b.textContent),
    // a module is "available" if it has at least one button that is not permanently unavailable
    available: $$("main section").map((s) => !!s.querySelector("button:not([aria-disabled])")),
    swatches: $$(".swatch").length,
    room_types: $("#room_type").options.length,
    items: $("#item").options.length,
    units_dialog: !$("#units-dialog").hidden,
    units_badge: $("#units-badge").textContent,
    width_field: $("#width").value,
    studio_templates: $("#fs-template").options.length,
    studio_fields: $$("#fs-fields [data-key]").length,
  }));
}
App.report = report;
sketchup.ready();
report();
