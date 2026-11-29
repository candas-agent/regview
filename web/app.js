"use strict";

// ---------------------------------------------------------------------------
// State
// ---------------------------------------------------------------------------

const ui = {
  source: null,        // "live" or a snapshot file name
  data: null,          // last /api/state answer
  compare: null,       // {kind: "snapshot", data} | {kind: "reference", ref}
  paused: false,
  tab: "pins",
  selectedPin: null,
  previousRaw: null,   // raw words of the previous live read, to highlight changes
  activity: {},        // pin name -> number of level changes seen between live reads
};

// Count level changes (IDR or ODR) of each pin between two reads. The page reads a few times per
// second, so a pin toggling faster (buzzer) is seen as random changes: still counted as activity.
function trackActivity(previous, current) {
  if (!previous) return;
  const before = Object.fromEntries(previous.decoded.pins.map((p) => [p.name, p]));
  for (const pin of current.decoded.pins) {
    const b = before[pin.name];
    if (pin.kind !== "gpio" || !b) continue;
    if (b.level !== pin.level || b.out !== pin.out) ui.activity[pin.name] = (ui.activity[pin.name] || 0) + 1;
  }
}

const isActive = (name) => (ui.activity[name] || 0) >= 2;

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const hex = (v, digits = 8) => (v === null || v === undefined ? "—" : "0x" + v.toString(16).toUpperCase().padStart(digits, "0"));

function fmtHz(hz) {
  if (hz === null || hz === undefined) return "—";
  if (hz >= 1e6) return `${+(hz / 1e6).toFixed(3)} MHz`;
  if (hz >= 1e3) return `${+(hz / 1e3).toFixed(3)} kHz`;
  return `${+hz.toFixed(2)} Hz`;
}

async function api(path, options) {
  const response = await fetch(path, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || response.statusText);
  return data;
}

// ---------------------------------------------------------------------------
// Pin helpers
// ---------------------------------------------------------------------------

const CATEGORIES = {
  analog: ["Analogique (ADC/DAC)", "--c-analog"],
  af: ["Fonction alternative", "--c-af"],
  out: ["Sortie GPIO", "--c-out"],
  in: ["Entrée utilisée", "--c-in"],
  "in-pull": ["Entrée avec pull", "--c-in-pull"],
  unused: ["Entrée flottante (reset)", "--c-unused"],
  off: ["Port sans horloge", "--c-off"],
  system: ["Système", "--c-system"],
  power: ["Alimentation", "--c-power"],
};

function pinCategory(pin) {
  if (pin.kind === "power") return "power";
  if (pin.kind === "system") return "system";
  const mode = pin.mode;
  if (mode === "clock_off") return "off";
  if (mode === "analog") return "analog";
  if (mode.startsWith("af_")) return "af";
  if (mode.startsWith("output_")) return "out";
  if (mode === "input_pullup" || mode === "input_pulldown") return "in-pull";
  // A floating input that changes level is wired to something (Hall sensor...), even without a peripheral
  if (mode === "input_floating" && (pin.functions.length || isActive(pin.name))) return "in";
  return "unused";
}

const MODE_NAMES = {
  analog: "analogique", input_floating: "entrée flottante", input_pullup: "entrée pull-up",
  input_pulldown: "entrée pull-down", output_pp: "sortie push-pull", output_od: "sortie open-drain",
  af_pp: "AF push-pull", af_od: "AF open-drain", reserved: "réservé", clock_off: "port sans horloge",
};

// "ADC1_IN10 (regular #1)" -> "ADC1_IN10"
const shortFn = (name) => name.replace(/\s*\(.*\)$/, "");

function activeFunctions(pin) {
  return (pin.functions || []).filter((f) => f.active).map((f) => shortFn(f.name));
}

function pinRole(pin) {
  if (pin.kind !== "gpio") return "";
  const fns = activeFunctions(pin);
  if (fns.length) return [...new Set(fns)].join(", ");
  if (pin.mode.startsWith("output_")) return `OUT=${pin.out}`;
  if (pin.mode === "input_pullup") return "IN ↑";
  if (pin.mode === "input_pulldown") return "IN ↓";
  if (pin.mode === "analog") return "analog.";
  return pin.special || pin.note || "";
}

function pinSignature(pin) {
  if (!pin || pin.kind !== "gpio") return "";
  return `${pinCategory(pin)}|${[...new Set(activeFunctions(pin))].sort().join(",")}|${pin.mode}`;
}

// ---------------------------------------------------------------------------
// Comparison
// ---------------------------------------------------------------------------

function checkExpectation(pin, expect) {
  if (!pin || pin.kind !== "gpio") return false;
  const fns = activeFunctions(pin);
  if (expect === "ADC") return fns.some((f) => f.startsWith("ADC"));
  if (expect === "GPIO_OUT") return pin.mode.startsWith("output_");
  if (expect === "INPUT") return pin.mode.startsWith("input");
  return fns.includes(expect);
}

// Where did a signal go? ("TIM1_CH1" found on PE9)
function findSignal(pins, expect) {
  if (["ADC", "GPIO_OUT", "INPUT"].includes(expect)) return null;
  const p = pins.find((x) => activeFunctions(x).includes(expect));
  return p ? p.name : null;
}

// pin name -> {status: "diff" | "ok", text}
function compareMarks() {
  const marks = {};
  if (!ui.compare || !ui.data) return marks;
  const pins = ui.data.decoded.pins;
  const byName = Object.fromEntries(pins.map((p) => [p.name, p]));

  if (ui.compare.kind === "reference") {
    for (const entry of ui.compare.ref.pins) {
      const ok = checkExpectation(byName[entry.pin], entry.expect);
      if (!ok && entry.optional) continue;
      marks[entry.pin] = { status: ok ? "ok" : "diff", text: `${entry.label} : attendu ${entry.expect}` };
    }
  } else {
    const other = Object.fromEntries(ui.compare.data.decoded.pins.map((p) => [p.name, p]));
    for (const pin of pins) {
      if (pin.kind !== "gpio") continue;
      const b = other[pin.name];
      if (!b) {
        if (pinCategory(pin) !== "unused" && pinCategory(pin) !== "off") {
          marks[pin.name] = { status: "diff", text: "broche absente de l'autre boîtier" };
        }
      } else if (pinSignature(pin) !== pinSignature(b)) {
        marks[pin.name] = { status: "diff", text: `autre : ${MODE_NAMES[b.mode]} ${pinRole(b)}` };
      }
    }
  }
  return marks;
}

