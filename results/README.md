# Paired editing results

One attempt per brief, seed 17, 90 seconds per editor. Each track has six productions.
The API column excludes local compute. Median wall time includes editor startup and
rendering. Verification is timed separately in the run reports. These are local
measurements on an x86-64 Linux workstation. Small differences in runtime are noisy.

## Clean

| Editor | Both briefs | Resolved | Quality / 100 | Median s | API USD |
|:--|--:|--:|--:|--:|--:|
| matching | 3/6 | 9/12 | 91.39 | 0.416 | 0.00000 |
| signal | 3/6 | 9/12 | 91.39 | 0.415 | 0.00000 |
| greedy | 2/6 | 8/12 | 90.75 | 0.441 | 0.00000 |
| assembly | 0/6 | 0/12 | 10.67 | 0.465 | 0.00000 |

The privileged reference passed all 12 with mean quality 99.96.
[Run reports](clean/) · [Per-frame and phrase evidence](clean/evidence.jsonl)

## Rescue

| Editor | Both briefs | Resolved | Quality / 100 | Median s | API USD |
|:--|--:|--:|--:|--:|--:|
| signal | 3/6 | 9/12 | 91.39 | 0.891 | 0.00000 |
| greedy | 0/6 | 0/12 | 44.99 | 0.465 | 0.00000 |
| matching | 0/6 | 0/12 | 44.99 | 0.465 | 0.00000 |
| assembly | 0/6 | 0/12 | 6.82 | 0.441 | 0.00000 |

The privileged reference passed all 12 with mean quality 99.96.
[Run reports](rescue/) · [Per-frame and phrase evidence](rescue/evidence.jsonl)

## Reading a failure

Open the signal report and look up `profile-a`. The baseline selects the confident
claim about saving ten seconds. The client asked for a question. This also moves
later phrases, so the score reflects both the wrong utterance and the downstream
timing error. Component scores are correlated. A ten-point difference has no
interpretation as a ten-point human preference gap.
