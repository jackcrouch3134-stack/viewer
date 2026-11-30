"""Live Earth observation data. Every function here fetches real public data.

Sources (no API keys):
  ISS position      api.wheretheiss.at
  Earthquakes       USGS earthquake.usgs.gov GeoJSON feeds
  Wildlife sightings GBIF api.gbif.org occurrence search
  Atmosphere        Open-Meteo pressure-level forecast (MET Norway as 2 m temperature fallback)
  Imagery           NASA GIBS MODIS Terra true colour, gaps filled from older days and NASA Blue Marble
Results are cached briefly so the dashboard never hammers an upstream.
"""
import json
import os
import re
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO

UA = {"User-Agent": "earth-aware-viewer/2.0 (+https://github.com/jackcrouch3134-stack/viewer)"}

SPECIES = [
    {"id": "monarch", "name": "Monarch Butterfly", "latin": "Danaus plexippus", "color": "#ffb84d"},
    {"id": "whale", "name": "Gray Whale", "latin": "Eschrichtius robustus", "color": "#5fe4ff"},
    {"id": "elephant", "name": "African Elephant", "latin": "Loxodonta africana", "color": "#ff8fd3"},
    {"id": "turtle", "name": "Green Sea Turtle", "latin": "Chelonia mydas", "color": "#7dff9b"},
    {"id": "tern", "name": "Arctic Tern", "latin": "Sterna paradisaea", "color": "#d6c6ff"},
    {"id": "salmon", "name": "Atlantic Salmon", "latin": "Salmo salar", "color": "#ff9a8a"},
]

# Open-Meteo exposes pressure levels up to 10 hPa (about 30 km).
LEVELS = [1000, 850, 700, 500, 300, 200, 100, 70, 50, 30]

# Typical textbook ranges (boundaries move with latitude and season; the tropopause sits 8-18 km up).
# Only the lower layers have a live feed, and it is a weather MODEL (Open-Meteo), not an instrument reading.
# The model tops out at 30 hPa, roughly 24 km, so the stratosphere is only covered up to there.
LAYERS = [
    {"id": "troposphere", "name": "Troposphere", "km": "0-12", "temp": "15C to -56C",
     "note": "weather, moisture transport and turbulence", "source": "modelled"},
    {"id": "stratosphere", "name": "Stratosphere", "km": "12-50", "temp": "-56C to -2C",
     "note": "ozone absorption and stable stratified flow", "source": "modelled"},
    {"id": "mesosphere", "name": "Mesosphere", "km": "50-85", "temp": "-2C to -90C",
     "note": "meteors burn up and noctilucent clouds form", "source": "reference"},
    {"id": "thermosphere", "name": "Thermosphere", "km": "85-600", "temp": "500C to 2000C",
     "note": "aurora, and the ISS orbits here", "source": "reference"},
    {"id": "exosphere", "name": "Exosphere", "km": "600+", "temp": "~1500C (particle)",
     "note": "sparse particles fading into space", "source": "reference"},
]

INTENTS = (("receive", "receiver"), ("transmit", "transmitter"),
           ("analyze", "analyzer"), ("process", "processor"))

_cache = {}
_lock = threading.Lock()
STATS = {"upstream_fetches": 0}
STATUS = {}  # source -> {"ok": bool, "at": epoch, "detail": str}


def _get_json(url, timeout=10):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def cached(key, ttl, fn):
    """Return fn() cached for ttl seconds. On upstream failure serve stale data, flagged."""
    now = time.time()
    with _lock:
        hit = _cache.get(key)
        if hit and now - hit["t"] < ttl:
            return hit["v"]
    src = key.split(":")[0]
    try:
        value = fn()
        with _lock:
            STATS["upstream_fetches"] += 1
            STATUS[src] = {"ok": True, "at": now, "detail": "ok"}
    except Exception as exc:  # network or upstream error
        with _lock:
            STATUS[src] = {"ok": False, "at": now, "detail": f"{type(exc).__name__}: {exc}"}
        with _lock:
            hit = _cache.get(key)
        if hit:
            return {**hit["v"], "stale": True}
        return {"error": f"{type(exc).__name__}: {exc}", "unavailable": True}
    with _lock:
        _cache[key] = {"t": now, "v": value}
    return value


def layer_by_id(layer_id):
    return next((l for l in LAYERS if l["id"] == layer_id), None)


