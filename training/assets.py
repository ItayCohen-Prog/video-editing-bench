"""Rebuild compact source media. eSpeak NG runs only at asset creation time."""

import argparse
import ctypes as c
import json
import subprocess
from pathlib import Path

import espeakng_loader
import numpy as np

from training.data import HELD_OUT

BASE = Path(__file__).resolve().parents[1] / "veb"


def voices(stories, destination=BASE / "assets/speech.npz"):
    lib = espeakng_loader.load_library()
    sr = lib.espeak_Initialize(2, 0, espeakng_loader.get_data_path().encode(), 0)
    if sr <= 0 or lib.espeak_SetVoiceByName(b"en-us"):
        raise RuntimeError("eSpeak NG initialization failed")
    buffers = []

    @c.CFUNCTYPE(c.c_int, c.POINTER(c.c_short), c.c_int, c.c_void_p)
    def callback(wav, n, events):
        if wav and n:
            buffers.append(c.string_at(wav, n * 2))
        return 0

    lib.espeak_SetSynthCallback(callback)
    lib.espeak_SetParameter(1, 170, 0)
    clips = {}
    for story in stories.values():
        for line, _, _ in story["takes"]:
            for phrase in line.split("|"):
                buffers.clear()
                text = phrase.encode()
                if lib.espeak_Synth(text, len(text) + 1, 0, 1, 0, 1, None, None):
                    raise RuntimeError(phrase)
                raw = np.frombuffer(b"".join(buffers), np.int16).astype(float)
                active = np.flatnonzero(abs(raw) > 60)
                raw = raw[max(0, active[0] - sr // 50) : active[-1] + sr // 25]
                samples = np.interp(np.arange(0, len(raw), sr / 24000), np.arange(len(raw)), raw)
                clips[phrase] = np.pad(samples.astype("<i2"), (0, -len(samples) % 1200))
    np.savez_compressed(destination, **clips)


def plates(root):
    for n in HELD_OUT:
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                "-threads",
                "2",
                "-i",
                str(root / f"{n}/orig.mp4"),
                "-an",
                "-vf",
                "fps=20,scale=480:322,setsar=1",
                "-pix_fmt",
                "yuv420p",
                "-c:v",
                "libx264",
                "-threads",
                "2",
                "-crf",
                "17",
                "-map_metadata",
                "-1",
                str(BASE / f"assets/{n}.mp4"),
            ],
            check=True,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    voices(json.loads((BASE / "stories.json").read_text()))
    plates(args.root)
