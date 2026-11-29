| Example | Board | Parts | Legs | Bridges | Wires | Wire len | Wire turns | Jumpers | Time (s) | Check |
|---|---|---|---|---|---|---|---|---|---|---|
| astable_555 | 9x12 → 12x9 | 9 | 12 → 13 | 3 → 10 | 4 → 2 | 26 → 20 | 7 → 4 | 1 | 9.3 → 10.3 | OK |
| ce_amplifier | 11x10 → 9x13 | 11 | 14 → 15 | 2 → 10 | 2 → 0 | 9 → 0 | 2 → 0 | 0 | 8.3 → 10.1 | OK |
| led_resistor | 7x5 → 4x8 | 3 | 3 | 0 → 1 | 0 | 0 | 0 | 0 | 0.9 → 1.5 | OK |
| lm317_psu | 16x14 → 15x12 | 17 | 27 → 26 | 7 → 9 | 4 → 1 | 19 → 4 | 5 → 0 | 0 | 21.4 → 21.2 | OK |
| multivibrator | 10x9 → 9x12 | 11 | 18 | 2 | 1 | 11 → 18 | 2 | 0 | 9.6 → 10.6 | OK |
| opamp_preamp | 13x14 → 13x15 | 16 | 22 → 21 | 7 → 16 | 6 → 4 | 58 → 34 | 9 → 5 | 4 → 0 | 20.8 → 21.8 | FAIL → OK |
| regulator_7805 | 10x10 → 12x9 | 10 | 16 → 15 | 6 → 3 | 1 → 0 | 4 → 0 | 1 → 0 | 0 | 7.2 → 9.6 | OK |

before → after: first-version router (`bench/before.json`) vs the negotiated router with routed placement refinement (`bench/after.json`), both `scripts/bench.py --seeds 8`.
