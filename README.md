# Can a Steam store page predict a review bomb?

**December 2026: pilot done, full run under way.** A follow-up to [Do Steam review bombs drive players away?](https://github.com/anthonymtru/steam-review-bombs), which found 119 review bombs
in 85 of 485 popular games. Here three AI "reviewers" (a casual, a mid-level and an extensive gamer) read a game's
store page and give the chance that it has been bombed.

**Verdict so far: the reviewers look brilliant, but for the wrong reason.** They ranked bombed games above un-bombed
ones about 94% of the time. They also recognised all 30 games with the names hidden, and an AI given *only the name*
did just as well. They were mostly remembering, not reading. Simple page facts, with no AI, say little.

**On record:** [forecasts for 2027](data/look_forward_2027.csv), made on 30 December 2026 for 481 games. They will be scored in
January 2028. [Details below](#2-look-forward-predictions-saved-30-december-2026).

## Results

AUC: pick one bombed and one un-bombed game at random; how often does the bombed one get the higher chance? 0.5 is a
coin flip, 1.0 is perfect. Brier score: how far the stated chances are from what happened; lower is better.

**Pilot: 30 games (15 bombed, 15 similar un-bombed)**

| Method | AUC (95% interval) | Brier |
|---|---|---|
| Casual gamer | 0.91 (0.79 to 1.00) | 0.111 |
| Mid-level gamer | 0.95 (0.85 to 1.00) | 0.100 |
| Extensive gamer | 0.94 (0.84 to 1.00) | 0.093 |
| Three averaged | 0.94 (0.84 to 1.00) | 0.101 |
| **AI told only the name, no page** | **0.94 (0.84 to 1.00)** | **0.081** |
| Three averaged, basic facts only (round 2) | 0.85 (0.69 to 0.97) | 0.113 |
| Regression on page facts | 0.64 (0.43 to 0.83) | 0.140 |
| Always guess the base rate (17.6%) | 0.50 | 0.145 |

**No AI, many more games**

| Method | All 483 games: ever bombed? | 450 games: bombed since August 2025? |
|---|---|---|
| Age only | 0.63 (0.57 to 0.69) | 0.54 (0.41 to 0.64) |
| Page facts without age | 0.56 (0.48 to 0.63) | 0.62 (0.45 to 0.73) |
| Page facts with age | 0.63 (0.56 to 0.70) | 0.61 (0.44 to 0.74) |
| Bombed before (not on the page) | - | 0.67 (0.59 to 0.76) |

## What the pilot showed

1. **Hiding the name doesn't work.** Every run recognised all 30 games. In round 2 the description was removed and exact
   numbers became ranges ("$20-40", "4-10 DLCs"), and each reviewer still correctly named 13 to 16 of the 30.
2. **Self-reports of memory aren't enough.** On the 21 games no run said it remembered being bombed, the reviewers
   still scored 0.98. Memory can shape a number without the AI saying so.
3. **The games nobody could name are too few to judge.** In round 2 that left 10 games, 4 of them bombed: 0.71, with an
   interval from 0.33 to 1.00.
4. **The three reviewers are really one reviewer.** Two different personas agreed with each other (0.95 to 0.96) as closely
   as one persona agreed with itself when asked twice (0.94 to 0.97). Only the wording of their reasons differed.
5. **Page facts add nothing clear beyond age.** Older games have had more time to be bombed. Without age, the interval
   includes a coin flip.
6. **Today's page leaks the past.** Rocket League's page says it is no longer sold and has dropped Mac and Linux. All three
   reviewers used that, but it happened after its first bomb.

## Method

- **Games:** 483 of the 485 (two have no store page now). The pilot takes 15 bombed games at random, one per company, each
  paired with an un-bombed game of similar age and review count. The random seed is fixed.
- **What reviewers see:** price, DLC count, genres, features, third-party account, DRM notice, language count, company size
  and the description. Review scores, counts and quotes are left out. Titles, companies and invented names are blanked.
- **Reviewers:** Claude Opus 5.6 with a written persona ([casual](personas/casual.md), [mid](personas/mid.md),
  [extensive](personas/extensive.md)) and [shared rules](personas/shared.md). Each saw all 30 games twice, in different
  orders. Logs show no run opened anything except its own file.
- **Base rate:** half the pilot games are bombed, against 17.6% in reality, so Brier scores are weighted back to 17.6%.
- **Regression:** a small logistic regression on 14 page facts, always scored on companies it did not learn from.
- **Uncertainty:** resampling games in the pilot, and whole companies in the larger tests.

## Limits

- All page fields are **today's version**, not the version from before the bomb.
- 30 games is enough to spot the memory problem, not to rank the reviewers.
- Each reviewer read all 30 pages in one sitting, so games were judged against each other.
- User tags and AI-content notices are missing: Steam's public data for a page doesn't include them.
- "Not bombed" means not found by the study's rule.

## Full run

Asks only about bombs the AI **cannot** remember, in two directions. In both, there are four readers:

| Reader | Sees |
|---|---|
| Casual | price, genres, first 300 characters of the description |
| Mid-level | that, plus release year, Early Access, DLC count and features |
| Extensive | the whole page (first 1,500 characters of the description) |
| Memory check | only the game's name, no page |

**Decided before seeing any result:** the main number is the AUC of the three reviewers averaged, and whether it beats the
memory check and the simple question "was it bombed before?".

### 1. Look back: ready, not sent yet

Claude Haiku 4.5's training data ends in July 2025. It judges 450 games, one page per call, for August 2025 to December
2026, when 30 of them were bombed. That is 1,800 calls, plus 450 repeats to see whether a reviewer agrees with itself:
2,250 calls, roughly $1.50. The script was tested against a fake API on this computer; no real call has been made.
Anthropic lists the model as legacy, with retirement "not sooner than October 15, 2026", so it could be withdrawn.

### 2. Look forward: predictions saved 30 December 2026

[`data/look_forward_2027.csv`](data/look_forward_2027.csv) holds the chance of a bomb between January and December 2027
for 481 games, from 11 Claude Opus 5.6 runs, plus the no-AI baselines. The file must not change. Its SHA-256 is

`80edf6c3aa50fc67083aa0d9ceed5565c58e5e611ee5f0f4700ae290a55a175b`

About 5% of games were bombed in each of 2025 and 2026, so expect roughly 20. Highest averaged chances: Helldivers 2
(21%), Destiny 2 (18%), Limbus Company (15%), Escape from Tarkov (15%), ARC Raiders (14%).

**Already clear, before any outcome:**

- **Less page didn't mean less recognition.** The casual reviewer correctly named 460 of 481 games, and the other two 470 each.
- **Different views didn't make different reviewers.** Their rankings still agree 0.91 to 0.93, and the average agrees 0.96
  with the AI that saw only names.
- So this tests whether **an AI that knows the game** can forecast a bomb. It can't show that the *page* does. The no-AI
  page-facts column is the only page-only forecast, and it ranks games very differently (0.14).

### Limits of the full run

- The look-back uses today's pages, saved after the bombs it asks about. The look-forward doesn't have this problem.
- With 20 to 30 bombs, the AUC is good to about +/-0.11. Small differences between readers won't be detectable.
- Look-forward runs judged 96 to 481 games in one sitting; look-back calls judge one game each.

## Run it

Needs [uv](https://docs.astral.sh/uv/). Everything runs from this repository alone.
On Windows, if the folder path is long, first set `UV_PROJECT_ENVIRONMENT` to a short folder. Then:

```
uv run python src/01_collect_pages.py      # store facts, about 13 minutes, cached
uv run python src/02_pick_pilot.py         # pilot games and round 1 pages
uv run python src/03_baselines.py          # page facts, all games
uv run python src/05_facts_only_pages.py   # round 2 pages
uv run python src/04_score_reviewers.py    # reviewers against baselines
uv run python src/06_time_split.py         # bombs since August 2025

ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
uv run python src/07_look_back.py          # number of calls and cost, sends nothing
uv run python src/07_look_back.py --send   # asks first, then sends; safe to stop and run again
uv run python src/08_score_full_run.py back
uv run python src/08_score_full_run.py forward   # January 2028, with fresh study data
```

With neither a sign-in nor a key set, `07_look_back.py --send` asks for a key, hides it while you paste and never saves it.
`src/09_look_forward.py` built the 2027 reading tasks and froze the answers.

`data/study/` holds three files copied from the [original study](https://github.com/anthonymtru/steam-review-bombs): its games, the bombs it
found and monthly review counts. To score 2027, re-run that study's steps 1 and 2 in January 2028 and copy the new versions here.

The pilot and look-forward runs were done inside Claude Code; the pilot's answers are in `data/verdicts/`. Steam's store text is not
included (`data/raw/` is ignored).
