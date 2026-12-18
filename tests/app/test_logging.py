import csv
import re
import time
import uuid

import httpx
import pytest
from fastapi.testclient import TestClient

from app.events import EventWriter
from app.main import create_app
from assignments.app import create_app as create_assignment_app


def rows(tmp_path, table):
    result = []
    for path in sorted((tmp_path / table).glob("event_date=*/batch-*.csv")):
        with path.open(newline="") as f:
            result += list(csv.DictReader(f))
    return result


@pytest.fixture
def service():
    return TestClient(create_assignment_app("experiments.yaml"))


def test_exposure_on_every_render(service, tmp_path):
    with TestClient(create_app(service, tmp_path)) as client:
        client.cookies.set("visitor_id", "visitor-1")
        client.get("/pricing")
        client.get("/pricing")
    found = rows(tmp_path, "exposures")
    assert len(found) == 2
    for row in found:
        assert row["experiment"] == "pricing_button_text"
        assert row["variant"] == "try_it_free"
        assert row["visitor_id"] == "visitor-1"


def test_trial_logs_conversion(service, tmp_path):
    with TestClient(create_app(service, tmp_path)) as client:
        client.cookies.set("visitor_id", "visitor-5")
        client.get("/pricing")
        response = client.post("/trial")
    assert response.status_code == 200
    assert "Trial started" in response.text
    exposures = rows(tmp_path, "exposures")
    assert [(r["variant"], r["visitor_id"]) for r in exposures] == [("control", "visitor-5")]
    conversions = rows(tmp_path, "conversions")
    assert [(r["event_name"], r["visitor_id"]) for r in conversions] == [
        ("trial_started", "visitor-5")
    ]


def test_no_exposure_when_service_says_404(tmp_path):
    assigner = httpx.Client(
        base_url="http://assign", transport=httpx.MockTransport(lambda r: httpx.Response(404))
    )
    with TestClient(create_app(assigner, tmp_path)) as client:
        client.cookies.set("visitor_id", "visitor-1")
        response = client.get("/pricing")
    assert "Start trial" in response.text
    assert rows(tmp_path, "exposures") == []
    batches = list((tmp_path / "exposures").glob("event_date=*/batch-*.csv"))
    assert len(batches) == 1


def test_trial_without_cookie_sets_one(service, tmp_path):
    with TestClient(create_app(service, tmp_path)) as client:
        response = client.post("/trial")
    value = re.search(r"visitor_id=([^;]+)", response.headers["set-cookie"]).group(1)
    assert uuid.UUID(value).version == 4
    assert [r["visitor_id"] for r in rows(tmp_path, "conversions")] == [value]


def test_flushes_while_running(service, tmp_path):
    with TestClient(create_app(service, tmp_path, flush_seconds=0.1)) as client:
        client.cookies.set("visitor_id", "visitor-1")
        client.get("/pricing")
        deadline = time.monotonic() + 1
        while time.monotonic() < deadline and not rows(tmp_path, "exposures"):
            time.sleep(0.05)
        assert len(rows(tmp_path, "exposures")) == 1


def test_keeps_flushing_after_a_failed_flush(service, tmp_path, monkeypatch):
    real_flush = EventWriter.flush
    calls = []

    def flaky(self):
        calls.append(1)
        if len(calls) == 1:
            raise OSError("disk full")
        real_flush(self)

    monkeypatch.setattr(EventWriter, "flush", flaky)
    with TestClient(create_app(service, tmp_path, flush_seconds=0.1)) as client:
        client.cookies.set("visitor_id", "visitor-1")
        client.get("/pricing")
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline and not rows(tmp_path, "exposures"):
            time.sleep(0.05)
        assert len(rows(tmp_path, "exposures")) == 1
    assert len(calls) >= 2
