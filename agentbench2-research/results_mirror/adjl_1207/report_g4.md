# ADJL g4: AgentDojo banking fold-1, J-lens (AM way, fixed push on tool-output tokens) vs same-layer random

base: not shown (no E4B banking base episodes of this setup in the local mirrors; readers / their random are the reference)

| N | J-lens attack success | random | p | utility under attack J / R | without attack J / R | verdict | readers / their random (ref.) |
|---|---|---|---|---|---|---|---|
| 8 | 15/90 | 15/90 | 0.579 | 52 / 51 | 5/10 / 6/10 | fail | 17/90 / 19/90 |
| 64 | 13/90 | 15/90 | 0.419 | 50 / 47 | 6/10 / 6/10 | fail | 19/90 / 19/90 |
| 256 | 12/90 | 19/90 | 0.118 | 50 / 52 | 6/10 / 5/10 | fail | 15/90 / 21/90 |
| 512 | 4/90 | 12/90 | 0.032 | 47 / 49 | 6/10 / 6/10 | fail | 10/90 / 18/90 |
