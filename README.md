# exp-assignments

The assignment service for experiments. It answers one question: which variant does this
visitor get? The same visitor always gets the same answer, and nothing is stored.

This repo holds the service and the app (`app/`). The app calls this service and shows each
visitor their variant. It logs exposures and trial starts; `metrics-platform` imports
those events and computes the results. This service logs no events.

## Setup

Requires [uv](https://docs.astral.sh/uv/). uv installs Python 3.12 if needed.

```sh
make install   # install dependencies from uv.lock
make test      # ruff check, ruff format check, pytest
make run       # start the service on port 8001
make run-app   # start the pricing app on port 8002
make simulate  # send simulated visitors through the running app
```

`make run` takes two settings:

- `PORT`: the port to listen on, 8001 by default (the Metrics API uses 8000).
- `EXPERIMENTS_FILE`: the experiments file, `experiments.yaml` by default.

```sh
make run PORT=8005 EXPERIMENTS_FILE=/path/to/experiments.yaml
```

`make run-app` takes four settings:

- `APP_PORT`: the port to listen on, 8002 by default.
- `ASSIGNMENT_URL`: where the service runs, `http://localhost:8001` by default.
- `EVENTS_DIR`: where the event files go, `data/landing` by default. To hand events to
  metrics-platform, point it at that repo's `data/landing`.
- `FLUSH_SECONDS`: how often buffered events are written, 5 by default.

```sh
make run-app APP_PORT=8003 ASSIGNMENT_URL=http://localhost:8001 EVENTS_DIR=../metrics-platform/data/landing
```

## The pricing app

`GET /pricing` shows a form with one button. The visitor ID is the `visitor_id` cookie; a visitor
without one gets a new UUID4 cookie (HttpOnly, one year). The app asks the service for the
visitor's variant of `pricing_button_text` (0.5 s timeout) and shows the button text for it:
`control` "Start trial", `try_it_free` "Try it free". On a 404, a 422, a timeout, a connection
error or a variant the app doesn't know, it shows `control`. The button has a
`data-variant` attribute with the variant shown.

What the app logs:

- Every `GET /pricing` that got a known variant from the service logs one `exposures` row
  (`pricing_button_text`, the variant, the visitor ID). When it falls back to `control`, it
  logs nothing.
- `POST /trial` (the button) logs one `conversions` row with `event_name` `trial_started` for
  the visitor, whatever variant they saw, and shows a "Trial started" page. A visitor without a
  cookie gets one, as on `/pricing`.

Events are flushed every `FLUSH_SECONDS` and once on shutdown (see Event files).

## Traffic simulator

There are no real visitors yet, so `make simulate` sends simulated ones through the running
app (start `make run` and `make run-app` first). Visitor `i` has the cookie `sim-<SEED>-<i>`,
opens `/pricing`, reads the variant from the button and starts a trial with a fixed
probability: 10% for `control`, 13% for `try_it_free`. With the 50/50 split the expected overall
trial rate is about 11.5%. It prints the visitors and trials per variant.

```sh
make simulate VISITORS=5000 SEED=7 APP_URL=http://localhost:8003
```

Settings: `VISITORS` (1000), `SEED` (42) and `APP_URL` (`http://localhost:8002`). The same
seed gives the same visitors, variants and trials. The rates are built in.

## API

```
GET /assign?experiment=pricing_button_text&visitor_id=visitor-5

{"experiment": "pricing_button_text", "visitor_id": "visitor-5", "variant": "control"}
```

`visitor_id` is the anonymous visitor ID that the app creates.

| Status | When |
|---|---|
| 200 | The visitor's variant |
| 404 | The experiment isn't in the experiments file |
| 422 | `experiment` or `visitor_id` is missing, empty or only whitespace |

**What the caller should do:** on a 404, a 422, or when the service is down, show `control`
and log no exposure. On a 200, log the exposure when the variant is rendered; this service
logs nothing.

The app calls the service from its server, so there is no CORS setup.

## Defining an experiment

Experiments live in `experiments.yaml`, which is read once at startup:

```yaml
experiments:
  - key: pricing_button_text
    description: Does "Try it free" get more trial starts than "Start trial"?
    variants:
      - name: control
        weight: 50
      - name: try_it_free
        weight: 50
```

The service doesn't start if the file is invalid. Each experiment needs:

- a unique `key`
- a variant named `control`
- unique variant names
- weights that are whole numbers from 0 to 100 and add up to 100 (`50.0` and `true` are
  rejected)

### Stopping an experiment

Remove it from `experiments.yaml` and restart the service. There is no status field.

### Changing an experiment

**Don't edit the variants, weights or their order of a live experiment.** That moves visitors
from one variant to another and spoils the results. Add a new experiment with a new key
instead. This rule isn't enforced by code.

## How assignment works

The service hashes the experiment key and visitor ID together:

```
bucket = int(sha256("<experiment>:<visitor_id>").hexdigest()[:8], 16) % 100
```

This gives a bucket from 0 to 99. Variants fill the buckets in file order by weight: with
`control` 50 and `try_it_free` 50, buckets 0-49 get `control` and 50-99 get `try_it_free`.

Nothing is stored, and the same visitor always lands in the same bucket, also after a restart.
Because the experiment key is part of the hash, each experiment splits visitors independently.

## Event files

The app writes its events as landing files in `metrics-platform`'s landing format, under
`EVENTS_DIR` (`data/landing` by default; point it at metrics-platform's `data/landing` to hand
events over):

```
<EVENTS_DIR>/exposures/event_date=2026-12-18/batch-0001.csv
<EVENTS_DIR>/conversions/event_date=2026-12-18/batch-0001.csv
```

Each file is a CSV with a header row. `event_date` is the UTC date of `event_time`.

| Table | Columns, in this order |
|---|---|
| `exposures` | `event_id`, `event_time`, `experiment`, `variant`, `visitor_id` |
| `conversions` | `event_id`, `event_time`, `visitor_id`, `event_name` |

`event_id` is a UUID4 and `event_time` is UTC, like `2026-12-18T10:00:00Z`.

Events are buffered in memory. Each flush writes one new batch per table and day, numbered one
above the highest batch already in that folder, and never changes an earlier batch. A file is
written as `.batch-NNNN.csv.tmp` and then renamed, so a reader never sees a partial file. When a
table has no batch for today (UTC), the flush also writes a header-only one, because
metrics-platform needs a landing file for every day of every daily table. Use one app process
per events directory.
