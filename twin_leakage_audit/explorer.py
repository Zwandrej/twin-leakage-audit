# SPDX-License-Identifier: Apache-2.0
"""A self-contained interactive results page: no network, data inline."""

from __future__ import annotations

import json
from pathlib import Path

from .governance import TIERS


def write_explorer(bundles: list[dict], path: Path, thresholds: dict[int, float] | None = None) -> Path:
    datasets = []
    for b in bundles:
        datasets.append({
            **{k: b["dataset"][k] for k in ("key", "title", "note", "n")},
            "results": b["results"],
            "sweep": b.get("sweep"),
        })
    data = {
        "datasets": datasets,
        "tiers": [
            {"tier": t.tier, "name": t.name, "summary": t.summary, "condition": t.condition,
             "attributes": [_LABELS.get(a, a.replace("_", " ")) for a in t.attributes if a not in ("age", "region")]}
            for t in TIERS
        ],
        "defaults": {str(t.tier): (thresholds or {}).get(t.tier, t.threshold_bits) for t in TIERS},
    }
    payload = json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
    path = Path(path)
    path.write_text(_PAGE.replace("__DATA__", payload), encoding="utf-8")
    return path


_LABELS = {
    "age_group": "age group", "postal_area": "postal area", "primary_diagnosis": "diagnosis",
    "hba1c": "HbA1c", "bmi": "BMI", "systolic_bp": "systolic blood pressure",
    "phq2": "PHQ-2 depression screen", "genomic_prs": "polygenic score", "genomic_tier": "genomic risk tier",
}


