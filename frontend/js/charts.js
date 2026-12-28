/* Small dependency-free charts (HTML/CSS + one SVG layer). Thin rounded marks, recessive grid, hover tooltips,
   a legend whenever there is more than one series, and a text label beside every colour. */
const Charts = (() => {
  const { esc } = Medocs;
  const dlabel = iso => new Date(iso + "T00:00:00").toLocaleDateString("en-IN", { day: "numeric", month: "short" });
  const STATUS_COLORS = { pending: "#c98a1b", submitted: "#2f5fa8", verified: "#3a8f6b", rejected: "#d9694f" };

  function scale(max) {
    const step = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000].find(s => s * 4 >= max) || 1000;
    return { step, top: step * 4 };
  }
  const grid = ({ step, top }) => `<div class="grid">${[0, 1, 2, 3, 4].map(k => `<div style="bottom:${k * 25}%">${k ? `<span>${k * step}</span>` : ""}</div>`).join("")}</div>`;
  const xaxis = rows => {
    const n = rows.length, idx = [0, .25, .5, .75, 1].map(f => Math.round(f * (n - 1)));
    return `<div class="xaxis">${idx.map(i => `<span>${dlabel(rows[i].date)}</span>`).join("")}</div>`;
  };
  const empty = text => `<div class="empty small">${esc(text)}</div>`;

  /** Vertical bars, one per day. rows: [{date, ...}] */
  function bars(rows, { value, tip }) {
    if (!rows.length || !rows.some(r => value(r) > 0)) return empty("Nothing to show in this period yet.");
    const sc = scale(Math.max(...rows.map(value)));
    return `<div class="chart"><div class="plot">${grid(sc)}<div class="cols" style="--n:${rows.length}">${rows.map(r =>
      `<div class="col" data-tip="${esc(tip(r))}"><i style="height:${(value(r) / sc.top) * 100}%"></i></div>`).join("")}</div></div>${xaxis(rows)}</div>`;
  }

  /** Multi-series line chart. series: [{key, label, color}] */
  function lines(rows, series, { tipTitle = r => dlabel(r.date) } = {}) {
    if (!rows.length || !series.some(s => rows.some(r => r[s.key] > 0))) return empty("Nothing to show in this period yet.");
    const sc = scale(Math.max(...series.flatMap(s => rows.map(r => r[s.key]))));
    const n = rows.length, X = i => ((i + .5) / n) * 100, Y = v => 100 - (v / sc.top) * 100;
    const legend = series.length > 1 ? `<div class="legend" style="margin-bottom:.6rem">${series.map(s => `<span style="--c:${s.color}"><em></em>${esc(s.label)}</span>`).join("")}</div>` : "";
    return `<div class="chart linechart">${legend}<div class="plot">${grid(sc)}
      <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">${series.map(s =>
        `<polyline stroke="${s.color}" points="${rows.map((r, i) => `${X(i).toFixed(2)},${Y(r[s.key]).toFixed(2)}`).join(" ")}"/>`).join("")}</svg>
      <div class="cols" style="--n:${n}">${rows.map(r =>
        `<div class="col" data-tip="${esc(tipTitle(r) + "\n" + series.map(s => `${s.label}: ${r[s.key]}`).join("\n"))}"></div>`).join("")}</div></div>${xaxis(rows)}</div>`;
  }

  /** Grouped bars: one thin bar per series for each day. series: [{key, label, color}] */
  function groupBars(rows, series) {
    if (!rows.length || !series.some(s => rows.some(r => r[s.key] > 0))) return empty("Nothing to show in this period yet.");
    const sc = scale(Math.max(...series.flatMap(s => rows.map(r => r[s.key]))));
    const legend = `<div class="legend" style="margin-bottom:.6rem">${series.map(s => `<span style="--c:${s.color}"><em></em>${esc(s.label)}</span>`).join("")}</div>`;
    return `<div class="chart">${legend}<div class="plot">${grid(sc)}<div class="cols" style="--n:${rows.length}">${rows.map(r =>
      `<div class="col multi" data-tip="${esc(dlabel(r.date) + "\n" + series.map(s => `${s.label}: ${r[s.key]}`).join("\n"))}">${series.map(s =>
        `<i style="height:${(r[s.key] / sc.top) * 100}%;background:${s.color}"></i>`).join("")}</div>`).join("")}</div></div>${xaxis(rows)}</div>`;
  }

  /** Horizontal bars with the value printed at the end. items: [{label, count}] */
  function hbars(items) {
    if (!items.length) return empty("No documents yet.");
    const max = Math.max(...items.map(i => i.count));
    return items.map(i => `<div class="hrow"><span>${esc(i.label)}</span><div class="track"><i style="width:${(i.count / max) * 100}%"></i></div><b>${i.count}</b></div>`).join("");
  }

  /** One segmented bar + legend with counts. items: [{label, count, color}] */
  function segments(items) {
    const total = items.reduce((a, b) => a + b.count, 0);
    if (!total) return empty("No documents yet.");
    return `<div class="seg" role="img" aria-label="Documents by status">${items.filter(i => i.count).map(i =>
      `<i style="--c:${i.color};flex:${i.count}" data-tip="${esc(i.label)}: ${i.count}"></i>`).join("")}</div>
      <div class="legend">${items.map(i => `<span style="--c:${i.color}"><em></em>${esc(i.label)} <b>${i.count}</b></span>`).join("")}</div>`;
  }

  /* one shared tooltip for everything with data-tip */
  let tip;
  document.addEventListener("mousemove", e => {
    const el = e.target.closest && e.target.closest("[data-tip]");
    if (!el) { if (tip) tip.style.display = "none"; return; }
    if (!tip) { tip = document.createElement("div"); tip.id = "ctip"; document.body.appendChild(tip); }
    tip.textContent = el.dataset.tip; tip.style.display = "block";
    tip.style.left = Math.max(8, Math.min(e.clientX + 14, innerWidth - tip.offsetWidth - 8)) + "px";
    tip.style.top = Math.max(8, e.clientY - tip.offsetHeight - 12) + "px";
  });

  return { bars, groupBars, lines, hbars, segments, STATUS_COLORS, dlabel };
})();
