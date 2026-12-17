"""Deterministic assignment of visitors to variants."""

import hashlib

from assignments.config import Experiment


def bucket(experiment_key: str, visitor_id: str) -> int:
    """Return the visitor's bucket for an experiment, from 0 to 99.

    Uses sha256, not the built-in hash(), which changes between restarts.
    """
    digest = hashlib.sha256(f"{experiment_key}:{visitor_id}".encode()).hexdigest()
    return int(digest[:8], 16) % 100


def assign(experiment: Experiment, visitor_id: str) -> str:
    """Return the name of the variant the visitor gets.

    Variants fill buckets 0 to 99 in file order by weight.
    """
    b = bucket(experiment.key, visitor_id)
    upper = 0
    for variant in experiment.variants:
        upper += variant.weight
        if b < upper:
            return variant.name
    raise AssertionError(f"weights of '{experiment.key}' don't cover bucket {b}")
