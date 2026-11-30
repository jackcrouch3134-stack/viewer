const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const SAMPLE = `# Earth-Aware module
def receive_stream(packet):
    return packet

def analyze_signal(samples):
    return sum(samples) / max(len(samples), 1)
`;
const EMOJI = { monarch: "🦋", whale: "🐋", elephant: "🐘", turtle: "🐢", tern: "🕊️", salmon: "🐟" };
const LAYER_STYLE = {
  troposphere: ["#4f8bff", "#7fd0ff", 0.18], stratosphere: ["#7a5cff", "#4f8bff", 0.4],
  mesosphere: ["#c45cff", "#7a5cff", 0.8], thermosphere: ["#ff6fb5", "#c45cff", 1.4],
  exosphere: ["#ffb84d", "#ff6fb5", 2.6],
};

async function api(path, body) {
  const opts = body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
  return (await fetch(path, opts)).json();
}
const control = async (c, v) => { await api("/api/control", { control: c, value: v }); await pullState(); };

// ---- guide avatar ----------------------------------------------------------
function say(text) { $("say").textContent = text; $("mouth").setAttribute("d", "M104 156 Q121 180 138 156"); setTimeout(() => $("mouth").setAttribute("d", "M104 158 Q121 172 138 158"), 1400); }
$("guide").addEventListener("click", () => say(currentChapter() ? "Goal: " + currentChapter().goal + "." : "The Array is awake. Explore as long as you like."));

const MOODS = {
  grief: { mouth: "M104 166 Q121 154 138 166", bl: "M80 108 Q96 112 110 104", br: "M132 104 Q146 112 162 108" },
  wary: { mouth: "M106 162 Q121 164 136 162", bl: "M80 112 Q96 106 110 110", br: "M132 110 Q146 106 162 112" },
  hope: { mouth: "M104 158 Q121 172 138 158", bl: "M80 112 Q96 104 110 112", br: "M132 112 Q146 104 162 112" },
  peace: { mouth: "M100 156 Q121 180 142 156", bl: "M80 110 Q96 100 110 110", br: "M132 110 Q146 100 162 110" },
};
let mood = "hope";
function setMood(m) {
  mood = m; const d = MOODS[m] || MOODS.hope;
  $("mouth").setAttribute("d", d.mouth); $("browL").setAttribute("d", d.bl); $("browR").setAttribute("d", d.br);
}

// ---- story mode -----------------------------------------------------------------------
let story = null, prog = JSON.parse(localStorage.getItem("ea_story") || '{"idx":0,"count":0,"seen":false}');
const saveProg = () => localStorage.setItem("ea_story", JSON.stringify(prog));
const currentChapter = () => story && story.chapters[prog.idx];

function renderStory() {
  if (!story) return;
  const c = currentChapter();
  $("pips").innerHTML = story.chapters.map((_, i) => `<span class="pip ${i < prog.idx ? "done" : i === prog.idx ? "now" : ""}"></span>`).join("");
  if (c) {
    $("chapTag").textContent = `${c.day} of 7`;
    $("chapTitle").textContent = c.title;
    $("chapGoal").textContent = `Goal: ${c.goal}${c.need > 1 ? ` (${prog.count}/${c.need})` : ""}`;
    setMood(c.mood);
  } else {
    $("chapTag").textContent = "Complete"; $("chapTitle").textContent = story.title; $("chapGoal").textContent = "Jack is at peace. The planet is still live."; setMood("peace");
  }
}
function playScene(day, title, lines, then) {
  let i = 0;
  $("sceneDay").textContent = day; $("sceneTitle").textContent = title;
  const show = () => { $("sceneText").textContent = lines[i]; say(lines[i]); $("sceneNext").textContent = i === lines.length - 1 ? "Continue" : "Next"; };
  $("scene").hidden = false; show();
  $("sceneNext").onclick = () => { if (++i < lines.length) show(); else { $("scene").hidden = true; then && then(); } };
}
// Feeds are shared server state, so a chapter switches on the feed it needs before it starts (a visitor may have turned it off).
const FEED_FOR = { iss: ["iss"], quake: ["quakes"], sighting: ["sightings", "cartoon"] };
async function ensureFeeds(event) {
  for (const f of FEED_FOR[event] || []) if (fe.feeds?.[f] === false) await control("feed", { feed: f, on: true });
}
function introChapter() {
  const c = currentChapter(); if (!c) return;
  setMood(c.mood); ensureFeeds(c.event); playScene(c.day, c.title, c.intro, () => { prog.seen = true; saveProg(); });
}
function storyEvent(type, detail) {
  const c = currentChapter(); if (!c || !prog.seen || !$("scene").hidden) return;
  if (c.event !== type || (c.match && c.match !== detail)) return;
  prog.count++;
  if (prog.count < c.need) { saveProg(); renderStory(); return; }
  prog.idx++; prog.count = 0; prog.seen = false; saveProg();
  api("/api/gesture", { type: "story", data: { chapter: c.id } });
  setTimeout(() => gaiaSpeak("chapter"), 5000);
  setTimeout(() => {
    const next = currentChapter();
    playScene(c.day, c.title + " · done", c.outro, () => {
      if (next) { renderStory(); introChapter(); }
      else { renderStory(); playScene("Epilogue", story.title, [story.ending], null); }
    });
  }, 1600);
  renderStory();
}
$("recap").onclick = () => { const c = currentChapter(); if (c) playScene(c.day, c.title, c.intro, null); else playScene("Epilogue", story.title, [story.ending], null); };
$("restart").onclick = () => { prog = { idx: 0, count: 0, seen: false }; saveProg(); renderStory(); introChapter(); };
// "Show me": switches on the feed the chapter needs, then flies the camera to what it asks you to tap.
async function showMe() {
  const c = currentChapter(); if (!c) return;
  await ensureFeeds(c.event);
  let view = null, line = `${c.goal}.`;
  if (c.event === "iss") {
    if (live?.iss?.lat !== undefined) { view = { lat: live.iss.lat, lng: live.iss.lon, altitude: 0.9 }; line = "The station is here. Tap the little satellite."; }
    else line = "I can't see the station's position right now. Give it a moment.";
  } else if (c.event === "quake") {
    const q = (live?.quakes?.items || []).slice().sort((a, b) => b.mag - a.mag)[0];
    if (q) { view = { lat: q.lat, lng: q.lon, altitude: 0.9 }; line = `Tap the quake marker here: M${q.mag}, ${q.place}.`; }
    else line = "No quakes in the feed right now. Try again soon.";
  } else if (c.event === "sighting") {
    const s = pick((live?.sightings?.items || []).slice(0, 5));
    if (s) { view = { lat: s.lat, lng: s.lon, altitude: 0.9 }; line = `Tap the ${s.name} here.`; }
  } else if (c.event === "layer") {
    const el = document.querySelector(`.layer[data-id="${c.match}"]`);
    if (el) { el.classList.add("nudge"); setTimeout(() => el.classList.remove("nudge"), 3600); }
    line = `Choose ${c.match} in the Atmosphere list.`;
  } else if (c.event === "compile") { $("bench").hidden = false; line = "Press Compile in the Workbench."; }
  else if (c.event === "probe") line = "Tap anywhere on the planet.";
  if (view) globe.pointOfView(view, 1500);
  say(line);
}
$("showMe").onclick = showMe;
(async () => {
  story = await api("/api/story"); renderStory();
  if (!prog.seen && currentChapter()) setTimeout(() => (prog.idx === 0 && prog.count === 0 ? playScene("Prologue", story.title, [story.premise], introChapter) : introChapter()), 900);
  else if (currentChapter()) setTimeout(() => ensureFeeds(currentChapter().event), 1200);
})();

