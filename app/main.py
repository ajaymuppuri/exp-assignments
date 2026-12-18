"""The pricing page."""

import os
import uuid
from html import escape

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse

from app.assignment import get_variant

EXPERIMENT = "pricing_button_text"
BUTTON_TEXT = {"control": "Start trial", "try_it_free": "Try it free"}
ONE_YEAR = 365 * 24 * 60 * 60


def create_app(assignment_client: httpx.Client | None = None) -> FastAPI:
    """Build the app. Without a client, call the service at ASSIGNMENT_URL."""
    if assignment_client is None:
        assignment_client = httpx.Client(
            base_url=os.environ.get("ASSIGNMENT_URL", "http://localhost:8001")
        )
    app = FastAPI(title="pricing-app")

    @app.get("/pricing", response_class=HTMLResponse)
    def pricing(request: Request) -> HTMLResponse:
        visitor_id = request.cookies.get("visitor_id")
        is_new = visitor_id is None
        if is_new:
            visitor_id = str(uuid.uuid4())

        variant = get_variant(assignment_client, EXPERIMENT, visitor_id)
        if variant not in BUTTON_TEXT:
            variant = "control"

        html = (
            "<!DOCTYPE html><html><head><title>Pricing</title></head><body>"
            "<h1>Pricing</h1>"
            '<form method="post" action="/trial">'
            f'<button data-variant="{escape(variant)}">{escape(BUTTON_TEXT[variant])}</button>'
            "</form></body></html>"
        )
        response = HTMLResponse(html)
        if is_new:
            response.set_cookie("visitor_id", visitor_id, max_age=ONE_YEAR, httponly=True, path="/")
        return response

    return app


app = create_app()
