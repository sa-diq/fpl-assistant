# Gate 0 plan: fixed before GW16 kick-off

This page sets out how the first results will be judged. It is committed before the GW16 deadline (19 December 2026, 11:00 UTC), so the method demonstrably comes before the results. The code that applies it is `src/fpl_assistant/evaluation/`.

## The question

Can a player's chance of starting be predicted better than FPL's own availability flag, and is there enough room to improve to justify building an AI reader of team news?

## Who counts

Every **regular starter** (started in at least 2 of the previous 4 finalised gameweeks) plus every **flagged** player (doubtful, injured or suspended, or a chance of playing below 100%). Players who have left their club are excluded, because predicting that they will not start is trivially right. Results are reported for flagged players and regulars separately.

## What counts as "started"

FPL's own `starts` count for the gameweek is above zero. Players whose club has no match in the gameweek (postponed or blank) are excluded and counted. In a double gameweek, starting either match counts.

FPL's flag measures availability ("chance of playing"), not selection. A fit player left on the bench is still 100%. It is therefore a deliberately simple baseline for the question of starting.

## How each source becomes a probability of starting

| Source | Rule |
|---|---|
| FPL raw | chance of playing / 100; no flag counts as 1.0 |
| FPL adjusted | FPL raw multiplied by how often regulars actually started in recent gameweeks, measured on gameweeks not used to define them |
| ChatGPT (with search) | its stated probability / 100 for 20 sampled players. Yes or No without a probability counts as 1.0 or 0.0. No answer is excluded and reported as coverage. A Yes or No that contradicts its own probability uses the probability, and contradictions are counted |

The ChatGPT sample is 10 unflagged regulars (2 goalkeepers, 3 defenders, 3 midfielders, 2 forwards) and 10 doubtful players (25 to 75%), drawn at random with the gameweek number as the seed. The sample is committed to this repository before ChatGPT is asked, at 08:00 UTC on deadline day, with a fixed prompt.

## Measures

- **Brier score** (main): the mean squared gap between the probability and what happened. Lower is better.
- **Accuracy**, reading 50% or more as "starts". Reported alongside Brier, never alone.
- **Non-starters missed**: of players who did not start, the share given 50% or more.

Every figure has its sample size and a bootstrap 95% interval (2,000 resamples, fixed seed). No difference is claimed with fewer than 30 cases in a group, so ChatGPT results are directional until several gameweeks accumulate.

## Go-ahead rule, judged on GW16 and GW17 together

Build the AI news reader as the project's main AI component only if both hold:

1. At least **10%** of unflagged regulars do not start.
2. At least one news source beyond FPL is usable under its terms.

Otherwise the project changes course, and a question-answering assistant becomes the main AI component. The ChatGPT comparison is reported but does not decide the outcome, because 20 players a week cannot support a claim.

**Known bias, recorded in advance:** festive fixture congestion raises rotation and may favour test 1. The rotation rate will be re-checked in January.

## Limitations

- FPL does not publish past flags, so the recent start rate used for the adjusted version includes weeks when some regulars were injured. That makes it slightly low.
- The flags scored are those in the last snapshot saved before the deadline. Snapshots are taken about hourly, so late news within the final hour may be missed.
- Two gameweeks give roughly 460 regular player-gameweeks (ESTIMATED). That is enough to test the go-ahead rule, not to draw firm conclusions about ChatGPT.
