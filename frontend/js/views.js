/* Views shared by the doctor and staff workspaces (and profile, which admins use too). */
const Views = (() => {
  const { api, $, $$, esc, fmtDate, fmtDateTime, ago, avatar, badge, toast, fail } = Medocs;

  /* =================================================== patients: directory + record */
  async function patients(root, { role, onOpenDoc, startId = null }) {
    async function list() {
      root.innerHTML = `
        <div class="page-head"><div><h1>Patients</h1><p>Open a patient to see their record, timeline and documents.</p></div><button class="btn" id="add-pt">+ New patient</button></div>
        <div class="card"><div class="toolbar"><input type="search" id="pt-q" placeholder="Search name, MRN or phone…">
          <select id="pt-f"><option value="">All patients</option><option value="await">With documents awaiting</option></select><span class="spacer"></span><span class="small muted" id="pt-n"></span></div>
          <div class="table-wrap" id="pt-table"></div></div>`;
      const load = async () => {
        try {
          let ps = await api("/api/patients?q=" + encodeURIComponent($("#pt-q").value));
          if ($("#pt-f").value === "await") ps = ps.filter(p => p.awaiting_count);
          $("#pt-n").textContent = `${ps.length} patient${ps.length === 1 ? "" : "s"}`;
          $("#pt-table").innerHTML = ps.length ? `<table><thead><tr><th>Patient</th><th>Age / gender</th><th>Blood group</th><th>Phone</th><th>Documents</th><th>Status</th></tr></thead><tbody>${ps.map(p => `
            <tr class="click" data-id="${p.id}"><td><div class="pt-name">${avatar(p.full_name, "sm")}<div><b>${esc(p.full_name)}</b><small>${esc(p.mrn)}</small></div></div></td>
            <td>${p.age ?? "-"} · ${esc(p.gender) || "-"}</td><td>${esc(p.blood_group) || "-"}</td><td>${esc(p.phone) || "-"}</td><td>${p.document_count}</td>
            <td>${p.awaiting_count ? `<span class="badge pending">${p.awaiting_count} awaiting</span>` : `<span class="badge verified">up to date</span>`}</td></tr>`).join("")}</tbody></table>`
            : `<div class="empty">No patients found.</div>`;
          $$("tr.click", root).forEach(tr => tr.onclick = () => record(+tr.dataset.id));
        } catch (e) { fail(e); }
      };
      let t; $("#pt-q").oninput = () => { clearTimeout(t); t = setTimeout(load, 230); };
      $("#pt-f").onchange = load;
      $("#add-pt").onclick = () => Medocs.patientForm(load);
      load();
    }

    async function record(id, tab = "timeline") {
      root.innerHTML = `<p><span class="spinner"></span> Loading record…</p>`;
      let p, tl;
      try { [p, tl] = await Promise.all([api("/api/patients/" + id), api("/api/timeline?patient_id=" + id)]); }
      catch (e) { fail(e); return list(); }
      const docs = p.documents;
      const nextAppt = ev => ev.filter(e => e.upcoming && e.type === "Appointment").sort((a, b) => a.date.localeCompare(b.date))[0];
      const lastEv = ev => ev.filter(e => !e.upcoming && e.type !== "Registration").sort((a, b) => b.date.localeCompare(a.date))[0];
      const kpiText = ev => ({ last: lastEv(ev) ? `${fmtDate(lastEv(ev).date)}` : "-", lastType: lastEv(ev)?.type || "No visits yet", next: nextAppt(ev) ? fmtDate(nextAppt(ev).date) : "None booked" });
      const k = kpiText(tl.events);
      root.innerHTML = `
        <div class="page-head"><button class="btn ghost sm" id="rec-back">← All patients</button></div>
        <div class="card"><div class="banner">${avatar(p.full_name, "lg")}
          <div class="grow"><h2>${esc(p.full_name)} <span class="ocr-tag">${esc(p.mrn)}</span></h2>
            <div class="meta">${p.age ?? "-"} years · ${esc(p.gender) || "-"} · Blood group ${esc(p.blood_group) || "-"}</div>
            <div class="meta">${esc(p.phone) || "-"} · ${esc(p.address) || "-"}</div></div>
          <div class="actions" style="margin:0"><button class="btn ghost sm" id="rec-edit">Edit details</button><button class="btn ghost sm" id="rec-print">Print summary</button></div>
          <div class="kpis">
            <div class="kpi"><div class="n">${docs.length}</div><div class="l">Documents</div></div>
            <div class="kpi"><div class="n">${docs.filter(d => d.status === "verified").length}</div><div class="l">Verified</div></div>
            <div class="kpi"><div class="n">${docs.filter(d => d.status !== "verified").length}</div><div class="l">Awaiting</div></div>
            <div class="kpi"><div class="n" id="k-last" style="font-size:1rem">${k.last}</div><div class="l" id="k-last-t">${esc(k.lastType)}</div></div>
            <div class="kpi"><div class="n" id="k-next" style="font-size:1rem">${k.next}</div><div class="l">Next appointment</div></div></div></div></div>
        <div class="tabs" id="rec-tabs">${[["timeline", "Timeline"], ["documents", `Documents (${docs.length})`], ["ask", "Ask this record"], ["details", "Details"]].map(([t, l]) => `<button data-tab="${t}" class="${t === tab ? "on" : ""}">${l}</button>`).join("")}</div>
        <div id="rec-pane"></div>`;
      $("#rec-back").onclick = list;
      $("#rec-edit").onclick = () => Medocs.patientForm(() => record(id, currentTab), p);
      $("#rec-print").onclick = () => { switchTab("timeline"); setTimeout(() => window.print(), 250); };

      let currentTab = tab;
      function switchTab(t) {
        currentTab = t;
        $$("#rec-tabs button").forEach(b => b.classList.toggle("on", b.dataset.tab === t));
        const pane = $("#rec-pane");
        if (t === "timeline") {
          Timeline.mount(pane, { patientId: id, role, data: tl, onOpenDoc: d => onOpenDoc(d, id),
            onChanged: d => { tl = d; const kk = kpiText(d.events); $("#k-last").textContent = kk.last; $("#k-last-t").textContent = kk.lastType; $("#k-next").textContent = kk.next; } });
        } else if (t === "documents") {
          pane.innerHTML = `<div class="card">${docs.length ? `<div class="table-wrap"><table><thead><tr><th>Document</th><th>Type</th><th>Date</th><th>Status</th><th>Uploaded by</th></tr></thead><tbody>${docs.map(d => `
            <tr class="click" data-doc="${d.id}"><td><b>${esc((d.extracted?.subject?.value) || d.doc_type)}</b><div class="small muted">${esc(d.filename)}</div></td><td>${esc(d.doc_type)}</td><td>${fmtDate(d.doc_date)}</td><td>${badge(d.status)}</td><td>${esc(d.uploaded_by) || "-"}</td></tr>`).join("")}</tbody></table></div>` : `<div class="empty">No documents yet.</div>`}</div>`;
          $$("[data-doc]", pane).forEach(tr => tr.onclick = () => onOpenDoc(+tr.dataset.doc, id));
        } else if (t === "ask") {
          Medocs.ragView(pane, { patientId: id, onOpenDoc: d => onOpenDoc(d, id) });
        } else {
          pane.innerHTML = `<div class="card"><dl class="profile-grid">
            <div><dt>Record number</dt><dd>${esc(p.mrn)}</dd></div><div><dt>Age</dt><dd>${p.age ?? "-"}</dd></div><div><dt>Gender</dt><dd>${esc(p.gender) || "-"}</dd></div>
            <div><dt>Date of birth</dt><dd>${fmtDate(p.dob)}</dd></div><div><dt>Blood group</dt><dd>${esc(p.blood_group) || "-"}</dd></div><div><dt>Phone</dt><dd>${esc(p.phone) || "-"}</dd></div>
            <div><dt>Address</dt><dd>${esc(p.address) || "-"}</dd></div><div><dt>Registered</dt><dd>${fmtDate(p.created_at)}</dd></div></dl></div>`;
        }
      }
      $$("#rec-tabs button").forEach(b => b.onclick = () => switchTab(b.dataset.tab));
      switchTab(tab);
    }

    startId ? record(startId) : list();
  }

  /* =================================================== documents archive */
  async function documents(root, { role, onOpenDoc }) {
    root.innerHTML = `
      <div class="page-head"><div><h1>Documents</h1><p>Every uploaded document, searchable by patient, type, status and date.</p></div></div>
      <div class="card"><div class="toolbar">
        <input type="search" id="d-q" placeholder="Search file, patient or MRN…">
        <select id="d-type"><option value="">All types</option>${Medocs.DOC_TYPES.map(t => `<option>${t}</option>`).join("")}</select>
        <select id="d-status"><option value="">Any status</option><option value="pending">Pending review</option><option value="submitted">With doctor</option><option value="verified">Verified</option><option value="rejected">Sent back</option></select>
        <label class="small" style="margin:0">From <input type="date" id="d-from" style="width:auto"></label>
        <label class="small" style="margin:0">To <input type="date" id="d-to" style="width:auto"></label>
        <span class="spacer"></span><span class="small muted" id="d-n"></span></div><div class="table-wrap" id="d-table"></div></div>`;
    const load = async () => {
      const qs = new URLSearchParams();
      [["q", "#d-q"], ["doc_type", "#d-type"], ["status", "#d-status"], ["date_from", "#d-from"], ["date_to", "#d-to"]].forEach(([k, s]) => { if ($(s).value) qs.set(k, $(s).value); });
      try {
        const ds = await api("/api/documents?" + qs);
        $("#d-n").textContent = `${ds.length} document${ds.length === 1 ? "" : "s"}`;
        $("#d-table").innerHTML = ds.length ? `<table><thead><tr><th>Document</th><th>Patient</th><th>Type</th><th>Doc date</th><th>Status</th><th>Flags</th><th>Uploaded by</th></tr></thead><tbody>${ds.map(d => `
          <tr class="click" data-doc="${d.id}"><td><b>${esc(d.extracted?.subject?.value || d.doc_type)}</b>${d.ocr_used ? ` <span class="ocr-tag">OCR</span>` : ""}<div class="small muted">${esc(d.filename)}</div></td>
          <td>${esc(d.patient_name) || `<span class="muted">not linked</span>`}<div class="small muted">${esc(d.patient_mrn || "")}</div></td><td>${esc(d.doc_type)}</td><td>${fmtDate(d.doc_date)}</td><td>${badge(d.status)}</td>
          <td>${d.flags.length ? `<span class="badge pending">${d.flags.length}</span>` : "-"}</td><td>${esc(d.uploaded_by) || "-"}</td></tr>`).join("")}</tbody></table>` : `<div class="empty">No documents match these filters.</div>`;
        $$("[data-doc]", root).forEach(tr => tr.onclick = () => onOpenDoc(+tr.dataset.doc));
      } catch (e) { fail(e); }
    };
    let t; $("#d-q").oninput = () => { clearTimeout(t); t = setTimeout(load, 230); };
    ["#d-type", "#d-status", "#d-from", "#d-to"].forEach(s => $(s).onchange = load);
    load();
  }

  /* =================================================== hospital-wide timeline */
  function timelinePage(root, { role, onOpenDoc, onOpenPatient }) {
    root.innerHTML = `<div class="page-head"><div><h1>Timeline</h1><p>Everything happening across patients: verified documents, appointments and notes, newest first.</p></div></div><div class="card" id="tlp"></div>`;
    Timeline.mount($("#tlp"), { role, onOpenDoc: d => onOpenDoc(d), onOpenPatient });
  }

  /* =================================================== my activity */
  const ACTIONS = {
    login: ["🔑", "Signed in"], login_failed: ["⚠️", "Failed sign-in"], document_uploaded: ["📤", "Uploaded"], document_viewed: ["👁️", "Opened"],
    document_downloaded: ["⬇️", "Downloaded"], document_reviewed: ["✏️", "Reviewed details of"], document_submitted: ["📨", "Submitted for verification"],
    document_verified: ["✅", "Verified"], document_rejected: ["↩️", "Sent back"], patient_created: ["🆕", "Registered patient"],
    patient_viewed: ["🧑‍⚕️", "Opened patient"], patient_updated: ["✏️", "Updated patient"], rag_search: ["🔎", "Searched records for"],
    timeline_entry_added: ["📝", "Added timeline entry"], timeline_entry_removed: ["🗑️", "Removed timeline entry"], password_changed: ["🔒", "Changed password"],
  };
  async function activity(root) {
    root.innerHTML = `<div class="page-head"><div><h1>My activity</h1><p>A private record of what you have done in MEDOCS. Administrators can see it in the activity log.</p></div></div><div id="act"></div>`;
    const rows = await api("/api/auth/activity?limit=200");
    const week = Date.now() - 7 * 864e5;
    const recent = rows.filter(r => new Date(r.created_at + "Z") > week);
    const count = (...a) => recent.filter(r => a.includes(r.action)).length;
    const stat = (n, l, cls = "") => `<div class="stat ${cls}"><div class="n">${n}</div><div class="l">${l}</div></div>`;
    $("#act").innerHTML = `<div class="stats">${stat(recent.length, "Actions this week")}${stat(count("login"), "Sign-ins this week")}
      ${stat(count("document_uploaded", "document_verified", "document_submitted", "document_rejected"), "Documents handled this week", "good")}${stat(count("rag_search"), "Record searches")}</div>
      <div class="card"><h3>Recent activity</h3>${rows.length ? rows.map(r => { const [ico, label] = ACTIONS[r.action] || ["•", r.action.replace(/_/g, " ")];
        return `<div class="act-row"><span class="act-ico">${ico}</span><div class="grow"><div><b>${esc(label)}</b> ${esc(r.detail)}</div><div class="s">${fmtDateTime(r.created_at)}</div></div><span class="small muted">${ago(r.created_at)}</span></div>`; }).join("") : `<div class="empty">No activity yet.</div>`}</div>`;
  }

  /* =================================================== profile + change password */
  async function profile(root) {
    const me = await api("/api/auth/me");
    root.innerHTML = `
      <div class="page-head"><div><h1>My profile</h1><p>Your account details and password.</p></div></div>
      <div class="grid2 even">
        <div class="card"><div class="prof-head">${avatar(me.full_name, "lg")}<div><h2 style="font-size:1.25rem">${esc(me.full_name)}</h2><span class="badge role">${esc(Medocs.ROLE_LABEL[me.role])}</span></div></div>
          <dl class="profile-grid"><div><dt>Username</dt><dd>${esc(me.username)}</dd></div><div><dt>Department</dt><dd>${esc(me.department) || "-"}</dd></div>
            <div><dt>Account created</dt><dd>${fmtDate(me.created_at)}</dd></div><div><dt>Status</dt><dd>${me.is_active ? "Active" : "Deactivated"}</dd></div></dl></div>
        <div class="card"><h3>Change password</h3>
          <div class="field"><label>Current password</label><input type="password" id="pw0" autocomplete="current-password"></div>
          <div class="field"><label>New password (min 8 characters)</label><input type="password" id="pw1" autocomplete="new-password"></div>
          <div class="field"><label>Repeat new password</label><input type="password" id="pw2" autocomplete="new-password"></div>
          <button class="btn" id="pw-save">Update password</button></div></div>`;
    $("#pw-save").onclick = async () => {
      const a = $("#pw0").value, b = $("#pw1").value, c = $("#pw2").value;
      if (b.length < 8) return toast("New password must be at least 8 characters", "err");
      if (b !== c) return toast("The two new passwords do not match", "err");
      try { await api("/api/auth/change-password", { method: "POST", body: { current_password: a, new_password: b } });
        toast("Password updated", "ok"); ["#pw0", "#pw1", "#pw2"].forEach(s => $(s).value = ""); } catch (e) { fail(e); }
    };
  }

  return { patients, documents, timelinePage, activity, profile };
})();
