# Design record

## 1. Test an edit decision twice

[Timeline-Bench](https://timelinebench.tensortest.com/about) already tests entire
deliverables against briefs and calibrates a judge panel on working editors.
[FrontierCutBench](https://arxiv.org/abs/2612.29424) spans exact, reference-guided
and open briefs. A smaller collection of open briefs scored by another panel
would be hard to validate independently. Instead, give two clients **the same
rushes**. Change the hook, the claims they want supported, the acceptable
takes and the rhythm. Report both one-cut quality and how often the editor
satisfies *both* clients. A polished default reel should fail its counterbrief.
Use tech explainers, where reading the wrong number or dropping a qualifier is
a consequential error. This trades away free-form direction for identifiable
mistakes. A mandatory flat render keeps the toolchain open. An EDL can help
debug an edit, but earns no credit by itself.

## 2. Learn one component where human data actually exists

[DOVER](https://arxiv.org/abs/2211.04894) separates photographic appeal from
technical quality. [VBench++](https://arxiv.org/abs/2411.13503) and
[VideoReward](https://arxiv.org/abs/2501.13918) also motivate distinct axes.
A generated-video preference model could reward motion or appearance while a
code sample becomes unreadable. The [Screen Content Video
study](https://videoprocessing.github.io/screen-content-dataset) instead
has human judgments of screen fidelity. Its [licensed release](https://huggingface.co/datasets/nickossaf/Screen-Content-Video)
provides aggregate scores from comparisons, without individual ballots.
Learn a pairwise utility on decoded, aligned video, with no filenames, method
identifiers, agent metadata or rubric scores as predictors. Learn a single
temperature on disjoint sources following [Guo et al.](https://proceedings.mlr.press/v70/guo17a.html).
Measure how often it recovers the order of **aggregate** scores. Report
proper scoring rules, reliability bins, a simple baseline and uncertainty
resampling whole sources. No individual rater agreement can be recovered.

The data authors found general-purpose metrics competitive. A learned model
must therefore earn its place against a transparent alternative. Keep the
learned contribution small, expose it separately and require a source match.
[Reward overoptimization](https://arxiv.org/abs/2210.10760) and
[position effects](https://arxiv.org/abs/2406.07791) argue against making any
one proxy the whole score. No language model grades the work. A separate
blind comparison protocol is needed to validate editing taste on these tasks.

## 3. Separate editorial ground truth from execution

Borrow the agent/verifier separation and artifact boundary from
[Harbor](https://docs.harborframework.com/tasks/configuration) and the
tool sandbox pattern from [Inspect](https://inspect.aisi.org.uk/sandboxing.html).
A small Python runner is sufficient for media decoding, timing evidence and
an offline run. Use [Bubblewrap](https://github.com/containers/bubblewrap)
for Linux workspaces with no network and separate the model client from the
commands it proposes. No ambient home directory, API credentials or answer
keys in the editor. Never silently downgrade isolation. Use a VM around the
whole evaluation for hostile workloads.

## 4. Refresh the underlying material

[LiveBench](https://arxiv.org/abs/2406.19314) refreshes questions to reduce
contamination. A random seed on a public task only tests robustness to
permutations. Provide a private authoring path for new clips and claims,
record content fingerprints and keep private packs out of the public tree.
The public suite is development material. No immunity claim.

## 5. Spend and provenance

Use CPU decoding, original synthetic speech and graphics, and CC BY screen
recordings. No paid APIs, training services or cloud GPUs. Preserve short
captions and retake removal as skills from [subthis](https://github.com/ItayCohen-Prog/subthis)
and short-form production practice. Use source transcripts so an ASR service
is unnecessary. The public inputs must be buildable without private footage
or a vendor login. MIT covers project code. Dataset terms are separate.

## 6. Separate planning from recovery and execution

The first experiment on the clean suite ([trial data](../results/clean/greedy.json))
showed that greedy lexical matching could pass eight of twelve briefs using
the rendering kit. The supplied timings and exposure offsets did much of
the work. Keep that result as a planning baseline. Add a [rescue
track](../results/rescue/) with per-take timecode slips, a physical sync
signal, unlabelled luma offsets and per-transition revision notes. A matching
policy without measurement resolves zero. The same choices with signal
recovery resolve nine. The intervention changes several things at once.
Only the comparison between matching and signal on the same rescue inputs
isolates the effect of the repair code. Require explicit separation of
assisted and unaided protocols to avoid comparing tools as if they were
model improvements. This follows the agent-plus-harness framing of
[Timeline-Bench](https://timelinebench.tensortest.com/about).

## 7. Keep the simple fit and disclose its strongest competitor

The nonnegative ranker put all its weight on edge loss. The [single-feature
analysis](../training/metrics.json) shows exactly equal ranking accuracy for
this raw statistic. The learned model contributes feature selection and a
calibrated probability scale. Fitting a more expressive model after seeing
the held-out results would compromise this split. Reserve new recordings
for that comparison. The 90/10 diagnostic weighting, anchor, thresholds and
paired ranking are explicit design choices for this suite. No human rater
endorsed these constants. Report the model separately and enable actual
edit-level blind review. Total API and GPU rental spend for the published
experiments was USD 0.

## 8. Evaluate policies through a common tool boundary

A rendering helper can hide most of the task. Keep the assisted label,
give every model the same public bin and one shell tool, and run both
input conditions. Follow the distinction between agent and environment
in [Inspect](https://inspect.aisi.org.uk/agents.html). Use the
[Claude Code print interface](https://code.claude.com/docs/en/cli-reference)
as a text policy with native tools and customization disabled. Only
Bubblewrap runs returned commands. No private briefs, credentials or answer
keys go in messages. The model sees shell observations and chooses when to
stop. Keep failures and wall-clock timeouts in the denominator.

Budget for this experiment is existing subscription capacity only. Use
local CPU for fitting, no cloud GPU and no metered API key. Validate the
CLI first, cap each call, and budget at most five calls per edit for two
policies across 24 cases plus installation checks. Record reported model,
tokens and the CLI's USD equivalent separately from incremental API spend.
A subscription is a limited resource. Do not interpret an equivalent price
as an invoice or compare it to zero local electricity cost.

## 9. Treat the original fit as a fidelity diagnostic

V0.1's 83.88% was exactly reproducible with raw edge loss. Keep the frozen
fit and its split for a two-point fidelity check. It cannot adjudicate the
order of words or whether a cold-start caveat survived. Score editorial
quality with a distinct model and train on different sources. In particular,
the [PEAVS study](https://arxiv.org/abs/2404.07336) separates estimated lag
from how objectionable that lag is to viewers. The
[SubER experiments](https://aclanthology.org/2022.iwslt-1.1/) find timing and
segmentation relevant to subtitle judgments. Use an explicit spoken-word
clock and a sidecar with real timing changes. The
[MEDit-Bench annotations](https://huggingface.co/datasets/kattyan/MEDit-Bench)
let us test a different decision, which shots support the intended message.
The trade-off for this panel is a noncommercial license on the story weights.

## 10. Prefer modest claims to manufactured ground truth

[Timeline-Bench](https://huggingface.co/datasets/tensortest/timelinebench)
reports professional comparisons but does not distribute the corresponding
agent renders. The [LH-Bench task](https://huggingface.co/datasets/metaphilabs/remotion-video-preferences)
does give links. Requests for the candidate videos returned access errors.
Using winners, agent IDs or after-the-fact rationales as model inputs would
leak judgments. No training on either benchmark.

The first 5 Hz luma model failed on [Contra Labs' six product
families](https://huggingface.co/datasets/contralabs/HumanCreativityBenchmark).
A nine-frame [CLIP](https://huggingface.co/Xenova/clip-vit-base-patch32)
pilot with prompt alignment and quality probes on those same folds was
also near chance. Keep the reproducible negative result. Omit the CLIP
dependency and its 149 MiB of weights. Move to a separate corpus of
[direct aesthetic votes](https://huggingface.co/datasets/Rapidata/text-to-video-human-preferences-823k)
and fix the same compact luma feature schema before fitting. Choose the
seven single-output families with unique preview IDs across prompts to
bound CPU and network use. Hold out all variants of each prompt together.
Generated previews can carry style or compression shortcuts. A win on that
panel cannot demonstrate general video editing skill.

Freeze human-supervised utilities, then train a residual on a separately
rendered corpus. This makes failure attribution possible. A generated error
is a weak preference label. Keep those rows out of human agreement and
calibration. Early single- and double-fault evaluation saturated, so log an
additional experiment on subtler, unseen fault families. The additional
experiment reuses the held-out productions and is exploratory. No tuning
on either stress test. Keep strict delivery gates primary. The twenty-point
weight and the display anchor are benchmark choices. Blind ballots enable a
separate fit on complete delivered cuts when human viewers participate.

## 11. Challenge the strongest trivial alternative

An independent review found that unit weights with the three frozen human
components replicated both intervention results. The original tests mostly
add errors to a single cut. They barely exercise trade-offs. Record that
negative control, preserve all nine byte-identical challenge cases, and
make the opening speech detector sensitive to partial loss. The latter
change followed inspection of the 94.01% result. The revised 97.66% is
therefore a regression measurement. It supersedes the earlier decision to
leave this particular test untouched. No held-out vectors entered fitting.

Compare every non-overlapping single and double fault on the held-out
stories. Include the raw feature sum, unit and magnitude-matched weights
with human components, the original sharpness statistic and the independent
78-point checklist. Count distinct interventions as a transparent target
for this experiment alone. Individual interventions can differ greatly
in impact. Models cannot earn a viewer-preference claim from this test.

[TimelineBench's viewer study](https://timelinebench.tensortest.com/docs/human-study)
compares whole cuts with audio, while its [paper](https://timelinebench.tensortest.com/paper/timeline-bench.pdf)
warns about transferring validation at the agent level to individual
judgments. Use whole-cut A/B ballots and hold out both commissions from a
production during calibration. The two Claude policies rarely submitted
different playable exports on the same case. Freeze a separate stimulus
panel with competing defects. Separate fixed comparisons from cases selected
for disagreement. Publish a hash inventory before unblinding. Avoid claiming
inter-rater reliability from a single participant. Use only consented votes.

## 12. Keep installation probes out of the leaderboard

The [fresh-install receipt](../results/validation/sonnet.json) records a
second live run of the two public profile briefs on revision
[e177bc7](https://github.com/ItayCohen-Prog/video-editing-bench/commit/e177bc7671e640bc1c121e7e96e4dfd7710c9c22).
It used the README's Python 3.12 installation, a separate virtual environment
and a signed-in Claude Code subscription. Sonnet 5.5 made eight completed
calls, passed both briefs and reproduced both grades on replay. Both
exports match the two reference sample MP4/SRT pairs byte for byte. The CLI
reported USD 0.2000446 equivalent, independent of the tournament and the
USD 0.0001324 login probe. No metered API key or cloud GPU was used. This
is a functionality check on the PR branch. Replacing either one-shot trial
with the validation result would give the policy an extra attempt.

## 13. Test for memorized defect signatures

A second independent review reproduced a much stronger baseline using the
same weak labels. Estimate the fraction of wins per development export.
Predict that fraction using either the closest example or the mean of the
three closest examples in unscaled 12-dimensional edit space. No question,
editor name or fault identifier enters the distance. Ties in distance use
stable development file order. Report both baselines, including on the
viewer panel. The method performs very well with the same injected faults.
Changing just the source topic did not prevent a shortcut.

Keep the reward frozen. Measure transfer on six other source stories using
a different FFmpeg pattern and eight fault families excluded from fitting.
Reuse the intervention-count target, the full Cartesian contrast and the
conflict subset. The [generation protocol](../training/transfer.py) was
committed before measuring. The transformations were previously used to
diagnose sensitivity on public sources. No claim of blind algorithm
selection, natural error frequencies or validation of human preference.
The gap between internal and external performance is a known risk in
[distribution-shift evaluation](https://proceedings.mlr.press/v139/koh21a.html).
