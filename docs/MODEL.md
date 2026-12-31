# Editorial reward model

[Weights](../veb/reward.json) · [Human supervision](../training/panels.json) · [Intervention tests](../training/joint.json) · [Screen fidelity](FIDELITY.md)

Given the same commission and two exported MP4/SRT pairs, which cut
better preserves the intended sequence, speech, timing, captions and motion?
The model estimates a **relative utility**. The judge uses decoded media,
the source recordings and the intended timeline. It never reads a submitted
plan, editor name, result status or checker score. This is a structured
reference-based task. It rewards the requested opening and retention of
supporting shots. It cannot tell whether a different joke would land better.

## Evidence by target

Each row is a separate out-of-fold experiment. Intervals resample whole
source groups 5,000 times, holding out-of-fold predictions fixed. Groups are
prompts, recordings or productions, never individual frames. ECE uses
five fixed confidence bins between .5 and 1. [Metrics](../training/panels.json)
include counts, mean confidence, observed accuracy, per-group agreement,
and paired bootstrap intervals on macro-average gains.

| Target | Supervision | Groups | Agreement [95%] | Brier | Log loss | ECE |
|---|---|---:|---:|---:|---:|---:|
| Visual preference | 27,082 direct votes | 79 | 55.17% [53.76, 56.60] | .2465 | .6862 | .0142 |
| AV alignment | 3,709 orderings from human scores | 200 | 87.54% [86.31, 88.79] | .0924 | .2811 | .0488 |
| Message support | 2,160 matched vs other-message choices | 60 | 85.74% [82.31, 89.07] | .1055 | .3386 | .0118 |
| Rejected ad pilot | 648 direct expert votes | 6 | 46.30% [38.89, 50.00] | .2514 | .6959 | .0393 |

