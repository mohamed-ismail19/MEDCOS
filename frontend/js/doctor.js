/* Doctor workspace: dashboard, verification queue, patients, timeline, documents, record search, activity, profile. */
(() => {
  const { api, $, $$, esc, fail, toast, badge, fmtDate, setActive, setCount } = Medocs;
  const me = Medocs.mountShell({ role: "doctor", title: "Doctor workspace", onPickPatient: id => go("patients", id), navItems: [
    { section: "Workspace" },
    { id: "overview", icon: "🏠", label: "Dashboard" }, { id: "queue", icon: "✅", label: "Verification queue" },
    { section: "Records" },
    { id: "patients", icon: "🧑‍⚕️", label: "Patients" }, { id: "timeline", icon: "🕒", label: "Timeline" },
    { id: "documents", icon: "🗂️", label: "Documents" }, { id: "ask", icon: "🔎", label: "Ask the records" },
    { section: "Account" },
    { id: "activity", icon: "📜", label: "My activity" }, { id: "profile", icon: "👤", label: "My profile" }] });
  if (!me) return;
  const view = $("#view");

  /* ---------- helpers ---------- */
  const docRow = d => { const [ico, c] = Timeline.meta(d.doc_type);
    return `<div class="mrow" data-doc="${d.id}"><span class="avatar sm" style="--av:${c}">${ico}</span>
      <div class="grow"><div class="t">${esc(d.subject || d.doc_type)}</div><div class="s">${esc(d.patient_name || "Not linked")} · ${esc(d.doc_type)} · ${fmtDate(d.date)}${d.uploaded_by ? " · by " + esc(d.uploaded_by) : ""}</div></div>
      ${d.flags ? `<span class="badge pending">${d.flags} to check</span>` : ""}${badge(d.status)}</div>`; };
  const stat = (n, l, sub = "", cls = "") => `<div class="stat ${cls}"><div class="n">${n}</div><div class="l">${l}</div>${sub ? `<div class="sub">${sub}</div>` : ""}</div>`;
  const greeting = () => { const h = new Date().getHours(); return h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening"; };

  function openDoc(id, back) {
    Review.open(view, id, { role: "doctor", back, backLabel: "← Back", afterDecision: async () => {
      try {
        const q = await api("/api/documents?status=submitted");
        if (q.length) { toast(`${q.length} more waiting - opening the next one`); openDoc(q[0].id, back); } else go("queue");
      } catch { back(); } } });
  }
  const wireDocs = (root, back) => $$("[data-doc]", root).forEach(el => el.onclick = () => openDoc(+el.dataset.doc, back));

  async function refreshCount() { try { setCount("queue", (await api("/api/documents?status=submitted")).length); } catch { /* ignore */ } }

  /* ---------- views ---------- */
  const views = {
    async overview() {
      view.innerHTML = `<p><span class="spinner"></span></p>`;
      const [s, tl] = await Promise.all([api("/api/insights/summary?days=30"), api("/api/timeline")]);
      const t = s.totals, back = () => go("overview");
      const upcoming = tl.events.filter(e => e.upcoming).sort((a, b) => a.date.localeCompare(b.date)).slice(0, 6);
      view.innerHTML = `
        <div class="hero"><div><h1>${greeting()}, ${esc(me.full_name.replace(/^Dr\.?\s*/, "Dr. "))}</h1>
          <p>${t.submitted ? `${t.submitted} document${t.submitted === 1 ? " is" : "s are"} waiting for your verification.` : "Your verification queue is clear."}</p></div>
          ${t.submitted ? `<button class="btn" id="verify-next">Verify next →</button>` : ""}</div>
        <div class="stats">${stat(t.submitted, "Awaiting verification", "", t.submitted ? "warn" : "good")}${stat(t.verified, "Verified documents", `${t.mine} by you`, "good")}
          ${stat(t.rejected, "Sent back to staff", "", t.rejected ? "bad" : "")}${stat(t.patients, "Patients")}
          ${stat(s.turnaround_hours == null ? "-" : s.turnaround_hours + " h", "Average turnaround", "upload to verification")}</div>
        <div class="grid2"><div class="card"><div class="card-head"><h3>Needs your attention</h3><small>flagged documents first</small></div>
            ${s.attention.length ? s.attention.map(docRow).join("") : `<div class="empty small">🎉 Nothing waiting.</div>`}</div>
          <div class="card"><h3>Pipeline</h3>${Charts.segments([["pending", "Staff review"], ["submitted", "With doctor"], ["verified", "Verified"], ["rejected", "Sent back"]].map(([k, l]) => ({ label: l, count: t[k], color: Charts.STATUS_COLORS[k] })))}
            <h3 style="margin-top:1.3rem">Documents by type</h3>${Charts.hbars(s.by_type.map(x => ({ label: x.type, count: x.count })))}</div></div>
        <div class="card"><div class="card-head"><h3>Uploads and verifications</h3><small>last 30 days</small></div>
          ${Charts.groupBars(s.daily, [{ key: "uploaded", label: "Uploaded", color: "#1f8a8a" }, { key: "verified", label: "Verified", color: "#c9821b" }])}</div>
        <div class="grid2 even"><div class="card"><h3>Recently verified</h3>${s.recent_verified.length ? s.recent_verified.map(docRow).join("") : `<div class="empty small">Nothing verified yet.</div>`}</div>
          <div class="card"><h3>Upcoming appointments</h3>${upcoming.length ? upcoming.map(e => `<div class="mrow" data-pt="${e.patient_id}"><span class="avatar sm" style="--av:#2f5fa8">📅</span>
            <div class="grow"><div class="t">${esc(e.patient_name)}</div><div class="s">${esc(e.title)} · ${fmtDate(e.date)} (${Timeline.rel(e.date)})</div></div></div>`).join("") : `<div class="empty small">No appointments booked.</div>`}</div></div>`;
      wireDocs(view, back);
      $$("[data-pt]", view).forEach(el => el.onclick = () => go("patients", +el.dataset.pt));
      $("#verify-next")?.addEventListener("click", () => openDoc(s.attention[0].id, back));
    },

    async queue() {
      view.innerHTML = `<div class="page-head"><div><h1>Verification queue</h1><p>Compare the original with the auto-filled details, then verify or send it back with a note.</p></div></div>
        <div class="card"><div class="tabs" id="q-tabs">${[["submitted", "Awaiting me"], ["verified", "Verified"], ["rejected", "Sent back"]].map(([s, l], i) => `<button data-s="${s}" class="${i ? "" : "on"}">${l}</button>`).join("")}</div><div id="q-list"></div></div>`;
      const load = async s => {
        const ds = await api("/api/documents?status=" + s);
        $("#q-list").innerHTML = ds.length ? ds.map(d => docRow({ id: d.id, doc_type: d.doc_type, subject: d.extracted?.subject?.value, patient_name: d.patient_name,
          date: d.doc_date, uploaded_by: d.uploaded_by, flags: d.flags.length, status: d.status })).join("") : `<div class="empty">${s === "submitted" ? "🎉 The queue is clear." : "No documents here."}</div>`;
        wireDocs($("#q-list"), () => go("queue"));
      };
      $$("#q-tabs button").forEach(b => b.onclick = () => { $$("#q-tabs button").forEach(x => x.classList.toggle("on", x === b)); load(b.dataset.s).catch(fail); });
      await load("submitted");
    },

    async patients(id) { await Views.patients(view, { role: "doctor", startId: id, onOpenDoc: (d, pid) => openDoc(d, () => go("patients", pid)) }); },
    async timeline() { Views.timelinePage(view, { role: "doctor", onOpenDoc: d => openDoc(d, () => go("timeline")), onOpenPatient: pid => go("patients", pid) }); },
    async documents() { await Views.documents(view, { role: "doctor", onOpenDoc: d => openDoc(d, () => go("documents")) }); },
    async ask() { Medocs.ragView(view, { onOpenDoc: d => openDoc(d, () => go("ask")) }); },
    async activity() { await Views.activity(view); },
    async profile() { await Views.profile(view); },
  };

  function go(id, arg) { setActive(id); history.replaceState(null, "", "#" + id); refreshCount(); Promise.resolve(views[id](arg)).catch(fail); }
  $$(".nav a").forEach(a => a.onclick = () => go(a.dataset.view));
  go(views[location.hash.slice(1)] ? location.hash.slice(1) : "overview");
})();
