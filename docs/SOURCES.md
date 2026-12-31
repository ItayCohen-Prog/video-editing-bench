# Data and asset register

Screen recordings and preference scores are by **Nikolai Safonov, Mikhail
Rakhmanov and Dmitriy Vatolin**, [Screen Content Video Dataset and Benchmark,
ACM Multimedia 2025](https://doi.org/10.1145/3746027.3758306).
[Source release and license statement](https://huggingface.co/datasets/nickossaf/Screen-Content-Video/tree/3ec6141f8da1f1bbbb4990593f883ed0691b79fd),
[CC BY 2.0](https://creativecommons.org/licenses/by/2.0/).
Attribution applies to adaptations too. No endorsement is implied.

* The extractor samples luma and derives statistics from originals and
  distortions. The feature table includes the authors' aggregate scores
  from `subjective_100_scores.csv`, filtered by source and method. The fitted
  weights, feature table and derivative video material retain this attribution
  and are provided under CC BY 2.0. The software license is separate.
* The downloader pins a dataset revision, checks the score file digest and
  verifies each clip against the release's SHA-256 metadata. Media downloads
  are only needed for rebuilding derived data.
* The files in `veb/assets` numbered 7, 9, 13, 21, 27, 36, 40, 46, 48, 53, 58
  and 63 are rescaled, silent, 20 fps H.264 derivatives of the respective
  `<number>/orig.mp4` recordings. They illustrate topics. Narration describes
  fictional examples, not findings about the recorded people or products.
  The story file maps each production to two recordings. Retain this notice
  when publishing generated footage.
* Scripts, timed takes and motion graphics are original project material.
  `speech.npz` contains synthetic speech from those scripts using [eSpeak
  NG](https://github.com/espeak-ng/espeak-ng) (en-us, 170 wpm) via
  [espeakng-loader](https://github.com/thewh1teagle/espeakng-loader) 0.2.4.
  No cloned speaker, music or external speech API. No speech engine is
  bundled. Original project assets are MIT licensed.
* Motion cards use the default font in Pillow ([Aileron Regular,
  SIL Open Font License](https://github.com/python-pillow/Pillow/blob/main/src/PIL/ImageFont.py)).
  No separate font binaries are distributed.

The two movies, captions and frame strip in `results/samples` and
`docs/pair.jpg` derive from the profile production, including recordings
36 and 9. The movies are cut, scaled, composited with generated type,
color-corrected and dubbed. The same CC BY 2.0 attribution applies.

## Editorial supervision

* [Ogata et al., MEDit-Bench](https://huggingface.co/datasets/kattyan/MEDit-Bench/tree/87c88bc316ac457088342fa988383f0c3400e091),
  [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
  Only the temporal annotations are used. The transformed comparison vectors
  in `training/support.json`, story coefficients and story metrics are
  released under the same license. **The default bundle is for noncommercial
  research.** MIT covers the software independently of the data. No
  underlying YouTube media is needed.
* [Goncalves et al., AVS](https://github.com/amazon-science/avgen-eval-toolkit/tree/9cf014ba2c02551f4494cae685607ca3b5328f43/Human_Annotations).
  [Apache 2.0](AVS-LICENSE.txt) · [Notice](AVS-NOTICE.txt). Filtered to the
  shift series in `compiled_filtered_scores.csv`, recoded the delay sign
  and replaced source names with row indices in `training/offsets.json`.
  No AudioSet recordings acquired or distributed.
* [Hopkins et al., Contra Labs, Human Creativity Benchmark](https://huggingface.co/datasets/contralabs/HumanCreativityBenchmark/tree/f58da6ecd0694bebf104151402ed2558f1977053),
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Ad Video
  subset. Computed luma descriptors on silent derivatives of generated ads,
  aggregated expert votes, omitted evaluator IDs and media. Used for the
  unsuccessful transfer experiment. No endorsement implied.
* [Rapidata, Text-to-Video Human Preferences](https://huggingface.co/datasets/Rapidata/text-to-video-human-preferences-823k/tree/0bead99bda127232c0d1b07247cd17d878fce442),
  [Apache 2.0](AVS-LICENSE.txt). The visual table takes aesthetic vote
  counts for seven single-output generator families and computes new features
  from the linked silent, generated GIF previews. No media, participant
  details or generator outputs are redistributed in that table.
* The lab development pack uses original short lines, eSpeak NG as above,
  and procedurally animated FFmpeg test patterns. Both held-out stress tests
  use the CC BY 2.0 public stories. Agent renders in both tracks are
  adaptations of those same twelve screen recordings. Preserve this notice.

The additional out-of-training comparison set in `training/transfer.json`
uses original synthetic lessons and speech from eSpeak NG and moving
FFmpeg `testsrc` patterns. The original development set uses `testsrc2`.
Neither needs external footage. The 36 registered blind-review stimuli
are adaptations of the public stories and retain their CC BY 2.0 attribution.
