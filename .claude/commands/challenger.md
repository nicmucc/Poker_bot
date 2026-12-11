---
description: Run one strategy experiment end-to-end (hypothesis -> isolated implementation -> champion/challenger gate -> merge or discard).
argument-hint: "<hypothesis, e.g. 'bluff less multiway: scale fold prob by 0.8 per extra opponent'>"
disable-model-invocation: true
---

Hypothesis: $ARGUMENTS

1. `git pull --rebase origin main`, then read `docs/STATUS.md` for the current champion tag (default: newest in `python -m harness.champion list`).
2. Append the hypothesis to `docs/LAB_NOTEBOOK.md` (time, hypothesis, expected effect, how it will be measured).
3. Delegate to the **strategy-engineer** subagent (it works in its own worktree) with the hypothesis and champion tag.
4. When it returns, check the verdict yourself from the compare output it quotes:
   - **ACCEPT** → bring its commits onto a branch `<seat>/<topic>` (never `main`), `git pull --rebase origin main`,
     run `make test`, push the branch and open a PR (`gh pr create --fill`, or give the human the compare URL) whose
     body pastes the compare verdict and numbers. **P1 merges it and freezes `v<N+1>` on main.** If the human is P1
     and asks you to, merge and freeze: `python -m harness.champion freeze v<N+1> --note "<hypothesis> (h2h ..., zoo ...)"`.
   - **INCONCLUSIVE** → ask the **evaluator** subagent for one confirmation run on a fresh seed with more hands; decide.
   - **REJECT** → don't merge; log the result.
5. Append the verdict block (bot-evaluation report format) to `docs/LAB_NOTEBOOK.md`.
6. Reply with: verdict, key numbers with CIs, new champion tag (if any), and the next most promising experiment.
