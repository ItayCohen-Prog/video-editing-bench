"""Prepare fresh private media with local FFmpeg. Run from the source checkout."""

import argparse
import re
import subprocess
from pathlib import Path

import numpy as np

from veb.common import RATE, SPF, read


def transcode(source, opts):
    return subprocess.check_output(
        ["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-i", str(source), *opts]
    )


def prepare(root):
    if not (root / "SOURCES.md").read_text().strip():
        raise ValueError("Record sources and permission for each asset")
    stories = read(root / "stories.json")
    clips = {}
    plates = set()
    for name, story in stories.items():
        if not re.fullmatch("[a-z][a-z0-9-]{0,49}", name):
            raise ValueError("Invalid name")
        if not all(isinstance(n, int) and n > 0 for n in story["screens"]):
            raise ValueError("Use positive integers as recording IDs")
        plates.update(story["screens"])
        for index, (line, title, tag) in enumerate(story["takes"], 1):
            for j, phrase in enumerate(line.split("|"), 1):
                if phrase in clips:
                    raise ValueError(f"Use a distinct phrase for each recording: {phrase}")
                path = root / "voice" / f"{name}-{index}-{j}.wav"
                pcm = transcode(path, ["-vn", "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"])
                samples = np.frombuffer(pcm, "<i2")
                clips[phrase] = np.pad(samples, (0, -len(samples) % SPF))
    target = root / "assets"
    target.mkdir(exist_ok=False)
    np.savez_compressed(target / "speech.npz", **clips)
    for n in sorted(plates):
        transcode(
            root / "screen" / f"{n}.mp4",
            [
                "-an",
                "-frames:v",
                "200",
                "-vf",
                "fps=20,scale=480:322:force_original_aspect_ratio=increase,crop=480:322,setsar=1",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-threads",
                "2",
                "-crf",
                "17",
                "-map_metadata",
                "-1",
                str(target / f"{n}.mp4"),
            ],
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    prepare(parser.parse_args().root)
