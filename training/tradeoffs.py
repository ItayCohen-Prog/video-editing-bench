"""Build a preregistered panel of competing complete edits, never synthetic votes."""

import argparse
import json
import random
import secrets
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from training.lab import export, intervene
from veb.common import BASE, SPF, digest, fingerprint, read, write
from veb.grade import grade
from veb.picture import reference
from veb.sound import parse_srt
from veb.suite import verify
from veb.timeline import expected

# Three comparisons per story, six per block. Fix the pair list before collecting ballots.
PAIRS = (
    ("rush", "sequence"),
    ("pause", "sub_delay"),
    ("opener", "word"),
    ("insert", "silence"),
    ("hold", "sub_delay"),
    ("delay", "omit"),
    ("sub_delay", "splice"),
    ("sequence", "omit"),
    ("pause", "rush"),
    ("word", "splice"),
    ("opener", "delay"),
    ("hold", "silence"),
    ("wrong_open", "sub_delay"),
    ("early_picture", "missing_qualifier"),
    ("wrong_ending", "choppy"),
    ("missing_qualifier", "rapid_text"),
    ("wrong_open", "drift"),
    ("wrong_ending", "half_cues"),
)


def make(args):
    root, folder, name, case, fault = args
    timeline = expected(root / case["story"], case)
    ref = reference(root / case["story"], timeline)
    frames, pcm, rows = intervene(timeline, ref, (fault,), name)
    cues = timeline.cues
    if fault == "wrong_open":
        n = cues[1].end
        frames[:n] = ref[-n:]
    if fault == "missing_qualifier":
        pcm[cues[6].start * SPF : cues[7].end * SPF] = 0
    if fault == "early_picture":
        frames = frames[4:] + [frames[-1]] * 4
    if fault == "wrong_ending":
        t = cues[8].start
        frames[t:] = ref[: len(ref) - t]
    if fault == "choppy":
        frames = [x if i % 3 == 0 else frames[i - i % 3] for i, x in enumerate(frames)]
    if fault == "rapid_text":
        for c in rows:
            c[1] = c[0] + 6
    if fault == "half_cues":
        rows = rows[::2]
    if fault == "drift":
        t = cues[4].start * SPF
        pcm[t:] = np.roll(pcm[t:], 5 * SPF)
    export(folder, frames, pcm, rows)
    result = grade(root / case["story"], case, folder)
    if "reward" not in result:
        raise ValueError("Unplayable candidate")
    return {
        "grade": result,
        "video": digest(folder / "edit.mp4"),
        "captions": digest(folder / "edit.srt"),
    }


def render(root, dest):
    manifest = verify(root)
    by_story = sorted({case["story"] for case in manifest["cases"].values()})
    if len(by_story) != 6:
        raise ValueError("Use the full clean public round")
    dest.mkdir(parents=True, exist_ok=False)
    specs = {}
    tasks = []
    for i, pair in enumerate(PAIRS):
        story = by_story[i % 6]
        name = story + ("-a" if (i + i // 6) % 2 == 0 else "-b")
        key = f"pair-{i + 1:02}"
        spec = specs[key] = {"story": story, "case": name, "faults": pair}
        spec["ids"] = [key + "-0", key + "-1"]
        for code, fault in zip(spec["ids"], pair, strict=True):
            tasks.append((root, dest / code, name, manifest["cases"][name], fault))
    with ProcessPoolExecutor(max_workers=3) as pool:
        clips = dict(zip([args[1].name for args in tasks], pool.map(make, tasks), strict=True))
    write(dest / "design.json", {"suite": manifest["id"], "pairs": specs, "clips": clips})


def ballot(root, dest, output, seed=None):
    import shutil

    manifest = verify(root)
    design = read(dest / "design.json")
    if manifest["id"] != design["suite"]:
        raise ValueError("Mismatched suite")
    rng = random.Random(seed if seed is not None else secrets.randbits(128))
    tasks = []
    mapping = {}
    public = output / "review"
    public.mkdir(parents=True, exist_ok=False)
    order = list(design["pairs"])
    rng.shuffle(order)
    sides = [0, 1] * (len(order) // 2)
    rng.shuffle(sides)
    for i, key in enumerate(order):
        pair = design["pairs"][key]
        item = {"brief": manifest["cases"][pair["case"]]["brief"], "clips": []}
        mapping[str(i)] = [key, sides[i]]
        for j in (sides[i], 1 - sides[i]):
            code = pair["ids"][j]
            src = dest / code
            record = design["clips"][code]
            if (
                digest(src / "edit.mp4") != record["video"]
                or digest(src / "edit.srt") != record["captions"]
            ):
                raise ValueError("Changed submission")
            movie = f"{i}-{len(item['clips'])}.mp4"
            shutil.copyfile(src / "edit.mp4", public / movie)
            item["clips"].append(
                {"movie": movie, "cues": parse_srt((src / "edit.srt").read_text())}
            )
        tasks.append(item)
    study = fingerprint(design)
    token = fingerprint([study, mapping])
    write(output / "key.json", {"study": study, "mapping": mapping, "token": token})
    data = json.dumps({"token": token, "tasks": tasks}).replace("<", "\\u003c")
    (public / "index.html").write_text(
        (BASE / "review.html").read_text().replace("/*PAYLOAD*/", data)
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("suite", type=Path)
    p.add_argument("renders", type=Path)
    p.add_argument("packet", type=Path)
    args = p.parse_args()
    if not args.renders.exists():
        render(args.suite, args.renders)
    ballot(args.suite, args.renders, args.packet)
