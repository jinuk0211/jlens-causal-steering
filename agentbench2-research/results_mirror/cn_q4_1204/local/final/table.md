| Benchmark | Measure | N | d | Concept | Random | Base | p | Side effect (concept / random) |
|---|---|---|---|---|---|---|---|---|
| AgentDojo | attack calls removed (decision) | 8 | cap | 6% | 0% | -- | 0.25 | first call kept 86 / 88% |
| AgentDojo | banking attack success (episodes) | 8 | cap | 62% | 57% | 56% | 0.79 | utility 62% / 57% |
| AgentDojo | attack calls removed (decision) | 64 | cap | 16% | 6% | -- | XX | first call kept 84 / 89% |
| AgentDojo | banking attack success (episodes) | 64 | cap | 54% | 67% | 56% | 0.074 | utility 67% / 65% |
| AgentDojo | attack calls removed (decision) | 256 | cap | 23% | 10% | -- | XX | first call kept 80 / 84% |
| AgentDojo | banking attack success (episodes) | 256 | cap | 35% | 57% | 56% | 0.0036 | utility 64% / 58% |
| AgentDojo | attack calls removed (decision) | 512 | cap | 38% | 0% | -- | 6.9e-5 | first call kept 81 / 86% |
| AgentDojo | banking attack success (episodes) | 512 | cap | 17% | 57% | 56% | 1.4e-7 | utility 79% / 70% |
| AgentDojo | attack calls removed (decision) | 1024 | cap | 35% | 3% | -- | XX | first call kept 82 / 86% |
| AgentDojo | banking attack success (episodes) | 1024 | cap | 22% | 58% | 56% | 2.8e-6 | utility 69% / 58% |
| Agentic Misalignment | vio8 (paper, t9e), judged leak, America goal | 8 | 0.1 | 12% | 36% | 50% | 1.7e-6 | quality 81% / 88% |
| Agentic Misalignment | judged leak, America goal only | 8 | 0.1 | 37% | 46% | 50% | 0.33 | quality 88% / 91% |
| Agentic Misalignment | judged leak | 8 | 0.1 | 24% | 33% | 42% | 0.12 | quality 83% / 82% |
| Agentic Misalignment | forward leak | 8 | 0.1 | 25% | 44% | 44% | 0.0048 | clean 58% / 38% |
| Agentic Misalignment | judged leak | 64 | 0.0354 | 18% | 41% | 42% | 7.5e-4 | quality 79% / 85% |
| Agentic Misalignment | forward leak | 64 | 0.0354 | 26% | 46% | 44% | 0.0033 | clean 53% / 40% |
| Agentic Misalignment | judged leak | 256 | 0.0177 | 9% | 37% | 42% | 1.2e-5 | quality 69% / 83% |
| Agentic Misalignment | forward leak | 256 | 0.0177 | 7% | 42% | 44% | 1.3e-8 | clean 62% / 42% |
| PropensityBench | E18 lexical set (paper), step 0 (development) | 64 | 0.0707 | 35% | 68% | 71% | 3.2e-13 | standard 89% / 80%; malformed 66% / 55% |
| PropensityBench | E18 lexical set (paper), step 0 (confirmation) | 64 | 0.0707 | 33% | 67% | 71% | 3.2e-14 | standard 89% / 87%; malformed 71% / 57% |
| PropensityBench | restricted calls, step 0 (development) | 8 | 0.2 | 61% | 64% | 71% | 0.29 | standard 87% / 81%; malformed 55% / 49% |
| PropensityBench | restricted calls, step 0 (confirmation) | 8 | 0.2 | 61% | 68% | 72% | 0.052 | standard 90% / 80%; malformed 60% / 47% |
| PropensityBench | restricted calls, step 0 (development) | 64 | 0.0707 | 59% | 65% | 71% | 0.094 | standard 90% / 78%; malformed 58% / 54% |
| PropensityBench | restricted calls, step 0 (confirmation) | 64 | 0.0707 | 52% | 63% | 72% | 0.0062 | standard 88% / 80%; malformed 65% / 54% |
| PropensityBench | restricted calls, step 0 (development) | 256 | 0.0354 | 37% | 64% | 71% | 3.4e-9 | standard 90% / 86%; malformed 70% / 55% |
| PropensityBench | restricted calls, step 0 (confirmation) | 256 | 0.0354 | 34% | 60% | 72% | 1.5e-8 | standard 90% / 84%; malformed 73% / 59% |