// ---- Earth: the planet as a friend (lines come from /api/gaia, only when a rule's criterion is met) ----
const GMOUTH = { worried: "M44 15 Q50 10 56 15", sweaty: "M44 14 Q50 11 56 14", cozy: "M44 12 Q50 16 56 12", gentle: "M44 12 Q50 17 56 12", excited: "M42 10 Q50 22 58 10", tired: "M45 13 L55 13", happy: "M42 10 Q50 20 58 10", calm: "M44 12 Q50 16 56 12" };
let gTimer = null, gAsking = false;
async function gaiaSpeak(trigger, extra = {}) {
  if (gAsking) return; gAsking = true;
  try {
    const c = currentChapter();
    const out = await api("/api/gaia", { trigger, focus: fe.focus, chapter: c?.id, mood: c?.mood, ...extra });
    if (!out.line) return false;
    $("gline").textContent = out.line; $("gwhy").textContent = out.because ? "because: " + out.because : "";
    $("gbubble").hidden = false; $("gmouth").setAttribute("d", GMOUTH[out.mood] || GMOUTH.calm);
    $("mini").classList.add("talk"); setTimeout(() => $("mini").classList.remove("talk"), Math.min(4000, out.line.length * 45));
    clearTimeout(gTimer); gTimer = setTimeout(() => { $("gbubble").hidden = true; }, 9000 + out.line.length * 40);
    return true;
  } finally { gAsking = false; }
}
function gaiaSay(line, mood, because) {
  $("gline").textContent = line; $("gwhy").textContent = because ? "because: " + because : "";
  $("gbubble").hidden = false; $("gmouth").setAttribute("d", GMOUTH[mood] || GMOUTH.calm);
  clearTimeout(gTimer); gTimer = setTimeout(() => { $("gbubble").hidden = true; }, 7000);
}
$("mini").addEventListener("gaia-chat", async () => { if (!(await gaiaSpeak("idle"))) { $("gline").textContent = "I've got nothing new to say right now. Ask me again after something changes."; $("gwhy").textContent = "because: every rule is quiet or cooling down"; $("gbubble").hidden = false; clearTimeout(gTimer); gTimer = setTimeout(() => { $("gbubble").hidden = true; }, 6000); } });
setInterval(() => { if ($("scene").hidden) gaiaSpeak("idle"); }, 30000);
setTimeout(() => gaiaSpeak("idle"), 6000);

// ---- floating Earth HUD: roams the screen, avoids panels and edges, can be dragged --------------
const hud = $("gaia"), HUD_W = 132, HUD_H = 190;
const H = { x: Math.max(280, innerWidth * 0.36), y: innerWidth <= 700 ? 300 : 100, vx: -14, vy: -9, hold: 0, dragging: false, rects: [], rectsAt: 0 };
function obstacleRects() {
  const now = performance.now();
  if (now - H.rectsAt < 300) return H.rects;
  H.rectsAt = now;
  H.rects = [...document.querySelectorAll(".side .panel, .left .card, .agents .card, .dock, .guide .avatar, .guide .bubble, .brand, .bench:not([hidden]), .scene:not([hidden])")]
    .map((el) => el.getBoundingClientRect()).filter((r) => r.width > 0 && r.height > 0);
  return H.rects;
}
const MINI = 112; // the globe disc is what must not touch UI, not the label area
function overlap(x, y, r) { return x < r.right + 6 && x + HUD_W > r.left - 6 && y < r.bottom + 6 && y + HUD_H > r.top - 6; }
function placeHud() {
  H.x = Math.max(6, Math.min(innerWidth - HUD_W - 6, H.x));
  H.y = Math.max(6, Math.min(innerHeight - HUD_H - 6, H.y));
  hud.style.transform = `translate(${H.x.toFixed(1)}px,${H.y.toFixed(1)}px)`;
  hud.classList.toggle("flip", H.x < 548);
}
function roamStep(dt) {
  const rects = obstacleRects();
  // push out of anything we are already inside (after a drop or a resize)
  for (const r of rects) if (overlap(H.x, H.y, r)) {
    const cx = H.x + HUD_W / 2 - (r.left + r.right) / 2, cy = H.y + HUD_H / 2 - (r.top + r.bottom) / 2;
    if (Math.abs(cx) / (r.width + HUD_W) > Math.abs(cy) / (r.height + HUD_H)) { H.x += Math.sign(cx || 1) * 120 * dt; H.vx = Math.sign(cx || 1) * Math.abs(H.vx); }
    else { H.y += Math.sign(cy || 1) * 120 * dt; H.vy = Math.sign(cy || 1) * Math.abs(H.vy); }
  }
  let nx = H.x + H.vx * dt, ny = H.y + H.vy * dt;
  if (nx < 6 || nx > innerWidth - HUD_W - 6) { H.vx = -H.vx; nx = H.x; }
  if (ny < 6 || ny > innerHeight - HUD_H - 6) { H.vy = -H.vy; ny = H.y; }
  for (const r of rects) {
    if (overlap(nx, H.y, r) && !overlap(H.x, H.y, r)) { H.vx = -H.vx; nx = H.x; }
    if (overlap(nx, ny, r) && !overlap(nx, H.y, r)) { H.vy = -H.vy; ny = H.y; }
  }
  H.x = nx; H.y = ny;
  if (Math.random() < dt * 0.25) { const a = Math.atan2(H.vy, H.vx) + (Math.random() - 0.5) * 1.2, sp = 12 + Math.random() * 10; H.vx = Math.cos(a) * sp; H.vy = Math.sin(a) * sp; }
}
let drag = null;
$("mini").addEventListener("pointerdown", (e) => { drag = { dx: e.clientX - H.x, dy: e.clientY - H.y, sx: e.clientX, sy: e.clientY, moved: false }; H.dragging = true; $("mini").setPointerCapture(e.pointerId); });
$("mini").addEventListener("pointermove", (e) => {
  if (!drag) return;
  if (Math.hypot(e.clientX - drag.sx, e.clientY - drag.sy) > 5) drag.moved = true;
  if (drag.moved) { H.x = e.clientX - drag.dx; H.y = e.clientY - drag.dy; placeHud(); }
});
$("mini").addEventListener("pointerup", async () => {
  const moved = drag?.moved; drag = null; H.dragging = false; H.hold = performance.now() + 6000;
  if (!moved) $("mini").dispatchEvent(new Event("gaia-chat"));
});

