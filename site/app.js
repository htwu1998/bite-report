"use strict";
// Draws the page from three small files: latest.json, history.json and chart.json.
const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
const TZ = "America/Los_Angeles";
const dayFmt = (o) => new Intl.DateTimeFormat("en-US", {timeZone: "UTC", ...o});
const asDay = iso => new Date(iso + "T12:00:00Z");
const wd = iso => dayFmt({weekday: "short"}).format(asDay(iso));
const longDay = iso => dayFmt({weekday: "long", month: "short", day: "numeric"}).format(asDay(iso));
const clock = iso => new Intl.DateTimeFormat("en-US", {timeZone: TZ, hour: "numeric", minute: "2-digit"}).format(new Date(iso));
const whole = v => Math.floor(v + .5);
const compass = d => ["N", "NE", "E", "SE", "S", "SW", "W", "NW"][Math.round(d / 45) % 8];

let D, H, C, day = 0;          // day 0 is today, 1 to 7 are the days ahead

const X = lon => (lon + 125.5) * 81.9, Y = lat => (42.6 - lat) * 100;   // same projection as Big Bight
// Where each label sits from its island, in screen pixels, so none overlap.
const SPOT = {sanmiguel: [0, -30], santarosa: [-6, 32], santacruz: [21, -36], anacapa: [60, -14], sbi: [2, -31], nicolas: [-2, 30], catalina: [48, 14], clemente: [40, 26], coronados: [-46, 10]};
const SPOT_WIDE = {sanmiguel: [0, -46], santarosa: [-6, 48], santacruz: [8, -50], anacapa: [52, -8], sbi: [2, -46], nicolas: [-2, 46], catalina: [68, 22], clemente: [-44, 40], coronados: [-70, 18]};

const bandClass = s => s === null ? "s-none" : "s-" + D.scoring.bands.find(b => s >= b.min).label.toLowerCase();
const onDay = i => day === 0 ? i.today : i.outlook[day - 1];
// The report's own day is only called "today" while it really is today in California.
const pacific = o => new Intl.DateTimeFormat("en-CA", {timeZone: TZ, ...o}).format(new Date());
const isToday = () => pacific({}) === D.report_date;
const dayZero = () => isToday() ? "Today" : wd(D.report_date);
const itsDay = s => isToday() ? s : s.replace(/today's/g, "that day's").replace(/ today/g, " that day");
const dateOf = n => { const d = asDay(D.report_date); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); };
const ago = h => h < 1 ? `${Math.max(1, Math.round(h * 60))} min ago` : h < 48 ? `${Math.round(h)} hour${Math.round(h) === 1 ? "" : "s"} ago` : `${Math.round(h / 24)} days ago`;
const nb = s => String(s).replace(/(\d) (kt|ft|s|hours?|min|nautical)\b/g, "$1\u00a0$2");
const cap = s => s.charAt(0).toUpperCase() + s.slice(1);
const list = a => a.length < 2 ? a.join("") : a.slice(0, -1).join(", ") + " and " + a[a.length - 1];

