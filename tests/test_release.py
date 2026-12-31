import json
from pathlib import Path

from veb.common import BASE, digest, fingerprint, read
from veb.grade import WEIGHTS
from veb.report import artifacts, board, evaluator


def test_leaderboard_recomputes_from_evidence():
    root = Path("results")
    for track in ("clean", "rescue"):
        folder = root / track
        reports = [
            read(folder / f"{editor}.json")
            for editor in ("assembly", "greedy", "matching", "signal")
        ]
        reports.extend(read(folder / k / "run.json") for k in ("haiku", "sonnet"))
        assert board(reports) in (root / "README.md").read_text()
        reports.append(read(folder / "oracle.json"))
        rows = [json.loads(line) for line in (folder / "evidence.jsonl").read_text().splitlines()]
        evidence = {(r["editor"], r["case"]): r["grade"] for r in rows}
        assert len(evidence) == len(rows) == 84
        for report in reports:
            assert report["evaluator"] == evaluator()
            assert report["kit"] == digest(BASE / "render.py")
            editor = report["editor"]
            sha = digest(BASE / "baseline.py")
            if editor == "signal":
                sha = fingerprint([sha, digest(BASE / "recover.py")])
            if editor == "oracle":
                sha = report["kit"]
            if editor.startswith("claude/"):
                editor = editor.split("/")[1]
                driver = "a779758eab7bcf4a6f12c629340dee48e58241a3ef82aefe499d25c8f4c767b6"
                sha = fingerprint([read(Path(f"examples/{editor}.json")), driver])
                original = folder / editor / "original.json"
                assert digest(original) == report["original_run"]
                first = read(original)
                assert first["cases"] == report["cases"] and len(first["cases"]) == 12
            assert report["source"] == sha
            for name, row in report["trials"].items():
                result = evidence[editor, name]
                if editor in ("haiku", "sonnet"):
                    out = folder / editor / name
                    for k in ("seconds", "status", "artifacts", "cost_usd", "usage"):
                        assert row[k] == first["trials"][name][k]
                    assert row["artifacts"] == artifacts(out)
                    assert row["log"] == digest(out / "agent.log")
                    assert read(out / "grade.json") == result
                    assert row["evidence"] == digest(out / "grade.json")
                    calls = row["usage"]["calls"]
                    assert row["usage"]["list_usd"] == round(sum(c["list_usd"] for c in calls), 9)
                    assert 0 <= len(calls) <= 5
                    assert row["cost_usd"] == 0
                    if row["status"] != "ok":
                        assert row["score"] == 0 and not row["resolved"]
                        continue
                else:
                    assert row["status"] == "ok"
                assert row["score"] == round(
                    sum(w * result["components"][k] for k, w in WEIGHTS.items()), 3
                )
                assert row["resolved"] == all(result["gates"].values())
                assert report["model"] == digest(BASE / "reward.json")
                assert row["components"] == result["components"]
                if editor == "oracle":
                    assert row["resolved"]
                    if track == "clean" and name.startswith("profile"):
                        for artifact, expected in row["artifacts"].items():
                            assert digest(root / "samples" / name / artifact) == expected


def test_installation_receipt_is_a_separate_two_brief_run():
    root = Path("results")
    record = read(root / "validation/sonnet.json")
    assert record["cases"] == ["profile-a", "profile-b"]
    assert record["suite"] != read(root / "clean/sonnet/run.json")["suite"]
    calls = []
    for name, trial in record["trials"].items():
        assert trial["artifacts"] == artifacts(root / "samples" / name)
        assert trial["resolved"] and trial["usage"]["complete"]
        calls.extend(trial["usage"]["calls"])
    assert len(calls) == 8
    assert round(sum(call["list_usd"] for call in calls), 7) == 0.2000446


def test_count_unique_playable_comparisons():
    counts = []
    for track in ("clean", "rescue"):
        root = Path("results") / track
        reference = read(root / "oracle.json")["trials"]
        runs = [read(root / e / "run.json")["trials"] for e in ("haiku", "sonnet")]
        delivered = matches = paired = distinct = 0
        for name, ref in reference.items():
            candidates = [r[name]["artifacts"] for r in runs if r[name]["status"] == "ok"]
            delivered += len(candidates)
            matches += candidates.count(ref["artifacts"])
            paired += len(candidates) == 2
            distinct += len(candidates) == 2 and candidates[0] != candidates[1]
        counts.append((delivered, matches, paired, distinct))
    assert sum(x for _, x, _, _ in counts) == 22
    assert [(n, p, d) for n, _, p, d in counts] == [(18, 6, 1), (9, 0, 0)]
