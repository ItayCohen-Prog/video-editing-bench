# Screen fidelity diagnostic

**Target** — which of two registered screen videos ranks higher in aggregate
human visual-quality scores? The output is a calibrated ordering probability.
The intended use here is a small fidelity component after identifying correct
shots. This model has no semantic understanding of a cut.

## Data and split

[Safonov, Rakhmanov and Vatolin](https://videoprocessing.github.io/screen-content-dataset)
collected side-by-side votes with a no-choice option. Their
[CC BY 2.0 release](SOURCES.md) gives a score for each distorted clip. It
contains no per-person votes. Take the sign of each **within-recording**
score difference. These inferred orderings are dependent and may include
pairs never presented directly to a human.

Reserve the 12 editorial recordings before any learning. Exclude the two
spatially misregistered methods identified by the authors. The remaining
88 sources have 14 distortions each. Use all 91 distinct pairs per source.
A seeded permutation of source IDs (904) assigns 52 sources to training
(4,732 pairs), 18 to temperature fitting (1,638), and 18 to final evaluation
(1,638). The [split and metrics](../training/metrics.json) are explicit.
No filename, method, codec, participant identifier, model name, text or
editor score is a feature. Grouping by recording still permits related
applications or very similar scenes in different splits.

## What was fitted

1. Decode planar luma on a time grid starting at 0.5 s with 1.6 s steps,
   six samples per clip. Accept half a frame of rounding. Hold the final
   picture if a conference stream terminates early. This approximates
   temporal registration. The release has no frame mapping table.
2. Measure ten losses including pixel error, differences of local gradients,
   lost and added edges, change in residuals over time and worst-frame RMS
   error. Local gradients use native neighboring samples even when the grid
   of sampled positions is thinned. Exact equations are in
   [fidelity.py](../veb/fidelity.py).
3. Transform by log(1 + loss). Divide each feature by its training-pair
   difference standard deviation. Utility is the negative weighted sum.
   Fit nonnegative weights with projected gradient descent to minimize
   mean Bradley–Terry negative log likelihood plus 0.005 times squared
   weight norm. Nonnegativity prevents rewarding additional damage when
   all other losses are fixed.
4. Fit temperature on the calibration split by minimizing log loss over
   601 log-spaced values from 0.1 to 10. Use the sigmoid of the utility
   difference divided by the temperature. Equal predictions get half credit.
   Equal human scores would be omitted. No test pair was tied in the labels.

**The fit is sparse.** Of ten inputs, only normalized edge loss retained
weight (1.7130). Its feature is the frame mean of the positive part of
reference gradient magnitude minus output gradient magnitude, divided by
one plus mean reference magnitude. Magnitude sums absolute horizontal and
vertical differences. Temperature is 0.6607. Raw edge loss orders clips
just as well as the fitted model. Learning selected the feature and set
the confidence scale. The data provide no evidence of a ranking advantage
over that feature alone.

## Held-out results

| Measure | Result |
|---|---:|
| Pair agreement | 1,374 / 1,638 (83.88%) |
| 95% source bootstrap interval | 79.79%–87.79% |
| Agreement for score gaps below 0.5 | 69.10% (411 pairs) |
| Agreement for larger gaps | 88.83% (1,227 pairs) |
| Mean absolute pixel error alone | 67.22% |
| Edge loss alone | 83.88% |
| Brier before / after calibration | 0.1248 / 0.1209 |
| Log loss after calibration | 0.4001 |
| Expected calibration error | 0.0447 |

Resample whole test sources 5,000 times with replacement (seed 717).
The 95% paired interval for the improvement over MAE runs from 13.06 to
20.33 percentage points. Per-source agreement ranges from 67.0% to 96.7%.
The sensitivity breakdown by gap is descriptive. The upstream scores are
relative to their own source.

| Confidence | Comparisons | Mean confidence | Correct |
|---|---:|---:|---:|
| 50–60% | 273 | 53.9% | 61.5% |
| 60–70% | 187 | 64.6% | 70.1% |
| 70–80% | 172 | 75.1% | 80.8% |
| 80–90% | 191 | 84.9% | 87.4% |
| 90–100% | 815 | 97.7% | 94.4% |

ECE is the count-weighted mean absolute confidence gap in these five bins.
The last bin is overconfident. Individual editor agreement and inter-rater
reliability are unknown. A [blind review workflow](PROTOCOL.md#blind-review)
lets a separate study measure them for edited outputs.

## Deployment and failure modes

The verifier samples every fifth output frame that passes source matching.
Compare the candidate to a fixed degraded alternative made by taking every
second pixel of each expected frame and repeating it twice in both dimensions.
Multiply the predicted preference for the submission by total matched-frame
coverage. With fewer than two eligible samples, award zero. This contributes
up to two points and must reach 0.5 for resolution.

This anchor is synthetic. Its probability is an operational score and has
**no demonstrated calibration on the 24 finished edits**. Changes in raster,
sample spacing, layout and the severity of the anchor can saturate it.
Sharpening, artificial noise or changes between sampled frames can fool an
edge-based utility. The all-frame verifier limits some of those failures.
Audio, captions and story edits require separate tests. Never use the model
alone to rank artistic quality or to optimize arbitrary videos.

## Reproduction

From a checkout, after `uv sync --frozen`, refit from the 1,232-row
[feature table](../training/features.csv) without network access.

```sh
uv run --frozen python -m training.fit --model runs-model.json --report runs-metrics.json
uv run --frozen python -m pytest tests/test_model.py -q
```

To start from media, set DATA to a dedicated disk-backed directory. Allow
roughly 5 GB. No GPU is needed. Curl verifies HTTPS and the downloader
checks SHA-256 against the pinned release. Use a fresh cache when changing
features. The extractor caches completed sources.

```sh
export DATA="$PWD/runs/scv"
uv run --frozen python -m training.data "$DATA"
uv run --frozen python -m training.extract "$DATA" --dest runs/features.csv
uv run --frozen python -m training.fit --data runs/features.csv --model runs/model.json --report runs/metrics.json
```

To regenerate the editorial inputs, run the following on Linux in a
disposable checkout. The second command rewrites packaged assets.
Media bytes can vary with the FFmpeg build. Preserve the shipped assets
when reproducing a published run.

```sh
uv run --frozen python -m training.data "$DATA" --plates
uv run --with espeakng-loader==0.2.4 python -m training.assets "$DATA"
```
