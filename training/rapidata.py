"""Extract 5 Hz preview features for the seven single-output generator families."""

import argparse
import hashlib
import time
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path
from shutil import copyfileobj
from urllib.request import urlopen

import duckdb
import numpy as np
from PIL import Image, ImageSequence

from training.annotations import fetch
from veb.common import digest, write
from veb.rhythm import NAMES, describe, thumbnail

REV = "0bead99bda127232c0d1b07247cd17d878fce442"
FAMILIES = {
    "Sora 2 Pro",
    "Sora 2",
    "Kling 2.1 Master",
    "Veo 3.1",
    "Genmo Mochi 1",
    "Moonvalley Marey",
    "Seedance 1 Pro",
}


def candidates(root):
    root.mkdir(exist_ok=True, parents=True)
    path = fetch(
        root / "rap.parquet",
        f"https://huggingface.co/datasets/Rapidata/text-to-video-human-preferences-823k/resolve/{REV}/data/pairs/train.parquet",
        "37d0466a26a034632c50eec2342d6b873f94ac88c713b56cde33b2c6a106763d",
    )
    rows = (
        duckdb.read_parquet(str(path))
        .filter("criterion='preference'")
        .project(
            "prompt,chosen_model,rejected_model,chosen_video,rejected_video,chosen_votes,rejected_votes"
        )
    )
    pairs = []
    groups = {}
    for prompt, a, b, x, y, n, m in rows.fetchall():
        if a not in FAMILIES or b not in FAMILIES:
            continue
        group = hashlib.sha256(prompt.encode()).hexdigest()[:16]
        for url in (x, y):
            if (
                not url.startswith("https://assets.rapidata.ai/")
                or groups.setdefault(url, group) != group
            ):
                raise ValueError("Unexpected or cross-prompt media")
        pairs.append([group, x, y, n, m] if x < y else [group, y, x, m, n])
    return sorted(groups), sorted(pairs)


def process(root, url):
    path = root / (hashlib.sha256(url.encode()).hexdigest() + ".gif")
    if not path.exists():
        for attempt in range(3):
            try:
                temp = path.with_suffix(".part")
                with urlopen(url, timeout=45) as response, temp.open("wb") as handle:
                    copyfileobj(response, handle)
                temp.replace(path)
                break
            except OSError:
                if attempt == 2:
                    raise
                time.sleep(2**attempt)
    grid = []
    clock = 0
    with Image.open(path) as src:
        for frame in ImageSequence.Iterator(src):
            while len(grid) * 200 < clock + frame.info.get("duration", 100):
                grid.append(thumbnail(np.asarray(frame.convert("L"))))
            clock += frame.info.get("duration", 100)
    return {"source": digest(path), "x": describe(grid).round(8).tolist()}


def extract(root):
    urls, pairs = candidates(root)
    with ProcessPoolExecutor(max_workers=5) as pool:
        clips = dict(zip(urls, pool.map(partial(process, root), urls), strict=True))
    return {"revision": REV, "features": NAMES, "clips": clips, "pairs": pairs}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    write(args.output, extract(args.cache))
