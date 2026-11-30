import hashlib
from datetime import datetime, timezone

import earth


class BackendAI:
    """Ingests live Earth data and registers/analyzes modules (static parsing, no execution)."""

    def __init__(self):
        self.compilations = 0
        self.updates = 0
        self.version = "2.0.0"
        self.modules = []
        self.status = "ONLINE"

    def analyze(self, code):
        return earth.parse_code(code)

    def compile(self, code):
        info = earth.parse_code(code)
        self.compilations += 1
        module_id = hashlib.sha256(code.encode()).hexdigest()[:12]
        result = {
            "module_id": module_id, "version": self.version, "code": code[:50],
            "intent": info["intent"], "layer": info["layer"],
            "optimizations": len(info["entry_points"]),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        self.modules = [m for m in self.modules if m["module_id"] != module_id]
        self.modules.insert(0, result)
        return result

    def fetch_live(self):
        """Pull every live feed once; counts as a data update."""
        data = {"iss": earth.iss(), "quakes": earth.quakes(), "sightings": earth.sightings()}
        self.updates = earth.STATS["upstream_fetches"]   # real upstream calls, not page polls
        return data

    def interpret(self, layer_id, lat, lon):
        """Explain a layer using real measurements where a feed exists."""
        layer = earth.layer_by_id(layer_id)
        if not layer:
            return None
        mods = [m for m in self.modules if m["layer"] == layer_id]
        text = f"{layer['name']} ({layer['km']} km, {layer['temp']}): {layer['note']}."
        measured = None
        if layer["source"] == "modelled":
            atm = earth.atmosphere(lat, lon)
            if "profile" in atm:
                lo, hi = (0, 12) if layer_id == "troposphere" else (12, 50)
                pts = [p for p in atm["profile"] if lo <= p["height_km"] <= hi]
                if pts:
                    measured = {"lat": atm["lat"], "lon": atm["lon"], "time": atm["time"], "points": pts}
                    text += " Weather-model values at %.1f, %.1f: " % (atm["lat"], atm["lon"]) + "; ".join(
                        f"{p['height_km']} km above sea level {p['temp_c']}C" for p in pts) + "."
                elif layer_id == "stratosphere":
                    text += " The model only reaches about 24 km, so it has no level inside the stratosphere here."
        else:
            iss = earth.iss()
            if layer_id == "thermosphere" and "alt_km" in iss:
                text += f" The ISS is in it now at {iss['alt_km']} km."
            else:
                text += " No open live feed reaches this high; those are typical reference values."
        if mods:
            text += f" {len(mods)} registered module(s) observe this layer."
        return {"layer": layer, "summary": text, "measured": measured, "modules": len(mods)}

    def reset(self):
        self.compilations = 0
        self.modules = []

    def get_state(self):
        return {"status": self.status, "compilations": self.compilations, "updates": self.updates,
                "version": self.version, "modules_count": len(self.modules), "modules": self.modules[:5]}


backend_ai = BackendAI()
