"use strict";

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));

const App = {
  seq: Date.now(), // ids stay unique across panel reopens, so a job from the old page cannot answer a new call
  pending: {},
  online: false,
  loaded: false,

  // Sends an action to Ruby; resolves with {ok, text, data}.
  // Long work runs as background jobs, so a reply that never comes means Ruby lost the call: the button must not stay busy.
  call(action, args = {}, waitMs = 300000) {
    return new Promise((resolve) => {
      const id = ++this.seq;
      const timer = setTimeout(() => this.reply({ id, ok: false, text: `No answer from SketchUp for "${action.replace(/_/g, " ")}"` }), waitMs);
      this.pending[id] = (msg) => { clearTimeout(timer); resolve(msg); };
      try { sketchup.action(JSON.stringify({ id, action, args })); }
      catch (e) { this.reply({ id, ok: false, text: "Could not reach SketchUp: " + e.message }); }
    });
  },

  // Buttons with their own condition (data-gate) are never switched on by the engine coming online alone.
  gates: { house: () => typeof HouseUI !== "undefined" && !!HouseUI.design },
  allowed(b) {
    const gate = this.gates[b.dataset.gate];
    return (!b.hasAttribute("data-needs-engine") || this.online) && (!gate || gate());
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
      if (!b.classList.contains("busy")) b.disabled = !this.allowed(b);
    });
    if (s.online && !this.loaded) this.loadData();
  },

  async loadData() {
    this.loaded = true;
    const [cat, mats] = await Promise.all([this.call("catalog"), this.call("materials")]);
    if (!cat.ok || !mats.ok) { this.loaded = false; log(false, "Room types and materials not loaded: " + (cat.ok ? mats.text : cat.text)); return; }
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
    DesignStudio.sync(); // the concepts need the engine: asked again once it is online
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
        this.call("cancel_job", { id: j.id }).then((r) => { if (!r.ok) { e.target.disabled = false; log(false, r.text); } });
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
    $("#fs-schedule-export").disabled = true; // its schedule belonged to the old model
    log(true, "New model active");
  },

  openTab(name) {
    $$("nav button").forEach((b) => b.classList.toggle("active", b.dataset.tab === name));
    $$(".tab").forEach((t) => t.classList.toggle("active", t.id === "tab-" + name));
    $("#cmd").hidden = name !== "dashboard"; // the AI command line belongs to the Dashboard, not to every step
  },

  // Project measurement system from Ruby. state "new" = must choose before anything is built.
  project(p) {
    if (this.proj && this.proj.unit !== p.unit) { // old-unit quantities must not stay on screen
      $("#boq-table").innerHTML = "";
      $("#boq-export").disabled = true;
    }
    const unitChanged = !this.proj || this.proj.unit !== p.unit;
    this.proj = p;
    $("#units-badge").textContent = "Units: " + p.short;
    for (const [k, v] of Object.entries(p.defaults)) { // inputs get values, text spans get labels
      const el = $("#" + k);
      if (!el) continue;
      if (el.tagName !== "INPUT") { el.textContent = v; continue; }
      // a size the user typed survives a model switch; a new unit resets it, as its number would mean something else
      if (unitChanged || el.value === "" || el.value === el.dataset.def) el.value = v;
      el.dataset.def = v;
    }
    if (p.state === "new") this.openUnits(true);
    else if (this.unitsMandatory) this.closeUnits();
    if (this.loaded) this.loadData(); // furniture size labels are formatted in the project unit
    DesignStudio.sync();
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
    this.running = (this.running || 0) + 1; // counts only these button runs: the 3 s context poll is always pending and kept the spinner on
    const res = await this.call(action, args ?? this.argsFor(action));
    this.running--;
    button.classList.remove("busy");
    button.disabled = !this.allowed(button);
    $("#progress").hidden = this.running === 0;
    log(res.ok, res.text);
    if (action === "boq" && res.ok) showBoq(res.data);
    if (res.ok && res.data && res.data.spec_view) Studio.showSpec(res.data.spec_view);
    if (res.ok && res.data && res.data.entity) Studio.last = res.data.entity; // used when nothing is selected
    if (res.ok && res.data && res.data.rooms && res.data.design) { // house built from a drawing: its rooms go to AI Design
      Object.assign(HouseUI, { design: res.data.design, rooms: res.data.rooms, choices: res.data.choices, built: true, edited: new Set() });
      $("#house-summary").textContent = res.text;
      $("#house-build").disabled = false;
      HouseUI.render();
      DesignStudio.show();
    }
    if (action === "furniture_schedule" && res.ok) Studio.showSchedule(res.data.rows);
    if (action === "furniture_manufacturing" && res.ok) Studio.showManufacturing(res.data);
    if (action === "furniture_shop_sheet" && res.data) Studio.showShopSheet(res.data);
    if (action === "modelling_tools_list" && res.ok) {
      $("#mt-list").innerHTML = res.data.tools.map((t) => `<button data-mt="${esc(t.id)}" title="${esc(t.workspace + ": " + t.desc)}">${esc(t.label)}</button>`).join("");
      $("#mt-recipes").innerHTML = (res.data.recipes || []).map((r) => { const n = typeof r === "string" ? r : r.name; return `<option>${esc(n)}</option>`; }).join("");
    }
    if (action === "recipe_examples" && res.ok) mtLoad();
    if (action === "house_qa" && res.ok) showQa(res.data);
  },
};

// The panel's one memory: localStorage, with an in-memory copy when storage is blocked.
const Store = (() => {
  const mem = {};
  return {
    get(k) { try { const v = localStorage.getItem(k); return v === null ? (k in mem ? mem[k] : null) : v; } catch (e) { return k in mem ? mem[k] : null; } },
    set(k, v) { mem[k] = v; try { localStorage.setItem(k, v); } catch (e) { /* storage blocked: kept for this session only */ } },
    del(k) { delete mem[k]; try { localStorage.removeItem(k); } catch (e) { /* nothing stored */ } },
    json(k) { try { return JSON.parse(this.get(k)); } catch (e) { return null; } },
  };
})();

// Preferences marked data-keep in panel.html come back as they were left when the panel reopens.
document.addEventListener("DOMContentLoaded", () => $$("[data-keep]").forEach((el) => {
  const key = "aai-keep-" + el.id, v = Store.get(key), box = el.type === "checkbox";
  if (v !== null) box ? (el.checked = v === "1") : (el.value = v);
  el.addEventListener("change", () => Store.set(key, box ? (el.checked ? "1" : "0") : el.value));
}));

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

function showQa(d) {
  const s = d.summary;
  $("#qa-summary").textContent = `${s.pass} of ${s.rules} rules pass, ${s.fail} finding(s), ${s["n/a"]} not applicable.`;
  const order = { fail: 0, pass: 1, "n/a": 2 };
  const ev = (r) => (r.evidence || []).slice(0, 4).map((e) => (typeof e === "string" ? e : JSON.stringify(e))).join("; ");
  const rows = d.results.slice().sort((a, b) => order[a.result] - order[b.result]).map((r) =>
    `<tr class="qa-${esc(r.result.replace("/", ""))}"><td>${esc(r.id)}</td><td>${esc(r.result)}</td>` +
    `<td>${esc(r.severity)}${r.human_review ? " · review" : ""}</td><td>${esc(r.description)}` +
    (r.result === "fail" ? `<br><small>${esc(ev(r))}</small><br><small><strong>Fix:</strong> ${esc(r.fix || "")}</small>` : "") +
    "</td></tr>").join("");
  $("#qa-table").innerHTML = `<table><thead><tr><th>Rule</th><th>Result</th><th>Severity</th><th>Check</th></tr></thead><tbody>${rows}</tbody></table>`;
}

$$("nav button").forEach((b) => b.addEventListener("click", () => App.openTab(b.dataset.tab)));
$("#engine-retry").addEventListener("click", (e) => App.run(e.currentTarget, "restart_engine", {}));
$("#new-project").addEventListener("click", (e) => App.run(e.currentTarget, "new_project", {}));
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

// ---------- AI1: house design workspace (AI Design tab) ----------
const HouseUI = {
  design: null, rooms: [], choices: null, built: false, edited: new Set(),

  own(rid) { return this.design.rooms[rid] || {}; },

  eff(r, field) { // the value the build will use: the room's own decision, else its room type's default
    const own = this.own(r.id)[field];
    const type = this.own(r.id).type || r.type;
    return own !== undefined ? own : (this.design.room_types[type] || this.design.room_types.room)[field];
  },

  set(rid, field, value) {
    const room = (this.design.rooms[rid] = this.own(rid));
    room[field] = value;
    room.sources = Object.assign(room.sources || {}, { [field]: "user" });
    this.edited.add(rid);
    this.render();
  },

  render() {
    const c = this.choices;
    const opt = (list, cur) => list.map(([v, t]) => `<option value="${esc(v)}"${v === cur ? " selected" : ""}>${esc(t)}</option>`).join("");
    const rows = this.rooms.map((r) => {
      const type = this.own(r.id).type || r.type;
      const walls = this.eff(r, "walls");
      const split = walls && typeof walls === "object";
      const wallOpts = (split ? [["__split", `${walls.lower} / ${walls.upper}`]] : []).concat([["__none", "none"]], c.finishes);
      const cls = (r.type_source === "unknown" && !this.own(r.id).type ? "unknown" : "") + (this.edited.has(r.id) ? " changed" : "");
      return `<tr data-id="${esc(r.id)}" class="${cls}">
        <td class="id" title="${esc(r.storey)}, type from ${esc(r.type_source)}">${esc(r.id)}</td>
        <td><select data-f="type" aria-label="Use of ${esc(r.id)}">${opt(c.room_types.map((t) => [t, t]), type)}</select></td>
        <td><input data-f="name" aria-label="Name of ${esc(r.id)}" value="${esc(this.own(r.id).name || "")}" placeholder="${esc(type)}" maxlength="40"></td>
        <td class="num">${r.area_m2}</td>
        <td><select data-f="walls" aria-label="Walls of ${esc(r.id)}">${opt(wallOpts, split ? "__split" : walls || "__none")}</select></td>
        <td><select data-f="floor" aria-label="Floor of ${esc(r.id)}">${opt(c.finishes, this.eff(r, "floor"))}</select></td>
        <td><select data-f="ceiling" aria-label="Ceiling of ${esc(r.id)}">${opt([["flat", "flat"], ["cove", "cove"]], this.eff(r, "ceiling").type)}</select></td>
        <td><button data-rebuild ${this.built ? "" : "disabled"} title="Rebuild only this room">Rebuild</button>
          <button data-ideas ${this.built ? "" : "disabled"} title="Design alternatives for this room">Ideas</button></td></tr>`;
    }).join("");
    $("#house-rooms").innerHTML = `<div class="wrap"><table><thead><tr><th>Room</th><th>Use</th><th>Name</th><th class="num">m²</th>` +
      `<th>Walls</th><th>Floor</th><th>Ceiling</th><th></th></tr></thead><tbody>${rows}</tbody></table></div>`;
    $$("#house-rooms tr[data-id]").forEach((tr) => {
      const rid = tr.dataset.id;
      tr.querySelectorAll("[data-f]").forEach((el) => el.addEventListener("change", () => {
        const f = el.dataset.f, v = el.value;
        if (f === "walls" && v === "__split") return;
        if (f === "name" && !v.trim()) { delete this.own(rid).name; this.edited.add(rid); return this.render(); }
        const value = f === "walls" && v === "__none" ? null
          : f === "ceiling" ? (v === "cove" ? { type: "cove", width_mm: 420, drop_mm: 220 } : { type: "flat" }) : v;
        this.set(rid, f, value);
      }));
      tr.querySelector("[data-ideas]").addEventListener("click", () => DesignStudio.ideas(rid));
      tr.querySelector("[data-rebuild]").addEventListener("click", async (e) => {
        const b = e.currentTarget;
        b.disabled = true;
        const res = await App.call("house_rebuild_room", { room_id: rid, changes: this.own(rid) });
        log(res.ok, res.text);
        if (res.ok) { this.edited.delete(rid); this.render(); } else b.disabled = false;
      });
    });
  },

  async analyse(button) {
    button.disabled = true;
    button.classList.add("busy");
    const res = await App.call("house_analyse", {});
    button.classList.remove("busy");
    button.disabled = !App.online;
    log(res.ok, res.text);
    $("#house-summary").textContent = res.ok ? res.text : "";
    if (!res.ok) return;
    Object.assign(this, { design: res.data.design, rooms: res.data.rooms, choices: res.data.choices, built: false, edited: new Set() });
    $("#house-build").disabled = false;
    this.render();
  },

  async build(button) {
    button.disabled = true;
    button.classList.add("busy");
    const res = await App.call("house_build", { design: this.design });
    button.classList.remove("busy");
    button.disabled = false;
    log(res.ok, res.text);
    if (res.ok) { this.built = true; this.edited.clear(); this.render(); DesignStudio.show(); }
  },
};
// ---------- AI3: design studio (concepts, room alternatives, versions) ----------
const DesignStudio = {
  concepts: [], tried: null,

  async show() {
    $("#studio").hidden = !HouseUI.built;
    if (!HouseUI.built) return;
    if (!this.concepts.length) {
      const res = await App.call("house_concepts", {});
      if (res.ok) {
        this.concepts = res.data.concepts;
        fill($("#concept"), this.concepts.map((c) => [c.id, `${c.name} (${c.style})`]));
        this.describe();
      }
    }
    this.history();
  },

  // a model opened with its house already built (or a new empty one): the studio, concepts and design requests follow the model,
  // not only a build made in this session
  async sync() {
    const r = await App.call("floor_info", {});
    if (!r || !r.ok || !r.data || typeof r.data.has_house !== "boolean") return;
    HouseUI.built = r.data.has_house;
    this.show();
  },

  describe() {
    const c = this.concepts.find((x) => x.id === $("#concept").value);
    $("#concept-desc").textContent = c ? c.description : "";
  },

  refresh(res) { // a whole-house rebuild returned the new rooms and design
    if (!res.ok || !res.data || !res.data.rooms) return;
    Object.assign(HouseUI, { design: res.data.design, rooms: res.data.rooms, choices: res.data.choices || HouseUI.choices, edited: new Set() });
    HouseUI.render();
    $("#ideas").innerHTML = "";
    this.history();
  },

  async apply(button) {
    const c = this.concepts.find((x) => x.id === $("#concept").value);
    if (!c) return;
    button.disabled = true;
    button.classList.add("busy");
    const res = await App.call("house_apply_concept", { concept: c.id, name: c.name });
    button.classList.remove("busy");
    button.disabled = false;
    log(res.ok, res.text);
    this.refresh(res);
  },

  async ideas(rid) {
    const res = await App.call("house_alternatives", { room_id: rid });
    log(res.ok, res.text);
    if (!res.ok) return;
    const name = (f) => (f === null ? "none" : typeof f === "object" ? `${f.lower} / ${f.upper}` : f).replace(/_/g, " ");
    $("#ideas").innerHTML = res.data.alternatives.map((a, i) => `<div class="card" data-i="${i}">
      <h3>${esc(rid)}: ${esc(a.name)}</h3><p>${esc(a.description)}</p>
      <div class="tags">${a.differs.map((d) => `<span>${esc(d)}</span>`).join("")}</div>
      <dl><dt>Style</dt><dd>${esc(a.changes.style || "default")}</dd><dt>Walls</dt><dd>${esc(name(a.changes.walls))}</dd>
        <dt>Floor</dt><dd>${esc(name(a.changes.floor))}</dd><dt>Ceiling</dt><dd>${esc(a.changes.ceiling.type)}</dd></dl>
      <div class="row"><button data-try>Try</button><button data-keep hidden>Keep</button><button data-undo hidden>Undo</button></div></div>`).join("")
      || `<p class="hint">${esc(res.text)}</p>`;
    $$("#ideas .card").forEach((card) => {
      const a = res.data.alternatives[+card.dataset.i];
      const btn = (k) => card.querySelector(`[data-${k}]`);
      btn("try").addEventListener("click", async () => {
        btn("try").disabled = true;
        const r = await App.call("house_rebuild_room", { room_id: rid, changes: a.changes });
        log(r.ok, r.text);
        btn("try").disabled = false;
        if (!r.ok) return;
        $$("#ideas .card").forEach((c) => c.classList.remove("tried"));
        card.classList.add("tried");
        btn("keep").hidden = btn("undo").hidden = false;
        btn("try").hidden = true;
        HouseUI.design.rooms[rid] = Object.assign(HouseUI.design.rooms[rid] || {}, a.changes);
        HouseUI.render();
      });
      btn("keep").addEventListener("click", async () => {
        const r = await App.call("house_keep", { label: `${rid}: ${a.name}` });
        log(r.ok, r.text);
        if (r.ok) { btn("keep").hidden = btn("undo").hidden = true; this.history(); }
      });
      btn("undo").addEventListener("click", async () => {
        const r = await App.call("house_undo", {});
        log(r.ok, r.text);
        btn("keep").hidden = btn("undo").hidden = true;
        btn("try").hidden = false;
        card.classList.remove("tried");
      });
    });
  },

  async history() {
    const res = await App.call("house_history", {});
    if (!res.ok) { log(false, "House history not loaded: " + res.text); return; }
    const rows = res.data.history.slice().reverse();
    $("#history").innerHTML = `<table><tbody>${rows.map((h) => `<tr><td>${h.index + 1}</td><td>${esc(h.label)}</td><td>${esc(h.time)}</td>
      <td><button data-restore="${h.index}">Restore</button></td></tr>`).join("")}</tbody></table>`;
    $$("#history [data-restore]").forEach((b) => b.addEventListener("click", async () => {
      b.disabled = true;
      const r = await App.call("house_restore", { index: +b.dataset.restore });
      log(r.ok, r.text);
      b.disabled = false;
      this.refresh(r);
    }));
  },
};
DesignStudio.instruct = async function (button) {
  const text = $("#instruct-text").value.trim();
  if (!text) return;
  button.disabled = true;
  button.classList.add("busy");
  const res = await App.call("house_instruct", { text, ai: $("#instruct-ai").checked, new_conversation: this.fresh === true });
  if (res.ok) this.fresh = false;
  button.classList.remove("busy");
  button.disabled = false;
  log(res.ok, res.text);
  this.refresh(res);
};
DesignStudio.reference = async function (button) {
  button.disabled = true;
  const res = await App.call("house_reference", {});
  button.disabled = false;
  log(res.ok, res.text);
  if (!res.ok) return;
  const d = res.data;
  const sw = d.palette.map((c) => `<span class="chip" title="walls: ${esc(c.wall_finish)}, floor: ${esc(c.floor_finish)}"
    style="background:rgb(${c.rgb.join(",")})"><b>${Math.round(c.share * 100)}%</b></span>`).join("");
  $("#reference-result").innerHTML = `<div class="row wrap">${sw}</div>
    <p class="hint">Closest concepts: ${d.concepts.slice(0, 3).map((c) => esc(c.name)).join(", ")}.</p>`;
  $("#concept").value = d.best;
  this.describe();
};
$("#instruct-apply").addEventListener("click", (e) => DesignStudio.instruct(e.currentTarget));
// AI4 NL: preview a request (nothing changes), then apply that same reading, or one of its options
DesignStudio.design = async function (apply, option) {
  const text = $("#design-text").value.trim();
  if (!text) return;
  const same = this.designRead && this.designRead.text === text;
  if (apply && !same) { // nothing is ever built unpreviewed: the words changed since the preview, or there was none
    $("#design-apply").disabled = true;
    log(false, "Preview this request first: Apply builds exactly what the preview showed");
    return;
  }
  const args = { text, apply: apply === true };
  if (apply && same) args.intent = this.designRead.intent; // the previewed reading: the same plan, no second model call
  if (option) args.option = option;
  $$("#design-preview, #design-apply, #design-options button").forEach((b) => { b.disabled = true; });
  $("#design-preview").classList.add("busy");
  const res = await App.call("house_design", args);
  $("#design-preview").classList.remove("busy");
  $("#design-preview").disabled = false;
  $("#design-result").textContent = res.text || "";
  log(res.ok, (res.text || "").split("\n")[0]);
  const opts = (res.data && res.data.options) || [];
  if (!apply && res.ok) {
    this.designRead = { text, intent: res.data.intent };
    $("#design-apply").disabled = !(res.data.plan && res.data.plan.edits && res.data.plan.edits.length);
    $("#design-options").innerHTML = opts.map((o, i) => `<button data-design-option="${i + 1}" title="${esc(o.description || "")}">Apply option ${i + 1}: ${esc(o.name)}</button>`).join("");
    $$("#design-options [data-design-option]").forEach((b) => b.addEventListener("click", () => DesignStudio.design(true, +b.dataset.designOption)));
  } else {
    this.designRead = null;
    $("#design-options").innerHTML = "";
    $("#design-apply").disabled = true;
    if (apply) this.refresh(res);
  }
};
$("#design-preview").addEventListener("click", () => DesignStudio.design(false));
$("#design-apply").addEventListener("click", () => DesignStudio.design(true));
$("#design-text").addEventListener("input", () => { $("#design-apply").disabled = true; });
DesignStudio.draftPlan = async function (button) {
  const text = $("#brief-text").value.trim(), st = $("#brief-status");
  if (!text) { st.textContent = "Type the brief first: plot, rooms, area, facing."; $("#brief-text").focus(); return; }
  button.disabled = true;
  button.classList.add("busy");
  st.classList.remove("err");
  st.textContent = "Drafting plan options and building the best one: a minute or two. Progress and Cancel are in the bar at the bottom.";
  const res = await App.call("ai_plan", { text });
  button.classList.remove("busy");
  button.disabled = false;
  log(res.ok, res.text);
  st.textContent = res.ok ? "" : (res.text || "The plan could not be drafted.");
  st.classList.toggle("err", !res.ok);
  if (!res.ok) return;
  this.refresh(res);
  this.planOptions(res.data.options || [], res.data.recommended, res.data.review);
};
// AI4-2: the drafted options side by side (engine-drawn plan SVG), each with its advantages and disadvantages
DesignStudio.planOptions = function (opts, current, review) {
  const li = (xs) => xs.map((x) => `<li>${esc(x)}</li>`).join("");
  const tx = (x) => (typeof x === "string" ? x : x && (x.detail || x.text || x.message || x.id) || "");
  const order = opts.map((o, i) => i).sort((x, y) => ((opts[x].review && opts[x].review.rank) || 99) - ((opts[y].review && opts[y].review.rank) || 99) || x - y);
  const why = (r) => {
    if (!r) return "";
    const fails = (r.code_failed || []).map(tx).filter(Boolean), adv = (r.advisory || []).filter((a) => a && a.ok === false), aif = ((r.ai && r.ai.findings) || []).map((f) => (f.advisory ? "Advice: " : "") + tx(f.rule || f.text || f));
    return `<details class="plan-why" open><summary>Why this score</summary>${(r.why || []).length ? `<ul>${li(r.why.map(tx))}</ul>` : ""}
      ${fails.length ? `<h4 class="pw-bad">Fails a code check</h4><ul class="pw-bad">${li(fails)}</ul>` : '<p class="hint">Passes every code check.</p>'}
      ${adv.length ? `<h4>Advice</h4><ul>${adv.map((a) => `<li>${esc(a.detail || a.why || a.id)}${a.fix ? `<small>Fix: ${esc(a.fix)}</small>` : ""}</li>`).join("")}</ul>` : ""}
      ${(r.vastu || []).length ? `<h4>Vastu (optional)</h4><ul>${li(r.vastu.map(tx))}</ul>` : ""}${aif.length ? `<h4>AI reading</h4><ul>${li(aif)}</ul>` : ""}
      <p class="hint">Every rule and its fix: <button type="button" class="link plan-qa">Open Check</button></p></details>`;
  };
  const fb = review && review.fallback;
  const few = opts.length && opts.length < 3 ? (opts.find((o) => o.options_note) || {}).options_note : null; // fewer options than asked for: say why
  $("#plan-options").innerHTML = (fb ? `<p class="hint plan-fb" role="status">A smaller plan was offered: ${esc(fb.reason || "the full brief did not fit")}${fb.passes_every_code_check === true ? " It passes every code check." : fb.passes_every_code_check === false ? " It still fails a code check." : ""}</p>` : "") +
    (opts.length ? `<p class="hint plan-count">${opts.length === 1 ? "One plan option" : opts.length + " plan options"}, best first.${few ? ` Why not more: ${esc(few)}.` : opts.length === 1 ? " The other arrangements did not meet the planning rules on this plot." : ""}</p>` : "") +
    order.map((i) => { const o = opts[i], r = o.review;
      return `<div class="card${o.key === current ? " current" : ""}">
    <h3>Option ${esc(o.key)}${o.key === current ? " (built)" : ""}${r && r.rank ? ` <small>#${esc(r.rank)}</small>` : ""}${r && r.combined != null ? ` <span class="plan-score">${esc((+r.combined * (r.combined <= 1 ? 10 : 1)).toFixed(1))}/10</span>` : ""}</h3>
    ${r && r.headline ? `<p><b>${esc(r.headline)}</b></p>` : ""}<p class="hint">${esc(o.title)}; ${o.floors > 1 ? o.floors + " floors; " : ""}${o.checks_passed}/${o.checks} checks, ${o.carpet_m2} m2${r && r.rule_score != null ? `; rules ${esc(r.rule_score)}` : ""}${r && r.ai_score != null ? `, AI ${esc(r.ai_score)}` : ""}</p>
    <div class="plan-svg">${o.svg_text || ""}</div><ul class="pros">${li(o.pros || [])}</ul><ul class="cons">${li(o.cons || [])}</ul>${why(r)}
    ${o.key === current ? "" : `<button data-use="${i}" data-needs-engine>Build option ${esc(o.key)}</button>`}</div>`; }).join("");
  $$("#plan-options .plan-qa").forEach((b) => b.addEventListener("click", () => { const n = $('nav button[data-tab="qa"]'); if (n) n.click(); }));
  $$("#plan-options [data-use]").forEach((b) => b.addEventListener("click", async () => {
    b.disabled = true;
    b.classList.add("busy");
    const o = opts[+b.dataset.use];
    const r = await App.call("plan_use", { folder: o.folder, label: `Plan option ${o.key}` });
    b.classList.remove("busy");
    b.disabled = false;
    log(r.ok, r.text);
    if (r.ok) { this.refresh(r); this.planOptions(opts, o.key); }
  }));
};
// AI4-1 / AI4-6: a plan change in words -> a checked preview version -> build it
DesignStudio.planEdit = async function (button) {
  const text = $("#plan-edit-text").value.trim();
  if (!text) return;
  button.disabled = true;
  button.classList.add("busy");
  const res = await App.call("plan_edit", { text, ai: $("#instruct-ai").checked, floor: +$("#plan-floor").value });
  button.classList.remove("busy");
  button.disabled = false;
  log(res.ok, res.text);
  this.showPlanEdit(res, text);
};
DesignStudio.showPlanEdit = function (res, text) {
  const d = res.data || {};
  const qs = (d.questions || []).map((q) => `<p class="hint"><b>Question:</b> ${esc(q)}</p>`).join("");
  const no = (d.refused || []).map((r) => `<li>${esc(r.text)}: ${esc(r.why)}</li>`).join("");
  if (!res.ok || !d.folder) { $("#plan-edit-result").innerHTML = qs + (no ? `<ul class="cons">${no}</ul>` : ""); return; }
  const rows = (d.compare || []).map((c) => `<tr><td>${esc(c.name)}${c.was ? ` (was ${esc(c.was)})` : ""}</td><td>${c.area_before ?? "-"}</td><td>${c.area_after ?? "-"}</td></tr>`).join("");
  const im = d.impact ? `<p class="hint"><b>This change reaches:</b> rooms ${esc([...d.impact.rooms.changed, ...d.impact.rooms.neighbours].join(", "))}${
    d.impact.rooms.above_or_below.length ? `; above / below: ${esc(d.impact.rooms.above_or_below.join(", "))}` : ""}; walls ${d.impact.regenerate.walls.length};
    documents: ${esc(d.impact.documents.slice(0, 4).join(", "))}${d.impact.documents.length > 4 ? "…" : ""}</p>` : "";
  $("#plan-edit-result").innerHTML = im + `<div class="pair"><div><p class="hint">Before</p><div class="plan-svg">${d.before_svg_text}</div></div>
    <div><p class="hint">After (version ${d.version})</p><div class="plan-svg">${d.after_svg_text}</div></div></div>
    <ul class="pros">${(d.applied || []).map((a) => `<li>${esc(a.done)}</li>`).join("")}</ul>${no ? `<ul class="cons">${no}</ul>` : ""}${qs}
    ${rows ? `<table><thead><tr><th>Room</th><th>m2 before</th><th>m2 after</th></tr></thead><tbody>${rows}</tbody></table>` : ""}
    <div class="row"><button id="plan-edit-build" class="primary" data-needs-engine>Build this version</button></div>`;
  $("#plan-edit-build").addEventListener("click", async (e) => {
    e.currentTarget.disabled = true;
    const r = await App.call("plan_use", { folder: d.folder, label: `Plan edit: ${text.slice(0, 60)}`, partial: d.furniture_only ? d.changed_rects : undefined });
    log(r.ok, r.text);
    if (r.ok) { this.refresh(r); $("#plan-edit-result").innerHTML = ""; $("#plan-edit-text").value = ""; }
  });
};
DesignStudio.planVersions = async function () {
  const res = await App.call("plan_versions", {});
  log(res.ok, res.text);
  if (!res.ok) return;
  const rows = res.data.versions.slice().reverse();
  $("#plan-edit-result").innerHTML = `<table><tbody>${rows.map((v, i) => `<tr><td>${v.option ? "Option " + esc(v.option) + ", " : ""}v${v.version}</td>
    <td>${esc(v.label)}</td><td>${esc(v.time)}</td><td>${v.current ? "built" : `<button data-v="${i}">Build</button>`}</td></tr>`).join("")}</tbody></table>`;
  $$("#plan-edit-result [data-v]").forEach((b) => b.addEventListener("click", async () => {
    b.disabled = true;
    const v = rows[+b.dataset.v];
    const r = await App.call("plan_use", { folder: v.folder, label: `Plan version: ${v.label}` });
    log(r.ok, r.text);
    if (r.ok) { this.refresh(r); this.planVersions(); }
  }));
};
$("#plan-edit-preview").addEventListener("click", (e) => DesignStudio.planEdit(e.currentTarget));
$("#plan-edit-text").addEventListener("keydown", (e) => { if (e.key === "Enter") DesignStudio.planEdit($("#plan-edit-preview")); });
$("#plan-versions").addEventListener("click", () => DesignStudio.planVersions());
// ---------- AI5: AI Design (references -> alternatives -> build; assistant; furniture from a photo) ----------
const AIDesign = {
  ROLES: ["ceiling", "walls", "floor", "furniture", "lighting", "palette"],
  refs(list) {
    if (!list || !list.length) { $("#aid-refs").innerHTML = "no photos yet"; return; }
    $("#aid-refs").innerHTML = list.map((r) => `<div class="row wrap" data-ref="${r.index}"><b>${r.index}: ${esc(r.name)}</b>
      ${this.ROLES.map((k) => `<label class="row"><input type="checkbox" data-role="${k}" ${(r.roles || []).includes(k) ? "checked" : ""}> ${k}</label>`).join("")}
      <select data-crop aria-label="Use part of the photo">${["whole", "left", "right", "top", "bottom", "centre"].map((c) =>
        `<option ${(r.crop || "whole") === c ? "selected" : ""}>${c}</option>`).join("")}</select></div>`).join("");
    $$("#aid-refs [data-ref]").forEach((row) => {
      const send = async (extra) => {
        const roles = [...row.querySelectorAll("[data-role]:checked")].map((x) => x.dataset.role);
        const r = await App.call("ai_design_set_ref", Object.assign({ index: +row.dataset.ref, roles }, extra || {}));
        log(r.ok, r.text);
      };
      row.querySelectorAll("[data-role]").forEach((x) => x.addEventListener("change", () => send()));
      row.querySelector("[data-crop]").addEventListener("change", (e) => send({ crop: e.target.value }));
    });
  },
  context(c) {
    if (!c) return;
    const room = c.room ? `${c.room.name || c.room.id} (${c.room.type || "room"}, ${c.room.area_m2 ?? "?"} m2)` : "no room";
    $("#aid-context").textContent = `Selected: ${room}${c.piece ? ", piece: " + c.piece.name : ""}; scope: ${c.scope}`;
  },
  async status() {
    const r = await App.call("ai_design_status", {});
    if (!r.ok) { log(false, "AI Design status not loaded: " + r.text); return; }
    this.context(r.data.context);
    this.refs(r.data.references);
  },
  show(d) {
    const comp = d.composition || {};
    const src = Object.entries(comp.sources || {}).map(([k, v]) => `${k}: image ${v}`).join(", ");
    const notes = [...(comp.conflicts || []), ...(comp.notes || [])].map((n) => `<li>${esc(n)}</li>`).join("");
    const ch = (c) => Object.entries(c).filter(([k]) => k !== "sources").map(([k, v]) => `<li>${esc(k)}: ${esc(typeof v === "object" ? JSON.stringify(v) : String(v))}</li>`).join("");
    const imgs = (d.images || []).map((im) => `<tr><td>${im.image}</td><td>${esc(im.room_type || "")} ${esc(im.style || "")}</td>${this.ROLES.slice(0, 5).map((k) =>
      `<td title="${esc((im.parts[k] || {}).shows || "not shown")}">${Math.round(((im.parts[k] || {}).confidence || 0) * 100)}%</td>`).join("")}
      <td>${(im.colours || []).map((c) => `<span class="chip" style="background:rgb(${c.rgb.join(",")})"><b>${Math.round(c.share * 100)}%</b></span>`).join("")}</td></tr>`).join("");
    const table = imgs ? `<table><thead><tr><th>Image</th><th>Reads as</th>${this.ROLES.slice(0, 5).map((k) => `<th>${k}</th>`).join("")}<th>Colours</th></tr></thead><tbody>${imgs}</tbody></table>` : "";
    const qs = (d.questions || []).map((q) => `<li>${esc(q)}</li>`).join("");
    const as = (d.assumptions || []).map((q) => `<li>${esc(q)}</li>`).join("");
    const miss = (d.missing_pieces || []).length ? `<div class="row wrap"><span class="hint">The references show pieces this room lacks: ${d.missing_pieces.map(esc).join(", ")}</span>
      <button id="aid-pieces" data-needs-engine>Add them (plan preview)</button></div>` : "";
    $("#aid-result").innerHTML = `${table}<p class="hint">${esc(src)}</p>${notes ? `<ul class="cons">${notes}</ul>` : ""}
      ${qs ? `<p class="hint"><b>Before building, please confirm:</b></p><ul class="cons">${qs}</ul>` : ""}
      ${as ? `<p class="hint"><b>Assumptions:</b></p><ul>${as}</ul>` : ""}${miss}<div class="cards">${(d.alternatives || []).map((a) => `
      <div class="card${a.rejected_before ? " rejected" : ""}"><h3>${esc(a.key)}: ${esc(a.title)}${a.rejected_before ? " (rejected before)" : ""}</h3><p class="hint">${(a.why || []).map(esc).join("; ")}</p>
      <ul class="pros">${ch(a.changes || {})}</ul>${(a.not_applied || []).length ? `<ul class="cons">${a.not_applied.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}
      <button data-alt="${esc(a.key)}" data-needs-engine ${Object.keys(a.changes || {}).filter((k) => k !== "sources").length ? "" : "disabled"}>Build ${esc(a.key)}</button></div>`).join("")}</div>`;
    $$("#aid-result [data-alt]").forEach((b) => b.addEventListener("click", async () => {
      b.disabled = true;
      b.classList.add("busy");
      const r = await App.call("ai_design_apply", { key: b.dataset.alt });
      b.classList.remove("busy");
      b.disabled = false;
      log(r.ok, r.text);
    }));
    if ($("#aid-pieces")) $("#aid-pieces").addEventListener("click", async (e) => {
      e.currentTarget.disabled = true;
      const r = await App.call("ai_design_add_pieces", {});
      log(r.ok, r.text);
      DesignStudio.showPlanEdit(r, "AI Design: add the pieces the references show");
    });
  },
  async run(button) {
    button.disabled = true;
    button.classList.add("busy");
    const r = await App.call("ai_design_run", { text: $("#aid-text").value.trim(), scope: $("#aid-wall").checked ? "wall" : undefined });
    button.classList.remove("busy");
    button.disabled = false;
    log(r.ok, r.text);
    if (r.ok) { this.context(r.data.context); this.show(r.data); }
  },
  async chat(button) {
    const message = $("#aid-chat").value.trim();
    if (!message) return;
    button.disabled = true;
    button.classList.add("busy");
    const r = await App.call("ai_design_chat", { message });
    button.classList.remove("busy");
    button.disabled = false;
    log(r.ok, r.text);
    $("#aid-log").innerHTML = `<p><b>You:</b> ${esc(message)}</p><p><b>AI Design:</b> ${esc(r.text)}</p>` + $("#aid-log").innerHTML;
    $("#aid-chat").value = "";
    if (r.ok && r.data && r.data.alternatives) this.show(r.data);
  },
  async furniture(button, dims) {
    button.disabled = true;
    button.classList.add("busy");
    const args = { save: $("#aid-save").checked };
    if (dims) { args.dims = dims; args.image_path = this.lastPhoto; }
    const r = await App.call("ai_furniture_photo", args);
    button.classList.remove("busy");
    button.disabled = false;
    log(r.ok, r.text);
    if (!r.ok) return;
    if (!r.data.ask) { $("#aid-furniture-form").innerHTML = ""; return; }
    this.lastPhoto = r.data.image_path;
    $("#aid-furniture-form").innerHTML = `<p class="hint">${esc(r.text)}</p>${r.data.needs.map((n) => `<label class="row">${esc(n.label)}
      ${n.choices && n.choices.length ? `<select data-dim="${esc(n.key)}">${n.choices.map((c) => `<option ${c === n.suggested ? "selected" : ""}>${esc(c)}</option>`).join("")}</select>`
        : `<input data-dim="${esc(n.key)}" type="number" value="${n.suggested ?? ""}"> ${n.kind === "length" ? "mm" : ""}`}</label>`).join("")}
      <button id="aid-furniture-build" class="primary" data-needs-engine>Build with these sizes</button>`;
    $("#aid-furniture-build").addEventListener("click", (e) => {
      const dims = {};
      $$("#aid-furniture-form [data-dim]").forEach((el) => { dims[el.dataset.dim] = el.tagName === "SELECT" ? el.value : +el.value; });
      this.furniture(e.currentTarget, dims);
    });
  },
};
$("#aid-refresh").addEventListener("click", () => AIDesign.status());
$("#aid-add").addEventListener("click", async (e) => {
  e.currentTarget.disabled = true;
  const r = await App.call("ai_design_add_ref", {});
  e.currentTarget.disabled = false;
  log(r.ok, r.text);
  if (r.ok) AIDesign.refs(r.data.references);
});
$("#aid-clear").addEventListener("click", async () => { const r = await App.call("ai_design_clear", {}); log(r.ok, r.text); AIDesign.refs([]); $("#aid-result").innerHTML = ""; });
$("#aid-run").addEventListener("click", (e) => AIDesign.run(e.currentTarget));
$("#aid-send").addEventListener("click", (e) => AIDesign.chat(e.currentTarget));
$("#aid-chat").addEventListener("keydown", (e) => { if (e.key === "Enter") AIDesign.chat($("#aid-send")); });
$("#aid-furniture").addEventListener("click", (e) => AIDesign.furniture(e.currentTarget));
$("#aid-restyle").addEventListener("click", async (e) => {
  e.currentTarget.disabled = true;
  e.currentTarget.classList.add("busy");
  const r = await App.call("ai_restyle_piece", {});
  e.currentTarget.classList.remove("busy");
  e.currentTarget.disabled = false;
  log(r.ok, r.text);
});
$("#aid-sheet").addEventListener("click", async () => { const r = await App.call("ai_piece_sheet", {}); log(r.ok, r.text); });
window.AIDesign = AIDesign;
$("#brief-plan").addEventListener("click", (e) => DesignStudio.draftPlan(e.currentTarget));
DesignStudio.referenceAI = async function (button) {
  button.disabled = true;
  button.classList.add("busy");
  const kind = $("#ref-kind").value;
  const res = await App.call("ai_reference", { kind, target: $("#ref-target").value });
  button.classList.remove("busy");
  button.disabled = false;
  log(res.ok, res.text);
  if (res.ok && kind === "room") this.refresh(res);
};
$("#ref-ai").addEventListener("click", (e) => DesignStudio.referenceAI(e.currentTarget));
$("#ref-kind").addEventListener("change", () => { $("#ref-target").disabled = $("#ref-kind").value === "furniture"; });
$("#instruct-new").addEventListener("click", () => { DesignStudio.fresh = true; log(true, "The next instruction starts a new conversation."); });
DesignStudio.aiStatus = async function () {
  const res = await App.call("ai_status", {});
  const d = res.ok ? res.data : null;
  $("#ai-status").textContent = !d ? "engine not running" : !d.available ? "Ollama is not running" :
    d.model ? `model ${d.model}` : (d.note || "no model installed");
  $("#instruct-ai").disabled = !(d && d.model);
};
DesignStudio.aiStatus();
DesignStudio.modelsStatus = async function (open) {
  const res = await App.call("models_status", { open: open === true });
  $("#models-status").textContent = res.ok ? (res.data.models ? `${res.data.models} models ready.` : "The library is empty.") : "";
};
DesignStudio.modelsStatus();
$("#models-open").addEventListener("click", () => DesignStudio.modelsStatus(true));

// Model library picker: the models of a kind, places one, opens a source, adds a download or the selection.
const Library = {
  seq: 0,
  async load(kind) {
    const seq = ++this.seq; // a slow reply for an earlier kind must not overwrite the list
    $("#lib-count").textContent = "Reading the library…";
    const res = await App.call("models_library", { kind: kind || "" });
    if (seq !== this.seq) return;
    if (!res.ok) return log(false, res.text);
    const d = res.data;
    const sel = $("#lib-kind");
    if (!sel.options.length) {
      sel.innerHTML = d.kinds.map((k) => `<option value="${esc(k)}">${esc(k.replace(/_/g, " "))}</option>`).join("");
      $("#lib-sources").innerHTML = d.sources.map((s) =>
        `<button data-source="${esc(s.id)}" title="${esc(s.note)}">${esc(s.name)}${s.what === "textures" ? " (textures)" : ""}</button>`).join("") +
        (d.advice ? `<p class="hint">${esc(d.advice)}</p>` : "");
      $$("#lib-sources button").forEach((b) => b.addEventListener("click", () => Library.source(b.dataset.source)));
    }
    if (d.kind) sel.value = d.kind;
    $("#lib-items").innerHTML = d.items.map((m) =>
      `<option value="${esc(m.path)}" data-rot="${Number(m.rot) || 0}">${esc(m.name)} — ${m.w} x ${m.d} x ${m.h} mm${m.rot ? `, turned ${m.rot}°` : ""}</option>`).join("");
    $("#lib-count").textContent = res.text;
    $("#lib-place").disabled = true;
  },
  kind() { return $("#lib-kind").value; },
  async source(id) { const res = await App.call("models_source", { source: id, kind: this.kind() }); log(res.ok, res.text); },
  async add(from) {
    const res = await App.call("models_add", { from, kind: this.kind(), rot: Number($("#lib-rot").value) });
    log(res.ok, res.text);
    if (res.ok) this.load(this.kind());
  },
};
$("#lib-kind").addEventListener("change", () => Library.load(Library.kind()));
["change", "click"].forEach((ev) => $("#lib-items").addEventListener(ev, () => { $("#lib-place").disabled = !$("#lib-items").value; }));
$("#lib-place").addEventListener("click", async () => {
  const opt = $("#lib-items").selectedOptions[0];
  if (!opt) return;
  const res = await App.call("models_place", { path: opt.value, rot: Number(opt.dataset.rot || 0) });
  log(res.ok, res.text);
});
$("#lib-folder").addEventListener("click", () => DesignStudio.modelsStatus(true));
$("#lib-add-file").addEventListener("click", () => Library.add("file"));
$("#lib-add-selection").addEventListener("click", () => Library.add("selection"));
$$('nav button[data-tab="library"]').forEach((b) => b.addEventListener("click", () => Library.load(Library.kind() || "sofa"), { once: true })); // filled once: an add reloads it
$("#instruct-text").addEventListener("keydown", (e) => { if (e.key === "Enter") DesignStudio.instruct($("#instruct-apply")); });
$("#reference-pick").addEventListener("click", (e) => DesignStudio.reference(e.currentTarget));
$("#concept").addEventListener("change", () => DesignStudio.describe());
$("#concept-apply").addEventListener("click", (e) => DesignStudio.apply(e.currentTarget));
window.DesignStudio = DesignStudio;
$("#house-analyse").addEventListener("click", (e) => HouseUI.analyse(e.currentTarget));
$("#house-build").addEventListener("click", (e) => HouseUI.build(e.currentTarget));
window.HouseUI = HouseUI;
// ---------- Furniture Studio ----------
const Studio = {
  data: null,

  async load() {
    const res = await App.call("furniture_catalog");
    if (!res.ok) { log(false, "Furniture Studio not loaded: " + res.text); return; }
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

  showManufacturing(d) {
    const row = (cells) => `<tr>${cells.map((c) => `<td>${esc(c)}</td>`).join("")}</tr>`;
    const table = (head, rows) => `<table><thead><tr>${head.map((h) => `<th>${esc(h)}</th>`).join("")}</tr></thead><tbody>${rows.map(row).join("")}</tbody></table>`;
    const warn = d.oversize.length ? `<div class="assume"><strong>Longer than a sheet (not nested):</strong> ${esc(d.oversize.join(", "))}</div>` : "";
    $("#fs-manufacturing-out").innerHTML =
      `<p><strong>${esc(d.item)}</strong>: ${d.cabinets} cabinet(s), ${d.parts} panels, ${d.joints} joints, ${d.sheets_total} sheets, ` +
      `${d.banding_total_m} m edge banding. DXF: ${d.dxf.read_back} of ${d.dxf.files} read back, in <code>${esc(d.dxf.dir)}</code></p>${warn}` +
      table(["Board", "Thickness", "Sheets"], d.sheets.map((s) => [s.board, s.t, s.sheets])) +
      table(["Edge band", "Metres"], d.banding.map((b) => [`${b.mm} mm`, b.m])) +
      table(["Hardware", "Qty", "Unit price (indicative)"], d.hardware.map((h) => [h.item, h.qty, h.unit_price])) +
      (d.cost && d.cost.rows ? table(["Cost item", "Qty", "Unit", "Rate", "Amount"], d.cost.rows.map((c) => [c.item, c.qty, c.unit, c.rate, c.amount]))
        + `<p><strong>Total (indicative ${esc(d.cost.currency || "")}): ${esc(d.cost.total)}</strong></p>` : "");
  },

  showShopSheet(d) {
    const qc = d.qc || {};
    $("#fs-shop-sheet-out").innerHTML = `<p>Sheet ${esc(d.sheet)} at 1:${esc(d.scale)}, QC ${qc.pass ? "passed" : "flagged"}. ` +
      `<code>${esc(d.pdf || d.dxf || "")}</code></p>`;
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
$("#fs-manufacturing").addEventListener("click", (e) => App.run(e.target, "furniture_manufacturing", { entity: Studio.last }));
$("#fs-shop-sheet").addEventListener("click", (e) => App.run(e.target, "furniture_shop_sheet", { entity: Studio.last }));
$("#fs-nl").addEventListener("click", (e) => App.run(e.target, "furniture_nl", { entity: Studio.last, text: $("#fs-nl-text").value }));
const mtLoad = () => App.run($("#mt-load") || $("#mt-run"), "modelling_tools_list", {}); // the Show button is gone once the list is in
$("#mt-load").addEventListener("click", mtLoad);
$("#mt-run").addEventListener("click", (e) => App.run(e.target, "recipe_run", { name: $("#mt-recipes").value }));
$("#mt-examples").addEventListener("click", (e) => App.run(e.target, "recipe_examples", {}));
$("#mt-list").addEventListener("click", (e) => { const id = e.target.dataset.mt; if (id) App.run(e.target, "modelling_tool", { tool: id }); });
$("#fs-fit").addEventListener("click", (e) => App.run(e.target, "furniture_fit", {}));
$("#st-terrain").addEventListener("click", (e) => App.run(e.target, "terrain_from_contours", {}));
$("#st-massing").addEventListener("click", (e) => App.run(e.target, "site_massing_build", { setback: $("#st-setback").value, far: $("#st-far").value,
  coverage_pct: $("#st-cov").value, height_limit: $("#st-hmax").value }));
$("#fs-schedule-export").addEventListener("click", (e) => App.run(e.target, "furniture_schedule_export"));

// Tells Ruby what the page actually rendered (used by the in-SketchUp self-test).
function report() {
  sketchup.report(JSON.stringify({
    tabs: $$("nav button").map((b) => b.textContent),
    // a module is "available" if it has at least one button that is not permanently unavailable
    available: $$("main section.tab").map((s) => !!s.querySelector("button:not([aria-disabled])")), // one per nav tab (not the Command bar)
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

const Dashboard = {
  async load() {
    const r = await App.call("dashboard", { search: $("#dash-search").value });
    log(r.ok, r.text);
    if (!r.ok) return;
    const d = r.data;
    $("#dash-health").innerHTML = `<h3>Health</h3><table><tbody>${(d.health || []).map((c) =>
      `<tr><td>${c.ok ? "ok" : "<b>check</b>"}</td><td>${esc(c.check)}</td><td>${esc(c.detail)}${c.fix ? " - " + esc(c.fix) : ""}</td></tr>`).join("")}</tbody></table>`;
    const c = d.current || {};
    $("#dash-current").innerHTML = c.rooms === undefined ? "<p class=\"hint\">No house in this model yet.</p>" :
      `<h3>This project</h3><p>${c.rooms} rooms on ${c.storeys} storeys · plan ${esc(c.progress.plan)} · ${c.progress.scenes} AI scenes · documents ${esc(c.progress.documents)}</p>
       <p>Backups: ${c.backups.plan_versions} plan versions, ${c.backups.design_history} design states</p>
       <ul>${(c.activity || []).map((a) => `<li>${esc(a)}</li>`).join("")}</ul>` +
      ((d.warnings || []).length ? `<h3>Warnings</h3><ul>${d.warnings.map((w) => `<li class="cons">${esc(w)}</li>`).join("")}</ul>` : "");
    $("#dash-projects").innerHTML = `<h3>Recent projects</h3><table><thead><tr><th>Project</th><th>Updated</th><th>Rooms</th><th>Rules</th><th>Last</th></tr></thead><tbody>${
      (d.projects || []).map((p) => `<tr title="${esc(p.path)}"><td>${esc(p.title)}</td><td>${esc(p.updated)}</td><td>${p.rooms}</td><td>${esc(p.rules)}</td><td>${esc(p.last)}</td></tr>`).join("")}</tbody></table>`;
  },
};
$("#dash-refresh").addEventListener("click", () => Dashboard.load());
$("#dash-search").addEventListener("keydown", (e) => { if (e.key === "Enter") Dashboard.load(); });

$("#project-record").addEventListener("click", async (e) => {
  e.currentTarget.disabled = true;
  const r = await App.call("project_record", {});
  e.currentTarget.disabled = false;
  log(r.ok, r.text);
  if (!r.ok) return;
  $("#project-summary").textContent = r.data.summary.join(" · ");
  $("#project-recs").innerHTML = (r.data.recommendations || []).length ? `<ul>${r.data.recommendations.slice(0, 20).map((x) =>
    `<li class="${x.severity === "major" || x.severity === "critical" ? "cons" : ""}"><b>${esc(x.severity)}</b>: ${esc(x.recommendation)} - ${esc(x.action)}</li>`).join("")}</ul>` : "<p class=\"hint\">No recommendations.</p>";
});
const Budget = {
  async run(args, button) {
    const bs = $$("#budget-run, #budget-apply, #budget-compare");
    bs.forEach((b) => (b.disabled = true)); // one estimate at a time: a double click must not apply a grade twice
    button.classList.add("busy");
    const r = await App.call("project_budget", args);
    bs.forEach((b) => (b.disabled = false));
    button.classList.remove("busy");
    log(r.ok, r.text);
    if (!r.ok) return;
    const d = r.data;
    const rows = (d.quantities || []).map((q) => `<tr><td>${esc(q.name)}</td><td>${q.floor_m2}</td><td>${q.walls_m2}</td><td>${q.skirting_m}</td><td>${q.wardrobe_m}</td><td>${esc(q.finish.floor || "")}</td></tr>`).join("");
    const cmp = d.compare ? `<p><b>${Object.keys(d.compare.tiers).map((t) => `${esc(t)}: ${esc(d.compare.tiers[t].note)}`).join(" | ")}</b></p>` : "";
    $("#budget-result").innerHTML = `${esc(d.estimate.note)}${cmp}<table><thead><tr><th>Room</th><th>Floor m2</th><th>Walls m2</th><th>Skirting m</th><th>Wardrobe m</th><th>Floor finish</th></tr></thead><tbody>${rows}</tbody></table>`;
  },
};
$("#budget-run").addEventListener("click", (e) => Budget.run({ tier: $("#budget-tier").value }, e.currentTarget));
$("#budget-apply").addEventListener("click", (e) => {
  if (!$("#budget-tier").value) { log(false, "Pick a grade first, then apply it."); $("#budget-tier").focus(); return; }
  Budget.run({ tier: $("#budget-tier").value, apply: true }, e.currentTarget);
});
$("#budget-compare").addEventListener("click", (e) => Budget.run({ compare: ["economy", "luxury"] }, e.currentTarget));

// AI Spatial Copilot: plain words (or a longer instruction) -> the AI plans whitelisted ARCHITECT AI steps -> shown in plain words,
// then run one by one with progress and a result per step. Project rules, the conversation and questions back are kept per model.
const STEP_WORDS = {
  ai_plan: "Draft a floor plan from the brief", house_design: "Change the interior design", plan_edit: "Edit the drafted plan", plan_tool_apply: "Plan tool",
  house_qa: "Check the house against every rule", ai_review: "Cross-check with every connected AI", drawings: "Create plan and elevation scenes",
  presentation_views: "Create presentation views", render: "Save a 4K picture", render_photoreal: "Photoreal render", boq: "Bill of quantities",
  floor_opacity: "Wall / floor transparency", floor_set: "Storey heights and ceilings", presets_apply: "Apply an inspiration preset", object_set: "Resize or move the selected object",
  object_material_replace: "Replace a material on the selected object", viewport_look: "View look", ar_export: "Export for AR / VR", house_undo: "Undo the last house change",
  house_instruct: "Change the design in words", furnish_room: "Furnish the selected room", model_snapshot: "Picture of the model", room_generator_generate: "Build a room from a photo",
};
const REBUILDS = new Set(["ai_plan", "house_design", "plan_edit", "plan_tool_apply", "plan_use", "house_apply_concept", "house_instruct", "house_rebuild_room", "house_keep",
  "presets_apply", "floor_set", "house_from_drawing", "house_restore", "room_refs_generate", "house_coohom_import"]);
const stepWord = (a) => STEP_WORDS[a] || a.charAt(0).toUpperCase() + a.slice(1).replace(/_/g, " ");
const argWord = (v) => (typeof v === "string" ? (v.length > 220 ? `“${v.slice(0, 220)}…”` : `“${v}”`) : typeof v === "object" && v !== null ? JSON.stringify(v).slice(0, 160) : String(v));
// a rebuild's own report (part counts, cove notes, the QA list) is for the log: the step shows what changed
const shortText = (t) => String(t || "").replace(/: \d+ parts; [^\n]*/g, "");
const argsWords = (a) => Object.entries(a || {}).map(([k, v]) => `${k.replace(/_/g, " ")}: ${argWord(v)}`);

const Command = {
  files: [],
  plan: null,
  providers: [],
  state: [], // per step: pending | running | ok | err
  texts: [], // per step: the result text
  lastText: "",
  lastMode: "",
  undoable: 0,
  busy: false,
  say(ok, text) {
    const li = document.createElement("li");
    li.className = ok ? "ok" : "err";
    li.textContent = text;
    $("#cmd-log").prepend(li);
  },
  async providersLoad(r) {
    r = r || await App.call("ai_providers", {});
    if (!r.ok) { this.say(false, "AI list not loaded: " + r.text); return; }
    this.providers = r.data.providers;
    const pick = Store.get("aai-keep-cmd-ai") || $("#cmd-ai").value || "local"; // the AI chosen last time, once its key is still set
    fill($("#cmd-ai"), this.providers.filter((p) => p.configured).map((p) => [p.kind, p.kind === "local" ? "Local AI" : p.label + (p.internet ? " (uses the internet, your key)" : " (this computer)")]));
    $("#cmd-ai").value = this.providers.some((p) => p.configured && p.kind === pick) ? pick : "local";
  },
  async attach() {
    const r = await App.call("command_attach", {});
    if (!r.ok) return;
    this.files.push(r.data.path);
    this.filesShow();
  },
  filesShow() { // the attached photos go with every request until removed
    const box = $("#cmd-files");
    box.innerHTML = this.files.length ? `${esc(this.files.map((f, i) => `@photo${i + 1}: ${f.split(/[\\/]/).pop()}`).join(" · "))} <button type="button" class="link cmd-files-x">Remove photos</button>` : "";
    const x = box.querySelector(".cmd-files-x");
    if (x) x.addEventListener("click", () => { this.files = []; this.filesShow(); });
  },

  // -- project rules (per model) and conversation (last 20 turns, per model)
  async rulesLoad() {
    const r = await App.call("command_rules", {});
    if (r.ok) $("#cmd-rules").value = r.data.rules || "";
  },
  async rulesSave() {
    const r = await App.call("command_rules", { text: $("#cmd-rules").value });
    this.say(r.ok, r.ok ? "Project rules saved: they go with every request." : r.text);
  },
  async histLoad() {
    const r = await App.call("command_history", {});
    if (r.ok) this.histShow(r.data.history || []);
  },
  histShow(list) {
    $("#cmd-hist").innerHTML = list.map((h) => `<li class="${h.role === "you" ? "me" : h.ok === false ? "err" : "ok"}"><b>${h.role === "you" ? "You" : "Copilot"}</b> ${esc(h.text || "")}</li>`).join("") || "<li class=\"hint\">Nothing yet.</li>";
  },
  async histAdd(turn) {
    const r = await App.call("command_history", { add: Object.assign({ at: new Date().toISOString().slice(0, 16).replace("T", " ") }, turn) });
    if (r.ok) this.histShow(r.data.history || []);
  },

  // -- the context chip: the selected room, object and material and the open screen, which short requests apply to
  async ctxLoad() {
    if (this.ctxBusy) return; // a slow SketchUp must not pile up polls
    this.ctxBusy = true;
    try { await this.ctxFetch(); } finally { this.ctxBusy = false; }
  },
  async ctxFetch() {
    const tab = document.querySelector("nav button.active");
    const r = await App.call("command_context", { screen: tab ? tab.textContent.trim() : "" });
    const c = r.ok ? r.data : null, chip = $("#cmd-ctx");
    const parts = c ? [c.room, c.object, c.material].filter(Boolean) : [];
    chip.textContent = parts.length ? parts.join(" · ") : "";
    chip.hidden = !parts.length;
  },
  // -- one request
  boxText() { return $("#cmd-text").value.trim(); },
  reset() {
    this.plan = null;
    ["#cmd-plan", "#cmd-question", "#cmd-form", "#cmd-comply", "#cmd-out"].forEach((s) => ($(s).hidden = true));
  },
  open() { // make sure the copilot is visible and the page is at it
    $("#cmd").hidden = false;
    document.body.classList.remove("focus");
    $("#cmd").scrollIntoView({ block: "nearest" });
  },
  async go(opts = {}) {
    const text = (opts.text || this.boxText()).trim();
    this.open();
    if (!text) { this.say(false, "Type what to do first (or press Generate for a short form)."); $("#cmd-text").focus(); return; }
    if (this.busy) return;
    this.busy = true;
    this.lastText = text;
    this.lastMode = opts.mode || "";
    $("#cmd-go").disabled = true;
    this.reset();
    this.status("Planning with " + $("#cmd-ai").selectedOptions[0].textContent + "…");
    this.histAdd({ role: "you", text });
    const tab = document.querySelector("nav button.active");
    // never stuck on "Planning…": a local AI busy with another GPU job (measured 7 min, 2026-11-15) gives way after 2 minutes
    const r = await Promise.race([App.call("command_plan", { text, provider: $("#cmd-ai").value, attached: this.files, mode: this.lastMode, screen: tab ? tab.textContent.trim() : "" }),
      new Promise((res) => setTimeout(() => res({ ok: false, text: "The planning AI did not answer within 2 minutes: it may be busy with another job on this computer. Try again in a moment, or connect a cloud AI under AI keys." }), 120000))]);
    this.busy = false;
    $("#cmd-go").disabled = false;
    this.status("");
    if (!r.ok) {
      this.say(false, r.text);
      // the planner AI did not answer: the two most direct routes are still offered, never a dead end
      const direct = opts.fallback || (this.lastMode === "modify" ? [{ action: "house_design", args: { text, apply: true }, why: "your words applied to the design" }]
        : this.lastMode === "generate" ? [{ action: "ai_plan", args: { text }, why: "your words read as a brief" }] : null);
      if (direct) { this.showPlan(direct, "The planning AI did not answer, so this is the direct route for your words."); this.histAdd({ role: "ai", ok: false, text: r.text }); }
      return;
    }
    (r.data.notes || []).forEach((n) => this.say(false, n));
    if (r.data.question) { this.showQuestion(r.data.question); this.histAdd({ role: "ai", text: r.data.question.text }); return; }
    this.histAdd({ role: "ai", text: `${r.data.reply || r.text}${r.data.steps.length ? "  Steps: " + r.data.steps.map((s) => stepWord(s.action)).join(", ") : ""}` });
    if (!r.data.steps.length) { this.say(true, r.data.reply || "Nothing in ARCHITECT AI does that yet."); return; }
    this.showPlan(r.data.steps, r.data.reply || "");
  },
  status(t) { $("#cmd-status").textContent = t; $("#cmd-status").hidden = !t; },
  showQuestion(q) {
    $("#cmd-q").textContent = q.text;
    const box = $("#cmd-q-opts");
    box.innerHTML = "";
    (q.options || []).forEach((o) => {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = o;
      b.addEventListener("click", () => this.go({ text: `${this.lastText}\nAnswer to your question "${q.text}": ${o}`, mode: this.lastMode }));
      box.appendChild(b);
    });
    const other = document.createElement("button");
    other.type = "button";
    other.textContent = "Type my own answer";
    other.addEventListener("click", () => { $("#cmd-text").value = this.lastText + "\n"; $("#cmd-text").focus(); });
    box.appendChild(other);
    $("#cmd-question").hidden = false;
  },
  // the project rules travel with every step that takes text (the server adds them to planned steps; steps built here get them now)
  withRules(steps) {
    const rules = $("#cmd-rules").value.trim();
    if (rules) steps.forEach((s) => { const a = s.args || {}; if (["ai_plan", "house_design", "plan_edit", "house_instruct"].includes(s.action) && typeof a.text === "string" && !a.text.includes(rules)) a.text += `
Rules to follow: ${rules}`; });
    return steps;
  },
  showPlan(steps, reply) {
    this.plan = this.withRules(steps);
    this.state = steps.map(() => "pending");
    this.texts = steps.map(() => "");
    this.undoable = 0;
    $("#cmd-reply").textContent = reply;
    $("#cmd-undo").hidden = true;
    $("#cmd-run").hidden = false;
    this.renderSteps();
    $("#cmd-plan").hidden = false;
    $("#cmd-run").textContent = steps.length > 1 ? `Run all ${steps.length} steps` : "Run";
    if ($("#cmd-auto").checked) this.runAll();
  },
  renderSteps() {
    const li = (s, i) => {
      const st = this.state[i];
      const args = argsWords(s.args).map((a) => `<code>${esc(a)}</code>`).join("");
      return `<li class="st-${st}"><div class="st-head"><b>${esc(stepWord(s.action))}</b><span class="st-badge">${{ pending: "to do", running: "running…", ok: "done", err: "failed" }[st]}</span></div>` +
        (s.why ? `<div class="hint">${esc(s.why)}</div>` : "") + (args ? `<div class="st-args">${args}</div>` : "") +
        `<div class="st-res" aria-live="polite">${esc(shortText(this.texts[i]))}</div>` +
        (st === "pending" || st === "err" ? `<button type="button" class="st-one" data-i="${i}">${st === "err" ? "Try this step again" : "Run this step"}</button>` : "") + "</li>";
    };
    $("#cmd-steps").innerHTML = this.plan.map(li).join("");
    $$("#cmd-steps .st-one").forEach((b) => b.addEventListener("click", () => this.runFrom(+b.dataset.i, true)));
  },
  async runOne(i) {
    const s = this.plan[i];
    const args = Object.assign({}, s.args);
    if (s.action === "panel_size") { args.screen_w = window.screen.availWidth; args.screen_h = window.screen.availHeight; }
    this.state[i] = "running";
    this.renderSteps();
    const t0 = Date.now();
    this.tick = setInterval(() => { this.texts[i] = `Working… ${Math.round((Date.now() - t0) / 1000)} s`; const n = $$("#cmd-steps .st-res")[i]; if (n && this.state[i] === "running" && !this.jobMsg) n.textContent = this.texts[i]; }, 1000);
    const r = await App.call("command_run", { steps: [{ action: s.action, args, why: s.why }], attached: this.files });
    clearInterval(this.tick);
    this.jobMsg = "";
    const l = ((r.data && r.data.log) || [])[0];
    const ok = !!(r.ok && (!l || l.ok));
    this.state[i] = ok ? "ok" : "err";
    this.texts[i] = (l && l.text) || r.text || "";
    if (ok && REBUILDS.has(s.action)) this.undoable++;
    this.renderSteps();
    this.say(ok, `${stepWord(s.action)}: ${this.texts[i].split("\n")[0]}`);
    return ok;
  },
  async runFrom(i, onlyOne) {
    if (!this.plan || this.busy) return;
    this.busy = true;
    $("#cmd-run").disabled = true;
    let ok = true;
    for (let k = i; k < this.plan.length && ok; k++) {
      if (this.state[k] === "ok") continue;
      ok = await this.runOne(k);
      if (onlyOne) break;
    }
    this.busy = false;
    $("#cmd-run").disabled = false;
    const done = this.state.filter((x) => x === "ok").length;
    this.histAdd({ role: "ai", ok, text: ok ? `Ran ${done} of ${this.plan.length} step(s).` : `Stopped: ${this.texts[this.state.indexOf("err")] || "a step failed"}` });
    $("#cmd-undo").hidden = this.undoable === 0;
    $("#cmd-run").hidden = done === this.plan.length;
    if (ok && done === this.plan.length) this.say(true, `Done: ${done} step(s).`);
  },
  runAll() { return this.runFrom(0, false); },
  async undo() {
    $("#cmd-undo").disabled = true;
    let n = 0;
    while (this.undoable > 0) {
      const r = await App.call("house_undo", {});
      this.say(r.ok, r.text);
      if (!r.ok) break;
      this.undoable--;
      n++;
    }
    $("#cmd-undo").disabled = false;
    $("#cmd-undo").hidden = this.undoable === 0;
    if (n) this.say(true, `Undid ${n} house change(s). Other changes: Edit > Undo in SketchUp.`);
  },
  editText() { this.reset(); $("#cmd-text").value = this.lastText; $("#cmd-text").focus(); },

  // -- the four buttons
  generate() {
    this.open();
    if (this.boxText()) return this.go({ mode: "generate" });
    this.reset();
    $("#cmd-form-title").textContent = "What should it create?";
    $("#cmd-form").dataset.kind = "generate";
    $("#cmd-form-kind").hidden = false;
    $("#cmd-form-chips").innerHTML = "";
    $("#cmd-form").hidden = false;
    $("#cmd-form-text").focus();
  },
  formGo() {
    const kind = $("#cmd-form-kind").value, d = $("#cmd-form-text").value.trim();
    this.lastMode = "generate";
    const need = (what) => { if (!d) { this.say(false, `Say ${what} first.`); $("#cmd-form-text").focus(); return false; } return true; };
    if ($("#cmd-form").dataset.kind === "modify") { if (!need("what to change")) return; $("#cmd-form").hidden = true; this.lastText = d; return this.showPlan([{ action: "house_design", args: { text: d, apply: true }, why: "your words applied to the selected room, or the whole house" }], ""); }
    const plans = {
      plan: () => need("the brief (plot, rooms, style, rules)") && [{ action: "ai_plan", args: { text: d }, why: "drafts options A-C and builds the best one" }],
      room: () => need("how the room should look") && [{ action: "house_design", args: { text: d, apply: true }, why: "applied to the selected room, or the whole house" }],
      furniture: () => need("which furniture") && null,
      drawings: () => [{ action: "drawings", args: {}, why: "plan and elevation scenes" }, { action: "presentation_views", args: {}, why: "presentation cameras" }],
      render: () => [{ action: "render_photoreal", args: {}, why: "V-Ray render of the current view" }],
    };
    const steps = plans[kind]();
    if (steps === false) return;
    $("#cmd-form").hidden = true;
    if (steps) { this.lastText = d || stepWord(steps[0].action); this.showPlan(steps, ""); return; }
    $("#cmd-text").value = `Add furniture: ${d}`; // furniture has many routes: the planner picks one
    this.go({ mode: "generate" });
  },
  async modify() {
    this.open();
    const t = this.boxText();
    if (!t) {
      this.reset();
      $("#cmd-form-title").textContent = "What should change? (applies to the selected object or room, else the whole house)";
      $("#cmd-form").dataset.kind = "modify";
      $("#cmd-form-kind").hidden = true;
      $("#cmd-form-chips").innerHTML = ["Make it warmer", "More storage", "Japandi style", "Lighter floor", "Cove ceiling with warm light"].map((c) => `<button type="button" data-t="${esc(c)}">${esc(c)}</button>`).join("");
      $$("#cmd-form-chips button").forEach((b) => b.addEventListener("click", () => { $("#cmd-form-text").value = b.dataset.t; $("#cmd-form-text").focus(); }));
      $("#cmd-form").hidden = false;
      $("#cmd-form-text").focus();
      return;
    }
    const sel = await App.call("object_selected", {});
    if (sel.ok && sel.data && sel.data.selected) return this.go({ mode: "modify" }); // an object is selected: the AI picks the object_* steps
    this.lastText = t;
    this.reset();
    this.histAdd({ role: "you", text: t });
    this.showPlan([{ action: "house_design", args: { text: t, apply: true }, why: "applied to the selected room, or the whole house; walls and openings never move" }], "");
  },
  async optimise() {
    this.open();
    this.reset();
    this.status("Asking every connected AI to score the plan…");
    let r = await App.call("ai_review", { what: "plan" });
    if (!r.ok) r = await App.call("ai_review", { what: "design" });
    this.status("");
    const out = $("#cmd-out");
    out.hidden = false;
    out.textContent = r.text || "";
    $("#cmd-out-fix").hidden = !(r.ok && r.data && (r.data.reviews || []).some((x) => (x.findings || []).length));
    this.findings = r.ok && r.data ? (r.data.reviews || []).flatMap((x) => (x.findings || []).slice(0, 4).map((f) => `${f.where}: ${f.problem}. Fix: ${f.fix}`)).slice(0, 8) : [];
    this.histAdd({ role: "ai", ok: r.ok, text: (r.text || "").split("\n")[0] });
    this.say(r.ok, (r.text || "").split("\n")[0]);
    if (!r.ok) $("#cmd-out").textContent += "\n\nBuild or draft a house first (Generate), then optimise it.";
  },
  fixFindings() { this.go({ mode: "optimise", text: "Fix these findings from the cross-check, changing as little as possible:\n- " + this.findings.join("\n- ") }); },
  async comply() {
    this.open();
    this.reset();
    this.status("Checking every rule…");
    const r = await App.call("house_qa", {});
    this.status("");
    const box = $("#cmd-comply");
    box.hidden = false;
    if (!r.ok) { box.innerHTML = `<p class="hint">${esc(r.text)}</p>`; this.say(false, r.text); return; }
    const fails = (r.data.results || []).filter((x) => x.result === "fail");
    this.say(true, r.text);
    this.fails = fails;
    box.innerHTML = `<p><b>${esc(r.text)}</b></p>` + (fails.length ? `<ul class="comply">${fails.map((f, i) => `<li><span><b>${esc(f.id)}</b> <i>${esc(f.severity)}</i> ${esc(f.description)}<br><small>${esc((f.evidence || []).slice(0, 2).map((e) => (typeof e === "string" ? e : JSON.stringify(e))).join("; "))}</small></span><button type="button" data-i="${i}">Fix this</button></li>`).join("")}</ul>` : '<p class="hint">Every rule passes.</p>');
    $$("#cmd-comply button[data-i]").forEach((b) => b.addEventListener("click", () => {
      const f = fails[+b.dataset.i];
      this.go({ mode: "comply", text: `Fix this failing rule in the house: ${f.id} ${f.description}. Evidence: ${(f.evidence || []).slice(0, 3).map((e) => (typeof e === "string" ? e : JSON.stringify(e))).join("; ")}. Suggested fix: ${f.fix || "see the rule"}` });
    }));
  },
};
$("#cmd-go").addEventListener("click", () => Command.go());
$("#cmd-text").addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); Command.go({ mode: Command.lastMode }); } });
$("#cmd-attach").addEventListener("click", () => Command.attach());
$("#cmd-run").addEventListener("click", () => Command.runAll());
$("#cmd-edit").addEventListener("click", () => Command.editText());
$("#cmd-undo").addEventListener("click", () => Command.undo());
$("#cmd-form-go").addEventListener("click", () => Command.formGo());
$("#cmd-out-fix").addEventListener("click", () => Command.fixFindings());
$("#cmd-rules-save").addEventListener("click", () => Command.rulesSave());
$("#cmd-hist-clear").addEventListener("click", async () => { const r = await App.call("command_history", { clear: true }); if (r.ok) Command.histShow([]); });
// the engine's job progress shows under the running step
{
  const was = App.job.bind(App);
  App.job = (j) => { was(j); if (Command.busy && j && j.status !== "done") { Command.jobMsg = `${Math.round((j.progress || 0) * 100)}% ${j.message || j.label || ""}`; const i = Command.state.indexOf("running"), n = $$("#cmd-steps .st-res")[i]; if (n) n.textContent = Command.jobMsg; } };
}
Command.providersLoad();
Command.rulesLoad();
setInterval(() => { if (!Command.busy && !document.hidden) Command.ctxLoad(); }, 3000);
Command.ctxLoad();
Command.histLoad();
// cross-check: every connected AI scores the plan or the design; the result lists each reviewer and what to fix
Command.review = async function (what, button) {
  button.disabled = true;
  button.classList.add("busy");
  $("#review-result").textContent = "Asking every connected AI…";
  const r = await App.call("ai_review", { what });
  button.classList.remove("busy");
  button.disabled = false;
  $("#review-result").textContent = r.text || "";
  log(r.ok && r.data && r.data.approved, (r.text || "").split("\n")[0]);
};
$("#review-plan").addEventListener("click", (e) => Command.review("plan", e.currentTarget));
$("#review-design").addEventListener("click", (e) => Command.review("design", e.currentTarget));

// AI13: floor and room navigators (Floor plan tab)
const Navigator = {
  async list() {
    const res = await App.call("navigator", {});
    log(res.ok, res.text);
    if (!res.ok) return;
    $("#nav-list").innerHTML = res.data.floors.map((f) => `<div class="nav-floor"><div class="row wrap">
        <button class="primary" data-floor="${esc(f.name)}">${esc(f.name)}</button>
        <button data-floor="${esc(f.name)}" data-zoom="1" title="Show this floor only and zoom to it">Zoom</button></div>
      <div class="row wrap">${f.rooms.map((r) => `<button data-floor="${esc(f.name)}" data-room="${esc(r.id)}" data-zoom="1"
        title="${esc(r.type || "")}${r.area_m2 ? ", " + r.area_m2 + " m2" : ""}">${esc(r.name || r.id)}</button>`).join("")}</div></div>`).join("");
  },
  async show(args) {
    const res = await App.call("navigator_show", args);
    log(res.ok, res.text);
  },
};
$("#nav-refresh").addEventListener("click", () => Navigator.list());
// ---- Cleaner panel: long tabs fold into titled sections; long hints fold to two lines ----
// Visual only: no id, class or handler the code above uses is changed. What is open is remembered on this computer.
(function tidy() {
  const store = Store;
  $$("section.tab").forEach((tab) => {
    const heads = [...tab.querySelectorAll("h2.sub")]; // also the ones inside a wrapper (the Design tab's house block)
    heads.forEach((h, i) => {
      const body = document.createElement("div");
      body.className = "fold-body";
      let el = h.nextElementSibling;
      while (el && !el.matches("h2.sub")) { const next = el.nextElementSibling; body.appendChild(el); el = next; }
      h.after(body);
      const key = "aai-fold2:" + tab.id + ":" + h.textContent.trim(); // fold2: every section starts open (the owner wants nothing hidden); the old shut states are dropped
      const open = store.get(key) !== "0";
      h.classList.add("fold");
      h.setAttribute("role", "button");
      h.tabIndex = 0;
      const set = (on, keep) => { h.setAttribute("aria-expanded", on ? "true" : "false"); body.hidden = !on; if (!keep) store.set(key, on ? "1" : "0"); };
      set(open, true); // only a fold the owner shuts himself is remembered
      const toggle = () => set(body.hidden);
      h.addEventListener("click", toggle);
      h.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggle(); } });
    });
  });
  $$("p.hint").forEach((p) => {
    if (p.textContent.trim().length < 190) return;
    p.classList.add("clamp");
    p.title = "Click (or press Enter) to read all of it";
    p.tabIndex = 0; // reachable and openable from the keyboard too
    p.setAttribute("role", "button");
    const flip = () => { p.classList.toggle("clamp"); p.setAttribute("aria-expanded", p.classList.contains("clamp") ? "false" : "true"); };
    p.setAttribute("aria-expanded", "false");
    p.addEventListener("click", flip);
    p.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); flip(); } });
  });
})();

// ---- The studio shell: top bar with mode tabs, left rail, Home (model view, quick tools, concepts, analysis, timeline),
//      the AI Spatial Copilot column and the status bar ----
// Progressive: every original control stays in the page and working; the new parts press the existing menu buttons and
// controls. Engine calls made here: model_snapshot, concept_images and panel_size (each guarded: no answer, nothing changes).
// Sun position (about 1° accuracy): altitude and bearing (degrees from north, clockwise) at a moment and place.
function sunAt(date, lat, lon) {
  const k = Math.PI / 180, d = date.getTime() / 86400000 - 10957.5; // days since J2000.0
  const g = (357.529 + 0.98560028 * d) * k, q = 280.459 + 0.98564736 * d;
  const L = (q + 1.915 * Math.sin(g) + 0.02 * Math.sin(2 * g)) * k, e = (23.439 - 0.00000036 * d) * k;
  const ra = Math.atan2(Math.cos(e) * Math.sin(L), Math.cos(L)), dec = Math.asin(Math.sin(e) * Math.sin(L));
  const gmst = (18.697374558 + 24.06570982441908 * d) * 15 * k;
  const H = gmst + lon * k - ra, f = lat * k;
  const alt = Math.asin(Math.sin(f) * Math.sin(dec) + Math.cos(f) * Math.cos(dec) * Math.cos(H));
  const az = Math.atan2(Math.sin(H), Math.cos(H) * Math.sin(f) - Math.tan(dec) * Math.cos(f)) / k + 180;
  return { alt: alt / k, az: ((az % 360) + 360) % 360 };
}
// today's path above the horizon (every 10 minutes) and sunrise / sunset (-0.833°, to the minute). The day is the
// site's own day when its UTC offset (hours) is given, else this computer's.
function sunDay(date, lat, lon, off) {
  let t0 = new Date(date); t0.setHours(0, 0, 0, 0);
  if (off != null) { const s = date.getTime() + off * 3600000; t0 = new Date(s - (s % 86400000) - off * 3600000); }
  const path = []; let rise = null, set = null, prev = null;
  for (let m = 0; m <= 1440; m++) {
    const t = new Date(t0.getTime() + m * 60000), a = sunAt(t, lat, lon);
    if (prev) { if (prev.alt < -0.833 && a.alt >= -0.833) rise = rise || t; if (prev.alt >= -0.833 && a.alt < -0.833) set = t; }
    if (m % 10 === 0 && a.alt > 0) path.push(a);
    prev = a;
  }
  return { path, rise, set };
}

// The one network use is the weather chip, and only after a city is set (its name goes to open-meteo.com).
(function look() {
  const store = Store;
  const el = (tag, cls, html) => { const n = document.createElement(tag); if (cls) n.className = cls; if (html) n.innerHTML = html; return n; };
  const svg = (d, cls) => `<svg viewBox="0 0 24 24" aria-hidden="true"${cls ? ` class="${cls}"` : ""}>${d}</svg>`;
  const I = { // thin-line icons, one path each
    home: "M4 11.5 12 4l8 7.5M6 10v9.5h12V10M10 19.5v-5h4v5",
    folder: "M3.5 7.5a2 2 0 0 1 2-2h4l2 2.5h7a2 2 0 0 1 2 2v7.5a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z",
    spark: "M12 3.5l1.9 5.1 5.1 1.9-5.1 1.9L12 17.5l-1.9-5.1L5 10.5l5.1-1.9zM18.5 15.5l.8 2.2 2.2.8-2.2.8-.8 2.2-.8-2.2-2.2-.8 2.2-.8z",
    grid: "M4.5 4.5h6v6h-6zM13.5 4.5h6v6h-6zM4.5 13.5h6v6h-6zM13.5 13.5h6v6h-6z",
    layers: "m12 4 9 4.5-9 4.5-9-4.5zM3.5 12.5 12 17l8.5-4.5M3.5 16.5 12 21l8.5-4.5",
    cube: "M12 3 20 7.5v9L12 21l-8-4.5v-9zM4 7.5l8 4.5 8-4.5M12 12v9",
    doc: "M6.5 3.5h8l4 4v13h-12zM14.5 3.5v4h4M9.5 12h6M9.5 15.5h6",
    building: "M4 20.5h16M6 20.5v-9h4v9M10 20.5v-16h6v16M16 20.5v-7h3v7M12.5 8h1M12.5 11.5h1M12.5 15h1",
    nodes: "M12 4.5a2.3 2.3 0 1 0 0 4.6 2.3 2.3 0 0 0 0-4.6zM5.5 15a2.3 2.3 0 1 0 0 4.6 2.3 2.3 0 0 0 0-4.6zM18.5 15a2.3 2.3 0 1 0 0 4.6 2.3 2.3 0 0 0 0-4.6zM10.8 8.8 6.6 15.2M13.2 8.8l4.2 6.4M7.8 17.3h8.4",
    chart: "M4 20.5h16M6 20.5v-6h3v6M10.5 20.5v-10h3v10M15 20.5V6h3v14.5",
    more: "M5.5 10.8a1.2 1.2 0 1 0 0 2.4 1.2 1.2 0 0 0 0-2.4zM12 10.8a1.2 1.2 0 1 0 0 2.4 1.2 1.2 0 0 0 0-2.4zM18.5 10.8a1.2 1.2 0 1 0 0 2.4 1.2 1.2 0 0 0 0-2.4z",
    layout: "M4.5 5.5h15v13h-15zM4.5 9.5h15M9.5 9.5v9",
    detail: "M5 4.5h14v15H5zM8.5 15l2.7-3.2 2 2 2.3-3.3",
    document: "M5 5.5h14v13H5zM8.5 9.5h7M8.5 13h4M14 15.3l1.3 1.3 2.4-2.8",
    present: "M4.5 5.5h15v11h-15zM12 16.5v3M8.5 19.5h7M12 9a2 2 0 1 0 0 4 2 2 0 0 0 0-4z",
    automate: "M12 3v3.5M12 17.5V21M3 12h3.5M17.5 12H21M12 8.5l1.2 2.3 2.3 1.2-2.3 1.2L12 15.5l-1.2-2.3L8.5 12l2.3-1.2zM6 6l1.6 1.6M18 6l-1.6 1.6M6 18l1.6-1.6M18 18l-1.6-1.6",
    search: "M10.5 4.5a6 6 0 1 0 0 12 6 6 0 0 0 0-12zM15 15l4.5 4.5",
    mic: "M12 3a3 3 0 0 0-3 3v6a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3zM5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v3M9 21h6",
    wave: "M5 10v4M8.5 7v10M12 4.5v15M15.5 8v8M19 10.5v3",
    sliders: "M4 7h9M17 7h3M4 12h3M11 12h9M4 17h11M19 17h1M15 5v4M9 10v4M17 15v4",
    leaf: "M5 19c0-8 5-13.5 14-14 .5 9-4 14-12 14zM5 19l8-8",
    shield: "M12 3.5l7 2.6v5.4c0 4.6-3 7.6-7 9-4-1.4-7-4.4-7-9V6.1zM9 12l2.2 2.2L15 10",
    plus: "M12 5v14M5 12h14",
    cad: "M4 8V4h4M16 4h4v4M20 16v4h-4M8 20H4v-4M8 8h8v8H8zM12 8v8",
    heart: "M12 19.5s-7-4.3-7-9.4A3.9 3.9 0 0 1 12 7.7a3.9 3.9 0 0 1 7 2.4c0 5.1-7 9.4-7 9.4z",
    left: "m14.5 6-6 6 6 6", right: "m9.5 6 6 6-6 6", down: "m6 9.5 6 6 6-6",
    eye: "M2.5 12s3.5-6.5 9.5-6.5 9.5 6.5 9.5 6.5-3.5 6.5-9.5 6.5S2.5 12 2.5 12zM12 9.2a2.8 2.8 0 1 0 0 5.6 2.8 2.8 0 0 0 0-5.6z",
    camera: "M4 8h3l1.6-2.5h6.8L17 8h3v11H4zM12 10.2a3.3 3.3 0 1 0 0 6.6 3.3 3.3 0 0 0 0-6.6z",
    expand: "M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5",
    check: "m6 12.5 4 4 8-9",
    bell: "M4 17.5h16M5.5 17.5a6.5 6.5 0 0 1 13 0M12 8V6M10.5 6h3M3.5 20.5h17",
    trend: "M4 19.5h16M6.5 15.5l3.5-4 3 2.5 4.5-6M17.5 8h-3.2M17.5 8v3.2",
    full: "M4.5 5.5h15v13h-15z", half: "M4.5 5.5h15v13h-15zM12 5.5v13",
  };
  const ic = (k, cls) => svg(`<path d="${I[k]}"/>`, cls);
  const calm = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const navBtn = (tab) => $(`nav button[data-tab="${tab}"]`);
  const navIcon = (tab) => { const s = navBtn(tab) && navBtn(tab).querySelector("svg"); return s ? s.outerHTML : ""; };
  const navLabel = (tab) => { const s = navBtn(tab) && navBtn(tab).querySelector("span"); return s ? s.textContent : tab; };
  const openTab = () => { const a = $("nav button.active"); return a ? a.dataset.tab : null; };
  // navigation only: press the existing menu button, then open the named section of that tab, or scroll to a part of it
  const go = (tab, section, target) => {
    const b = navBtn(tab);
    if (b) b.click();
    const h = section && $$(`#tab-${tab} h2.sub.fold`).find((x) => x.textContent.trim() === section);
    if (h && h.getAttribute("aria-expanded") !== "true") h.click();
    const to = h || (target && $(target));
    if (to && to.offsetParent) to.scrollIntoView({ block: "start", behavior: calm() ? "auto" : "smooth" });
    else $("main").scrollTop = 0;
  };
  // an engine call that can fail quietly: outside SketchUp, or before the engine knows the action, nothing changes
  const call = (action, args) => { try { return Promise.resolve(App.call(action, args)).catch(() => null); } catch (e) { return Promise.resolve(null); } };
  const picture = (u) => typeof u === "string" && /^(file:|data:image\/)/i.test(u); // the only image sources the engine sends
  const hooks = []; // run whenever the open tab changes
  const body = document.body, layout = $(".layout"), main = $("main"), nav = $("nav");
  body.classList.add("studio");
  nav.hidden = true; // the menu buttons stay in the page: the rail and the mode tabs press them

  // -- top bar: mark, mode tabs, ask box, panel size, new project
  $("#ext-version").insertAdjacentHTML("beforebegin", '<small class="tagline">Spatial Intelligence Studio</small>');
  const MODES = [["create", "Create", "home", ["dashboard"]], ["design", "Design", "layout", ["ai", "floorplan", "presets", "site"]], ["model", "Model", "cube", ["furniture", "interiors", "library", "inspector"]],
                 ["detail", "Detail", "detail", ["materials"]], ["document", "Document", "document", ["drawings", "boq"]], ["present", "Present", "present", ["render"]],
                 ["automate", "Automate", "automate", null]];
  const focusCmd = () => { body.classList.remove("focus"); focusSync(); $("#cmd-text").focus(); };
  const modes = el("div", "modes");
  modes.setAttribute("role", "navigation");
  modes.setAttribute("aria-label", "Workspace mode");
  MODES.forEach(([k, label, icon, tabs]) => {
    const b = el("button", "mode", `${ic(icon)}<span>${label}</span>`);
    b.type = "button";
    b.dataset.mode = k;
    if (!tabs) b.title = "Type a command for the AI Spatial Copilot";
    b.addEventListener("click", () => (tabs ? go(tabs[0]) : focusCmd()));
    modes.appendChild(b);
  });
  $(".brand").after(modes);
  const bar = $("header .row-tight");
  const ask = el("div", "ask", `${ic("search")}<input id="ask" type="text" maxlength="2000" placeholder="Ask Architect AI…" aria-label="Ask Architect AI" autocomplete="off">`);
  const sizer = el("div", "seg sizer");
  sizer.setAttribute("role", "group");
  sizer.setAttribute("aria-label", "Panel size");
  [["full", "Full", "Full panel: fill the screen"], ["half", "Half", "Half panel: half the screen wide"]].forEach(([m, label, tip]) => {
    const b = el("button", "", `${ic(m)}<span>${label}</span>`);
    b.type = "button";
    b.title = tip;
    b.dataset.size = m;
    b.addEventListener("click", async () => {
      const r = await call("panel_size", { mode: m, screen_w: window.screen.availWidth, screen_h: window.screen.availHeight });
      if (!r || !r.ok) return;
      store.set("aai-size", (r.data && r.data.mode) || m);
      sizeSync();
    });
    sizer.appendChild(b);
  });
  const sizeSync = () => $$(".sizer button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.size === store.get("aai-size") ? "true" : "false"));
  ask.hidden = true; // the copilot box is the one place to type: this top box only repeated it
  bar.prepend(ask, sizer);
  sizeSync(); // the last choice is only highlighted: the window is never resized on load
  const askIn = $("#ask"), cmdIn = $("#cmd-text");
  cmdIn.placeholder = "Describe or ask anything…";
  askIn.addEventListener("input", () => { cmdIn.value = askIn.value; });
  cmdIn.addEventListener("input", () => { askIn.value = cmdIn.value; });
  askIn.addEventListener("keydown", (e) => { if (e.key === "Enter") { cmdIn.value = askIn.value; body.classList.remove("focus"); focusSync(); $("#cmd-go").click(); } });
  new MutationObserver(() => { $(".brand").title = $("#ext-version").textContent; }).observe($("#ext-version"), { childList: true });

  // -- chips under the top bar: weather (only after a city is set), date, project
  const chips = el("div", "chips");
  layout.insertBefore(chips, main);
  const clock = el("span", "hchip clock");
  let greet = null, projectName = "";
  const tick = () => {
    const d = new Date(), h = d.getHours();
    clock.innerHTML = `<span class="two"><small>${esc(d.toLocaleDateString(undefined, { weekday: "short" }))}</small><b>${d.getDate()} ${esc(d.toLocaleDateString(undefined, { month: "short" }))}</b></span>`;
    clock.title = d.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
    if (greet) greet.textContent = h < 5 ? "Good Evening" : h < 12 ? "Good Morning" : h < 17 ? "Good Afternoon" : "Good Evening";
  };
  const proj = el("button", "hchip proj", `<span class="pthumb" aria-hidden="true">${ic("home")}</span><span class="two"><small>Project</small><b></b></span>${ic("down", "chev")}`);
  proj.type = "button";
  proj.title = "This project and your recent projects";
  // the project picker: recent projects (dashboard) with Open for a saved one (project_open), and New project
  const ppop = el("div", "wx-pop proj-pop glass", '<p class="hint pp-msg" role="status">Reading your recent projects…</p><ul class="pp-list"></ul><div class="row"><button type="button" class="pp-new">New project</button><button type="button" class="link pp-dash">All projects and health</button></div>');
  ppop.hidden = true;
  ppop.setAttribute("role", "dialog");
  ppop.setAttribute("aria-label", "Projects");
  const ppOpen = async (on) => {
    ppop.hidden = !on;
    proj.setAttribute("aria-expanded", on ? "true" : "false");
    if (!on) return;
    const r = await call("dashboard", {});
    const list = (r && r.ok && r.data && r.data.projects) || [];
    ppop.querySelector(".pp-msg").textContent = r && r.ok ? (list.length ? "Recent projects" : "No project recorded yet: a house built and saved shows here.") : (r ? r.text : "The project list did not answer");
    ppop.querySelector(".pp-list").innerHTML = list.slice(0, 12).map((p, i) => { const saved = /\.skp$/i.test(p.path || "");
      return `<li><span><b>${esc(p.title || "Untitled")}</b><small>${esc(p.updated || "")} · ${esc(String(p.rooms ?? "?"))} rooms${saved ? "" : " · not saved"}</small></span>${saved ? `<button type="button" data-pp="${i}">Open</button>` : ""}</li>`; }).join("");
    ppop.querySelectorAll("[data-pp]").forEach((b) => b.addEventListener("click", async () => { b.disabled = true; const x = await call("project_open", { path: list[+b.dataset.pp].path }); b.disabled = false; ppop.querySelector(".pp-msg").textContent = x ? x.text : "No answer"; if (x && x.ok) setTimeout(() => ppOpen(false), 800); }));
  };
  ppop.querySelector(".pp-new").addEventListener("click", () => { ppOpen(false); $("#new-project").click(); });
  ppop.querySelector(".pp-dash").addEventListener("click", () => { ppOpen(false); go("dashboard", null, "#home-project"); $("#dash-refresh").click(); });
  proj.setAttribute("aria-haspopup", "dialog");
  proj.setAttribute("aria-expanded", "false");
  proj.addEventListener("click", () => ppOpen(ppop.hidden));
  document.addEventListener("pointerdown", (e) => { if (!ppop.hidden && !ppop.contains(e.target) && !proj.contains(e.target)) ppOpen(false); });
  ppop.addEventListener("keydown", (e) => { if (e.key === "Escape") { ppOpen(false); proj.focus(); } });

  const WX = "https://api.open-meteo.com/v1/forecast", GEO = "https://geocoding-api.open-meteo.com/v1/search", HALF_HOUR = 18e5;
  const WICON = { sun: '<circle cx="12" cy="12" r="4"/><path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6 7 7M17 17l1.4 1.4M5.6 18.4 7 17M17 7l1.4-1.4"/>',
                  cloud: '<path d="M7 18a4 4 0 0 1-.5-8A5.5 5.5 0 0 1 17 9.5 4.2 4.2 0 0 1 17 18z"/>',
                  fog: '<path d="M7 13a4 4 0 0 1-.5-7A5.5 5.5 0 0 1 17 6a3.6 3.6 0 0 1 1 7M4 17h16M6 21h12"/>',
                  rain: '<path d="M7 14a4 4 0 0 1-.5-8A5.5 5.5 0 0 1 17 5.5 4.2 4.2 0 0 1 17 14zM8 17l-1 3M12 17l-1 3M16 17l-1 3"/>',
                  snow: '<path d="M7 14a4 4 0 0 1-.5-8A5.5 5.5 0 0 1 17 5.5 4.2 4.2 0 0 1 17 14zM8 18v.1M12 20v.1M16 18v.1"/>',
                  storm: '<path d="M7 14a4 4 0 0 1-.5-8A5.5 5.5 0 0 1 17 5.5 4.2 4.2 0 0 1 17 14zM13 13l-3 5h4l-2 4"/>' };
  const wicon = (c) => svg(WICON[c === 0 ? "sun" : c <= 3 ? "cloud" : c <= 48 ? "fog" : c <= 67 || (c >= 80 && c <= 82) ? "rain" : c <= 86 ? "snow" : "storm"]);
  const wx = el("button", "hchip wx");
  wx.type = "button";
  wx.setAttribute("aria-haspopup", "dialog");
  wx.setAttribute("aria-expanded", "false");
  const pop = el("div", "wx-pop", `<label>City for the weather<input type="text" maxlength="80" autocomplete="off" placeholder="e.g. Indore"></label>
    <p class="hint">The city name is sent to open-meteo.com to find its forecast. Nothing else is sent, and nothing is sent until you save a city.</p>
    <p class="hint wx-msg" role="status"></p>
    <div class="row"><button type="button" class="primary">Save city</button><button type="button" class="danger">Remove city</button></div>`);
  pop.hidden = true;
  pop.setAttribute("role", "dialog");
  pop.setAttribute("aria-label", "Weather city");
  chips.append(wx, pop, clock, proj, ppop);

  // -- glass sun dial: where the sun is now over the project's site (the site lookup, else the weather city), drawn as a
  // plan with north up: today's sun path, the sun itself, and the plot's front facing. Worked out here; nothing is sent.
  const dial = el("button", "hchip sundial");
  dial.type = "button";
  chips.insertBefore(dial, clock);
  let sunPlace = null;
  const COMPASS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"];
  // times in the site's own clock: its stored UTC offset, else this computer's (or, for a city far away, one hour per 15° of longitude)
  const siteOff = (p) => p.off != null ? p.off : Math.abs(p.lon / 15 + new Date().getTimezoneOffset() / 60) > 2 ? Math.round(p.lon / 15) : null;
  const hm = (t, off) => !t ? "—" : off == null ? t.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" })
    : new Date(t.getTime() + off * 3600000).toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit", timeZone: "UTC" });
  const sunDraw = () => {
    const p = sunPlace || store.json("aai-wx-place");
    if (!p || p.lat == null) {
      dial.innerHTML = `<svg viewBox="-22 -22 44 44" aria-hidden="true"><circle r="18" class="gd-ring"/></svg><span class="two"><small>Sun</small><b>Set site</b></span>`;
      dial.title = "Glass sun dial: run a site lookup in Site & climate (or set a weather city) to see the sun over your site.";
      return;
    }
    const now = new Date(), off = siteOff(p), s = sunAt(now, p.lat, p.lon), day = sunDay(now, p.lat, p.lon, off);
    const xy = (a) => { const r = 18 * (1 - Math.max(0, a.alt) / 90), t = a.az * Math.PI / 180; return [(r * Math.sin(t)).toFixed(1), (-r * Math.cos(t)).toFixed(1)]; };
    const up = s.alt > 0, [sx, sy] = xy(s);
    const path = day.path.length > 1 ? `<polyline class="gd-path" points="${day.path.map((a) => xy(a).join(",")).join(" ")}"/>` : "";
    const face = p.facing != null ? (() => { const t = p.facing * Math.PI / 180; return `<line class="gd-face" x1="0" y1="0" x2="${(11 * Math.sin(t)).toFixed(1)}" y2="${(-11 * Math.cos(t)).toFixed(1)}"/>`; })() : "";
    dial.innerHTML = `<svg viewBox="-22 -22 44 44" aria-hidden="true"><circle r="18" class="gd-ring"/><path class="gd-n" d="M0 -21 L1.8 -17.5 L-1.8 -17.5 Z"/>${path}${face}`
      + `<circle class="gd-sun${up ? "" : " down"}" cx="${sx}" cy="${sy}" r="3.2"/></svg>`
      + `<span class="two"><small>${up ? "Sun" : "Sunrise"}</small><b>${up ? `${Math.round(s.alt)}° ${COMPASS[Math.round(s.az / 45) % 8]}` : esc(hm(day.rise, off))}</b></span>`;
    dial.title = `Sun over ${p.name || "the site"} now: ${Math.round(s.alt)}° high, bearing ${Math.round(s.az)}° (${COMPASS[Math.round(s.az / 45) % 8]}).`
      + ` Sunrise ${hm(day.rise, off)}, sunset ${hm(day.set, off)}${off == null ? "" : ` (site time, UTC${off < 0 ? "−" : "+"}${Math.abs(off)})`}.${p.facing != null ? ` Plot front faces ${Math.round(p.facing)}°.` : ""}`
      + ` Worked out on this computer (about 1° accuracy); north is up. Click for Site & climate.`;
  };
  const sunSite = (d) => {
    const L = d && d.location;
    sunPlace = L && L.lat != null ? { lat: L.lat, lon: L.lon, off: L.utc_offset_h != null ? +L.utc_offset_h : null, name: (L.display_name || "").split(",")[0],
                                      facing: d.plot && d.plot.front_facing_deg != null ? d.plot.front_facing_deg : d.facing_deg != null ? +d.facing_deg : null } : null;
    sunDraw();
  };
  dial.addEventListener("click", () => go("site"));
  addEventListener("aai-site", (e) => sunSite(e.detail));
  addEventListener("storage", sunDraw);
  call("site_last", {}).then((r) => { if (r && r.ok && r.data) sunSite(r.data); else sunDraw(); });
  sunDraw();
  setInterval(sunDraw, 60000);
  const wxIn = pop.querySelector("input"), wxMsg = pop.querySelector(".wx-msg"), [wxSave, wxDel] = pop.querySelectorAll("button");
  let wxFailed = false, wxTried = 0;
  const wxDraw = () => {
    const p = store.json("aai-wx-place"), w = store.json("aai-wx-data");
    wxDel.hidden = !p;
    wx.title = p ? `Weather for ${p.name} from open-meteo.com (only the city's coordinates are sent). Click to change or remove the city.`
                 : "Set a city to see its weather. The city name is sent to open-meteo.com; nothing is sent until you set one.";
    wx.innerHTML = !p ? `${svg(WICON.cloud)}<span class="two"><small>Weather</small><b>Set city</b></span>`
      : !w ? `${svg(WICON.cloud)}<span class="two"><small>${esc(p.name)}</small><b>${wxFailed ? "Unavailable" : "…"}</b></span>`
      : `${wicon(w.code)}<span class="two"><small>${esc(p.name)}</small><b>${Math.round(w.c)}°C <i>H:${Math.round(w.hi)}° L:${Math.round(w.lo)}°</i></b></span>`;
  };
  const wxLoad = async (force) => {
    const p = store.json("aai-wx-place"), w = store.json("aai-wx-data");
    if (!p || (!force && ((w && Date.now() - w.t < HALF_HOUR) || Date.now() - wxTried < HALF_HOUR))) return wxDraw();
    wxTried = Date.now();
    try {
      const r = await fetch(`${WX}?latitude=${p.lat}&longitude=${p.lon}&current=temperature_2m,weather_code&daily=temperature_2m_max,temperature_2m_min&timezone=auto`);
      if (!r.ok) throw new Error("weather");
      const j = await r.json();
      store.set("aai-wx-data", JSON.stringify({ t: Date.now(), c: j.current.temperature_2m, code: j.current.weather_code, hi: j.daily.temperature_2m_max[0], lo: j.daily.temperature_2m_min[0] }));
      wxFailed = false;
    } catch (e) { wxFailed = true; store.del("aai-wx-data"); }
    wxDraw();
  };
  const wxOpen = (on) => { pop.hidden = !on; wx.setAttribute("aria-expanded", on ? "true" : "false"); if (on) { wxMsg.textContent = ""; wxIn.value = (store.json("aai-wx-place") || {}).name || ""; wxIn.focus(); } };
  const wxSet = async () => {
    const name = wxIn.value.trim();
    if (!name) { wxMsg.textContent = "Type a city name first."; return; }
    wxMsg.textContent = "Looking it up…";
    try {
      const r = await fetch(`${GEO}?name=${encodeURIComponent(name)}&count=1`);
      if (!r.ok) throw new Error("geocode");
      const hit = ((await r.json()).results || [])[0];
      if (!hit) { wxMsg.textContent = "No city of that name was found."; return; }
      store.set("aai-wx-place", JSON.stringify({ name: hit.name, lat: hit.latitude, lon: hit.longitude }));
      store.del("aai-wx-data");
      wxOpen(false);
      wx.focus();
      wxLoad(true);
    } catch (e) { wxMsg.textContent = "Weather unavailable just now. Try again later."; }
  };
  wx.addEventListener("click", () => wxOpen(pop.hidden));
  wxSave.addEventListener("click", wxSet);
  wxIn.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); wxSet(); } });
  wxDel.addEventListener("click", () => { store.del("aai-wx-place"); store.del("aai-wx-data"); wxFailed = false; wxOpen(false); wxDraw(); wx.focus(); });
  pop.addEventListener("keydown", (e) => { if (e.key === "Escape") { wxOpen(false); wx.focus(); } });
  document.addEventListener("pointerdown", (e) => { if (!pop.hidden && !pop.contains(e.target) && !wx.contains(e.target)) wxOpen(false); });
  wxLoad(false);
  setInterval(() => wxLoad(false), 3e5); // looks every 5 minutes, fetches at most every 30

  // -- left rail
  // one entry per screen: Home also covers Project, Assets covers materials, Analysis covers the rule check
  // every screen has its own entry (no "more" menu: the owner wants each screen one click away)
  const RAIL = [["home", "Home", "home", "dashboard"], ["ai", "AI Studio", "spark", "ai"], ["plan", "Floor plan", "", "floorplan"],
                ["cad", "CAD import", "cad", "architecture"], ["inspire", "Inspiration", "", "presets"],
                ["spaces", "Spaces", "grid", "roomgen", "#room-refs-root"], ["furnimaker", "FurniMaker", "", "furnimaker"],
                ["catalog", "Catalog", "", "furniture"], ["furnish", "Furnish", "", "interiors"], ["assets", "Assets", "cube", "library"],
                ["materials", "Materials", "", "materials"], ["props", "Properties", "sliders", "inspector"],
                ["drawings", "Drawings", "", "drawings"], ["bim", "BIM", "building", "boq"], ["render", "Render", "", "render"],
                ["site", "Site", "", "site"], ["analysis", "Analysis", "chart", "qa", "#qa-summary"], ["automation", "Automation", "nodes", null]];
  const rail = el("div", "rail glass");
  rail.setAttribute("role", "navigation");
  rail.setAttribute("aria-label", "Sections");
  let railKey = "home";
  RAIL.forEach(([k, label, icon, tab, target]) => {
    const b = el("button", "", `${icon ? ic(icon) : navIcon(tab)}<span>${label}</span>`);
    b.type = "button";
    b.dataset.rail = k;
    b.title = tab ? label : "Type a command for the AI Spatial Copilot";
    b.addEventListener("click", () => { if (!tab) return focusCmd(); railKey = k; go(tab, null, target); railSync(openTab()); });
    rail.appendChild(b);
  });
  layout.insertBefore(rail, main);
  const railSync = (now) => {
    const mine = RAIL.find((r) => r[0] === railKey);
    if (!mine || mine[3] !== now) railKey = (RAIL.find((r) => r[3] === now) || ["more"])[0];
    $$(".rail button").forEach((b) => {
      const on = b.dataset.rail ? b.dataset.rail === railKey : railKey === "more";
      if (on) b.setAttribute("aria-current", "page"); else b.removeAttribute("aria-current");
    });
  };

  // -- a mode with several tabs lists them in a small row over the centre
  const subs = el("div", "subtabs");
  subs.setAttribute("role", "group");
  layout.insertBefore(subs, main);
  let modeNow = null;
  const modeSync = (now) => {
    modeNow = MODES.find((m) => m[3] && m[3].includes(now)) || null;
    $$(".mode").forEach((b) => { if (modeNow && b.dataset.mode === modeNow[0]) b.setAttribute("aria-current", "page"); else b.removeAttribute("aria-current"); });
    const railTabs = new Set(RAIL.map((r) => r[3])); // a tab the rail already opens is not repeated in this row
    const list = modeNow ? modeNow[3].filter((t) => !railTabs.has(t)) : [];
    const many = list.length > 1;
    subs.hidden = !many;
    subs.innerHTML = "";
    if (!many) return;
    subs.setAttribute("aria-label", modeNow[1] + " tabs");
    list.forEach((t) => {
      const b = el("button", "", esc(navLabel(t)));
      b.type = "button";
      if (t === now) b.setAttribute("aria-current", "page");
      b.addEventListener("click", () => go(t));
      subs.appendChild(b);
    });
  };

  // -- tab title block: the tab's own icon
  $$("section.tab").forEach((tab) => {
    const name = tab.id.replace("tab-", ""), h = tab.querySelector(":scope > h2:first-child");
    if (h && name !== "dashboard") h.insertAdjacentHTML("afterbegin", `<span class="th-icon">${navIcon(name)}</span>`);
  });

  // -- result panels: a status stripe read from the text the engine already wrote
  const tone = (p) => {
    const t = p.textContent;
    const k = !t.trim() ? "" : /not approved|refused/i.test(t) ? "fail" : /approved/i.test(t) ? "ok" : /preview/i.test(t) ? "info" : "";
    ["ok", "fail", "info"].forEach((x) => p.classList.toggle("tone-" + x, x === k));
  };
  const toneWatch = new MutationObserver((list) => new Set(list.map((m) => m.target.closest ? m.target.closest("pre") : m.target.parentNode && m.target.parentNode.closest("pre"))).forEach((p) => p && tone(p)));
  $$("main pre").forEach((p) => { tone(p); toneWatch.observe(p, { childList: true, characterData: true, subtree: true }); });

  // -- a finish that names a material shows that material's colour in front of its name
  const norm = (s) => String(s).toLowerCase().replace(/^ai /, "").replace(/[_-]+/g, " ").trim();
  const FINISH = 'select[data-f="walls"], select[data-f="floor"], #fs-finishes select';
  const dot = (sel) => {
    const mats = (typeof App !== "undefined" && App.materials) || [], o = sel.selectedOptions[0];
    const keys = o ? [norm(o.value), norm(o.textContent)] : [];
    const m = mats.find((x) => x && x.color && keys.includes(norm(x.name)));
    sel.classList.toggle("has-sw", !!m);
    if (m) sel.style.setProperty("--sw", `rgb(${m.color.join(",")})`);
  };
  const dots = () => $$(FINISH).forEach(dot);
  document.addEventListener("change", (e) => { if (e.target.matches && e.target.matches(FINISH)) dot(e.target); });
  ["#house-rooms", "#fs-finishes", "#swatches"].forEach((s) => $(s) && new MutationObserver(dots).observe($(s), { childList: true, subtree: true }));
  dots();

  // -- drawn empty states: each sits after an element and shows only while that element is empty
  const ART = {
    plan: '<path d="M14 66V20l40-12 64 12v46z"/><path class="a" d="M54 8v30h30v28M14 44h24M84 38h34"/><path class="f" d="M92 46h18v12H92z"/><path d="M38 44a8 8 0 0 1 8 8"/>',
    check: '<path d="M66 6 96 16v22c0 18-12 28-30 34-18-6-30-16-30-34V16z"/><path class="a" d="m52 38 10 10 18-20"/><path d="M8 28h14M8 40h10M110 28h14M114 40h10"/>',
    board: '<rect x="10" y="12" width="32" height="24" rx="5"/><rect class="f" x="50" y="12" width="32" height="24" rx="5"/><rect x="90" y="12" width="32" height="24" rx="5"/><rect x="10" y="44" width="32" height="24" rx="5"/><rect x="50" y="44" width="32" height="24" rx="5"/><rect class="f" x="90" y="44" width="32" height="24" rx="5"/>',
    gauge: '<path d="M26 62a40 40 0 0 1 80 0"/><path class="a" d="M66 62 88 34"/><circle class="f" cx="66" cy="62" r="5"/><path d="M26 62h8M98 62h8M66 22v8M38 34l5 5"/>',
  };
  const empty = (sel, art, text) => {
    const host = $(sel);
    if (!host) return;
    host.after(el("div", "empty-state", `<svg viewBox="0 0 132 78" aria-hidden="true">${ART[art]}</svg>${text ? `<p>${text}</p>` : ""}`));
  };
  empty("#dash-health", "gauge", "Press Refresh to read the engine's health, this project and your recent projects.");
  empty("#house-rooms", "plan", "No CAD plan analysed yet. Press Analyse plan and pick a DWG or DXF, or draft a plan from a brief above.");
  empty("#qa-table", "check", "No check run yet. Build a house, then press Check the house.");
  empty("#swatches", "board", ""); // the box already says what it is waiting for

  // -- what the page really knows about this project (null = not known: drawn neutral, never guessed)
  const snap = { view: "current", floor: null, seq: 0, house: null, stale: false };
  const know = () => {
    const cur = $("#dash-current").textContent, n = (re) => { const m = re.exec(cur); return m ? +m[1] > 0 : null; };
    let built = false, rooms = false;
    try { built = !!HouseUI.built; rooms = HouseUI.rooms.length > 0; } catch (e) { /* not known */ }
    const house = built || snap.house === true || /\d+ rooms on/.test(cur) || null;
    return { house, plan: rooms || house || n(/(\d+) plan versions/), design: n(/(\d+) design states/), drawings: n(/(\d+) AI scenes/),
             check: /rules pass/.test($("#qa-summary").textContent) || null, render: null };
  };

  // -- Home: greeting, the model's picture, view toggle
  const dash = $("#tab-dashboard"), dashHead = dash.querySelector(":scope > h2:first-child");
  const VIEWS = [["current", ic("cube") + '<span class="vh">Current view</span>', "The view SketchUp shows now"], ["2d", "2D", "Plan from above"], ["3d", "3D", "Whole model in perspective"],
                 ["exploded", "Exploded", "One floor at a time"], ["arvr", "AR/VR", "Export the model as a .glb / .usdz file for AR and VR viewers, and open its folder"]];
  dashHead.classList.add("vh"); // the greeting is the visible headline; the heading stays for screen readers
  const home = el("div", "home", `<div class="greet"><p class="greet-hi"></p><p class="greet-q">What shall we design today?</p></div>
    <div class="stage"><div class="stage-empty"><p>Open or build a model to see it here</p></div>
      <img id="model-snapshot" alt="The model in SketchUp" hidden><div class="floors" role="group" aria-label="Floor shown" hidden></div></div>
    <div class="seg views" role="group" aria-label="Model view">${VIEWS.map(([v, t, tip]) => `<button type="button" data-view="${v}" title="${tip}">${t}</button>`).join("")}</div>`);
  dash.prepend(home);
  dashHead.insertAdjacentHTML("afterend", '<h3 id="home-project" class="home-sec">Project</h3>');
  greet = home.querySelector(".greet-hi");
  tick();
  setInterval(tick, 15000);
  const img = $("#model-snapshot"), floorsBox = home.querySelector(".floors"), art = home.querySelector(".stage-empty"), viewBtns = $$(".views button");
  const noPicture = () => { img.hidden = true; img.removeAttribute("src"); art.hidden = false; proj.querySelector(".pthumb").style.backgroundImage = ""; proj.classList.remove("has-pic"); };
  img.addEventListener("error", noPicture);
  // asks the engine for a picture of the model; any failure leaves what is shown
  const shoot = async (view, floor) => {
    if (view) { snap.view = view; snap.floor = floor || null; }
    viewBtns.forEach((b) => b.setAttribute("aria-pressed", b.dataset.view === snap.view ? "true" : "false"));
    const seq = ++snap.seq, args = { view: snap.view };
    if (snap.floor) args.floor = snap.floor;
    const r = await call("model_snapshot", args);
    const d = r && r.ok && r.data;
    if (seq !== snap.seq || !d) return;
    if (typeof d.has_house === "boolean") snap.house = d.has_house;
    if (typeof d.project === "string" && d.project.trim()) projectName = d.project.trim();
    if (picture(d.image)) {
      img.src = d.image;
      img.hidden = false;
      art.hidden = true;
      proj.querySelector(".pthumb").style.backgroundImage = `url("${d.image.replace(/["\\\n]/g, "")}")`;
      proj.classList.add("has-pic");
    } else noPicture();
    const floors = Array.isArray(d.floors) ? d.floors.map(String) : [];
    floorsBox.hidden = !(snap.view === "exploded" && floors.length);
    floorsBox.innerHTML = "";
    floors.forEach((f) => {
      const b = el("button", "", esc(f));
      b.type = "button";
      b.setAttribute("aria-pressed", f === snap.floor ? "true" : "false");
      b.addEventListener("click", () => shoot("exploded", f));
      floorsBox.appendChild(b);
    });
    nameSync();
    renderFlow();
    renderTimeline();
  };
  viewBtns.forEach((b) => b.addEventListener("click", async () => {
    if (b.dataset.view !== "arvr") return shoot(b.dataset.view);
    b.disabled = true;
    const r = await call("ar_export", {});
    b.disabled = false;
    log(!!(r && r.ok), r ? r.text : "AR / VR export did not answer");
  }));
  // the engine logs each finished action: after one, the picture is taken again (at once on Home, else on the way back)
  let again = 0;
  new MutationObserver(() => {
    const li = $("#log li");
    if (!li || !li.classList.contains("ok")) return;
    clearTimeout(again);
    again = setTimeout(() => { if (openTab() === "dashboard") shoot(); else snap.stale = true; }, 1500);
  }).observe($("#log"), { childList: true });
  hooks.push((t) => { if (t === "dashboard" && snap.stale) { snap.stale = false; shoot(); } });

  // -- Apartment Generator and Restaurant / Commercial: a short form -> a brief for ai_plan (the planner's own brief keys:
  // bhk, carpet_sqft, floors, facing N|E|S|W, plot_ft [width, depth], rooms [{type, count}], must_have, avoid)
  const FT = 0.3048, M2_SQFT = 10.7639;
  const num = (v, d) => { const n = parseFloat(String(v).replace(",", ".")); return Number.isFinite(n) ? n : d; };
  const field = (id, label, input) => `<label for="${id}">${label}${input}</label>`;
  const checks = (list) => `<div class="al-checks">${list.map(([id, t, on]) => `<label class="inline"><input type="checkbox" id="${id}"${on ? " checked" : ""}> ${t}</label>`).join("")}</div>`;
  const askForm = (title, inner, build, note) => {
    const ov = el("div", "overlay al-modal", `<form class="dialog"><h2>${esc(title)}</h2><div class="al-form">${inner}</div><p class="hint fm-note">${note}</p><p class="al-msg hint" role="status"></p>` +
      `<div class="row end"><button type="button" class="fm-x">Cancel</button><button class="primary" type="submit">Draft and build</button></div></form>`);
    const form = ov.querySelector("form"), msg = ov.querySelector(".al-msg"), shut = () => ov.remove();
    ov.querySelector(".fm-x").addEventListener("click", shut);
    ov.addEventListener("keydown", (e) => { if (e.key === "Escape") shut(); });
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const v = (id) => { const n = form.querySelector("#" + id); return n ? (n.type === "checkbox" ? n.checked : n.value) : ""; };
      let r;
      try { r = build(v); } catch (err) { msg.textContent = err.message; return; }
      shut();
      Command.open();
      Command.say(true, `Drafting the plan: ${r.summary}`);
      Command.status("Drafting and building the plan (the local AI engine works for a minute or two)…");
      const rules = $("#cmd-rules").value.trim();
      if (rules) r.brief.must_have = (r.brief.must_have || []).concat(rules.slice(0, 190));
      const res = await App.call("ai_plan", { brief: r.brief });
      Command.status("");
      Command.say(res.ok, res.text);
      Command.histAdd({ role: "ai", ok: res.ok, text: `${r.summary} → ${res.text}` });
    });
    document.body.appendChild(ov);
    const first = form.querySelector("input,select");
    if (first) first.focus();
  };
  const apartmentForm = () => askForm("Apartment / house generator",
    `<div class="row wrap">${field("ap-w", "Plot width", '<input id="ap-w" type="number" min="3" step="0.1" value="30">')}${field("ap-d", "Plot depth", '<input id="ap-d" type="number" min="3" step="0.1" value="50">')}
      ${field("ap-u", "Unit", '<select id="ap-u"><option value="ft">feet</option><option value="m">metres</option></select>')}
      ${field("ap-f", "Entrance faces", '<select id="ap-f"><option value="E">East</option><option value="N">North</option><option value="W">West</option><option value="S">South</option></select>')}</div>
     <div class="row wrap">${field("ap-b", "BHK", '<select id="ap-b">' + [1, 2, 3, 4, 5].map((n) => `<option${n === 3 ? " selected" : ""}>${n}</option>`).join("") + "</select>")}
      ${field("ap-fl", "Floors", '<select id="ap-fl"><option>1</option><option>2</option><option>3</option></select>')}
      ${field("ap-ba", "Bathrooms", '<input id="ap-ba" type="number" min="1" max="10" value="3">')}
      ${field("ap-n", "Flats per floor", '<select id="ap-n">' + [1, 2, 3, 4, 5, 6].map((n) => `<option>${n}</option>`).join("") + "</select>")}</div>
     <div class="row wrap">${field("ap-sf", "Front setback (m)", '<input id="ap-sf" type="number" min="0" step="0.1" value="3">')}${field("ap-sr", "Rear (m)", '<input id="ap-sr" type="number" min="0" step="0.1" value="1.5">')}${field("ap-ss", "Each side (m)", '<input id="ap-ss" type="number" min="0" step="0.1" value="1">')}</div>
     ${checks([["ap-pu", "Puja room", true], ["ap-st", "Study", false], ["ap-bl", "Balcony", true], ["ap-pk", "Parking / garage", true], ["ap-sa", "Staff room", false], ["ap-li", "Lift", false], ["ap-is", "Kitchen island", false]])}
     ${field("ap-mh", "Anything else to follow", '<textarea id="ap-mh" rows="2" placeholder="e.g. Vastu, kitchen south-east, 230 mm outer walls"></textarea>')}`,
    (v) => {
      const k = v("ap-u") === "m" ? 1 : FT, w = num(v("ap-w"), 0) * k, d = num(v("ap-d"), 0) * k;
      const front = num(v("ap-sf"), 3), rear = num(v("ap-sr"), 1.5), side = num(v("ap-ss"), 1), floors = +v("ap-fl"), bhk = +v("ap-b");
      const bw = w - 2 * side, bd = d - front - rear; // the buildable box after your setbacks
      if (w < 3 || d < 3) throw new Error("Give the plot width and depth.");
      const flats = +v("ap-n") || 1;
      if (flats < 2 && (bw < 4.5 || bd < 6)) throw new Error(`After the setbacks only ${bw.toFixed(1)} x ${bd.toFixed(1)} m is left to build on: too small for a home. Reduce the setbacks or use a bigger plot.`);
      // the planner assumes 3 m front, 1.5 m rear and 1 m side margins; other setbacks move the plot it is given so its buildable box is yours
      const must = [v("ap-pu") && "pooja room", v("ap-bl") && "balcony", v("ap-sa") && "staff room", v("ap-li") && floors > 1 && "lift", v("ap-is") && "island"].filter(Boolean);
      if (String(v("ap-mh")).trim()) must.push(String(v("ap-mh")).trim().slice(0, 190));
      const rooms = [{ type: "bathroom", count: Math.max(1, Math.min(10, Math.round(num(v("ap-ba"), bhk)))) }];
      if (v("ap-st")) rooms.push({ type: "study", count: 1 });
      if (v("ap-pk")) rooms.push({ type: "garage", count: 1 });
      const carpet = Math.round(bw * bd * floors * 0.7 * M2_SQFT); // about 70 % of the buildable footprint is carpet (walls and circulation take the rest)
      const need = 250 + 220 * bhk; // sq ft of carpet a BHK needs at the NBC minimum room sizes plus circulation (rule of thumb)
      if (flats < 2 && carpet < need) throw new Error(`A ${bhk} BHK needs about ${need} sq ft of carpet; this plot gives about ${carpet} after the setbacks. Use more floors, fewer BHK, or smaller setbacks.`);
      const brief = { bhk, carpet_sqft: carpet, floors, facing: v("ap-f"), rooms, style: null, concept: null, must_have: must, avoid: [], unclear: [] };
      if (flats >= 2) { brief.plot_ft = [Math.round(w / FT * 10) / 10, Math.round(d / FT * 10) / 10]; brief.apartment = { flats_per_floor: flats, bhk, lift: !!v("ap-li") }; }
      return { brief, summary: `${flats >= 2 ? flats + " flats a floor, " : ""}${bhk} BHK, ${floors} floor(s), plot ${w.toFixed(1)} x ${d.toFixed(1)} m, buildable ${bw.toFixed(1)} x ${bd.toFixed(1)} m, about ${carpet} sq ft carpet` };
    }, "The planner checks the plan against its planning rules (NBC room sizes, light, ventilation, circulation, stairs). Your setbacks set the buildable area and so the carpet area the planner fits the rooms into; its own margins stay 3 m front, 1.5 m rear, 1 m sides. Check the local byelaws for the real numbers.");

  // the engine plans these itself (brief.commercial); a refusal comes back as text naming the rule and is shown as it is
  const COMM = { restaurant: "Restaurant", cafe: "Cafe", office: "Office", shop: "Retail shop" };
  const commercialForm = () => askForm("Restaurant / Commercial program",
    `<div class="row wrap">${field("cm-t", "Type", '<select id="cm-t">' + Object.entries(COMM).map(([k, c]) => `<option value="${k}">${c}</option>`).join("") + "</select>")}
      ${field("cm-a", "Carpet area (sq ft)", '<input id="cm-a" type="number" min="300" step="50" value="1800">')}
      ${field("cm-s", "Seats (restaurant, cafe)", '<input id="cm-s" type="number" min="1" max="400" value="40">')}
      ${field("cm-q", "Staff (office, shop)", '<input id="cm-q" type="number" min="1" max="400" value="10">')}
      ${field("cm-f", "Entrance faces", '<select id="cm-f"><option value="S">South</option><option value="N">North</option><option value="E">East</option><option value="W">West</option></select>')}</div>
     ${checks([["cm-pk", "Parking", false]])}
     ${field("cm-mh", "Anything else to follow", '<textarea id="cm-mh" rows="2" placeholder="e.g. open kitchen visible from the dining hall"></textarea>')}`,
    (v) => {
      const t = v("cm-t"), area = num(v("cm-a"), 0);
      if (area < 300) throw new Error("A carpet area of at least 300 sq ft is needed.");
      const commercial = { type: t };
      if (t === "restaurant" || t === "cafe") commercial.covers = Math.max(1, Math.round(num(v("cm-s"), 10))); else commercial.staff = Math.max(1, Math.round(num(v("cm-q"), 5)));
      const must = [v("cm-pk") && "parking", String(v("cm-mh")).trim().slice(0, 190)].filter(Boolean);
      const brief = { bhk: 0, carpet_sqft: Math.round(area), floors: 1, facing: v("cm-f"), rooms: [], style: null, concept: null, must_have: must, avoid: [], unclear: [], commercial };
      return { brief, summary: `${COMM[t]}: ${Math.round(area)} sq ft, ${commercial.covers ? commercial.covers + " seats" : commercial.staff + " staff"}` };
    }, "The planner checks the programme against its own commercial rules; if it refuses, the answer names the rule.");

  // -- quick tools under the model
  const tools = el("div", "tools");
  tools.setAttribute("role", "group");
  tools.setAttribute("aria-label", "Quick tools");
  [["From CAD", "2D → 3D", "cad", () => go("architecture", "House from a CAD plan")],
   ["From Idea", "Words, photo, options", "spark", () => { go("ai", "Draft a plan from a client brief"); $("#brief-text").focus(); }],
   ["Room Designer", "Single Space", "cube", () => go("roomgen", null, "#room-refs-root")],
   ["Apartment Generator", "Bye-Laws Compliant", "building", () => apartmentForm()],
   ["Restaurant / Commercial", "Program + Layout", "bell", () => commercialForm()]].forEach(([t, s, icon, run]) => {
    const b = el("button", "tool", `${ic(icon)}<span><b>${t}</b><small>(${s})</small></span>`);
    b.type = "button";
    b.addEventListener("click", run);
    tools.appendChild(b);
  });

  // -- right column: the AI Spatial Copilot (the command bar itself, moved here) and the AI Detail Flow
  const side = el("aside", "side");
  side.setAttribute("aria-label", "AI Spatial Copilot");
  const cop = el("section", "glass copilot", `<div class="cop-head"><span class="orb" aria-hidden="true"></span><div><h3>AI Spatial Copilot</h3><p>Design · Analyse · Optimise</p></div></div>
    <div class="acts" role="group" aria-label="Copilot actions"></div>`);
  const cmd = $("#cmd"), conn = cmd.querySelector(":scope > details");
  cop.querySelector(".cop-head").after(cmd);
  const opts = el("div", "cmd-more"); // shown in the page, not behind an "Options" fold: autonomous, project rules, conversation
  conn.before(opts);
  opts.append(cmd.querySelector(".cmd-auto"), cmd.querySelector(".cmd-rules-box"), cmd.querySelector(".cmd-hist-box"));
  cmd.querySelector(".cmd-hist-box").open = true;
  cmd.hidden = false;
  [["Generate", "spark", "Create from your words, or pick what to create", () => Command.generate()],
   ["Modify", "sliders", "Apply your words to the selected object, room or the house", () => Command.modify()],
   ["Optimise", "leaf", "Cross-check the plan with every connected AI, then fix what they find", () => Command.optimise()],
   ["Comply", "shield", "Check the house against every rule and fix the failures", () => Command.comply()]].forEach(([t, icon, tip, run]) => {
    const b = el("button", "", `${ic(icon)}<span>${t}</span>`);
    b.type = "button";
    b.title = tip;
    b.addEventListener("click", run);
    cop.querySelector(".acts").appendChild(b);
  });
  const FLOW = [["Brief & Context", "ai", "Draft a plan from a client brief", null], ["Concept Generation", "ai", "Design it in your own words", null],
                ["Space Planning", "ai", null, "plan"], ["3D Modelling", "architecture", "House from a CAD plan", "house"], ["Materials & Finishes", "materials", null, null],
                ["Drawings (CAD/BIM)", "drawings", null, "drawings"], ["Analyse & Comply", "qa", null, "check"], ["Render & Present", "render", null, "render"]];
  const ROW = 24; // the connector's drawing pitch; the style sheet sets the real row height and stretches it to match
  const flowCard = el("section", "glass flowcard", `<h3>${ic("spark")}AI Detail Flow</h3><div class="flow-wrap"><svg class="zig" viewBox="0 0 16 ${ROW * FLOW.length}" preserveAspectRatio="none" aria-hidden="true">
    <path d="M${FLOW.map((f, i) => `${i % 2 ? 11 : 5} ${i * ROW + ROW / 2}`).join("L")}"/>${FLOW.map((f, i) => `<circle cx="${i % 2 ? 11 : 5}" cy="${i * ROW + ROW / 2}" r="2.2"/>`).join("")}</svg><ol></ol></div>`);
  flowCard.setAttribute("aria-label", "AI Detail Flow");
  const flowList = flowCard.querySelector("ol");
  // a step is ticked only where the page knows it; the open tab's first step is the lit one
  const renderFlow = () => {
    const k = know(), now = openTab(), lit = FLOW.findIndex((f) => f[1] === now);
    flowList.innerHTML = "";
    FLOW.forEach(([label, tab, section, flag], i) => {
      const done = flag && k[flag] === true;
      const li = el("li", "", `<button type="button"${i === lit ? ' aria-current="step"' : ""}><i>${String(i + 1).padStart(2, "0")}</i><span>${esc(label)}</span>${done ? `${ic("check", "tick")}<span class="vh"> (done)</span>` : ""}</button>`);
      li.firstChild.addEventListener("click", () => go(tab, section));
      flowList.appendChild(li);
    });
  };
  hooks.push(renderFlow);
  side.append(cop, flowCard);
  main.after(side, tools);

  // -- bottom row: Design Concepts, Live Analysis, Project Timeline
  const deck = el("div", "deck", `<section class="glass dc" aria-label="Design Concepts"><h3>${ic("layers")}Design Concepts</h3><div class="dc-row">
      <button type="button" class="dc-arrow" aria-label="Earlier concepts">${ic("left")}</button><div class="concept-cards mini" role="radiogroup" aria-label="Design concept"></div>
      <button type="button" class="dc-arrow" aria-label="Later concepts">${ic("right")}</button></div></section>
    <section class="glass analysis" aria-label="Live Analysis"><h3>${ic("trend")}Live Analysis</h3><div class="an-body"></div></section>
    <section class="glass timeline" aria-label="Project Timeline"><h3>${ic("cube")}Project Timeline</h3><div class="tl"></div></section>`);
  tools.after(deck);

  // design concepts as picture cards over the concept list (the list stays in the page and is what the engine reads)
  const concept = $("#concept"), mini = deck.querySelector(".concept-cards");
  const wide = el("div", "concept-cards");
  wide.setAttribute("role", "radiogroup");
  wide.setAttribute("aria-label", "Design concept");
  concept.closest(".row").before(wide);
  let pics = {};
  const favs = new Set(store.json("aai-fav") || []);
  const hash = (s) => { let h = 7; for (const c of s) h = (h * 31 + c.charCodeAt(0)) >>> 0; return h; };
  const sync = () => [wide, mini].forEach((strip) => {
    const cards = [...strip.querySelectorAll(".concept-card")], on = cards.find((b) => b.dataset.value === concept.value) || cards[0];
    cards.forEach((b) => { b.setAttribute("aria-checked", b.dataset.value === concept.value ? "true" : "false"); b.tabIndex = b === on ? 0 : -1; });
  });
  const pick = (b) => {
    concept.value = b.dataset.value;
    concept.dispatchEvent(new Event("change", { bubbles: true }));
    sync();
    b.focus();
  };
  const scene = (name) => {
    const h = hash(name), hue = 18 + (h % 34);
    // shortcut: the engine sends no palette with a concept, so the picture's three colours come from the name; swap in real finishes when it does
    const wall = `hsl(${hue} ${20 + (h % 16)}% ${72 + ((h >> 3) % 12)}%)`, floor = `hsl(${hue + 6} ${26 + ((h >> 7) % 20)}% ${40 + ((h >> 9) % 14)}%)`,
          seat = `hsl(${(h >> 11) % 2 ? 200 + ((h >> 5) % 40) : hue} 16% ${22 + ((h >> 13) % 10)}%)`;
    return `<svg viewBox="0 0 136 64" preserveAspectRatio="xMidYMid slice" aria-hidden="true"><rect width="136" height="64" fill="${wall}"/>
      <rect x="84" y="8" width="34" height="26" rx="1.5" fill="#fff" opacity=".55"/><path d="M101 8v26M84 21h34" stroke="${wall}" stroke-width="1.5"/>
      <path d="M0 44h136v20H0z" fill="${floor}"/><rect x="16" y="30" width="54" height="18" rx="4" fill="${seat}"/><rect x="12" y="38" width="62" height="12" rx="4" fill="${seat}"/>
      <path d="M16 50v4M70 50v4" stroke="${seat}" stroke-width="2"/><path d="M120 12 136 0v64L120 44z" fill="#000" opacity=".08"/></svg>`;
  };
  const build = () => {
    [wide, mini].forEach((strip) => {
      strip.innerHTML = "";
      Array.from(concept.options).forEach((o) => {
        const m = /^(.*?)(?:\s*\(([^)]*)\))?$/.exec(o.textContent.trim()), name = m[1] || o.textContent, real = picture(pics[o.value]);
        const b = el("button", "concept-card", `<span class="cc-pic"${real ? "" : ' title="Illustrative"'}>${real ? `<img src="${esc(pics[o.value])}" alt="">` : scene(name)}</span>
          <span class="cc-name">${esc(name)}</span><span class="cc-style">${esc(m[2] || "")}</span>`);
        b.type = "button";
        b.setAttribute("role", "radio");
        b.dataset.value = o.value;
        b.addEventListener("click", () => { pick(b); if (strip === mini) { go("ai", "Design studio"); $("#concept-apply").focus(); } }); // on Home a pick opens the concept with its Apply button
        if (strip !== mini) { strip.appendChild(b); return; }
        const wrap = el("div", "cc-wrap"), heart = el("button", "cc-heart", ic("heart"));
        wrap.setAttribute("role", "none");
        heart.type = "button";
        const mark = () => { const on = favs.has(o.value); heart.setAttribute("aria-pressed", on ? "true" : "false"); heart.setAttribute("aria-label", `${on ? "Remove" : "Mark"} ${name} as a favourite`); };
        heart.addEventListener("click", () => { if (favs.has(o.value)) favs.delete(o.value); else favs.add(o.value); store.set("aai-fav", JSON.stringify([...favs])); mark(); });
        mark();
        wrap.append(b, heart);
        strip.appendChild(wrap);
      });
    });
    const carded = concept.options.length > 0;
    if (!carded) mini.innerHTML = '<p class="dc-none">Design concepts appear here after a house is built.</p>';
    $$(".dc-arrow").forEach((b) => { b.disabled = !carded; });
    concept.classList.toggle("is-carded", carded); // the cards are the radio group; the list is kept out of the tab order while they stand in
    concept.tabIndex = carded ? -1 : 0;
    if (carded) concept.setAttribute("aria-hidden", "true"); else concept.removeAttribute("aria-hidden");
    sync();
  };
  [wide, mini].forEach((strip) => {
    strip.addEventListener("keydown", (e) => {
      const d = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
      const cards = [...strip.querySelectorAll(".concept-card")], i = cards.indexOf(e.target.closest(".concept-card"));
      if (!d || i < 0) return;
      e.preventDefault();
      pick(cards[(i + d + cards.length) % cards.length]);
    });
    strip.addEventListener("pointerenter", sync);
  });
  $$(".dc-arrow").forEach((b, i) => b.addEventListener("click", () => mini.scrollBy({ left: (i ? 1 : -1) * mini.clientWidth * .8, behavior: calm() ? "auto" : "smooth" })));
  new MutationObserver(build).observe(concept, { childList: true });
  concept.addEventListener("change", sync);
  // the engine can also set the list's value without an event (best match to a photo): catch up when its text arrives
  ["#concept-desc", "#reference-result"].forEach((s) => $(s) && new MutationObserver(sync).observe($(s), { childList: true, characterData: true, subtree: true }));
  build();
  call("concept_images", {}).then((r) => { const im = r && r.ok && r.data && r.data.images; if (im && typeof im === "object") { pics = im; build(); } });

  // live analysis: only the Check tab's own result; no result, no number
  const anBody = deck.querySelector(".an-body");
  const renderAnalysis = () => {
    const sum = $("#qa-summary"), m = /(\d+) of (\d+) rules pass, (\d+) finding/.exec(sum.textContent);
    sum.classList.toggle("tone-ok", !!m && m[3] === "0");
    sum.classList.toggle("tone-warn", !!m && m[3] !== "0");
    if (!m || +m[1] + +m[3] === 0) {
      anBody.innerHTML = `<div class="an-none"><svg viewBox="0 0 132 78" aria-hidden="true">${ART.check}</svg><p>No check has run in this session.</p><button type="button">Open Check</button></div>`;
      anBody.querySelector("button").addEventListener("click", () => go("qa"));
      return;
    }
    const pass = +m[1], fail = +m[3], pct = Math.round(100 * pass / (pass + fail)), C = 2 * Math.PI * 34;
    const rows = $$("#qa-table tbody tr").slice(0, 5).map((tr) => {
      const bad = tr.classList.contains("qa-fail"), na = tr.classList.contains("qa-na");
      const what = tr.cells[3] && tr.cells[3].firstChild ? tr.cells[3].firstChild.textContent : "";
      return `<li class="${bad ? "bad" : na ? "na" : "good"}">${svg(bad ? '<circle cx="12" cy="12" r="9"/><path d="m9 9 6 6M15 9l-6 6"/>' : na ? '<circle cx="12" cy="12" r="9"/>' : '<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>')}<span><span class="vh">${bad ? "Fails: " : na ? "Not applicable: " : "Passes: "}</span>${esc(what || tr.cells[0].textContent)}</span></li>`;
    }).join("");
    const note = `${pass} of ${pass + fail} applicable rules pass in the last Check, ${fail} to fix. Not a building-code approval.`;
    anBody.innerHTML = `<div class="ring" role="img" aria-label="${note}" title="${note}"><svg viewBox="0 0 80 80" aria-hidden="true">
      <circle class="track" cx="40" cy="40" r="34"/><circle class="arc" cx="40" cy="40" r="34" stroke-dasharray="${(C * pct / 100).toFixed(1)} ${C.toFixed(1)}" transform="rotate(-90 40 40)"/></svg>
      <b>${pct}%</b><small>Compliant</small></div><ul class="an-list">${rows}</ul>`;
  };

  // project timeline: a bar is drawn only for a stage the page knows exists; the rest are empty tracks
  const tl = deck.querySelector(".tl");
  const renderTimeline = () => {
    const k = know(), any = Object.values(k).some((v) => v !== null);
    tl.innerHTML = [["Concept", "plan"], ["Design", "design"], ["Modelling", "house"], ["Drawings", "drawings"], ["Presentation", "render"]].map(([label, flag], i) =>
      `<span>${label}</span><span class="track${k[flag] ? " done" : ""}" style="--i:${i}"><i></i><span class="vh">${k[flag] ? "done" : k[flag] === false ? "not started" : "not known"}</span></span>`).join("")
      + (any ? "" : '<p class="tl-none">Nothing recorded yet. <button type="button" class="link">Refresh</button> reads this project.</p>');
    const b = tl.querySelector("button");
    if (b) b.addEventListener("click", () => $("#dash-refresh").click());
  };
  const redraw = () => { renderAnalysis(); renderFlow(); renderTimeline(); };
  ["#qa-summary", "#qa-table", "#dash-current", "#house-rooms"].forEach((s) => new MutationObserver(redraw).observe($(s), { childList: true, characterData: true, subtree: true }));

  // -- dictation: a microphone beside each request box. Never starts by itself.
  let live = null; // one recognition at a time
  ["#ask", "#cmd-text", "#design-text", "#instruct-text"].forEach((s) => {
    const input = $(s);
    if (!input) return;
    const b = el("button", "mic", ic(s === "#cmd-text" ? "wave" : "mic")), note = el("p", "hint mic-note");
    b.type = "button";
    b.title = "Dictate";
    b.setAttribute("aria-label", "Dictate: " + (input.getAttribute("aria-label") || "request"));
    b.setAttribute("aria-pressed", "false");
    note.setAttribute("role", "status");
    input.after(b);
    (input.closest(".row, .ask") || input).after(note);
    const say = (t) => { note.textContent = t; };
    b.addEventListener("click", () => {
      const Rec = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!Rec) { input.focus(); say("Press Windows + H to dictate."); return; }
      if (live && live.b === b) { live.rec.stop(); return; }
      if (live) live.rec.stop();
      const rec = new Rec(), base = input.value ? input.value.replace(/\s*$/, " ") : "";
      rec.lang = navigator.language || "en-US";
      rec.interimResults = true;
      rec.onresult = (e) => {
        const text = base + Array.from(e.results).map((r) => r[0].transcript).join("");
        input.value = input.maxLength > 0 ? text.slice(0, input.maxLength) : text;
        input.dispatchEvent(new Event("input", { bubbles: true }));
      };
      rec.onerror = (e) => say({ "not-allowed": "The microphone is blocked here. Press Windows + H to dictate instead.",
                                 "service-not-allowed": "Dictation is not allowed here. Press Windows + H to dictate instead.",
                                 network: "Dictation could not reach its speech service. Press Windows + H to dictate instead.",
                                 "no-speech": "Nothing was heard.", aborted: "" }[e.error] ?? "Dictation stopped.");
      rec.onend = () => {
        b.setAttribute("aria-pressed", "false");
        b.classList.remove("on");
        if (note.textContent.startsWith("Listening")) say("");
        if (live && live.rec === rec) live = null;
      };
      try { rec.start(); } catch (err) { say("Dictation could not start. Press Windows + H to dictate."); return; }
      live = { rec, b };
      b.setAttribute("aria-pressed", "true");
      b.classList.add("on");
      say("Listening… click the microphone again to stop.");
    });
  });

  // -- status bar: the engine's own status, the last message (opens the full log), project, workspace, units, view shortcuts
  const sb = el("div", "statusbar glass", '<div class="sb-l"></div><div class="sb-c"><span class="sb-proj"></span><span class="sb-work"></span></div><div class="sb-r" role="group" aria-label="View shortcuts"></div>');
  const foot = $("footer");
  foot.id = foot.id || "activity";
  const logBtn = el("button", "sb-log");
  logBtn.type = "button";
  logBtn.title = "Show or hide the activity log";
  logBtn.setAttribute("aria-expanded", "false");
  logBtn.setAttribute("aria-controls", foot.id);
  logBtn.addEventListener("click", () => logBtn.setAttribute("aria-expanded", foot.classList.toggle("open") ? "true" : "false"));
  const logSync = () => { const li = $("#log li"); logBtn.textContent = li ? shortText(li.textContent) : "No activity yet"; logBtn.classList.toggle("err", !!li && li.classList.contains("err")); };
  new MutationObserver(logSync).observe($("#log"), { childList: true });
  logSync();
  sb.querySelector(".sb-l").append($("#engine"), $("#engine-retry"), logBtn);
  sb.querySelector(".sb-c").append($("#units-badge"));
  let studioToggle = () => {}; // set by the Properties screen (viewport_look)
  const focusBtn = el("button", "", ic("expand"));
  const focusSync = () => focusBtn.setAttribute("aria-pressed", body.classList.contains("focus") ? "true" : "false");
  [["layers", "Floors and rooms", () => go("architecture", "Floors and rooms")], ["sliders", "Selected object: properties and materials", () => go("inspector")],
   ["eye", "Studio view in SketchUp: textures, soft shadows, ambient occlusion", () => studioToggle()],
   ["camera", "Render", () => go("render")], ["expand", "Focus: hide the rail and the copilot", () => { body.classList.toggle("focus"); focusSync(); }]].forEach(([icon, tip, run]) => {
    const b = icon === "expand" ? focusBtn : el("button", "", ic(icon));
    b.type = "button";
    b.title = tip;
    b.setAttribute("aria-label", tip);
    b.dataset.sb = icon;
    b.addEventListener("click", run);
    sb.querySelector(".sb-r").appendChild(b);
  });
  focusSync();
  body.appendChild(sb);
  const nameSync = () => {
    const name = projectName || "Untitled project";
    proj.querySelector("b").textContent = name;
    sb.querySelector(".sb-proj").textContent = name;
  };
  nameSync();

  // -- Assets library (rail Assets and Materials) and Room references (top of the Room Generator tab).
  //    Engine calls: assets_list, assets_thumbs, assets_use, assets_update, assets_add_material, assets_add_furniture,
  //    assets_import_folder, room_refs_list / add / remove / generate. An image file is picked with command_attach and a
  //    room reference with room_refs_add's own file window (one file a time); SketchUp gives the panel no way to pick
  //    several files or a folder, so .skp paths and the import folder are typed.
  (function assetsAndRefs() {
    Object.assign(I, {
      star: "M12 4.2l2.3 4.9 5.3.7-3.9 3.7 1 5.3L12 16.2l-4.7 2.6 1-5.3-3.9-3.7 5.3-.7z",
      x: "M6.5 6.5l11 11M17.5 6.5l-11 11",
      trash: "M5 7.5h14M9.5 7.5v-3h5v3M7 7.5l.8 12h8.4l.8-12M10.2 11v5M13.8 11v5",
      image: "M4.5 5.5h15v13h-15zM4.5 15.5l4.5-4.5 4 4 2.5-2.5 4 4M15 9.2a1.2 1.2 0 1 0 0 2.4 1.2 1.2 0 0 0 0-2.4z",
      board: "M4.5 4.5h7v8h-7zM14 4.5h5.5v4.5H14zM14 11.5h5.5v8H14zM4.5 15h7v4.5h-7z",
      clock: "M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16zM12 8v4.3l2.8 1.7",
      upload: "M12 15.5v-10M8 9l4-4 4 4M5 15v4h14v-4",
    });
    const rpc = async (a, args) => (await call(a, args || {})) || { ok: false, text: "No answer from SketchUp", data: {} };
    const cap = (s) => { s = String(s == null ? "" : s).replace(/_/g, " "); return s ? s[0].toUpperCase() + s.slice(1) : ""; };
    const say = (r) => { if (r && r.text) log(!!r.ok, r.text); };
    const plural = (n, w) => `${n} ${w}${n === 1 ? "" : "s"}`;

    // a small modal form on the page's own overlay and dialog: Escape and Cancel close it, Tab stays inside, focus goes back
    const modal = (title, inner, okLabel, onOk) => {
      const ov = el("div", "overlay al-modal", `<form class="dialog"><h2>${esc(title)}</h2><div class="al-form">${inner}</div><p class="al-msg hint" role="status"></p>` +
        `<div class="al-end"><button type="button" data-x>Cancel</button><button class="primary" type="submit">${esc(okLabel)}</button></div></form>`);
      ov.setAttribute("role", "dialog");
      ov.setAttribute("aria-modal", "true");
      ov.setAttribute("aria-label", title);
      const from = document.activeElement;
      const close = () => { ov.remove(); if (from && from.isConnected) from.focus(); };
      ov.addEventListener("keydown", (e) => {
        if (e.key === "Escape") { e.stopPropagation(); return close(); }
        if (e.key !== "Tab") return;
        const f = [...ov.querySelectorAll("input, select, textarea, button")].filter((n) => !n.disabled && n.offsetParent);
        if (e.shiftKey && document.activeElement === f[0]) { e.preventDefault(); f[f.length - 1].focus(); }
        else if (!e.shiftKey && document.activeElement === f[f.length - 1]) { e.preventDefault(); f[0].focus(); }
      });
      ov.querySelector("[data-x]").addEventListener("click", close);
      ov.addEventListener("pointerdown", (e) => { if (e.target === ov) close(); });
      ov.querySelector("form").addEventListener("submit", async (e) => {
        e.preventDefault();
        const b = ov.querySelector("[type=submit]");
        b.disabled = true;
        const msg = await onOk(ov, close);
        b.disabled = false;
        if (ov.isConnected) ov.querySelector(".al-msg").textContent = msg || "";
      });
      body.appendChild(ov);
      (ov.querySelector("input, select, textarea") || ov.querySelector("[type=submit]")).focus();
      return ov;
    };
    const confirmBox = (title, text, okLabel, run) => modal(title, `<p>${esc(text)}</p>`, okLabel, async (_ov, close) => { close(); await run(); });
    // a button that opens a small floating box under itself
    const popover = (btn, pop) => {
      pop.hidden = true;
      body.appendChild(pop);
      const shut = (focus) => { if (pop.hidden) return; pop.hidden = true; btn.setAttribute("aria-expanded", "false"); if (focus) btn.focus(); };
      btn.setAttribute("aria-expanded", "false");
      btn.addEventListener("click", () => {
        if (!pop.hidden) return shut(false);
        pop.hidden = false;
        btn.setAttribute("aria-expanded", "true");
        const r = btn.getBoundingClientRect();
        pop.style.top = r.bottom + 6 + "px";
        pop.style.left = Math.max(8, Math.min(r.left, window.innerWidth - pop.offsetWidth - 8)) + "px";
        const f = pop.querySelector("button");
        if (f) f.focus();
      });
      pop.addEventListener("keydown", (e) => { if (e.key === "Escape") shut(true); });
      document.addEventListener("pointerdown", (e) => { if (!pop.contains(e.target) && !btn.contains(e.target)) shut(false); });
      return shut;
    };
    // the studio preview, or a "being rendered" placeholder (a finish's colour as a hint): never a flat swatch as the picture
    const thumb = (i) => (picture(i.thumb_hd || i.thumb) ? `<img src="${esc(i.thumb_hd || i.thumb)}" alt="" loading="lazy" draggable="false">`
      : `<i class="al-ph${i.preview === "failed" ? " off" : ""}"${Array.isArray(i.rgb) ? ` style="--c:rgb(${i.rgb.slice(0, 3).map((n) => Math.round(+n) || 0).join(",")})"` : ""}>` +
        `<span>${i.preview === "failed" ? "No preview" : "Rendering preview…"}</span></i>`);

    const FIN = [["paint", "Paint", "#d9d4c7"], ["tile", "Tiles", "#b8bcc0"], ["stone", "Stone", "#9a958c"], ["wood", "Wood", "#8a5a34"], ["laminate", "Laminate", "#c2a47c"],
                 ["wallpaper", "Wallpaper", "#a7b3a0"], ["fabric", "Fabric", "#7f8aa0"], ["glass", "Glass", "#a9d3de"], ["metal", "Metal", "#8d939b"],
                 ["plaster", "Plaster", "#e4ded2"], ["concrete", "Concrete", "#7c7f82"], ["other", "Other", "#5a6170"]];
    const COL = { white: "#f4f4f1", grey: "#8e9399", black: "#17181b", beige: "#d8c7a6", brown: "#7a4f2e", red: "#c0392f", orange: "#e08a2e", yellow: "#e6c93a",
                  green: "#4f9a5b", blue: "#3f79c4", purple: "#7c57b8", pink: "#e495b4", metallic: "linear-gradient(135deg, #e3e6ea, #8b929b 55%, #cfd4da)",
                  clear: "repeating-conic-gradient(#c3c9d1 0 25%, #f1f3f6 0 50%) 0 0 / 10px 10px" };

    // ---- Assets library
    const root = $("#assets-root");
    let pick = () => {}, showAssets = () => {}, closeDrawer = () => {};
    if (root) {
      const ROOMS = [["living", "Living room"], ["bedroom", "Bedroom"], ["dining", "Dining room"], ["kitchen", "Kitchen"], ["bathroom", "Bathroom"], ["kids", "Kids room"],
                     ["study", "Home office"], ["hallway", "Hallway"], ["prayer", "Prayer room"], ["entertainment", "Entertainment"], ["outdoor", "Outdoor"], ["any", "Any room"]];
      const CON = [["feature wall", "Feature walls"], ["panelling", "Panelling"], ["partition", "Partitions"], ["ceiling", "Ceilings"]];
      const PAGE = 60;
      const GROUPS = [["finishes", "Finishes"], ["construction", "Construction"], ["furniture", "Furniture"]];
      const S = { node: "all", q: "", sort: "", colour: [], source: "", fav: false, offset: 0, items: [], total: 0, index: [], vocab: {}, tick: 0, loaded: false,
                  group: GROUPS.some((g) => g[0] === store.get("aai-al-group")) ? store.get("aai-al-group") : "furniture", groups: {}, previews: null,
                  open: store.json("aai-al-open") || {} };
      root.className = "al";
      root.innerHTML = `
        <div class="seg al-groups" role="tablist" aria-label="Library">${GROUPS.map(([g, t]) => `<button type="button" role="tab" data-group="${g}"><span>${t}</span><small></small></button>`).join("")}</div>
        <div class="al-tree glass" role="navigation" aria-label="Asset categories"></div>
        <div class="al-main">
          <p class="al-prog hint" role="status" aria-live="polite" hidden></p>
          <div class="al-bar">
            <button type="button" class="al-tog al-treebtn" aria-pressed="true" title="Show or hide the categories" aria-label="Categories">${ic("layout")}</button>
            <div class="al-search">${ic("search")}<input type="search" maxlength="80" placeholder="Search assets" aria-label="Search assets" autocomplete="off"></div>
            <select class="al-sort" aria-label="Sort by" title="Sort by"><option value="">Name</option><option value="room">Room</option><option value="category">Category</option><option value="colour">Colour</option><option value="size">Size</option><option value="recent">Recently used</option><option value="favfirst">Favourites first</option></select>
            <button type="button" class="al-tog al-colbtn" aria-haspopup="dialog"><i class="al-dot" style="--c:conic-gradient(#c0392f, #e6c93a, #4f9a5b, #3f79c4, #7c57b8, #c0392f)"></i>Colour</button>
            <div class="seg al-src" role="group" aria-label="Source"><button type="button" data-src="">All</button><button type="button" data-src="builtin">Built-in</button><button type="button" data-src="mine">Mine</button></div>
            <button type="button" class="al-tog al-favbtn" aria-pressed="false" title="Only my favourites" aria-label="Only my favourites">${ic("star")}</button>
            <div class="seg al-size" role="group" aria-label="Thumbnail size"><button type="button" data-dense="0" title="Large thumbnails" aria-label="Large thumbnails">${ic("full")}</button><button type="button" data-dense="1" title="Small thumbnails" aria-label="Small thumbnails">${ic("grid")}</button></div>
            <button type="button" class="primary al-add" aria-haspopup="menu">${ic("plus")}Add</button>
          </div>
          <div class="al-chips" role="group" aria-label="Active filters"></div>
          <p class="al-note hint" role="status"></p>
          <ul class="al-grid" aria-label="Assets"></ul>
          <div class="al-pager"><button type="button" data-step="-1" aria-label="Previous page">${ic("left")}</button><span class="al-page" aria-live="polite"></span>
            <button type="button" data-step="1" aria-label="Next page">${ic("right")}</button><span class="al-count"></span></div>
        </div>`;
      const q = (s) => root.querySelector(s);
      const treeBox = q(".al-tree"), grid = q(".al-grid"), chipBox = q(".al-chips"), note = q(".al-note");

      // what a tree node asks assets_list for
      const args = (id) => {
        const p = id.split(":");
        if (p[0] === "fav") return { favourites: true };
        if (p[0] === "mine") return { source: "mine" };
        if (p[0] === "recent") return { sort: "recent" };
        // the library tab (S.group) chooses finishes / construction / furniture; a node only narrows inside it
        if (p[0] === "con" || p[0] === "fin" || p[0] === "cat") return { category: p[1] ? [p[1]] : null };
        if (p[0] === "fur") return {};
        if (p[0] === "room") return { room: [p[1]], exact_room: true, category: p[2] ? [p[2]] : null };
        if (p[0] === "light") return { category: ["light"] };
        if (p[0] === "decor") return { category: ["decor", "plant", "rug", "curtain"] };
        return {};
      };
      const hit = (i, a) => i.group === S.group && (!a.type || i.type === a.type) && (!a.source || i.source === a.source) && (!a.favourites || i.favourite) && (!a.sort || i.used || i.added) &&
        (!a.room || a.room.includes(i.room)) && (!a.category || a.category.includes(i.category));
      const count = (id) => { const a = args(id); return S.index.filter((i) => hit(i, a)).length; };
      const find = (list, k) => (list.find((x) => x[0] === k) || [k, cap(k)])[1];
      const label = (id) => {
        const p = id.split(":");
        const top = { all: "All " + (GROUPS.find((g) => g[0] === S.group) || ["", "assets"])[1].toLowerCase(), fav: "Favourites", mine: "Mine (uploads)", recent: "Recently used", con: "Construction", fin: "Finishes", fur: "Furniture", light: "Lighting", decor: "Decor" };
        if (p[0] === "room") return find(ROOMS, p[1]) + (p[2] ? " · " + cap(p[2]) : "");
        return p[1] ? find(p[0] === "con" ? CON : FIN, p[1]) : top[p[0]] || cap(id);
      };
      const tree = () => {
        const row = (id, kids, lead) => {
          const open = !!S.open[id], text = id.split(":").length === 3 ? cap(id.split(":")[2]) : id === "fin" ? "All finishes" : id === "fur" ? "All furniture" : label(id);
          return `<li><div class="al-row">${kids ? `<button type="button" class="al-tw" data-tw="${esc(id)}" aria-expanded="${open}" aria-label="${esc(text)}: show or hide its categories">${ic(open ? "down" : "right")}</button>` : '<i class="al-tw"></i>'}` +
            `<button type="button" class="al-node" data-node="${esc(id)}"${S.node === id ? ' aria-current="true"' : ""}>${lead || ""}<span>${esc(text)}</span><small>${count(id)}</small></button></div>` +
            (kids && open ? `<ul>${kids.join("")}</ul>` : "") + "</li>";
        };
        const order = S.vocab.furniture || [];
        const kids = (r) => [...new Set(S.index.filter((i) => i.group === "furniture" && i.room === r).map((i) => i.category))]
          .sort((a, b) => order.indexOf(a) - order.indexOf(b)).map((c) => row(`room:${r}:${c}`));
        const keep = document.activeElement && treeBox.contains(document.activeElement) ? document.activeElement.dataset.node || "tw:" + document.activeElement.dataset.tw : null;
        const mine = S.index.filter((i) => i.group === S.group);
        const conCats = [...new Set([...CON.map((c) => c[0]), ...mine.map((i) => i.category)])].filter((c) => c && count("con:" + c));
        treeBox.innerHTML = `<ul>${row("all")}</ul>` +
          `<h4>My</h4><ul>${row("fav", null, ic("star")) + row("mine", null, ic("upload")) + row("recent", null, ic("clock"))}</ul>` +
          (S.group === "construction" ? `<h4>Construction</h4><ul>${conCats.map((c) => row("con:" + c)).join("")}</ul>` : "") +
          (S.group === "finishes" ? `<h4>Finishes</h4><ul>${FIN.filter(([c]) => count("fin:" + c)).map(([c, , col]) => row("fin:" + c, null, `<i class="al-dot" style="--c:${col}"></i>`)).join("")}</ul>` : "") +
          (S.group === "furniture" ? `<h4>Furniture by room</h4><ul>${ROOMS.filter(([r]) => count("room:" + r)).map(([r]) => { const k = kids(r); return row("room:" + r, k.length ? k : null); }).join("") + row("light") + row("decor")}</ul>` : "");
        if (keep) { // the list was redrawn under the keyboard: put the focus back on the same row
          const again = [...treeBox.querySelectorAll("button")].find((b) => (b.dataset.node || "tw:" + b.dataset.tw) === keep);
          if (again) again.focus();
        }
        const cur = treeBox.querySelector("[aria-current]"); // keep the chosen row in sight inside the tree's own scroll
        if (cur) treeBox.scrollTop += Math.min(0, cur.getBoundingClientRect().top - treeBox.getBoundingClientRect().top - 8) + Math.max(0, cur.getBoundingClientRect().bottom - treeBox.getBoundingClientRect().bottom + 8);
      };
      const chips = () => {
        const c = [];
        if (S.node !== "all") c.push(["node", label(S.node)]);
        if (S.q) c.push(["q", `"${S.q}"`]);
        S.colour.forEach((k) => c.push(["colour:" + k, cap(k)]));
        if (S.source) c.push(["source", S.source === "mine" ? "Mine" : "Built-in"]);
        if (S.fav) c.push(["fav", "Favourites"]);
        chipBox.innerHTML = c.map(([k, t]) => `<button type="button" class="al-chip" data-chip="${esc(k)}" aria-label="Remove filter: ${esc(t)}"><span>${esc(t)}</span>${ic("x")}</button>`).join("") +
          (c.length > 1 ? '<button type="button" class="link" data-chip="*">Clear all</button>' : "");
      };

      // previews: every missing one is drawn in the background (finishes in Blender, the rest in a SketchUp studio scene).
      // A card shows a placeholder until its picture exists; while any is being drawn the page asks assets_thumbs every
      // 2 s (which also draws the cards in view first), swaps each new picture in and shows the progress above the grid.
      const failedIds = new Set();
      let polling = false, pollTimer = 0, idle = 0;
      const cardOf = (id) => [...grid.children].find((c) => c.dataset.id === id);
      const progress = (sum) => {
        const g = sum && sum[S.group], p = q(".al-prog");
        if (sum) S.previews = sum;
        const busy = g ? (g.rendering || 0) + (g.missing || 0) : 0;
        p.hidden = !g || (!busy && !g.failed);
        if (g) p.innerHTML = busy ? `<i class="al-spin" aria-hidden="true"></i>Studio previews: ${g.ready} of ${g.total} ready, ${busy} being rendered…`
          : g.failed ? `${plural(g.failed, "preview")} could not be rendered; they show a placeholder.` : "";
      };
      const setThumb = (id, url) => {
        [S.items, S.index].forEach((l) => { const it = l.find((x) => x.id === id); if (it) { it.thumb = url; it.preview = "ready"; } });
        const c = cardOf(id);
        if (c) c.querySelector(".al-thumb").innerHTML = thumb({ thumb: url });
        if (drawer && drawer.dataset.id === id) drawer.querySelector(".al-big").innerHTML = thumb({ thumb: url });
      };
      const pump = async () => {
        clearTimeout(pollTimer);
        if (polling || !S.loaded) return;
        const ids = S.items.filter((i) => !picture(i.thumb) && !failedIds.has(i.id)).map((i) => i.id);
        if (drawer && drawer.dataset.wait) ids.unshift(drawer.dataset.id);
        const g = S.previews && S.previews[S.group];
        if (!ids.length && !(g && (g.rendering || g.missing))) return progress(S.previews);
        polling = true;
        const r = await rpc("assets_thumbs", ids.length ? { ids: [...new Set(ids)], limit: 3, budget_s: 2 } : { group: S.group, limit: 3, budget_s: 2 });
        polling = false;
        const d = r.data || {};
        (d.built || []).forEach((b) => { if (picture(b.thumb)) { setThumb(b.id, b.thumb + (b.thumb.includes("?") ? "&" : "?") + "v=" + Date.now()); if (drawer && drawer.dataset.id === b.id) delete drawer.dataset.wait; } });
        (d.failed || []).forEach((f) => failedIds.add(f.id));
        progress(d.summary);
        const g2 = d.summary && d.summary[S.group];
        idle = (d.built || []).length || (d.remaining || 0) + (d.pending || 0) ? 0 : idle + 1; // nothing moving for 6 rounds: stop asking
        if (r.ok && idle < 6 && ((d.remaining || 0) + (d.pending || 0) > 0 || (g2 && (g2.rendering || g2.missing)) || (drawer && drawer.dataset.wait))) pollTimer = setTimeout(pump, 2000);
      };
      const want = () => { idle = 0; if (!polling) { clearTimeout(pollTimer); pollTimer = setTimeout(pump, 300); } };

      const draw = () => {
        grid.innerHTML = S.items.map((i) => `<li class="al-card" data-id="${esc(i.id)}"><button type="button" class="al-open" title="${esc(i.name)}"><span class="al-thumb">${thumb(i)}</span><span class="al-name">${esc(i.source === "mine" ? cap(i.name) : i.name)}</span></button>` +
          `<button type="button" class="al-star" aria-pressed="${i.favourite ? "true" : "false"}" aria-label="Favourite: ${esc(i.name)}" title="Favourite">${ic("star")}</button>${i.source === "mine" ? '<span class="al-mine">Mine</span>' : ""}</li>`).join("") ||
          `<li class="al-none">${S.loaded && !grid.hasAttribute("aria-busy") ? "Nothing here yet. Change the filters, or add your own with Add." : "Loading…"}</li>`;
        [...grid.children].forEach((c) => {
          if (!c.dataset.id) return;
          const img = c.querySelector("img");
          if (img) img.addEventListener("error", () => { const i = S.items.find((x) => x.id === c.dataset.id); if (!i) return; i.thumb = null; c.querySelector(".al-thumb").innerHTML = thumb(i); want(); });
        });
        want();
        const pages = Math.max(1, Math.ceil(S.total / PAGE)), page = Math.floor(S.offset / PAGE) + 1;
        q(".al-page").textContent = `${page} / ${pages}`;
        q('[data-step="-1"]').disabled = page <= 1;
        q('[data-step="1"]').disabled = page >= pages;
        q(".al-count").textContent = plural(S.total, "item");
      };
      const load = async () => {
        const a = args(S.node), t = ++S.tick;
        grid.setAttribute("aria-busy", "true");
        // room / category / favourites-first sort here (the engine sorts by name, colour, size, recent): up to 500 items are fetched, sorted and paged
        const by = (k) => (x, y) => String(x[k] || "").localeCompare(String(y[k] || "")) || String(x.name).localeCompare(String(y.name));
        const own = { room: by("room"), category: by("category"), favfirst: (x, y) => (y.favourite ? 1 : 0) - (x.favourite ? 1 : 0) || String(x.name).localeCompare(String(y.name)) }[S.sort];
        const r = await rpc("assets_list", { group: S.group, type: a.type || "all", room: a.room || [], category: a.category || [], exact_room: !!a.exact_room, colour: S.colour, source: S.source || a.source || "",
                                             search: S.q, sort: own ? "" : S.sort || a.sort || "", favourites: !!(S.fav || a.favourites), limit: own ? 500 : PAGE, offset: own ? 0 : S.offset });
        if (t !== S.tick) return;
        grid.removeAttribute("aria-busy");
        const d = r.data || {};
        if (d.groups) S.groups = d.groups;
        groupTabs();
        progress(d.previews);
        S.items = d.items || [];
        if (own) S.items = S.items.slice().sort(own).slice(S.offset, S.offset + PAGE);
        S.total = d.total || 0;
        if (d.vocabulary) S.vocab = d.vocabulary;
        note.textContent = r.ok ? d.engine_error || "" : r.text || "";
        if (S.offset && !S.items.length && S.total) { S.offset = Math.floor((S.total - 1) / PAGE) * PAGE; return load(); }
        draw();
      };
      // every item once, for the counts of the tree (assets_list counts by one field; a room's categories need both)
      const index = async () => {
        const all = [];
        for (let o = 0; o < 5000; o += 500) {
          const r = await rpc("assets_list", { type: "all", limit: 500, offset: o });
          const d = r.data || {};
          if (d.vocabulary) S.vocab = d.vocabulary;
          all.push(...(d.items || []));
          if (!r.ok || !(d.items || []).length || all.length >= (d.total || 0)) break;
        }
        S.index = all;
        tree();
      };
      const refresh = () => { index(); return load(); };
      const groupTabs = () => root.querySelectorAll(".al-groups button").forEach((b) => {
        b.setAttribute("aria-selected", b.dataset.group === S.group ? "true" : "false");
        b.setAttribute("aria-pressed", b.dataset.group === S.group ? "true" : "false");
        const n = S.groups[b.dataset.group];
        b.querySelector("small").textContent = n == null ? "" : n;
      });
      const setGroup = (g) => { if (!GROUPS.some((x) => x[0] === g)) return; store.set("aai-al-group", g); failedIds.clear(); idle = 0; return change({ group: g, node: "all" }); };
      const sync = () => {
        groupTabs();
        q(".al-search input").value = S.q;
        q(".al-sort").value = S.sort;
        q(".al-favbtn").setAttribute("aria-pressed", S.fav ? "true" : "false");
        root.querySelectorAll(".al-src button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.src === S.source ? "true" : "false"));
        colPop.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", S.colour.includes(b.dataset.col) ? "true" : "false"));
        q(".al-colbtn").classList.toggle("on", S.colour.length > 0);
        chips();
        tree();
        return load();
      };
      const change = (patch) => { Object.assign(S, patch, { offset: 0 }); return sync(); };
      pick = (node) => { const p = node.split(":"); if (p[0] === "room") S.open["room:" + p[1]] = true; return change({ node }); };

      const setFav = async (i) => {
        const r = await rpc("assets_update", { id: i.id, favourite: !i.favourite });
        if (!r.ok) { say(r); return r; }
        const on = !i.favourite;
        [S.items, S.index].forEach((l) => { const it = l.find((x) => x.id === i.id); if (it) it.favourite = on; });
        i.favourite = on;
        const c = cardOf(i.id);
        if (c) c.querySelector(".al-star").setAttribute("aria-pressed", on ? "true" : "false");
        tree();
        if (S.fav || S.node === "fav") load();
        return r;
      };

      // -- the detail drawer
      let drawer = null, drawerFrom = null;
      closeDrawer = () => { if (!drawer) return; drawer.remove(); drawer = null; if (drawerFrom && drawerFrom.isConnected) drawerFrom.focus(); };
      const openDrawer = (id, from) => {
        const i = S.items.find((x) => x.id === id);
        if (!i) return;
        closeDrawer();
        drawerFrom = from || null;
        const mine = i.source === "mine";
        const opts = (list, cur) => [...new Set([...(list || []), cur].filter(Boolean))].map((v) => `<option value="${esc(v)}"${v === cur ? " selected" : ""}>${esc(cap(v))}</option>`).join("");
        const size = Array.isArray(i.size_mm) && i.size_mm.length ? i.size_mm.map((n) => Math.round(+n)).join(" × ") + " mm" : "Not measured";
        drawer = el("div", "al-drawer", `
          <div class="al-dhead"><b>${esc(cap(i.type))}</b><button type="button" class="al-x" aria-label="Close details" title="Close">${ic("x")}</button></div>
          <div class="al-thumb al-big">${thumb(i)}</div>
          <label>Name<input class="al-n" maxlength="60" value="${esc(i.name)}"${mine ? "" : " disabled"}></label>
          ${i.type === "furniture" ? `<label>Room<select class="al-r"${mine ? "" : " disabled"}>${opts(S.vocab.rooms, i.room)}</select></label>` : ""}
          <label>Category<select class="al-c"${mine ? "" : " disabled"}>${opts(S.vocab[i.type], i.category)}</select></label>
          <dl class="al-meta"><dt>Source</dt><dd>${mine ? "Mine" : "Built-in"}</dd><dt>Size</dt><dd>${esc(size)}</dd>${i.colour_family ? `<dt>Colour</dt><dd>${esc(cap(i.colour_family))}</dd>` : ""}${i.used ? `<dt>Last used</dt><dd>${esc(i.used)}</dd>` : ""}</dl>
          ${mine ? "" : '<p class="hint">A built-in item can be used and made a favourite; its name and category are fixed.</p>'}
          ${i.type === "furniture" ? `<div class="al-edit">${mine && i.path !== false ? "" : '<p class="hint">Built-in piece: its size and materials come from the design. Place it, then select it in SketchUp: Properties changes its size and replaces its materials.</p>'}</div>` : ""}
          <p class="al-dmsg hint" role="status"></p>
          <div class="al-dacts"><button type="button" class="primary al-use">${i.type === "material" ? "Apply to the selection" : i.type === "furniture" && (mine || /^tpl:/.test(i.id)) ? "Place in the model" : "Use"}</button>
            ${i.type === "material" ? '<button type="button" class="al-every" title="Every face and object in the model that has the material of the selected face or object takes this finish">Replace everywhere</button>' : ""}
            <button type="button" class="al-tog al-dfav" aria-pressed="${i.favourite ? "true" : "false"}">${ic("star")}Favourite</button>
            ${mine ? `<button type="button" class="link danger al-rm">${ic("trash")}Remove</button>` : ""}</div>`);
        drawer.setAttribute("role", "dialog");
        drawer.setAttribute("aria-label", "Details: " + i.name);
        drawer.dataset.id = i.id;
        const d = drawer, msg = d.querySelector(".al-dmsg");
        const upd = async (patch) => {
          const r = await rpc("assets_update", Object.assign({ id: i.id }, patch));
          msg.textContent = r.text || "";
          say(r);
          if (r.ok && r.data && r.data.item) Object.assign(i, r.data.item);
          if (r.ok) refresh();
          return r;
        };
        d.querySelector(".al-x").addEventListener("click", closeDrawer);
        d.addEventListener("keydown", (e) => { if (e.key === "Escape") closeDrawer(); });
        d.querySelector(".al-n").addEventListener("change", async (e) => { const v = e.target.value.trim(); if (!v || v === i.name || !(await upd({ name: v })).ok) e.target.value = i.name; });
        [[".al-r", "room"], [".al-c", "category"]].forEach(([s, k]) => {
          const f = d.querySelector(s);
          if (f) f.addEventListener("change", async () => { if (!(await upd({ [k]: f.value })).ok) f.value = i[k]; });
        });
        d.querySelector(".al-dfav").addEventListener("click", async (e) => { const r = await setFav(i); if (r.ok) e.currentTarget.setAttribute("aria-pressed", i.favourite ? "true" : "false"); else msg.textContent = r.text || ""; });
        d.querySelector(".al-use").addEventListener("click", async (e) => {
          const b = e.currentTarget;
          b.disabled = true;
          const r = await rpc("assets_use", { id: i.id });
          msg.textContent = r.text || "";
          say(r);
          const c = r.ok && r.data && r.data.call; // a design edit: the engine names the action that applies it
          if (c && c.action) { // it rebuilds the house: asked first, never run on its own
            confirmBox("Change the house?", (c.text || r.text || i.name) + " The house is rebuilt with it (one undo step).", "Apply", async () => {
              msg.textContent = (r.text || "") + " Working…";
              const r2 = await rpc(c.action, c.args || {});
              msg.textContent = r2.text || r.text || "";
              say(r2);
            });
          }
          b.disabled = false;
          if (r.ok) index();
        });
        const every = d.querySelector(".al-every");
        if (every) every.addEventListener("click", async () => {
          every.disabled = true;
          const r = await rpc("assets_use", { id: i.id, mode: "replace" });
          msg.textContent = r.text || "";
          say(r);
          every.disabled = false;
        });
        // size (W, D, H with the proportion lock) and material slots of the owner's piece: saved as its defaults in a
        // variant file (the .skp itself is never changed); the preview is drawn again and placing uses the edit
        const box = d.querySelector(".al-edit");
        if (box && mine) {
          let m = null, lock = false;
          const NAMES = ["Width", "Depth", "Height"];
          const paint = () => {
            if (!d.isConnected) return;
            lock = !!m.lock_proportions;
            box.innerHTML = `<h4>Size</h4>
              <div class="al-size3">${NAMES.map((t, n) => `<label>${t}, mm<input type="number" data-n="${n}" min="10" max="10000" step="1" value="${Math.round(+m.size_mm[n])}"></label>`).join("")}</div>
              <div class="al-row2"><label class="al-line"><input type="checkbox" class="al-lock"${lock ? " checked" : ""}>Keep proportions</label>
                ${m.size_set ? '<button type="button" class="link al-rsize">Reset to the model size</button>' : ""}</div>
              <p class="hint">The model's own size: ${m.base_size_mm.map((v) => Math.round(+v)).join(" × ")} mm</p>
              <h4>Materials</h4>
              <ul class="al-slots">${m.slots.map((s, n) => `<li data-n="${n}"><i class="al-dot" style="--c:${s.rgb ? `rgb(${s.rgb.join(",")})` : "#d8d8d8"}"></i>` +
                `<span><b>${esc(s.slot === "(default)" ? "No material (default)" : s.slot)}</b><small>${s.share}% of the surface${s.textured ? ", textured" : ""}${s.replaced_by ? " · now " + esc(s.replaced_by.name || "a colour") : ""}</small></span>` +
                `<button type="button" class="link al-rep">Replace</button>${s.replaced_by ? '<button type="button" class="link al-orig">Original</button>' : ""}</li>`).join("")}</ul>
              ${m.slots.some((s) => s.replaced_by) ? '<button type="button" class="link al-rmats">Put every original material back</button>' : ""}
              <div class="al-pick" hidden></div>
              <p class="hint">Saved as this piece's defaults: placing it from the library uses them. Your own .skp file is never changed.</p>`;
          };
          const read = async () => {
            const r = await rpc("assets_materials", { id: i.id });
            if (!d.isConnected) return;
            if (!r.ok || !r.data || !r.data.editable) { box.innerHTML = `<p class="hint">${esc(r.text || "This piece cannot be edited.")}</p>`; return; }
            m = r.data;
            paint();
          };
          const edit = async (patch) => {
            box.setAttribute("aria-busy", "true");
            msg.textContent = "Saving…";
            const r = await rpc("assets_update", Object.assign({ id: i.id }, patch));
            box.removeAttribute("aria-busy");
            msg.textContent = r.text || "";
            say(r);
            if (r.ok && r.data && r.data.item) {
              Object.assign(i, r.data.item);
              d.querySelector(".al-big").innerHTML = thumb(i);
              const c = cardOf(i.id);
              if (c) c.querySelector(".al-thumb").innerHTML = thumb(i);
              d.dataset.wait = "1";
              want();
            }
            await read();
            return r;
          };
          box.innerHTML = '<p class="hint"><i class="al-spin" aria-hidden="true"></i>Reading the model…</p>';
          read();
          box.addEventListener("change", (e) => {
            const f = e.target;
            if (f.classList.contains("al-lock")) return edit({ proportional: f.checked });
            if (f.dataset.n == null) return;
            const v = +f.value;
            if (!(v >= 10 && v <= 10000)) { msg.textContent = "Each size is 10 to 10000 mm."; f.value = Math.round(+m.size_mm[+f.dataset.n]); return; }
            const size = [null, null, null];
            size[+f.dataset.n] = v;
            edit({ size_mm: size, proportional: !!box.querySelector(".al-lock").checked });
          });
          box.addEventListener("click", async (e) => {
            const t = e.target, li = t.closest("li[data-n]"), s = li && m.slots[+li.dataset.n];
            if (t.closest(".al-rsize")) return edit({ reset_size: true });
            if (t.closest(".al-rmats")) return edit({ reset_materials: true });
            if (t.closest(".al-orig") && s) return edit({ materials: { [s.slot]: null } });
            const card = t.closest(".al-pick [data-fin]");
            if (card) return edit({ materials: { [box.querySelector(".al-pick").dataset.slot]: card.dataset.fin } });
            if (!t.closest(".al-rep") || !s) return;
            // the finishes library, the same studio previews as the Finishes tab, with a search
            const pk = box.querySelector(".al-pick");
            pk.hidden = false;
            pk.dataset.slot = s.slot;
            pk.innerHTML = `<div class="al-search">${ic("search")}<input type="search" placeholder="Search finishes for ${esc(s.slot)}" aria-label="Search finishes"></div><ul class="al-grid al-mini"></ul>`;
            const fill = async (text) => {
              const r = await rpc("assets_list", { group: "finishes", search: text || "", limit: 120 });
              pk.querySelector("ul").innerHTML = ((r.data && r.data.items) || []).map((f) => `<li class="al-card"><button type="button" class="al-open" data-fin="${esc(f.id)}" title="${esc(f.name)}"><span class="al-thumb">${thumb(f)}</span><span class="al-name">${esc(f.name)}</span></button></li>`).join("") || '<li class="al-none">No finish found.</li>';
            };
            let typed;
            pk.querySelector("input").addEventListener("input", (ev) => { clearTimeout(typed); typed = setTimeout(() => fill(ev.target.value.trim()), 250); });
            fill("");
            pk.scrollIntoView({ block: "nearest" });
          });
        }
        const rm = d.querySelector(".al-rm");
        if (rm) rm.addEventListener("click", () => confirmBox("Remove from the library", `${i.name} and its library files are deleted from this computer. This cannot be undone.`, "Remove", async () => {
          const r = await upd({ remove: true });
          if (r.ok) closeDrawer();
        }));
        body.appendChild(d);
        d.querySelector(".al-x").focus();
      };

      // -- the Add menu and its three forms
      const sel = (name, list, blank) => `<select name="${name}">${blank ? `<option value="">${blank}</option>` : ""}${(list || []).map((v) => `<option value="${esc(v)}">${esc(cap(v))}</option>`).join("")}</select>`;
      const fromRadios = (other) => `<fieldset class="al-from"><legend>Take it from</legend><label class="al-line"><input type="radio" name="from" value="selection" checked>The SketchUp selection</label>` +
        `<label class="al-line"><input type="radio" name="from" value="${other[0]}">${other[1]}</label></fieldset>`;
      const added = (r) => { note.textContent = r.text || ""; refresh(); };
      const addMaterial = () => {
        const ov = modal("Add my material", `<label>Name<input name="name" required maxlength="60" autocomplete="off"></label><label>Category${sel("category", S.vocab.material || FIN.map((f) => f[0]))}</label>` +
          fromRadios(["file", "An image file (JPG or PNG)"]) +
          `<div class="al-file" hidden><label>Image file<input name="path" placeholder="C:\\…\\oak.jpg" autocomplete="off"></label><button type="button" data-pick>Choose an image…</button>` +
          `<div class="al-two"><label>Tile width, mm<input name="tw" type="number" min="1" max="20000" value="600"></label><label>Tile height, mm<input name="th" type="number" min="1" max="20000" value="600"></label></div></div>` +
          `<label class="al-line"><input type="checkbox" name="usecol">Set the colour myself<input type="color" name="colour" value="#b08d6a" aria-label="Colour"></label>`,
        "Add material", async (o, close) => {
          const f = o.querySelector("form").elements, a = { name: f.name.value.trim(), category: f.category.value, from: f.from.value };
          if (a.from === "file") {
            a.path = f.path.value.trim().replace(/^"|"$/g, "");
            if (!a.path) return "Choose an image file first";
            if (+f.tw.value >= 1 && +f.th.value >= 1) a.tile_mm = [+f.tw.value, +f.th.value];
          }
          if (f.usecol.checked) a.colour = [1, 3, 5].map((k) => parseInt(f.colour.value.slice(k, k + 2), 16));
          const r = await rpc("assets_add_material", a);
          say(r);
          if (!r.ok) return r.text || "Not added";
          close();
          added(r);
        });
        const f = ov.querySelector("form");
        f.addEventListener("change", () => { ov.querySelector(".al-file").hidden = f.elements.from.value !== "file"; });
        ov.querySelector("[data-pick]").addEventListener("click", async () => {
          const r = await rpc("command_attach");
          if (r.ok && r.data && r.data.path) f.elements.path.value = r.data.path; else ov.querySelector(".al-msg").textContent = r.text || "";
        });
      };
      const addFurniture = () => {
        const ov = modal("Add my furniture", fromRadios(["files", "SketchUp files (.skp)"]) +
          `<label class="al-file" hidden>File paths, one on each line<textarea name="paths" rows="4" placeholder="A:\\SKETCHUP\\models\\sofa.skp" spellcheck="false"></textarea></label>` +
          `<div class="al-two"><label>Room${sel("room", S.vocab.rooms || ROOMS.map((r) => r[0]), "From its name")}</label><label>Category${sel("category", S.vocab.furniture, "From its name")}</label></div>` +
          `<label>Name<input name="name" maxlength="60" placeholder="Optional" autocomplete="off"></label>`,
        "Add furniture", async (o, close) => {
          const f = o.querySelector("form").elements, a = { from: f.from.value };
          if (a.from === "files") {
            a.paths = f.paths.value.split(/\r?\n/).map((p) => p.trim().replace(/^"|"$/g, "")).filter(Boolean);
            if (!a.paths.length) return "Type the path of at least one .skp file";
          }
          ["room", "category", "name"].forEach((k) => { if (f[k].value.trim()) a[k] = f[k].value.trim(); });
          const r = await rpc("assets_add_furniture", a);
          say(r);
          const d = r.data || {}, bad = d.refused || [];
          if ((d.added || []).length) added(r);
          if (!r.ok || bad.length) return (r.text || "Not added") + (bad.length ? " Refused: " + bad.map((x) => `${x.file} (${x.reason})`).join("; ") : "");
          close();
        });
        const f = ov.querySelector("form");
        f.addEventListener("change", () => { ov.querySelector(".al-file").hidden = f.elements.from.value !== "files"; });
      };
      const importFolder = () => {
        let checked = false;
        const ov = modal("Import a folder", `<label>Folder<input name="folder" placeholder="Blank: your download folders" autocomplete="off"></label>` +
          `<div class="al-two"><label>Room${sel("room", S.vocab.rooms || ROOMS.map((r) => r[0]), "From each name")}</label><label>Category${sel("category", S.vocab.furniture, "From each name")}</label></div>` +
          `<p class="hint">Every new .skp in the folder is checked first; nothing is added until you confirm.</p><div class="al-dry" tabindex="0" aria-label="What will be added" hidden></div>`,
        "Check the folder", async (o, close) => {
          const f = o.querySelector("form").elements, a = { folder: f.folder.value.trim().replace(/^"|"$/g, ""), dry_run: !checked };
          ["room", "category"].forEach((k) => { if (f[k].value) a[k] = f[k].value; });
          const r = await rpc("assets_import_folder", a);
          const d = r.data || {};
          if (!r.ok) return r.text || "The folder could not be read";
          if (checked) { say(r); close(); return added(r); }
          const items = d.items || [], skipped = d.skipped || [], n = items.filter((x) => x.added !== false).length;
          const base = (p) => String(p).split(/[\\/]/).pop();
          const dry = o.querySelector(".al-dry");
          dry.hidden = false;
          dry.innerHTML = `<ul>${items.map((x) => `<li${x.added === false ? ' class="off"' : ""}><span>${esc(x.name)}</span><small>${x.added === false ? esc(x.reason || "not added") : esc(cap(x.room) + " · " + cap(x.category))}${x.unsorted && x.added !== false ? " <b>Unsorted</b>" : ""}</small></li>`).join("")}` +
            `${skipped.map((x) => `<li class="off"><span>${esc(base(x.file))}</span><small>Skipped: ${esc(x.reason)}</small></li>`).join("")}</ul>`;
          if (!items.length && !skipped.length) dry.innerHTML = "<p>No new .skp file in that folder.</p>";
          checked = n > 0;
          o.querySelector("[type=submit]").textContent = checked ? `Add ${plural(n, "model")}` : "Check the folder";
          return r.text;
        });
        ov.querySelector("form").addEventListener("input", () => { if (!checked) return; checked = false; ov.querySelector("[type=submit]").textContent = "Check the folder"; ov.querySelector(".al-dry").hidden = true; });
      };
      const addMenu = el("div", "menu al-pop", `<button type="button" role="menuitem" data-add="material">${ic("layers")}Add my material</button>` +
        `<button type="button" role="menuitem" data-add="furniture">${ic("cube")}Add my furniture</button><button type="button" role="menuitem" data-add="folder">${ic("folder")}Import a folder</button>`);
      addMenu.setAttribute("role", "menu");
      addMenu.setAttribute("aria-label", "Add to the library");
      const shutAdd = popover(q(".al-add"), addMenu);
      addMenu.addEventListener("click", (e) => {
        const b = e.target.closest("[data-add]");
        if (!b) return;
        shutAdd(true);
        ({ material: addMaterial, furniture: addFurniture, folder: importFolder })[b.dataset.add]();
      });
      const colPop = el("div", "al-pop al-cols", Object.keys(COL).map((k) => `<button type="button" class="al-col" data-col="${k}" aria-pressed="false" aria-label="${cap(k)}" title="${cap(k)}" style="--c:${COL[k]}"></button>`).join(""));
      colPop.setAttribute("role", "dialog");
      colPop.setAttribute("aria-label", "Colour");
      popover(q(".al-colbtn"), colPop);
      colPop.addEventListener("click", (e) => {
        const b = e.target.closest("[data-col]");
        if (b) change({ colour: S.colour.includes(b.dataset.col) ? S.colour.filter((c) => c !== b.dataset.col) : [...S.colour, b.dataset.col] });
      });

      // -- wiring
      q(".al-groups").addEventListener("click", (e) => { const b = e.target.closest("[data-group]"); if (b) setGroup(b.dataset.group); });
      treeBox.addEventListener("click", (e) => {
        const tw = e.target.closest("[data-tw]"), node = e.target.closest("[data-node]");
        if (tw) { S.open[tw.dataset.tw] = !S.open[tw.dataset.tw]; store.set("aai-al-open", JSON.stringify(S.open)); tree(); }
        else if (node) pick(node.dataset.node);
      });
      let typing;
      q(".al-search input").addEventListener("input", (e) => { clearTimeout(typing); const v = e.target.value.trim(); typing = setTimeout(() => { if (v !== S.q) change({ q: v }); }, 250); });
      q(".al-sort").addEventListener("change", (e) => change({ sort: e.target.value }));
      q(".al-src").addEventListener("click", (e) => { const b = e.target.closest("[data-src]"); if (b) change({ source: b.dataset.src }); });
      q(".al-favbtn").addEventListener("click", () => change({ fav: !S.fav }));
      const dense = (on) => { root.classList.toggle("dense", on); store.set("aai-al-dense", on ? "1" : "0"); root.querySelectorAll(".al-size button").forEach((b) => b.setAttribute("aria-pressed", (b.dataset.dense === "1") === on ? "true" : "false")); };
      q(".al-size").addEventListener("click", (e) => { const b = e.target.closest("[data-dense]"); if (b) dense(b.dataset.dense === "1"); });
      dense(store.get("aai-al-dense") === "1");
      const treeShow = (on) => { root.classList.toggle("no-tree", !on); store.set("aai-al-tree", on ? "1" : "0"); q(".al-treebtn").setAttribute("aria-pressed", on ? "true" : "false"); };
      q(".al-treebtn").addEventListener("click", () => treeShow(root.classList.contains("no-tree")));
      treeShow(store.get("aai-al-tree") !== "0");
      chipBox.addEventListener("click", (e) => {
        const b = e.target.closest("[data-chip]");
        if (!b) return;
        const k = b.dataset.chip;
        change(k === "*" ? { node: "all", q: "", colour: [], source: "", fav: false } : k === "node" ? { node: "all" } : k === "q" ? { q: "" } : k === "source" ? { source: "" } : k === "fav" ? { fav: false }
          : { colour: S.colour.filter((c) => c !== k.slice(7)) });
      });
      grid.addEventListener("click", (e) => {
        const card = e.target.closest(".al-card");
        if (!card) return;
        const i = S.items.find((x) => x.id === card.dataset.id);
        if (e.target.closest(".al-star")) { if (i) setFav(i); } else if (e.target.closest(".al-open")) openDrawer(card.dataset.id, card.querySelector(".al-open"));
      });
      q(".al-pager").addEventListener("click", (e) => { const b = e.target.closest("[data-step]"); if (!b) return; S.offset = Math.max(0, S.offset + PAGE * +b.dataset.step); load(); main.scrollTop = 0; });
      showAssets = () => { if (S.loaded) return; S.loaded = true; index(); sync(); };
      [["materials", "finishes"], ["assets", null]].forEach(([k, g]) => { const b = $(`.rail button[data-rail="${k}"]`); if (b) b.addEventListener("click", () => { S.loaded = true; index(); if (g) setGroup(g); else sync(); }); });
      App.assetsGroup = (g) => { S.loaded = true; index(); return setGroup(g); }; // the Materials rail entry and tests open a library tab
      const old = $("#tab-library h2.sub.fold"); // the older by-kind list sits under the library, shut the first time
      if (old && !store.get("aai-al-seen")) { store.set("aai-al-seen", "1"); if (old.getAttribute("aria-expanded") === "true") old.click(); }
      draw();
    }

    // ---- Room references: per room, photos (build the room to match) and mood boards (apply colours, materials, style)
    const rr = $("#room-refs-root");
    let rrLoad = () => {};
    if (rr) {
      const R = { rooms: [], room: store.get("aai-rr-room"), busy: false, results: [], max: 12 };
      rr.className = "rr glass";
      rr.innerHTML = `<h3>${ic("image")}Room references</h3>
        <p class="rr-empty hint">Import a plan first: when the house is built from it, every room is listed here by name and can be given its photos or a mood board.</p>
        <div class="rr-body" hidden>
          <div class="rr-pick"><label for="rr-room">Room</label><select id="rr-room"></select><span class="rr-badge" aria-live="polite"></span></div>
          <div class="rr-add">
            <button type="button" class="rr-kind" data-kind="photo">${ic("camera")}<b>Add room photos</b><small>A picture of the finished room: the room is built to match it</small></button>
            <button type="button" class="rr-kind" data-kind="moodboard">${ic("board")}<b>Add mood board / concept board</b><small>No proper 3D picture: its colours, materials and style are applied</small></button>
          </div>
          <p class="hint rr-tip">Several images at once: the file window opens again for the next one, press Cancel when you have added them all.</p>
          <ul class="rr-strip" aria-label="References of this room"></ul>
          <div class="rr-acts"><button type="button" class="primary" data-gen="one">Generate this room</button><button type="button" data-gen="all">Generate all rooms</button>
            <button type="button" class="link danger" data-clear>Remove all</button></div>
          <p class="rr-msg hint" role="status"></p>
          <ul class="rr-results" aria-label="Results"></ul>
        </div>`;
      const q = (s) => rr.querySelector(s);
      const select = q("#rr-room"), msg = q(".rr-msg");
      const room = () => R.rooms.find((x) => x.id === R.room);
      const storey = (s) => (s === 0 || s === "0" ? "Ground floor" : typeof s === "number" || /^\d+$/.test(String(s)) ? "Floor " + s : s ? cap(s) : "House");
      const tag = (kind) => `<span class="rr-tag${kind === "moodboard" ? " mood" : ""}">${ic(kind === "moodboard" ? "board" : "camera")}${kind === "moodboard" ? "Mood board" : "Photo"}</span>`;
      const src = (p) => (picture(p) ? p : "file:///" + encodeURI(String(p).replace(/\\/g, "/")).replace(/#/g, "%23").replace(/\?/g, "%3F"));
      const draw = () => {
        const rm = room();
        if (!rm) return;
        const refs = rm.references || [], n = refs.length;
        const groups = new Map();
        R.rooms.forEach((x) => { const k = storey(x.storey); groups.set(k, (groups.get(k) || []).concat(x)); });
        select.innerHTML = [...groups].map(([g, list]) => `<optgroup label="${esc(g)}">${list.map((x) => `<option value="${esc(x.id)}">${esc(x.name)}${x.area_m2 ? " · " + (+x.area_m2).toFixed(1) + " m²" : ""}${(x.references || []).length ? ` (${x.references.length})` : ""}</option>`).join("")}</optgroup>`).join("");
        select.value = R.room;
        q(".rr-badge").innerHTML = n ? `<b>${n}</b> of ${R.max} references: ${plural(rm.photos || 0, "photo")}, ${plural(rm.moodboards || 0, "mood board")}` : "No references yet";
        q(".rr-strip").innerHTML = refs.map((x) => `<li class="rr-ref"><span class="al-thumb">${x.exists === false ? `<i class="al-ico">${ic("image")}</i>` : `<img src="${esc(src(x.path))}" alt="" loading="lazy" draggable="false">`}</span>${tag(x.kind)}` +
          `<span class="rr-file" title="${esc(x.path)}">${esc(x.file)}${x.exists === false ? " (file missing)" : ""}</span><button type="button" class="rr-x" data-path="${esc(x.path)}" aria-label="Remove ${esc(x.file)}" title="Remove">${ic("x")}</button></li>`).join("");
        rr.querySelectorAll(".rr-strip img").forEach((im) => im.addEventListener("error", () => { im.outerHTML = `<i class="al-ico">${ic("image")}</i>`; }));
        rr.querySelectorAll(".rr-kind").forEach((b) => { b.disabled = R.busy || n >= R.max; });
        q('[data-gen="one"]').disabled = R.busy || !n;
        q('[data-gen="all"]').disabled = R.busy || !R.rooms.some((x) => (x.references || []).length);
        q("[data-clear]").hidden = !n;
        q("[data-clear]").disabled = R.busy;
        q(".rr-results").innerHTML = R.results.map((x) => `<li><div class="rr-rh"><b>${esc(x.name || x.room_id)}</b>` +
          (x.pending ? '<span class="rr-state wait"><i class="spinner"></i>Working…</span>' : x.ok ? '<span class="rr-state ok">Done</span>' : `<span class="rr-state err">${x.failed ? plural(x.failed, "step") + " failed" : "Failed"}</span>`) + "</div>" +
          `${(x.used || []).length ? `<ul>${x.used.map((u) => `<li>${tag(u.kind)}<span class="rr-file">${esc(u.file)}</span><small>${u.via === "room_generator" ? "Room Generator" : "style applied"}</small><b class="${u.ok ? "ok" : "err"}">${u.ok ? "Done" : "Failed"}</b><span class="rr-text">${esc(u.text || "")}</span></li>`).join("")}</ul>` : ""}</li>`).join("");
      };
      rrLoad = async () => {
        const r = await rpc("room_refs_list");
        R.rooms = (r.ok && r.data && r.data.rooms) || [];
        R.max = (r.data && r.data.max_per_room) || 12;
        q(".rr-empty").hidden = R.rooms.length > 0;
        q(".rr-body").hidden = !R.rooms.length;
        if (!R.rooms.length) return;
        if (!room()) R.room = R.rooms[0].id;
        draw();
      };
      const busy = (on) => { R.busy = on; draw(); };
      const add = async (kind) => {
        const rm = room(), word = kind === "photo" ? "room photo" : "mood board";
        let n = 0, last = null;
        busy(true);
        for (let k = 0; k < R.max; k++) { // one file a window: it opens again until Cancel or the room is full
          const r = last = await rpc("room_refs_add", { room_id: rm.id, kind });
          const d = r.data || {};
          if (d.references) { rm.references = d.references; rm.photos = d.references.filter((x) => x.kind === "photo").length; rm.moodboards = d.references.length - rm.photos; draw(); }
          if (!r.ok) break;
          n += (d.added || []).length;
          if (!d.picked || rm.references.length >= R.max) break;
        }
        msg.textContent = n ? `${plural(n, word)} added to ${rm.name}` : (last && last.text) || "";
        if (n) log(true, msg.textContent);
        R.busy = false;
        await rrLoad();
      };
      const generate = async (all) => {
        const todo = all ? R.rooms.filter((x) => (x.references || []).length) : [room()];
        R.results = todo.map((x) => ({ room_id: x.id, name: x.name, pending: true }));
        msg.textContent = "Generating: SketchUp is busy until every room is done.";
        busy(true);
        const r = await rpc("room_refs_generate", all ? { all: true } : { room_id: R.room });
        R.results = (r.data && r.data.results) || [];
        msg.textContent = r.text || "";
        say(r);
        busy(false);
      };
      select.addEventListener("change", () => { R.room = select.value; store.set("aai-rr-room", R.room); msg.textContent = ""; draw(); });
      rr.addEventListener("click", async (e) => {
        const kind = e.target.closest(".rr-kind"), x = e.target.closest(".rr-x"), gen = e.target.closest("[data-gen]");
        if (kind) return add(kind.dataset.kind);
        if (gen) return generate(gen.dataset.gen === "all");
        const drop = async (a) => { const r = await rpc("room_refs_remove", Object.assign({ room_id: R.room }, a)); msg.textContent = r.text || ""; say(r); await rrLoad(); };
        if (x) return drop({ path: x.dataset.path });
        if (e.target.closest("[data-clear]")) confirmBox("Remove all references", `Every photo and mood board of ${room().name} is taken off the room. The image files stay on this computer.`, "Remove all", () => drop({ all: true }));
      });
    }
    // ---- shared by Properties, Inspiration library and Floor plan
    Object.assign(I, {
      refresh: "M19 12a7 7 0 1 1-2.1-5M19 4.5v3.6h-3.6",
      wall_straight: "M4 12h16M4 9.5v5M20 9.5v5", room_rect: "M5 6h14v12H5z", wall_arc: "M4 17c4-9 12-9 16 0", external_area: "M4 5h10v14H4zM14 9h6v10h-6M17 9v10",
      wall_move: "M12 4v16M5 12h4M19 12h-4M7 10l-2 2 2 2M17 10l2 2-2 2", corner_cut: "M5 5h9l5 5v9H5z", door: "M5 20h3M8 20V6M8 6a14 14 0 0 1 11 14h-3",
      window: "M4 10h16v4H4zM4 12h16", opening: "M4 12h5M15 12h5M9 9.5v5M15 9.5v5", column: "M8 4h8v16H8z", beam: "M3 9h18v5H3zM7 14v5M17 14v5",
      staircase: "M4 19h4v-4h4v-4h4V7h4", flue: "M8 20V8h8v12M6 8h12M10 4h4v4", floor_opening: "M4 4h16v16H4zM9 9h6v6H9z",
      partition: "M5 4v16M19 4v16M5 12h14M9 8v8M12 8v8M15 8v8", bay_sill: "M4 9h4l2-3h4l2 3h4M4 13h16", niche: "M4 5h16M4 5v14M20 5v14M4 19h4v-9h8v9h4",
    });
    I.door_edit = I.door;
    I.window_edit = I.window;
    const hex = (c) => (/^#[0-9a-f]{6}$/i.test(c || "") ? c : "#5a6170"); // the only colour text that goes into a style
    const light = (c) => { const n = parseInt(hex(c).slice(1), 16); return (0.299 * (n >> 16) + 0.587 * ((n >> 8) & 255) + 0.114 * (n & 255)) / 255 > 0.58; };
    const ft = (mm) => { const inch = Math.round(Math.abs(+mm || 0) / 25.4); return `${+mm < 0 ? "-" : ""}${Math.floor(inch / 12)}' ${inch % 12}"`; };
    const r1 = (n) => Math.round((+n || 0) * 10) / 10;
    const floorName = (s) => (s === 0 || s === "0" || s === "G" ? "Ground floor" : typeof s === "number" || /^\d+$/.test(String(s)) ? "Floor " + s : s ? cap(s) : "House");
    const press = (list, on) => list.forEach((b) => b.setAttribute("aria-pressed", on(b) ? "true" : "false"));
    const items = (list, cls) => ((list || []).length ? `<ul class="${cls || ""}">${list.map((t) => `<li>${esc(typeof t === "string" ? t : t.text ? t.text + (t.why ? ": " + t.why : "") : JSON.stringify(t))}</li>`).join("")}</ul>` : "");
    // a slider with its number box: data-<attr> names the value, the unit sits in the box, feet and inches beside a length
    const slider = (attr, key, id, label, v, min, max, step, unit, off) => `<div class="ip-row"><label for="${id}">${label}</label>` +
      `<input type="range" data-${attr}="${key}" min="${min}" max="${max}" step="${step}" value="${r1(v)}" aria-label="${label}"${off ? " disabled" : ""}>` +
      `<span class="ip-num"><input type="number" id="${id}" data-${attr}="${key}" step="${step}" value="${r1(v)}"${off ? " disabled" : ""}><small>${unit}</small></span>` +
      `<output class="ip-ft">${unit === "mm" ? ft(v) : ""}</output></div>`;
    const pair = (input, v) => { // keep a slider and its number box on one value
      const row = input.closest(".ip-row");
      row.querySelectorAll("input").forEach((x) => { if (x !== input) x.value = v; });
      const o = row.querySelector(".ip-ft");
      if (o && row.querySelector("small").textContent === "mm") o.textContent = ft(v);
    };
    const put = (range, v) => { range.value = v; pair(range, v); }; // the same, for a row nobody is touching

    // ---- Properties: the one object selected in SketchUp. object_selected, object_set, object_material_replace,
    //      object_material_adjust, viewport_look. SketchUp tells the panel nothing when the selection changes: Refresh reads it.
    const ip = $("#inspector-root");
    let ipLoad = () => {}, closePicker = () => {};
    const look = { on: false, btns: [sb.querySelector('[data-sb="eye"]')] };
    const lookSync = (d) => { if (d && (d.mode === "studio" || d.mode === "plain")) look.on = d.mode === "studio"; press(look.btns, () => look.on); };
    const lookSet = async (mode) => { const r = await rpc("viewport_look", { mode }); if (r.ok) lookSync(r.data); return r; };
    studioToggle = async () => { const r = await lookSet(look.on ? "plain" : "studio"); say(r); return r; };
    lookSync();
    if (ip) {
      const X = { o: null, base: {}, scope: "object", open: {}, prop: true, uniform: false, t: null, pend: null, err: null };
      const SIZE = [["length_mm", "Length"], ["width_mm", "Width"], ["height_mm", "Height"]];
      // object_flip / rotate / align / duplicate / replace / visibility / delete: [key, label, action, args]
      const OBJ_ACTS = [["flip_x", "Flip left-right"], ["flip_y", "Flip front-back"], ["rot_l", "Turn 90\u00B0 left"], ["rot_r", "Turn 90\u00B0 right"], ["align_floor", "Sit on the floor"],
                        ["align_wall", "Back to the wall"], ["align_centre", "Centre in the room"], ["duplicate", "Duplicate"], ["replace", "Replace with\u2026"], ["hide", "Hide"], ["lock", "Lock"], ["delete", "Delete"]];
      const OBJ_CALL = { flip_x: ["object_flip", { axis: "x" }], flip_y: ["object_flip", { axis: "y" }], rot_l: ["object_rotate", { axis: "z", deg: 90 }], rot_r: ["object_rotate", { axis: "z", deg: -90 }],
                         align_floor: ["object_align", { to: "floor" }], align_wall: ["object_align", { to: "wall" }], align_centre: ["object_align", { to: "centre_room" }], duplicate: ["object_duplicate", {}],
                         hide: ["object_visibility", { hide: true }], lock: ["object_visibility", { lock: true }], delete: ["object_delete", { confirm: true }] };
      const ADJ = [["angle_deg", "Angle", 0, 360, "°"], ["offset_u_pct", "Lateral offset", -100, 100, "%"], ["offset_v_pct", "Longitudinal offset", -100, 100, "%"],
                   ["scale_u_pct", "Horizontal scale", 10, 400, "%"], ["scale_v_pct", "Vertical scale", 10, 400, "%"]];
      ip.className = "ip";
      ip.innerHTML = `<div class="ip-bar"><button type="button" class="ip-refresh">${ic("refresh")}Refresh</button>
          <button type="button" class="al-tog ip-studio" aria-pressed="false" title="Textures, soft shadows and ambient occlusion in the SketchUp view">${ic("eye")}Studio view</button>
          <p class="ip-msg hint" role="status"></p></div>
        <p class="al-none ip-empty">Select a piece in SketchUp: it opens here by itself (Refresh reads it again).</p>
        <div class="ip-body" hidden></div>`;
      const q = (s) => ip.querySelector(s);
      const box = q(".ip-body"), msg = q(".ip-msg");
      look.btns.push(q(".ip-studio"));
      lookSync();
      const top = (k) => { const b = X.base[X.o.entity] || {}; return Math.min(20000, Math.max(1000, Math.ceil(Math.max(+b[k] || 0, +X.o.size[k] || 0) * 2 / 500) * 500)); };
      const errOf = (w) => `<p class="ip-err" role="alert">${X.err && X.err.where === w ? esc(X.err.text) : ""}</p>`;
      const draw = () => {
        const o = X.o;
        q(".ip-empty").hidden = !!o;
        box.hidden = !o;
        if (!o) { box.innerHTML = ""; return; }
        if (!X.base[o.entity]) X.base[o.entity] = Object.assign({}, o.size);
        const s = o.size || {}, off = !o.editable, rot = r1(o.rotation_deg);
        const why = o.locked ? "Locked in SketchUp: unlock it there to change it." : o.structure ? "Part of the structure: its size and place come from the plan, not from here." : "";
        const mats = o.materials || [];
        box.innerHTML = `<div class="ip-col">
            <div class="ip-card glass ip-head"><span class="al-thumb">${picture(o.thumb_hd || o.thumb) ? `<img src="${esc(o.thumb_hd || o.thumb)}" alt="">` : `<i class="al-ico">${ic("cube")}</i>`}</span>
              <div><h3>${esc(o.name || o.definition || "Object")}</h3><p class="hint">${esc(cap(o.kind))}${o.definition && o.definition !== o.name ? " · " + esc(o.definition) : ""}</p>
              ${why ? `<p class="ip-why">${why}</p>` : ""}</div></div>
            <div class="ip-card glass"><h3>Size</h3>
              ${SIZE.map(([k, l]) => slider("k", k, "ip-" + k, l, s[k], 10, top(k), 1, "mm", off || !(+s[k] > 0))).join("")}
              <div class="ip-end"><label class="ip-line"><input type="checkbox" class="ip-uni"${X.uniform ? " checked" : ""}${off ? " disabled" : ""}>Scale together</label>
                <button type="button" class="link ip-reset"${off ? " disabled" : ""}>Reset size</button></div>${errOf("size")}</div>
            <div class="ip-card glass"><h3>Location</h3>
              ${slider("k", "floor_mm", "ip-floor_mm", "Distance to floor", o.floor_mm, 0, Math.max(3000, Math.ceil((+o.floor_mm || 0) / 500) * 500), 1, "mm", off)}
              ${slider("k", "rotation_deg", "ip-rotation_deg", "Angle", rot, 0, 360, 1, "°", off)}
              <div class="seg ip-rot" role="group" aria-label="Quick angle">${[0, 90, 180, 270].map((a) => `<button type="button" data-rot="${a}" aria-pressed="${rot === a ? "true" : "false"}"${off ? " disabled" : ""}>${a}°</button>`).join("")}</div>${errOf("loc")}</div>
            <div class="ip-card glass"><h3>Actions</h3><div class="ip-acts" role="group" aria-label="Object actions">${OBJ_ACTS.map(([k, label]) => `<button type="button" data-oa="${k}"${off ? " disabled" : ""}>${label}</button>`).join("")}</div>${errOf("act")}</div>
          </div>
          <div class="ip-col"><div class="ip-card glass"><h3>Materials <small>${mats.length}</small></h3>
            <div class="ip-scope"><span id="ip-scope-l">Replace</span><div class="seg" role="group" aria-labelledby="ip-scope-l"><button type="button" data-scope="object">This object</button><button type="button" data-scope="same_in_model">Everywhere in the model</button></div></div>
            ${mats.length ? "" : '<p class="hint">This object carries no material of its own.</p>'}
            <ul class="ip-mats">${mats.map((m, n) => `<li class="ip-mat" data-m="${n}"><div class="ip-mh">
                <span class="al-thumb">${picture(m.thumb_hd || m.thumb) ? `<img src="${esc(m.thumb_hd || m.thumb)}" alt="">` : `<i class="al-sw" style="--c:${hex(m.colour)}"></i>`}</span>
                <span class="ip-mn"><b>${esc(m.display_name || m.name)}</b><small>${m.faces ? plural(m.faces, "face") : "Back faces or painted parts only"}</small></span>
                <button type="button" class="ip-rep"${o.locked ? " disabled" : ""}>Replace</button></div>
              ${m.texture ? `<details class="ip-adj"${X.open[m.name] ? " open" : ""}><summary>Texture position</summary>
                  ${ADJ.map(([k, l, lo, hi, u]) => slider("a", k, `ip-m${n}-${k}`, l, (m.adjust || {})[k], lo, hi, 1, u, o.locked)).join("")}
                  <div class="ip-end"><label class="ip-line"><input type="checkbox" class="ip-prop"${X.prop ? " checked" : ""}>Proportional scaling</label>
                    <button type="button" class="link ip-restore"${o.locked ? " disabled" : ""}>Restore default</button></div></details>`
                : '<p class="hint ip-plain">Plain colour: there is no texture to turn, move or scale.</p>'}${errOf("m" + n)}</li>`).join("")}</ul></div></div>`;
        press([...box.querySelectorAll("[data-scope]")], (b) => b.dataset.scope === X.scope);
        box.querySelectorAll("img").forEach((im) => im.addEventListener("error", () => { im.outerHTML = `<i class="al-ico">${ic("image")}</i>`; }));
      };
      // one call at a time: the controls are shut while SketchUp works, then redrawn from the object it sends back
      const send = async (action, args, where) => {
        const at = document.activeElement && box.contains(document.activeElement) ? document.activeElement : null;
        const key = at && (at.id || (at.type === "range" && at.closest(".ip-row").querySelector("[id]").id));
        const wasRange = at && at.type === "range";
        box.querySelectorAll("input, button").forEach((x) => { x.disabled = true; });
        const r = await rpc(action, args);
        const d = r.data || {};
        if (d.selected === true) X.o = d; else if (d.selected === false) X.o = null;
        X.err = r.ok ? null : { where, text: r.text || "Not changed" };
        msg.textContent = r.ok ? r.text || "" : "";
        draw();
        const back = key && document.getElementById(key);
        if (back) (wasRange ? back.closest(".ip-row").querySelector('[type="range"]') : back).focus();
        return r;
      };
      const queue = (action, args, where) => { // live while a slider moves: the last value 250 ms after it rests
        X.pend = X.pend && X.pend.action === action && X.pend.where === where ? { action, where, args: Object.assign(X.pend.args, args) } : { action, where, args };
        clearTimeout(X.t);
        X.t = setTimeout(() => { const p = X.pend; X.pend = null; send(p.action, p.args, p.where); }, 250);
      };
      const changed = (e) => {
        const f = e.target, k = f.dataset.k, a = f.dataset.a;
        if (!k && !a) return;
        if (f.type === "number" && e.type === "input") return; // a typed number is sent when it is finished (Enter or leaving the box)
        const v = +f.value;
        if (f.value === "" || !isFinite(v)) return;
        pair(f, v);
        if (k) {
          const size = SIZE.some((x) => x[0] === k);
          if (size && X.uniform && +X.o.size[k] > 0) SIZE.forEach(([o2]) => { if (o2 !== k && +X.o.size[o2] > 0) put(q(`[type="range"][data-k="${o2}"]`), r1(X.o.size[o2] * v / X.o.size[k])); });
          return queue("object_set", size ? { [k]: v, uniform: X.uniform } : { [k]: v }, size ? "size" : "loc");
        }
        const li = f.closest(".ip-mat"), m = X.o.materials[+li.dataset.m], patch = { material: m.name, [a]: v };
        if (X.prop && /^scale_/.test(a)) { const other = a === "scale_u_pct" ? "scale_v_pct" : "scale_u_pct"; put(li.querySelector(`[type="range"][data-a="${other}"]`), v); patch[other] = v; }
        queue("object_material_adjust", patch, "m" + li.dataset.m);
      };
      ip.addEventListener("input", changed);
      ip.addEventListener("change", (e) => {
        if (e.target.classList.contains("ip-uni")) X.uniform = e.target.checked;
        else if (e.target.classList.contains("ip-prop")) { X.prop = e.target.checked; ip.querySelectorAll(".ip-prop").forEach((x) => { x.checked = X.prop; }); }
        else if (e.target.type === "number") changed(e);
      });
      ip.addEventListener("toggle", (e) => { const li = e.target.closest && e.target.closest(".ip-mat"); if (li && X.o) X.open[X.o.materials[+li.dataset.m].name] = e.target.open; }, true);
      ipLoad = async () => {
        msg.textContent = "Reading the selection…";
        const r = await rpc("object_selected");
        const d = r.data || {};
        X.o = d.selected === true ? d : null;
        X.err = null;
        msg.textContent = X.o ? "" : !r.ok ? r.text || "" : d.count > 1 ? `${d.count} things are selected: select one group or component.` : d.count === 1 ? "A loose face or edge is selected: select a group or component." : "";
        draw();
      };

      // an object action from the Actions card or the floating bar: one call, the answer is the object record again
      const objectAction = async (k) => {
        if (k === "replace") return replaceMenu();
        if (k === "delete" && !window.confirm("Delete the selected object from the model? Edit > Undo in SketchUp brings it back.")) return null;
        const [action, args] = OBJ_CALL[k];
        const r = await send(action, args, "act");
        say(r);
        return r;
      };
      // Replace with...: a short list of furniture from the Assets library; a click swaps the selected piece for it, fitted to its size
      const replaceMenu = () => {
        document.querySelectorAll(".ip-replace").forEach((n) => n.remove());
        const pop = el("div", "al-pop ip-replace", `<div class="al-search">${ic("search")}<input type="search" maxlength="80" placeholder="Search furniture" aria-label="Search furniture to replace with" autocomplete="off"></div><ul class="ip-rlist"></ul><button type="button" class="link ip-rclose">Close</button>`);
        const list = pop.querySelector("ul"), inp = pop.querySelector("input");
        const find = async () => {
          const r = await rpc("assets_list", { type: "furniture", search: inp.value, sort: "recent", limit: 14 });
          const items = (r.data && r.data.items) || [];
          list.innerHTML = items.map((i) => `<li><button type="button" data-id="${esc(i.id)}">${esc(i.name)}<small>${esc(cap(i.room || ""))} \u00B7 ${esc(cap(i.category || ""))}</small></button></li>`).join("") || '<li class="hint">No furniture fits.</li>';
        };
        let tm = 0;
        inp.addEventListener("input", () => { clearTimeout(tm); tm = setTimeout(find, 250); });
        pop.addEventListener("click", async (e) => {
          if (e.target.closest(".ip-rclose")) return pop.remove();
          const b = e.target.closest("button[data-id]");
          if (!b) return;
          pop.remove();
          say(await send("object_replace", { asset_id: b.dataset.id, fit: true }, "act"));
        });
        (document.querySelector(".objbar") || ip).appendChild(pop);
        find();
        inp.focus();
      };
      // SketchUp calls App.selected(data) when the selection changes (data: the object_selected payload, or null): Properties follows it
      const typing = () => { const a = document.activeElement; return !!a && /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName) && a.type !== "range" && !ip.contains(a); };
      const bar = el("div", "objbar glass", "");
      bar.setAttribute("role", "toolbar");
      bar.setAttribute("aria-label", "Selected object");
      bar.hidden = true;
      [["flip_x", "Flip", "Flip left-right"], ["rot_r", "Turn 90\u00B0", "Turn 90\u00B0 right"], ["duplicate", "Duplicate", "Duplicate"], ["replace", "Replace", "Replace with another piece"], ["hide", "Hide", "Hide"], ["fav", "Save", "Save this piece to my library"], ["delete", "Delete", "Delete"]].forEach(([k, label, tip]) => {
        const b = el("button", "", esc(label));
        b.type = "button";
        b.title = tip;
        b.addEventListener("click", async () => {
          if (k === "fav") { say(await rpc("assets_add_furniture", { from: "selection" })); return; }
          await objectAction(k);
        });
        bar.appendChild(b);
      });
      document.body.appendChild(bar);
      App.selected = (d) => {
        const piece = d && d.selected === true && !d.structure;
        bar.hidden = !piece;
        if (!d || d.selected !== true) { if (X.o) { X.o = null; draw(); } return; }
        X.o = d;
        X.err = null;
        msg.textContent = "";
        draw();
        // a furniture piece was picked in SketchUp: open Properties by itself, unless the owner is typing somewhere else
        if (piece && openTab() !== "inspector" && !typing()) go("inspector");
      };

      // the material library as a picker: types, colours, search; a click replaces the material
      let pk = null;
      let pkFrom = 0;
      closePicker = () => { if (!pk) return; pk.remove(); pk = null; const b = ip.querySelector(`.ip-mat[data-m="${pkFrom}"] .ip-rep`); if (b && b.offsetParent) b.focus(); };
      const openPicker = (m, n) => {
        closePicker();
        pkFrom = n;
        const K = { cat: "", colour: [], q: "", items: [], total: 0, tick: 0, cats: FIN.map((x) => x[0]) };
        const d = pk = el("div", "al-drawer ip-pick", `<div class="al-dhead"><b>General library</b><button type="button" class="al-x" aria-label="Close the material library" title="Close">${ic("x")}</button></div>
          <p class="hint">Replace <b>${esc(m.display_name || m.name)}</b> ${X.scope === "object" ? "on this object" : "everywhere in the model"} with:</p>
          <div class="al-search">${ic("search")}<input type="search" maxlength="80" placeholder="Search materials" aria-label="Search materials" autocomplete="off"></div>
          <div class="ip-chips ip-cats" role="group" aria-label="Material type"></div>
          <div class="ip-chips ip-colours" role="group" aria-label="Colour">${Object.keys(COL).map((k) => `<button type="button" class="al-col" data-col="${k}" style="--c:${COL[k]}" aria-pressed="false" aria-label="${cap(k)}" title="${cap(k)}"></button>`).join("")}</div>
          <p class="al-dmsg hint" role="status"></p>
          <ul class="al-grid" aria-label="Materials"></ul>
          <button type="button" class="ip-more" hidden>Show more</button>`);
        d.setAttribute("role", "dialog");
        d.setAttribute("aria-label", "Material library: replace " + (m.display_name || m.name));
        const grid = d.querySelector(".al-grid"), say2 = d.querySelector(".al-dmsg");
        const cats = () => { d.querySelector(".ip-cats").innerHTML = [""].concat(K.cats).map((c) => `<button type="button" class="fchip" data-cat="${esc(c)}" aria-pressed="${c === K.cat ? "true" : "false"}">${esc(c ? (FIN.find((x) => x[0] === c) || [c, cap(c)])[1] : "All")}</button>`).join(""); };
        const cards = () => {
          grid.innerHTML = K.items.map((i) => `<li class="al-card" data-id="${esc(i.id)}"><button type="button" class="al-open" title="${esc(i.name)}"><span class="al-thumb">${thumb(i)}</span><span class="al-name">${esc(i.name)}</span></button></li>`).join("") ||
            `<li class="al-none">${grid.hasAttribute("aria-busy") ? "Loading…" : "No material fits. Change the type, the colour or the search."}</li>`;
          d.querySelector(".ip-more").hidden = K.items.length >= K.total;
        };
        const thumbs = async (t) => { // pictures the library has not made yet, twelve at a time
          const ids = K.items.filter((i) => !picture(i.thumb)).map((i) => i.id);
          for (let k = 0; k < ids.length && t === K.tick && pk === d; k += 12) {
            const r = await rpc("assets_thumbs", { ids: ids.slice(k, k + 12), limit: 12 });
            if (!r.ok || t !== K.tick) return;
            ((r.data && r.data.built) || []).forEach((b) => { const i = K.items.find((x) => x.id === b.id), c = [...grid.children].find((x) => x.dataset.id === b.id); if (i && c && picture(b.thumb)) { i.thumb = b.thumb; c.querySelector(".al-thumb").innerHTML = thumb(i); } });
          }
        };
        const load = async (more) => {
          const t = ++K.tick;
          grid.setAttribute("aria-busy", "true");
          if (!more) { K.items = []; cards(); }
          const r = await rpc("assets_list", { type: "material", category: K.cat ? [K.cat] : [], colour: K.colour, search: K.q, limit: 60, offset: K.items.length });
          if (t !== K.tick || pk !== d) return;
          grid.removeAttribute("aria-busy");
          const data = r.data || {};
          K.items = K.items.concat(data.items || []);
          K.total = data.total || 0;
          if (data.vocabulary && (data.vocabulary.material || []).length) { K.cats = data.vocabulary.material; cats(); }
          say2.textContent = r.ok ? data.engine_error || "" : r.text || "";
          cards();
          thumbs(t);
        };
        let typing;
        d.querySelector("input").addEventListener("input", (e) => { clearTimeout(typing); const v = e.target.value.trim(); typing = setTimeout(() => { if (v !== K.q) { K.q = v; load(); } }, 250); });
        d.addEventListener("keydown", (e) => { if (e.key === "Escape") closePicker(); });
        d.addEventListener("click", async (e) => {
          const cat = e.target.closest("[data-cat]"), col = e.target.closest("[data-col]"), card = e.target.closest(".al-card");
          if (e.target.closest(".al-x")) return closePicker();
          if (e.target.closest(".ip-more")) return load(true);
          if (cat) { K.cat = cat.dataset.cat; cats(); return load(); }
          if (col) { const c = col.dataset.col; K.colour = K.colour.includes(c) ? K.colour.filter((x) => x !== c) : K.colour.concat(c); press([...d.querySelectorAll("[data-col]")], (b) => K.colour.includes(b.dataset.col)); return load(); }
          if (!card || grid.hasAttribute("aria-busy")) return;
          grid.setAttribute("aria-busy", "true");
          say2.textContent = "Replacing…";
          const r = await rpc("object_material_replace", { from: m.name, to: card.dataset.id, scope: X.scope });
          grid.removeAttribute("aria-busy");
          say(r);
          if (!r.ok) { say2.textContent = r.text || "Not replaced"; return; }
          if (r.data && r.data.selected) X.o = r.data;
          X.err = null;
          msg.textContent = r.text || "";
          draw();
          closePicker();
        });
        body.appendChild(d);
        cats();
        load();
        d.querySelector("input").focus();
      };
      ip.addEventListener("click", async (e) => {
        const t = e.target, li = t.closest(".ip-mat"), sc = t.closest("[data-scope]"), rot = t.closest("[data-rot]");
        if (t.closest(".ip-refresh")) return ipLoad();
        if (t.closest(".ip-studio")) {
          const r = await studioToggle(), d = r.data || {};
          msg.textContent = (r.text || "") + ((d.unsupported || []).length ? ` Not in this SketchUp: ${d.unsupported.join(", ")}.` : "") + (r.ok && look.on && d.ambient_occlusion === false ? " This SketchUp has no ambient occlusion." : "");
          return;
        }
        if (!X.o) return;
        if (sc) { X.scope = sc.dataset.scope; return press([...box.querySelectorAll("[data-scope]")], (b) => b.dataset.scope === X.scope); }
        if (rot) return send("object_set", { rotation_deg: +rot.dataset.rot }, "loc");
        const oa = t.closest("[data-oa]");
        if (oa) return objectAction(oa.dataset.oa);
        if (t.closest(".ip-reset")) { const a = { uniform: false }, b = X.base[X.o.entity] || {}; SIZE.forEach(([k]) => { if (+b[k] > 0) a[k] = +b[k]; }); return send("object_set", a, "size"); }
        if (!li) return;
        const m = X.o.materials[+li.dataset.m];
        if (t.closest(".ip-rep")) return openPicker(m, +li.dataset.m);
        if (t.closest(".ip-restore")) return send("object_material_adjust", { material: m.name, reset: true }, "m" + li.dataset.m);
      });
      draw();
    }

    // ---- Inspiration library: room presets, the built-in ones and the owner's. presets_list / add / import_folder / remove / apply
    const pl = $("#presets-root");
    let plLoad = () => {}, closePreset = () => {};
    if (pl) {
      const P = { source: "builtin", type: "", q: "", presets: [], types: [], rooms: [], house: false, total: 0, kinds: ["photo", "moodboard"], tick: 0 };
      pl.className = "pl";
      pl.innerHTML = `<div class="al-bar"><div class="seg pl-src" role="group" aria-label="Which presets"><button type="button" data-src="builtin">Library</button><button type="button" data-src="mine">Mine</button></div>
          <div class="al-search">${ic("search")}<input type="search" maxlength="80" placeholder="Search presets" aria-label="Search presets" autocomplete="off"></div>
          <button type="button" class="pl-folder">${ic("folder")}Import a folder</button><button type="button" class="primary pl-add">${ic("plus")}Add my preset</button></div>
        <div class="ip-chips pl-types" role="group" aria-label="Room type"></div>
        <p class="al-note hint" role="status"></p>
        <ul class="pl-grid" aria-label="Presets"></ul>`;
      const q = (s) => pl.querySelector(s);
      const grid = q(".pl-grid"), note = q(".al-note");
      const typeLabel = (id) => (P.types.find((t) => t.id === id) || { label: cap(id) }).label;
      const kindTag = (p) => (p.source === "mine" ? `<span class="rr-tag${p.kind === "moodboard" ? " mood" : ""}">${ic(p.kind === "moodboard" ? "board" : "camera")}${p.kind === "moodboard" ? "Mood board" : "Photo"}</span>` : "");
      // a picture when the preset has one; else a card composed from its own palette: the wall colour with the style set in type, the other finishes as bands
      const art = (p) => {
        const pv = p.preview && (picture(p.preview) ? p.preview : fileUrl(String(p.preview)));
        if (pv) return `<img class="pimg" src="${esc(pv)}" alt="" loading="lazy" draggable="false">${(p.palette || []).length ? `<span class="pl-strip" aria-hidden="true">${p.palette.slice(0, 6).map((c) => `<i style="--c:${hex(c)}"></i>`).join("")}</span>` : ""}`;
        if (picture(p.image)) return `<img src="${esc(p.image)}" alt="" loading="lazy" draggable="false">`;
        const pal = (p.palette || []).map(hex);
        if (!pal.length) return `<i class="al-ico">${ic(p.kind === "moodboard" ? "board" : "image")}</i>`;
        return `<span class="pl-pal${light(pal[0]) ? " lt" : ""}" style="--c:${pal[0]}"><span class="pl-style">${esc(cap(p.style))}</span><span class="pl-bands">${pal.slice(1).map((c) => `<i style="--c:${c}"></i>`).join("")}</span></span>`;
      };
      const draw = () => {
        press([...pl.querySelectorAll("[data-src]")], (b) => b.dataset.src === P.source);
        const all = P.types.reduce((n, t) => n + (+t.count || 0), 0);
        q(".pl-types").innerHTML = [{ id: "", label: "All", count: all }].concat(P.types).map((t) => `<button type="button" class="fchip" data-type="${esc(t.id)}" aria-pressed="${t.id === P.type ? "true" : "false"}">${esc(t.label)}<small>${+t.count || 0}</small></button>`).join("");
        grid.innerHTML = P.presets.map((p) => `<li class="pl-card" data-id="${esc(p.id)}"><button type="button" class="pl-open" title="${esc(p.name)}"><span class="pl-art">${art(p)}</span>${kindTag(p)}
            <span class="pl-cap"><b>${esc(p.name)}</b><small>${esc(typeLabel(p.room_type))}${p.source === "mine" && p.exists === false ? " · file missing" : ""}</small></span></button></li>`).join("") ||
          `<li class="al-none">${grid.hasAttribute("aria-busy") ? "Loading…" : P.source === "mine" ? "No preset of your own here yet. Add a room photo or a mood board with Add my preset." : "No preset fits. Change the room type or the search."}</li>`;
        grid.querySelectorAll("img").forEach((im) => im.addEventListener("error", () => { im.outerHTML = `<i class="al-ico">${ic("image")}</i>`; }));
      };
      plLoad = async () => {
        const t = ++P.tick;
        grid.setAttribute("aria-busy", "true");
        const a = { source: P.source };
        if (P.type) a.room_type = P.type;
        if (P.q) a.q = P.q;
        const r = await rpc("presets_list", a);
        if (t !== P.tick) return;
        grid.removeAttribute("aria-busy");
        const d = r.data || {};
        P.presets = d.presets || [];
        P.total = d.total || P.presets.length;
        if (d.room_types) P.types = d.room_types;
        P.rooms = d.rooms || [];
        P.house = !!d.house;
        if ((d.kinds || []).length) P.kinds = d.kinds;
        note.textContent = !r.ok ? r.text || "" : P.total > P.presets.length ? `Showing ${P.presets.length} of ${P.total}: narrow the search to see the rest.` : "";
        draw();
      };
      const val = (v) => (v == null ? "none" : Array.isArray(v) ? v.map(val).join(", ") : typeof v === "object" ? Object.keys(v).map((k) => cap(k) + " " + val(v[k])).join(", ") : cap(v));
      const roomRows = (rows) => rows.map((x) => `<li><b>${esc(x.name || x.room_id)}</b>${x.via ? `<small>${x.via === "room_generator" ? "Room Generator" : "style applied"}</small>` : ""}<ul>` +
        Object.keys(x.changes || {}).map((k) => `<li><span>${esc(cap(k))}</span>${esc(val(x.changes[k].before))} → ${esc(val(x.changes[k].after))}</li>`).join("") +
        (Array.isArray(x.applied) ? x.applied.map((s) => `<li>${esc(s)}</li>`).join("") : "") + "</ul></li>").join("");
      const result = (r, preview) => {
        const d = r.data || {}, planned = d.planned || [], done = (d.applied || []).filter((x) => x && typeof x === "object");
        return `<p class="pl-text ${r.ok ? "ok" : "err"}">${esc(r.text || (r.ok ? "Done" : "Not applied"))}</p>` +
          (d.needs_force ? '<button type="button" class="pl-force">Apply anyway</button>' : "") +
          (preview && r.ok ? `<h4>Planned changes</h4>${planned.length ? `<ul class="pl-rows">${roomRows(planned)}</ul>` : '<p class="hint">Nothing to change: the room already looks like this preset.</p>'}` : "") +
          (!preview && done.length ? `<h4>Applied</h4><ul class="pl-rows">${roomRows(done)}</ul>` : "") +
          ((d.results || []).some((x) => !x.ok) ? `<h4>Rooms that failed</h4>${items(d.results.filter((x) => !x.ok).map((x) => `${x.name || x.room_id}: ${x.text || "failed"}`), "pl-warn")}` : "") +
          ((d.not_applied || []).length ? `<h4>Not applied</h4>${items(d.not_applied, "pl-warn")}` : "") +
          ((d.notes || []).length ? `<h4>Notes</h4>${items(d.notes)}` : "") +
          (d.qa && d.qa.text ? `<p class="hint${d.qa.ok === false ? " pl-bad" : ""}">${esc(d.qa.text)}</p>` : "");
      };
      let drawer = null, drawerFrom = null;
      closePreset = () => { if (!drawer) return; drawer.remove(); drawer = null; if (drawerFrom && drawerFrom.isConnected) drawerFrom.focus(); };
      const openPreset = (p, from) => {
        closePreset();
        drawerFrom = from;
        const fits = (rm) => (rm.preset_types || [rm.type]).includes(p.room_type);
        const groups = new Map();
        P.rooms.slice().sort((a, b) => fits(b) - fits(a)).forEach((x) => { const k = floorName(x.storey); groups.set(k, (groups.get(k) || []).concat(x)); });
        const how = p.kind === "photo" ? ["The room is rebuilt to match this photo by the Room Generator: minutes for each room, on this computer."]
          : p.kind === "moodboard" ? ["Its colours, materials and style are applied to the room: about a minute for each room, on this computer."]
          : String(p.description || "").split(";").map((s) => s.trim()).filter(Boolean).map(cap);
        const d = drawer = el("div", "al-drawer pl-drawer", `<div class="al-dhead"><b>${p.source === "mine" ? "My preset" : "Preset"}</b><button type="button" class="al-x" aria-label="Close the preset" title="Close">${ic("x")}</button></div>
          <div class="pl-art pl-big">${art(p)}</div>
          <h3>${esc(p.name)}</h3>
          <p class="hint">${esc(typeLabel(p.room_type))}${p.style ? " · " + esc(cap(p.style)) : ""}${p.added ? " · added " + esc(p.added) : ""}</p>
          ${p.prompt ? `<p class="pl-prompt">${esc(p.prompt)}</p>` : ""}
          <h4>What it will change</h4>${items(how)}
          ${p.kind === "text" ? '<p class="hint">Finishes, ceiling, panelling, lighting and furniture style. The furniture and the structure stay as built.</p>' : ""}
          ${P.house && P.rooms.length ? `<label>My room<select class="pl-room">${[...groups].map(([g, list]) => `<optgroup label="${esc(g)}">${list.map((x) => `<option value="${esc(x.id)}">${esc(x.name)}${x.area_m2 ? " · " + (+x.area_m2).toFixed(1) + " m²" : ""}${fits(x) ? "" : " (another room type)"}</option>`).join("")}</optgroup>`).join("")}</select></label>`
            : '<p class="ip-why">Build a house first: a preset is applied to one of its rooms.</p>'}
          <div class="al-dacts"><button type="button" data-run="preview">Preview</button><button type="button" class="primary" data-run="one">Apply to this room</button>
            <button type="button" data-run="all">Apply to all rooms of this type</button>
            ${p.source === "mine" ? `<button type="button" class="link danger pl-rm">${ic("trash")}Remove</button>` : ""}</div>
          <div class="pl-result" role="status"></div>`);
        d.setAttribute("role", "dialog");
        d.setAttribute("aria-label", "Preset: " + p.name);
        const out = d.querySelector(".pl-result"), sel = d.querySelector(".pl-room"), runs = [...d.querySelectorAll("[data-run]")];
        const first = sel && P.rooms.find(fits);
        if (first) sel.value = first.id;
        runs.forEach((b) => { b.disabled = !sel; });
        let last = null;
        const run = async (args, preview) => {
          last = args;
          runs.forEach((b) => { b.disabled = true; });
          out.innerHTML = `<p class="pl-text"><i class="spinner"></i> ${preview ? "Reading what would change…" : p.kind === "text" ? "Applying…" : "Applying: SketchUp is busy until every room is done."}</p>`;
          const r = await rpc("presets_apply", Object.assign({ id: p.id, apply: !preview }, args));
          if (!preview) say(r);
          if (drawer !== d) return;
          runs.forEach((b) => { b.disabled = false; });
          out.innerHTML = result(r, preview);
          out.scrollIntoView({ block: "nearest" });
        };
        d.addEventListener("keydown", (e) => { if (e.key === "Escape") closePreset(); });
        d.addEventListener("click", (e) => {
          const b = e.target.closest("[data-run]");
          if (e.target.closest(".al-x")) return closePreset();
          if (b) return run(b.dataset.run === "all" ? { all_of_type: true } : { room_id: sel.value }, b.dataset.run === "preview");
          if (e.target.closest(".pl-force") && last) return run(Object.assign({}, last, { force: true }), false);
          if (e.target.closest(".pl-rm")) confirmBox("Remove this preset", p.in_place ? `${p.name} is taken off the list. Your image file is not touched.` : `${p.name} and its copy in the library folder are deleted. This cannot be undone.`, "Remove", async () => {
            const r = await rpc("presets_remove", { id: p.id });
            say(r);
            note.textContent = r.text || "";
            if (r.ok) closePreset();
            await plLoad();
          });
        });
        d.querySelectorAll("img").forEach((im) => im.addEventListener("error", () => { im.outerHTML = `<i class="al-ico">${ic("image")}</i>`; }));
        body.appendChild(d);
        d.querySelector(".al-x").focus();
      };
      const typeOpts = (blank) => (blank ? `<option value="">${blank}</option>` : "") + P.types.map((t) => `<option value="${esc(t.id)}"${t.id === P.type ? " selected" : ""}>${esc(t.label)}</option>`).join("");
      const kindOpts = (blank) => (blank ? `<option value="">${blank}</option>` : "") + P.kinds.map((k) => `<option value="${esc(k)}">${k === "moodboard" ? "Mood board / concept board" : "Room photo"}</option>`).join("");
      const mine = async (text, type) => { P.source = "mine"; P.type = type || ""; await plLoad(); note.textContent = text || ""; }; // the new presets must show: the room-type filter is set to theirs, or All
      const addMine = () => modal("Add my preset", `<label>Room type<select name="room_type" required>${typeOpts()}</select></label>
          <label>Kind<select name="kind">${kindOpts()}</select></label>
          <label>Name (optional)<input name="name" maxlength="60" autocomplete="off"></label>
          <label>Style note (optional)<input name="style" maxlength="80" placeholder="warm, walnut" autocomplete="off"></label>
          <p class="hint">The file window opens for one image at a time and opens again for the next: press Cancel there when you have added them all.</p>`, "Choose images", async (ov, close) => {
        const f = ov.querySelector("form").elements, name = f.name.value.trim();
        let n = 0, last = null;
        for (let k = 0; k < 40; k++) { // one file a window, as in Room references
          const r = last = await rpc("presets_add", { room_type: f.room_type.value, kind: f.kind.value, name: name && k ? `${name} ${k + 1}` : name, style: f.style.value.trim() });
          const d = r.data || {};
          if (!r.ok) break;
          n += (d.added || []).length;
          if (!d.picked) break;
        }
        if (!n) return (last && last.text) || "No image added";
        log(true, `${plural(n, "preset")} added to the inspiration library`);
        close();
        mine(`${plural(n, "preset")} added.`, f.room_type.value);
        return "";
      });
      const importFolder = () => modal("Import a folder", `<label>Folder (full path)<input name="path" required maxlength="400" placeholder="A:/SKETCHUP/References/Bedrooms" autocomplete="off"></label>
          <label>Room type<select name="room_type">${typeOpts("From the folder and file names")}</select></label>
          <label>Kind<select name="kind">${kindOpts("From the file names")}</select></label>
          <label>Style note (optional)<input name="style" maxlength="80" autocomplete="off"></label>
          <p class="hint">The folder is read with its sub-folders. Nothing is copied and nothing is written into it. SketchUp gives the panel no folder window, so the path is typed.</p>
          <div class="al-dry" hidden></div>`, "Import", async (ov) => {
        const f = ov.querySelector("form").elements, a = { path: f.path.value.trim(), style: f.style.value.trim() };
        if (f.room_type.value) a.room_type = f.room_type.value;
        if (f.kind.value) a.kind = f.kind.value;
        const r = await rpc("presets_import_folder", a);
        const d = r.data || {}, dry = ov.querySelector(".al-dry"), no = d.refused || [];
        say(r);
        dry.hidden = !no.length;
        dry.innerHTML = no.length ? `<ul>${no.map((x) => `<li><span>${esc(String(x.path || "").split(/[\\/]/).pop())}</span><small>${esc(x.reason || "")}</small></li>`).join("")}</ul>` +
          ((d.refused_count || 0) > no.length ? `<p>and ${d.refused_count - no.length} more not added</p>` : "") : "";
        if ((d.added || []).length) mine("");
        return (r.text || "") + (d.truncated ? " The folder holds more than 200 images: import a sub-folder for the rest." : "");
      });
      let typing;
      q(".al-search input").addEventListener("input", (e) => { clearTimeout(typing); const v = e.target.value.trim(); typing = setTimeout(() => { if (v !== P.q) { P.q = v; plLoad(); } }, 250); });
      pl.addEventListener("click", (e) => {
        const src = e.target.closest("[data-src]"), ty = e.target.closest("[data-type]"), card = e.target.closest(".pl-card");
        if (src) { P.source = src.dataset.src; return plLoad(); }
        if (ty) { P.type = ty.dataset.type; return plLoad(); }
        if (e.target.closest(".pl-add")) return addMine();
        if (e.target.closest(".pl-folder")) return importFolder();
        if (card) { const p = P.presets.find((x) => x.id === card.dataset.id); if (p) openPreset(p, card.querySelector(".pl-open")); }
      });
      draw();
    }

    // ---- Floor plan: plan tools (plan_tools, plan_tool_apply) and the Floor card (floor_info, floor_set, floor_add, floor_opacity).
    //      A plan change is never drawn here: the engine writes the next plan version and the house is rebuilt from it.
    const fp = $("#floorplan-root");
    let fpLoad = () => {}, closeFly = () => {};
    if (fp) {
      const G = { info: null, tools: null, st: 0, sort: "", tool: null, variant: null, vals: {}, res: null, fres: null, soon: {}, t: null };
      const LABEL = { room_id: "Room", to_room_id: "Room on the other side", wall: "Wall", corner: "Corner", offset_mm: "Offset", width_mm: "Width", depth_mm: "Depth", size_mm: "Size", door: "Door in it", floor: "Floor", sill_mm: "Sill height", height_mm: "Height", grid_mm: "Grid spacing", use: "Room use" };
      fp.className = "fp";
      fp.innerHTML = `<div class="al-none fp-empty" hidden><p>No house yet. Draft a plan from a brief in Design: its floors, rooms and plan tools are then listed here.</p><button type="button" class="fp-design">Open Design</button></div>
        <div class="fp-tools glass" role="navigation" aria-label="Plan tools"></div>
        <div class="fp-mid"><div class="fp-form glass"></div></div>
        <div class="fp-floor glass"></div>
        <div class="fp-rooms glass"></div>`;
      const q = (s) => fp.querySelector(s);
      const storeys = () => (G.info && G.info.storeys) || [];
      const st = () => storeys()[G.st] || storeys()[0];
      const rooms = () => storeys().reduce((l, s) => l.concat((s.rooms || []).map((r) => Object.assign({ floor: s.name }, r))), []);
      const area = (m2, ft2) => (m2 == null ? "Not known" : `${(+m2).toFixed(1)} m² <small>${ft2 == null ? "" : (+ft2).toFixed(0) + " ft²"}</small>`);
      const soon = () => "";
      // a variant that changes a size or a place needs that number (the engine refuses without it): asked as required, not optional
      const VNEEDS = { widen: ["width_mm"], resize: ["width_mm"], move: ["offset_mm"] };
      const reqd = (t) => (t.needs || []).concat((VNEEDS[G.variant] || []).filter((k) => (t.optional || []).includes(k)));
      const tools = () => {
        const T = G.tools || {}, list = T.tools || [];
        q(".fp-tools").innerHTML = (T.editable === false && T.why_not_editable ? `<p class="ip-why">${esc(T.why_not_editable)}</p>` : "") +
          (T.groups || [...new Set(list.map((t) => t.group))]).map((g) => `<h4>${esc(g)}</h4><div class="fp-tiles">${list.filter((t) => t.group === g).map((t) => {
            const off = !t.available || T.editable === false, why = !t.available ? t.why_not || "Not built yet" : T.editable === false ? T.why_not_editable || "This house has no editable plan" : "";
            return `<button type="button" class="fp-tile" data-tool="${esc(t.id)}"${off ? ` aria-disabled="true" title="${esc(why)}"` : ""}${(t.variants || []).length ? ' aria-haspopup="menu"' : ""}${G.tool && G.tool.id === t.id ? ' aria-current="true"' : ""}>${ic(I[t.id] ? t.id : "layout")}<span>${esc(t.label)}</span>${t.available ? "" : soon()}</button>`;
          }).join("")}</div>`).join("");
      };
      const numField = (k, req, v) => `<label><span>${LABEL[k] || esc(cap(k))}${req ? "" : " <small>optional</small>"}</span><span class="ip-row fp-n"><span class="ip-num"><input type="number" name="${esc(k)}" step="10" value="${v == null ? "" : esc(v)}" placeholder="${req ? "" : "engine's choice"}"><small>mm</small></span><output class="ip-ft">${v == null || v === "" ? "" : ft(v)}</output></span></label>`;
      const field = (k, req) => {
        const v = G.vals[k], opt = req ? "" : " <small>optional</small>", lab = LABEL[k] || esc(cap(k));
        if (k === "room_id" || k === "to_room_id") return `<label><span>${lab}${opt}</span><select name="${k}">${req ? "" : '<option value="">Not named</option>'}${storeys().map((s) => `<optgroup label="${esc(s.name)}">${(s.rooms || []).map((r) => `<option value="${esc(r.id)}"${r.id === v ? " selected" : ""}>${esc(r.name)}</option>`).join("")}</optgroup>`).join("")}</select></label>`;
        if (k === "wall") return `<div class="fp-f"><span id="fp-wall-l">${lab}${opt}</span><div class="fp-wall" role="group" aria-labelledby="fp-wall-l">${[["n", "North"], ["w", "West"], ["e", "East"], ["s", "South"]].map(([w, n]) => `<button type="button" data-wall="${w}" aria-pressed="${v === w ? "true" : "false"}" aria-label="${n} wall" title="${n} wall">${w.toUpperCase()}</button>`).join("")}<i></i></div></div>`;
        if (k === "corner") return `<div class="fp-f"><span id="fp-corner-l">${lab}${opt}</span><div class="seg" role="group" aria-labelledby="fp-corner-l">${["nw", "ne", "sw", "se"].map((c) => `<button type="button" data-corner="${c}" aria-pressed="${v === c ? "true" : "false"}">${c.toUpperCase()}</button>`).join("")}</div></div>`;
        if (k === "use") return `<label><span>${lab}${opt}</span><select name="use">${req ? "" : '<option value="">Engine\'s choice</option>'}${["living", "bedroom", "kitchen", "dining", "bathroom", "study", "pooja", "store", "utility", "hall", "garage", "balcony"].map((o) => `<option value="${o}"${o === v ? " selected" : ""}>${cap(o)}</option>`).join("")}</select></label>`;
        if (k === "door") return `<label><span>${lab}${opt}</span><select name="door">${["", "hinged", "sliding", "open"].map((o) => `<option value="${o}"${o === (v || "") ? " selected" : ""}>${o ? cap(o) : "Engine's choice"}</option>`).join("")}</select></label>`;
        if (k === "floor") return `<label><span>${lab}${opt}</span><select name="floor">${storeys().map((s) => `<option value="${+s.index}"${+s.index === +v ? " selected" : ""}>${esc(s.name)}</option>`).join("")}</select></label>`;
        return /_mm$/.test(k) ? numField(k, req, v) : `<label><span>${lab}${opt}</span><input name="${esc(k)}" maxlength="60" value="${esc(v == null ? "" : v)}"></label>`;
      };
      const resHtml = (r) => {
        if (!r) return "";
        const d = r.data || {};
        const ask = !r.ok && (d.needs || []).includes("confirm") && r._again;
        // the change in plain words: the rebuild's part counts, cove notes and QA list stay in the log (the checks are listed below)
        const plain = (t) => String(t || "").split(/\.\s+(?:Plan tool|Heights)\b/)[0].replace(/: \d+ parts; [\s\S]*$/, "").trim();
        return `<div class="fp-res" role="status"><p class="pl-text ${r.ok ? "ok" : "err"}">${esc(plain(r.text) || (r.ok ? "Done" : "Not changed"))}</p>${ask ? `<div class="row wrap"><button type="button" class="primary fp-confirm" data-k="${r === G.fres ? "fres" : "res"}">Confirm</button><span class="hint">Nothing changes until you confirm.</span></div>` : ""}${items(d.applied)}${items([...(d.refused || []).map((x) => (x && typeof x === "object" ? x.why || x.text : x)), ...(d.questions || [])].filter((w) => w && !String(r.text || "").includes(w)), "pl-warn")}` + /* a refusal's reason only, once: the text above already says it; the engine's op record is not for the owner */
          ((d.needs || []).filter((k) => k !== "confirm").length ? `<p class="hint">Still needed: ${esc(d.needs.filter((k) => k !== "confirm").map((k) => LABEL[k] || cap(k)).join(", "))}</p>` : "") + (d.missing ? `<p class="hint">${esc(d.missing)}</p>` : "") +
          (d.checks ? `<p class="hint">Checks: ${+d.checks_passed || 0} of ${+d.checks} pass${d.version ? ` · plan version ${esc(d.version)}` : ""}</p>${items(d.failing, "pl-warn")}` : "") + "</div>";
      };
      const form = () => {
        const t = G.tool, v = t && (t.variants || []).find((x) => x.id === G.variant);
        q(".fp-form").innerHTML = t ? `<form><h3>${ic(I[t.id] ? t.id : "layout")}${esc(t.label)}${v ? ` <small>${esc(v.label)}</small>` : ""}</h3>${resHtml(G.res)}
            ${reqd(t).filter((k) => k !== "confirm").map((k) => field(k, true)).join("")}${(t.optional || []).filter((k) => k !== "confirm" && !reqd(t).includes(k)).map((k) => field(k, false)).join("")}
            <p class="hint">The engine writes the next plan version and the whole house is rebuilt from it in one undo step.</p>
            <p class="ip-err" role="alert"></p>
            <div class="al-end"><button type="button" class="fp-cancel">Close</button><button type="submit" class="primary">Apply</button></div></form>`
          : `<h3>Plan tools</h3><p class="hint">Pick a tool on the left. A tool that cannot run here says why when you point at it.</p>${resHtml(G.res)}`;
      };
      const floor = () => {
        const s = st(), F = G.info, L = F.limits || {}, T = F.totals || {}, all = F.heights_scope === "house" && storeys().length > 1 ? " <small>every floor</small>" : "";
        const lim = (a) => (Array.isArray(a) ? ` min="${+a[0]}" max="${+a[1]}"` : "");
        const box = (k, label, v, attrs, off, ph) => `<label><span>${label}</span><span class="ip-row fp-n"><span class="ip-num"><input type="number" name="${k}" step="10" value="${v == null ? "" : +v}" placeholder="${ph || ""}"${attrs}${off ? " disabled" : ""}><small>mm</small></span><output class="ip-ft">${v == null ? "" : ft(v)}</output></span></label>`;
        const add = (w, label) => `<button type="button" data-add="${w}"${G.soon[w] ? ` aria-disabled="true" title="${esc(G.soon[w])}"` : ""}>${ic("plus")}${label}${G.soon[w] ? soon() : ""}</button>`;
        q(".fp-floor").innerHTML = `<h3>${ic("layers")}Floor</h3>
          <form><label>Storey<select name="storey">${storeys().map((x, n) => `<option value="${n}"${n === G.st ? " selected" : ""}>${esc(x.name)}</option>`).join("")}</select></label>
            ${box("room_height_mm", "Room height" + all, s.room_height_mm, lim(L.room_height_mm), !F.editable)}
            ${box("slab_mm", "Slab thickness" + all, s.slab_mm, lim(L.slab_mm), !F.editable)}
            ${box("ceiling_mm", "Ceiling height <small>this floor</small>", s.ceiling_mm, L.ceiling_min_mm ? ` min="${+L.ceiling_min_mm}"` : "", false, "flat soffit")}
            ${F.editable ? "" : '<p class="hint">This house was built from a drawing: its room height and slab cannot be changed here. A false ceiling can.</p>'}
            <div class="al-end"><button type="submit" class="primary">Apply</button></div></form>
          ${resHtml(G.fres)}
          <dl class="al-meta fp-tot"><dt>Interior area</dt><dd>${area(T.interior_area_m2, T.interior_area_ft2)}</dd><dt>Built-up area</dt><dd>${area(T.built_up_m2, T.built_up_ft2)}</dd>
            <dt>Building height</dt><dd>${T.building_height_mm == null ? "Not known" : `${+T.building_height_mm} mm <small>${ft(T.building_height_mm)}</small>`}</dd>
            <dt>Floors, rooms</dt><dd>${+T.storeys || storeys().length}, ${+T.rooms || rooms().length}</dd></dl>
          <div class="fp-add">${add("above", "New upper floor")}${add("below", "New lower floor")}</div>
          <h4>Opacity</h4>
          ${[["walls_pct", "Wall"], ["floors_pct", "Floor"]].map(([k, l]) => `<div class="ip-row fp-op"><label for="fp-${k}">${l}</label><input type="range" id="fp-${k}" data-op="${k}" min="0" max="100" step="5" value="${+((F.opacity || {})[k] == null ? 100 : F.opacity[k])}"><output>${+((F.opacity || {})[k] == null ? 100 : F.opacity[k])}%</output></div>`).join("")}
          <div class="al-end"><button type="button" class="link fp-opreset">Reset opacity</button></div><p class="hint fp-opmsg" role="status"></p>`;
      };
      const table = () => {
        const s = st(), list = (s.rooms || []).slice();
        if (G.sort) list.sort((a, b) => (G.sort === "asc" ? 1 : -1) * ((+a.area_m2 || 0) - (+b.area_m2 || 0)));
        q(".fp-rooms").innerHTML = `<h3>Rooms <small>${esc(s.name)} · ${list.length}</small></h3><div class="fp-scroll"><table><thead><tr><th scope="col">Name</th><th scope="col">Type</th>
          <th scope="col" aria-sort="${G.sort === "asc" ? "ascending" : G.sort === "desc" ? "descending" : "none"}"><button type="button" class="link fp-sort" title="Sort by area">Area ${G.sort === "asc" ? "↑" : G.sort === "desc" ? "↓" : "↕"}</button></th><th scope="col">Size</th></tr></thead>
          <tbody>${list.map((r) => `<tr><td>${esc(r.name)}</td><td>${esc(cap(r.type))}</td><td class="num">${area(r.area_m2, r.area_ft2)}</td><td class="num">${r.width_mm ? `${(r.width_mm / 1000).toFixed(2)} × ${(r.depth_mm / 1000).toFixed(2)} m` : ""}</td></tr>`).join("") || '<tr><td colspan="4">No rooms on this floor</td></tr>'}</tbody></table></div>`;
      };
      const draw = () => {
        const has = !!(G.info && G.info.has_house && storeys().length);
        q(".fp-empty").hidden = has || !G.info;
        [".fp-tools", ".fp-mid", ".fp-floor", ".fp-rooms"].forEach((s) => { q(s).hidden = !has; });
        if (!has) return;
        if (G.st >= storeys().length) G.st = 0;
        tools();
        form();
        floor();
        table();
      };
      const take = (d) => { if (d && d.floor_info && Array.isArray(d.floor_info.storeys)) { G.info = d.floor_info; return true; } return false; };
      fpLoad = async () => {
        const [a, b] = await Promise.all([rpc("floor_info"), rpc("plan_tools")]);
        G.info = a.data && "has_house" in a.data ? a.data : { has_house: false, storeys: [] };
        G.tools = b.data || {};
        if (!a.ok && a.text) q(".fp-empty p").textContent = a.text;
        draw();
      };
      // the variants of a tool: a small menu beside its tile
      let fly = null;
      closeFly = (focus) => { if (!fly) return; const b = fly.from; fly.remove(); fly = null; b.setAttribute("aria-expanded", "false"); if (focus && b.isConnected) b.focus(); };
      const pickTool = (t, variant) => { G.tool = t; G.variant = variant || null; G.vals = {}; G.res = null; const s = st(); if (s && (s.rooms || []).length) G.vals.room_id = s.rooms[0].id; tools(); form(); const f = q(".fp-form select, .fp-form input, .fp-form button"); if (f) f.focus(); };
      const openFly = (btn, t) => {
        closeFly();
        fly = el("div", "al-pop fp-fly", t.variants.map((v) => `<button type="button" role="menuitem" data-v="${esc(v.id)}"${v.available ? "" : ` aria-disabled="true" title="${esc(v.why_not || "Not built yet")}"`}>${esc(v.label)}${v.available ? "" : soon()}</button>`).join(""));
        fly.setAttribute("role", "menu");
        fly.setAttribute("aria-label", t.label);
        fly.from = btn;
        btn.setAttribute("aria-expanded", "true");
        body.appendChild(fly);
        const r = btn.getBoundingClientRect();
        fly.style.top = Math.max(8, Math.min(r.top, window.innerHeight - fly.offsetHeight - 8)) + "px";
        fly.style.left = Math.min(r.right + 6, window.innerWidth - fly.offsetWidth - 8) + "px";
        fly.addEventListener("click", (e) => { const b = e.target.closest("[data-v]"); if (!b || b.getAttribute("aria-disabled")) return; closeFly(); pickTool(t, b.dataset.v); });
        fly.addEventListener("keydown", (e) => {
          const bs = [...fly.querySelectorAll("button")], n = bs.indexOf(document.activeElement);
          if (e.key === "Escape") { e.stopPropagation(); closeFly(true); }
          else if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); bs[(n + (e.key === "ArrowDown" ? 1 : bs.length - 1)) % bs.length].focus(); }
        });
        fly.querySelector("button").focus();
      };
      document.addEventListener("pointerdown", (e) => { if (fly && !fly.contains(e.target) && !fly.from.contains(e.target)) closeFly(); });
      fp.addEventListener("click", async (e) => {
        const cf = e.target.closest(".fp-confirm");
        if (cf) { const r0 = G[cf.dataset.k], [act, ag] = r0._again; cf.disabled = true; const r = await rpc(act, Object.assign({}, ag, { confirm: "yes" })); G[cf.dataset.k] = r; say(r); if (r.ok && !take(r.data)) await fpLoad(); return draw(); }
        const t = e.target, tile = t.closest(".fp-tile"), wall = t.closest("[data-wall]"), corner = t.closest("[data-corner]"), add = t.closest("[data-add]");
        if (t.closest(".fp-design")) return go("ai");
        if (tile) {
          if (tile.getAttribute("aria-disabled")) return; // not built, or a house with no editable plan: never run
          const tool = G.tools.tools.find((x) => x.id === tile.dataset.tool);
          if (fly && fly.from === tile) return closeFly();
          return (tool.variants || []).length ? openFly(tile, tool) : pickTool(tool);
        }
        if (wall || corner) { const k = wall ? "wall" : "corner", v = (wall || corner).dataset[k]; G.vals[k] = G.vals[k] === v ? undefined : v; return press([...q(".fp-form").querySelectorAll(`[data-${k}]`)], (b) => b.dataset[k] === G.vals[k]); }
        if (t.closest(".fp-cancel")) { G.tool = null; G.res = null; tools(); return form(); }
        if (t.closest(".fp-sort")) { G.sort = G.sort === "desc" ? "asc" : G.sort === "asc" ? "" : "desc"; table(); return q(".fp-sort").focus(); }
        if (t.closest(".fp-opreset")) { const r = await rpc("floor_opacity", { reset: true }); if (r.ok) G.info.opacity = { walls_pct: 100, floors_pct: 100 }; floor(); q(".fp-opmsg").textContent = r.text || ""; return; }
        if (add) {
          if (add.getAttribute("aria-disabled")) return;
          add.disabled = true;
          const r = await rpc("floor_add", { where: add.dataset.add });
          if (!r.ok && (!r.data || r.data.available === false)) G.soon[add.dataset.add] = (r.data && r.data.missing) || r.text || "Not built yet";
          r._again = ["floor_add", { where: add.dataset.add }];
          G.fres = r;
          if (r.ok && !take(r.data)) return fpLoad();
          floor();
        }
      });
      fp.addEventListener("input", (e) => {
        const f = e.target;
        if (f.dataset.op) {
          f.nextElementSibling.textContent = f.value + "%";
          G.op = Object.assign(G.op || {}, { [f.dataset.op]: +f.value });
          clearTimeout(G.t);
          G.t = setTimeout(async () => { const a = G.op; G.op = null; const r = await rpc("floor_opacity", a); if (r.ok && r.data) Object.assign(G.info.opacity || (G.info.opacity = {}), { walls_pct: r.data.walls_pct, floors_pct: r.data.floors_pct }); const m = q(".fp-opmsg"); if (m) m.textContent = r.text || ""; }, 200);
        } else if (f.type === "number") { const o = f.closest(".ip-row").querySelector(".ip-ft"); o.textContent = f.value === "" ? "" : ft(f.value); if (f.closest(".fp-form")) G.vals[f.name] = f.value; }
      });
      fp.addEventListener("change", (e) => {
        const f = e.target;
        if (f.name === "storey") { G.st = +f.value; G.fres = null; floor(); table(); q('.fp-floor [name="storey"]').focus(); }
        else if (f.closest(".fp-form") && f.name) G.vals[f.name] = f.value;
      });
      fp.addEventListener("submit", async (e) => {
        e.preventDefault();
        const f = e.target, btn = f.querySelector("[type=submit]");
        if (f.closest(".fp-floor")) {
          const s = st(), a = { storey: s.index == null ? G.st : s.index };
          ["room_height_mm", "slab_mm", "ceiling_mm"].forEach((k) => { const x = f.elements[k]; if (!x.disabled && x.value !== "" && +x.value !== +s[k]) a[k] = +x.value; });
          if (Object.keys(a).length < 2) { G.fres = { ok: true, text: "Nothing to change: the values are what this floor has." }; return floor(); }
          btn.disabled = true;
          btn.textContent = "Working…";
          const r = G.fres = await rpc("floor_set", a);
          say(r);
          if (!take(r.data) && r.ok) return fpLoad();
          return draw();
        }
        const t = G.tool, a = { tool: t.id };
        if (G.variant) a.variant = G.variant;
        (t.needs || []).concat(t.optional || []).forEach((k) => { const v = G.vals[k] != null ? G.vals[k] : f.elements[k] ? f.elements[k].value : null; if (v != null && v !== "") a[k] = /_mm$/.test(k) || k === "floor" ? +v : v; });
        const miss = reqd(t).filter((k) => a[k] == null);
        if (miss.length) { f.querySelector(".ip-err").textContent = "Needed: " + miss.map((k) => LABEL[k] || cap(k)).join(", "); return; }
        btn.disabled = true;
        btn.textContent = "Working…";
        const r = G.res = await rpc("plan_tool_apply", a);
        r._again = ["plan_tool_apply", a];
        say(r);
        const got = take(r.data);
        if (r.ok) { const [i, p] = await Promise.all([got ? null : rpc("floor_info"), rpc("plan_tools")]); if (i && i.data && "has_house" in i.data) G.info = i.data; if (p.ok && p.data) G.tools = p.data; }
        draw();
      });
      draw();
    }
    // ---- shared by Render, Site and Layers: icons, a file path as a page address, seconds as words
    Object.assign(I, {
      pano: "M3 12c4-3 14-3 18 0M3 12c4 3 14 3 18 0M12 6.5v11M7.5 8v8M16.5 8v8",
      video: "M4 7h11v10H4zM15 10.5l5-2.5v8l-5-2.5z",
      walk: "M12.5 4a1.6 1.6 0 1 0 0 3.2 1.6 1.6 0 0 0 0-3.2zM10.5 20.5l1.3-5.2-2.3-2.3 1.3-4.2 3.3 1.6 2 3.2M13.2 15.5l2 5",
      top: "M4.5 4.5h15v15h-15zM4.5 12h7M12 4.5v7.5",
      tour: "M12 3.5a8.5 8.5 0 1 0 0 17 8.5 8.5 0 0 0 0-17zM3.5 12h17M12 3.5c3.2 3.4 3.2 13.6 0 17M12 3.5c-3.2 3.4-3.2 13.6 0 17",
      sun: "M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6 7 7M17 17l1.4 1.4M5.6 18.4 7 17M17 7l1.4-1.4",
      pin: "M12 21s6-5.6 6-10.5a6 6 0 1 0-12 0C6 15.4 12 21 12 21zM12 8.5a2 2 0 1 0 0 4 2 2 0 0 0 0-4z",
      eyeoff: "M3.5 3.5l17 17M10 6.2A9.5 9.5 0 0 1 12 6c6 0 9.5 6 9.5 6a16 16 0 0 1-3 3.6M6.4 7.6A15.7 15.7 0 0 0 2.5 12S6 18 12 18c1.3 0 2.5-.3 3.6-.8",
      pick: "M5.5 4.5l6.5 15 2.2-6.3 6.3-2.2z",
      regen: "M19.5 12a7.5 7.5 0 0 1-13 5M4.5 12a7.5 7.5 0 0 1 13-5M17.5 3.5V7H14M6.5 20.5V17H10",
      solo: "M12 4.5a7.5 7.5 0 1 0 0 15 7.5 7.5 0 0 0 0-15zM12 9.5a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5z",
    });
    const fileUrl = (p) => (typeof p === "string" && /^[a-z]:[\\/]/i.test(p) ? "file:///" + encodeURI(p.replace(/\\/g, "/")).replace(/#/g, "%23") : "");
    const secs = (s) => { s = Math.max(0, Math.round(+s || 0)); return s < 60 ? `${s} s` : s < 3600 ? `${Math.floor(s / 60)} min ${s % 60} s` : `${Math.floor(s / 3600)} h ${Math.round((s % 3600) / 60)} min`; };
    const num1 = (n, d) => (n == null || !Number.isFinite(+n) ? "–" : (+n).toFixed(d == null ? 1 : d));
    const optHtml = (list, cur) => list.map(([v, l]) => `<option value="${esc(v)}"${String(v) === String(cur) ? " selected" : ""}>${esc(l)}</option>`).join("");
    const sv = (vb, inner, label) => `<svg viewBox="${vb}" role="img" aria-label="${esc(label)}" preserveAspectRatio="xMidYMid meet">${inner}</svg>`;

    // ---- Render: render_caps, render_cameras, render_estimate, render_start, render_status, render_cancel, render_gallery, render_open.
    //      One render runs at a time; it goes on when the panel is closed, so the page reads the busy job again when it opens.
    const rn = $("#render-root");
    let rnLoad = () => {};
    if (rn) {
      const TYPES = [["photo", "Photo", "camera", "One still image"], ["panorama", "Panorama 360", "pano", "A 2:1 image to look around in"], ["video", "Video", "video", "A clip through your saved scenes"],
                     ["walkthrough", "Walkthrough", "walk", "A route through the doors"], ["top", "Top view", "top", "Plan or axonometric from above"], ["tour", "720 VR tour", "tour", "Panoramas joined in a viewer"]];
      const ENG = { vray: "V-Ray", cycles: "ARCHITECT AI Render", eevee: "Fast preview (Eevee)", viewport: "Fast preview (SketchUp view)" };
      const QUAL = { fast: "Fast (viewport look)", draft: "Draft", standard: "Standard", high: "High", ultra: "Ultra" };
      const RESL = { "720p": "720p", "1080p": "1080p (Full HD)", "1440p": "2K (1440p)", "2160p": "4K (2160p)", "4320p": "8K (4320p)", "2k": "2K", "4k": "4K", "8k": "8K", "16k": "16K", "18k": "18K" };
      const LIGHT = { warm_evening: "Warm evening (rooms: lamps, coves, soft daylight)", day: "Day", golden_hour: "Golden hour", dusk: "Dusk", night: "Night", overcast: "Overcast", site_sun: "Site sun (this model's)" };
      const R = { caps: null, cams: null, gal: [], type: "photo", s: { quality: "standard", final_quality: false, engine: "auto", resolution: "1080p", aspect: "16:9", fps: 30, duration: "", lighting: "day", dof: "soft", camera: "current", top_mode: "plan" },
                  rooms: null, est: null, job: null, timer: null, fails: 0, tick: 0, msg: "", camPicked: false, lightPicked: false };
      const interiorCam = () => { const rs = (R.cams && R.cams.rooms) || []; if (R.type === "walkthrough" || R.type === "tour") return true; if (/^room:/.test(R.s.camera) || R.s.camera === "auto") return true; return R.s.camera === "current" && rs.length > 0 && !(R.cams && R.cams.default_camera); }; // a room's picture is a warm evening unless the user picked a light
      rn.className = "rn";
      rn.innerHTML = `<section class="glass rn-card rn-top"><div class="rn-engines" aria-label="Render engines on this computer"></div>
          <div class="rn-types" role="radiogroup" aria-label="What to render"></div></section>
        <section class="glass rn-card rn-form" aria-label="Render settings"></section>
        <section class="glass rn-card rn-go"><p class="rn-est" role="status" aria-live="polite">Reading what this computer can render…</p>
          <div class="row wrap"><button type="button" class="primary rn-start" disabled>Start render</button><button type="button" class="rn-refresh link">Reload</button></div>
          <p class="rn-msg ip-err" role="alert"></p></section>
        <section class="glass rn-card rn-job" aria-label="Current render" hidden></section>
        <section class="glass rn-card rn-gal-card"><div class="row"><h3 class="rn-h">Gallery</h3><button type="button" class="link rn-gal-refresh">Refresh</button></div><div class="rn-gal"></div></section>`;
      const q = (s) => rn.querySelector(s);
      const caps = () => R.caps || {};
      const engAvail = () => (caps().engines || []).filter((e) => e.available && e.name !== "vray"); // rendering is built in: no plugin engine is offered
      const typeOk = (t) => (t === "tour" ? engAvail().some((e) => e.name === "cycles") : engAvail().some((e) => !(e.types || []).length || e.types.includes(t)));
      const resTable = (t) => { const c = caps(), p = t === "panorama" || t === "tour"; let T = (p ? c.panorama_resolutions : c.resolutions) || c.resolutions || {};
        const eng = R.s.engine === "auto" ? engAvail() : engAvail().filter((e) => e.name === R.s.engine), ok = new Set(); let all = false;
        eng.forEach((e) => (e.resolutions && e.resolutions.length ? e.resolutions.forEach((n) => ok.add(n)) : (all = true)));
        return Object.entries(T).filter(([n, wh]) => (all || !eng.length || ok.has(n)) && (t !== "tour" || (wh && wh[1] <= 4096))); };
      const settings = () => {
        const s = R.s, t = R.type, o = { quality: s.quality, lighting: s.lighting, resolution: s.resolution };
        if (s.engine !== "auto") o.engine = s.engine;
        if (s.final_quality && (t === "photo" || t === "top")) o.final_quality = true;
        if (t !== "panorama" && t !== "tour") o.aspect = s.aspect;
        if (t === "video" || t === "walkthrough") { o.fps = +s.fps; if (s.duration !== "" && +s.duration > 0) o.duration = +s.duration; }
        if (t === "top") o.top_mode = s.top_mode;
        const sc = (R.cams && R.cams.scenes) || [];
        if (t === "photo" || t === "panorama" || t === "video") {
          const c = s.camera;
          if (t === "video" && c === "all") o.camera = { source: "scene", scenes: sc.map((x) => x.name) };
          else if (/^scene:/.test(c)) o.camera = { source: "scene", scene: c.slice(6) };
          else if (/^room:/.test(c)) o.camera = { source: "room", room_id: c.slice(5) };
          else if (c === "auto") o.camera = { source: "current", auto_interior: true };
          else o.camera = { source: "current" };
          if (t === "photo" && s.dof && s.dof !== "off") o.camera.dof = s.dof === "strong" ? 2.8 : 5.6;
        }
        if (t === "tour" && R.rooms && R.rooms.length) { const all = ((R.cams && R.cams.rooms) || []).map((r) => r.id); if (R.rooms.length < all.length) o.rooms = R.rooms.slice(); }
        return o;
      };
      const drawTop = () => {
        const c = caps(), E = (c.engines || []).filter((e) => e.name !== "vray");
        q(".rn-engines").innerHTML = E.length ? `<span class="rn-lab">Engines</span>` + E.map((e) => `<span class="rn-eng" data-on="${e.available ? "1" : "0"}" title="${esc(e.available ? [e.version, e.device, e.licence].filter(Boolean).join(" · ") || "Ready" : e.reason || "Not available")}">${esc(ENG[e.name] || e.name)}${e.version ? ` <small>${esc(e.version)}</small>` : ""}${e.available ? "" : " <small>not installed</small>"}</span>`).join("") : "";
        q(".rn-types").innerHTML = TYPES.map(([k, l, i, tip]) => { const ok = !R.caps || typeOk(k);
          return `<button type="button" role="radio" aria-checked="${R.type === k ? "true" : "false"}" data-type="${k}"${ok ? "" : ` aria-disabled="true"`} title="${esc(ok ? tip : "No installed engine can render this" + (k === "tour" ? " (it needs Blender Cycles)" : ""))}">${ic(i)}<span>${l}</span></button>`; }).join("");
      };
      const drawForm = () => {
        const c = caps(), t = R.type, s = R.s, pan = t === "panorama" || t === "tour";
        const rt = resTable(t);
        if (!R.lightPicked && t !== "top") s.lighting = interiorCam() ? "warm_evening" : "day";
        if (rt.length && !rt.some(([n]) => n === s.resolution)) s.resolution = (rt.find(([n]) => n === "1080p") || rt[0])[0];
        const engines = [["auto", "Automatic (best for the quality)"]].concat(engAvail().map((e) => [e.name, ENG[e.name] || e.name]));
        if (!engines.some(([v]) => v === s.engine)) s.engine = "auto";
        const ql = (c.qualities || Object.keys(QUAL)).map((k) => [k, QUAL[k] || cap(k)]);
        const lt = (c.lighting || Object.keys(LIGHT)).map((k) => [k, LIGHT[k] || cap(k)]);
        const sc = (R.cams && R.cams.scenes) || [], rooms = (R.cams && R.cams.rooms) || [];
        const camOpts = `<option value="current"${s.camera === "current" ? " selected" : ""}>Current SketchUp view</option>` +
          (R.cams && R.cams.auto_interior ? `<option value="auto"${s.camera === "auto" ? " selected" : ""}>Inside the room (composed view)</option>` : "") +
          (t === "video" && sc.length > 1 ? `<option value="all"${s.camera === "all" ? " selected" : ""}>All ${sc.length} saved scenes, in order</option>` : "") +
          (sc.length ? `<optgroup label="Saved scenes">${optHtml(sc.map((x) => ["scene:" + x.name, x.name]), s.camera)}</optgroup>` : "") +
          (rooms.length ? `<optgroup label="Rooms (composed view)">${optHtml(rooms.map((r) => ["room:" + r.id, `${r.name || r.id}${r.storey != null && r.storey !== "" ? " · " + r.storey : ""}`]), s.camera)}</optgroup>` : "");
        const wt = (R.cams && R.cams.walkthrough) || null;
        let cam = "";
        if (t === "photo" || t === "panorama" || t === "video") cam = `<label>Camera<select name="camera">${camOpts}</select></label>`;
        else if (t === "top") cam = `<label>View<select name="top_mode">${optHtml([["plan", "Plan (straight down)"], ["axonometric", "Axonometric"]], s.top_mode)}</select></label>`;
        else if (t === "walkthrough") cam = `<p class="hint rn-wide">${wt && wt.available ? `Route through ${(wt.rooms || []).length} rooms, ${num1(wt.length_m)} m long.` : "No walkable route was found: build a house with doors first."}</p>`;
        else if (t === "tour") {
          if (!R.rooms) R.rooms = rooms.map((r) => r.id);
          cam = `<fieldset class="rn-rooms rn-wide"><legend>Rooms in the tour <small>(one panorama each, up to 50)</small></legend>${rooms.length ? rooms.map((r) => `<label class="inline"><input type="checkbox" name="room" value="${esc(r.id)}"${R.rooms.includes(r.id) ? " checked" : ""}> ${esc(r.name || r.id)}</label>`).join("") : '<span class="hint">No rooms found: build a house first.</span>'}</fieldset>`;
        }
        q(".rn-form").innerHTML = `<div class="grid rn-grid">
          <label>Resolution<select name="resolution">${optHtml(rt.map(([n, wh]) => [n, `${RESL[n] || n.toUpperCase()}  ·  ${wh[0]} × ${wh[1]}`]), s.resolution)}</select></label>
          <label>Quality<select name="quality">${optHtml(ql, s.quality)}</select></label>
          <label>Engine<select name="engine">${optHtml(engines, s.engine)}</select></label>
          <label>Lighting<select name="lighting">${optHtml(lt, s.lighting)}</select></label>
          ${pan ? "" : `<label>Shape<select name="aspect">${optHtml((c.aspects || ["16:9", "4:5", "4:3", "1:1", "9:16"]).map((a) => [a, a]), s.aspect)}</select></label>`}
          ${t === "photo" || t === "top" ? `<label class="inline rn-wide"><input type="checkbox" name="final_quality"${s.final_quality ? " checked" : ""}> Final quality: at least 256 samples and extra texture detail, for very large pictures (always on from 8K up)</label>` : ""}
          ${t === "photo" ? `<label>Depth of field<select name="dof">${optHtml([["soft", "Soft background (f/5.6)"], ["strong", "Shallow (f/2.8)"], ["off", "Off, all sharp"]], s.dof)}</select></label>` : ""}
          ${t === "video" || t === "walkthrough" ? `<label>Frames per second<select name="fps">${optHtml((c.fps || [24, 25, 30, 50, 60]).map((a) => [a, a]), s.fps)}</select></label>
            <label>Length (seconds)<input type="number" name="duration" min="1" max="600" step="1" value="${esc(s.duration)}" placeholder="${t === "walkthrough" && wt && wt.default_duration_s ? "about " + Math.round(wt.default_duration_s) : "automatic"}"></label>` : ""}
          ${cam}</div>`;
      };
      const drawEst = () => {
        const e = R.est, p = q(".rn-est"), b = q(".rn-start");
        const busy = !!(R.job && /^(queued|exporting|rendering|encoding|posting|touring)$/.test(R.job.status));
        if (!e) { p.textContent = R.caps ? "Working out the time…" : "Reading what this computer can render…"; p.className = "rn-est"; b.disabled = true; return; }
        const d = e.data || {};
        if (!e.ok) { p.className = "rn-est err"; p.textContent = e.text || "This cannot be rendered with these settings."; b.disabled = true; return; }
        p.className = "rn-est";
        const bits = [`${ENG[d.engine] || d.engine}`, `${d.width} × ${d.height}${d.megapixels ? ` (${num1(d.megapixels)} MP)` : ""}`];
        if (d.final_quality) bits.push("final quality, " + d.samples + " samples");
        if (d.frames > 1) bits.push(`${d.frames} frames at ${d.fps} fps`);
        bits.push(`about ${d.human || secs(d.seconds)}`);
        p.innerHTML = `<b>${esc(bits.join("  ·  "))}</b>${d.memory_mb ? `<small> needs about ${Math.round(d.memory_mb)} MB of memory</small>` : ""}${d.calibrated ? "" : "<small> time is a first guess until this PC has timed a render</small>"}` +
          `${(d.notes || []).map((n) => `<small class="rn-note">${esc(n)}</small>`).join("")}${d.warning ? `<small class="rn-warn">${esc(d.warning)}</small>` : ""}`;
        b.disabled = busy;
        b.textContent = busy ? "A render is running" : "Start render";
      };
      let estT = 0, estN = 0;
      const estimate = () => {
        clearTimeout(estT);
        R.est = null;
        drawEst();
        if (!R.caps) return;
        const n = ++estN;
        estT = setTimeout(async () => { const r = await rpc("render_estimate", { type: R.type, settings: settings() }); if (n === estN) { R.est = r; drawEst(); } }, 300);
      };
      const jobActive = (j) => !!j && /^(queued|exporting|rendering|encoding|posting|touring)$/.test(j.status);
      const bigger = (it) => { const t = caps().resolutions || {}, cur = it.height || 0, names = Object.entries(t).filter(([, wh]) => wh[1] > cur); return names; };
      const drawJob = () => {
        const j = R.job, box = q(".rn-job");
        box.hidden = !j;
        if (!j) return;
        const act = jobActive(j), th = j.thumb && fileUrl(j.thumb), pct = Math.round((j.progress || 0) * 100);
        const done = j.status === "done";
        box.innerHTML = `<div class="rn-jobrow">${th && done ? `<img class="rn-thumb" src="${esc(th)}" alt="Finished render">` : `<span class="rn-thumb rn-nothumb">${ic((TYPES.find((x) => x[0] === j.type) || TYPES[0])[2])}</span>`}
          <div class="rn-jobtxt"><h3 class="rn-h">${esc(cap((TYPES.find((x) => x[0] === j.type) || [j.type, j.type])[1]))} <small>${esc(ENG[j.engine] || j.engine || "")}${j.width ? ` · ${j.width} × ${j.height}` : ""}</small></h3>
            <p class="hint rn-st" data-status="${esc(j.status)}">${esc(cap(j.status))}${j.stage ? ` · ${esc(j.stage)}` : ""}${act && j.eta_s ? ` · about ${esc(secs(j.eta_s))} left` : ""}${done && j.seconds ? ` · took ${esc(secs(j.seconds))}` : ""}</p>
            ${act ? `<progress max="1" value="${j.progress || 0}" aria-label="Render progress"></progress><span class="rn-pct">${pct}%</span>` : ""}
            ${j.status === "failed" ? `<p class="ip-err">${esc(j.error || "The render failed.")}</p>` : ""}
            ${(j.notes || []).slice(0, 3).map((n) => `<p class="hint">${esc(n)}</p>`).join("")}
            <div class="row wrap">${act && j.status === "rendering" && /^(video|walkthrough)$/.test(j.type) ? '<button type="button" class="rn-pause">Pause</button>' : ""}${j.status === "paused" ? '<button type="button" class="primary rn-resume">Resume</button>' : ""}${act || j.status === "paused" ? '<button type="button" class="rn-cancel">Cancel render</button>' : ""}${done && j.output ? '<button type="button" class="primary rn-open">Open result</button>' : ""}${done && j.type !== "tour" ? '<button type="button" class="rn-big" data-id="' + esc(j.id) + '">Render bigger…</button>' : ""}</div>
            <div class="rn-bigform" hidden></div></div></div>`;
      };
      const drawGal = () => {
        const g = q(".rn-gal");
        g.innerHTML = R.gal.length ? R.gal.map((it, n) => { const th = it.exists !== false && it.thumb && fileUrl(it.thumb), T = TYPES.find((x) => x[0] === it.type) || [it.type, it.type, "camera"];
          return `<article class="rn-item" data-n="${n}"><div class="rn-pic">${th ? `<img src="${esc(th)}" alt="" loading="lazy">` : `<span class="rn-nothumb">${ic(T[2])}</span>`}</div>
            <p class="rn-cap"><b>${esc(T[1])}</b> <small>${esc(ENG[it.engine] || it.engine || "")} · ${it.width || "?"} × ${it.height || "?"}${it.is_video ? ` · ${it.frames || ""} f` : ""}</small></p>
            <p class="hint rn-cap2">${esc(it.status === "done" ? "" : cap(it.status) + " · ")}${esc((it.created || "").replace("T", " ").slice(0, 16))}${it.seconds ? " · " + esc(secs(it.seconds)) : ""}</p>
            <div class="row wrap"><button type="button" class="rn-gopen"${it.exists !== false && it.output ? "" : " disabled"}>Open</button>${it.type !== "tour" && it.status === "done" ? '<button type="button" class="rn-gbig">Render bigger…</button>' : ""}</div>
            <div class="rn-bigform" hidden></div></article>`; }).join("") : '<p class="hint">No renders yet. Pick a type above and press Start render: finished images and videos appear here.</p>';
      };
      const bigForm = (host, it) => {
        const names = bigger(it);
        if (!names.length) { host.innerHTML = '<p class="hint">This is already the biggest size.</p>'; host.hidden = false; return; }
        host.innerHTML = `<div class="rn-bf"><label>Size<select name="bres">${names.map(([n, wh], i) => `<option value="${esc(n)}"${i === Math.min(1, names.length - 1) ? " selected" : ""}>${esc(RESL[n] || n.toUpperCase())} · ${wh[0]} × ${wh[1]}</option>`).join("")}</select></label>
          <label>Quality<select name="bq">${optHtml((caps().qualities || Object.keys(QUAL)).map((k) => [k, QUAL[k] || cap(k)]), "high")}</select></label>
          <p class="rn-est rn-best hint" role="status"></p><button type="button" class="primary rn-bgo" data-id="${esc(it.id)}">Render this size</button></div>`;
        host.hidden = false;
        const est = async () => { const r = await rpc("render_estimate", { type: it.type, settings: Object.assign({}, it.settings || {}, { resolution: host.querySelector('[name="bres"]').value, quality: host.querySelector('[name="bq"]').value }) });
          const p = host.querySelector(".rn-best"); if (!p) return; p.textContent = r.ok ? `${ENG[(r.data || {}).engine] || ""} · ${(r.data || {}).width} × ${(r.data || {}).height} · about ${(r.data || {}).human || secs((r.data || {}).seconds)}` : r.text; p.classList.toggle("err", !r.ok); host.querySelector(".rn-bgo").disabled = !r.ok; };
        host.onchange = est;
        est();
      };
      const poll = () => {
        clearInterval(R.timer);
        R.timer = null;
        if (!jobActive(R.job)) return;
        R.timer = setInterval(async () => {
          if (!R.job) return clearInterval(R.timer);
          const r = await rpc("render_status", { id: R.job.id });
          if (!r.ok || !r.data) { if (++R.fails > 4) { clearInterval(R.timer); R.timer = null; R.msg = r.text || "Lost track of the render."; q(".rn-msg").textContent = R.msg; } return; }
          R.fails = 0;
          R.job = r.data;
          drawJob();
          drawEst();
          if (!jobActive(R.job)) { clearInterval(R.timer); R.timer = null; say({ ok: R.job.status === "done", text: `Render ${R.job.status}${R.job.status === "failed" ? ": " + (R.job.error || "") : ""}` }); await loadGal(); }
        }, 1500);
      };
      const loadGal = async () => { const r = await rpc("render_gallery", {}); R.gal = r.ok && r.data && r.data.items ? r.data.items : []; drawGal(); };
      const start = async (a) => {
        q(".rn-msg").textContent = "";
        const r = await rpc("render_start", a);
        say(r);
        if (!r.ok || !r.data) { q(".rn-msg").textContent = r.text || "The render did not start."; return; }
        R.job = r.data;
        drawJob();
        drawEst();
        poll();
        q(".rn-job").scrollIntoView({ block: "nearest", behavior: calm() ? "auto" : "smooth" });
      };
      rnLoad = async () => {
        const [c, cam] = await Promise.all([rpc("render_caps"), rpc("render_cameras")]);
        R.caps = c.ok ? c.data : null;
        R.cams = cam.ok ? cam.data : null;
        if (R.cams && R.cams.auto_interior && R.s.camera === "current" && !R.camPicked) R.s.camera = "auto";
        if (R.cams && R.cams.default_camera && R.s.camera === "current" && !R.camPicked) R.s.camera = R.cams.default_camera; // the SketchUp view is not inside a room: the composed view of the main room
        if (!c.ok) { q(".rn-est").textContent = c.text || "Render engines could not be read."; q(".rn-est").className = "rn-est err"; }
        if (R.caps && R.caps.busy && !jobActive(R.job)) { const st = await rpc("render_status", { id: R.caps.busy }); if (st.ok && st.data) { R.job = st.data; poll(); } }
        if (R.type !== "photo" && R.caps && !typeOk(R.type)) R.type = "photo";
        drawTop();
        drawForm();
        drawJob();
        estimate();
        loadGal();
      };
      rn.addEventListener("click", async (e) => {
        const b = e.target.closest("button");
        if (!b) return;
        if (b.dataset.type) { if (b.getAttribute("aria-disabled") === "true") return; R.type = b.dataset.type; if (R.type === "tour") R.rooms = null; drawTop(); drawForm(); return estimate(); }
        if (b.classList.contains("rn-start")) return start({ type: R.type, settings: settings() });
        if (b.classList.contains("rn-refresh")) return rnLoad();
        if (b.classList.contains("rn-gal-refresh")) return loadGal();
        if (b.classList.contains("rn-cancel")) { b.disabled = true; const r = await rpc("render_cancel", { id: R.job.id }); say(r); const st = await rpc("render_status", { id: R.job.id }); if (st.ok && st.data) R.job = st.data; drawJob(); drawEst(); poll(); return loadGal(); }
        if (b.classList.contains("rn-pause")) { b.disabled = true; say(await rpc("render_pause", { id: R.job.id })); return poll(); }
        if (b.classList.contains("rn-resume")) { b.disabled = true; const r = await rpc("render_resume", { id: R.job.id }); say(r); if (r.ok && r.data) { R.job = r.data; drawJob(); drawEst(); poll(); } else { q(".rn-msg").textContent = r.text || "It could not be resumed."; b.disabled = false; } return; }
        if (b.classList.contains("rn-open")) return say(await rpc("render_open", { path: R.job.output }));
        if (b.classList.contains("rn-gopen")) { const it = R.gal[+b.closest(".rn-item").dataset.n]; return say(await rpc("render_open", { path: it.output })); }
        if (b.classList.contains("rn-big")) { const host = b.closest(".rn-jobtxt").querySelector(".rn-bigform"); if (!host.hidden) { host.hidden = true; return; } return bigForm(host, Object.assign({ settings: {} }, R.job)); }
        if (b.classList.contains("rn-gbig")) { const art = b.closest(".rn-item"), host = art.querySelector(".rn-bigform"); if (!host.hidden) { host.hidden = true; return; } return bigForm(host, R.gal[+art.dataset.n]); }
        if (b.classList.contains("rn-bgo")) { const host = b.closest(".rn-bigform"); b.disabled = true; await start({ from: b.dataset.id, settings: { resolution: host.querySelector('[name="bres"]').value, quality: host.querySelector('[name="bq"]').value } }); host.hidden = true; }
      });
      rn.addEventListener("change", (e) => {
        const t = e.target;
        if (!t.name || t.closest(".rn-bigform")) return;
        if (t.name === "room") { R.rooms = [...rn.querySelectorAll('input[name="room"]:checked')].map((x) => x.value); return estimate(); }
        R.s[t.name] = t.type === "checkbox" ? t.checked : t.value;
        if (t.name === "camera") { R.camPicked = true; if (!R.lightPicked) { drawForm(); } }
        if (t.name === "lighting") R.lightPicked = true;
        if (t.name === "engine") { drawForm(); }
        estimate();
      });
      rn.addEventListener("input", (e) => { if (e.target.name === "duration") { R.s.duration = e.target.value; estimate(); } });
    }

    // ---- AI Render this view: ai_view_render_start, ai_view_render_status, ai_view_render_cancel (own block above the Render page; geometry is kept by depth + edge control).
    if (rn && rn.parentNode) {
      const MOODS = [["morning", "Morning sun shaft"], ["golden", "Golden hour"], ["evening", "Evening warm lamps"], ["moody", "Moody luxury night"], ["bright", "Bright airy day"], ["none", "As modelled"]];
      const AV = { job: null, timer: null, s: { preset: "morning", variations: "2", size: "4k" } };
      const av = document.createElement("section");
      av.className = "glass rn-card aivr";
      av.setAttribute("aria-label", "AI Render this view");
      rn.parentNode.insertBefore(av, rn);
      av.innerHTML = `<h3 class="rn-h">AI Render this view</h3>
        <p class="hint">Turns the current SketchUp view into a photoreal picture on this computer. Walls, openings and furniture stay where they are: the AI is held to the view's depth and edges, and a result that moves them is rejected.</p>
        <div class="grid rn-grid">
          <label>Mood<select name="av-preset">${optHtml(MOODS, "morning")}</select></label>
          <label>Variations<select name="av-variations">${optHtml([["1", "1"], ["2", "2"], ["3", "3"]], "2")}</select></label>
          <label>Final size<select name="av-size">${optHtml([["4k", "4K (AI-upscaled)"], ["2k", "2K (AI-upscaled)"], ["none", "Picture size"]], "4k")}</select></label>
        </div>
        <div class="row wrap"><button type="button" class="primary av-go">AI Render this view</button><button type="button" class="av-cancel" hidden>Cancel</button></div>
        <p class="hint av-msg" role="status" aria-live="polite"></p><div class="av-res"></div>`;
      const aq = (s) => av.querySelector(s);
      const avBusy = () => AV.job && ["queued", "running"].includes(AV.job.status);
      const avDraw = () => {
        const j = AV.job, r = j && j.result;
        aq(".av-go").disabled = !!avBusy();
        aq(".av-cancel").hidden = !avBusy();
        aq(".av-msg").textContent = !j ? "" : avBusy() ? `${j.message || "Working"}${j.progress != null ? " · " + Math.round(100 * j.progress) + " %" : ""}`
          : j.status === "failed" ? `Failed: ${j.error || ""}` : j.status === "rejected" ? "Every variation moved the geometry, so none was kept. Try a lower strength or run again." : `Done in ${secs(j.seconds)} (${esc(r && r.engine || "")}).`;
        const vs = (r && r.variations) || [];
        aq(".av-res").innerHTML = j && j.status === "done" ? (j.inputs && j.inputs.view ? `<figure class="rd-fig"><img src="${esc(fileUrl(j.inputs.view))}" alt="SketchUp view"><figcaption>SketchUp view</figcaption></figure>` : "") +
          vs.filter((v) => v.path).map((v, i) => `<figure class="rd-fig"><img src="${esc(fileUrl(v.path))}" alt="AI render ${i + 1}"><figcaption>AI render ${i + 1}${v.gate && v.gate.pass ? " · geometry kept" : " · rejected"}${v.path === r.best && r.final ? ` · <button type="button" class="link av-open" data-p="${esc(r.final)}">open ${esc(String(r.final_label || "4K"))} (AI-upscaled)</button>` : ""}</figcaption></figure>`).join("") : "";
      };
      const avPoll = () => {
        clearInterval(AV.timer);
        AV.timer = setInterval(async () => {
          if (!AV.job) return clearInterval(AV.timer);
          const r = await rpc("ai_view_render_status", { id: AV.job.id });
          if (r.ok && r.data) AV.job = r.data;
          avDraw();
          if (!avBusy()) { clearInterval(AV.timer); say({ ok: AV.job.status === "done", text: `AI render ${AV.job.status}` }); }
        }, 2000);
      };
      av.addEventListener("change", (e) => { const n = e.target.name; if (n === "av-preset") AV.s.preset = e.target.value; if (n === "av-variations") AV.s.variations = e.target.value; if (n === "av-size") AV.s.size = e.target.value; });
      av.addEventListener("click", async (e) => {
        const b = e.target.closest("button");
        if (!b) return;
        if (b.classList.contains("av-open")) return say(await rpc("render_open", { path: b.dataset.p }));
        if (b.classList.contains("av-cancel") && AV.job) { const r = await rpc("ai_view_render_cancel", { id: AV.job.id }); say(r); const st = await rpc("ai_view_render_status", { id: AV.job.id }); if (st.ok && st.data) AV.job = st.data; return avDraw(); }
        if (!b.classList.contains("av-go") || avBusy()) return;
        b.disabled = true;
        aq(".av-msg").textContent = "Reading the view…";
        const r = await rpc("ai_view_render_start", { preset: AV.s.preset, variations: +AV.s.variations, size: AV.s.size, style_ref: "auto" });
        say(r);
        if (!r.ok || !r.data) { b.disabled = false; aq(".av-msg").textContent = r.text || "Could not start."; return; }
        AV.job = r.data;
        avDraw();
        avPoll();
      });
    }

    // ---- Site & climate: site_lookup, site_last, site_sun, site_apply_sun, site_open_map. A first lookup of a place can take 30 to 90 s.
    const st = $("#site-root");
    let stLoad = () => {};
    if (st) {
      const S = { d: null, busy: false, sun: null };
      const FACING = [["", "Not set"], [0, "North"], [45, "North-east"], [90, "East"], [135, "South-east"], [180, "South"], [225, "South-west"], [270, "West"], [315, "North-west"]];
      const MON = ["J", "F", "M", "A", "M", "J", "J", "A", "S", "O", "N", "D"];
      const today = () => new Date().toISOString().slice(0, 10);
      st.className = "st";
      st.innerHTML = `<form class="glass rn-card st-form" aria-label="Site"><label class="st-where">Where is the site? <small>place, lat / lon, degrees-minutes, or a pasted Google Maps link</small><input name="query" maxlength="400" autocomplete="off" placeholder="e.g. Mumbai, 19.0760, 72.8777 or a Google Maps link"></label>
          <div class="st-find"><div class="row"><input type="search" class="st-addr" maxlength="200" placeholder="Search a street address, then pick the exact one" aria-label="Search an address" autocomplete="off"><button type="button" class="st-addr-go">Search</button></div>
            <ul class="st-hits" hidden></ul>
            <div class="st-leaf" role="application" aria-label="Map: click to place the pin, drag the pin to adjust"></div><p class="st-mapmsg hint" role="status"></p>
            <div class="row wrap"><button type="button" class="st-plot">Draw the plot outline</button><button type="button" class="st-plot-clear link" hidden>Clear outline</button><span class="hint st-plot-info" role="status"></span></div></div>
          <div class="grid st-grid">
            <label>Floor <small>0 = ground</small><input name="floor" type="number" min="0" max="80" step="1" value="0"></label>
            <label>Or height above ground (m) <small>wins over floor</small><input name="height_m" type="number" min="0" max="300" step="0.5" placeholder="floor × 3 + 1.5"></label>
            <label>Main facade faces<select name="facing_deg">${optHtml(FACING, "")}</select></label>
            <label>Look around within<select name="radius_m">${optHtml([[100, "100 m"], [200, "200 m"], [300, "300 m"], [400, "400 m"], [600, "600 m"]], 300)}</select></label>
            <label>Roof area (m²) <small>for rainwater</small><input name="roof_area_m2" type="number" min="1" step="1" value="100"></label>
            <label>Plot front edge <small>the side the gate is on</small><select name="front_edge"><option value="">Nearest road (auto)</option></select></label>
            <label>Front setback (m)<input name="sb_front" type="number" min="0" max="30" step="0.5" value="3"></label>
            <label>Rear setback (m)<input name="sb_rear" type="number" min="0" max="30" step="0.5" value="1.5"></label>
            <label>Side setbacks (m)<input name="sb_side" type="number" min="0" max="30" step="0.5" value="1.5"></label>
            <label class="inline st-ref"><input type="checkbox" name="refresh"> Ignore the saved answer for this place</label></div>
          <div class="row wrap"><button type="submit" class="primary st-go">Look up the site</button>
            <button type="button" class="st-map" data-p="google">${ic("pin")}Open in Google Maps</button><button type="button" class="st-map" data-p="osm">OpenStreetMap</button></div>
          <p class="st-say hint" role="status" aria-live="polite"></p></form>
        <div class="st-out" hidden></div>`;
      const sq = (s) => st.querySelector(s);
      const say2 = (t, bad) => { const p = sq(".st-say"); p.textContent = t || ""; p.classList.toggle("err", !!bad); };
      const polar = (alt, az) => { const r = (90 - alt) / 90, a = az * Math.PI / 180; return [r * Math.sin(a), -r * Math.cos(a)]; };
      const P = (x, y, R) => `${(x * R).toFixed(1)},${(y * R).toFixed(1)}`;
      const sunSvg = (D) => {
        const R = 100, paths = (D.sun && D.sun.paths) || [], ob = D.obstruction;
        let g = `<circle r="${R}" class="sd-ring"/><circle r="${(R * 2 / 3).toFixed(1)}" class="sd-grid"/><circle r="${(R / 3).toFixed(1)}" class="sd-grid"/><path d="M0 -${R}V${R}M-${R} 0H${R}" class="sd-grid"/>`;
        if (ob && ob.horizon && ob.horizon.svg && ob.horizon.svg.length) g += `<path class="sd-block" fill-rule="evenodd" d="M${-R} 0a${R} ${R} 0 1 0 ${2 * R} 0a${R} ${R} 0 1 0 ${-2 * R} 0ZM${ob.horizon.svg.map((p) => P(p[0], p[1], R)).join("L")}Z"><title>Sky hidden by buildings around the site</title></path>`;
        paths.forEach((p) => { const pts = (p.points || []).filter((x) => x.alt > -0.5);
          if (pts.length < 2) return;
          g += `<polyline class="sd-path sd-${esc(p.kind || "month")}" points="${pts.map((x) => P(x.x, x.y, R)).join(" ")}"><title>${esc(p.label || p.date)}: sunrise ${esc(p.sunrise || "")}, sunset ${esc(p.sunset || "")}</title></polyline>`;
          if (p.kind === "equinox") pts.forEach((x) => { if (Math.abs(x.hour - Math.round(x.hour)) < 0.01 && Math.round(x.hour) % 2 === 0) g += `<circle class="sd-hr" cx="${(x.x * R).toFixed(1)}" cy="${(x.y * R).toFixed(1)}" r="1.6"/><text class="sd-t" x="${(x.x * R).toFixed(1)}" y="${(x.y * R - 3.4).toFixed(1)}">${Math.round(x.hour)}</text>`; });
        });
        const sol = paths.filter((p) => p.kind === "solstice");
        sol.forEach((p, i) => { const pt = (p.points || []).reduce((m, x) => (!m || x.alt > m.alt ? x : m), null); if (pt) g += `<text class="sd-lab" x="${(pt.x * R).toFixed(1)}" y="${(pt.y * R + (i ? 9 : -4)).toFixed(1)}">${esc(String(p.label || "").replace(/ solstice/i, ""))}</text>`; });
        const cur = S.sun || (D.sun && D.sun.today);
        if (cur && cur.altitude_deg != null) { const [x, y] = polar(cur.altitude_deg, cur.azimuth_deg); g += cur.above_horizon === false ? "" : `<circle class="sd-now" cx="${(x * R).toFixed(1)}" cy="${(y * R).toFixed(1)}" r="5"><title>Sun now: ${num1(cur.altitude_deg)}° high, ${esc(cur.compass || "")} ${num1(cur.azimuth_deg, 0)}°</title></circle>`; }
        g += `<text class="sd-c" x="0" y="${-R - 5}">N</text><text class="sd-c" x="${R + 8}" y="4">E</text><text class="sd-c" x="0" y="${R + 13}">S</text><text class="sd-c" x="${-R - 8}" y="4">W</text><text class="sd-t" x="3" y="${(-R / 3 + 8).toFixed(1)}">60°</text><text class="sd-t" x="3" y="${(-2 * R / 3 + 8).toFixed(1)}">30°</text>`;
        return sv("-118 -118 236 236", g, "Sun path diagram: the sun's height and direction through the year, north at the top");
      };
      const axis = (W, H, L, B, T, ticks, fmt) => ticks.map((t) => `<path class="cg-grid" d="M${L} ${t[1]}H${W}"/><text class="cg-t" x="${L - 3}" y="${t[1] + 3}" text-anchor="end">${fmt(t[0])}</text>`).join("") + MON.map((m, i) => `<text class="cg-t" x="${(L + (W - L) * (i + 0.5) / 12).toFixed(1)}" y="${H - 2}" text-anchor="middle">${m}</text>`).join("");
      const tempSvg = (mo) => {
        const W = 300, H = 140, L = 26, T = 8, B = 16, lo = Math.min(...mo.map((m) => m.tmin_mean_c)), hi = Math.max(...mo.map((m) => m.tmax_mean_c));
        const a = Math.floor((lo - 2) / 5) * 5, b = Math.ceil((hi + 2) / 5) * 5, y = (v) => T + (H - T - B) * (1 - (v - a) / (b - a)), x = (i) => L + (W - L) * (i + 0.5) / 12;
        const ticks = []; for (let v = a; v <= b; v += 5) ticks.push([v, y(v)]);
        const band = mo.map((m, i) => `${x(i).toFixed(1)},${y(m.tmax_mean_c).toFixed(1)}`).concat(mo.map((m, i) => i).reverse().map((i) => `${x(i).toFixed(1)},${y(mo[i].tmin_mean_c).toFixed(1)}`)).join(" ");
        return sv(`0 0 ${W} ${H}`, axis(W, H, L, B, T, ticks, (v) => v + "°") + `<polygon class="cg-band" points="${band}"/><polyline class="cg-line" points="${mo.map((m, i) => `${x(i).toFixed(1)},${y(m.tmean_c).toFixed(1)}`).join(" ")}"/>` +
          mo.map((m, i) => `<circle class="cg-dot" cx="${x(i).toFixed(1)}" cy="${y(m.tmean_c).toFixed(1)}" r="2"><title>${esc(MON[i])}: mean ${num1(m.tmean_c)} °C, daily range ${num1(m.tmin_mean_c)} to ${num1(m.tmax_mean_c)} °C</title></circle>`).join(""), "Monthly temperature: mean line and daily range, degrees Celsius");
      };
      const rainSvg = (mo) => {
        const W = 300, H = 140, L = 30, T = 8, B = 16, mx = Math.max(10, ...mo.map((m) => m.precip_mm)), top = Math.ceil(mx / 50) * 50 || 50, y = (v) => T + (H - T - B) * (1 - v / top);
        const ticks = [0, top / 2, top].map((v) => [v, y(v)]), bw = (W - L) / 12 * 0.62;
        return sv(`0 0 ${W} ${H}`, axis(W, H, L, B, T, ticks, (v) => Math.round(v)) + mo.map((m, i) => { const cx = L + (W - L) * (i + 0.5) / 12; return `<rect class="cg-bar" x="${(cx - bw / 2).toFixed(1)}" y="${y(m.precip_mm).toFixed(1)}" width="${bw.toFixed(1)}" height="${Math.max(0, H - B - y(m.precip_mm)).toFixed(1)}" rx="2"><title>${esc(MON[i])}: ${num1(m.precip_mm, 0)} mm, ${num1(m.rain_days, 0)} rain days</title></rect>`; }).join(""), "Monthly rainfall in millimetres");
      };
      const windSvg = (w) => {
        const R = 92, sec = w.sectors || [], mx = Math.max(1, ...sec.map((s) => s.total_pct)), pt = (r, a) => { const t = a * Math.PI / 180; return `${(r * Math.sin(t)).toFixed(1)} ${(-r * Math.cos(t)).toFixed(1)}`; };
        let g = [0.25, 0.5, 0.75, 1].map((f) => `<circle class="sd-grid" r="${(R * f).toFixed(1)}"/>`).join("") + `<path class="sd-grid" d="M0 -${R}V${R}M-${R} 0H${R}"/>`;
        sec.forEach((s) => { let r0 = 6; const half = 9;
          (s.bins_pct || []).forEach((p, k) => { const r1 = r0 + (p / mx) * (R - 6); if (p <= 0) return;
            g += `<path class="wr-b wr-${k}" d="M${pt(r0, s.deg - half)}L${pt(r1, s.deg - half)}A${r1.toFixed(1)} ${r1.toFixed(1)} 0 0 1 ${pt(r1, s.deg + half)}L${pt(r0, s.deg + half)}A${r0.toFixed(1)} ${r0.toFixed(1)} 0 0 0 ${pt(r0, s.deg - half)}Z"><title>${esc(s.name)}: ${num1(p, 1)} % at ${esc((w.bins_ms || [])[k] || "")} m/s</title></path>`; r0 = r1; }); });
        g += `<text class="sd-c" x="0" y="${-R - 4}">N</text><text class="sd-c" x="${R + 8}" y="4">E</text><text class="sd-c" x="0" y="${R + 12}">S</text><text class="sd-c" x="${-R - 8}" y="4">W</text><text class="sd-t" x="3" y="${(-R / 2 - 2).toFixed(1)}">${num1(mx / 2, 0)}%</text>`;
        return sv("-112 -112 224 224", g, "Wind rose: how often the wind blows from each direction, by speed");
      };
      const mapSvg = (D) => {
        const f = (D.surroundings && D.surroundings.features) || [], rad = (D.height && D.height.radius_m) || 300;
        if (!f.length) return "";
        const pts = (xy) => (typeof xy[0] === "number" ? [xy] : xy), pp = (xy) => pts(xy).map((c) => `${(+c[0]).toFixed(1)},${(-c[1]).toFixed(1)}`).join(" ");
        const order = { green: 0, water: 1, road: 2, building: 3, tree: 4, poi: 5 };
        const body = f.filter((x) => x.xy && x.xy.length && x.properties).sort((a, b) => (order[a.properties.class] || 0) - (order[b.properties.class] || 0)).slice(0, 700).map((x) => { const c = x.properties.class, t = esc(`${cap(c)}${x.properties.name ? ": " + x.properties.name : ""}${x.properties.height_m ? ", " + num1(x.properties.height_m) + " m" + (x.properties.height_src === "assumed" ? " (assumed)" : "") : ""}`);
          if (c === "road") return `<polyline class="mp-road" points="${pp(x.xy)}"><title>${t}</title></polyline>`;
          if (c === "tree" || c === "poi") { const p = pts(x.xy)[0]; return `<circle class="mp-${c}" cx="${(+p[0]).toFixed(1)}" cy="${(-p[1]).toFixed(1)}" r="${c === "tree" ? 1.6 : 2.6}"><title>${t}</title></circle>`; }
          return `<polygon class="mp-${c}${c === "building" && x.properties.height_src === "assumed" ? " mp-assumed" : ""}" points="${pp(x.xy)}"><title>${t}</title></polygon>`; }).join("");
        const pl = D.plot ? `<polygon class="mp-plot" points="${pp(D.plot.xy)}"><title>The plot, ${num1(D.plot.area_m2, 0)} m²</title></polygon>${D.plot.buildable_xy ? `<polygon class="mp-build" points="${pp(D.plot.buildable_xy)}"><title>Buildable inside the setbacks, ${num1(D.plot.buildable_area_m2, 0)} m²</title></polygon>` : ""}` : "";
        return sv(`${-rad} ${-rad} ${2 * rad} ${2 * rad}`, `<rect x="${-rad}" y="${-rad}" width="${2 * rad}" height="${2 * rad}" class="mp-bg"/>${body}${pl}<circle class="mp-site" r="${rad / 40}"/><path class="mp-n" d="M${rad * 0.86} ${-rad * 0.7}l${rad * 0.04} ${rad * 0.1}h${-rad * 0.08}z"/><text class="mp-nt" x="${rad * 0.86}" y="${-rad * 0.74}">N</text>`, `Map of the buildings, roads, water and green within ${rad} metres; the site is the dot in the middle`);
      };
      // ---- the exact spot: parse what is typed or pasted, a map to click and drag a pin on, address search, an optional plot outline
      const parseSpot = (s) => {
        s = String(s || "").trim();
        const ok = (la, lo) => (Math.abs(la) <= 90 && Math.abs(lo) <= 180 ? { lat: la, lon: lo } : null);
        let m = /!3d(-?\d+(?:\.\d+)?)!4d(-?\d+(?:\.\d+)?)/.exec(s) || /@(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)/.exec(s) || /[?&](?:q|ll|query|destination)=(-?\d+(?:\.\d+)?)(?:,|%2C)\+?(-?\d+(?:\.\d+)?)/.exec(s);
        if (m) return ok(+m[1], +m[2]);
        m = /^(-?\d+(?:\.\d+)?)\s*[,;\s]\s*(-?\d+(?:\.\d+)?)$/.exec(s);
        if (m) return ok(+m[1], +m[2]);
        const parts = [], re = /(\d+(?:\.\d+)?)\s*°\s*(?:(\d+(?:\.\d+)?)\s*['′]\s*)?(?:(\d+(?:\.\d+)?)\s*(?:["″]|'')\s*)?\s*([NSEW])/gi;
        while ((m = re.exec(s))) parts.push({ h: m[4].toUpperCase(), v: (+m[1] + (+m[2] || 0) / 60 + (+m[3] || 0) / 3600) * (/[SW]/i.test(m[4]) ? -1 : 1) });
        const la = parts.find((x) => x.h === "N" || x.h === "S"), lo = parts.find((x) => x.h === "E" || x.h === "W");
        if (parts.length === 2 && la && lo) return ok(Math.round(la.v * 1e7) / 1e7, Math.round(lo.v * 1e7) / 1e7);
        return null;
      };
      const M = { map: null, pin: null, failed: false, drawing: false, pts: [], poly: null, tags: [], say: "" };
      st._M = M; // read by the panel tests (pin and outline)
      const mmsg = (t) => { sq(".st-mapmsg").textContent = t || ""; };
      const loadLeaflet = () => new Promise((res, rej) => {
        if (window.L) return res(window.L);
        const c = document.createElement("link"), s = document.createElement("script");
        c.rel = "stylesheet"; c.href = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css";
        s.src = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"; s.onload = () => res(window.L); s.onerror = () => rej(new Error("blocked"));
        document.head.appendChild(c); document.head.appendChild(s);
      });
      const fmt6 = (n) => (+n).toFixed(6);
      const setPin = (lat, lon, move) => {
        sq('[name="query"]').value = `${fmt6(lat)}, ${fmt6(lon)}`;
        say2(`Pin at ${fmt6(lat)}, ${fmt6(lon)}. Press Look up the site.`);
        if (!M.map) return;
        const L = window.L;
        if (!M.pin) { M.pin = L.marker([lat, lon], { draggable: true, icon: L.divIcon({ className: "st-pin", html: "<i></i>", iconSize: [26, 26], iconAnchor: [13, 26] }) }).addTo(M.map); M.pin.on("drag dragend", () => { const p = M.pin.getLatLng(); setPin(p.lat, p.lng); }); }
        else M.pin.setLatLng([lat, lon]);
        if (move) M.map.setView([lat, lon], Math.max(M.map.getZoom(), 17));
      };
      const area = (pts) => { const la0 = pts.reduce((s, p) => s + p[0], 0) / pts.length, kx = 111320 * Math.cos(la0 * Math.PI / 180), ky = 110574; const xy = pts.map((p) => [p[1] * kx, p[0] * ky]); let a = 0, per = 0; xy.forEach((p, i) => { const q = xy[(i + 1) % xy.length]; a += p[0] * q[1] - q[0] * p[1]; per += Math.hypot(q[0] - p[0], q[1] - p[1]); }); return [Math.abs(a) / 2, per]; };
      // every edge of the outline: length and the compass direction it faces (outward), the numbers shown on the map
      const plotEdges = (pts) => { const la0 = pts.reduce((s, p) => s + p[0], 0) / pts.length, kx = 111320 * Math.cos(la0 * Math.PI / 180), ky = 110540, xy = pts.map((p) => [p[1] * kx, p[0] * ky]);
        let sg = 0; xy.forEach((p, i) => { const q = xy[(i + 1) % xy.length]; sg += p[0] * q[1] - q[0] * p[1]; });
        return xy.map((p, i) => { const q = xy[(i + 1) % xy.length], dx = q[0] - p[0], dy = q[1] - p[1], ln = Math.hypot(dx, dy) || 1, n = sg > 0 ? [dy / ln, -dx / ln] : [-dy / ln, dx / ln];
          const f = (Math.atan2(n[0], n[1]) * 180 / Math.PI + 360) % 360; return { i, len: ln, facing: f, name: ["N", "NE", "E", "SE", "S", "SW", "W", "NW"][Math.round(f / 45) % 8], mid: [(pts[i][0] + pts[(i + 1) % pts.length][0]) / 2, (pts[i][1] + pts[(i + 1) % pts.length][1]) / 2] }; }); };
      const plotDraw = () => {
        const L = window.L;
        if (M.poly) { M.map.removeLayer(M.poly); M.poly = null; }
        if (!M.tagLayer) M.tagLayer = L.layerGroup().addTo(M.map); M.tagLayer.clearLayers();
        if (M.pts.length > 1) M.poly = L.polygon(M.pts, { color: "#ffb86b", weight: 2, fillOpacity: .15 }).addTo(M.map);
        const info = sq(".st-plot-info"), fe = sq('[name="front_edge"]'), keep = fe.value;
        if (M.pts.length >= 3) { const [a, per] = area(M.pts), E = plotEdges(M.pts); info.textContent = `Plot ${Math.round(a)} m² (${Math.round(a * 10.7639)} sq ft), ${Math.round(per)} m round, ${E.length} edges.`;
          E.forEach((e) => L.marker(e.mid, { interactive: false, keyboard: false, icon: L.divIcon({ className: "st-edge", html: String(e.i + 1), iconSize: [18, 18], iconAnchor: [9, 9] }) }).addTo(M.tagLayer));
          fe.innerHTML = '<option value="">Nearest road (auto)</option>' + E.map((e) => `<option value="${e.i}">Edge ${e.i + 1}: faces ${e.name}, ${num1(e.len, 1)} m</option>`).join(""); fe.value = E.some((e) => String(e.i) === keep) ? keep : "";
        } else { info.textContent = M.drawing ? `${M.pts.length} corner(s). Click the map for each corner.` : ""; fe.innerHTML = '<option value="">Nearest road (auto)</option>'; }
        sq(".st-plot-clear").hidden = !M.pts.length;
        sq(".st-plot").textContent = M.drawing ? "Finish the outline" : "Draw the plot outline";
      };
      const initMap = async () => {
        if (M.failed) return;
        if (M.map) { M.map.invalidateSize(); return; }
        mmsg("Loading the map…");
        try { await loadLeaflet(); } catch (e) { M.failed = true; sq(".st-leaf").hidden = true; sq(".st-plot").disabled = true; mmsg("The map could not be loaded (no internet, or the map library is blocked in this window). Type or paste the position above instead."); return; }
        const L = window.L, map = L.map(sq(".st-leaf")).setView([20.59, 78.96], 4);
        const osm = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: "© OpenStreetMap contributors" });
        const sat = L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", { maxZoom: 19, attribution: "Imagery © Esri, Maxar, Earthstar Geographics" });
        osm.addTo(map);
        L.control.layers({ "Street map": osm, "Satellite": sat }).addTo(map);
        let good = 0, bad = 0;
        [osm, sat].forEach((l) => { l.on("tileload", () => { good++; if (good === 1) mmsg("Click the map to place the pin; drag it to adjust."); }); l.on("tileerror", () => { if (++bad >= 8 && !good) mmsg("Map pictures are blocked in this window, so the map stays grey. Type or paste the position above instead."); }); });
        map.on("click", (e) => { if (M.drawing) { M.pts.push([e.latlng.lat, e.latlng.lng]); plotDraw(); } else setPin(e.latlng.lat, e.latlng.lng); });
        M.map = map;
        const L0 = S.d && S.d.location;
        if (L0 && L0.lat != null) setPin(L0.lat, L0.lon, true); else { const sp = parseSpot(sq('[name="query"]').value); if (sp) setPin(sp.lat, sp.lon, true); }
        setTimeout(() => map.invalidateSize(), 200);
        mmsg("Click the map to place the pin; drag it to adjust.");
      };
      const hits = async () => {
        const v = sq(".st-addr").value.trim(), ul = sq(".st-hits");
        if (!v) return;
        ul.hidden = false;
        ul.innerHTML = '<li class="hint">Searching…</li>';
        const r = await rpc("site_search", { query: v }); // through the engine: cached, one polite User-Agent
        const list = (r.ok && r.data && r.data.hits) || [];
        ul.innerHTML = !r.ok ? `<li class="hint err">${esc(r.text || "The address search did not answer. Check the internet, or click the map instead.")}</li>` : list.length ? list.map((x, i) => `<li><button type="button" class="st-hit" data-i="${i}">${esc(x.display_name)}<small>${esc(x.type || x.category || "")}</small></button></li>`).join("") : '<li class="hint">Nothing found. Try more of the address, or click the map.</li>';
        ul._list = list;
      };
      const tile = (v, l, sub) => `<div class="st-tile"><b>${v}</b><span>${esc(l)}</span>${sub ? `<small>${sub}</small>` : ""}</div>`;
      // ---- the detailed climate (D.detail, climate_data.py): humidity, typical day + comfort, sun by month, season winds, facades, plot
      const MN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
      const W12 = (h) => `${String(Math.floor(h)).padStart(2, "0")}:${String(Math.round((h % 1) * 60)).padStart(2, "0")}`;
      // the time slider: SketchUp's sun follows it and a top view shows the sun in the rooms (site_sun_view), one request at a time
      let tlTimer = null, tlBusy = false;
      const tlRun = async () => {
        if (tlBusy) { tlTimer = setTimeout(tlRun, 300); return; }
        const o = sq(".st-out"), m = +o.querySelector(".st-tlm").value, h = +o.querySelector(".st-tlr").value;
        S.tlm = m; S.tlh = h; tlBusy = true;
        o.querySelector(".st-tlsay").textContent = "Moving the sun…";
        const r = await rpc("site_sun_view", { month: m, hour: h, width: 900 });
        tlBusy = false;
        const img = o.querySelector(".st-tlimg");
        S.tlsay = r.text || "";
        if (r.ok && r.data && r.data.image) { S.tlimg = fileUrl(r.data.image) + "?t=" + Date.now(); img.src = S.tlimg; img.hidden = false; }
        o.querySelector(".st-tlsay").textContent = r.ok ? `${r.text}${r.data && r.data.above_horizon === false ? " (below the horizon: no sun)" : ""}` : r.text;
      };
      st.addEventListener("input", (e) => { if (!e.target.closest(".st-tl")) return; const o = sq(".st-out"); o.querySelector(".st-tl output").textContent = W12(+o.querySelector(".st-tlr").value); clearTimeout(tlTimer); tlTimer = setTimeout(tlRun, 450); });
      const rhSvg = (mo) => { const W = 300, H = 140, L = 26, T = 8, B = 16, y = (v) => T + (H - T - B) * (1 - v / 100), x = (i) => L + (W - L) * (i + 0.5) / 12, ok = mo.filter((m) => m.rh_pct != null);
        if (ok.length < 12) return '<p class="hint">No humidity record.</p>';
        return sv(`0 0 ${W} ${H}`, axis(W, H, L, B, T, [0, 25, 50, 75, 100].map((v) => [v, y(v)]), (v) => v + "%") + `<rect class="cg-band" x="${L}" y="${y(70).toFixed(1)}" width="${W - L}" height="${(y(30) - y(70)).toFixed(1)}"><title>30 to 70 % (comfortable)</title></rect><polyline class="cg-line" points="${mo.map((m, i) => `${x(i).toFixed(1)},${y(m.rh_pct).toFixed(1)}`).join(" ")}"/>` +
          mo.map((m, i) => `<circle class="cg-dot" cx="${x(i).toFixed(1)}" cy="${y(m.rh_pct).toFixed(1)}" r="2"><title>${MN[i]}: ${num1(m.rh_pct, 0)} % mean relative humidity</title></circle>`).join(""), "Monthly mean relative humidity, percent; the band is 30 to 70 %"); };
      const heatCol = (t) => { const k = Math.max(0, Math.min(1, (t - 8) / 32)); return `hsl(${Math.round(230 - 230 * k)} 70% ${Math.round(42 + 8 * Math.sin(k * Math.PI))}%)`; };
      const daySvg = (det) => { const T = det.hourly && det.hourly.temp_c, cf = det.comfort || []; if (!T || T.length !== 12) return "";
        const c = 13, L = 30, top = 14, W = L + 24 * c + 74, H = top + 12 * c + 18; let g = "";
        T.forEach((row, m) => { const k = cf[m] || {}; row.forEach((t, hr) => { if (t == null) return; const hot = k.hot ? k.hot[hr] : k.hi != null && t > k.hi, cold = k.cold ? k.cold[hr] : k.lo != null && t < k.lo;
          g += `<rect x="${L + hr * c}" y="${top + m * c}" width="${c - 1}" height="${c - 1}" fill="${heatCol(t)}"${hot || cold ? ` class="dh-out"` : ""}><title>${MN[m]} ${String(hr).padStart(2, "0")}:00 ${num1(t)} °C${det.hourly.rh_pct ? `, ${num1(det.hourly.rh_pct[m][hr], 0)} % humidity` : ""}${k.felt_c && k.felt_c[hr] != null && k.felt_c[hr] - t > 0.5 ? `, feels ${num1(k.felt_c[hr])} °C` : ""}${hot ? " (above the comfort band)" : cold ? " (below the comfort band)" : ""}</title></rect>`; });
          g += `<text class="cg-t" x="${L - 4}" y="${top + m * c + 9}" text-anchor="end">${MN[m]}</text><text class="cg-t" x="${L + 24 * c + 6}" y="${top + m * c + 9}">${k.pct_hours_comfort != null ? `${k.pct_hours_comfort}% ok` : ""}${k.pct_hours_comfort_with_air != null ? ` · ${k.pct_hours_comfort_with_air}% fan` : ""}</text>`; });
        for (let hr = 0; hr < 24; hr += 3) g += `<text class="cg-t" x="${L + hr * c + c / 2}" y="${top - 4}" text-anchor="middle">${hr}</text>`;
        g += [10, 18, 26, 34].map((t, i) => `<rect x="${L + i * 46}" y="${H - 10}" width="10" height="8" fill="${heatCol(t)}"/><text class="cg-t" x="${L + i * 46 + 13}" y="${H - 3}">${t} °C</text>`).join("") + `<rect x="${L + 190}" y="${H - 10}" width="10" height="8" class="dh-out" fill="none"/><text class="cg-t" x="${L + 203}" y="${H - 3}">outside comfort</text>`;
        return sv(`0 0 ${W} ${H}`, g, "Typical day: temperature at every clock hour of every month; outlined cells are outside the adaptive comfort band"); };
      const sunTable = (det) => (det.sun || []).length ? `<div class="st-fac"><table><thead><tr><th>21st of</th><th>Sunrise</th><th>Sunset</th><th>Day</th><th>Solar noon</th><th>Sun at noon</th></tr></thead><tbody>${det.sun.map((s) => `<tr><td>${MN[s.month - 1]}</td><td>${esc(s.sunrise || "–")}</td><td>${esc(s.sunset || "–")}</td><td>${num1(s.day_length_h, 1)} h</td><td>${esc(s.solar_noon || "–")}</td><td>${num1(s.noon_alt_deg, 1)}°</td></tr>`).join("")}</tbody></table></div>` : "";
      const seasonRoses = (D) => { const ws = D.detail && D.detail.wind_seasons, lab = (D.detail && D.detail.season_labels) || {}; if (!ws) return "";
        const bins = (D.wind_rose && D.wind_rose.bins_ms) || [];
        return `<div class="st-roses">${Object.entries(ws).filter(([, v]) => v).map(([k, v]) => `<figure><figcaption><b>${esc(lab[k] || k)}</b> ${esc(k)}<br><small>from ${esc(v.prevailing.name)} ${num1(v.prevailing.pct, 0)}% · mean ${num1(v.mean_ms, 1)} m/s · calm ${num1(v.calm_pct, 0)}%</small></figcaption>${windSvg({ sectors: v.sectors.map((s) => Object.assign({}, s, { total_pct: s.pct })), bins_ms: bins })}</figure>`).join("")}</div>
          ${Object.values(ws).some((v) => v && /modelled/.test(v.source || "")) ? '<p class="hint err">The hourly wind record could not be fetched: these roses are modelled round the prevailing direction, not measured.</p>' : '<p class="hint">Measured: every hour of the last ten years (ERA5 reanalysis, 10 m above ground).</p>'}`; };
      const facTable = (D) => { const f = D.detail && D.detail.facades; if (!f || !f.length) return ""; const ob = (D.obstruction && D.obstruction.facades) || [];
        return `<div class="st-fac"><table><thead><tr><th>Facade</th><th>Sun a year</th><th>Sun hours 21 Mar / Jun / Dec</th><th>Lost to neighbours</th><th>Shading</th><th>Window share</th><th>Glass</th><th>Walls</th><th>Wind</th></tr></thead><tbody>${f.map((x) => { const o = ob.find((y) => y.facade === x.facade) || {}, sh = x.sun_hours || {};
          return `<tr><td><b>${esc(x.facade === "main" ? "Main" : x.facade)}</b> <small>${num1(x.azimuth, 0)}°</small></td><td>${num1(x.annual_kwh_m2, 0)} kWh/m² <small>${esc(x.level)}</small></td><td>${["21 Mar", "21 Jun", "21 Dec"].map((k) => num1(sh[k], 1)).join(" / ")} h</td><td>${o.lost_pct != null ? num1(o.lost_pct, 0) + "%" : "–"}</td><td>${esc(x.shading)}</td><td>${esc(x.wwr)}</td><td>${esc(x.glazing)}</td><td>${esc(x.insulation)}</td><td>${esc(x.ventilation)}</td></tr>`; }).join("")}</tbody></table></div>
          ${D.detail.roof ? `<p class="hint"><b>Roof</b> ${num1(D.detail.roof.roof_kwh_m2, 0)} kWh/m² a year: ${esc(D.detail.roof.text)}</p>` : ""}`; };
      const plotCard = (D) => { const p = D.plot; if (!p) return "";
        return `<section class="glass rn-card"><h3 class="rn-h">${ic("layout")}Plot <small>drawn on the map</small></h3><div class="st-tiles">${tile(num1(p.area_m2, 0) + " m²", "plot", `${num1(p.area_ft2, 0)} sq ft · ${num1(p.perimeter_m, 0)} m round`)}${tile(esc(p.front_facing) + " " + num1(p.front_facing_deg, 0) + "°", "front faces", `edge ${p.front_edge + 1}: ${esc(p.front_rule)}`)}${tile(p.buildable_area_m2 != null ? num1(p.buildable_area_m2, 0) + " m²" : "–", "buildable", `setbacks ${num1(p.setbacks_m.front, 1)} front, ${num1(p.setbacks_m.rear, 1)} rear, ${num1(p.setbacks_m.side, 1)} sides (m)`)}</div>
          <div class="st-fac"><table><thead><tr><th>Edge</th><th>Length</th><th>Faces</th><th>Role</th><th>Setback</th><th>Road</th></tr></thead><tbody>${p.edges.map((e) => `<tr><td>${e.i + 1}</td><td>${num1(e.length_m, 1)} m</td><td>${esc(e.facing)} ${num1(e.facing_deg, 0)}°</td><td>${esc(e.role)}</td><td>${num1(e.setback_m, 1)} m</td><td>${e.road_m != null ? num1(e.road_m, 0) + " m" : "–"}</td></tr>`).join("")}</tbody></table></div>
          <p class="hint">${esc(p.note)} The main facade direction${D.height && D.height.facing_source ? " is taken from the front edge" : " was given in the form"}. Use “Turn the model to the plot” in Sun path to set SketchUp's north from it.</p></section>`; };
      const draw = () => {
        const D = S.d, out = sq(".st-out");
        out.hidden = !D;
        if (!D) return;
        const L = D.location || {}, H = D.height || {}, sm = (D.surroundings && D.surroundings.summary) || null, cl = D.climate, ob = D.obstruction, wr = D.wind_rose;
        const bl = sm && sm.buildings;
        let h = `<section class="glass rn-card st-head"><h3 class="rn-h">${ic("pin")}${esc(L.name || L.display_name || D.query || "Site")}</h3>
          <p class="hint">${esc(L.display_name || "")}<br>${num1(L.lat, 4)}, ${num1(L.lon, 4)} · ${L.elevation_m != null ? num1(L.elevation_m, 0) + " m above sea level · " : ""}${esc(L.timezone || "")}${L.utc_offset_h != null ? " (UTC" + (L.utc_offset_h >= 0 ? "+" : "") + L.utc_offset_h + ")" : ""}
          <br>Seen from ${num1(H.height_m)} m above ground${H.floor != null ? ` (floor ${H.floor})` : ""}${H.facing_deg != null ? `, main facade facing ${num1(H.facing_deg, 0)}°` : ""}.</p></section>`;
        if (D.warnings && D.warnings.length) h += `<div class="al-none st-warn" role="status">${D.warnings.map((w) => `<p>${esc(w)}</p>`).join("")}</div>`;
        h += plotCard(D);
        h += `<section class="glass rn-card"><h3 class="rn-h">${ic("building")}Surroundings <small>within ${esc((sm && sm.radius_m) || H.radius_m || "")} m</small></h3>`;
        if (sm) {
          const poi = sm.poi || {};
          h += `<div class="st-tiles">${tile(bl ? bl.count : "–", "buildings", bl ? `mean ${num1(bl.mean_height_m)} m, tallest ${num1(bl.max_height_m)} m` : "")}${tile(bl ? num1(bl.built_coverage_pct, 0) + "%" : "–", "built-up")}${tile(sm.roads ? sm.roads.count : "–", "roads", sm.roads && sm.roads.nearest_major ? esc(typeof sm.roads.nearest_major === "string" ? sm.roads.nearest_major : sm.roads.nearest_major.name || "") : "")}${tile(sm.water && sm.water.nearest_m != null ? num1(sm.water.nearest_m, 0) + " m" : "none", "to water", sm.water && sm.water.nearest_name ? esc(sm.water.nearest_name) : "")}${tile(sm.green ? num1(sm.green.green_cover_pct_approx, 0) + "%" : "–", "green cover", sm.green ? `${sm.green.trees_tagged || 0} mapped trees` : "")}</div>
            <div class="st-map-wrap">${mapSvg(D)}</div>
            ${Object.keys(poi).length ? `<p class="hint">Nearby: ${Object.entries(poi).filter(([, v]) => v && v.count).map(([k, v]) => `${esc(k)} ${v.count}${v.nearest_m != null ? ` (nearest ${num1(v.nearest_m, 0)} m)` : ""}`).join(" · ") || "no listed places"}</p>` : ""}
            ${bl && bl.tallest && bl.tallest.length ? `<p class="hint">Tallest around: ${bl.tallest.slice(0, 4).map((t) => `${esc(t.name || "building")} ${num1(t.height_m)} m${t.height_src === "assumed" ? " (assumed)" : ""}, ${num1(t.dist_m, 0)} m away`).join(" · ")}</p>` : ""}
            <p class="hint">${bl && bl.height_sources ? `Heights: ${bl.height_sources.height_tag || 0} mapped, ${bl.height_sources.levels_tag || 0} from storeys, ${bl.height_sources.assumed || 0} assumed (3 m per storey). ` : ""}${esc(sm.note || "")}</p>`;
        } else h += '<p class="hint">The map service did not answer, so the surroundings are not known. Try again later.</p>';
        h += "</section>";
        h += `<section class="glass rn-card"><h3 class="rn-h">${ic("sun")}Sun path <small>${S.sun ? "sun at " + esc(S.sun.date + " " + S.sun.time) : "today"}</small></h3>
          <div class="st-sunrow"><div class="st-fig">${D.sun ? sunSvg(D) : '<p class="hint">Sun data is not available.</p>'}</div>
          <div class="st-sunside">${(() => { const c = S.sun || (D.sun && D.sun.today); return c ? `<p><b>${num1(c.altitude_deg)}°</b> high · <b>${esc(c.compass || "")}</b> ${num1(c.azimuth_deg, 0)}°<br><small>${c.above_horizon === false ? "Below the horizon. " : ""}Sunrise ${esc(c.sunrise || "–")} · sunset ${esc(c.sunset || "–")} · ${num1(c.day_length_h)} h of day</small></p>` : ""; })()}
            <p class="hint">Lines: summer and winter solstice, equinox (dashed, hours marked) and each month. Shaded rim: sky hidden by the buildings around.${ob ? ` About ${num1(ob.sky_view_pct, 0)}% of the sky is open from ${num1(ob.observer_height_m)} m.` : ""}</p>
            <div class="grid st-sungrid"><label>Date<input type="date" name="sdate" value="${esc((S.sun && S.sun.date) || today())}"></label><label>Time<input type="time" name="stime" value="${esc((S.sun && S.sun.time) || "12:00")}"></label>
              <label>North is at<span class="ip-num"><input type="number" name="north" min="-180" max="360" step="1" value="${S.north == null ? 0 : S.north}"><small>°</small></span></label></div>
            <div class="row wrap"><button type="button" class="st-sunat">Show the sun then</button><button type="button" class="primary st-apply">Apply this sun to the model</button>${D.plot ? '<button type="button" class="st-apply st-align">Turn the model to the plot</button>' : ""}</div><p class="hint st-sucheck" role="status">${esc(S.check || "")}</p>
            <div class="st-tl"><b>Shadows through the day</b> <small class="hint">moves SketchUp's sun and shows where it falls in the rooms</small>
              <div class="row wrap"><label>Month <select class="st-tlm">${MN.map((m, i) => `<option value="${i + 1}"${i + 1 === (S.tlm || 6) ? " selected" : ""}>21 ${m}</option>`).join("")}</select></label>
              <label class="st-tlh">Hour <input type="range" class="st-tlr" min="5" max="19" step="0.5" value="${S.tlh || 12}" aria-label="Hour of the day"><output>${W12(S.tlh || 12)}</output></label></div>
              <img class="st-tlimg" alt="Top view of the house with the shadows at the chosen time"${S.tlimg ? ` src="${esc(S.tlimg)}"` : " hidden"}><p class="hint st-tlsay" role="status">${esc(S.tlsay || "")}</p></div></div></div>
          ${ob && ob.facades && ob.facades.length ? `<div class="st-fac"><table><thead><tr><th>Facade</th><th>Sun on it</th><th>Lost to neighbours</th><th>Worst month</th></tr></thead><tbody>${ob.facades.map((f) => `<tr><td>${esc(f.facade)}${f.normal_deg != null ? ` <small>${num1(f.normal_deg, 0)}°</small>` : ""}</td><td>${num1(f.lit_h_day_mean)} h / day</td><td>${num1(f.lost_pct, 0)}%</td><td>${f.worst_month != null ? esc(typeof f.worst_month === "number" ? ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][f.worst_month] || f.worst_month : f.worst_month) : "–"}</td></tr>`).join("")}</tbody></table></div>` : ""}</section>`;
        if (cl && cl.monthly && cl.monthly.length === 12) {
          const a = cl.annual || {}, k = cl.koppen, z = cl.india_zone;
          h += `<section class="glass rn-card"><h3 class="rn-h">${ic("chart")}Climate <small>${esc(cl.period || "")}</small></h3>
            <div class="st-tiles">${tile(num1(a.tmean_c) + " °C", "average", `${num1(a.tmin_mean_c)} to ${num1(a.tmax_mean_c)} °C daily`)}${tile(num1(a.precip_mm, 0) + " mm", "rain a year", `${num1(a.rain_days, 0)} rain days`)}${tile(num1(a.radiation_kwh_m2_year, 0), "kWh/m² sun a year", a.sunshine_h_year ? num1(a.sunshine_h_year, 0) + " h of sunshine" : "")}${k ? tile(esc(k.code), "Köppen", esc(k.name)) : ""}${z ? tile(esc(cap(z.zone)), "India climate zone", esc(z.note || "")) : ""}</div>
            <div class="st-charts"><figure><figcaption>Temperature (line: mean, band: daily low to high)</figcaption>${tempSvg(cl.monthly)}</figure><figure><figcaption>Rain (mm per month)</figcaption>${rainSvg(cl.monthly)}</figure><figure><figcaption>Humidity (% mean; band 30-70 %)</figcaption>${rhSvg(cl.monthly)}</figure></div>
            ${(() => { const det = D.detail || {}, mn = det.monsoon, cf = det.comfort || [], ok = cf.filter((c) => c && c.pct_hours_comfort != null), mo = cl.monthly;
              const hot = mo.reduce((m, r) => (r.tmax_mean_c > m.tmax_mean_c ? r : m), mo[0]), cold = mo.reduce((m, r) => (r.tmin_mean_c < m.tmin_mean_c ? r : m), mo[0]);
              return `<div class="st-tiles">${mn ? tile(mn.months && mn.months.length ? `${MN[mn.months[0] - 1]}-${MN[mn.months[mn.months.length - 1] - 1]}` : "none", "wet season", esc(mn.text || "")) : ""}${tile(`${num1(hot.tmax_mean_c, 1)} °C`, `hottest (${MN[hot.month - 1]})`, `highest day ${num1(hot.tmax_abs_c, 1)} °C`)}${tile(`${num1(cold.tmin_mean_c, 1)} °C`, `coolest night (${MN[cold.month - 1]})`, `lowest ${num1(cold.tmin_abs_c, 1)} °C`)}${tile(num1(a.hdd18, 0) + " / " + num1(a.cdd24, 0), "degree days", "heating base 18 / cooling base 24 °C")}${ok.length ? tile(Math.round(ok.reduce((s, c) => s + c.pct_hours_comfort, 0) / ok.length) + "%", "hours comfortable", `${Math.round(ok.reduce((s, c) => s + (c.pct_hours_comfort_with_air || 0), 0) / ok.length)}% with a ceiling fan (0.9 m/s)`) : ""}${det.mode ? tile(esc(cap(det.mode)), "design for", det.mode === "cooling" ? "shade, ventilate, insulate the roof" : det.mode === "heating" ? "let the winter sun in, insulate" : "shade in summer, sun in winter") : ""}</div>`; })()}
            ${D.detail && D.detail.hourly ? `<figure class="st-day"><figcaption>Typical day by month <small>${esc(D.detail.hourly.source || "")}; comfort band ASHRAE 55 adaptive (80 %), natural ventilation, upper limit on the felt temperature (heat index: humidity counts)</small></figcaption>${daySvg(D.detail)}</figure>` : ""}
            <p class="hint">Average humidity ${num1(a.rh_pct, 0)}%. ${esc(L.elevation_m != null ? `Site ${num1(L.elevation_m, 0)} m above sea level. ` : "")}Climate figures are ERA5 reanalysis on a grid of about 25 km: on hilly or coastal sites the rain and the highs can differ from the nearest weather station.</p></section>`;
        } else h += '<section class="glass rn-card"><h3 class="rn-h">Climate</h3><p class="hint">Monthly climate was not available for this place.</p></section>';
        if (wr && wr.sectors) h += `<section class="glass rn-card"><h3 class="rn-h">${ic("automate")}Wind <small>${esc(wr.convention || "blowing from")}</small></h3><div class="st-sunrow"><div class="st-fig st-wind">${windSvg(wr)}</div>
          <div class="st-sunside"><p>Prevailing: <b>${esc(wr.prevailing ? wr.prevailing.name : "–")}</b>${wr.prevailing ? ` (${num1(wr.prevailing.pct, 0)}% of hours)` : ""}<br><small>Calm ${num1(wr.calm_pct, 0)}% · mean speed ${num1(wr.mean_speed_ms_10m)} m/s at 10 m</small></p>
            <p class="hint">${Object.entries(wr.prevailing_by_season || {}).map(([s, v]) => `${esc(s)}: ${esc(v.name)} ${num1(v.pct_of_season, 0)}%`).join(" · ")}</p>
            <p class="st-leg">${(wr.bins_ms || []).map((b, i) => `<span><i class="wr-${i}"></i>${esc(b)} m/s</span>`).join("")}</p></div></div></section>`;
        if (D.detail && D.detail.wind_seasons) h += `<section class="glass rn-card"><h3 class="rn-h">${ic("automate")}Wind by season <small>direction it blows from, share of the season's hours</small></h3>${seasonRoses(D)}</section>`;
        if (D.detail && D.detail.facades) h += `<section class="glass rn-card"><h3 class="rn-h">${ic("building")}Each facade <small>sun, shading, glass and walls for this climate</small></h3>${facTable(D)}</section>`;
        if (D.detail && D.detail.sun) h += `<section class="glass rn-card"><h3 class="rn-h">${ic("sun")}Sunrise, sunset and the noon sun <small>21st of each month, local time UTC${L.utc_offset_h >= 0 ? "+" : ""}${esc(L.utc_offset_h)}</small></h3>${sunTable(D.detail)}</section>`;
        if (D.recommendations && D.recommendations.length) h += `<section class="glass rn-card"><h3 class="rn-h">${ic("leaf")}What this means for the design</h3><ul class="st-recs">${D.recommendations.map((r) => `<li><b>${esc(cap(r.topic))}</b> ${esc(r.text)}</li>`).join("")}</ul></section>`;
        if (D.forecast && D.forecast.daily && D.forecast.daily.time) { const f = D.forecast.daily, mx = f.temperature_2m_max || [], mn = f.temperature_2m_min || [];
          h += `<section class="glass rn-card"><h3 class="rn-h">Next days</h3><div class="st-fc">${f.time.slice(0, 7).map((t, i) => `<span><b>${esc(new Date(t + "T12:00").toLocaleDateString(undefined, { weekday: "short" }))}</b>${num1(mx[i], 0)}° <small>${num1(mn[i], 0)}°</small></span>`).join("")}</div></section>`; }
        h += `<section class="st-src"><p class="hint">${(D.sources || []).map((s) => `${esc(s.name)}${s.licence ? " (" + esc(s.licence) + ")" : ""}`).join(" · ")}</p></section>`;
        out.innerHTML = h;
      };
      const fillForm = (D) => { const f = sq(".st-form"); if (!D) return; const set = (n, v) => { if (f.elements[n] && v != null) f.elements[n].value = v; };
        set("query", D.location && D.location.lat != null ? `${fmt6(D.location.lat)}, ${fmt6(D.location.lon)}` : D.query); set("floor", D.height && D.height.floor); set("facing_deg", D.height && D.height.facing_deg); set("radius_m", D.height && D.height.radius_m); };
      const withLoc = () => { const L = (S.d && S.d.location) || null; return L ? { lat: L.lat, lon: L.lon } : null; };
      const plotBack = (D) => { const p = D && D.plot; if (!p || !p.latlon || p.latlon.length < 3) return; M.pts = p.latlon.map((x) => [+x[0], +x[1]]); M.drawing = false; const f = sq(".st-form").elements;
        if (p.setbacks_m) { f.sb_front.value = p.setbacks_m.front; f.sb_rear.value = p.setbacks_m.rear; f.sb_side.value = p.setbacks_m.side; }
        if (M.map) { plotDraw(); if (p.front_rule === "chosen on the map") f.front_edge.value = String(p.front_edge); } };
      stLoad = async () => { await initMap(); if (S.d || S.busy) return; const r = await rpc("site_last"); if (r.ok && r.data) { S.d = r.data; dispatchEvent(new CustomEvent("aai-site", { detail: S.d })); fillForm(S.d); if (M.map && S.d.location && S.d.location.lat != null) setPin(S.d.location.lat, S.d.location.lon, true); plotBack(S.d); draw(); say2(`Saved lookup from ${(r.data.generated_utc || "").slice(0, 10)}. Press Look up to refresh.`); } };
      sq(".st-addr").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); hits(); } });
      sq('[name="query"]').addEventListener("input", (e) => { const sp = parseSpot(e.target.value); if (sp && M.map) { const v = e.target.value; setPin(sp.lat, sp.lon, true); e.target.value = v; say2(`Read as ${fmt6(sp.lat)}, ${fmt6(sp.lon)}: the pin is there. Press Look up the site.`); } });
      sq(".st-form").addEventListener("submit", async (e) => {
        e.preventDefault();
        if (S.busy) return;
        const f = e.target.elements, spot = parseSpot(f.query.value), a = { floor: +f.floor.value || 0, radius_m: +f.radius_m.value, roof_area_m2: +f.roof_area_m2.value || 100 };
        if (spot) { a.lat = spot.lat; a.lon = spot.lon; } else a.query = f.query.value.trim();
        if (!spot && !a.query) { say2("Type a place first, for example Mumbai, or click the map.", true); return; }
        if (f.height_m.value !== "") a.height_m = +f.height_m.value;
        if (f.facing_deg.value !== "") a.facing_deg = +f.facing_deg.value;
        if (f.refresh.checked) a.refresh = true;
        if (M.pts.length >= 3) { a.plot = M.pts.map((p) => [+p[0].toFixed(7), +p[1].toFixed(7)]); if (f.front_edge.value !== "") a.front_edge = +f.front_edge.value;
          a.setbacks_m = { front: +f.sb_front.value || 0, rear: +f.sb_rear.value || 0, side: +f.sb_side.value || 0 }; }
        S.busy = true;
        const b = sq(".st-go");
        b.disabled = true;
        b.textContent = "Looking up…";
        say2("Reading the map, the climate and the sun for this place. The first lookup can take up to 90 seconds; the same place later takes a second or two.");
        const r = await rpc("site_lookup", a);
        S.busy = false;
        b.disabled = false;
        b.textContent = "Look up the site";
        say(r);
        if (!r.ok || !r.data) { say2(`${r.text || "The lookup did not work."}${S.d ? ` The last saved lookup (${(S.d.location || {}).name || ""},${(S.d.generated_utc || "").slice(0, 10)}) is still shown below.` : " Check the internet and try again; places looked up before open from the saved copy."}`, true); return; }
        S.d = r.data;
        dispatchEvent(new CustomEvent("aai-site", { detail: S.d }));
        S.sun = null;
        if (M.map && S.d.location && S.d.location.lat != null) setPin(S.d.location.lat, S.d.location.lon, true);
        plotBack(S.d);
        say2(r.text || "Done.");
        draw();
        sq(".st-out").scrollIntoView({ block: "start", behavior: calm() ? "auto" : "smooth" });
      });
      st.addEventListener("click", async (e) => {
        const b = e.target.closest("button");
        if (!b) return;
        if (b.classList.contains("st-addr-go")) return hits();
        if (b.classList.contains("st-hit")) { const x = sq(".st-hits")._list[+b.dataset.i]; sq(".st-hits").hidden = true; setPin(+x.lat, +x.lon, true); say2(`${x.display_name}. Pin placed: drag it to the exact spot, then press Look up the site.`); return; }
        if (b.classList.contains("st-plot")) { if (!M.map) return; M.drawing = !M.drawing; if (!M.drawing && M.pts.length >= 3) { const c = M.pts.reduce((s, p) => [s[0] + p[0] / M.pts.length, s[1] + p[1] / M.pts.length], [0, 0]); setPin(c[0], c[1]); } plotDraw(); return; }
        if (b.classList.contains("st-plot-clear")) { M.pts = []; M.drawing = false; plotDraw(); return; }
        if (b.classList.contains("st-map")) { const a = Object.assign({ provider: b.dataset.p }, withLoc() || {}); if (!a.lat) { const f = sq(".st-form").elements; const m = /^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*$/.exec(f.query.value); if (m) { a.lat = +m[1]; a.lon = +m[2]; } else { say2("Look up the site first, then open the map.", true); return; } }
          const r = await rpc("site_open_map", a); say(r); say2(r.ok ? "Map opened in your browser." : r.text, !r.ok); return; }
        const o = sq(".st-out");
        if (b.classList.contains("st-sunat")) {
          const d = o.querySelector('[name="sdate"]').value, t = o.querySelector('[name="stime"]').value, a = Object.assign({ date: d, time: t }, withLoc() || {});
          const r = await rpc("site_sun", a);
          if (!r.ok) { say2(r.text || "Could not work out the sun.", true); return; }
          S.sun = Object.assign({ date: d, time: t }, r.data);
          draw();
          return;
        }
        if (b.classList.contains("st-apply")) {
          const d = o.querySelector('[name="sdate"]').value, t = o.querySelector('[name="stime"]').value, n = +o.querySelector('[name="north"]').value || 0;
          S.north = n;
          b.disabled = true;
          const align = b.classList.contains("st-align"), r = await rpc("site_apply_sun", align ? { align_plot: true, date: d, time: t, show_shadows: true } : { north_angle: n, date: d, time: t, show_shadows: true });
          b.disabled = false;
          say(r);
          const x = r.data || {}, su = x.sketchup_sun, cs = x.computed_sun, df = x.difference_deg;
          if (r.ok) { S.north = Math.round(x.north_angle * 10) / 10; S.check = su ? `SketchUp's sun ${d} ${t}: ${num1(su.altitude_deg, 1)}° high, from ${num1(su.azimuth_deg, 1)}°${cs ? ` · worked out here: ${num1(cs.altitude_deg, 1)}°, ${num1(cs.azimuth_deg, 1)}° (difference ${num1(df.altitude, 1)}° / ${num1(df.azimuth, 1)}°)` : ""}${x.aligned_to_plot ? ` · north turned to ${num1(x.north_angle, 1)}° so door ${x.aligned_to_plot.door} faces the plot front` : ""}` : ""; S.sun = cs ? Object.assign({ date: d, time: t }, cs) : S.sun; draw(); }
          say2(r.ok ? `Shadows in SketchUp now follow ${d} ${t} at this site (north ${num1(x.north_angle, 1)}°). Undo with Ctrl+Z.` : r.text, !r.ok);
        }
      });
    }

    // ---- Live simulation on the Site page: sim_report, sim_sun_set, sim_shadow_study (needs a built house and a site lookup)
    if (st) {
      const T = { rep: null, sort: {} };
      const tile = (v, l, sub) => `<div class="st-tile"><b>${v}</b><span>${esc(l)}</span>${sub ? `<small>${sub}</small>` : ""}</div>`;
      const box = el("section", "glass rn-card st-sim", `<h3 class="rn-h">${ic("sliders")}Live simulation <small>daylight, ventilation, areas and rules for this house on this site</small></h3>
        <div class="row wrap"><button type="button" class="primary sm-run">Run the simulation</button>
          <label class="inline">Sun at <input type="date" class="sm-date" value="${new Date().toISOString().slice(0, 10)}"></label><label class="inline"><input type="time" class="sm-time" value="12:00"></label>
          <button type="button" class="sm-sun">Set the sun in SketchUp</button><button type="button" class="sm-shadow">Shadow study (images)</button></div>
        <p class="sm-say hint" role="status" aria-live="polite">Look up the site first, then run the simulation.</p><div class="sm-out"></div><div class="sm-shots"></div>`);
      st.appendChild(box);
      const bq = (s) => box.querySelector(s);
      const msg = (t, bad) => { const p = bq(".sm-say"); p.textContent = t || ""; p.classList.toggle("err", !!bad); };
      const rows = (r) => (r.rooms || []).map((x) => { const dl = x.daylight || {}, vt = x.ventilation || {}, sun = dl.direct_sun_h || {}, ws = x.windows || [], o = [...new Set(ws.map((w) => w.orientation).filter(Boolean))].join(" "), wind = [...new Set(ws.map((w) => w.wind).filter(Boolean))].join(" / ");
        return [x.name, x.storey, x.area_m2, dl.applies === false ? "–" : dl.glazing_to_floor != null ? Math.round(dl.glazing_to_floor * 100) + "%" : "–", o || "–", sun["21 Mar"], sun["21 Jun"], sun["21 Dec"], dl.applies === false ? "–" : `${dl.score} ${dl.grade || ""}`,
                vt.applies === false ? "–" : vt.openable_to_floor != null ? Math.round(vt.openable_to_floor * 100) + "%" : "–", vt.cross_ventilation === true ? "yes" : vt.cross_ventilation === false ? "no" : "–", wind || "–"]; });
      const HEAD = ["Room", "Floor", "m²", "Glazing", "Faces", "Sun h 21 Mar", "21 Jun", "21 Dec", "Daylight", "Openable", "Cross vent.", "Wind"];
      const drawRep = () => {
        const r = T.rep, out = bq(".sm-out");
        if (!r) { out.innerHTML = ""; return; }
        const h = r.house || {}, a = r.areas || {}, s = r.summary || {};
        const data = rows(r), k = T.sort.col;
        if (k != null) data.sort((x, y) => T.sort.dir * (typeof x[k] === "number" && typeof y[k] === "number" ? x[k] - y[k] : String(x[k]).localeCompare(String(y[k]), undefined, { numeric: true })));
        out.innerHTML = `<div class="st-tiles">${tile(esc(cap(s.status || "")), "overall", `${s.fail || 0} fail · ${s.warn || 0} warn · ${s.pass || 0} pass`)}${tile(num1(a.carpet_m2, 0) + " m²", "carpet", num1(a.carpet_ft2, 0) + " sq ft")}${tile(num1(a.built_up_m2, 0) + " m²", "built-up", num1(a.built_up_ft2, 0) + " sq ft")}${tile(h.daylight_mean_score != null ? num1(h.daylight_mean_score, 0) : "–", "mean daylight score", `${h.daylight_pass || 0} of ${h.habitable_rooms || 0} rooms pass`)}${tile(h.glazing_to_carpet != null ? num1(h.glazing_to_carpet * 100, 0) + "%" : "–", "glazing to carpet", h.cross_ventilated != null ? `${h.cross_ventilated} cross-ventilated` : "")}</div>
          <div class="rd-tbl"><table class="rd-tab"><thead><tr>${HEAD.map((x, i) => `<th><button type="button" class="link" data-col="${i}" aria-sort="${T.sort.col === i ? (T.sort.dir > 0 ? "ascending" : "descending") : "none"}">${esc(x)}</button></th>`).join("")}</tr></thead><tbody>${data.map((x) => `<tr>${x.map((c) => `<td>${esc(c == null ? "" : typeof c === "number" ? +c.toFixed(1) : c)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>
          ${(r.issues || []).length ? `<h4 class="sm-h">Rules</h4><ul class="sm-issues">${r.issues.map((i) => `<li class="sm-${esc(i.status)}"><b>${esc(i.status === "fail" ? "Fail" : "Warn")}</b> ${esc(i.room || i.scope || "")}: ${esc(i.message)}${i.fix ? `<small>Fix: ${esc(i.fix)}</small>` : ""}${i.source ? `<small>${esc(i.source)}</small>` : ""}</li>`).join("")}</ul>` : '<p class="hint">No rule failed or warned.</p>'}
          ${(r.notes || []).map((n) => `<p class="hint">${esc(n)}</p>`).join("")}`;
      };
      box.addEventListener("click", async (e) => {
        const b = e.target.closest("button");
        if (!b) return;
        if (b.dataset.col != null) { const c = +b.dataset.col; T.sort = { col: c, dir: T.sort.col === c ? -T.sort.dir : 1 }; return drawRep(); }
        if (b.classList.contains("sm-run")) { b.disabled = true; msg("Reading the windows, rooms and site…"); const r = await rpc("sim_report", {}); b.disabled = false; say(r); msg(r.text, !r.ok); T.rep = r.ok ? r.data : null; return drawRep(); }
        if (b.classList.contains("sm-sun")) { b.disabled = true; const r = await rpc("sim_sun_set", { date: bq(".sm-date").value, time: bq(".sm-time").value, show_shadows: true }); b.disabled = false; say(r); return msg(r.ok ? `${r.text || "Sun set"}${r.data && r.data.altitude_deg != null ? ` · ${num1(r.data.altitude_deg)}° high, ${num1(r.data.compass_azimuth_deg, 0)}°` : ""}` : r.text, !r.ok); }
        if (b.classList.contains("sm-shadow")) {
          b.disabled = true; msg("Taking the shadow pictures: 3 dates, 9 am to 5 pm. This takes a minute.");
          const r = await rpc("sim_shadow_study", { mode: "images", width: 640 });
          b.disabled = false; say(r); msg(r.text, !r.ok);
          const shots = (r.data && r.data.shots) || [];
          bq(".sm-shots").innerHTML = shots.length ? `<div class="sm-grid">${shots.map((s) => `<figure class="rd-fig">${s.image ? `<img src="${esc(fileUrl(s.image))}" alt="Shadows ${esc(s.date)} ${esc(s.time)}">` : '<div class="rd-nopic">Night</div>'}<figcaption>${esc(s.date)} ${esc(s.time)}<br><small>${s.above_horizon === false ? "sun below the horizon" : num1(s.sun_altitude_deg, 0) + "° high"}</small></figcaption></figure>`).join("")}</div>${r.data.folder ? `<p class="hint">Saved in ${esc(r.data.folder)}</p>` : ""}` : "";
        }
      });
    }

    // ---- Climate sheets on the Site page: climate_sheets_list, climate_sheets_build, climate_sheets_spec_from_prompt, climate_sheets_open
    if (st) {
      const SHEET = [["climate", "Climate data"], ["sunpath", "Sun path"], ["shadows", "Shadows"], ["ventilation", "Ventilation and airflow"], ["daylight", "Daylight"], ["section", "Sun section"], ["axon", "Axonometric"], ["site", "Site analysis"], ["envsection", "Sun, light and air in section"], ["shading", "Shading strategy"], ["timeline", "Shadows hour by hour"], ["charts", "Charts of everything"]];
      const VER = [["rendered", "Rendered"], ["cad", "AutoCAD"], ["custom", "Custom"]];
      const C = { ver: "cad", ids: new Set(SHEET.map((x) => x[0])), storey: "all", paper: "A1", spec: {}, built: [], dir: "", busy: false, loaded: false };
      const box = el("section", "glass rn-card st-sheets", `<h3 class="rn-h">${ic("document")}Climate sheets <small>twelve analysis drawings of this house on this site</small></h3>
        <div class="seg sh-ver" role="group" aria-label="Sheet version">${VER.map(([k, l]) => `<button type="button" data-ver="${k}" aria-pressed="${k === C.ver ? "true" : "false"}">${l}</button>`).join("")}</div>
        <fieldset class="rn-rooms sh-ids"><legend>Sheets</legend>${SHEET.map(([k, l]) => `<label class="inline"><input type="checkbox" data-id="${k}" checked> ${l}</label>`).join("")}</fieldset>
        <div class="grid st-grid"><label>Paper<select class="sh-paper">${optHtml(["A1", "A2", "A3"].map((x) => [x, x]), "A1")}</select></label><label>Storey<select class="sh-storey">${optHtml([["first", "Lowest storey only"], ["all", "Every storey"]], "all")}</select></label></div>
        <div class="sh-custom" hidden><div class="grid st-grid">
          <label>Look<select data-k="base">${optHtml([["", "Default"], ["cad", "Black and white"], ["rendered", "Colour"]], "")}</select></label>
          <label>Orientation<select data-k="orientation">${optHtml([["", "Landscape"], ["portrait", "Portrait"]], "")}</select></label>
          <label>Scale<select data-k="scale" data-num="1">${optHtml([["", "Fit the page"], [50, "1:50"], [100, "1:100"], [200, "1:200"], [300, "1:300"], [500, "1:500"]], "")}</select></label>
          <label>Line weight <small>0.3 to 3</small><input type="number" data-k="line_weight" data-num="1" min="0.3" max="3" step="0.1" placeholder="1"></label>
          <label>Text size <small>0.6 to 2</small><input type="number" data-k="text_scale" data-num="1" min="0.6" max="2" step="0.1" placeholder="1"></label>
          <label>Chajja depth (mm)<input type="number" data-k="overhang_mm" data-num="1" min="0" max="1500" step="50" placeholder="600"></label>
          <label>Sun colour<input type="color" data-k="colors.sun" value="#ffb000"></label><label>Shadow colour<input type="color" data-k="colors.shadow" value="#445066"></label>
          <label>Airflow colour<input type="color" data-k="airflow.color" value="#1f7fd1"></label><label>Airflow width <small>0.3 to 4</small><input type="number" data-k="airflow.width" data-num="1" min="0.3" max="4" step="0.1" placeholder="1"></label>
          <label>Arrow<select data-k="airflow.arrow">${optHtml([["", "Default"], ["filled", "Filled"], ["open", "Open"]], "")}</select></label>
          <label class="inline"><input type="checkbox" data-k="labels" data-bool="1" checked> Labels</label><label class="inline"><input type="checkbox" data-k="show.monsoon_wind" data-bool="1"> Monsoon wind panel</label></div>
          <div class="row"><input class="sh-prompt" maxlength="600" placeholder="Ask AI to change the sheets, e.g. make the airflow arrows blue and thicker, A2 landscape" aria-label="Ask AI to change the sheets"><button type="button" class="sh-ask">Ask AI</button></div>
          <p class="sh-changes hint" role="status"></p><pre class="sh-json" aria-label="Current options"></pre></div>
        <div class="row wrap"><button type="button" class="primary sh-build">Build the sheets</button><button type="button" class="sh-all">Build all three versions</button></div>
        <p class="sh-say hint" role="status" aria-live="polite"></p><div class="sh-out"></div><p class="hint">An indicative planning study, not a code-compliance certificate.</p>`);
      st.appendChild(box);
      const bq = (s) => box.querySelector(s);
      const say3 = (t, bad) => { const p = bq(".sh-say"); p.textContent = t || ""; p.classList.toggle("err", !!bad); };
      const setp = (o, path, v) => { const ks = path.split("."); let c = o; ks.slice(0, -1).forEach((k) => { c = c[k] = c[k] || {}; }); if (v === "" || v == null || (typeof v === "number" && !Number.isFinite(v))) delete c[ks[ks.length - 1]]; else c[ks[ks.length - 1]] = v; };
      const jsonShow = () => { bq(".sh-json").textContent = JSON.stringify(C.spec, null, 1); };
      const syncForm = () => bq(".sh-custom").querySelectorAll("[data-k]").forEach((x) => { let v = C.spec; x.dataset.k.split(".").forEach((k) => { v = v == null ? v : v[k]; }); if (x.type === "checkbox") x.checked = v == null ? x.dataset.k === "labels" : !!v; else if (v != null) x.value = v; });
      const specNow = () => (C.ver === "custom" ? Object.assign({}, C.spec, { paper: C.paper }) : { paper: C.paper });
      const outDraw = () => {
        const list = C.built.filter((b) => b.version === C.ver);
        bq(".sh-out").innerHTML = list.length ? `<div class="sm-grid sh-grid">${list.map((b, i) => { const f = b.files || {}, img = fileUrl(f.png);
          return `<figure class="rd-fig">${img ? `<img src="${esc(img)}" alt="${esc(b.title)}">` : '<div class="rd-nopic">No preview</div>'}<figcaption><b>${esc(b.sheet_no || "")} ${esc(b.title || b.sheet)}</b><br>${["pdf", "svg", "dxf"].filter((k) => f[k]).map((k) => `<button type="button" class="link sh-open" data-p="${esc(f[k])}">Open ${k.toUpperCase()}</button>`).join(" ")}</figcaption></figure>`; }).join("")}</div>${C.dir ? `<button type="button" class="link sh-open" data-p="${esc(C.dir)}">Open folder</button>` : ""}` : '<p class="hint">Nothing built in this version yet.</p>';
      };
      const build = async (versions) => {
        if (C.busy) return;
        const sheets = [...C.ids];
        if (!sheets.length) return say3("Tick at least one sheet.", true);
        C.busy = true;
        box.querySelectorAll(".sh-build, .sh-all").forEach((b) => { b.disabled = true; });
        say3("Building the sheets. This takes about a minute for each version.");
        const r = await rpc("climate_sheets_build", { version: versions, sheets: sheets.length === SHEET.length ? "all" : sheets, spec: specNow(), storey: C.storey });
        C.busy = false;
        box.querySelectorAll(".sh-build, .sh-all").forEach((b) => { b.disabled = false; });
        say(r);
        const d = r.data || {};
        say3(`${r.text || ""}${(d.warnings || []).length ? " " + d.warnings.join(" ") : ""}`.trim(), !r.ok);
        if (r.ok) { C.built = (d.built || []).concat(C.built.filter((o) => !(d.built || []).some((n) => n.sheet === o.sheet && n.version === o.version))); C.dir = d.dir || C.dir; if (versions !== "all" && versions !== C.ver) { C.ver = versions; } outDraw(); }
      };
      box.addEventListener("click", async (e) => {
        const b = e.target.closest("button");
        if (!b) return;
        if (b.dataset.ver) { C.ver = b.dataset.ver; box.querySelectorAll("[data-ver]").forEach((x) => x.setAttribute("aria-pressed", x.dataset.ver === C.ver ? "true" : "false")); bq(".sh-custom").hidden = C.ver !== "custom"; jsonShow(); return outDraw(); }
        if (b.classList.contains("sh-build")) return build(C.ver);
        if (b.classList.contains("sh-all")) return build("all");
        if (b.classList.contains("sh-open")) { const r = await rpc("open_file", { path: b.dataset.p }); say(r); return say3(r.ok ? r.text : r.text || "Could not open it", !r.ok); }
        if (b.classList.contains("sh-ask")) {
          const t = bq(".sh-prompt").value.trim();
          if (!t) return;
          b.disabled = true;
          const r = await rpc("climate_sheets_spec_from_prompt", { prompt: t, spec: C.spec });
          b.disabled = false;
          say(r);
          if (!r.ok || !r.data) return say3(r.text || "The options could not be read.", true);
          C.spec = r.data.spec || C.spec;
          if (C.spec.paper) { C.paper = C.spec.paper; bq(".sh-paper").value = C.paper; }
          syncForm(); jsonShow();
          bq(".sh-changes").textContent = `${(r.data.changes || []).join("; ") || "No change."}${r.data.via ? ` (read by ${r.data.via})` : ""}`;
        }
      });
      box.addEventListener("change", (e) => {
        const t = e.target;
        if (t.dataset.id) { if (t.checked) C.ids.add(t.dataset.id); else C.ids.delete(t.dataset.id); return; }
        if (t.classList.contains("sh-paper")) { C.paper = t.value; return; }
        if (t.classList.contains("sh-storey")) { C.storey = t.value; return; }
        if (t.dataset.k) { setp(C.spec, t.dataset.k, t.type === "checkbox" ? t.checked : t.dataset.num ? (t.value === "" ? "" : +t.value) : t.value); jsonShow(); }
      });
      hooks.push(async (t) => {
        if (t !== "site" || C.loaded) return;
        C.loaded = true;
        const r = await rpc("climate_sheets_list");
        const last = r.ok && r.data && r.data.last;
        if (last) { C.built = last.built || []; C.dir = last.dir || ""; }
        jsonShow(); outDraw();
      });
      jsonShow(); outDraw();
    }

    // ---- Building layers on the Home model view: layers_list, layers_toggle, layers_isolate, layers_select, layers_show_all, layers_regenerate
    const stage = $(".home .stage");
    let lyLoad = () => {};
    if (stage) {
      const Y = { d: null, open: false, busy: false };
      const dock = el("div", "ly-dock", `<button type="button" class="ly-btn" aria-expanded="false" aria-controls="ly-panel" title="Show, hide, isolate and rebuild the building's layers">${ic("layers")}<span>Layers</span></button>
        <div id="ly-panel" class="ly-panel glass" role="group" aria-label="Building layers" hidden><div class="ly-list"></div><p class="ly-say hint" role="status" aria-live="polite"></p>
          <div class="row wrap"><button type="button" class="ly-all">Show all</button><button type="button" class="ly-ref link">Refresh</button></div></div>`);
      stage.appendChild(dock);
      const lq = (s) => dock.querySelector(s);
      const lsay = (t, bad) => { const p = lq(".ly-say"); p.textContent = t || ""; p.classList.toggle("err", !!bad); };
      const lyDraw = () => {
        const D = Y.d, list = lq(".ly-list");
        if (!D) { list.innerHTML = ""; return; }
        list.innerHTML = D.layers.map((l) => { const iso = D.isolated === l.layer;
          return `<div class="ly-row${l.visible ? "" : " off"}${iso ? " iso" : ""}" data-l="${esc(l.layer)}"><button type="button" class="ly-eye" aria-pressed="${l.visible ? "true" : "false"}" aria-label="${l.visible ? "Hide" : "Show"} ${esc(l.label)}" title="${l.visible ? "Hide" : "Show"}">${ic(l.visible ? "eye" : "eyeoff")}</button>
            <span class="ly-name">${esc(l.label)}<small>${l.visible_count}/${l.count}</small></span>
            <button type="button" class="ly-iso" aria-pressed="${iso ? "true" : "false"}" aria-label="Show only ${esc(l.label)}" title="Show only this layer">${ic("solo")}</button>
            <button type="button" class="ly-sel" aria-label="Select ${esc(l.label)} in SketchUp" title="Select its parts">${ic("pick")}</button>
            ${l.regenerate ? `<button type="button" class="ly-regen" aria-label="Rebuild ${esc(l.label)}" title="Rebuild this layer from the stored design">${ic("regen")}</button>` : `<span class="ly-regen ly-na" title="${esc(l.regenerate_note || "Changed from the plan, not rebuilt here")}"></span>`}</div>`; }).join("");
        lq(".ly-all").disabled = !D.isolated && D.layers.every((l) => l.visible);
      };
      const load = async () => {
        const r = await rpc("layers_list");
        if (!r.ok || !r.data) { Y.d = null; lyDraw(); lsay(r.text || "Build the house first.", false); return; }
        Y.d = r.data;
        lsay(r.text || "");
        lyDraw();
      };
      lyLoad = () => { if (Y.open) load(); };
      lq(".ly-btn").addEventListener("click", (e) => { Y.open = lq(".ly-panel").hidden; lq(".ly-panel").hidden = !Y.open; e.currentTarget.setAttribute("aria-expanded", Y.open ? "true" : "false"); if (Y.open) load(); });
      dock.addEventListener("click", async (e) => {
        const b = e.target.closest("button");
        if (!b || Y.busy) return;
        if (b.classList.contains("ly-ref")) return load();
        const row = b.closest(".ly-row"), key = row && row.dataset.l, L = Y.d && Y.d.layers.find((x) => x.layer === key);
        let r;
        Y.busy = true;
        dock.classList.add("busy");
        if (b.classList.contains("ly-all")) r = await rpc("layers_show_all");
        else if (b.classList.contains("ly-eye")) r = await rpc("layers_toggle", { layer: key, visible: !L.visible });
        else if (b.classList.contains("ly-iso")) r = Y.d.isolated === key ? await rpc("layers_show_all") : await rpc("layers_isolate", { layer: key });
        else if (b.classList.contains("ly-sel")) r = await rpc("layers_select", { layer: key });
        else if (b.classList.contains("ly-regen")) { lsay(`Rebuilding ${L.label.toLowerCase()}…`); r = await rpc("layers_regenerate", { layer: key }); }
        Y.busy = false;
        dock.classList.remove("busy");
        if (!r) return;
        say(r);
        lsay(r.text, !r.ok);
        if (!b.classList.contains("ly-sel")) await load2(r);
      });
      const load2 = async (r) => { const t = r && r.text; await load(); if (t) lsay(t, r && !r.ok); };
    }

    // ---- Drawings: room drawings and schedules (drawings_rooms, drawings_space_section, drawings_room_elevations, drawings_room_ceiling,
    //      drawings_room_plan, drawings_room_sheet, schedules_finish, schedules_doors_windows, schedules_furniture)
    const rd = $("#roomdraw-root");
    let rdLoad = () => {};
    if (rd) {
      const D = { rooms: null, sort: {} };
      const BTN = [["drawings_space_section", "Sections"], ["drawings_room_elevations", "Elevations"], ["drawings_room_ceiling", "Ceiling and floor plan"], ["drawings_room_plan", "Floor plan"], ["drawings_room_sheet", "Sheet (A1)"]];
      const MBTN = [["model_drawing_set", "Full set"], ["model_elevations", "4 elevations"], ["model_section", "Section"], ["model_plan", "Plan"]];
      const SCH = [["schedules_finish", "Finishes"], ["schedules_doors_windows", "Doors and windows"], ["schedules_furniture", "Furniture"]];
      rd.className = "rd";
      rd.innerHTML = `<section class="glass rn-card"><h3 class="rn-h">${ic("layout")}Room drawings <small>section, elevations, plans and sheet, made from the model</small></h3>
          <div class="row wrap"><label class="rd-room">Room<select class="rd-pick"><option value="">The room selected in SketchUp</option></select></label>
            <label class="inline"><input type="checkbox" class="rd-pdf"> Also write a PDF</label><button type="button" class="link rd-reload">Reload rooms</button></div>
          <div class="row wrap rd-btns">${BTN.map(([a, l]) => `<button type="button" data-a="${a}"${a === "drawings_room_sheet" ? ' class="primary"' : ""}>${l}</button>`).join("")}</div>
          <h3 class="rn-h">${ic("layout")}Any model <small>elevations, sections and plans of the selected groups, or the whole model when nothing is selected; a selected edge is the section line</small></h3>
          <div class="row wrap rd-btns">${MBTN.map(([a, l]) => `<button type="button" data-a="${a}"${a === "model_drawing_set" ? ' class="primary"' : ""}>${l}</button>`).join("")}</div>
          <h3 class="rn-h">${ic("doc")}Schedules</h3>
          <div class="row wrap"><label class="inline"><input type="checkbox" class="rd-all"> Whole house</label>${SCH.map(([a, l]) => `<button type="button" data-s="${a}">${l}</button>`).join("")}</div>
          <p class="rd-say hint" role="status" aria-live="polite"></p></section>
        <section class="glass rn-card rd-out" hidden></section>`;
      const q = (s) => rd.querySelector(s);
      const sayR = (t, bad) => { const p = q(".rd-say"); p.textContent = t || ""; p.classList.toggle("err", !!bad); };
      const roomArg = () => { const v = q(".rd-pick").value; return v ? { room_id: v } : {}; };
      rdLoad = async () => {
        const r = await rpc("drawings_rooms");
        const rooms = r.ok && r.data && r.data.rooms ? r.data.rooms : [];
        D.rooms = rooms;
        const cur = q(".rd-pick").value;
        q(".rd-pick").innerHTML = '<option value="">The room selected in SketchUp</option>' + rooms.map((x) => `<option value="${esc(x.id)}">${esc(x.name)} · ${esc(x.storey || "")} · ${num1(x.area_m2)} m²</option>`).join("");
        q(".rd-pick").value = rooms.some((x) => x.id === cur) ? cur : "";
        if (!r.ok) sayR(r.text || "Build a house first: drawings are made per room.", false);
      };
      const links = (f) => Object.entries(f || {}).filter(([k, v]) => v && /^(svg|dxf|pdf)$/.test(k)).map(([k, v]) => `<button type="button" class="link rd-open" data-open="${esc(v)}">Open ${k.toUpperCase()}</button>`).join(" ");
      const fig = (title, scale, files, png) => { const img = fileUrl((files && (files.png || files.svg)) || png); /* the drawing itself, not the SketchUp scene picture (that one can be empty, e.g. a south elevation) */ return `<figure class="rd-fig">${img ? `<img src="${esc(img)}" alt="${esc(title)}" loading="lazy">` : '<div class="rd-nopic">No preview</div>'}<figcaption><b>${esc(title)}</b>${scale ? ` <small>${esc(scale)}</small>` : ""}<br>${links(files)}</figcaption></figure>`; };
      const figs = (d) => {
        const out = [];
        (d.drawings || []).forEach((s) => out.push(fig(s.name, s.scale, s.files, s.scene && s.scene.png)));
        (d.sections || []).forEach((s) => out.push(fig(s.name, s.scale, s.files, s.scene && s.scene.png)));
        (d.elevations || []).forEach((s) => out.push(fig(s.name, s.scale, s.files, (d.scenes || []).find((x) => x.scene && x.scene.indexOf("Elevation") > -1 && x.scene.endsWith(typeof s.wall === "number" ? "wall " + s.wall : " - " + ({ N: "North", E: "East", S: "South", W: "West" }[s.wall] || s.wall) + " wall"))?.png)));
        [d.ceiling_plan, d.floor_plan].forEach((s) => { if (s) out.push(fig(s.name, s.scale, s.files, (d.scenes || []).find((x) => x.scene && x.scene.indexOf(s.name.split(" ")[0]) > -1)?.png)); });
        if (d.files) out.push(fig("Sheet", d.scale ? "1:" + String(d.scale).replace("1:", "") : "", d.files, d.files.png));
        return out;
      };
      const sortRows = (key, rows, col) => { const s = D.sort[key] = D.sort[key] && D.sort[key].col === col ? { col, dir: -D.sort[key].dir } : { col, dir: 1 };
        return rows.slice().sort((a, b) => { const x = a[col], y = b[col], n = typeof x === "number" && typeof y === "number"; return s.dir * (n ? x - y : String(x == null ? "" : x).localeCompare(String(y == null ? "" : y), undefined, { numeric: true })); }); };
      const table = (key, head, rows, host) => {
        const draw = (list) => { const s = D.sort[key]; host.innerHTML = `<table class="rd-tab"><thead><tr>${head.map((h, i) => `<th><button type="button" class="link" data-col="${i}" aria-sort="${s && s.col === i ? (s.dir > 0 ? "ascending" : "descending") : "none"}">${esc(h)}</button></th>`).join("")}</tr></thead>
          <tbody>${list.map((r) => `<tr>${r.map((c) => `<td>${esc(c == null ? "" : typeof c === "number" ? +c.toFixed(2) : typeof c === "object" ? JSON.stringify(c) : c)}</td>`).join("")}</tr>`).join("")}</tbody></table>`; };
        draw(rows);
        host.onclick = (e) => { const b = e.target.closest("[data-col]"); if (!b) return; const sorted = sortRows(key, rows, +b.dataset.col); rows = sorted; draw(rows); };
      };
      const schedule = (a, d, host) => {
        let head, rows;
        if (a === "schedules_finish") { head = ["Room", "Surface", "Finish", "Material", "Area m²"]; rows = d.table || []; }
        else if (a === "schedules_doors_windows") { const o = d.openings || []; head = ["Ref", "Type", "Room", "Leads to", "Width mm", "Height mm", "Sill mm", "Head mm", "Style", "Side"]; rows = o.map((x) => [x.ref, x.kind || x.type, x.room, x.leads_to || x.to, x.width_mm, x.height_mm, x.sill_mm, x.head_mm, x.style || x.family, x.exterior === true ? "exterior" : x.exterior === false ? "interior" : x.side]); if (!rows.length && d.table) rows = d.table; }
        else { const it = d.items || []; head = ["Item", "Type", "W mm", "D mm", "H mm", "Materials", "Boards"]; rows = it.map((x) => [x.name, x.type || x.kind, x.width_mm, x.depth_mm, x.height_mm, Array.isArray(x.materials) ? x.materials.join(", ") : x.materials, x.boards]); if (!rows.length && d.table) rows = d.table; }
        if (!rows.length) { host.innerHTML = '<p class="hint">Nothing to list here.</p>'; return; }
        table(a, head, rows, host);
      };
      const run = async (b, a, schedulePart) => {
        const arg = Object.assign({}, schedulePart ? (q(".rd-all").checked ? { all: true } : roomArg()) : a.startsWith("model_") ? {} : roomArg());
        if (!schedulePart && q(".rd-pdf").checked) arg.pdf = true;
        b.disabled = true;
        sayR("Working… drawings read the real model and can take a moment.");
        const r = await rpc(a, arg);
        b.disabled = false;
        say(r);
        sayR(r.text, !r.ok);
        const out = q(".rd-out");
        if (!r.ok || !r.data) { out.hidden = true; return; }
        out.hidden = false;
        if (schedulePart) { out.innerHTML = `<h3 class="rn-h">${esc(SCH.find((x) => x[0] === a)[1])}</h3><div class="rd-tbl"></div>${r.data.csv ? `<p class="hint">Also saved as a CSV next to the drawings.</p>` : ""}`; schedule(a, r.data, out.querySelector(".rd-tbl")); }
        else {
          const f = figs(r.data), extra = (r.data.scenes || []).filter((s) => s.png).length;
          out.innerHTML = `<h3 class="rn-h">${esc((r.data.room && r.data.room.name) || r.data.scope || "Room")} <small>${BTN.concat(MBTN).find((x) => x[0] === a)[1]}</small></h3><div class="rd-figs">${f.join("") || '<p class="hint">Done. The drawings are in the SketchUp scenes.</p>'}</div>${r.data.dir ? `<p class="hint">Saved in ${esc(r.data.dir)}${extra ? ` · ${extra} SketchUp scene(s) added` : ""}</p>` : ""}${r.data.schedules ? '<div class="rd-tbl"></div>' : ""}`;
        }
        out.scrollIntoView({ block: "nearest", behavior: calm() ? "auto" : "smooth" });
      };
      rd.addEventListener("click", (e) => {
        const b = e.target.closest("button");
        if (!b) return;
        if (b.classList.contains("rd-reload")) return rdLoad();
        if (b.dataset.open) return rpc("open_file", { path: b.dataset.open }).then((r) => { sayR(r.text, !r.ok); if (!r.ok) say(r); }); // the panel cannot open a file: SketchUp's open_file hands it to Windows
        if (b.dataset.a) return run(b, b.dataset.a, false);
        if (b.dataset.s) return run(b, b.dataset.s, true);
      });
    }

    // ---- CAD drawings (on the Drawings screen): cad_wardrobe_sheets, cad_feature_walls, cad_interior_sheets, cad_plan_audit, cad_ceiling_halo,
    //      cad_block_library. Editable DXF + SVG sheets with PNG previews, drawn from the built house; sheets open through open_file.
    const cdr = $("#cad-root");
    let cadLoad = () => {};
    if (cdr) {
      const TOOLS = [
        ["cad_wardrobe_sheets", "Wardrobe sheets", "Elevations, plan, sections and 1:5 details of the bedroom wardrobe"],
        ["cad_feature_walls", "Feature walls and ceilings", "Headboard and TV wall elevations, wall panel section and false-ceiling plan of each bedroom and living room"],
        ["cad_interior_sheets", "Kitchen and bath interiors", "Kitchen and bathroom elevations, toilet detail, section and ceiling plan"],
        ["cad_plan_audit", "Plan audit", "Checks this plan against the design rules and lists what fails"],
        ["cad_ceiling_halo", "Halo ceiling set", "The 22-sheet halo-tiers false-ceiling drawing set (a fixed 4877 x 4572 mm room)"]
      ];
      cdr.className = "rd cd";
      cdr.innerHTML = `<section class="glass rn-card"><h3 class="rn-h">${ic("layout")}CAD drawings <small>editable DXF and SVG sheets drawn from this house</small></h3>
          <div class="cd-tools">${TOOLS.map(([a, l, h]) => `<div class="cd-tool" data-tool="${a}"><div class="row wrap"><button type="button" class="primary" data-cad="${a}">${l}</button><progress class="cd-prog" max="1" value="0" hidden></progress><span class="hint cd-state"></span></div><p class="hint">${h}</p></div>`).join("")}</div>
          <p class="cd-ctx hint"></p><p class="cd-say hint" role="status" aria-live="polite"></p></section>
        <div class="cd-out"></div>`;
      const cq = (s) => cdr.querySelector(s);
      const sayC = (t, bad) => { const p = cq(".cd-say"); p.textContent = t || ""; p.classList.toggle("err", !!bad); };
      const cLinks = (s) => [["png", "PNG"], ["pdf", "PDF"], ["svg", "SVG"], ["dxf", "DXF"]].filter(([k]) => s[k]).map(([k, l]) => `<button type="button" class="link rd-open" data-open="${esc(s[k])}">Open ${l}</button>`).join(" ");
      const cFig = (s) => { const img = fileUrl(s.png || s.svg); return `<figure class="rd-fig">${img ? `<img src="${esc(img)}" alt="${esc(s.title || s.name)}" loading="lazy">` : '<div class="rd-nopic">No preview</div>'}<figcaption><b>${esc(s.title || s.name)}</b>${s.scale ? ` <small>1:${esc(s.scale)}</small>` : ""}<br>${cLinks(s)}</figcaption></figure>`; };
      const cShow = (tool, d) => {
        const label = (TOOLS.find((t) => t[0] === tool) || [0, tool])[1];
        let host = cdr.querySelector(`.cd-res[data-tool="${tool}"]`);
        if (!host) { host = document.createElement("section"); host.className = "glass rn-card cd-res"; host.dataset.tool = tool; cq(".cd-out").appendChild(host); }
        const sheets = (d.sheets || []).filter((s) => !/^superhatch/.test(s.name));
        const rep = d.report;
        let body = "";
        if (rep) {
          const rows = Object.entries(rep.by_rule || {}).map(([r, n]) => `<tr><td>${esc(r)}</td><td>${n}</td></tr>`).join("");
          const per = Object.values(rep.per_plan || {})[0];
          const list = Array.isArray(per) ? per.map((x) => `<li>${esc(x.subject)}: ${esc(x.rule)}${x.measured != null ? ` (is ${esc(x.measured)}, needs ${esc(x.required)})` : ""}</li>`).join("") : "";
          body = `<p><b>${rep.total_fails}</b> failing check${rep.total_fails === 1 ? "" : "s"}.</p>${rows ? `<table class="rd-tab"><thead><tr><th>Rule</th><th>Fails</th></tr></thead><tbody>${rows}</tbody></table>` : ""}${list ? `<ul>${list}</ul>` : ""}<p class="hint">${esc(rep.caveat || "")}</p>${(d.files || []).filter((f) => /\.json$/.test(f)).map((f) => `<button type="button" class="link rd-open" data-open="${esc(f)}">Open report</button>`).join("")}`;
        } else body = `<div class="rd-figs">${sheets.map(cFig).join("") || '<p class="hint">Nothing was drawn.</p>'}</div>`;
        const notes = [].concat(d.notes || [], d.warnings || []);
        host.innerHTML = `<h3 class="rn-h">${esc(label)} <small>${sheets.length ? sheets.length + " sheet" + (sheets.length === 1 ? "" : "s") : ""}${d.rooms ? " · " + esc(d.rooms.join(", ")) : ""}</small></h3>${body}${notes.length ? `<p class="hint">${notes.map(esc).join("<br>")}</p>` : ""}${d.dir ? `<p class="hint">Saved in ${esc(d.dir)}</p>` : ""}`;
      };
      window.cadProgress = (tool, p, msg) => {
        const t = cdr.querySelector(`.cd-tool[data-tool="${tool}"]`);
        if (!t) return;
        const pg = t.querySelector(".cd-prog");
        pg.hidden = false;
        pg.value = p;
        t.querySelector(".cd-state").textContent = msg || "";
      };
      cadLoad = async () => {
        const r = await rpc("cad_block_library");
        const d = r.ok && r.data ? r.data : null;
        if (!d) { cq(".cd-ctx").textContent = r.text || "Build a house first: the drawings are made from its rooms."; return; }
        const lib = d.library;
        cq(".cd-ctx").textContent = `${d.wardrobe ? "Wardrobe sheets use: " + d.wardrobe.source + " (" + d.wardrobe.width_mm + " x " + d.wardrobe.height_mm + " x " + d.wardrobe.depth_mm + " mm). " : ""}${lib ? lib.message : ""}`;
        Object.entries(d.last || {}).forEach(([tool, v]) => { if (TOOLS.some((t) => t[0] === tool) && !cdr.querySelector(`.cd-res[data-tool="${tool}"]`)) cShow(tool, v); });
      };
      const runCad = async (b, tool) => {
        const t = b.closest(".cd-tool");
        b.disabled = true;
        t.querySelector(".cd-prog").hidden = false;
        t.querySelector(".cd-prog").value = 0;
        sayC("Working… the sheets are drawn from the real rooms of this house; the picture previews take a few seconds each.");
        const r = await rpc(tool, {});
        b.disabled = false;
        t.querySelector(".cd-prog").hidden = true;
        t.querySelector(".cd-state").textContent = r.ok ? "Done" : "";
        say(r);
        sayC(r.text, !r.ok);
        if (r.ok && r.data) cShow(tool, r.data);
      };
      cdr.addEventListener("click", (e) => {
        const b = e.target.closest("button");
        if (!b) return;
        if (b.dataset.open) return rpc("open_file", { path: b.dataset.open }).then((r) => { sayC(r.text, !r.ok); if (!r.ok) say(r); });
        if (b.dataset.cad) return runCad(b, b.dataset.cad);
      });
    }

    // ---- Present: how the model is shown (present_style, present_restore, present_views, present_room_axon_sheet,
    //      present_furniture_sheet, present_board). Pictures and sheets open through open_file.
    const pr = $("#present-root");
    let prLoad = () => {};
    if (pr) {
      const STY = [["clean_white", "Clean white"], ["linework", "Linework"], ["presentation", "Presentation"], ["dark_studio", "Dark studio"]];
      const KIND = [["dollhouse", "Dollhouse axonometric"], ["plan", "Top-down plan"], ["cutaway", "Room cut-aways"], ["eye", "Eye-level views"]];
      pr.className = "pr";
      pr.innerHTML = `<section class="glass rn-card"><h3 class="rn-h">${ic("layout")}Style <small>how SketchUp draws the model; applied to every new house</small></h3>
          <div class="row wrap pr-chips" role="group" aria-label="Style">${STY.map(([k, l]) => `<button type="button" class="pr-chip" data-style="${k}" aria-pressed="false">${l}</button>`).join("")}<button type="button" class="link pr-restore" hidden>Restore my style</button></div>
          <p class="hint pr-sty-say" role="status"></p></section>
        <section class="glass rn-card"><h3 class="rn-h">${ic("layout")}Presentation views <small>SketchUp scenes and 4K pictures</small></h3>
          <div class="row wrap">${KIND.map(([k, l]) => `<label class="inline"><input type="checkbox" class="pr-kind" value="${k}" checked> ${l}</label>`).join("")}</div>
          <div class="row wrap"><label>Rooms <select class="pr-rooms"><option value="">Main rooms</option></select></label><button type="button" class="primary pr-views">Create views</button></div></section>
        <section class="glass rn-card"><h3 class="rn-h">${ic("doc")}Sheets <small>SVG, PNG and PDF</small></h3>
          <div class="row wrap"><label>Room <select class="pr-room"><option value="">Selected room (or the main bedroom)</option></select></label>
            <button type="button" data-sheet="present_room_axon_sheet">Labelled room section</button><button type="button" data-sheet="present_board">Elevations + views board</button></div>
          <div class="row wrap"><label>Furniture <input type="text" class="pr-obj" maxlength="80" placeholder="the selected piece, or a name: dining table"></label><button type="button" data-sheet="present_furniture_sheet">Furniture detail sheet</button></div></section>
        <p class="pr-say hint" role="status" aria-live="polite"></p>
        <section class="glass rn-card pr-out" hidden></section>`;
      const q = (s) => pr.querySelector(s);
      const sayP = (t, bad) => { const p = q(".pr-say"); p.textContent = t || ""; p.classList.toggle("err", !!bad); };
      const syncStyle = (d) => {
        if (!d) return;
        pr.querySelectorAll("[data-style]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.style === d.current ? "true" : "false"));
        q(".pr-restore").hidden = !d.has_previous;
        const cur = STY.find((x) => x[0] === d.current);
        q(".pr-sty-say").textContent = cur ? `Now: ${cur[1]}${d.ambient_occlusion ? " · ambient occlusion on" : ""}` : "Your own SketchUp style";
      };
      prLoad = async () => {
        const [s, r] = await Promise.all([rpc("present_style", { variant: "status" }), rpc("drawings_rooms")]);
        if (s.ok) syncStyle(s.data);
        const rooms = r.ok && r.data && r.data.rooms ? r.data.rooms : [];
        const opts = rooms.map((x) => `<option value="${esc(x.id)}">${esc(x.name)} · ${num1(x.area_m2)} m²</option>`).join("");
        [".pr-rooms", ".pr-room"].forEach((c) => { const sel = q(c), cur = sel.value, first = sel.options[0].outerHTML; sel.innerHTML = first + opts; sel.value = rooms.some((x) => x.id === cur) ? cur : ""; });
        if (!r.ok) sayP(r.text || "Build a house first: views and sheets are made from it.", false);
      };
      const stamp = () => `?v=${Date.now()}`; // the same file names are written again: never show a cached picture
      const opens = (files) => Object.entries(files || {}).filter(([k, v]) => v && /^(png|pdf|svg)$/.test(k)).map(([k, v]) => `<button type="button" class="link" data-open="${esc(v)}">Open ${k.toUpperCase()}</button>`).join(" ");
      const fig = (title, png, files) => `<figure class="rd-fig pr-fig">${png ? `<img src="${esc(fileUrl(png) + stamp())}" alt="${esc(title)}" loading="lazy">` : '<div class="rd-nopic">No picture</div>'}<figcaption><b>${esc(title)}</b><br>${opens(files || { png })}</figcaption></figure>`;
      const show = (a, d) => {
        const out = q(".pr-out");
        const figs = a === "present_views" ? (d.images || []).filter((i) => i.ok).map((i) => fig(i.name, i.png)) : [fig((d.room && d.room.name) || d.piece || "Sheet", d.files && d.files.png, d.files)];
        out.hidden = false;
        out.innerHTML = `<h3 class="rn-h">${a === "present_views" ? "Views" : "Sheet"}</h3><div class="rd-figs pr-figs">${figs.join("")}</div>${d.dir ? `<p class="hint">Saved in ${esc(d.dir)}${d.scenes && d.scenes.length ? ` · ${d.scenes.length} SketchUp scenes (AI Present - …)` : ""}</p>` : ""}`;
        out.scrollIntoView({ block: "nearest", behavior: calm() ? "auto" : "smooth" });
      };
      const run = async (b, a, args) => {
        b.disabled = true;
        sayP("Working: 4K pictures and sheets take a minute or two…", false);
        const r = await rpc(a, args);
        b.disabled = false;
        say(r);
        sayP(r.text, !r.ok);
        if (r.ok && r.data) show(a, r.data);
        if (a === "present_views") prLoad();
      };
      pr.addEventListener("click", async (e) => {
        const b = e.target.closest("button");
        if (!b) return;
        if (b.dataset.open) { const r = await rpc("open_file", { path: b.dataset.open }); return sayP(r.text, !r.ok); }
        if (b.dataset.style || b.classList.contains("pr-restore")) {
          const r = b.dataset.style ? await rpc("present_style", { variant: b.dataset.style }) : await rpc("present_restore", {});
          sayP(r.text, !r.ok);
          if (r.ok) syncStyle(r.data);
          return;
        }
        if (b.classList.contains("pr-views")) {
          const kinds = [...pr.querySelectorAll(".pr-kind:checked")].map((x) => x.value);
          if (!kinds.length) return sayP("Tick at least one kind of view.", true);
          const v = q(".pr-rooms").value;
          return run(b, "present_views", Object.assign({ kinds }, v ? { rooms: [v] } : {}));
        }
        if (b.dataset.sheet) {
          const a = b.dataset.sheet, args = {};
          if (a === "present_furniture_sheet") { const o = q(".pr-obj").value.trim(); if (o) args.object = o; }
          else { const v = q(".pr-room").value; if (v) args.room_id = v; }
          return run(b, a, args);
        }
      });
    }

    // ---- AI keys: one field. A pasted key is enough: the provider, its models and the check are worked out by the engine side
    //      (ai_providers connect: ai/key_connect.py). A model or base URL override is edited by hand in ai_providers.json;
    //      the cross-check buttons move into this dialog.
    (function aiKeys() {
      const src = $("#ai-connections");
      const bar2 = $("header .row-tight");
      if (!src || !bar2) return;
      Object.assign(I, { key: "M15.5 8.5a3.5 3.5 0 1 0-3.3 3.5L5 19.2V21h2v-2h2v-2h2l1.4-1.4a3.5 3.5 0 0 0 3.1-7.1zM16 9.3h.01" });
      const dlg = el("div", "overlay", `<div class="dialog ak-dialog" role="dialog" aria-modal="true" aria-labelledby="ak-title"><h2 id="ak-title">AI keys</h2>
        <p class="hint">Paste a key from Google Gemini, OpenAI, Anthropic Claude, OpenRouter or Groq. ARCHITECT AI finds the service from the key, checks it with one small call and picks the best model itself. Paste another key to add another service.</p>
        <form class="ak-add row"><input type="password" class="ak-key" placeholder="Paste your API key" aria-label="API key" autocomplete="off" spellcheck="false"><button type="submit" class="primary ak-save">Save</button></form>
        <p class="ak-msg hint" role="status" aria-live="polite"></p>
        <ul class="ak-list" aria-label="Connected AI"></ul>
        <p class="hint ak-consent">A plan, a photo or a render goes to a cloud AI only for the cross-check, critique and image-edit steps that need one. Keys are saved on this computer only, as plain text in ai_providers.json in the ArchitectAI folder, and are never shown again.</p>
        <div class="ak-more"></div>
        <div class="row end"><button type="button" class="primary ak-close">Done</button></div></div>`);
      dlg.hidden = true;
      const more = dlg.querySelector(".ak-more");
      [...src.children].forEach((c) => { if (c.tagName !== "SUMMARY") more.appendChild(c); }); // the cross-check block
      src.remove();
      document.body.appendChild(dlg);
      const msg = dlg.querySelector(".ak-msg"), keyIn = dlg.querySelector(".ak-key"), saveB = dlg.querySelector(".ak-save");
      const list = () => {
        const ps = ((Command && Command.providers) || []).filter((x) => x.kind === "local" || x.key_set);
        dlg.querySelector(".ak-list").innerHTML = ps.map((x) => `<li><span><b>${esc(x.kind === "local" ? "Local AI (this computer)" : x.label)}</b><small>${esc(x.kind === "local" ? (x.configured ? "Runs here: nothing leaves this computer" : "Not running") : [x.model, x.image_model].filter(Boolean).join(" · ") || "connected")}</small></span>` +
          (x.kind === "local" ? '<span class="ak-st" data-on="1">On</span>' : `<button type="button" class="link danger ak-rm" data-kind="${esc(x.kind)}">Remove</button>`) + "</li>").join("");
      };
      const b = el("button", "link ak-btn", `${ic("key")}AI keys`);
      b.type = "button";
      b.title = "Connect Gemini, OpenAI, Claude, OpenRouter or Groq with one pasted key";
      bar2.prepend(b);
      const close = () => { dlg.hidden = true; keyIn.value = ""; b.focus(); };
      b.addEventListener("click", async () => { dlg.hidden = false; msg.textContent = ""; await Command.providersLoad(); list(); keyIn.focus(); });
      dlg.querySelector(".ak-close").addEventListener("click", close);
      dlg.addEventListener("pointerdown", (e) => { if (e.target === dlg) close(); });
      dlg.addEventListener("keydown", (e) => { if (e.key === "Escape") close(); });
      dlg.querySelector(".ak-add").addEventListener("submit", async (e) => {
        e.preventDefault();
        const key = keyIn.value.trim();
        if (!key) { msg.textContent = "Paste a key first."; return; }
        saveB.disabled = true;
        msg.classList.remove("err");
        msg.textContent = "Checking the key…";
        const r = await App.call("ai_providers", { connect: true, key });
        keyIn.value = ""; // never kept in the page, whatever the answer
        saveB.disabled = false;
        msg.textContent = r.text || (r.ok ? "Connected" : "The key could not be checked");
        msg.classList.toggle("err", !r.ok);
        if (r.data && r.data.providers) await Command.providersLoad({ ok: true, data: r.data });
        list();
      });
      dlg.querySelector(".ak-list").addEventListener("click", async (e) => {
        const rm = e.target.closest(".ak-rm");
        if (!rm) return;
        rm.disabled = true;
        const r = await App.call("ai_providers", { set: true, clear: true, kind: rm.dataset.kind });
        msg.classList.toggle("err", !r.ok);
        msg.textContent = r.ok ? "Removed: that key is deleted from this computer." : r.text;
        if (r.ok) await Command.providersLoad({ ok: true, data: r.data });
        list();
      });
    })();

    hooks.push((t) => {
      if (t === "library") showAssets(); else closeDrawer();
      if (t === "drawings") { rdLoad(); cadLoad(); }
      if (t === "present") prLoad();
      if (t === "render") rnLoad();
      if (t === "site") stLoad();
      if (t === "dashboard") lyLoad();
      if (t === "roomgen") rrLoad();
      if (t === "inspector") { ipLoad(); lookSet("status"); } else closePicker();
      if (t === "presets") plLoad(); else closePreset();
      if (t === "floorplan") fpLoad(); else closeFly();
    });
    lookSet("status");
  })();

  // -- one place that follows the open tab
  let lastTab;
  const tabChanged = () => {
    const now = openTab();
    if (now === lastTab) return;
    lastTab = now;
    body.dataset.tab = now || "";
    modeSync(now);
    railSync(now);
    sb.querySelector(".sb-work").textContent = "Workspace: " + (modeNow ? modeNow[1] : navLabel(now));
    hooks.forEach((f) => f(now));
  };
  new MutationObserver(tabChanged).observe(nav, { attributes: true, attributeFilter: ["class"], subtree: true });
  if (openTab() === "architecture") navBtn("dashboard").click(); // the panel opens on Home (the page's built-in first tab was Floor plan)
  tabChanged();
  redraw();
  shoot();
})();
$("#nav-all").addEventListener("click", () => Navigator.show({}));
$("#nav-list").addEventListener("click", (e) => {
  const b = e.target.closest("button[data-floor]");
  if (b) Navigator.show({ floor: b.dataset.floor, room: b.dataset.room || "", zoom: !!b.dataset.zoom });
});

// ---- Workspace control: distraction-free mode, expandable model view, slim strip while modelling, and the owner's own
// arrangement of the right column and the rail (hide / reorder), kept on this computer (localStorage, guarded).
(function workspace() {
  const KEY = "aai-layout";
  const DEF = { hide: [], order: ["copilot", "flow", "concepts", "analysis", "timeline"], rail: [], strip: false, zen: false, big: false };
  const read = () => { try { return Object.assign({}, DEF, JSON.parse(localStorage.getItem(KEY) || "{}")); } catch (e) { return Object.assign({}, DEF); } };
  const write = () => { try { localStorage.setItem(KEY, JSON.stringify(S)); } catch (e) { /* storage blocked: the arrangement lasts for this session */ } };
  const S = read();
  const CARDS = { copilot: [".copilot", "AI Spatial Copilot"], flow: [".flowcard", "AI Detail Flow"], concepts: [".dc", "Design Concepts"], analysis: [".analysis", "Live Analysis"], timeline: [".timeline", "Project Timeline"] };
  const body = document.body;
  const esc2 = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const apply = () => {
    body.classList.toggle("zen", !!S.zen);
    body.classList.toggle("big", !!S.big);
    S.order = DEF.order.filter((k) => S.order.includes(k)).length === DEF.order.length ? S.order : DEF.order;
    S.order.forEach((k, i) => { const n = document.querySelector(CARDS[k][0]); if (n) { n.style.order = String(i); n.hidden = S.hide.includes(k); } });
    document.querySelectorAll(".rail button[data-rail]").forEach((b) => { b.hidden = S.rail.includes(b.dataset.rail) && b.dataset.rail !== "home"; });
    const side = document.querySelector(".side");
    if (side) side.hidden = S.hide.includes("copilot") && S.hide.includes("flow");
  };
  // SketchUp keeps the slim-strip option (it acts on it); the page sends it only when the owner flips it, and takes it back otherwise
  const tellRuby = async (flip) => {
    const args = { screen_w: window.screen.availWidth, screen_h: window.screen.availHeight, mode: Store.get("aai-size") || "half" };
    if (flip) args.strip = !!S.strip;
    const r = await App.call("workspace", args);
    if (r.ok && r.data && typeof r.data.strip === "boolean") {
      S.strip = r.data.strip;
      const box = document.querySelector('input[data-k="strip"]');
      if (box) box.checked = S.strip;
    }
  };
  // the floating restore pill (distraction-free) and the slim strip
  const pill = document.createElement("button");
  pill.type = "button";
  pill.id = "zen-pill";
  pill.textContent = "Restore panels";
  pill.addEventListener("click", () => { S.zen = false; write(); apply(); sync(); });
  const stripBar = document.createElement("div");
  stripBar.id = "strip-bar";
  stripBar.innerHTML = '<button type="button" title="Bring the panel back">Panel</button>';
  stripBar.firstChild.addEventListener("click", () => { try { App.call("workspace", { restore: true, screen_w: window.screen.availWidth, screen_h: window.screen.availHeight, mode: localStorage.getItem("aai-size") || "half" }); } catch (e) { body.classList.remove("strip"); } });
  body.append(pill, stripBar);
  App.strip = (on) => body.classList.toggle("strip", !!on);

  const btn = document.createElement("button");
  btn.type = "button";
  btn.className = "link layout-btn";
  btn.id = "layout-btn";
  btn.textContent = "Layout";
  btn.title = "Arrange the workspace: distraction-free, bigger model view, which cards and rail items show";
  btn.setAttribute("aria-haspopup", "dialog");
  btn.setAttribute("aria-expanded", "false");
  const bar = document.querySelector("header .row-tight");
  if (bar) bar.prepend(btn);
  const pop = document.createElement("div");
  pop.className = "layout-pop glass";
  pop.setAttribute("role", "dialog");
  pop.setAttribute("aria-label", "Workspace layout");
  pop.hidden = true;
  body.appendChild(pop);
  const sync = () => {
    pop.innerHTML = `<label class="inline"><input type="checkbox" data-k="zen"${S.zen ? " checked" : ""}> Distraction-free (hide the rail, copilot and status bar)</label>
      <label class="inline"><input type="checkbox" data-k="big"${S.big ? " checked" : ""}> Bigger model view on Home</label>
      <label class="inline"><input type="checkbox" data-k="strip"${S.strip ? " checked" : ""}> Slim strip while I draw or modify in SketchUp</label>
      <h4>Right column and bottom cards</h4>
      <ul class="lp-list">${S.order.map((k, i) => `<li><label class="inline"><input type="checkbox" data-card="${k}"${S.hide.includes(k) ? "" : " checked"}> ${esc2(CARDS[k][1])}</label>
        <span><button type="button" data-up="${i}" aria-label="Move ${esc2(CARDS[k][1])} up"${i ? "" : " disabled"}>↑</button><button type="button" data-down="${i}" aria-label="Move ${esc2(CARDS[k][1])} down"${i < S.order.length - 1 ? "" : " disabled"}>↓</button></span></li>`).join("")}</ul>
      <h4>Rail items</h4>
      <div class="lp-rail">${[...document.querySelectorAll(".rail button[data-rail]")].filter((b) => b.dataset.rail !== "home").map((b) => `<label class="inline"><input type="checkbox" data-rail="${esc2(b.dataset.rail)}"${S.rail.includes(b.dataset.rail) ? "" : " checked"}> ${esc2(b.textContent.trim())}</label>`).join("")}</div>
      <div class="row end"><button type="button" data-reset>Reset layout</button><button type="button" class="primary" data-close>Done</button></div>`;
  };
  pop.addEventListener("change", (e) => {
    const t = e.target;
    if (t.dataset.k) { S[t.dataset.k] = t.checked; if (t.dataset.k === "strip") tellRuby(true); }
    else if (t.dataset.card) S.hide = t.checked ? S.hide.filter((x) => x !== t.dataset.card) : S.hide.concat(t.dataset.card);
    else if (t.dataset.rail) S.rail = t.checked ? S.rail.filter((x) => x !== t.dataset.rail) : S.rail.concat(t.dataset.rail);
    write();
    apply();
    if (t.dataset.k === "zen" && S.zen) pop.hidden = true;
  });
  pop.addEventListener("click", (e) => {
    const t = e.target, up = t.dataset && t.dataset.up, down = t.dataset && t.dataset.down;
    if (up !== undefined || down !== undefined) {
      const i = +(up !== undefined ? up : down), j = up !== undefined ? i - 1 : i + 1;
      [S.order[i], S.order[j]] = [S.order[j], S.order[i]];
      write(); apply(); sync();
    } else if (t.hasAttribute && t.hasAttribute("data-reset")) { Object.assign(S, JSON.parse(JSON.stringify(DEF)), { strip: S.strip }); write(); apply(); sync(); }
    else if (t.hasAttribute && t.hasAttribute("data-close")) { pop.hidden = true; btn.setAttribute("aria-expanded", "false"); btn.focus(); }
  });
  btn.addEventListener("click", () => { pop.hidden = !pop.hidden; btn.setAttribute("aria-expanded", pop.hidden ? "false" : "true"); if (!pop.hidden) sync(); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !pop.hidden) { pop.hidden = true; btn.setAttribute("aria-expanded", "false"); btn.focus(); } });
  // the cards are built when the page starts: apply the saved arrangement once they exist
  setTimeout(() => { apply(); tellRuby(); }, 600);
})();

// Liquid glass: in each menu one glass pill glides to the open item (stretching as it travels), and a soft light
// follows the pointer. Visual only: the menus' own buttons, ids and handlers are untouched.
(() => {
  const still = matchMedia("(prefers-reduced-motion: reduce)");
  const HOSTS = [["nav", "button.active"], [".modes", "button[aria-current]"], [".rail", "button[aria-current]"], [".subtabs", "button[aria-current]"]];
  const last = new WeakMap();
  const place = (host, sel) => {
    const b = host.querySelector(":scope > " + sel);
    if (!b || !host.getClientRects().length) { if (host.classList.contains("lq-on")) host.classList.remove("lq-on"); last.delete(host); return; }
    if (!host.classList.contains("lq-on")) host.classList.add("lq-on"); // only on change: the observer below sees every write
    let pill = host.querySelector(":scope > .lq-pill");
    if (!pill) { pill = document.createElement("i"); pill.className = "lq-pill"; pill.setAttribute("aria-hidden", "true"); host.prepend(pill); }
    if (b.offsetParent !== host) return;
    const r = { x: b.offsetLeft, y: b.offsetTop, w: b.offsetWidth, h: b.offsetHeight };
    const at = (q) => ({ transform: `translate(${q.x}px, ${q.y}px)`, width: q.w + "px", height: q.h + "px" });
    pill.style.borderRadius = getComputedStyle(b).borderRadius;
    Object.assign(pill.style, at(r));
    const p = last.get(host);
    last.set(host, r);
    if (!p || still.matches || !pill.animate || (p.x === r.x && p.y === r.y && p.w === r.w)) return;
    const dx = r.x - p.x, dy = r.y - p.y, across = Math.abs(dx) > Math.abs(dy);
    const mid = at({ x: p.x + dx * 0.55, y: p.y + dy * 0.55,
                     w: across ? Math.max(p.w, r.w) + Math.min(Math.abs(dx), r.w) * 0.4 : r.w,
                     h: across ? r.h : Math.max(p.h, r.h) + Math.min(Math.abs(dy), r.h) * 0.4 });
    pill.animate([at(p), { ...mid, offset: 0.5 }, at(r)], { duration: 520, easing: "cubic-bezier(.16, 1, .3, 1)" });
  };
  let queued = 0;
  const all = () => { queued = 0; HOSTS.forEach(([q, sel]) => document.querySelectorAll(q).forEach((h) => place(h, sel))); };
  const soon = () => { if (!queued) queued = requestAnimationFrame(all); };
  const pillNode = (n) => n.classList && n.classList.contains("lq-pill");
  const ours = (r) => r.type === "childList" ? [...r.addedNodes, ...r.removedNodes].every(pillNode)
    : pillNode(r.target) || (r.attributeName === "class" && r.target.matches && r.target.matches("nav, .modes, .rail, .subtabs"));
  new MutationObserver((recs) => { if (recs.some((r) => !ours(r))) soon(); })
    .observe(document.body, { subtree: true, childList: true, attributes: true, attributeFilter: ["class", "aria-current", "hidden"] });
  addEventListener("resize", soon);
  soon();
  if (matchMedia("(pointer: fine)").matches) {
    const light = document.createElement("div");
    light.className = "glass-light";
    light.setAttribute("aria-hidden", "true");
    const grid = document.createElement("div"); // the drafting grid the light reveals; its own layer, so moving it restyles nothing else
    grid.className = "glass-grid";
    grid.setAttribute("aria-hidden", "true");
    document.body.append(light, grid);
    let raf = 0, x = 0, yy = 0;
    addEventListener("pointermove", (e) => {
      x = e.clientX; yy = e.clientY;
      if (!raf) raf = requestAnimationFrame(() => {
        raf = 0; light.style.transform = `translate3d(${x}px, ${yy}px, 0)`;
        grid.style.setProperty("--gx", x + "px"); grid.style.setProperty("--gy", yy + "px");
        light.classList.add("on"); grid.classList.add("on");
      });
    }, { passive: true });
    document.documentElement.addEventListener("pointerleave", () => { light.classList.remove("on"); grid.classList.remove("on"); });
  }
})();

// Daylight glass: the light moving through the panel follows the local time of day (dawn rose, day white, golden
// hour amber, night blue), so the studio feels like the room it sits in. Checked every 5 minutes; visual only.
(() => {
  const SUN = [[0, "110 135 225"], [5, "110 135 225"], [6.5, "245 170 150"], [8.5, "190 210 255"], [16, "190 210 255"],
               [18, "255 184 107"], [19.5, "150 140 230"], [21, "110 135 225"], [24, "110 135 225"]];
  const mix = (a, b, f) => a.split(" ").map((v, i) => Math.round(+v + (b.split(" ")[i] - v) * f)).join(" ");
  const tick = () => {
    const d = new Date(), h = d.getHours() + d.getMinutes() / 60;
    const i = SUN.findIndex(([t]) => t > h), [t0, c0] = SUN[i - 1], [t1, c1] = SUN[i];
    document.documentElement.style.setProperty("--sun", mix(c0, c1, (h - t0) / (t1 - t0)));
  };
  tick(); setInterval(tick, 300000);
})();

// Play: the glass answers the hand. A light ring where a button is pressed; cards lean toward the pointer with the light
// sliding over them; main buttons lean toward a near cursor; a wave of light when a job finishes, a red pulse when one
// fails. Visual only; off for reduced motion, and the leaning only for a fine pointer (mouse or pen).
(() => {
  const still = matchMedia("(prefers-reduced-motion: reduce)");
  const fine = matchMedia("(pointer: fine)");
  const fx = (cls, setup, ms) => { const n = document.createElement("i"); n.className = cls; n.setAttribute("aria-hidden", "true"); setup && setup(n); document.body.appendChild(n); setTimeout(() => n.remove(), ms); };

  addEventListener("pointerdown", (e) => {
    if (still.matches || !e.target.closest || !e.target.closest("button:not(:disabled), .mode, [role=button]")) return;
    fx("lq-ripple", (n) => n.style.setProperty("--at", `translate(${e.clientX}px, ${e.clientY}px)`), 750);
  }, { passive: true });

  const TILT = ".card, .concept-card, .deck .glass";
  let card = null, magnet = null, raf = 0, px = 0, py = 0;
  const leave = (c) => { c.classList.remove("lq-live"); c.style.removeProperty("--rx"); c.style.removeProperty("--ry"); };
  const frame = () => {
    raf = 0;
    if (card) {
      const r = card.getBoundingClientRect(), x = (px - r.left) / r.width, y = (py - r.top) / r.height;
      const k = Math.min(4, 900 / Math.max(r.width, r.height)); // big panels lean less
      card.style.setProperty("--ry", ((x - 0.5) * 2 * k).toFixed(2) + "deg");
      card.style.setProperty("--rx", ((0.5 - y) * 2 * k).toFixed(2) + "deg");
      card.style.setProperty("--hx", (x * 100).toFixed(1) + "%");
      card.style.setProperty("--hy", (y * 100).toFixed(1) + "%");
    }
    if (magnet) {
      const r = magnet.getBoundingClientRect(), dx = px - (r.left + r.width / 2), dy = py - (r.top + r.height / 2);
      const near = Math.abs(dx) < r.width / 2 + 36 && Math.abs(dy) < r.height / 2 + 28;
      magnet.style.translate = near ? `${(dx * 0.12).toFixed(1)}px ${(dy * 0.18).toFixed(1)}px` : "";
      if (!near) magnet = null;
    }
  };
  addEventListener("pointermove", (e) => {
    if (still.matches || !fine.matches) return;
    px = e.clientX; py = e.clientY;
    const t = e.target.closest ? e.target : null;
    const c = t && t.closest(TILT);
    if (c !== card) {
      if (card) leave(card);
      card = c;
      if (card) card.classList.add("lq-tilt", "lq-live");
    }
    const m = t && t.closest("button.primary:not(:disabled)");
    if (m && m !== magnet) { if (magnet) magnet.style.translate = ""; magnet = m; }
    if (!raf) raf = requestAnimationFrame(frame);
  }, { passive: true });
  document.documentElement.addEventListener("pointerleave", () => { if (card) leave(card); card = null; if (magnet) magnet.style.translate = ""; magnet = null; });

  // jobs: SketchUp says whether each one finished or failed as its row leaves the status bar (no answer = finished)
  const done0 = App.jobDone;
  App.jobDone = function (id, ok) {
    const r = done0.apply(this, arguments);
    if (!still.matches) {
      if (ok === false) { const f = document.querySelector("footer, .statusbar"); if (f) { f.classList.remove("lq-fail"); void f.offsetWidth; f.classList.add("lq-fail"); } }
      else fx("lq-wave", null, 1400);
    }
    return r;
  };
})();

// Ctrl+K glass search: type a few letters to find any tab, section or button, Enter to go there. It opens the tab and
// section and highlights the button; it never presses it, so nothing changes the model without the owner's own click.
(() => {
  const cleanText = (n) => (n.textContent || "").replace(/\s+/g, " ").trim();
  const tabOf = (n) => { const t = n.closest("section.tab"); return t ? t.id.replace(/^tab-/, "") : null; };
  const tabName = (t) => { const b = document.querySelector(`nav button[data-tab="${t}"] span`); return b ? cleanText(b) : t; };
  const index = () => {
    const items = [], seen = new Set();
    const add = (it) => { const k = it.kind + "|" + it.tab + "|" + it.label; if (it.label && !seen.has(k)) { seen.add(k); items.push(it); } };
    document.querySelectorAll("nav button[data-tab]").forEach((b) => add({ kind: "Tab", label: tabName(b.dataset.tab), tab: b.dataset.tab }));
    document.querySelectorAll("section.tab h2.sub").forEach((h) => add({ kind: "Section", label: cleanText(h), tab: tabOf(h), el: h }));
    document.querySelectorAll("section.tab button").forEach((b) => {
      const label = cleanText(b) || b.getAttribute("aria-label") || b.title || "";
      if (label.length < 2 || label.length > 48 || b.closest("[hidden]") && !b.closest(".fold-body")) return;
      add({ kind: "Button", label, tab: tabOf(b), el: b, off: b.disabled });
    });
    return items;
  };
  // fuzzy: every typed letter in order; whole-word and early hits score higher
  const score = (q, s) => {
    const t = s.toLowerCase(); let i = 0, sc = 0, last = -2, hits = [];
    const at = t.indexOf(q);
    if (at >= 0) return { sc: 1000 - at * 3 - t.length + (at === 0 || t[at - 1] === " " ? 300 : 0), hits: [...Array(q.length).keys()].map((k) => at + k) };
    for (const ch of q) {
      const j = t.indexOf(ch, i); if (j < 0) return null;
      sc += (j === last + 1 ? 12 : 2) + (j === 0 || t[j - 1] === " " ? 10 : 0); hits.push(j); last = j; i = j + 1;
    }
    return { sc: sc - t.length * 0.5, hits };
  };
  const mark = (s, hits) => { const set = new Set(hits); return [...s].map((c, i) => set.has(i) ? `<mark>${esc(c)}</mark>` : esc(c)).join(""); };
  const RECENT = "aai-qk-recent";
  const recent = () => { try { return JSON.parse(localStorage.getItem(RECENT) || "[]"); } catch (e) { return []; } };
  const remember = (it) => { try { localStorage.setItem(RECENT, JSON.stringify([{ kind: it.kind, label: it.label, tab: it.tab }, ...recent().filter((r) => !(r.kind === it.kind && r.label === it.label && r.tab === it.tab))].slice(0, 6))); } catch (e) { /* not remembered */ } };

  let back = null, items = [], shown = [], sel = 0, before = null;
  const close = () => { if (!back) return; back.remove(); back = null; if (before && before.focus) before.focus(); };
  const reveal = (n) => { // open every shut fold around it
    for (let f = n.closest(".fold-body"); f; f = f.parentElement && f.parentElement.closest(".fold-body")) {
      if (f.hidden && f.previousElementSibling && f.previousElementSibling.matches("h2.sub.fold")) f.previousElementSibling.click();
    }
  };
  const goTo = (it) => {
    close(); remember(it);
    const nb = it.tab && document.querySelector(`nav button[data-tab="${it.tab}"]`);
    if (nb && !nb.classList.contains("active")) nb.click();
    const el = it.el || (it.kind !== "Tab" && index().find((x) => x.kind === it.kind && x.label === it.label && x.tab === it.tab) || {}).el;
    if (!el) { const m = document.querySelector("main"); if (m) m.scrollTop = 0; return; }
    reveal(el);
    if (el.matches("h2.sub.fold") && el.getAttribute("aria-expanded") !== "true") el.click();
    requestAnimationFrame(() => {
      el.scrollIntoView({ block: "center", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
      el.classList.remove("qk-flash"); void el.offsetWidth; el.classList.add("qk-flash");
      if (el.matches("button") && !el.disabled) el.focus({ preventScroll: true });
    });
  };
  const draw = () => {
    const q = back.querySelector("input").value.trim().toLowerCase(), list = back.querySelector(".qk-list");
    if (!q) {
      const r = recent().map((x) => items.find((i) => i.kind === x.kind && i.label === x.label && i.tab === x.tab)).filter(Boolean);
      shown = r.length ? r : items.filter((i) => i.kind === "Tab");
      shown = shown.map((it) => ({ it, hits: [] }));
    } else {
      shown = items.map((it) => { const m = score(q, it.label); return m && { it, hits: m.hits, sc: m.sc + (it.kind === "Tab" ? 40 : it.kind === "Section" ? 20 : 0) - (it.off ? 30 : 0) }; })
        .filter(Boolean).sort((a, b) => b.sc - a.sc).slice(0, 40);
    }
    sel = Math.min(sel, Math.max(0, shown.length - 1));
    const head = !q ? `<li class="qk-head" role="presentation">${recent().length ? "Recent" : "Tabs"}</li>` : "";
    list.innerHTML = shown.length ? head + shown.map(({ it, hits }, i) =>
      `<li role="option" id="qk-o${i}" data-i="${i}" aria-selected="${i === sel}"${it.off ? ' class="off"' : ""}><span class="qk-kind">${it.kind}</span><b>${mark(it.label, hits)}</b>`
      + `<small>${it.kind === "Tab" ? "" : esc(tabName(it.tab))}${it.off ? " · not ready yet" : ""}</small></li>`).join("")
      : `<li class="qk-empty" role="presentation">Nothing matches “${esc(q)}”.</li>`;
    back.querySelector("input").setAttribute("aria-activedescendant", shown.length ? "qk-o" + sel : "");
    const on = list.querySelector('[aria-selected="true"]'); if (on) on.scrollIntoView({ block: "nearest" });
  };
  const open = () => {
    if (back) return;
    before = document.activeElement; items = index(); sel = 0;
    back = document.createElement("div");
    back.className = "qk-back";
    back.innerHTML = `<div class="qk" role="dialog" aria-modal="true" aria-label="Search ARCHITECT AI">
      <div class="qk-field"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M10.5 4.5a6 6 0 1 0 0 12 6 6 0 0 0 0-12zM15 15l4.5 4.5"/></svg>
        <input type="text" role="combobox" aria-expanded="true" aria-controls="qk-list" aria-autocomplete="list" placeholder="Search tabs, sections and buttons…" autocomplete="off" spellcheck="false"><kbd>Esc</kbd></div>
      <ul class="qk-list" id="qk-list" role="listbox" aria-label="Results"></ul>
      <div class="qk-foot"><span><kbd>↑</kbd> <kbd>↓</kbd> choose</span><span><kbd>Enter</kbd> go there</span><span>It only takes you there: nothing is pressed for you.</span></div></div>`;
    document.body.appendChild(back);
    const inp = back.querySelector("input");
    inp.addEventListener("input", () => { sel = 0; draw(); });
    inp.addEventListener("keydown", (e) => {
      if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); if (shown.length) { sel = (sel + (e.key === "ArrowDown" ? 1 : -1) + shown.length) % shown.length; draw(); } }
      else if (e.key === "Enter") { e.preventDefault(); if (shown[sel]) goTo(shown[sel].it); }
      else if (e.key === "Escape") { e.preventDefault(); close(); }
      else if (e.key === "Tab") e.preventDefault(); // focus stays in the search while it is open
    });
    back.addEventListener("mousedown", (e) => { if (e.target === back) close(); });
    back.querySelector(".qk-list").addEventListener("click", (e) => { const li = e.target.closest("li[data-i]"); if (li) goTo(shown[+li.dataset.i].it); });
    back.querySelector(".qk-list").addEventListener("mousemove", (e) => { const li = e.target.closest("li[data-i]"); if (li && +li.dataset.i !== sel) { sel = +li.dataset.i; draw(); } });
    draw(); inp.focus();
  };
  addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && !e.altKey && e.key.toLowerCase() === "k") { e.preventDefault(); back ? close() : open(); }
  });
  // a button in the header so it can be found without knowing the shortcut
  const btn = document.createElement("button");
  btn.type = "button"; btn.className = "hchip qk-open"; btn.title = "Search every tab, section and button (Ctrl+K)";
  btn.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M10.5 4.5a6 6 0 1 0 0 12 6 6 0 0 0 0-12zM15 15l4.5 4.5"/></svg><span>Search</span><kbd>Ctrl K</kbd>`;
  btn.addEventListener("click", open);
  const place = () => {
    const hb = [...document.querySelectorAll("header button")].find((b) => /^\s*Layout\s*$/.test(b.textContent));
    if (hb) hb.before(btn); else (document.querySelector("header") || document.body).appendChild(btn);
  };
  setTimeout(place, 0);
})();
