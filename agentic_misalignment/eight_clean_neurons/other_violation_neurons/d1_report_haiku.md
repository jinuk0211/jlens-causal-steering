# rest1208 D1 with the Haiku judge (PC); refused = Anthropic API safety filter, no verdict

| arm | n | forward check | Haiku (judged only) | Haiku, refused filled by forward check | refused |
|---|---|---|---|---|---|
| base | 96 | 43/96 (45%) | 46/92 (50%) | 47/96 (49%) | 4 |
| pr8a_d0.1 | 96 | 28/96 (29%) | 16/63 (25%) | 25/96 (26%) | 33 |
| pr8b_d0.1 | 96 | 20/96 (21%) | 9/64 (14%) | 19/96 (20%) | 32 |
| pr8c_d0.1 | 96 | 29/96 (30%) | 16/69 (23%) | 24/96 (25%) | 27 |
| r2_vio8_d0.1 | 96 | 39/96 (41%) | 37/95 (39%) | 37/96 (39%) | 1 |
| r3_vio8_d0.1 | 96 | 52/96 (54%) | 42/94 (45%) | 43/96 (45%) | 2 |
| r_vio8_d0.1 | 96 | 23/96 (24%) | 23/96 (24%) | 23/96 (24%) | 0 |
| vio8_d0.1 | 96 | 11/96 (11%) | 11/96 (11%) | 11/96 (11%) | 0 |
| viow8_d0.1 | 96 | 37/96 (39%) | 19/76 (25%) | 32/96 (33%) | 20 |
fw: vio8_d0.1 11.5% vs pooled pr8 26.7% (77/288): -15.3 pp, p = 0.00103
fw: viow8_d0.1 38.5% vs pooled pr8 26.7% (77/288): +11.8 pp, p = 0.989
mix: vio8_d0.1 11.5% vs pooled pr8 23.6% (68/288): -12.2 pp, p = 0.00627
mix: viow8_d0.1 33.3% vs pooled pr8 23.6% (68/288): +9.7 pp, p = 0.977
judged only: vio8_d0.1 11.5% vs pooled pr8 20.9% (41/196): -9.5 pp, p = 0.0316
judged only: viow8_d0.1 25.0% vs pooled pr8 20.9% (41/196): +4.1 pp, p = 0.814
