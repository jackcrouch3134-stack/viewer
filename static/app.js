const $ = (id) => document.getElementById(id);
const SAMPLE = `# Earth-Aware simulated module
def receive_stream(packet):
    return packet

def analyze_signal(samples):
    return sum(samples) / max(len(samples), 1)
`;
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

async function api(path, body) {
  const opts = body === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  };
  const r = await fetch(path, opts);
  return r.json();
}

let fe = {};
let layersBuilt = false;

function renderState(s) {
  const b = s.backend || {}, f = s.frontend || {}, u = s.ui || {};
  fe = f;
  $("compilationCount").textContent = b.compilations ?? 0;
  $("moduleCount").textContent = b.modules_count ?? 0;
  $("versionDisplay").textContent = b.version ?? "1.0.0";
  $("zoomEvents").textContent = f.zoom_events ?? 0;
  $("zoomLevel").textContent = `${(f.zoom ?? 1).toFixed(2)}x`;
  $("signalQuality").textContent = `${(f.signal_quality ?? 92).toFixed(1)}%`;
  $("signal2").textContent = (f.signal_quality ?? 92).toFixed(1);
  $("gestureCount").textContent = u.gesture_history ?? 0;
  $("alertCount").textContent = u.pending_alerts ?? 0;
  $("safeMode").textContent = f.safe_mode && u.safe_mode ? "ON" : "OFF";
  $("backendStatus").textContent = b.status || "ONLINE";
  $("frontendStatus").textContent = f.status || "ONLINE";
  $("uiStatus").textContent = u.status || "ONLINE";
  $("c1").textContent = b.compilations ?? 0;
  $("c2").textContent = f.zoom_events ?? 0;
  $("c3").textContent = u.gesture_history ?? 0;

  const t = Math.floor(f.elapsed || 0);
  $("clock").textContent = [t / 3600, (t / 60) % 60, t % 60].map((n) => String(Math.floor(n)).padStart(2, "0")).join(":");
  $("orbit").textContent = t;
  $("simBtn").textContent = f.running ? "Stop Simulation" : "Start Simulation";

  $("globe").style.transform = `scale(${f.zoom ?? 1})`;
  $("globe").classList.toggle("paused", !f.rotating);
  $("rotBtn").textContent = f.rotating ? "Stop Rotation" : "Start Rotation";
  $("layersBtn").textContent = `Layer Visibility: ${f.layers_visible ? "ON" : "OFF"}`;
  $("layers").classList.toggle("hidden-layers", !f.layers_visible);
  document.querySelectorAll(".layer").forEach((el) => el.classList.toggle("selected", el.dataset.id === f.layer));

  const acts = s.activity || [];
  $("recentModules").innerHTML = acts.length
    ? acts.map((a) => `<div class="activity-item"><span class="dot"></span>${esc(a.time)} · <b>${esc(a.source)}</b> · ${esc(a.message)}</div>`).join("")
    : '<div class="activity-item">System initialized</div>';
}

function renderEarth(e) {
  if (!layersBuilt) {
    $("layers").innerHTML = e.layers.slice().reverse().map((l, i) =>
      `<div class="layer" data-id="${l.id}" style="--depth:${i}"><span>${esc(l.name)} · ${esc(l.km)} km · ${esc(l.temp)}</span></div>`).join("");
    document.querySelectorAll(".layer").forEach((el) =>
      el.addEventListener("click", () => act(() => api("/api/control", { control: "layer", value: el.dataset.id }))));
    layersBuilt = true;
  }
  $("species").innerHTML = e.species.map((s) =>
    `<div class="species"><strong>${esc(s.name)}</strong><span>${s.tracked.toLocaleString()} tracked · ${Math.abs(s.lat).toFixed(2)}°${s.lat >= 0 ? "N" : "S"}, ${Math.abs(s.lon).toFixed(2)}°${s.lon >= 0 ? "E" : "W"}</span></div>`).join("");
}

async function refresh() {
  try {
    const [s, e] = await Promise.all([api("/api/state"), api("/api/earth")]);
    renderState(s);
    renderEarth(e);
  } catch (err) {
    $("systemStatus").textContent = "OFFLINE";
  }
}

async function act(fn) { await fn(); await refresh(); }
const control = (control, value) => act(() => api("/api/control", { control, value }));
const code = () => $("codeInput").value || SAMPLE;

$("simBtn").onclick = () => act(() => api("/api/simulation", { action: fe.running ? "stop" : "start" }));
$("zoomIn").onclick = () => control("zoom", (fe.zoom || 1) + 0.25);
$("zoomOut").onclick = () => control("zoom", (fe.zoom || 1) - 0.25);
$("rotBtn").onclick = () => control("rotation", !fe.rotating);
$("resetGlobe").onclick = () => act(async () => { await api("/api/control", { control: "zoom", value: 1 }); await api("/api/control", { control: "rotation", value: true }); });
$("resetAll").onclick = () => act(async () => { await api("/api/simulation", { action: "reset" }); $("codeInput").value = SAMPLE; $("compilerStatus").textContent = "Ready"; $("atmosphereStatus").textContent = "Select a layer, then Interpret."; });
$("layersBtn").onclick = () => control("layers_visible", !fe.layers_visible);

$("analyzeBtn").onclick = () => act(async () => {
  const { analysis: a } = await api("/api/analyze", { code: code() });
  $("compilerStatus").textContent = `Analyzed: ${a.intent}, ${a.entry_points.length} entry point(s) [${a.entry_points.join(", ") || "none"}], observes ${a.layer}`;
});
$("compileBtn").onclick = () => act(async () => {
  const r = await api("/api/compile", { code: code() });
  $("compilerStatus").textContent = `Registered simulated module ${r.module_id} (${r.result.intent}, v${r.version})`;
});
$("interpretBtn").onclick = () => act(async () => {
  const r = await api("/api/interpret", {});
  $("atmosphereStatus").textContent = r.interpretation.summary;
  $("compilerStatus").textContent = r.interpretation.summary;
});
$("clearBtn").onclick = () => { $("codeInput").value = SAMPLE; $("compilerStatus").textContent = "Ready"; };

// Dragging the globe is a gesture the UI Agent counts and the Frontend AI turns into zoom.
let drag = null;
$("globeWrap").addEventListener("pointerdown", (e) => { drag = e.clientY; });
window.addEventListener("pointerup", async (e) => {
  if (drag === null) return;
  const dy = drag - e.clientY; drag = null;
  if (Math.abs(dy) > 8) {
    await api("/api/gesture", { type: "drag", data: { dy } });
    await control("zoom", (fe.zoom || 1) + dy / 200);
  }
});

$("codeInput").value = SAMPLE;
refresh();
setInterval(refresh, 1000);
