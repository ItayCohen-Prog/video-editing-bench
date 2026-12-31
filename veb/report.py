"""Comparable runs share a complete case set, suite, scorer and model."""

import platform
import shutil
import statistics
import subprocess
import sys
import time

import av
import numpy as np

from .common import BASE, digest, fingerprint, read, write
from .grade import failure, grade
from .sandbox import attempt
from .suite import verify


def evaluator():
    return fingerprint(
        {
            name: digest(BASE / name)
            for name in (
                "common.py",
                "timeline.py",
                "sound.py",
                "picture.py",
                "grade.py",
                "fidelity.py",
                "model.json",
                "editorial.py",
                "sequence.py",
                "rhythm.py",
                "reward.py",
                "reward.json",
            )
        }
    )


def artifacts(dest):
    return {p.name: digest(p) for p in [dest / "edit.mp4", dest / "edit.srt"] if p.is_file()}


def run(root, dest, editor, seconds, agent=None, driver=None, only=None, kit=True):
    suite = verify(root)
    cases = suite["cases"] if not only else {only: suite["cases"][only]}
    env = {
        "python": sys.version.split()[0],
        "machine": platform.machine(),
        "av": av.__version__,
        "numpy": np.__version__,
        "ffmpeg": subprocess.check_output(["ffmpeg", "-version"], text=True).splitlines()[0],
        "bwrap": subprocess.check_output(["bwrap", "--version"], text=True).strip(),
    }
    if agent:
        source = fingerprint(
            {str(p.relative_to(agent)): digest(p) for p in sorted(agent.rglob("*")) if p.is_file()}
        )
    elif driver:
        source = fingerprint([driver, digest(BASE / "driver.py")])
    else:
        source = (
            fingerprint([digest(BASE / "baseline.py"), digest(BASE / "recover.py")])
            if editor == "signal"
            else digest(BASE / ("render.py" if editor == "oracle" else "baseline.py"))
        )
    report = {
        "suite": suite["id"],
        "evaluator": evaluator(),
        "editor": editor,
        "limit_seconds": seconds,
        "environment": env,
        "source": source,
        "kit": digest(BASE / "render.py") if kit else None,
        "model": digest(BASE / "reward.json"),
        "cases": sorted(cases),
        "trials": {},
    }
    dest.mkdir(parents=True, exist_ok=False)
    for name, case in sorted(cases.items()):
        folder = root / case["story"]
        out = dest / name
        trial = attempt(folder, case, out, editor, seconds, agent, driver, kit)
        score_trial(folder, case, out, trial)
        report["trials"][name] = trial
        write(dest / "run.json", report)
        print(
            f"{editor:<14} {name:<18} {trial['status']:<8} {trial['score']:6.2f}  "
            f"{'PASS' if trial['resolved'] else 'FAIL'}  {trial['seconds']:.2f}s",
            flush=True,
        )
    return report


def score_trial(folder, case, out, trial):
    start = time.monotonic()
    result = grade(folder, case, out) if trial["status"] == "ok" else failure(trial["status"])
    write(out / "grade.json", result)
    trial.update(
        {
            "verify_seconds": round(time.monotonic() - start, 3),
            "log": digest(out / "agent.log"),
            "story": case["story"],
            "artifacts": artifacts(out),
            "evidence": digest(out / "grade.json"),
            **{k: result[k] for k in ["score", "resolved", "components"]},
        }
    )


def rescore(root, source, dest):
    """Apply an updated grader to a frozen run. Keep agent failures and budget receipts."""
    suite = verify(root)
    report = read(source / "run.json")
    summary(report)
    if report["suite"] != suite["id"]:
        raise ValueError("Suite changed")
    dest.mkdir(parents=True, exist_ok=False)
    report["original_run"] = digest(source / "run.json")
    report["evaluator"] = evaluator()
    report["model"] = digest(BASE / "reward.json")
    for name in report["cases"]:
        case = suite["cases"][name]
        before, out = source / name, dest / name
        trial = report["trials"][name]
        if (
            artifacts(before) != trial["artifacts"]
            or digest(before / "grade.json") != trial["evidence"]
            or ("log" in trial and digest(before / "agent.log") != trial["log"])
        ):
            raise ValueError(f"Artifact drift: {name}")
        out.mkdir()
        for asset in ["agent.log", *artifacts(before)]:
            shutil.copyfile(before / asset, out / asset)
        score_trial(root / case["story"], case, out, trial)
    write(dest / "run.json", report)
    return report


def replay(root, dest):
    suite = verify(root)
    report = read(dest / "run.json")
    summary(report)
    if (
        report["suite"] != suite["id"]
        or report["evaluator"] != evaluator()
        or report["model"] != digest(BASE / "reward.json")
    ):
        raise ValueError("Suite or evaluator changed")
    for name in report["cases"]:
        row = report["trials"][name]
        out = dest / name
        case = suite["cases"][name]
        if (
            row["artifacts"] != artifacts(out)
            or row["evidence"] != digest(out / "grade.json")
            or row["log"] != digest(out / "agent.log")
        ):
            raise ValueError(f"Artifact drift: {name}")
        result = (
            grade(root / case["story"], case, out)
            if row["status"] == "ok"
            else failure(row["status"])
        )
        if result != read(out / "grade.json") or any(
            row[k] != result[k] for k in ("score", "resolved", "components")
        ):
            raise ValueError(f"Grade drift: {name}")
    return len(report["cases"])


def summary(report):
    trials = list(report["trials"].values())
    if not trials or sorted(report["trials"]) != report["cases"]:
        raise ValueError("Incomplete run")
    pairs = {}
    for row in trials:
        pairs.setdefault(row["story"], []).append(row["resolved"])
    both = [all(pair) for pair in pairs.values() if len(pair) == 2]
    costs = [t["cost_usd"] for t in trials]
    cli = [t["usage"] for t in trials if "list_usd" in t["usage"]]
    return {
        "list_usd": round(sum(u["list_usd"] for u in cli), 8) if cli else None,
        "incomplete_calls": sum(not u["complete"] for u in cli),
        "editor": report["editor"],
        "quality": round(statistics.mean(t["score"] for t in trials), 2),
        "resolved": sum(t["resolved"] for t in trials),
        "total": len(trials),
        "both": sum(both),
        "pairs": len(both),
        "median_s": round(statistics.median(t["seconds"] for t in trials), 3),
        "cost_usd": None if None in costs else sum(costs),
    }


def board(reports):
    for item in reports[1:]:
        if any(
            item[k] != reports[0][k]
            for k in ("suite", "cases", "evaluator", "model", "limit_seconds", "kit")
        ):
            raise ValueError("Incomparable runs")
    rows = sorted(
        map(summary, reports), key=lambda r: (r["both"], r["resolved"], r["quality"]), reverse=True
    )
    lines = [
        "| Editor | Both briefs | Resolved | Quality / 100 | Median s | API USD | CLI list USD |",
        "|:--|--:|--:|--:|--:|--:|--:|",
    ]
    for r in rows:
        cost = "unknown" if r["cost_usd"] is None else f"{r['cost_usd']:.5f}"
        listed = "—" if r["list_usd"] is None else f"{r['list_usd']:.5f}"
        if r["incomplete_calls"]:
            listed += " (partial)"
        lines.append(
            f"| {r['editor']} | {r['both']}/{r['pairs']} | {r['resolved']}/{r['total']} | "
            f"{r['quality']:.2f} | {r['median_s']:.3f} | {cost} | {listed} |"
        )
    return "\n".join(lines)
