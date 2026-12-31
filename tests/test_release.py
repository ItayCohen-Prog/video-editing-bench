import json
from pathlib import Path

from veb.common import BASE, digest, fingerprint, read
from veb.grade import WEIGHTS
from veb.report import board, evaluator


def test_leaderboard_recomputes_from_evidence():
    root = Path("results")
    for track in ("clean", "rescue"):
        folder = root / track
        reports = [
            read(folder / f"{editor}.json")
            for editor in ("assembly", "greedy", "matching", "signal")
        ]
        assert board(reports) in (root / "README.md").read_text()
        reports.append(read(folder / "oracle.json"))
        rows = [json.loads(line) for line in (folder / "evidence.jsonl").read_text().splitlines()]
        evidence = {(r["editor"], r["case"]): r["grade"] for r in rows}
        assert len(evidence) == len(rows) == 60
        for report in reports:
            assert report["evaluator"] == evaluator()
            assert report["kit"] == digest(BASE / "render.py")
            editor = report["editor"]
            sha = digest(BASE / "baseline.py")
            if editor == "signal":
                sha = fingerprint([sha, digest(BASE / "recover.py")])
            if editor == "oracle":
                sha = report["kit"]
            assert report["source"] == sha
            for name, row in report["trials"].items():
                result = evidence[editor, name]
                assert row["status"] == "ok"
                assert row["score"] == round(
                    sum(w * result["components"][k] for k, w in WEIGHTS.items()), 3
                )
                assert row["resolved"] == all(result["gates"].values())
                if editor == "oracle":
                    assert row["resolved"]
                    if track == "clean" and name.startswith("profile"):
                        for artifact, expected in row["artifacts"].items():
                            assert digest(root / "samples" / name / artifact) == expected