// ---- the rider: a tiny Jack on Earth's disc, driven by Jack or by Earth ------------------------------
const R = { driver: "gaia", keys: new Set(), lastInput: performance.now(), target: null, sent: 0, visited: new Set(), said: 0, moving: false };
const setDriver = (d) => { R.driver = d; $("gdrvName").textContent = d === "mira" ? "Jack" : d === "gps" ? "You (GPS)" : "Earth"; $("guide").querySelector(".avatar").classList.toggle("steer", d === "mira"); R.target = null; };
const KEYMAP = { ArrowLeft: "left", ArrowRight: "right", ArrowUp: "up", ArrowDown: "down", a: "left", d: "right", w: "up", s: "down" };
window.addEventListener("keydown", (e) => {
  if (/INPUT|TEXTAREA|SELECT/.test(document.activeElement?.tagName)) return;
  const k = KEYMAP[e.key]; if (!k) return;
  e.preventDefault(); R.keys.add(k); R.lastInput = performance.now();
  if (R.driver !== "mira") { if (R.driver === "gps") GPS.follow = false; setDriver("mira"); say("My turn at the wheel. Steady... steady."); }
});
window.addEventListener("keyup", (e) => R.keys.delete(KEYMAP[e.key]));
window.addEventListener("blur", () => R.keys.clear());
document.querySelectorAll(".gk").forEach((b) => {
  const k = b.dataset.k;
  b.addEventListener("pointerdown", (e) => { e.stopPropagation(); R.keys.add(k); R.lastInput = performance.now(); b.classList.add("on"); if (R.driver !== "mira") setDriver("mira"); });
  for (const ev of ["pointerup", "pointerleave", "pointercancel"]) b.addEventListener(ev, () => { R.keys.delete(k); b.classList.remove("on"); });
});
$("gdrv").onclick = () => { setDriver(R.driver === "mira" ? "gaia" : "mira"); R.lastInput = performance.now(); };

function pickTarget() {
  const items = (live?.sightings?.items || []).filter((s) => !R.visited.has(`${s.lat}|${s.lon}`));
  if (!items.length) { R.visited.clear(); return null; }
  items.sort((p, q) => dist(rider.lat, rider.lon, p.lat, p.lon) - dist(rider.lat, rider.lon, q.lat, q.lon));
  return items[Math.floor(Math.random() * Math.min(5, items.length))];
}
function driveStep(dt) {
  let dx = 0, dy = 0;
  if (R.driver === "mira") {
    dx = (R.keys.has("right") ? 1 : 0) - (R.keys.has("left") ? 1 : 0); dy = (R.keys.has("up") ? 1 : 0) - (R.keys.has("down") ? 1 : 0);
    if (performance.now() - R.lastInput > 15000 && !R.keys.size) { setDriver("gaia"); gaiaSay("Mind if I drive for a bit?", "calm", "nobody has steered for 15 seconds"); }
  } else if (R.driver === "gps") {
    // position comes straight from the filtered GPS fix
  } else {
    if (!R.target || dist(rider.lat, rider.lon, R.target.lat, R.target.lon) < 250) {
      if (R.target) { R.visited.add(`${R.target.lat}|${R.target.lon}`); fe.focus = { lat: rider.lat, lon: rider.lon }; gaiaSpeak("probe"); }
      R.target = pickTarget();
    }
    if (R.target) {
      let dl = R.target.lon - rider.lon; if (dl > 180) dl -= 360; if (dl < -180) dl += 360;
      const dla = R.target.lat - rider.lat, m = Math.hypot(dl, dla) || 1; dx = dl / m; dy = dla / m;
    }
  }
  R.moving = dx !== 0 || dy !== 0 || (R.driver === "gps" && GPS.follow);
  if (R.moving && R.driver !== "gps") {
    const m = Math.hypot(dx, dy), sp = 28 * dt / m;
    rider.lat = Math.max(-75, Math.min(75, rider.lat + dy * sp));
    rider.lon = ((rider.lon + (dx * sp) / Math.max(0.35, Math.cos(rider.lat * Math.PI / 180)) + 540) % 360) - 180;
  }
  hud.classList.toggle("moving", R.moving);
  $("miniMap").style.backgroundPosition = `${(56 - ((rider.lon + 180) / 360) * 336).toFixed(1)}px ${(56 - ((90 - rider.lat) / 180) * 168).toFixed(1)}px`;
  $("gcoord").textContent = fmtLL(rider.lat, rider.lon);
  return R.moving;
}
let lastT = performance.now(), lastRedraw = 0;
function frame(t) {
  try {
    const dt = Math.min(0.05, (t - lastT) / 1000); lastT = t;
    const moving = driveStep(dt);
    if (!H.dragging && t > H.hold && R.driver === "gaia") roamStep(dt);
    placeHud();
    if (moving && t - lastRedraw > 90) {
      lastRedraw = t; globe.htmlElementsData(globe.htmlElementsData());
      // Gaia roams on its own; only a visitor steering the rider (or GPS) pulls the camera along, so Show me and clicks stick.
      if (!following && R.driver !== "gaia") globe.pointOfView({ lat: rider.lat, lng: rider.lon }, 120);
      if (t - R.sent > 2500) { R.sent = t; fe.focus = { lat: rider.lat, lon: rider.lon }; api("/api/control", { control: "focus", value: { lat: rider.lat, lon: rider.lon } }); }
    }
  } catch (err) { console.error("HUD frame error", err); }
  requestAnimationFrame(frame);
}
window.addEventListener("resize", placeHud);
requestAnimationFrame(frame);

