"""Rebuild the A/B motion corpus from the video-only track of HCB (CC BY 4.0)."""

import argparse
import csv
import hashlib
from pathlib import Path
from urllib.request import urlretrieve

import av
import numpy as np

from veb.common import digest, write
from veb.fidelity import luma
from veb.rhythm import NAMES, describe, thumbnail

REV = "f58da6ecd0694bebf104151402ed2558f1977053"
FAMILIES = {"idea": "123456", "mockup": "123465", "refinement": "512346"}


def family(prompt):
    *_, phase, n = prompt.split("_")
    return FAMILIES[phase][int(n) - 1]


def table(root, name):
    path = root / (name + ".csv")
    if not path.is_file():
        urlretrieve(
            f"https://huggingface.co/datasets/contralabs/HumanCreativityBenchmark/resolve/{REV}/{name}.csv",
            path,
        )
    with path.open() as f:
        return [r for r in csv.DictReader(f) if r["domain"] == "Ad Video"]


def extract(root):
    out = {"revision": REV, "features": NAMES, "clips": {}, "pairs": {}}
    (root / "hcb").mkdir(parents=True, exist_ok=True)
    for item in table(root, "model_outputs"):
        uid = item["content_id"]
        path = root / "hcb" / (uid + ".mp4")
        url = item["model_output"].replace("/upload/", "/upload/ac_none/") + ".mp4"
        if not path.exists():
            urlretrieve(url, path)
        grid = []
        with av.open(str(path)) as media:
            if media.streams.audio:
                raise ValueError("Expected only video")
            media.streams.video[0].codec_context.thread_count = 2
            for frame in media.decode(video=0):
                if frame.time + 1e-6 >= len(grid) / 5:
                    grid.append(thumbnail(luma(frame)))
        out["clips"][uid] = {
            "source": digest(path),
            "grid": hashlib.sha256(np.stack(grid).tobytes()).hexdigest(),
            "prompt": item["prompt_id"],
            "x": describe(grid).round(8).tolist(),
        }
    for vote in table(root, "pairwise_comparisons"):
        a, b = sorted([vote["content_id_left"], vote["content_id_right"]])
        i = vote["content_id_chosen"]
        if i not in (a, b) or any(out["clips"][k]["prompt"] != vote["prompt_id"] for k in (a, b)):
            raise ValueError("Unmatched choice")
        rec = out["pairs"].setdefault(
            a + ":" + b, {"group": family(vote["prompt_id"]), "votes": [0, 0]}
        )
        rec["votes"][int(i == b)] += 1
    if (
        len(out["clips"]) != 72
        or len(out["pairs"]) != 108
        or sum(sum(p["votes"]) for p in out["pairs"].values()) != 648
    ):
        raise ValueError("Incomplete HCB data")
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    write(args.output, extract(args.cache))
