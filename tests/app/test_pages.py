import re
import uuid

import httpx
import pytest
from fastapi.testclient import TestClient

from app.assignment import get_variant
from app.main import create_app
from assignments.app import create_app as create_assignment_app


def make_client(assignment_client: httpx.Client, visitor_id: str | None = None) -> TestClient:
    client = TestClient(create_app(assignment_client))
    if visitor_id is not None:
        client.cookies.set("visitor_id", visitor_id)
    return client


def stub(handler) -> httpx.Client:
    return httpx.Client(base_url="http://assign", transport=httpx.MockTransport(handler))


def button(html: str) -> tuple[str, str]:
    match = re.search(r'<button data-variant="([^"]*)">([^<]*)</button>', html)
    assert match
    return match.group(1), match.group(2)


@pytest.fixture
def service():
    return TestClient(create_assignment_app("experiments.yaml"))


@pytest.mark.parametrize(
    ("visitor_id", "variant", "text"),
    [
        ("visitor-5", "control", "Start trial"),
        ("visitor-12", "control", "Start trial"),
        ("visitor-1", "try_it_free", "Try it free"),
    ],
)
def test_button_for_variant(service, visitor_id, variant, text):
    response = make_client(service, visitor_id).get("/pricing")
    assert response.status_code == 200
    assert button(response.text) == (variant, text)
    assert "set-cookie" not in response.headers
    assert '<form method="post" action="/trial">' in response.text


def test_new_visitor_gets_cookie(service):
    response = make_client(service).get("/pricing")
    cookie = response.headers["set-cookie"]
    value = re.search(r"visitor_id=([^;]+)", cookie).group(1)
    assert uuid.UUID(value).version == 4
    assert str(uuid.UUID(value)) == value
    assert "HttpOnly" in cookie
    assert "Max-Age=31536000" in cookie
    assert "Path=/" in cookie


@pytest.mark.parametrize("status", [404, 422])
def test_error_status_shows_control(status):
    assigner = stub(lambda request: httpx.Response(status))
    response = make_client(assigner, "visitor-1").get("/pricing")
    assert button(response.text) == ("control", "Start trial")


@pytest.mark.parametrize("error", [httpx.ConnectError, httpx.ReadTimeout])
def test_unreachable_service_shows_control(error):
    def handler(request):
        raise error("boom", request=request)

    response = make_client(stub(handler), "visitor-1").get("/pricing")
    assert response.status_code == 200
    assert button(response.text) == ("control", "Start trial")


def test_unknown_variant_shows_control():
    assigner = stub(lambda request: httpx.Response(200, json={"variant": "blue"}))
    response = make_client(assigner, "visitor-1").get("/pricing")
    assert button(response.text) == ("control", "Start trial")


def test_get_variant_sends_experiment_and_visitor_id():
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, json={"variant": "control"})

    make_client(stub(handler), "visitor-9").get("/pricing")
    assert len(seen) == 1
    assert seen[0].url.path == "/assign"
    assert dict(seen[0].url.params) == {
        "experiment": "pricing_button_text",
        "visitor_id": "visitor-9",
    }
    assert seen[0].extensions["timeout"]["read"] == 0.5


def test_get_variant_returns_variant_or_none():
    ok = stub(lambda request: httpx.Response(200, json={"variant": "try_it_free"}))
    assert get_variant(ok, "pricing_button_text", "v") == "try_it_free"
    missing = stub(lambda request: httpx.Response(404))
    assert get_variant(missing, "pricing_button_text", "v") is None