These numbers answer different questions. Do not pool the denominators.
**No human has rated the published agent submissions in this experiment.**
The complete reward is a transfer model. Its displayed score has no established
human win-rate interpretation. Use the [blind comparison protocol](PROTOCOL.md#blind-review)
to estimate that relationship with new viewer votes.

### Direct preferences

[Rapidata](SOURCES.md) asks which video is aesthetically preferred. Use
the same 15 luma and temporal features on silent GIF previews and on
delivered cuts. Sample at 5 Hz, box-resize to 96×96 and measure contrast,
clipping, gradients, movement, jerk, freeze fraction, histogram jumps,
temporal variation, early and late energy. See [definitions](../veb/rhythm.py).
URLs identify rows in the audit table and are excluded from the design
matrix. Canonicalize order before expanding the two vote counts, including
votes against the published winner. Keep all votes for a pair and all pairs
for the same prompt in one fold.

The model matched the majority on **62.17%** of 1,528 decisive pairs.
There were 56 ties. Mean within-pair agreement of two distinct ballots
without replacement was **54.61%**. This is descriptive pairwise agreement,
not a ceiling. No individual identities are retained. Preview conversion,
duration and generator style can influence the result. Generator families
recur across prompts. The 83 votes in the highest occupied confidence bin
averaged .732 confidence and only .602 accuracy. Low overall ECE hides that error.

| Refit on the same folds | Vote agreement | Brier | Log loss |
|---|---:|---:|---:|
| All 15 | 55.17% | .2465 | .6862 |
| Spatial features only | **55.95%** | **.2461** | **.6854** |
| Sharpness alone | 55.34% | .2471 | .6874 |
| Temporal features only | 53.29% | .2494 | .6920 |
| Median motion | 52.41% | .2497 | .6925 |
| Cut rate | 50.45% | .2500 | .6933 |

The full head improves probability error over sharpness while ranking
slightly worse. Its paired macro gain over sharpness spans −1.35 to +1.01
percentage points. Spatial-only wins this comparison. Keep the prespecified
model and bound its contribution to ±1 logit during transfer. An exploratory
nonlinear fit on the same folds reached 55.21% and was discarded. The
earlier Contra Labs pilot grouped ads by product across three production
stages. Its deployment scale collapsed to zero. It is excluded from the
reward. This result cautions against a universal aesthetic score.

### Temporal judgments

* **Sync.** Use the 1,356 shift scores from the [AVS release](SOURCES.md).
  Infer within-source order from the mean human score and drop 432 ties.
  The comparisons are dependent. The annotations carry delay values via the
  [distortion script](../training/annotations.py). They have no dialogue
  labels. The input represents signed playback delay with a continuous
  magnitude, early and late ramps, a threshold and a severe-error ramp.
  Absolute delay alone gives 86.67% accuracy and .1040 Brier. The full
  head improves macro accuracy by 0.68 to 1.53 points (paired 95% interval).
  Direction-free features get 86.67% and .0943 Brier. The small-lag bin
  is miscalibrated. These scores do not validate the speech detector.
* **Story.** Three annotators marked supporting intervals for each of three
  different messages per source in [MEDit-Bench](SOURCES.md). For each
  reference annotation, compare another annotator's selection for the same
  message with that same person's selection for a different message on the
  same source. These are implicit content labels, never direct A/B votes.
  Use listed order, half-open spans and 60 ticks per second to order
  sub-second endpoints where original fps is unknown. Zero-length intervals
  get one tick. [Alignment](../veb/sequence.py) measures precision, recall,
  overlap F1, opener overlap, dynamic-programming shot correspondence,
  boundary proximity, shot-length quantiles, count and runtime similarity.
  Runtime alone scores 55.09%, ordered overlap 84.10%, overlap F1 85.72%
  with .3530 log loss. The full model is essentially tied with overlap
  on accuracy and improves log loss. Removing pacing gives 85.97%.
  The evidence favors content matching, with weak evidence for pacing
  from this source. The narration and edit experiments below test pacing
  directly.

### From the export to the joint model

1. [Recover](../veb/editorial.py) an ordered shot list via nearest centered
   luma fingerprints against the requested source frames. Reject matches
   beyond 18 code values RMS. Adjacent matches on a reel vote on its start
   position. Shots outside the intended material can appear as unknown.
2. Locate the requested phrases by normalized waveform correlation. For
   each phrase estimate displacement relative to the corresponding shot,
   subtracting the requested J/L offset. A global retime should preserve
   relative sync. Missing takes lose retention and lock credit. Align cues
   one-to-one and measure text similarity, overlap against actual speech
   and reading time. The 20 characters/s reference is an engineering choice.
3. [Fit](../veb/ranking.py) each human panel with L2-regularized pairwise
   logistic regression on RMS-scaled feature differences. No intercept.
   Six outer group folds estimate performance. Inner group folds predict
   margins for scale fitting by log loss, constrained to [0,4]. Refit for
   deployment on each entire panel with scale from group-held-out logits.
4. Freeze these utilities. Use the difference from the intended timeline
   for story and visual features and average the sync basis over cues.
   [Learn 12 additional coefficients](../training/joint.py) with the human
   contributions as fixed offsets in logistic loss. Use nonnegative weights
   on higher-is-better evidence, feature RMS floored at .10 and L2 penalty .05.
   No feature is an editor ID, intervention type or prior total score.
5. Utility adds the four contributions. For leaderboard points use
   `20 × sigmoid(3 + utility)`. The reference sits near 19 points.
   A second two-point [fidelity check](FIDELITY.md) retains the earlier
   edge diagnostic. Delivery gates remain independent. The display anchor
   does not enter training or pair comparisons.

## Intervention study

Eight development topics use generated speech and procedural test patterns.
For each of 16 briefs, encode and decode a control, 12 single faults and 12
two-fault combinations. Prefer a control to a single fault and a single to
the same fault with an additional one. This produces **576 weak labels** from
400 renders. The comparison is by construction. It is possible for a
combination to obscure a defect. No human preference is inferred from these
labels.

The first transfer test uses 300 renders from six disjoint public stories.
The exploratory challenge adds 216 renders on the same test stories and
holds out eight transformations entirely from fitting. Compare each added
defect with and without a preexisting frozen shot. Count equal predictions
as half. Ablations remove a contribution at inference without refitting.

| Ordering accuracy | Familiar faults, 432 pairs | Unseen faults, 192 pairs |
|---|---:|---:|
| Full | 100% | 94.01% |
| Edge loss only | 73.38% | 69.53% |
| Matched frame fraction | 73.73% | 72.66% |
| Equal sum of 12 edit features | 98.50% | 94.01% |
| Remove learned edit residual | 79.17% | 75.78% |
| Remove story | 98.38% | 94.01% |
| Remove visual or sync individually | 100% | 94.01% |

On the harder set, clipped opening speech achieved 70.83% and a rotated
cutaway 81.25%. Dissolves, repeated frames, delayed later cues, typos, late
speech drift and shortened tails all scored 100%. The model beats several
simple baselines but shows no advantage over the equal sum on the challenge.
The small, highly structured suite cannot establish creative editing skill.
Use a new topic and footage for the next comparison.

## Reproduce

The normal installation needs no training network access. From the checkout
these commands regenerate metrics and weights from the checked-in vectors.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
uv run --frozen python -m training.panels
uv run --frozen python -m training.joint
uv run --frozen python -m pytest -q tests/test_reward.py
```

For a full extraction, use fresh directories on disk with roughly 12 GB free.
The three external downloads may depend on CDN availability. Parquet and CSV
annotations are pinned by revision. The visual tables retain media digests.
Check for changes before interpreting a new extraction as a replication.
Media regeneration may vary with FFmpeg, speech library and CPU versions.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
uv run --with duckdb python -m training.rapidata runs/data training/rapidata.json
uv run --with duckdb python -m training.annotations runs/data
uv run python -m training.adverts runs/data training/adverts.json
uv run veb build runs/test-source
uv run --with espeakng-loader==0.2.4 python -m training.lab runs/lab runs/test-source
```

Run the two offline fits again. See [licenses](SOURCES.md) before using
any trained bundle. Only code is MIT across the entire repository.
