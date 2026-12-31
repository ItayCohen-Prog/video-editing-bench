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
