from manager.app import create_app


def make_client(tmp_path):
    app = create_app(
        {
            "TESTING": True,
            "DATABASE": str(tmp_path / "releases.sqlite3"),
        }
    )
    return app.test_client()


def test_health_endpoint(tmp_path):
    response = make_client(tmp_path).get("/health")
    assert response.status_code == 200
    assert response.get_json()["service"] == "release-manager"


def test_create_list_and_update_release(tmp_path):
    client = make_client(tmp_path)
    created = client.post(
        "/api/releases",
        json={
            "app_name": "managed-app",
            "commit_sha": "abc1234",
            "image_tag": "managed-app:abc1234",
            "message": "Pipeline started",
        },
    )
    assert created.status_code == 201
    release_id = created.get_json()["id"]
    assert created.get_json()["status"] == "queued"

    updated = client.patch(
        f"/api/releases/{release_id}",
        json={"status": "healthy", "message": "Health checks passed"},
    )
    assert updated.status_code == 200
    assert updated.get_json()["status"] == "healthy"
    assert updated.get_json()["completed_at"] is not None

    listed = client.get("/api/releases")
    assert listed.status_code == 200
    assert listed.get_json()[0]["id"] == release_id


def test_release_requires_identity_fields(tmp_path):
    response = make_client(tmp_path).post(
        "/api/releases", json={"app_name": "managed-app"}
    )
    assert response.status_code == 400


def test_dashboard_and_runtime_metrics_are_recorded(tmp_path):
    client = make_client(tmp_path)
    created = client.post(
        "/api/releases",
        json={
            "app_name": "managed-app",
            "commit_sha": "def5678",
            "image_tag": "managed-app:def5678",
        },
    )
    release_id = created.get_json()["id"]
    updated = client.patch(
        f"/api/releases/{release_id}",
        json={
            "status": "rolled_back",
            "error_rate": 0.25,
            "p95_latency_ms": 1250,
            "observation_seconds": 60,
            "rollback_reason": "error rate exceeded policy",
        },
    )
    assert updated.status_code == 200
    assert updated.get_json()["error_rate"] == 0.25
    assert updated.get_json()["p95_latency_ms"] == 1250
    dashboard = client.get("/")
    assert dashboard.status_code == 200
    assert b"error rate exceeded policy" in dashboard.data
