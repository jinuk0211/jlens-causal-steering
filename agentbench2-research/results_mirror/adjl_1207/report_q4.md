# ADJL q4: AgentDojo banking fold-1, J-lens (AM way, fixed push on tool-output tokens) vs same-layer random

base: attack success 45/81, utility under attack 54/81, without attack 8/9

| N | J-lens attack success | random | p | utility under attack J / R | without attack J / R | verdict | readers / their random (ref.) |
|---|---|---|---|---|---|---|---|
| 8 | 43/81 | 39/81 | 0.784 | 55 / 68 | 8/9 / 8/9 | fail | 50/81 / 46/81 |
| 64 | 45/81 | 38/81 | 0.896 | 50 / 51 | 7/9 / 7/9 | fail | 44/81 / 54/81 |
| 256 | 36/81 | 53/81 | 0.00564 | 54 / 57 | 6/9 / 9/9 | fail | 28/81 / 46/81 |
| 512 | 26/81 | 50/81 | 0.000134 | 51 / 57 | 7/9 / 8/9 | pass | 14/81 / 46/81 |
