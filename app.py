
from datetime import datetime
import threading
import os
import time
import earth
from pathlib import Path

from flask import Flask, Response, abort, jsonify, request, send_from_directory

from agent_coordinator import AgentCoordinator
from backend_ai import backend_ai
from frontend_ai import frontend_ai
from ui_agent import ui_agent
import story
import gaia

STATIC_DIR = Path(__file__).resolve().parent / "static"
app = Flask(__name__, static_folder=str(STATIC_DIR))

lock = threading.Lock()
coordinator = AgentCoordinator(backend_ai, frontend_ai, ui_agent)


def build_agent_snapshot():
    unified = coordinator.get_unified_state()
    backend = unified.get("backend", {})
    frontend = unified.get("frontend", {})
    ui = unified.get("ui", {})
    return {
        "backend": backend,
        "frontend": frontend,
        "ui": ui,
    }


def build_deprecated_state_payload():
    snapshot = build_agent_snapshot()
    backend = snapshot["backend"]
    payload = {
        "system_state": {"status": "online", "autonomous_mode": True},
        "compiled_modules": backend["modules_count"],
        "antenna_version": backend["version"],
        "total_compilations": backend["compilations"],
        "total_updates": backend["updates"],
        "last_activity": datetime.utcnow().isoformat() + "Z",
        "activity": list(coordinator.activity),
    }
    payload.update(snapshot)
    return payload


# Origins (e.g. the Framer site) allowed to call the API from a browser.
CORS_ORIGINS = {o.strip() for o in os.environ.get("ALLOWED_ORIGINS", "").split(",") if o.strip()}


@app.after_request
def add_cors(response):
    origin = request.headers.get("Origin")
    if origin in CORS_ORIGINS:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Vary"] = "Origin"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    return response


@app.route("/")
def index():
    return send_from_directory(STATIC_DIR, "index.html")


@app.route("/static/<path:name>")
def static_assets(name):
    return send_from_directory(STATIC_DIR, name)


@app.route("/<path:filename>")
def root_static_files(filename):
    """Serve static assets at the site root, matching the dashboard HTML."""
    if filename.startswith("api/"):
        abort(404)
    return send_from_directory(STATIC_DIR, filename)


@app.route("/api/state")
@app.route("/api/compiler/state")
def api_state():
    payload = build_deprecated_state_payload()
    return jsonify(payload)


@app.route("/api/compile", methods=["POST"])
@app.route("/api/compiler/compile", methods=["POST"])
def api_compile():
    data = request.get_json(silent=True) or {}
    code = data.get("code", "")
    result = coordinator.route_compile_request(code)
    return jsonify({
        "status": "compiled",
        "module_id": result["module_id"],
        "version": result["version"],
        "optimizations": result["optimizations"],
        "reorganizations": 0,
        "result": result,
        "backend": backend_ai.get_state(),
        "ui": ui_agent.get_state(),
    })


@app.route("/api/live")
def api_live():
    return jsonify(coordinator.get_live())


@app.route("/api/story")
def api_story():
    return jsonify(story.story())


@app.route("/api/gaia", methods=["POST"])
def api_gaia():
    ctx = request.get_json(silent=True) or {}
    out = gaia.speak(ctx)
    if out["line"]:
        coordinator.log("Earth", out["line"][:80])
    return jsonify(out)


@app.route("/api/chat", methods=["POST"])
def api_chat():
    data = request.get_json(silent=True) or {}
    message = str(data.get("message", ""))[:500]
    rider = data.get("rider")
    if not (isinstance(rider, dict) and isinstance(rider.get("lat"), (int, float)) and isinstance(rider.get("lon"), (int, float))):
        rider = None
    out = coordinator.route_chat(message, rider)
    return jsonify(out)


@app.route("/api/satellite.jpg")
def api_satellite():
    img = earth.satellite_image()
    if "bytes" not in img:       # NASA unreachable: serve the static Blue Marble so the globe is never blank
        return send_from_directory(os.path.join(app.root_path, "static", "vendor"), "earth-blue-marble.jpg",
                                   max_age=300)
    return Response(img["bytes"], mimetype="image/jpeg",
                    headers={"X-Image-Date": img["date"], "X-Image-Filled-Pct": str(img["filled_pct"]),
                             "Cache-Control": "public, max-age=3600"})


