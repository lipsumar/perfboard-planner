| Example | Default board | Smallest found | Area (holes) | Next smaller limits tried |
|---|---|---|---|---|
| astable_555 | 13x11 | 9x8 | 143 → 72 | 8x8, 9x7: can't route without shorts |
| ce_amplifier | 9x13 | 8x8 | 117 → 64 | 8x7: can't route |
| led_resistor | 4x8 | 4x3 | 32 → 12 | 3x3, 4x2: parts don't fit |
| lm317_psu | 15x12 | 11x10 | 180 → 110 | 10x10: parts don't fit; 11x9: can't route |
| multivibrator | 11x12 | 8x7 | 132 → 56 | 7x7: can't route; 8x6: parts don't fit |
| opamp_preamp | 13x15 | 12x10 | 195 → 120 | 11x10, 12x9: can't route |
| regulator_7805 | 12x9 | 8x7 | 108 → 56 | 7x7: parts don't fit; 8x6: can't route |

Found with `scripts/min_size.py` (default effort 4, either orientation). Greedy: one hole less
on a side until neither side can shrink. Every size listed passes the connectivity checker.
The search is heuristic, so a slightly smaller board may still exist.
