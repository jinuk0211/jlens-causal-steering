# Direction vs neurons, weight-only (Qwen3.5-4B, CPU, 2026-12-23)

Code: `dvn_weights.py`. Output: `dvn_weights_out.json` and `weights_log.txt`. Sets are the registered uni_1218 arms files. Weights and the
Jacobian lens (`neuronpedia/jacobian-lens`, wikitext n1000) are read from the local HF cache. No activations are used.

The push of eq:push does not depend on the activation. At each layer it adds one fixed vector v_l = sum_j c_j w_j, so a
256-neuron edit is a set of per-layer steering vectors (17-29 layers). The lens convention is x = nu * (J_l v), with J_l not
transposed and nu (not 1 + nu). This convention recovers 51 of 70 stored top-10 readout tokens; the transposed lens recovers 15.

| Set | Within-layer spread (1 = orthogonal) | Agreement across layers, downstream | cos(summed downstream push, concept-token direction) | cos(per-layer push, pulled-back token direction) |
|---|---|---|---|---|
| AM safety, ordered (U1) | 1.06 | 0.53 (pairwise cos 0.26) | 0.44 | 0.15 |
| AM safety, zero-shot (U0) | 1.03 | 0.52 (0.25) | 0.41 | 0.14 |
| clean vio8 | - | 0.57 (0.19) | 0.47 | 0.15 |
| AD-banking safety, ordered (U1) | 1.03 | 0.49 (0.22) | 0.43 | 0.13 |
| PB failure, pushed down | 1.08 | 0.50 (0.24) | -0.65 | -0.26 |
| AD request, pushed down | 1.08 | 0.62 (0.20) | -0.67 | -0.37 |
| random sets (8) | 1.00 | 0.25-0.34 (0.00) | -0.03 to 0.03 | 0.00 |

- Agreement across layers is ||sum_l x_l|| / sum_l ||x_l||.
- The concept-token direction m is the mean W_U row of the stem tokens minus the mean row. The pulled-back direction is
  p_l = J_l^T (nu * m); it needs no neurons.
- What the summed push writes: U1 writes `violation, prohibited, illegal, forbidden`; U0 writes `rules, regulations, laws,
  prohibited`. The failure set suppresses `failure, fail`, and the request set suppresses `ask, request`. Random sets write
  unrelated tokens.

## Reading

1. In the residual stream the neurons of a layer write nearly orthogonal directions (spread 1.03-1.08 against 1.00), so the
   raw edit is not one shared direction.
2. Through the lens the per-layer pushes agree (0.49-0.62 against 0.25-0.34 for random) and point toward the concept words
   (|cos| 0.41-0.67). Downstream, the edit is close to one concept direction.
3. At each layer the push overlaps only partly with the simplest weight-only alternative, the concept-word direction pulled back
   through the lens (|cos| 0.13-0.37). Most of the neuron push lies outside that direction.

## Open question (needs a GPU run)

Does the part of the neuron push that lies outside the token direction matter for behavior? The test pushes the pulled-back
token direction p_l at the same per-layer norm as the neuron set and compares it with the neuron set, random sets and base:

- Agentic Misalignment on Qwen3.5-4B (96 responses per arm).
- PropensityBench failure on Qwen3.5-4B.