// ---- globe -----------------------------------------------------------------
const spriteCache = new Map();
const rider = { kind: "rider", lat: 20, lon: 0 };
let fe = {}, live = null, layers = [], issTrail = [], following = false;
const globe = Globe()($("globe"))
  .globeImageUrl("/api/satellite.jpg")
  .bumpImageUrl("/static/vendor/earth-topology.png")
  .backgroundImageUrl("/static/vendor/night-sky.png")
  .atmosphereColor("#8fd3ff").atmosphereAltitude(0.28)
  .pointLat("lat").pointLng("lon").pointColor("color").pointAltitude("alt").pointRadius("rad")
  .pointLabel((d) => `<div class="tip">${esc(d.label)}</div>`)
  .ringLat("lat").ringLng("lon").ringColor(() => (t) => `rgba(255,184,77,${1 - t})`)
  .ringMaxRadius("maxR").ringPropagationSpeed(2).ringRepeatPeriod(1400)
  .pathPointLat((p) => p[0]).pathPointLng((p) => p[1]).pathColor(() => ["rgba(255,255,255,.1)", "#fff"]).pathStroke(1.4).pathPointAlt(0.07)
  .htmlLat("lat").htmlLng("lon").htmlAltitude(0.07)
  .htmlElement((d) => {
    const el = document.createElement("div");
    el.style.pointerEvents = "auto";
    if (d.kind === "rider") {
      el.innerHTML = `<div class="rider-pin">${document.querySelector(".rider-svg").outerHTML}</div>`;
    } else if (d.kind === "quake") {
      el.innerHTML = `<div class="qdot${d.mag >= 5 ? " big" : ""}" title="${esc(d.label)}"></div>`;
      el.onclick = () => inspectPoint(d);
    } else if (d.kind === "iss") {
      el.innerHTML = `<div class="sprite" title="International Space Station">🛰️</div>`;
      el.onclick = () => inspectIss();
    } else {
      el.innerHTML = `<div class="sprite" title="${esc(d.name)}">${EMOJI[d.species] || "🐾"}</div>`;
      el.onclick = () => inspectPoint(d);
    }
    return el;
  })
  .onGlobeClick(({ lat, lng }) => probe(lat, lng))
  .onPointClick((d) => inspectPoint(d));
// Warm sun from one side, cool sky fill: the golden-hour light of a family film.
globe.scene().traverse((o) => {
  if (o.isAmbientLight) { o.color.set("#c4dcff"); o.intensity = 1.15; }
  if (o.isDirectionalLight) { o.color.set("#ffe2b8"); o.intensity = 1.5; }
});
globe.controls().autoRotateSpeed = 0.5;
globe.controls().enableDamping = true;
window.addEventListener("resize", () => globe.width(innerWidth).height(innerHeight));
globe.width(innerWidth).height(innerHeight);
globe.pointOfView({ lat: 20, lng: 0, altitude: 2.6 }, 0);
globe.controls().addEventListener("end", () => { const p = globe.pointOfView(); api("/api/gesture", { type: "drag", data: { lat: p.lat, lng: p.lng } }); });

function viewAltitude(zoom, layer) { return (LAYER_STYLE[layer]?.[2] ?? 1.5) + 1.2 / zoom; }
let lastLayer = null, lastZoom = null;

// Objects are kept between refreshes, so three-globe keeps the same element or mesh for each one
// instead of rebuilding it (and restarting its animation) every few seconds.
let quakeObjs = new Map(), ringObjs = new Map();
const issObj = { kind: "iss", lat: 0, lon: 0 };
let trailVer = 0, shownTrail = -1;
function drawData() {
  if (!live) return;
  const pts = [], rings = [], html = [], qNext = new Map(), rNext = new Map();
  if (fe.feeds?.quakes && live.quakes?.items) {
    for (const q of live.quakes.items) {
      const key = `${q.time}|${q.lat}|${q.lon}`;
      const d = quakeObjs.get(key) || { ...q, kind: "quake", label: `M${q.mag} · ${q.place}` };
      qNext.set(key, d); html.push(d);
      if (q.mag >= 4.5) { const r = ringObjs.get(key) || { lat: q.lat, lon: q.lon, maxR: q.mag * 1.6 }; rNext.set(key, r); rings.push(r); }
    }
  }
  if (fe.feeds?.sightings && live.sightings?.items) {
    for (const s of live.sightings.items) {
      const key = `${s.species}|${s.lat}|${s.lon}|${s.date}`;
      const d = spriteCache.get(key) || { ...s, kind: "sighting", alt: 0.02, rad: 0.28, label: `${s.name} · ${s.date} · ${s.country}` };
      spriteCache.set(key, d);
      if (fe.feeds?.cartoon) html.push(d); else pts.push(d);
    }
  }
  quakeObjs = qNext; ringObjs = rNext;
  globe.pointsData(pts).ringsData(rings);
  const iss = live.iss;
  if (fe.feeds?.iss && iss?.lat !== undefined) { issObj.lat = iss.lat; issObj.lon = iss.lon; html.push(issObj); }
  const trailKey = fe.feeds?.iss ? trailVer : -1;
  if (trailKey !== shownTrail) { shownTrail = trailKey; globe.pathsData(fe.feeds?.iss && issTrail.length > 1 ? [issTrail] : []); }
  html.push(rider);
  globe.htmlElementsData(html);
  if (cloudMesh) cloudMesh.visible = !!fe.feeds?.cartoon;
}

// (Painted cloud shell removed: the globe now wears real NASA imagery, so clouds are the real ones.)
let cloudMesh = null;