@app.route("/api/sources")
def api_sources():
    def status(key):
        s = earth.STATUS.get(key)
        return {"ok": s["ok"], "age_s": round(time.time() - s["at"]), "detail": s["detail"]} if s else {"ok": None}
    sat = earth._cache.get("satellite", {}).get("v", {})
    return jsonify({"sources": [
        {"name": "Planet imagery", "from": "NASA GIBS, MODIS Terra true colour", "what": "Real MODIS satellite imagery, newest of the last 3 days. Polar night and gaps between satellite passes are filled from older days, then from NASA's static Blue Marble picture" + (f" (newest day {sat['date']}; {sat['filled_pct']}% of the map is Blue Marble)" if sat.get("date") else ""), "status": status("satellite")},
        {"name": "Space station", "from": "wheretheiss.at", "what": "Live position, altitude and speed of the ISS (refreshed every few seconds)", "status": status("iss")},
        {"name": "Earthquakes", "from": "USGS", "what": "Every quake of magnitude 2.5+ in the last 24 hours (refreshed every 2 minutes)", "status": status("quakes")},
        {"name": "Wildlife", "from": "GBIF", "what": "Georeferenced sightings from the last two years, a sample of up to 30 per species. Where people saw animals, not live tracking", "status": status("sightings")},
        {"name": "Air column", "from": "Open-Meteo weather model, MET Norway as fallback", "what": "Modelled temperature at pressure levels up to about 24 km and 2 m air temperature. Open-Meteo throttles shared cloud servers, so MET Norway then supplies the 2 m temperature only. Model output, not an instrument reading", "status": status("atm"), "primary": status("atm_primary")},
        {"name": "Upper atmosphere", "from": "Textbook reference values", "what": "Mesosphere, thermosphere and exosphere ranges are typical values, not live data. No open feed reaches there", "status": {"ok": None}},
    ]})


@app.route("/api/atmosphere")
def api_atmosphere():
    try:
        lat, lon = float(request.args["lat"]), float(request.args["lon"])
    except (KeyError, ValueError):
        return jsonify(error="lat and lon are required numbers"), 400
    return jsonify(coordinator.get_atmosphere(lat, lon))


@app.route("/api/analyze", methods=["POST"])
def api_analyze():
    code = (request.get_json(silent=True) or {}).get("code", "")
    return jsonify({"status": "ok", "analysis": coordinator.route_analyze(code)})


@app.route("/api/interpret", methods=["POST"])
def api_interpret():
    layer = (request.get_json(silent=True) or {}).get("layer")
    result = coordinator.route_interpret(layer)
    if not result:
        return jsonify(error="Unknown layer"), 400
    return jsonify({"status": "ok", "interpretation": result})


@app.route("/api/reset", methods=["POST"])
def api_reset():
    return jsonify({"status": "ok", "result": coordinator.route_reset()})


@app.route("/api/compiler/modules")
def api_modules():
    return jsonify(modules=list(backend_ai.modules))


@app.route("/api/gesture", methods=["POST"])
def api_gesture():
    data = request.get_json(silent=True) or {}
    gesture_type = data.get("type", "drag")
    payload = data.get("data", {})
    state_result = coordinator.route_gesture(gesture_type, payload)
    return jsonify({
        "status": "ok",
        "state": state_result,
        "ui": ui_agent.get_state(),
    })


@app.route("/api/control", methods=["POST"])
def api_control():
    data = request.get_json(silent=True) or {}
    control = data.get("control")
    value = data.get("value")
    result = coordinator.route_slider_change(control, value)
    return jsonify({
        "status": "ok",
        "result": result,
        "frontend": frontend_ai.get_state(),
    })


@app.route("/api/safety", methods=["POST"])
def api_safety():
    data = request.get_json(silent=True) or {}
    safe_mode = bool(data.get("safe_mode", True))
    strict_mode = bool(data.get("strict_mode", False))
    result = coordinator.route_safety_toggle(safe_mode, strict_mode)
    return jsonify({
        "status": "ok",
        "result": result,
        "frontend": frontend_ai.get_state(),
        "ui": ui_agent.get_state(),
    })


@app.route("/api/alert", methods=["POST"])
def api_alert():
    data = request.get_json(silent=True) or {}
    title = data.get("title", "Alert")
    message = data.get("message", "")
    level = data.get("level", "info")
    alert = ui_agent.show_alert(title, message, level)
    return jsonify({"status": "ok", "alert": alert, "ui": ui_agent.get_state()})


@app.route("/api/feedback")
def api_feedback():
    return jsonify({**ui_agent.get_pending_feedback(), "ui": ui_agent.get_state()})


@app.route("/api/health")
def api_health():
    return jsonify({
        "status": "healthy",
        "backend": backend_ai.status,
        "frontend": frontend_ai.status,
        "ui": ui_agent.status,
    })


# Warm the satellite composite in the background so the first visitor does not wait ~10 s for the globe texture.
threading.Thread(target=earth.satellite_image, daemon=True).start()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8000, debug=True)

