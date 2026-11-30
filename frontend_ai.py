import earth

VALID_FEEDS = {"quakes", "sightings", "iss", "cartoon"}


class FrontendAI:
    """Owns what the user sees: zoom, rotation, selected layer, active data feeds, focus point."""

    def __init__(self):
        self.status = "ONLINE"
        self.theme = "Storybook"
        self.safe_mode = True
        self.reset()

    def reset(self):
        self.panel = "Earth"
        self.zoom = 1.0
        self.rotating = True
        self.layers_visible = True
        self.layer = "troposphere"
        self.zoom_events = 0
        self.feeds = {"quakes": True, "sightings": True, "iss": True, "cartoon": True}
        self.focus = {"lat": 20.0, "lon": 0.0}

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

    def set_feed(self, value):
        name, on = value["feed"], bool(value["on"])
        if name in VALID_FEEDS:
            self.feeds[name] = on
        return {"feeds": self.feeds}

    def set_focus(self, value):
        self.focus = {"lat": max(-90, min(90, float(value["lat"]))),
                      "lon": max(-180, min(180, float(value["lon"])))}
        return {"focus": self.focus}

    def toggle_safe_mode(self, enabled):
        self.safe_mode = enabled
        return {"safe_mode": self.safe_mode}

    def get_state(self):
        return {"status": self.status, "panel": self.panel, "zoom": self.zoom,
                "rotating": self.rotating, "layers_visible": self.layers_visible,
                "layer": self.layer, "zoom_events": self.zoom_events, "feeds": self.feeds,
                "focus": self.focus, "safe_mode": self.safe_mode, "theme": self.theme}


frontend_ai = FrontendAI()
