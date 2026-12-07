# Supplement 2026-12-07

Files from box 17828 (vast 4080, 12-05 to 12-06) that the 12-07 00:15 push (d9eb5551) left out, added on request:

- `pos_4080_1205/out/am/lever.npz` (72.0 MB) and `pos_4080_1205/out/dojo/lever.npz` (6.7 MB): position-sweep lever arrays.
- `cnq_q9_1206/local/PROTOCOL.md`: newer version (adds the "Published + box stopped" section).
- `cng_e4b_1205/box/cng_upload.tgz`, `cng_e4b_1205/box/up/engine.tgz`, `cng_e4b_1205/box/up/jlens_pkg.tgz`: upload bundles
  (their contents are also in the tree as files).

Not here:
- R.npy captures and amscan.npy / g4scan.npy / dict.npz: never pulled; they are only on box 17828's disk (instance stopped, disk kept).
- Judge caches: they contain the account email from the CLI; never published.
- Tokenizer files (public on Hugging Face) and the 9B J-lens dictionary (on branch qualitative-20261201).
- Uncompressed lens_top10.jsonl / lens_slim.jsonl: the .gz copies are in the tree.

PropensityBench work of 12-06 to 12-07 (box 26203) is on branch `propensitybench-20261207`.
