# MCC Round 1: Bazaar
Copy AGENTS.md and CLAUDE.md to the repo root (merge existing instructions).
Read ROUND_RULES.md. Split the work into Pick, Equity and Policy as described.
Henning coordinates the interfaces, test cases, and release.

This kit contains a simple Bazaar pick, a conditioned Monte Carlo sampler,
and baseline fold/check/call policy. The known opponent card is pinned in
simulations with distinct picks. Market cards are not redrawn. The bot does
not yet choose raises or calibrate a profile. Optional fields disappear in
later variants; ordinary baseline remains available.

Build: python3 build.py. Offline tests: python3 -m unittest discover -s tests -v.
Paste only dist/bot.py into your own MCC draft. Verify actual mcc helper support
and official Test time bank before the team submits. Locally tested with a mock
mcc, not verified on the tournament runner. Do not submit the ZIP.
