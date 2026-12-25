from app import app

def test_health_endpoint():
    response = app.test_client().get("/health")
    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"

def test_version_endpoint():
    response = app.test_client().get("/version")
    assert response.status_code == 200
    assert "version" in response.get_json()
    assert "release_id" in response.get_json()

def test_home_page_renders_portfolio():
    response = app.test_client().get("/")
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert "Omkar Singh" in page
    assert "Secure CI/CD with automatic rollback" in page


def test_metrics_endpoint_exposes_request_metrics():
    client = app.test_client()
    client.get("/health")
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "http_requests_total" in response.get_data(as_text=True)


def test_controlled_error_mode_is_available_for_local_rollback_experiment(monkeypatch):
    monkeypatch.setenv("APP_TEST_MODE", "errors")
    response = app.test_client().get("/")
    assert response.status_code == 503
    assert response.get_json()["error"] == "Controlled test degradation"