function renderCompareResult() {
  const box = $("compare-result");
  if (!ui.compare || !ui.data) { box.classList.add("hidden"); return; }
  box.classList.remove("hidden");
  const pins = ui.data.decoded.pins;
  const byName = Object.fromEntries(pins.map((p) => [p.name, p]));

  if (ui.compare.kind === "reference") {
    const ref = ui.compare.ref;
    let ok = 0, total = 0;
    const rows = ref.pins.map((entry) => {
      const pin = byName[entry.pin];
      const good = checkExpectation(pin, entry.expect);
      if (!entry.optional) { total++; if (good) ok++; }
      const found = pin ? `${MODE_NAMES[pin.mode] || pin.kind} ${esc(pinRole(pin))}` : "absente";
      const moved = good ? null : findSignal(pins, entry.expect);
      return `<tr class="clickable" data-pin="${esc(entry.pin)}">
        <td>${good ? '<span class="good">✓</span>' : entry.optional ? '<span class="muted">○</span>' : '<span class="bad">✗</span>'}</td>
        <td>${esc(entry.label)}${entry.optional ? ' <span class="muted">(optionnel)</span>' : ""}</td>
        <td class="mono">${esc(entry.pin)}</td><td class="mono">${esc(entry.expect)}</td>
        <td>${found}${moved ? `<br><b>→ trouvé sur ${esc(moved)}</b>` : ""}</td></tr>`;
    }).join("");
    box.innerHTML = `<h3>Référence : ${esc(ref.name)}</h3>
      <p class="muted">Source : ${esc(ref.source)}</p>
      <p><b class="${ok === total ? "good" : "bad"}">${ok} / ${total}</b> broches conformes</p>
      <table><tr><th></th><th>Rôle</th><th>Broche</th><th>Attendu</th><th>Trouvé</th></tr>${rows}</table>`;
  } else {
    const marks = compareMarks();
    const rows = Object.entries(marks).map(([name, m]) => {
      const pin = byName[name];
      return `<tr class="clickable" data-pin="${esc(name)}"><td class="mono">${esc(name)}</td>
        <td>${esc(MODE_NAMES[pin.mode])} ${esc(pinRole(pin))}</td><td>${esc(m.text.replace(/^autre : /, ""))}</td></tr>`;
    }).join("");
    box.innerHTML = `<h3>Différences avec ${esc(ui.compare.name)}</h3>
      ${rows ? `<table><tr><th>Broche</th><th>Ici</th><th>Autre</th></tr>${rows}</table>`
             : '<p class="good">Aucune différence de brochage.</p>'}`;
  }
  box.querySelectorAll("tr[data-pin]").forEach((tr) => tr.addEventListener("click", () => selectPin(tr.dataset.pin)));
}

// ---------------------------------------------------------------------------
// Package drawing
// ---------------------------------------------------------------------------

function renderPackage() {
  const d = ui.data.decoded;
  const pins = d.pins;
  const n = pins.length, side = n / 4;
  const pitch = n > 64 ? 22 : 30;
  const margin = 16, stub = 16, labelSpace = 215;
  const body = side * pitch + 2 * margin;
  const x0 = stub + labelSpace, y0 = stub + labelSpace;
  const size = body + 2 * (stub + labelSpace);
  const marks = compareMarks();

  let svg = `<svg viewBox="0 0 ${size} ${size}" xmlns="http://www.w3.org/2000/svg">`;
  svg += `<rect class="chip-body" x="${x0}" y="${y0}" width="${body}" height="${body}" rx="10"/>`;
  svg += `<circle class="chip-text" cx="${x0 + 22}" cy="${y0 + 22}" r="6" opacity=".5"/>`;

  const chip = d.chip;
  const cx = x0 + body / 2, cy = y0 + body / 2;
  const centerLines = [
    [ui.data.meta.package, 22, 700],
    [chipName(chip), 15, 400],
    [chip.read_protected ? "🔒 lecture protégée (RDP)" : chip.read_protected === false ? "non protégée" : "", 14, 400],
    [coreState(chip.core), 14, 400],
  ];
  centerLines.forEach(([text, fs, fw], i) => {
    svg += `<text class="chip-text" x="${cx}" y="${cy - 30 + i * 26}" text-anchor="middle" font-size="${fs}" font-weight="${fw}">${esc(text)}</text>`;
  });

  pins.forEach((pin, i) => {
    const s = Math.floor(i / side), k = i % side;
    const offset = margin + k * pitch + pitch / 2;
    let sx, sy, w, h, lx, ly, rotate, anchor, nx, ny, dotx, doty;
    if (s === 0) {        // left, top to bottom
      sy = y0 + offset - 5; sx = x0 - stub; w = stub; h = 10;
      lx = sx - 6; ly = sy + 9; anchor = "end"; rotate = 0;
      nx = x0 + 4; ny = sy + 8; dotx = sx + 5; doty = sy + 5;
    } else if (s === 1) { // bottom, left to right
      sx = x0 + offset - 5; sy = y0 + body; w = 10; h = stub;
      lx = sx + 8; ly = sy + stub + 6; anchor = "end"; rotate = -90;
      nx = sx + 1; ny = sy - 4; dotx = sx + 5; doty = sy + stub - 5;
    } else if (s === 2) { // right, bottom to top
      sy = y0 + body - offset - 5; sx = x0 + body; w = stub; h = 10;
      lx = sx + stub + 6; ly = sy + 9; anchor = "start"; rotate = 0;
      nx = sx - 14; ny = sy + 8; dotx = sx + stub - 5; doty = sy + 5;
    } else {              // top, right to left
      sx = x0 + body - offset - 5; sy = y0 - stub; w = 10; h = stub;
      lx = sx + 8; ly = sy - 6; anchor = "start"; rotate = -90;
      nx = sx + 1; ny = y0 + 12; dotx = sx + 5; doty = sy + 5;
    }
    const cat = pinCategory(pin);
    const mark = marks[pin.name];
    const cls = ["pin", mark ? mark.status : "", ui.selectedPin === pin.name ? "selected" : ""].join(" ");
    const role = pinRole(pin);
    const transform = rotate ? ` transform="rotate(${rotate} ${lx} ${ly})"` : "";
    svg += `<g class="${cls}" data-pin="${esc(pin.name)}">`;
    svg += `<rect class="stub" x="${sx}" y="${sy}" width="${w}" height="${h}" rx="2" fill="var(${CATEGORIES[cat][1]})" ${mark && mark.status === "diff" ? 'stroke="var(--c-diff)" stroke-width="2.5"' : ""}/>`;
    if (pin.kind === "gpio" && pin.level !== null && pin.level !== undefined && pin.mode !== "clock_off") {
      svg += `<circle cx="${dotx}" cy="${doty}" r="3" fill="${pin.level ? "var(--c-level)" : "var(--body)"}" stroke="var(--body)" stroke-width=".8"/>`;
    }
    svg += `<text class="num" x="${nx}" y="${ny}">${pin.number}</text>`;
    const shown = (role.length > 26 ? role.slice(0, 25) + "…" : role) + (isActive(pin.name) ? " ⟳" : "");
    svg += `<text class="label" x="${lx}" y="${ly}" text-anchor="${anchor}"${transform}>${esc(pin.name)}${shown ? ` <tspan class="fn">${esc(shown)}</tspan>` : ""}</text>`;
    svg += `</g>`;
  });
  svg += `</svg>`;
  $("package-svg").innerHTML = svg;

  $("package-svg").querySelectorAll(".pin").forEach((g) => {
    g.addEventListener("click", () => selectPin(g.dataset.pin));
    g.addEventListener("mousemove", (e) => showTooltip(e, pinTooltip(g.dataset.pin)));
    g.addEventListener("mouseleave", hideTooltip);
  });
}

