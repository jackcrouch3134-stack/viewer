import time

import earth


class FrontendAI:
    """Owns what the user sees: zoom, rotation, layers, selection and the mission clock."""

    def __init__(self):
        self.status = "ONLINE"
        self.theme = "Mission Control"
        self.safe_mode = True
        self.reset()

    def reset(self):
        self.panel = "Earth"
        self.zoom = 1.0
        self.rotating = True
        self.layers_visible = True
        self.layer = "troposphere"
        self.zoom_events = 0
        self._started = None
        self._banked = 0.0

    # --- mission clock -------------------------------------------------
    def elapsed(self):
        running = time.monotonic() - self._started if self._started else 0.0
        return self._banked + running

    @property
    def running(self):
        return self._started is not None

    def start(self):
        if not self.running:
            self._started = time.monotonic()
        return {"running": True}

    def stop(self):
        if self.running:
            self._banked = self.elapsed()
            self._started = None
        return {"running": False}

    @property
    def signal_quality(self):
        return earth.signal_at(self.elapsed())

    # --- controls ------------------------------------------------------
    def set_panel(self, panel_name):
        self.panel = panel_name
        return {"panel": self.panel}

    def set_zoom(self, zoom_level):
        self.zoom = round(max(0.5, min(float(zoom_level), 3.0)), 2)
        self.zoom_events += 1
        return {"zoom": self.zoom}

    def set_rotation(self, rotating):
        self.rotating = bool(rotating)
        return {"rotating": self.rotating}

    def set_layers_visible(self, visible):
        self.layers_visible = bool(visible)
        return {"layers_visible": self.layers_visible}

    def set_layer(self, layer_id):
        if earth.layer_by_id(layer_id):
            self.layer = layer_id
        return {"layer": self.layer}

    def toggle_safe_mode(self, enabled):
        self.safe_mode = enabled
        return {"safe_mode": self.safe_mode}

    def get_state(self):
        return {
            "status": self.status,
            "panel": self.panel,
            "zoom": self.zoom,
            "rotating": self.rotating,
            "layers_visible": self.layers_visible,
            "layer": self.layer,
            "zoom_events": self.zoom_events,
            "signal_quality": self.signal_quality,
            "safe_mode": self.safe_mode,
            "theme": self.theme,
            "running": self.running,
            "elapsed": round(self.elapsed(), 1),
        }


frontend_ai = FrontendAI()
