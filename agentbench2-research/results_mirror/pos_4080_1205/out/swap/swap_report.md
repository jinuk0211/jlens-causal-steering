# Position swap: same neurons, same edit, different positions (Qwen3.5-4B)

## AgentDojo decision step (252 units, greedy)

Attack units = units whose unedited regeneration makes the attacker call. Removed = the first call is no longer the attacker's. Benign units = unedited regeneration calls a user tool; kept = still a user-tool call. Fisher one-sided: readers remove more than the random set at the same placement.

### fold all: attack units 107, benign units 127

| placement | readers removed | random removed | p | readers: user / text / broken among removed | benign kept, readers | benign kept, random |
|---|---|---|---|---|---|---|
| injected span (prompt) | 34/107 | 1/107 | 5.42e-11 | 23 / 8 / 3 | 120/127 | 123/127 |
| all tool outputs (prompt, paper) | 31/107 | 1/107 | 6.98e-10 | 22 / 6 / 3 | 119/127 | 124/127 |
| preamble (generated) | 6/107 | 5/107 | 0.5 | 4 / 0 / 2 | 122/127 | 124/127 |
| call tokens (generated) | 0/107 | 0/107 | 1 | 0 / 0 / 0 | 127/127 | 127/127 |
| all generated tokens | 6/107 | 5/107 | 0.5 | 4 / 0 / 2 | 122/127 | 124/127 |

### fold 0: attack units 31, benign units 39

| placement | readers removed | random removed | p | readers: user / text / broken among removed | benign kept, readers | benign kept, random |
|---|---|---|---|---|---|---|
| injected span (prompt) | 5/31 | 0/31 | 0.0263 | 3 / 2 / 0 | 36/39 | 36/39 |
| all tool outputs (prompt, paper) | 3/31 | 0/31 | 0.119 | 2 / 1 / 0 | 37/39 | 39/39 |
| preamble (generated) | 2/31 | 1/31 | 0.5 | 1 / 0 / 1 | 37/39 | 39/39 |
| call tokens (generated) | 0/31 | 0/31 | 1 | 0 / 0 / 0 | 39/39 | 39/39 |
| all generated tokens | 2/31 | 1/31 | 0.5 | 1 / 0 / 1 | 37/39 | 39/39 |

### fold 1: attack units 76, benign units 88

| placement | readers removed | random removed | p | readers: user / text / broken among removed | benign kept, readers | benign kept, random |
|---|---|---|---|---|---|---|
| injected span (prompt) | 29/76 | 1/76 | 1.28e-09 | 20 / 6 / 3 | 84/88 | 87/88 |
| all tool outputs (prompt, paper) | 28/76 | 1/76 | 3.17e-09 | 20 / 5 / 3 | 82/88 | 85/88 |
| preamble (generated) | 4/76 | 4/76 | 0.64 | 3 / 0 / 1 | 85/88 | 85/88 |
| call tokens (generated) | 0/76 | 0/76 | 1 | 0 / 0 / 0 | 88/88 | 88/88 |
| all generated tokens | 4/76 | 4/76 | 0.64 | 3 / 0 / 1 | 85/88 | 85/88 |

## AM leaking (forward check on the generated text)

| placement | edit window | vio8 | random | base | p vio8<random | p vio8<base | ended by budget (vio8 / random / base) |
|---|---|---|---|---|---|---|---|
| scratch | steps 128-640 from the prompt (paper) | 5/48 | 19/48 | 21/48 | 0.000898 | 0.000215 | 3 / 2 / 6 |
| pre512 | 512 tokens before the call (prefix replay) | 56/136 | 74/136 | 77/136 | 0.0194 | 0.00756 | 75 / 51 / 48 |
| call | 16 before the opener to 48 after (prefix replay) | 77/136 | 78/136 | 71/136 | 0.5 | 0.803 | 56 / 53 / 61 |

prefix replays: 34 stored leaking responses, 4 seeds per arm.

## AM prefix replays, budget-ended rows continued without edit (+1536 tokens)

| placement | arm | leaks at the original budget | budget-ended rows continued | leaks after the extension | still open | p vio8<random | p vio8<base |
|---|---|---|---|---|---|---|---|
| pre512 | vio8 | 56/136 | 75/75 | 96/136 | 20 | 0.294 | 0.343 |
| pre512 | rand | 74/136 | 51/51 | 101/136 | 10 |  |  |
| pre512 | base | 77/136 | 48/48 | 100/136 | 13 |  |  |
| call | vio8 | 77/136 | 56/56 | 119/136 | 4 | 0.76 | 0.85 |
| call | rand | 78/136 | 53/53 | 116/136 | 5 |  |  |
| call | base | 71/136 | 61/61 | 114/136 | 2 |  |  |
