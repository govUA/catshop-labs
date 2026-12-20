"""
Marsik's spaceship shop — instrumented with Prometheus metrics and JSON logs.
"""
import hashlib
import json
import logging
import os
import socket
import sys
import time
import uuid
from pathlib import Path

import flask.cli
from flask import Flask, Response, g, jsonify, request
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from werkzeug.exceptions import HTTPException

flask.cli.show_server_banner = lambda *args, **kwargs: None

app = Flask(__name__)

APP_ENV = os.environ.get("APP_ENV", "local")


class _JsonFormatter(logging.Formatter):
    def format(self, record):
        payload = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(record.created)),
            "level": record.levelname.lower(),
            "message": record.getMessage(),
            "logger": record.name,
            "env": APP_ENV,
        }
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload)


_log_handler = logging.StreamHandler(sys.stdout)
_log_handler.setFormatter(_JsonFormatter())
logging.basicConfig(level=logging.INFO, handlers=[_log_handler], force=True)
logging.getLogger("werkzeug").setLevel(logging.ERROR)
LOG_LEVEL = os.environ.get("LOG_LEVEL", "info")
CAT_GREETING = os.environ.get("CAT_GREETING", "meow")
CATS_PER_PAGE = int(os.environ.get("CATS_PER_PAGE", "3"))

APP_SECRET = os.environ.get("APP_SECRET", "")
DATABASE_URL = os.environ.get("DATABASE_URL", "")

GIT_SHA = os.environ.get("GIT_SHA", "unknown")
IMAGE_DIGEST = os.environ.get("IMAGE_DIGEST", "unknown")

DB_RETRIES = int(os.environ.get("DB_RETRIES", "30"))
COUNTER_FILE = Path(os.environ.get("COUNTER_FILE", "/tmp/visits.txt"))

CATALOGUE = [
    {"sku": "cat-001", "name": "Marsik", "price": 42.0},
    {"sku": "cat-002", "name": "Sirko", "price": 37.5},
    {"sku": "cat-003", "name": "Barsik", "price": 55.0},
    {"sku": "cat-004", "name": "Murchyk", "price": 29.0},
    {"sku": "cat-005", "name": "Lapka", "price": 61.0},
]

# ── metrics ──────────────────────────────────────────────────────────────────
REQUEST_COUNT = Counter(
    "app_requests_total",
    "Total HTTP requests",
    ["route", "status"],
)
ERROR_COUNT = Counter(
    "app_errors_total",
    "Total HTTP 5xx responses",
    ["route", "status"],
)
REQUEST_LATENCY = Histogram(
    "app_request_seconds",
    "HTTP request latency in seconds",
    ["route"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
)


def log_json(level, message, **fields):
    record = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "level": level,
        "message": message,
        "env": APP_ENV,
    }
    try:
        if getattr(g, "request_id", None):
            record["request_id"] = g.request_id
    except RuntimeError:
        pass
    record.update(fields)
    print(json.dumps(record), file=sys.stdout, flush=True)


def _route_label():
    if request.url_rule is not None:
        return request.url_rule.rule
    return "unmatched"


@app.before_request
def _before_request():
    g.start = time.perf_counter()
    g.request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
    log_json("info", "request started", method=request.method, route=_route_label())


@app.after_request
def _after_request(response):
    route = _route_label()
    status = str(response.status_code)
    elapsed = time.perf_counter() - getattr(g, "start", time.perf_counter())

    REQUEST_COUNT.labels(route=route, status=status).inc()
    REQUEST_LATENCY.labels(route=route).observe(elapsed)
    if response.status_code >= 500:
        ERROR_COUNT.labels(route=route, status=status).inc()

    if getattr(g, "request_id", None):
        response.headers["X-Request-ID"] = g.request_id

    log_json(
        "error" if response.status_code >= 500 else "info",
        "request finished",
        method=request.method,
        route=route,
        status=response.status_code,
        duration_ms=round(elapsed * 1000, 2),
    )
    return response


@app.errorhandler(HTTPException)
def _handle_http_exception(exc):
    return jsonify(error=exc.name, code=exc.code), exc.code


@app.errorhandler(Exception)
def _handle_exception(exc):
    log_json("error", "unhandled exception", error=type(exc).__name__, detail=str(exc)[:200])
    return jsonify(error=type(exc).__name__), 500


