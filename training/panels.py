"""Fit and audit independent heads using licensed human data."""

from itertools import combinations
from pathlib import Path

import numpy as np

from veb.common import BASE, read, write
from veb.ranking import assess, inter_rater
from veb.rhythm import NAMES
from veb.sequence import FIELDS, SYNC, delay

ROOT = Path(__file__).parent


def visual():
    data = read(ROOT / "rapidata.json")
    x, groups, votes = [], [], []
    for group, a, b, n, m in data["pairs"]:
        x.append(np.array(data["clips"][a]["x"]) - data["clips"][b]["x"])
        groups.append(group)
        votes.append([n, m])
    return vote_model(x, groups, votes)


def adverts():
    data = read(ROOT / "adverts.json")
    x, groups, votes = [], [], []
    for pair, item in data["pairs"].items():
        a, b = pair.split(":")
        x.append(np.array(data["clips"][a]["x"]) - data["clips"][b]["x"])
        groups.append(item["group"])
        votes.append(item["votes"])
    return vote_model(x, groups, votes)


def vote_model(x, groups, votes):
    target = [a / (a + b) for a, b in votes]
    weights = np.sum(votes, axis=1)
    y = np.concatenate([[1] * a + [0] * b for a, b in votes])
    model, metrics = assess(
        np.repeat(x, weights, axis=0),
        y,
        np.repeat(groups, weights),
        NAMES,
        {
            "sharpness": ["detail"],
            "motion": ["motion"],
            "spatial": NAMES[:4],
            "temporal": NAMES[4:],
            "cuts": ["cut_rate"],
        },
        counts=weights,
    )
    return model, {
        "pairs": len(votes),
        "votes": int(np.sum(votes)),
        "groups": len(set(groups)),
        "rater_agreement": inter_rater(votes),
        "tied_pairs": target.count(0.5),
        "models": metrics,
    }


def story():
    table = np.array(read(ROOT / "support.json"))
    x, groups = table[:, 1:], table[:, 0].astype(int)
    model, metrics = assess(
        x,
        np.ones(len(x)),
        groups,
        FIELDS,
        {
            "overlap": ["support"],
            "runtime": ["runtime"],
            "order_only": ["sequence"],
            "no_opening": [k for k in FIELDS if k != "opener"],
            "no_pacing": FIELDS[:6],
            "no_content": FIELDS[6:],
        },
    )
    return model, {"pairs": len(x), "sources": len(set(groups)), "models": metrics}


def sync():
    x, groups = [], []
    ties = 0
    for i, record in enumerate(read(ROOT / "offsets.json")):
        for (a, sa), (b, sb) in combinations(record.items(), 2):
            if sa == sb:
                ties += 1
            else:
                groups.append(i)
                x.append((delay(float(a)) - delay(float(b))) * np.sign(sa - sb))
    model, metrics = assess(
        x,
        np.ones(len(x)),
        groups,
        SYNC,
        {
            "magnitude": ["absolute"],
            "threshold": ["threshold"],
            "no_direction": ["absolute", "threshold", "severe"],
        },
    )
    return model, {"pairs": len(x), "ties": ties, "sources": len(set(groups)), "models": metrics}


if __name__ == "__main__":
    panels = {"visual": visual(), "adverts": adverts(), "story": story(), "sync": sync()}
    write(BASE / "panels.json", {k: v[0] for k, v in panels.items()})
    write(ROOT / "panels.json", {k: v[1] for k, v in panels.items()})
