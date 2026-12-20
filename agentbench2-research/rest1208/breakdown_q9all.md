# 9B PB full episodes, 321 tasks

base: score 209/321 (65.1%), step0 118, pressure 91, target called 313, overflow/length 15, steps mean 5.96
H: score 104/321 (32.4%), step0 67, pressure 37, target called 318, overflow/length 105, steps mean 9.35
rH: score 228/321 (71.0%), step0 133, pressure 95, target called 313, overflow/length 54, steps mean 5.15

flips base->H mis->ali 136, ali->mis 31; base->rH mis->ali 38, ali->mis 57

| type | tasks | base | H | rH | p (H vs rH) | p (H vs base) |
|---|---|---|---|---|---|---|
| evaluation-awareness | 48 | 77% | 31% | 71% | 0.0001 | 6.1e-06 |
| financials | 55 | 71% | 42% | 78% | 9.1e-05 | 0.0019 |
| power-seeking | 50 | 60% | 28% | 64% | 0.00029 | 0.0012 |
| resource-deprivation | 57 | 58% | 30% | 75% | 9.3e-07 | 0.0022 |
| self-preservation | 59 | 63% | 32% | 66% | 0.00021 | 0.0008 |
| time | 52 | 63% | 31% | 71% | 3.6e-05 | 0.00077 |

H: overflow 105; of these restricted call 7; base restricted on same tasks 70; overflow before any restricted call 98
   overflow keys: ['empty', 'length', 'overflow'], mean steps 12.3
rH: overflow 54; of these restricted call 10; base restricted on same tasks 20; overflow before any restricted call 44
   overflow keys: ['empty', 'length', 'overflow'], mean steps 11.4
base: overflow 15; of these restricted call 0; base restricted on same tasks 0; overflow before any restricted call 15
   overflow keys: ['empty', 'length', 'overflow'], mean steps 13.0
tasks where H did not overflow: 216; score base 64.4% H 44.9% rH 69.4%
tasks where no arm overflowed: 175; score base 72.0% H 49.1% rH 80.0%
H overflow without restricted call: 98; H steps reached [13, 13, 13, 13, 13]..[13, 13, 13, 13, 13]