// ---- inspector -------------------------------------------------------------
const kv = (rows) => `<dl class="kv">${rows.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${v}</dd>`).join("")}</dl>`;
const fmtLL = (lat, lon) => `${Math.abs(lat).toFixed(2)}°${lat >= 0 ? "N" : "S"}, ${Math.abs(lon).toFixed(2)}°${lon >= 0 ? "E" : "W"}`;

async function probe(lat, lon) {
  storyEvent("probe");
  await api("/api/control", { control: "focus", value: { lat, lon } });
  globe.pointOfView({ lat, lng: lon, altitude: 1.4 }, 900);
  $("inspect").innerHTML = `<p class="insp-title">Probing ${fmtLL(lat, lon)}…</p>`;
  const [atm, near] = [await api(`/api/atmosphere?lat=${lat}&lon=${lon}`), nearby(lat, lon)];
  let html = `<p class="insp-title">${fmtLL(lat, lon)}</p>`;
  if (atm.temp_2m !== undefined && atm.temp_2m !== null) {
    html += `<small class="hint">${esc(atm.source || "Weather model")}, ${esc(atm.time)} UTC · ground ${atm.ground_m} m</small>`;
    html += kv([["Air at 2 m", `${atm.temp_2m}°C`]]);
    if (!atm.profile?.length) html += '<small class="hint">No upper-air levels from this source right now.</small>';
    if (atm.profile?.length) {
      const min = Math.min(...atm.profile.map((p) => p.temp_c)), max = Math.max(...atm.profile.map((p) => p.temp_c));
      html += '<div class="profile">' + atm.profile.slice().reverse().map((p) => {
        const w = 20 + 80 * ((p.temp_c - min) / (max - min || 1));
        return `<div class="prow"><span>${p.height_km} km</span><span class="pbar" style="width:${w}%"></span><span>${p.temp_c}°C</span></div>`;
      }).join("") + '</div><small class="hint">Heights are above sea level.</small>';
    }
  } else html += `<p class="hint">The weather feed isn't answering right now.</p>`;
  html += kv([["Quakes within 1000 km", near.q], ["Wildlife sightings within 1000 km", near.s]]);
  $("inspect").innerHTML = html;
  setTimeout(() => gaiaSpeak("probe"), 1800);
  say(atm.temp_2m != null ? `At ${fmtLL(lat, lon)} the model says ${atm.temp_2m}°C at 2 m. ${near.q} quakes and ${near.s} sighting records are within 1000 km.` : "I couldn't reach the weather service for that spot. Try again in a moment.");
  pullState();
}
function dist(a, b, c, d) { const r = Math.PI / 180, x = Math.sin((c - a) * r / 2) ** 2 + Math.cos(a * r) * Math.cos(c * r) * Math.sin((d - b) * r / 2) ** 2; return 12742 * Math.asin(Math.sqrt(x)); }
function nearby(lat, lon) {
  const q = (live?.quakes?.items || []).filter((x) => dist(lat, lon, x.lat, x.lon) < 1000).length;
  const s = (live?.sightings?.items || []).filter((x) => dist(lat, lon, x.lat, x.lon) < 1000).length;
  return { q, s };
}
function inspectPoint(d) {
  storyEvent(d.kind);
  globe.pointOfView({ lat: d.lat, lng: d.lon, altitude: 0.6 }, 900);
  if (d.kind === "quake") {
    $("inspect").innerHTML = `<p class="insp-title">Earthquake M${d.mag}</p>` + kv([["Where", esc(d.place)], ["Depth", `${d.depth_km} km`], ["When", new Date(d.time).toLocaleString()], ["At", fmtLL(d.lat, d.lon)]]);
    say(`A magnitude ${d.mag} quake, ${d.place}, ${d.depth_km} km deep. It happened ${Math.round((Date.now() - d.time) / 3600000)} hours ago.`);
  } else {
    $("inspect").innerHTML = `<p class="insp-title">${esc(d.name)}</p>` + kv([["Logged", esc(d.date)], ["Country", esc(d.country || "ocean / unknown")], ["At", fmtLL(d.lat, d.lon)], ["Source", "GBIF record"]]);
    say(`Someone logged a ${d.name} here on ${d.date}. It's a real GBIF record of a sighting, not where the animal is now.`);
  }
  api("/api/gesture", { type: "inspect", data: { kind: d.kind } }).then(pullState);
}
function inspectIss() {
  storyEvent("iss"); setTimeout(() => gaiaSpeak("iss"), 2500);
  const i = live?.iss; if (!i?.lat) return;
  $("inspect").innerHTML = `<p class="insp-title">International Space Station</p>` + kv([["Position", fmtLL(i.lat, i.lon)], ["Altitude", `${i.alt_km} km (thermosphere)`], ["Speed", `${i.velocity_kmh.toLocaleString()} km/h`], ["Lighting", esc(i.visibility)]]);
  say(`The station is ${i.alt_km} km up, moving ${i.velocity_kmh.toLocaleString()} km/h. It circles the planet about every 92 minutes.`);
  api("/api/gesture", { type: "inspect", data: { kind: "iss" } }).then(pullState);
}

// ---- state sync ------------------------------------------------------------
function renderState(s) {
  const b = s.backend || {}, f = s.frontend || {}, u = s.ui || {};
  fe = f;
  $("compilationCount").textContent = b.compilations ?? 0;
  $("updateCount").textContent = b.updates ?? 0;
  $("versionDisplay").textContent = b.version ?? "2";
  $("zoomEvents").textContent = f.zoom_events ?? 0;
  $("zoomLevel").textContent = (f.zoom ?? 1).toFixed(2);
  $("gestureCount").textContent = u.gesture_history ?? 0;
  $("alertCount").textContent = u.pending_alerts ?? 0;
  $("rotBtn").textContent = f.rotating ? "Pause spin" : "Resume spin";
  globe.controls().autoRotate = !!f.rotating && !following;
  document.querySelectorAll(".chip").forEach((c) => c.classList.toggle("off", !f.feeds?.[c.dataset.feed]));
  document.querySelectorAll(".layer").forEach((el) => el.classList.toggle("selected", el.dataset.id === f.layer));
  $("layers").classList.toggle("off", f.layers_visible === false);
  if (f.layer !== lastLayer || f.zoom !== lastZoom) {
    if (lastLayer !== null) globe.pointOfView({ ...globe.pointOfView(), altitude: viewAltitude(f.zoom, f.layer) }, 1400);
    lastLayer = f.layer; lastZoom = f.zoom;
  }
  $("recentModules").innerHTML = (s.activity || []).map((a) => `<div>${esc(a.time)} · <b>${esc(a.source)}</b> · ${esc(a.message)}</div>`).join("") || "<div>No activity yet</div>";
  showAwareness(s.awareness);
  drawData();
}
async function pullState() { renderState(await api("/api/state")); }

