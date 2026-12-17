from collections import Counter

import pytest

from assignments.assign import assign, bucket
from assignments.config import Experiment, Variant

KEY = "pricing_button_text"
VISITORS = ["visitor-5", "visitor-12", "visitor-1", "visitor-3"]


def experiment(control: int, try_it_free: int) -> Experiment:
    return Experiment(
        key=KEY,
        description="test",
        variants=(Variant("control", control), Variant("try_it_free", try_it_free)),
    )


# Hard-coded on purpose: if the hash changes, visitors switch variants.
@pytest.mark.parametrize(
    ("visitor_id", "expected_bucket", "expected_variant"),
    [
        ("visitor-5", 46, "control"),
        ("visitor-12", 11, "control"),
        ("visitor-1", 77, "try_it_free"),
        ("visitor-3", 99, "try_it_free"),
    ],
)
def test_known_buckets_and_variants(visitor_id, expected_bucket, expected_variant):
    assert bucket(KEY, visitor_id) == expected_bucket
    assert assign(experiment(50, 50), visitor_id) == expected_variant


def test_split_of_10000_visitors():
    exp = experiment(50, 50)
    counts = Counter(assign(exp, f"visitor-{i}") for i in range(1, 10001))
    assert counts == {"control": 4938, "try_it_free": 5062}


def test_weights_are_used():
    assert assign(experiment(10, 90), "visitor-12") == "try_it_free"


def test_zero_weight_variant_gets_nobody():
    exp = experiment(0, 100)
    assert [assign(exp, v) for v in VISITORS] == ["try_it_free"] * 4
