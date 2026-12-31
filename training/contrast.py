"""How well does the editor reward recover intervention counts under conflicting evidence?"""

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path

import numpy as np

from training.joint import ROOT, pairs
from veb.common import BASE, digest, read, write
from veb.grade import WEIGHTS, grade
from veb.reward import contributions
from veb.suite import verify


def deterministic(components):
    return sum(components[k] * w for k, w in WEIGHTS.items() if k not in ("editorial", "fidelity"))


def measure_case(args):
    root, folder, case, rows = args
    evidence = {}
    for key, row in rows.items():
        path = folder / key
        output = grade(root / case["story"], case, path)
        signal = output["reward"]["measurements"]
        if any(signal[k] != row[k] for k in ("edit", "story", "sync", "visual")):
            raise ValueError(f"Extracted features differ for {path}")
        evidence[key] = {
            "checks": deterministic(output["components"]),
            "media": [digest(path / name) for name in ("edit.mp4", "edit.srt")],
        }
    return evidence


def measure(root, exports):
    cases = verify(root)["cases"]
    rows = read(ROOT / "test.json")
    todo = [(root, exports / key, cases[key], value) for key, value in rows.items()]
    with ProcessPoolExecutor(max_workers=3) as pool:
        return dict(zip(rows, pool.map(measure_case, todo), strict=True))


def comparisons(table):
    for single, double in product(table, repeat=2):
        if "+" in single or single == "control" or "+" not in double:
            continue
        if single not in double.split("+"):
            yield single, double


def summarize(observations):
    # One row per source, pooling both briefs and all shared-candidate comparisons.
    names = sorted(observations)
    n = np.array([len(observations[k]) for k in names])
    draws = np.random.default_rng(4216).integers(len(n), size=(5000, len(n)))
    report = {}

    def total(key):
        return np.array([sum(obs[key] for obs in observations[k]) for k in names])

    reference = total("learned")[draws].sum(1) / n[draws].sum(1)
    for key in observations[names[0]][0]:
        wins = total(key)
        acc = wins[draws].sum(1) / n[draws].sum(1)
        report[key] = {
            "agreement": float(wins.sum() / n.sum()),
            "by_source": dict(zip(names, (wins / n).tolist(), strict=True)),
            "paired_gain_95": np.quantile(reference - acc, [0.025, 0.975]).tolist(),
        }
    return {"pairs": int(n.sum()), "models": report}


class Neighbors:
    """Predict local development win rate without using case IDs or fault names."""

    def __init__(self, training):
        rows = [v for table in training.values() for v in table.values()]
        # pairs() returns references to the same dictionaries. Keep identical vectors
        # as distinct examples, since even identical outputs may have different labels.
        index = {id(row): i for i, row in enumerate(rows)}
        tally = np.zeros((len(rows), 2))
        for _, _, winner, loser in pairs(training):
            tally[index[id(winner)], 0] += 1
            tally[index[id(loser)], 1] += 1
        self.points = np.array([v["edit"] for v in rows])
        self.rates = tally[:, 0] / tally.sum(1)
        self.std = np.maximum(self.points.std(0), 1e-7)

    def __call__(self, vector):
        distance = np.sum((self.points - vector) ** 2, axis=1)
        order = np.argsort(distance, kind="stable")[:3]
        return {"knn1": self.rates[order[0]], "knn3": self.rates[order].mean()}


def sensitivity(challenge, neighbors):
    scores = defaultdict(list)
    for _, fault, left, right in pairs(challenge):
        if fault == "hold":
            continue
        a, b = neighbors(left["edit"]), neighbors(right["edit"])
        for k, v in a.items():
            scores[k].append(0.5 if v == b[k] else float(v > b[k]))
    return {k: float(np.mean(x)) for k, x in scores.items()}


def evaluate(rows, checks, model):
    train = read(ROOT / "development.json")
    if {n.rsplit("-", 1)[0] for n in rows} & {n.rsplit("-", 1)[0] for n in train}:
        raise ValueError("Training source overlaps evaluation")
    neighbors = Neighbors(train)
    normalized = 1 / neighbors.std
    normalized *= sum(model["edit"]["coefficients"]) / normalized.sum()
    all_pairs, conflicts = defaultdict(list), defaultdict(list)
    for name, table in rows.items():
        source = name.rsplit("-", 1)[0]
        estimates = {k: neighbors(row["edit"]) for k, row in table.items()}
        for a, b in comparisons(table):
            u, v = checks[name][a], checks[name][b]
            if u["media"] == v["media"]:
                raise ValueError("Identical candidates")
            left, right = table[a], table[b]
            dx = np.subtract(left["edit"], right["edit"])
            x, y = contributions(left, model), contributions(right, model)
            outside = sum(x[k] - y[k] for k in x if k != "edit")
            margins = {
                "learned": outside + x["edit"] - y["edit"],
                "unit_residual": outside + dx.sum(),
                "matched_norm": outside + dx.sum() * np.mean(model["edit"]["coefficients"]),
                "unit_sum": dx.sum(),
                "standardized": outside + normalized @ dx,
                **{k: x - estimates[b][k] for k, x in estimates[a].items()},
                "no_residual": outside,
                "checks": u["checks"] - v["checks"],
                "edge_loss": right["edge"] - left["edge"],
            }
            score = {k: 0.5 if abs(z) < 1e-8 else float(z > 0) for k, z in margins.items()}
            all_pairs[source].append(score)
            if dx.min() < 0 < dx.max():
                conflicts[source].append(score)
    return {"all": summarize(all_pairs), "conflicts": summarize(conflicts)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--measure", nargs=2, type=Path, metavar=("SUITE", "TEST_EXPORTS"))
    args = parser.parse_args()
    if args.measure:
        write(ROOT / "checks.json", measure(*args.measure))
    write(
        ROOT / "contrast.json",
        evaluate(read(ROOT / "test.json"), read(ROOT / "checks.json"), read(BASE / "reward.json")),
    )

    reserve = read(ROOT / "transfer.json")
    results = evaluate(reserve, reserve, read(BASE / "reward.json"))
    results["challenge"] = sensitivity(
        read(ROOT / "challenge.json"), Neighbors(read(ROOT / "development.json"))
    )
    write(ROOT / "generalization.json", results)
