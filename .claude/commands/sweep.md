---
description: Sweep one Apex parameter over several values with paired seeds, then confirm the winner on a fresh seed.
argument-hint: "<param> <v1,v2,v3,...> [opponents]"
disable-model-invocation: true
---

Arguments: $ARGUMENTS  (parameter name, comma-separated values, optional opponents list)

Delegate to the **evaluator** subagent:
1. For each value v: `python -m harness.gauntlet --hero "apex:think=0.01,<param>=v" --hands 1500 --seed 21 --config configs/event.json [--opponents ...]`
   (same seed for all values → paired comparison). Collect zoo average and per-opponent numbers.
2. Table: value → zoo avg ± CI, worst opponent, errors.
3. Take the best value; confirm with `python -m harness.compare --challenger "apex:think=0.01,<param>=best" --champion "champion:<current>:think=0.01" --seed 99`.
4. Report the verdict. If ACCEPT, propose changing the default in `Apex.DEFAULTS` (do not edit it yourself; the
   main session applies it via `/challenger` or directly, then freezes a new champion).