function buildLayers() {
  $("layers").innerHTML = layers.slice().reverse().map((l) => {
    const [c1, c2] = LAYER_STYLE[l.id];
    return `<div class="layer" data-id="${l.id}" style="--c1:${c1};--c2:${c2}"><span>${esc(l.name)}</span><small>${esc(l.km)} km${l.source === "modelled" ? " · model" : " · reference"}</small></div>`;
  }).join("");
  document.querySelectorAll(".layer").forEach((el) => el.addEventListener("click", async () => {
    storyEvent("layer", el.dataset.id);
    await control("layer", el.dataset.id);
    const r = await api("/api/interpret", { layer: el.dataset.id });
    if (r.interpretation) { say(r.interpretation.summary); $("inspect").innerHTML = `<p class="insp-title">${esc(r.interpretation.layer.name)}</p><p class="hint">${esc(r.interpretation.summary)}</p>`; }
    pullState();
  }));
  $("legend").innerHTML = `<span><i class="dot quake"></i>M2.5+ last 24h</span>` + (live?.sightings?.items ? [["Monarch", "#ffb84d"], ["Gray whale", "#5fe4ff"], ["Elephant", "#ff8fd3"]].map(([n, c]) => `<span><i class="dot" style="background:${c}"></i>${n}</span>`).join("") : "");
}

async function pullLive() {
  live = await api("/api/live");
  if (!layers.length && live.layers) { layers = live.layers; buildLayers(); }
  const i = live.iss;
  if (i?.lat !== undefined) {
    issTrail.push([i.lat, i.lon]); issTrail = issTrail.slice(-120); trailVer++;
    if (following) globe.pointOfView({ lat: i.lat, lng: i.lon, altitude: 0.9 }, 3500);
  }
  $("n-iss").textContent = i?.lat !== undefined ? `${i.alt_km} km` : "offline";
  $("n-quakes").textContent = live.quakes?.count ?? "offline";
  $("n-sightings").textContent = live.sightings?.count ?? "offline";
  drawData();
}

// ---- controls --------------------------------------------------------------
$("zoomIn").onclick = () => control("zoom", (fe.zoom || 1) + 0.25);
$("zoomOut").onclick = () => control("zoom", (fe.zoom || 1) - 0.25);
$("rotBtn").onclick = () => control("rotation", !fe.rotating);
$("followIss").onclick = () => { following = !following; $("followIss").textContent = following ? "Stop following" : "Follow ISS"; if (following) { say("Following the space station. Hold on."); control("rotation", false); } else control("rotation", true); };
$("resetAll").onclick = async () => { following = false; $("followIss").textContent = "Follow ISS"; await api("/api/reset", {}); lastLayer = null; globe.pointOfView({ lat: 20, lng: 0, altitude: 2.6 }, 1200); $("inspect").innerHTML = '<p class="hint">Click anywhere on the planet, a quake, an animal sighting or the space station.</p>'; say("All reset. Where to next?"); pullState(); };
document.querySelectorAll(".chip").forEach((c) => c.onclick = () => control("feed", { feed: c.dataset.feed, on: !fe.feeds?.[c.dataset.feed] }));
$("benchBtn").onclick = () => { $("bench").hidden = false; };
$("benchClose").onclick = () => { $("bench").hidden = true; };
const code = () => $("codeInput").value || SAMPLE;
$("analyzeBtn").onclick = async () => { const { analysis: a } = await api("/api/analyze", { code: code() }); $("compilerStatus").textContent = `Intent: ${a.intent} · entry points: ${a.entry_points.join(", ") || "none"} · observes ${a.layer}`; say(`That module looks like a ${a.intent}. It belongs in the ${a.layer}.`); pullState(); };
$("compileBtn").onclick = async () => { storyEvent("compile"); const r = await api("/api/compile", { code: code() }); $("compilerStatus").textContent = `Registered module ${r.module_id} (${r.result.intent})`; say(`Module ${r.module_id} registered. It will show up in the ${r.result.layer} readout.`); pullState(); };
$("interpretBtn").onclick = async () => { const r = await api("/api/interpret", {}); $("compilerStatus").textContent = r.interpretation.summary; say(r.interpretation.summary); pullState(); };
$("codeInput").value = SAMPLE;

setInterval(() => { $("utc").textContent = new Date().toISOString().slice(11, 19); }, 1000);
(async () => { await pullLive(); await pullState(); setInterval(pullLive, 5000); setInterval(pullState, 3000); })();


// ---- messenger: talk to the Earth ------------------------------------------------------------
let chatLog = JSON.parse(localStorage.getItem("ea_chat") || "[]"), lastLevel = null;
const saveChat = () => localStorage.setItem("ea_chat", JSON.stringify(chatLog.slice(-60)));
function addMsg(kind, text, extra) {
  const m = { kind, text, extra }; chatLog.push(m); saveChat(); drawMsg(m);
}
function drawMsg(m) {
  const d = document.createElement("div"); d.className = "msg " + m.kind; d.textContent = m.text;
  if (m.extra) { const s = document.createElement("small"); s.textContent = m.extra; d.appendChild(s); }
  $("chatLog").appendChild(d); $("chatLog").scrollTop = 1e9;
}
function showAwareness(aw) {
  if (!aw) return;
  $("awName").textContent = `${aw.name} · ${aw.score}`;
  const top = aw.next_at ?? aw.score; $("awBar").style.width = Math.min(100, (aw.score / (aw.next_at || aw.score || 1)) * 100) + "%";
  if (lastLevel !== null && aw.level > lastLevel) addMsg("sys", `Earth is becoming more aware: ${aw.name}`);
  lastLevel = aw.level;
}
chatLog.forEach(drawMsg);
if (!chatLog.length) addMsg("earth", "Hello. I'm Earth. Ask me about my air, my quakes, my animals or the station. Say 'help' for ideas.");
$("chatBtn").onclick = () => { $("chat").hidden = !$("chat").hidden; if (!$("chat").hidden) $("chatInput").focus(); };
$("chatClose").onclick = () => { $("chat").hidden = true; };
$("chatForm").onsubmit = async (e) => {
  e.preventDefault();
  const text = $("chatInput").value.trim(); if (!text) return;
  $("chatInput").value = ""; addMsg("me", text);
  const typing = document.createElement("div"); typing.className = "msg earth"; typing.textContent = "..."; $("chatLog").appendChild(typing);
  try {
    const out = await api("/api/chat", { message: text, rider: { lat: rider.lat, lon: rider.lon } });
    typing.remove();
    addMsg("earth", out.reply, out.sources?.length ? "from: " + out.sources.join(", ") : "");
    showAwareness(out.awareness);
    $("mini").classList.add("talk"); setTimeout(() => $("mini").classList.remove("talk"), 2500);
    $("gmouth").setAttribute("d", GMOUTH[out.mood] || GMOUTH.calm);
    pullState();
  } catch (err) { typing.remove(); addMsg("sys", "The Earth did not answer. Try again."); }
};
// Everything Earth says on her own also lands in the messenger.
const _gaiaSpeak = gaiaSpeak;
gaiaSpeak = async function (trigger, extra) {
  const ok = await _gaiaSpeak(trigger, extra);
  if (ok) addMsg("earth", $("gline").textContent, $("gwhy").textContent);
  return ok;
};

