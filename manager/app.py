"""Local API for recording and tracking application releases."""

from datetime import datetime, timezone
import os
from pathlib import Path
import sqlite3

from flask import Flask, current_app, g, jsonify, render_template, request


ALLOWED_STATUSES = {
    "queued",
    "building",
    "scanning",
    "deploying",
    "monitoring",
    "degraded",
    "healthy",
    "failed",
    "rolling_back",
    "rolled_back",
}
COMPLETED_STATUSES = {"healthy", "failed", "rolled_back"}


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
    return g.db


def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def create_app(test_config=None):
    app = Flask(__name__)
    default_db = Path(__file__).resolve().parent / "instance" / "releases.sqlite3"
    app.config.from_mapping(
        DATABASE=os.environ.get("RELEASE_DB_PATH", str(default_db)),
    )
    if test_config:
        app.config.update(test_config)

    database_path = Path(app.config["DATABASE"])
    database_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(database_path) as db:
        schema = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
        db.executescript(schema)

    app.teardown_appcontext(close_db)

    @app.get("/health")
    def health():
        return jsonify(status="ok", service="release-manager"), 200

    @app.get("/")
    def dashboard():
        rows = get_db().execute(
            "SELECT * FROM releases ORDER BY id DESC LIMIT 100"
        ).fetchall()
        return render_template("index.html", releases=[dict(row) for row in rows])

    @app.get("/api/releases")
    def list_releases():
        rows = get_db().execute(
            "SELECT * FROM releases ORDER BY id DESC LIMIT 100"
        ).fetchall()
        return jsonify([dict(row) for row in rows]), 200

    @app.post("/api/releases")
    def create_release():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify(error="Request body must be a JSON object"), 400

        app_name = str(payload.get("app_name", "")).strip()
        commit_sha = str(payload.get("commit_sha", "")).strip()
        image_tag = str(payload.get("image_tag", "")).strip()
        status = str(payload.get("status", "queued")).strip()
        message = str(payload.get("message", "")).strip()
        if not app_name or not commit_sha or not image_tag:
            return jsonify(error="app_name, commit_sha, and image_tag are required"), 400
        if status not in ALLOWED_STATUSES:
            return jsonify(error="Unsupported release status"), 400

        now = utc_now()
        completed_at = now if status in COMPLETED_STATUSES else None
        db = get_db()
        cursor = db.execute(
            """INSERT INTO releases
               (app_name, commit_sha, image_tag, status, message,
                created_at, updated_at, completed_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (app_name, commit_sha, image_tag, status, message, now, now, completed_at),
        )
        db.commit()
        release = db.execute(
            "SELECT * FROM releases WHERE id = ?", (cursor.lastrowid,)
        ).fetchone()
        return jsonify(dict(release)), 201

    @app.patch("/api/releases/<int:release_id>")
    def update_release(release_id):
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify(error="Request body must be a JSON object"), 400
        status = payload.get("status")
        if status not in ALLOWED_STATUSES:
            return jsonify(error="A supported status is required"), 400

        db = get_db()
        existing = db.execute(
            "SELECT id FROM releases WHERE id = ?", (release_id,)
        ).fetchone()
        if existing is None:
            return jsonify(error="Release not found"), 404

        now = utc_now()
        completed_at = now if status in COMPLETED_STATUSES else None
        message = str(payload.get("message", "")).strip()
        rollback_reason = str(payload.get("rollback_reason", "")).strip() or None
        error_rate = payload.get("error_rate")
        p95_latency_ms = payload.get("p95_latency_ms")
        observation_seconds = payload.get("observation_seconds")
        for name, value in (("error_rate", error_rate), ("p95_latency_ms", p95_latency_ms)):
            if value is not None:
                try:
                    value = float(value)
                except (TypeError, ValueError):
                    return jsonify(error=f"{name} must be numeric"), 400
                if value < 0:
                    return jsonify(error=f"{name} cannot be negative"), 400
                if name == "error_rate":
                    error_rate = value
                else:
                    p95_latency_ms = value
        if observation_seconds is not None:
            try:
                observation_seconds = int(observation_seconds)
            except (TypeError, ValueError):
                return jsonify(error="observation_seconds must be an integer"), 400
            if observation_seconds < 0:
                return jsonify(error="observation_seconds cannot be negative"), 400
        db.execute(
            """UPDATE releases
               SET status = ?, message = ?, updated_at = ?, completed_at = ?,
                   error_rate = COALESCE(?, error_rate),
                   p95_latency_ms = COALESCE(?, p95_latency_ms),
                   observation_seconds = COALESCE(?, observation_seconds),
                   rollback_reason = COALESCE(?, rollback_reason)
               WHERE id = ?""",
            (status, message, now, completed_at, error_rate, p95_latency_ms,
             observation_seconds, rollback_reason, release_id),
        )
        db.commit()
        release = db.execute(
            "SELECT * FROM releases WHERE id = ?", (release_id,)
        ).fetchone()
        return jsonify(dict(release)), 200

    return app


if __name__ == "__main__":
    # Local development only. Deployment will use Gunicorn and bind to loopback.
    create_app().run(host="127.0.0.1", port=8000)