function chipName(chip) {
  const families = { 0x412: "STM32F1 basse densité", 0x410: "STM32F1 moyenne densité", 0x414: "STM32F1 haute densité",
    0x430: "STM32F1 XL", 0x418: "STM32F1 connectivité", 0x420: "STM32F100" };
  if (chip.dev_id === null) return "ID illisible";
  const name = families[chip.dev_id] || `DEV_ID ${hex(chip.dev_id, 3)}`;
  return chip.flash_kb ? `${name} · ${chip.flash_kb} Ko` : name;
}

function coreState(core) {
  if (core.lockup) return "⚠ cœur en lockup";
  if (core.active_exception === 3) return "⚠ cœur en HardFault";
  if (core.halted) return "cœur arrêté";
  if (core.sleeping) return "cœur en sommeil";
  if (core.active_exception) return `cœur dans ${core.active_exception_name}`;
  return "cœur en marche";
}

function pinTooltip(name) {
  const pin = ui.data.decoded.pins.find((p) => p.name === name);
  if (!pin) return "";
  if (pin.kind !== "gpio") return `<b>${pin.number} · ${esc(pin.name)}</b><br>${pin.kind === "power" ? "alimentation" : "système"}`;
  const mark = compareMarks()[name];
  return `<b>${pin.number} · ${esc(pin.name)}</b> ${pin.special ? `<span class="muted">(${esc(pin.special)})</span>` : ""}<br>
    ${esc(MODE_NAMES[pin.mode])}${pin.speed ? `, ${pin.speed}` : ""}<br>
    ${pin.level !== null && pin.level !== undefined ? `niveau lu : <b>${pin.level}</b>` : ""}
    ${ui.activity[name] ? `<br>⟳ ${ui.activity[name]} changements observés` : ""}
    ${(pin.functions || []).map((f) => `<br><span class="tag ${f.active ? "active" : ""}">${esc(f.name)}</span>`).join("")}
    ${mark ? `<br><span class="${mark.status === "ok" ? "good" : "bad"}">${esc(mark.text)}</span>` : ""}`;
}

function showTooltip(event, html) {
  const tip = $("tooltip");
  tip.innerHTML = html;
  tip.classList.remove("hidden");
  const x = Math.min(event.clientX + 14, window.innerWidth - tip.offsetWidth - 8);
  const y = Math.min(event.clientY + 14, window.innerHeight - tip.offsetHeight - 8);
  tip.style.left = `${x}px`;
  tip.style.top = `${y}px`;
}
const hideTooltip = () => $("tooltip").classList.add("hidden");

function selectPin(name) {
  ui.selectedPin = name;
  setTab("pins");
  render();
}

function renderPinDetail() {
  const box = $("pin-detail");
  const pin = ui.data.decoded.pins.find((p) => p.name === ui.selectedPin);
  if (!pin) { box.innerHTML = '<p class="muted">Clique sur une broche pour voir son détail.</p>'; return; }
  let other = "";
  if (ui.compare && ui.compare.kind === "snapshot") {
    const b = ui.compare.data.decoded.pins.find((p) => p.name === pin.name);
    other = `<dt>${esc(ui.compare.name)}</dt><dd>${b ? `${b.number} · ${esc(MODE_NAMES[b.mode] || b.kind)} ${esc(pinRole(b))}` : "absente"}</dd>`;
  }
  if (ui.compare && ui.compare.kind === "reference") {
    const entry = ui.compare.ref.pins.find((e) => e.pin === pin.name);
    if (entry) other = `<dt>Référence</dt><dd>${esc(entry.label)} (${esc(entry.expect)})</dd>`;
  }
  box.innerHTML = `<h3>Broche ${pin.number} · ${esc(pin.name)}</h3><dl class="kv">
    ${pin.kind === "gpio" ? `
      <dt>Mode</dt><dd>${esc(MODE_NAMES[pin.mode])}${pin.speed ? `, ${pin.speed}` : ""}</dd>
      <dt>Niveau lu (IDR)</dt><dd>${pin.level ?? "—"}</dd>
      <dt>ODR</dt><dd>${pin.out ?? "—"}</dd>
      <dt>Activité</dt><dd>${ui.activity[pin.name] ? `${ui.activity[pin.name]} changements observés` : "aucune vue"}</dd>
      ${pin.special ? `<dt>Fonction fixe</dt><dd>${esc(pin.special)}</dd>` : ""}
      ${pin.note ? `<dt>Note</dt><dd>${esc(pin.note)}</dd>` : ""}
      <dt>Fonctions</dt><dd>${(pin.functions || []).map((f) => `<span class="tag ${f.active ? "active" : ""}">${esc(f.name)}</span>`).join("") || "—"}</dd>`
    : `<dt>Type</dt><dd>${pin.kind === "power" ? "alimentation" : "système"}</dd>`}
    ${other}</dl>`;
}

