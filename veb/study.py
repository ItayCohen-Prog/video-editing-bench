"""Export blinded local comparisons. Fit a separate, opt-in calibration from returned ballots."""

import json
import random
import secrets
import shutil
from itertools import combinations

import numpy as np

from .common import BASE, digest, fingerprint, read, write
from .ranking import folds, sigmoid, stats
from .report import artifacts, board, evaluator
from .sound import parse_srt
from .suite import verify


def packet(root, first, second, dest, seed=None):
    rng = random.Random(seed if seed is not None else secrets.randbits(128))
    suite = verify(root)
    reports = [read(d / "run.json") for d in (first, second)]
    board(reports)
    if suite["id"] != reports[0]["suite"]:
        raise ValueError("Wrong suite")
    cases = list(reports[0]["cases"])
    rng.shuffle(cases)
    public = dest / "review"
    public.mkdir(parents=True, exist_ok=False)
    study = fingerprint(reports)
    key = {}
    tasks = []
    for i, name in enumerate(cases):
        rows = [r["trials"][name] for r in reports]
        if rows[0]["artifacts"] == rows[1]["artifacts"]:
            continue
        if not all(
            "edit.mp4" in row["artifacts"] and "editorial" in row["components"] for row in rows
        ):
            continue
        if any("reward" not in read(d / name / "grade.json") for d in (first, second)):
            continue
        order = rng.sample([0, 1], 2)
        item = {"brief": suite["cases"][name]["brief"], "clips": []}
        for side, index in zip("AB", order, strict=True):
            src = (first, second)[index] / name
            if (
                artifacts(src) != rows[index]["artifacts"]
                or digest(src / "grade.json") != rows[index]["evidence"]
            ):
                raise ValueError("Unverified render")
            movie = f"{i}-{side}.mp4"
            shutil.copyfile(src / "edit.mp4", public / movie)
            try:
                captions = parse_srt((src / "edit.srt").read_text(encoding="utf-8-sig"))
            except (OSError, ValueError):
                captions = []
            item["clips"].append({"movie": movie, "cues": captions})
        tasks.append(item)
        key[str(len(tasks) - 1)] = {
            "name": name,
            "order": order,
            "scores": [r["score"] for r in rows],
            "utility": [
                read(d / name / "grade.json")["reward"]["utility"] for d in (first, second)
            ],
            "story": rows[0]["story"],
            "judge": reports[0]["evaluator"],
        }
    if not tasks:
        raise ValueError("No distinct outputs")
    token = fingerprint([study, key])
    write(dest / "key.json", {"study": study, "token": token, "mapping": key})
    template = (BASE / "review.html").read_text()
    blob = json.dumps({"tasks": tasks, "token": token}).replace("<", "\\u003c")
    (public / "index.html").write_text(template.replace("/*PAYLOAD*/", blob))
    return len(tasks)


def extract(folders):
    by_case = {}
    scores = {}
    study = None
    items = {}
    tokens = set()
    if len({f.resolve() for f in folders}) != len(folders):
        raise ValueError("Repeated ballot folder")
    for folder in folders:
        key = read(folder / "key.json")
        ballot = read(folder / "votes.json")
        token = key["token"]
        if token in tokens or token != fingerprint([key["study"], key["mapping"]]):
            raise ValueError("Repeated or altered packet")
        tokens.add(token)
        if ballot["token"] != key["token"] or (study and study != key["study"]):
            raise ValueError("Ballot mismatch")
        study = key["study"]
        if len(ballot["votes"]) != len(key["mapping"]):
            raise ValueError("Incomplete ballot")
        for i, vote in enumerate(ballot["votes"]):
            item = key["mapping"][str(i)]
            scores[item["name"]] = item["scores"]
            items[item["name"]] = item
            value = None if vote == "tie" else item["order"][["A", "B"].index(vote)]
            by_case.setdefault(item["name"], []).append(value)
    return by_case, scores, items


def agreement(folders):
    by_case, scores, items = extract(folders)
    editorial = []
    decisions = []
    inter = []
    for name, votes in by_case.items():
        inter.extend(a == b for a, b in combinations(votes, 2))
        x, y = items[name]["utility"]
        if x != y:
            editorial.extend(v == int(y > x) for v in votes if v is not None)
        a, b = scores[name]
        if a != b:
            decisions.extend(v == int(b > a) for v in votes if v is not None)
    return {
        "ballots": len(folders),
        "cases": len(by_case),
        "decisive_comparisons": len(decisions),
        "human_ties": sum(v is None for votes in by_case.values() for v in votes),
        "editorial_only_agreement": sum(editorial) / len(editorial) if editorial else None,
        "score_agreement": sum(decisions) / len(decisions) if decisions else None,
        "pairwise_rater_agreement_including_ties": sum(inter) / len(inter) if inter else None,
    }


def calibrate(folders):
    """Estimate scale on blind votes, cross-validate by source, never update the default bundle."""
    by_case, _, items = extract(folders)
    observations = []
    for name, votes in by_case.items():
        item = items[name]
        if item["judge"] != evaluator():
            raise ValueError("Ballot judge differs from installed version")
        a, b = item["utility"]
        observations.extend((item["story"], a - b, int(v == 0)) for v in votes if v is not None)
    if len({r[0] for r in observations}) < 4:
        raise ValueError("At least four source stories with decisive votes are needed")
    groups, x, y = map(np.asarray, zip(*observations, strict=True))

    def fit(features, target):
        grid = np.linspace(0, 4, 401)
        z = features[:, None] * grid
        return float(grid[np.argmin((np.logaddexp(0, z) - target[:, None] * z).mean(0))])

    out = np.empty(len(y), float)
    for valid in folds(groups):
        out[valid] = sigmoid(x[valid] * fit(x[~valid], y[~valid]))
    return {
        "judge": evaluator(),
        "scale": fit(x, y),
        "human": agreement(folders),
        "out_of_fold": stats(y, out, groups),
        "uncalibrated": stats(y, sigmoid(x), groups),
    }


def compare(first, second, case, calibration=None):
    reports = [read(d / "run.json") for d in (first, second)]
    board(reports)
    if reports[0]["evaluator"] != evaluator():
        raise ValueError("Regrade both runs before comparing")
    values = []
    for folder, report in zip((first, second), reports, strict=True):
        path = folder / case / "grade.json"
        if digest(path) != report["trials"][case]["evidence"]:
            raise ValueError("Grade drift")
        grade = read(path)
        if "reward" not in grade:
            raise ValueError("Requires two valid exports")
        values.append(grade["reward"])
    a, b = values
    delta = a["utility"] - b["utility"]
    result = {
        "utility_difference": delta,
        "by_head": {k: v - b["contributions"][k] for k, v in a["contributions"].items()},
    }
    if calibration:
        card = read(calibration)
        if card["judge"] != evaluator():
            raise ValueError("Calibration from a different evaluator")
        result["p_first_given_decisive_vote"] = float(sigmoid(delta * card["scale"]))
    return result
