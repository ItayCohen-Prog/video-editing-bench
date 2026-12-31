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
