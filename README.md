# Video Editing Bench

[![Verify](https://github.com/ItayCohen-Prog/video-editing-bench/actions/workflows/ci.yml/badge.svg)](https://github.com/ItayCohen-Prog/video-editing-bench/actions/workflows/ci.yml)
[Results](results/) · [Offline explorer](results/index.html) · [Protocol](docs/PROTOCOL.md) · [Reward model](docs/MODEL.md) · [Design decisions](docs/DECISIONS.md) · [Add a private round](docs/AUTHORING.md)

**Can an agent deliver two different cuts from the same footage?** One
client wants to open with a question about ten missing seconds and show a
warm cache. The other wants to delete a redundant check. Both need the
same cold-start caveat. The raw reel also contains a confident, false claim
that the fix always saves ten seconds.

![First cut opens on lost time and shows the warm cache. Second cut opens on deleting code and shows a single validation pass.](docs/pair.jpg)

[Watch cut A](results/samples/profile-a/edit.mp4) · [Captions A](results/samples/profile-a/edit.srt) · [Watch cut B](results/samples/profile-b/edit.mp4) · [Captions B](results/samples/profile-b/edit.srt)

The benchmark delivers a production bin to an isolated editor and grades
its **rendered MP4 and SRT**. There are 24 briefs across six short-form
tech stories, two clients and two input conditions. The main result is the
number of productions where **both clients** get a passing cut. A second
metric gives partial credit and shows where the edit failed.

## Run a pair locally

Use Linux with unprivileged user namespaces, Bubblewrap with
`--disable-userns`, util-linux, FFmpeg with libx264 and AAC, and uv.
The checkout includes the source media and learned weights. The default
model includes noncommercial research data. Once installed, grading, fitting,
replaying saved agent work and running scripted editors are offline CPU tasks.
Running a hosted model requires separate access.

```sh
git clone https://github.com/ItayCohen-Prog/video-editing-bench.git
cd video-editing-bench
uv sync --frozen --python 3.12
uv run veb build runs/demo --only profile
uv run veb brief runs/demo profile-a
uv run veb run runs/demo runs/match --editor matching
uv run veb run runs/demo runs/rough --editor assembly
uv run veb board runs/match/run.json runs/rough/run.json
uv run veb replay runs/demo runs/match
```

Open `runs/match/profile-a/grade.json` for the exact failed frames, phrase
correlations, level measurements and caption matches. Each run needs a
fresh output directory. To reproduce the full experiment and test suite
use the commands below.

```sh
uv run --frozen sh scripts/benchmark.sh runs/experiment
uv run --frozen python -m pytest -q
```

## What makes an edit hard?

- **Clean.** Pick five of eight takes, remove dead air, preserve the right
  qualification, map phrases to supporting shots, make J or L cuts,
  insert a timed cutaway, restore luma, normalize dialogue and retime cues.
- **Rescue.** The same raw material arrives with a broken transfer. Recover
  slipped transcript boundaries from sync pips and missing exposure settings
  from picture measurements. The producer also changes beat order and timing.
- **Assistance is explicit.** With the FFmpeg kit the agent can focus on
  editorial decisions and signal analysis. In unaided mode it must implement
  the edit. The board rejects comparisons across modes or different suites.

The six topics are build profiling, 3D previews, route search, disk usage,
model latency and sound drift. Each uses licensed screen recordings,
generated motion cards and synthetic English speech. This release targets
precise short-form post-production. It does not measure feature-length
storytelling, natural presenter footage or general creative taste.

## Agent results

Two Claude Code policies made all editorial and tool decisions through
the benchmark shell. They had the same optional FFmpeg kit, five replies
including done, 90 seconds and one attempt per case. A passing export
requires all delivery gates. A paired win requires both clients to pass.
These are results for this **specific tool and time budget**. They are
not a general ranking of the provider's products.

| Editor | Clean pairs | Clean passes | Rescue pairs | Rescue passes |
|---|---:|---:|---:|---:|
| Claude Haiku 5.5 | 3/6 | 9/12 | 0/6 | 0/12 |
| Claude Sonnet 5.5 | 2/6 | 8/12 | 1/6 | 5/12 |
| Signal recovery | 3/6 | 9/12 | 3/6 | 9/12 |
| Global matching | 3/6 | 9/12 | 0/6 | 0/12 |
| Greedy matching | 2/6 | 8/12 | 0/6 | 0/12 |
| Bin order | 0/6 | 0/12 | 0/6 | 0/12 |

The privileged reference passed 24/24. In rescue, the global matcher loses
all nine clean passes. Adding signal measurement restores them. A second
failure mode appears with the language agents. Haiku exceeded the 90-second
limit on all twelve rescue briefs. This result measures timely delivery.
It cannot distinguish a near-complete edit from a stalled session. All exits and timeouts
count as zero. The [full board](results/README.md) includes quality, wall
time, list-price equivalents and incomplete usage. Subscription-backed
requests used no API key. No cloud GPU was used.

Open [results/index.html](results/index.html) in a local checkout for the
interactive case matrix, video players, captions and transcripts. Compare
[Sonnet's rescue plan and observations](results/rescue/sonnet/profile-a/agent.log)
with the [corresponding export](results/rescue/sonnet/profile-a/edit.mp4).
All 48 agent attempts are retained. Of 27 submitted exports, 22 match both
reference files byte for byte. The two policies both delivered on six
briefs. Only one brief yielded two distinct cuts. The kit handles much of
the craft once an agent finds the right plan. This limits the value of
these particular runs for studying preference between alternative edits.

**One real failure** occurs on the last beat of `storage-b`. Both agents
selected the right sentence and delivered the correct captions. The client
wanted to check free space after cleanup. [Sonnet](results/clean/sonnet/storage-b/edit.mp4)
ended on “Missing space”. [Haiku](results/clean/haiku/storage-b/edit.mp4)
ended on “Free again”. The story contribution accounts for 1.49 of the
1.92 utility difference. The motion model slightly favored the wrong cut.

Reproduce grades without a paid call.

```sh
uv run --frozen veb build runs/round
uv run --frozen veb rescue runs/round runs/damaged
uv run --frozen veb replay runs/round results/clean/haiku
uv run --frozen veb replay runs/damaged results/rescue/sonnet
uv run --frozen veb board results/clean/{haiku,sonnet}/run.json results/clean/signal.json
```

Exact replay requires identical source and decoder fingerprints. Use the
recorded environment in each run for replication. To exercise a **live**
policy on the demo pair, install Claude Code, sign in to a subscription and
review the [data and usage boundary](docs/PROTOCOL.md#subscription-policies).
This command sends public task data and tool observations to the provider.

```sh
uv run --frozen veb run runs/demo runs/live --driver examples/sonnet.json
uv run --frozen veb replay runs/demo runs/live
uv run --frozen veb board runs/live/run.json runs/match/run.json
```

After the offline sweep, run all 48 hosted attempts with
`uv run --frozen sh scripts/tournament.sh runs/experiment`. Allow for CLI startup time and
provider rate limits. Model aliases change, so archive the served IDs.

## What the judge learned

The grader reconstructs the shot order and audio clock from the MP4, checks
the actual subtitle track against detected speech, and estimates the cost of
missed cues, jumps, pauses and changed openings. The [model](docs/MODEL.md)
has three human-supervised components and a 12-feature residual learned on
separate rendered edits. It contributes 20 points. Strict checks supply 78
and a legacy screen-fidelity diagnostic supplies 2. A high score cannot
override a failed gate.

| Held-out target | Model | Comparator |
|---|---:|---:|
| 27,082 human aesthetic votes | 55.17% | Sharpness 55.34% |
| 3,709 orderings from human sync ratings | 87.54% | Absolute delay 86.67% |
| 2,160 implicit message-support comparisons | 85.74% | Duration 55.09%, overlap 85.72% |
| 432 controlled defect comparisons | 100% | Edge loss 73.38%, equal sum 98.50% |
| 192 regression comparisons | 97.66% | Edge loss 69.53%, equal sum 97.66% |
| 1,440 competing fault comparisons | 82.99% | Three neighbors 99.24%, unit weights 75.97%, checks 76.04% |
| 576 competing faults on new sources | 69.97% | Three neighbors 66.84%, unit weights 72.57%, checks 70.49% |

On the original stress tests the learned weights tie unit weights when
both keep the same human components. The [competing fault test](docs/MODEL.md#does-learning-the-edit-weights-change-anything)
compares single problems with **different** two-fault combinations.
The target is fewer injected defects. Nearest-neighbor retrieval is strongest
on familiar defects. The new-source comparison changes the six productions
and uses eight error types excluded from training. On that test unit
weights beat the learned ranker. Its advantage over simple checks does
not generalize across both sets.

The visual head improves Brier score on human votes from .2471 to .2465
relative to sharpness. Spatial-only features did better still. No human
rating of complete agent submissions is claimed. Synthetic interventions
test whether a defect changes the reward. They cannot establish viewer
preference. [Confidence intervals, calibration, failure cases and refits](docs/MODEL.md)
are available for scrutiny. Blind review and cross-fitted recalibration on
new edit ballots are built in.

```sh
uv run --frozen python -m training.panels
uv run --frozen python -m training.joint
uv run --frozen python -m training.contrast
uv run --frozen veb compare results/clean/haiku results/clean/sonnet storage-b
```

## Bring an editor

```sh
uv run veb build runs/clean
uv run veb rescue runs/clean runs/rescue
uv run veb run runs/rescue runs/script --agent examples/shell
uv run veb grade runs/clean profile-a results/samples/profile-a
```

The [editor protocol](docs/PROTOCOL.md) also supports a host-side,
chat-compatible model driving a sandboxed shell. Add `--no-kit` to
withhold the helper. Use [blind packets](docs/PROTOCOL.md#blind-review)
for independent human review. Use [new privately recorded inputs](docs/AUTHORING.md)
for held-out evaluations. Keep answer keys away from the controller.
The sandbox is for local research. Put hostile submissions in a separate VM.

## License

[MIT](LICENSE) for code. The default learned bundle includes derivatives
of MEDit-Bench under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
Use it for noncommercial research. The screen recordings and preference data adapt
the [Screen Content Video Dataset](https://huggingface.co/datasets/nickossaf/Screen-Content-Video)
by Nikolai Safonov, Mikhail Rakhmanov and Dmitriy Vatolin, CC BY 2.0.
See the [asset register](docs/SOURCES.md) for attribution and transformations.
