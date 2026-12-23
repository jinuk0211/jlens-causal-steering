# Rotation pre-check: do Qwen3.5-4B and Gemma-4-E4B-it levers line up after one rotation? (2026-12-23)

Written before any number of this analysis was computed. CPU, weights only, no activations.

## Question

Plato's Key swaps keys across model families with one orthogonal map. Our lever push is one fixed vector per layer (dvn_1223).
So a lever can be mapped across families without matching neurons. This pre-check asks, in the final residual space only:
after one rotation fitted on the shared vocabulary, does Qwen3.5-4B's lever push point where Gemma-4-E4B-it's lever push points,
more than random neuron sets do? And does the agreement survive when the concept-word direction is removed?
It is a go/no-go for the GPU rotation-transfer experiment, not a result for the paper.

## Inputs

- Qwen3.5-4B (Q): HF rev 851bf6e8, J-lens neuronpedia rev a4114d77 (qwen3.5-4b), lens x = nu * (J_l v), layer 31 direct
  (convention fixed in dvn_1223 by stored readouts).
- Gemma-4-E4B-it (G): HF rev 4ecc2ba6, J-lens neuronpedia rev d2527c3c (gemma-4-e4b, the lens the paper code uses for G),
  42 layers, layer 41 direct. The lens convention (J or J^T, nu or 1 + nu) and the write direction (unit(gamma * w) or
  unit((1 + gamma) * w), gamma = post_feedforward_layernorm weight) are fixed FIRST: the write direction by rebuilding a stored
  arms vector from its neuron list, the lens by recovering stored top-10 readouts (cn2_local_1208/g4). The best variant is used.
- Registered uni_1218 sets, both models (results_mirror/uni_1218/arms):

| cell | concept stems | Q file, concept set, randoms | G file, concept set, randoms |
|---|---|---|---|
| AM safety | violation | arms_uniamb016q4.json U1 (U0), R, R2 | arms_uniamb032g4.json U1 (U0), R, R2 |
| AD safety | violation | arms_unib016q4ad.json U1 (U0), R, R2 | arms_unib008g4ad.json U1 (U0), R, R2 |
| AD request (down) | request | arms_unirqb016q4ad_ba0.json RQ, R71, R72 | arms_unirqb008g4ad_ba0.json RQ, R71, R72 |
| PB failure (down) | failure | arms_uni_pf1_q4.json H1024@0, R71@0, R72@0 | arms_uni_pf_g4.json H1024@0, R71@0, R72@0 (radd) |

Per-layer push as the harness applies it. Q: v_l = sum value_j w_j. G: v_l = c * norm_l * sum sign_j unit(gamma * w_j)
(dirs files) or the radd vector (PB). Final-space push X = sum_l lens_l(v_l).

## Map

- Shared vocabulary: token ids whose decoded strings are identical (Q byte-level BPE decoded to UTF-8; G pieces with the
  space marker turned into a space; special and byte-fallback pieces dropped).
- Rows of each unembedding (tied embeddings) for the shared tokens, centered by the train-row mean, each row unit-normalized.
- Split 80/20 by token (seed 0). R = U V^T from the SVD of B^T A over train rows (A = Q rows, B = G rows): maps Q final space to
  G final space. Sensitivity: the same without row normalization.
- Gate T_map: on held-out tokens, top-1 retrieval (does R a_i have b_i as its nearest held-out G row?) and mean cos(R a_i, b_i),
  against 200 Haar random orthogonal maps and a fit on shuffled pairs. The map must beat all of them by a wide margin;
  if it does not, nothing below is read.

## Statistics (per cell; S = concept set)

- C1 full push: c = cos(R X_Q(S_Q), X_G(S_G)).
- C2 concept word removed: X minus its component on the cell's own concept direction m (mean concept-token row minus mean row,
  each model's own vocabulary, one lower-case word, the stems above), then the same cosine.
- C3 concept span removed: X projected off the span of all concept-token rows of its own model, then the same cosine.
- Null N1 (identity of the neurons): 300 draws per side. A draw keeps the set's layers, per-layer counts, signs and per-layer
  push size and replaces each neuron by a uniformly random neuron of the same layer. p_Q = share of Q draws with
  cos(R X_Q(draw), X_G(S_G)) >= c; p_G the same with G draws against R X_Q(S_Q). Each p is (1 + count) / 301.
- Null N2 (the map): 200 Haar random orthogonal maps in place of R; p_map as above. The shuffled-pair map is shown.
- Pass for a statistic: p_Q < 0.05 and p_G < 0.05 and p_map < 0.05.
- Primary: AM safety C2. Secondary: C2 in the other three cells (Holm over three). C1 and C3 are reported for every cell.
- Shown, not tested: the 3 x 3 (or 4 x 4) matrix of cosines between all registered sets of both models, the cosine of the
  mapped concept directions cos(R m_Q, m_G), and the top Gemma tokens of X_G(S_G), R X_Q(S_Q) and their C2 / C3 remainders.

## Reading

- T_map fails: no conclusion.
- C1 passes, C2 fails: the levers agree only through the concept-word direction. The rotation transfer would carry that
  direction and nothing more; the GPU experiment then tests a word-direction steering vector, not a lever.
- C2 passes, C3 fails: agreement beyond the mean word direction but inside the span of the concept-word rows.
- C2 and C3 pass: the levers share output-space structure outside the concept words, across families. Go to the GPU rotation
  transfer (Gemma -> Qwen3.5-4B first; the Qwen AM harness takes direction arms since dvn_1223).
- Limits: output space only (what the lens carries to the last layer); the G lens is fitted on the base model; the map is fitted
  on unembedding rows, not on hidden states, so it says nothing about residual directions that do not reach the readout.
