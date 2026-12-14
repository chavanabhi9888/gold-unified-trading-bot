# MA 1m scalp (MA_S1): stop 5.00, no timing rules, + 15m ADX 25 (written BEFORE any result)

Owner request 11 Dec 2026: "add ADX 25 only in 1ma scalp" then "also made stoploss 5 dollar and also remove timing logic". Owner exception, this test only.
Same replay as research/ma_s1_stop4_4d (real ticks, trades filled 7-10 Dec 2026 IST, live entry checks, slippage 0.12 / 0.30), plus the live 15-minute ADX(14) >= 25 entry rule as an option.
Cases: NOW = live exits (stop 2.50, target 4.00, quick exit 42 s, 8-minute wait unless +3, then the ladder -0.5/+1.5/+2.5, 0.5 behind from +2).
NEW = stop 5.00, target 4.00, ladder from the first tick, no quick exit, no 8-minute wait (60-minute limit kept). Each with and without ADX.
Verdict: NEW+ADX is BETTER than NOW+ADX only if its total is higher at both slippages and its worst day is not worse by more than $10. 4 days only. No number changed after the result.