_PAGE = r"""<!DOCTYPE html>
<!-- SPDX-License-Identifier: Apache-2.0 -->
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>twin-leakage-audit · results explorer</title>
<style>
:root {
  color-scheme: light;
  --page: #f9f9f9; --surface: #ffffff; --ink: #191919; --ink2: #666666;
  --grid: #e7e7e7; --axis: #c2c2c2; --s1: #257de0; --s2: #f47230;
  --border: rgba(11,11,11,0.10); --wash: rgba(37,125,224,0.10); --hover: rgba(11,11,11,0.04);
}
@media (prefers-color-scheme: dark) {
  :root {
    color-scheme: dark;
    --page: #0b0b0b; --surface: #191919; --ink: #efefef; --ink2: #9c9c9c;
    --grid: #303030; --axis: #474747; --s1: #338ced; --s2: #e76624;
    --border: rgba(255,255,255,0.10); --wash: rgba(51,140,237,0.12); --hover: rgba(255,255,255,0.05);
  }
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--page); color: var(--ink);
  font: 14px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif; }
main { max-width: 1040px; margin: 0 auto; padding: 32px 20px 48px; }
h1 { font-size: 22px; font-weight: 600; margin: 0 0 6px; }
h2 { font-size: 15px; font-weight: 600; margin: 0 0 2px; }
p { margin: 0; }
.sub { color: var(--ink2); }
a { color: inherit; }
.controls { display: flex; flex-wrap: wrap; gap: 20px; align-items: end; margin: 24px 0 16px;
  padding: 14px 16px; background: var(--surface); border: 1px solid var(--border); border-radius: 8px; }
.cardctl { display: flex; align-items: center; gap: 10px; margin: 10px 0 2px; font-size: 12px; color: var(--ink2); }
.cardctl input[type=range] { width: 260px; accent-color: var(--s1); }
.cardctl b { color: var(--ink); font-weight: 600; font-variant-numeric: tabular-nums; min-width: 44px; }
.controls label { display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: var(--ink2); }
.controls input[type=number] { width: 76px; }
.controls input, .controls select { font: inherit; color: var(--ink); background: var(--surface);
  border: 1px solid var(--border); border-radius: 6px; padding: 4px 6px; }
.controls input[type=range] { width: 200px; padding: 0; accent-color: var(--s1); }
.controls select { max-width: 340px; }
.dsnote { color: var(--ink2); font-size: 12px; margin: -6px 0 16px; }
.s2-dot { fill: var(--s2); stroke: var(--surface); stroke-width: 2; }
.s2-path { stroke: var(--s2); stroke-width: 2; fill: none; stroke-linejoin: round; stroke-linecap: round; }
.hollow1 { fill: var(--surface); stroke: var(--s1); stroke-width: 2; }
.hollow2 { fill: var(--surface); stroke: var(--s2); stroke-width: 2; }
.tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; margin-bottom: 16px; }
.tile, .card { background: var(--surface); border: 1px solid var(--border); border-radius: 8px; }
.tile { padding: 14px 16px; }
.tile .label { color: var(--ink2); font-size: 12px; }
.tile .value { font-size: 26px; font-weight: 600; margin: 2px 0; }
.tile .note { color: var(--ink2); font-size: 12px; }
.card { padding: 16px 16px 8px; margin-bottom: 16px; }
.legend { display: flex; flex-wrap: wrap; gap: 16px; margin: 8px 0 0; color: var(--ink2); font-size: 12px; }
.key { display: inline-flex; align-items: center; gap: 6px; }
.key svg { overflow: visible; }
svg.chart { width: 100%; height: auto; display: block; margin-top: 6px; }
svg text { font: 12px system-ui, -apple-system, "Segoe UI", sans-serif; font-variant-numeric: tabular-nums; }
.t-ink { fill: var(--ink); } .t-ink2 { fill: var(--ink2); }
.grid { stroke: var(--grid); stroke-width: 1; } .axis { stroke: var(--axis); stroke-width: 1; }
.limit { stroke: var(--ink2); stroke-width: 1; stroke-dasharray: 4 3; }
.s1-line { stroke: var(--s1); stroke-width: 2; fill: none; stroke-linejoin: round; stroke-linecap: round; }
.s1-dot { fill: var(--s1); stroke: var(--surface); stroke-width: 2; }
.s2-line { stroke: var(--s2); stroke-width: 2; stroke-linecap: round; }
.wash { fill: var(--wash); }
.row:focus { outline: none; } .row:focus .hit, .row:hover .hit { fill: var(--hover); }
.row.sel .hit { fill: var(--hover); stroke: var(--border); }
.cross { stroke: var(--ink2); stroke-width: 1; }
.ring { fill: none; stroke: var(--ink); stroke-width: 2; }
#tip { position: fixed; pointer-events: none; z-index: 10; max-width: 320px; padding: 8px 10px;
  background: var(--surface); color: var(--ink); border: 1px solid var(--border); border-radius: 6px;
  box-shadow: 0 4px 16px rgba(0,0,0,0.12); font-size: 12px; display: none; }
#tip b { font-weight: 600; } #tip .m { color: var(--ink2); }
details { background: var(--surface); border: 1px solid var(--border); border-radius: 8px; padding: 12px 16px; }
summary { cursor: pointer; font-weight: 600; }
table { border-collapse: collapse; width: 100%; margin-top: 12px; font-size: 12px; font-variant-numeric: tabular-nums; }
th, td { text-align: right; padding: 5px 8px; border-bottom: 1px solid var(--grid); }
th:first-child, td:first-child { text-align: left; }
th { color: var(--ink2); font-weight: 500; }
.tiergrid { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 16px; margin: 12px 0; }
.tier { border-top: 2px solid var(--axis); padding-top: 8px; font-size: 12px; }
.tier h3 { font-size: 13px; font-weight: 600; margin: 0 0 4px; }
.tier p + p { margin-top: 6px; }
.tier .lim { font-weight: 600; font-variant-numeric: tabular-nums; }
.fine { color: var(--ink2); font-size: 12px; margin-bottom: 8px; }
footer { margin-top: 24px; color: var(--ink2); font-size: 12px; }
footer p + p { margin-top: 6px; }
</style>
</head>
<body>
<main>
  <h1>What does a digital health twin's answer reveal?</h1>
  <p class="sub">Leakage of each answer, in bits, on the call's own twin-llm data, measured against the
    three-tier governance framework of <a href="https://doi.org/10.21827/yoda.2026.43868">Zwitter (2026)</a>.
    Change the tier limits to see which answers an export check would stop.</p>

  <div class="controls" role="group" aria-label="Settings">
    <label>Data<select id="ds"></select></label>
    <label>Tier 1 limit (bits)<input id="lim1" type="number" min="0" step="0.05"></label>
    <label>Tier 2 limit (bits)<input id="lim2" type="number" min="0" step="0.05"></label>
    <label>Tier 3 limit (bits)<input id="lim3" type="number" min="0" step="0.05"></label>
    <label>Per-person view<select id="pick"></select></label>
  </div>
  <p class="dsnote" id="dsnote"></p>

  <section class="card" id="tiers">
    <h2>The three tiers and their limits</h2>
    <p class="sub">The framework (§4.2) sorts health data by how far it can be anonymised. An answer is judged by
      the tier of the attribute it reveals something about, not by what it states: an age group is Tier 1 data,
      but what it reveals about diabetes status is held to the Tier 2 limit.</p>
    <div class="tiergrid" id="tierGrid"></div>
    <p class="fine">A limit of <i>t</i> bits means an answer may make a right guess about the attribute at most
      2<sup><i>t</i></sup> times as likely as it was before the answer. The limits are illustrative policy
      settings, not taken from the paper, which defines the tiers qualitatively; change them above.</p>
  </section>

  <div class="tiles">
    <div class="tile"><div class="label">Answers over their limit</div><div class="value" id="tFail"></div><div class="note" id="tFailNote"></div></div>
    <div class="tile" id="tNoiseTile"><div class="label" id="tNoiseLabel"></div><div class="value" id="tNoise"></div><div class="note" id="tNoiseNote"></div></div>
    <div class="tile"><div class="label">People over the limit</div><div class="value" id="tPeople"></div><div class="note" id="tPeopleNote"></div></div>
  </div>

  <section class="card" id="cardA">
    <h2 id="aTitle"></h2>
    <p class="sub" id="aSub"></p>
    <label class="cardctl" id="noiseCtl">Noise b<input id="noise" type="range" min="0" step="1"><b id="bval"></b></label>
    <div class="legend">
      <span class="key"><svg width="12" height="12"><circle cx="6" cy="6" r="4" class="s1-dot"/></svg>cohort average (held-out g-leakage)</span>
      <span class="key"><svg width="12" height="12"><circle cx="6" cy="6" r="4" class="s2-dot"/></svg>95th-percentile person (PML)</span>
      <span class="key" id="aFloorKey"><svg width="12" height="12"><circle cx="6" cy="6" r="4" class="hollow1"/></svg>value withheld, only its existence released</span>
    </div>
    <svg class="chart" id="chartA" viewBox="0 0 960 330" role="img" aria-label="Leakage against signal kept, for each noise level"></svg>
  </section>

  <section class="card">
    <h2>What each answer reveals, against its tier's limit</h2>
    <p class="sub">Tier of the target attribute (T1–T3). Hover or focus a row for figures; click it for the per-person view.</p>
    <div class="legend">
      <span class="key"><svg width="12" height="12"><circle cx="6" cy="6" r="4" class="s1-dot"/></svg>held-out attack (lower bound)</span>
      <span class="key"><svg width="6" height="14"><line x1="3" y1="1" x2="3" y2="13" class="s2-line"/></svg>plug-in estimate</span>
      <span class="key"><svg width="6" height="14"><line x1="3" y1="1" x2="3" y2="13" style="stroke:var(--ink2)"/></svg>tier limit</span>
    </div>
    <svg class="chart" id="chartB" role="img" aria-label="Leakage per twin answer"></svg>
  </section>

  <section class="card">
    <h2 id="cTitle"></h2>
    <p class="sub" id="cSub"></p>
    <div class="legend">
      <span class="key"><svg width="16" height="4"><line x1="0" y1="2" x2="16" y2="2" class="s1-line"/></svg>each person's own answer (pointwise maximal leakage)</span>
      <span class="key"><svg width="16" height="4"><line x1="0" y1="2" x2="16" y2="2" class="s2-line"/></svg>cohort average (held-out g-leakage)</span>
      <span class="key"><svg width="16" height="4"><line x1="0" y1="2" x2="16" y2="2" class="limit"/></svg>tier limit</span>
    </div>
    <svg class="chart" id="chartC" viewBox="0 0 960 300" role="img" aria-label="Bits revealed per person"></svg>
  </section>

  <details>
    <summary>Table view</summary>
    <table id="table"></table>
  </details>

  <footer>
    <p>Held-out: accuracy of the optimal guesser on people it was not fitted to, a lower bound. Plug-in: the conservative
      estimate on all people. FAIL: the held-out attack exceeds the limit. AT RISK: only the plug-in estimate does.
      Limits are illustrative policy parameters; the paper defines the tiers qualitatively.</p>
    <p>Data: the synthetic Synthea cohorts of <a href="https://github.com/Opening-Science/twin-llm">twin-llm</a>, the
      call's reference twin, and a synthetic genomic extension. No real person's data. Generated by
      <a href="https://github.com/Zwandrej/twin-leakage-audit">twin-leakage-audit</a>.</p>
  </footer>
</main>
<div id="tip" role="status"></div>
<script id="data" type="application/json">__DATA__</script>
<script>
"use strict";
const D = JSON.parse(document.getElementById("data").textContent);
const NS = "http://www.w3.org/2000/svg";
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const f3 = (v) => Number(v).toFixed(3);
const pct = (v) => Math.round(v * 100) + "%";
const nice = (s) => s.replace(" -> ", " → ");

function el(tag, attrs, parent) {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs || {})) e.setAttribute(k, v);
  if (parent) parent.appendChild(e);
  return e;
}
function text(parent, x, y, s, cls, anchor) {
  const t = el("text", {x, y, class: cls || "t-ink2", "text-anchor": anchor || "start"}, parent);
  t.textContent = s;
  return t;
}
function ticks(max) {
  const step = [0.1, 0.2, 0.25, 0.5, 1, 2].find((s) => max / s <= 6) || 5;
  const out = [];
  for (let v = 0; v <= max + 1e-9; v += step) out.push(+v.toFixed(2));
  return out;
}
function svgPoint(svg, evt) {
  const p = svg.createSVGPoint();
  p.x = evt.clientX; p.y = evt.clientY;
  return p.matrixTransform(svg.getScreenCTM().inverse());
}

const tip = $("#tip");
function showTip(html, x, y) {
  tip.innerHTML = html;
  tip.style.display = "block";
  const w = tip.offsetWidth, h = tip.offsetHeight;
  tip.style.left = Math.min(x + 14, window.innerWidth - w - 8) + "px";
  tip.style.top = Math.max(8, y - h - 12) + "px";
}
function hideTip() { tip.style.display = "none"; }

const DS = D.datasets;
let R, S;
const state = {
  ds: 0,
  lim: {1: +D.defaults["1"], 2: +D.defaults["2"], 3: +D.defaults["3"]},
  b: 0,
  sel: 0,
};

const total = (dist) => dist.reduce((a, [, c]) => a + c, 0);
function shareOverDist(dist, lim) {
  let k = 0;
  for (const [v, c] of dist) if (v > lim) k += c;
  return k / total(dist);
}
function p95(dist) {
  const n = total(dist), target = 0.05 * n;
  let k = 0;
  for (const [v, c] of dist) { k += c; if (k >= target) return v; }
  return 0;
}
const limitOf = (r) => state.lim[r.target_tier];
const avgOf = (r) => r.g_leakage_heldout_bits;
function verdict(r) {
  const lim = limitOf(r);
  return r.g_leakage_heldout_bits > lim ? "FAIL" : r.g_leakage_plugin_bits > lim ? "AT RISK" : "PASS";
}
const mark = {PASS: "✓", FAIL: "✗", "AT RISK": "!"};
const shareOver = (r) => shareOverDist(r.pml_distribution, limitOf(r));
const sweepLim = () => state.lim[S.target_tier];

// ---------------------------------------------------------------- tiles
function drawTiles() {
  const v = R.map(verdict);
  const fails = v.filter((x) => x === "FAIL").length, risk = v.filter((x) => x === "AT RISK").length;
  $("#tFail").textContent = `${fails} of ${R.length}`;
  $("#tFailNote").textContent = risk ? `plus ${risk} at risk` : "none at risk";
  if (S) {
    const row = S.rows[state.b], lim = sweepLim();
    $("#tNoiseLabel").textContent = `People over the limit, ${S.spec.answer} at b = ${row.noise_scale} ${S.spec.unit}`;
    $("#tNoise").textContent = pct(shareOverDist(row.pml_distribution, lim));
    $("#tNoiseNote").textContent = `average ${f3(row.g_leakage_heldout_bits)} bits (${row.g_leakage_heldout_bits > lim ? "over" : "within"} ` +
      `${lim}) · ${pct(row.utility_r2)} of the signal kept`;
  }
  const r = R[state.sel];
  $("#tPeople").textContent = pct(shareOver(r));
  $("#tPeopleNote").textContent = nice(r.label);
}

// ---------------------------------------------------------------- chart A
function drawA() {
  const svg = $("#chartA");
  svg.replaceChildren();
  const rows = S.rows, F = S.floor, lim = sweepLim();
  const W = 960, H = 330, m = {l: 56, r: 20, t: 14, b: 46};
  const p95s = rows.map((r) => p95(r.pml_distribution));
  const ymax = Math.max(...p95s, ...rows.map(avgOf), lim, F ? p95(F.pml_distribution) : 0) * 1.15;
  const x = (v) => m.l + 12 + v * (W - m.l - m.r - 12);
  const y = (v) => H - m.b - (v / ymax) * (H - m.t - m.b);
  $("#aTitle").textContent = S.spec.title;
  $("#aSub").textContent = `${S.spec.answer[0].toUpperCase() + S.spec.answer.slice(1)} released with Laplace(b) noise, b in ` +
    `${S.spec.unit}. Leakage about ${S.spec.target.replace(/_/g, " ")} (tier ${S.target_tier}), n = ${S.n.toLocaleString()}, ` +
    `${S.n_with_value.toLocaleString()} with a value. Click a point to select it.`;
  $("#aFloorKey").style.display = F ? "" : "none";

  for (const t of ticks(ymax)) {
    el("line", {x1: m.l, x2: W - m.r, y1: y(t), y2: y(t), class: "grid"}, svg);
    text(svg, m.l - 8, y(t) + 4, t.toFixed(2), "t-ink2", "end");
  }
  for (const t of [0, 0.25, 0.5, 0.75, 1]) {
    el("line", {x1: x(t), x2: x(t), y1: m.t, y2: H - m.b, class: "grid"}, svg);
    text(svg, x(t), H - m.b + 18, pct(t), "t-ink2", "middle");
  }
  el("line", {x1: m.l, x2: W - m.r, y1: y(0), y2: y(0), class: "axis"}, svg);
  text(svg, (m.l + W - m.r) / 2, H - 8, `Signal kept: r² between released and true ${S.spec.answer}`, "t-ink2", "middle");
  const yl = text(svg, 14, (m.t + H - m.b) / 2, "Leakage (bits)", "t-ink2", "middle");
  yl.setAttribute("transform", `rotate(-90 14 ${(m.t + H - m.b) / 2})`);

  el("line", {x1: m.l, x2: W - m.r, y1: y(lim), y2: y(lim), class: "limit"}, svg);
  text(svg, W - m.r, y(lim) - 6, `Tier ${S.target_tier} limit · ${lim} bits`, "t-ink2", "end");

  el("polyline", {points: rows.map((r, i) => `${x(r.utility_r2)},${y(p95s[i])}`).join(" "), class: "s2-path"}, svg);
  el("polyline", {points: rows.map((r) => `${x(r.utility_r2)},${y(avgOf(r))}`).join(" "), class: "s1-line"}, svg);
  rows.forEach((r, i) => {
    el("circle", {cx: x(r.utility_r2), cy: y(p95s[i]), r: 4, class: "s2-dot"}, svg);
    el("circle", {cx: x(r.utility_r2), cy: y(avgOf(r)), r: 4, class: "s1-dot"}, svg);
  });
  if (F) {
    el("circle", {cx: x(0) - 10, cy: y(p95(F.pml_distribution)), r: 4, class: "hollow2"}, svg);
    el("circle", {cx: x(0) - 10, cy: y(avgOf(F)), r: 4, class: "hollow1"}, svg);
  }
  const s = rows[state.b], left = s.utility_r2 > 0.8;
  el("circle", {cx: x(s.utility_r2), cy: y(avgOf(s)), r: 9, class: "ring"}, svg);
  el("circle", {cx: x(s.utility_r2), cy: y(p95s[state.b]), r: 9, class: "ring"}, svg);
  text(svg, x(s.utility_r2) + (left ? -14 : 14), y(Math.max(avgOf(s), p95s[state.b])) - 12,
       `b = ${s.noise_scale}`, "t-ink", left ? "end" : "start");

  const cross = el("line", {y1: m.t, y2: H - m.b, class: "cross", visibility: "hidden"}, svg);
  const hit = el("rect", {x: m.l, y: m.t, width: W - m.l - m.r, height: H - m.t - m.b, fill: "transparent"}, svg);
  const nearest = (evt) => {
    const p = svgPoint(svg, evt);
    let best = 0;
    rows.forEach((r, i) => { if (Math.abs(x(r.utility_r2) - p.x) < Math.abs(x(rows[best].utility_r2) - p.x)) best = i; });
    return best;
  };
  hit.addEventListener("pointermove", (evt) => {
    const i = nearest(evt), r = rows[i];
    cross.setAttribute("x1", x(r.utility_r2)); cross.setAttribute("x2", x(r.utility_r2));
    cross.setAttribute("visibility", "visible");
    showTip(`<b>Noise b = ${r.noise_scale} ${esc(S.spec.unit)}</b><br>Signal kept: r² = ${f3(r.utility_r2)}<br>` +
      `Average (held-out): ${f3(avgOf(r))} bits<br>95th-percentile person: ${f3(p95s[i])} bits<br>` +
      `${pct(shareOverDist(r.pml_distribution, lim))} of people over the ${lim}-bit limit<br>` +
      `<span class="m">Attack guesses right ${pct(r.heldout_accuracy)} of the time (blind guess ${pct(r.baseline_accuracy)})</span>` +
      (F ? `<br><span class="m">Value withheld, existence only: ${f3(avgOf(F))} bits on average, ` +
        `${pct(shareOverDist(F.pml_distribution, lim))} over</span>` : ""),
      evt.clientX, evt.clientY);
  });
  hit.addEventListener("pointerleave", () => { cross.setAttribute("visibility", "hidden"); hideTip(); });
  hit.addEventListener("click", (evt) => { state.b = nearest(evt); $("#noise").value = state.b; update(); });
}

// ---------------------------------------------------------------- chart B
function drawB() {
  const svg = $("#chartB");
  svg.replaceChildren();
  const rowH = 30, W = 960, labelW = 360, verdW = 96, top = 8;
  const own = R.filter((r) => r.group === "own").length;
  const captions = own < R.length ? 2 : 0;
  const H = top + (R.length + captions) * rowH + 40;
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const L = labelW + 12, Rr = W - verdW - 12;
  const xmax = Math.max(...R.map((r) => r.g_leakage_plugin_bits), state.lim[1], state.lim[2], state.lim[3]) * 1.05;
  const x = (v) => L + (v / xmax) * (Rr - L);
  const bottom = H - 40;

  for (const t of ticks(xmax)) {
    el("line", {x1: x(t), x2: x(t), y1: top, y2: bottom, class: "grid"}, svg);
    text(svg, x(t), bottom + 18, t.toFixed(2), "t-ink2", "middle");
  }
  text(svg, (L + Rr) / 2, H - 4, "g-leakage about the target (bits)", "t-ink2", "middle");

  let slot = 0;
  const yOf = () => top + slot * rowH + rowH / 2;
  R.forEach((r, i) => {
    if (captions && i === 0) { text(svg, 0, yOf() + 4, "Answer judged against its own tier", "t-ink2"); slot++; }
    if (captions && i === own) {
      el("line", {x1: 0, x2: W, y1: top + slot * rowH, y2: top + slot * rowH, class: "axis"}, svg);
      text(svg, 0, yOf() + 4, "Linkability (§3.2): judged by what it reveals about another attribute", "t-ink2");
      slot++;
    }
    const cy = yOf();
    const v = verdict(r);
    const g = el("g", {class: "row" + (i === state.sel ? " sel" : ""), tabindex: 0, role: "button",
      "aria-label": `${nice(r.label)}: held-out ${f3(r.g_leakage_heldout_bits)} bits, limit ${limitOf(r)}, ${v}`}, svg);
    el("rect", {x: 0, y: cy - rowH / 2, width: W, height: rowH, rx: 4, class: "hit", fill: "transparent"}, g);
    text(g, 6, cy + 4, `${nice(r.label)}  ·  T${r.target_tier}`, "t-ink");
    const lim = limitOf(r);
    el("line", {x1: x(lim), x2: x(lim), y1: cy - 10, y2: cy + 10, style: "stroke:var(--ink2);stroke-width:1"}, g);
    el("line", {x1: x(r.g_leakage_heldout_bits), x2: x(r.g_leakage_plugin_bits), y1: cy, y2: cy, class: "s1-line"}, g);
    el("line", {x1: x(r.g_leakage_plugin_bits), x2: x(r.g_leakage_plugin_bits), y1: cy - 8, y2: cy + 8, class: "s2-line"}, g);
    el("circle", {cx: x(r.g_leakage_heldout_bits), cy, r: 4, class: "s1-dot"}, g);
    text(g, W - verdW + 8, cy + 4, `${mark[v]} ${v}`, "t-ink");

    const html = () => `<b>${esc(nice(r.label))}</b><br><span class="m">${esc(r.note)} · target tier ${r.target_tier}</span><br>` +
      `Held-out: ${f3(r.g_leakage_heldout_bits)} bits · plug-in: ${f3(r.g_leakage_plugin_bits)} bits<br>` +
      `Limit: ${lim} bits · maximal leakage ${f3(r.maximal_leakage_bits)} bits<br>` +
      `Attack accuracy ${pct(r.heldout_accuracy)} (blind guess ${pct(r.baseline_accuracy)})<br>` +
      `${pct(shareOver(r))} of people over the limit by their own answer<br><b>${v}</b>`;
    g.addEventListener("pointermove", (evt) => showTip(html(), evt.clientX, evt.clientY));
    g.addEventListener("pointerleave", hideTip);
    g.addEventListener("focus", () => { const b = g.getBoundingClientRect(); showTip(html(), b.left + 40, b.top); });
    g.addEventListener("blur", hideTip);
    const choose = () => { state.sel = i; $("#pick").value = i; update(); };
    g.addEventListener("click", choose);
    g.addEventListener("keydown", (evt) => { if (evt.key === "Enter" || evt.key === " ") { evt.preventDefault(); choose(); } });
    slot++;
  });
}

// ---------------------------------------------------------------- chart C
function drawC() {
  const r = R[state.sel];
  const lim = limitOf(r), avg = avgOf(r);
  const dist = r.pml_distribution, n = total(dist);
  $("#cTitle").textContent = `${pct(shareOver(r))} of people revealed more than the limit through their own answer`;
  $("#cSub").textContent = `${nice(r.label)} · target tier ${r.target_tier} · limit ${lim} bits · ` +
    `cohort average ${f3(avg)} bits · n = ${n.toLocaleString()}`;
  const svg = $("#chartC");
  svg.replaceChildren();
  const W = 960, H = 300, m = {l: 56, r: 150, t: 14, b: 46};
  const ymax = Math.max(dist[0][0], lim, avg, 0.5) * 1.12;
  const x = (i) => m.l + (i / n) * (W - m.l - m.r);
  const y = (v) => H - m.b - (v / ymax) * (H - m.t - m.b);

  for (const t of ticks(ymax)) {
    el("line", {x1: m.l, x2: W - m.r, y1: y(t), y2: y(t), class: "grid"}, svg);
    text(svg, m.l - 8, y(t) + 4, t.toFixed(2), "t-ink2", "end");
  }
  for (const t of [0, 0.25, 0.5, 0.75, 1]) text(svg, x(t * n), H - m.b + 18, pct(t), "t-ink2", "middle");
  el("line", {x1: m.l, x2: W - m.r, y1: y(0), y2: y(0), class: "axis"}, svg);
  text(svg, (m.l + W - m.r) / 2, H - 8, "People, most exposed first", "t-ink2", "middle");
  const yl = text(svg, 14, (m.t + H - m.b) / 2, "Bits revealed", "t-ink2", "middle");
  yl.setAttribute("transform", `rotate(-90 14 ${(m.t + H - m.b) / 2})`);

  let d = `M${x(0)},${y(dist[0][0])}`, k = 0;
  dist.forEach(([v, c], j) => {
    k += c;
    d += `H${x(k)}` + (j + 1 < dist.length ? `V${y(dist[j + 1][0])}` : "");
  });
  el("path", {d: d + `V${y(0)}H${x(0)}Z`, class: "wash"}, svg);
  el("path", {d, class: "s1-line"}, svg);
  el("line", {x1: m.l, x2: W - m.r, y1: y(avg), y2: y(avg), class: "s2-line"}, svg);
  el("line", {x1: m.l, x2: W - m.r, y1: y(lim), y2: y(lim), class: "limit"}, svg);
  const avgY = y(avg), limY = y(lim);
  const apart = Math.abs(avgY - limY) >= 16;
  text(svg, W - m.r + 8, avgY + 4, `average ${f3(avg)}`, "t-ink");
  text(svg, W - m.r + 8, apart ? limY + 4 : avgY + 20, `limit ${lim}`, "t-ink2");

  const cross = el("line", {y1: m.t, y2: H - m.b, class: "cross", visibility: "hidden"}, svg);
  const hit = el("rect", {x: m.l, y: m.t, width: W - m.l - m.r, height: H - m.t - m.b, fill: "transparent"}, svg);
  hit.addEventListener("pointermove", (evt) => {
    const p = svgPoint(svg, evt);
    const i = Math.min(n - 1, Math.max(0, Math.floor(((p.x - m.l) / (W - m.l - m.r)) * n)));
    let k2 = 0, v = dist[0][0];
    for (const [val, c] of dist) { if (i < k2 + c) { v = val; break; } k2 += c; }
    cross.setAttribute("x1", p.x); cross.setAttribute("x2", p.x); cross.setAttribute("visibility", "visible");
    showTip(`<b>${pct(i / n)} of people are more exposed</b><br>This person's answer revealed ${f3(v)} bits about ` +
      `${esc(r.target.replace(/_/g, " "))}<br><span class="m">It made one possible value ${Math.pow(2, v).toFixed(1)}× more likely ` +
      `than before the answer · ${v > lim ? "over" : "within"} the limit</span>`, evt.clientX, evt.clientY);
  });
  hit.addEventListener("pointerleave", () => { cross.setAttribute("visibility", "hidden"); hideTip(); });
}

// ---------------------------------------------------------------- table
function drawTable() {
  const head = ["Answer → target", "Tier", "Held-out", "Plug-in", "Maximal", "PML p95", "Limit", "Over limit", "Verdict"];
  const rows = R.map((r) => [nice(r.label), r.target_tier, f3(r.g_leakage_heldout_bits), f3(r.g_leakage_plugin_bits),
    f3(r.maximal_leakage_bits), f3(p95(r.pml_distribution)), limitOf(r), pct(shareOver(r)), verdict(r)]);
  $("#table").innerHTML = "<thead><tr>" + head.map((h) => `<th>${esc(h)}</th>`).join("") + "</tr></thead><tbody>" +
    rows.map((row) => "<tr>" + row.map((c) => `<td>${esc(c)}</td>`).join("") + "</tr>").join("") + "</tbody>";
}

// ---------------------------------------------------------------- tiers
function buildTiers() {
  $("#tierGrid").innerHTML = D.tiers.map((t) =>
    `<div class="tier"><h3>Tier ${t.tier} · ${esc(t.name)}</h3><p>${esc(t.summary)}</p>` +
    `<p class="sub">In this audit: ${esc(t.attributes.join(", "))}</p>` +
    `<p class="sub" title="${esc(t.condition)}">Limit <span class="lim t-lim" data-tier="${t.tier}"></span></p></div>`).join("");
}
function drawTierLimits() {
  for (const s of document.querySelectorAll(".t-lim")) {
    const v = state.lim[+s.dataset.tier];
    s.textContent = `${v} bits: a guess at most ${(2 ** v).toFixed(2)}× as likely`;
  }
}

function update() {
  drawTiles(); drawTierLimits();
  if (S) { drawA(); $("#bval").textContent = `${S.rows[state.b].noise_scale} ${S.spec.unit}`; }
  drawB(); drawC(); drawTable();
}

function load(i) {
  state.ds = i;
  const d = DS[i];
  R = d.results; S = d.sweep;
  $("#dsnote").textContent = `${d.title} · n = ${d.n.toLocaleString()}. ${d.note}`;
  const pick = $("#pick");
  pick.replaceChildren();
  R.forEach((r, j) => { const o = document.createElement("option"); o.value = j; o.textContent = nice(r.label); pick.appendChild(o); });
  const pref = ["hba1c [recorded] -> diabetes_status", "primary_diagnosis [bucketed] -> genomic_tier"];
  state.sel = Math.max(0, R.findIndex((r) => pref.includes(r.label)));
  pick.value = state.sel;
  const show = S ? "" : "none";
  $("#cardA").style.display = show; $("#noiseCtl").style.display = show; $("#tNoiseTile").style.display = show;
  if (S) {
    const j = S.rows.findIndex((r) => Math.abs(r.noise_scale - S.spec.default_noise) < 1e-9);
    state.b = j >= 0 ? j : 0;
    const noise = $("#noise");
    noise.max = S.rows.length - 1; noise.value = state.b;
  }
  update();
}

for (const t of [1, 2, 3]) {
  const inp = $(`#lim${t}`);
  inp.value = state.lim[t];
  inp.addEventListener("input", () => { const v = parseFloat(inp.value); if (v >= 0) { state.lim[t] = v; update(); } });
}
const dsSel = $("#ds");
DS.forEach((d, i) => { const o = document.createElement("option"); o.value = i; o.textContent = d.title; dsSel.appendChild(o); });
dsSel.addEventListener("change", () => load(+dsSel.value));
$("#pick").addEventListener("change", () => { state.sel = +$("#pick").value; update(); });
$("#noise").addEventListener("input", () => { state.b = +$("#noise").value; update(); });
buildTiers();
load(0);
</script>
</body>
</html>
"""
