---
description: Run the zoo gauntlet for a bot spec and summarize strengths, weaknesses, errors and think time.
argument-hint: "[bot spec, default apex:think=0.01] [extra harness args]"
---

Arguments given: "$ARGUMENTS"

Run `python -m harness.gauntlet --hero <spec> --config configs/event.json <extra args>` where `<spec>` is the first
argument above (use `apex:think=0.01` if no arguments were given) and any further arguments are passed through.

Then summarize in ≤ 10 lines:
- zoo average and overall result with CI; any opponent we don't beat significantly (list with numbers);
- errors / timeouts (if > 0 this is the top priority: find the cause in the traceback or with `POKERBOT_DEBUG=1`);
- avg / max think time vs the official limits in `docs/RULES.md`;
- the single most promising improvement suggested by the weakest matchup (a concrete hypothesis for `/challenger`).
