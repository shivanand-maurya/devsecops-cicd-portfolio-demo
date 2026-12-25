import os
import time

from flask import Flask, Response, jsonify, render_template, request
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

app = Flask(__name__)

HTTP_REQUESTS = Counter(
    "http_requests_total",
    "HTTP requests served by the managed application",
    ("method", "status_code", "release_id"),
)
HTTP_REQUEST_DURATION = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration in seconds",
    ("method", "route", "release_id"),
    buckets=(0.05, 0.1, 0.25, 0.5, 1, 2, 5),
)


@app.before_request
def start_request_timer():
    request.start_time = time.perf_counter()


@app.after_request
def record_request_metrics(response):
    if request.endpoint in {"health", "metrics"}:
        return response
    started = getattr(request, "start_time", time.perf_counter())
    route = request.url_rule.rule if request.url_rule else "unmatched"
    release_id = os.getenv("APP_RELEASE_ID", "local")
    HTTP_REQUESTS.labels(request.method, str(response.status_code), release_id).inc()
    HTTP_REQUEST_DURATION.labels(request.method, route, release_id).observe(
        time.perf_counter() - started
    )
    return response

@app.get("/")
def home():
    test_mode = os.getenv("APP_TEST_MODE", "normal").lower()
    if test_mode == "errors":
        return jsonify(error="Controlled test degradation"), 503
    if test_mode == "slow":
        time.sleep(float(os.getenv("APP_TEST_DELAY_SECONDS", "1.2")))
    return render_template("portfolio.html", version=os.getenv("APP_VERSION", "dev"))

@app.get("/health")
def health():
    return jsonify(status="ok"), 200

@app.get("/version")
def version():
    return jsonify(
        version=os.getenv("APP_VERSION", "dev"),
        release_id=os.getenv("APP_RELEASE_ID", "local"),
    )


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
