"""Earth-Aware domain model shared by all three agents.

Everything here is SIMULATED demo data. No submitted code is ever executed.
"""
import math
import re

LAYERS = [
    {"id": "troposphere", "name": "Troposphere", "km": "0-12", "temp": "15C to -56C",
     "note": "weather, moisture transport and turbulence"},
    {"id": "stratosphere", "name": "Stratosphere", "km": "12-50", "temp": "-56C to -2C",
     "note": "ozone absorption and stable stratified flow"},
    {"id": "mesosphere", "name": "Mesosphere", "km": "50-85", "temp": "-2C to -90C",
     "note": "meteors burn up and noctilucent clouds form"},
    {"id": "thermosphere", "name": "Thermosphere", "km": "85-600", "temp": "500C to 2000C",
     "note": "aurora and satellite drag"},
    {"id": "exosphere", "name": "Exosphere", "km": "600+", "temp": "~1500C (particle)",
     "note": "sparse particles fading into space"},
]

SPECIES = [
    {"id": "monarch", "name": "Monarch Butterfly", "tracked": 450000, "lat": 41.10, "lon": -100.02},
    {"id": "whale", "name": "Gray Whale", "tracked": 12000, "lat": 33.62, "lon": -118.38},
    {"id": "elephant", "name": "African Elephant", "tracked": 380000, "lat": -2.15, "lon": 34.68},
]

INTENTS = (("receive", "receiver"), ("transmit", "transmitter"),
           ("analyze", "analyzer"), ("process", "processor"))

SAMPLE = ("# Earth-Aware simulated module\n"
          "def receive_stream(packet):\n    return packet\n\n"
          "def analyze_signal(samples):\n    return sum(samples) / max(len(samples), 1)\n")


def layer_by_id(layer_id):
    return next((l for l in LAYERS if l["id"] == layer_id), None)


def signal_at(elapsed):
    """Deterministic simulated signal quality, 88-96 percent."""
    return round(92 + 4 * math.sin(elapsed / 7.0), 1)


def species_at(elapsed):
    """Tracked animals drift slowly along their corridors."""
    out = []
    for i, s in enumerate(SPECIES):
        phase = elapsed / 20.0 + i
        out.append({**s,
                    "lat": round(s["lat"] + 0.4 * math.sin(phase), 2),
                    "lon": round(s["lon"] + 0.4 * math.cos(phase), 2)})
    return out


def parse_code(code):
    """Static parse only: entry points, intent and which layer the module serves."""
    entry_points = re.findall(r"^\s*def\s+(\w+)\s*\(", code, re.M)
    low = code.lower()
    intent = next((name for word, name in INTENTS if word in low), "unknown")
    layer = "thermosphere" if intent in ("receiver", "transmitter") else "troposphere"
    return {"entry_points": entry_points, "intent": intent, "layer": layer,
            "lines": len(code.splitlines())}
