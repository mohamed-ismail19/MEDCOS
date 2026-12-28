/* MEDOCS shared front-end helpers: API client, auth guard, UI widgets used by all three roles. */
const Medocs = (() => {
  const TOKEN_KEY = "medocs_token", USER_KEY = "medocs_user";

  const FIELD_DEFS = [
    ["full_name", "Patient name", "text"], ["age", "Age", "number"], ["gender", "Gender", "gender"],
    ["dob", "Date of birth", "date"], ["blood_group", "Blood group", "text"], ["phone", "Phone", "text"],
    ["address", "Address", "text"], ["mrn", "Record no. on document", "text"],
    ["subject", "Subject / test", "text"], ["department", "Department", "text"], ["doctor", "Doctor named", "text"],
  ];
  const DOC_TYPES = ["Lab Report", "Prescription", "Discharge Summary", "Radiology Report",
    "Consultation Note", "Admission Form", "Insurance / Billing", "Other"];

  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
  const fmtDate = s => { if (!s) return "-"; const d = new Date(/^\d{4}-\d{2}-\d{2}$/.test(s) ? s + "T00:00:00" : s); return isNaN(d) ? s : d.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" }); };
  const fmtDateTime = s => { if (!s) return "-"; const d = new Date(s + (s.endsWith("Z") ? "" : "Z")); return isNaN(d) ? s : d.toLocaleString("en-IN", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" }); };
  const badge = st => `<span class="badge ${esc(st)}">${esc(st)}</span>`;

  /* ---------- auth + api ---------- */
  const token = () => localStorage.getItem(TOKEN_KEY);
  const user = () => { try { return JSON.parse(localStorage.getItem(USER_KEY)); } catch { return null; } };
  const signOut = (portal) => { localStorage.removeItem(TOKEN_KEY); localStorage.removeItem(USER_KEY); location.href = `${portal || "index"}${portal ? "-login" : ""}.html`; };

  async function api(path, { method = "GET", body, form } = {}) {
    const headers = {};
    if (token()) headers.Authorization = "Bearer " + token();
    let payload;
    if (form) payload = form;
    else if (body !== undefined) { headers["Content-Type"] = "application/json"; payload = JSON.stringify(body); }
    const res = await fetch(path, { method, headers, body: payload });
    if (res.status === 401 && !path.includes("/auth/login")) { signOut(user()?.role); throw new Error("Session expired"); }
    let data = null;
    try { data = await res.json(); } catch { /* no body */ }
    if (!res.ok) {
      const d = data?.detail;
      const msg = Array.isArray(d) ? d.map(x => x.msg).join("; ") : d || res.statusText;
      throw new Error(msg);
    }
    return data;
  }

  /** Redirects to the right login page unless the signed-in user has the required role. */
  function guard(role) {
    const u = user();
    if (!token() || !u || u.role !== role) { location.href = `${role}-login.html`; return null; }
    document.body.classList.add("role-" + role);
    return u;
  }

  /* ---------- toast + modal ---------- */
  function toast(msg, kind = "") {
    let box = $("#toasts");
    if (!box) { box = document.createElement("div"); box.id = "toasts"; document.body.appendChild(box); }
    const t = document.createElement("div");
    t.className = "toast " + kind; t.textContent = msg; box.appendChild(t);
    setTimeout(() => t.remove(), 4200);
  }
  const fail = e => toast(e.message || String(e), "err");

  function modal(html, { wide = false } = {}) {
    const bg = document.createElement("div");
    bg.className = "modal-bg";
    bg.innerHTML = `<div class="modal ${wide ? "wide" : ""}">${html}</div>`;
    bg.addEventListener("mousedown", e => { if (e.target === bg) bg.remove(); });
    document.body.appendChild(bg);
    return { el: bg.firstElementChild, close: () => bg.remove() };
  }

  /* ---------- avatars + relative time ---------- */
  const AV = ["#1f8a8a", "#4b5d8f", "#3a8f6b", "#7a5ea8", "#c98a1b", "#d9694f", "#2f7fa8"];
  const initials = n => String(n || "").replace(/^Dr\.?\s+/i, "").split(/\s+/).filter(Boolean).slice(0, 2).map(w => w[0].toUpperCase()).join("") || "?";
  const avatar = (name, cls = "") => { let h = 0; for (const ch of String(name)) h = (h * 31 + ch.charCodeAt(0)) >>> 0; return `<span class="avatar ${cls}" style="--av:${AV[h % AV.length]}">${esc(initials(name))}</span>`; };
  const ago = s => {
    if (!s) return "-"; const d = new Date(s + (s.endsWith("Z") ? "" : "Z")); const m = Math.round((Date.now() - d) / 60000);
    if (m < 1) return "just now"; if (m < 60) return m + " min ago"; if (m < 1440) return Math.round(m / 60) + " h ago";
    const days = Math.round(m / 1440); return days === 1 ? "yesterday" : days < 30 ? days + " days ago" : fmtDate(s);
  };
  const ROLE_LABEL = { admin: "Administrator", doctor: "Doctor", staff: "Nurse / Staff" };

  /* ---------- app shell ---------- */
  function mountShell({ role, navItems, title, onPickPatient }) {
    const u = guard(role); if (!u) return null;
    const nav = navItems.map(n => n.section ? `<div class="nav-section">${esc(n.section)}</div>`
      : `<a data-view="${n.id}"><span class="ni">${n.icon}</span>${esc(n.label)}<span class="count hidden" id="cnt-${n.id}"></span></a>`).join("");
    const today = new Date().toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short" });
    $("#app").innerHTML = `
      <div class="shell">
        <aside class="sidebar" id="sidebar">
          <div class="brand"><div class="logo">✚</div><div>MEDOCS<small>${esc(title)}</small></div></div>
          <nav class="nav">${nav}</nav>
          <div class="side-note">Synthetic demo data only. MEDOCS organises records and does not make clinical decisions.</div>
          <div class="userbox"><div class="name">${esc(u.full_name)}</div><div class="dept">${esc(u.department || u.role)}</div>
            <button class="btn" id="logout">Sign out</button></div>
        </aside>
        <main class="main">
          <header class="topbar">
            <button class="btn ghost menu-toggle" id="menu" aria-label="Menu">☰</button>
            ${onPickPatient ? `<div class="gsearch"><input type="search" id="gs" placeholder="Find a patient by name, MRN or phone…" autocomplete="off"><div class="gs-res hidden" id="gs-res"></div></div>` : ""}
            <span class="spacer"></span><span class="date-chip">${today}</span>
            <div class="me">${avatar(u.full_name)}<div><b>${esc(u.full_name)}</b><small>${ROLE_LABEL[role]}</small></div></div>
          </header>
          <div class="content" id="view"></div>
        </main>
      </div>`;
    $("#logout").onclick = () => signOut(role);
    $("#menu").onclick = () => $("#sidebar").classList.toggle("open");
    if (onPickPatient) {
      const inp = $("#gs"), res = $("#gs-res"); let t;
      const close = () => res.classList.add("hidden");
      inp.addEventListener("input", () => {
        clearTimeout(t); const q = inp.value.trim(); if (q.length < 2) return close();
        t = setTimeout(async () => {
          try {
            const list = (await api("/api/patients?q=" + encodeURIComponent(q))).slice(0, 6);
            res.innerHTML = list.length ? list.map(p => `<a data-id="${p.id}">${avatar(p.full_name, "sm")}<span><b>${esc(p.full_name)}</b><small>${esc(p.mrn)} · ${p.age ?? "-"} yrs · ${esc(p.gender) || "-"}</small></span></a>`).join("") : `<div class="empty small">No patients found</div>`;
            res.classList.remove("hidden");
            $$("a", res).forEach(a => a.onclick = () => { close(); inp.value = ""; onPickPatient(+a.dataset.id); });
          } catch { /* ignore */ }
        }, 220);
      });
      document.addEventListener("click", e => { if (!e.target.closest(".gsearch")) close(); });
      inp.addEventListener("keydown", e => { if (e.key === "Escape") { close(); inp.blur(); } });
    }
    return u;
  }
  function setActive(id) { $$(".nav a").forEach(a => a.classList.toggle("active", a.dataset.view === id)); $("#sidebar")?.classList.remove("open"); }
  function setCount(id, n) { const el = $("#cnt-" + id); if (!el) return; el.textContent = n; el.classList.toggle("hidden", !n); }

  /* ---------- extracted-field form (shared by staff + doctor) ---------- */
  function confClass(f) { if (!f || f.value === "" || f.value == null) return ["none", "Missing"]; const c = f.confidence; return c >= 0.8 ? ["hi", c >= 1 ? "Confirmed" : "High"] : c >= 0.6 ? ["mid", "Check"] : ["lo", "Low"]; }

  function fieldsForm(doc, editable) {
    const ex = doc.extracted || {};
    const dis = editable ? "" : "disabled";
    const inputFor = (key, type, f) => {
      const v = esc(f?.value ?? "");
      if (type === "gender") return `<select data-f="${key}" ${dis}><option value=""></option>${["Female", "Male", "Other"].map(g => `<option ${f?.value === g ? "selected" : ""}>${g}</option>`).join("")}</select>`;
      return `<input type="${type === "number" ? "number" : type === "date" ? "date" : "text"}" data-f="${key}" value="${v}" ${dis}>`;
    };
    const cell = ([key, label, type]) => {
      const f = ex[key]; const [cc, ct] = confClass(f);
      return `<div class="field"><label>${label}</label><div class="f-wrap ${f ? "auto" : ""}">${inputFor(key, type, f)}<span class="conf ${cc}">${ct}</span></div></div>`;
    };
    const dtype = doc.doc_type || "Other";
    return `
      <div class="row">${FIELD_DEFS.map(cell).join("")}</div>
      <div class="row">
        <div class="field"><label>Document type</label><select id="f-doctype" ${dis}>${DOC_TYPES.map(t => `<option ${t === dtype ? "selected" : ""}>${t}</option>`).join("")}</select></div>
        <div class="field"><label>Document date</label><input type="date" id="f-docdate" value="${esc(doc.doc_date || "")}" ${dis}></div>
      </div>`;
  }

  function readFields(root) {
    const fields = {};
    $$("[data-f]", root).forEach(el => { fields[el.dataset.f] = el.value.trim(); });
    return { fields, doc_type: $("#f-doctype", root)?.value, doc_date: $("#f-docdate", root)?.value ?? "" };
  }

  function flagsList(flags) {
    if (!flags?.length) return `<p class="small muted" style="margin-bottom:1rem">✓ No issues flagged.</p>`;
    return `<ul class="flags">${flags.map(f => `<li class="${f.startsWith("Conflict") ? "conflict" : ""}">⚠ ${esc(f)}</li>`).join("")}</ul>`;
  }

  /* ---------- original-document viewer ---------- */
  async function viewerHtml(doc) {
    let preview = `<p class="empty">Preview not available for this file type.</p>`;
    try {
      const res = await fetch(`/api/documents/${doc.id}/file`, { headers: { Authorization: "Bearer " + token() } });
      if (res.ok) {
        const blob = await res.blob(); const url = URL.createObjectURL(blob);
        const ext = doc.filename.split(".").pop().toLowerCase();
        if (ext === "pdf") preview = `<iframe src="${url}" title="Original document"></iframe>`;
        else if (["png", "jpg", "jpeg", "bmp", "tif", "tiff"].includes(ext)) preview = `<img src="${url}" alt="Original document">`;
        else if (ext === "txt") preview = `<pre>${esc(doc.raw_text)}</pre>`;
        else preview = `<p class="empty">Word documents cannot be previewed.<br><a href="${url}" download="${esc(doc.filename)}">Download original</a></p>`;
      }
    } catch { /* keep fallback */ }
    return `<div class="viewer">
      <div class="vtabs"><button class="btn sm" data-vt="orig">Original</button><button class="btn sm ghost" data-vt="text">Extracted text</button></div>
      <div data-pane="orig">${preview}</div><div data-pane="text" class="hidden"><pre>${esc(doc.raw_text || "(no text extracted)")}</pre></div></div>`;
  }
  function wireViewer(root) {
    $$("[data-vt]", root).forEach(b => b.onclick = () => {
      $$("[data-vt]", root).forEach(x => x.classList.toggle("ghost", x !== b));
      $$("[data-pane]", root).forEach(p => p.classList.toggle("hidden", p.dataset.pane !== b.dataset.vt));
    });
  }

  function patientForm(done, p = null) {
    const m = modal(`<h3>${p ? "Edit patient" : "New patient"}</h3>
      <div class="field"><label>Full name *</label><input type="text" id="n-name" value="${esc(p?.full_name)}"></div>
      <div class="row"><div class="field"><label>Age</label><input type="number" id="n-age" min="0" max="120" value="${p?.age ?? ""}"></div>
        <div class="field"><label>Gender</label><select id="n-gender"><option></option>${["Female", "Male", "Other"].map(g => `<option ${p?.gender === g ? "selected" : ""}>${g}</option>`).join("")}</select></div></div>
      <div class="row"><div class="field"><label>Date of birth</label><input type="date" id="n-dob" value="${esc(p?.dob)}"></div>
        <div class="field"><label>Blood group</label><input type="text" id="n-bg" value="${esc(p?.blood_group)}" placeholder="e.g. B+"></div></div>
      <div class="field"><label>Phone</label><input type="text" id="n-phone" value="${esc(p?.phone)}"></div>
      <div class="field"><label>Address</label><input type="text" id="n-addr" value="${esc(p?.address)}"></div>
      <p class="small muted">Use synthetic / demonstration data only.</p>
      <div class="actions"><button class="btn ghost" id="n-cancel">Cancel</button><button class="btn" id="n-save">Save</button></div>`);
    $("#n-cancel", m.el).onclick = m.close;
    $("#n-save", m.el).onclick = async () => {
      const g = id => $(id, m.el).value.trim();
      const body = { full_name: g("#n-name"), age: g("#n-age") === "" ? null : +g("#n-age"), gender: g("#n-gender"),
        dob: g("#n-dob"), blood_group: g("#n-bg"), phone: g("#n-phone"), address: g("#n-addr") };
      if (body.full_name.length < 2) return toast("Please enter the patient's name", "err");
      try { await api(p ? "/api/patients/" + p.id : "/api/patients", { method: p ? "PATCH" : "POST", body }); m.close(); toast("Patient saved", "ok"); done && done(); }
      catch (e) { fail(e); }
    };
  }

  /* ---------- RAG: ask the records ---------- */
  /* ---------- "Ask the records": strict, structured search ---------- */
  const stemWord = w => { w = w.toLowerCase();
    if (w.length > 4 && w.endsWith("ies")) return w.slice(0, -3) + "y";
    if ((w.length > 4 && w.endsWith("es") && "sxz".includes(w[w.length - 3])) || w.endsWith("ches") || w.endsWith("shes")) return w.slice(0, -2);
    if (w.length > 3 && w.endsWith("s") && !w.endsWith("ss") && !w.endsWith("us")) return w.slice(0, -1);
    return w; };
  const markTerms = (text, stems) => { const set = new Set(stems);
    return text.split(/([A-Za-z0-9]+)/).map((part, i) => i % 2 && set.has(stemWord(part)) ? `<mark>${esc(part)}</mark>` : esc(part)).join(""); };

  function ragView(root, { patientId = null, onOpenDoc = null } = {}) {
    const ideas = ["Blood pressure", "Haemoglobin", "Cholesterol", "Which medicines were listed?", "Blood sugar", "Chest X-ray"];
    const fallbackModels = [{ id: "vocabulary", label: "Medical vocabulary", description: "Exact words plus medical abbreviations and synonyms (BP, sugar, Hb)." },
      { id: "exact", label: "Exact words", description: "Only the words you type, nothing else." }];
    let models = fallbackModels;
    root.innerHTML = `
      ${patientId ? "" : `<div class="page-head"><div><h1>Ask the records</h1><p>Find exactly what the documents say. Only passages that contain your words are shown, each linked to its source.</p></div></div>`}
      <div class="card rg">
        <form class="rg-search" id="rg-form" autocomplete="off">
          <input type="search" id="rg-q" placeholder="Search the records, e.g. blood pressure" aria-label="Search the records">
          <button class="btn" id="rg-go" type="submit">Search</button>
        </form>
        <div class="rg-filters">
          ${patientId ? "" : `<label><span>Patient</span><select id="rg-pt"><option value="">All patients</option></select></label>`}
          <label><span>Document type</span><select id="rg-type"><option value="">All types</option>${DOC_TYPES.map(t => `<option>${esc(t)}</option>`).join("")}</select></label>
          <label><span>Status</span><select id="rg-ver"><option value="">All documents</option><option value="1">Verified only</option></select></label>
          <label><span>Search model</span><select id="rg-model"></select></label>
        </div>
        <p class="rg-mnote" id="rg-mnote"></p>
        <div class="rg-ideas"><span>Try</span>${ideas.map(i => `<button type="button" class="chip" data-idea="${esc(i)}">${esc(i)}</button>`).join("")}</div>
      </div>
      <div id="rg-out"></div>`;
    const drawModels = () => { $("#rg-model").innerHTML = models.map(m => `<option value="${esc(m.id)}">${esc(m.label)}</option>`).join(""); note(); };
    const note = () => { const m = models.find(x => x.id === $("#rg-model").value); $("#rg-mnote").textContent = m ? m.description : ""; };
    drawModels(); $("#rg-model").onchange = note;
    api("/api/rag/models").then(m => { if (Array.isArray(m) && m.length) { models = m; drawModels(); } }).catch(() => { });
    if (!patientId) api("/api/patients").then(ps => { $("#rg-pt").insertAdjacentHTML("beforeend", ps.map(p => `<option value="${p.id}">${esc(p.full_name)} (${esc(p.mrn)})</option>`).join("")); }).catch(() => { });

    const snippetLines = s => String(s.text || "").split("\n").filter(Boolean).map(line => {
      const m = /^([^:]{2,40}):\s*(.*)$/.exec(line);
      return m ? `<div class="ln"><span class="k">${markTerms(m[1], s.matched)}</span><span class="v">${markTerms(m[2], s.matched)}</span></div>`
               : `<div class="ln full">${markTerms(line, s.matched)}</div>`; }).join("");
    const card = s => `<article class="rg-card">
        <header>
          <div class="rg-who"><b>${esc(s.patient)}</b>${s.mrn ? `<small>${esc(s.mrn)}</small>` : ""}</div>
          <div class="rg-tags"><span class="rg-type">${esc(s.doc_type)}</span><span class="rg-date">${fmtDate(s.doc_date)}</span>${badge(s.status)}</div>
          <div class="rg-rel" title="Relevance within these results"><i style="width:${Math.max(6, s.relevance)}%"></i></div>
        </header>
        <div class="rg-lines">${snippetLines(s)}</div>
        <footer>
          <div class="rg-matched">${s.matched.length ? `<span class="lbl">Matched</span>${s.matched.map(m => `<span class="tag">${esc(m)}</span>`).join("")}` : `<span class="lbl">Related meaning</span>`}</div>
          <div class="rg-src"><span class="rg-file" title="${esc(s.filename)}">${esc(s.filename)}</span>${onOpenDoc ? `<button type="button" class="btn sm ghost" data-open="${s.document_id}">Open document</button>` : ""}</div>
        </footer></article>`;

    const answerCard = r => `<section class="rg-answer"><header><b>Answer</b><small>${esc(r.answered_by || "")}</small></header>
      <div class="rg-ans-rows">${r.answer_items.map(i => `<div class="rg-ans">
        <div class="who"><b>${esc(i.patient)}</b><small>${esc(i.mrn)} · ${esc(i.doc_type)} · ${esc(i.doc_date || "")}</small></div>
        <div class="what">${i.label ? `<span class="k">${esc(i.label)}</span>` : ""}<span class="v">${esc(i.value)}</span></div>
        <div class="meta"><span class="conf" title="Model confidence">${Math.round(i.confidence * 100)}%</span><span class="src">Source ${i.source}</span></div></div>`).join("")}</div></section>`;

    const run = async q => {
      if (q.length < 2) return;
      const out = $("#rg-out"); out.innerHTML = `<p><span class="spinner"></span> Searching…</p>`;
      try {
        const r = await api("/api/rag/search", { method: "POST", body: { question: q, patient_id: patientId || +$("#rg-pt")?.value || null,
          verified_only: $("#rg-ver").value === "1", mode: $("#rg-model").value, doc_type: $("#rg-type").value || null } });
        const n = r.sources.length, mname = (models.find(m => m.id === r.model) || {}).label || r.model;
        out.innerHTML = `<div class="rg-summary"><div><b>${n} ${n === 1 ? "document matches" : "documents match"}</b> “${esc(q)}”</div><small>${esc(mname)} · ${r.documents_searched} documents searched</small></div>` +
          (r.answer_items && r.answer_items.length ? answerCard(r) : r.answer ? `<div class="answer">${esc(r.answer)}</div>` : "") +
          (n ? `<div class="rg-list">${r.sources.map(card).join("")}</div>`
            : `<div class="rg-empty"><div class="ico">🔍</div><h3>No records mention “${esc(q)}”</h3>
                <p>MEDOCS shows only passages that contain your words (or their medical synonyms). Nothing similar is shown instead.</p>
                <ul><li>Check the spelling</li><li>Try fewer or simpler words</li><li>Remove the patient, type or status filter</li></ul></div>`) +
          `<p class="disclaimer">${esc(r.disclaimer)}</p>`;
        if (onOpenDoc) $$("[data-open]", out).forEach(b => b.onclick = () => onOpenDoc(+b.dataset.open));
      } catch (e) { out.innerHTML = ""; fail(e); }
    };
    $("#rg-form").onsubmit = e => { e.preventDefault(); run($("#rg-q").value.trim()); };
    $$("[data-idea]", root).forEach(b => b.onclick = () => { $("#rg-q").value = b.dataset.idea; run(b.dataset.idea); });
  }

  return { api, guard, user, signOut, toast, fail, modal, esc, $, $$, fmtDate, fmtDateTime, ago, avatar, initials, badge, mountShell, setActive, setCount,
    fieldsForm, readFields, flagsList, viewerHtml, wireViewer, patientForm, ragView, DOC_TYPES, TOKEN_KEY, USER_KEY, ROLE_LABEL };
})();
