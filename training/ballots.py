"""Ballot audit for the fixed and actively sampled whole-edit panels."""

import argparse
import json
from itertools import combinations
from pathlib import Path

import numpy as np

from training.contrast import Neighbors, deterministic
from training.joint import ROOT
from veb.common import BASE, digest, fingerprint, read, write
from veb.grade import grade
from veb.ranking import sigmoid, stats
from veb.report import evaluator
from veb.reward import judge
from veb.sound import parse_srt
from veb.suite import verify


def margins(left, right, neighbors=None):
    if neighbors is None:
        neighbors = Neighbors(read(ROOT / "development.json"))
    mean_weight = np.mean(read(BASE / "reward.json")["edit"]["coefficients"])

    def values(row):
        features = row["reward"]["measurements"]
        parts = judge(features)["contributions"]
        others = sum(value for k, value in parts.items() if k != "edit")
        equal = sum(features["edit"])
        checks = deterministic(row["components"])
        return {
            "learned": sum(parts.values()),
            "unit_residual": others + equal,
            "unit_sum": equal,
            "matched_norm": others + equal * mean_weight,
            **neighbors(features["edit"]),
            "checks": checks / 78,
            "fidelity": row["components"]["fidelity"],
        }

    a, b = values(left), values(right)
    return {k: float(v - b[k]) for k, v in a.items()}


def registry(design):
    result = {}
    neighbors = Neighbors(read(ROOT / "development.json"))
    for name, pair in design["pairs"].items():
        clips = [design["clips"][uid] for uid in pair["ids"]]
        left, right = [c["grade"] for c in clips]
        d = np.subtract(
            left["reward"]["measurements"]["edit"], right["reward"]["measurements"]["edit"]
        )
        result[name] = {
            "story": pair["story"],
            "stratum": pair["stratum"],
            "case": pair["case"],
            "ids": pair["ids"],
            "media": [[c["video"], c["captions"]] for c in clips],
            "conflict": bool(d.min() < 0 < d.max()),
            "margins": margins(left, right, neighbors),
        }
    return result


def remeasure(root, suite, design):
    """Freeze stimuli, not a provisional score. Always measure with the installed evaluator."""
    dataset = verify(suite)
    if dataset["id"] != design["suite"]:
        raise ValueError("Suite drift")
    clips = {}
    for pair in design["pairs"].values():
        case = dataset["cases"][pair["case"]]
        for uid in pair["ids"]:
            original = design["clips"][uid]
            for file, key in (("edit.mp4", "video"), ("edit.srt", "captions")):
                if digest(root / uid / file) != original[key]:
                    raise ValueError("Candidate drift")
            clips[uid] = {**original, "grade": grade(suite / case["story"], case, root / uid)}
    return {**design, "clips": clips}


def record(packet, code):
    """Transcribe the final code for this specific packet, if returned in lieu of JSON."""
    key = read(packet / "key.json")
    letters = "".join(code.split()).upper()
    if not letters or set(letters) - set("ABT") or len(letters) != len(key["mapping"]):
        raise ValueError("Expected exactly one A, B or T per comparison")
    votes = ["tie" if s == "T" else s for s in letters]
    with (packet / "votes.json").open("x") as f:
        json.dump({"token": key["token"], "votes": votes}, f)


def collect(root, folders, suite):
    design = read(root / "design.json")
    briefs = read(suite / "suite.json")["cases"]
    tokens = set()
    panel = registry(remeasure(root, suite, design))
    for item in panel.values():
        item["choices"] = []
    for dest in folders:
        key = read(dest / "key.json")
        raw = read(dest / "votes.json")
        mapping = key["mapping"]
        study = fingerprint(design)
        token = fingerprint([study, mapping])
        if (
            key["study"] != study
            or key["token"] != token
            or raw["token"] != token
            or token in tokens
            or len(raw["votes"]) != len(panel)
            or sorted(name for name, _ in mapping.values()) != sorted(panel)
        ):
            raise ValueError("Mismatched, repeated or incomplete ballot")
        tokens.add(token)
        html = (dest / "review/index.html").read_text()
        body = html.split("const {tasks,token}=", 1)[1].split(";\nconst $", 1)[0]
        content = json.loads(body)
        if content["token"] != token or len(content["tasks"]) != len(panel):
            raise ValueError("Viewer packet drift")
        for i, vote in enumerate(raw["votes"]):
            name, flip = mapping[str(i)]
            if flip not in (0, 1) or vote not in ("A", "B", "tie"):
                raise ValueError("Invalid ballot response")
            if content["tasks"][i]["brief"] != briefs[panel[name]["case"]]["brief"]:
                raise ValueError("Brief changed")
            for j, side in enumerate((flip, 1 - flip)):
                screen = content["tasks"][i]["clips"][j]
                cues = parse_srt((root / panel[name]["ids"][side] / "edit.srt").read_text())
                if screen["movie"] != f"{i}-{j}.mp4" or screen["cues"] != [list(c) for c in cues]:
                    raise ValueError("Sidecar or order changed")
                if digest(dest / f"review/{i}-{j}.mp4") != panel[name]["media"][side][0]:
                    raise ValueError("Review media changed")
            choice = "tie" if vote == "tie" else "AB"["AB".index(vote) ^ flip]
            panel[name]["choices"].append(choice)
    return panel