function renderLegend() {
  const counts = {};
  for (const pin of ui.data.decoded.pins) counts[pinCategory(pin)] = (counts[pinCategory(pin)] || 0) + 1;
  $("legend").innerHTML = `<h3>Légende</h3><div class="legend">${Object.entries(CATEGORIES).map(([k, [label, color]]) =>
    `<div><span class="sw" style="background:var(${color})"></span>${label} <span class="muted">${counts[k] || 0}</span></div>`).join("")}
    <div><span class="sw" style="background:var(--c-level);border-radius:50%"></span>niveau haut</div>
    <div>⟳ niveau qui change (live)</div>
    ${ui.compare ? `<div><span class="sw" style="border:2px solid var(--c-diff)"></span>différence</div>` : ""}</div>`;
}

function renderPinTable() {
  const showAll = $("show-all-pins").checked;
  const marks = compareMarks();
  const rows = ui.data.decoded.pins
    .filter((p) => p.kind === "gpio" && (showAll || !["unused", "off"].includes(pinCategory(p))))
    .map((p) => `<tr class="clickable" data-pin="${esc(p.name)}">
      <td>${p.number}</td><td class="mono">${esc(p.name)}</td>
      <td><span class="sw" style="background:var(${CATEGORIES[pinCategory(p)][1]})"></span>${esc(MODE_NAMES[p.mode])}</td>
      <td>${p.level ?? ""}</td>
      <td>${ui.activity[p.name] ? `${isActive(p.name) ? "⟳ " : ""}${ui.activity[p.name]}` : ""}</td>
      <td>${(p.functions || []).map((f) => `<span class="tag ${f.active ? "active" : ""}">${esc(f.name)}</span>`).join("")} ${p.special ? `<span class="muted">${esc(p.special)}</span>` : ""}</td>
      <td>${marks[p.name] ? `<span class="${marks[p.name].status === "ok" ? "good" : "bad"}">${esc(marks[p.name].text)}</span>` : ""}</td></tr>`)
    .join("");
  $("pin-table").innerHTML = `<table><tr><th>N°</th><th>Broche</th><th>Mode</th><th>Niveau</th><th title="Changements de niveau observés depuis le début de la lecture live">Activité</th><th>Fonctions</th><th>Comparaison</th></tr>${rows}</table>`;
  $("pin-table").querySelectorAll("tr[data-pin]").forEach((tr) => tr.addEventListener("click", () => selectPin(tr.dataset.pin)));
}

// ---------------------------------------------------------------------------
// Timers
// ---------------------------------------------------------------------------

// Find which pins carry a timer signal (TIM1_CH1 -> "PA8")
function signalPins(signal) {
  return ui.data.decoded.pins.filter((p) => activeFunctions(p).includes(signal)).map((p) => p.name);
}

// Output level of a PWM channel at phase t (0..1 of one period), before dead time.
function refLevel(tim, ch, t) {
  t = ((t % 1) + 1) % 1;
  const arr = tim.arr || 1;
  const cnt = tim.center_aligned ? arr * (1 - Math.abs(2 * t - 1)) : (tim.down ? arr * (1 - t) : arr * t);
  const match = cnt < ch.ccr;
  switch (ch.oc_mode) {
    case "PWM1": return match;
    case "PWM2": return !match;
    case "force active": return true;
    case "force inactive": return false;
    default: return false;
  }
}

function wavePath(fn, x0, width, yHigh, yLow, samples = 600) {
  let d = "", prev = null;
  for (let i = 0; i <= samples; i++) {
    const t = i / samples;
    const y = fn(t) ? yHigh : yLow;
    const x = x0 + t * width;
    if (prev === null) d += `M${x},${y}`;
    else if (y !== prev) d += `L${x},${prev}L${x},${y}`;
    prev = y;
  }
  return d + `L${x0 + width},${prev}`;
}

function adcTriggerMarks(tim) {
  // ADC conversions started by this timer, as phases within the period
  const marks = [];
  for (const adc of ui.data.decoded.adcs) {
    if (!adc.on) continue;
    for (const kind of ["regular", "injected"]) {
      const trig = adc[kind].trigger;
      if (!trig.startsWith(tim.name + "_")) continue;
      const what = trig.slice(tim.name.length + 1);
      let phases = [];
      if (what === "TRGO") {
        if (tim.trgo === "update") phases = tim.center_aligned ? [0, 0.5] : [0];
        else if (tim.trgo.startsWith("OC")) {
          const ch = tim.channels[+tim.trgo[2] - 1];
          const d = ch.ccr / (tim.arr || 1);
          phases = tim.center_aligned ? [d / 2, 1 - d / 2] : [d];
        }
      } else if (what.startsWith("CC")) {
        const ch = tim.channels[+what[2] - 1];
        const d = ch.ccr / (tim.arr || 1);
        phases = tim.center_aligned ? [d / 2, 1 - d / 2] : [d];
      }
      phases.forEach((p) => marks.push({ phase: p, label: `${adc.name} ${kind}` }));
    }
  }
  return marks;
}