def fingerprint(value):
    if not value:
        return "unset"
    return hashlib.sha256(value.encode()).hexdigest()[:12]


def config_hash():
    material = {
        "log_level": LOG_LEVEL,
        "cat_greeting": CAT_GREETING,
        "cats_per_page": CATS_PER_PAGE,
        "app_secret": fingerprint(APP_SECRET),
        "database": fingerprint(DATABASE_URL),
    }
    blob = json.dumps(material, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


# ── storage ──────────────────────────────────────────────────────────────────
def _db():
    import psycopg

    return psycopg.connect(DATABASE_URL, connect_timeout=3)


def init_db():
    for attempt in range(1, DB_RETRIES + 1):
        try:
            with _db() as conn:
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS visits ("
                    "  id serial PRIMARY KEY, at timestamptz DEFAULT now())"
                )
            log_json("info", "db ready", attempt=attempt)
            return True
        except Exception as exc:  # noqa: BLE001
            log_json("warn", "db not ready", attempt=attempt, error=str(exc)[:200])
            time.sleep(1)
    log_json("error", "giving up on db")
    return False


def bump_db():
    with _db() as conn:
        conn.execute("INSERT INTO visits DEFAULT VALUES")
        return conn.execute("SELECT count(*) FROM visits").fetchone()[0]


def bump_file():
    COUNTER_FILE.parent.mkdir(parents=True, exist_ok=True)
    n = int(COUNTER_FILE.read_text().strip() or 0) if COUNTER_FILE.exists() else 0
    n += 1
    COUNTER_FILE.write_text(str(n))
    return n


# ── routes ───────────────────────────────────────────────────────────────────
@app.get("/metrics")
def metrics():
    return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)


@app.get("/health")
def health():
    return "ok\n"


@app.get("/ready")
def ready():
    body = {
        "env": APP_ENV,
        "config": config_hash(),
        "greeting": CAT_GREETING,
        "log_level": LOG_LEVEL,
        "cats_per_page": CATS_PER_PAGE,
        "secret": fingerprint(APP_SECRET),
        "database": fingerprint(DATABASE_URL),
        "store": "postgres" if DATABASE_URL else "file",
    }
    try:
        if DATABASE_URL:
            with _db() as conn:
                conn.execute("SELECT 1")
        return jsonify(ready=True, **body)
    except Exception as exc:  # noqa: BLE001
        return jsonify(ready=False, error=str(exc)[:200], **body), 503


@app.get("/whoami")
def whoami():
    return jsonify(
        host=socket.gethostname(),
        env=APP_ENV,
        instance=os.environ.get("INSTANCE_ID", socket.gethostname()),
        forwarded_for=request.headers.get("X-Forwarded-For"),
        request_id=g.request_id,
    )


@app.get("/version")
def version():
    return jsonify(sha=GIT_SHA, digest=IMAGE_DIGEST, env=APP_ENV)


@app.get("/visits")
def visits():
    try:
        n = bump_db() if DATABASE_URL else bump_file()
        return jsonify(visits=n, store="postgres" if DATABASE_URL else "file", env=APP_ENV)
    except Exception as exc:  # noqa: BLE001
        return jsonify(error=str(exc)[:200], store="postgres" if DATABASE_URL else "file"), 503


@app.get("/cats")
def cats():
    page = max(1, int(request.args.get("page", "1")))
    start = (page - 1) * CATS_PER_PAGE
    return jsonify(
        greeting=CAT_GREETING,
        env=APP_ENV,
        page=page,
        per_page=CATS_PER_PAGE,
        total=len(CATALOGUE),
        cats=CATALOGUE[start : start + CATS_PER_PAGE],
    )


@app.get("/boom")
def boom():
    raise RuntimeError("intentional 500 for error metric verification")


if __name__ == "__main__":
    if DATABASE_URL:
        init_db()
    port = int(os.environ.get("PORT", "8080"))
    log_json(
        "info",
        "catshop starting",
        port=port,
        config=config_hash(),
        store="postgres" if DATABASE_URL else str(COUNTER_FILE),
    )
    app.run(host="0.0.0.0", port=port, threaded=True)
