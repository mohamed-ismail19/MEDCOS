/* Document review screen: original on the left, auto-filled details on the right.
   Used by staff (edit + submit) and doctors (verify / send back). */
const Review = (() => {
  const { api, $, $$, esc, toast, fail, badge, fieldsForm, readFields, flagsList, viewerHtml, wireViewer, fmtDate, fmtDateTime } = Medocs;

  async function open(root, docId, opts) {
    root.innerHTML = `<p><span class="spinner"></span> Loading document…</p>`;
    try { render(root, await api("/api/documents/" + docId), opts); }
    catch (e) { fail(e); opts.back && opts.back(); }
  }

  function stepper(status) {
    const names = ["Uploaded", "Staff review", "With doctor", "Verified"];
    const at = { pending: 1, rejected: 1, submitted: 2, verified: 3 }[status] ?? 0;
    return `<div class="steps">${names.map((n, i) => `<span class="step ${i < at || (status === "verified" && i === 3) ? "done" : i === at ? "now" : ""} ${status === "rejected" && i === 1 ? "bad" : ""}"><b>${i < at || (status === "verified" && i === 3) ? "✓" : i + 1}</b>${n}${status === "rejected" && i === 1 ? " (sent back)" : ""}</span>`).join("")}</div>`;
  }

  /** `doc` may come straight from the upload response (then opts.suggested holds a matching patient). */
  async function render(root, doc, opts) {
    const { role, back, backLabel = "← Back", afterDecision } = opts;
    const editable = (role === "staff" && ["pending", "rejected"].includes(doc.status)) || (role === "doctor" && doc.status === "submitted");
    const suggested = opts.suggested || null;

    let patients = [];
    if (role === "staff" && editable) { try { patients = await api("/api/patients"); } catch { /* ignore */ } }

    const linked = doc.patient || (doc.patient_id ? patients.find(p => p.id === doc.patient_id) : null);
    const linkBox = role === "staff" && editable ? `
      <div class="link-box"><label>Patient record</label>
        ${suggested && !doc.patient_id ? `<p class="small" style="margin-bottom:.5rem">💡 Possible match found: <b>${esc(suggested.full_name)}</b> (${esc(suggested.mrn)})</p>` : ""}
        <select id="r-patient"><option value="">— choose patient —</option>
          <option value="__new__">＋ Create new patient from these details</option>
          ${patients.map(p => `<option value="${p.id}" ${(doc.patient_id === p.id || (!doc.patient_id && suggested?.id === p.id)) ? "selected" : ""}>${esc(p.full_name)} · ${esc(p.mrn)}</option>`).join("")}</select></div>`
      : `<div class="link-box"><label>Patient record</label><b>${linked ? esc(linked.full_name) + " · " + esc(linked.mrn) : "Not linked"}</b></div>`;

    root.innerHTML = `
      <div class="page-head"><div><button class="btn ghost sm" id="r-back">${esc(backLabel)}</button>
        <h1 style="margin-top:.7rem">${esc(doc.filename)} ${doc.ocr_used ? `<span class="ocr-tag">OCR</span>` : ""}</h1>
        <p>${badge(doc.status)} &nbsp; Uploaded by ${esc(doc.uploaded_by || "-")} · ${fmtDateTime(doc.created_at)}${doc.verified_by ? ` · ${doc.status === "verified" ? "Verified" : "Reviewed"} by ${esc(doc.verified_by)}` : ""}</p>
        ${stepper(doc.status)}</div></div>
      <div class="split">
        <div id="r-viewer"><p><span class="spinner"></span></p></div>
        <div class="card">
          ${doc.status === "rejected" && doc.verifier_note ? `<div class="note-box"><b>Sent back by the doctor:</b><br>${esc(doc.verifier_note)}</div>` : ""}
          ${doc.status === "verified" && doc.verifier_note ? `<div class="note-box" style="background:var(--green-soft);border-color:var(--sage)"><b>Doctor's note:</b> ${esc(doc.verifier_note)}</div>` : ""}
          <h3>Auto-filled details</h3>
          <p class="small muted" style="margin-bottom:1rem">${editable ? "Values read from the document are marked with a teal edge. Please check and correct anything that looks wrong." : "This document is read-only in its current state."}</p>
          ${flagsList(doc.flags)}
          ${linkBox}
          <div id="r-form">${fieldsForm(doc, editable)}</div>
          ${role === "doctor" && editable ? `<div class="field"><label>Verification note (required when sending back)</label><textarea id="r-note" placeholder="What should the staff member correct?"></textarea></div>` : ""}
          <div class="actions" id="r-actions"></div>
        </div>
      </div>`;

    $("#r-back").onclick = () => back && back();
    viewerHtml(doc).then(html => { const v = $("#r-viewer"); if (v) { v.innerHTML = html; wireViewer(v); } });

    const actions = $("#r-actions");
    const original = Object.fromEntries(Object.entries(doc.extracted || {}).map(([k, v]) => [k, String(v.value ?? "")]));

    /** staff: save everything shown; doctor: only what the doctor changed */
    const savePayload = () => {
      const r = readFields($("#r-form"));
      let fields = r.fields;
      if (role === "doctor") fields = Object.fromEntries(Object.entries(fields).filter(([k, v]) => v !== (original[k] ?? "")));
      const body = { fields, doc_type: r.doc_type, doc_date: r.doc_date };
      if (role === "staff") {
        const sel = $("#r-patient")?.value;
        if (sel === "__new__") body.create_patient = true;
        else if (sel) body.patient_id = +sel;
      }
      return body;
    };
    const busy = (btn, on, text) => { btn.disabled = on; if (text) btn.dataset.t = btn.dataset.t || btn.textContent; btn.textContent = on ? (text || "Working…") : btn.dataset.t || btn.textContent; };

    if (role === "staff" && editable) {
      actions.innerHTML = `<button class="btn ghost" id="a-save">Save changes</button><button class="btn" id="a-submit">Save &amp; submit for verification</button>`;
      $("#a-save").onclick = async e => {
        busy(e.target, true, "Saving…");
        try { await api("/api/documents/" + doc.id, { method: "PATCH", body: savePayload() }); toast("Changes saved", "ok"); open(root, doc.id, opts); }
        catch (ex) { fail(ex); busy(e.target, false); }
      };
      $("#a-submit").onclick = async e => {
        busy(e.target, true, "Submitting…");
        try {
          await api("/api/documents/" + doc.id, { method: "PATCH", body: savePayload() });
          await api(`/api/documents/${doc.id}/submit`, { method: "POST" });
          toast("Submitted to the doctor for verification", "ok"); back && back();
        } catch (ex) { fail(ex); busy(e.target, false); }
      };
    } else if (role === "doctor" && editable) {
      actions.innerHTML = `<button class="btn danger" id="a-reject">Send back for correction</button><button class="btn" id="a-approve">✓ Verify &amp; add to timeline</button>`;
      const decide = async (approve, btn) => {
        const note = $("#r-note").value.trim();
        if (!approve && !note) { $("#r-note").focus(); return toast("Please write a note explaining what to correct", "err"); }
        busy(btn, true, "Working…");
        try {
          const body = savePayload();
          if (Object.keys(body.fields).length) await api("/api/documents/" + doc.id, { method: "PATCH", body });
          await api(`/api/documents/${doc.id}/verify`, { method: "POST", body: { approve, note } });
          toast(approve ? "Document verified and added to the timeline" : "Sent back to staff", "ok"); (afterDecision || back || (() => { }))();
        } catch (ex) { fail(ex); busy(btn, false); }
      };
      $("#a-approve").onclick = e => decide(true, e.target);
      $("#a-reject").onclick = e => decide(false, e.target);
    }
  }

  return { open, render };
})();
