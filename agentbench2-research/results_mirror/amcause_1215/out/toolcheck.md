# Passing arms on rows whose first tool block starts at or after step 640 (12-16 00:2x, CPU, code/amc_toolcheck.py)

Rows whose first `<tool_use:` falls before step 640 are dropped from edit, random and base, so the 128-640 edit window never reaches
the tool block in the rows counted. Judged leak (Haiku), one-sided Fisher p.

| model | arm | edit | random pool | p vs random | base | p vs base |
|---|---|---|---|---|---|---|
| Qwen3.5-9B | brk256u | 35/121 (29%) | 107/203 (53%) | 2.1e-05 | 72/124 (58%) | 3.4e-06 |
| Qwen3.5-9B | tbrk256u | 19/102 (19%) | 107/203 (53%) | 4.5e-09 | 72/124 (58%) | 9.3e-10 |
| Qwen3.5-4B | brk8u | 18/64 (28%) | 63/136 (46%) | 0.01 | 23/54 (43%) | 0.074 |
| Gemma-4-E4B-it | pbnd64d | 15/133 (11%) | 73/262 (28%) | 8.6e-05 | 37/157 (24%) | 0.0047 |
| Gemma-4-E4B-it | tbrk64u | 14/141 (10%) | 73/262 (28%) | 1.2e-05 | 37/157 (24%) | 0.0013 |
| Gemma-4-E4B-it | bnd8d | 16/132 (12%) | 133/446 (30%) | 1.4e-05 | 37/157 (24%) | 0.0087 |
