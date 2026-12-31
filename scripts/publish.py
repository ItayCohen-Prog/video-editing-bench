"""Turn saved local runs into public results. Only run this on public, reviewed inputs and logs."""

import argparse
import json
import shutil
from pathlib import Path

from scripts.explorer import build
from veb.common import digest, read, write
from veb.report import board, evaluator, summary

POLICIES = ("haiku", "sonnet")
EDITORS = ["assembly", "greedy", "matching", "signal", *POLICIES, "oracle"]


def publish(root, dest):
    lines = [
        "# Paired editing results",
        "",
        "Open [the interactive explorer](index.html) from a local checkout to inspect every attempt.",
        "One attempt per brief, seed 17, 90 seconds per editor. Each track has six productions.",
        "The API column excludes local compute. Median wall time includes editor startup and",
        "rendering. Verification is timed separately in the run reports. These are local",
        "measurements on an x86-64 Linux workstation. Small differences in runtime are noisy.",
        "",
        "The Claude Code policies used the signed-in subscription, with no metered API charges.",
        "CLI list USD is the sum of returned price estimates. Partial rows exclude interrupted",
        "requests without receipts. A USD 0.0001324 login probe is outside the tournament.",
        "Aliases and delivered versions appear separately in the reports. The five replies",
        "include the mandatory done action. Timeouts and incomplete sessions score zero.",
        "",
        "Open an agent folder for its complete transcript, exported MP4 and SRT when available,",
        "original run record and current grades. The artifacts were collected at",
        "[030388b](https://github.com/ItayCohen-Prog/video-editing-bench/commit/030388b6ca7d7f1d5b36c18a75c1573a6e2b7fdf)",
        "before the grader changed. All cases were rescored offline with the same judge.",
        "The original reports retain the previous grades solely for provenance.",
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
            name_expected = "claude/" + editor if editor in POLICIES else editor
            if report["editor"] != name_expected or report["evaluator"] != evaluator():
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
            if editor in POLICIES:
                original = folder / "original.json"
                if digest(original) != report["original_run"]:
                    raise ValueError("Frozen collection report changed")
                export = target / editor
                export.mkdir()
                for file in ("run.json", "original.json"):
                    shutil.copyfile(folder / file, export / file)
                for name, row in report["trials"].items():
                    (export / name).mkdir()
                    for file, sha in {
                        "agent.log": row["log"],
                        "grade.json": row["evidence"],
                        **row["artifacts"],
                    }.items():
                        if (
                            file not in {"agent.log", "edit.srt", "edit.mp4", "grade.json"}
                            or digest(folder / name / file) != sha
                        ):
                            raise ValueError("Unexpected publication artifact")
                        shutil.copyfile(folder / name / file, export / name / file)
            else:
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
                f"[Haiku exports]({track}/haiku/) · [Sonnet exports]({track}/sonnet/)",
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

    build(dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("dest", type=Path)
    args = parser.parse_args()
    publish(args.root, args.dest)