// ───────── chart ─────────
function drawChart() {
  const box = $("chartbox"), w = box.clientWidth, h = box.clientHeight, wide = w >= 700;
  const V = [404, 802, 296, 226], top = wide ? 120 : 98, key = $("legend").offsetHeight, bot = key + (wide ? 34 : 26);
  const s = Math.min(w / V[2], (h - top - bot) / V[3]) * (wide ? .94 : 1);
  const vx = V[0] + V[2] / 2 - w / 2 / s, vy = V[1] + V[3] / 2 - (top + (h - top - bot) / 2) / s;
  const px = n => n / s;
  const isl = (extra) => Object.entries(C.islands).map(([k, ps]) => ps.map(p => `<path d="${p.d}" transform="${p.t}" ${extra ? extra(k) : ""}/>`).join("")).join("");
  const grid = [];
  for (let lon = -121; lon <= -116.5; lon += .5) grid.push(`M${X(lon)} 700V1200`);
  for (let lat = 31.5; lat <= 35; lat += .5) grid.push(`M300 ${Y(lat)}H900`);
  const halo = [[30, "var(--water1)"], [17, "var(--water2)"], [8, "var(--water3)"]].map(([q, c]) => `<g stroke="${c}" stroke-width="${q}"><path d="${C.main}"/>${isl()}</g>`).join("");
  let ticks = "";
  for (let i = 0; i < 72; i++) { const a = i * 5 * Math.PI / 180, l = i % 6 ? (i % 2 ? 3 : 5) : 9; ticks += `M${Math.sin(a) * 40} ${-Math.cos(a) * 40}L${Math.sin(a) * (40 - l)} ${-Math.cos(a) * (40 - l)}`; }
  const rose = `<g transform="translate(${vx + px(wide ? 92 : 48)} ${vy + (h - key - (wide ? 100 : 50)) / s}) scale(${px(wide ? 1.35 : .72)})" stroke="var(--chartink)" fill="none"><circle r="40" stroke-width=".9"/><circle r="26" stroke-width=".7"/><path d="${ticks}" stroke-width=".8"/><path d="M0-26V26M-26 0H26" stroke-width=".9"/><path d="M0-54L5-39 0-43-5-39z" fill="var(--chartink)"/></g>`;
  const city = (n, lon, lat, dx = 7, dy = 4.5) => (X(lon) - vx) * s + 75 > w ? "" : `<circle cx="${X(lon)}" cy="${Y(lat)}" r="${px(2.6)}" fill="#5b4419"/><text class="city" x="${X(lon) + px(dx)}" y="${Y(lat) + px(dy)}" style="font-size:${px(13)}px">${n}</text>`;
  const fill = k => { const o = onDay(D.islands.find(i => i.id === k)); return `fill="${o.safety === "stay_in" ? "url(#hatch)" : `var(--${bandClass(o.score).slice(2)}, #fbfaf4)`}"`; };
  $("chart").setAttribute("viewBox", `${vx} ${vy} ${w / s} ${h / s}`);
  $("chart").innerHTML = `<defs><pattern id="hatch" width="${px(6)}" height="${px(6)}" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="${px(6)}" height="${px(6)}" fill="#f8ded7"/><rect width="${px(2.4)}" height="${px(6)}" fill="#a8240f"/></pattern></defs>
    <rect x="-3000" y="-3000" width="9000" height="9000" fill="var(--paper)"/><path d="${grid.join("")}" stroke="#5b7f8c" stroke-opacity=".28" stroke-width="1" vector-effect="non-scaling-stroke" fill="none"/>
    <g fill="none" stroke-linejoin="round">${halo}</g>
    <path d="${C.main}" fill="var(--land)" stroke="#4b4a3c" stroke-width="1.1" vector-effect="non-scaling-stroke"/>
    ${rose}<g id="buoys"></g>
    <g stroke="#4b4a3c" stroke-width=".7">${isl(fill)}</g>
    ${city("Santa Barbara", -119.70, 34.42, 2, -13)}${city("Los Angeles", -118.25, 34.05)}${city("San Diego", -117.16, 32.72)}
    <text class="sea" x="${vx + px(wide ? 170 : 96)}" y="${vy + (h - key - (wide ? 90 : 34)) / s}" style="font-size:${px(wide ? 24 : 15)}px">PACIFIC OCEAN</text>
    <text class="fine" x="${vx + px(wide ? 170 : 96)}" y="${vy + (h - key - (wide ? 70 : 19)) / s}" style="font-size:${px(wide ? 13 : 11.5)}px">Not for navigation.</text>`;
  const pins = $("pins");
  pins.innerHTML = "";
  for (const i of D.islands) {
    const o = onDay(i), stay = o.safety === "stay_in", b = document.createElement("button");
    b.className = "pin";
    b.innerHTML = `<b class="${stay ? "s-stop" : bandClass(o.score)}">${stay ? "Stay in" : o.score ?? "–"}</b><span>${esc(i.short_name)}</span>`;
    b.setAttribute("aria-label", `${i.name}: ${stay ? "stay in" : o.score === null ? "no score" : `score ${o.score}, ${o.band}`}. Open details.`);
    b.onclick = () => openIsland(i.id);
    pins.append(b);
    const [dx, dy] = (wide ? SPOT_WIDE : SPOT)[i.id], half = b.offsetWidth / 2 + 5;
    b.style.left = Math.min(w - half, Math.max(half, (X(i.longitude) - vx) * s + dx)) + "px";
    b.style.top = (Y(i.latitude) - vy) * s + dy + "px";
  }
  if (day) return;
  const o = box.getBoundingClientRect(), taken = [...pins.querySelectorAll("b, span"), ...$("chart").querySelectorAll("text"), $("legend")].map(e => e.getBoundingClientRect());
  $("buoys").innerHTML = D.buoys.map(b => {
    const x = X(b.longitude), y = Y(b.latitude), sx = (x - vx) * s + o.left, sy = (y - vy) * s + o.top;
    const hit = (l, t1, r1, b1) => taken.some(q => q.left < r1 && q.right > l && q.top < b1 && q.bottom > t1);
    if (hit(sx - 5, sy - 5, sx + 5, sy + 5)) return "";
    // the number goes under the circle, or above it when a label is in the way
    const side = !hit(sx - 14, sy + 4, sx + 14, sy + 18) ? 14.5 : !hit(sx - 14, sy - 19, sx + 14, sy - 5) ? -8 : 0;
    taken.push({left: sx - 14, right: sx + 14, top: sy - (side < 0 ? 19 : 6), bottom: sy + (side > 0 ? 18 : 6)});
    return `<circle cx="${x}" cy="${y}" r="${px(3.6)}" fill="var(--paper)" stroke="var(--chartink)" stroke-width="${px(1.3)}"/><circle cx="${x}" cy="${y}" r="${px(1.1)}" fill="var(--chartink)"/>${side && b.seas_is_fresh ? `<text class="buoy" x="${x}" y="${y + px(side)}" text-anchor="middle" style="font-size:${px(wide ? 13 : 12)}px">${whole(b.seas_ft)} ft</text>` : ""}`;
  }).join("");
}

// ───────── days and today's pick ─────────
const bestOn = n => D.islands.map(i => ({i, o: n ? i.outlook[n - 1] : i.today})).filter(x => x.o.score !== null && x.o.safety === "no_flags").sort((a, b) => b.o.score - a.o.score || (n ? a.o.seas_ft - b.o.seas_ft : 0))[0];
const statusOn = n => {
  const os = D.islands.map(i => n ? i.outlook[n - 1] : i.today).filter(o => o.score !== null);
  return !os.length ? "none" : os.every(o => o.safety === "stay_in") ? "stay" : "unknown";
};

function drawDays() {
  $("days").innerHTML = [0, 1, 2, 3, 4, 5, 6, 7].map(n => {
    const iso = dateOf(n), top = n || !D.best_today.island_id ? bestOn(n) : {o: {score: D.best_today.score}};
    const st = top ? "" : statusOn(n), label = top ? top.o.score : {stay: "Stay in", unknown: "?", none: "–"}[st], cls = top ? bandClass(top.o.score) : st === "stay" ? "s-stop" : "s-none";
    return `<button type="button" aria-pressed="${n === day}" data-n="${n}" aria-label="${n || !isToday() ? longDay(iso) : "Today"}: ${top ? `best score ${top.o.score}` : {stay: "stay in", unknown: "can't tell yet", none: "no forecast yet"}[st]}"><span>${n ? wd(iso) : dayZero()}</span><em>${+iso.slice(8)}</em><b class="${cls}">${label}</b></button>`;
  }).join("");
  for (const b of $("days").children) b.onclick = () => { day = +b.dataset.n; $("buoykey").hidden = day > 0; drawDays(); drawPick(); drawChart(); };
}

function safetyBox(o, i) {
  const link = `<a href="${esc(i.official_forecast_url)}">official marine forecast</a>`;
  if (o.safety === "stay_in") return `<p class="safe stop"><strong>Stay in.</strong> For a small boat: ${nb(esc(list(o.stay_in_reasons)))}. Read the ${link}.</p>`;
  if (o.safety === "unknown") return `<p class="safe stop"><strong>Can't make a safety call.</strong> Missing: ${esc(list(o.unknown_reasons))}. Read the ${link}.</p>`;
  return `<p class="safe">No safety flags for a small boat in this data. Always read the ${link} before you go.</p>`;
}

function numbers(o) {   // one day ahead, in words
  const a = [];
  if (o.wind_kt !== null) a.push(`wind to ${whole(o.wind_kt)} kt`);
  if (o.seas_ft !== null) a.push(`${whole(o.seas_ft)} ft seas${o.period_s ? ` every ${whole(o.period_s)} s` : ""}`);
  if (o.tide_swing_ft !== null) a.push(`${whole(o.tide_swing_ft)} ft tide swing`);
  return a;
}

function drawPick() {
  const when = day || !isToday() ? "on " + wd(dateOf(day)) : "today", el = $("pick");
  const id = day ? bestOn(day)?.i.id : D.best_today.island_id;
  if (!id) {
    const text = day ? {stay: "Stay in. Every island with a forecast has a safety flag for a small boat.", unknown: "Can't tell yet. Part of the forecast this far out is still missing, so there's no safety call.", none: "The forecast for this day isn't out yet."}[statusOn(day)] : itsDay(D.best_today.text);
    el.innerHTML = `<h2>${day || !isToday() ? longDay(dateOf(day)) : "Today"}</h2><p>${esc(text)}</p>`;
    return;
  }
  const i = D.islands.find(x => x.id === id), o = onDay(i);
  const flagged = D.islands.filter(x => onDay(x).safety === "stay_in").map(x => x.short_name);
  el.innerHTML = `<div class="top"><div class="big ${bandClass(o.score)}">${o.score}<small>${o.band}</small></div><h2>Best ${when}: ${esc(i.short_name)}</h2></div>
    <p>${day ? esc(`${i.short_name} looks best: ${list(numbers(o)).replace(/(\d+ ft tide)/, "a $1")}.`) + (o.confidence === "rough" ? " It's a rough guess this far out." : "") : nb(esc(itsDay(D.best_today.text)))}</p>
    ${flagged.length ? `<p class="safe stop"><strong>Stay in</strong> at ${esc(list(flagged))}.</p>` : ""}
    ${safetyBox(o, i)}<button class="go" type="button">See ${esc(i.short_name)}</button>`;
  el.querySelector(".go").onclick = () => openIsland(id);
}

// ───────── seven-day grid ─────────
function cellFor(o) {
  if (o.safety === "stay_in") return ["s-stop", "Stay in", "stay in"];
  if (o.score === null) return ["s-none", "–", "no forecast yet"];
  return [bandClass(o.score) + (o.confidence === "rough" ? " rough" : ""), o.score, `score ${o.score}${o.confidence === "rough" ? ", rough guess" : ""}`];
}
function drawWeek() {
  $("weektext").textContent = D.outlook_summary.text;
  const heads = D.islands[0].outlook.map(o => `<th scope="col">${wd(o.date)}<span>${+o.date.slice(8)}</span></th>`).join("");
  $("grid").innerHTML = `<table><colgroup><col class="name"></colgroup><thead><tr><td></td>${heads}</tr></thead><tbody>${D.islands.map(i =>
    `<tr><th scope="row"><button type="button" data-i="${i.id}">${esc(i.short_name)}</button></th>${i.outlook.map(o => { const [c, t, a] = cellFor(o); return `<td><button type="button" class="${c}" data-i="${i.id}" aria-label="${esc(i.short_name)}, ${longDay(o.date)}: ${a}">${t}</button></td>`; }).join("")}</tr>`).join("")}</tbody></table>`;
  for (const b of $("grid").querySelectorAll("button")) b.onclick = () => openIsland(b.dataset.i);
  $("gridkey").textContent = `${D.scoring.good_score} or more is a good day. A dashed edge is a rough guess: it's far out, or part of the forecast isn't in yet. Scores ahead use the forecast, the tide tables and today's water temperature.`;
}

// ───────── small plots ─────────
function tidePlot(t) {
  const e = t.tide.events.map(x => ({t: +new Date(x.at), h: x.height_ft, k: x.kind, at: x.at}));
  if (e.length < 3) return "";
  const mid = new Date(t.sunrise), off = t.sunrise.slice(-6), d0 = +new Date(D.report_date + "T00:00:00" + off), d1 = d0 + 864e5;
  const W = 358, Hh = 168, L = 6, R = 6, T = 22, B = 46, lo = Math.min(...e.map(x => x.h)), hi = Math.max(...e.map(x => x.h));
  const x = v => L + (v - d0) / (d1 - d0) * (W - L - R), y = v => T + (hi - v) / (hi - lo || 1) * (Hh - T - B);
  let p = "";
  for (let q = d0; q <= d1; q += 9e5) {     // smooth curve between NOAA's highs and lows
    const n = e.findIndex(k => k.t >= q); if (n < 1) continue;
    const a = e[n - 1], b = e[n], u = (q - a.t) / (b.t - a.t), v = a.h + (b.h - a.h) * (1 - Math.cos(Math.PI * u)) / 2;
    p += (p ? "L" : "M") + x(q).toFixed(1) + " " + y(v).toFixed(1);
  }
  const marks = e.filter(k => k.t > d0 && k.t < d1).map(k => { const cx = Math.min(W - 26, Math.max(26, x(k.t))); return `<circle cx="${x(k.t)}" cy="${y(k.h)}" r="4" fill="#0d5a78" stroke="var(--foam)" stroke-width="2"/><text class="v" x="${cx}" y="${y(k.h) + (k.k === "high" ? -9 : 17)}" text-anchor="middle">${k.h.toFixed(1)} ft ${clock(k.at).replace(" ", "").replace("AM", "a").replace("PM", "p")}</text>`; }).join("");
  const r = x(+mid), s = x(+new Date(t.sunset));
  return `<svg class="plot" viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Tide today: ${e.filter(k => k.t > d0 && k.t < d1).map(k => `${k.k} ${k.h.toFixed(1)} feet at ${clock(k.at)}`).join(", ")}">
    <rect x="${r}" y="0" width="${s - r}" height="${Hh - 18}" fill="#f3ead0" rx="4"/><path d="M${L} ${y(0)}H${W - R}" stroke="#c9d2ca" stroke-width="1"/>
    <path d="${p}" fill="none" stroke="#0d5a78" stroke-width="2" stroke-linejoin="round"/>${marks}
    <text x="${r}" y="${Hh - 4}" text-anchor="middle">Sunrise ${clock(t.sunrise)}</text><text x="${s}" y="${Hh - 4}" text-anchor="middle">Sunset ${clock(t.sunset)}</text></svg>`;
}

function linePlot(points, {label, unit, min, max, digits = 0, color}) {
  const W = 358, Hh = 116, L = 30, R = 34, T = 12, B = 22;
  const v = points.map(p => p.v), lo = min ?? Math.floor(Math.min(...v) - 1), hi = max ?? Math.ceil(Math.max(...v) + 1);
  const t = points.map(p => +asDay(p.date)), t0 = t[0], t1 = t[t.length - 1];
  const x = q => L + (q - t0) / (t1 - t0 || 1) * (W - L - R), y = q => T + (hi - q) / (hi - lo || 1) * (Hh - T - B);
  const path = points.map((p, n) => (n && t[n] - t[n - 1] < 1.5 * 864e5 ? "L" : "M") + x(t[n]).toFixed(1) + " " + y(p.v).toFixed(1)).join("");
  const last = points[points.length - 1], short = iso => dayFmt({month: "short", day: "numeric"}).format(asDay(iso));
  const hits = points.map((p, n) => `<rect x="${x(t[n]) - 7}" y="0" width="14" height="${Hh - B}" fill="transparent" data-tip="${short(p.date)}: ${p.v.toFixed(digits)} ${unit}${p.note ? ", " + p.note : ""}"/>`).join("");
  return `<svg class="plot" viewBox="0 0 ${W} ${Hh}" role="img" aria-label="${label}, ${short(points[0].date)} to ${short(last.date)}. Latest ${last.v.toFixed(digits)} ${unit}.">
    ${[lo, (lo + hi) / 2, hi].map(q => `<path d="M${L} ${y(q)}H${W - R}" stroke="#dfe4dc"/><text x="${L - 6}" y="${y(q) + 4}" text-anchor="end">${Math.round(q)}</text>`).join("")}
    <path d="${path}" fill="none" stroke="${color}" stroke-width="2" stroke-linejoin="round"/>${points.filter(p => p.stop).map(p => `<circle cx="${x(+asDay(p.date))}" cy="${y(p.v)}" r="4" fill="var(--stop)" stroke="var(--foam)" stroke-width="2"/>`).join("")}
    <circle cx="${x(t1)}" cy="${y(last.v)}" r="4" fill="${last.stop ? "var(--stop)" : color}" stroke="var(--foam)" stroke-width="2"/><text class="v" x="${x(t1) + 8}" y="${y(last.v) + 4}">${last.v.toFixed(digits)}</text>
    <text x="${L}" y="${Hh - 5}">${short(points[0].date)}</text><text x="${W - R}" y="${Hh - 5}" text-anchor="end">${short(last.date)}</text>${hits}</svg>`;
}

function historyHtml(i) {
  const h = H.islands[i.id], n = h.scores.filter(s => s.score !== null).map(s => ({date: s.date, v: s.score, stop: s.safety === "stay_in", note: s.safety === "stay_in" ? "stay in" : ""}));
  let out = "";
  if (n.length > 1) out += `<h3>Score</h3>${linePlot(n, {label: "Daily score", unit: "points", min: 0, max: 100, color: "#0d5a78"})}${n.some(p => p.stop) ? `<p class="small">Red dots were stay-in days.</p>` : ""}`;
  const b = h.buoy_days;
  if (b.length > 1) {
    out += `<h3>Highest seas each day, ft</h3>${linePlot(b.map(p => ({date: p.date, v: p.seas_max_ft})), {label: "Highest seas each day", unit: "ft", min: 0, digits: 1, color: "#0d5a78"})}`;
    const w = b.filter(p => p.water_f !== null);
    if (w.length > 1) out += `<h3>Water temperature, °F</h3>${linePlot(w.map(p => ({date: p.date, v: p.water_f})), {label: "Water temperature", unit: "°F", color: "#0d5a78"})}`;
    out += `<p class="small">Seas and water from the ${esc(h.buoy.name)} buoy, ${h.buoy.distance_nm} nautical miles away.</p>`;
  }
  if (n.length < 2) out += `<p>Daily scores start ${longDay(h.scores[0]?.date ?? D.report_date)}. A day is added every morning.</p>`;
  return out;
}

// ───────── island sheet ─────────
// Each island has its own link, and the phone's back button closes the sheet.
const setHash = to => { try { history.pushState({}, "", to); } catch { /* some embedded viewers don't allow it */ } };
const READ = {wind: v => `${whole(v)} kt`, swell_height: v => `${v.toFixed(1)} ft`, swell_period: v => `${whole(v)} s apart`, tide: v => `${v.toFixed(1)} ft swing`, water: v => `${v.toFixed(1)}°F`, moon: v => v < 1 ? "" : `${whole(v)} days off`};
const from = b => `${esc(b.name)} buoy (${esc(b.id)}), ${b.distance_nm} nautical miles away`;
const age = (h, ok) => ok ? ago(h) : `<span class="old">last good reading was ${ago(h)}</span>`;

function openIsland(id, quiet) {
  const i = D.islands.find(x => x.id === id); if (!i) return;
  const t = i.today, reads = [];
  const w = t.wind;
  reads.push(["Wind forecast", w.forecast_kt === null ? "No forecast loaded." : `Up to ${whole(w.forecast_kt)} kt${w.forecast_gust_kt > w.forecast_kt + .5 ? `, gusts to ${whole(w.forecast_gust_kt)}` : ""}. Issued ${clock(w.forecast_issued_at)}.`]);
  reads.push(["Wind at the buoy", w.buoy ? `${whole(w.buoy_kt)} kt${w.buoy_direction_deg !== null && w.buoy_kt >= 1 ? ` from the ${compass(w.buoy_direction_deg)}` : ""}${w.buoy_gust_kt !== null ? `, gusts to ${whole(w.buoy_gust_kt)}` : ""}, ${age(w.buoy_age_hours, w.buoy_is_fresh)}. ${from(w.buoy)}.` : "No reading."]);
  const s = t.seas;
  reads.push(["Seas", s.buoy ? `${s.buoy_ft.toFixed(1)} ft${s.buoy_period_s ? ` every ${whole(s.buoy_period_s)} s` : ""}, ${age(s.buoy_age_hours, s.buoy_is_fresh)}. ${from(s.buoy)}${s.buoy_is_backup ? ", standing in for a closer one that isn't reporting waves" : ""}.${s.score_uses === "forecast" ? ` The score uses the forecast, ${s.forecast_ft} ft, instead.` : ""}` : s.forecast_ft !== null ? `No buoy reading. Forecast ${s.forecast_ft} ft.` : "No reading."]);
  const q = t.water;
  reads.push(["Water", q.buoy ? `${q.temperature_f.toFixed(1)}°F, ${age(q.age_hours, q.is_fresh)}. ${from(q.buoy)}.` : "No reading."]);
  reads.push(["Moon", `${t.moon.phase}, ${t.moon.lit_pct}% lit.`]);
  const parts = t.parts.map(p => `<div class="part"><span><b>${p.label}</b>${p.reading !== null && READ[p.part](p.reading) ? `, ${READ[p.part](p.reading)}` : p.part === "moon" ? `, ${t.moon.phase.toLowerCase()}` : ""}</span><span class="get">${p.adds === null ? "not counted" : `${p.adds.toFixed(1)} of ${p.weight}`}</span><div class="tr"><i style="width:${p.points ?? 0}%"></i></div></div>`).join("");
  const missing = t.parts.some(p => p.adds === null) && t.score !== null;
  const ahead = i.outlook.map(o => {
    const [c, txt] = cellFor(o), n = numbers(o);
    const extra = o.safety === "stay_in" ? `Stay in: ${list(o.stay_in_reasons)}` : o.score !== null && o.safety === "unknown" ? `Can't make a safety call: ${list(o.unknown_reasons)}` : o.confidence === "rough" ? "Rough guess" : "";
    return `<div class="dayrow"><span>${wd(o.date)} ${+o.date.slice(8)}</span><b class="${c}">${txt}</b><span>${o.forecast_source ? nb(cap(esc(n.join(", ")))) : "Forecast isn't out yet"}${extra ? `<span class="small">${nb(esc(extra))}</span>` : ""}</span></div>`;
  }).join("");
  $("sheetin").innerHTML = `<div class="bar"><h2 id="sheetname" tabindex="-1">${esc(i.name)}</h2><button class="x" type="button" aria-label="Close">×</button></div>
    <section>${t.safety === "no_flags" ? "" : safetyBox(t, i)}<div class="scorerow"><div class="big ${t.safety === "stay_in" ? "s-none" : bandClass(t.score)}">${t.score ?? "–"}<small>${t.band ?? "No score"}</small></div><p>${t.safety === "stay_in" ? itsDay("What today would score if it weren't a stay-in day.") : isToday() ? "Today's score." : `Score for ${longDay(D.report_date)}.`}</p></div>${t.safety === "no_flags" ? safetyBox(t, i) : ""}${i.note ? `<p class="small">${esc(i.note)}</p>` : ""}</section>
    <section><h3>What makes up the score</h3>${parts}${missing ? `<p class="small">Parts with no reading are left out, and the rest are scaled up to 100.</p>` : ""}</section>
    <section><h3>Readings</h3><dl class="reads">${reads.map(([a, b]) => `<div><dt>${a}</dt><dd>${nb(b)}</dd></div>`).join("")}</dl></section>
    <section><h3>Tide ${isToday() ? "today" : "on " + wd(D.report_date)}</h3>${tidePlot(t)}<p class="small">${t.tide.station ? `Predicted for ${esc(t.tide.station.name)}. The curve is drawn between NOAA's high and low tides.` : "No tide data loaded."}</p></section>
    <section><h3>Next seven days</h3><div>${ahead}</div></section>
    <section><h2>Recent history</h2>${historyHtml(i)}</section>`;
  const sheet = $("sheet");
  sheet.querySelector(".x").onclick = () => sheet.close();
  if (!sheet.open) sheet.showModal();
  sheet.scrollTop = 0;
  $("sheetname").focus({preventScroll: true});
  if (!quiet) setHash("#" + id);
}
$("sheet").addEventListener("click", e => { if (e.target === $("sheet")) $("sheet").close(); });
$("sheet").addEventListener("close", () => { if (location.hash) setHash(location.pathname + location.search); });
addEventListener("popstate", () => { const id = location.hash.slice(1); if (id) openIsland(id, true); else if ($("sheet").open) $("sheet").close(); });

// values under a finger or pointer
let tip;
document.addEventListener("pointerover", e => {
  const t = e.target.dataset?.tip; tip?.remove(); tip = null; if (!t) return;
  tip = document.createElement("div"); tip.id = "tip"; tip.textContent = t; ($("sheet").open ? $("sheet") : document.body).append(tip);
  const r = e.target.getBoundingClientRect(); tip.style.left = Math.min(innerWidth - tip.offsetWidth - 8, Math.max(8, r.left + r.width / 2 - tip.offsetWidth / 2)) + "px"; tip.style.top = r.top - tip.offsetHeight - 6 + "px";
});

// ───────── start ─────────
function drawRest() {
  $("when").textContent = `${longDay(D.report_date)}, as of ${clock(D.generated_at)}`;
  if (!isToday()) {
    const early = +pacific({hour: "2-digit", hourCycle: "h23"}) < 6;
    $("stale").hidden = false;
    $("stale").textContent = early ? `This is the report from ${longDay(D.report_date)}. Today's is due before dawn.` : `Today's report hasn't come through. This one is from ${longDay(D.report_date)}, so don't plan today's trip around it.`;
  }
  $("legend").innerHTML = D.scoring.bands.slice().reverse().map(b => `<span><i class="s-${b.label.toLowerCase()}"></i>${b.label}${b.min ? ` ${b.min}+` : ""}</span>`).join("") + `<span><i class="s-stop"></i>Stay in</span><span id="buoykey"><i class="ring"></i>Buoy, sea height now</span>`;
  const label = Object.fromEntries(D.islands[0].today.parts.map(p => [p.part, p.label])), wmax = Math.max(...Object.values(D.scoring.weights));
  $("weights").innerHTML = Object.entries(D.scoring.weights).map(([k, v]) => `<div class="wt"><span>${label[k]}</span><i style="width:${v / wmax * 100}%"></i><span class="num">${v}%</span></div>`).join("");
  const L = D.scoring.safety_limits;
  $("limits").textContent = `Safety is separate from the score. Any marine advisory says stay in, and so do steady wind of ${L.wind_kt} kt, gusts of ${L.gust_kt} kt, seas of ${L.seas_ft} ft, or ${L.steep_seas_ft} ft seas ${L.steep_period_s} seconds apart or less. It uses the worse of the buoy and the forecast. These limits are a cautious guess for a small boat, not advice for yours.`;
  const bad = D.feeds.filter(f => f.status !== "ok");
  $("feedtext").textContent = `${D.feeds.length - bad.length} of ${D.feeds.length} sources loaded for this report.${bad.length ? " Where one didn't, the page shows the last good reading with its age, or leaves a gap." : ""}`;
  const kind = {observations: "Buoy", tides: "Tide station", forecast_grid: "Forecast grid", forecast_zone: "Written forecast", alerts: "Marine advisories"};
  const nice = f => f.feed === "forecast_grid" ? D.islands.find(i => i.id === f.key)?.short_name ?? f.key : f.key === "all" ? "" : f.key;
  $("feedlist").innerHTML = `<table>${D.feeds.map(f => `<tr><td>${kind[f.feed] ?? f.feed} ${esc(nice(f))}</td><td>${f.status === "ok" ? (f.newest_at ? `Newest ${clock(f.newest_at)}` : "Loaded") : `<span style="color:#8f1d0b;font-weight:600">Didn't load</span>`}</td></tr>`).join("")}</table>`;
}

async function start() {
  try {
    const get = async n => window.BITE?.[n] ?? (await fetch(n + ".json", {cache: "no-cache"}).then(r => { if (!r.ok) throw Error(n); return r.json(); }));
    [D, H, C] = await Promise.all(["latest", "history", "chart"].map(get));
  } catch (e) {
    $("when").textContent = "Today's report didn't load.";
    $("stale").hidden = false;
    $("stale").textContent = "Check your connection and reload. The official marine forecast is at weather.gov/marine.";
    return;
  }
  drawRest(); drawDays(); drawPick(); drawWeek(); drawChart();
  new ResizeObserver(() => drawChart()).observe($("chartbox"));
  document.fonts?.ready.then(drawChart);
  const id = location.hash.slice(1);
  if (id) openIsland(id, true);
}
start();
