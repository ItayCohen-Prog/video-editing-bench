"""Independent verifier timeline. No editor plan is read here."""

import wave
from dataclasses import dataclass

import numpy as np

from .common import SPF, read


@dataclass
class Cue:
    start: int
    end: int
    text: str
    pcm: np.ndarray


@dataclass
class Timeline:
    cues: list[Cue]
    frames: list[tuple[str, int]]
    rolls: dict
    insert: range


def expected(folder, case):
    media = read(folder / "bin.json")
    with wave.open(str(folder / "dialogue.wav")) as f:
        tape = np.frombuffer(f.readframes(f.getnframes()), "<i2").astype(float) / 32768
    brief = case["brief"]
    cues = []
    pos = 0
    starts = {}
    for i, (audio_id, video_id) in enumerate(case["key"]["pairs"]):
        if i:
            pos += brief["gap"]
        starts[pos + brief["picture_shift"] if i else 0] = video_id
        for j, p in enumerate(media["takes"][audio_id]):
            pos += j
            end = pos + p["end"] - p["start"]
            pcm = tape[p["start"] * SPF : p["end"] * SPF]
            cues.append(Cue(pos, end, p["text"], pcm))
            pos = end
    spec = brief["cutaway"]
    t = cues[(spec["beat"] - 1) * 2 + spec["phrase"] - 1].start
    insert = range(t, t + spec["frames"])
    frames = []
    rolls = media["rolls"]
    for k in range(pos):
        if k in starts:
            rid = starts[k]
            zero = k
        roll, offset = (case["key"]["insert"], k - t) if k in insert else (rid, k - zero)
        frame = rolls[roll]["in"] + offset
        if not 0 <= frame < 72:
            raise ValueError("Insufficient roll handles")
        frames.append((roll, frame))
    return Timeline(cues, frames, rolls, insert)
