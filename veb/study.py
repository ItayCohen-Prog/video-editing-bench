"""Export blinded local comparisons. Ballots are separate from model fitting."""

import json
import random
import secrets
import shutil
from itertools import combinations

from .common import BASE, digest, fingerprint, read, write
from .report import artifacts, board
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
            captions = parse_srt((src / "edit.srt").read_text(encoding="utf-8-sig"))
            item["clips"].append({"movie": movie, "cues": captions})
        tasks.append(item)
        key[str(len(tasks) - 1)] = {
            "name": name,
            "order": order,
            "scores": [r["score"] for r in rows],
        }
    if not tasks:
        raise ValueError("No distinct outputs")
    token = fingerprint([study, key])
    write(dest / "key.json", {"study": study, "token": token, "mapping": key})
    template = (BASE / "review.html").read_text()
    blob = json.dumps({"tasks": tasks, "token": token}).replace("<", "\\u003c")
    (public / "index.html").write_text(template.replace("/*PAYLOAD*/", blob))
    return len(tasks)


def agreement(folders):
    by_case = {}
    scores = {}
    study = None
    if len(set(f.resolve() for f in folders)) != len(folders):
        raise ValueError("Repeated ballot folder")
    for folder in folders:
        key = read(folder / "key.json")
        ballot = read(folder / "votes.json")
        if ballot["token"] != key["token"] or (study and study != key["study"]):
            raise ValueError("Ballot mismatch")
        study = key["study"]
        if len(ballot["votes"]) != len(key["mapping"]):
            raise ValueError("Incomplete ballot")
        for i, vote in enumerate(ballot["votes"]):
            item = key["mapping"][str(i)]
            scores[item["name"]] = item["scores"]
            value = None if vote == "tie" else item["order"][["A", "B"].index(vote)]
            by_case.setdefault(item["name"], []).append(value)
    decisions = []
    inter = []
    for name, votes in by_case.items():
        inter.extend(a == b for a, b in combinations(votes, 2))
        a, b = scores[name]
        if a != b:
            decisions.extend(v == int(b > a) for v in votes if v is not None)
    return {
        "ballots": len(folders),
        "cases": len(by_case),
        "decisive_comparisons": len(decisions),
        "human_ties": sum(v is None for votes in by_case.values() for v in votes),
        "score_agreement": sum(decisions) / len(decisions) if decisions else None,
        "pairwise_rater_agreement_including_ties": sum(inter) / len(inter) if inter else None,
    }
