from app import app


def test_root_assets_are_served_from_static_directory():
    client = app.test_client()

    for path in ["/", "/style.css", "/app.js", "/cartoon.html"]:
        response = client.get(path)
        assert response.status_code == 200, f"{path} should be served successfully"

    static_response = client.get("/static/index.html")
    assert static_response.status_code == 200
    assert b"<html" in static_response.data


def test_api_routes_still_work():
    client = app.test_client()

    response = client.get("/api/compiler/state")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["system_state"]["status"] == "online"
    assert payload["compiled_modules"] == 0

    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.get_json()["status"] == "healthy"


def test_dashboard_state_includes_agent_payloads():
    client = app.test_client()

    response = client.get("/api/state")
    assert response.status_code == 200
    payload = response.get_json()
    assert "backend" in payload
    assert "frontend" in payload
    assert "ui" in payload
    assert payload["backend"]["status"] == "ONLINE"
    assert payload["frontend"]["status"] == "ONLINE"
    assert payload["ui"]["status"] == "ONLINE"


def test_agents_share_one_activity_log():
    client = app.test_client()
    client.post("/api/reset", json={})
    analysis = client.post("/api/analyze", json={"code": "def receive_x(p):\n    return p"}).get_json()["analysis"]
    assert analysis["intent"] == "receiver" and analysis["layer"] == "thermosphere"
    client.post("/api/compile", json={"code": "def receive_x(p):\n    return p"})
    client.post("/api/control", json={"control": "zoom", "value": 2})
    state = client.get("/api/state").get_json()
    assert state["backend"]["compilations"] == 1
    assert state["frontend"]["zoom"] == 2 and state["frontend"]["layer"] == "thermosphere"
    assert state["ui"]["gesture_history"] >= 2
    assert {a["source"] for a in state["activity"]} == {"Backend AI", "Frontend AI", "UI Agent"} or len(state["activity"]) >= 3


def test_air_falls_back_to_met_norway_when_open_meteo_fails(monkeypatch):
    import earth

    met = {"properties": {"timeseries": [{"time": "2000-01-01T00:00:00Z", "data": {"instant": {"details": {"air_temperature": 7.5}}}}]},
           "geometry": {"coordinates": [10.0, 60.0, 25]}}

    def fake_get_json(url, timeout=10):
        if "open-meteo" in url:
            raise TimeoutError("The read operation timed out")
        assert "api.met.no" in url
        return met

    monkeypatch.setattr(earth, "_get_json", fake_get_json)
    earth._OM_DOWN_UNTIL[0] = 0
    out = earth.atmosphere(60.01, 10.01)
    assert out["temp_2m"] == 7.5 and out["profile"] == [] and out["source"] == "MET Norway weather model"
    assert earth.STATUS["atm_primary"]["ok"] is False
    earth._OM_DOWN_UNTIL[0] = 0


def test_satellite_gaps_are_filled_from_older_day_then_blue_marble(tmp_path):
    from io import BytesIO
    from PIL import Image
    import earth

    size = (4096, 2048)
    base = Image.new("RGB", size, (0, 0, 200))                 # stand-in for Blue Marble: blue
    base_path = tmp_path / "bm.jpg"
    base.save(base_path)
    new = Image.new("RGB", size, (0, 0, 0))                    # newest day: only the left quarter has data
    new.paste((200, 0, 0), (0, 0, 1024, 2048))
    old = Image.new("RGB", size, (0, 0, 0))                    # older day: covers the middle quarter
    old.paste((0, 200, 0), (1024, 0, 2048, 2048))

    def jpeg(im):
        b = BytesIO(); im.save(b, "JPEG", quality=95); return b.getvalue()

    data, used, filled = earth.composite_satellite([("new", jpeg(new)), ("old", jpeg(old))], base_path=str(base_path))
    assert used == ["new", "old"] and 45 <= filled <= 55     # about half the map is still Blue Marble
    img = Image.open(BytesIO(data)).convert("RGB")
    r, g, b = img.getpixel((500, 1000)); assert r > 150 and g < 60 and b < 60        # newest real data
    r, g, b = img.getpixel((1500, 1000)); assert g > 150 and r < 60 and b < 60       # filled from the older day
    r, g, b = img.getpixel((3500, 1000)); assert b > 150 and r < 60 and g < 60       # Blue Marble where nothing exists