# --- sources ---------------------------------------------------------------
def iss():
    def fetch():
        d = _get_json("https://api.wheretheiss.at/v1/satellites/25544")
        return {"lat": d["latitude"], "lon": d["longitude"], "alt_km": round(d["altitude"], 1),
                "velocity_kmh": round(d["velocity"]), "visibility": d["visibility"],
                "timestamp": d["timestamp"]}
    return cached("iss", 4, fetch)


def quakes():
    def fetch():
        d = _get_json("https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_day.geojson")
        items = []
        for f in d["features"]:
            lon, lat, depth = f["geometry"]["coordinates"]
            p = f["properties"]
            items.append({"lat": lat, "lon": lon, "depth_km": round(depth, 1), "mag": p["mag"],
                          "place": p["place"], "time": p["time"]})
        items.sort(key=lambda q: -q["time"])
        return {"count": len(items), "items": items}
    return cached("quakes", 120, fetch)


def sightings():
    def fetch():
        out, totals = [], {}
        for sp in SPECIES:
            q = urllib.parse.urlencode({"scientificName": sp["latin"], "hasCoordinate": "true",
                                        "hasGeospatialIssue": "false", "limit": 30,
                                        "year": f"{time.gmtime().tm_year - 1},{time.gmtime().tm_year}"})
            d = _get_json(f"https://api.gbif.org/v1/occurrence/search?{q}", timeout=15)
            totals[sp["id"]] = d.get("count", 0)
            for r in d["results"]:
                out.append({"species": sp["id"], "name": sp["name"], "color": sp["color"],
                            "lat": r["decimalLatitude"], "lon": r["decimalLongitude"],
                            "date": (r.get("eventDate") or "")[:10], "country": r.get("country", "")})
        return {"count": len(out), "totals": totals, "items": out}
    return cached("sightings", 1800, fetch)


_OM_DOWN_UNTIL = [0.0]   # Open-Meteo throttles shared cloud IPs; after a failure use the fallback for a minute


def _open_meteo(lat, lon):
    vars_ = ",".join(f"temperature_{p}hPa,geopotential_height_{p}hPa" for p in LEVELS)
    q = urllib.parse.urlencode({"latitude": lat, "longitude": lon, "hourly": vars_,
                                "current": "temperature_2m", "forecast_hours": 1, "timezone": "UTC"})
    d = _get_json(f"https://api.open-meteo.com/v1/forecast?{q}", timeout=5)
    h, ground_m = d["hourly"], d.get("elevation", 0) or 0
    profile = []
    for p in LEVELS:
        t, z = h.get(f"temperature_{p}hPa", [None])[0], h.get(f"geopotential_height_{p}hPa", [None])[0]
        if t is not None and z is not None and z > ground_m + 50:
            profile.append({"hpa": p, "temp_c": t, "height_km": round(z / 1000, 1)})
    cur = d.get("current", {})
    return {"lat": lat, "lon": lon, "time": cur.get("time", h["time"][0]), "ground_m": round(ground_m),
            "temp_2m": cur.get("temperature_2m"), "profile": profile, "source": "Open-Meteo weather model"}


def _met_no(lat, lon):
    """MET Norway Locationforecast: 2 m air temperature only, no pressure levels. Free, no key."""
    d = _get_json(f"https://api.met.no/weatherapi/locationforecast/2.0/compact?lat={lat}&lon={lon}", timeout=10)
    ts = d["properties"]["timeseries"]
    now_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    cur = next((t for t in reversed(ts) if t["time"] <= now_iso), ts[0])
    coords = d["geometry"]["coordinates"]
    return {"lat": lat, "lon": lon, "time": cur["time"][:16], "ground_m": round(coords[2]) if len(coords) > 2 else 0,
            "temp_2m": cur["data"]["instant"]["details"]["air_temperature"], "profile": [],
            "source": "MET Norway weather model"}


def atmosphere(lat, lon):
    """Modelled air column plus current 2 m temperature. Open-Meteo first (pressure levels up to about 24 km;
    levels below the local ground are dropped); MET Norway (2 m temperature only) when Open-Meteo fails."""
    lat, lon = round(float(lat), 2), round(float(lon), 2)

    def fetch():
        if time.time() >= _OM_DOWN_UNTIL[0]:
            try:
                value = _open_meteo(lat, lon)
                with _lock:
                    STATUS["atm_primary"] = {"ok": True, "at": time.time(), "detail": "ok"}
                return value
            except Exception as exc:
                _OM_DOWN_UNTIL[0] = time.time() + 60
                with _lock:
                    STATUS["atm_primary"] = {"ok": False, "at": time.time(),
                                             "detail": f"Open-Meteo: {type(exc).__name__}: {exc}"}
        return _met_no(lat, lon)
    return cached(f"atm:{lat}:{lon}", 600, fetch)


