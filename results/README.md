# Paired editing results

Open [the interactive explorer](index.html) from a local checkout to inspect every attempt.
One attempt per brief, seed 17, 90 seconds per editor. Each track has six productions.
The API column excludes local compute. Median wall time includes editor startup and
rendering. Verification is timed separately in the run reports. These are local
measurements on an x86-64 Linux workstation. Small differences in runtime are noisy.

The Claude Code policies used the signed-in subscription, with no metered API charges.
CLI list USD is the sum of returned price estimates. Partial rows exclude interrupted
requests without receipts. A USD 0.0001324 login probe is outside the tournament.
Aliases and delivered versions appear separately in the reports. The five replies
include the mandatory done action. Timeouts and incomplete sessions score zero.

Open an agent folder for its complete transcript, exported MP4 and SRT when available,
original run record and current grades. The artifacts were collected at
[030388b](https://github.com/ItayCohen-Prog/video-editing-bench/commit/030388b6ca7d7f1d5b36c18a75c1573a6e2b7fdf)
before the grader changed. All cases were rescored offline with the same judge.
The original reports retain the previous grades solely for provenance.

## Clean

| Editor | Both briefs | Resolved | Quality / 100 | Median s | API USD | CLI list USD |
|:--|--:|--:|--:|--:|--:|--:|
| matching | 3/6 | 9/12 | 89.55 | 0.490 | 0.00000 | — |
| signal | 3/6 | 9/12 | 89.55 | 0.666 | 0.00000 | — |
| claude/haiku | 3/6 | 9/12 | 74.28 | 50.055 | 0.00000 | 0.11892 |
| greedy | 2/6 | 8/12 | 88.53 | 0.491 | 0.00000 | — |
| claude/sonnet | 2/6 | 8/12 | 73.56 | 31.652 | 0.00000 | 1.13413 (partial) |
| assembly | 0/6 | 0/12 | 9.10 | 0.465 | 0.00000 | — |

[Haiku exports](clean/haiku/) · [Sonnet exports](clean/sonnet/)

The privileged reference passed all 12 with mean quality 99.04.
[Run reports](clean/) · [Per-frame and phrase evidence](clean/evidence.jsonl)

## Rescue

| Editor | Both briefs | Resolved | Quality / 100 | Median s | API USD | CLI list USD |
|:--|--:|--:|--:|--:|--:|--:|
| signal | 3/6 | 9/12 | 89.68 | 0.941 | 0.00000 | — |
| claude/sonnet | 1/6 | 5/12 | 62.95 | 51.113 | 0.00000 | 1.68811 (partial) |
| matching | 0/6 | 0/12 | 40.60 | 0.591 | 0.00000 | — |
| greedy | 0/6 | 0/12 | 40.50 | 0.491 | 0.00000 | — |
| assembly | 0/6 | 0/12 | 5.83 | 0.565 | 0.00000 | — |
| claude/haiku | 0/6 | 0/12 | 0.00 | 90.032 | 0.00000 | 0.12474 (partial) |

[Haiku exports](rescue/haiku/) · [Sonnet exports](rescue/sonnet/)

The privileged reference passed all 12 with mean quality 99.04.
[Run reports](rescue/) · [Per-frame and phrase evidence](rescue/evidence.jsonl)

## Reading a failure

Open the signal report and look up `profile-a`. The baseline selects the confident
claim about saving ten seconds. The client asked for a question. This also moves
later phrases, so the score reflects both the wrong utterance and the downstream
timing error. Component scores are correlated. A ten-point difference has no
interpretation as a ten-point human preference gap.
