"""Optional editor-side FFmpeg kit. Run python3 /kit/render.py plan.json."""

import itertools
import json
import math
import subprocess
import sys
import wave
from array import array
from pathlib import Path


def clock(frame):
    s, ms = divmod(frame * 50, 1000)
    return f"00:{s // 60:02}:{s % 60:02},{ms:03}"


def mix(pcm):
    # Peak-limit rare transients. Iterate to recover target RMS after limiting.
    gain = 1
    for _ in range(3):
        out = [round(min(28400, max(-28400, x * gain))) for x in pcm]
        gain *= 32768 * 10 ** (-21 / 20) / max(1, math.sqrt(sum(v * v for v in out) / len(out)))
    return array("h", out)


def render(plan, folder=Path("/input")):
    media = json.loads((folder / "bin.json").read_text())
    brief = json.loads((folder / "brief.json").read_text())
    with wave.open(str(folder / "dialogue.wav")) as wav:
        source = array("h", wav.readframes(wav.getnframes()))
    repair = plan.get("repair", {})
    for name, lift in repair.get("lifts", {}).items():
        media["rolls"][name]["lift"] = lift
    audio = array("h")
    cuts = []
    cues = []
    for i, (take, roll) in enumerate(plan["pairs"]):
        if i:
            transition = brief.get(
                "transitions", [{"gap": brief["gap"], "shift": brief["picture_shift"]}] * 4
            )[i - 1]
            audio.extend([0] * (1200 * transition["gap"]))
        cuts.append((len(audio) // 1200 + (transition["shift"] if i else 0), roll))
        for j, phrase in enumerate(media["takes"][take]):
            if j:
                audio.extend([0] * 1200)
            slip = repair.get("slips", {}).get(take, 0)
            pcm = source[1200 * (phrase["start"] + slip) : 1200 * (phrase["end"] + slip)]
            start = len(audio) // 1200
            audio.extend(mix(pcm))
            cues.append((start, len(audio) // 1200, phrase["text"]))
    Path("edit.srt").write_text(
        "".join(
            f"{n}\n{clock(a)} --> {clock(b)}\n{text}\n\n" for n, (a, b, text) in enumerate(cues, 1)
        )
    )
    with wave.open("mix.wav", "wb") as f:
        f.setparams((1, 2, 24000, 0, "NONE", ""))
        f.writeframes(audio.tobytes())

    duration = len(audio) // 1200
    # Split underlying footage on both sides of the insert. Preserve source time.
    ins = brief["cutaway"]
    at = cues[2 * ins["beat"] - 1][0]
    resume = at + ins["frames"]
    marks = sorted({p for p, _ in cuts} | {at, resume, duration})
    inputs = []
    filters = []
    for i, (a, b) in enumerate(itertools.pairwise(marks)):
        begin, roll = max((t, r) for t, r in cuts if t <= a)
        if at <= a < resume:
            begin, roll = at, plan["insert"]
        info = media["rolls"][roll]
        pos = info["in"] + a - begin
        inputs += ["-threads", "1", "-i", str(folder / f"{roll}.mp4")]
        filters.append(
            f"[{i}:v]trim=start_frame={pos}:end_frame={pos + b - a},"
            f"setpts=PTS-STARTPTS,lutyuv=y=val+{info['lift']}[v{i}]"
        )
    count = len(filters)
    filters.append("".join(f"[v{k}]" for k in range(count)) + f"concat=n={count}:v=1:a=0[v]")
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-filter_complex_threads",
            "1",
            *inputs,
            "-i",
            "mix.wav",
            "-filter_complex",
            ";".join(filters),
            "-map",
            "[v]",
            "-map",
            f"{count}:a",
            "-c:v",
            "libx264",
            "-threads",
            "2",
            "-preset",
            "veryfast",
            "-crf",
            "16",
            "-pix_fmt",
            "yuv420p",
            "-r",
            "20",
            "-c:a",
            "aac",
            "-b:a",
            "96k",
            "-movflags",
            "+faststart",
            "edit.mp4",
        ],
        check=True,
    )


if __name__ == "__main__":
    render(json.loads(Path(sys.argv[1]).read_text()))
