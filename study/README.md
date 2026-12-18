# Resetting only the valid bits

**[Timing follow-up](TIMING.md)** · After addressing slow-corner capacitance and transition violations, the valid-bit mapping used 18.56% less cell area. Both resized versions passed the same 1,639 checks on mapped logic.

The released cache clears its data, tags and valid bits asynchronously. The [experimental alternative](valid_only.sv) resets only eight valid bits. A complete write installs the tag and byte together before the entry becomes observable. Misses still return zero and way 0 still wins duplicate tags.

**Do not use this version where reset must erase stored data.** Old payloads remain in the flops after invalidation. The original [RTL](../rtl/design.sv) remains the default.

| SKY130 HD mapping | Original | Valid bits only |
| --- | ---: | ---: |
| Async-reset flops | 96 | 8 |
| Enabled payload flops | 0 | 88 |
| Total cells | 397 | 215 |
| Sum of cell areas (µm²) | 4,534.3488 | 3,666.0160 |
| Independent RTL comparisons | 1,639 | 1,639 |

The estimate fell **19.15%** under the same mapping flow. No routed area, delay, power or silicon result is implied. These are directed and seeded RTL comparisons, not a proof of sequential equivalence.

## Reproduction

Set `SKY130A` to the installed sky130A directory and use a fresh output path from the repository root. The measured run used PDK revision `8afc8346a57fe1ab7934ba5a6056ea8b43078e71`, Yosys 0.62 and Icarus 13 development build on Ubuntu 24.04.

```sh
python3 -B study/compare.py ../cache-run-new
```

The script renames the experimental top in its output folder to reuse the [unchanged oracle](../tb/cache_contract_test.sv). Each run recorded 324 writes and two counted resets with seed `0x28CACE17`. A disposable fault forces valid bits high during reset. The first wrapper incorrectly expected a deterministic hit with uninitialized tags. It rejected the actual later mismatch and exited 1. [First diagnostic](evidence/first-fault.log).

The corrected control requires the exact false hit on set 0, tag 0 after population, with byte FF and child exit 1. It also checks both mapped flop inventories. The corrected wrapper exited 0. [Commands, hashes and results](evidence/results.json) · [Original](evidence/original-test.log) · [Alternative](evidence/valid_only-test.log) · [Fault](evidence/fault-test.log).

Source baseline `f0796a23523cdf9c6fbbc8711180bb7b0cbc64e3`. The alternative derives from the original module under the same provenance and licence status.
