"""Turn saved local runs into public results. No prompts, credentials or raw logs."""

import argparse
import json
import shutil
from pathlib import Path

from veb.common import digest, read, write
from veb.report import board, evaluator, summary

EDITORS = ["assembly", "greedy", "matching", "signal", "oracle"]


def publish(root, dest):
    lines = [
        "# Paired editing results",
        "",
        "One attempt per brief, seed 17, 90 seconds per editor. Each track has six productions.",
        "The API column excludes local compute. Median wall time includes editor startup and",
        "rendering. Verification is timed separately in the run reports. These are local",
        "measurements on an x86-64 Linux workstation. Small differences in runtime are noisy.",
        "",
    ]
    for track in ["clean", "rescue"]:
        target = dest / track
        target.mkdir(parents=True, exist_ok=False)
        reports = []
        evidence = []
        for editor in EDITORS:
            folder = root / "runs" / track / editor
            report = read(folder / "run.json")
            if report["editor"] != editor or report["evaluator"] != evaluator():
                raise ValueError("Editor or evaluator mismatch")
            if (
                len(report["trials"]) != 12
                or report["suite"] != read(root / track / "suite.json")["id"]
            ):
                raise ValueError("Only the full public suite belongs here")
            for name, row in report["trials"].items():
                path = folder / name / "grade.json"
                if digest(path) != row["evidence"]:
                    raise ValueError("Evidence mismatch")
                evidence.append(
                    json.dumps(
                        {"editor": editor, "case": name, "grade": read(path)}, sort_keys=True
                    )
                )
            reports.append(report)
            write(target / f"{editor}.json", report)
        (target / "evidence.jsonl").write_text("\n".join(evidence) + "\n")
        oracle = summary(reports[-1])
        if oracle["resolved"] != 12:
            raise ValueError("Resolve all reference failures before publishing")
        lines.extend(
            [
                f"## {track.title()}",
                "",
                board(reports[:-1]),
                "",
                f"The privileged reference passed all 12 with mean quality {oracle['quality']}.",
                f"[Run reports]({track}/) · [Per-frame and phrase evidence]({track}/evidence.jsonl)",
                "",
            ]
        )
    lines.extend(
        [
            "## Reading a failure",
            "",
            "Open the signal report and look up `profile-a`. The baseline selects the confident",
            "claim about saving ten seconds. The client asked for a question. This also moves",
            "later phrases, so the score reflects both the wrong utterance and the downstream",
            "timing error. Component scores are correlated. A ten-point difference has no",
            "interpretation as a ten-point human preference gap.",
            "",
        ]
    )
    (dest / "README.md").write_text("\n".join(lines))
    for name in ("profile-a", "profile-b"):
        folder = dest / "samples" / name
        folder.mkdir(parents=True)
        for file in ("edit.mp4", "edit.srt", "grade.json"):
            shutil.copyfile(root / "runs/clean/oracle" / name / file, folder / file)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("dest", type=Path)
    args = parser.parse_args()
    publish(args.root, args.dest)
