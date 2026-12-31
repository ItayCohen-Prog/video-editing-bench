"""Static, offline leaderboard and evidence explorer for a published round."""

import json
from pathlib import Path

from veb.common import read
from veb.report import board, summary
from veb.sound import parse_srt


def build(root):
    data = {}
    for track in ("clean", "rescue"):
        folder = root / track
        runs = []
        for key in ("haiku", "sonnet", "signal", "matching", "greedy", "assembly"):
            agent = key in ("haiku", "sonnet")
            path = folder / key / "run.json" if agent else folder / (key + ".json")
            report = read(path)
            runs.append(report)
            cases = {}
            for name, r in report["trials"].items():
                out = folder / key / name
                args = {
                    "id": name,
                    "score": r["score"],
                    "pass": r["resolved"],
                    "time": r["seconds"],
                    "status": r["status"],
                    "scores": r["components"],
                }
                if agent:
                    grade = read(out / "grade.json")
                    args.update(
                        {
                            "model": r["usage"]["served"],
                            "gates": grade.get("gates", {}),
                            "heads": grade.get("reward", {}).get("contributions", {}),
                            "path": out.relative_to(root).as_posix(),
                            "usd": r["usage"]["list_usd"],
                            "complete": r["usage"]["complete"],
                            "calls": len(r["usage"]["calls"]),
                            "video": "edit.mp4" in r["artifacts"],
                            "cues": parse_srt((out / "edit.srt").read_text())
                            if (out / "edit.srt").exists()
                            else [],
                        }
                    )
                cases[name] = args
            data.setdefault(track, []).append({**summary(report), "cases": cases})
        board(runs)
        data[track].sort(key=lambda s: (s["both"], s["resolved"], s["quality"]), reverse=True)
    text = Path(__file__).with_name("explorer.html").read_text()
    payload = json.dumps(data, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    (root / "index.html").write_text(text.replace("/*DATA*/", payload))


if __name__ == "__main__":
    build(Path("results"))
