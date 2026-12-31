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
   the first two phrases, multiply timing credit by squared waveform
   correlation to measure clipped speech. For each phrase estimate
   displacement relative to the corresponding shot,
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

| Ordering accuracy | Familiar faults, 432 pairs | Stress test, 192 pairs |
|---|---:|---:|
| Full | 100% | 97.66% |
| Edge loss only | 73.38% | 69.53% |
| Matched frame fraction | 73.73% | 72.66% |
| Equal sum of 12 edit features | 98.50% | 97.66% |
| Unit edit weights with human contributions | 100% | 97.66% |
| Remove learned edit residual | 79.17% | 75.78% |
| Remove story | 98.38% | 97.66% |
| Remove visual or sync individually | 100% | 97.66% |

The original challenge result was 94.01%. Inspection revealed that arrival
time alone missed 14 instances of partial opening silence. The revised hook
measure catches them. This is a regression test after that change. The
remaining nine ties have byte-identical MP4 and SRT files. In those cases,
rotating an already frozen cutaway changed nothing. We retain the ties
for comparability. There are **zero competing directions** among the 12
edit measurements on that challenge. Both tables show defect sensitivity,
with no ranking advantage over replacing learned weights with ones
while retaining the human contributions.

### Does learning the edit weights change anything?

For each of the 12 held-out briefs, compare each single fault to every
two-fault combination that excludes that fault. This is an exhaustive
cross-comparison of the familiar stress-test exports. It tests whether the
ranker identifies the export with **fewer injected faults**. For example,
a wrong insert can compete with a misplaced cut plus delayed subtitles.
An editor may reasonably prefer the two smaller mistakes. No viewer votes
are inferred. All weights were fitted on other productions with nested
faults only. The comparisons here have no fault in common. The test is
exploratory and reuses the public stories.

| [Orderings recovered](../training/contrast.json) | All 1,440 | 1,217 with conflicting edit evidence |
|---|---:|---:|
| Learned utility | 82.99% | 79.87% |
| One nearest neighbor | 96.18% | 95.48% |
| Three nearest neighbors | 99.24% | 99.10% |
| Inverse development SD, same human components | 79.51% | 75.76% |
| Mean edit weight, same human components | 76.46% | 72.14% |
| Unit edit weights, same human components | 75.97% | 71.73% |
| Sum of the 12 measurements only | 74.10% | 69.35% |
| Human components alone | 69.17% | 65.98% |
| Deterministic checks alone, 78 points | 76.04% | 72.88% |
| Edge loss | 72.15% | 68.04% |

A conflict requires at least one positive and one negative feature
difference. Giving every feature the fitted mean weight preserves the
total coefficient mass. The gain over this comparator is 6.53 percentage
points with a paired 95% bootstrap interval of 5.56 to 7.50 points.
Resample the **six stories** 5,000 times, keeping both briefs and every
comparison of shared clips together. That small number of groups limits
generalization. The [export hashes and check scores](../training/checks.json)
allow auditing which films were reused. The verifier never supplies a
learning target or feature.

### Can a lookup table do better?

Yes, for familiar faults. The development renders have a recognizable
signature. Score each by its fraction of wins in the original 576 training
comparisons. Use the closest 12-dimensional edit vector in Euclidean
distance or average over the first three. Stable file order breaks ties in
distance. Neither version uses intervention names. The inverse SD baseline
uses the distribution of all 400 development renders, with a floor of
10⁻⁷ and weights normalized to the same sum as the learned coefficients.

A three-neighbor lookup achieves 99.24% on the competing-fault test.
Its 69.27% on the separate 192-pair sensitivity challenge shows how poorly
the same shortcut can transfer. The linear utility also loses accuracy
when the relative severity of two kinds of fault changes.

### New sources with unfamiliar combinations

Freeze the evaluator, change the source seed, topics and background
generator, then cross the eight stress-test faults on six new productions.
For each of 12 briefs render one control, eight single defects and eight
double defects. Pair each single with all six double defects that do not
contain it. This produces 576 comparisons from 204 fresh exports. The
editorial template and renderer are shared with the training lab. The
operators were absent from training, but known from the earlier regression
test. This exercise measures transfer under a change in fault distribution.

| [Orderings recovered](../training/generalization.json) | All 576 | 545 conflicts |
|---|---:|---:|
| Learned utility | 69.97% | 68.26% |
| One nearest neighbor | 66.58% | 64.68% |
| Three nearest neighbors | 66.84% | 64.95% |
| Inverse development SD, same human components | 71.53% | 69.91% |
| Mean edit weight, same human components | 72.40% | 70.83% |
| Unit edit weights, same human components | 72.57% | 71.01% |
| Sum of the 12 measurements only | 68.23% | 66.42% |
| Human components alone | 66.84% | 64.95% |
| Deterministic checks alone, 78 points | 70.49% | 69.72% |
| Edge loss | 70.49% | 69.08% |

The learned ranker beats three-neighbor retrieval by 3.13 percentage
points [2.26, 4.25] and loses to unit weights by 2.60 points [1.74,
3.47]. The difference from deterministic checks is −0.52 points [−1.39,
0.35]. These intervals describe resampling the six new productions with
the fault mix fixed. Counting faults weights a single typo and a long
audio drift equally. There is **no consistent advantage for learned
weights** across these tests. Retain the model and publish this negative
result. Tuning against this split would need another independent test.

### Human validation of the complete reward

[Study design](../training/study.json) · [Unlabelled estimates](../training/margins.json) · [Collection procedure](PROTOCOL.md#complete-edit-trade-offs)

Complete edits raise a different question. Would a viewer accept
slightly late captions to avoid losing part of the narration? The
frozen viewer study covers six sources with competing edits and balanced,
blinded playback. All 18 pairs have opposing edit signals. The fitted and
unit-weight models with the same human components disagree on seven.
No completed ballots are included. The fitted human
components target distinct tasks. Until complete-edit ballots exist the
combined utility is **uncalibrated for viewer choices**. An experimental
calibration must report its sample size, conditional agreement, probability
error, uncertainty and independent rater agreement when available.

## Reproduce

The normal installation needs no training network access. From the checkout
these commands regenerate metrics and weights from the checked-in vectors.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
uv run --frozen python -m training.panels
uv run --frozen python -m training.joint
uv run --frozen python -m training.contrast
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
uv run --with espeakng-loader==0.2.4 python -m training.transfer runs/transfer
uv run python -m training.contrast --measure runs/test-source runs/lab/exports/test
```

Run the two offline fits and the contrast analysis again. See [licenses](SOURCES.md) before using
any trained bundle. Only code is MIT across the entire repository.
