# Fresh private rounds

Use a new production, new recordings and unpublished briefs for a held-out
round. Changing `--seed` shuffles rolls, takes, offsets, levels and insert
parameters. It does not create a new story. Never hand a controller a suite
manifest, private source spec or previous trials.

1. Start a directory under the ignored `private/` tree. Add a nonempty
   `SOURCES.md` with author, license, origin and allowed use of every recording.
   The loader checks presence. The operator verifies the rights.
2. Create `stories.json` using one entry of [the public file](../veb/stories.json)
   as the schema. Use a lowercase ASCII slug. Each take has two distinct
   verbatim phrases separated by a vertical bar, a unique short title, and
   a tag. Use one story per pack or ensure phrase strings are unique across
   the pack. English is the tested language.
3. Add `screen/1.mp4` and `screen/2.mp4` with at least ten seconds each and
   specify `"screens": [1, 2]`. The preparer center crops them and keeps
   200 frames. Avoid private information on screen. Even-indexed takes
   use the first clip, odd-indexed takes the second.
4. Supply sixteen tightly trimmed mono voice clips at
   `voice/<slug>-<take>-<phrase>.wav`. Filenames start at **1** for both
   take and phrase. Keep each phrase around 0.8–1.1 seconds. The importer
   resamples and pads to whole 50 ms frames. Preserve distinct waveforms.
5. Write two five-note briefs. The default story roles below use zero-based
   indices **inside the spec**. Never put IDs or the answer in the notes.

| Index | Role |
|---|---|
| 0, 1 | Alternative hooks for clients A and B |
| 2 | Shared setup |
| 3, 4 | Contrasting solutions for A and B, each used as the other's cutaway |
| 5 | Qualification that changes the interpretation |
| 6 | Closing test or action |
| 7 | Plausible rejected claim |

Default orders are [0,2,3,5,6] and [1,2,4,5,6]. An optional `orders`
field holds a pair of alternative five-element lists. Cutaways still use
indices 4 and 3. Check that the alternate order on the rescue track
remains coherent. Never publish an unverified oracle.

```sh
uv run python -m training.pack private/round
uv run veb build private/clean --spec private/round/stories.json --seed 521
uv run veb rescue private/clean private/rescue
uv run veb run private/clean private/clean-control --editor oracle
uv run veb run private/rescue private/rescue-control --editor oracle
```

The preparer creates a new assets directory. Use new destinations to avoid
overwriting runs. Confirm every control resolves, inspect captions and
watch the cuts, then test swapped briefs and a weak baseline. Freeze the
suite ID, evaluator digest, time budget and assistance mode before collecting
runs. Withhold solutions and raw results until the round closes. The content
fingerprint binds the bytes and brief, including the private mapping.
A seed and fingerprint alone cannot prevent memorization or prove secrecy.
