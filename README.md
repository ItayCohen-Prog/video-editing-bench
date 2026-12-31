# Video Editing Bench

[![Verify](https://github.com/ItayCohen-Prog/video-editing-bench/actions/workflows/ci.yml/badge.svg)](https://github.com/ItayCohen-Prog/video-editing-bench/actions/workflows/ci.yml)
[Results](results/) · [Protocol](docs/PROTOCOL.md) · [Reward model](docs/MODEL.md) · [Design decisions](docs/DECISIONS.md) · [Add a private round](docs/AUTHORING.md)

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
The checkout includes all editorial footage and model weights. Once the
Python environment is installed the public benchmark runs offline on CPU.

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

## Results

One attempt per brief with the same FFmpeg kit and a 90-second limit.
All four editors are deterministic programs. The reference has privileged
access and is excluded from the ranking. No paid services were used.

| Editor | Clean pairs | Rescue pairs | Clean quality | Rescue quality | Rescue median |
|---|---:|---:|---:|---:|---:|
| Signal recovery | 3/6 | 3/6 | 91.39 | 91.39 | 0.891 s |
| Global matching | 3/6 | 0/6 | 91.39 | 44.99 | 0.465 s |
| Greedy matching | 2/6 | 0/6 | 90.75 | 44.99 | 0.465 s |
| Bin order | 0/6 | 0/6 | 10.67 | 6.82 | 0.441 s |

The global policy maximizes token overlap across a one-to-one assignment.
Greedy matching takes the best remaining item at each step. Signal recovery
adds a tone detector and a luma probe to the global policy. It passed
9 of 12 rescue cuts, yet only half of the paired commissions. The reference
passed all 24. See [120 trial records](results/) for cost, timings, hashes
and component evidence. These results establish baseline behavior on six
related pairs per track. They do not estimate frontier model performance.

## How the reward works

The verifier reconstructs the target timeline independently of the editor.
It measures decoded picture regions on every frame, searches the audio for
each source phrase by normalized cross-correlation, and checks the captions
against both the text and clock. These checks supply 90 points. A locally
trained Bradley–Terry model supplies up to 10 for visual fidelity. Specific
failures still block resolution regardless of total points.

The model recovered **83.88%** of 1,638 held-out orderings derived from
aggregate human screen-quality comparisons (95% source bootstrap interval
79.79–87.79%). Its only active feature was edge loss. That feature alone
matches its ranking accuracy. Calibration reduced Brier score from 0.1248
to 0.1209. This evidence concerns screen fidelity. No human preference
accuracy on the complete edits is claimed. See the [model card](docs/MODEL.md)
for the split, ablations, reliability bins, limitations and offline refit.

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

[MIT](LICENSE) for code. The screen recordings and preference data adapt
the [Screen Content Video Dataset](https://huggingface.co/datasets/nickossaf/Screen-Content-Video)
by Nikolai Safonov, Mikhail Rakhmanov and Dmitriy Vatolin, CC BY 2.0.
See the [asset register](docs/SOURCES.md) for attribution and transformations.
