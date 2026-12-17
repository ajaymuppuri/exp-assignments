"""HTTP endpoint that returns a visitor's variant."""

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException

from assignments.assign import assign
from assignments.config import load_experiments


def create_app(experiments_path: str | Path) -> FastAPI:
    """Build the app, loading the experiments file once.

    Raises ConfigError if the file is invalid, so the service doesn't start.
    """
    experiments = load_experiments(experiments_path)
    app = FastAPI(title="exp-assignments")

    @app.get("/assign")
    def get_assignment(experiment: str | None = None, visitor_id: str | None = None) -> dict:
        # Check parameters before the lookup, so an empty parameter is 422 even for an
        # unknown experiment.
        for name, value in (("experiment", experiment), ("visitor_id", visitor_id)):
            if value is None or not value.strip():
                raise HTTPException(status_code=422, detail=f"'{name}' is missing or empty")

        found = experiments.get(experiment)
        if found is None:
            raise HTTPException(status_code=404, detail=f"unknown experiment '{experiment}'")

        return {
            "experiment": experiment,
            "visitor_id": visitor_id,
            "variant": assign(found, visitor_id),
        }

    return app


app = create_app(os.environ.get("EXPERIMENTS_FILE", "experiments.yaml"))
