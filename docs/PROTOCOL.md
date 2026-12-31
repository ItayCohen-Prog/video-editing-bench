# Running a valid comparison

## What the editor sees

Each production includes eight title-card rolls and a dialogue reel with
sixteen phrase spans grouped into eight takes. One pair of clients shares
these bytes. Each wants five beats, with its own hook, evidence, edit
rhythm and cutaway. Brief A starts the incoming picture early. Brief B
starts it late. The rescue track changes beat order and individual
transitions and introduces timecode and exposure problems. Read
`/input/brief.json` in full. All times are integer frames at 20 fps and
audio is mono at 24 kHz. Intervals exclude their end.

| Visible path | Purpose |
|---|---|
| `/input/bin.json` | Transcript, recorded phrase boundaries and roll metadata |
| `/input/dialogue.wav` | Uneven gain, dead air, alternate hooks and a rejected claim |
| `/input/roll-*.mp4` | Screen B-roll with moving graphics, handles and different lifts |
| `/input/brief.json` | One client's requirements and ordered notes |
| `/kit/render.py` | Optional FFmpeg helper in assisted runs |
| `/agent` | Read-only user-supplied editor, when selected |
| `/work` | Empty writable directory preserved across turns in one attempt |

The only scored files are `/work/edit.mp4` and `/work/edit.srt`. Produce one
360×640 H.264 yuv420p stream at 20 fps with mono AAC at 24 kHz. Preserve
coded color and square pixels. Use one numbered, verbatim UTF-8 SRT cue per
phrase. A plan is optional and never earns points. A work directory cannot
be reused for another attempt.

## Three ways to edit

**Run a script.** Start from [examples/shell](../examples/shell/run.sh).
The entry point runs with `/bin/sh`. Use the system Python standard library
and FFmpeg or include compatible local tools in the editor directory. To
use MoviePy or OpenTimelineIO, supply a self-contained runtime with the
editor. These packages are not preinstalled in the sandbox.

```sh
uv run veb run runs/clean runs/external --agent examples/shell --seconds 90
uv run veb replay runs/clean runs/external
```

**Use a model.** The host speaks the chat-completions JSON protocol.
[Example configuration](../examples/local.json) targets a local endpoint.
Set the exact served model ID and a compatible endpoint. The client accepts
HTTPS or loopback HTTP. Set VEB_API_KEY in the host environment only when
the selected service needs it. The client sends the brief, bin, conversation
and tool output to that endpoint. Only select authorized services for
private material. An editor can convert frames to text or analyze them with
tools. This adapter sends text and has no native multimodal message support.

```sh
uv run veb run runs/clean runs/model --driver examples/local.json --seconds 300 --no-kit
```

The reply is one JSON object containing a shell command, or
`{"done": true}`. Each command starts a fresh sandbox mounting the same
work directory. Shell variables do not persist. The service receives
at most 12,000 output bytes per command. The configured turn count and
trial deadline limit the loop. Usage records include the model name returned
by the service when available. A service timeout or transport error can
abort the run. Do not combine an interrupted report with complete runs.

To use Codex, Claude Code, Gemini CLI or a different controller without
putting its credentials in the sandbox, have the controller generate
a standalone editor in a separate directory containing `run.sh`.
Only expose the public media and brief to that controller. Use `--agent`
to evaluate its emitted program. Record external authoring time, tokens and
cost separately. This measures the emitted program. An interactive
controller needs a chat-compatible gateway or an adapter following
[driver.py](../veb/driver.py). No provider-specific CLI is bundled or
claimed to have been evaluated.

**Grade a flat export.** Create a directory containing the two deliverables.

```sh
uv run veb grade runs/clean profile-a results/samples/profile-a
```

Use this for debugging or trusted external editors. Direct grading has no
agent isolation, trial time or cost measurement and is excluded from the
leaderboard.

## Assistance and cost

The assisted protocol allows `python3 /kit/render.py plan.json`. Supply
five ordered pairs of take ID and roll ID and a separate insert roll.

```json
{
  "pairs": [["take-1","roll-5"],["take-2","roll-2"],["take-8","roll-6"],["take-7","roll-1"],["take-4","roll-3"]],
  "insert": "roll-4",
  "repair": {"slips": {"take-1": -2}, "lifts": {"roll-5": 12}}
}
```

These are illustrative IDs. For rescue cuts, supply measured corrections
for every used item. The kit adds slips to the published timestamps and
replaces the lift field. Without corrections the kit trusts the bin.
`--no-kit` withholds the helper and removes it from the chat instructions.
Keep these protocols separate. Built-ins use assistance.

The timer covers startup, the controller loop and rendering. Cost is
the sum of reported input and output tokens times the configured per-million
rates. The harness does not infer missing rates. Caching, volume discounts,
external authoring, electricity and local tool licenses are outside that
estimate. Missing usage or prices yield unknown cost. Built-in editors
make no API calls. Record the machine and changes to local tools when
comparing times.

