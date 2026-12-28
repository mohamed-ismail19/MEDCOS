/* Nurse / assistant-staff workspace: dashboard, upload + OCR auto-fill, my documents, patients, timeline, search. */
(() => {
  const { api, $, $$, esc, fail, toast, badge, fmtDate, setActive, setCount } = Medocs;
  const me = Medocs.mountShell({ role: "staff", title: "Staff workspace", onPickPatient: id => go("patients", id), navItems: [
    { section: "Workspace" },
    { id: "overview", icon: "🏠", label: "Dashboard" }, { id: "upload", icon: "📤", label: "Upload & auto-fill" }, { id: "docs", icon: "📁", label: "My documents" },
    { section: "Records" },
    { id: "patients", icon: "🧑‍⚕️", label: "Patients" }, { id: "timeline", icon: "🕒", label: "Timeline" },
    { id: "documents", icon: "🗂️", label: "All documents" }, { id: "ask", icon: "🔎", label: "Ask the records" },
    { section: "Account" },
    { id: "activity", icon: "📜", label: "My activity" }, { id: "profile", icon: "👤", label: "My profile" }] });
  if (!me) return;
  const view = $("#view");

  const stat = (n, l, sub = "", cls = "") => `<div class="stat ${cls}"><div class="n">${n}</div><div class="l">${l}</div>${sub ? `<div class="sub">${sub}</div>` : ""}</div>`;
  const greeting = () => { const h = new Date().getHours(); return h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening"; };
  const row = d => { const [ico, c] = Timeline.meta(d.doc_type);
    return `<div class="mrow" data-doc="${d.id}"><span class="avatar sm" style="--av:${c}">${ico}</span>
      <div class="grow"><div class="t">${esc(d.subject || d.doc_type)}</div><div class="s">${esc(d.patient_name || "Not linked to a patient")} · ${esc(d.doc_type)} · ${fmtDate(d.date)}</div>
      ${d.status === "rejected" && d.note ? `<div class="s" style="color:var(--coral)">Doctor: ${esc(d.note)}</div>` : ""}</div>${d.flags ? `<span class="badge pending">${d.flags} to check</span>` : ""}${badge(d.status)}</div>`; };

  function openDoc(id, back) { Review.open(view, id, { role: "staff", back, backLabel: "← Back" }); }
  const wireDocs = (root, back) => $$("[data-doc]", root).forEach(el => el.onclick = () => openDoc(+el.dataset.doc, back));
  async function refreshCount() { try { setCount("docs", (await api("/api/documents?status=rejected")).length); } catch { /* ignore */ } }

  const views = {
    async overview() {
      view.innerHTML = `<p><span class="spinner"></span></p>`;
      const s = await api("/api/insights/summary?days=30"), t = s.totals, back = () => go("overview");
      const todo = t.rejected + t.pending;
      view.innerHTML = `
        <div class="hero"><div><h1>${greeting()}, ${esc(me.full_name.split(" ")[0])}</h1>
          <p>${todo ? `${t.rejected ? `${t.rejected} document${t.rejected === 1 ? "" : "s"} sent back for correction` : ""}${t.rejected && t.pending ? " · " : ""}${t.pending ? `${t.pending} waiting for your review` : ""}.` : "You're all caught up."}</p></div>
          <button class="btn" id="go-upload">Upload a document</button></div>
        <div class="stats">${stat(todo, "Needs my attention", t.rejected ? `${t.rejected} sent back` : "", todo ? "warn" : "good")}${stat(t.submitted, "With the doctor")}
          ${stat(t.verified, "Verified documents", "", "good")}${stat(t.mine, "Uploaded by me")}${stat(s.turnaround_hours == null ? "-" : s.turnaround_hours + " h", "Average turnaround", "upload to verification")}</div>
        <div class="grid2"><div class="card"><div class="card-head"><h3>To do</h3><small>sent back first</small></div>${s.attention.length ? s.attention.map(row).join("") : `<div class="empty small">🎉 Nothing to do right now.</div>`}</div>
          <div class="card"><h3>Pipeline</h3>${Charts.segments([["pending", "Staff review"], ["submitted", "With doctor"], ["verified", "Verified"], ["rejected", "Sent back"]].map(([k, l]) => ({ label: l, count: t[k], color: Charts.STATUS_COLORS[k] })))}
            <h3 style="margin-top:1.3rem">Documents by type</h3>${Charts.hbars(s.by_type.map(x => ({ label: x.type, count: x.count })))}</div></div>
        <div class="card"><div class="card-head"><h3>Documents uploaded</h3><small>last 30 days</small></div>
          ${Charts.bars(s.daily, { value: r => r.uploaded, tip: r => `${Charts.dlabel(r.date)}\n${r.uploaded} uploaded` })}</div>
        <div class="card"><h3>Recently verified</h3>${s.recent_verified.length ? s.recent_verified.map(row).join("") : `<div class="empty small">Nothing verified yet.</div>`}</div>`;
      wireDocs(view, back);
      $("#go-upload").onclick = () => go("upload");
    },

    async upload() {
      view.innerHTML = `
        <div class="page-head"><div><h1>Upload &amp; auto-fill</h1><p>Drop a report or scan. MEDOCS reads it with OCR and fills in the patient details for you to confirm.</p></div></div>
        <div class="card"><div class="drop" id="drop"><div class="big">📄</div><p><b>Click to choose a file</b> or drag it here</p>
          <p class="small muted">PDF, Word, image scan (JPG / PNG / TIFF) or text · up to 15 MB · synthetic data only</p>
          <input type="file" id="file" class="hidden" accept=".pdf,.docx,.png,.jpg,.jpeg,.tif,.tiff,.bmp,.txt"></div>
          <div class="field" style="margin-top:1rem;max-width:420px"><label>Add to an existing patient (optional)</label><select id="up-pt"><option value="">Detect from document</option></select></div></div>
        <div id="up-result"></div>`;
      api("/api/patients").then(ps => $("#up-pt").insertAdjacentHTML("beforeend", ps.map(p => `<option value="${p.id}">${esc(p.full_name)} · ${esc(p.mrn)}</option>`).join(""))).catch(() => { });
      const drop = $("#drop"), file = $("#file");
      drop.onclick = () => file.click();
      ["dragenter", "dragover"].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.add("over"); }));
      ["dragleave", "drop"].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.remove("over"); }));
      drop.addEventListener("drop", e => { if (e.dataTransfer.files[0]) send(e.dataTransfer.files[0]); });
      file.onchange = () => file.files[0] && send(file.files[0]);

      async function send(f) {
        const out = $("#up-result");
        out.innerHTML = `<div class="card"><span class="spinner"></span> Reading <b>${esc(f.name)}</b> — extracting text and details…</div>`;
        const form = new FormData(); form.append("file", f);
        if ($("#up-pt").value) form.append("patient_id", $("#up-pt").value);
        try {
          const doc = await api("/api/documents/upload", { method: "POST", form });
          toast("Details extracted — please review", "ok"); refreshCount();
          const holder = document.createElement("div"); out.innerHTML = ""; out.appendChild(holder);
          Review.render(holder, doc, { role: "staff", suggested: doc.suggested_patient, backLabel: "Upload another", back: () => go("upload") });
        } catch (e) { out.innerHTML = ""; fail(e); }
      }
    },

    async docs() {
      view.innerHTML = `<div class="page-head"><div><h1>My documents</h1><p>Track each document through review and doctor verification. Documents sent back need your correction.</p></div></div>
        <div class="card"><div class="tabs" id="d-tabs">${[["", "All"], ["rejected", "Sent back"], ["pending", "Needs review"], ["submitted", "With doctor"], ["verified", "Verified"]].map(([s, l], i) => `<button data-s="${s}" class="${i ? "" : "on"}">${l}</button>`).join("")}</div><div id="d-list"></div></div>`;
      const load = async s => {
        const docs = await api("/api/documents?mine=true" + (s ? "&status=" + s : ""));
        $("#d-list").innerHTML = docs.length ? docs.map(d => row({ id: d.id, doc_type: d.doc_type, subject: d.extracted?.subject?.value, patient_name: d.patient_name, date: d.doc_date,
          flags: d.flags.length, status: d.status, note: d.verifier_note })).join("") : `<div class="empty">Nothing here yet.</div>`;
        wireDocs($("#d-list"), () => go("docs"));
      };
      $$("#d-tabs button").forEach(b => b.onclick = () => { $$("#d-tabs button").forEach(x => x.classList.toggle("on", x === b)); load(b.dataset.s).catch(fail); });
      await load("");
    },

    async patients(id) { await Views.patients(view, { role: "staff", startId: id, onOpenDoc: (d, pid) => openDoc(d, () => go("patients", pid)) }); },
    async timeline() { Views.timelinePage(view, { role: "staff", onOpenDoc: d => openDoc(d, () => go("timeline")), onOpenPatient: pid => go("patients", pid) }); },
    async documents() { await Views.documents(view, { role: "staff", onOpenDoc: d => openDoc(d, () => go("documents")) }); },
    async ask() { Medocs.ragView(view, { onOpenDoc: d => openDoc(d, () => go("ask")) }); },
    async activity() { await Views.activity(view); },
    async profile() { await Views.profile(view); },
  };

  function go(id, arg) { setActive(id); history.replaceState(null, "", "#" + id); refreshCount(); Promise.resolve(views[id](arg)).catch(fail); }
  $$(".nav a").forEach(a => a.onclick = () => go(a.dataset.view));
  go(views[location.hash.slice(1)] ? location.hash.slice(1) : "overview");
})();
