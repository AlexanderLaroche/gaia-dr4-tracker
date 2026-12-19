// Dependency-free SVG step charts for the DR4 compact-object tracker.
(function () {
  const D = window.DATA;
  const DAY = 864e5;
  const t = (s) => Date.parse(s + "T00:00:00Z");
  const fmt = (ms) => new Date(ms).toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });
  const START = t(D.baseline.date);
  const lastDate = [...D.papers.map((p) => p.date), ...D.events.map((e) => e.date)].sort().pop();
  const END = t(lastDate) + 2 * DAY;
  const DR4 = t("2026-12-02");
  // Time before DR4 is on a log scale, log10(1 + days / TAU), so years spread out and the
  // last weeks before the release stay compact; time after DR4 is linear.
  const TAU = 365;
  const LOGSPAN = Math.log10(1 + (DR4 - START) / DAY / TAU);
  const NS = "http://www.w3.org/2000/svg";
  const el = (tag, attrs = {}, parent) => {
    const n = document.createElementNS(NS, tag);
    for (const k in attrs) n.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(n);
    return n;
  };
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  // Value of a step series at a given day: the last point on or before it.
  function valueAt(points, key, ms) {
    let v = 0;
    for (const p of points) { if (t(p.date) <= ms) v = p[key]; else break; }
    return v;
  }

  function niceMax(v) {
    if (v <= 5) return 5;
    const mag = Math.pow(10, Math.floor(Math.log10(v)));
    for (const m of [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10]) if (m * mag >= v) return m * mag;
  }

  /**
   * opts: { points, keys:[{key,label,color}], events:[...], log:boolean, eventsFor(ms) }
   */
  function stepChart(container, opts) {
    // Draw at the container's real width so 12px text stays 12px on phones;
    // redraw when the width changes.
    if (!container._ro) {
      container._ro = new ResizeObserver(() => {
        if (Math.abs(container.clientWidth - container._w) > 4) stepChart(container, container._opts);
      });
      container._ro.observe(container);
    }
    container._opts = opts;
    container._w = container.clientWidth;
    container.innerHTML = "";
    const W = Math.max(300, container.clientWidth || 960);
    const narrow = W < 600;
    const H = (opts.height || 300) - (narrow ? 40 : 0);
    const m = { l: 36, r: narrow ? 96 : 150, t: 12, b: narrow ? 30 : 46 };
    const iw = W - m.l - m.r, ih = H - m.t - m.b;
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": opts.aria || "" }, container);
    const preW = iw * (narrow ? 0.5 : 0.45), postW = iw - preW;
    const x = (ms) => ms < DR4
      ? m.l + preW * (1 - Math.log10(1 + (DR4 - ms) / DAY / TAU) / LOGSPAN)
      : m.l + preW + ((ms - DR4) / (END - DR4)) * postW;
    const xinv = (px) => px < m.l + preW
      ? DR4 - (Math.pow(10, (1 - (px - m.l) / preW) * LOGSPAN) - 1) * TAU * DAY
      : DR4 + ((px - m.l - preW) / postW) * (END - DR4);
    const maxV = Math.max(1, ...opts.points.flatMap((p) => opts.keys.map((k) => p[k.key])));
    let y, ticks;
    if (opts.log) {
      const top = Math.pow(10, Math.ceil(Math.log10(maxV + 1)));
      const f = (v) => Math.log10(v + 1) / Math.log10(top + 1);
      y = (v) => m.t + ih - f(v) * ih;
      ticks = [0, 1, 10, 100, 1000].filter((v) => v <= top);
    } else {
      const top = niceMax(maxV);
      y = (v) => m.t + ih - (v / top) * ih;
      ticks = [0, 0.25, 0.5, 0.75, 1].map((f) => Math.round(f * top));
    }
    // grid + y labels
    for (const v of ticks) {
      el("line", { x1: m.l, x2: m.l + iw, y1: y(v), y2: y(v), stroke: "var(--grid)", "stroke-width": 1 }, svg);
      el("text", { x: m.l - 8, y: y(v) + 4, "text-anchor": "end" }, svg).textContent = v;
    }
    // shade the log-time region before DR4
    el("rect", { x: m.l, y: m.t, width: preW, height: ih, fill: "var(--text-secondary)", opacity: 0.06 }, svg);
    el("text", { x: m.l + 4, y: m.t + 10 }, svg).textContent = narrow ? "log time" : "before DR4 (log time)";
    // x ticks: years/months before DR4, then weekly dates after it
    const tick = (ms, label) => {
      el("line", { x1: x(ms), x2: x(ms), y1: m.t + ih, y2: m.t + ih + 4, stroke: "var(--text-secondary)" }, svg);
      el("text", { x: x(ms), y: m.t + ih + 18, "text-anchor": "middle" }, svg).textContent = label;
    };
    for (const yr of narrow ? [2020] : [2015, 2020, 2023, 2025, 2026]) {
      const ms = t(`${yr}-01-01`);
      if (ms >= START) tick(ms, String(yr));
    }
    if (!narrow) tick(DR4, "2 Dec");
    for (let ms = DR4 + (narrow ? 14 : 7) * DAY; ms <= END; ms += (narrow ? 14 : 7) * DAY) tick(ms, fmt(ms));
    // DR4 release marker
    const rel = DR4;
    el("line", { x1: x(rel), x2: x(rel), y1: m.t, y2: m.t + ih, stroke: "var(--text-secondary)", "stroke-dasharray": "3 4", "stroke-width": 1 }, svg);
    el("text", { x: x(rel) + 6, y: m.t + 10 }, svg).textContent = "DR4 release";
    // event ticks on the baseline
    const evDays = [...new Set((opts.events || []).map((e) => e.date))];
    if (!narrow) for (const d of evDays) el("circle", { cx: x(t(d) + DAY / 2), cy: m.t + ih + 32, r: 3, fill: "var(--text-secondary)" }, svg);
    if (evDays.length && !narrow) el("text", { x: m.l + iw + 8, y: m.t + ih + 36 }, svg).textContent = opts.eventCaption || "count changed";

    // step lines
    const ends = [];
    for (const k of opts.keys) {
      let d = "";
      opts.points.forEach((p, i) => {
        const px = x(t(p.date)), py = y(p[k.key]);
        d += i === 0 ? `M${px},${py}` : `H${px}V${py}`;
      });
      const last = opts.points[opts.points.length - 1];
      d += `H${x(END)}`;
      el("path", { d, fill: "none", stroke: k.color, "stroke-width": 2, "stroke-linejoin": "round" }, svg);
      ends.push({ k, v: last[k.key], y: y(last[k.key]) });
    }
    // direct end labels, nudged apart
    ends.sort((a, b) => a.y - b.y);
    for (let i = 1; i < ends.length; i++) if (ends[i].y - ends[i - 1].y < 16) ends[i].y = ends[i - 1].y + 16;
    for (const e of ends) {
      el("circle", { cx: x(END), cy: y(e.v), r: 4, fill: e.k.color, stroke: "var(--surface-1)", "stroke-width": 2 }, svg);
      const tx = el("text", { x: x(END) + 10, y: e.y + 4, class: "end-label" }, svg);
      tx.textContent = `${e.v} ${e.k.label.toLowerCase()}`;
    }

    // hover layer
    const tip = document.createElement("div");
    tip.className = "tip";
    container.appendChild(tip);
    const cross = el("line", { y1: m.t, y2: m.t + ih, stroke: "var(--text-secondary)", "stroke-width": 1, visibility: "hidden" }, svg);
    const dots = opts.keys.map((k) => el("circle", { r: 4, fill: k.color, stroke: "var(--surface-1)", "stroke-width": 2, visibility: "hidden" }, svg));
    const hit = el("rect", { x: m.l, y: m.t, width: iw, height: ih + m.b - 6, fill: "transparent" }, svg);
    const hide = () => { tip.style.display = "none"; cross.setAttribute("visibility", "hidden"); dots.forEach((d) => d.setAttribute("visibility", "hidden")); };
    hit.addEventListener("pointerleave", hide);
    hit.addEventListener("pointermove", (ev) => {
      const pt = svg.createSVGPoint(); pt.x = ev.clientX; pt.y = ev.clientY;
      const p = pt.matrixTransform(svg.getScreenCTM().inverse());
      if (p.x < m.l || p.x > m.l + iw) return hide();
      // snap to the nearest day with an event if one is within 8px (the log region is dense)
      let ms = START + Math.floor((xinv(p.x) - START) / DAY) * DAY;
      let best = 8;
      for (const d of evDays) {
        const dx = Math.abs(x(t(d) + DAY / 2) - p.x);
        if (dx < best) { best = dx; ms = t(d); }
      }
      if (ms < START || ms > END) return hide();
      const cx = x(ms + DAY / 2);
      cross.setAttribute("x1", cx); cross.setAttribute("x2", cx); cross.setAttribute("visibility", "visible");
      let rows = "";
      opts.keys.forEach((k, i) => {
        const v = valueAt(opts.points, k.key, ms);
        dots[i].setAttribute("cx", cx); dots[i].setAttribute("cy", y(v)); dots[i].setAttribute("visibility", "visible");
        rows += `<div class="row"><span><span class="sw" style="background:${k.color}"></span> ${esc(k.label)}</span><b>${v}</b></div>`;
      });
      const day = new Date(ms).toISOString().slice(0, 10);
      const evs = (opts.events || []).filter((e) => e.date === day);
      const evHtml = evs.length ? `<div class="ev">${evs.map((e) => `<div>${esc(e.label)}</div>`).join("")}</div>` : "";
      const yr = new Date(ms).getUTCFullYear();
      tip.innerHTML = `<div class="d">${fmt(ms)}${yr !== 2026 ? " " + yr : ""}</div>${rows}${evHtml}`;
      tip.style.display = "block";
      const box = container.getBoundingClientRect();
      const px = (cx / W) * box.width;
      tip.style.left = Math.min(px + 14, box.width - tip.offsetWidth - 4) + "px";
      tip.style.top = "10px";
      if (px + 14 + tip.offsetWidth > box.width) tip.style.left = Math.max(0, px - tip.offsetWidth - 14) + "px";
    });
  }

  // Table view used under each chart.
  function tableView(points, keys) {
    const head = `<tr><th>Date</th>${keys.map((k) => `<th class="num">${esc(k.label)}</th>`).join("")}</tr>`;
    const rows = points.map((p) => `<tr><td class="date">${p.date}</td>${keys.map((k) => `<td class="num">${p[k.key]}</td>`).join("")}</tr>`).join("");
    return `<details class="table-view"><summary>Show as table</summary><table>${head}${rows}</table></details>`;
  }


  // How long each BH impostor survived: claim date -> first refutation.
  function life(sys) {
    const d = Math.round((t(sys.refuted.date) - t(sys.claim.date)) / DAY);
    if (d === 0) return "same paper";
    if (d < 60) return `${d} days`;
    if (d < 730) return `${Math.round(d / 30.4)} months`;
    return `${(d / 365.25).toFixed(1)} years`;
  }
  function lifespanChart(container, systems, opts = {}) {
    if (!container._ro) {
      container._ro = new ResizeObserver(() => {
        if (Math.abs(container.clientWidth - container._w) > 4) lifespanChart(container, systems, opts);
      });
      container._ro.observe(container);
    }
    container._w = container.clientWidth;
    container.innerHTML = "";
    const W = Math.max(300, container.clientWidth || 960), narrow = W < 600;
    const rows = systems.slice().sort((a, b) => t(a.claim.date) - t(b.claim.date));
    const rh = 28, m = { l: narrow ? 104 : 190, r: narrow ? 76 : 100, t: 6, b: 26 };
    const H = m.t + rows.length * rh + m.b, iw = W - m.l - m.r;
    const y0 = t("2014-01-01"), y1 = t("2027-01-01");
    const x = (ms) => m.l + ((ms - y0) / (y1 - y0)) * iw;
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "How long each black hole impostor lasted" }, container);
    for (let yr = 2014; yr <= 2027; yr += narrow ? 4 : 2) {
      const ms = t(`${yr}-01-01`);
      el("line", { x1: x(ms), x2: x(ms), y1: m.t, y2: H - m.b, stroke: "var(--grid)" }, svg);
      el("text", { x: x(ms), y: H - m.b + 16, "text-anchor": "middle" }, svg).textContent = yr;
    }
    rows.forEach((s, i) => {
      const cy = m.t + i * rh + rh / 2;
      const short = narrow ? (s.short || s.name).replace(/\s*\(.*\)/, "") : (s.short || s.name);
      const lab = el("text", { x: m.l - 10, y: cy + 4, "text-anchor": "end", class: "end-label" }, svg);
      lab.textContent = short;
      const a = x(t(s.claim.date)), b = x(t(s.refuted.date));
      el("line", { x1: a, x2: b, y1: cy, y2: cy, stroke: "var(--text-secondary)", "stroke-width": 2 }, svg);
      el("circle", { cx: a, cy, r: 5, fill: "var(--cand)", stroke: "var(--surface-1)", "stroke-width": 2 }, svg);
      el("circle", { cx: b, cy, r: 5, fill: "var(--ref)", stroke: "var(--surface-1)", "stroke-width": 2 }, svg);
      el("text", { x: Math.max(a, b) + 10, y: cy + 4 }, svg).textContent = life(s);
      const hit = el("rect", { x: 0, y: cy - rh / 2, width: W, height: rh, fill: "transparent" }, svg);
      const title = el("title", {}, hit);
      title.textContent = `${s.name}: claimed by ${s.claim.who} (${s.claim.date}), refuted by ${s.refuted.who} (${s.refuted.date})`;
      if (opts.href) { hit.style.cursor = "pointer"; hit.addEventListener("click", () => (location.href = opts.href(s))); }
    });
  }

  // Clickable column headings. cols[i] = { key, dir } (dir: first-click direction, 1 or -1) or null.
  // onSort(state) is called with { key, dir } on every change; returns the initial state.
  function sortable(table, cols, init, onSort) {
    let state = { ...init };
    const ths = table.querySelectorAll("thead th");
    const paint = () => cols.forEach((c, i) => {
      if (!c) return;
      const on = c.key === state.key;
      ths[i].setAttribute("aria-sort", on ? (state.dir > 0 ? "ascending" : "descending") : "none");
      ths[i].querySelector(".sort-ind").textContent = on ? (state.dir > 0 ? "▲" : "▼") : "↕";
    });
    cols.forEach((c, i) => {
      if (!c) return;
      ths[i].innerHTML = `<button type="button" class="sort">${ths[i].innerHTML}<span class="sort-ind" aria-hidden="true"></span></button>`;
      ths[i].querySelector("button").addEventListener("click", () => {
        state = state.key === c.key ? { key: c.key, dir: -state.dir } : { key: c.key, dir: c.dir };
        paint(); onSort(state);
      });
    });
    paint();
    return state;
  }
  // Stable sort by a key function, then by date (oldest first) to break ties.
  const sortRows = (list, keyFn, dir) => list
    .map((x, i) => [x, i])
    .sort(([a, i], [b, j]) => {
      const ka = keyFn(a), kb = keyFn(b);
      const c = typeof ka === "number" ? ka - kb : String(ka).localeCompare(String(kb));
      return dir * c || a.date.localeCompare(b.date) || i - j;
    })
    .map(([x]) => x);

  window.Tracker = { sortable, sortRows, stepChart, lifespanChart, life, tableView, t, fmt, esc, START, END, DAY };
})();
