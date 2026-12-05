# Questions for the organizers (send via Luma "Contact the Host" now; ask again on site)

Draft message (edit names):

> Hi! We're registered for the Monte Carlo Cup on Dec 11 and really looking forward to it. A few questions so we can
> prepare properly:
> 1. Are teams allowed to bring code written before the event (e.g. a hand evaluator or our own simulator), or must
>    everything be written on site?
> 2. Are AI coding assistants allowed during the event?
> 3. Which programming language(s) and versions can bots use, and which libraries are available (e.g. numpy)?
> 4. Will the starter kit / engine / API be shared before the event?
> 5. Which poker variant: standard no-limit Texas hold'em, or a modified version? Heads-up or multi-player tables?
> 6. How is the tournament scored (total chips, match wins, elimination, Swiss/round robin)? How many hands per match?
>    Do stacks reset every hand?
> 7. What are the time limits (per action, per match, time bank) and the hardware the bots run on?
> 8. What is the team size limit, and is there a submission deadline during the evening? Can we resubmit or see
>    intermediate results / logs before the final tournament?
> Thanks a lot!

## Why each question matters
| # | If the answer is… | Then |
|---|---|---|
| 1 | No pre-written code | Repo = reference only; agents re-implement core from docs on site (rehearse in a fire drill). |
| 2 | No AI | Humans must know the architecture cold; print the cheat sheets (skills) — practice without Claude once. |
| 3 | Not Python / no numpy | Port decision logic + JSON tables; core is stdlib-only already. |
| 4 | Yes | `/ingest-rules` immediately; spend the week on the real game. |
| 5 | Twist / tables | `variant-adaptation` skill; 6-max tuning. |
| 6 | Wins vs chips vs elimination | Pick the playbook row in STRATEGY §4 (risk knobs). |
| 7 | Tight limits | Lower `think`/`hard_cap`; test with `--timeout`. |
| 8 | Logs/resubmits allowed | Plan `/postmortem` cycles between rounds. |

## Answers received
(record here with date/time and who answered, then copy into docs/RULES.md)
