/* Administrator workspace: overview, users & roles, team performance, activity log, profile.
   Admins see aggregated numbers only - never patient names or document content. */
(() => {
  const { api, $, $$, esc, toast, fail, modal, fmtDateTime, setActive, avatar } = Medocs;
  const me = Medocs.mountShell({ role: "admin", title: "Administration", navItems: [
    { section: "Administration" },
    { id: "overview", icon: "📊", label: "Overview" }, { id: "users", icon: "👥", label: "Users & roles" },
    { id: "reports", icon: "📈", label: "Team performance" }, { id: "logs", icon: "🧾", label: "Activity log" },
    { section: "Account" },
    { id: "profile", icon: "👤", label: "My profile" }] });
  if (!me) return;
  const view = $("#view");
  const stat = (n, l, sub = "", cls = "") => `<div class="stat ${cls}"><div class="n">${n}</div><div class="l">${l}</div>${sub ? `<div class="sub">${sub}</div>` : ""}</div>`;

  const views = {
    async overview() {
      view.innerHTML = `<p><span class="spinner"></span></p>`;
      const [s, r, sys] = await Promise.all([api("/api/admin/stats"), api("/api/admin/reports?days=30"), api("/api/admin/system")]);
      view.innerHTML = `
        <div class="hero"><div><h1>Administration overview</h1><p>System usage at a glance. Patient content is not visible to administrators.</p></div>
          <button class="btn" id="new-user-hero">+ New user</button></div>
        <div class="stats">${stat(s.users.doctor, "Doctors")}${stat(s.users.staff, "Nurses / staff")}${stat(s.users.admin, "Administrators")}${stat(s.patients, "Patients")}
          ${stat(s.documents.total, "Documents", `${s.documents.verified} verified`)}${stat(s.failed_logins, "Failed sign-ins", "all time", s.failed_logins ? "warn" : "good")}</div>
        <div class="grid2"><div class="card"><div class="card-head"><h3>Uploads and verifications</h3><small>last 30 days</small></div>
            ${Charts.groupBars(r.daily, [{ key: "uploaded", label: "Uploaded", color: "#1f8a8a" }, { key: "verified", label: "Verified", color: "#c9821b" }])}</div>
          <div class="card"><h3>Document pipeline</h3>${Charts.segments([["pending", "Staff review"], ["submitted", "With doctor"], ["verified", "Verified"], ["rejected", "Sent back"]].map(([k, l]) => ({ label: l, count: s.documents[k], color: Charts.STATUS_COLORS[k] })))}
            <h3 style="margin-top:1.3rem">Documents by type</h3>${Charts.hbars(r.by_type.map(x => ({ label: x.type, count: x.count })))}</div></div>
        <div class="card"><h3>System status</h3><dl class="sysgrid">
          <div><dt>Database</dt><dd>${esc(sys.database)}</dd></div><div><dt>OCR engine</dt><dd>${esc(sys.ocr || "not installed")}</dd></div>
          <div><dt>Gemini (optional)</dt><dd>${esc(sys.gemini)}</dd></div>
          <div><dt>Trained models</dt><dd>${sys.trained_models ? [["doc_type", "Type classifier"], ["tagger", "Field tagger"], ["answer", "Answer model"]].map(([k, l]) => `${l}: ${sys.trained_models[k] ? "ready" : "missing"}`).join("<br>") : "-"}</dd></div><div><dt>Stored files</dt><dd>${sys.stored_files} (${sys.storage_mb} MB)</dd></div></dl></div>`;
      $("#new-user-hero").onclick = () => { go("users"); setTimeout(() => $("#new-user")?.click(), 400); };
    },

    async users() {
      view.innerHTML = `
        <div class="page-head"><div><h1>Users &amp; roles</h1><p>Create accounts and control who can sign in to which portal.</p></div><button class="btn" id="new-user">+ New user</button></div>
        <div class="card"><div class="toolbar"><select id="u-role"><option value="">All roles</option><option value="doctor">Doctors</option><option value="staff">Nurses / staff</option><option value="admin">Administrators</option></select></div>
          <div class="table-wrap" id="u-table"></div></div>`;
      const load = async () => {
        const list = await api("/api/admin/users" + ($("#u-role").value ? "?role=" + $("#u-role").value : ""));
        $("#u-table").innerHTML = `<table><thead><tr><th>Name</th><th>Username</th><th>Role</th><th>Department</th><th>Status</th><th></th></tr></thead><tbody>${list.map(u => `
          <tr><td><div class="pt-name">${avatar(u.full_name, "sm")}<div><b>${esc(u.full_name)}</b></div></div></td><td>${esc(u.username)}</td><td><span class="badge role">${u.role === "staff" ? "nurse / staff" : u.role}</span></td><td>${esc(u.department) || "-"}</td>
          <td><span class="badge ${u.is_active ? "verified" : "off"}">${u.is_active ? "active" : "deactivated"}</span></td>
          <td style="white-space:nowrap"><button class="btn ghost sm" data-reset="${u.id}" data-name="${esc(u.full_name)}">Reset password</button>
            ${u.id === me.id ? "" : `<button class="btn ghost sm" data-toggle="${u.id}" data-active="${u.is_active}">${u.is_active ? "Deactivate" : "Activate"}</button>`}</td></tr>`).join("")}</tbody></table>`;
        $$("[data-toggle]").forEach(b => b.onclick = async () => {
          try { await api("/api/admin/users/" + b.dataset.toggle, { method: "PATCH", body: { is_active: b.dataset.active !== "true" } }); load(); } catch (e) { fail(e); }
        });
        $$("[data-reset]").forEach(b => b.onclick = () => resetPw(+b.dataset.reset, b.dataset.name));
      };
      $("#u-role").onchange = () => load().catch(fail);
      $("#new-user").onclick = () => newUser(load);
      await load();
    },

    async reports() {
      view.innerHTML = `<p><span class="spinner"></span></p>`;
      const r = await api("/api/admin/reports?days=30");
      const h = v => v == null ? "-" : v + " h";
      view.innerHTML = `
        <div class="page-head"><div><h1>Team performance</h1><p>Workload figures for the last 30 days. Aggregated only: no patient information.</p></div></div>
        <div class="grid2 even"><div class="card"><h3>Nurses / staff</h3><div class="table-wrap"><table><thead><tr><th>Name</th><th>Uploaded</th><th>Verified</th><th>Sent back</th><th>Open</th></tr></thead><tbody>
          ${r.staff.map(x => `<tr><td><b>${esc(x.name)}</b><div class="small muted">${esc(x.department)}</div></td><td>${x.uploaded}</td><td>${x.verified}</td><td>${x.sent_back}</td><td>${x.open}</td></tr>`).join("")}</tbody></table></div></div>
          <div class="card"><h3>Doctors</h3><div class="table-wrap"><table><thead><tr><th>Name</th><th>Verified</th><th>Sent back</th><th>Avg turnaround</th></tr></thead><tbody>
          ${r.doctors.map(x => `<tr><td><b>${esc(x.name)}</b><div class="small muted">${esc(x.department)}</div></td><td>${x.verified}</td><td>${x.sent_back}</td><td>${h(x.avg_hours)}</td></tr>`).join("")}</tbody></table></div></div></div>
        <div class="grid2 even"><div class="card"><div class="card-head"><h3>Sign-ins per day</h3><small>last 30 days</small></div>
            ${Charts.bars(r.daily, { value: x => x.logins, tip: x => `${Charts.dlabel(x.date)}\n${x.logins} sign-ins${x.failed ? `\n${x.failed} failed` : ""}` })}</div>
          <div class="card"><div class="card-head"><h3>Documents uploaded per day</h3><small>last 30 days</small></div>
            ${Charts.bars(r.daily, { value: x => x.uploaded, tip: x => `${Charts.dlabel(x.date)}\n${x.uploaded} uploaded` })}</div></div>`;
    },

    async logs() {
      view.innerHTML = `
        <div class="page-head"><div><h1>Activity log</h1><p>Sign-ins, document access and changes across the system.</p></div></div>
        <div class="card"><div class="toolbar"><input type="search" id="l-user" placeholder="Filter by username…">
          <select id="l-act"><option value="">All actions</option>${["login", "login_failed", "login_wrong_portal", "user_created", "user_updated", "patient_created", "patient_viewed", "document_uploaded", "document_viewed", "document_downloaded", "document_reviewed", "document_submitted", "document_verified", "document_rejected", "rag_search", "timeline_entry_added", "password_changed"].map(a => `<option>${a}</option>`).join("")}</select></div>
          <div class="table-wrap" id="l-table"></div></div>`;
      const load = async () => {
        const qs = new URLSearchParams({ limit: 200 });
        if ($("#l-user").value) qs.set("username", $("#l-user").value);
        if ($("#l-act").value) qs.set("action", $("#l-act").value);
        const rows = await api("/api/admin/logs?" + qs);
        $("#l-table").innerHTML = rows.length ? `<table><thead><tr><th>Time</th><th>User</th><th>Role</th><th>Action</th><th>Detail</th></tr></thead><tbody>${rows.map(r => `
          <tr><td style="white-space:nowrap">${fmtDateTime(r.created_at)}</td><td>${esc(r.username) || "-"}</td><td>${esc(r.role) || "-"}</td>
          <td><span class="badge role">${esc(r.action.replace(/_/g, " "))}</span></td><td class="small">${esc(r.detail)}${r.target_id ? ` <span class="muted">(${esc(r.target_type)} #${r.target_id})</span>` : ""}</td></tr>`).join("")}</tbody></table>` : `<div class="empty">No activity matches.</div>`;
      };
      let t; $("#l-user").oninput = () => { clearTimeout(t); t = setTimeout(() => load().catch(fail), 250); };
      $("#l-act").onchange = () => load().catch(fail);
      await load();
    },

    async profile() { await Views.profile(view); },
  };

  function newUser(done) {
    const m = modal(`<h3>New user</h3>
      <div class="field"><label>Full name</label><input type="text" id="nu-name"></div>
      <div class="row"><div class="field"><label>Username</label><input type="text" id="nu-user" autocomplete="off"></div>
        <div class="field"><label>Role</label><select id="nu-role"><option value="doctor">Doctor</option><option value="staff">Nurse / assistant staff</option><option value="admin">Administrator</option></select></div></div>
      <div class="field"><label>Department</label><input type="text" id="nu-dept" placeholder="e.g. Cardiology"></div>
      <div class="field"><label>Temporary password (min 8 characters)</label><input type="text" id="nu-pw" autocomplete="off"></div>
      <div class="actions"><button class="btn ghost" id="nu-cancel">Cancel</button><button class="btn" id="nu-save">Create user</button></div>`);
    $("#nu-cancel", m.el).onclick = m.close;
    $("#nu-save", m.el).onclick = async () => {
      const g = id => $(id, m.el).value.trim();
      try {
        await api("/api/admin/users", { method: "POST", body: { full_name: g("#nu-name"), username: g("#nu-user"), role: g("#nu-role"), department: g("#nu-dept"), password: g("#nu-pw") } });
        m.close(); toast("User created", "ok"); done();
      } catch (e) { fail(e); }
    };
  }

  function resetPw(id, name) {
    const m = modal(`<h3>Reset password</h3><p class="small muted" style="margin-bottom:1rem">Set a new temporary password for ${esc(name)}.</p>
      <div class="field"><input type="text" id="rp-pw" placeholder="New password (min 8 characters)" autocomplete="off"></div>
      <div class="actions"><button class="btn ghost" id="rp-cancel">Cancel</button><button class="btn" id="rp-save">Reset</button></div>`);
    $("#rp-cancel", m.el).onclick = m.close;
    $("#rp-save", m.el).onclick = async () => {
      try { await api("/api/admin/users/" + id, { method: "PATCH", body: { password: $("#rp-pw", m.el).value } }); m.close(); toast("Password reset", "ok"); } catch (e) { fail(e); }
    };
  }

  function go(id) { setActive(id); history.replaceState(null, "", "#" + id); Promise.resolve(views[id]()).catch(fail); }
  $$(".nav a").forEach(a => a.onclick = () => go(a.dataset.view));
  go(views[location.hash.slice(1)] ? location.hash.slice(1) : "overview");
})();
