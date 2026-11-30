import hashlib
from datetime import datetime, timezone

import earth


class BackendAI:
    """Compiles, parses and interprets modules for the Earth observation stack."""

    def __init__(self):
        self.compilations = 0
        self.updates = 0
        self.version = "1.0.0"
        self.modules = []
        self.status = "ONLINE"

    def analyze(self, code):
        return earth.parse_code(code)

    def compile(self, code):
        """Register a module (no execution). Returns its info."""
        info = earth.parse_code(code)
        self.compilations += 1
        module_id = hashlib.sha256(code.encode()).hexdigest()[:12]
        result = {
            "module_id": module_id,
            "version": self.version,
            "code": code[:50],
            "intent": info["intent"],
            "layer": info["layer"],
            "optimizations": len(info["entry_points"]),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        self.modules = [m for m in self.modules if m["module_id"] != module_id]
        self.modules.insert(0, result)
        return result

    def interpret(self, layer_id):
        layer = earth.layer_by_id(layer_id)
        if not layer:
            return None
        mods = [m for m in self.modules if m["layer"] == layer_id]
        return {
            "layer": layer,
            "modules": len(mods),
            "summary": (f"{layer['name']} ({layer['km']} km, {layer['temp']}): {layer['note']}. "
                        f"{len(mods)} compiled module(s) observe this layer."),
        }

    def reset(self):
        self.compilations = 0
        self.modules = []

    def get_state(self):
        return {
            "status": self.status,
            "compilations": self.compilations,
            "updates": self.updates,
            "version": self.version,
            "modules_count": len(self.modules),
            "modules": self.modules[:5],
        }


backend_ai = BackendAI()