BLUE_MARBLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "vendor", "earth-blue-marble.jpg")
GIBS = ("https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi?SERVICE=WMS&VERSION=1.1.1&REQUEST=GetMap"
        "&LAYERS=MODIS_Terra_CorrectedReflectance_TrueColor&SRS=EPSG:4326&BBOX=-180,-90,180,90"
        "&WIDTH=4096&HEIGHT=2048&FORMAT=image/jpeg&TIME={day}")


def _gibs_day(day):
    try:
        with urllib.request.urlopen(urllib.request.Request(GIBS.format(day=day), headers=UA), timeout=60) as r:
            data = r.read()
        return data if len(data) > 200_000 else None     # blank "no data" tiles are tiny
    except Exception:
        return None


def composite_satellite(frames, base_path=BLUE_MARBLE):
    """frames: [(date, jpeg bytes)] newest first. Real MODIS pixels win, newest first; pixels with no data
    (polar night, gaps between satellite passes) come from the next older day, and what is still empty
    from NASA's static Blue Marble picture. Returns (jpeg bytes, dates used, share filled from Blue Marble)."""
    from PIL import Image, ImageChops, ImageFilter
    size = (4096, 2048)
    out = Image.open(base_path).convert("RGB").resize(size)
    covered = Image.new("L", size, 0)
    for date, data in reversed(frames):                 # oldest first, so the newest paints last
        im = Image.open(BytesIO(data)).convert("RGB")
        if im.size != size:
            im = im.resize(size)
        mask = im.convert("L").point(lambda v: 255 if v > 10 else 0)       # pure black = no data
        mask = mask.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.GaussianBlur(1.5))   # drop the dark fringe
        out = Image.composite(im, out, mask)
        covered = ImageChops.lighter(covered, mask)
    real = sum(i * n for i, n in enumerate(covered.histogram())) / (255.0 * size[0] * size[1])
    buf = BytesIO()
    out.save(buf, "JPEG", quality=86, optimize=True)
    return buf.getvalue(), [d for d, _ in frames], round(100 * (1 - real))


def satellite_image():
    """NASA GIBS MODIS Terra true colour from the last three days, gaps filled (see composite_satellite)."""
    def fetch():
        days = [time.strftime("%Y-%m-%d", time.gmtime(time.time() - n * 86400)) for n in (1, 2, 3)]
        with ThreadPoolExecutor(3) as ex:
            raw = list(ex.map(_gibs_day, days))
        frames = [(d, b) for d, b in zip(days, raw) if b]
        if not frames:
            raise RuntimeError("no GIBS imagery with coverage in the last 3 days")
        data, used, filled = composite_satellite(frames)
        return {"date": used[0], "dates": used, "filled_pct": filled, "bytes": data}
    return cached("satellite", 6 * 3600, fetch)


# --- static code analysis (never executes anything) ---------------------------
def parse_code(code):
    entry_points = re.findall(r"^\s*def\s+(\w+)\s*\(", code, re.M)
    low = code.lower()
    intent = next((name for word, name in INTENTS if word in low), "unknown")
    layer = "thermosphere" if intent in ("receiver", "transmitter") else "troposphere"
    return {"entry_points": entry_points, "intent": intent, "layer": layer,
            "lines": len(code.splitlines())}


def geocode(name):
    """Look a place name up (Open-Meteo geocoding, no key). Returns {name, lat, lon, country} or None."""
    def fetch():
        q = urllib.parse.urlencode({"name": name, "count": 1, "language": "en"})
        d = _get_json(f"https://geocoding-api.open-meteo.com/v1/search?{q}")
        r = (d.get("results") or [None])[0]
        return {"found": False} if not r else {"found": True, "name": r["name"], "lat": r["latitude"],
                                                "lon": r["longitude"], "country": r.get("country", "")}
    out = cached(f"geo:{name.lower()}", 86400, fetch)
    return out if out.get("found") else None