def scale(x, y):
    # Monotone temperature on the complete utility difference, no intercept.
    grid = np.linspace(0, 4, 401) / max(1e-6, np.sqrt(np.mean(x * x))) if np.any(x) else np.zeros(1)
    z = x[:, None] * grid
    return float(grid[np.argmin((np.logaddexp(0, z) - y[:, None] * z).mean(0))])


def analysis(panel):
    ballots = [(row, vote) for row in panel.values() for vote in row["choices"]]
    pairs = [a == b for row in panel.values() for a, b in combinations(row["choices"], 2)]
    decisions = [(row, v) for row, v in ballots if v != "tie"]
    groups = np.array([row["story"] for row, v in decisions])
    if len(set(groups)) < 4:
        raise ValueError("Insufficient decisive story groups for out-of-fold evaluation")
    conditions = np.array([row["stratum"] for row, v in decisions])
    y = np.array([int(v == "A") for row, v in decisions])
    result = {
        "votes": len(ballots),
        "ties": len(ballots) - len(decisions),
        "agreement_between_raters": float(np.mean(pairs)) if pairs else None,
        "stories": len(set(groups)),
        "raters": len(ballots) // len(panel),
        "models": {},
    }
    for name in decisions[0][0]["margins"]:
        x = np.array([row["margins"][name] for row, v in decisions])
        p = np.empty(len(x))
        folds = {}
        for group in sorted(set(groups)):
            mask = groups == group
            factor = scale(x[~mask], y[~mask])
            p[mask] = sigmoid(x[mask] * factor)
            folds[str(group)] = factor
        row = {"deployment_scale": scale(x, y), "fold_scales": folds}
        for kind in ("fixed", "disagreement", "all"):
            mask = (conditions == kind) if kind != "all" else np.ones(len(groups), bool)
            if not mask.any():
                continue
            raw = np.where(x[mask] == 0, 0.5, ((x[mask] > 0) == y[mask]).astype(float))
            source = groups[mask]
            ix = [np.flatnonzero(source == s) for s in sorted(set(source))]
            sampled = np.random.default_rng(9373).integers(len(ix), size=(5000, len(ix)))
            correct = np.array([raw[ids].sum() for ids in ix])
            sizes = np.array(list(map(len, ix)))
            draws = correct[sampled].sum(1) / sizes[sampled].sum(1)
            row[kind] = {
                "source_bootstrap_95": np.quantile(draws, [0.025, 0.975]).tolist(),
                "n": int(mask.sum()),
                "raw_agreement": float(raw.mean()),
                "held_out": stats(y[mask], p[mask], groups[mask]),
            }
        result["models"][name] = row
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", type=Path)
    parser.add_argument("renders", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("raters", type=Path, nargs="*")
    parser.add_argument("--record", action="store_true", help="Read one returned code from stdin")
    parser.add_argument("--design", action="store_true", help="Freeze unlabelled margins only")
    args = parser.parse_args()
    if args.design == bool(args.raters) or (args.record and len(args.raters) != 1):
        parser.error("Supply --design alone or ballot folders. --record needs one folder.")
    if args.record:
        record(args.raters[0], input("Returned code > "))
    panel = collect(args.renders, args.raters, args.suite)
    if args.design:
        write(args.output, {"judge": evaluator(), "comparisons": panel})
        raise SystemExit(0)
    metrics = analysis(panel)
    write(
        args.output,
        {
            "judge": evaluator(),
            "scale": metrics["models"]["learned"]["deployment_scale"],
            "metrics": metrics,
            "comparisons": panel,
        },
    )
