from collections import deque
from datetime import datetime

import earth
from backend_ai import backend_ai
from frontend_ai import frontend_ai
from ui_agent import ui_agent


class AgentCoordinator:
    """Single point where the three agents meet. Every action lands in one activity log."""

    def __init__(self, backend, frontend, ui):
        self.backend = backend
        self.frontend = frontend
        self.ui = ui
        self.activity = deque(maxlen=8)

    def log(self, source, message):
        self.activity.appendleft({"time": datetime.utcnow().strftime("%H:%M:%S"),
                                  "source": source, "message": message})

    def get_unified_state(self):
        return {
            "backend": self.backend.get_state(),
            "frontend": self.frontend.get_state(),
            "ui": self.ui.get_state(),
            "activity": list(self.activity),
            "timestamp": self.get_timestamp(),
        }

    def get_earth(self):
        t = self.frontend.elapsed()
        return {"layers": earth.LAYERS, "species": earth.species_at(t),
                "signal": self.frontend.signal_quality, "elapsed": round(t, 1),
                "running": self.frontend.running}

    # --- backend work, announced to the other two agents -----------------
    def route_compile_request(self, code):
        result = self.backend.compile(code)
        self.ui.show_alert("Compilation", f"Registered module {result['module_id']}", "success")
        self.log("Backend AI", f"Compiled {result['intent']} module {result['module_id']} (simulated)")
        return result

    def route_analyze(self, code):
        info = self.backend.analyze(code)
        self.frontend.set_layer(info["layer"])
        self.ui.handle_gesture("analyze", {"intent": info["intent"]})
        self.log("Backend AI", f"Analyzed {info['intent']} module, {len(info['entry_points'])} entry points")
        return info

    def route_interpret(self, layer_id=None):
        layer_id = layer_id or self.frontend.layer
        result = self.backend.interpret(layer_id)
        if result:
            self.frontend.set_layer(layer_id)
            self.ui.handle_gesture("interpret", {"layer": layer_id})
            self.log("Backend AI", f"Interpreted {result['layer']['name']}")
        return result

    # --- UI and frontend ---------------------------------------------------
    def route_gesture(self, gesture_type, data):
        gesture = self.ui.handle_gesture(gesture_type, data)
        self.log("UI Agent", f"{gesture_type} gesture")
        return gesture

    def route_slider_change(self, control, value):
        self.ui.handle_gesture(f"control:{control}", {"value": value})
        if control == "zoom":
            result = self.frontend.set_zoom(value)
        elif control == "panel":
            result = self.frontend.set_panel(value)
        elif control == "rotation":
            result = self.frontend.set_rotation(value)
        elif control == "layers_visible":
            result = self.frontend.set_layers_visible(value)
        elif control == "layer":
            result = self.frontend.set_layer(value)
        else:
            return {"control": control, "value": value}
        self.log("Frontend AI", f"{control} set to {value}")
        return result

    def route_simulation(self, action):
        if action == "start":
            result = self.frontend.start()
        elif action == "stop":
            result = self.frontend.stop()
        elif action == "reset":
            self.frontend.reset()
            self.backend.reset()
            self.ui.reset()
            self.activity.clear()
            result = {"running": False}
        else:
            return None
        self.ui.handle_gesture(f"simulation:{action}", {})
        if action != "reset":
            self.log("Frontend AI", f"Simulation {action}")
        return result

    def route_safety_toggle(self, safe_mode, strict_mode):
        self.frontend.toggle_safe_mode(safe_mode)
        self.ui.safe_mode = safe_mode
        self.log("UI Agent", f"Safe mode {'ON' if safe_mode else 'OFF'}")
        return {"safe_mode": safe_mode, "strict_mode": strict_mode}

    def get_timestamp(self):
        return datetime.now().isoformat()


coordinator = AgentCoordinator(backend_ai, frontend_ai, ui_agent)
