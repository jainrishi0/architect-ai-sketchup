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
    $("#cmd").hidden = name !== "dashboard"; // the AI command line belongs to the Dashboard, not to every step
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
    if (res.ok && res.data && res.data.rooms && res.data.design) { // house built from a drawing: its rooms go to AI Design
      Object.assign(HouseUI, { design: res.data.design, rooms: res.data.rooms, choices: res.data.choices, built: true, edited: new Set() });
      $("#house-summary").textContent = res.text;
      $("#house-build").disabled = false;
      HouseUI.render();
      DesignStudio.show();
    }
    if (action === "furniture_schedule" && res.ok) Studio.showSchedule(res.data.rows);
    if (action === "house_qa" && res.ok) showQa(res.data);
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
    if (!res.ok) return;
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
  const text = $("#brief-text").value.trim();
  if (!text) return;
  button.disabled = true;
  button.classList.add("busy");
  const res = await App.call("ai_plan", { text });
  button.classList.remove("busy");
  button.disabled = false;
  log(res.ok, res.text);
  if (!res.ok) return;
  this.refresh(res);
  this.planOptions(res.data.options || [], res.data.recommended);
};
// AI4-2: the drafted options side by side (engine-drawn plan SVG), each with its advantages and disadvantages
DesignStudio.planOptions = function (opts, current) {
  const li = (xs) => xs.map((x) => `<li>${esc(x)}</li>`).join("");
  $("#plan-options").innerHTML = opts.map((o, i) => `<div class="card${o.key === current ? " current" : ""}">
    <h3>Option ${esc(o.key)}${o.key === current ? " (built)" : ""}</h3><p class="hint">${esc(o.title)}; ${o.floors > 1 ? o.floors + " floors; " : ""}${o.checks_passed}/${o.checks} checks, ${o.carpet_m2} m2</p>
    <div class="plan-svg">${o.svg_text || ""}</div><ul class="pros">${li(o.pros || [])}</ul><ul class="cons">${li(o.cons || [])}</ul>
    ${o.key === current ? "" : `<button data-use="${i}" data-needs-engine>Build option ${esc(o.key)}</button>`}</div>`).join("");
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
    if (!r.ok) return;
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
$$('nav button[data-tab="library"]').forEach((b) => b.addEventListener("click", () => Library.load(Library.kind() || "sofa")));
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
  async run(args) {
    const r = await App.call("project_budget", args);
    log(r.ok, r.text);
    if (!r.ok) return;
    const d = r.data;
    const rows = (d.quantities || []).map((q) => `<tr><td>${esc(q.name)}</td><td>${q.floor_m2}</td><td>${q.walls_m2}</td><td>${q.skirting_m}</td><td>${q.wardrobe_m}</td><td>${esc(q.finish.floor || "")}</td></tr>`).join("");
    const cmp = d.compare ? `<p><b>${Object.keys(d.compare.tiers).map((t) => `${esc(t)}: ${esc(d.compare.tiers[t].note)}`).join(" | ")}</b></p>` : "";
    $("#budget-result").innerHTML = `${esc(d.estimate.note)}${cmp}<table><thead><tr><th>Room</th><th>Floor m2</th><th>Walls m2</th><th>Skirting m</th><th>Wardrobe m</th><th>Floor finish</th></tr></thead><tbody>${rows}</tbody></table>`;
  },
};
$("#budget-run").addEventListener("click", () => Budget.run({ tier: $("#budget-tier").value }));
$("#budget-apply").addEventListener("click", () => { if ($("#budget-tier").value) Budget.run({ tier: $("#budget-tier").value, apply: true }); });
$("#budget-compare").addEventListener("click", () => Budget.run({ compare: ["economy", "luxury"] }));