function timerWave(tim) {
  const width = 760, x0 = 120, rowH = 34;
  const rows = [];
  for (const ch of tim.channels) {
    if (ch.direction !== "output") continue;
    if (ch.enabled || ch.n_enabled || ch.n === 4) rows.push(ch);
  }
  const deadFrac = tim.deadtime_ns && tim.freq_hz ? tim.deadtime_ns * 1e-9 * tim.freq_hz : 0;
  const nRows = 2 + rows.reduce((n, ch) => n + 1 + (tim.advanced && ch.n < 4 ? 1 : 0), 0);
  const height = nRows * rowH + 30;
  let svg = `<svg class="wave" viewBox="0 0 ${x0 + width + 20} ${height}" xmlns="http://www.w3.org/2000/svg">`;

  // Counter
  let y = 6;
  const arr = tim.arr || 1;
  const counterH = 2 * rowH;
  const cy = (v) => y + counterH - 6 - (v / arr) * (counterH - 12);
  let counter = "";
  for (let i = 0; i <= 200; i++) {
    const t = i / 200;
    const v = tim.center_aligned ? arr * (1 - Math.abs(2 * t - 1)) : (tim.down ? arr * (1 - t) : arr * t);
    counter += `${i ? "L" : "M"}${x0 + t * width},${cy(v)}`;
  }
  svg += `<text class="lbl" x="4" y="${y + 20}">CNT</text><path class="counter" d="${counter}"/>`;
  for (const ch of rows) {
    if (ch.ccr <= arr) svg += `<line class="ccr" x1="${x0}" x2="${x0 + width}" y1="${cy(ch.ccr)}" y2="${cy(ch.ccr)}"/>`;
  }
  // Live counter position (for center-aligned, the direction is unknown: shown on the rising half)
  if (tim.running && tim.cnt <= arr) {
    const phase = tim.center_aligned ? (tim.cnt / arr) / 2 : tim.cnt / arr;
    svg += `<line class="cnt" x1="${x0 + phase * width}" x2="${x0 + phase * width}" y1="${y}" y2="${y + counterH}"/>`;
  }
  y += counterH;

  for (const ch of rows) {
    const pinsH = signalPins(`${tim.name}_CH${ch.n}`).join(",");
    const active = ch.enabled && tim.moe !== false;
    const fnH = (t) => {
      const lvl = refLevel(tim, ch, t) && refLevel(tim, ch, t - deadFrac);
      return ch.inverted ? !lvl : lvl;
    };
    svg += `<text class="lbl" x="4" y="${y + 15}">CH${ch.n}</text><text x="4" y="${y + 28}">${esc(pinsH || (ch.enabled ? "" : "désactivé"))}</text>`;
    svg += `<path class="${active ? "hi" : "off"}" d="${wavePath(fnH, x0, width, y + 6, y + rowH - 8)}"/>`;
    y += rowH;
    if (tim.advanced && ch.n < 4) {
      const pinsL = signalPins(`${tim.name}_CH${ch.n}N`).join(",");
      const activeN = ch.n_enabled && tim.moe !== false;
      const fnL = (t) => {
        const lvl = !refLevel(tim, ch, t) && !refLevel(tim, ch, t - deadFrac);
        return ch.n_inverted ? !lvl : lvl;
      };
      svg += `<text class="lbl" x="4" y="${y + 15}">CH${ch.n}N</text><text x="4" y="${y + 28}">${esc(pinsL || (ch.n_enabled ? "" : "désactivé"))}</text>`;
      svg += `<path class="${activeN ? "lo" : "off"}" d="${wavePath(fnL, x0, width, y + 6, y + rowH - 8)}"/>`;
      y += rowH;
    }
  }

  // Several ADCs can start at the same instant (dual mode): one marker, labels joined
  const byPhase = {};
  for (const m of adcTriggerMarks(tim)) (byPhase[m.phase.toFixed(4)] ||= []).push(m.label);
  for (const [phase, labels] of Object.entries(byPhase)) {
    const x = x0 + +phase * width;
    const anchor = +phase > 0.8 ? "end" : "start";
    svg += `<line class="trig" x1="${x}" x2="${x}" y1="4" y2="${y}"/><text x="${x + (anchor === "end" ? -3 : 3)}" y="${y + 14}" text-anchor="${anchor}" fill="var(--c-analog)">▲ ${esc(labels.join(" + "))}</text>`;
  }
  svg += `<line class="axis" x1="${x0}" x2="${x0 + width}" y1="${y}" y2="${y}"/>`;
  svg += `<text x="${x0}" y="${y + 26}">0</text><text x="${x0 + width}" y="${y + 26}" text-anchor="end">1 période</text>`;
  return svg + "</svg>";
}

// What a timer is used for, in plain words
function timerUses(t) {
  const uses = [];
  const outputs = [];
  for (const c of t.channels) {
    if (c.direction === "output" && c.enabled) outputs.push(...signalPins(`${t.name}_CH${c.n}`));
    if (c.direction === "output" && c.n_enabled) outputs.push(...signalPins(`${t.name}_CH${c.n}N`));
  }
  if (outputs.length) uses.push(`PWM sur ${outputs.join(", ")}`);
  const inputs = t.channels.filter((c) => c.direction === "input" && c.enabled).map((c) => `CH${c.n}`);
  if (inputs.length) uses.push(`capture d'entrée ${inputs.join(", ")}${t.hall_mode ? " (capteurs Hall)" : ""}`);
  const triggers = adcTriggerMarks(t).map((m) => m.label);
  if (triggers.length) uses.push(`déclenche ${[...new Set(triggers)].join(", ")}`);
  if (t.irqs.length && t.dier & 1) {
    uses.push(`interruption périodique (update) à ${fmtHz(t.freq_hz)}, priorité ${t.irqs[0].priority}`);
  } else if (t.irqs.length) {
    uses.push(`interruption ${t.irqs.map((i) => i.name).join(", ")}`);
  }
  if (!uses.length) uses.push(t.running ? "compte, sans sortie ni interruption (lu par le logiciel ?)" : "horloge activée mais timer arrêté");
  return uses;
}

function renderSystick() {
  const s = ui.data.decoded.systick;
  return `<div class="card"><h3>SysTick ${s.running ? "" : '<span class="muted">(arrêté)</span>'}</h3>
    <dl class="kv"><dt>Fréquence</dt><dd><b>${s.running ? fmtHz(s.freq_hz) : "—"}</b></dd>
    <dt>Horloge</dt><dd>${fmtHz(s.clock_hz)}</dd><dt>Reload</dt><dd>${s.reload}</dd>
    <dt>Interruption</dt><dd>${s.interrupt ? "oui (tick système)" : "non"}</dd></dl></div>`;
}

