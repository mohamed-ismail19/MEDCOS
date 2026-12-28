/* Rich timeline: per patient or hospital-wide. Filters, search, upcoming + awaiting items, add entry, CSV, print. */
const Timeline = (() => {
  const { api, esc, $, $$, fmtDate, toast, fail, modal, badge } = Medocs;

  const META = {
    "Lab Report": ["🧪", "#1f8a8a"], "Prescription": ["💊", "#4b5d8f"], "Consultation Note": ["🩺", "#3a8f6b"],
    "Radiology Report": ["📷", "#7a5ea8"], "Discharge Summary": ["🏠", "#d9694f"], "Admission Form": ["🛏️", "#c98a1b"],
    "Insurance / Billing": ["🧾", "#6b7c8a"], "Registration": ["✚", "#7b8a98"], "Visit": ["🏥", "#2f7fa8"],
    "Appointment": ["📅", "#2f5fa8"], "Follow-up": ["🔁", "#2f9a8a"], "Note": ["📝", "#8a7b5a"],
  };
  const meta = t => META[t] || ["📄", "#7b8a98"];
  const MANUAL = ["Visit", "Appointment", "Follow-up", "Note"];
  const iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const local = s => new Date(s + "T00:00:00");
  const diffDays = s => Math.round((local(s) - local(iso(new Date()))) / 86400000);

  function rel(s) {
    const n = diffDays(s);
    if (n === 0) return "today"; if (n === -1) return "yesterday"; if (n === 1) return "tomorrow";
    if (n > 0) return n < 14 ? `in ${n} days` : `in ${Math.round(n / 7)} weeks`;
    const a = -n; return a < 14 ? `${a} days ago` : a < 60 ? `${Math.round(a / 7)} weeks ago` : `${Math.round(a / 30)} months ago`;
  }
  const monthLabel = k => local(k + "-01").toLocaleDateString("en-IN", { month: "long", year: "numeric" });

  async function mount(root, opts = {}) {
    const { patientId = null, role, onOpenDoc, onOpenPatient, onChanged } = opts;
    const st = { q: "", type: "all", range: "all", order: "desc" };
    let data;
    root.innerHTML = `<p><span class="spinner"></span> Loading timeline…</p>`;
    try { data = opts.data || await api("/api/timeline" + (patientId ? "?patient_id=" + patientId : "")); }
    catch (e) { root.innerHTML = ""; return fail(e); }

    root.innerHTML = `
      <div class="tl-tools">
        <input type="search" id="tl-q" placeholder="Search this timeline…">
        <select id="tl-range"><option value="all">All time</option><option value="30">Last 30 days</option><option value="90">Last 90 days</option><option value="365">Last year</option></select>
        <button class="btn ghost sm" id="tl-order">Newest first ↓</button>
        <span class="spacer"></span>
        ${patientId ? `<button class="btn sm" id="tl-add">＋ Add entry</button>` : ""}
        <button class="btn ghost sm" id="tl-csv">Export CSV</button>
        <button class="btn ghost sm" id="tl-print">Print</button>
      </div>
      <div class="chips" id="tl-chips"></div><div class="tl-sum" id="tl-sum"></div><div id="tl-body"></div>`;

    const inRange = e => st.range === "all" || e.upcoming || -diffDays(e.date) <= +st.range;
    const textOf = e => [e.title, e.type, e.detail, e.department, e.doctor, e.patient_name, e.mrn, e.filename, e.verified_by].join(" ").toLowerCase();
    const matchQ = e => !st.q || textOf(e).includes(st.q);

    function draw() {
      const base = data.events.filter(e => inRange(e) && matchQ(e));
      const counts = {}; base.forEach(e => { counts[e.type] = (counts[e.type] || 0) + 1; });
      const types = Object.keys(counts).sort((a, b) => counts[b] - counts[a]);
      $("#tl-chips", root).innerHTML = `<button class="chip ${st.type === "all" ? "on" : ""}" data-t="all">All <small>${patientId ? base.length : base.length - (counts["Registration"] || 0)}</small></button>` +
        types.map(t => `<button class="chip ${st.type === t ? "on" : ""}" data-t="${esc(t)}" style="--c:${meta(t)[1]}"><i></i>${esc(t)} <small>${counts[t]}</small></button>`).join("");
      $$("[data-t]", root).forEach(b => b.onclick = () => { st.type = b.dataset.t; draw(); });

      const shown = base.filter(e => st.type === "all" ? (patientId || e.type !== "Registration") : e.type === st.type);
      const upcoming = shown.filter(e => e.upcoming).sort((a, b) => a.date.localeCompare(b.date));
      const past = shown.filter(e => !e.upcoming).sort((a, b) => (st.order === "desc" ? -1 : 1) * (a.date.localeCompare(b.date) || a.id - b.id));
      const awaiting = data.awaiting.filter(d => (st.type === "all" || d.doc_type === st.type) && (!st.q ||
        [d.title, d.doc_type, d.patient_name, d.filename, d.doctor].join(" ").toLowerCase().includes(st.q)));

      const verified = data.events.filter(e => e.document_id).length;
      const next = data.events.filter(e => e.upcoming && e.type === "Appointment").sort((a, b) => a.date.localeCompare(b.date))[0];
      $("#tl-sum", root).textContent = `${shown.length} entries · ${verified} verified documents · ${data.awaiting.length} awaiting verification` +
        (next ? ` · next appointment ${fmtDate(next.date)}` : "");

      let html = "";
      if (upcoming.length) html += section("Upcoming", upcoming.map(card));
      if (awaiting.length) html += section("Awaiting verification", awaiting.map(awaitCard));
      let last = "";
      let buf = [];
      const flush = () => { if (buf.length) html += section(monthLabel(last), buf); buf = []; };
      past.forEach(e => { const k = e.date.slice(0, 7); if (k !== last) { flush(); last = k; } buf.push(card(e)); });
      flush();
      $("#tl-body", root).innerHTML = html || `<div class="empty">No entries match. ${st.q || st.type !== "all" || st.range !== "all" ? `<button class="btn ghost sm" id="tl-clear">Clear filters</button>` : ""}</div>`;
      $("#tl-clear", root)?.addEventListener("click", () => { Object.assign(st, { q: "", type: "all", range: "all" }); $("#tl-q", root).value = ""; $("#tl-range", root).value = "all"; draw(); });

      $$("[data-doc]", root).forEach(b => b.onclick = () => onOpenDoc && onOpenDoc(+b.dataset.doc));
      $$("[data-pt]", root).forEach(a => a.onclick = () => onOpenPatient && onOpenPatient(+a.dataset.pt));
      $$("[data-del]", root).forEach(b => b.onclick = async () => {
        if (!confirm("Remove this entry from the timeline?")) return;
        try { await api(`/api/patients/${patientId || b.dataset.p}/events/${b.dataset.del}`, { method: "DELETE" }); toast("Entry removed", "ok"); refresh(); } catch (e) { fail(e); }
      });
    }

    const section = (title, items) => `<div class="tl-month">${esc(title)}</div><div class="tl2">${items.join("")}</div>`;

    function card(e) {
      const [ico, c] = meta(e.type);
      const chips = [];
      if (e.department) chips.push(`<span class="mchip">${esc(e.department)}</span>`);
      if (e.doctor) chips.push(`<span class="mchip">${esc(e.doctor)}</span>`);
      if (e.verified_by) chips.push(`<span class="mchip ok">✓ Verified by ${esc(e.verified_by)}</span>`);
      if (e.filename) chips.push(`<span class="mchip">📎 ${esc(e.filename)}</span>`);
      const showDetail = !e.document_id && e.detail;
      const canDel = e.manual && role === "doctor";
      return `<div class="ev ${e.upcoming ? "up" : ""}" style="--ec:${c}"><span class="ev-dot">${ico}</span><div class="ev-card">
        <div class="ev-top"><span class="ev-type">${esc(e.type)}</span><span class="ev-date">${fmtDate(e.date)} · ${rel(e.date)}</span>${e.upcoming ? `<span class="badge submitted">Upcoming</span>` : ""}</div>
        <div class="ev-title">${esc(e.title)}</div>
        ${!patientId && e.patient_name ? `<a class="pt-link" data-pt="${e.patient_id}">${esc(e.patient_name)} · ${esc(e.mrn)}</a>` : ""}
        ${chips.length ? `<div class="ev-chips">${chips.join("")}</div>` : ""}
        ${showDetail ? `<div class="ev-detail">${esc(e.detail)}</div>` : ""}
        ${(e.document_id || canDel) ? `<div class="ev-actions">${e.document_id ? `<button class="btn ghost sm" data-doc="${e.document_id}">View document</button>` : ""}${canDel ? `<button class="btn ghost sm" data-del="${e.id}" data-p="${e.patient_id}">Remove</button>` : ""}</div>` : ""}
      </div></div>`;
    }

    function awaitCard(d) {
      const [ico, c] = meta(d.doc_type);
      const label = { pending: "Needs staff review", submitted: "Waiting for doctor", rejected: "Sent back to staff" }[d.status];
      return `<div class="ev await" style="--ec:${c}"><span class="ev-dot">${ico}</span><div class="ev-card">
        <div class="ev-top"><span class="ev-type">${esc(d.doc_type)}</span><span class="ev-date">${fmtDate(d.date)}</span>${badge(d.status)}<span class="ev-date">${label}</span></div>
        <div class="ev-title">${esc(d.title)}</div>
        ${!patientId && d.patient_name ? `<a class="pt-link" data-pt="${d.patient_id}">${esc(d.patient_name)} · ${esc(d.mrn)}</a>` : ""}
        <div class="ev-chips">${d.department ? `<span class="mchip">${esc(d.department)}</span>` : ""}<span class="mchip">📎 ${esc(d.filename)}</span>${d.flags ? `<span class="mchip">⚠ ${d.flags} to check</span>` : ""}</div>
        ${d.status === "rejected" && d.note ? `<div class="ev-detail"><b>Doctor's note:</b> ${esc(d.note)}</div>` : ""}
        <div class="ev-actions"><button class="btn ghost sm" data-doc="${d.id}">Open</button></div></div></div>`;
    }

    async function refresh() {
      try { data = await api("/api/timeline" + (patientId ? "?patient_id=" + patientId : "")); draw(); onChanged && onChanged(data); } catch (e) { fail(e); }
    }

    /* ---- controls ---- */
    let t; $("#tl-q", root).oninput = e => { clearTimeout(t); t = setTimeout(() => { st.q = e.target.value.trim().toLowerCase(); draw(); }, 150); };
    $("#tl-range", root).onchange = e => { st.range = e.target.value; draw(); };
    $("#tl-order", root).onclick = e => { st.order = st.order === "desc" ? "asc" : "desc"; e.target.textContent = st.order === "desc" ? "Newest first ↓" : "Oldest first ↑"; draw(); };
    $("#tl-print", root).onclick = () => window.print();
    $("#tl-csv", root).onclick = () => {
      const rows = [["Date", "Type", "Title", "Patient", "MRN", "Department", "Doctor", "Verified by", "Details"]];
      data.events.filter(e => inRange(e) && matchQ(e) && (st.type === "all" || e.type === st.type))
        .sort((a, b) => a.date.localeCompare(b.date))
        .forEach(e => rows.push([e.date, e.type, e.title, e.patient_name, e.mrn, e.department || "", e.doctor || "", e.verified_by || "", (e.document_id ? e.filename : e.detail) || ""]));
      const csv = rows.map(r => r.map(c => `"${String(c ?? "").replace(/"/g, '""').replace(/\n/g, " ")}"`).join(",")).join("\r\n");
      const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob(["\ufeff" + csv], { type: "text/csv" }));
      a.download = `medocs-timeline-${patientId ? "patient-" + patientId : "all"}-${iso(new Date())}.csv`; a.click();
    };
    $("#tl-add", root)?.addEventListener("click", () => addEntry());

    function addEntry() {
      const m = modal(`<h3>Add timeline entry</h3>
        <div class="row"><div class="field"><label>Type</label><select id="te-type">${MANUAL.map(x => `<option>${x}</option>`).join("")}</select></div>
          <div class="field"><label>Date</label><input type="date" id="te-date" value="${iso(new Date())}"></div></div>
        <div class="field"><label>Title *</label><input type="text" id="te-title" placeholder="e.g. Follow-up appointment"></div>
        <div class="field"><label>Details</label><textarea id="te-detail" placeholder="Administrative note (no clinical decisions)"></textarea></div>
        <p class="small muted">Future dates appear under “Upcoming”. Your name is recorded with the entry.</p>
        <div class="actions"><button class="btn ghost" id="te-cancel">Cancel</button><button class="btn" id="te-save">Add entry</button></div>`);
      $("#te-cancel", m.el).onclick = m.close;
      $("#te-save", m.el).onclick = async () => {
        const body = { type: $("#te-type", m.el).value, date: $("#te-date", m.el).value, title: $("#te-title", m.el).value.trim(), detail: $("#te-detail", m.el).value };
        if (body.title.length < 2) return toast("Please enter a title", "err");
        try { await api(`/api/patients/${patientId}/events`, { method: "POST", body }); m.close(); toast("Entry added", "ok"); refresh(); } catch (e) { fail(e); }
      };
    }

    draw();
  }

  return { mount, meta, rel };
})();
