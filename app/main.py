"""The pricing page and the trial start."""

import asyncio
import contextlib
import logging
import os
import uuid
from contextlib import asynccontextmanager
from html import escape
from pathlib import Path

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse

from app.assignment import get_variant
from app.events import EventWriter

logger = logging.getLogger(__name__)

EXPERIMENT = "pricing_button_text"
BUTTON_TEXT = {"control": "Start trial", "try_it_free": "Try it free"}
ONE_YEAR = 365 * 24 * 60 * 60


def create_app(
    assignment_client: httpx.Client | None = None,
    events_dir: Path | None = None,
    flush_seconds: float | None = None,
) -> FastAPI:
    """Build the app. Without a client, call the service at ASSIGNMENT_URL.

    Events go to events_dir (EVENTS_DIR, data/landing) and are flushed every
    flush_seconds (FLUSH_SECONDS, 5) and on shutdown.
    """
    if assignment_client is None:
        assignment_client = httpx.Client(
            base_url=os.environ.get("ASSIGNMENT_URL", "http://localhost:8001")
        )
    if events_dir is None:
        events_dir = Path(os.environ.get("EVENTS_DIR") or "data/landing")
    if flush_seconds is None:
        flush_seconds = float(os.environ.get("FLUSH_SECONDS") or "5")
    writer = EventWriter(events_dir)

    async def flush_forever() -> None:
        while True:
            await asyncio.sleep(flush_seconds)
            try:
                await asyncio.to_thread(writer.flush)
            except Exception:
                logger.exception("flush failed")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        task = asyncio.create_task(flush_forever())
        yield
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task
        writer.flush()

    app = FastAPI(title="pricing-app", lifespan=lifespan)

    def visitor_of(request: Request) -> tuple[str, bool]:
        visitor_id = request.cookies.get("visitor_id")
        if visitor_id is None:
            return str(uuid.uuid4()), True
        return visitor_id, False

    def page(html: str, visitor_id: str, is_new: bool) -> HTMLResponse:
        response = HTMLResponse(html)
        if is_new:
            response.set_cookie("visitor_id", visitor_id, max_age=ONE_YEAR, httponly=True, path="/")
        return response

    @app.get("/pricing", response_class=HTMLResponse)
    def pricing(request: Request) -> HTMLResponse:
        visitor_id, is_new = visitor_of(request)

        variant = get_variant(assignment_client, EXPERIMENT, visitor_id)
        if variant in BUTTON_TEXT:
            writer.add(
                "exposures",
                {"experiment": EXPERIMENT, "variant": variant, "visitor_id": visitor_id},
            )
        else:
            variant = "control"

        html = (
            "<!DOCTYPE html><html><head><title>Pricing</title></head><body>"
            "<h1>Pricing</h1>"
            '<form method="post" action="/trial">'
            f'<button data-variant="{escape(variant)}">{escape(BUTTON_TEXT[variant])}</button>'
            "</form></body></html>"
        )
        return page(html, visitor_id, is_new)

    @app.post("/trial", response_class=HTMLResponse)
    def trial(request: Request) -> HTMLResponse:
        visitor_id, is_new = visitor_of(request)
        writer.add(
            "conversions",
            {"visitor_id": visitor_id, "event_name": "trial_started"},
        )
        html = (
            "<!DOCTYPE html><html><head><title>Trial started</title></head><body>"
            "<h1>Trial started</h1></body></html>"
        )
        return page(html, visitor_id, is_new)

    return app


app = create_app()
