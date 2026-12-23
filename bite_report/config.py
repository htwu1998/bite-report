"""Read and check config/scoring.yml. dbt gets the same numbers as variables."""
import json

import yaml

from .paths import CONFIG

PARTS = ["wind", "swell_height", "swell_period", "tide", "water", "moon"]


def load(path=CONFIG) -> dict:
    c = yaml.safe_load(open(path, encoding="utf8"))
    problems = []
    if set(c["weights"]) != set(PARTS):
        problems.append(f"weights must be exactly {PARTS}")
    if abs(sum(c["weights"].values()) - 100) > 1e-9:
        problems.append(f"weights add up to {sum(c['weights'].values())}, not 100")
    for part in PARTS:
        curve = c["curves"].get(part) or []
        xs = [x for x, _ in curve]
        if len(curve) < 2 or xs != sorted(set(xs)):
            problems.append(f"curve for {part} needs two or more readings in rising order")
        if any(not 0 <= y <= 100 for _, y in curve):
            problems.append(f"curve for {part} has points outside 0 to 100")
    if problems:
        raise ValueError("scoring.yml: " + "; ".join(problems))
    return c


def dbt_vars() -> str:
    return json.dumps({"scoring": load()})