function renderTimers() {
  const timers = ui.data.decoded.timers.filter((t) => t.clock_enabled);
  const hint = `<p class="muted">Une interruption périodique de quelques kHz sans sortie sert souvent à une tâche de fond :
    générer le son du buzzer en basculant une GPIO, lire les Hall, cadencer la régulation.
    Regarde alors dans l'onglet Brochage quelle sortie a de l'activité (⟳).</p>`;
  if (!timers.length) { $("tab-timers").innerHTML = renderSystick() + '<p class="muted">Aucun timer avec horloge active.</p>'; return; }
  $("tab-timers").innerHTML = hint + renderSystick() + timers.map((t) => {
    const irqs = [];
    if (t.dier & 1) irqs.push("update");
    for (let i = 1; i <= 4; i++) if (t.dier & (1 << i)) irqs.push(`CC${i}`);
    const resolution = t.center_aligned ? t.arr : t.arr + 1;
    const hasOutputs = t.channels.some((c) => c.direction === "output" && (c.enabled || c.n_enabled));
    return `<div class="card"><h3>${t.name} ${t.running ? "" : '<span class="muted">(arrêté)</span>'}</h3>
      <p>${timerUses(t).map((u) => `<span class="tag active">${esc(u)}</span>`).join(" ")}</p>
      <div class="grid" style="grid-template-columns: 300px 1fr">
      <dl class="kv">
        <dt>${hasOutputs ? "Fréquence PWM" : "Fréquence (update)"}</dt><dd><b>${fmtHz(t.freq_hz)}</b></dd>
        <dt>Mode</dt><dd>${t.center_aligned ? `center-aligned ${t.center_aligned}` : t.down ? "comptage descendant" : "edge-aligned"}</dd>
        <dt>Horloge timer</dt><dd>${fmtHz(t.clock_hz)}</dd>
        <dt>PSC / ARR</dt><dd>${t.psc} / ${t.arr} <span class="muted">(${resolution} pas)</span></dd>
        ${t.advanced ? `<dt>RCR</dt><dd>${t.rcr}</dd>
        <dt>Dead-time</dt><dd>${t.deadtime_ns !== null ? `${t.deadtime_ns.toFixed(0)} ns` : "—"}</dd>
        <dt>MOE (sorties)</dt><dd>${t.moe ? "actives" : '<span class="bad">coupées</span>'}</dd>
        <dt>Break</dt><dd>${t.break_enabled ? "activé" : "non"}</dd>` : ""}
        <dt>TRGO</dt><dd>${t.trgo}</dd>
        ${t.hall_mode ? "<dt>Capteurs Hall</dt><dd>mode XOR (TI1S)</dd>" : ""}
        <dt>Interruptions</dt><dd>${irqs.join(", ") || "aucune"}${t.irqs.length ? ` <span class="muted">(NVIC : ${t.irqs.map((i) => `${i.name} prio ${i.priority}`).join(", ")})</span>` : irqs.length ? ' <span class="bad">(pas activée dans le NVIC)</span>' : ""}</dd>
        <dt>CNT</dt><dd class="mono">${t.cnt}</dd>
        ${t.channels.map((c) => `<dt>CH${c.n}</dt><dd>${c.direction === "input" ? "capture (entrée)" :
          `${c.oc_mode}, CCR ${c.ccr}${c.duty !== null ? ` (${(c.duty * 100).toFixed(1)} %)` : ""}`}</dd>`).join("")}
      </dl>
      <div>${hasOutputs ? timerWave(t) : ""}</div></div></div>`;
  }).join("");
}

// ---------------------------------------------------------------------------
// ADC & DMA
// ---------------------------------------------------------------------------

function renderAdc() {
  const d = ui.data.decoded;
  const adcclk = d.clocks.adcclk;
  const seqTable = (channels) => channels.length ? `<table><tr><th>Rang</th><th>Canal</th><th>Broche</th><th>Échantillonnage</th><th>Valeur</th></tr>
    ${channels.map((c, i) => `<tr><td>${i + 1}</td><td>IN${c.channel}</td><td class="mono">${esc(c.pin)}</td>
      <td>${c.sample_cycles} cycles <span class="muted">(${((c.sample_cycles + 12.5) / adcclk * 1e6).toFixed(2)} µs total)</span></td>
      <td>${c.value !== undefined && c.value !== null ? `<div style="display:flex;gap:8px;align-items:center">
        <div class="bar" style="flex:1"><span style="width:${Math.min(100, c.value / 40.95)}%"></span></div>
        <span class="mono">${c.value} <span class="muted">${(c.value * 3.3 / 4095).toFixed(3)} V</span></span></div>` : '<span class="muted">—</span>'}</td></tr>`).join("")}</table>`
    : '<p class="muted">non utilisée</p>';

  const adcs = d.adcs.filter((a) => a.clock_enabled).map((a) => `<div class="card"><h3>${a.name} ${a.on ? "" : '<span class="muted">(éteint)</span>'}</h3>
    <dl class="kv">
      ${a.dual_mode !== null ? `<dt>Mode double</dt><dd>${esc(a.dual_mode)}</dd>` : ""}
      <dt>Continu / DMA</dt><dd>${a.continuous ? "continu" : "par déclenchement"} · ${a.dma ? "DMA" : "sans DMA"}</dd>
      <dt>Horloge ADC</dt><dd>${fmtHz(adcclk)}</dd>
      ${a.temp_sensor ? "<dt>Capteur interne</dt><dd>température + Vrefint activés</dd>" : ""}
    </dl>
    <h4>Regular — déclenché par ${esc(a.regular.trigger)}</h4>${seqTable(a.regular.channels)}
    <h4>Injected — déclenché par ${esc(a.injected.trigger)}</h4>${seqTable(a.injected.channels)}
    </div>`).join("");

  const dma = d.dma.length ? `<table><tr><th>Canal</th><th>Périphérique</th><th>Sens</th><th>Mémoire</th><th>Transferts</th><th>Taille</th><th>Données</th></tr>
    ${d.dma.map((c) => `<tr><td>${c.controller} ch${c.n} ${c.enabled ? "" : '<span class="muted">(off)</span>'}</td>
      <td class="mono">${esc(c.peripheral)}</td><td>${c.from_memory ? "mémoire → périph." : "périph. → mémoire"}${c.circular ? ", circulaire" : ""}</td>
      <td class="mono">${hex(c.maddr)}</td><td>${c.count}</td><td>${c.psize * 8} → ${c.msize * 8} bits</td>
      <td class="mono">${c.data ? c.data.slice(0, 16).map((v) => v.toString(16).toUpperCase()).join(" ") : "—"}</td></tr>`).join("")}</table>`
    : '<p class="muted">Aucun canal DMA configuré.</p>';

  $("tab-adc").innerHTML = `${adcs || '<p class="muted">Aucun ADC avec horloge active.</p>'}<div class="card"><h3>DMA</h3>${dma}</div>`;
}

// ---------------------------------------------------------------------------
// Clocks
// ---------------------------------------------------------------------------

