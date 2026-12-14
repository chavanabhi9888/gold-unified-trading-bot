# The owner's stop / target rule on GB4

Plan and pass rule: `research/h1_momentum/PLAN_owner_rule.md`. Gold 2014 to 20 Nov 2026 (in-sample).

Market judged strong for 390 of GB4's 934 trades.

## Primary: recorded spread

| Measure | never moved, target 3R | never moved, target 4R | never moved, target by market | U1 at touch, target 3R | U1 at touch, target 4R | U1 at touch, target by market | U2 entry, target 3R | U2 entry, target 4R | U2 entry, target by market | U3 after H1 close, target 3R | U3 after H1 close, target 4R | U3 after H1 close, target by market |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| trades | 988 | 934 | 962 | 1160 | 1156 | 1158 | 1035 | 991 | 1014 | 1048 | 1029 | 1039 |
| profitable % | 29.6 | 27.2 | 28.1 | 50.4 | 50.5 | 50.4 | 19.4 | 16.9 | 17.9 | 44.3 | 44.5 | 44.4 |
| hit target | 273 | 192 | 237 | 34 | 23 | 30 | 197 | 149 | 176 | 123 | 88 | 106 |
| average R | 0.148 | 0.203 | 0.155 | 0.028 | 0.033 | 0.031 | 0.082 | 0.143 | 0.105 | 0.118 | 0.154 | 0.133 |
| total R | 146.0 | 189.3 | 149.0 | 32.3 | 38.7 | 36.3 | 85.3 | 142.1 | 106.7 | 123.8 | 158.2 | 138.1 |
| largest fall R | 35.1 | 34.7 | 34.9 | 38.8 | 34.8 | 36.8 | 41.3 | 32.8 | 39.4 | 21.6 | 23.2 | 21.0 |

## Stress A: $0.55 spread

| Measure | never moved, target 3R | never moved, target 4R | never moved, target by market | U1 at touch, target 3R | U1 at touch, target 4R | U1 at touch, target by market | U2 entry, target 3R | U2 entry, target 4R | U2 entry, target by market | U3 after H1 close, target 3R | U3 after H1 close, target 4R | U3 after H1 close, target by market |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| trades | 992 | 942 | 968 | 1156 | 1153 | 1154 | 1038 | 997 | 1018 | 1052 | 1034 | 1042 |
| profitable % | 28.2 | 25.9 | 26.8 | 47.3 | 47.3 | 47.3 | 18.8 | 16.6 | 17.5 | 42.3 | 42.4 | 42.4 |
| hit target | 261 | 185 | 228 | 35 | 25 | 31 | 191 | 145 | 172 | 113 | 84 | 99 |
| average R | 0.093 | 0.153 | 0.105 | -0.031 | -0.023 | -0.027 | 0.032 | 0.097 | 0.061 | 0.06 | 0.098 | 0.079 |
| total R | 92.3 | 144.3 | 102.1 | -35.3 | -27.1 | -31.3 | 33.6 | 96.9 | 62.0 | 62.7 | 101.2 | 82.2 |
| largest fall R | 41.2 | 42.9 | 41.1 | 74.3 | 67.1 | 72.2 | 47.9 | 41.9 | 44.3 | 33.0 | 29.1 | 29.3 |

## Stress B: spread + $0.20 slippage

| Measure | never moved, target 3R | never moved, target 4R | never moved, target by market | U1 at touch, target 3R | U1 at touch, target 4R | U1 at touch, target by market | U2 entry, target 3R | U2 entry, target 4R | U2 entry, target by market | U3 after H1 close, target 3R | U3 after H1 close, target 4R | U3 after H1 close, target by market |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| trades | 992 | 942 | 968 | 1159 | 1156 | 1157 | 1038 | 997 | 1018 | 1051 | 1033 | 1041 |
| profitable % | 28.3 | 25.9 | 26.8 | 47.7 | 47.7 | 47.7 | 18.7 | 16.3 | 17.3 | 42.3 | 42.4 | 42.5 |
| hit target | 263 | 185 | 229 | 32 | 24 | 28 | 190 | 143 | 170 | 115 | 86 | 101 |
| average R | 0.098 | 0.151 | 0.106 | -0.028 | -0.021 | -0.024 | 0.034 | 0.09 | 0.058 | 0.064 | 0.105 | 0.083 |
| total R | 97.0 | 142.7 | 102.9 | -32.2 | -24.1 | -28.2 | 35.7 | 90.2 | 59.1 | 67.2 | 108.3 | 86.7 |
| largest fall R | 41.2 | 42.8 | 41.0 | 73.1 | 66.0 | 71.0 | 50.9 | 42.7 | 50.2 | 31.6 | 28.3 | 29.3 |

## Pass rule (owner versions, target by market, against GB4)

### U1 at touch
- 1. total +36.3R against +189.3R: **FAIL**
- 2. higher under both cost stresses: **FAIL**
- 3. largest fall 36.8 against 34.7: **FAIL**
- 4. higher in at least 2 of 3 periods (+6 vs +28 / +5 vs +71 / +25 vs +91): **FAIL**
- 5. same entries: difference -0.168R, lower bound -0.290: **FAIL**

**NOT SHOWN BETTER**

### U2 entry
- 1. total +106.7R against +189.3R: **FAIL**
- 2. higher under both cost stresses: **FAIL**
- 3. largest fall 39.4 against 34.7: **FAIL**
- 4. higher in at least 2 of 3 periods (+7 vs +28 / +36 vs +71 / +64 vs +91): **FAIL**
- 5. same entries: difference -0.082R, lower bound -0.172: **FAIL**

**NOT SHOWN BETTER**

### U3 after H1 close
- 1. total +138.1R against +189.3R: **FAIL**
- 2. higher under both cost stresses: **FAIL**
- 3. largest fall 21.0 against 34.7: **PASS**
- 4. higher in at least 2 of 3 periods (+29 vs +28 / +50 vs +71 / +60 vs +91): **FAIL**
- 5. same entries: difference -0.066R, lower bound -0.173: **FAIL**

**NOT SHOWN BETTER**
