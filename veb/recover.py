"""Unprivileged calibration policy. Use only the submitted signal and the bin."""

import math
import subprocess
import wave
from array import array


def recover(media, folder):
    with wave.open(str(folder / "dialogue.wav")) as f:
        samples = array("h", f.readframes(f.getnframes()))
    tone = [math.sin(2 * math.pi * t / 24) for t in range(1200)]

    def confidence(frame):
        offset = frame * 1200
        return sum(x * y for x, y in zip(samples[offset : offset + 1200], tone))

    slips = {}
    for name, phrases in media["takes"].items():
        estimate = phrases[0]["start"] - 4
        best = max(range(max(0, estimate - 4), estimate + 5), key=confidence)
        slips[name] = best - estimate
    lifts = {}
    for name in media["rolls"]:
        patch = subprocess.check_output(
            [
                "ffmpeg",
                "-v",
                "error",
                "-threads",
                "1",
                "-i",
                str(folder / f"{name}.mp4"),
                "-frames:v",
                "1",
                "-vf",
                "crop=16:16:0:0",
                "-pix_fmt",
                "yuv420p",
                "-f",
                "rawvideo",
                "-",
            ]
        )
        lifts[name] = 37 - round(sum(patch[:256]) / 256)
    return {"slips": slips, "lifts": lifts}