## Scoring and gates

The verifier constructs its own target timeline. The decoded movie must
have exactly the required streams, start at zero, have consistent sample
and frame timestamps and remain within one AAC block of equal duration.
An unreadable, absent or invalid movie, timeout or nonzero editor exit gets
zero. Missing or malformed captions lose their points and block resolution.
Infrastructure errors stop the run. The score is the weighted sum below.

| Component | Points | Measurement |
|---|---:|---|
| Duration | 5 | Linear decay from exact to zero at ten frames of error |
| Dialogue | 15 | Fraction of expected phrases found in increasing time order |
| Sync | 15 | Waveform matches within 600 samples of their target |
| Mix | 5 | Matched phrase RMS within 1.5 dB of −21 dBFS, gated by peak and gaps |
| Captions | 15 | Cue F1, exact normalized whitespace and wording, each edge within 50 ms |
| Coverage | 14 | Per-frame luma match in title, footage and footer regions |
| Cuts | 8 | Both sides of each exact boundary match, including insert and return |
| Cutaway | 5 | Matching fraction inside the requested insert |
| Color | 4 | Matching frames with absolute mean Y bias and mean chroma error each below 3 |
| Motion | 4 | Matching frames with moving footer error below 3 |
| Fidelity | 10 | Coverage-weighted preference over a degraded anchor, see [model card](MODEL.md) |

Normalized waveform correlation must reach 0.82. Use the strongest match
across all offsets for each source phrase. The sample peak must be at most
−0.5 dBFS and pooled gap RMS below −40 dBFS. Each picture region must have
mean absolute luma error below five 8-bit code values. Comparisons use
coded YUV planes. Motion tests the supplied animated band, a deliberately
narrow check. See [picture.py](../veb/picture.py) and [sound.py](../veb/sound.py).

A **resolved** cut passes all gates. It has the correct first 12 picture
frames and first two synchronized phrases, exact frame count, full sync,
mix and caption credit, every cut and insert frame, at least 98% each on
coverage, color and motion, and at least 0.5 fidelity. This threshold is
an engineering rule. It has no editor-calibrated interpretation.

A **pair** passes only if both clients resolve in separate attempts.
Rank by pairs, resolved cuts, then mean quality. Use equal time budgets
and one attempt per case. Compare the same suite, case list, evaluator
and kit. The board rejects incompatible runs. Hashes identify local
artifacts and detect drift. Someone controlling the host can rewrite
the reports. Use trusted execution for competitive submissions.

## Blind review

Generate an independently shuffled packet per rater. Both runs need
distinct, complete renders with valid captions. Byte-identical pairs
are omitted. The packer checks saved hashes. Distribute only each
`review/` directory and any applicable attribution for private assets.

```sh
uv run veb study runs/clean runs/assembly runs/matching private/rater1
uv run veb study runs/clean runs/assembly runs/matching private/rater2
```

Each rater opens their local index, watches both cuts with sound, then
selects A, B or tie. Save the downloaded votes.json alongside the private
key.json of the corresponding packet. Keep the two runs in the same order
when making more packets. Do not expose the keys or agent logs to raters.

```sh
uv run veb agreement private/rater1 private/rater2
```

Score agreement counts decisive human votes where numeric scores differ.
Inter-rater agreement compares all rater pairs on each shared case, counting
two ties as agreement. These are descriptive rates without chance
correction. Use independent raters and disclose exclusions and counts.
Unit tests use simulated ballots solely for validation. No edit-level
human study is reported with this release.

## Isolation boundary

Bubblewrap isolates mount, network, user and PID namespaces. System binaries,
libraries, explicitly selected agent files and media are read-only.
The runner clears the environment, starts a new session and sets a 2 GiB
per-process address-space limit, 64 MiB per-file limit and 256 file
descriptors. Only regular, non-symlink outputs up to 32 MiB for MP4 and
32 KiB each for SRT and optional plan are collected. Logs and evidence live
outside the editor's mount. No insecure fallback is available.

This is a local research harness. It uses the host kernel and exposes
system files under /usr. It lacks aggregate disk, memory and process quotas.
Treat suite definitions, editor packages and driver configuration as trusted
operator inputs. The host decodes the submission with PyAV. For hostile
media or arbitrary third parties use a disposable VM with resource quotas
and no host secrets. Never publish private run directories by default.

On Ubuntu 24.04, a failure setting up loopback (`RTM_NEWADDR`) can indicate
AppArmor's user-namespace restrictions. The [CI workflow](../.github/workflows/ci.yml)
loads a per-executable profile for the packaged Bubblewrap binary on its
disposable runner and smoke-tests the namespace. It leaves the machine-wide
setting intact. See the [Ubuntu release notes](https://documentation.ubuntu.com/release-notes/24.04/)
for the distribution policy. The benchmark never changes host policy itself.