// Command bar: plain words -> the AI plans whitelisted ARCHITECT AI steps -> shown, then run (at once when Autonomous).
const Command = {
  files: [],
  plan: null,
  providers: [],
  say(ok, text) {
    const li = document.createElement("li");
    li.className = ok ? "ok" : "err";
    li.textContent = text;
    $("#cmd-log").prepend(li);
  },
  async providersLoad(r) {
    r = r || await App.call("ai_providers", {});
    if (!r.ok) return;
    this.providers = r.data.providers;
    const pick = $("#cmd-ai").value || "local";
    fill($("#cmd-ai"), this.providers.filter((p) => p.configured).map((p) => [p.kind, p.kind === "local" ? "Local AI" : p.label + (p.internet ? " (uses the internet, your key)" : " (this computer)")]));
    $("#cmd-ai").value = this.providers.some((p) => p.configured && p.kind === pick) ? pick : "local";
    fill($("#cmd-p-kind"), this.providers.map((p) => [p.kind, p.label + (p.key_set ? " - key set" : "")]));
    this.showProvider();
  },
  showProvider() {
    const p = this.providers.find((x) => x.kind === $("#cmd-p-kind").value) || {};
    $("#cmd-p-model").value = p.model || "";
    $("#cmd-p-url").value = p.base_url || "";
    $("#cmd-p-key").value = "";
    $("#cmd-p-key").disabled = p.kind === "local";
  },
  async saveProvider(clear) {
    const r = await App.call("ai_providers", { set: true, clear, kind: $("#cmd-p-kind").value, model: $("#cmd-p-model").value,
                                               base_url: $("#cmd-p-url").value, key: $("#cmd-p-key").value });
    this.say(r.ok, r.text);
    if (r.ok) this.providersLoad(r);
  },
  async attach() {
    const r = await App.call("command_attach", {});
    if (!r.ok) return;
    this.files.push(r.data.path);
    $("#cmd-files").textContent = this.files.map((f, i) => `@photo${i + 1}: ${f.split(/[\/]/).pop()}`).join(" · ") + " ";
  },
  async go() {
    const text = $("#cmd-text").value.trim();
    if (!text) return;
    $("#cmd-go").disabled = true;
    $("#cmd-plan").hidden = true;
    this.say(true, "Planning with " + $("#cmd-ai").selectedOptions[0].textContent + "…");
    const r = await App.call("command_plan", { text, provider: $("#cmd-ai").value, attached: this.files });
    $("#cmd-go").disabled = false;
    this.say(r.ok, r.text);
    if (!r.ok) return;
    this.plan = r.data.steps;
    (r.data.notes || []).forEach((n) => this.say(false, n));
    if (!this.plan.length) return;
    $("#cmd-reply").textContent = r.data.reply || "";
    $("#cmd-steps").innerHTML = this.plan.map((s) => `<li><b>${esc(s.action.replace(/_/g, " "))}</b> ${esc(JSON.stringify(s.args))}${s.why ? " - " + esc(s.why) : ""}</li>`).join("");
    $("#cmd-plan").hidden = false;
    if ($("#cmd-auto").checked) this.run();
  },
  async run() {
    if (!this.plan) return;
    $("#cmd-run").disabled = true;
    const r = await App.call("command_run", { steps: this.plan, attached: this.files });
    $("#cmd-run").disabled = false;
    ((r.data && r.data.log) || []).forEach((l) => this.say(l.ok, `${l.action.replace(/_/g, " ")}: ${l.text}`));
    this.say(r.ok, r.text);
    if (r.ok) { this.plan = null; $("#cmd-plan").hidden = true; }
  },
};
$("#cmd-go").addEventListener("click", () => Command.go());
$("#cmd-text").addEventListener("keydown", (e) => { if (e.key === "Enter") Command.go(); });
$("#cmd-attach").addEventListener("click", () => Command.attach());
$("#cmd-run").addEventListener("click", () => Command.run());
$("#cmd-p-kind").addEventListener("change", () => Command.showProvider());
$("#cmd-p-save").addEventListener("click", () => Command.saveProvider(false));
$("#cmd-p-clear").addEventListener("click", () => Command.saveProvider(true));
Command.providersLoad();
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
// ---- Cleaner panel: the side menu in named groups; long tabs fold into titled sections; long hints fold to two lines ----
// Visual only: no id, class or handler the code above uses is changed. What is open is remembered on this computer.
(function tidy() {
  const store = {
    get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* storage blocked: nothing is remembered */ } },
  };
  const groups = { dashboard: "Start", architecture: "Plan", ai: "Design", qa: "Check and deliver", furnimaker: "Studios" };
  $$("nav button[data-tab]").forEach((b) => {
    const name = groups[b.dataset.tab];
    if (!name) return;
    const label = document.createElement("div");
    label.className = "nav-group";
    label.textContent = name;
    b.parentNode.insertBefore(label, b);
  });
  $$("section.tab").forEach((tab) => {
    const heads = [...tab.querySelectorAll("h2.sub")]; // also the ones inside a wrapper (the Design tab's house block)
    heads.forEach((h, i) => {
      const body = document.createElement("div");
      body.className = "fold-body";
      let el = h.nextElementSibling;
      while (el && !el.matches("h2.sub")) { const next = el.nextElementSibling; body.appendChild(el); el = next; }
      h.after(body);
      const key = "aai-fold:" + tab.id + ":" + h.textContent.trim();
      const open = store.get(key) === null ? i === 0 : store.get(key) === "1";
      h.classList.add("fold");
      h.setAttribute("role", "button");
      h.tabIndex = 0;
      const set = (on) => { h.setAttribute("aria-expanded", on ? "true" : "false"); body.hidden = !on; store.set(key, on ? "1" : "0"); };
      set(open);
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
$("#nav-all").addEventListener("click", () => Navigator.show({}));
$("#nav-list").addEventListener("click", (e) => {
  const b = e.target.closest("button[data-floor]");
  if (b) Navigator.show({ floor: b.dataset.floor, room: b.dataset.room || "", zoom: !!b.dataset.zoom });
});
