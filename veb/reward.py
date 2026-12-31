"""Pairwise utility on delivered edits. No editor name, plan, gate or rubric as input."""

import math

import numpy as np

from .common import BASE, read
from .editorial import EDIT
from .rhythm import NAMES
from .sequence import FIELDS, SYNC

SCHEMA = {"edit": EDIT, "sync": SYNC, "story": FIELDS, "visual": NAMES}


def contributions(features, model):
    parts = {}
    for name, block in model.items():
        if tuple(block["features"]) != SCHEMA[name]:
            raise ValueError("Incompatible reward features")
        x = np.array(features[name], float)
        if name == "edit":
            x = x - 1
        value = float(x @ block["coefficients"]) * block["factor"]
        # Bound distribution shift from open-world previews to talking graphics.
        parts[name] = max(-1, min(1, value)) if name == "visual" else value
    return parts


def preference(delta):
    return 1 / (1 + math.exp(-max(-35, min(35, delta))))


def judge(features, model=None):
    if model is None:
        model = read(BASE / "reward.json")
    parts = contributions(features, model)
    delta = sum(parts.values())
    return {
        "measurements": features,
        "contributions": parts,
        "utility": delta,
        "score": preference(3 + delta),
    }
