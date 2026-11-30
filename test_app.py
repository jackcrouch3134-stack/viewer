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
    client.post("/api/simulation", json={"action": "reset"})
    analysis = client.post("/api/analyze", json={"code": "def receive_x(p):\n    return p"}).get_json()["analysis"]
    assert analysis["intent"] == "receiver" and analysis["layer"] == "thermosphere"
    client.post("/api/compile", json={"code": "def receive_x(p):\n    return p"})
    client.post("/api/control", json={"control": "zoom", "value": 2})
    state = client.get("/api/state").get_json()
    assert state["backend"]["compilations"] == 1
    assert state["frontend"]["zoom"] == 2 and state["frontend"]["layer"] == "thermosphere"
    assert state["ui"]["gesture_history"] >= 2
    assert {a["source"] for a in state["activity"]} == {"Backend AI", "Frontend AI", "UI Agent"} or len(state["activity"]) >= 3