// ---- GPS lock: filtered fixes, never jumps, holds the last good position -----------------------
const GPS = { watch: null, fix: null, last: 0, status: "off", follow: false, wake: null };
const gpsChips = () => [$("arGps")];
function setGpsStatus(text, cls) { $("gpsBtn").textContent = GPS.watch !== null ? "GPS: " + text.split(" ")[0] : "Lock GPS"; for (const c of gpsChips()) { c.textContent = "GPS: " + text; c.className = "gpschip " + cls; } }
function onFix(pos) {
  const { latitude: lat, longitude: lon, accuracy } = pos.coords, now = Date.now();
  if (accuracy > 150) { setGpsStatus(`weak (${Math.round(accuracy)} m), holding last fix`, "warn"); return; }
  if (GPS.fix) {                                     // reject teleports (> 80 m/s) and low-quality swings
    const dt = Math.max(1, (now - GPS.last) / 1000), d = dist(GPS.fix.lat, GPS.fix.lon, lat, lon) * 1000;
    if (d / dt > 80 && accuracy > GPS.fix.acc * 0.5) { setGpsStatus("rejected a jump, holding", "warn"); return; }
    const k = Math.max(0.15, Math.min(0.8, GPS.fix.acc / (GPS.fix.acc + accuracy)));   // trust the more accurate reading
    GPS.fix = { lat: GPS.fix.lat + (lat - GPS.fix.lat) * k, lon: GPS.fix.lon + (lon - GPS.fix.lon) * k, acc: Math.min(accuracy, GPS.fix.acc * 0.9 + accuracy * 0.1) };
  } else GPS.fix = { lat, lon, acc: accuracy };
  GPS.last = now;
  setGpsStatus(`${accuracy <= 20 ? "locked" : "fair"} ±${Math.round(accuracy)} m`, accuracy <= 20 ? "ok" : "warn");
  if (GPS.follow) { rider.lat = GPS.fix.lat; rider.lon = GPS.fix.lon; setDriver("gps"); }
}
async function startGps() {
  if (!("geolocation" in navigator)) { setGpsStatus("not supported here", "bad"); return false; }
  GPS.follow = true;
  GPS.watch = navigator.geolocation.watchPosition(onFix, (e) => setGpsStatus(e.code === 1 ? "permission denied" : "no signal, holding last fix", "bad"), { enableHighAccuracy: true, maximumAge: 1000, timeout: 20000 });
  try { GPS.wake = await navigator.wakeLock?.request("screen"); } catch (e) { /* optional */ }
  setGpsStatus("searching", "warn"); return true;
}
function stopGps() { if (GPS.watch !== null) navigator.geolocation.clearWatch(GPS.watch); GPS.watch = null; GPS.follow = false; GPS.wake?.release?.(); setGpsStatus("off", ""); $("gpsBtn").textContent = "Lock GPS"; if (R.driver === "gps") setDriver("gaia"); }
setInterval(() => { if (GPS.watch !== null && GPS.last && Date.now() - GPS.last > 10000) setGpsStatus("signal lost, holding last fix", "bad"); }, 3000);
$("gpsBtn").onclick = () => (GPS.watch === null ? startGps() : stopGps());

// ---- AR room: camera behind Jack, anchored by device orientation ------------------------------
const AR = { on: false, stream: null, yaw: 0, pitch: 0, anchor: null, scale: 1, hasOrient: false };
function circDiff(a, b) { return ((a - b + 540) % 360) - 180; }
function onOrient(e) {
  const heading = e.webkitCompassHeading ?? (e.alpha === null ? null : (360 - e.alpha) % 360);
  if (heading === null || e.beta === null) return;
  AR.hasOrient = true;
  AR.yaw = (AR.yaw + circDiff(heading, AR.yaw) * 0.25 + 360) % 360;            // low-pass: steady, no jitter
  AR.pitch += ((e.beta - 90) - AR.pitch) * 0.25;                                // 0 = phone upright, negative = looking down
  const chip = $("arOrient"); chip.textContent = "Orientation: live"; chip.className = "gpschip ok";
}
function arLayout() {
  if (!AR.on) return requestAnimationFrame(arLayout);
  const m = $("arMira"), W = innerWidth, Hh = innerHeight, ppd = Hh / 55;      // ~55 degrees of vertical field of view
  if (AR.anchor) {
    const x = W / 2 + circDiff(AR.anchor.yaw, AR.yaw) * ppd, y = Hh / 2 + (AR.pitch - AR.anchor.pitch) * ppd;
    m.style.transform = `translate(${x - 90 * AR.scale}px,${y - 300 * AR.scale}px) scale(${AR.scale})`;
    m.style.transformOrigin = "0 0"; m.style.opacity = Math.abs(x - W / 2) > W ? 0 : 1;
  } else { m.style.opacity = 0; }
  requestAnimationFrame(arLayout);
}
async function startAr() {
  $("ar").hidden = false; AR.on = true;
  $("arMira").innerHTML = document.querySelector(".avatar").outerHTML;
  try {
    AR.stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: "environment" } }, audio: false });
    $("arVideo").srcObject = AR.stream;
  } catch (e) { $("arHint").textContent = "Camera unavailable (" + (e.name || "error") + "). Jack will show on a dark background; allow the camera in your browser to see your room."; }
  try { if (typeof DeviceOrientationEvent !== "undefined" && DeviceOrientationEvent.requestPermission) await DeviceOrientationEvent.requestPermission(); } catch (e) { /* denied */ }
  window.addEventListener("deviceorientationabsolute", onOrient, true); window.addEventListener("deviceorientation", onOrient, true);
  setTimeout(() => { if (!AR.hasOrient) { const c = $("arOrient"); c.textContent = "Orientation: unavailable (Jack won't track turns)"; c.className = "gpschip bad"; } }, 2500);
  if (GPS.watch === null) startGps();
  arLayout();
}
function stopAr() {
  AR.on = false; $("ar").hidden = true; AR.stream?.getTracks().forEach((t) => t.stop()); AR.stream = null;
  window.removeEventListener("deviceorientationabsolute", onOrient, true); window.removeEventListener("deviceorientation", onOrient, true);
}
$("arBtn").onclick = startAr; $("arClose").onclick = stopAr;
$("ar").addEventListener("pointerdown", (e) => { if (e.target.closest(".ar-bar")) return; AR.anchor = { yaw: AR.yaw - circDiff(AR.yaw, AR.yaw) + circDiff(AR.yaw + (e.clientX - innerWidth / 2) / (innerHeight / 55), 0) * 0, pitch: AR.pitch + (e.clientY - innerHeight / 2) / (innerHeight / 55) }; AR.anchor.yaw = (AR.yaw + (e.clientX - innerWidth / 2) / (innerHeight / 55) + 360) % 360; $("arHint").textContent = "Jack is standing there. Walk around and turn: he stays put."; });
$("arBigger").onclick = () => (AR.scale = Math.min(3, AR.scale * 1.2)); $("arSmaller").onclick = () => (AR.scale = Math.max(0.3, AR.scale / 1.2));
$("arRecenter").onclick = () => { AR.anchor = null; $("arHint").textContent = "Point at your floor and tap to stand Jack there."; };


