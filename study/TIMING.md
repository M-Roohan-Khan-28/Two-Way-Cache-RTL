# Cache timing and drive strength

Both cache mappings met the illustrative 10 ns clock period. At the slow corner several cells exceeded library capacitance and slew limits. Changing only the strength of overloaded drivers removed the reported violations. The resized valid-bit version uses **18.56% less cell area** than the resized full-reset version. It retains invalid data and tags, making it unsuitable for erasure.

| Slow corner, 100 °C and 1.60 V | Area (µm²) | Setup slack (ns) | Capacitance violations | Slew violations |
| --- | ---: | ---: | ---: | ---: |
| [Original](evidence/timing/original-ss_100C_1v60.log) | 4,534.3488 | +2.70592 | 4 | 25 |
| [Original with 4 stronger cells](evidence/timing/original-sized-ss_100C_1v60.log) | 4,550.6144 | +3.51824 | 0 | 0 |
| [Valid bits only](evidence/timing/valid_only-ss_100C_1v60.log) | 3,666.0160 | +3.62870 | 8 | 96 |
| [Valid bits with 8 stronger cells](evidence/timing/valid_only-sized-ss_100C_1v60.log) | 3,706.0544 | +3.62870 | 0 | 0 |

Slew counts are reported pins. A single driver can affect many loads. For full reset, worst setup slack improved by 0.81232 ns. The smaller design removed the violations without changing its worst setup path delay at the reported precision.

## After resizing

| SKY130 HD corner | Full reset setup / hold (ns) | Valid bits setup / hold (ns) |
| --- | ---: | ---: |
| TT, 25 °C, 1.80 V | +5.61823 / +0.35251 | +5.68070 / +0.31548 |
| SS, 100 °C, 1.60 V | +3.51824 / +0.49408 | +3.62870 / +0.45555 |
| FF, −40 °C, 1.95 V | +6.48887 / +0.24585 | +6.52266 / +0.24844 |

The [runner](timing.py) checks the two mapped netlist hashes and matches the exact slow-corner output pins before making changes in fresh copies. It substitutes strength 2 for strength 1 on three cell families. A [Yosys SAT check](evidence/timing/cells.log) verifies that all three pairs implement the same binary functions using the TT library. A [negative control](check_negative.py) swaps the third input on one replacement NOR gate. Yosys [found a counterexample](evidence/timing/wrong.log) at A=0, B=0, C=1, D=0 and [exited 1](evidence/timing/control.json). The parent control returned 0. The SAT result covers only these cell functions.

The unchanged [independent oracle](../tb/cache_contract_test.sv) passed **1,639 checks** on each of four zero-delay netlists with 324 writes and two counted resets, seed `0x28CACE17`. [Full reset replay](evidence/timing/original-sized-test.log) and [valid bits replay](evidence/timing/valid_only-sized-test.log). All 28 commands in the [timing record](evidence/timing/timing.json) returned 0.

[OpenSTA constraints](timing.tcl) assume a 10 ns ideal clock, 0.10 ns transitions, 0.10/0.05 ns setup/hold uncertainty, 0.25 to 1 ns input delays, −0.10 to 1 ns output delays and 20 fF output loads. Reset is inactive. Max and min reports cover paths from inputs to hit, inputs to data, storage to outputs, inputs to registers and register feedback. Clock distribution, routing, recovery and removal, power and physical signoff remain outside scope. The released RTL and previous results are unchanged.

## Reproduction

Use the [original mapping environment](README.md#reproduction) plus OpenSTA 2.7.0 with all three SKY130 HD libraries. Run from the repository root in Linux with fresh output paths.

```sh
set -e
python3 -B study/compare.py ../cache-map-new
python3 -B study/check_negative.py ../cache-negative-new
python3 -B study/timing.py ../cache-map-new ../cache-timing-new
```

The [logs](evidence/timing) use LF, omit trailing whitespace and substitute `$SKY130A` for the local PDK root. The library hashes, netlist hashes and per-corner results are in the timing record.
