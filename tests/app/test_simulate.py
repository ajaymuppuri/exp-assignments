import csv

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from assignments.app import create_app as create_assignment_app
from scripts.simulate import simulate


def count_rows(tmp_path, table):
    total = 0
    for path in (tmp_path / table).glob("event_date=*/batch-*.csv"):
        with path.open(newline="") as f:
            total += len(list(csv.DictReader(f)))
    return total


@pytest.fixture
def service():
    return TestClient(create_assignment_app("experiments.yaml"))


def run(service, events_dir, visitors, seed=42):
    with TestClient(create_app(service, events_dir)) as client:
        return simulate(client, visitors, seed)


def total(summary, key):
    return sum(counts[key] for counts in summary.values())


def test_one_visitor_gets_the_service_variant(service, tmp_path):
    summary = run(service, tmp_path, 1)
    expected = service.get(
        "/assign", params={"experiment": "pricing_button_text", "visitor_id": "sim-42-1"}
    ).json()["variant"]
    assert summary[expected]["visitors"] == 1
    assert total(summary, "visitors") == 1


def test_files_match_the_summary(service, tmp_path):
    summary = run(service, tmp_path, 200)
    assert total(summary, "visitors") == 200
    assert count_rows(tmp_path, "exposures") == 200
    assert count_rows(tmp_path, "conversions") == total(summary, "trials")


def test_same_seed_same_summary(service, tmp_path):
    first = run(service, tmp_path / "a", 200)
    assert run(service, tmp_path / "b", 200) == first
    assert run(service, tmp_path / "c", 200, seed=7) != first


def test_trial_rates_match_the_targets(service, tmp_path):
    summary = run(service, tmp_path, 20000)
    for variant, target in {"control": 0.10, "try_it_free": 0.13}.items():
        counts = summary[variant]
        assert abs(counts["trials"] / counts["visitors"] - target) < 0.015
