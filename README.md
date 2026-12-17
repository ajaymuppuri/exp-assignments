# exp-assignments

The assignment service for experiments. It answers one question: which variant does this
visitor get? The same visitor always gets the same answer, and nothing is stored.

This repo is one of three. The app calls this service and logs exposures and conversions.
`metrics-platform` imports those events and computes the results. This service logs no events.

## Setup

Requires [uv](https://docs.astral.sh/uv/). uv installs Python 3.12 if needed.

```sh
make install   # install dependencies from uv.lock
make test      # ruff check, ruff format check, pytest
```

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
