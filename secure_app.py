"""Single-owner deployment wrapper. No Python source is executed."""
import hmac
import os
import time
from collections import defaultdict, deque
from threading import Lock
from urllib.parse import urlsplit
from flask import jsonify, request
from app import app
from backend_ai import backend_ai
TOKEN = os.environ.get("VIEWER_ACCESS_TOKEN", "")
ORIGINS = {x.strip() for x in os.environ.get("ALLOWED_ORIGINS", "").split(",") if x.strip()}
if len(TOKEN) < 32:
    raise RuntimeError("Set VIEWER_ACCESS_TOKEN to a random secret of at least 32 characters")
if not ORIGINS or any(urlsplit(x).scheme != "https" or not urlsplit(x).netloc or urlsplit(x).path not in ("", "/") or "*" in x or x.endswith("/") for x in ORIGINS):
    raise RuntimeError("Set ALLOWED_ORIGINS to exact HTTPS origins without trailing slashes")
app.config.update(MAX_CONTENT_LENGTH=65536, DEBUG=False, TESTING=False)
events = defaultdict(deque)
guard = Lock()
ALLOWED = {"/api/health": {"GET"}, "/api/state": {"GET"}, "/api/compile": {"POST"}}

@app.before_request
def protect():
    if request.path not in ALLOWED:
        return jsonify(error="Not found"), 404
    origin = request.headers.get("Origin")
    if origin and origin not in ORIGINS:
        return jsonify(error="Origin not permitted"), 403
    if request.method == "OPTIONS":
        if not origin:
            return jsonify(error="Origin required"), 403
        if request.headers.get("Access-Control-Request-Method") not in ALLOWED[request.path]:
            return jsonify(error="Method not permitted"), 405
        return "", 204
    if request.method not in ALLOWED[request.path]:
        return jsonify(error="Method not permitted"), 405
    # Health is public, contains no account or application state.
    if request.path == "/api/health":
        return jsonify(status="healthy", service="viewer", mode="module-registration-only")
    supplied = request.headers.get("Authorization", "")
    if not hmac.compare_digest(supplied.encode("utf-8"), ("Bearer " + TOKEN).encode("utf-8")):
        return jsonify(error="Access key required"), 401
    with guard:
        now = time.monotonic()
        bucket = events["owner"]
        while bucket and bucket[0] < now - 60:
            bucket.popleft()
        if len(bucket) >= 60:
            return jsonify(error="Request limit reached; wait one minute"), 429
        bucket.append(now)
    if request.path == "/api/compile":
        data = request.get_json(silent=True)
        if not isinstance(data, dict) or set(data) != {"code"} or not isinstance(data.get("code"), str) or not data["code"].strip() or len(data["code"]) > 32000:
            return jsonify(error="Send one nonempty code string, at most 32000 characters"), 400
        if len(backend_ai.modules) >= 500:
            return jsonify(error="Session registration limit reached"), 409

@app.after_request
def headers(response):
    origin = request.headers.get("Origin")
    if origin in ORIGINS:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Vary"] = "Origin"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Authorization, Content-Type, Accept"
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
    return response

@app.errorhandler(413)
def too_large(error):
    return jsonify(error="Request too large"), 413

@app.errorhandler(500)
def internal(error):
    return jsonify(error="Internal service error"), 500
