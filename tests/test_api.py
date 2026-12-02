"""The prediction service, tested with FastAPI's TestClient and a tiny model."""

import pytest
from conftest import CATEGORICAL, NUMERIC
from fastapi.testclient import TestClient

import app.main as service
from mp290.model import build_pipeline

GOOD = {"hour": 18, "nearby_offices": 60, "temp_c": 30.5, "rain_mm": 2.0,
        "feeder_buses": 20, "ticket_price_rs": 35, "day_type": "weekday", "line": "Red Line"}


@pytest.fixture
def client(small_train):
    model = build_pipeline({"model": "ridge", "alpha": 1.0}, NUMERIC, CATEGORICAL)
    model.fit(small_train[NUMERIC + CATEGORICAL], small_train["entries_per_hour"])
    service.model = model                      # no model file needed
    yield TestClient(service.app)
    service.model = None


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_stats(client):
    r = client.get("/stats")
    assert r.status_code == 200
    body = r.json()
    assert "v2_check_mae" in body and "champion_version" in body
    if body["available"]:                      # values come from reports/findings.yaml
        assert body["reduction_pct"] == round(
            (body["v2_check_mae"] - body["v1_check_mae"]) / body["v1_check_mae"] * 100, 1)


def test_predict_returns_a_number(client):
    r = client.post("/predict", json=GOOD)
    assert r.status_code == 200
    assert isinstance(r.json()["entries_per_hour"], float)


@pytest.mark.parametrize("field,value", [
    ("nearby_offices", 151),          # client rule 1
    ("ticket_price_rs", 4.99),        # client rule 2
    ("line", "Green Line"),
    ("hour", 24),
    ("rain_mm", -1.0),                # negative rainfall rejected (ge=0)
])
def test_bad_input_gets_422(client, field, value):
    assert client.post("/predict", json={**GOOD, field: value}).status_code == 422


def test_boundary_values_are_allowed(client):
    assert client.post("/predict", json={**GOOD, "nearby_offices": 150, "ticket_price_rs": 5}).status_code == 200


def test_missing_or_extra_field_gets_422(client):
    missing = {k: v for k, v in GOOD.items() if k != "line"}
    assert client.post("/predict", json=missing).status_code == 422
    assert client.post("/predict", json={**GOOD, "gate_count_end_of_hour": 2000}).status_code == 422


def test_one_json_log_line_per_prediction(client, capsys):
    import json
    client.post("/predict", json=GOOD)
    lines = [json.loads(l) for l in capsys.readouterr().out.splitlines() if l.startswith("{")]
    events = [l["event"] for l in lines]
    assert events.count("prediction") == 1
    pred = next(l for l in lines if l["event"] == "prediction")
    assert pred["line"] == "Red Line" and "prediction" in pred


def test_batch_predicts_every_item(client):
    items = [GOOD, {**GOOD, "line": "Yellow Line"}, {**GOOD, "hour": 8}]
    r = client.post("/predict/batch", json={"items": items})
    assert r.status_code == 200
    body = r.json()
    assert body["count"] == 3 and len(body["predictions"]) == 3
    single = client.post("/predict", json=GOOD).json()["entries_per_hour"]
    assert body["predictions"][0] == single          # same model, same answer


@pytest.mark.parametrize("items", [
    [],                                              # empty batch
    [GOOD, {**GOOD, "nearby_offices": 151}],         # one item breaks client rule 1
    [{**GOOD, "ticket_price_rs": 3}],                # client rule 2
])
def test_bad_batch_gets_422(client, items):
    assert client.post("/predict/batch", json={"items": items}).status_code == 422


def test_batch_size_limit(client):
    too_many = [GOOD] * (service.MAX_BATCH + 1)
    assert client.post("/predict/batch", json={"items": too_many}).status_code == 422


def test_request_id_is_returned_and_reused(client):
    r = client.get("/health")
    assert len(r.headers["X-Request-ID"]) == 32      # generated when none is sent
    r = client.get("/health", headers={"X-Request-ID": "abc-123"})
    assert r.headers["X-Request-ID"] == "abc-123"    # a safe incoming id is kept
    r = client.get("/health", headers={"X-Request-ID": "bad id with spaces"})
    assert r.headers["X-Request-ID"] != "bad id with spaces"


def test_metrics_count_predictions_and_rejections(client):
    before = client.get("/metrics").json()
    client.post("/predict", json=GOOD)
    client.post("/predict/batch", json={"items": [GOOD, GOOD]})
    client.post("/predict", json={**GOOD, "nearby_offices": 999})
    after = client.get("/metrics").json()
    assert after["predictions_total"] - before["predictions_total"] == 3
    assert after["rejected_total"] - before["rejected_total"] == 1
    assert after["requests_total"] - before["requests_total"] == 4
    assert after["avg_latency_ms"] is not None and after["model_loaded"] is True


# ---------- live monitoring ----------

FIELDS = list(GOOD)


@pytest.fixture
def live(client, small_train):
    """A live monitor whose reference profile is built from the test's training rows."""
    from app.monitoring import LiveMonitor
    from mp290.monitor import reference_profile
    profile = reference_profile(small_train, NUMERIC, group_col="line")
    service.monitor = LiveMonitor(profile, window=500, min_samples=50)
    yield small_train
    service.monitor = None


def rows_of(df, shift_offices=0):
    items = df[FIELDS].to_dict("records")
    for item in items:
        item["nearby_offices"] = min(150, int(item["nearby_offices"]) + shift_offices)
    return items


def test_monitor_collects_before_judging(client, live):
    client.post("/predict/batch", json={"items": rows_of(live.head(10))})
    body = client.get("/monitor").json()
    assert body["status"] == "collecting" and body["samples"] == 10 and body["psi"] == {}


def test_monitor_ok_for_training_like_traffic(client, live):
    client.post("/predict/batch", json={"items": rows_of(live)})
    body = client.get("/monitor").json()
    assert body["status"] == "ok" and body["drifted"] == []
    assert set(body["psi"]) == set(NUMERIC)
    assert body["predictions"]["count"] == len(live)


def test_monitor_flags_shifted_feature(client, live):
    client.post("/predict/batch", json={"items": rows_of(live, shift_offices=60)})
    body = client.get("/monitor").json()
    assert body["status"] == "drift" and body["drifted"][0] == "nearby_offices"


def test_single_predictions_feed_the_monitor(client, live):
    client.post("/predict", json=GOOD)
    assert client.get("/monitor").json()["samples"] == 1


def test_monitor_without_reference_profile(client):
    from app.monitoring import LiveMonitor
    service.monitor = LiveMonitor(None)
    try:
        assert client.get("/monitor").json()["status"] == "no_reference"
        assert client.get("/monitor/reference").status_code == 404
    finally:
        service.monitor = None


def test_live_psi_matches_the_pipeline(small_train):
    from app.monitoring import live_psi
    from mp290.monitor import column_profile, psi_from_profile
    col = column_profile(small_train["nearby_offices"])
    values = small_train["nearby_offices"] + 30
    assert live_psi(col, values) == psi_from_profile(col, values)


def test_monitor_pages(client, live):
    page = client.get("/monitor/ui")
    assert page.status_code == 200 and "Live Monitoring" in page.text
    assert client.get("/monitor/reference").json()["columns"].keys() == set(NUMERIC)
    assert "registry_version" in client.get("/health").json()