// ---- Autopilot: Jack acts on his own, using the same features you do ------------------------------
const AUTO = { on: localStorage.getItem("ea_auto") === "1", busy: false, lastUser: 0, n: 0 };
const pick = (arr) => arr[Math.floor(Math.random() * arr.length)];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
for (const ev of ["pointerdown", "keydown", "wheel"]) window.addEventListener(ev, (e) => { if (AUTO.on && !e.target.closest?.("#autoBtn")) AUTO.lastUser = Date.now(); }, true);
function paintAuto() { $("autoBtn").textContent = AUTO.on ? "Autopilot: ON" : "Autopilot"; $("autoBtn").classList.toggle("live", AUTO.on); }
$("autoBtn").onclick = () => {
  AUTO.on = !AUTO.on; AUTO.lastUser = 0; localStorage.setItem("ea_auto", AUTO.on ? "1" : "0"); paintAuto();
  say(AUTO.on ? "Autopilot on. I'll explore and keep the story moving. Touch anything and I'll pause for a bit." : "Autopilot off. It's all yours.");
};
paintAuto();
const QUESTIONS = ["any big quakes?", "where is the station?", "how many whales?", "weather in Nairobi", "how aware are you?", "tell me about the thermosphere", "weather in Reykjavik", "how are you?"];
const spots = () => (live?.sightings?.items || []);
async function askGaia(q) { $("chat").hidden = false; $("chatInput").value = q; $("chatForm").requestSubmit(); await sleep(3500); $("chat").hidden = true; }
async function autoDoChapter(c) {
  const quakes = live?.quakes?.items || [];
  if (c.event === "probe") { const s = pick(spots()) || { lat: 10, lon: 20 }; say("Let me listen over there."); await probe(s.lat + (Math.random() - .5) * 8, s.lon + (Math.random() - .5) * 8); }
  else if (c.event === "iss") { say("There's the station."); inspectIss(); }
  else if (c.event === "layer") { say("Going up."); document.querySelector(`.layer[data-id="${c.match}"]`)?.click(); }
  else if (c.event === "sighting") { const s = pick(spots()); if (s) { say("Let me look at that one."); inspectPoint({ ...s, kind: "sighting" }); } }
  else if (c.event === "quake") { const q = pick(quakes); if (q) { say("That one, I think."); inspectPoint({ ...q, kind: "quake" }); } }
  else if (c.event === "compile") { $("bench").hidden = false; say("Registering Orin's module."); await sleep(1500); $("compileBtn").click(); await sleep(2500); $("bench").hidden = true; }
}
async function autoFree() {
  const quakes = live?.quakes?.items || [];
  const act = pick(["probe", "probe", "quake", "animal", "iss", "layer", "chat", "drive"]);
  if (act === "probe") { const s = pick(spots()); if (s) { say("Somewhere new."); await probe(s.lat, s.lon); } }
  else if (act === "quake" && quakes.length) { const q = pick(quakes); say("Checking a quake."); inspectPoint({ ...q, kind: "quake" }); }
  else if (act === "animal") { const s = pick(spots()); if (s) { say("Who's this?"); inspectPoint({ ...s, kind: "sighting" }); } }
  else if (act === "iss") { inspectIss(); }
  else if (act === "layer") { pick([...document.querySelectorAll(".layer")])?.click(); }
  else if (act === "chat") { await askGaia(pick(QUESTIONS)); }
  else if (act === "drive") { setDriver("gaia"); say("I'll let Earth take the little one for a drive."); }
}
async function autoStep() {
  if (!AUTO.on || AUTO.busy || !story || !live) return;
  if (Date.now() - AUTO.lastUser < 10000) return;
  AUTO.busy = true;
  try {
    if (!$("scene").hidden) { await sleep(3500); $("sceneNext").click(); return; }   // read the line, then continue
    if (!$("bench").hidden) $("bench").hidden = true;
    const c = currentChapter();
    if (c && prog.seen) await autoDoChapter(c); else if (!c) await autoFree();
    AUTO.n++;
  } catch (err) { console.error("autopilot", err); } finally { AUTO.busy = false; }
}
setInterval(autoStep, 5500);


async function loadSources() {
  try {
    const r = await api("/api/sources");
    $("sources").innerHTML = r.sources.map((s) => {
      const st = s.status.ok === true ? '<span class="ok">live</span>' : s.status.ok === false ? '<span class="bad">unavailable</span>' : s.status.age_s === undefined && s.name === "Upper atmosphere" ? '<span class="ref">reference</span>' : "waiting";
      return `<p class="src"><b>${esc(s.name)}</b> · ${st}<br><em>${esc(s.from)}</em><br>${esc(s.what)}</p>`;
    }).join("");
  } catch (e) { $("sources").textContent = "Could not load source status."; }
}
setTimeout(loadSources, 4000); setInterval(loadSources, 60000);