function renderClocks() {
  const c = ui.data.decoded.clocks;
  const box = (x, y, w, title, value, on) =>
    `<rect class="box ${on ? "on" : ""}" x="${x}" y="${y}" width="${w}" height="52" rx="6"/>
     <text x="${x + 10}" y="${y + 20}">${esc(title)}</text><text class="freq" x="${x + 10}" y="${y + 40}">${esc(value)}</text>`;
  const edge = (x1, y1, x2, y2, on) => `<path class="edge ${on ? "on" : ""}" d="M${x1},${y1} C${(x1 + x2) / 2},${y1} ${(x1 + x2) / 2},${y2} ${x2},${y2}"/>`;
  const pll = c.sysclk_source === "PLL";
  const pllFromHse = c.pll_source.startsWith("HSE");
  // Edges first, so the boxes are drawn over them
  let svg = `<svg class="clock-svg" viewBox="0 0 1100 330" xmlns="http://www.w3.org/2000/svg">`;
  svg += edge(160, 46, 220, 96, pll && !pllFromHse);
  svg += edge(160, 146, 220, 96, pll && pllFromHse);
  svg += edge(390, 96, 450, 96, pll);
  svg += edge(160, 46, 450, 90, c.sysclk_source === "HSI");
  svg += edge(160, 146, 450, 102, c.sysclk_source === "HSE");
  svg += edge(620, 96, 660, 96, true);
  svg += edge(810, 96, 870, 36, true);
  svg += edge(810, 96, 870, 136, true);
  svg += edge(1090, 162, 1090, 210, true);
  svg += box(10, 20, 150, "HSI (interne)", "8 MHz", c.hsi_on);
  svg += box(10, 120, 150, "HSE (quartz)", c.hse_on ? fmtHz(c.hse_hz) + " *" : "éteint", c.hse_on);
  svg += box(220, 70, 170, `PLL ${c.pll_source} × ${c.pll_mul}`, c.pll_on ? fmtHz(c.pll_hz) : "éteinte", c.pll_on);
  svg += box(450, 70, 170, `SYSCLK (${c.sysclk_source})`, fmtHz(c.sysclk), true);
  svg += box(660, 70, 150, `AHB /${c.ahb_div}`, fmtHz(c.hclk), true);
  svg += box(870, 10, 220, `APB1 /${c.apb1_div}`, `${fmtHz(c.pclk1)} · TIM ${fmtHz(c.tim_apb1)}`, true);
  svg += box(870, 110, 220, `APB2 /${c.apb2_div}`, `${fmtHz(c.pclk2)} · TIM ${fmtHz(c.tim_apb2)}`, true);
  svg += box(870, 210, 220, `ADC /${c.adc_div}`, fmtHz(c.adcclk), true);
  svg += `<text x="10" y="300" fill="var(--muted)">* fréquence du quartz supposée (option --hse), elle ne se lit pas dans les registres.</text>`;
  $("tab-clocks").innerHTML = `<div class="card"><h3>Arbre d'horloge</h3>${svg}</svg></div>`;
}

// ---------------------------------------------------------------------------
// Interrupts & communication
// ---------------------------------------------------------------------------

function renderIrq() {
  const d = ui.data.decoded;
  const irqs = [...d.irqs].sort((a, b) => (a.priority ?? 99) - (b.priority ?? 99) || a.n - b.n);
  const irqTable = irqs.length ? `<table><tr><th>IRQ</th><th>Nom</th><th>Priorité</th></tr>
    ${irqs.map((i) => `<tr><td>${i.n}</td><td class="mono">${i.name}</td><td>${i.priority ?? "—"}</td></tr>`).join("")}</table>`
    : '<p class="muted">Aucune interruption activée dans le NVIC.</p>';
  const exti = d.exti.length ? `<table><tr><th>Ligne</th><th>Broche</th><th>Fronts</th><th>Type</th></tr>
    ${d.exti.map((e) => `<tr class="clickable" data-pin="${e.pin}"><td>EXTI${e.line}</td><td class="mono">${e.pin}</td>
      <td>${[e.rising && "montant", e.falling && "descendant"].filter(Boolean).join(" + ") || "—"}</td>
      <td>${[e.interrupt && "interruption", e.event && "événement"].filter(Boolean).join(", ")}</td></tr>`).join("")}</table>`
    : '<p class="muted">Aucune ligne EXTI active.</p>';
  const usarts = d.usarts.filter((u) => u.clock_enabled);
  const usartTable = usarts.length ? `<table><tr><th>Port</th><th>État</th><th>Débit</th><th>TX</th><th>RX</th><th>Réception</th></tr>
    ${usarts.map((u) => `<tr><td class="mono">${u.name}</td><td>${u.on ? "activé" : "off"} ${u.tx ? "TX" : ""} ${u.rx ? "RX" : ""}</td>
      <td>${u.baud ? `${u.baud} bauds` : "—"}</td><td class="mono">${signalPins(`${u.name}_TX`).join(",") || "—"}</td>
      <td class="mono">${signalPins(`${u.name}_RX`).join(",") || "—"}</td>
      <td>${[u.rx_interrupt && "interruption", u.dma_rx && "DMA"].filter(Boolean).join(", ") || "—"}</td></tr>`).join("")}</table>`
    : '<p class="muted">Aucun USART avec horloge active.</p>';
  const others = Object.entries(d.others).filter(([, on]) => on).map(([name]) => `<span class="tag active">${name}</span>`).join("")
    || '<span class="muted">aucun</span>';
  const enabled = Object.entries(d.enabled).filter(([, on]) => on).map(([name]) => `<span class="tag">${name}</span>`).join("");

  $("tab-irq").innerHTML = `<div class="grid">
    <div class="card"><h3>NVIC</h3>${irqTable}</div>
    <div class="card"><h3>EXTI</h3>${exti}</div>
    <div class="card"><h3>USART / UART</h3>${usartTable}<h4>I2C, SPI, DAC, CAN activés</h4>${others}</div>
    <div class="card"><h3>Horloges de périphériques activées (RCC)</h3>${enabled}</div></div>`;
  $("tab-irq").querySelectorAll("tr[data-pin]").forEach((tr) => tr.addEventListener("click", () => selectPin(tr.dataset.pin)));
}

// ---------------------------------------------------------------------------
// Raw registers
// ---------------------------------------------------------------------------

function renderRaw() {
  const prev = ui.previousRaw || {};
  const rows = ui.data.raw.map((b) => {
    const old = prev[b.addr];
    const words = b.words === null ? '<span class="bad">lecture impossible</span>'
      : b.words.map((w, i) => `<span class="${old && old[i] !== w ? "changed" : ""}" title="${hex(b.addr + 4 * i)}">${hex(w).slice(2)}</span>`).join(" ");
    return `<tr><td class="mono">${hex(b.addr)}</td><td>${esc(b.name)}</td><td class="mono">${words}</td></tr>`;
  }).join("");
  $("tab-raw").innerHTML = `<div class="card"><h3>Registres lus</h3>
    <p class="muted">Mots de 32 bits à partir de l'adresse. Surligné : valeur changée depuis la lecture précédente.</p>
    <table><tr><th>Adresse</th><th>Bloc</th><th>Mots</th></tr>${rows}</table></div>`;
}

