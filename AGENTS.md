# AGENTS.md

Rules for agents (and people) working in this repo. The README describes the service, the app and the simulator; read it first.

## What this repo is

- `assignments/`: the assignment service (FastAPI, port 8001). `GET /assign` answers which variant a visitor gets. It is stateless and logs nothing.
- `app/`: the pricing app (port 8002). It calls the service over HTTP, shows the variant and writes exposure and conversion events as landing CSVs for metrics-platform.
- `scripts/simulate.py`: sends simulated visitors through the running app.

## Commands

| Task | Command |
|---|---|
| Install | `make install` |
| Lint and test | `make test` (ruff check, ruff format check, pytest) |
| Start the service / the app | `make run PORT=…`, `make run-app APP_PORT=… ASSIGNMENT_URL=… EVENTS_DIR=…` |
| Simulate traffic | `make simulate APP_URL=…` |

Python 3.12 and uv. Never `pip install`: add dependencies to `pyproject.toml` and run `uv lock`. Ruff's line length is 100.

## Rules

- **The bucket formula is fixed:** `int(sha256("<experiment>:<visitor_id>").hexdigest()[:8], 16) % 100`. Changing it reassigns every visitor.
- **Expected values in tests are worked out by hand** and never computed by the code they test. Never change one to make a test pass.
- `/assign` returns 404 for an unknown experiment and 422 for a missing, empty or whitespace-only parameter; 422 wins when both apply. The app depends on this.
- Landing files are written atomically (temporary file, then rename), with the columns agreed in epic #6. metrics-platform reads them.
- Never commit `data/`.

## Worktrees

A new worktree has no `.venv`: run `make install` first. Ports are shared with other checkouts, so start services on free ports (8101 and up) and point `EVENTS_DIR` at a temporary folder. Stop what you started.

## When reviewing, also check

- The hash test values are unchanged (visitor-5=46, visitor-12=11, visitor-1=77, visitor-3=99).
- The app still falls back to `control` and logs no exposure when the service is down, slow or returns 404 or 422.

## How to run it for review

Start both on free ports, with events going to a temporary folder:

```sh
make run PORT=8101 &
make run-app APP_PORT=8102 ASSIGNMENT_URL=http://localhost:8101 EVENTS_DIR=$(mktemp -d) FLUSH_SECONDS=1 &
```

Then show, with `curl -s` and the responses:

- `GET localhost:8101/assign?experiment=pricing_button_text&visitor_id=visitor-1` (gives `try_it_free`) and `visitor-5` (gives `control`). Also show an unknown experiment (404) and a missing `visitor_id` (422).
- `GET localhost:8102/pricing` with `-b visitor_id=visitor-1`: the `data-variant` on the button.
- `POST localhost:8102/trial` with the same cookie, then the CSV rows that appear under `EVENTS_DIR` within `FLUSH_SECONDS`.
- `/pricing` again after stopping the service: it shows `control`, and no new exposure row appears.

Show whatever else the issue changes the same way. Stop both servers when you're done.
