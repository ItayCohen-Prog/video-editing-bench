"""Video Editing Bench command line."""

import argparse
import json
from pathlib import Path

from .common import read
from .grade import grade
from .report import board, replay, rescore, run, summary
from .rescue import rescue
from .study import agreement, calibrate, compare, packet
from .suite import build, verify


def main():
    p = argparse.ArgumentParser(prog="veb", description=__doc__)
    subs = p.add_subparsers(dest="cmd", required=True)
    retry = subs.add_parser("rescore", help="Apply the current judge to a frozen run")
    for name in ("suite", "source", "destination"):
        retry.add_argument(name, type=Path)
    compare_cmd = subs.add_parser("compare")
    for name in ("first", "second"):
        compare_cmd.add_argument(name, type=Path)
    compare_cmd.add_argument("case")
    compare_cmd.add_argument("--calibration", type=Path)
    subs.add_parser("calibrate").add_argument("folders", type=Path, nargs="+")
    study = subs.add_parser("study")
    for name in ("suite", "first", "second", "destination"):
        study.add_argument(name, type=Path)
    subs.add_parser("agreement").add_argument("folders", type=Path, nargs="+")
    for cmd in ("build", "run", "grade", "replay", "board", "brief", "rescue"):
        sub = subs.add_parser(cmd)
        if cmd == "board":
            sub.add_argument("reports", type=Path, nargs="+")
            continue
        sub.add_argument("suite", type=Path)
        if cmd == "build":
            sub.add_argument("--seed", type=int, default=17)
            sub.add_argument("--spec", type=Path)
            sub.add_argument("--only")
        if cmd in {"grade", "brief"}:
            sub.add_argument("case")
        if cmd in {"run", "grade", "replay", "rescue"}:
            sub.add_argument("directory", type=Path)
        if cmd == "run":
            group = sub.add_mutually_exclusive_group(required=True)
            group.add_argument(
                "--editor", choices=["assembly", "greedy", "matching", "signal", "oracle"]
            )
            group.add_argument("--agent", type=Path, help="Directory with run.sh")
            group.add_argument("--driver", type=Path, help="Host chat client JSON")
            sub.add_argument(
                "--no-kit",
                action="store_true",
                help="Withhold the FFmpeg helper from a custom editor",
            )
            sub.add_argument("--seconds", type=int, default=90)
            sub.add_argument("--only")
    args = p.parse_args()
    if args.cmd == "rescore":
        print(summary(rescore(args.suite, args.source, args.destination)))
    elif args.cmd == "calibrate":
        print(json.dumps(calibrate(args.folders), indent=2))
    elif args.cmd == "compare":
        print(json.dumps(compare(args.first, args.second, args.case, args.calibration), indent=2))
    elif args.cmd == "study":
        print("Review pairs", packet(args.suite, args.first, args.second, args.destination))
    elif args.cmd == "agreement":
        print(json.dumps(agreement(args.folders), indent=2))
    elif args.cmd == "build":
        suite = build(args.suite, args.seed, args.spec, args.only)
        print(suite["id"], *suite["cases"])
    elif args.cmd == "rescue":
        print(rescue(args.suite, args.directory)["id"])
    elif args.cmd == "run":
        config = read(args.driver) if args.driver else None
        name = args.editor or (
            "agent/" + args.agent.name
            if args.agent
            else config.get("transport", "chat") + "/" + config["model"]
        )
        if args.no_kit and args.editor:
            p.error("Built-in editors require the rendering kit")
        if args.seconds <= 0:
            p.error("Use a positive time budget")
        print(
            summary(
                run(
                    args.suite,
                    args.directory,
                    name,
                    args.seconds,
                    args.agent,
                    config,
                    args.only,
                    not args.no_kit,
                )
            )
        )
    elif args.cmd == "board":
        print(board([read(path) for path in args.reports]))
    elif args.cmd == "replay":
        print("Verified trials", replay(args.suite, args.directory))
    else:
        case = verify(args.suite)["cases"][args.case]
        if args.cmd == "grade":
            print(json.dumps(grade(args.suite / case["story"], case, args.directory), indent=2))
        else:
            print(json.dumps(case["brief"], indent=2))


if __name__ == "__main__":
    main()
