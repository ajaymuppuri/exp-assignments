from pathlib import Path

import pytest

from assignments.config import ConfigError, Variant, load_experiments

REPO_ROOT = Path(__file__).resolve().parent.parent

EXAMPLE = """\
experiments:
  - key: pricing_button_text
    description: Does "Try it free" get more trial starts than "Start trial"?
    variants:
      - name: control
        weight: 50
      - name: try_it_free
        weight: 50
"""


def write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "experiments.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def one_experiment(variants: str, key: str = "pricing_button_text") -> str:
    return f"experiments:\n  - key: {key}\n    description: test\n    variants:\n{variants}"


def variants(*pairs: tuple[str, str]) -> str:
    return "".join(f"      - name: {name}\n        weight: {weight}\n" for name, weight in pairs)


def test_example_loads(tmp_path):
    experiments = load_experiments(write(tmp_path, EXAMPLE))

    assert list(experiments) == ["pricing_button_text"]
    experiment = experiments["pricing_button_text"]
    assert experiment.description == 'Does "Try it free" get more trial starts than "Start trial"?'
    assert experiment.variants == (Variant("control", 50), Variant("try_it_free", 50))


def test_duplicate_key_rejected(tmp_path):
    text = EXAMPLE + EXAMPLE.removeprefix("experiments:\n")
    with pytest.raises(ConfigError, match="pricing_button_text.*duplicate key"):
        load_experiments(write(tmp_path, text))


@pytest.mark.parametrize(
    ("pairs", "problem"),
    [
        ((("a", "50"), ("b", "50")), "no variant named 'control'"),
        ((("control", "50"), ("b", "40")), "add up to 90"),
        ((("control", "150"), ("b", "-50")), "whole number from 0 to 100"),
        ((("control", "50.5"), ("b", "49.5")), "whole number from 0 to 100"),
        ((("control", "50.0"), ("b", "50.0")), "whole number from 0 to 100"),
        ((("control", "true"), ("b", "99")), "whole number from 0 to 100"),
        ((("control", "50"), ("control", "50")), "duplicate variant name 'control'"),
    ],
    ids=[
        "no-control",
        "total-90",
        "out-of-range",
        "fractional",
        "float-whole",
        "bool",
        "duplicate-variant",
    ],
)
def test_invalid_experiment_rejected(tmp_path, pairs, problem):
    path = write(tmp_path, one_experiment(variants(*pairs)))
    with pytest.raises(ConfigError, match=f"experiment 'pricing_button_text'.*{problem}"):
        load_experiments(path)


def test_repo_experiments_file_loads():
    experiments = load_experiments(REPO_ROOT / "experiments.yaml")
    assert "pricing_button_text" in experiments