// ---------------------------------------------------------------------------
// Page
// ---------------------------------------------------------------------------

function renderHeader() {
  const { meta, decoded } = ui.data;
  const chip = decoded.chip;
  $("chipbar").innerHTML = `
    <span>Source <b>${esc(ui.source === "live" ? meta.source || "live" : ui.source)}</b></span>
    <span>Puce <b>${esc(chipName(chip))}</b> <span class="mono">${hex(chip.idcode)}</span></span>
    <span>Protection <b>${chip.read_protected === null ? "?" : chip.read_protected ? "RDP activée" : "aucune"}</b></span>
    <span>Watchdog matériel <b>${chip.hardware_watchdog === null ? "?" : chip.hardware_watchdog ? "oui" : "non"}</b></span>
    <span>Cœur <b>${esc(coreState(chip.core))}</b></span>
    <span>SYSCLK <b>${fmtHz(decoded.clocks.sysclk)}</b></span>
    ${meta.label ? `<span>Snapshot <b>${esc(meta.label)}</b>${meta.saved ? ` <span class="muted">${esc(meta.saved)}</span>` : ""}</span>` : ""}`;

  const banners = [];
  if (meta.synthetic) banners.push(["info", "Données de démo synthétiques : elles imitent une carte RCT6 mais ne viennent pas d'une vraie puce."]);
  if (chip.core.faulted) banners.push(["warn", `Le firmware est planté (${esc(chip.core.active_exception_name)}${chip.core.lockup ? ", lockup" : ""}). Les registres montrent la configuration au moment du plantage ; seuls les périphériques autonomes (timers, ADC + DMA) continuent de tourner. Sur une carte de puissance, la PWM peut rester active sans contrôle.`]);
  if (chip.dev_id === null) banners.push(["warn", "L'identifiant de la puce n'a pas pu être lu."]);
  $("banners").innerHTML = banners.map(([kind, text]) => `<div class="banner ${kind}">${text}</div>`).join("");
}

function render() {
  if (!ui.data) return;
  renderHeader();
  if (ui.tab === "pins") { renderPackage(); renderLegend(); renderPinDetail(); renderCompareResult(); renderPinTable(); }
  if (ui.tab === "timers") renderTimers();
  if (ui.tab === "adc") renderAdc();
  if (ui.tab === "clocks") renderClocks();
  if (ui.tab === "irq") renderIrq();
  if (ui.tab === "raw") renderRaw();
}

function setTab(tab) {
  ui.tab = tab;
  document.querySelectorAll("nav button").forEach((b) => b.classList.toggle("active", b.dataset.tab === tab));
  document.querySelectorAll(".tab").forEach((s) => s.classList.toggle("active", s.id === `tab-${tab}`));
}

function setStatus(text, error = false) {
  $("status").textContent = text;
  $("status").classList.toggle("error", error);
}

async function load() {
  const pkg = $("package").value;
  const query = `source=${encodeURIComponent(ui.source)}${pkg ? `&package=${pkg}` : ""}`;
  const data = await api(`/api/state?${query}`);
  if (ui.data && ui.data.raw) ui.previousRaw = Object.fromEntries(ui.data.raw.map((b) => [b.addr, b.words]));
  if (ui.source === "live") trackActivity(ui.data, data);
  ui.data = data;
  render();
}

let pollTimer = null;
async function poll() {
  clearTimeout(pollTimer);
  const started = performance.now();
  try {
    await load();
    setStatus(ui.source === "live" ? `lecture ${Math.round(performance.now() - started)} ms` : "snapshot");
  } catch (e) {
    setStatus(e.message, true);
  }
  if (ui.source === "live" && !ui.paused) pollTimer = setTimeout(poll, 300);
}

async function loadCompare() {
  const value = $("compare").value;
  ui.compare = null;
  if (value.startsWith("ref:")) {
    ui.compare = { kind: "reference", ref: await api(`/api/reference?name=${encodeURIComponent(value.slice(4))}`) };
  } else if (value.startsWith("snap:")) {
    const name = value.slice(5);
    ui.compare = { kind: "snapshot", name, data: await api(`/api/state?source=${encodeURIComponent(name)}`) };
  }
  render();
}

async function init() {
  const sources = await api("/api/sources");
  const sourceSel = $("source");
  sourceSel.innerHTML = (sources.live ? `<option value="live">● Live (${esc(sources.live_meta.source)})</option>` : "")
    + sources.snapshots.map((s) => `<option value="${esc(s)}">${esc(s)}</option>`).join("");
  $("compare").innerHTML = '<option value="">—</option>'
    + sources.references.map((r) => `<option value="ref:${esc(r)}">Réf. ${esc(r.replace(/\.json$/, ""))}</option>`).join("")
    + sources.snapshots.map((s) => `<option value="snap:${esc(s)}">${esc(s)}</option>`).join("");
  $("save").disabled = !sources.live;
  ui.source = sourceSel.value;
  if (sources.live) $("package").value = sources.live_meta.package || "";

  sourceSel.addEventListener("change", () => {
    ui.source = sourceSel.value; ui.previousRaw = null; ui.data = null; ui.activity = {}; poll();
  });
  $("package").addEventListener("change", poll);
  $("compare").addEventListener("change", () => loadCompare().catch((e) => setStatus(e.message, true)));
  $("show-all-pins").addEventListener("change", render);
  $("pause").addEventListener("click", () => {
    ui.paused = !ui.paused;
    $("pause").textContent = ui.paused ? "▶ Reprendre" : "⏸ Pause";
    if (!ui.paused) poll();
  });
  $("save").addEventListener("click", async () => {
    const label = prompt("Nom du snapshot (ex. vct6-carte1-repos) :");
    if (!label) return;
    try {
      const pkg = $("package").value || "LQFP64";
      const result = await api(`/api/save?label=${encodeURIComponent(label)}&package=${pkg}`, { method: "POST" });
      setStatus(`enregistré : ${result.saved}`);
      const opt = `<option value="${esc(result.saved)}">${esc(result.saved)}</option>`;
      sourceSel.insertAdjacentHTML("beforeend", opt);
      $("compare").insertAdjacentHTML("beforeend", `<option value="snap:${esc(result.saved)}">${esc(result.saved)}</option>`);
    } catch (e) { setStatus(e.message, true); }
  });
  document.querySelectorAll("nav button").forEach((b) => b.addEventListener("click", () => { setTab(b.dataset.tab); render(); }));
  poll();
}

init().catch((e) => setStatus(e.message, true));
