"""Deterministic editors restricted to the public brief and media."""

import itertools
import json
import re
import sys
from pathlib import Path

from render import render

STOP = {
    "a",
    "an",
    "and",
    "about",
    "the",
    "it",
    "is",
    "you",
    "to",
    "on",
    "for",
    "of",
    "in",
    "at",
    "with",
    "by",
    "your",
    "each",
    "can",
    "one",
    "before",
}


def tokens(text):
    return {w.rstrip("s") for w in re.findall("[a-z]+", text.lower()) if w not in STOP}


def similarity(a, b):
    words = tokens(a)
    target = tokens(b)
    return len(words & target) / max(len(target | words), 1)


def assign(notes, choices, global_search):
    scores = [{name: similarity(note, text) for name, text in choices.items()} for note in notes]
    if global_search:
        return max(
            itertools.permutations(choices, len(notes)),
            key=lambda names: sum(row[name] for row, name in zip(scores, names)),
        )
    answer = []
    for row in scores:
        answer.append(max((name for name in row if name not in answer), key=row.get))
    return answer


def decide(mode, brief, media):
    takes = {k: " ".join(c["text"] for c in phrases) for k, phrases in media["takes"].items()}
    rolls = {k: v["title"] + " " + v["tag"] for k, v in media["rolls"].items()}
    notes = brief["notes"]
    if mode == "assembly":
        audio = list(takes)[:5]
        video = list(rolls)[:5]
    else:
        search = mode in {"matching", "signal"}
        audio = assign(notes, takes, search)
        targets = (
            [note + " " + takes[name] for note, name in zip(notes, audio)] if search else notes
        )
        video = assign(targets, rolls, search)
    insert = next(k for k, v in media["rolls"].items() if v["title"] == brief["cutaway"]["title"])
    return {"pairs": list(zip(audio, video)), "insert": insert}


if __name__ == "__main__":
    plan = decide(
        sys.argv[1],
        json.loads(Path("/input/brief.json").read_text()),
        json.loads(Path("/input/bin.json").read_text()),
    )
    if sys.argv[1] == "signal" and "repair" in json.loads(Path("/input/brief.json").read_text()):
        from recover import recover

        plan["repair"] = recover(json.loads(Path("/input/bin.json").read_text()), Path("/input"))
    Path("plan.json").write_text(json.dumps(plan))
    render(plan)
