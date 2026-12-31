"""How well does the editor reward recover intervention counts under conflicting evidence?"""

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path

import numpy as np

from training.joint import ROOT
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


def evaluate(rows, checks, model):
    all_pairs, conflicts = defaultdict(list), defaultdict(list)
    for name, table in rows.items():
        source = name.rsplit("-", 1)[0]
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
