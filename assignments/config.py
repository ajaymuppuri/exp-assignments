"""Load and check experiment definitions from a YAML file."""

from dataclasses import dataclass
from pathlib import Path

import yaml


class ConfigError(ValueError):
    """The experiments file is invalid."""


@dataclass(frozen=True)
class Variant:
    name: str
    weight: int


@dataclass(frozen=True)
class Experiment:
    key: str
    description: str
    variants: tuple[Variant, ...]


def load_experiments(path: str | Path) -> dict[str, Experiment]:
    """Load experiments from a YAML file, keyed by experiment key, in file order.

    Raises ConfigError naming the experiment and the problem if the file is invalid.
    """
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f)

    if not isinstance(data, dict) or not isinstance(data.get("experiments"), list):
        raise ConfigError(f"{path}: expected a top-level 'experiments' list")

    experiments: dict[str, Experiment] = {}
    for index, raw in enumerate(data["experiments"]):
        experiment = _parse_experiment(raw, index)
        if experiment.key in experiments:
            raise ConfigError(f"experiment '{experiment.key}': duplicate key")
        experiments[experiment.key] = experiment
    return experiments


def _parse_experiment(raw: object, index: int) -> Experiment:
    if not isinstance(raw, dict):
        raise ConfigError(f"experiment #{index + 1}: expected a mapping")

    key = raw.get("key")
    if not isinstance(key, str) or not key.strip():
        raise ConfigError(f"experiment #{index + 1}: 'key' must be a non-empty string")

    description = raw.get("description", "")
    if not isinstance(description, str):
        raise ConfigError(f"experiment '{key}': 'description' must be a string")

    raw_variants = raw.get("variants")
    if not isinstance(raw_variants, list) or not raw_variants:
        raise ConfigError(f"experiment '{key}': 'variants' must be a non-empty list")

    variants: list[Variant] = []
    names: set[str] = set()
    for raw_variant in raw_variants:
        variant = _parse_variant(raw_variant, key)
        if variant.name in names:
            raise ConfigError(f"experiment '{key}': duplicate variant name '{variant.name}'")
        names.add(variant.name)
        variants.append(variant)

    if "control" not in names:
        raise ConfigError(f"experiment '{key}': no variant named 'control'")

    total = sum(v.weight for v in variants)
    if total != 100:
        raise ConfigError(f"experiment '{key}': weights add up to {total}, not 100")

    return Experiment(key=key, description=description, variants=tuple(variants))


def _parse_variant(raw: object, key: str) -> Variant:
    if not isinstance(raw, dict):
        raise ConfigError(f"experiment '{key}': each variant must be a mapping")

    name = raw.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ConfigError(f"experiment '{key}': variant 'name' must be a non-empty string")

    weight = raw.get("weight")
    # bool is a subclass of int, so reject it explicitly; floats such as 50.0 are rejected too.
    if type(weight) is not int or not 0 <= weight <= 100:
        raise ConfigError(
            f"experiment '{key}': variant '{name}' weight must be a whole number "
            f"from 0 to 100, got {weight!r}"
        )
    return Variant(name=name, weight=weight)
