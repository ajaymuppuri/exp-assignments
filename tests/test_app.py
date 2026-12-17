from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from assignments.app import create_app
from assignments.config import ConfigError

EXPERIMENTS = """\
experiments:
  - key: pricing_button_text
    description: test
    variants:
      - name: control
        weight: {control}
      - name: try_it_free
        weight: {try_it_free}
  - key: only_in_test_file
    description: test
    variants:
      - name: control
        weight: 100
"""


def write(tmp_path: Path, control: int = 50, try_it_free: int = 50) -> Path:
    path = tmp_path / "experiments.yaml"
    path.write_text(EXPERIMENTS.format(control=control, try_it_free=try_it_free), encoding="utf-8")
    return path


@pytest.fixture
def client(tmp_path):
    return TestClient(create_app(write(tmp_path)))


def test_assign_control(client):
    response = client.get(
        "/assign", params={"experiment": "pricing_button_text", "visitor_id": "visitor-5"}
    )
    assert response.status_code == 200
    assert response.json() == {
        "experiment": "pricing_button_text",
        "visitor_id": "visitor-5",
        "variant": "control",
    }


def test_assign_try_it_free(client):
    response = client.get(
        "/assign", params={"experiment": "pricing_button_text", "visitor_id": "visitor-1"}
    )
    assert response.status_code == 200
    assert response.json()["variant"] == "try_it_free"


def test_unknown_experiment_is_404(client):
    response = client.get("/assign", params={"experiment": "unknown", "visitor_id": "visitor-5"})
    assert response.status_code == 404
    assert "unknown" in response.json()["detail"]


@pytest.mark.parametrize(
    "query",
    [
        "experiment=pricing_button_text",
        "experiment=pricing_button_text&visitor_id=",
        "experiment=pricing_button_text&visitor_id=%20",
        "visitor_id=visitor-5",
        "experiment=&visitor_id=visitor-5",
        "experiment=%20&visitor_id=visitor-5",
    ],
)
def test_missing_or_empty_parameter_is_422(client, query):
    assert client.get(f"/assign?{query}").status_code == 422


def test_empty_parameter_beats_unknown_experiment(client):
    assert client.get("/assign?experiment=unknown&visitor_id=").status_code == 422


def test_invalid_file_stops_startup(tmp_path):
    with pytest.raises(ConfigError, match="add up to 90"):
        create_app(write(tmp_path, control=50, try_it_free=40))


def test_serves_the_given_file(client):
    response = client.get(
        "/assign", params={"experiment": "only_in_test_file", "visitor_id": "visitor-5"}
    )
    assert response.status_code == 200
    assert response.json()["variant"] == "control"
